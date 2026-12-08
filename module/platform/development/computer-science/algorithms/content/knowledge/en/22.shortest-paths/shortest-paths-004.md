# Dijkstra with Priority Queue and Stale Records

## 1. What Problem Does Dijkstra Solve?

Given a graph \(G=(V,E)\) with source vertex `s` and **nonnegative** edge weights. The **single-source shortest paths** problem asks for the minimum total weight of a path from `s` to each vertex `v`. Let \(\delta(s,v)\) be the optimal length, or \(+\infty\) if no path exists; the result is:

\[
dist[v]=\delta(s,v).
\]

Unlike **unweighted BFS**, Dijkstra does not prioritize the fewest edges, but rather **the smallest currently known total weight**. A path of many cheap edges can be better than one expensive edge. To pick the candidate with the smallest distance, we use a **min-priority queue** (min-heap).

In **Java 17**, `PriorityQueue` provides `offer` and `poll` according to a comparator's ordering, yet **has no direct `decrease-key` operation** to lower the key of an element already inside the heap. Thus the standard implementation uses **lazy duplicate records**:

1. When a better path to `v` is found, update `dist[v]`.
2. Insert **a new record `(v, dist[v])`** into `PriorityQueue`, without modifying the old record.
3. When popping `(u, d)`, if `d` **differs from current `dist[u]`**, it is a **stale/outdated record**: skip it immediately.
4. Only when `d==dist[u]`, iterate over `u`'s adjacent edges to try improving distances to other vertices.

The most important point of this lesson: **a vertex may appear multiple times in the heap**, while its official best distance so far lives only in the `dist` array. The heap stores snapshots **at `offer` time**, and does not automatically synchronize old records when `dist` changes.

## 2. Input and Output Contract

This lesson uses:
- A **directed** graph with vertices `0..n−1`, source `s` in that range.
- Nonnegative integer weights, **allowing 0**, parallel edges, and self-loops.
- Graph connectivity is not required. Unreachable vertices retain distance **INF**.
- Java uses `long` for distances and weights. **`Long.MAX_VALUE`** is reserved as `INF`, not a finite distance.
- The program requires every distance addition performed not to overflow `long` and to produce a result strictly less than `Long.MAX_VALUE`; on violation it **throws an arithmetic error**, rather than silently returning wrong values.
- If an undirected graph is needed, **two opposite directed arcs** must be added for each undirected edge.

Three data structures are maintained:
- **`distance[v]`**: best tentative distance known so far from `s` to `v`.
- **`parent[v]`**: vertex immediately before `v` on a best-known path, used for backtracking.
- **`PriorityQueue<State>`**: multiple immutable `State(vertex,distance)` records, which may include stale records.

**Do not confuse with BFS's `visited`.** A vertex discovered for the first time is **not necessarily** at its optimal distance yet. Only when its current record is polled as the minimum from the heap does Dijkstra prove its distance optimal via the nonnegativity condition.

If the problem only needs **one shortest path**, `parent` keeps one outcome on ties. If **all shortest paths** or paths with a secondary criterion such as fewest edges are needed, the `parent`-storing rule must be extended.

## 3. Relaxation: The Source That Generates New Records

Suppose we are processing vertex `u` at distance `d` and there is an edge `u→v` of weight `w≥0`. Then:

\[
candidate=d+w.
\]

If `candidate<dist[v]`, the new path improves the distance to `v`, so we perform:

\[
dist[v]\gets candidate,\qquad parent[v]\gets u.
\]

With Java `PriorityQueue`, **do not forget to `offer` the new record**:

~~~java
long candidate = Math.addExact(currentDistance, edge.weight());
if (candidate < distance[v]) {
    distance[v] = candidate;
    parent[v] = u;
    pq.offer(new State(v, candidate));
}
~~~

The **strict `<`** sign is critical. If `candidate==dist[v]`, we already have a path of equal cost and need not offer another entry. Using `<=` on a **zero-weight cycle** can generate infinitely many equal records, and `parent` can bounce back and forth or form cycles.

**Marking `visited` immediately on `offer`** and rejecting all subsequent updates to `v` is a bug: Dijkstra must allow multiple improvements before a distance is settled.

## 4. How Stale Records Appear

Consider the directed graph:

~~~text
0 -> 1 (10)
0 -> 2 (1)
2 -> 1 (1)
~~~

Source `s=0`. Initially `distance[0]=0`, others are `INF`. After processing 0:
- Edge `0→1` gives `candidate=10`, so `distance[1]=10`; offer `(1,10)`.
- Edge `0→2` gives `candidate=1`, so `distance[2]=1`; offer `(2,1)`.

The heap pops `(2,1)` before `(1,10)`. From 2 to 1 with weight 1, `candidate=2<10`. We **lower `distance[1]` to 2** and offer **`(1,2)`**.

At this moment the heap contains both:

~~~text
(1,2)    : current valid record
(1,10)   : old record, now stale
~~~

Java `PriorityQueue` does not mutate `(1,10)` into `(1,2)`. Record `(1,2)` is polled first and processed. When `(1,10)` is later polled, check:

~~~java
State top = pq.poll();
int u = top.vertex();
if (top.distance() != distance[u]) {
    continue;    // Stale: do not examine outgoing edges from u.
}
~~~

Since `10 != distance[1]=2`, skip the stale record. This is **lazy deletion**: there is no need to search/remove the record from the heap upon improvement; leave it there and discard it when polled.

**Why not mutate the key directly?** `PriorityQueue` does not re-heapify when an element's fields or values referenced by the comparator change. Never store just vertex IDs and have the comparator read directly from a **mutable** `distance[]` array. Use an **immutable** `State` with a fixed key and offer a new record.

In the strict-update variant, every stale record has `poppedDistance > current distance[u]`. Thus one could check `>` instead of `!=`; `!=` directly expresses the mismatch and is the pattern used in this lesson.

## 5. Complete Pseudocode

~~~text
for each vertex v:
    dist[v] = INF
    parent[v] = -1

dist[source] = 0
pq = min-heap ordered by (distance, vertexId)
pq.offer((source, 0))

while pq not empty:
    (u, poppedDistance) = pq.poll()

    if poppedDistance != dist[u]:
        continue    // Skip stale record, do not relax.

    for each edge u -> v of weight w:
        candidate = poppedDistance + w
        if candidate < dist[v]:
            dist[v] = candidate
            parent[v] = u
            pq.offer((v, candidate))

return dist, parent
~~~

Invariants to preserve:
- When offering `(v,d)`, `d` is the length of **an actual path** from source to `v`.
- `distance[v]` is the best value found so far, only **decreasing**, never increasing.
- Every successful relaxation must **offer** a new record.
- Every poll must **check for stale before scanning neighbors**.
- No vertex is marked “settled” **merely because it was just enqueued**.
- With nonnegative weights, each reachable vertex has **exactly one valid poll** over the full run; any other records for that vertex, if any, are stale.

Do not use a FIFO queue when edges can have differing weights; FIFO order is only valid for **fewest edges** or uniform edge costs.

## 6. Example with Multiple Stale Records: Eight-Vertex Graph

Use a directed graph with vertices `0..7`, source 0. There are 14 arcs in the following order:

| Arc | Weight | Role |
|---|---:|---|
| 0→1 | 10 | Creates initial record (1,10) |
| 0→2 | 1 | Cheap path to 2 |
| 0→3 | 20 | Creates initial record (3,20) |
| 2→1 | 1 | Lowers 1 from 10 to 2 |
| 2→3 | 8 | Tentatively lowers 3 from 20 to 9 |
| 2→5 | 15 | Tentatively reaches 5 at 16 |
| 1→3 | 2 | Lowers 3 from 9 to 4 |
| 1→4 | 10 | Tentatively reaches 4 at 12 |
| 3→4 | 3 | Lowers 4 to 7 |
| 3→5 | 12 | Tied path to 5 at 16, no improvement |
| 4→5 | 2 | Lowers 5 to 9 |
| 4→6 | 9 | Tentatively reaches 6 at 16 |
| 5→6 | 1 | Lowers 6 to 10 |
| 4→3 | 0 | Zero-weight edge, produces no improvement |

Vertex 7 has no path from 0. Key improvements:

~~~text
dist[1]: INF -> 10 -> 2
dist[3]: INF -> 20 -> 9 -> 4
dist[4]: INF -> 12 -> 7
dist[5]: INF -> 16 -> 9
dist[6]: INF -> 16 -> 10
~~~

### 6.1. Order of Popping Records from the Heap

The min-heap orders by **(increasing distance, increasing vertexId on ties)** as in the Java example.

| Poll | Record | Current Distance | Conclusion |
|---:|---|---:|---|
| 1 | (0,0) | 0 | Valid, creates three candidates |
| 2 | (2,1) | 1 | Valid, improves 1, 3 and discovers 5 |
| 3 | (1,2) | 2 | Valid, improves 3, discovers 4 |
| 4 | (3,4) | 4 | Valid, improves 4 |
| 5 | (4,7) | 7 | Valid, improves 5, discovers 6 |
| 6 | (3,9) | **4** | **Stale** |
| 7 | (5,9) | 9 | Valid, improves 6 |
| 8 | (1,10) | **2** | **Stale** |
| 9 | (6,10) | 10 | Valid |
| 10 | (4,12) | **7** | **Stale** |
| 11 | (5,16) | **9** | **Stale** |
| 12 | (6,16) | **10** | **Stale** |
| 13 | (3,20) | **4** | **Stale** |

Six stale records:

~~~text
(3@9->4), (1@10->2), (4@12->7),
(5@16->9), (6@16->10), (3@20->4)
~~~

Notation `(v@old→new)` means the heap held old distance `old` for `v` while `distance[v]` had already become `new`.

### 6.2. Shortest-Path Answer

~~~text
distance = [0, 2, 1, 4, 7, 9, 10, INF]
parent   = [-1, 2, 0, 1, 3, 4, 5, -1]

Path to 6:
0 -> 2 -> 1 -> 3 -> 4 -> 5 -> 6
Cost: 1 + 1 + 2 + 3 + 2 + 1 = 10

Path to 7: none.
~~~

In this run:
- **13 offers**: one source record + 12 successful relaxations.
- **13 polls**: runs until the heap is empty, so polls equal offers.
- **6 stale pops**: six outdated records.
- **7 valid pops**: the 7 reachable vertices `0..6`.

**Count accurately:** the number of stale records is **not** the number of unreachable vertices; vertex 3 has **two** stale records, while vertex 7 is never offered at all.

## 7. Proof of Correctness with Nonnegative Weights

### 7.1. Tentative Distances Always Have a Witnessing Path

The source has `distance[s]=0` via the empty path. Each improvement to `distance[v]` comes from `distance[u]` plus the weight of edge `u→v`, so it corresponds to an already discovered path from `s` to `v`.

Therefore every finite `distance[v]` is **no smaller than** the true optimal distance:

\[
distance[v]\ge \delta(s,v).
\]

Values can decrease when better paths are found, but the algorithm cannot “invent” a path shorter than all existing paths.

### 7.2. On a Minimum Valid Pop, the Distance Is Already Optimal

Suppose we just popped vertex `u` with a record matching `distance[u]`, the smallest among pending records, yet there existed an actual path from `s` to `u` with strictly smaller cost.

Consider on that shorter path the **first unsettled vertex** at that moment; call it `y`, and let `x` be the settled vertex before `y`. When `x` was processed, edge `x→y` was relaxed. By nonnegativity, `y`'s candidate cannot exceed the prefix length of the supposedly shorter path. Hence there must exist a current record for `y` with distance **strictly smaller** than `distance[u]`, which should have been polled before `u`. This contradicts the min-heap property.

Thus whenever a vertex is validly popped:

\[
distance[u]=\delta(s,u).
\]

With **0-weight** edges, several vertices may share equal distances and tie-breaking pop order can vary, yet no path through unprocessed vertices can yield a **smaller distance** than a settled vertex.

### 7.3. Skipping Stale Records Is Safe

When a record `(u,old)` is stale, `distance[u]` has already been improved to a value **smaller than `old`**, and the new record was already offered.

Relaxing all edges from the better value produces candidates **no greater** than those computed from `old`, because edge weights are nonnegative. The new record is processed either before or already ahead of the old record. Thus skipping `old` never loses an opportunity to find a shorter path.

Consequently, once the heap is empty, every reachable vertex has been processed at its optimal distance; unreachable vertices remain `INF`. The algorithm computes the entire shortest-distance array accurately.

**Scope of the proof:** edges must be **nonnegative**. If negative weights are allowed, a vertex already polled can later be improved via a path containing negative edges. That is no longer Dijkstra with its settling guarantee and stated complexity.

## 8. Why Marking `visited` on Enqueue Is Wrong

Using the same graph:

~~~text
0 -> 1 (10), 0 -> 2 (1), 2 -> 1 (1)
~~~

If upon inspecting edge `0→1` we set `visited[1]=true` and forbid further updates to 1, the result returns `distance[1]=10`, whereas path `0→2→1` costs **2**.

This contrasts with unweighted BFS: in BFS, the first discovery already achieves the fewest steps because all arcs cost the same; in Dijkstra, the first discovery can come from a high-weight arc.

A separate boolean **`settled[u]`** can be used, but `settled[u]=true` may only be set **after a valid pop**, never upon offering. In the lesson's demo, the stale check suffices and `settled` is optional.

**Note:** omitting the stale check while still relaxing using the latest `distance[u]` might still return right distances in some variants while rescanning many edges needlessly; that is no reason to omit the stale check. If you combine using the record's old distance for expansion with erroneous settling/target-stopping logic, the consequences can be far worse than performance loss.

## 9. Distance Ties, Zero-Weight Edges, and `parent`

Zero-weight edges are completely valid in Dijkstra. When two paths share the same total weight, the program keeps the **first `parent`** leading to the best known value because it only relaxes when `candidate<distance[v]`.

Second graph example, source 0:

~~~text
0 -> 2 (1)
0 -> 1 (1)
2 -> 3 (3)
1 -> 3 (3)
0 -> 3 (7)
3 -> 4 (0)
~~~

Result:

~~~text
distance = [0, 1, 1, 4, 4]
parent   = [-1, 0, 0, 1, 3]
pathTo(4) = [0, 1, 3, 4]
~~~

Both `0→1→3` and `0→2→3` cost 4. Java's comparator prefers the **smaller vertex ID** on equal distances, so `(1,1)` is polled before `(2,1)` even though edge `0→2` was entered first. Thus `parent[3]=1`; when the path through 2 also produces `candidate=4`, `<` does not update.

Edge `3→4` of weight 0 keeps `distance[4]=4`. The initial record `(3,7)` is skipped as stale after `distance[3]` drops to 4.

**Do not infer that `parent` yields the fewest-edge path or the globally lexicographically smallest path.** The comparator only decides how equal-distance records are handled; if the problem adds secondary criteria, design a full multi-criteria comparison model and prove it.

If `<` is changed to `<=` in relaxation, a **0-cycle** can produce endless offers even without changing values, and modifying `parent` on ties can introduce loops during backtracking.

## 10. Complete Java 17+: Lazy Heap and Stale Log

The standalone program below:
- Accepts directed edges as rows `{from,to,weight}` in `long[][]`.
- Rejects out-of-range IDs, negative weights, or graphs without a valid source.
- Uses **immutable `State` records** and a `PriorityQueue` ordered by increasing distance, then increasing vertex ID.
- Uses **`Math.addExact`** and a dedicated `INF` sentinel to avoid negative wraparound overflow.
- Relaxes on strict improvement, updates `parent`, and offers a new record.
- **Skips stale entries before traversing `graph.get(u)`** and counts statistics.
- Prints paths, distance arrays, statistics, and the stale-record log.
- Tests zero edges, ties, unreachable vertices, edgeless graphs, and invalid inputs.

Save as **DijkstraStaleRecordsDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;
import java.util.StringJoiner;

public final class DijkstraStaleRecordsDemo {
    private DijkstraStaleRecordsDemo() {
    }

    private static final long INF = Long.MAX_VALUE;

    private record Edge(int to, long weight) {
    }

    private record State(int vertex, long distance) {
    }

    public record Result(
            long[] distance, int[] parent,
            long offers, long polls, long stalePops,
            long improvements, List<String> staleLog) {
    }

    public static Result shortestPaths(
            int vertexCount, long[][] edges, int source) {
        if (vertexCount <= 0 || edges == null
                || source < 0 || source >= vertexCount) {
            throw new IllegalArgumentException(
                    "Need a nonempty graph and a valid source");
        }

        List<List<Edge>> graph = new ArrayList<>();
        for (int v = 0; v < vertexCount; v++) {
            graph.add(new ArrayList<>());
        }

        for (long[] row : edges) {
            if (row == null || row.length != 3) {
                throw new IllegalArgumentException(
                        "Each edge needs from, to, weight");
            }

            long from = row[0];
            long to = row[1];
            long weight = row[2];

            if (from < 0 || from >= vertexCount
                    || to < 0 || to >= vertexCount
                    || weight < 0) {
                throw new IllegalArgumentException(
                        "Vertex out of range or negative weight");
            }

            graph.get((int) from).add(
                    new Edge((int) to, weight));
        }

        long[] distance = new long[vertexCount];
        int[] parent = new int[vertexCount];
        Arrays.fill(distance, INF);
        Arrays.fill(parent, -1);

        Comparator<State> byDistance = Comparator
                .comparingLong(State::distance)
                .thenComparingInt(State::vertex);

        PriorityQueue<State> pq = new PriorityQueue<>(byDistance);
        distance[source] = 0;
        pq.offer(new State(source, 0));

        long offers = 1;
        long polls = 0;
        long stalePops = 0;
        long improvements = 0;
        List<String> staleLog = new ArrayList<>();

        while (!pq.isEmpty()) {
            State top = pq.poll();
            polls++;

            int u = top.vertex();

            // Expand only from the current distance.
            if (top.distance() != distance[u]) {
                stalePops++;
                staleLog.add("(" + u + "@"
                        + top.distance() + "->"
                        + distance[u] + ")");
                continue;
            }

            for (Edge edge : graph.get(u)) {
                // long overflow must error, never wrap negative.
                long candidate = Math.addExact(
                        top.distance(), edge.weight());

                if (candidate == INF) {
                    throw new ArithmeticException(
                            "Finite path conflicts with INF sentinel");
                }

                int v = edge.to();
                if (candidate < distance[v]) {
                    distance[v] = candidate;
                    parent[v] = u;

                    pq.offer(new State(v, candidate));
                    offers++;
                    improvements++;
                }
            }
        }

        return new Result(
                distance, parent, offers, polls,
                stalePops, improvements, List.copyOf(staleLog));
    }

    public static List<Integer> pathTo(Result result, int target) {
        if (result == null || target < 0
                || target >= result.distance().length) {
            throw new IllegalArgumentException("Invalid target");
        }

        if (result.distance()[target] == INF) {
            return List.of();
        }

        List<Integer> reversed = new ArrayList<>();
        for (int at = target; at != -1; at = result.parent()[at]) {
            reversed.add(at);
        }

        Collections.reverse(reversed);
        return List.copyOf(reversed);
    }

    private static String formatDistances(long[] distance) {
        StringJoiner joined = new StringJoiner(", ", "[", "]");
        for (long value : distance) {
            joined.add(value == INF ? "INF" : Long.toString(value));
        }
        return joined.toString();
    }

    public static void main(String[] args) {
        long[][] mainEdges = {
                {0, 1, 10}, {0, 2, 1}, {0, 3, 20},
                {2, 1, 1}, {2, 3, 8}, {2, 5, 15},
                {1, 3, 2}, {1, 4, 10},
                {3, 4, 3}, {3, 5, 12},
                {4, 5, 2}, {4, 6, 9},
                {5, 6, 1}, {4, 3, 0}
        };

        Result main = shortestPaths(8, mainEdges, 0);
        System.out.println("Main distances: "
                + formatDistances(main.distance()));
        System.out.println("Main parent: "
                + Arrays.toString(main.parent()));
        System.out.println("Main path to 6: " + pathTo(main, 6));
        System.out.println("Main path to 7: " + pathTo(main, 7));
        System.out.println("Main heap offers: " + main.offers());
        System.out.println("Main heap polls: " + main.polls());
        System.out.println("Main stale records: " + main.stalePops());
        System.out.println("Main improvements: " + main.improvements());
        System.out.println("Main stale log: " + main.staleLog());

        long[][] tieEdges = {
                {0, 2, 1}, {0, 1, 1},
                {2, 3, 3}, {1, 3, 3},
                {0, 3, 7}, {3, 4, 0}
        };

        Result tie = shortestPaths(5, tieEdges, 0);
        System.out.println("Tie distances: "
                + formatDistances(tie.distance()));
        System.out.println("Tie path to 4: " + pathTo(tie, 4));
        System.out.println("Tie stale records: " + tie.stalePops());

        Result zero = shortestPaths(
                1, new long[][] {{0, 0, 0}}, 0);
        System.out.println("Zero self-loop: "
                + formatDistances(zero.distance()));

        Result noEdges = shortestPaths(
                3, new long[][] {}, 2);
        System.out.println("No edges from 2: "
                + formatDistances(noEdges.distance()));

        try {
            shortestPaths(2, new long[][] {{0, 1, -1}}, 0);
            System.out.println("Negative weight: accepted");
        } catch (IllegalArgumentException expected) {
            System.out.println("Negative weight: rejected");
        }

        try {
            shortestPaths(0, new long[][] {}, 0);
            System.out.println("Empty graph: accepted");
        } catch (IllegalArgumentException expected) {
            System.out.println("Empty graph: rejected");
        }
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac -encoding UTF-8 DijkstraStaleRecordsDemo.java
java DijkstraStaleRecordsDemo
~~~

**Exact stdout per code and comparator order:**

~~~text
Main distances: [0, 2, 1, 4, 7, 9, 10, INF]
Main parent: [-1, 2, 0, 1, 3, 4, 5, -1]
Main path to 6: [0, 2, 1, 3, 4, 5, 6]
Main path to 7: []
Main heap offers: 13
Main heap polls: 13
Main stale records: 6
Main improvements: 12
Main stale log: [(3@9->4), (1@10->2), (4@12->7), (5@16->9), (6@16->10), (3@20->4)]
Tie distances: [0, 1, 1, 4, 4]
Tie path to 4: [0, 1, 3, 4]
Tie stale records: 1
Zero self-loop: [0]
No edges from 2: [INF, INF, 0]
Negative weight: rejected
Empty graph: rejected
~~~

### 10.1. Meaning of the Counters

- **offers** counts how many heap records were created, including the source record.
- **improvements** counts relaxations where `candidate<distance[v]`; since the source is offered separately, **`offers=improvements+1`**.
- **polls** counts pops, including valid and stale records; when running until the heap empties, **`polls=offers`**.
- **stalePops** increments when `poppedDistance!=distance[u]`; this branch **does not scan edges**.
- **staleLog** is purely illustrative; in production without debugging, omit the log to avoid allocating many strings.

In the main example, `polls−stalePops=13−6=7`, matching the number of vertices reachable from the source.

### 10.2. Comparator Rules

Do not write expressions like:

~~~java
(a, b) -> (int) (a.distance() - b.distance())
~~~

because subtracting and casting to `int` can overflow and make the comparator return the wrong ordering. Use **`Comparator.comparingLong(State::distance)`** or `Long.compare`. The `.thenComparingInt(State::vertex)` part only defines deterministic tie-breaking.

If the ID tie-breaker is removed, optimal distances must still be right; however, **`parent` and the printed path** can differ when multiple equal-cost paths exist.

### 10.3. INF, Large Numbers, and Overflow

`Long.MAX_VALUE` serves as the **sentinel** for unreachable vertices. The code blocks `candidate==INF` and uses `Math.addExact` to throw on `long` overflow.

The arithmetic contract of the demo is: **every computed `candidate` sum must fall within `0..Long.MAX_VALUE−1`**. If a candidate is too large, the code may throw even if another better path exists; when extremely large weights must be supported, design a version using `BigInteger` or another distance representation, never silently turning overflow negative.

Do not perform `INF+w` inside relaxation; only vertices already pushed into the heap with finite `distance` are expanded.

### 10.4. Arrays in `Result` and Data Preservation

A Java `record` holds references to arrays; it **does not make array elements deeply immutable**. The teaching code returns arrays for easy inspection; in a production API, if you want to protect `distance` and `parent`, defensively copy when creating and returning results.

The code does not mutate the input edge list, instead building a new adjacency list. For undirected graphs, the input must include **both arcs** for each edge.

## 11. Complexity of Lazy-Records Dijkstra

Let `V` be the number of vertices, and `E` the number of **directed arcs** in the adjacency list.

- Graph construction: **O(V+E)** time and memory.
- Each valid pop expands outgoing arcs of one vertex; thanks to nonnegative weights, each reachable vertex is validly popped **once**, so total arc scans are **O(E)**.
- Each arc leads to **at most one successful relaxation** during that scan; total offers **do not exceed E+1**.
- Each `offer`/`poll` on a heap holding at most `O(E+1)` records takes **O(log(E+2))**.
- Stale check takes **O(1)** per pop.

Hence, the time upper bound:

\[
\boxed{O(V+E+E\log(E+2)).}
\]

For simple graphs with `V≥2`, since `E=O(V²)`, this is commonly written **O((V+E)log V)**. For multigraphs with many parallel arcs, `log(E+2)` more accurately reflects heap size.

Memory:
- Adjacency list `O(V+E)`.
- `distance`, `parent` arrays `O(V)`.
- `PriorityQueue` may hold **O(E)** records because stale records wait inside.
- Illustrative `staleLog` may also hold `O(E)` strings; drop it if unneeded.

Total memory **O(V+E)**, not always `O(V)` when using lazy duplicates.

**Why don't multiple records make the algorithm run forever?** Each new record corresponds to a strict distance decrease across a scanned arc, and the number of arc scans is bounded by `E`. Zero-weight cycles also do not spawn extra records when `candidate==distance[v]` because relaxation uses `<`.

## 12. Early Stopping for a Single Target

If only the shortest path to `target` is needed, you can stop **upon validly polling `target`**:

~~~text
while pq not empty:
    (u,d) = pq.poll()
    if d != dist[u]:
        continue

    if u == target:
        return dist[target]      // Settled.

    relax all outgoing edges of u
~~~

**Do not stop immediately when relaxing or offering `target`.** Example `0→1(10)`, `0→2(1)`, `2→1(1)` shows that the first discovery of `target=1` costs 10, while the true optimum is 2.

**Do not check `target` before the stale check** because a stale record of `target` might be popped. If the algorithm needs distances to **all** vertices, it must run until the heap empties; stopping at one target leaves other vertices' `distance` values potentially non-optimal.

When stopping early for a single target, **`polls=offers`** is no longer guaranteed because records may remain in the heap.

## 13. Negative Weights, Zero-One BFS, and Related Problems

| Condition | Typically Appropriate Algorithm |
|---|---|
| All edges have equal weight | **BFS** |
| Weights only 0 and 1 | **0–1 BFS** using deque |
| General nonnegative weights | **Dijkstra** using min-heap |
| Negative edges possible | **Bellman–Ford** or an algorithm proven for negative edges |
| Multiple sources, nonnegative weights | **Multi-source Dijkstra**: offer all sources at distance 0 |

Example with a negative edge: `0→1(2)`, `0→2(5)`, `2→1(−4)`, `1→3(1)`. Shortest distance to 1 is 1 via `0→2→1`; to 3 is 2. A Dijkstra that settles vertex 1 at value 2 before visiting vertex 2 settles wrongly, as the nonnegativity proof is broken.

A lazy-record variant without `settled` **may** keep updating on negative edges, yet lacks Dijkstra's proof or stated complexity; with a negative cycle it may not even terminate. Therefore the sample code **rejects every negative edge**, even if the specific graph has no negative cycle.

Multi-source Dijkstra only requires changing initialization: every source `s` has `distance[s]=0` and is offered before the `while` loop. If a problem asks for the path from a vertex **to** the nearest source in a directed graph, reverse edge directions or re-model the problem.

## 14. Undirected Graphs, Parallel Edges, and Detailed Paths

A directed graph only has arc `u→v`; moving backward `v→u` cannot be assumed. If the problem is **undirected**, each edge `u--v` of weight `w` needs both:

~~~java
{u, v, w},
{v, u, w}
~~~

**Parallel edges** with the same `u,v` but different weights are allowed. A cheaper arc can lower `dist[v]` multiple times, creating stale records. Do not drop edges with matching endpoints if they are independent edges, unless you have already proven only the smallest weight needs to be kept.

**Backtracking `pathTo`** via `parent[v]` yields a list of **vertices** on a shortest path. If there are multiple parallel arcs `u→v`, knowing only `parent[v]=u` **does not identify which weighted arc** was used. When a problem requires outputting **specific edges and weights**, store `parentEdgeId` or `parentEdgeWeight` on each successful relaxation.

The path to an unreachable `v` is the empty list per the API, whereas the path from `s` to `s` itself is **`[s]`** with total weight 0. Never use 0 as the unreachable sentinel.

## 15. Common Mistakes

1. **Marking `visited` on `offer`:** prevents later relaxations from improving a vertex.
2. **Forgetting the stale check:** rescans edges from old records, wasting time and easily breaking settling/stopping logic.
3. **Using stale `poppedDistance` to update distances when `dist[u]` is already better:** operates on outdated data.
4. **Mutating fields of a `State` already inside the heap:** Java `PriorityQueue` does not automatically re-heapify after keys change.
5. **Comparator reading a mutable `dist` array directly** instead of a fixed key inside the record.
6. **Forgetting to `offer` a new record after successful relaxation:** the heap may fail to reflect the best candidate.
7. **Using `<=` for relaxation:** zero-weight cycles can generate endless records and unstable `parent` pointers.
8. **Subtracting and casting to `int` when comparing `long`s:** overflow corrupts min-heap order.
9. **Confusing `PriorityQueue` with a FIFO queue:** it prioritizes by comparator, not insertion order.
10. **Assuming `parent` gives the fewest-edge path among tied paths:** the algorithm only minimizes total weight.
11. **Not checking `INF` before backtracking:** unreachable vertices must return a clear state.
12. **Adding large numbers without catching overflow:** fake negative values corrupt min-heap and relaxation.
13. **Allowing `candidate` to equal sentinel `INF`:** loses the ability to distinguish finite from unreachable.
14. **Using Dijkstra for negative weights** without a different algorithm/proof.
15. **Stopping as soon as `target` is discovered**, instead of on a valid poll.
16. **Confusing total `offers` or `stalePops` with vertex count:** one vertex can have multiple records.
17. **Forgetting reverse arcs when the problem specifies an undirected graph.**
18. **Not distinguishing one shortest path from all shortest paths.**
19. **Mistaking lazy-heap memory complexity for `O(V)`** instead of `O(E)` in the worst case.
20. **Not resetting `dist`, `parent`, and heap between runs**, contaminating results from a previous run.
21. **Not testing 0-edges, tied paths, and unreachable vertices**, missing comparison-operator bugs.
22. **Ignoring `long` arithmetic specifications** when receiving very large weights.
23. **Equating an edgeless graph with a vertexless graph:** a graph with a source `s` and no edges still has `distance[s]=0`.
24. **Failing to evaluate both stale records and scanned edges:** stale checks eliminate redundant adjacency scans, not the `poll` operations for stale records themselves.

## 16. Independent Testing Method

For small graphs with nonnegative weights, **Bellman–Ford** can serve as a reference:
1. Initialize `distOracle[source]=0`, other vertices `INF`.
2. Up to `V−1` loops, relax all arcs reachable from the source.
3. Compare **all distances** against Dijkstra.

Do not compare only one target vertex; stale-record bugs may affect other vertices that simple samples fail to expose.

**Recommended test suite:**
- Single vertex, no edges → `[0]`.
- Self-loop of weight 0 → `[0]`, no infinite records.
- Multiple parallel edges with different weights → best value.
- Unreachable vertex → `INF`, `path=[]`.
- Two paths to the same vertex with tied weights → exact `distance` and policy-consistent `parent`.
- 0-cycle → algorithm terminates thanks to `<` relaxation.
- Negative weight → `IllegalArgumentException` per contract.
- Zero vertices yet passing `source=0` → invalid input.
- Extremely large weights or sum exceeding `long`/sentinel → arithmetic error.
- Reversing edge input order → `distance` unchanged; `parent` may change if paths tie and comparator/relaxation policies differ.

**Statistical invariants** for the full-queue run:
- `offers=improvements+1`.
- `polls=offers`.
- `polls−stalePops` equals the number of reachable vertices.
- Every `pathTo(v)` consists of properly oriented edges whose weights sum to `distance[v]`.
- After termination, no arc `u→v` with representable total cost can still relax successfully.

With **parallel edges**, if `pathTo` only stores vertex IDs, verifying exact weight sums may require also recording the **ID/weight of the parent edge**, rather than picking an arbitrary arc among parallel `u→v` arcs.

## 17. Self-Check Exercises

**Question 1.** Why can a vertex appear multiple times in Java `PriorityQueue`?

**Answer:** Each time `distance[v]` decreases, the algorithm offers a new `State(v,newDistance)`. Old `State`s are not decreased-key in place, so they remain in the heap until polled.

**Question 2.** When must a heap record be skipped?

**Answer:** When `poppedDistance!=distance[u]`, because it is an outdated snapshot no longer representing the best path. Skip before scanning outgoing edges.

**Question 3.** Why is marking `visited` immediately on discovery wrong?

**Answer:** A vertex may be discovered first through a high-weight path and improved later. For example, `0→1(10)` yet `0→2→1` costs only 2.

**Question 4.** For the lesson's 8-vertex graph, what are `offers`, `polls`, and `stalePops`?

**Answer:** **13, 13, and 6** respectively, with 7 valid polls for vertices `0..6`; vertex 7 is unreachable.

**Question 5.** Why not use `candidate<=distance[v]` to offer?

**Answer:** Equal-cost paths do not improve the result; on a 0-cycle it can spawn infinitely many equal records and make `parent` hard to control.

**Question 6.** Do weight-0 edges make Dijkstra wrong?

**Answer:** No. All weights remain nonnegative, so vertex-settling proofs hold; they merely create equal-distance cases.

**Question 7.** Why must the comparator not rely on mutable keys?

**Answer:** `PriorityQueue` does not re-adjust the heap when keys of elements inside the heap change; snapshot distances stored in immutable `State`s must be used.

**Question 8.** Can we terminate right when relaxing into `target`?

**Answer:** No. Wait until `target` is **validly polled** at the minimum key; a better path may be found before then.

**Question 9.** With negative edges, is lazy Dijkstra without `settled` sufficient?

**Answer:** No. Dijkstra's proof and time bound require nonnegative weights. Switch to an algorithm supporting negative edges like Bellman–Ford when appropriate.

**Question 10.** What is the complexity of Dijkstra with a lazy heap?

**Answer:** **`O(V+E+Elog(E+2))`** time, **`O(V+E)`** memory when counting adjacency lists and a heap holding up to `O(E)` records.

**Question 11.** Why might `parent[v]=u` be insufficient to output a detailed path on a graph with parallel arcs?

**Answer:** `parent` only gives the previous vertex, not which arc between `u` and `v` achieved the best distance. Store `parentEdge` or the weight used if exact edges must be printed.

**Question 12.** Why doesn't an old record need to be removed immediately when `distance` drops?

**Answer:** The new record has a smaller key so it is prioritized earlier; the old record will be filtered by the stale check upon polling. This is simple and avoids expensive search/remove operations on Java `PriorityQueue`.

**Takeaway:** In **nonnegative-weight** Dijkstra, when relaxation improves `v`, update `distance[v]` and **offer a new `State`**. The heap may hold stale records; when polling a key that mismatches `distance[u]`, **skip before scanning neighbors**. Vertices are settled upon **valid poll**, not on enqueue. This approach is correct, easy to implement with Java `PriorityQueue`, and trades complex `decrease-key` operations for stale records safely skipped.
