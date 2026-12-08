# Iterative Deepening Search

## Objectives

**Iterative deepening depth-first search** (**IDDFS/IDS**) belongs to **State-Space Search**. It runs **depth-limited DFS** (*depth-limited search, DLS*) repeatedly with limits **0, 1, 2, 3, ...**, each time restarting from the initial state. The first iteration that finds the goal gives a **fewest-step** solution, assuming all operations have equal cost if we also want to conclude minimum total cost.

Key idea: **BFS** finds a fewest-edge solution but can consume huge amounts of RAM to store the frontier; **DFS** uses little RAM but can plunge too deeply into one branch and return a long solution. **IDDFS** explores depths in increasing order like BFS while holding only the **current path like DFS**.

After this lesson, you will be able to:

- Identify state, start, goal, successor, depth, and branching factor.
- Write DLS, properly handle a goal at the **exact depth limit**, and build the path.
- Use an increasing-limit loop to implement IDDFS.
- Understand why a global visited set can **break** DLS on graphs with multiple paths to the same state.
- Prove completeness, **edge-count** optimality, and limitations under weighted edges.
- Compute time `O(b^d)` for b>1, auxiliary memory `O(d)`, and the b=1 exception.
- Distinguish IDDFS from IDA*, BFS, DFS, and uniform-cost search.
- Run standalone **Java 17+** code with per-iteration statistics, path reconstruction, and exception checks.
- Test graphs with cycles, goals at the exact limit, unsolvable graphs within the cap, and start==goal.

---

## 1. State-space search model

A problem consists of four components:

1. **State set:** e.g., grid cells, robot configurations, game boards, tile arrangements.
2. **Start state s:** where the search begins.
3. **Successors(v):** states reachable from v in a single operation.
4. **Goal predicate:** condition identifying goal states.

A path:

```text
S -> A -> C -> G
```

has **three edges**, meaning G's depth on the path is **3**. By convention `depth(start)=0`. Do not count the number of states on the path as the number of steps; four states correspond to three transitions.

### Search trees differ from state graphs

On a graph, a state may be reached via **multiple different paths** and the graph may contain cycles. For example, S→A→X and S→X both reach X, but one path is two edges long while the other is only one edge long.

When searching a graph, two arrivals at the same state via two **different paths** correspond to two different nodes in the **path tree**. Merging them can be useful, yet it must respect algorithm conditions; DLS has a **depth budget**, so knowing only that a state was "seen before" is insufficient.

### Depth differs from cost

If steps are weighted, depth still counts only the number of operations. A one-edge path of cost 20 is shallower than a two-edge path of cost 2. Basic IDDFS optimizes **edge count**, not total weight when edge costs differ.

### Branching factor

Suppose each node has at most b successors; a full tree can have:

\[
1,b,b^2,\ldots,b^d
\]

nodes at depths 0..d. For b>1, the deepest level accounts for most of the nodes. This explains why re-exploring shallow levels in IDDFS typically costs less than it appears.

---

## 2. DFS, BFS, and motivation for IDDFS

| Algorithm | Priority | Finds fewest-edge solution? | Typical auxiliary memory |
| --- | --- | --- | --- |
| DFS | Goes deep down one branch first | No | Proportional to stack depth |
| BFS | Traverses levels 0,1,2,... | Yes if steps have equal cost | Can be `O(b^d)` |
| **IDDFS** | Repeats DLS at 0,1,2,... | Yes if fully explored | **O(d)** for stack/path |

**Standard DFS:** If a branch is very long or infinite, DFS can get stuck in it and miss a shallow goal in another branch. On graphs with cycles, without loop control, DFS can revisit the same states forever.

**BFS:** Examines all of depth 0 before depth 1, then 2, so it finds the fewest-step path when all steps have equal cost. However, the frontier queue can hold nearly the entire depth-d layer of size up to b^d.

**IDDFS:** Preserves BFS's small-depth priority via **separate DFS passes**. In return, it avoids storing the entire frontier and willingly re-examines shallow layers as the limit increases.

If only any path is needed and memory is tight, plain DFS may be simpler. If the graph is small enough to store the frontier, BFS avoids IDDFS's repeated visits.

---

## 3. Depth-Limited Search — DLS

**DLS** is called with parameter `remaining`: the maximum number of edges still allowed from the current state.

- `DLS(s,0)` checks only s.
- `DLS(s,1)` can check states one edge away from s.
- `DLS(s,2)` can traverse up to two edges.

### Order of the two boundary conditions

```text
if isGoal(state):
    return true

if remaining == 0:
    return false
```

**Goal must be checked before the cutoff.** If the goal lies right at the depth limit, remaining equals 0 at the goal; checking cutoff first would **miss a valid solution**.

### DLS pseudocode

```text
DLS(v, goal, remaining, path, onPath):
    count one visit to v

    if v is goal:
        return true

    if remaining == 0:
        return false

    for next in successors(v):
        if next in onPath:
            continue

        add next to path and onPath

        if DLS(next, goal, remaining-1, path, onPath):
            return true

        remove next from path and onPath

    return false
```

The `onPath` set holds only states **on the current branch**. When a branch fails and backtracks, `next` must be **removed from both path and onPath**. That allows the same state to be reconsidered along a different path at a different depth.

If a child call succeeds, parent calls return true **without backtracking the successful path**; the final path retains the exact sequence of states to the goal.

### What does DLS returning false mean?

DLS failing to find the target at limit L means only that no solution exists among valid paths **of length at most L** that were fully explored. One cannot infer that the target does not exist at greater depth.

An extended DLS version can distinguish **FOUND / CUTOFF / FAILURE**; in this lesson we use `maxDepth` to set an explicit search bound.

---

## 4. IDDFS: increasing the limit per iteration

```text
IDDFS(start, goal, maxDepth):
    for limit = 0..maxDepth:
        path = [start]
        onPath = {start}
        reset per-iteration traversal stats

        if DLS(start,goal,limit,path,onPath):
            return path, limit, found=true

    return found=false within maxDepth
```

IDDFS **must start from limit=0**, because start itself could already be the goal. Each time the limit increases, DFS must **restart from start**; do not continue from the deepest node of the previous pass.

Things that should be recreated for each iteration: path, onPath, DFS frames, and per-pass visit counters. The graph and goal do not change. To count total visits, sum the visits across all passes.

### When does it stop?

- Succeeds when a goal is found.
- Fails within `maxDepth` after trying up to that limit.

In an **infinite** state space where no goal exists, without a maximum depth or resource budget, IDDFS can run forever. Thus a practical API needs `maxDepth` or an equivalent stopping condition.

On a **finite graph with V states**, every reachable target has a **simple path** of length at most V−1. If all simple paths up to limit V−1 have been exhaustively explored without finding a goal, we can conclude unreachable. This does not hold as-is when the state space is infinite or state keys fail to encode sufficient history.

---

## 5. Simulating four iterations of IDDFS

Use the following directed graph, traversing successors in the exact order listed:

```text
S -> A, B
A -> C, S
B -> D, E
C -> F
D -> F
E -> G
F -> A
G -> (no successors)
```

Start=S, goal=G. Edges A→S and F→A create cycles. State F can be reached from either C or D.

A path to the goal is:

```text
S -> B -> E -> G
```

having **3 edges**.

### Limit 0

```text
Visited: S
DLS calls: 1
Goal: not found
```

### Limit 1

```text
Visited: S, A, B
DLS calls: 3
Goal: not found
```

### Limit 2

```text
Visited: S, A, C, B, D, E
DLS calls: 6
Goal: not found
```

On branch S→B→E, E is at depth 2 so remaining=0; E→G cannot be taken.

### Limit 3

```text
Visited: S, A, C, F, B, D, F, E, G
DLS calls: 9
Goal: found
```

F appears twice because DLS reaches the same state via two different paths, once from C and once from D. The `onPath` set only eliminates repeats **within the same path**, so this is valid.

Results:

| Limit | Visits | Found |
| ---: | ---: | --- |
| 0 | 1 | false |
| 1 | 3 | false |
| 2 | 6 | false |
| 3 | 9 | true |

Total DLS calls:

\[
1+3+6+9=\boxed{19}.
\]

Final path is `[S,B,E,G]`, depth=3. The graph has 8 distinct states, yet total visits is 19 due to revisiting across limits and branches.

If `maxDepth=2`, IDDFS does not find the goal and totals 1+3+6=10 visits; the proper conclusion is "**not found at depth ≤2**."

---

## 6. Counterexample where global visited causes errors

Another graph:

```text
S -> A, X
A -> X
X -> G
```

There is a shortest path `S→X→G` of depth 2.

Suppose DLS with limit=2 tries A before X and uses a `globalVisited` for **the entire DFS pass**.

1. S→A: A is at depth 1.
2. A→X: X is at depth 2, marked visited.
3. X cannot continue to G because the budget is exhausted.
4. Backtrack to S, try S→X: X is at depth 1.
5. GlobalVisited sees X as "already visited" and skips this branch.
6. DLS returns false even though **path S→X→G of length two edges exists**.

The bug occurs because **it is the same X, yet the remaining budgets differ**. Reaching X at depth 2 leaves 0 steps, whereas reaching X at depth 1 leaves 1 step.

### Basic safe solution

Use only `onPath`, meaning a state is skipped **only if it already appears on the current path**. After branch S→A→X fails, X is removed from onPath; S→X is allowed to be explored and leads to G.

Correct statistics for this graph at limits 0, 1, 2:

```text
1, 3, 5
Path: [S, X, G]
```

**Do not reuse visited across limit iterations**: in a new pass, a state previously cut off by an older depth limit must be allowed to expand further.

### Why does onPath never discard a shortest solution?

A path to the goal repeating the same state contains a **cycle**. If the state encodes all necessary information and transitions depend only on the current state, removing the cycle produces a **no-longer** path to the goal. Therefore, a fewest-edge solution can always be chosen as a **simple path**, without repeating states along a single path.

However, if the same coordinate can have different sets of keys, the state must be `(x,y,keyMask)` rather than just `(x,y)`. If the state key omits information, cycle prevention can drop an essentially distinct state.

---

## 7. Proof of completeness and optimality

### 7.1. Completeness

Assume:

- Finite branching factor.
- A solution exists at finite depth d.
- DLS explores all valid successors up to the limit without invalid pruning.
- IDDFS runs up to at least d.
- Practical resources allow completing the passes.

When limit<d, no solution can exist by definition of d as the minimum depth. At limit=d, DLS exhaustively explores all simple paths up to length d; a shallowest solution path is a simple path, so it is not rejected by onPath. The goal is checked even when remaining=0, so DLS finds the solution.

**Conclusion:** under these conditions, IDDFS is **complete**.

### 7.2. Step-count optimality

Suppose IDDFS first succeeds at limit=d. If a path to the goal of length d'<d existed, DLS at iteration d' would already have recognized the goal, a contradiction. Hence d is the **smallest number of edges** of any solution.

Do not infer that this optimizes cost when edges have different weights. Example:

```text
S -> G    cost 20
S -> A    cost 1
A -> G    cost 1
```

IDDFS returns the one-edge path S→G with cost 20; the two-edge path S→A→G with cost 2 is cheaper.

When all operations share the **same positive cost**, minimizing step count also minimizes total cost.

### 7.3. DLS invariant

Upon entering DLS(state,remaining), `path` is a valid path from start to state; `onPath` consists of exactly the states on `path`, and:

\[
remaining = limit - (path.size()-1).
\]

Taking one more edge increases path length by one and decreases remaining by one. When backtracking, both path and onPath are restored. Thus DLS never exceeds limit, never creates a cycle on path, and any path returned on success is always valid.

---

## 8. Time complexity

Let b be the branching factor and d be the depth of the first solution.

A node at depth i can be visited in every iteration from limit i to d, i.e., at most **d−i+1 passes**. For a full search tree with branching factor b:

\[
T(d)\le\sum_{i=0}^{d}(d-i+1)b^i.
\]

With fixed `b>1`, deeper layers dominate the work:

\[
\boxed{T_{\mathrm{IDDFS}}=O(b^d).}
\]

### Example b=3, d=4

The layers contain 1, 3, 9, 27, 81 nodes.

If BFS traverses all levels up to 4, it visits:

\[
1+3+9+27+81=121.
\]

If IDDFS scans all nodes within each limit:

\[
5(1)+4(3)+3(9)+2(27)+81
=179.
\]

IDDFS visits more nodes than BFS in this example (179 vs. 121), yet the total remains of the same order as the last layer 81; in return, it avoids storing the entire frontier.

### The b=1 exception

If there is only a single path and the goal is at depth d, IDDFS visits:

\[
1+2+\cdots+(d+1)
=\frac{(d+1)(d+2)}2
=O(d^2).
\]

Do not plug b=1 into `O(b^d)` and claim O(1) time. On a nearly single-branch deep tree, re-traversal can be very expensive.

If not found up to `maxDepth=H`, substitute H for d in the sum above. Visit counts reflect the **tree of paths**, so they can significantly exceed the number of distinct states in the graph.

---

## 9. Space complexity

A single DLS only needs to store:

- The DFS stack or recursion frames.
- The current path.
- `onPath` for cycle detection along the current path.
- Counters and successor iteration state at each frame.

If each frame holds only constant-sized pointers/iterators, auxiliary memory is:

\[
\boxed{O(d)}.
\]

If each frame generates and retains up to b successors simultaneously, it can be `O(bd)`. Both are typically much smaller than BFS's `O(b^d)` frontier when b is large.

**Distinguish algorithm memory from input data:** if the graph is stored in `Map<String,List<String>>`, the graph itself already requires `O(V+E)` RAM. The O(d) advantage is clearest when successors can be generated **on demand** without holding the entire graph.

### Deep recursion in Java

If the search path is hundreds of thousands of states deep, recursive DLS can trigger `StackOverflowError` despite theoretically using depth-proportional memory. In that case, replace recursion with an **iterative DFS using explicit stack frames**, preserving the exact push/pop operations on `path` and `onPath`.

---

## 10. Standalone Java 17+ implementation

The program uses a directed graph, traverses successors in List order, uses **HashSet onPath** instead of globalVisited, logs statistics for each limit, and returns the path when found.

File name: **`IterativeDeepeningDemo.java`**.

```java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class IterativeDeepeningDemo {

    public record Attempt(
            int limit, long visited, boolean found) {
    }

    public record SearchResult(
            boolean found,
            int depth,
            List<String> path,
            List<Attempt> attempts,
            long totalVisits) {
    }

    private static final class Counter {
        long visited;
    }

    private static boolean depthLimited(
            Map<String, List<String>> graph,
            String state,
            String goal,
            int remaining,
            List<String> path,
            Set<String> onPath,
            Counter counter) {

        counter.visited++;

        // Goal first: a goal at the depth limit is valid.
        if (state.equals(goal)) {
            return true;
        }

        if (remaining == 0) {
            return false;
        }

        for (String next :
                graph.getOrDefault(state, List.of())) {

            if (onPath.contains(next)) {
                continue;
            }

            onPath.add(next);
            path.add(next);

            if (depthLimited(
                    graph, next, goal, remaining - 1,
                    path, onPath, counter)) {
                return true;
            }

            // Backtrack after a failed branch.
            path.remove(path.size() - 1);
            onPath.remove(next);
        }

        return false;
    }

    public static SearchResult iterativeDeepening(
            Map<String, List<String>> graph,
            String start,
            String goal,
            int maxDepth) {

        Objects.requireNonNull(graph, "graph");
        Objects.requireNonNull(start, "start");
        Objects.requireNonNull(goal, "goal");

        if (maxDepth < 0) {
            throw new IllegalArgumentException(
                    "maxDepth must be nonnegative");
        }

        for (Map.Entry<String, List<String>> entry
                : graph.entrySet()) {

            Objects.requireNonNull(
                    entry.getKey(), "null state");
            Objects.requireNonNull(
                    entry.getValue(), "null successors");

            for (String next : entry.getValue()) {
                Objects.requireNonNull(
                        next, "null successor");
            }
        }

        List<Attempt> attempts = new ArrayList<>();
        long totalVisits = 0;
        int limit = 0;

        while (true) {
            List<String> path = new ArrayList<>();
            path.add(start);

            Set<String> onPath = new HashSet<>();
            onPath.add(start);

            Counter counter = new Counter();

            boolean found = depthLimited(
                    graph, start, goal, limit,
                    path, onPath, counter);

            totalVisits = Math.addExact(
                    totalVisits, counter.visited);

            attempts.add(
                    new Attempt(limit, counter.visited, found));

            if (found) {
                return new SearchResult(
                        true,
                        path.size() - 1,
                        List.copyOf(path),
                        List.copyOf(attempts),
                        totalVisits);
            }

            if (limit == maxDepth) {
                return new SearchResult(
                        false,
                        -1,
                        List.of(),
                        List.copyOf(attempts),
                        totalVisits);
            }

            limit++;
        }
    }

    public static void main(String[] args) {
        Map<String, List<String>> graph =
                new LinkedHashMap<>();

        graph.put("S", List.of("A", "B"));
        graph.put("A", List.of("C", "S"));
        graph.put("B", List.of("D", "E"));
        graph.put("C", List.of("F"));
        graph.put("D", List.of("F"));
        graph.put("E", List.of("G"));
        graph.put("F", List.of("A"));
        graph.put("G", List.of());

        SearchResult result = iterativeDeepening(
                graph, "S", "G", 3);

        for (Attempt a : result.attempts()) {
            System.out.println(
                    "Depth " + a.limit()
                            + ": visited=" + a.visited()
                            + ", found=" + a.found());
        }

        System.out.println("Path: " + result.path());
        System.out.println(
                "Solution depth: " + result.depth());
        System.out.println(
                "Total visits: " + result.totalVisits());

        SearchResult limited = iterativeDeepening(
                graph, "S", "G", 2);

        System.out.println(
                "Bound 2 found: " + limited.found());

        SearchResult zero = iterativeDeepening(
                graph, "S", "S", 0);

        System.out.println(
                "Start equals goal: " + zero.path()
                        + " depth " + zero.depth());

        // Two paths reach X at different depths.
        Map<String, List<String>> counterexample =
                new LinkedHashMap<>();

        counterexample.put("S", List.of("A", "X"));
        counterexample.put("A", List.of("X"));
        counterexample.put("X", List.of("G"));
        counterexample.put("G", List.of());

        SearchResult safe = iterativeDeepening(
                counterexample, "S", "G", 2);

        System.out.println(
                "Global-visited counterexample path: "
                        + safe.path());

        Map<String, List<String>> isolated =
                Map.of("Q", List.<String>of());

        SearchResult missing = iterativeDeepening(
                isolated, "Q", "Z", 0);

        System.out.println(
                "Isolated start found: " + missing.found());

        boolean negativeBoundRejected = false;

        try {
            iterativeDeepening(graph, "S", "G", -1);
        } catch (IllegalArgumentException ex) {
            negativeBoundRejected = true;
        }

        System.out.println(
                "Negative bound rejected: "
                        + negativeBoundRejected);
    }
}
```

Compile and run on JDK 17 or later:

```bash
javac IterativeDeepeningDemo.java
java IterativeDeepeningDemo
```

**Expected output:**

```text
Depth 0: visited=1, found=false
Depth 1: visited=3, found=false
Depth 2: visited=6, found=false
Depth 3: visited=9, found=true
Path: [S, B, E, G]
Solution depth: 3
Total visits: 19
Bound 2 found: false
Start equals goal: [S] depth 0
Global-visited counterexample path: [S, X, G]
Isolated start found: false
Negative bound rejected: true
```

### Why is the code correct?

- `depthLimited` increments visited on **every call**, including states right at the limit whose children are not generated. Hence visit counts 1, 3, 6, 9 are verifiable.
- The function checks goal **before** remaining==0, never missing a goal at the exact limit.
- When a branch fails, both path and onPath are rolled back; when it succeeds, path is preserved and passed via `List.copyOf` into the result.
- Each limit creates fresh path and onPath, so no visited state carries over from the previous iteration.
- `maxDepth<0` is rejected; states with no key in the Map are treated as leaves via `getOrDefault`.
- `Math.addExact` detects integer overflow in totalVisits statistics instead of silently wrapping around.
- `LinkedHashMap` is used for the example; actual DFS order is determined by each state's `List.of(...)`.

---

## 11. Independent testing

### BFS as an oracle

For finite unweighted graphs, BFS returns the shortest depth:

```text
BFS(start,goal):
    queue = [(start,0)]
    visited = {start}

    while queue is not empty:
        (state,depth) = popFront(queue)
        if state is goal:
            return depth

        for next in successors(state):
            if next not in visited:
                visited.add(next)
                pushBack(queue,(next,depth+1))

    return -1
```

If BFS finds the goal at depth d and maxDepth≥d, IDDFS must return **depth=d**. It need not return the exact same path when multiple shortest paths exist.

### Checking paths and results

- Path starts with start and ends at goal.
- Every consecutive pair of states is a valid edge.
- `path.size()-1==depth`.
- No state repeats on the path when `onPath` is used.
- Depth matches the BFS result when the cap is sufficient.
- When found=false, do not claim unsolvable beyond the cap without proof.

### Mandatory test suite

| Case | Expectation |
| --- | --- |
| start==goal, maxDepth=0 | Path=[start], depth 0 |
| Goal at depth=1 | Succeeds at limit 1 |
| Goal at exact limit L | Still succeeds |
| Goal at depth L+1, cap L | found=false |
| Graph with self-loops and cycles | No repeated states on path |
| Two paths reaching state X at different depths | Does not drop shallower branch |
| Graph with no edges | Cannot reach another goal |
| Negative maxDepth | Throws error |
| Null state/successor | Throws error |
| Very deep path | Consider JVM stack overflow |
| Edges with differing costs | Do not confuse depth with cost |

With small random graphs V≤8, one can generate many edges and cycles, then compare IDDFS against BFS at cap=V−1. This effectively tests goal handling, depth limits, and cycle prevention.

---

## 12. How IDDFS and IDA* differ

**IDA*** (*Iterative Deepening A***) uses the same idea of repeated DFS with an increasing threshold, except the threshold is an **estimated total cost**:

\[
f(n)=g(n)+h(n),
\]

where:

- `g(n)` is the actual cost spent from start to n.
- `h(n)` is the estimated remaining cost to the goal.
- `f(n)` is the estimated total-cost bound.

IDA* prunes a branch when `f(n)>threshold`. The new threshold is typically the **smallest f value that exceeded the previous threshold**, rather than incrementing depth by 0, 1, 2, ...

To guarantee cost optimality, appropriate assumptions on step costs, an admissible heuristic, and duplicate-state handling are required. One cannot claim IDA* is always optimal under all conditions.

**When to choose:**

- **IDDFS:** all operations have equal cost, fewest steps needed, and RAM is constrained.
- **BFS:** unweighted graph small enough to hold queue/visited.
- **Dijkstra/uniform-cost search:** edges have non-negative costs, minimizing total cost.
- **A\*:** good heuristic exists and enough RAM for the frontier.
- **IDA\*:** need to save RAM in cost-based search with a suitable heuristic.

---

## 13. Common mistakes

1. Starting at limit=1 instead of 0, missing start==goal.
2. Checking cutoff before goal, losing goals at the exact limit.
3. Counting limit by number of vertices instead of number of edges.
4. Failing to decrement remaining when traversing an edge.
5. Retaining a global visited set across multiple limits, preventing later iterations from expanding states.
6. Retaining a global visited set within DLS, wrongly pruning states reached at shallower depth.
7. Forgetting to remove next from onPath during backtrack.
8. Forgetting to remove next from path during backtrack.
9. Clearing the solution path after finding the goal.
10. Not checking cycles on the current path, wasting branches.
11. Confusing single-pass DLS with multi-pass IDDFS.
12. Claiming "no solution" after testing too low a cap.
13. Using IDDFS to optimize non-uniform total weights.
14. Treating visit count as distinct state count.
15. Claiming IDDFS is always faster than BFS; it often re-visits nodes.
16. Forgetting the b=1 exception can cost O(d²).
17. Claiming total RAM is O(d) even when the input graph is stored in memory.
18. Using state keys missing required key/resource information.
19. Using mutable state objects in HashSet, causing hashes to change.
20. Using deep recursion without watching for StackOverflowError.
21. Confusing IDA* with IDDFS due to similar names.
22. Relying on HashSet iteration order, causing unstable stdout.
23. Not validating the path, trusting only the `found` flag.
24. Not cross-checking against BFS on small graphs.
25. Not bounding the search on unsolvable infinite spaces.

---

## 14. Self-check exercises

1. List the components of a state-space search problem. What is depth(start)?
2. At DLS limit=0, can any edge be traversed? What if start=goal?
3. Why must goal be checked before `remaining==0`?
4. Distinguish DFS, BFS, and IDDFS by traversal order and RAM.
5. For the main example graph, state the visits at limits 0, 1, 2, 3.
6. Compute total visits and the path to G in the main example.
7. If cap=2 while the goal is at depth=3, what is the right conclusion?
8. On graph S→A,X; A→X; X→G, explain the globalVisited bug at limit 2.
9. Why does onPath allow X to be reconsidered along branch S→X?
10. State the conditions for IDDFS to find a solution at depth d.
11. Prove the first IDDFS result has the fewest edges.
12. With costs S→G=20, S→A=1, A→G=1, what do IDDFS and minimum-cost search choose?
13. For b=3, d=4, calculate the maximum visits of BFS and IDDFS when scanning every level fully.
14. For b=1, why can total visits be O(d²)?
15. What structures make up IDDFS's O(d) auxiliary memory?
16. Why does an input graph stored in a Map still consume O(V+E)?
17. When can we conclude unreachable on a finite graph?
18. Which properties of IDDFS output should be tested against BFS?
19. Why are paths with cycles unnecessary for a fewest-step solution?
20. Why must keyMask be included in the state of a maze with keys?
21. How does IDA*'s threshold differ from IDDFS's?
22. What error can very deep recursive DLS cause in Java?
23. Does successor ordering affect depth optimality?
24. If a problem needs to minimize non-uniform costs, which algorithms should be considered?

### Suggested answers

1. State, start, successor, goal; depth(start)=0.
2. No edges may be traversed; still checks start and returns success if start is the goal.
3. The target may lie right at the limit when remaining=0.
4. DFS goes deep; BFS goes level by level but keeps a large frontier; IDDFS repeats DLS with increasing limits, RAM proportional to path depth.
5. `1,3,6,9`.
6. Total 19, path `[S,B,E,G]`, depth=3.
7. found=false **within cap≤2**, which does not prove unsolvability.
8. X at depth 2 is marked, and then X at depth 1 is skipped despite having one step left to G.
9. X is removed from onPath after the branch via A fails.
10. Finite branching, solution at finite d, cap≥d, complete DLS traversal without invalid pruning.
11. If a shallower solution existed than d, the pass at that shallower limit would have succeeded, a contradiction.
12. IDDFS chooses S→G (depth 1, cost 20); minimum cost is S→A→G (cost 2).
13. BFS 121, IDDFS 179 if scanning the full level each iteration.
14. The sum 1+2+...+(d+1) is O(d²).
15. DFS stack, path, onPath, counters.
16. The input adjacency RAM still exists even though DFS holds no frontier.
17. After exploring all simple paths up to depth V−1 in a complete finite graph without finding the goal.
18. Compare found, shortestDepth, path endpoints, consecutive edges, and path length.
19. Removing cycles produces a path no longer than before given a complete state.
20. The same cell with different key states has different successors.
21. Threshold `f=g+h` based on cost and heuristic, not edge count.
22. `StackOverflowError`; switch to iterative stack frames.
23. Affects the specific path and visit count, not the minimum depth if DLS is complete.
24. Dijkstra, uniform-cost, A*, or IDA* when the respective assumptions hold.

---

## Key takeaways

**IDDFS = DLS with limits 0,1,2,...**. Check the goal before cutting off at the depth limit. Each iteration creates fresh path and onPath; prevent cycles only within the **current path**, never using a global visited set that lacks depth-budget information. With finite branching and a solution at finite depth d within the allowed cap, IDDFS finds a **fewest-edge solution**. For fixed b>1, time is `O(b^d)`; auxiliary space is `O(d)`, while b=1 can take `O(d²)`. "Not found within maxDepth" is different from "no solution exists," and fewest steps does not mean lowest total weight.
