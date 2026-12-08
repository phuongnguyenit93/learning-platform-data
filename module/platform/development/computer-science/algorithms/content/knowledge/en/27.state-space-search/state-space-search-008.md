# State Reopening and Termination Conditions of A*

> **Topic:** Computer Science Algorithms → **State-Space Search**.  
> **Lesson:** When must **A\*** **reopen a closed state**? When can it **terminate** while still guaranteeing an optimal path? Distinguish **admissible** from **consistent** heuristics, handle priority queues with **stale entries**, and verify with Java 17 examples.

## 1. The A* model and four concepts to separate

Given a directed state graph `G=(V,E)`, start state s, a goal state t, and **non-negative** edge costs `c(u,v)≥0`, we want a path s→t of **minimum total cost**; if no path exists, report not found.

A* uses:

- `g(v)`: **smallest known cost** of an actual path from s to v. This value **can decrease** when a better path is discovered.
- `h(v)`: estimated remaining cost from v to t; this is heuristic knowledge, not traveled distance.
- `f(v)=g(v)+h(v)`: priority in the `OPEN` queue.
- `parent(v)`: predecessor creating the path achieving current `g(v)`, used for solution reconstruction.

`OPEN` is a priority queue extracting the **smallest f**. `CLOSED` is the set of states already **popped and expanded** at their currently known g.

**Four non-synonymous verbs:**

1. **Generate/discover:** first seeing a state when inspecting an edge from an expanding vertex.
2. **Relax/update:** finding `candidate=g(u)+c(u,v)` strictly smaller than stored g(v) and updating g(v), parent(v).
3. **Pop/extract-min:** extracting an entry with minimum priority from OPEN, **after skipping stale entries**.
4. **Expand/close:** scanning outgoing edges from a validly popped state and marking the state as processed at that g.

**Reopen** means a vertex already in CLOSED has a cheaper path discovered: `candidate < bestG[v]`; then clear its CLOSED flag and re-insert v into OPEN.

**Stale entry** is a priority queue record holding an outdated `g` different from `bestG[v]`, or a duplicate record for a vertex already closed at the same g. Stale entries **must never be expanded** or used to trigger termination.

### 1.1. Why not use a simple `visited` flag?

A state having been "seen" **does not mean** the cheapest path to it has been found. Even with an inconsistent heuristic, a state **already popped and closed** can still be reached with a better g. Conflating both into a single `visited` flag and rejecting all new paths is a common bug.

### 1.2. A* when `h=0`

If h(v)=0 across all V, then f=g, and the search order matches **Dijkstra** provided edge costs are non-negative. The first time a state is validly popped, it has already achieved optimal g, so **no reopening is needed**. Still, **stale PQ entries** must be skipped if implemented by pushing new entries rather than decrease-key.

### 1.3. Assumptions behind the optimality guarantee

In this lesson, theorems apply to finite state graphs, **non-negative** edge costs, static state-dependent h, **`h(t)=0`**, non-negative h, and searches not arbitrarily halted by time or memory caps. Cost-0 edges are **valid**; negative edges fall outside the standard Dijkstra/A* proof model here.

If those conditions change (weighted heuristic, dynamic states, changing or negative edge costs, beam/approximate search), correctness must be re-proven for the new setting.

## 2. Admissible and consistent heuristics

Let `d*(v,t)` be the shortest-path cost from v to t, and ∞ if unreachable.

### 2.1. Admissible — never overestimating

A heuristic is **admissible** if:

`0 ≤ h(v) ≤ d*(v,t)` for all states with a path to t, and `h(t)=0`.

This states h is a **lower bound** on the true remaining cost. If g(v) is the cost of a real s→v path, then `g(v)+h(v)` is a lower bound on any solution completing that path to t.

It does **not** follow that h obeys the triangle inequality on every edge. Hence f can **decrease** after a step.

### 2.2. Consistent — consistent across adjacent states

A heuristic is **consistent** if on **every directed edge** u→v:

`h(u) ≤ c(u,v) + h(v)`,

along with `h(t)=0`.

Moving along a path with accumulated cost g, we have:

`g(u)+h(u) ≤ g(u)+c(u,v)+h(v)`.

Thus **f never decreases along edge expansion** when extending the same path. This property proves: **the first valid pop of a state has optimal g**.

With non-negative edges and h(t)=0, **consistent ⇒ admissible**: sum the edge inequalities along a shortest path to t. Yet **admissible does not imply consistent**.

### 2.3. Decision table

| Condition on h | CLOSED locked permanently? | Can stop on valid goal pop? |
|---|---|---|
| h=0 | Yes | Yes |
| h **consistent** | Yes | Yes |
| h **admissible yet inconsistent** | **Not guaranteed**; requires reopen | Yes, **if reopened properly** |
| h can **overestimate** | Reopening cannot rescue guarantee | Popped goal may be **suboptimal** |

The "goal pop" condition always assumes `h(goal)=0` and non-negative edge weights. Every optimality claim also relies on not pruning needed states.

## 3. Complete counterexample: admissible yet inconsistent

Consider four states `S` (start), `A`, `B`, `G` (goal):

```text
             3                2
        S --------> A --------------> G
         \          ^
          \ 1       | 1
           v        |
            B ------+
```

Directed edges:

| Edge | Cost |
|---|---:|
| S→A | 3 |
| S→B | 1 |
| B→A | 1 |
| A→G | 2 |

True remaining costs:

| v | `d*(v,G)` |
|---|---:|
| S | 4 |
| A | 2 |
| B | 3 |
| G | 0 |

The optimal path is `S→B→A→G` with total **4**. Path `S→A→G` has total **5**.

Choose heuristic:

`h(S)=3`, `h(A)=0`, `h(B)=3`, `h(G)=0`.

Every value does not exceed true cost, so the heuristic is **admissible**.

Yet edge B→A of cost 1 violates consistency:

`h(B)=3 > c(B,A)+h(A)=1+0=1`.

The heuristic is **inconsistent**.

### 3.1. Running A* with reopening

Initially `S(g=0,h=3,f=3)`. Expanding S generates:

- `A(g=3,h=0,f=3)`.
- `B(g=1,h=3,f=4)`.

A is popped before B because f(A)=3 < f(B)=4. Expanding A generates G(g=5,f=5), then closes A at g=3.

B is popped next. Across B→A, the new cost is:

`g(B)+c(B,A)=1+1=2 < g(A)=3`.

A is already closed, yet the new path is better. **Reopen A**:

- `g(A)=2`.
- `parent(A)=B`.
- `closed[A]=false`.
- Push entry A(g=2,f=2) into OPEN.

A is popped and expanded **a second time**, updating G from g=5 down to **g=4**. Goal G is validly popped with f=g=4, returning `S→B→A→G`.

| Expand turn | State | g | f | Event |
|---:|---|---:|---:|---|
| 1 | S | 0 | 3 | Generate A and B |
| 2 | A | 3 | 3 | Generate G(g=5), close A |
| 3 | B | 1 | 4 | Improve A from g=3 to g=2, **reopen** |
| 4 | A | 2 | 2 | Improve G from g=5 to g=4 |
| 5 | G | 4 | 4 | Valid goal pop, stop optimally |

Note that **f decreases** from f(B)=4 down to f(A)=2 after step B→A. This is precisely the behavior an inconsistent heuristic permits.

### 3.2. Forbidding reopening returns the wrong cost

If A is locked permanently after being expanded at g=3, B discovers the cost-2 path to A yet skips it because A is closed. The algorithm eventually pops G(g=5), returning `S→A→G`, **cost 5**.

This is not a failure of **admissibility**; the mistake is applying a CLOSED rule that is safe only when the heuristic is **consistent**.

### 3.3. Replacing h with a consistent heuristic

Choose:

`h(S)=4`, `h(A)=2`, `h(B)=3`, `h(G)=0`.

This is the true remaining shortest cost. Check:

- S→A: 4≤3+2.
- S→B: 4≤1+3.
- B→A: 3≤1+2.
- A→G: 2≤2+0.

All satisfy consistency. A* reaches cost 4 with **no reopening**.

### 3.4. Admissible does not mean optimal if closing is wrong

When implementing graph-search A*, the statement "if h is admissible, A* is always optimal" must be paired with **how duplicate states are handled**. A no-reopen version on graphs with inconsistent h carries **no** such guarantee. Only a version allowing g improvement and state reopening maintains the standard graph-search optimality guarantee.

## 4. Reopening rules and lazy priority queues

A* should keep three distinct structures:

- `bestG[state]`: best path cost discovered so far.
- `closed[state]`: whether state has already been expanded at its current g.
- `OPEN`: priority queue holding `(state,gSnapshot,fSnapshot)` entries.

### 4.1. Correct relaxation pseudocode

```text
tentative = bestG[u] + cost(u,v)

if v not yet seen OR tentative < bestG[v]:
    bestG[v] = tentative
    parent[v] = u

    if closed[v]:
        closed[v] = false             // REOPEN.

    OPEN.push(v, tentative, tentative + h[v])
```

**Improve only on strict inequality**. With cost-0 edges and cost-0 cycles, using `<=` and pushing repeatedly can loop infinitely or generate excessive redundant entries.

### 4.2. Correct pop pseudocode

```text
while OPEN not empty:
    entry = OPEN.popMinF()
    u = entry.state

    if entry.gSnapshot != bestG[u] OR closed[u]:
        continue                      // Skip stale entry.

    closed[u] = true
    if u == goal:
        return bestG[u], reconstruct(parent)

    for each edge u->v:
        relax(u,v)
```

Check **staleness before** checking goal. Otherwise an outdated goal entry could be treated as the final answer after the goal has already received a better g.

### 4.3. Why does Java PriorityQueue often contain duplicates?

In Java, `PriorityQueue` lacks a convenient decrease-key operation keyed by state. When a cheaper new g is found for v, the standard technique is to **push a new entry** and leave the old entry in the heap. On pop, compare the snapshot against current bestG.

Stale entries **do not necessarily mean reopening**. When a state is still in OPEN and receives a better g, its old entry becomes stale even though it was **never closed**.

### 4.4. Parent must be updated together with g

If `bestG[A]` changes from 3 to 2 via B, `parent[A]` must change from S to B. Updating only g can cause the program to report cost 4 while printing path `S→A→G` which actually costs 5.

### 4.5. State must be a complete key

When applying A* to robots or puzzles, the state key must include all information affecting future actions: position, keys, fuel, switch states, turn, etc. Two states at the same coordinate with different keys **must not be merged** into the same CLOSED entry if valid moves differ.

## 5. How to terminate A* properly?

There are two distinct moments when handling goal t:

- **Goal generated:** a path to t was just found and t was pushed onto OPEN.
- **Goal popped:** t is extracted from OPEN via a **valid** entry currently holding minimum f.

### 5.1. Standard stopping rule

With **admissible** h, h(t)=0, non-negative edge costs, and proper relaxation and reopening when needed, you can **stop immediately when the goal is validly popped**. Its g(t) at that moment is the optimal cost.

If h is **consistent**, closed states never need reopening, yet you still must stop only when the goal is validly popped, not immediately on generation.

### 5.2. Counterexample to stopping on generation — even with h=0

Graph:

```text
S → G : 10
S → X :  1
X → G :  1
```

All h=0, hence admissible and consistent.

If edge S→G is examined first and we stop **as soon as the goal is seen**, the answer is **10**. Yet path `S→X→G` costs **2**.

The correct algorithm after expanding S holds in OPEN:

`X(g=1,f=1)` and `G(g=10,f=10)`.

X is popped first, finding a new path to G of cost 2. When entry G(g=2) is validly popped, the answer is **2**.

**Consistency does not make a goal-generation stopping rule safe.**

### 5.3. Optimality argument at goal pop time

Suppose goal t is validly popped with g=C; since h(t)=0, f(t)=C.

If an undiscovered optimal path existed with cost C*<C, along that path there must exist a state on the **OPEN frontier** holding the optimal prefix cost, or a state that improved and was **reopened**. Otherwise relaxations along the path would have already placed the goal with cost≤C* into OPEN.

For that frontier state x and admissible h:

`f(x)=g*(x)+h(x) ≤ g*(x)+d*(x,t) = C* < C`.

Yet OPEN extracts minimum f, so it cannot pop t with f=C before entry x with f<C. Contradiction. Thus **C is optimal**.

In this argument, **reopening** ensures a vertex previously closed at too high a g is not permanently excluded from the needed frontier.

### 5.4. Incumbent-based stopping condition

Instead of waiting to pop the goal, one can store `bestGoalCost` once **a complete path to the goal is found**. Let:

`LB = min { bestG(x)+h(x) : x is still a valid OPEN entry }`.

If **`bestGoalCost ≤ LB`**, the current goal solution already matches the lower bound of all unexplored solutions. With admissible h and complete reopening handling, search can stop and declare the **optimal cost**.

If no valid entries remain in OPEN, take `LB=∞`.

In the Section 3 example, when G is first seen at cost 5, OPEN still contains B with f=4:

`bestGoalCost=5`, `LB=4`, so search **must not stop**.

Note that stale and invalid closed entries must be filtered before measuring LB. If **enumerating all optimal paths** or secondary tie-breaking among equal-cost paths is required, equality may not suffice to collect all solutions.

### 5.5. Stopping when OPEN empties

If OPEN runs out of valid entries without ever finding the goal, **no path exists** from s to t in the modeled graph. Return `NOT_FOUND`, never `Long.MAX_VALUE` as if it were a real cost.

### 5.6. Timeouts and memory limits

Stopping after N expansions, on timeout, or via beam width can return **a candidate solution**, yet does not automatically prove optimality. Keep `FOUND_UNPROVEN` separate from `FOUND_OPTIMAL` in application APIs.

## 6. Inadmissible: reopening still cannot guarantee optimality

Returning to the four-state graph, choose:

`h(S)=0`, `h(A)=0`, `h(B)=10`, `h(G)=0`.

The true cost from B to G is 3, so `h(B)=10` **overestimates**; the heuristic is inadmissible.

After expanding S:

- A: `g=3,f=3`.
- B: `g=1,f=11`.

A is popped first, generating G(g=5,f=5). G's f=5 is smaller than B's f=11, so **the goal is popped with cost 5** even though the optimal path through B costs only 4.

Here even complete reopening **cannot rescue** the optimality proof, because h itself violated the lower bound.

**Weighted A\*** using `f_w=g+w·h` with w>1 can fall into the same situation: goal-pop order under f_w **does not prove exact optimality** by the standard admissible A* theorem. Approximation bounds, if any, rely on separate assumptions and analyses.

### 6.1. Geometric distance heuristics

Manhattan distance is generally admissible and consistent for 4-directional grids with step cost at least 1. However, if the graph has cost-0 teleports, very cheap shortcuts, or faster moves than Manhattan models, using that raw distance can **overestimate**. Do not assume a heuristic is safe just because it is familiar; verify it against **actual transition costs**.

## 7. Java 17 — A* supporting reopen and stale-entry skipping

The first program includes:

- Independent `bestG`, `reached`, and `closed`.
- `PriorityQueue` ordered by `f`, then `g`, state ID, serial.
- Recording `parent` immediately upon improving relaxation.
- Allowing **reopen** of a closed state if new g is smaller.
- Skipping **stale entries** before checking the goal.
- Option `allowReopen=false` **solely to demonstrate the bug** on inconsistent h.

Save as **AStarReopenStatesDemo.java**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;
import java.util.StringJoiner;

public class AStarReopenStatesDemo {
    record Edge(int to, long cost) {}
    record Item(int u, long g, long f, long sequence) {}
    record Result(boolean found, long cost, List<Integer> path,
                  int expanded, int reopened, int stale) {}

    static List<List<Edge>> makeGraph(int n) {
        List<List<Edge>> graph = new ArrayList<>();
        for (int i = 0; i < n; i++) graph.add(new ArrayList<>());
        return graph;
    }

    static void add(List<List<Edge>> graph, int u, int v, long cost) {
        if (u < 0 || u >= graph.size() || v < 0 || v >= graph.size()
                || cost < 0) {
            throw new IllegalArgumentException("Invalid edge");
        }
        graph.get(u).add(new Edge(v, cost));
    }

    static Result search(List<List<Edge>> graph, long[] h,
                         int start, int goal, boolean allowReopen) {
        int n = graph.size();
        if (n == 0 || h.length != n || start < 0 || start >= n
                || goal < 0 || goal >= n || h[goal] != 0) {
            throw new IllegalArgumentException("Invalid problem");
        }
        for (long value : h) {
            if (value < 0) throw new IllegalArgumentException("Negative h");
        }
        for (List<Edge> edges : graph) {
            for (Edge e : edges) {
                if (e.to() < 0 || e.to() >= n || e.cost() < 0) {
                    throw new IllegalArgumentException("Invalid edge");
                }
            }
        }

        PriorityQueue<Item> open = new PriorityQueue<>(
                Comparator.comparingLong(Item::f)
                        .thenComparingLong(Item::g)
                        .thenComparingInt(Item::u)
                        .thenComparingLong(Item::sequence));
        long[] bestG = new long[n];
        boolean[] reached = new boolean[n], closed = new boolean[n];
        int[] parent = new int[n];
        Arrays.fill(parent, -1);

        long sequence = 0L;
        reached[start] = true;
        bestG[start] = 0L;
        open.add(new Item(start, 0L, h[start], sequence++));

        int expanded = 0, reopened = 0, stale = 0;

        while (!open.isEmpty()) {
            Item current = open.poll();
            int u = current.u();

            if (!reached[u] || current.g() != bestG[u] || closed[u]) {
                stale++;
                continue;
            }

            closed[u] = true;
            expanded++;

            // Check goal AFTER valid pop.
            if (u == goal) {
                List<Integer> path = new ArrayList<>();
                for (int v = goal; v != -1; v = parent[v]) {
                    path.add(v);
                }
                Collections.reverse(path);
                return new Result(true, bestG[goal],
                        List.copyOf(path), expanded, reopened, stale);
            }

            for (Edge edge : graph.get(u)) {
                int v = edge.to();
                if (closed[v] && !allowReopen) {
                    continue; // Intentionally wrong mode when h is inconsistent.
                }

                long candidate = Math.addExact(bestG[u], edge.cost());
                if (!reached[v] || candidate < bestG[v]) {
                    if (closed[v]) {
                        closed[v] = false;
                        reopened++;
                    }

                    reached[v] = true;
                    bestG[v] = candidate;
                    parent[v] = u;
                    long f = Math.addExact(candidate, h[v]);
                    open.add(new Item(v, candidate, f, sequence++));
                }
            }
        }

        return new Result(false, 0L, List.of(),
                expanded, reopened, stale);
    }

    static String describe(Result result, String[] names) {
        if (!result.found()) return "none expanded=" + result.expanded();
        StringJoiner path = new StringJoiner(" -> ");
        for (int u : result.path()) path.add(names[u]);
        return "cost=" + result.cost()
                + " path=" + path
                + " expanded=" + result.expanded()
                + " reopened=" + result.reopened()
                + " stale=" + result.stale();
    }

    static List<List<Edge>> example() {
        // ID 0=S, 1=A, 2=B, 3=G.
        List<List<Edge>> g = makeGraph(4);
        add(g, 0, 1, 3); // S->A
        add(g, 0, 2, 1); // S->B
        add(g, 2, 1, 1); // B->A
        add(g, 1, 3, 2); // A->G
        return g;
    }

    public static void main(String[] args) {
        List<List<Edge>> graph = example();
        String[] names = {"S", "A", "B", "G"};

        long[] inconsistent = {3, 0, 3, 0};
        long[] consistent = {4, 2, 3, 0};
        long[] dijkstra = {0, 0, 0, 0};
        long[] overestimate = {0, 0, 10, 0};

        System.out.println("Inconsistent reopen: "
                + describe(search(graph, inconsistent, 0, 3, true), names));
        System.out.println("Inconsistent no-reopen: "
                + describe(search(graph, inconsistent, 0, 3, false), names));
        System.out.println("Consistent no-reopen: "
                + describe(search(graph, consistent, 0, 3, false), names));
        System.out.println("Heuristic zero: "
                + describe(search(graph, dijkstra, 0, 3, true), names));
        System.out.println("Overestimate reopen: "
                + describe(search(graph, overestimate, 0, 3, true), names));

        List<List<Edge>> noPath = makeGraph(3);
        add(noPath, 0, 1, 2);
        System.out.println("No path: "
                + describe(search(noPath, new long[]{0, 0, 0},
                        0, 2, true), new String[]{"S", "X", "G"}));

        List<List<Edge>> single = makeGraph(1);
        System.out.println("Start equals goal: "
                + describe(search(single, new long[]{0}, 0, 0, true),
                        new String[]{"S"}));
    }
}
```

Run:

```bash
javac -encoding UTF-8 AStarReopenStatesDemo.java
java AStarReopenStatesDemo
```

Stdout:

```text
Inconsistent reopen: cost=4 path=S -> B -> A -> G expanded=5 reopened=1 stale=0
Inconsistent no-reopen: cost=5 path=S -> A -> G expanded=4 reopened=0 stale=0
Consistent no-reopen: cost=4 path=S -> B -> A -> G expanded=4 reopened=0 stale=0
Heuristic zero: cost=4 path=S -> B -> A -> G expanded=4 reopened=0 stale=1
Overestimate reopen: cost=5 path=S -> A -> G expanded=3 reopened=0 stale=0
No path: none expanded=2
Start equals goal: cost=0 path=S expanded=1 reopened=0 stale=0
```

### 7.1. Explaining `expanded=5` and `reopened=1`

There are 4 distinct states, yet A is expanded **twice**. The sequence is `S,A,B,A,G`, giving expanded=5; state A was reopened **once**.

### 7.2. Why is `stale=1` when h=0?

When S expands, entries A(g=3) and B(g=1) enter OPEN. B is popped first and improves A to g=2, pushing **entry A(g=2)**. A(g=2) is expanded; the old entry A(g=3) is later popped and skipped because `entry.g != bestG[A]`, giving `stale=1`. A was never closed before its g improved, so `reopened=0`.

### 7.3. What is Math.addExact for?

With large costs, `g+c` or `g+h` overflowing `long` can turn negative, corrupting heap priority. `Math.addExact` fails loudly instead of silently returning wrong answers. If costs can exceed `long`, switch to a larger numeric type such as `BigInteger`. Comparators use `comparingLong`, never `(int)(a.f - b.f)`.

### 7.4. Why must data be reset between runs?

`bestG`, `closed`, `reached`, `parent`, and the heap belong to **one search session**. The program allocates fresh arrays inside `search`; reusing closed flags from a prior heuristic run easily returns wrong answers.

### 7.5. Do not use `allowReopen=false` with h not proven consistent

The false mode in the demo is **a comparative experiment**, not a production recommendation. If h is only known to be admissible or suspected inconsistent, enable reopening. Optimize away reopening only after proving consistency across all state transitions.

## 8. Java 17 — stop on goal generate or goal pop?

The second example intentionally uses h=0 to show that the early-stop bug **does not depend on an inconsistent heuristic**.

Save as **AStarGoalStopDemo.java**:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

public class AStarGoalStopDemo {
    record Edge(int to, long cost) {}
    record Entry(int u, long g) {}

    static List<List<Edge>> sample() {
        List<List<Edge>> g = new ArrayList<>();
        for (int i = 0; i < 3; i++) g.add(new ArrayList<>());
        g.get(0).add(new Edge(2, 10)); // S->G first
        g.get(0).add(new Edge(1, 1));  // S->X
        g.get(1).add(new Edge(2, 1));  // X->G
        return g;
    }

    static long wrongFirstGenerated(List<List<Edge>> g) {
        for (Edge e : g.get(0)) {
            if (e.to() == 2) return e.cost();
        }
        return -1L;
    }

    static long correctGoalPop(List<List<Edge>> g) {
        long[] dist = {0L, Long.MAX_VALUE, Long.MAX_VALUE};
        PriorityQueue<Entry> pq = new PriorityQueue<>(
                Comparator.comparingLong(Entry::g)
                        .thenComparingInt(Entry::u));
        pq.add(new Entry(0, 0L));

        while (!pq.isEmpty()) {
            Entry x = pq.poll();
            if (x.g() != dist[x.u()]) continue; // Stale.
            if (x.u() == 2) return x.g();       // Valid goal pop.

            for (Edge e : g.get(x.u())) {
                long candidate = Math.addExact(x.g(), e.cost());
                if (candidate < dist[e.to()]) {
                    dist[e.to()] = candidate;
                    pq.add(new Entry(e.to(), candidate));
                }
            }
        }
        return -1L;
    }

    static long safeIncumbentBound(List<List<Edge>> g) {
        long[] dist = {0L, Long.MAX_VALUE, Long.MAX_VALUE};
        long bestGoal = Long.MAX_VALUE;
        PriorityQueue<Entry> pq = new PriorityQueue<>(
                Comparator.comparingLong(Entry::g)
                        .thenComparingInt(Entry::u));
        pq.add(new Entry(0, 0L));

        while (!pq.isEmpty()) {
            while (!pq.isEmpty()
                    && pq.peek().g() != dist[pq.peek().u()]) {
                pq.poll(); // Skip stale before measuring min OPEN.
            }
            if (pq.isEmpty()) break;

            long lowerBound = pq.peek().g(); // h=0.
            if (bestGoal != Long.MAX_VALUE
                    && bestGoal <= lowerBound) {
                return bestGoal; // Proven cost-optimal.
            }

            Entry x = pq.poll();
            if (x.u() == 2) return x.g();
            for (Edge e : g.get(x.u())) {
                long candidate = Math.addExact(x.g(), e.cost());
                if (candidate < dist[e.to()]) {
                    dist[e.to()] = candidate;
                    pq.add(new Entry(e.to(), candidate));
                    if (e.to() == 2 && candidate < bestGoal) {
                        bestGoal = candidate;
                    }
                }
            }
        }

        return bestGoal == Long.MAX_VALUE ? -1L : bestGoal;
    }

    public static void main(String[] args) {
        List<List<Edge>> g = sample();
        System.out.println("Wrong goal generated: "
                + wrongFirstGenerated(g));
        System.out.println("Correct goal popped: "
                + correctGoalPop(g));
        System.out.println("Safe lower bound stop: "
                + safeIncumbentBound(g));
    }
}
```

Run:

```bash
javac -encoding UTF-8 AStarGoalStopDemo.java
java AStarGoalStopDemo
```

Stdout:

```text
Wrong goal generated: 10
Correct goal popped: 2
Safe lower bound stop: 2
```

**Explanation:** right after seeing goal at cost 10, OPEN still has X(g=1), so lower bound 1 < incumbent 10 and search must not stop. After expanding X, goal improves to cost 2; now the valid min of OPEN equals 2, satisfying `incumbent≤LB`.

`Long.MAX_VALUE` is just a convenient sentinel for a small demo. If real paths can have cost equal to this value, use a separate `reached` flag or wider numeric type as in the main A* code.

## 9. Java 17 — auditing heuristics via true distances on the reversed graph

To distinguish admissibility from consistency on small graphs, one can compute `d*(v,goal)` **independently**:

1. Reverse every directed edge u→v to v→u, keeping costs unchanged.
2. Run Dijkstra from goal on the **reversed graph**.
3. The distance from goal to v in the reversed graph equals `d*(v,goal)` in the original graph.

Then:

- Admissible: `h(v)≤d*(v,goal)` whenever v can reach goal.
- Consistent: `h(u)≤c(u,v)+h(v)` for **every original edge**.

Save as **AStarHeuristicCheckDemo.java**:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

public class AStarHeuristicCheckDemo {
    record Edge(int to, long cost) {}
    record Entry(int u, long dist) {}
    record Audit(boolean admissible, boolean consistent,
                 String firstViolation) {}

    static List<List<Edge>> graph(int n) {
        List<List<Edge>> g = new ArrayList<>();
        for (int i = 0; i < n; i++) g.add(new ArrayList<>());
        return g;
    }

    static void add(List<List<Edge>> g, int u, int v, long w) {
        if (w < 0 || u < 0 || u >= g.size()
                || v < 0 || v >= g.size()) {
            throw new IllegalArgumentException("Invalid edge");
        }
        g.get(u).add(new Edge(v, w));
    }

    static long[] distanceToGoal(List<List<Edge>> g, int goal) {
        int n = g.size();
        List<List<Edge>> reversed = graph(n);
        for (int u = 0; u < n; u++) {
            for (Edge e : g.get(u)) {
                add(reversed, e.to(), u, e.cost());
            }
        }

        long[] dist = new long[n];
        Arrays.fill(dist, Long.MAX_VALUE);
        dist[goal] = 0L;

        PriorityQueue<Entry> pq = new PriorityQueue<>(
                Comparator.comparingLong(Entry::dist)
                        .thenComparingInt(Entry::u));
        pq.add(new Entry(goal, 0L));

        while (!pq.isEmpty()) {
            Entry cur = pq.poll();
            if (cur.dist() != dist[cur.u()]) continue;
            for (Edge e : reversed.get(cur.u())) {
                long candidate = Math.addExact(cur.dist(), e.cost());
                if (candidate < dist[e.to()]) {
                    dist[e.to()] = candidate;
                    pq.add(new Entry(e.to(), candidate));
                }
            }
        }
        return dist;
    }

    static Audit check(List<List<Edge>> g, long[] h, int goal) {
        if (h.length != g.size() || h[goal] != 0) {
            throw new IllegalArgumentException("Invalid heuristic");
        }

        long[] truth = distanceToGoal(g, goal);
        boolean admissible = true, consistent = true;
        String firstViolation = "none";
        String[] label = {"S", "A", "B", "G"};

        for (int u = 0; u < g.size(); u++) {
            if (h[u] < 0
                    || (truth[u] != Long.MAX_VALUE
                        && h[u] > truth[u])) {
                admissible = false;
            }

            for (Edge e : g.get(u)) {
                if (h[u] > Math.addExact(e.cost(), h[e.to()])) {
                    consistent = false;
                    if (firstViolation.equals("none")) {
                        firstViolation = label[u] + "->" + label[e.to()];
                    }
                }
            }
        }
        return new Audit(admissible, consistent, firstViolation);
    }

    static List<List<Edge>> sample() {
        List<List<Edge>> g = graph(4);
        add(g, 0, 1, 3);
        add(g, 0, 2, 1);
        add(g, 2, 1, 1);
        add(g, 1, 3, 2);
        return g;
    }

    public static void main(String[] args) {
        List<List<Edge>> g = sample();
        System.out.println("True remaining costs: "
                + Arrays.toString(distanceToGoal(g, 3)));

        Audit a = check(g, new long[]{3, 0, 3, 0}, 3);
        Audit b = check(g, new long[]{4, 2, 3, 0}, 3);
        Audit c = check(g, new long[]{0, 0, 10, 0}, 3);

        System.out.println("Inconsistent: admissible="
                + a.admissible() + ", consistent=" + a.consistent());
        System.out.println("First violation: " + a.firstViolation());
        System.out.println("Consistent: admissible="
                + b.admissible() + ", consistent=" + b.consistent());
        System.out.println("Overestimate: admissible="
                + c.admissible() + ", consistent=" + c.consistent());
    }
}
```

Run:

```bash
javac -encoding UTF-8 AStarHeuristicCheckDemo.java
java AStarHeuristicCheckDemo
```

Stdout:

```text
True remaining costs: [4, 2, 3, 0]
Inconsistent: admissible=true, consistent=false
First violation: B->A
Consistent: admissible=true, consistent=true
Overestimate: admissible=false, consistent=false
```

### 9.1. Why reverse the edges?

Dijkstra from goal on the original directed graph computes paths **leaving goal**, whereas we need costs **from each state to goal**. Reversing the graph transforms the problem properly. On undirected graphs, reversal does not change distances, yet you must never rely on that when a graph is directed.

### 9.2. Consistency is easier to check than admissibility on explicit graphs

Checking consistency only scans each edge once and compares `h(u)≤c+h(v)`. Checking admissibility requires true costs `d*(u,t)` for all u, equivalent to solving backward shortest paths to the goal. Hence auditing admissibility is typically used for **testing small graphs**, not necessarily inside production A*.

## 10. Proof of why consistent h needs no reopening

Suppose h is consistent and all edge costs are non-negative. Consider state u validly popped **for the first time**. Assume for contradiction that `g(u)>g*(u)`, where g* is the true shortest cost from start.

Consider an optimal path s→u. Before u is popped, on this path there must be a state y on the OPEN frontier holding its optimal prefix cost: take the first vertex not yet expanded at optimal g; its predecessor was already expanded optimally and relaxed properly, placing y into OPEN.

By consistency, summing along the subpath from y to u:

`h(y) ≤ cost(path y→u)+h(u)`.

Hence:

`f(y)=g*(y)+h(y) ≤ g*(u)+h(u) < g(u)+h(u)=f(u)`.

Thus OPEN contains entry y with smaller f than u, contradicting that u was popped with smallest f. Therefore g(u) is already optimal on first pop; closed states **need no reopening**.

If h is merely admissible, we **lack** the consistency inequality along y→u and the "u's first pop is optimal" argument can fail. Hence reopening must be allowed.

### 10.1. Consistent can still produce stale PQ entries

A state can receive a better g **before its first pop**. Example: h=0, S→A(3), S→B(1), B→A(1). B is popped before A, lowering g(A) from 3 to 2. Entry A(g=3) in the PQ becomes stale. This is **not reopening CLOSED**, because A was never expanded yet.

### 10.2. Reopening changes complexity

With consistent h, each state is expanded at most once; heap and adjacency give a common bound of `O((V+E)log(V+E))` time for explicit graphs with duplicate entries, and `O(V+E)` space in standard implementations.

With inconsistent h and reopening, a state can be expanded many times. Never claim "each vertex is expanded at most once"; in the worst case there can be many reopens, even exponential in certain graph families.

On finite graphs with non-negative costs and updates only when g **strictly decreases**, cost-0 cycles cannot cause infinite looping on their own. In practice, measure expanded/reopened counts to evaluate heuristic performance.

## 11. Termination conditions by product goal

### 11.1. Single goal

If only **cost and one optimal path** are needed, valid goal pop is the simplest stopping condition. If exiting early via `bestGoal≤minValidOpenF`, maintain the lower bound accurately and do not miss states needing reopening.

### 11.2. Multiple goals

Given goal set `G_goal`, you can stop at the **first validly popped goal** if h is a lower bound to the **cheapest goal in the set**, equals 0 at all goals, and reopening is handled properly. If a **specific** goal is required, do not stop upon hitting another goal.

### 11.3. Multiple equal-cost paths

Tie-breaking among equal-f entries can change the printed path without changing the optimal cost under valid A* premises. If the problem asks for the lexicographically smallest path or **enumerating all optimal paths**, you may need to continue processing when the bound equals the incumbent and store multiple parents. Cost-based stopping alone does not satisfy this extra requirement.

### 11.4. Dynamic graphs/costs

Standard A* assumes heuristic and edge costs are **static during a run**. When a robot discovers new obstacles and the graph/costs change, a path proven optimal for the old graph need no longer be optimal for the new graph. That is a **replanning** problem, requiring an incremental search algorithm or rerunning on the updated model.

### 11.5. Learned/changing heuristics

If h is updated mid-search, entries already pushed with old f may no longer be in valid priority order. Reopening only when g decreases **does not automatically** preserve A* guarantees as with static h. Priorities must be managed or an algorithm with its own proof used.

## 12. Common mistakes

### Mistake 1 — Confusing admissible with consistent

Admissible is `h≤true cost`. Consistent is a condition on **every edge**. The B→A example proves an admissible heuristic can still be inconsistent.

### Mistake 2 — Locking CLOSED forever

A is popped at g=3 and then B finds g=2; skipping it returns cost 5 instead of 4. **Fix:** reopen A when g improves.

### Mistake 3 — Pushing the state again without clearing CLOSED

New entry A(g=2) enters the heap while closed[A] stays true, so it gets skipped on pop. Set `closed[A]=false` before processing the new entry.

### Mistake 4 — Updating when `candidate≤bestG`

Cost-0 edges and cycles can trigger useless equal-cost pushes or even loops. When one optimal path suffices, update only when `candidate<bestG`.

### Mistake 5 — Not discarding stale entries

Old entries still in the PQ do not reflect the latest bestG. Check gSnapshot and closed **before** expanding and before the goal-stop check.

### Mistake 6 — Stopping immediately when goal is generated

S→G(10) may be seen before S→X(1), X→G(1) even with consistent h. **Fix:** stop on goal pop or `incumbent≤LB`.

### Mistake 7 — Overestimating h while still claiming optimality

Heuristic h(B)=10 in the sample graph causes the cost-5 goal to be popped before the cost-4 path. Reopening cannot fix an inadmissible h.

### Mistake 8 — Ordering by h instead of g+h

Looking only at h is greedy best-first search, lacking standard A*'s optimality guarantee.

### Mistake 9 — Forgetting to update parent

Improving g(v) while keeping the old predecessor makes path and cost inconsistent.

### Mistake 10 — Conflating state with grid coordinates

Same position with different keys or fuel can lead to different futures. State keys must carry full information.

### Mistake 11 — Using negative-cost edges

The Dijkstra-style A* proof requires non-negative costs. Negative edges/cycles require a different model and algorithm.

### Mistake 12 — Failing to ensure `h(goal)=0`

If h(goal) is nonzero, `f(goal)` does not equal g(goal), so standard goal-pop/lower-bound rules must be revisited.

### Mistake 13 — Overflow in `g+c` or `g+h`

Use `Math.addExact`, clear cost bounds, or BigInteger if needed. Overflow can flip priorities negative.

### Mistake 14 — Subtraction in comparators

`(int)(f1-f2)` can overflow. Use `Comparator.comparingLong`.

### Mistake 15 — Equating expanded count with distinct vertices

With reopening, one state can be expanded multiple times. For example, 4 states yet 5 expansions.

### Mistake 16 — Treating `stale` as `reopen`

Stale happens when g drops while a state is **not yet closed**. Reopen counts only when an already closed state gets a better g.

### Mistake 17 — Including stale entries when taking min OPEN as bound

Use only valid entries after skipping stale ones. Never assume every heap record belongs to the true frontier.

### Mistake 18 — Assuming the path is unique

Multiple equal-cost paths can lead to different parents. Any optimal path is valid unless the problem specifies a tie-breaker.

### Mistake 19 — Stopping on timeout without distinguishing guarantee status

The current solution may be suboptimal. Report `UNPROVEN` rather than `OPTIMAL`.

### Mistake 20 — Forgetting to reset between runs

A new heuristic run must create fresh bestG/closed/parent/OPEN, never reusing old state.

### Mistake 21 — Trusting a heuristic that is "good on average"

Admissibility requires no overestimation on **every state**, not small average error.

### Mistake 22 — Checking consistency in the wrong edge direction

On directed graphs, check actual edges u→v. Never assume v→u exists to apply the inequality in reverse.

### Mistake 23 — Checking admissibility via Dijkstra from goal on the original graph

To compute `d*(v,goal)`, run Dijkstra from goal on the **reversed-edge graph**. Running on the original directed graph computes distances in the opposite direction.

### Mistake 24 — Using weighted priority as an exact lower bound

`g+w·h` for w>1 can exceed true remaining cost; never use min weighted-f like min admissible-f to prove exact optimality.

## 13. Minimum test suite

| Scenario | Expected result |
|---|---|
| Admissible inconsistent sample `[3,0,3,0]` | Reopen ⇒ cost 4, path S→B→A→G |
| Same sample, **intentionally forbidding reopen** | Can fail: cost 5 |
| Consistent sample `[4,2,3,0]` | No-reopen ⇒ cost 4, reopen 0 |
| Sample h=0 | Cost 4; stale A(g=3) may occur |
| Overestimate sample `[0,0,10,0]` | Goal-pop can fail: cost 5 |
| S→G(10), S→X(1), X→G(1), h=0 | Generate wrong 10; pop right 2 |
| Start is also goal | Cost 0, path contains only start |
| Unreachable goal | None |
| Cost-0 edges and cost-0 cycles | No loops from equal-cost relax |
| Parallel edges | Relax picks better g; old entry stale |
| Two equal-cost solutions | Any optimal path |
| Near long limit | No silent overflow |
| Directed graph | Consistency checked in true edge direction |

### 13.1. Independent oracle

A reliable automated test:

1. Generate small directed graphs with 2–7 states and costs in `0..6`, allowing self-loops, parallel edges, and unreachable goals.
2. Compute true shortest paths via independent **Floyd–Warshall** or Dijkstra.
3. Compute distances from every state to goal, then randomly generate `h(v)` in `[0,d*(v,t)]` if reachable, else h=0.
4. Run A* with **reopen**, comparing cost with the oracle.
5. Run `h=0` with no-reopen, comparing against the oracle.
6. If the test-generated heuristic is **consistent**, verify `reopenCount=0`.
7. Check path starts at s, ends at t, and total edge cost matches.
8. Run the counterexample separately to ensure the buggy no-reopen behavior is caught.
9. Do not force two algorithms to print the exact same path when multiple optimal solutions exist.

These tests validate the implementation on concrete samples; proofs are still required for all inputs satisfying the premises.

## 14. Self-practice exercises with answers

### Exercise 1 — Computing f

State x has `g(x)=7`, `h(x)=4`. What is `f(x)`?

**Answer:** 11.

### Exercise 2 — Admissibility

True cost from B to G is 3, `h(B)=3`. Is it admissible at B?

**Answer:** Yes, since h does not exceed true cost; other states must still be checked to judge the whole heuristic.

### Exercise 3 — Consistency

B→A cost 1, h(B)=3, h(A)=0. Is it consistent on this edge?

**Answer:** No, `3>1+0`.

### Exercise 4 — Implication of consistency

With h(goal)=0 and non-negative edge costs, does consistency imply admissibility?

**Answer:** Yes, by summing the inequality along a shortest path.

### Exercise 5 — Converse

Must an admissible heuristic be consistent?

**Answer:** No; the S,A,B,G sample is a counterexample.

### Exercise 6 — Reopen

A was closed at g=3, B finds g=2. What is the right step?

**Answer:** Update g(A)=2, parent(A)=B, clear closed[A], and push the new A entry.

### Exercise 7 — Equal cost

A is closed at g=2, another path also reaches A at cost 2. Must we reopen to find one optimal solution?

**Answer:** No; use **strictly smaller** relaxation.

### Exercise 8 — Optimal path

What is the best path in the four-state sample and its cost?

**Answer:** S→B→A→G, `1+1+2=4`.

### Exercise 9 — Forbidding reopen

If improving A from g=3 to g=2 is skipped, what is the result?

**Answer:** S→A→G cost 5, suboptimal.

### Exercise 10 — h=0

What is A* with h=0 equivalent to?

**Answer:** Dijkstra with non-negative edge costs.

### Exercise 11 — Stale entry

PQ holds A(g=3), A(g=2), bestG[A]=2. What do we do when popping the g=3 entry?

**Answer:** Skip it, do not expand.

### Exercise 12 — Stop on generate

S→G cost 10 is seen first, while S→X(1), X→G(1). Should we stop with 10?

**Answer:** No, optimum is 2.

### Exercise 13 — Goal-pop stop

h is admissible, reopening is correct, goal pops at cost C. Is C optimal?

**Answer:** Yes, under standard assumptions (non-negative costs, h(goal)=0, static graph, no invalid pruning).

### Exercise 14 — Lower bound

Incumbent goal 9, minValidOpenF 7. Can we stop?

**Answer:** No, because 9>7.

### Exercise 15 — Bound equals incumbent

Incumbent 9, all valid OPEN have f≥9. Can we stop for **optimal cost**?

**Answer:** Yes, if h is admissible and reopening/relaxation are right.

### Exercise 16 — Overestimating heuristic

B has true distance 3 yet h(B)=10. Is it admissible?

**Answer:** No.

### Exercise 17 — Goal is already start

If s=t and h(t)=0, what is the cost?

**Answer:** 0, path containing only s.

### Exercise 18 — Cost-0 cycles

Why relax only when new g is strictly less than old g?

**Answer:** To avoid endlessly pushing equal-cost paths around cost-0 cycles.

### Exercise 19 — Parent

G's g drops from 5 to 4 without updating parent; what is the risk?

**Answer:** The printed path may not match the new cost.

### Exercise 20 — Consistency and stale entries

Can a consistent heuristic still produce stale PQ entries?

**Answer:** Yes; g can improve while the state is still in OPEN.

### Exercise 21 — Reopen count

The sample has 4 states yet 5 expansions. Why?

**Answer:** A was expanded twice after reopening.

### Exercise 22 — Auditing directed heuristics

How do you compute the cost from every v to goal using Dijkstra?

**Answer:** Reverse the original edges and run from goal.

### Exercise 23 — Weighted A*

Using `g+2h` and stopping on goal pop: is it guaranteed exact-optimal?

**Answer:** No; a weighted heuristic can overestimate and requires separate guarantee analysis.

### Exercise 24 — State key

Can two states at the same position with different keys be merged in CLOSED?

**Answer:** No, if keys affect future moves or costs.

### Exercise 25 — Timeout

A path to the goal was found before timeout; should we report OPTIMAL?

**Answer:** Only if a valid goal-pop or incumbent≤lower bound certificate was achieved; otherwise report optimality unproven.

## 15. Pre-submission checklist for A* solutions

1. Are edge costs **non-negative** per A* assumptions?
2. Does the state key distinguish all factors affecting the future?
3. Is `h(goal)=0`, `h≥0`, and is there proof of **admissibility**?
4. Is there proof of **consistency**?
5. If consistency is unproven, is **reopening** enabled?
6. Are you using `f=g+h`, not h alone?
7. Are `bestG`, `reached`, and `closed` clearly separated?
8. Does relaxation check `candidate<bestG`, not ≤?
9. When g updates, does parent update too?
10. If a closed state improves, is closed cleared and a new entry pushed?
11. Are stale entries skipped by gSnapshot and closed status?
12. Is the goal checked **after valid pop**, not on generation?
13. If using an incumbent, is `minValidOpenF` measured with admissible h?
14. Are guarantee mistakes avoided with weighted/inadmissible heuristics?
15. When OPEN empties without seeing the goal, is none returned?
16. Do timeouts or beam search mark optimality as unproven?
17. Is overflow guarded when adding g, cost, and h?
18. Does the comparator use safe `long` comparisons?
19. Are all structures reset between searches?
20. Is the reconstructed path verified to sum to g(goal)?
21. Were goal=start, disconnected graphs, cost 0, and parallel edges tested?
22. Was an independent Dijkstra/Floyd oracle run on small graphs?
23. Was an admissible-inconsistent counterexample used to verify reopening actually works?
24. Was heuristic consistency checked in the **true** edge direction?

**Key takeaways:** A* chooses by `f=g+h`. If h is **consistent**, the first valid pop of a state already has optimal g and can be permanently closed. If h is **admissible yet inconsistent**, a closed state's g can still drop, so the state must be **reopened**. Whenever using a lazy priority queue, **skip stale entries** before processing. Never stop when the goal is **first generated**; stop only on **valid goal pop** or when certified by `bestGoalCost≤minValidOpenF` with an admissible lower bound and proper reopening.
