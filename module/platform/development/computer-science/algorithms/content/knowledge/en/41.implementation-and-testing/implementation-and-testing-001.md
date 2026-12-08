# Mapping Pseudocode to Data Types and Function Interfaces

**Mapping pseudocode to a program** is not just replacing `FOR` with `for` and `IF` with `if`. The programmer must decide which **data types** represent the abstract concepts in the algorithm — "sorted array", "position", "range", "vertex", "not found", "path", "answer" — what values the functions accept and return, where input constraints are checked, whether a function may mutate its input, and how to prove and test correctness.

This lesson belongs to **Implementation and Testing** in Computer Science Algorithms, focusing on **"Mapping Pseudocode to Data Types and Function Interfaces"**. The document builds a workflow from specification to Java 17+, explaining how to choose `int[]`, `long`, `List`, `record`, `OptionalInt`, half-open range conventions, invariants, indexing bugs, and overflow. The two running examples are **binary search lower/upper bound** and **BFS shortest paths on an unweighted graph**. Each example includes function signatures, pre/postconditions, proofs, standalone Java code, stdout, and verification using an independent oracle based on a different algorithm.

## 1. From Pseudocode to Function Contracts

Given the pseudocode:

~~~text
LOWER_BOUND(A, x):
    l = 0
    r = length(A)
    while l < r:
        m = floor((l+r)/2)
        if A[m] < x:
            l = m+1
        else:
            r = m
    return l
~~~

Before translating, we must answer:

1. Is `A` a random-access array or a sequential read-only stream?
2. Is `A` already sorted in **nondecreasing** order, or must the function sort it itself?
3. Are positions 0-based or 1-based?
4. Is `r` an element index or an **exclusive right boundary**?
5. When x does not appear, what result is returned?
6. Are duplicate values allowed? When present, do we want the first element or any element?
7. Is an empty array valid?
8. Is mutating the input array allowed?
9. Is the expected complexity O(log n) or O(n)?
10. Is invalid input a valid "no result" case or a contract violation?

Only after defining these answers does step-by-step translation into Java become unambiguous.

### Five Implementation Layers

| Layer | Key Question | Example |
| --- | --- | --- |
| Representation | How is the data stored? | `int[]` for a sequence, adjacency list for a graph |
| API | What parameters does it take, and what type does it return? | `int lowerBound(int[],int)` |
| Contract | Preconditions, postconditions, exceptions, input mutation rights? | Array is sorted, no mutation |
| Invariant | What holds true after each step? | Answer lies in [lo,hi] |
| Verification | How to detect deviation from pseudocode? | Linear scan / Floyd–Warshall oracle |

**A program that compiles does not prove it models the problem correctly.**

## 2. Choosing Data Types by Domain and Operations

| Concept | Java 17+ | Notes |
| --- | --- | --- |
| Array index, typical vertex count | `int` | Valid indices 0..n−1 |
| Single integer element | `int` or `long` | Consider input domain |
| Sum of multiple `int` elements | `long` | Avoid `int` overflow |
| Sum exceeding `long` | `BigInteger` | Exact arbitrary-precision integer arithmetic |
| Fixed-length sequence | `int[]`, `long[]` | O(1) access, mutable |
| Dynamic sequence | `ArrayList<T>` | Boxing overhead with `Integer` and insert/delete cost |
| FIFO queue | `ArrayDeque<T>` | Suitable for BFS |
| Priority heap | `PriorityQueue<T>` | Cannot replace FIFO when the algorithm requires FIFO |
| Membership set | `HashSet<T>` | Average O(1), no guaranteed iteration order |
| Lookup map | `HashMap<K,V>` | Distinguishes missing keys |
| Multi-field result | `record` or dedicated class | Named fields reduce positional confusion |
| Possibly absent index | `OptionalInt` | Distinguishes "absent" from index=0 |
| Index interval | `record IndexRange` | Enforces l≤r constraint |
| Sparse graph | `List<List<Integer>>` | Adjacency list O(V+E) |
| Algorithm state | Arrays, dedicated record/class | Do not expose ambiguous sentinels |

**Do not proliferate classes unnecessarily** if only a single integer is needed, yet do not cram a multi-meaning result into an `int[][]` with cryptic numbered rows either.

## 3. 0-Based Indexing and Half-Open Ranges [l,r)

In this codebase, all arrays have element indices `0..n−1`, and a range [l,r) is valid if:

\[
0\le l\le r\le n.
\]

The range includes l and excludes r; its length is r−l.

| n=6, sequence [1,2,2,2,5,9] | Interpretation |
| --- | --- |
| [0,6) | All six elements |
| [1,4) | Three elements equal to 2 |
| [3,3) | Empty range |
| [6,6) | Empty range at the end of the array |
| [0,7) | Invalid because r>n |
| [4,2) | Invalid because l>r |

In particular, **n is a valid right boundary but not a valid element index**. In binary search, hi=n can occur and returning n can be correct; however, accessing `a[n]` is an error.

If a problem statement uses closed intervals [l,r], convert consistently to [l,r+1) and ensure r<n. Do not switch conventions between code, output, and oracle.

### A Record for Ranges

`record IndexRange(int fromInclusive,int toExclusive)` can check `from≥0`, `to≥from` and provide a `length()` method. However, the record does not know the n of a specific array, so any function using it must still check `to≤n`.

This is an example of **enforcing constraints at the right layer**: check data-independent validity in the constructor, and data-dependent bounds in the consuming method.

## 4. Preconditions, Postconditions, and Invariants

**Precondition:** what the caller must guarantee before calling the function. Lower bound requires the array to be **sorted in nondecreasing order**.

**Postcondition:** what is guaranteed upon successful return. For p=lowerBound(a,key):

\[
0\le p\le n,\quad
a[i]<key\ (i<p),\quad
a[i]\ge key\ (i\ge p).
\]

Thus p is the first index with value ≥key, or n if none exists.

**Loop invariant:** after each iteration of binary search, the answer remains in the candidate range [lo,hi]; each step reduces hi−lo, so the loop terminates.

### Should We Check "Is Sorted" on Every Call?

Checking every pair a[i]≤a[i+1] takes O(n), destroying the O(log n) complexity. An efficient API can document the **precondition** and trust the caller. If self-protection is desired, provide `sortedCopy(input)` in O(n log n) before running multiple searches. Never silently add an O(n) scan to a function promised to be O(log n).

## 5. Insertion Point vs. Found Element

Suppose:

`sorted=[1,2,2,2,5,9]`.

**Lower bound**: first index with value ≥key.

- key=2 → 1.
- key=3 → 4, **even though 3 does not appear**.
- key=−5 → 0.
- key=99 → 6=n.

**Upper bound**: first index with value >key.

- key=2 → 4.
- key=3 → 4.
- key=99 → 6.

**Equal range** for key=2 is [1,4), consisting of three elements.

**First occurrence** must report "element not found" when key=3 or 99. A different contract is needed:

`OptionalInt firstOccurrence(int[] sorted,int key)`.

If key is absent, return `OptionalInt.empty()`. If key is at index 0, return `OptionalInt.of(0)`. Never use 0 as a sentinel because 0 is a valid index. A sentinel of −1 may be used in a simple API if clearly documented, but `OptionalInt` makes absence explicit.

### The Exact Comparison Is Part of the Specification

In lower bound, the condition is `a[mid]<target`. Changing it to `a[mid]<=target` turns the result into **upper bound**. One small character can change the entire meaning of the API when duplicates exist.

Mid should be written:

`int mid=lo+(hi-lo)/2;`

instead of `(lo+hi)/2` to avoid the possibility of adding two large indices causing `int` overflow.

## 6. Invariant and Proof of Lower Bound

Start with lo=0, hi=n. Consider the first position p where a[p]≥target, or p=n.

- Initially p∈[0,n].
- If a[mid]<target, every position i≤mid has a[i]<target because the array is nondecreasing. Thus p≥mid+1, so setting lo=mid+1 does not discard the answer.
- If a[mid]≥target, the answer satisfies p≤mid, so setting hi=mid does not discard the answer.
- When lo<hi, mid lies in [lo,hi−1], so the candidate range shrinks.
- When lo=hi, p=lo and the function returns the exact position.

Distinct elements are not required. Equal elements are precisely where lower bound and upper bound show their difference.

## 7. Ownership and Data Mutation

Pseudocode `"SORT(A)"` does not specify whether A is modified. Java's `Arrays.sort(int[])` **sorts in-place**, altering the input order. If the caller needs to preserve the original, implement:

~~~java
static int[] sortedCopy(int[] input) {
    Objects.requireNonNull(input);
    int[] copy = input.clone();
    Arrays.sort(copy);
    return copy;
}
~~~

With `input=[9,2,2,1,5,2]`, `sortedCopy(input)` returns `[1,2,2,2,5,9]` while `input` remains unchanged.

`int[] alias=input;` is **not a copy**: both variables point to the same array. With nested lists, copying only the outer list is a **shallow copy**; inner lists can still be modified unless protected.

Function signatures should clearly state whether they **read input**, **mutate input**, or **return a snapshot**. An API returning mutable data without stating ownership is a source of subtle bugs, especially across consecutive tests or shared threads.

## 8. Encoding Empty Results Differently from Input Errors

| Situation | Is it an error? | Reasonable result / behavior |
| --- | --- | --- |
| Searching for a non-existent key in a sorted array | No | `OptionalInt.empty()` |
| LowerBound greater than all elements | No | n |
| Sum of valid empty range [n,n) | No | 0 |
| BFS cannot reach target vertex | No | Empty distance, path [] |
| BFS to the source itself | No | Distance 0, path [source] |
| Index source=n | Yes | `IllegalArgumentException` |
| Range [l,r) with l>r | Yes | `IllegalArgumentException` |
| Edge pointing outside 0..n−1 | Yes | `IllegalArgumentException` |
| Null input array | Yes | `Objects.requireNonNull` |

Do not collapse everything to 0: 0 can be a valid empty sum, a valid index, and the distance from source to itself.

## 9. Choosing `long` for Sums, Not Just Looking at Element Type

Given:

`[2147483647,2147483647]`

the exact sum is:

\[
2\times2{,}147{,}483{,}647
=4{,}294{,}967{,}294,
\]

which exceeds `Integer.MAX_VALUE`. Therefore use a `long` accumulator:

~~~java
long sum = 0L;
for (int x : values) sum += x;
~~~

When multiplying two `int` values and assigning to `long`, cast **before** multiplication:

`long product=(long)a*b;`

not `long product=a*b;` because `int` multiplication can overflow before assignment.

`long` also has limits. If data may exceed 64 bits, use `BigInteger` or an explicit overflow-checking policy. In Java, `Math.addExact` and `Math.multiplyExact` detect overflow and throw an exception, which must be handled in accordance with the contract.

## 10. Mapping BFS Pseudocode to Graph Structures

Pseudocode:

~~~text
BFS(G, source):
    for each vertex v:
        distance[v] = unknown
        parent[v] = none
    distance[source] = 0
    Q.pushBack(source)
    while Q not empty:
        v = Q.popFront()
        for u in neighbors(v):
            if distance[u] is unknown:
                distance[u] = distance[v]+1
                parent[u] = v
                Q.pushBack(u)
    return distance, parent
~~~

Implementation decisions to clarify:

- Vertices are `int`, numbered 0..V−1.
- The graph in this example is **directed and unweighted**.
- The input builder accepts `int[][] edges`, each row having exactly two endpoints.
- The algorithm graph uses `List<List<Integer>>`, i.e., adjacency lists.
- Neighbors are kept in **the exact order of the source edges**.
- Self-loops and duplicate edges are allowed.
- BFS uses `ArrayDeque<Integer>` as a **FIFO queue**.
- Internally, `distance[v]=−1` represents unvisited / unreachable.
- `parent[v]=−1` for source or unreachable vertices.
- Externally, provide `OptionalInt distanceTo(v)`, `List<Integer> pathTo(v)`.

### Why Choose an Adjacency List?

With V vertices and E edges, an adjacency list needs O(V+E) memory; when BFS processes a vertex, it only iterates over its actual neighbors. A V×V adjacency matrix needs O(V²) memory and may have to scan V columns to find neighbors. A plain edge list uses O(E) memory, but scanning all E edges on every neighbor lookup would greatly increase BFS time.

### Directed Does Not Automatically Mean Undirected

If there is an edge `0→1`, a directed graph does not automatically have `1→0`. For an undirected graph, the builder must add both directions or the input must list both directions explicitly. Never alter graph-type semantics when translating pseudocode to code.

## 11. `BfsResult`: A Meaningful Multi-Field Result

Signature:

`BfsResult bfs(List<List<Integer>> adjacency,int source)`.

Record fields:

- `source`: starting vertex.
- `distance[]`: edge count distance, or −1 when unreachable.
- `parent[]`: a shortest-path tree according to BFS order.

Public API:

`OptionalInt distanceTo(int target)`

`List<Integer> pathTo(int target)`

**Do not use an undocumented `int[][]`** where row 0 is distance and row 1 is parent. Using a record with named fields helps both IDEs and readers understand the exact meaning.

### Valid Paths

If target is reachable, `pathTo(target)` returns the list of vertices from source to target, **inclusive of both endpoints**, with:

\[
\operatorname{path.size()}=\operatorname{distance}[target]+1.
\]

If unreachable, return `List.of()`. When target=source, return `[source]`, non-empty.

The parent chain of a reachable vertex decreases distance by 1 at each edge; therefore it terminates at source and cannot contain cycles.

### Defending Against Result Mutation

A record containing arrays still holds mutable data. The sample code clones `distance` and `parent` in the constructor and also clones in the accessors; therefore:

~~~java
int[] copy = result.distance();
copy[0] = 999;
~~~

does not alter the value seen by `result.distanceTo(0)`. `pathTo` returns `List.copyOf`, which cannot be modified by the caller.

**Cost:** retrieving the full array via the accessor is O(V) due to cloning; retrieving a single distance via `distanceTo` is O(1). High-performance applications can design a different API, provided ownership is explicitly documented.

## 12. BFS Preconditions and Postconditions

Preconditions:

1. Graph is non-null.
2. Every adjacency list is non-null.
3. Every endpoint is valid in 0..V−1; no null neighbor.
4. Source is valid.
5. Graph is not concurrently modified while BFS runs.

BFS on an empty graph has no valid source, so `bfs(empty,0)` must throw an error. However, the builder `directedGraph(0,new int[0][2])` can legitimately return a valid empty graph.

Postconditions:

- `distance[source]=0`.
- Every reachable vertex has distance equal to the minimum number of edges.
- Unreachable vertices have internal distance/parent equal to −1.
- Every reachable vertex other than source has a parent with an edge leading to it and distance(parent)=distance(v)−1.
- Returned paths use only actual edges and have edge count equal to distance.

### Proof of BFS Correctness

A FIFO queue causes vertices to be visited in **distance layers**. Source belongs to layer 0; every newly discovered neighbor of a layer-d vertex belongs to layer d+1. If a shorter path to a vertex existed, that vertex would have been discovered in an earlier layer. Therefore assigning distance **upon first enqueue** is optimal.

Marking visited upon enqueue rather than waiting until dequeue prevents the same vertex from being enqueued multiple times via different edges.

With an adjacency list, each vertex is dequeued at most once and each edge is inspected at most once, giving O(V+E) time and O(V) auxiliary space. Validating the entire adjacency structure beforehand also takes O(V+E).

## 13. BFS Example with Non-Unique Paths

Graph with six vertices and directed edges:

~~~text
0 -> 1
0 -> 2
1 -> 3
2 -> 3
3 -> 4
5 -> 5
~~~

From source=0:

`distance=[0,1,1,2,3,-1]`.

`parent=[-1,0,0,1,3,-1]`.

- From 0 to 4 there is path `[0,1,3,4]`, length three edges.
- Vertex 5 is unreachable, distanceTo(5)=empty, pathTo(5)=[].
- Path to source 0 is `[0]`, length 0 edges.

The graph also has shortest path `[0,2,3,4]`. Reordering neighbors of 0 can make BFS choose parent[3]=2 instead of 1; **both are valid**. Do not write tests asserting that the parent array must match a single oracle when no tie-breaking rule is specified.

From source=5, only 5 itself is reachable due to the self-loop, so distance is `[-1,-1,-1,-1,-1,0]` and pathTo(5)=[5].

## 14. Independent Testing Instead of Copying the Algorithm as an Oracle

### Binary Search

The oracle uses **linear scan**:

~~~text
linearLower(a, key):
    i=0
    while i<n and a[i]<key:
        i++
    return i

linearUpper(a, key):
    i=0
    while i<n and a[i]<=key:
        i++
    return i
~~~

These two oracles do not use bisection loops, reducing the risk of sharing midpoint or off-by-one bugs. In tests, compare `lowerBound`/`upperBound` against the oracle on **sorted** arrays.

### Range Sum

The oracle sums elements one by one over [l,r) using `long`. Do not merely compare two implementations sharing the same formula or helper if you are testing that very helper.

### BFS

The oracle on small graphs uses **Floyd–Warshall**:

1. d[i][i]=0, all other pairs INF.
2. For edge u→v, set `d[u][v]=min(d[u][v],1)`.
3. For all k,i,j, try path i→k→j.
4. Compare row d[source][v] with BFS distances.

**Self-loop note:** a self-loop v→v must keep distance 0; thus **`min`** is essential. Hardcoding d[v][v]=1 is an oracle bug, not a BFS bug.

For paths, verify:

- If unreachable, path is empty.
- If reachable, start of path=source, end of path=target.
- Each consecutive pair of vertices is a valid edge.
- Number of edges on path equals optimal distance.

Do not enforce a single parent array when multiple shortest paths have equal length.

## 15. Pseudocode → Java API Mapping Table

| Meaning | Java Interface | Contract |
| --- | --- | --- |
| Create sorted copy | `int[] sortedCopy(int[])` | Does not mutate input |
| First position ≥key | `int lowerBound(int[],int)` | Input sorted; returns 0..n |
| First position >key | `int upperBound(int[],int)` | Input sorted; returns 0..n |
| Span of values equal to key | `IndexRange equalRange(int[],int)` | [lower,upper) |
| First occurrence position | `OptionalInt firstOccurrence(int[],int)` | Empty if absent |
| Sum of a range | `long rangeSum(int[],IndexRange)` | Array unmodified, r≤n |
| Build directed graph | `List<List<Integer>> directedGraph(int,int[][])` | Valid edge input, snapshot |
| BFS distances and parents | `BfsResult bfs(List<List<Integer>>,int)` | Valid source, read-only graph |
| Distance to a vertex | `OptionalInt distanceTo(int)` | Unreachable → empty |
| A shortest path | `List<Integer> pathTo(int)` | Unreachable → [] |

These signatures are one **concrete** design decision, not the only one. A project could use sealed result types, graph wrappers, or generic types. What must be preserved is **clear and testable semantics**.

## 16. Java 17+ — Complete Program

Save the code below as **`PseudocodeToJavaDemo.java`**. The program uses only the JDK and runs on Java 17 or higher. Algorithm functions do not read `System.in` or print to `System.out`; only the `main` layer formats results. This lets tests invoke every function directly.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.OptionalInt;
import java.util.Random;

public class PseudocodeToJavaDemo {

    record IndexRange(int fromInclusive, int toExclusive) {
        IndexRange {
            if (fromInclusive < 0 || toExclusive < fromInclusive)
                throw new IllegalArgumentException("Invalid range");
        }

        int length() {
            return toExclusive - fromInclusive;
        }

        String compact() {
            return "[" + fromInclusive + ","
                    + toExclusive + ")";
        }
    }

    static void checkVertex(int vertex, int count) {
        if (vertex < 0 || vertex >= count)
            throw new IllegalArgumentException("Invalid vertex");
    }

    static int[] sortedCopy(int[] input) {
        Objects.requireNonNull(input, "input");
        int[] copy = input.clone();
        Arrays.sort(copy);
        return copy;
    }

    // Precondition: sorted is nondecreasing.
    static int lowerBound(int[] sorted, int target) {
        Objects.requireNonNull(sorted, "sorted");
        int lo = 0, hi = sorted.length;
        while (lo < hi) {
            int mid = lo + (hi - lo) / 2;
            if (sorted[mid] < target) lo = mid + 1;
            else hi = mid;
        }
        return lo;
    }

    static int upperBound(int[] sorted, int target) {
        Objects.requireNonNull(sorted, "sorted");
        int lo = 0, hi = sorted.length;
        while (lo < hi) {
            int mid = lo + (hi - lo) / 2;
            if (sorted[mid] <= target) lo = mid + 1;
            else hi = mid;
        }
        return lo;
    }

    static IndexRange equalRange(int[] sorted, int target) {
        return new IndexRange(
                lowerBound(sorted, target),
                upperBound(sorted, target));
    }

    static OptionalInt firstOccurrence(int[] sorted, int target) {
        int index = lowerBound(sorted, target);
        if (index < sorted.length
                && sorted[index] == target)
            return OptionalInt.of(index);
        return OptionalInt.empty();
    }

    static String show(OptionalInt value) {
        return value.isPresent()
                ? Integer.toString(value.getAsInt()) : "empty";
    }

    static long rangeSum(int[] values, IndexRange range) {
        Objects.requireNonNull(values, "values");
        Objects.requireNonNull(range, "range");
        if (range.toExclusive() > values.length)
            throw new IllegalArgumentException(
                    "Range exceeds array length");
        long sum = 0L;
        for (int i = range.fromInclusive();
                i < range.toExclusive(); i++)
            sum += values[i];
        return sum;
    }

    // Create directed adjacency lists and freeze both levels.
    static List<List<Integer>> directedGraph(
            int vertexCount, int[][] edges) {
        if (vertexCount < 0)
            throw new IllegalArgumentException(
                    "Negative vertex count");
        Objects.requireNonNull(edges, "edges");

        List<List<Integer>> mutable =
                new ArrayList<>(vertexCount);
        for (int v = 0; v < vertexCount; v++)
            mutable.add(new ArrayList<>());

        for (int[] edge : edges) {
            if (edge == null || edge.length != 2)
                throw new IllegalArgumentException("Bad edge");
            checkVertex(edge[0], vertexCount);
            checkVertex(edge[1], vertexCount);
            mutable.get(edge[0]).add(edge[1]);
        }

        List<List<Integer>> frozen =
                new ArrayList<>(vertexCount);
        for (List<Integer> neighbors : mutable)
            frozen.add(List.copyOf(neighbors));
        return List.copyOf(frozen);
    }

    // Defensive copies prevent the caller changing BFS results.
    record BfsResult(int source, int[] distance, int[] parent) {
        BfsResult {
            Objects.requireNonNull(distance, "distance");
            Objects.requireNonNull(parent, "parent");
            if (distance.length != parent.length)
                throw new IllegalArgumentException("Bad result arrays");
            distance = distance.clone();
            parent = parent.clone();
        }

        @Override
        public int[] distance() {
            return distance.clone();
        }

        @Override
        public int[] parent() {
            return parent.clone();
        }

        OptionalInt distanceTo(int target) {
            checkVertex(target, distance.length);
            return distance[target] < 0
                    ? OptionalInt.empty()
                    : OptionalInt.of(distance[target]);
        }

        List<Integer> pathTo(int target) {
            checkVertex(target, distance.length);
            if (distance[target] < 0)
                return List.of();

            List<Integer> reversed = new ArrayList<>();
            for (int v = target; v != -1; v = parent[v])
                reversed.add(v);
            Collections.reverse(reversed);
            return List.copyOf(reversed);
        }
    }

    static BfsResult bfs(
            List<List<Integer>> adjacency, int source) {
        Objects.requireNonNull(adjacency, "adjacency");
        int n = adjacency.size();
        checkVertex(source, n);

        for (List<Integer> neighbors : adjacency) {
            if (neighbors == null)
                throw new IllegalArgumentException(
                        "Null adjacency row");
            for (Integer u : neighbors) {
                if (u == null)
                    throw new IllegalArgumentException(
                            "Null neighbor");
                checkVertex(u, n);
            }
        }

        int[] distance = new int[n];
        int[] parent = new int[n];
        Arrays.fill(distance, -1);
        Arrays.fill(parent, -1);

        ArrayDeque<Integer> queue = new ArrayDeque<>();
        distance[source] = 0;
        queue.addLast(source);

        while (!queue.isEmpty()) {
            int v = queue.removeFirst();
            for (int u : adjacency.get(v)) {
                if (distance[u] >= 0) continue;
                distance[u] = distance[v] + 1;
                parent[u] = v;
                queue.addLast(u);
            }
        }
        return new BfsResult(source, distance, parent);
    }

    static int edgeCount(List<List<Integer>> graph) {
        int result = 0;
        for (List<Integer> neighbors : graph)
            result += neighbors.size();
        return result;
    }

    // Independent linear oracles for binary search.
    static int linearLower(int[] sorted, int target) {
        int i = 0;
        while (i < sorted.length && sorted[i] < target)
            i++;
        return i;
    }

    static int linearUpper(int[] sorted, int target) {
        int i = 0;
        while (i < sorted.length && sorted[i] <= target)
            i++;
        return i;
    }

    static long bruteSum(int[] a, int l, int r) {
        long result = 0L;
        for (int i = l; i < r; i++)
            result += a[i];
        return result;
    }

    static void randomSearchTests(Random random) {
        for (int trial = 0; trial < 700; trial++) {
            int n = random.nextInt(101);
            int[] data = new int[n];
            for (int i = 0; i < n; i++)
                data[i] = random.nextInt(501) - 250;
            int[] backup = data.clone();
            int[] sorted = sortedCopy(data);
            if (!Arrays.equals(data, backup))
                throw new AssertionError(
                        "sortedCopy changed input");

            for (int query = 0; query < 25; query++) {
                int target = random.nextInt(601) - 300;
                int lo = lowerBound(sorted, target);
                int hi = upperBound(sorted, target);
                if (lo != linearLower(sorted, target)
                        || hi != linearUpper(sorted, target))
                    throw new AssertionError(
                            "Binary search mismatch");

                OptionalInt found = firstOccurrence(
                        sorted, target);
                boolean exists = lo < n
                        && sorted[lo] == target;
                if (found.isPresent() != exists
                        || (exists && found.getAsInt() != lo))
                    throw new AssertionError(
                            "First occurrence mismatch");

                IndexRange equal = equalRange(sorted, target);
                if (equal.fromInclusive() != lo
                        || equal.toExclusive() != hi)
                    throw new AssertionError(
                            "Equal range mismatch");

                int l = random.nextInt(n + 1);
                int r = l + random.nextInt(n - l + 1);
                if (rangeSum(sorted, new IndexRange(l, r))
                        != bruteSum(sorted, l, r))
                    throw new AssertionError(
                            "Range sum mismatch");
            }
        }
        System.out.println(
                "searchRandom=PASS (700 datasets, 17500 queries)");
    }

    // Independent Floyd-Warshall oracle on small graphs.
    static int[][] floydDistances(int n, int[][] edges) {
        final int INF = 1_000_000;
        int[][] d = new int[n][n];
        for (int i = 0; i < n; i++) {
            Arrays.fill(d[i], INF);
            d[i][i] = 0;
        }
        for (int[] edge : edges) {
            int u = edge[0], v = edge[1];
            // Preserve d[v][v]=0 if the edge is a self-loop.
            d[u][v] = Math.min(d[u][v], 1);
        }
        for (int k = 0; k < n; k++)
            for (int i = 0; i < n; i++)
                for (int j = 0; j < n; j++)
                    d[i][j] = Math.min(
                            d[i][j], d[i][k] + d[k][j]);
        return d;
    }

    static void randomGraphTests(Random random) {
        final int INF = 1_000_000;
        for (int trial = 0; trial < 350; trial++) {
            int n = 1 + random.nextInt(30);
            int m = random.nextInt(100);
            int[][] edges = new int[m][2];
            for (int i = 0; i < m; i++) {
                edges[i][0] = random.nextInt(n);
                edges[i][1] = random.nextInt(n);
            }

            List<List<Integer>> graph = directedGraph(n, edges);
            int source = random.nextInt(n);
            BfsResult result = bfs(graph, source);
            int[][] oracle = floydDistances(n, edges);

            for (int v = 0; v < n; v++) {
                int expected = oracle[source][v] == INF
                        ? -1 : oracle[source][v];
                if (result.distanceTo(v).orElse(-1) != expected)
                    throw new AssertionError(
                            "BFS distance mismatch");

                List<Integer> path = result.pathTo(v);
                if (expected < 0) {
                    if (!path.isEmpty())
                        throw new AssertionError(
                                "Unreachable has path");
                    continue;
                }

                if (path.size() != expected + 1
                        || path.get(0) != source
                        || path.get(path.size() - 1) != v)
                    throw new AssertionError(
                            "Wrong path endpoints or length");

                for (int i = 1; i < path.size(); i++) {
                    if (!graph.get(path.get(i - 1))
                            .contains(path.get(i)))
                        throw new AssertionError(
                                "Path uses missing edge");
                }

                if (v != source) {
                    int predecessor = result.parent()[v];
                    if (predecessor < 0
                            || !graph.get(predecessor).contains(v)
                            || result.distanceTo(predecessor)
                                    .orElse(-1) != expected - 1)
                        throw new AssertionError(
                                "Wrong parent relation");
                }
            }
        }
        System.out.println(
                "graphRandom=PASS (350 graphs)");
    }

    public static void main(String[] args) {
        int[] original = {9, 2, 2, 1, 5, 2};
        int[] sorted = sortedCopy(original);
        System.out.println("original="
                + Arrays.toString(original));
        System.out.println("sorted="
                + Arrays.toString(sorted));

        for (int key : new int[]{2, 3, -5, 99}) {
            IndexRange range = equalRange(sorted, key);
            System.out.println("key=" + key
                    + " lower=" + range.fromInclusive()
                    + " upper=" + range.toExclusive()
                    + " range=" + range.compact()
                    + " count=" + range.length()
                    + " first="
                    + show(firstOccurrence(sorted, key)));
        }

        int[] empty = new int[0];
        System.out.println("empty lower="
                + lowerBound(empty, 7)
                + " range=" + equalRange(empty, 7).compact()
                + " sum=" + rangeSum(
                        empty, new IndexRange(0, 0)));

        System.out.println("range="
                + new IndexRange(1, 4).compact()
                + " sum=" + rangeSum(
                        sorted, new IndexRange(1, 4)));
        System.out.println("wide sum=" + rangeSum(
                new int[]{Integer.MAX_VALUE, Integer.MAX_VALUE},
                new IndexRange(0, 2)));

        int[][] edges = {
            {0, 1}, {0, 2}, {1, 3},
            {2, 3}, {3, 4}, {5, 5}
        };
        List<List<Integer>> graph = directedGraph(6, edges);
        BfsResult result = bfs(graph, 0);
        System.out.println("graph vertices=" + graph.size()
                + " edges=" + edgeCount(graph));
        System.out.println("bfs source=0 distance="
                + Arrays.toString(result.distance())
                + " parent=" + Arrays.toString(result.parent()));
        System.out.println("bfs to4 distance="
                + show(result.distanceTo(4))
                + " path=" + result.pathTo(4));
        System.out.println("bfs to5 distance="
                + show(result.distanceTo(5))
                + " path=" + result.pathTo(5));

        BfsResult from5 = bfs(graph, 5);
        System.out.println("bfs from5 distance="
                + Arrays.toString(from5.distance())
                + " pathTo5=" + from5.pathTo(5));

        int[] snapshot = result.distance();
        snapshot[0] = 999;
        System.out.println("snapshot distance0="
                + show(result.distanceTo(0)));

        try {
            rangeSum(sorted, new IndexRange(0, 7));
            throw new AssertionError("Expected range error");
        } catch (IllegalArgumentException expected) {
            System.out.println("invalidRange=rejected");
        }

        try {
            bfs(graph, 6);
            throw new AssertionError("Expected vertex error");
        } catch (IllegalArgumentException expected) {
            System.out.println("invalidVertex=rejected");
        }

        try {
            directedGraph(2, new int[][]{{0, 2}});
            throw new AssertionError("Expected edge error");
        } catch (IllegalArgumentException expected) {
            System.out.println("invalidEdge=rejected");
        }

        Random random = new Random(5352026L);
        randomSearchTests(random);
        randomGraphTests(random);
    }
}
~~~

### Compile and Run Commands

~~~bash
javac -encoding UTF-8 PseudocodeToJavaDemo.java
java PseudocodeToJavaDemo
~~~

### Expected Output

~~~text
original=[9, 2, 2, 1, 5, 2]
sorted=[1, 2, 2, 2, 5, 9]
key=2 lower=1 upper=4 range=[1,4) count=3 first=1
key=3 lower=4 upper=4 range=[4,4) count=0 first=empty
key=-5 lower=0 upper=0 range=[0,0) count=0 first=empty
key=99 lower=6 upper=6 range=[6,6) count=0 first=empty
empty lower=0 range=[0,0) sum=0
range=[1,4) sum=6
wide sum=4294967294
graph vertices=6 edges=6
bfs source=0 distance=[0, 1, 1, 2, 3, -1] parent=[-1, 0, 0, 1, 3, -1]
bfs to4 distance=3 path=[0, 1, 3, 4]
bfs to5 distance=empty path=[]
bfs from5 distance=[-1, -1, -1, -1, -1, 0] pathTo5=[5]
snapshot distance0=0
invalidRange=rejected
invalidVertex=rejected
invalidEdge=rejected
searchRandom=PASS (700 datasets, 17500 queries)
graphRandom=PASS (350 graphs)
~~~

### Meaning of the Results

- **original/sorted:** input keeps [9,2,2,1,5,2], sorted copy is [1,2,2,2,5,9].
- **key=2:** lower=1, upper=4, equalRange has length 3 and first=1.
- **key=3:** insertion point is 4, but first=empty because key is absent.
- **key=−5/99:** insertion points lie at the start/end of the array, not an error.
- **empty:** empty input and range [0,0) are both valid.
- **range:** sum of three 2s at [1,4) is 6.
- **wide sum:** two `Integer.MAX_VALUE`s yield sum 4,294,967,294 when using `long`.
- **graph:** six vertices, six directed edges, including self-loop 5→5.
- **bfs source=0:** distances [0,1,1,2,3,−1], parent [−1,0,0,1,3,−1].
- **bfs to4:** three edges, path [0,1,3,4]. **bfs to5:** unreachable so distance empty and path [].
- **bfs from5:** reaches only vertex 5, distanceTo(5)=0, pathTo(5)=[5].
- **snapshot:** modifying the cloned array does not corrupt the internal record, so distance0 remains 0.
- **invalidRange/invalidVertex/invalidEdge:** clearly separates invalid input from valid empty results.
- **searchRandom:** 700 datasets, each with 25 targets and 25 ranges, comparing binary search/sum against direct scan oracles.
- **graphRandom:** 350 graphs, comparing BFS against Floyd–Warshall and checking edges, length, and both endpoints of each path.

**Note:** PASS lines confirm the implementation matches on the tested inputs; they do not replace invariant reasoning and pre/postconditions.

## 17. Traceability Table: Specification ↔ Type ↔ Test

| Idea in Pseudocode | Java Contract | Required Tests |
| --- | --- | --- |
| A is sorted | `int[] sorted` is a precondition | Duplicates, negatives, extremes; input not silently sorted |
| First position ≥x | `lowerBound` returns 0..n | `linearLower` oracle |
| First position >x | `upperBound` returns 0..n | `linearUpper` oracle |
| x does not exist | `OptionalInt.empty()` | Absent key at start/middle/end |
| Range [l,r) | `IndexRange`, `r≤n` | l=r, r=n, l>r, r>n |
| Sum may be large | `long` | Two `Integer.MAX_VALUE`s |
| Directed graph | Only add from→to | Do not create reverse edge |
| BFS minimum distance | FIFO queue, dist[] | Floyd oracle |
| Unreachable | Internal −1, Optional API | Isolated vertex |
| Multiple shortest paths | Valid path, do not enforce unique parent | Diamond graph |
| Do not mutate result | Defensive copies | Mutate snapshot then re-read |

This traceability table clarifies why each test case exists. Changing a contract requires reviewing the **return type**, **algorithm code**, and **oracle**.

## 18. Complexity Must Include API Costs

| Method | Time | Auxiliary Memory |
| --- | --- | --- |
| `sortedCopy` | O(n log n) | O(n) for clone, excluding sort stack |
| `lowerBound/upperBound` | O(log n) | O(1) |
| `equalRange/firstOccurrence` | O(log n) | O(1) |
| `rangeSum` | O(r−l) | O(1) |
| `directedGraph` | O(V+E) | O(V+E) |
| `bfs` | O(V+E) | O(V) beyond graph |
| `distanceTo` | O(1) | O(1) |
| `pathTo` | O(L), L is number of vertices in path | O(L) |
| `BfsResult.distance()` | O(V) due to clone | O(V) |
| `floydDistances` | O(V³) | O(V²) |

`rangeSum` in the example is intentionally linear to illustrate the return type and range contract; if many sum queries are needed, prefix sums, a Fenwick tree, or a segment tree can be used as appropriate.

`floydDistances` is intentionally slower than BFS; it is an **independent oracle on small inputs**, not a recommendation to use Floyd for large-scale BFS.

## 19. Things to Check in Java Before Optimizing

### Numeric Types and Overflow

Pseudocode using mathematical integers may omit bounds. Java `int` and `long` both have fixed limits. No cast after an overflowing operation can recover the right answer.

### Data Mutation Rights

`Arrays.sort(a)` mutates `a`. `a.clone()` creates an independent copy. `List.copyOf` only makes the list structure unmodifiable and does not deep-copy mutable objects inside. If inputs are mutable objects, define an ownership and snapshot policy.

### Null vs. Empty

A null array differs from an empty array. A graph with n=0 is valid data to represent, but has no valid source to start BFS. Inputs missing required fields should raise clear exceptions or error types.

### "Absent" State

Index 0, distance 0, and sum 0 can be real values. Never use them as error codes. Use `Optional` or a sentinel outside the valid domain under a consistent contract.

### Right Data Structure for the Operations

BFS needs FIFO. `ArrayDeque.removeFirst()` is amortized O(1); `ArrayList.remove(0)` shifts elements in O(n). `PriorityQueue.poll()` selects by priority, not FIFO; substituting it into BFS alters the pseudocode.

### Tie-Breaking and Correctness

When multiple shortest paths exist, BFS may return different valid parent trees. Only compare distances and path validity, unless the problem specifies a tie-breaking rule.

## 20. Boundary Test Checklist

**Arrays:** empty; single element; all equal elements; negatives; min/max `int`; key smaller/larger than all elements; many duplicates; ranges [0,n), [i,i), [n,n); input not mutated.

**Graphs:** one vertex; no edges; isolated vertex; self-loop; duplicate edges; cycles; multiple shortest paths; one-way edges; source unreachable to some vertices; invalid source; out-of-range neighbor; `pathTo(source)` has exactly one vertex.

**Results:** mutate cloned array and verify `BfsResult` unchanged; invalid range and invalid edge throw exceptions; missing key yields `OptionalInt.empty` rather than a "fake 0 value".

**Property-based testing:** generate random inputs with a fixed seed to reproduce failures; on failure, print seed, n, and a shrinkable input. Add **metamorphic** transformations such as adding an isolated vertex does not change distances among existing vertices, or adding a duplicate of an existing edge does not decrease shortest distances.

## 21. Common Mistakes When Mapping Pseudocode

1. Translating statement-by-statement without defining preconditions.
2. Turning an insertion point into a "found" result.
3. Using index 0 as the absence sentinel.
4. Confusing 0-based and 1-based indexing.
5. Using closed range [l,r] while looping i<r.
6. Using half-open range while still accessing a[r].
7. Computing `(lo+hi)/2` when boundaries can overflow.
8. Changing `<` to `<=` in lower bound.
9. Failing to test duplicate keys.
10. Believing Java's `Arrays.sort` does not mutate input.
11. Writing `int[] alias=input` and thinking it copied.
12. Using `int` for sums that can exceed 32 bits.
13. Multiplying `int*int` before assigning to `long`.
14. Using comparator `a-b` with extreme `int` values causing overflow.
15. Creating a record holding an array whose accessor returns the internal array.
16. Calling a shallow copy a deep copy.
17. Treating `null` and empty the same way.
18. Using an unnamed `int[][]` for a multi-meaning result.
19. Passing an undirected graph to a directed builder without clarification.
20. Failing to validate edge endpoints.
21. Using `PriorityQueue` instead of `ArrayDeque` for BFS.
22. Marking visited upon dequeue, pushing the same vertex into the queue multiple times.
23. Using distance=0 for unreachable.
24. Returning [] for path to source.
25. Returning [target] for path to an unreachable vertex.
26. Asserting a single parent array when multiple shortest paths exist.
27. Using the same algorithm to generate expected output and calling it an independent oracle.
28. Setting self-loop u→u to d[u][u]=1 in Floyd.
29. Omitting tests for n=0, n=1, or r=n.
30. Testing only "does not throw" without checking postconditions.
31. Measuring only core function time while ignoring clone and conversion overhead.
32. Confusing contract errors with valid empty results.

## 22. Exercises with Solutions

**Exercise 1.** Why isn't translating pseudocode just changing syntax? **Answer:** you must define types, contracts, invariants, and return semantics.

**Exercise 2.** Precondition of `lowerBound`? **Answer:** array sorted in nondecreasing order.

**Exercise 3.** What range of values does `lowerBound` return? **Answer:** [0,n], **inclusive of n**.

**Exercise 4.** Given [1,2,2,2,5,9], what is `lowerBound(2)`? **Answer:** 1.

**Exercise 5.** `upperBound(2)`? **Answer:** 4.

**Exercise 6.** `equalRange(2)`? **Answer:** [1,4).

**Exercise 7.** Number of occurrences of key=2? **Answer:** 4−1=3.

**Exercise 8.** `lowerBound(3)` even though 3 is absent? **Answer:** 4, the insertion point.

**Exercise 9.** `firstOccurrence(3)`? **Answer:** `OptionalInt.empty()`.

**Exercise 10.** `lowerBound(−5)`? **Answer:** 0.

**Exercise 11.** `lowerBound(99)`? **Answer:** 6.

**Exercise 12.** Empty array `lowerBound(7)`? **Answer:** 0.

**Exercise 13.** Why is 0 not a good search sentinel? **Answer:** 0 is a valid real index.

**Exercise 14.** How should a safer `mid` be written? **Answer:** `lo+(hi-lo)/2`.

**Exercise 15.** How many elements does [2,5) have? **Answer:** 3.

**Exercise 16.** Is [n,n) valid? **Answer:** yes, the trailing empty range.

**Exercise 17.** Is [4,2) valid? **Answer:** no.

**Exercise 18.** Does `Arrays.sort(a)` modify `a`? **Answer:** yes, it sorts in-place.

**Exercise 19.** How to keep the unsorted input intact? **Answer:** clone first and sort the copy.

**Exercise 20.** Is `int[] b=a` a clone? **Answer:** no, it only copies the reference.

**Exercise 21.** What is the sum of two `Integer.MAX_VALUE`s? **Answer:** 4,294,967,294, requiring `long`.

**Exercise 22.** How to multiply `int` values in the `long` domain? **Answer:** `(long)a*b`.

**Exercise 23.** What type is used for the BFS queue? **Answer:** `ArrayDeque` FIFO.

**Exercise 24.** With V=6, is source=6 valid? **Answer:** no.

**Exercise 25.** Does edge 0→1 automatically imply 1→0? **Answer:** no in a directed graph.

**Exercise 26.** Distance from source to itself? **Answer:** 0.

**Exercise 27.** Internal distance for unreachable? **Answer:** −1 per the demo contract.

**Exercise 28.** What does `distanceTo(unreachable)` return? **Answer:** `OptionalInt.empty`.

**Exercise 29.** What does `pathTo(source)` return? **Answer:** `[source]`.

**Exercise 30.** What does `pathTo(unreachable)` return? **Answer:** `[]`.

**Exercise 31.** In a graph with multiple shortest paths, is `parent` unique? **Answer:** no.

**Exercise 32.** In the sample graph, what is the distance from 0 to 4? **Answer:** 3.

**Exercise 33.** A path from 0 to 4? **Answer:** [0,1,3,4].

**Exercise 34.** Is there a path from 0 to 5? **Answer:** no.

**Exercise 35.** Why clone arrays inside `BfsResult`? **Answer:** so callers cannot mutate internal state.

**Exercise 36.** What is the cost of retrieving the full `distance[]` via the accessor? **Answer:** O(V) due to cloning.

**Exercise 37.** `distanceTo(v)` after BFS runs? **Answer:** O(1).

**Exercise 38.** How much does BFS using an adjacency list take? **Answer:** O(V+E).

**Exercise 39.** How much does Floyd–Warshall take? **Answer:** O(V³).

**Exercise 40.** Does self-loop v→v make distance from v to v equal to 1? **Answer:** no, still 0.

**Exercise 41.** When testing BFS, should we compare `parent` element-by-element against Floyd? **Answer:** no; Floyd verifies distances, while paths are checked for validity.

**Exercise 42.** Are "not found" and "bad input" the same? **Answer:** no; "not found" is valid, "bad input" violates the contract.

**Exercise 43.** Why separate algorithms from `System.in`/`out`? **Answer:** makes direct invocation and oracle testing easy.

**Exercise 44.** Does 350 random graphs PASS prove all inputs are correct? **Answer:** no; tests complement invariant proofs.

## 23. Pre-Delivery Code Checklist

1. Are the exact goal and conditions of the pseudocode understood?
2. Do inputs, outputs, and intermediate states have clear types?
3. Is 0-based or 1-based indexing consistent?
4. Are ranges [l,r) or [l,r]?
5. Does every function have preconditions and postconditions?
6. Is the "not found" case documented?
7. Do absent results use `Optional` or an unambiguous sentinel?
8. Are input errors distinguished from valid empty results?
9. Have sums, products, and `mid` been checked for overflow?
10. Are input mutation rights, cloning, or in-place behavior defined?
11. Are list snapshots and mutable record arrays checked?
12. Does complexity account for API and validation costs?
13. Does binary search follow lower/upper rules properly?
14. Are duplicates, out-of-range keys, and empty arrays tested?
15. Does the graph specify edge direction, self-loops, and duplicates?
16. Does BFS use FIFO and mark visited upon enqueue?
17. Do unreachable vertices and source-to-self return right results?
18. Are multiple shortest paths tested without enforcing a single parent?
19. Is there a linear-scan oracle for lower bound?
20. Is there an independent Floyd oracle on small graphs?
21. Are path endpoints and every consecutive edge tested?
22. Are invalid source/index/range inputs tested?
23. Is the result object tested against mutation via accessors?
24. Are parsing, algorithm core, result, and output formatting separated?
25. Is performance measured on realistic sizes?
26. Is it understood that finite tests do not replace a proof?

**Conclusion:** turning pseudocode into Java properly means mapping **data → types → interfaces → contracts → invariants → tests**. For binary search, distinguish **insertion point** from **existing element**; for BFS, clearly define graph, source, distance, parent, and path. `IndexRange`, `OptionalInt`, `BfsResult`, `long`, and defensive copies eliminate many common ambiguities. Independent oracles and boundary cases confirm that the implementation preserves the exact meaning of the original pseudocode.
