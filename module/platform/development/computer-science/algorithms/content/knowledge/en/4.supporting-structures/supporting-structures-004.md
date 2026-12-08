# Queues and Double-Ended Queues in Data Traversal

## 1. Why do traversal algorithms need queues?

When traversing trees, graphs, arrays, grids, or event streams, many elements are discovered before it is their turn to be processed. The structure holding **pending elements** determines which element is processed first; this choice can affect both correctness and complexity.

- **Queue** follows **FIFO — First In, First Out**: first arrived, first served. Elements are appended at the tail and removed from the head.
- **Double-ended queue (deque)** allows adding and removing **at both the head and the tail**. A queue is one way of using a deque, while a deque also supports candidate-pruning strategies or specialized priority orders.
- **Stack** follows **LIFO — Last In, First Out**: last arrived, first served. Stacks are typically used for DFS, while FIFO queues are typically used for BFS.
- **`PriorityQueue`** differs from a FIFO queue: higher-priority elements are extracted first regardless of insertion time.

For example, adding A, B, C in order into a queue and popping repeatedly yields A, B, C. With a deque, adding B at the tail, A at the head, and C at the tail yields `[A, B, C]`. You can remove A from the head or C from the tail. A deque's two ends are **two manipulation points**; it does not mean the contents are automatically sorted.

## 2. Operation contracts and Java 17+ API

| Intent | `Deque` method | When empty or unable to add |
|---|---|---|
| Add at tail | `addLast(x)`, `offerLast(x)` | `addLast` may throw an exception; `offerLast` returns `boolean` |
| Add at head | `addFirst(x)`, `offerFirst(x)` | Same as above |
| Remove from head | `removeFirst()`, `pollFirst()` | `removeFirst` throws `NoSuchElementException`; `pollFirst` returns `null` |
| Remove from tail | `removeLast()`, `pollLast()` | `removeLast` throws `NoSuchElementException`; `pollLast` returns `null` |
| Peek at head | `getFirst()`, `peekFirst()` | `getFirst` throws an exception; `peekFirst` returns `null` |
| Peek at tail | `getLast()`, `peekLast()` | `getLast` throws an exception; `peekLast` returns `null` |

Java provides **`java.util.Queue<E>`**, **`java.util.Deque<E>`**, and **`java.util.ArrayDeque<E>`**. On `Queue`, `offer`/`poll`/`peek` correspond to tail insertion, head removal, and head inspection respectively. When an algorithm genuinely uses both ends, `addFirst`, `addLast`, `removeFirst`, and `removeLast` are clearer.

**`ArrayDeque`** is usually the preferred choice for two-ended operations in single-threaded applications. It uses a resizable backing array; operations at both ends run in **amortized `O(1)`** time, though resizing the backing array occasionally makes a single insertion take `O(n)`. Iterating over all `n` elements takes `O(n)`. `ArrayDeque` prohibits `null` elements; a `null` return from `pollFirst` or `peekFirst` unambiguously indicates an empty deque.

**Do not use a deque as a random-access array:** a deque is optimized for its two ends and does not support `O(1)` indexed access like `ArrayList`. `ArrayDeque` is also not thread-safe for concurrent modifications; producer–consumer workloads must select an appropriate concurrent or synchronized structure such as `BlockingQueue` or `ConcurrentLinkedQueue`.

## 3. FIFO queues in BFS: level-by-level traversal

In an unweighted graph, **Breadth-First Search (BFS)** starts from a source vertex `s` and explores outward in increasing order of shortest-path edge count from `s`:

- **Level 0:** the source vertex.
- **Level 1:** unvisited adjacent vertices reachable in one edge.
- **Level 2:** vertices first reached in two edges.
- Continue until the queue is empty.

**BFS invariant:** when a vertex `v` is first discovered and enqueued, the distance assigned to `v` is the edge count of a shortest path from the source. FIFO ensures all vertices at level `d` are processed before any vertices at level `d + 1` are dequeued.

Pseudocode for a graph represented as an adjacency list:

~~~text
distance[*] = -1
distance[source] = 0
queue.addLast(source)

while queue not empty:
    u = queue.removeFirst()
    for each neighbor v of u:
        if distance[v] == -1:
            distance[v] = distance[u] + 1
            queue.addLast(v)
~~~

We use `distance[v] = -1` as the **unvisited** marker. You must mark `v` immediately upon enqueueing, rather than waiting until dequeue. Delaying marking allows multiple parents to enqueue the same `v`, causing duplicate work and potentially breaking related invariants.

With `V` vertices and `E` edges, an adjacency list gives BFS **`O(V + E)`** time: each vertex is enqueued at most once, and each edge is examined a constant number of times. Auxiliary space is **`O(V)`** for the queue and `distance` array. In undirected graphs, each edge appears in two adjacency lists and may be inspected twice, which does not change the asymptotic bound. Unreachable vertices retain `distance = -1`.

**Watch out for edge weights:** FIFO BFS finds paths with the fewest edges. If edges have varying weights, the path with the fewest edges is not necessarily the minimum-cost path. For general non-negative weights, use an algorithm like Dijkstra; for weights restricted to `0` and `1`, use the 0–1 BFS deque variant.

### Multi-source BFS and grid traversal

If you need distances to the **nearest source** among a set of sources, initialize `distance = 0` and enqueue all distinct sources before starting the loop. This is **multi-source BFS**; every source begins at level `0`. It fits problems involving simultaneous spread from multiple origins or distance to the nearest special cell.

On a grid, a state is a cell `(row, col)`, usually examining 4 or 8 neighbors per the problem statement. Check bounds, blocked cells, and visited status **before enqueueing**. On a grid of dimensions `rows × cols`, there are at most `rows · cols` states; BFS runs in `O(rows · cols)` time when each cell has a constant number of neighbors.

If you want to process level by level (e.g., to print by depth), capture the queue size at the start of each level and process exactly that many elements. Elements enqueued during that batch belong to the next level.

## 4. Monotonic deque in sliding windows

Given an array `a` of `n` elements and `k` satisfying \(1 \le k \le n\), find the maximum value in every contiguous subarray of length `k`. A naive scan of `k` elements per window takes **`O(nk)`** time. A **monotonic deque** retains only candidates that could still become a maximum, achieving **`O(n)`** time.

We store **element indices** rather than values alone because we must know when a candidate expires outside the window. After processing position `i`, the deque satisfies three invariants:

1. Indices are strictly increasing from front to back.
2. Every index remains within the current window; the oldest index sits at the front.
3. Values `a[index]` strictly decrease from front to back when pruning candidates less than **or equal to** the incoming element. The front holds the index of the current maximum.

At position `i`:
- **Pop front:** while the front index `≤ i - k`, it has left the window, so call `removeFirst`.
- **Pop back:** while `a[back index] ≤ a[i]`, the back element is no longer needed: the incoming element is at least as large and stays in future windows longer.
- **Push `i` at back.**
- If `i ≥ k - 1`, the current window's maximum is `a[front index]`.

For `[1, 3, -1, -3, 5, 3, 6, 7]` and `k = 3`, the window maxima are **`[3, 3, 5, 5, 6, 7]`**.

**Why is it still `O(n)` despite two `while` loops?** Each index is added exactly once and removed at most once—either from the front due to expiration or from the back because a newer element dominates it. Total deque operations across all `n` steps are `O(n)`: this is **amortized analysis**, not a claim that each `while` loop executes only once per step. The deque holds at most `k` indices, using `O(k)` auxiliary space; the output array has length `n - k + 1`, so total space including output is `O(n)`.

**Equal values:** popping from the back on `≤` retains the newer index among equal values. You could alternatively use `<` and retain duplicates as long as expired indices are still popped from the front; the "strictly decreasing" invariant then becomes "non-increasing."

## 5. Complete Java 17+ program

Save the following code as **QueueDequeTraversalDemo.java**. One method uses a FIFO queue for BFS, and the other uses a monotonic deque for sliding window maximum. The program also demonstrates popping from both ends.

~~~java
import java.util.ArrayDeque;
import java.util.Arrays;
import java.util.Deque;

public final class QueueDequeTraversalDemo {
    private QueueDequeTraversalDemo() {
    }

    // Adjacency list: graph[u] holds vertices adjacent to u.
    public static int[] bfsDistances(int[][] graph, int source) {
        if (graph == null || source < 0 || source >= graph.length) {
            throw new IllegalArgumentException("Invalid graph or source");
        }

        int[] distance = new int[graph.length];
        Arrays.fill(distance, -1);

        Deque<Integer> queue = new ArrayDeque<>();
        distance[source] = 0; // Mark immediately upon enqueueing.
        queue.addLast(source);

        while (!queue.isEmpty()) {
            int u = queue.removeFirst();
            for (int v : graph[u]) {
                if (v < 0 || v >= graph.length) {
                    throw new IllegalArgumentException("Invalid neighbor");
                }
                if (distance[v] == -1) {
                    distance[v] = distance[u] + 1;
                    queue.addLast(v);
                }
            }
        }
        return distance;
    }

    // Maximum of every contiguous window of length k.
    public static int[] slidingWindowMaximum(int[] a, int k) {
        if (a == null || k < 1 || k > a.length) {
            throw new IllegalArgumentException("Require 1 <= k <= a.length");
        }

        int[] result = new int[a.length - k + 1];
        Deque<Integer> indices = new ArrayDeque<>();

        for (int i = 0; i < a.length; i++) {
            while (!indices.isEmpty() && indices.peekFirst() <= i - k) {
                indices.removeFirst(); // Expired index.
            }

            while (!indices.isEmpty() && a[indices.peekLast()] <= a[i]) {
                indices.removeLast(); // Candidate dominated by new element.
            }

            indices.addLast(i);
            if (i >= k - 1) {
                result[i - k + 1] = a[indices.peekFirst()];
            }
        }
        return result;
    }

    public static void main(String[] args) {
        int[][] graph = {
            {1, 2},
            {0, 3},
            {0, 3},
            {1, 2, 4},
            {3}
        };
        int[] a = {1, 3, -1, -3, 5, 3, 6, 7};

        System.out.println("BFS distance: "
                + Arrays.toString(bfsDistances(graph, 0)));
        System.out.println("Window max (k=3): "
                + Arrays.toString(slidingWindowMaximum(a, 3)));

        Deque<String> deque = new ArrayDeque<>();
        deque.addLast("B");
        deque.addFirst("A");
        deque.addLast("C");
        System.out.println("Pop first/last/first: "
                + deque.removeFirst() + ", "
                + deque.removeLast() + ", "
                + deque.removeFirst());
    }
}
~~~

Compile and run with JDK 17 or higher:

~~~bash
javac QueueDequeTraversalDemo.java
java QueueDequeTraversalDemo
~~~

Expected output:

~~~text
BFS distance: [0, 1, 1, 2, 3]
Window max (k=3): [3, 3, 5, 5, 6, 7]
Pop first/last/first: A, C, B
~~~

Explanation: The graph has edges `0–1`, `0–2`, `1–3`, `2–3`, `3–4`. Shortest edge-count distances from `0` are `[0, 1, 1, 2, 3]`. An 8-element array with `k = 3` produces six windows, yielding the six maxima shown on stdout. The deque starts with `B`, prepends `A`, and appends `C`, so popping front/back/front yields `A`, `C`, `B`.

Input contracts: `bfsDistances` requires every adjacency list row to be non-null and neighbor indices to be in range. It validates `source`, null `graph`, and out-of-bounds neighbors; a `null` row inside `graph` is invalid input. `slidingWindowMaximum` rejects null arrays, `k < 1`, and `k > n`, including empty arrays since no valid `k` exists. Array elements may be negative, equal, or positive.

## 6. Variant: deque for 0–1 BFS

**0–1 BFS** computes shortest paths when every edge weight is **strictly `0` or `1`**. Instead of always appending new items to the back as in pure FIFO:

- If a better distance is found via a weight-0 edge, update the distance and push the state to the **front** of the deque.
- If traversing a weight-1 edge, update the distance and push to the **back** of the deque.
- Only relax and push when the new distance is strictly smaller than the known distance; if a vertex can enter the deque multiple times, stale entries must be handled carefully or an equivalent-invariant variant applied.

The `0–1` weight property maintains distance monotonicity across the deque strong enough to achieve `O(V + E)` time in a standard implementation. Do not reuse this rule unchanged for weights like `2`, `5`, or negative numbers; its correctness basis breaks down.

## 7. Selecting a structure by algorithm invariant

| Scenario | Structure | Reason |
|---|---|---|
| Unweighted graph/grid BFS | FIFO queue or `ArrayDeque` | Processes vertices in order of distance layer |
| Multi-source BFS | FIFO queue | All sources are seeded together at layer 0 |
| Sliding window maximum/minimum | Monotonic deque storing indices | Evicts expired indices and dominated candidates |
| 0–1 BFS | Deque | Weight-0 edges go to front; weight-1 edges go to back |
| Iterative DFS | Stack or deque using one end | LIFO explores depth-first |
| Dijkstra with arbitrary non-negative weights | `PriorityQueue` | Extracts the state with smallest tentative distance |
| Multi-threaded producer–consumer | Appropriate concurrent queue | Requires thread-safety guarantees unlike single-threaded `ArrayDeque` |

## 8. Common pitfalls and testing

1. **Marking visited too late in BFS:** Mark when enqueueing to prevent pushing the same vertex repeatedly from multiple parents.
2. **Using FIFO BFS for arbitrary weighted shortest paths:** FIFO minimizes edge count, not total weight. Pick Dijkstra or a variant matching the weight class.
3. **Storing values instead of indices in sliding window:** Makes it impossible to tell when an element has left the window. Store indices and pop from front when `≤ i - k`.
4. **Forgetting to prune dominated candidates at the back:** The deque front may violate the monotonic invariant; maintain value ordering.
5. **Misunderstanding `O(n)` of a monotonic deque:** One iteration can pop multiple items; total time is `O(n)` because each index is pushed and popped at most once.
6. **Confusing `O(1)` per-op with auxiliary space:** BFS can hold `O(V)` vertices in the queue; sliding window holds `O(k)` indices.
7. **Popping from an empty deque:** `removeFirst`/`removeLast` throw exceptions; check `isEmpty` or use `poll` with explicit null handling.
8. **Skipping bounds checks in grid traversal:** Verify coordinates are inside the grid and traversable before enqueueing.
9. **Sharing `ArrayDeque` across threads without synchronization:** Switch to a concurrent queue or guard access by contract.
10. **Confusing a deque with a priority queue:** A deque does not automatically pick optimal-weight items. Correctness comes from insertion/removal rules and proven invariants.

Test cases for BFS: single vertex, cycles, unreachable vertices, multiple edges into the same vertex, path graph, invalid source input. Test cases for sliding window: `k = 1`, `k = n`, strictly increasing, strictly decreasing, all-equal values, negative numbers, alternating extrema, and out-of-range `k`.

**Self-check:** Why doesn't the sliding-window deque need to store every index inside the window? **Answer:** When a newer element is greater than or equal to an older element and also expires later, the older element can never win as the maximum in any subsequent window that still contains the newer one, so it can safely be discarded from the back.

**Takeaway:** A FIFO queue supports traversal in **discovery order** (typically BFS); a deque supports algorithms that must manage **both ends** (typically monotonic sliding windows and 0–1 BFS). Choose a structure based on the processing order invariant you need to uphold, not merely by data structure name.
