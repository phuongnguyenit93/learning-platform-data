# Classifying Problems Before Choosing a Technique

## 1. Why Classify First?

An algorithmic problem often has multiple valid solutions, but not every approach fits the data, operations, and constraints of the problem. Choosing a technique based solely on a keyword is very error-prone: seeing "array" and jumping to two pointers, seeing "shortest path" and using BFS, or seeing "optimize" and choosing greedy. The same data shape can require completely different structures.

For example:

- Static array with many range sum queries: prefix sums.
- Array with point updates interleaved with range sums: Fenwick Tree or Segment Tree.
- Static range minimum: Sparse Table.
- Range minimum with point assignment: Segment Tree.
- Unweighted shortest path: BFS.
- Shortest path with non-negative weights: Dijkstra.
- Shortest path with negative edges: Bellman–Ford or exploiting special structure.

**Problem classification** is the process of turning a problem statement into a clear model, then selecting a technique that satisfies the contract and constraints. Before coding, you must identify the data shape, workload, operations, goal, constraints, online/offline mode, and mathematical properties.

A good technique is one that is correct, fast enough, within memory limits, provable, and easy to test. You do not necessarily need to pick the most complex technique.

## 2. Rewriting the Problem as a Contract

First, express the problem through concrete questions:

~~~text
INPUT
- What shape does the data have?
- Size and value domain?
- How many queries/updates are there?
- In what order do operations arrive?

OUTPUT
- Do we need to return existence, count, min/max, or optimum?
- Do we need to print positions, a path, or a concrete solution?
- Do we need to answer after each query?

CONSTRAINTS
- Maximum n, m, q?
- Time and memory limits?
- Can negative values, duplicates, or extreme values appear?
~~~

### Separating the Story from the Structure

- Cities and connecting roads → graph.
- Daily purchase counts → sequence or frequency table.
- Start/end times → intervals/events.
- Finding substrings → string matching.
- Selecting projects within a budget → optimization/knapsack.
- Connecting elements into groups → connectivity/DSU.

When abstracting, you must still preserve attributes that affect correctness: whether the graph is directed or undirected, whether weights can be negative, whether intervals are closed or half-open, whether repeated selection is allowed, and whether updates are SET or ADD.

For example, seeing n=5 in a sample does not mean n is always small. Always read the official constraints before finalizing complexity.

## 3. First Axis: Data Shape

| Shape | Signals | Common structures/techniques |
| --- | --- | --- |
| Sequence/array | Indexed sequence, subarrays | Prefix sum, two pointers, BIT, Segment Tree |
| String | Characters, prefix/suffix, pattern | KMP, Z, trie, suffix structures |
| Graph | Vertices, edges, paths | BFS, DFS, Dijkstra, DSU, topo sort |
| Tree | Parent-child, subtree | DFS, LCA, tree DP |
| Grid | Row/column cells, neighbors | Flood fill, BFS/DFS, grid DP |
| Intervals/events | Time intervals, endpoints | Sweep line, sorting |
| Set/multiset | Membership, frequency, rank | HashSet, TreeMap, frequency BIT |
| Matrix | Two-dimensional | 2D prefix sum, DP |
| State space | States and transitions | BFS, shortest path, DP |
| Geometry | Points, segments, intersections | Orientation, sweep line, convex hull |

Data shape is only the first step. A graph problem may ask for reachability, shortest path, number of components, or number of paths; each goal calls for a different technique. An array problem does not automatically fit two pointers if it lacks the required monotonicity.

## 4. Second Axis: Workload and Data Lifecycle

| Workload | Meaning | Candidates |
| --- | --- | --- |
| Static | No updates | Prefix sum, Sparse Table |
| Point update | Modify one position | Fenwick, Segment Tree |
| Range update | Modify an entire range | Difference array, lazy Segment Tree, BIT variants |
| Insert-only | Only add elements/edges | DSU in certain problems |
| Fully dynamic | Both insertions and deletions | Specialized dynamic structures or offline rollback |
| Streaming | Data arrives continuously | Online aggregation, bounded queue, window |
| Batch/offline | Many queries known in advance | Sort queries, sweep line, Mo, coordinate compression |

### Static vs. Dynamic

For a static array:

~~~text
prefix[0] = 0
prefix[i+1] = prefix[i] + a[i]
sum(L,R) = prefix[R+1] - prefix[L]
~~~

Build takes O(n), each range sum takes O(1). If a single element changes, many subsequent prefixes can change. For point updates + range sums, Fenwick is usually more suitable; for range assignments, min/max, or multiple lazy operations, Segment Tree can be more general.

### Insert-Only vs. Fully Dynamic

DSU supports merging components when adding edges. It does not natively handle deleting an arbitrary edge. Problems with edge add/remove and connectivity queries may need offline dynamic connectivity with a segment tree over time and rollback DSU, or a specialized structure.

## 5. Third Axis: Exact Operations

List all operations before choosing a structure:

~~~text
SET(i, x)               // replace a[i] with x
ADD(i, delta)           // add delta to a[i]
ADD_RANGE(L, R, delta)  // add across a range
ASSIGN_RANGE(L, R, x)   // assign across a range
PREFIX(end)
SUM(L, R)
MIN(L, R)
FIND_FIRST(predicate)
UNION(x, y)
SHORTEST_PATH(s, t)
~~~

`SET(i,x)` differs from `ADD(i,x)`. If a BIT supports point add but the problem requires point set, you must store the current values and update with `delta = newValue - oldValue`.

| Update | Query | Candidate structure |
| --- | --- | --- |
| None | Range sum | Prefix sums |
| Point add/set | Prefix/range sum | Fenwick or Segment Tree |
| Range add | Point get | Difference array + BIT |
| Range add | Range sum | Two BITs or lazy Segment Tree |
| Point set | Range min/max | Segment Tree |
| None | Range min/max | Sparse Table |
| Add edge | Connectivity | DSU |
| Static graph | Reachability | BFS/DFS |
| Interval events | Max overlap | Sweep line |
| Insert/delete key, ask rank | Order-statistics tree or BIT after compression |

The structure must support **all** operations. A basic sum BIT does not support arbitrary range minimum or range assignment just because the problem mentions "range queries".

## 6. Fourth Axis: Output Goal

Distinguish clearly:

- **Existence:** does a valid solution exist?
- **Count:** how many solutions are there?
- **Min/Max:** minimum/maximum value?
- **Optimization:** find the optimal value?
- **Witness/construction:** must we output a concrete optimal solution?
- **Reachability:** is there a path?
- **Shortest/longest path:** optimize by total weight or edge count?
- **Ordering/rank:** rank or k-th element?
- **Matching:** pairing elements?
- **Simulation:** state after a sequence of events?

Counting ways is not the same as finding any single way. Finding an optimal value is not the same as printing a witness. If a path or subset of elements is required, you may need to store parent pointers, decisions, or reconstruction info.

## 7. Fifth Axis: Constraints and Complexity

Constraints determine whether a solution is viable.

| Complexity | Growth when n≈200,000 |
| --- | --- |
| O(1) | Independent of n |
| O(log n) | Around 18 steps |
| O(n) | Around 200 thousand steps |
| O(n log n) | A few million operations |
| O(n²) | Around 40 billion pairs |
| O(2^n) | Only suitable for small n |
| O(n!) | Only suitable for very small sizes or heavy pruning |

These are scale estimates, not exact runtime predictions. Constant factors, cache behavior, I/O, and implementation language all matter.

### Computing Total Operations

If there are q queries and each query scans n elements, the total is O(nq). With n=q=200,000, this is infeasible. If q is very small, scanning directly can beat O(n) preprocessing. Always compare total cost.

### Memory and Numeric Types

A `long[n]` array needs roughly 8n bytes of payload; two arrays plus metadata use even more. An O(nm) DP can exceed RAM even when computation time looks acceptable.

Also ask: can values be negative, can sums exceed `int`, can products overflow `long`, and can sentinel values collide with valid values? Choose numeric types and bounds based on constraints.

## 8. Sixth Axis: Online, Offline, and Streaming

**Online:** the current query must be answered before seeing future queries. For example, interleaved ADD and SUM; Fenwick or Segment Tree usually fits.

**Offline:** all queries are known upfront; you can reorder processing as long as you keep query IDs and output answers in original order. For example, sorting queries by right endpoint, sweeping the array, and using a BIT for distinct range queries.

**Streaming:** data arrives continuously and may not all fit in memory. You need to know the window, retention, latency, spill capability, and whether approximation is acceptable.

Key decision question:

~~~text
Can I reorder operations without changing the required answers?
~~~

If not, you must preserve order or use an online structure. If yes, offline sorting, sweep line, or Mo's algorithm may fit. Every offline query still needs an ID to restore output order.

## 9. Seventh Axis: Mathematical Properties

### Monotonicity

Binary search on the answer requires a monotone predicate: as the threshold increases, the true/false status transitions in only one direction. You must prove this, not infer it from a few examples.

### Non-negativity

Two pointers for many subarray sum problems relies on the property that expanding a window does not decrease the sum. Negative numbers can break this argument. Dijkstra requires non-negative weights; negative edges invalidate its precondition.

### Associativity and Identity

Addition has an associative combine operation and identity 0. A Segment Tree can store associative combine operations. However, range minimum cannot be obtained by subtracting two prefix minimums because min has no inverse.

### Invertibility

Prefix sums compute range sums as the difference of two prefixes because addition has an inverse. Not every aggregate operation supports prefix subtraction.

### Optimal Substructure and Greedy Choice

DP requires states that sufficiently describe subproblems, transitions, and an evaluation order. Greedy requires proving that a local choice can appear in an optimal solution, e.g., via an exchange argument or cut property. Passing one example is not a proof.

### Special Structure

A DAG has a topological order; a tree has a unique simple path between any two vertices; intervals have endpoint rules; strings have prefixes/suffixes; small value domains allow counting arrays. Finding special structure can significantly reduce complexity.

## 10. Technique Map from Confirmed Signals

| Signal | Candidate technique | Condition |
| --- | --- | --- |
| Static array, many range sums | Prefix sum | O(n) build, O(1) query |
| Point update + range sum | Fenwick | SET requires delta |
| Diverse range updates/queries | Segment Tree | Lazy propagation for range updates |
| Static range min | Sparse Table | O(n log n) build, O(1) query |
| Sorted array, find threshold | Binary search | Invariant, duplicate boundaries |
| Monotone window | Two pointers | Prove condition |
| Unweighted shortest path | BFS | Equal cost per edge |
| Non-negative weighted shortest path | Dijkstra | No negative edges |
| Negative edges present | Bellman–Ford or special structure | Check negative cycles |
| DAG | Topological DP | Dependency follows topo order |
| Connectivity, edge insertions only | DSU | No arbitrary deletions |
| Intervals/events | Sweep line | Exact tie-breaking rule |
| Pattern matching | KMP/Z | O(n+m) |
| Rank over compressed domain | Fenwick/Segment Tree | Coordinate compression |
| Small subset | Bitmask DP | O(2^n) or O(n2^n) |
| Stateful optimization | DP | State/transition/base/order |
| Proven greedy choice | Greedy | Exchange/cut argument |
| Many queries known upfront | Offline sort/Mo | Reordering allowed |
| Top-K | Heap | Select k priority elements |
| Grid components | Flood fill | O(rows·cols) |

This is a candidate list, not an automatic keyword selector.

## 11. Seven-Step Decision Process

1. **Write the output contract:** existence, count, optimum, witness, or sequence of query answers?
2. **Abstract the data:** sequence, graph, tree, interval, string, grid, or state space?
3. **List the workload:** static, point/range updates, insert-only, fully dynamic, offline, or stream?
4. **Record constraints:** n, m, q, value domain, time, memory, test count.
5. **Identify mathematical properties:** sorted, monotone, nonnegative, associative, DAG, tree, bounded alphabet?
6. **Generate 2–3 candidates and eliminate:** discard any with violated preconditions or excessive complexity.
7. **Prove and test:** invariants, proof idea, edge cases, independent oracle.

Classification sheet:

~~~text
Goal/output:
Data shape:
n / m / q:
Static or dynamic:
Operations:
Online or offline:
Value/weight domain:
Mathematical properties:
Candidate A + complexity:
Candidate B + complexity:
Why candidates are valid:
What could invalidate them:
Proof idea:
Edge cases / oracle:
~~~

If a required property is unclear—such as whether edge weights can be negative—mark it "unknown" and revisit the specification. Do not assume favorable conditions.

## 12. Step-by-Step Classification Examples

### A. Range Sum on a Static Array

Shape=sequence; workload=static; operation=range sum; output=exact sum. Prefix sum gives O(n) build, O(1) per query, O(n) memory. If there is only a single small query, scanning directly can be simpler.

### B. Interleaved Point Updates and Range Sums

Operations=ADD(i,delta) and SUM(L,R) online. Fenwick or Segment Tree; if SET, store current values and update by delta. Static prefix sums do not fit because one update can invalidate O(n) prefixes.

### C. Shortest Path

Ask about edge weights first:
- Unweighted or equal-cost edges: BFS.
- Non-negative weights: Dijkstra.
- Negative edges present: Bellman–Ford or exploit DAG structure.
- Reachable negative cycle: a finite shortest path may not exist.

### D. Maximum Overlapping Meetings

Each meeting is `[start,end)`; emit event +1 at start and −1 at end, sort and scan. For half-open intervals, equal timestamps must process end before start (or equivalent tie ordering). For closed intervals, the rule differs. Until semantics are clear, you cannot finalize the tie rule.

### E. Substring Search

Find all occurrences of pattern in text: KMP or Z in O(n+m). If overlapping matches must be preserved, continue from the appropriate prefix state after each match.

### F. Dynamic Connectivity

Edge additions only and same-component queries: DSU. If edges can be deleted, DSU alone is usually insufficient. Check if queries are known in advance to consider offline dynamic connectivity with rollback.

## 13. Same Keyword, Different Techniques

| Keyword | Case 1 | Case 2 | What changes the technique |
| --- | --- | --- | --- |
| Range query | Static range sum | Range min with updates | Prefix vs. Segment Tree |
| Shortest path | Unweighted | Negative weights | BFS vs. Bellman–Ford |
| Subarray | Non-negative sum | Sum with negative numbers | Two pointers can fail |
| Connectivity | Add edges only | Add/remove edges | DSU vs. dynamic connectivity |
| Interval | Max overlap | Select non-overlapping intervals | Sweep line vs. scheduling |
| Count | Value frequency | Number of ways to reach sum | Frequency vs. DP |
| Optimization | Monotone predicate | Non-monotone objective | Binary search may not apply |
| Tree | Subtree sum | Dynamic path minimum | DFS vs. HLD/Segment Tree |
| String | Single pattern | Multiple patterns | KMP/Z vs. Aho–Corasick |
| Top K | Once | Maintain across updates | Heap vs. dynamic structure |

Clarifying details often include closed vs. half-open endpoints, SET vs. ADD, edge weights, whether duplicates/repeats are allowed, substring vs. subsequence, whether edge deletions occur, and whether only the value or also a witness is needed.

## 14. Java 17: Illustrative Rule-Based Classifier

This program **does not read natural language and does not automatically prove algorithms**. The solver provides attributes extracted from the problem; the rule set returns candidates and preconditions/warnings. When information is missing, it asks for clarification instead of guessing.

Save as `ProblemClassificationDemo.java`:

~~~java
import java.util.List;
import java.util.Objects;

public class ProblemClassificationDemo {
    enum Shape {
        SEQUENCE, GRAPH, INTERVALS, STRING, GRID, UNKNOWN
    }

    enum Workload {
        STATIC, POINT_UPDATES, RANGE_UPDATES, STREAM
    }

    enum Goal {
        RANGE_SUM, RANGE_MIN, SHORTEST_PATH,
        MAX_OVERLAP, PATTERN_MATCH, CONNECTED_COMPONENTS
    }

    enum WeightModel {
        NOT_APPLICABLE, UNWEIGHTED,
        NON_NEGATIVE, MAY_BE_NEGATIVE, UNSPECIFIED
    }

    record Problem(String label, Shape shape,
                   Workload workload, Goal goal,
                   WeightModel weights) {
        Problem {
            Objects.requireNonNull(label, "label");
            Objects.requireNonNull(shape, "shape");
            Objects.requireNonNull(workload, "workload");
            Objects.requireNonNull(goal, "goal");
            Objects.requireNonNull(weights, "weights");
            if (label.isBlank()) {
                throw new IllegalArgumentException(
                        "label must not be blank");
            }
        }
    }

    record Recommendation(
            String technique, String complexity,
            String condition) {}

    static Recommendation recommend(Problem p) {
        Objects.requireNonNull(p, "problem");

        if (p.shape() == Shape.SEQUENCE
                && p.goal() == Goal.RANGE_SUM) {
            return switch (p.workload()) {
                case STATIC -> new Recommendation(
                        "Prefix sums",
                        "O(n) build, O(1) per query",
                        "No updates; repeated range sums");
                case POINT_UPDATES -> new Recommendation(
                        "Fenwick tree",
                        "O(log n) per update/query",
                        "SET requires current value and delta");
                case RANGE_UPDATES -> new Recommendation(
                        "Two Fenwick trees / lazy segment tree",
                        "O(log n) in common variants",
                        "Choose by exact update semantics");
                case STREAM -> new Recommendation(
                        "Need more problem specification",
                        "Depends on retention/window",
                        "Clarify whether old values can be discarded");
            };
        }

        if (p.shape() == Shape.SEQUENCE
                && p.goal() == Goal.RANGE_MIN) {
            return switch (p.workload()) {
                case STATIC -> new Recommendation(
                        "Sparse Table",
                        "O(n log n) build, O(1) per query",
                        "Static range minimum");
                case POINT_UPDATES -> new Recommendation(
                        "Segment Tree",
                        "O(log n) per update/query",
                        "Point assignment + range minimum");
                case RANGE_UPDATES -> new Recommendation(
                        "Lazy Segment Tree",
                        "O(log n) in common variants",
                        "Define lazy-tag composition");
                case STREAM -> new Recommendation(
                        "Need more problem specification",
                        "Depends on expiration",
                        "Clarify sliding-window semantics");
            };
        }

        if (p.shape() == Shape.GRAPH
                && p.goal() == Goal.SHORTEST_PATH) {
            return switch (p.weights()) {
                case UNWEIGHTED -> new Recommendation(
                        "BFS", "O(V + E)",
                        "All edges have equal cost");
                case NON_NEGATIVE -> new Recommendation(
                        "Dijkstra",
                        "O((V + E) log V) with binary heap",
                        "All edge weights must be non-negative");
                case MAY_BE_NEGATIVE -> new Recommendation(
                        "Bellman-Ford", "O(V * E)",
                        "Check reachable negative cycles");
                case UNSPECIFIED, NOT_APPLICABLE ->
                        new Recommendation(
                                "Clarify edge-weight contract",
                                "Do not choose BFS/Dijkstra yet",
                                "Weight domain changes correctness");
            };
        }

        if (p.shape() == Shape.INTERVALS
                && p.goal() == Goal.MAX_OVERLAP
                && p.workload() == Workload.STATIC) {
            return new Recommendation(
                    "Sweep line", "O(n log n) + O(n)",
                    "Endpoint tie order must match semantics");
        }

        if (p.shape() == Shape.STRING
                && p.goal() == Goal.PATTERN_MATCH
                && p.workload() == Workload.STATIC) {
            return new Recommendation(
                    "KMP or Z algorithm", "O(n + m)",
                    "Preserve overlaps when required");
        }

        if (p.shape() == Shape.GRID
                && p.goal() == Goal.CONNECTED_COMPONENTS
                && p.workload() == Workload.STATIC) {
            return new Recommendation(
                    "DFS/BFS flood fill",
                    "O(rows * columns)",
                    "Specify neighbor directions");
        }

        if (p.shape() == Shape.GRAPH
                && p.goal() == Goal.CONNECTED_COMPONENTS
                && p.workload() == Workload.STATIC) {
            return new Recommendation(
                    "DFS/BFS", "O(V + E)",
                    "Start from each unvisited vertex");
        }

        return new Recommendation(
                "Need more problem specification",
                "Cannot infer safely",
                "Clarify shape, operations, goal and constraints");
    }

    private static List<Problem> examples() {
        return List.of(
                new Problem("static range sum",
                        Shape.SEQUENCE, Workload.STATIC,
                        Goal.RANGE_SUM, WeightModel.NOT_APPLICABLE),
                new Problem("point updates + range sum",
                        Shape.SEQUENCE, Workload.POINT_UPDATES,
                        Goal.RANGE_SUM, WeightModel.NOT_APPLICABLE),
                new Problem("range add + range sum",
                        Shape.SEQUENCE, Workload.RANGE_UPDATES,
                        Goal.RANGE_SUM, WeightModel.NOT_APPLICABLE),
                new Problem("static range minimum",
                        Shape.SEQUENCE, Workload.STATIC,
                        Goal.RANGE_MIN, WeightModel.NOT_APPLICABLE),
                new Problem("point update + range minimum",
                        Shape.SEQUENCE, Workload.POINT_UPDATES,
                        Goal.RANGE_MIN, WeightModel.NOT_APPLICABLE),
                new Problem("unweighted shortest path",
                        Shape.GRAPH, Workload.STATIC,
                        Goal.SHORTEST_PATH, WeightModel.UNWEIGHTED),
                new Problem("nonnegative weighted shortest path",
                        Shape.GRAPH, Workload.STATIC,
                        Goal.SHORTEST_PATH, WeightModel.NON_NEGATIVE),
                new Problem("negative weighted shortest path",
                        Shape.GRAPH, Workload.STATIC,
                        Goal.SHORTEST_PATH, WeightModel.MAY_BE_NEGATIVE),
                new Problem("unknown edge weights",
                        Shape.GRAPH, Workload.STATIC,
                        Goal.SHORTEST_PATH, WeightModel.UNSPECIFIED),
                new Problem("maximum interval overlap",
                        Shape.INTERVALS, Workload.STATIC,
                        Goal.MAX_OVERLAP, WeightModel.NOT_APPLICABLE),
                new Problem("substring search",
                        Shape.STRING, Workload.STATIC,
                        Goal.PATTERN_MATCH, WeightModel.NOT_APPLICABLE),
                new Problem("grid components",
                        Shape.GRID, Workload.STATIC,
                        Goal.CONNECTED_COMPONENTS,
                        WeightModel.NOT_APPLICABLE),
                new Problem("static graph components",
                        Shape.GRAPH, Workload.STATIC,
                        Goal.CONNECTED_COMPONENTS,
                        WeightModel.NOT_APPLICABLE)
        );
    }

    private static void verifyRules(List<Problem> cases) {
        String[] expected = {
                "Prefix sums",
                "Fenwick tree",
                "Two Fenwick trees / lazy segment tree",
                "Sparse Table",
                "Segment Tree",
                "BFS",
                "Dijkstra",
                "Bellman-Ford",
                "Clarify edge-weight contract",
                "Sweep line",
                "KMP or Z algorithm",
                "DFS/BFS flood fill",
                "DFS/BFS"
        };

        if (cases.size() != expected.length) {
            throw new AssertionError("wrong example count");
        }
        for (int i = 0; i < expected.length; i++) {
            String actual = recommend(cases.get(i)).technique();
            if (!expected[i].equals(actual)) {
                throw new AssertionError(
                        "rule mismatch at case " + i
                                + ": " + actual);
            }
        }
    }

    public static void main(String[] args) {
        List<Problem> cases = examples();
        System.out.println("Problem classification examples:");
        for (Problem p : cases) {
            System.out.println(
                    p.label() + " -> "
                            + recommend(p).technique());
        }

        verifyRules(cases);
        System.out.println("rule checks = " + cases.size());

        try {
            new Problem(" ", Shape.SEQUENCE,
                    Workload.STATIC, Goal.RANGE_SUM,
                    WeightModel.NOT_APPLICABLE);
            throw new AssertionError(
                    "blank label was accepted");
        } catch (IllegalArgumentException error) {
            System.out.println(
                    "invalid descriptor rejected = true");
        }

        System.out.println("all checks passed = true");
    }
}
~~~

Compile and run:

~~~bash
javac ProblemClassificationDemo.java
java ProblemClassificationDemo
~~~

Exact expected stdout:

~~~text
Problem classification examples:
static range sum -> Prefix sums
point updates + range sum -> Fenwick tree
range add + range sum -> Two Fenwick trees / lazy segment tree
static range minimum -> Sparse Table
point update + range minimum -> Segment Tree
unweighted shortest path -> BFS
nonnegative weighted shortest path -> Dijkstra
negative weighted shortest path -> Bellman-Ford
unknown edge weights -> Clarify edge-weight contract
maximum interval overlap -> Sweep line
substring search -> KMP or Z algorithm
grid components -> DFS/BFS flood fill
static graph components -> DFS/BFS
rule checks = 13
invalid descriptor rejected = true
all checks passed = true
~~~

The program only illustrates rules for descriptors already entered by the solver. It does not read problem statements, infer constraints, or prove preconditions on its own. Recommended techniques still must be verified on the actual problem.

## 15. Testing After Selecting a Technique

Design tests around the exact conditions that justified the chosen technique:

- Prefix/range: n=0, single-element range, whole-array range, L=0, R=n−1.
- Binary search: empty array, duplicates, out-of-domain keys.
- BFS: isolated source, disconnected graph, repeated edges if allowed.
- Dijkstra: zero weights, parallel edges, no negative edges.
- Sweep line: many equal endpoints, start=end, closed/half-open intervals.
- String matching: pattern longer than text, overlapping matches, empty pattern per contract.
- DP: base states, negative values, modulo and overflow.

### Brute-Force Oracle

For small n, use a simple, algorithmically distinct approach as an oracle:

| Optimal algorithm | Small oracle |
| --- | --- |
| Binary search | Linear scan |
| BFS | Floyd–Warshall |
| Prefix sum | Direct range addition |
| Greedy | Enumerate all candidate plans |
| DSU | Label components with BFS/DFS |
| DP | Brute-force recursion |

Fixed tests, seeded randomized tests, and property-based tests complement each other. A trace helps understand a single run; a test suite checks many inputs; a proof explains all inputs satisfying the preconditions.

## 16. Common Mistakes During Classification

| Mistake | Why it fails | Fix |
| --- | --- | --- |
| Choosing by keyword | Ignores operations/constraints | Write the contract |
| Seeing array → two pointers | Lacks monotonicity | Prove invariant |
| Seeing shortest path → BFS | Ignores weights | Clarify edge weights |
| Dijkstra with negative edges | Precondition violated | Bellman–Ford/special structure |
| Prefix sum with updates | Precomputed data becomes stale | Fenwick/Segment Tree |
| Fenwick for every range query | Does not support every aggregate | Check algebra |
| DSU for arbitrary add/remove | Cannot delete edges | Dynamic connectivity |
| Greedy based on sample | Missing greedy-choice proof | Exchange/cut argument |
| DP without clear state | Ambiguous recurrence | State/transition/base/order |
| Binary search without monotonicity proof | Predicate flips multiple times | Prove monotonicity |
| Checking only time | Can exceed RAM | Estimate memory |
| Ignoring witness | Cannot reconstruct output | Store parent/choice |
| Confusing count with existence | Incomplete output | Read output contract |
| Ignoring duplicates | Wrong rank/match | Test equal values |
| Unclear endpoints | Wrong tie handling | Define interval semantics |
| Offline sort forgets query ID | Returns wrong order | Store and restore IDs |
| Using only average record/value | Misses outliers | Check worst-case |
| Sentinel collides with valid value | Ambiguous state | Separate visited flag |
| Picking overly complex structure | Hard to prove and debug | Baseline first |
| Oracle reuses same logic | Shared bugs go undetected | Independent oracle |

For each candidate, ask: are preconditions satisfied, are all operations supported, do time and memory complexity fit, is online/offline mode compatible, are duplicates/negatives/overflow/boundaries handled, and do we have a proof and an oracle?

## 17. Practice Exercises

1. Rewrite a problem statement into input/output/constraints.
2. Classify story problems into sequence, graph, interval, string, or state space.
3. Compare static array queries against point updates.
4. Compare static range sum against static range minimum.
5. Choose a structure for point SET + range sum and explain the delta.
6. Choose a structure for range add + range sum.
7. Why does range assignment + range min require a different model from two BITs?
8. List questions about weights before choosing a shortest-path algorithm.
9. Construct a graph with negative edges and analyze Dijkstra on it.
10. Classify maximum interval overlap and its tie-breaking rule.
11. Compare interval scheduling with maximum overlap.
12. Distinguish substring from subsequence.
13. When do you use KMP vs. Aho–Corasick?
14. State the two-pointer condition for subarray sum.
15. Construct a counterexample with negative numbers breaking monotonicity.
16. Prove predicate monotonicity in a binary-search-on-answer problem.
17. Estimate O(n²) when n=200,000.
18. Compute the payload of three `long` arrays of size n.
19. Compare O(n+q) and O(nq).
20. Choose online vs. offline for a query sequence.
21. How do you restore query order using IDs?
22. Choose DSU for insert-only connectivity.
23. Describe how to handle add/remove offline.
24. Define state/transition/base for a DP problem.
25. Write a greedy-choice proof for interval scheduling.
26. Distinguish existence, counting, and optimization.
27. When do you need to store parent/witness info?
28. Prove BFS for unweighted shortest paths.
29. State Dijkstra's precondition.
30. Explain negative cycles in Bellman–Ford.
31. Choose Sparse Table for static RMQ.
32. Why is Sparse Table hard to maintain under point updates?
33. Choose Segment Tree for point update + range min.
34. Choose sweep line for time-based events.
35. Use Fenwick for frequencies after coordinate compression.
36. Compare one-shot top-K and dynamic top-K.
37. Classify grid components vs. state-space shortest paths.
38. Build a decision table for shape/workload/goal.
39. Write 5 edge cases for a chosen technique.
40. Compare an optimal solution against a brute-force oracle for small n.
41. Why does a trace not replace a proof?
42. Design randomized tests with a fixed seed.
43. Give an example where overflow forces a numeric type change.
44. Spot a problem missing endpoint semantics and list questions to ask.
45. Choose a structure for streaming without storing all input.
46. Compare static and fully dynamic data structures.
47. Distinguish data shape from operation semantics.
48. Choose a technique when n is large but q is very small.
49. Give examples sharing a keyword that require different techniques.
50. Fill out a classification sheet and defend your choice using complexity/proof.

## 18. Pre-Coding Checklist

- **Output:** existence, count, min/max, optimum, witness, or all query answers?
- **Shape:** sequence, graph, tree, grid, interval, string, set, matrix, or state space?
- **Workload:** static, point/range update, insert-only, fully dynamic, offline, or stream?
- **Operations:** SET differs from ADD; range assign differs from range add.
- **Constraints:** n, m, q, total tests, time, memory, value domain?
- **Math:** sorted, monotone, nonnegative, associative, invertible, DAG, tree?
- **Candidates:** do you have a baseline and an optimal approach?
- **Elimination:** which precondition rules out each candidate?
- **Complexity:** do total time and memory fit?
- **Correctness:** do you have an invariant/proof?
- **Testing:** do you cover boundaries, duplicates, negatives, overflow, and an oracle?
- **Implementation:** do you need parents, witnesses, query IDs, or snapshots?
- **Reproducibility:** do you have small inputs, seeds, and regression cases?

**Conclusion:** Do not choose a technique from a single keyword. Turn the problem into a contract, classify its data shape, workload, operations, goal, constraints, and mathematical properties; list a few candidates, eliminate those violating preconditions or resource budgets, and then prove and test. Prefix sum, Fenwick, Segment Tree, BFS, Dijkstra, sweep line, KMP, DP, and greedy are all tools. Solution quality begins with accurately understanding the problem the tool must solve.
