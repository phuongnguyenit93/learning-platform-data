# Beam Search and Guarantee Limits

## 1. Concept and purpose

**Beam search** is a **level-by-level search algorithm that caps the number of retained candidates**. When a state has many actions, the search tree of paths can grow exponentially with depth. Beam search uses an **evaluation function (score)** to retain at most the **W best candidates** at each level, permanently discarding the rest.

~~~text
Current beam (at most W nodes)
    -> generate child candidates
    -> compute score
    -> sort candidates across the ENTIRE level
    -> keep top-W
    -> prune the rest
    -> advance to the next level
~~~

**W** is the beam width. Small W saves resources yet easily discards good branches; large W preserves more possibilities yet requires more CPU and memory. Beam search is used in large state-space search, sequence generation, machine translation, speech recognition, and approximate planning.

**Core trade-off:** beam search intentionally prunes branches. In general it is **not complete** (a solution may exist without being found) and **not optimal** (a found solution need not be the best). Using an admissible/consistent heuristic does not automatically eliminate these two limitations.

## 2. State, action, cost, and search node

A deterministic problem can be modeled as:

~~~text
S            set of valid states
start        initial state
actions(s)   allowed actions
next(s,a)    state after action a
cost(s,a)    cost of transition
goal(s)      goal condition
score(n)     priority score of a search node
W            beam width
Dmax         depth limit
~~~

A solution has the form:

~~~text
start --a1/c1--> s1 --a2/c2--> ... --ak/ck--> goal
~~~

True total cost is g=c1+...+ck. Distinguish:

- **State:** configuration holding enough information to determine future actions.
- **Search node / path hypothesis:** a way of reaching a state, carrying parent, depth, g, and score.
- **Heuristic h:** estimate or lower bound on remaining cost; not already-paid cost.
- **Score:** metric used to pick top-W, which could be h, g+h, negative log probability, or a custom score.

Two nodes both at G can carry g=22 and g=102 because they reached G along different paths. **Path-based beam** may keep both. **State-based beam** may merge them when one path is proven dominated by another under the current state model.

### Designing a sufficiently informative state

If two agents are at the same coordinate yet only one has the key to open a door, position alone cannot be the full state. Store `(row,col,hasKey)` if door entry depends on the key. Conversely, if the future depends only on a few current fields, do not pack the entire path history into the state identity key.

In Java 17, immutable records work well when equals/hashCode over state fields are needed. In the example below, states are String labels since the graph is explicitly declared.

## 3. Level-by-level beam search procedure

Suppose level d holds at most W nodes, each with at most b valid transitions. The next level generates at most Wb candidates and keeps only W.

~~~text
beamSearch(start,width,maxDepth):
    require width >= 1
    beam = [rootNode]

    for depth=0..maxDepth:
        if beam contains goal:
            return chosenGoalWithinBeam(beam)
        if depth==maxDepth:
            break

        candidates=[]
        for node in beam:
            for tr in legalNeighbors(node.state):
                if violatesCyclePolicy(node,tr):
                    continue
                child=Node(
                    state=tr.next,
                    g=node.g+tr.cost,
                    parent=node)
                candidates.add(child)

        if candidates empty:
            break

        sort candidates by score and tieBreak
        beam=first min(width,candidates.size) candidates

    return NO_SOLUTION
~~~

**Top-W must be selected across all candidates of the level combined**, not keeping W children per parent; the latter could retain up to W² nodes and is no longer a global width-W bound.

### Goal-checking policy

Several variants exist:

1. **After pruning:** check goal only within the retained beam; a newly generated goal may be pruned before ever being checked.
2. **Before pruning:** check all newly generated goals; rescues some solutions yet still cannot rescue branches pruned at earlier levels.
3. **Completed pool:** finished hypotheses are stored separately, common in sequence generation.

The Java code uses **approach 1**: checking for goals at the start of each level after that level's beam has been selected. If the beam contains multiple goals, it picks the goal with the smallest g **among those retained**. The algorithm does not continue to deeper levels merely to hunt for a lower-cost solution.

### Depth limit

Dmax counts from level 0. If Dmax=0, only start is checked; if start is not a goal, no expansion occurs. Returning NO_SOLUTION when the beam empties or exceeds Dmax **does not prove** the graph has no solution.

## 4. Score functions and heuristics

Under the **smaller-is-better** score convention, nodes can be ranked by:

~~~text
h(s)            estimated remaining cost
g(n)            cost already spent
f(n)=g(n)+h(s)  estimated total cost
negLogP(n)      negative log probability of sequence
~~~

Objectives differ. Prioritizing h favors states looking close to the goal; prioritizing g+h also accounts for spent cost; sequence scores use probabilistic models.

An **admissible heuristic** satisfies h(s)≤true optimal cost from s to goal. A **consistent heuristic** satisfies:

~~~text
h(s) <= cost(s,t) + h(t)
h(goal) = 0
~~~

on every edge s→t.

These two conditions are central to proving A* optimal under proper frontier management. Yet a small beam width can still **prune nodes belonging to the optimal path** even when h is admissible and consistent.

For instance, a dead end has remaining cost +∞; setting h=0 is still a valid lower bound since 0≤+∞. A low heuristic **does not guarantee** a path to the goal still exists.

In the Java code, primary score is h(state) (lower is better); ties break by lower g, ascending state name, and node creation serial. g is the true cost reported, not the primary priority key.

## 5. Example 1: width=1 misses the goal

Directed graph, all edges cost 1:

~~~text
       A --> X   dead end
      /
S ---+
      \
       B --> G   goal

h(S)=0
h(A)=0, h(X)=0
h(B)=1, h(G)=0
~~~

**Width 1:** level 0 is S. Generates A(h=0), B(h=1), keeps only A and permanently prunes B. Level 1 generates X from A; X is a dead end. Beam returns **NO_SOLUTION**.

~~~text
Layer 0: [S]
Layer 1: [A]
Layer 2: [X]
Result : NO_SOLUTION
~~~

Yet solution **S→B→G, cost 2** exists. This is a counterexample to **completeness** on a tiny acyclic DAG, even though Dmax=6 was ample.

**Width 2:** keeps both A and B at level 1, then generates X from A and G from B; level 2 holds [G,X] per the code's comparator. Result **S→B→G, cost 2**.

The heuristic remains admissible/consistent: B has remaining cost 1 so h(B)=1 is exact; A and X cannot reach G so remaining cost is +∞, making h=0 valid. Thus **a valid heuristic does not restore completeness after pruning**.

## 6. Example 2: width=1, 2, 3 yield costs 102, 22, 3

Edges and costs:

~~~text
S -> A : 1
S -> B : 1
S -> C : 1
A -> D : 1
B -> E : 1
C -> F : 1
D -> G : 100
E -> G : 20
F -> G : 1
~~~

Three paths to G:

~~~text
S -> A -> D -> G  cost 102
S -> B -> E -> G  cost 22
S -> C -> F -> G  cost 3
~~~

Heuristic:

| State | h | Optimal remaining cost |
| --- | ---: | ---: |
| S | 0 | 3 |
| A | 0 | 101 |
| B | 1 | 21 |
| C | 2 | 2 |
| D | 0 | 100 |
| E | 1 | 20 |
| F | 1 | 1 |
| G | 0 | 0 |

All h values are lower bounds. Every edge u→v also satisfies h(u)≤cost(u,v)+h(v), so **h is admissible and consistent**.

**Width 1:** first level keeps only A (h=0), pruning B, C; continues D→G, returning **cost 102**.

**Width 2:** first level keeps A, B and **prunes C even though C lies on the optimal path**. Next keeps D, E; final level generates G(g=102) and G(g=22). Picks the cheaper goal in the beam, returning **cost 22**.

**Width 3:** keeps A, B, C then D, E, F; three paths reach G with costs 102, 22, 3. Picks branch C→F, returning **cost 3**. Dijkstra on this graph confirms optimum=3.

| Width | Returned path | Cost | Gap from optimum 3 |
| ---: | --- | ---: | ---: |
| 1 | S,A,D,G | 102 | 99 |
| 2 | S,B,E,G | 22 | 19 |
| 3 | S,C,F,G | 3 | 0 |

Key point: **width 2 prunes C even though C's heuristic is completely admissible and consistent**. One cannot apply A*'s optimality proof merely because beam search uses the same kind of heuristic.

## 7. Example 3: increasing width yields a more expensive result

Do not infer cost(W+1)≤cost(W) from the table above. A policy **stopping at the first level containing a goal** can cause a wider beam to hit a shallow yet expensive goal.

~~~text
S -> A : 1
S -> B : 1
A -> X : 1
X -> G : 1
B -> G : 100

h(S)=0, h(A)=0, h(B)=1
h(X)=0, h(G)=0
~~~

**Width 1:** B is pruned at level 1. Beam follows S→A→X→G, total **cost 3** at depth 3.

**Width 2:** both A and B are retained. Level 2 contains X(g=2) and G(g=101); the solver sees a goal at that level and returns **S→B→G, cost 101**, before going deeper from X.

~~~text
W=1: S -> A -> X -> G, cost 3, depth 3
W=2: S -> B -> G,    cost 101, depth 2
~~~

Dijkstra optimum=3. The outcome does not contradict the beam policy: it prefers a goal **at a shallower level**, not minimum global cost.

An experimental harness can run multiple W values and store the **incumbent** as the cheapest answer seen. The incumbent's cost then never increases across runs, yet that is a property of the **selector across multiple runs**, not of a single beam search run.

## 8. Completeness: when can it be restored?

Beam search is generally **incomplete** when:

- Branches leading to the goal are pruned early.
- Dmax is shorter than every path to the goal.
- Dedup or cycle policy wrongly drops states/hypotheses.
- A goal is generated yet pruned before the goal-checking step.

**Sufficient condition:** on a finite graph, if Dmax is large enough to cover a simple path to the goal, all transitions are generated completely, and W is large enough **not to prune needed simple paths**, level-by-level search reaches the goal if reachable.

With N finite states, if reachable, a simple path from start to goal has at most N−1 edges. Dmax≥N−1 is deep enough for reachability **provided no invalid pruning occurs**.

Yet the number of simple paths can be huge; the width needed to avoid pruning may exceed resource limits. **No fixed small W guarantees completeness across arbitrary graphs.**

NO_SOLUTION from beam search does not equal PROVED_UNREACHABLE. Proving unsolvability requires an exhaustive search or a separate proof.

## 9. Optimality and approximation ratio

Beam search finding a goal can still return a cost far above the optimum because the optimal branch was pruned. In Section 6, width 1 returned 102 while the optimum was 3.

Replace D→G's cost of 100 with a huge number M, while branch S→C→F→G still costs 3. Width 1 still picks A then D, returning M+2, so:

~~~text
beamCost / optimalCost = (M+2)/3
~~~

This ratio grows arbitrarily with M. There is **no fixed finite approximation factor based solely on W** for beam scoring by h in the example.

### Does a sufficiently large width optimize weighted cost?

**Not necessarily.** If keeping all paths while still **stopping at the first goal by level**, the algorithm favors step count. Section 7 has a depth-2 goal of cost 101 and a depth-3 goal of cost 3. Even with no pruning, stopping at depth 2 returns cost 101.

If guaranteed minimum non-negative weighted cost is needed, use **Dijkstra** or **A\*** under proper conditions rather than just increasing W. When all edges share the same positive cost, no pruning plus stopping at the first level-wise goal equates fewest steps with lowest cost.

## 10. Comparing algorithms

| Algorithm | Frontier | Typical guarantees |
| --- | --- | --- |
| BFS | Queue, explores states by depth | Complete on finite graphs; fewest edges |
| DFS | Stack, goes deep | No guarantee on fewest steps or cost |
| Greedy best-first | **Global** priority queue by h | Can return to queued nodes; not cost-optimal |
| Dijkstra | Global priority queue by g | Cost-optimal if all edges are non-negative |
| A* | Global priority queue by g+h | Optimal under heuristic, update, and stop conditions |
| Beam search | Keeps top-W **per level**, prunes the rest | Not complete/optimal in general |

**Beam width 1 is not equivalent to standard greedy best-first search.** Greedy best-first keeps a global queue, so after expanding A into a dead end, it can return to B still sitting in the queue. Beam width 1 prunes B immediately at level 1 and never recovers it.

**Beam scoring by g+h does not automatically become A\*.** A* must retain unexpanded nodes needed for its lower-bound proof. Arbitrary truncation by W destroys that condition.

## 11. Cycles, duplicate states, and beam diversity

Graphs can contain A→B→A. If each level keeps expanding paths unchecked, beam search can cycle around until Dmax.

Policies include:

- **Path-cycle check:** forbid generating a state already appearing in the **same path's** parent chain.
- **Global dominance:** with complete states and non-negative costs, drop paths dominated by another path reaching the same state.
- **Per-layer dedup:** merge nodes with the same state/depth when justified.
- **No dedup:** keep each hypothesis separate—easy to observe behavior, though consumes slots when many paths coincide.

The Java code uses a path-cycle check and **no cross-path dedup**. Thus G(g=22) and G(g=102) can coexist in width 2 at the final level.

Never merge two states at the same position when they differ in keys, resources, or future-affecting factors. If a problem forbids repeating vertices on a path, the visited set can affect action validity and must be handled separately before applying dominance.

### Diversity

Top-W hypotheses can be nearly identical, filling all beam slots. Techniques like diversity penalties, quotas by initial action, capping children per parent, or stochastic selection can help explore different branches on some datasets, yet **create no general completeness/optimality guarantees**.

## 12. Complexity and memory

Let W be beam width, b be max children per node, and D be depth limit.

Each level generates at most Wb candidates; sorting all of them gives:

~~~text
Time per layer = O(W*b*log(W*b))
Time D layers  = O(D*W*b*log(W*b))
~~~

This upper bound assumes O(1) score computation and no ancestor-path scanning.

The **frontier** holds only O(W) nodes, yet **candidates** can take O(Wb) temporary memory. Parent chains for reconstruction can retain O(WD) ancestor nodes, and logging all layers also takes O(WD). Hence total implementation memory is not simply O(W).

In the Java demo, `onPath` scans the parent chain in O(D) per candidate. Total time is bounded by:

~~~text
O(D * W * b * (D + log(W*b)))
~~~

Memory per nodes/entries for candidates, ancestor chains, and trace is:

~~~text
O(W*b + W*D)
~~~

If states are large or scoring uses an expensive ML model, add that cost accordingly. When Wb is huge, streaming top-W via a size-W heap reduces temporary candidate memory, provided comparator and goal policy are preserved.

## 13. Java 17 – beam search and Dijkstra cross-check

Standalone Java 17 program:

- Directed graph with non-negative edge costs.
- Beam score=h(state), smaller is better; tie-breaks by g, state name, serial.
- Parent chain to reconstruct paths and prevent state repetition along the same path.
- Selects top-W across **all candidates of the level**.
- Checks goal in the retained beam; if multiple goals exist, takes lowest g.
- Records per-level trace, expanded/generated/pruned.
- Independent Dijkstra computes the optimum for reference.
- Tests the three counterexample graphs, start==goal, and invalid inputs.

Save with exact name **BeamSearchGuaranteesDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.PriorityQueue;

public class BeamSearchGuaranteesDemo {

    record Arc(String to, long cost) {}

    record Node(String state, long g, Node parent, long serial) {}

    record CostEntry(String state, long g) {}

    record Result(
            boolean found, long cost, List<String> path,
            List<List<String>> layers,
            int expanded, int generated, int pruned) {}

    static final class Problem {
        final String start;
        final String goal;
        final Map<String, List<Arc>> adj = new HashMap<>();
        final Map<String, Long> heuristic = new HashMap<>();

        Problem(String start, String goal) {
            if (start == null || goal == null) {
                throw new IllegalArgumentException(
                        "terminals must be nonnull");
            }
            this.start = start;
            this.goal = goal;
        }

        Problem h(String state, long value) {
            if (state == null || value < 0) {
                throw new IllegalArgumentException(
                        "heuristic must be nonnegative");
            }
            heuristic.put(state, value);
            adj.computeIfAbsent(state,
                    ignored -> new ArrayList<>());
            return this;
        }

        Problem edge(String from, String to, long cost) {
            if (from == null || to == null) {
                throw new IllegalArgumentException(
                        "invalid endpoint");
            }
            if (cost < 0) {
                throw new IllegalArgumentException(
                        "edge cost must be nonnegative");
            }
            adj.computeIfAbsent(from,
                    ignored -> new ArrayList<>())
                    .add(new Arc(to, cost));
            adj.computeIfAbsent(to,
                    ignored -> new ArrayList<>());
            return this;
        }

        long h(String state) {
            Long result = heuristic.get(state);
            if (result == null) {
                throw new IllegalArgumentException(
                        "missing heuristic for " + state);
            }
            return result;
        }

        List<Arc> neighbors(String state) {
            return adj.getOrDefault(state, List.of());
        }
    }

    private static boolean onPath(Node node, String state) {
        for (Node p = node; p != null; p = p.parent()) {
            if (p.state().equals(state)) {
                return true;
            }
        }
        return false;
    }

    private static List<String> path(Node node) {
        List<String> reversed = new ArrayList<>();
        for (Node p = node; p != null; p = p.parent()) {
            reversed.add(p.state());
        }
        java.util.Collections.reverse(reversed);
        return List.copyOf(reversed);
    }

    private static List<String> snapshot(List<Node> beam) {
        List<String> output = new ArrayList<>();
        for (Node n : beam) {
            output.add(n.state() + "(g=" + n.g() + ")");
        }
        return List.copyOf(output);
    }

    static Result beamSearch(
            Problem graph, int width, int maxDepth) {
        if (width <= 0) {
            throw new IllegalArgumentException(
                    "width must be positive");
        }
        if (maxDepth < 0) {
            throw new IllegalArgumentException(
                    "maxDepth must be nonnegative");
        }

        graph.h(graph.start);
        long serial = 0;
        List<Node> beam = new ArrayList<>();
        beam.add(new Node(graph.start, 0, null, serial++));

        List<List<String>> layers = new ArrayList<>();
        int expanded = 0, generated = 0, pruned = 0;

        Comparator<Node> order = Comparator
                .comparingLong(
                        (Node n) -> graph.h(n.state()))
                .thenComparingLong(Node::g)
                .thenComparing(Node::state)
                .thenComparingLong(Node::serial);

        for (int depth = 0; depth <= maxDepth; depth++) {
            layers.add(snapshot(beam));

            Node chosenGoal = null;
            for (Node n : beam) {
                if (n.state().equals(graph.goal)
                        && (chosenGoal == null
                        || n.g() < chosenGoal.g())) {
                    chosenGoal = n;
                }
            }

            if (chosenGoal != null) {
                return new Result(
                        true, chosenGoal.g(), path(chosenGoal),
                        List.copyOf(layers),
                        expanded, generated, pruned);
            }

            if (depth == maxDepth) {
                break;
            }

            List<Node> candidates = new ArrayList<>();
            for (Node current : beam) {
                expanded++;
                for (Arc arc : graph.neighbors(current.state())) {
                    if (onPath(current, arc.to())) {
                        continue;
                    }
                    long nextG = Math.addExact(
                            current.g(), arc.cost());
                    candidates.add(new Node(
                            arc.to(), nextG, current, serial++));
                }
            }

            generated += candidates.size();
            if (candidates.isEmpty()) {
                break;
            }

            candidates.sort(order);
            int keep = Math.min(width, candidates.size());
            pruned += candidates.size() - keep;
            beam = new ArrayList<>(
                    candidates.subList(0, keep));
        }

        return new Result(
                false, -1L, List.of(), List.copyOf(layers),
                expanded, generated, pruned);
    }

    // Independent optimum reference with nonnegative costs.
    static long dijkstraCost(Problem graph) {
        Map<String, Long> dist = new HashMap<>();
        PriorityQueue<CostEntry> pq = new PriorityQueue<>(
                Comparator.comparingLong(CostEntry::g)
                        .thenComparing(CostEntry::state));

        dist.put(graph.start, 0L);
        pq.add(new CostEntry(graph.start, 0L));

        while (!pq.isEmpty()) {
            CostEntry item = pq.poll();
            Long best = dist.get(item.state());
            if (best == null || best.longValue() != item.g()) {
                continue;
            }
            if (item.state().equals(graph.goal)) {
                return item.g();
            }

            for (Arc arc : graph.neighbors(item.state())) {
                long nextG = Math.addExact(
                        item.g(), arc.cost());
                Long old = dist.get(arc.to());
                if (old == null || nextG < old) {
                    dist.put(arc.to(), nextG);
                    pq.add(new CostEntry(arc.to(), nextG));
                }
            }
        }

        return -1L;
    }

    static Problem deadEnd() {
        return new Problem("S", "G")
                .h("S", 0).h("A", 0).h("B", 1)
                .h("X", 0).h("G", 0)
                .edge("S", "A", 1)
                .edge("S", "B", 1)
                .edge("A", "X", 1)
                .edge("B", "G", 1);
    }

    static Problem weighted() {
        return new Problem("S", "G")
                .h("S", 0).h("A", 0).h("B", 1)
                .h("C", 2).h("D", 0).h("E", 1)
                .h("F", 1).h("G", 0)
                .edge("S", "A", 1)
                .edge("S", "B", 1)
                .edge("S", "C", 1)
                .edge("A", "D", 1)
                .edge("B", "E", 1)
                .edge("C", "F", 1)
                .edge("D", "G", 100)
                .edge("E", "G", 20)
                .edge("F", "G", 1);
    }

    static Problem nonMonotonic() {
        return new Problem("S", "G")
                .h("S", 0).h("A", 0).h("B", 1)
                .h("X", 0).h("G", 0)
                .edge("S", "A", 1)
                .edge("S", "B", 1)
                .edge("A", "X", 1)
                .edge("X", "G", 1)
                .edge("B", "G", 100);
    }

    static String show(Result r) {
        return r.found()
                ? "path " + r.path() + ", cost " + r.cost()
                : "NO_SOLUTION";
    }

    public static void main(String[] args) {
        Problem dead = deadEnd();
        System.out.println("dead-end optimum = "
                + dijkstraCost(dead));
        System.out.println("dead-end W=1: "
                + show(beamSearch(dead, 1, 6)));
        System.out.println("dead-end W=2: "
                + show(beamSearch(dead, 2, 6)));

        Problem weighted = weighted();
        System.out.println("weighted optimum = "
                + dijkstraCost(weighted));
        for (int w = 1; w <= 3; w++) {
            System.out.println("weighted W=" + w + ": "
                    + show(beamSearch(weighted, w, 6)));
        }

        Result trace = beamSearch(weighted, 2, 6);
        for (int i = 0; i < trace.layers().size(); i++) {
            System.out.println("weighted W=2 layer " + i
                    + " = " + trace.layers().get(i));
        }
        System.out.println("weighted W=2 stats = "
                + "expanded " + trace.expanded()
                + ", generated " + trace.generated()
                + ", pruned " + trace.pruned());

        Problem counter = nonMonotonic();
        System.out.println("non-monotonic optimum = "
                + dijkstraCost(counter));
        System.out.println("non-monotonic W=1: "
                + show(beamSearch(counter, 1, 6)));
        System.out.println("non-monotonic W=2: "
                + show(beamSearch(counter, 2, 6)));

        Problem single = new Problem("S", "S").h("S", 0);
        System.out.println("start-is-goal: "
                + show(beamSearch(single, 1, 0)));

        try {
            beamSearch(dead, 0, 6);
        } catch (IllegalArgumentException e) {
            System.out.println("invalid width: " + e.getMessage());
        }
        try {
            beamSearch(dead, 2, -1);
        } catch (IllegalArgumentException e) {
            System.out.println("invalid depth: " + e.getMessage());
        }
        try {
            new Problem("S", "G").edge("S", "G", -1);
        } catch (IllegalArgumentException e) {
            System.out.println("invalid cost: " + e.getMessage());
        }
    }
}
~~~

Compile and run on JDK 17:

~~~bash
javac BeamSearchGuaranteesDemo.java
java BeamSearchGuaranteesDemo
~~~

**Exact stdout:**

~~~text
dead-end optimum = 2
dead-end W=1: NO_SOLUTION
dead-end W=2: path [S, B, G], cost 2
weighted optimum = 3
weighted W=1: path [S, A, D, G], cost 102
weighted W=2: path [S, B, E, G], cost 22
weighted W=3: path [S, C, F, G], cost 3
weighted W=2 layer 0 = [S(g=0)]
weighted W=2 layer 1 = [A(g=1), B(g=1)]
weighted W=2 layer 2 = [D(g=2), E(g=2)]
weighted W=2 layer 3 = [G(g=22), G(g=102)]
weighted W=2 stats = expanded 5, generated 7, pruned 1
non-monotonic optimum = 3
non-monotonic W=1: path [S, A, X, G], cost 3
non-monotonic W=2: path [S, B, G], cost 101
start-is-goal: path [S], cost 0
invalid width: width must be positive
invalid depth: maxDepth must be nonnegative
invalid cost: edge cost must be nonnegative
~~~

### Explaining the trace

In weighted width 2: S generates A, B, C, retains A, B and prunes 1. These two nodes generate D, E. Next D, E generate two hypotheses at state G with g=102 and g=22. Total expanded=1+2+2=5, generated=3+2+2=7, pruned=1.

The code does not merge the two G nodes because they have different parent chains. Dedup/dominance can be added if proven valid. MaxDepth 6 suffices for the examples; start already equal to goal with maxDepth 0 returns [S] cost 0. Negative costs are rejected for the Dijkstra oracle, and Math.addExact detects long overflow.

## 14. Invariants and what can be proven

**Width:** the initial beam has one node; after each level only min(W,candidates.size) are kept, so beam size never exceeds W.

**Validity:** the initial node is start; each child extends a valid transition from its parent; the parent chain forms a valid path. When found=true, the final state is goal.

**Total cost:** initial g equals 0; each child adds edge cost to parent's g using Math.addExact. By induction, g matches the path's total cost.

**Top-W:** the solver sorts all candidates of the level using the same h, g, state, serial comparator and keeps the first W. This is top-W **among nodes generated from the previous level's beam**, not top-W among all possible paths in the graph.

**No optimality/completeness guarantee:** the three counterexamples respectively refute completeness, optimality, and cost monotonicity with width. One valid counterexample suffices to refute each universal claim.

## 15. Beam search for token sequence generation

A hypothesis can be a token prefix. Each step generates new tokens, adds probability scores, and keeps the top-W highest-scoring prefixes. With negative log probability:

~~~text
logP(sequence) = sum log P(token_i | prefix_i)
negLogP(sequence) = -logP(sequence)
~~~

Smaller `negLogP` means higher model probability. However, total logprob depends on length, so comparing completed sequences of different lengths may require length normalization and explicit stopping rules.

Handle **EOS (end-of-sequence)** deliberately: finished hypotheses can move into a completed pool rather than competing against unfinished hypotheses. Forgetting completed sequences can lose strong outputs.

Hypothetical full-sequence probabilities:

~~~text
P("A EOS")   = 0.30
P("B C EOS") = 0.35
P("B D EOS") = 0.10
~~~

"B C EOS" has the highest probability among the three, yet a small beam width may prune prefix B early when other prefixes score better at earlier levels. That is a search error caused by pruning.

**High model probability does not equal high linguistic quality.** Increasing W does not guarantee better human-judged outputs, even though it usually improves the search for higher-scoring hypotheses.

## 16. Measuring quality and choosing W

A beam experiment must report W, Dmax, score, tie-break, goal policy, dedup, cycle policy, and budget. Changing multiple parameters at once makes it hard to tell what caused the output to change.

Metrics:

- **Success rate:** fraction of cases finding a goal.
- **Absolute gap:** beamCost−optimalCost on problems with exact solutions.
- **Relative gap:** (beamCost−optimalCost)/optimalCost when optimalCost>0.
- **Expanded/generated/pruned:** counts of processed, generated, and discarded nodes.
- **Peak memory and runtime:** including pre-pruning candidates.
- **Diversity:** dissimilarity among retained hypotheses.

If optimum=0, do not compute relative gap by dividing by 0; use absolute gap or another metric. If beam returns NO_SOLUTION while Dijkstra finds a goal, record it as a **false negative under the beam budget**, never calling the graph unsolvable.

Try W=1, 2, 4, 8, ... on the same dataset while holding other policies fixed. Pick W based on CPU/RAM cost and empirical success rate. Never claim a universal small W works for all graphs.

## 17. Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Keeping W children per parent | Beam can grow to W² | Select global top-W per level |
| Confusing h with g | Reports wrong optimal cost | Track true cost separately |
| Thinking admissible h makes beam optimal | Prunes optimal paths | Distinguish from A* |
| Stopping at first level-wise goal and calling it min weighted cost | May return expensive paths | Use Dijkstra/A* when exactness needed |
| Calling beam width 1 standard greedy best-first | Confuses frontier | Greedy best-first uses a global queue |
| Not specifying goal policy | Can drop newly generated goals | Specify before/after pruning |
| Ignoring cycles | Wastes slots on cyclic paths | Path check / dedup |
| Deduplicating states missing keys/resources | Drops valid branches | Full Markov state |
| Treating NO_SOLUTION as unsolvable | Misstates completeness | Report budget limit clearly |
| Assuming increasing W always lowers cost | Counterexamples show otherwise | Measure and keep incumbent |
| Counting memory as only O(W) | Misses Wb candidates, WD parents | Account fully |
| Omitting tie-breaking | Unreproducible results | Deterministic comparator |
| Using negative costs with Dijkstra | Oracle fails | Enforce non-negativity |
| Not checking overflow | g wraps around | Math.addExact / BigInteger |
| Omitting completed pool in sequence generation | Can lose finished outputs | Handle EOS |
| Comparing raw logprobs across different lengths arbitrarily | Length bias | Normalization rule |
| Not testing individual steps in path | Path may be invalid | Recompute transitions and costs |

## 18. Independent verification

When found=true, the path must start at start and end at goal; every consecutive pair of states must be a valid transition; total cost must equal Result.cost; path length cannot exceed Dmax, and states must not repeat if cycle checking is enabled.

At each level, verify `beam.size≤W`, selected nodes are top-W per the comparator, and `pruned=candidateCount−selectedCount`. For tie-breaking, use h, then g, then state name, then serial exactly as coded.

| Test | Width | Result |
| --- | ---: | --- |
| Dead-end graph | 1 | NO_SOLUTION |
| Dead-end graph | 2 | S,B,G cost 2 |
| Three branches | 1 | cost 102 |
| Three branches | 2 | cost 22 |
| Three branches | 3 | cost 3 |
| Non-monotonic graph | 1 | cost 3 |
| Non-monotonic graph | 2 | cost 101 |
| Start==goal, Dmax 0 | 1 | [S] cost 0 |
| Width 0 | Any | IllegalArgumentException |
| Negative Dmax | Any | IllegalArgumentException |
| Negative cost | Any | IllegalArgumentException |

### Using an exact oracle

Dijkstra on non-negative graphs gives optima 2, 3, 3 on the three examples. On small graphs, DFS can enumerate all simple paths to verify reachability and costs. If beam finds a goal, its cost cannot be smaller than the optimum; if beam fails when the optimum is finite, that is a budget/pruning failure.

### Generating random graphs

Generate small DAGs V≤8 with edges from smaller ID to larger ID, non-negative costs, arbitrary h. Check:

1. Beam's path is always valid with exact cost.
2. Levels never exceed W.
3. Beam can fail even when Dijkstra finds a goal.
4. When W is large enough not to prune any simple path and Dmax≥V−1, a goal is found if reachable.
5. When all edges cost 1, no pruning occurs, and stopping level-by-level, the first goal gives fewest steps.
6. **Do not** assert cost(W+1)≤cost(W) in all cases.

For heuristics claimed to be admissible, compare h against true shortest remaining cost; for consistent, check h(u)≤cost(u,v)+h(v). The Java program uses h for sorting without proving those properties via the API.

## 19. Exercises

1. Define beam width, state, node hypothesis, heuristic, and goal policy.
2. Draw a tree with branching factor 3 and illustrate top-W with W=2.
3. Trace width 1 on the dead-end graph and identify the pruned branch.
4. Trace width 2 on the same graph and explain why G is found.
5. Compute costs 102, 22, 3 of the three paths in the second graph.
6. Check h in the second graph for admissibility and consistency on every edge.
7. Explain why width 2 prunes the optimal path through C.
8. Change the comparator from h to g+h; try finding an example where beam search is still suboptimal.
9. Trace the non-monotonic graph to see W increase while cost also increases.
10. Switch goal checking to before pruning; compare with the original code.
11. Implement a completed-goal pool and retain the best incumbent.
12. Add path-cycle checking for a graph containing a 2-vertex cycle.
13. Add per-state/depth deduplication and prove when it is valid.
14. Compare width 1 with greedy best-first using a global priority queue.
15. Implement a top-W heap to reduce temporary candidate memory.
16. Compare beam and BFS when all edges cost 1 and W is large enough not to prune.
17. Generate 100 small graphs and use Dijkstra as an oracle.
18. Measure success rate, cost gap, and expanded count as W grows.
19. Design a beam decoder with negative logprob and an EOS token.
20. Test length normalization for sequences of varying lengths.
21. Construct a graph with many h=0 branches that are all dead ends.
22. Prove the valid-path and g-equals-total-cost invariants.
23. Explain why no general approximation ratio holds when M increases.
24. Describe when to switch to Dijkstra/A* instead of beam search.

## 20. Summary

Before using beam search, check: does the state carry enough information? What are W, Dmax, and score? Was top-W selected from **all candidates of the level**? Are goal policy, tie-breaking, cycle/dedup, and Wb/WD memory bounds specified? Do you recognize that NO_SOLUTION does not prove unsolvability and found=true does not prove optimality? Did you validate returned paths and cross-check against an exact oracle on small cases?

**Conclusion:** beam search keeps at most the top W candidates at each level to trade solution quality for resource bounds. It is useful in large state spaces yet **is not complete, not optimal, and has no universal approximation ratio** in general. Admissible/consistent heuristics do not recover pruned branches. Three core counterexamples show beam search can **miss the goal**, **return a cost far above the optimum**, and **return a worse cost as W increases** due to its stopping condition. State all policies explicitly and benchmark against exact oracles whenever possible.
