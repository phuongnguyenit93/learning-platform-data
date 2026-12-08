# Adversarial Testing with Ordered or Imbalanced Inputs

> **Topic:** Computer Science Algorithms → **Implementation and Testing**.  
> **Goal:** Design, run, and interpret test suites that deliberately exploit algorithmic weaknesses when inputs are **already sorted**, **reversed**, **heavy with duplicates**, or **structurally imbalanced**. Focuses on verifying correctness, complexity, and memory depth: QuickSort/pivots and partitioning, binary search trees, path/star graphs, oracle differential testing, property-based testing, and seed-based reproducibility. Examples use Java 17.

## 1. What Is Adversarial Testing?

**Adversarial testing** means proactively crafting valid inputs that satisfy the problem contract yet stress a weak assumption or bad branch of an algorithm: already-ordered sequences, massive numbers of equal values, data structures degenerating into chains, or datasets concentrating nearly all work into a single partition.

The goal is not only catching wrong answers. An algorithm can return **the exact right output** while using O(n²) comparisons instead of O(n log n), O(n) stack depth, or excessive memory allocation. All of those regressions must be caught.

**Distinguish three kinds of tests:**

- **Correctness test:** compares outputs against exact answers, checking invariants and input/output contracts.
- **Complexity stress:** measures operation counts, tree height, recursion depth, and memory/queue peaks to uncover structural worst cases.
- **Performance benchmark:** measures actual time and resources in a controlled environment. A single fast or slow run does not prove asymptotic complexity.

Never assume "random tests passed" means no worst case exists. For instance, QuickSort picking the last element as pivot virtually never hits an already-sorted input under a uniform random generator, even though that is a trivial counterexample.

### 1.1. Adversarial Inputs Must Be Valid

If a problem specifies an integer array, an increasing sequence, decreasing sequence, and all-equal sequence are all **valid** unless explicitly excluded by contract. If null is unsupported, a null test checks input validation, not an algorithmic worst case.

State explicitly: value domain, maximum n, whether duplicates are allowed, graph depth/width, ordering constraints, and memory budgets. An out-of-domain case must not be reported as an algorithmic failure on the valid domain.

## 2. Purposeful Input Families

For array sorting or searching algorithms, do not call `Random` alone a complete suite. Include these families:

| Shape | Example | Weakness Targeted |
|---|---|---|
| Ascending | `[1,2,3,4,5,6]` | First/last pivot skew; BST insertion forming a chain |
| Descending | `[6,5,4,3,2,1]` | Extreme pivots; boundary errors |
| All equal | `[7,7,7,7,7]` | Two-way partitioning with duplicates, non-advancing loops |
| Tiny value domain | `[0,1,0,1,0,1]` | Heavy equal keys, skewed partitions |
| Nearly sorted | `[1,2,4,3,5,6]` | Algorithms sensitive to small inversions/swaps |
| Organ-pipe | `[1,2,3,4,3,2,1]` | Peaked middle pattern; stresses pivot selection |
| Sawtooth | `[0,1,2,0,1,2,0,1]` | Structured repeating keys |
| Alternating extremes | `[1,9,2,8,3,7,4,6]` | Poorly checked comparisons/partitions |
| Sorted with one outlier | `[1,2,3,100,4,5]` | Subrange / stopping condition bugs |
| Empty or singleton | `[]`, `[5]` | Base cases, index skew, out-of-bounds reads |

These shapes are **not guaranteed** to be worst cases for every variant. Randomized pivots, median-of-three, and introsort behave very differently from last-element pivots. Which inputs are "adversarial" depends on **the specific algorithm's mechanics**.

### 2.1. Varying Size n

Test sizes such as `0,1,2,3,4,7,8,15,16,31,32,63,64,...`, plus values near problem limits. Small n tests verify concrete arithmetic; large n tests expose stack overflow, O(n²), or allocation failures.

### 2.2. Duplicate Cardinality Is Its Own Axis

Inputs with n distinct values, 2 distinct values, or 1 distinct value drive partitioning very differently. Construct duplicate-heavy inputs deliberately rather than hoping random sampling produces enough collisions.

### 2.3. Controlling Randomness

Using a fixed seed (`new Random(543)`) makes failing inputs reproducible. When a random test fails, save seed, size, the minimized array, and the algorithm version. Seeds provide reproducibility, **not an oracle**.

## 3. QuickSort and Skewed Partitions

Consider QuickSort with Lomuto partitioning:

1. Pick the **last** element `a[hi]` as pivot.
2. Scan `j=lo..hi−1`.
3. Move elements `a[j] ≤ pivot` to the left.
4. Place the pivot at the partition index and recurse on both halves.

On an ascending array, the pivot is always the maximum, splitting into sizes `n−1` and `0`. On a descending array, the pivot is an extreme (minimum, then alternating), again producing maximally skewed branches.

On an **all-equal** array, `≤ pivot` pushes every element left, also creating a linear recursion chain.

### 3.1. Counting Comparisons Instead of Watching a Wall Clock

Partitioning a segment of length m in Lomuto scans m−1 elements. If each step reduces size by only 1, comparisons total:

`C(n)=(n−1)+(n−2)+...+1=n(n−1)/2`.

Thus:

- n=12 ⇒ C=**66**.
- n=64 ⇒ C=**2016**.
- n=1000 ⇒ C=**499500**.

This is O(n²), even though the output array is sorted properly. In direct recursion, call depth reaches O(n), risking `StackOverflowError` on large inputs.

### 3.2. Recursion Depth Is Also a Metric

On a 12-element ascending, descending, or all-equal array, last-pivot Lomuto counting "every call on a nonempty range" reaches `maxDepth=12`. Never assert only that the output is sorted; assert `comparisons`, `maxDepth`, and balance too.

### 3.3. Three-Way Partitioning for Duplicates

**Three-way partition / Dutch National Flag** splits into:

`[<pivot] | [=pivot] | [>pivot]`.

It then recurses only on `<` and `>`, **skipping the equal region**. If all elements equal the pivot, one linear scan finishes in **n** loop comparisons, avoiding calls of size `n−1`.

However, three-way partitioning **does not guarantee O(n log n) on all inputs**. Consistently picking extreme pivots on distinct elements still degrades to O(n²). It solves duplicates, not every adversarial pattern.

## 4. Degeneracy Mitigations and Their Limits

- **Randomized pivot:** prevents a fixed input pattern from locking onto extreme pivots deterministically, yet does not guarantee strict worst-case O(n log n) across all pivot draws; record seeds when debugging.
- **Median-of-three:** usually avoids extreme pivots on simple ascending data, yet structured adversarial patterns still exist; it is not an O(n log n) worst-case proof.
- **Three-way partition:** improves duplicate-heavy inputs, especially all-equal arrays.
- **Introsort:** tracks depth and falls back to heapsort or a guaranteed bound when depth exceeds a threshold to prevent unbounded recursion. This is a complexity safeguard, not merely "smarter" pivot picking.
- **Recurse on smaller side first, loop on larger side:** bounds auxiliary stack depth to O(log n) even on skewed partitions, yet **does not reduce** the O(n²) comparisons of poor pivots.

In Java 17, `Arrays.sort` serves as a sorting oracle for tests. Never infer that all QuickSort implementations share its behavior; instrument the specific implementation under test.

## 5. Java 17 — Observing Adversarial QuickSort

Save the file **PivotAdversarialDemo.java**. This standalone program implements two variants: last-pivot Lomuto and first-pivot three-way. Each counts one comparison whenever comparing an element with the pivot inside partition.

```java
import java.util.Arrays;

public class PivotAdversarialDemo {
    static final class Metrics {
        long comparisons = 0;
        int maxDepth = 0;
    }

    static void swap(int[] a, int i, int j) {
        int tmp = a[i];
        a[i] = a[j];
        a[j] = tmp;
    }

    static void quickLast(int[] a, int lo, int hi,
                          int depth, Metrics m) {
        if (lo > hi) return;
        m.maxDepth = Math.max(m.maxDepth, depth);
        if (lo == hi) return;

        int pivot = a[hi], i = lo;
        for (int j = lo; j < hi; j++) {
            m.comparisons++;
            if (a[j] <= pivot) {
                swap(a, i, j);
                i++;
            }
        }
        swap(a, i, hi);
        quickLast(a, lo, i - 1, depth + 1, m);
        quickLast(a, i + 1, hi, depth + 1, m);
    }

    static void quickThree(int[] a, int lo, int hi,
                           int depth, Metrics m) {
        if (lo > hi) return;
        m.maxDepth = Math.max(m.maxDepth, depth);
        if (lo == hi) return;

        int pivot = a[lo];
        int lt = lo, i = lo, gt = hi;
        while (i <= gt) {
            m.comparisons++;
            int cmp = Integer.compare(a[i], pivot);
            if (cmp < 0) {
                swap(a, lt++, i++);
            } else if (cmp > 0) {
                swap(a, i, gt--);
            } else {
                i++;
            }
        }
        quickThree(a, lo, lt - 1, depth + 1, m);
        quickThree(a, gt + 1, hi, depth + 1, m);
    }

    static void report(String label, int[] input, boolean threeWay) {
        int[] expected = input.clone();
        Arrays.sort(expected);

        int[] copy = input.clone();
        Metrics m = new Metrics();
        if (threeWay) {
            quickThree(copy, 0, copy.length - 1, 1, m);
        } else {
            quickLast(copy, 0, copy.length - 1, 1, m);
        }
        System.out.printf(
            "%s comparisons=%d depth=%d oracle=%s%n",
            label, m.comparisons, m.maxDepth,
            Arrays.equals(copy, expected));
    }

    public static void main(String[] args) {
        int n = 12;
        int[] sorted = new int[n];
        int[] reversed = new int[n];
        int[] equal = new int[n];
        for (int i = 0; i < n; i++) {
            sorted[i] = i;
            reversed[i] = n - i;
            equal[i] = 7;
        }

        report("sorted lastPivot", sorted, false);
        report("reversed lastPivot", reversed, false);
        report("allEqual lastPivot", equal, false);
        report("allEqual threeWay", equal, true);
    }
}
```

Compile/run:

```bash
javac -encoding UTF-8 PivotAdversarialDemo.java
java PivotAdversarialDemo
```

Stdout:

```text
sorted lastPivot comparisons=66 depth=12 oracle=true
reversed lastPivot comparisons=66 depth=12 oracle=true
allEqual lastPivot comparisons=66 depth=12 oracle=true
allEqual threeWay comparisons=12 depth=1 oracle=true
```

**Why is stdout deterministic?** Inputs are fixed and the algorithms count their own operations; nothing depends on CPU timing, JIT, or thread scheduling.

**Practical note:** this is a worst-case demo, **not** a production QuickSort library. Never feed million-element sorted arrays into unbounded recursive `quickLast`; that stress case can blow the stack. Large inputs require bounded-stack fallbacks or thoroughly tested standard libraries.

### 5.1. Partition Invariants

Lomuto: before loop position j, `[lo,i)` holds inspected elements `≤pivot`, `[i,j)` holds inspected elements `>pivot`, and `[j,hi)` is uninspected. After placing pivot at `i`, every element before `i` is `≤pivot` and every element after `i` is `>pivot`.

Three-way: at every step, `[lo,lt)` is `<pivot`; `[lt,i)` is `=pivot`; `(gt,hi]` is `>pivot`; `[i,gt]` is unprocessed. Once `i>gt`, the equal middle is skipped in recursion, explaining both correctness and the speedup on duplicate keys.

## 6. Ordered Inputs Degenerate Unbalanced BSTs

Consider an ordinary **binary search tree (BST)** inserting keys left when smaller and right otherwise. Inserting `1,2,...,n` in strictly ascending order without rotations sends every new node down the right spine.

The BST has **n nodes and height n** (counting nodes on the longest root-to-leaf path). Consequently:

- Searching for the deepest key visits O(n) nodes.
- Inserting n ascending keys takes `0+1+...+(n−1)=n(n−1)/2` comparisons against existing nodes under the demo's counting convention.
- Recursive search or traversal on a huge chain risks stack overflow.

Inserting in descending order degenerates leftward to the same depth. Routing duplicates consistently rightward also builds a chain on all-equal inputs, depending on **the implementation's duplicate policy**.

### 6.1. Inserting the Same Keys in Balanced Order

For 15 keys `1..15`, insert midpoints first:

`8,4,2,1,3,6,5,7,12,10,9,11,14,13,15`.

The resulting perfect BST has height **4**. Total insertion comparisons equal **34** (one root with 0, two depth-1 nodes, four depth-2 nodes, eight depth-3 nodes).

Both trees hold **the exact same set of keys**. The difference comes solely from **insertion order**, not the final set values.

### 6.2. Do Not Confuse Plain BSTs with Self-Balancing Trees

AVL and Red-Black trees rebalance to prevent long chains across normal operations, whereas the demo BST does not. In Java, `TreeMap` uses a Red-Black tree; never infer that `TreeMap` degenerates like the rotation-free BST class below.

## 7. Java 17 — Auditing BST Height and Comparison Counts

Save file **BstShapeAuditDemo.java**:

```java
import java.util.ArrayDeque;

public class BstShapeAuditDemo {
    static final class Node {
        final int key;
        Node left, right;
        Node(int key) { this.key = key; }
    }

    static final class Tree {
        Node root;
        long insertComparisons;

        void insert(int key) {
            if (root == null) {
                root = new Node(key);
                return;
            }
            Node at = root;
            while (true) {
                insertComparisons++;
                if (key < at.key) {
                    if (at.left == null) {
                        at.left = new Node(key);
                        return;
                    }
                    at = at.left;
                } else {
                    // Duplicate keys deliberately go right.
                    if (at.right == null) {
                        at.right = new Node(key);
                        return;
                    }
                    at = at.right;
                }
            }
        }

        int height() {
            if (root == null) return 0;
            ArrayDeque<Node> q = new ArrayDeque<>();
            q.add(root);
            int levels = 0;
            while (!q.isEmpty()) {
                int size = q.size();
                for (int i = 0; i < size; i++) {
                    Node at = q.remove();
                    if (at.left != null) q.add(at.left);
                    if (at.right != null) q.add(at.right);
                }
                levels++;
            }
            return levels;
        }

        int searchVisits(int key) {
            Node at = root;
            int visits = 0;
            while (at != null) {
                visits++;
                if (key == at.key) return visits;
                at = key < at.key ? at.left : at.right;
            }
            return visits;
        }
    }

    static void insertMedianFirst(Tree tree, int lo, int hi) {
        if (lo > hi) return;
        int mid = lo + (hi - lo) / 2;
        tree.insert(mid);
        insertMedianFirst(tree, lo, mid - 1);
        insertMedianFirst(tree, mid + 1, hi);
    }

    public static void main(String[] args) {
        Tree increasing = new Tree();
        Tree decreasing = new Tree();
        Tree medianFirst = new Tree();
        Tree duplicates = new Tree();

        for (int x = 1; x <= 15; x++) increasing.insert(x);
        for (int x = 15; x >= 1; x--) decreasing.insert(x);
        insertMedianFirst(medianFirst, 1, 15);
        for (int i = 0; i < 8; i++) duplicates.insert(7);

        System.out.printf(
            "sorted height=%d insertComparisons=%d search15=%d%n",
            increasing.height(), increasing.insertComparisons,
            increasing.searchVisits(15));
        System.out.printf(
            "reversed height=%d insertComparisons=%d%n",
            decreasing.height(), decreasing.insertComparisons);
        System.out.printf(
            "medianFirst height=%d insertComparisons=%d search15=%d%n",
            medianFirst.height(), medianFirst.insertComparisons,
            medianFirst.searchVisits(15));
        System.out.println("duplicateRight height="
                + duplicates.height());
    }
}
```

Compile/run:

```bash
javac -encoding UTF-8 BstShapeAuditDemo.java
java BstShapeAuditDemo
```

Stdout:

```text
sorted height=15 insertComparisons=105 search15=15
reversed height=15 insertComparisons=105
medianFirst height=4 insertComparisons=34 search15=4
duplicateRight height=8
```

**Correctness:** ascending insertions attach every new node down the deepest right child, creating a length-15 path. Descending insertions mirror down the left. Midpoint-first splits evenly into four levels. Duplicates go right to expose duplicate-key skew; that is **the demo class's rule**, not a requirement for every BST.

**Metrics:** `insertComparisons` counts existing nodes whose keys are compared during insertion, excluding the `root==null` check on the first node. `searchVisits` counts visited nodes during lookup.

**Bug avoidance:** `height()` uses BFS rather than recursive DFS so height auditing itself is never bounded by call-stack depth on long chains. On deep trees, iterative `insert` also avoids call-stack growth, though O(n²) work remains.

## 8. Imbalanced Topologies in Graphs

"Imbalanced" inputs occur not only in arrays and search trees. With the exact same n vertices and n−1 edges, graph topology drives different memory and depth peaks:

- **Path graph:** `0—1—2—...—(n−1)`. Recursive DFS from 0 reaches depth **n**, while BFS queue stays near size 1.
- **Star graph:** vertex 0 connects to all vertices 1..n−1. Recursive DFS from 0 has max depth **2**, whereas BFS from 0 holds **n−1** vertices in the queue right after expanding the center.

Both graphs have identical vertex count, identical edge count, and both are connected. Adjacency-list BFS/DFS time is O(V+E) for both, yet **topology dictates peak recursion depth and peak queue size**.

### 8.1. A Large Test Can Crash the Program Itself

Recursive DFS on a long path can trigger `StackOverflowError`, even when mathematically sound. To remove call-stack dependence, use iterative DFS with `ArrayDeque` or enforce reasonable depth limits. Java offers no universal fixed safe recursion depth across JVMs and configurations.

### 8.2. Mark `visited` Upon Enqueue

In BFS on graphs with cycles or multiple paths to one vertex, setting `visited[v]=true` **immediately upon enqueue** avoids duplicate queue entries. Marking late upon dequeue swells the queue and inflates work.

### 8.3. Metrics to Measure

Track separately:

- Reachable vertex count.
- Max DFS recursion depth.
- Peak BFS queue length.
- Total vertices/edges processed.
- Exact output, e.g., visited vertex set.

Never compare DFS depth between two different adjacency orderings and claim one ordering is a bug; traversal order depends on graph representation.

## 9. Java 17 — Path vs. Star, DFS Depth, and BFS Queue

Save file **GraphTopologyStressDemo.java**:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.List;

public class GraphTopologyStressDemo {
    static final class Graph {
        final List<List<Integer>> adj;

        Graph(int n) {
            adj = new ArrayList<>();
            for (int i = 0; i < n; i++)
                adj.add(new ArrayList<>());
        }

        void edge(int u, int v) {
            adj.get(u).add(v);
            adj.get(v).add(u);
        }

        int size() { return adj.size(); }
    }

    static Graph path(int n) {
        Graph g = new Graph(n);
        for (int i = 1; i < n; i++)
            g.edge(i - 1, i);
        return g;
    }

    static Graph star(int n) {
        Graph g = new Graph(n);
        for (int i = 1; i < n; i++)
            g.edge(0, i);
        return g;
    }

    // stats[0] = visited count; stats[1] = maximum call depth.
    static void dfs(Graph g, int u, int depth,
                    boolean[] visited, int[] stats) {
        visited[u] = true;
        stats[0]++;
        stats[1] = Math.max(stats[1], depth);
        for (int v : g.adj.get(u))
            if (!visited[v])
                dfs(g, v, depth + 1, visited, stats);
    }

    // Result: [visited count, maximum queue length].
    static int[] bfs(Graph g, int start) {
        boolean[] visited = new boolean[g.size()];
        ArrayDeque<Integer> q = new ArrayDeque<>();
        q.add(start);
        visited[start] = true;
        int count = 0, maxQueue = 0;
        while (!q.isEmpty()) {
            maxQueue = Math.max(maxQueue, q.size());
            int u = q.remove();
            count++;
            for (int v : g.adj.get(u)) {
                if (!visited[v]) {
                    visited[v] = true;
                    q.add(v);
                }
            }
        }
        return new int[] {count, maxQueue};
    }

    static int[] measure(Graph g) {
        boolean[] visited = new boolean[g.size()];
        int[] dfsStats = new int[2];
        dfs(g, 0, 1, visited, dfsStats);
        int[] bfsStats = bfs(g, 0);
        return new int[] {
            dfsStats[0], dfsStats[1],
            bfsStats[0], bfsStats[1]
        };
    }

    public static void main(String[] args) {
        int n = 15;
        int[] pathStats = measure(path(n));
        int[] starStats = measure(star(n));

        System.out.printf(
            "path reached=%d dfsMaxDepth=%d bfsMaxQueue=%d%n",
            pathStats[0], pathStats[1], pathStats[3]);
        System.out.printf(
            "star reached=%d dfsMaxDepth=%d bfsMaxQueue=%d%n",
            starStats[0], starStats[1], starStats[3]);
        System.out.println("sameReachability="
                + (pathStats[0] == pathStats[2]
                && starStats[0] == starStats[2]
                && pathStats[0] == n
                && starStats[0] == n));
    }
}
```

Compile/run:

```bash
javac -encoding UTF-8 GraphTopologyStressDemo.java
java GraphTopologyStressDemo
```

Stdout:

```text
path reached=15 dfsMaxDepth=15 bfsMaxQueue=1
star reached=15 dfsMaxDepth=2 bfsMaxQueue=14
sameReachability=true
```

**Explanation:** on the path from 0, each DFS call spawns one child one level deeper, reaching 15. On the star, leaves return immediately, reaching depth 2. Path BFS holds at most one pending vertex; star BFS holds all 14 leaves once the center expands.

**Scope:** to illustrate DFS depth safely, input size is fixed at n=15 without triggering `StackOverflowError` on a giant graph. For production DFS on deep graphs, replace recursion with an explicit stack. `measure` assumes at least one vertex; that is a demo contract, whereas general systems must handle n=0 explicitly.

## 10. Random Testing Does Not Replace Structured Test Suites

An effective strategy combines **both**:

1. **Structured adversarial cases:** ascending, descending, duplicates, organ-pipe, nearly sorted, sawtooth, alternating extremes.
2. **Seeded randomized cases:** varied sizes, duplicates, negative/positive values, n=0 boundaries.
3. **Independent oracle:** e.g., compare a custom sort against `Arrays.sort(copy)` and check multiset + sortedness.
4. **Instrumented complexity:** track comparisons, height, depth, and max queue rather than pass/fail alone.
5. **Metamorphic properties:** sorting twice leaves output unchanged, permuting input leaves sorted output unchanged, changing insertion order alters BST height without changing its key set.
6. **Failure shrinking:** reduce n and drop unneeded elements to obtain a minimal counterexample for debugging.

### 10.1. Separating the Oracle from the System Under Test

Never "test" QuickSort by calling the same QuickSort on both sides. The oracle must be independent, such as JDK `Arrays.sort` for a custom sorter.

The oracle must also match the contract. If **stable sorting** on equal keys is required, comparing sorted keys alone is insufficient; attach unique IDs to equal-key elements to check relative order.

### 10.2. Never Benchmark via Stdout

Printing millions of lines or logging every comparison distorts benchmarks completely. Measure operation counters in complexity tests and elapsed time separately with logging disabled. Complexity improvements should never rest on "it ran faster once on my machine."

## 11. Java 17 — Automated Test Matrix Against `Arrays.sort`

The program **AdversarialPropertyHarness.java** generates seven input families for all `n=0..64`, adds 500 pseudo-random arrays with seed 543, compares custom QuickSort against the JDK oracle, and checks idempotence.

```java
import java.util.Arrays;
import java.util.Random;

public class AdversarialPropertyHarness {
    static final class Stats {
        long comparisons;
    }

    static void swap(int[] a, int i, int j) {
        int tmp = a[i];
        a[i] = a[j];
        a[j] = tmp;
    }

    static void quick(int[] a, int lo, int hi, Stats s) {
        if (lo >= hi) return;
        int pivot = a[hi];
        int pos = lo;
        for (int j = lo; j < hi; j++) {
            s.comparisons++;
            if (a[j] <= pivot) swap(a, pos++, j);
        }
        swap(a, pos, hi);
        quick(a, lo, pos - 1, s);
        quick(a, pos + 1, hi, s);
    }

    static int[][] patterns(int n) {
        int[][] all = new int[7][n];
        for (int i = 0; i < n; i++) {
            all[0][i] = i;                    // Sorted.
            all[1][i] = n - i;                // Reversed.
            all[2][i] = 7;                    // All equal.
            all[3][i] = i;                    // Nearly sorted.
            all[4][i] = Math.min(i, n - 1 - i); // Organ-pipe.
            all[5][i] = i % 5;                // Sawtooth.
            all[6][i] = (i % 2 == 0)
                    ? i / 2 : n - 1 - i / 2; // Alternating low/high.
        }
        if (n >= 2) {
            int mid = n / 2;
            swap(all[3], mid, mid - 1);
        }
        return all;
    }

    // Returns the comparison count of the first sort.
    static long check(int[] input) {
        int[] oracle = input.clone();
        Arrays.sort(oracle);
        int[] result = input.clone();
        Stats s = new Stats();
        quick(result, 0, result.length - 1, s);
        if (!Arrays.equals(result, oracle))
            throw new AssertionError("Differential mismatch");

        int[] twice = result.clone();
        quick(twice, 0, twice.length - 1, new Stats());
        if (!Arrays.equals(twice, result))
            throw new AssertionError("Not idempotent");
        return s.comparisons;
    }

    public static void main(String[] args) {
        int shapes = 0;
        for (int n = 0; n <= 64; n++)
            for (int[] sample : patterns(n)) {
                check(sample);
                shapes++;
            }

        Random random = new Random(543);
        int randomCases = 500;
        for (int t = 0; t < randomCases; t++) {
            int n = random.nextInt(65);
            int[] a = new int[n];
            for (int i = 0; i < n; i++)
                a[i] = random.nextInt(21) - 10;
            check(a);
        }

        int[] ordered64 = new int[64];
        for (int i = 0; i < 64; i++) ordered64[i] = i;
        long comparisons = check(ordered64);
        long worstBound = 64L * 63L / 2L;
        if (comparisons != worstBound)
            throw new AssertionError("Expected degenerate pivot");

        System.out.println("shape cases=" + shapes + " PASS");
        System.out.println("random cases=" + randomCases + " PASS");
        System.out.println("idempotence cases="
                + (shapes + randomCases) + " PASS");
        System.out.printf(
            "sorted64 comparisons=%d worstBound=%d%n",
            comparisons, worstBound);
    }
}
```

Compile/run:

```bash
javac -encoding UTF-8 AdversarialPropertyHarness.java
java AdversarialPropertyHarness
```

Stdout:

```text
shape cases=455 PASS
random cases=500 PASS
idempotence cases=955 PASS
sorted64 comparisons=2016 worstBound=2016
```

**Counting explanation:** **65 sizes** `0..64` × **7 shapes** each = `65×7=455`. Plus 500 random cases. Each case verifies one sort and one repeated sort, giving **955 idempotence checks**. The `ordered64` check runs separately afterward and is not counted in 955.

**Correctness vs. complexity assertions:**

- `Arrays.equals(result,oracle)` verifies sorting correctness on all tested cases.
- Idempotence detects instability under re-sorting; however, an algorithm returning a fixed wrong array can still be idempotent, so idempotence **alone** is not an oracle.
- Asserting `comparisons==2016` is a **complexity regression guard** for this specific last-pivot variant; once the algorithm is improved, update that guard to an appropriate upper bound rather than enforcing badness forever.

## 12. Designing Assertions for Each Bug Class

### 12.1. Sorting Correctness

Compare the entire array against the oracle. On duplicate-heavy inputs, ensure elements are neither dropped nor fabricated. Comparing against `Arrays.sort` simultaneously verifies permutation preservation and nondecreasing order for integers.

When testing stable sorting on `(key,id)` records, check the relative order of IDs sharing equal keys.

### 12.2. Comparison Budgets

Last-pivot Lomuto takes `n(n−1)/2` comparisons on degenerate paths. When upgrading to an algorithm **guaranteed O(n log n) worst-case**, set a threshold matching the implementation — e.g., from a theoretical upper bound or documented internal counter — rather than arbitrarily asserting "must finish under 100 ms."

### 12.3. Depth Budgets

Measure actual `maxDepth` (or tree height) directly rather than inferring from item count. Unbalanced ascending BST insertion yields `height=n`. For self-balancing trees, derive bounds from AVL/Red-Black invariants rather than applying unbalanced BST thresholds to `TreeMap`.

### 12.4. Stack and Heap Budgets

Graph paths drive high recursive DFS depth; stars drive wide BFS queues. Identical O(V+E) time hides vastly different memory peaks. Measure peak stack/queue separately or switch to iterative traversal.

### 12.5. Work Partitioning

In task or data partitioning algorithms, a partition holding 95% of the work is an adversarial input. Check `maxWorkerCost`, `minWorkerCost`, empty task counts, skew, and idle time; "equal item count per worker" does not guarantee equal runtime when item costs vary.

## 13. Boundaries, Integer Types, and Comparators

Boundary bugs often surface alongside sorted inputs:

- Partition loop `j<hi` vs. `j<=hi`.
- Stopping condition `lo>=hi` guarding empty/singleton recursion.
- 0-based safe midpoint is `lo+(hi−lo)/2` rather than `(lo+hi)/2` to avoid overflow.
- Comparators like `return a-b` can overflow on `Integer.MIN_VALUE`/`MAX_VALUE`; use `Integer.compare(a,b)`.
- All-equal inputs expose non-advancing partition loops (`i`, `lt`, `gt` stuck).
- With duplicates, set-like logic must not silently deduplicate when sorting a multiset contract.

Example:

`Integer.MIN_VALUE=-2147483648`, `Integer.MAX_VALUE=2147483647`.

Subtracting `MAX_VALUE-MIN_VALUE` overflows `int`. The comparator can return the wrong sign, breaking ordering contracts. That is why value extremes must be tested alongside large lengths.

## 14. Reproducibility and Counterexample Shrinking

When a failure is found, a solid bug report captures:

- Algorithm name and variant (last-pivot, three-way, AVL, or plain BST).
- Exact input or generator + seed.
- Size, value domain, and element order.
- Expected vs. actual result; for performance regressions, the metric and bound used.
- JVM/Java version and relevant benchmark flags.
- Counterexample **shrunk** as small as possible.

**Shrinking:** if sorted n=1,000,000 fails, halve n by powers of 2 to locate the threshold, then binary search the minimum failing length. If a 1,000-element random array gives a wrong answer, delete slices, shrink value magnitudes, and reduce distinct key counts.

Distinguish correctness failures from resource failures: a case throwing `StackOverflowError` at huge n while giving right outputs at small n should be reported as a "resource-safety failure," not "wrong answer," unless outputs are wrong.

### 14.1. Post-Fix Regression

After fixing a bug, keep the minimal reproducer as a **permanent regression test** rather than merely cranking up random trial counts. Fixing QuickSort against sorted inputs means adding sorted, descending, and all-equal tests permanently.

## 15. Layered Test Suite Strategy

| Layer | Purpose | Example |
|---|---|---|
| Tiny exhaustive | Check every small array over a tiny domain | n≤6, values 0/1/2 |
| Structured | Target algorithmic assumptions | sorted, reversed, equal, organ-pipe |
| Seeded differential | Catch unexpected bugs reproducibly | 500 arrays via `Random(543)` |
| Complexity assertions | Detect asymptotic degradation | `n(n−1)/2` comparisons, `height=n` |
| Resource stress | Check stack/queue and allocations | long path, wide star |
| Benchmark | Measure real throughput/latency | warmup, repeated runs, baseline |

Not every layer belongs in one fast unit-test run. Large resource-stress tests can live in a separate bounded, monitored suite so daily CI is not stalled by intentionally worst-case inputs.

### 15.1. Small-Domain Exhaustive

Over `{−1,0,1}` at n=5, there are `3^5=243` arrays. Checking all of them tests QuickSort across small edge patterns, duplicates, and unusual orderings. Small exhaustive checks catch structural bugs well, yet **do not prove** large-n behavior.

### 15.2. Cost Discipline

Running an intentionally O(n²) test at huge n can stall test suites for hours or crash the test harness itself without helping diagnosis. Use **operation counters** at moderate n, reserving large stress runs for explicit CPU/RAM/stack budgets.

## 16. Testing Non-Sorting Algorithms

### 16.1. Binary Search and Heavy Duplicates

A sorted array is a **required input** for binary search, not an adversarial case by itself. However, if a problem asks for the **first** index of x, returning an arbitrary occurrence of x is wrong.

For `[1,2,2,2,5]`, first occurrence of 2 ⇒ answer 1, not 2 or 3. Include all-equal and long-duplicate runs to verify `lower_bound`/`upper_bound`, not just presence checks.

### 16.2. Heaps and Priority Queues

When inputs share equal priorities, extraction order from a priority queue can be **unstable** if the comparator checks only priority. If tie-breaking matters, include a secondary key (ID) in the comparator. Sorted inputs do not turn heap operations into O(n²) for the same reason as QuickSort.

### 16.3. Hash Tables and Skewed Keys

Colliding keys landing in the same hash bucket lengthen chains or trigger excessive rehashing. Verify key/value correctness and performance characteristics of **the actual implementation**, never extrapolating worst-case assumptions of one hash table onto all Java map implementations.

### 16.4. Skewed Graph/Tree Topologies

Include paths, stars, perfect trees, chains, disconnected components, and high-degree hubs. Recursive DFS, queue-based BFS, and hierarchical traversals exhibit **distinct memory peaks** across these shapes.

## 17. Measuring Properly and Avoiding False Inferences

- **Do not equate wall-clock time with complexity:** JIT, GC, CPU boost, caches, I/O, and contention affect timing.
- **Do not extrapolate from one tiny sample:** O(n²) can still look fast at n=12.
- **Do not treat passing tests as a complete proof:** random and structured tests complement invariants rather than replacing them.
- **Do not assume `Arrays.sort` mirrors your implementation:** an oracle checks results, not pivot choices.
- **Do not claim randomized pivots eliminate every worst case:** they shift probability distributions on oblivious inputs, without an absolute deterministic guarantee.
- **Do not trigger real stack overflows just to study stack risk:** depth counting at small n reveals the growth trend without crashing the test environment.
- **Do not drop tests after optimizing:** tuning QuickSort for duplicates can introduce non-termination on other shapes, so keep structured, seeded random, and tiny exhaustive tests.

## 18. Common Mistakes

1. Running only uniform random inputs and claiming worst cases are tested.
2. Skipping sorted/reversed tests thinking "they're too easy."
3. Testing only distinct arrays while ignoring all-equal and low-cardinality keys.
4. Assuming three-way partitioning guarantees O(n log n) in every case.
5. Last-pivot producing n−1/0 splits on sorted data without counting comparisons.
6. Ignoring deep recursion because QuickSort still produces sorted output.
7. Running huge stress n causing uncontrolled `StackOverflowError`.
8. Picking median-of-three and assuming no bad patterns remain.
9. Changing pivot strategy without duplicate regression tests.
10. Forgetting n=0, 1.
11. Partition failing to advance `i` or decrement `gt` on some branch.
12. Dropping duplicates when the contract specifies multiset sorting.
13. Checking nondecreasing order without checking permutation preservation.
14. Using the same implementation as both algorithm and oracle.
15. Checking only idempotence without comparing against expected results.
16. Testing stable sort outputs without original IDs.
17. Leaving seeds unfixed, making random failures unreproducible.
18. Not saving the shrunk failing input after fixing a bug.
19. Treating one wall-clock run as a complexity proof.
20. Testing ascending plain BST inserts and assuming `TreeMap` degrades identically.
21. Skipping reversed or duplicate BST insertions.
22. Using recursive height checks on giant chain trees.
23. Measuring BFS queues while forgetting to mark `visited` on enqueue.
24. Running recursive DFS on long paths without depth checks.
25. Assuming graphs with equal V,E have equal memory peaks.
26. Ignoring hot keys, skew, and overloaded partitions.
27. Comparator `a-b` overflowing integers.
28. Midpoint `(lo+hi)/2` overflowing.
29. Setting complexity budgets unattached to a concrete implementation.
30. Keeping `"comparisons==2016"` assertions after improving pivot selection.
31. Running heavy resource stress inside default fast unit tests.
32. Mixing correctness, resource stress, and performance benchmarks together.
33. Assuming one adversarial test represents every algorithm variant.
34. Treating duplicate inputs as invalid when the contract permits them.
35. Testing only one size n while missing boundaries near powers of two.
36. Reporting only mean time while ignoring tail latency or peak memory.
37. Not validating bounds of test-generator inputs.
38. Omitting metrics, version, and seed in regression reports.
39. Skipping all-equal inputs because "they carry no information."
40. Failing to check whether the spec asks for first/last occurrence or any occurrence.

## 19. Exercises with Answers

### Exercise 1 — Last-Pivot Counterexample

How does last-pivot Lomuto split `[1,2,3,4,5]` on the first step?

**Answer:** One partition of 4 elements and one of 0; pivot 5 stays at the end.

### Exercise 2 — Comparisons at n=12

`C(12)` for a chain of n−1/0 splits?

**Answer:** 12×11/2=66.

### Exercise 3 — Comparisons at n=64

**Answer:** 64×63/2=2016.

### Exercise 4 — Bound at n=1000

**Answer:** 1000×999/2=499500.

### Exercise 5 — Equal Keys

Why can Lomuto using `<=` degrade on all-equal inputs?

**Answer:** Every element goes to one side, leaving a subproblem of size n−1.

### Exercise 6 — Three-Way All-Equal

With 12 equal elements, how many element-vs-pivot comparisons does the demo make?

**Answer:** 12.

### Exercise 7 — Three-Way Worst Case

Does first-pivot three-way guarantee O(n log n) worst-case?

**Answer:** No, repeated extreme pivots still yield O(n²).

### Exercise 8 — Random Pivot

What does a fixed seed help with?

**Answer:** Replaying the exact pivot/input sequence for debugging, without guaranteeing absence of bad cases.

### Exercise 9 — Introsort

Why does introsort use a fallback?

**Answer:** Prevents skewed recursion/partitioning from causing prolonged worst-case behavior.

### Exercise 10 — Sorted BST

Inserting `1..15` into an unbalanced BST gives what height?

**Answer:** 15.

### Exercise 11 — Descending BST

Inserting `15..1` gives what height?

**Answer:** 15, a left-leaning chain.

### Exercise 12 — Insert Comparisons

Number of comparisons in the 15-node chain BST per the demo?

**Answer:** 105.

### Exercise 13 — Median-First

Inserting midpoint first for 15 consecutive keys yields what height?

**Answer:** 4.

### Exercise 14 — Balanced Insert Comparisons

**Answer:** 34.

### Exercise 15 — BST Duplicates

Inserting eight `7`s into a duplicate-right BST?

**Answer:** Chain of height 8.

### Exercise 16 — `TreeMap`

Can chain-BST heights imply Java's `TreeMap` also reaches height 15?

**Answer:** No, `TreeMap` self-balances via a Red-Black tree.

### Exercise 17 — Path Graph

A 15-vertex path has what DFS max depth from an endpoint?

**Answer:** 15 counting active node calls.

### Exercise 18 — Star Graph

15-vertex star, DFS max depth from the center?

**Answer:** 2.

### Exercise 19 — Star BFS

Peak queue length after expanding the center of a 15-vertex star?

**Answer:** 14.

### Exercise 20 — Path BFS

Peak queue length of BFS from an endpoint of a path?

**Answer:** 1.

### Exercise 21 — Input Topology

Do a path and star with identical V,E have identical peak memory?

**Answer:** No; DFS depth and BFS queue size differ starkly.

### Exercise 22 — Binary Search

First occurrence of 2 in `[1,2,2,2,5]`?

**Answer:** Index 1 (0-based).

### Exercise 23 — Comparator

Why avoid `a-b`?

**Answer:** `int` overflow flips comparison signs.

### Exercise 24 — Reproducibility

What is `Random(543)` used for?

**Answer:** Fixing the random input sequence for repeatable runs and debugging.

### Exercise 25 — Structured Case Count

With 7 data shapes for n=0..64, what is the total?

**Answer:** 65×7=455.

### Exercise 26 — Total Tests

Adding 500 random cases to 455 structured cases?

**Answer:** 955 cases.

### Exercise 27 — Idempotence

Does `sort(sort(a))=sort(a)` prove sorting is correct?

**Answer:** No; a broken algorithm can return the same wrong result twice.

### Exercise 28 — Oracle

Appropriate independent oracle for primitive integer sorting in Java?

**Answer:** `Arrays.sort(copy)` checking the full array.

### Exercise 29 — Performance

Advantage of counting comparisons over wall-clock time at small n?

**Answer:** Accurately exposes degenerate partition chains while avoiding runtime noise.

### Exercise 30 — Resource Safety

Must you trigger `StackOverflowError` at huge n to detect growth trends?

**Answer:** No; measure `maxDepth` at small n and isolate large stress tests under resource budgets.

### Exercise 31 — Stress Size

Should you test only n=1000?

**Answer:** No; also test n=0, 1, 2 and sizes around critical boundaries.

### Exercise 32 — Regression

After fixing the pivot strategy, should you keep the sorted input that triggered the failure?

**Answer:** Yes, as a permanent regression test.

## 20. Adversarial Test Suite Checklist

1. Have input contracts and limits been read accurately?
2. Are correctness, complexity, and benchmarks separated?
3. Are n=0, n=1, and n=2 included?
4. Is a sorted array tested?
5. Is a reversed array tested?
6. Is an all-equal array tested?
7. Are low-cardinality duplicates tested?
8. Is a nearly sorted array tested?
9. Is an organ-pipe array tested?
10. Is a sawtooth array tested?
11. Are alternating extremes tested?
12. Are `MIN_VALUE`/`MAX_VALUE` cases included?
13. Is comparator overflow tested?
14. Is midpoint overflow checked?
15. Are adversarial cases tailored to the actual pivot/algorithm variant?
16. Are comparisons counted?
17. Is partition balance monitored?
18. Is max recursion depth measured?
19. Is output checked against an independent oracle?
20. Are both nondecreasing order and permutation verified?
21. For stable sorts, is tie order checked?
22. Is idempotence checked?
23. Is a fixed seed used?
24. Are failing inputs saved?
25. Are counterexamples shrunk?
26. Are seeded random cases included alongside structured cases?
27. Is duplicate-heavy behavior checked?
28. Are regression tests added after fixes?
29. Is sorted BST insertion tested?
30. Is reversed BST insertion tested?
31. Is the BST duplicate policy explicit?
32. Is chain height contrasted with balanced height?
33. Is plain BST distinguished from self-balancing `TreeMap`?
34. Is a long path graph tested?
35. Is a wide star graph tested?
36. Is peak BFS queue length measured?
37. Is DFS recursion depth measured?
38. Does BFS mark visited on enqueue?
39. Is graph reachability checked against an oracle?
40. Do tests avoid crashing the runner via giant stacks?
41. Are skewed/hot-key distributions included for partitioning?
42. Do separate stress runs enforce resource/time budgets?
43. Do benchmarks include warmup and multiple runs?
44. Is logging excluded from benchmarks?
45. Are JVM, algorithm, seed, and n logged on failure?
46. Are proven complexity bounds stated instead of relying solely on test counts?
47. Is output correctness checked even under degraded performance?
48. Is memory/stack overflow risk assessed separately?
49. Are adversarial tests integrated appropriately into CI?
50. Do complexity regression guards allow upgrading to better algorithms without blocking improvements?

**Summary:** Ordered and imbalanced inputs rarely break computational contracts; instead they break **structural assumptions**: extreme pivot selection, BST chains, deep DFS, wide BFS queues, or overloaded workers. A trustworthy test suite combines **purposeful structural patterns**, **independent oracles**, **explainable instrumentation**, and **reproducible regression tests**. Right answers, bounded worst-case complexity, and fast wall-clock execution are three distinct questions; test each one separately.
