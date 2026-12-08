# Tracing an Execution with a State Table

## 1. What Is Tracing and Why Use a State Table?

In **Implementation and Testing** of algorithms, **tracing a single run (execution trace, dry-run)** means tracking every significant step as an algorithm processes **one concrete input**. Rather than recording only the input and final output, we record state **before and after** each step to see exactly which branch the program takes, which variables change, and why.

A **state table** is a structured log. One row typically corresponds to one loop iteration, one queue dequeue, one edge relaxation, or one DP state transition. Columns hold the minimal information needed to explain that step.

For example, finding the first position with a value not less than `key` in a sorted array:

~~~text
a = [1, 2, 2, 2, 4, 7]
key = 2
~~~

Recording only `answer = 1` fails to show why the algorithm did not return 2 or 3. A state table shows how candidate intervals are eliminated step by step until position 1 remains.

### What Questions Does a State Table Answer?

- **Initialization:** which variables start with which values, and do they follow the index convention?
- **Execution branching:** which condition determines each transition?
- **State transition:** after one step, which variables change?
- **Invariant:** does the state continue satisfying the correctness condition?
- **Progress:** does the progress measure decrease/increase to prove termination?
- **Result extraction:** how does the stopping state produce the final answer?
- **First divergence:** which row first deviates from expected behavior or rules?

A trace is **observational evidence for one specific input**, not automatically a proof for all inputs. It complements invariant proofs, testing, debugging, and independent-oracle verification.

### Two Running Examples

This lesson uses two algorithms to illustrate different kinds of state:

1. **Binary search (`lower_bound`)**: state consists of just a few integers and a branch decision; the table is very compact.
2. **Graph BFS**: state includes a queue, visited set, distances, and parents; careful snapshotting avoids ordering confusion.

A standalone Java 17 program prints both tables and runs automated verification on small inputs.

## 2. Defining a "Step" Before Building the Table

Every algorithm has a different **granularity**. A table row is not necessarily one line of source code; it is a meaningful algorithmic unit.

| Algorithm | Sensible Row Unit | State to Record |
| --- | --- | --- |
| Binary search | One `while` iteration | `lo,hi,mid,a[mid],branch` |
| Two pointers | One pointer move | `left,right,condition,sum` |
| Sliding window | One add/remove operation | `L,R,windowStatistic` |
| BFS | One vertex dequeue | `queue,popped,discovered,dist` |
| DFS | One enter/exit event or stack step | `stack,color,parent` |
| Dijkstra | One extract-min or relax | `heap,distance,edge,newDistance` |
| DP | One state evaluation | `i,j,dependencies,dp[i][j]` |
| Union-Find | One `union`/`find` call | `parent,rank/size,components` |
| Sorting | One meaningful compare/swap | `i,j,pivot,subarray` |

### One-Row, One-Checkpoint Rule

Pick a consistent observation point, such as:

~~~text
start of loop
    snapshot BEFORE
    evaluate condition
    perform transition
    snapshot AFTER
~~~

If one row logs `lo` **before** the step and `hi` **after** the step without labeling, the table becomes misleading. Label clearly as `lo_before`, `hi_before`, `lo_after`, `hi_after`.

### Do Not Dump Every Local Variable

A good table records **enough state to explain the decision**, not a dump of every object. Binary search needs only the search interval, `mid`, `a[mid]`, branch, and updated bounds. Logging millions of elements per step obscures readability and can exhaust time or RAM.

## 3. How to Prepare a State Table

Before running, write down four items:

1. **Input contract**: what the algorithm expects; does input require sorting, a valid graph, or nonnegative numbers?
2. **Initial state**: variables, queues/stacks, and indexing convention.
3. **Transition rules**: branch conditions and exact state updates.
4. **Stopping condition and answer**: why it stops and which variable holds the result.

General template:

| Turn | State Before | Action / Branch | State After | Check |
| ---: | --- | --- | --- | --- |
| 0 | `S0` | `action0` | `S1` | `invariant(S1)` |
| 1 | `S1` | `action1` | `S2` | `invariant(S2)` |
| ... | ... | ... | ... | ... |
| Stop | `Sk` | No further step | `Sk` | Postcondition |

### Lock Down Conventions Once Upfront

- **0-based** or **1-based** indexing?
- **Closed** `[L,R]` or **half-open** `[L,R)` intervals?
- Is `mid` computed with floor or ceil?
- In BFS, is `queue_before` **before or after popping**?
- In what order are graph neighbors iterated?
- Does each row represent **one event** or a whole loop iteration?
- When the loop executes zero times, should an `INIT/EXIT` row be logged?

With the table contract fixed upfront, you can cross-check code and table without guessing any column's meaning.

## 4. Primary Example: `lower_bound` with Duplicates

Given a **nondecreasing** array `a[0..n−1]` and `key`, return:

~~~text
lowerBound(a,key)
  = smallest index i in [0,n)
    such that a[i] >= key

If none exists, return n.
~~~

Example:

~~~text
a   = [1, 2, 2, 2, 4, 7]
key = 2

result = 1
~~~

This is the **first position** ≥2, not an arbitrary occurrence of 2. With duplicates, termination and boundary updates must be exact.

### Algorithm with Half-Open Intervals

~~~text
lo = 0
hi = n

while lo < hi:
    mid = lo + floor((hi-lo)/2)

    if a[mid] < key:
        lo = mid+1
    else:
        hi = mid

return lo
~~~

`hi=n` is an **exclusive boundary**; the program never reads `a[n]`. Inside every iteration `lo<hi`, so `mid<hi<=n`, making `a[mid]` valid.

### Why `hi = mid`, Not `mid−1`?

When `a[mid] >= key`, `mid` **may still be the earliest answer**, so it must remain in the search interval. Using `hi=mid−1` out of closed-interval habit can discard the right candidate.

### Why `mid = lo + (hi−lo)/2`?

The expression `(lo+hi)/2` can overflow `int` when both `lo` and `hi` are large. Subtracting first is safe when `0<=lo<=hi<=n` and `n` fits in Java's array-index range.

## 5. Step-by-Step `lower_bound` Trace Table

Using:

~~~text
a = [1, 2, 2, 2, 4, 7]
key = 2
n = 6
~~~

**Initialization:** `lo=0`, `hi=6`. Checkpoints taken before and after each iteration.

| t | lo before | hi before | mid | a[mid] | Decision | lo after | hi after |
| ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: |
| 0 | 0 | 6 | 3 | 2 | `hi=mid` | 0 | 3 |
| 1 | 0 | 3 | 1 | 2 | `hi=mid` | 0 | 1 |
| 2 | 0 | 1 | 0 | 1 | `lo=mid+1` | 1 | 1 |

**Termination:** `lo=hi=1`, returning index `1`, after **3 comparisons** against `key`.

### Reading One Row Precisely

At t=0:

~~~text
lo_before = 0
hi_before = 6
mid = 0 + (6-0)/2 = 3
a[3] = 2

a[3] < key  => false

lo_after = 0
hi_after = 3
~~~

At t=1, `[0,3)` still holds the remaining candidates. `mid=1`, `a[1]=2`, so keep `mid` as a candidate: `hi=1`.

At t=2, `mid=0` has `a[0]=1<2`; all indices <=0 are ruled out, so `lo=1`.

### Testing a Deliberate Bug

If at t=1 we change `hi=mid` to `hi=mid−1`, the state becomes `hi=0`, stopping at index 0; yet `a[0]=1<2`, violating the postcondition. The first row breaking the invariant **pinpoints the bug's origin** instead of merely seeing a wrong final output.

### Other Cases

- `a=[]`, any key: 0 iterations, returns 0.
- `key=0`: returns 0.
- `key=2`: returns 1 (duplicates).
- `key=5`: returns 5 (`a[5]=7`).
- `key=8`: returns 6 (no element >=8).
- All elements equal: returns 0 if key ≤ that value, or n if key is larger.

A single trace on `key=2` cannot test `key=8`, empty input, or unsorted order; separate tests are needed.

## 6. Reading the Binary Search Invariant from the Table

At the start of each iteration, maintain:

~~~text
0 <= lo <= hi <= n

forall i in [0,lo): a[i] < key

forall i in [hi,n): a[i] >= key
~~~

Both left and right excluded regions are classified accurately; the first answer, if present, lies in `[lo,hi)` or at the boundary `lo=hi` upon termination.

### Base Case

`lo=0`, `hi=n`: both excluded regions are empty, so the invariant holds trivially.

### Inductive Step

If `a[mid] < key` and the array is nondecreasing, every `i<=mid` has `a[i]<key`. Setting `lo=mid+1` while keeping `hi` extends the left region validly.

If `a[mid] >= key`, every `i>=mid` has `a[i]>=key`. Setting `hi=mid` while keeping `lo` extends the right region validly.

Both branches preserve the invariant.

### Progress and Termination

Measure:

~~~text
width = hi-lo
~~~

When `lo<hi`, `mid` lies in `[lo,hi)`. In the first branch `lo` rises past `mid`; in the second `hi` drops to `mid`. Thus `width` **strictly decreases** while remaining nonnegative, guaranteeing termination.

When `lo=hi`, every index before `lo` is `<key` and every index from `lo` onward is `>=key`. Hence `lo` is the exact lower bound, even when equal to `n`.

**A state table does not replace the proof above**, yet every row can be audited to confirm these invariant clauses remain true.

## 7. Queue Trace: Layered Graph Traversal with BFS

Another algorithm whose state cannot collapse into two boundaries is **Breadth-First Search (BFS)**.

On an unweighted graph, BFS from vertex s:

- Maintains `queue` holding discovered but unprocessed vertices.
- Maintains `dist[v]` as shortest edge count from s to v (or −1 if unreached).
- Maintains `parent[v]` to reconstruct a discovered path (s gets −1).
- On popping u, iterates neighbors v; if v is undiscovered, sets `dist[v]=dist[u]+1`, `parent[v]=u`, and enqueues v.

### Sample Graph (Undirected)

~~~text
0: [1, 2]
1: [0, 3, 4]
2: [0, 4]
3: [1, 5]
4: [1, 2, 5]
5: [3, 4]
~~~

Adjacency lists are stored **in ascending order**, making enqueue/pop order and the parent tree deterministic in this example. With a different neighbor order, BFS still computes exact distances while possibly picking a different parent tree and pop order.

### Initialization

~~~text
source = 0
queue = [0]
dist   = [0,-1,-1,-1,-1,-1]
parent = [-1,-1,-1,-1,-1,-1]
~~~

−1 acts as sentinel "unreached" in `dist` and "no parent" in `parent`; never confuse it with a valid vertex ID.

## 8. BFS Trace Table per Pop

Conventions:

- `queue_before`: queue state **immediately before** popping u.
- `newly_enqueued`: vertices discovered for the first time while expanding u.
- `queue_after`: queue state after popping u and enqueuing all new discoveries.

| t | pop u | queue before | newly enqueued | queue after |
| ---: | ---: | --- | --- | --- |
| 0 | 0 | `[0]` | `[1,2]` | `[1,2]` |
| 1 | 1 | `[1,2]` | `[3,4]` | `[2,3,4]` |
| 2 | 2 | `[2,3,4]` | `[]` | `[3,4]` |
| 3 | 3 | `[3,4]` | `[5]` | `[4,5]` |
| 4 | 4 | `[4,5]` | `[]` | `[5]` |
| 5 | 5 | `[5]` | `[]` | `[]` |

**Key point:** vertex 4 was already discovered from 1, so when 2 sees 4, BFS **does not re-enqueue it**. Similarly, vertex 5 was already discovered by 3, so 4 does not enqueue it a second time.

Results:

~~~text
dist   = [0, 1, 1, 2, 2, 3]
parent = [-1,0,0,1,1,3]
popOrder = [0,1,2,3,4,5]
~~~

A shortest path from 0 to 5 via the parent tree:

~~~text
5 <- 3 <- 1 <- 0

0 -> 1 -> 3 -> 5
length = 3 edges
~~~

### Why Doesn't the Queue Contain Duplicates?

We set `dist[v]` **upon enqueue**, not waiting until pop. Once a vertex is discovered, subsequent edges to it do not enqueue it again.

Marking too late lets multiple predecessors enqueue the same vertex repeatedly, wasting work and altering logs and parent trees.

## 9. BFS Invariants and Auditing the Table

Typical invariants when BFS uses a FIFO queue:

1. Every discovered vertex has `dist[v]>=0`; undiscovered vertices have `dist` −1.
2. Each vertex is enqueued at most once.
3. Every discovered non-source vertex v has `parent[v]=u` for an existing edge u–v with `dist[v]=dist[u]+1`.
4. Vertices are popped in **nondecreasing distance order**.
5. Before processing u, `queue_before` reflects the exact vertices enqueued so far and not yet popped.

### Why Are Distances Shortest?

FIFO ordering processes all vertices at distance d before any vertex at distance >d. A vertex first discovered via an edge from a distance-d vertex gets a path of length d+1. If a shorter path existed, an earlier layer would already have discovered it, contradicting "first discovery."

Thus `dist[v]` is the minimum edge count from source to v in an unweighted graph.

### Snapshots vs. Delta Logs

A table like Section 8 needs only `queue_before/newly_enqueued/queue_after`; state updates can be deduced from those. On very large graphs, copying **the entire** `dist[]` every step is prohibitive. Log only deltas instead:

~~~text
t=0: discover 1 (dist=1,parent=0), discover 2 (...)
t=1: discover 3 (dist=2,parent=1), discover 4 (...)
t=3: discover 5 (dist=3,parent=3)
~~~

Delta logging is compact, though replaying is required to reconstruct the full snapshot at an arbitrary step.

## 10. State Tables vs. Logs, Debuggers, and Correctness Proofs

### Manual Trace

Great for short algorithms and small inputs. Filling columns step by step builds deep intuition for control flow.

### Structured Logs

The program emits each event:

~~~text
iteration, beforeState, branch, afterState
~~~

This can print tables, export CSV/JSON, or feed a tracing library. When logging from code, fix a checkpoint and never store mutable references whose contents change later.

### Debugger

Breakpoints and stepping let you inspect the stack, locals, and heap at a single instant. Debuggers excel at locating crashing lines, yet an instantaneous snapshot does not replace a table capturing the entire state sequence of **a run**.

### Invariant Assertions

You can check directly:

~~~text
assert 0 <= lo <= hi <= n
assert all a[i] < key for i<lo
assert all a[i] >= key for i>=hi
~~~

In production, scanning every element per binary-search iteration destroys O(log n) runtime. Keep expensive assertions in tests/debug runs on small inputs or enable deliberately, turning them off on hot paths.

### A Trace Is Not a Benchmark

Tracing adds I/O, string formatting, and queue/array copies, so runtime with tracing enabled does not reflect algorithm speed. Measure performance separately with appropriate logging settings and sufficient repetitions.

## 11. Choosing "Sufficient State" for Other Patterns

### Two Pointers / Sliding Window

For finding subarrays below a sum threshold in a nonnegative array:

~~~text
t | left_before | right | newValue | sum_before | while-shrinks | sum_after | left_after
~~~

When an answer is wrong, the table reveals which elements the window held and whether the invariant held after shrinking.

**Condition:** sliding windows relying on sums not decreasing when expanding typically need nonnegative elements. Negative elements can invalidate the same shrinking logic.

### DP

For state `dp[i]`, each row records:

~~~text
i | dependencies | old dp[i] | transition | new dp[i]
~~~

Fibonacci example:

~~~text
dp[0]=0, dp[1]=1
dp[2]=dp[1]+dp[0]=1
dp[3]=dp[2]+dp[1]=2
dp[4]=dp[3]+dp[2]=3
~~~

For 2D DP, record loop order `i,j`, dependent states, and transition choices. Do not inspect only the final table because bugs frequently lie in update order (especially during 2D-to-1D space compression).

### Heap / Dijkstra

A trace table should include:

~~~text
step | extractedNode | extractedDistance |
relaxedEdge | oldDist | candidate | newDist | heap
~~~

Note lazy deletion in the heap when multiple entries exist for one vertex. Dijkstra with negative edge weights **violates standard preconditions**.

### Union-Find

Record `find(x)`, `find(y)`, roots before/after union, size/rank, and component count. If path compression mutates `parent` during `find`, distinguish that state transition from `union`.

### Sorting

Record the pivot or compared pair, processed region, and array state after swaps. For insertion sort, the invariant is the sorted prefix. For merge sort, log the two input runs and merge steps rather than dumping huge arrays on every comparison.

## 12. Trace Storage Cost and Reproducibility

If an algorithm runs T steps and each row holds a constant number of variables, trace cost is O(T). However, snapshotting an n-element array on every row costs O(Tn) memory and copying time.

### Binary Search Example

Standard binary search uses O(1) auxiliary space and O(log(n+1)) comparisons. Recording all `BinaryStep` entries uses O(log(n+1)) records, while invariant audits scanning n elements per row can cost O(n log(n+1)) time.

### BFS Example

Standard BFS takes O(V+E) time and O(V) extra space with adjacency lists. Yet the demo snapshots the queue on every pop. Since the queue can reach O(V), **recording full queue snapshots across V steps can take O(V²) trace time/space** beyond base BFS cost.

Hence full-queue trace tables fit **small graphs and learning/debugging**; production systems should cap events, log deltas, or sample.

### Requirements for Reliable Replay

- Fix input, configuration, seed, and code version.
- Specify neighbor/pivot/tie-breaking order.
- Attach step IDs, task IDs, and event types.
- Record distinct **before/after** values rather than mutable references that mutate later.
- Under concurrency, record ordering relationships and thread/task IDs; wall-clock timestamps alone cannot capture full happens-before order.
- With sensitive data, never log plaintext passwords, tokens, or PII into traces.

### Do Not Enforce Determinism Where Multiple Answers Are Valid

Reordering neighbors in BFS can produce different valid parent trees with identical optimal distances. Tests should validate **the correctness contract** (distances, parent edges, reachability) rather than locking onto one pop order unless the specification demands that order.

## 13. Java 17: Program Producing Auditable State Tables

The program provides two execution paths:

- `lowerBoundTraced` returns the index and a step-by-step list with clear **before/after** snapshots. It assumes sorted input and **does not scan to validate sortedness inside the algorithm**, preserving O(log n) comparisons.
- `bfsTraced` traverses an **unweighted** undirected graph, capturing queue snapshots and discovered vertices. Adjacency lists in the demo are sorted ascending, making printed tables deterministic.
- `auditBinary` checks every row against transition formulas and invariants, then checks the result against a **linear-scan oracle**.
- `verifySortedArrays` enumerates all nondecreasing arrays of length 0..7 over `{-1,0,1}` and 5 targets `{-2,-1,0,1,2}`.
- `verifyAllGraphs` enumerates all simple undirected graphs on 1..5 vertices, compares BFS distances against **independent Floyd–Warshall**, checks parents, and replays queue traces.

Uses only the JDK. Array indexing is **0-based**; binary search intervals are half-open `[lo,hi)`; queues print with the front on the left.

**Save the code as `StateTableTraceDemo.java`:**

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class StateTableTraceDemo {

    record BinaryStep(
            int t, int loBefore, int hiBefore,
            int mid, int value, String branch,
            int loAfter, int hiAfter) {}

    record BinaryTrace(int index, List<BinaryStep> steps) {}

    record BfsStep(
            int t, int popped,
            List<Integer> queueBefore,
            List<Integer> discovered,
            List<Integer> queueAfter) {}

    record BfsTrace(
            int[] distance, int[] parent,
            List<Integer> popOrder,
            List<BfsStep> steps) {}

    static final class Counts {
        int sortedArrays;
        int binaryCases;
        int binaryRows;
        int graphs;
        int bfsRootCases;
    }

    // Sorted input is a precondition; [lo,hi) is half-open.
    static BinaryTrace lowerBoundTraced(int[] a, int key) {
        Objects.requireNonNull(a, "a");
        int lo = 0, hi = a.length;
        List<BinaryStep> steps = new ArrayList<>();

        while (lo < hi) {
            int oldLo = lo, oldHi = hi;
            int mid = lo + (hi - lo) / 2;
            int value = a[mid];
            String branch;

            if (value < key) {
                lo = mid + 1;
                branch = "lo=mid+1";
            } else {
                hi = mid;
                branch = "hi=mid";
            }

            steps.add(new BinaryStep(
                    steps.size(), oldLo, oldHi,
                    mid, value, branch, lo, hi));
        }
        return new BinaryTrace(lo, List.copyOf(steps));
    }

    static int linearLowerBound(int[] a, int key) {
        for (int i = 0; i < a.length; i++) {
            if (a[i] >= key) {
                return i;
            }
        }
        return a.length;
    }

    // Test-only: scans the whole array to audit the invariant.
    static void auditBinary(
            int[] a, int key, BinaryTrace trace) {
        int lo = 0, hi = a.length, t = 0;

        for (BinaryStep s : trace.steps()) {
            if (s.t() != t
                    || s.loBefore() != lo
                    || s.hiBefore() != hi
                    || !(lo < hi)) {
                throw new AssertionError("bad trace checkpoint");
            }
            for (int i = 0; i < lo; i++) {
                if (a[i] >= key) {
                    throw new AssertionError(
                            "left invariant broken");
                }
            }
            for (int i = hi; i < a.length; i++) {
                if (a[i] < key) {
                    throw new AssertionError(
                            "right invariant broken");
                }
            }

            int mid = lo + (hi - lo) / 2;
            int oldWidth = hi - lo;
            int nextLo = a[mid] < key ? mid + 1 : lo;
            int nextHi = a[mid] < key ? hi : mid;
            String branch = a[mid] < key
                    ? "lo=mid+1" : "hi=mid";

            if (s.mid() != mid || s.value() != a[mid]
                    || !s.branch().equals(branch)
                    || s.loAfter() != nextLo
                    || s.hiAfter() != nextHi
                    || nextHi - nextLo >= oldWidth) {
                throw new AssertionError(
                        "incorrect trace transition");
            }

            lo = nextLo;
            hi = nextHi;
            t++;
        }

        if (lo != hi || lo != trace.index()
                || lo != linearLowerBound(a, key)) {
            throw new AssertionError(
                    "wrong lower bound or termination");
        }
    }

    // Explicitly copies queue snapshots: meant for small graphs.
    static BfsTrace bfsTraced(int[][] graph, int source) {
        Objects.requireNonNull(graph, "graph");
        int n = graph.length;
        if (source < 0 || source >= n) {
            throw new IllegalArgumentException(
                    "source out of bounds");
        }

        int[] dist = new int[n];
        int[] parent = new int[n];
        Arrays.fill(dist, -1);
        Arrays.fill(parent, -1);

        ArrayDeque<Integer> queue = new ArrayDeque<>();
        List<BfsStep> steps = new ArrayList<>();
        List<Integer> order = new ArrayList<>();
        dist[source] = 0;
        queue.addLast(source);

        while (!queue.isEmpty()) {
            List<Integer> before =
                    List.copyOf(new ArrayList<>(queue));
            int u = queue.removeFirst();
            List<Integer> added = new ArrayList<>();

            for (int v : graph[u]) {
                if (dist[v] == -1) {
                    dist[v] = dist[u] + 1;
                    parent[v] = u;
                    queue.addLast(v);
                    added.add(v);
                }
            }

            order.add(u);
            steps.add(new BfsStep(
                    steps.size(), u, before,
                    List.copyOf(added),
                    List.copyOf(new ArrayList<>(queue))));
        }
        return new BfsTrace(
                dist, parent, List.copyOf(order),
                List.copyOf(steps));
    }

    // Replay snapshots for small graphs; not a production hot path.
    static void auditBfsQueue(
            int[][] graph, int source, BfsTrace trace) {
        ArrayDeque<Integer> queue = new ArrayDeque<>();
        boolean[] seen = new boolean[graph.length];
        queue.addLast(source);
        seen[source] = true;
        List<Integer> order = new ArrayList<>();

        for (BfsStep step : trace.steps()) {
            if (step.t() != order.size()
                    || !step.queueBefore().equals(
                            new ArrayList<>(queue))) {
                throw new AssertionError(
                        "BFS queue-before mismatch");
            }
            int popped = queue.removeFirst();
            if (step.popped() != popped) {
                throw new AssertionError("BFS pop mismatch");
            }
            order.add(popped);
            List<Integer> added = new ArrayList<>();

            for (int v : graph[popped]) {
                if (!seen[v]) {
                    seen[v] = true;
                    added.add(v);
                    queue.addLast(v);
                }
            }
            if (!step.discovered().equals(added)
                    || !step.queueAfter().equals(
                            new ArrayList<>(queue))) {
                throw new AssertionError(
                        "BFS state transition mismatch");
            }
        }

        if (!queue.isEmpty()
                || !order.equals(trace.popOrder())) {
            throw new AssertionError(
                    "BFS trace failed to terminate");
        }
    }

    static void enumerateSorted(
            int[] a, int at, int minimum, Counts c) {
        if (at == a.length) {
            c.sortedArrays++;
            for (int target = -2; target <= 2; target++) {
                BinaryTrace trace =
                        lowerBoundTraced(a, target);
                auditBinary(a, target, trace);
                c.binaryCases++;
                c.binaryRows += trace.steps().size();
            }
            return;
        }

        for (int value = minimum; value <= 1; value++) {
            a[at] = value;
            enumerateSorted(a, at + 1, value, c);
        }
    }

    static void verifySortedArrays(Counts c) {
        for (int n = 0; n <= 7; n++) {
            enumerateSorted(new int[n], 0, -1, c);
        }
    }

    static void verifyAllGraphs(Counts c) {
        final int INF = 1_000_000;

        // All simple undirected graphs on 1..5 vertices.
        for (int n = 1; n <= 5; n++) {
            List<int[]> edges = new ArrayList<>();
            for (int u = 0; u < n; u++) {
                for (int v = u + 1; v < n; v++) {
                    edges.add(new int[] {u, v});
                }
            }

            int graphCount = 1 << edges.size();
            for (int mask = 0; mask < graphCount; mask++) {
                boolean[][] adjacent = new boolean[n][n];
                int[][] shortest = new int[n][n];

                for (int i = 0; i < n; i++) {
                    for (int j = 0; j < n; j++) {
                        shortest[i][j] =
                                i == j ? 0 : INF;
                    }
                }

                for (int bit = 0; bit < edges.size(); bit++) {
                    if ((mask & (1 << bit)) != 0) {
                        int[] edge = edges.get(bit);
                        int u = edge[0], v = edge[1];
                        adjacent[u][v] = true;
                        adjacent[v][u] = true;
                        shortest[u][v] = 1;
                        shortest[v][u] = 1;
                    }
                }

                int[][] graph = new int[n][];
                for (int u = 0; u < n; u++) {
                    int degree = 0;
                    for (int v = 0; v < n; v++) {
                        if (adjacent[u][v]) {
                            degree++;
                        }
                    }
                    graph[u] = new int[degree];
                    int j = 0;
                    for (int v = 0; v < n; v++) {
                        if (adjacent[u][v]) {
                            graph[u][j++] = v;
                        }
                    }
                }

                // Floyd-Warshall: independent distance oracle.
                for (int k = 0; k < n; k++) {
                    for (int i = 0; i < n; i++) {
                        for (int j = 0; j < n; j++) {
                            shortest[i][j] = Math.min(
                                    shortest[i][j],
                                    shortest[i][k]
                                            + shortest[k][j]);
                        }
                    }
                }

                for (int root = 0; root < n; root++) {
                    BfsTrace trace = bfsTraced(graph, root);
                    auditBfsQueue(graph, root, trace);

                    for (int v = 0; v < n; v++) {
                        int expected = shortest[root][v]
                                == INF ? -1
                                : shortest[root][v];

                        if (trace.distance()[v] != expected) {
                            throw new AssertionError(
                                    "BFS disagrees with Floyd");
                        }
                        int parent = trace.parent()[v];
                        if (v == root || expected == -1) {
                            if (parent != -1) {
                                throw new AssertionError(
                                        "invalid root/unreachable parent");
                            }
                        } else if (parent < 0
                                || !adjacent[parent][v]
                                || trace.distance()[parent] + 1
                                   != expected) {
                            throw new AssertionError(
                                    "invalid BFS parent");
                        }
                    }
                    c.bfsRootCases++;
                }
                c.graphs++;
            }
        }
    }

    public static void main(String[] args) {
        int[] a = {1, 2, 2, 2, 4, 7};
        BinaryTrace binary = lowerBoundTraced(a, 2);

        System.out.println(
                "Lower bound trace: a="
                + Arrays.toString(a) + ", key=2");
        System.out.println(
                "t | lo | hi | mid | a[mid] | branch | newLo | newHi");
        for (BinaryStep s : binary.steps()) {
            System.out.println(
                    s.t() + " | " + s.loBefore() + " | "
                    + s.hiBefore() + " | " + s.mid() + " | "
                    + s.value() + " | " + s.branch()
                    + " | " + s.loAfter() + " | "
                    + s.hiAfter());
        }
        System.out.println(
                "lower_bound = " + binary.index()
                + "; comparisons = " + binary.steps().size());

        int[][] graph = {
                {1, 2},
                {0, 3, 4},
                {0, 4},
                {1, 5},
                {1, 2, 5},
                {3, 4}
        };
        BfsTrace bfs = bfsTraced(graph, 0);
        System.out.println("BFS trace: source=0");
        System.out.println(
                "t | pop | queue_before | discovered | queue_after");
        for (BfsStep s : bfs.steps()) {
            System.out.println(
                    s.t() + " | " + s.popped() + " | "
                    + s.queueBefore() + " | "
                    + s.discovered() + " | "
                    + s.queueAfter());
        }
        System.out.println(
                "BFS distances = "
                + Arrays.toString(bfs.distance()));
        System.out.println(
                "BFS parents = "
                + Arrays.toString(bfs.parent()));
        System.out.println(
                "BFS pop order = " + bfs.popOrder());

        System.out.println(
                "empty lower bound = "
                + lowerBoundTraced(new int[0], 2).index());
        try {
            bfsTraced(graph, 6);
            throw new AssertionError(
                    "invalid BFS source accepted");
        } catch (IllegalArgumentException error) {
            System.out.println(
                    "invalid BFS source: "
                    + error.getMessage());
        }

        Counts counts = new Counts();
        verifySortedArrays(counts);
        verifyAllGraphs(counts);
        if (counts.sortedArrays != 120
                || counts.binaryCases != 600
                || counts.binaryRows != 1561
                || counts.graphs != 1099
                || counts.bfsRootCases != 5405) {
            throw new AssertionError(
                    "exhaustive counts mismatch");
        }
        System.out.println(
                "sorted arrays audited = "
                + counts.sortedArrays);
        System.out.println(
                "binary search target cases = "
                + counts.binaryCases);
        System.out.println(
                "binary trace rows audited = "
                + counts.binaryRows);
        System.out.println(
                "undirected graphs audited = "
                + counts.graphs);
        System.out.println(
                "BFS root cases audited = "
                + counts.bfsRootCases);
        System.out.println("all checks passed = true");
    }
}
~~~

### Compile and Run Commands

~~~bash
javac StateTableTraceDemo.java
java StateTableTraceDemo
~~~

### Expected Stdout, Line for Line

~~~text
Lower bound trace: a=[1, 2, 2, 2, 4, 7], key=2
t | lo | hi | mid | a[mid] | branch | newLo | newHi
0 | 0 | 6 | 3 | 2 | hi=mid | 0 | 3
1 | 0 | 3 | 1 | 2 | hi=mid | 0 | 1
2 | 0 | 1 | 0 | 1 | lo=mid+1 | 1 | 1
lower_bound = 1; comparisons = 3
BFS trace: source=0
t | pop | queue_before | discovered | queue_after
0 | 0 | [0] | [1, 2] | [1, 2]
1 | 1 | [1, 2] | [3, 4] | [2, 3, 4]
2 | 2 | [2, 3, 4] | [] | [3, 4]
3 | 3 | [3, 4] | [5] | [4, 5]
4 | 4 | [4, 5] | [] | [5]
5 | 5 | [5] | [] | []
BFS distances = [0, 1, 1, 2, 2, 3]
BFS parents = [-1, 0, 0, 1, 1, 3]
BFS pop order = [0, 1, 2, 3, 4, 5]
empty lower bound = 0
invalid BFS source: source out of bounds
sorted arrays audited = 120
binary search target cases = 600
binary trace rows audited = 1561
undirected graphs audited = 1099
BFS root cases audited = 5405
all checks passed = true
~~~

Output depends on neither **CPU timing, random seeds, nor thread scheduling**; every table is generated in completely deterministic order.

## 14. Why Is Auditing a State Table More Reliable Than Checking Only Final Output?

### Binary Search Results

In `lowerBoundTraced`, each `BinaryStep` record contains:

~~~text
turn
lo_before
hi_before
mid
inspected_value
branch
lo_after
hi_after
~~~

This catches transition flaws **before** the final output manifests a mistake. `auditBinary` reads back every row and verifies transitions and invariants from scratch.

### Yet Testing Must Not Reuse the Same Algorithm

`auditBinary` verifies internal table consistency. To guard against both the algorithm and the checker sharing the same bug, the program also runs `linearLowerBound` — **scanning left to right** for the first element ≥key. That oracle uses a strategy independent of bisection.

### BFS Results

`auditBfsQueue` replays neighbor discovery to verify `before/discovered/after`. Additionally, the program runs **Floyd–Warshall** on small graphs to compute shortest distances independently of BFS. It also checks that every parent uses an actual edge and sits at distance one less.

This combination is far stronger than comparing a result array against output printed by the same code.

### What Is Not Tested

The program does not benchmark large-graph performance, validate malformed adjacency structures on every line, or handle weighted edges. `bfsTraced` assumes adjacency entries are valid vertex indices; untrusted external input must be validated at system boundaries.

## 15. Exhaustive Small-Case Test Suite

### All Sorted Arrays of Length 0..7

Values are picked from `{-1,0,1}` with repetitions allowed. Arrays must be **nondecreasing**, so the count of length-n arrays is the multiset count:

~~~text
C(n+2,2)
~~~

Summing n=0..7:

~~~text
1+3+6+10+15+21+28+36
= 120 arrays
~~~

For each array, test five keys `{-2,-1,0,1,2}`:

~~~text
120 * 5 = 600 lower_bound cases
~~~

Total binary-search loop iterations logged:

~~~text
1561 BinaryStep rows
~~~

Each case verifies the answer against the linear oracle, every checkpoint against the invariant, and strict narrowing of the search width. Covers empty arrays, all-equal arrays, keys below min, keys above max, and duplicates.

### All Simple Undirected Graphs on 1..5 Vertices

An undirected graph without self-loops has `n(n−1)/2` possible edges. Each edge is present or absent, so the graph count on n vertices is:

~~~text
2^(n*(n-1)/2)
~~~

Total graphs:

~~~text
n=1:    1
n=2:    2
n=3:    8
n=4:   64
n=5: 1024

total = 1099 graphs
~~~

For every graph, run BFS from **every root**:

~~~text
1*1 + 2*2 + 8*3 + 64*4 + 1024*5
= 5405 root cases
~~~

Floyd–Warshall computes all-pairs shortest distances as an independent oracle, covering disconnected graphs too. For unreachable vertices, `dist` must be −1 and `parent` −1. For reachable non-root vertices, `parent` must be directly adjacent with distance exactly one smaller.

### Is Tracing One Run Enough?

**No.** The main table illustrates one concrete run to diagnose causes and understand steps. The exhaustive suite verifies **many runs** and still complements general invariant proofs.

## 16. Finding Bugs via the First Divergent Row

A debugging workflow using state tables:

1. Pick the **smallest input reproducing the bug**; shrink size while keeping the failure.
2. Confirm exact preconditions and expected output.
3. Build a trace table with consistent checkpoints.
4. Compute an **expected** table from transition rules/invariants or an independent oracle.
5. Compare actual vs. expected tables **row by row**.
6. Locate **the first divergent row**; the bug usually lives in the operation producing that row.
7. Fix the code, then rerun the minimal reproducer and full regression suite.

### Binary Search Bug Example

Suppose `hi=mid` is changed to `hi=mid−1` in a half-open function. Row t=0 may still look plausible, yet at t=1 or t=2 a valid candidate gets dropped. Comparing `hi_after` against the invariant catches it immediately.

### BFS Bug Example

Marking `visited[v]` on pop rather than enqueue without queue deduplication: in the trace, the same vertex appears **twice in the queue**, especially when multiple paths reach it. The `newly_enqueued` column reveals it rapidly.

### Regression Tests

Once fixed, save the **failing input** in the test suite. Bugs typically live on edge conditions (duplicates, empty arrays, disconnected vertices), so re-running only a "happy" sample is insufficient.

### Tracing Must Not Alter Semantics

Adding `println`, sleeps, or locks purely for logging can alter thread interleavings in concurrent programs. Under concurrency, bugs can vanish when debugging is enabled (heisenbugs). Use low-overhead logs, event IDs, and race-detection tools when needed.

## 17. Common Mistakes When Designing State Tables

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Omitting preconditions | Trace runs on invalid input | State sortedness/graph rules |
| Leaving 0/1-based undefined | Off-by-one confusion | State index convention |
| Mixing before/after variables in one column | Cannot read state transitions | Separate `_before/_after` |
| Recording only final output | Cannot locate faulty step | Add step checkpoints |
| Using `mid=(lo+hi)/2` | Overflow risk | Use `lo+(hi-lo)/2` |
| Using `hi=mid−1` in half-open `lower_bound` | Drops valid candidate | Keep `hi=mid` |
| Forgetting `hi=n` is a sentinel | Invalid `a[n]` read | Read `a[mid]` only when `lo<hi` |
| Omitting branch taken | Update appears unexplained | Log inspected value/branch |
| Not checking `width` shrinks | Infinite loop risk | Track `hi−lo` |
| Taking queue snapshot after pop while labeling it before | Misreads BFS behavior | Lock checkpoint timing |
| Marking BFS visited on pop | Duplicate enqueues | Mark on enqueue |
| Leaving neighbor order unspecified in text comparisons | Unstable diffs | Sort or document order |
| Storing mutable references as snapshots | History mutates later | Proper deep/shallow copies |
| Dumping huge arrays each step | O(Tn) overhead | Log deltas or sample |
| Omitting task IDs in parallel traces | Interleaved events become unreadable | Correlation IDs |
| Asserting bit-exact float logs across reorderings | Rounding differences | Define tolerance/order |
| Calling a trace a proof for all inputs | Overclaiming | Combine invariants + tests |
| Reusing the same algorithm as oracle | Shared bugs slip through | Linear scan / Floyd |
| Testing only one input without duplicates | Misses boundary bugs | Include adversarial cases |
| Leaving logging inside benchmarks | Distorts runtime | Benchmark separately |
| Logging sensitive payloads | Data exposure risk | Redact/sanitize |
| Unbounded trace logs | Exhausts RAM/disk | Event caps / retention |
| Using wall-clock time as total order of distributed events | Wrong ordering conclusions | Sequence numbers / happens-before |
| Omitting termination measure | Unproved termination | Track progress metric |

### Self-Audit Every Row Before Using It

For each row, ask:

~~~text
1. Does State BEFORE match the previous row's State AFTER?
2. Does Branch match the condition evaluated on BEFORE?
3. Does AFTER match the exact effect of Branch?
4. Does the invariant still hold?
5. Did a progress measure move strictly in the right direction?
~~~

When all five hold, the table is not merely "notes" — it is a step-by-step verification tool for every state transition.

## 18. Practice Exercises and Summary

### Exercises

1. Define an algorithm execution and an execution trace.
2. Contrast a state table with final output.
3. Choose checkpoints for a two-variable `while` loop.
4. Explain why separating before/after state matters.
5. Fill out the `lower_bound` table for `[1,2,2,2,4,7]`, `key=2`.
6. Explain why the result is not index 2 or 3.
7. Sketch the half-open interval `[lo,hi)` after each iteration.
8. Prove `hi=n` never leads to reading `a[n]`.
9. Explain why `hi=mid` is right for `lower_bound`.
10. Construct an input where `hi=mid−1` returns the wrong answer.
11. Prove the three parts of the binary-search invariant.
12. Prove `width=hi−lo` decreases strictly.
13. Build the trace table for `key=5` on the sample array.
14. Build the trace table for `key=8` and verify returning `n`.
15. Trace an empty array (0 iterations).
16. Write a linear-scan oracle for lower bound.
17. Generate all sorted arrays up to length 5 over `{-1,0,1}`.
18. Exhaustively check all targets on those arrays.
19. Fill out the queue before/after-pop table for the lesson's BFS graph.
20. Compute `dist,parent` at each discovery event.
21. Explain why vertex 4 is not re-enqueued from vertex 2.
22. Explain why vertex 5 is not re-enqueued from vertex 4.
23. Reconstruct a shortest path 0→5 from `parent`.
24. Permute neighbor orders and observe `popOrder` changing.
25. Prove BFS distances remain exact regardless of neighbor ordering.
26. Change BFS source to 5 and fill out the new table.
27. Construct a graph with an isolated vertex and verify `dist=-1`.
28. Implement delta logging instead of copying the full queue.
29. Compare O(V+E) BFS cost against O(V²+E) full-queue trace cost.
30. Inject an intentional mark-on-pop BFS bug and find the first divergent row.
31. Use Floyd–Warshall to cross-check BFS on small graphs.
32. Count simple undirected graphs on n=4 vertices (64).
33. Explain the total of 1,099 graphs for n=1..5.
34. Explain the total of 5,405 BFS root cases.
35. Design a diff procedure comparing two tables by step ID.
36. How must arrays/objects be copied to form an immutable snapshot?
37. Build a two-pointers table with condition and action columns.
38. Build a Fibonacci DP table showing dependent values.
39. Build a Dijkstra trace table with extract-min and relax rows.
40. Explain how to trace Union-Find with path compression.
41. Why isn't one trace enough to prove correctness?
42. Why is an independent oracle better than checking code against itself?
43. Construct a minimal input for an off-by-one bug.
44. Turn that bug into a regression test after fixing it.
45. Contrast debug tracing with performance benchmarking.
46. Compute log size when each step copies n elements.
47. Describe how to cap logs and avoid recording sensitive data.
48. Describe difficulties in tracing multiple threads over time.
49. Write a precondition/invariant/transition/termination checklist for an algorithm of your choice.
50. Compare manual tracing, structured logs, and a debugger on the same problem.

### Final Checklist

- Did you record the **concrete input** and preconditions?
- Did you pick a single-row checkpoint and consistent before/after order?
- Are indexing, closed/half-open intervals, and sentinels standardized?
- Is there a column showing the **branch condition**?
- Does each row reflect exact **state transitions** of the algorithm?
- Are invariants checked before/after steps?
- Is there a measure proving loop termination?
- On exit, does the postcondition follow from the final state?
- For queues/heaps/maps, are snapshots safe from later mutation?
- Under concurrency, are event/task IDs and ordering logged properly?
- Are huge full-state dumps and sensitive data avoided?
- Are an independent oracle and multi-input tests used beyond a single trace?
- Are failing inputs saved as regression tests?
- Is tracing kept separate from profiling/benchmarking?

**Conclusion:** building a state table turns an opaque execution into a sequence of **step-by-step verifiable transitions**. Start from inputs and preconditions, fix checkpoints, record before/branch/after, track invariants and termination conditions, and compare against independent oracles. For `lower_bound`, the table shows candidate intervals narrowing without dropping the earliest match; for BFS, it shows the queue and duplicate-free discoveries. A trace helps **understand and diagnose a single run**, whereas general correctness rests on **invariant proofs and broad testing**.
