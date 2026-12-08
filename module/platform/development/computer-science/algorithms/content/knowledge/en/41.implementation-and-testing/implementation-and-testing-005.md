# Reusable State, Mutated Inputs, and Multi-Call Safety

An algorithm may return the right answer when executed **once**, yet fail when **the same object is called a second time**, when the caller **modifies an input array**, or when **two threads invoke it concurrently**. This is a very common class of implementation bugs: an unreset `visited` array, a reused buffer holding stale data, a cache not keyed to the input version, an object retaining a reference to a caller's array, an in-place sort silently altering the input, or a method returning its internal array directly for the caller to mutate.

This lesson belongs to **Implementation and Testing** in **Computer Science Algorithms**, focusing on **reusable state, mutated inputs, and multi-call safety**. Learners will understand:
- Distinguishing **per-call state**, **instance state**, **static/global state**, **caches**, and **input-owned state**.
- Managing **aliasing**, **shallow copy**, **deep copy**, **immutable snapshots**, and **in-place** contracts.
- Why DFS/BFS, DP, DSU, prefix sums, and memoized functions can return wrong answers after repeated calls or input mutations.
- Distinguishing **repeatability (multi-call correctness)**, **reentrancy (overlapping calls)**, **thread safety**, and **idempotency**; these are not four synonyms.
- Designing **purposeful test suites** rather than testing just one call: repeated calls, reordered calls, input mutations before/after object construction, output mutations, interleaved multiple instances, concurrent calls, asserting inputs remain untouched, boundary checks, and independent oracles.

The lesson includes a **standalone Java 17** program contrasting two classic bugs with their fixes, then exhaustively testing all **33,867 small undirected graphs** (including self-loops), totaling **135,468 repeated calls** and **33,864 post-snapshot input matrix mutations**. Algorithmic results are cross-checked against an **independent DSU oracle**. Examples are explained per API contract without encouraging callers to intentionally violate library contracts.

## 1. Before Writing a Function, Define the State Contract

Ask four questions:

1. **Who owns the input?** Is the function allowed to modify the passed data?
2. **Does the result depend on prior call history?** Must identical inputs under identical conditions yield identical results?
3. **If the input changes after object construction, what must happen?** Does the object represent a **fixed snapshot** or a changing **live view**?
4. **Can it be called concurrently?** If multiple threads call the same instance, is there shared mutable state?

Example of a clear contract for a graph analyzer:

> Construct `SafeGraph` from an undirected adjacency matrix. The constructor takes a **deep copy** of the data at construction time. `components()` does not modify the original matrix and may be called any number of times, each returning the component count of the **stored snapshot**. Caller modifications to the original matrix after construction do not affect an existing instance's results. Concurrent `components()` calls on the same `SafeGraph` are permitted because each call allocates its own temporary buffers.

That is an unambiguous contract. Another contract — such as `MutableGraph.addEdge/removeEdge` where `components()` reflects the **current** version — is also valid, provided **updates + cache invalidation + synchronization** are properly managed. Bugs arise when the code implements one model while callers assume another.

### Contract Selection Table

| Model | Meaning | What Callers Can Expect |
| --- | --- | --- |
| Pure function | Modifies no observable state and depends solely on arguments | Same immutable input ⇒ same output |
| In-place | Intentionally modifies the passed structure | Name/API must state this clearly and test mutation |
| Snapshot | Copies needed information upon construction | Caller mutates old input ⇒ snapshot result stays unchanged |
| Live view | References caller-owned data | Results may change; requires rules on concurrent writes |
| Instance with scratch | Reuses buffers inside an instance | Full reset on every call, verify thread safety |
| Cached/memoized | Reuses previously computed results | Key/version must distinguish valid inputs |
| Static/global state | State shared across all instances | Must test call order, isolation, concurrency |

**Passing the same object reference does not mean the data has not changed.** Conversely, two distinct array objects with identical contents may count as the same input under a **value-equality** contract. Define "same input" explicitly.

## 2. Distinguishing Local State, Instance State, and Shared State

### 2.1. Per-Call Local State

A BFS method can allocate `boolean[] visited = new boolean[n]` **inside** the method. This array belongs solely to the current call, giving every call independent state:

~~~java
int countComponents() {
    boolean[] visited = new boolean[n]; // fresh array per call
    // BFS/DFS...
}
~~~

Pros: easy to prove **no state leaks across calls** and safer when multiple threads read immutable data concurrently. Cons: allocates a new buffer every call, increasing allocation overhead under frequent queries on large graphs.

### 2.2. Instance-Stored State

~~~java
class ComponentCounter {
    boolean[] visited;
    int total;
    // countComponents() uses visited and total
}
~~~

If `visited` is never reset, the second call sees every vertex already visited and returns **0 components**. If `total` is a field never reset to 0, the second call can **accumulate** bogus component counts.

For instance-stored state, document its lifecycle:
- Initialized once in the constructor, then read-only;
- Fully reset at the start of each call;
- Reused with synchronization;
- Or explicitly single-use, rejecting reuse.

### 2.3. Static/Global State

A `static boolean[] visited`, `static Map<Key,Value> memo`, `static int answer`, or mutable singleton is shared **across all instances**. An isolated test can pass, yet when a test suite runs multiple cases sequentially, later tests inherit stale data.

Immutable `static` **constants** are generally fine; mutable `static` state requires strict lifecycle, isolation, and synchronization discipline. Never use `static` as a shortcut to "save array allocations" while skipping multi-call tests.

### 2.4. Caches Are Not Source Data

A cache is **derived state**: prefix sums, DP tables, memoized transitions, distances, component counts, sorted indices... It is valid only for **the exact input and configuration from which it was computed**. When source data changes, cached values become **stale**, even if cache access itself has no data race.

## 3. Classic Bug: Forgetting to Reset `visited` in DFS/BFS

Suppose a graph has four vertices and two edges `(0,1)`, `(2,3)`. There are two connected components:

~~~text
0 --- 1       2 --- 3
components = 2
~~~

A counter reusing a `visited` field without resetting it:

~~~java
class Buggy {
    private final boolean[] visited;
    int components() {
        int result = 0;
        for (int u = 0; u < n; u++) {
            if (visited[u]) continue;
            result++;
            dfs(u); // marks visited
        }
        return result;
    }
}
~~~

The first call returns `2`. All `visited[u]` are now true. A second call on the same instance returns **0**, even though the graph never changed! This is a **state leak** across calls, not a bug in BFS or the definition of components.

Proper fixes:

1. **Local state:** allocate a fresh `visited` array per call.
2. **Reset scratch:** call `Arrays.fill(visited,false)` before traversing vertices; reset any other accumulators too.
3. **Timestamp trick:** keep `seenEpoch[]` and increment `epoch` per call; a vertex is visited iff `seenEpoch[v] == epoch`. Must handle **epoch overflow** and thread safety; never let `epoch=0` collide with the default array value.
4. **Immutable precomputation:** if the graph is an immutable snapshot and queries only ask for component count, compute it once in the constructor and store an immutable number. If the graph can mutate, update or invalidate accordingly.

**Performance note:** `Arrays.fill` takes O(n) per call; timestamps can avoid an O(n) reset when only a small fraction of vertices are visited. For `countComponents`, which already visits every vertex, an O(n) reset does not change the asymptotic complexity class.

## 4. Aliasing: Modifying One Array Changes Which Object?

Java **passes object references by value**. Passing an array into a constructor makes no automatic copy:

~~~java
class UnsafeHolder {
    final boolean[][] matrix;
    UnsafeHolder(boolean[][] input) {
        this.matrix = input; // same matrix as caller
    }
}
~~~

`final` prevents reassigning **the field reference**, not freezing the array contents. The caller can still mutate `input[1][2]`, and the algorithm reading `matrix` observes the new value. For an undirected graph, the caller must update both `input[1][2]` and `input[2][1]`; updating only one breaks the symmetry invariant.

**Retaining a reference is not inherently wrong.** It is valid if the API declares a **live view** with clear ownership/synchronization rules. Trouble arises when an API **implies a snapshot** while merely aliasing the input.

### 4.1. One-Dimensional Copy Is Not Enough for 2D Arrays

~~~java
boolean[][] shallow = original.clone(); // copies ONLY the outer array
shallow[0][1] = true;                    // mutates original[0][1] too
~~~

A Java 2D array is **an array of references to row arrays**. Cloning the outer array does not clone each row. Deep copy for a primitive matrix:

~~~java
boolean[][] copy = new boolean[original.length][];
for (int i = 0; i < original.length; i++) {
    copy[i] = original[i].clone();
}
~~~

Validate non-null rows, square shape, and symmetry **before** using it in an undirected graph algorithm.

### 4.2. Copies Are Point-in-Time

If `SafeGraph` takes a deep copy at t0 and the caller mutates `input` at t1:

~~~text
t0: external graph has 2 components
t0: SafeGraph snapshot locks in 2 components
t1: caller adds (1,2) to external graph
t2: old SafeGraph still returns 2
t2: new SafeGraph(external) returns 1
~~~

Both results are **correct** under the snapshot contract. What is wrong is inconsistent answers or failing to clarify whether objects must be rebuilt after mutation.

### 4.3. Shallow Copies, Read-Only Views, and Deep Immutability Differ

- `Arrays.copyOf`/`clone` on `int[]` fully copies **primitive values**.
- `matrix.clone()` on `int[][]` copies only the **outer array**.
- `new ArrayList<>(list)` and `List.copyOf(list)` copy the list structure without **cloning element objects**; inner objects can remain mutable.
- `Collections.unmodifiableList(list)` creates a **view disallowing mutation through the wrapper**, yet **the backing list** can still be modified and changes become visible through the wrapper.
- `List.copyOf` creates a structurally unmodifiable list unaffected by structural changes to the source list, yet if elements are `MutableRecord` instances, mutations to those shared elements remain observable.
- `final` and `record` are not automatically **deeply immutable** if fields reference mutable arrays/lists/maps.

**Example:** `record Path(int[] nodes) {}` still wraps a mutable array. For a true snapshot, defensively copy in the constructor and also in the accessor when returning arrays.

## 5. Returning Results Can Also Expose Internal State

A method returning an internal array directly:

~~~java
int[] distances() {
    return cachedDistances;  // caller can mutate internal state!
}
~~~

Once a caller executes `distances()[0] = -123`, subsequent cache reads become wrong. Three options depending on contract:
- Return a **copy** `cachedDistances.clone()`;
- Return a genuinely read-only/immutable type, minding element mutability;
- Expose and restrict access to a controlled **mutable view**, e.g. via versioned update methods.

Returning immutable primitives or records of scalar integers keeps things simple. For complex objects, ownership boundaries must be enforced on both **inputs and outputs**.

**Defensive copying applies in both directions:** copy on input so callers cannot alter source data later; copy on output so callers cannot corrupt internal state.

## 6. In-Place vs. Out-of-Place: State It Explicitly

Some algorithms are designed to mutate inputs, such as `Arrays.sort(int[])`, quicksort partitioning, array reversal, matrix rotation, or sorting edges before Kruskal's algorithm. That is fine when the contract states it clearly.

~~~java
static int[] sortedCopy(int[] input) {
    int[] result = input.clone();
    Arrays.sort(result);
    return result;
}

static void sortInPlace(int[] input) {
    Arrays.sort(input);
}
~~~

With input `[3,1,2]`:
- `sortedCopy(input)` returns `[1,2,3]` while input **remains `[3,1,2]`**;
- Mutating the **returned** array does not alter input either, since they are distinct arrays;
- `sortInPlace(input)` intentionally mutates input to `[1,2,3]`.

For `int[][]`, clone every row if sorting or the algorithm mutates row contents; `matrix.clone()` alone is **not** enough.

### 6.1. Mutations from Iterators, Sorting Comparators, or Backtracking

Direct `a[i]` assignment is not the only kind of mutation. Audit these operations as well:
- `Collections.sort(list)` reorders the source list;
- `PriorityQueue.poll()` drains the queue; sharing a queue across calls can exhaust data;
- `StringBuilder.append` mutates the buffer, and a reused builder must be reset via `setLength(0)`;
- `Map.computeIfAbsent` inserts new cache entries;
- Backtracking `path.add(x)` must call `path.remove(path.size()-1)` when unwinding; forgetting to pop leaks prior-branch state into later branches;
- DSU `union` performs persistent mutation; the same DSU cannot be reused for a new graph without rebuilding or rolling back;
- A `static` counter tracking visited DFS nodes accumulates across calls even if the primary output looks right.

## 7. Prefix Sums and Stale Caches After Input Mutation

Prefix sums over sequence `a`:

\[
prefix[0]=0,\qquad
prefix[i+1]=prefix[i]+a[i].
\]

Sum of half-open range `[l,r)`:

\[
sum(l,r)=prefix[r]-prefix[l],\quad 0\le l\le r\le n.
\]

If `PrefixSumSnapshot` computes and stores only **the prefix array** (retaining no reference to input), it is an **immutable snapshot of the input at construction time**.

~~~text
input=[2,-1,4,3]
prefix=[0,2,1,5,8]
sum(1,3)=(-1)+4=3

caller mutates input[1]=99
new input=[2,99,4,3]

old PrefixSumSnapshot: sum(1,3)=3
new PrefixSumSnapshot: sum(1,3)=103
~~~

Returning `3` is not a bug under a snapshot contract; it is **wrong** only if the API claims to reflect new data automatically without rebuild/update. Approaches:
- Immutable snapshot + rebuild on new input;
- Mutable structure exposing `update(index,value)` that updates a Fenwick/segment tree and increments version;
- Cache keys that include input version, not merely `System.identityHashCode` or object references.

### 7.1. Wrong Cache Keys Due to Omitted Inputs

Suppose a memoization `Map<Integer,Long> memo` caches `solve(x)` while the real answer also depends on `graph`, `limit`, `mod`, `locale`, or sorting strategy. Reusing `memo` across two calls with different graphs produces **false cache hits**.

If `solve(graph,source,limit)` uses a cache, the key must distinguish every parameter affecting the output: graph snapshot/version, source, limit, algorithm configuration, and comparator order if relevant. If data is mutable without reliable versioning, the safe choice is to **clear the cache on input change** or allocate a fresh memo scope per call.

**Hashing mutable objects** in a `HashMap` is also hazardous if fields used in `equals`/`hashCode` are mutated after insertion: subsequent lookups can fail. Prefer value-immutable keys.

## 8. Repeatability, Reentrancy, Thread Safety, and Idempotency

Four related yet distinct concepts:

| Term | Test Question | Example |
| --- | --- | --- |
| **Repeatability** | Do multiple calls to the same API on unchanged data match the contract? | `components()` 1st and 2nd calls both return 2 |
| **Reentrancy** | Can a call be overlapped/interrupted by another call without corrupting state? | Each BFS call allocates local `visited` |
| **Thread safety** | Do concurrent calls from multiple threads avoid data races and uphold the concurrency contract? | Immutable `SafeGraph`, each query allocates local scratch |
| **Idempotency** | Does applying a state transformation twice have the same effect as applying it once? | `set(value)` can be idempotent; `increment()` generally is not |

For example, `sortInPlace(a)` with the same comparator is **idempotent in content once sorted**: sorting a second time does not change value order. Yet it still **mutates input**, and is not automatically thread-safe if two threads sort the same array concurrently.

A `synchronized int countComponents()` method can be **thread-safe** because only one thread enters at a time, yet it does not **allow truly parallel execution** on shared scratch; furthermore, if a call recursively re-enters the same method while scratch is mid-update, reentrancy still breaks. A method using **local `visited`** and reading an **immutable snapshot** supports independent overlapping calls much more cleanly.

**Crucially:** `volatile` on a flag or reference does not turn a `check-then-act` sequence into an atomic operation; choose `synchronized`, locks, immutable state, atomic classes, or concurrent structures per invariant. Similarly, defensive copying while **another thread concurrently mutates the source** does not guarantee a consistent snapshot; require **no concurrent mutation during construction** or use an explicit locking/versioned/copy-on-write snapshot protocol.

## 9. How to Reuse Scratch Buffers Safely

Sometimes performance demands reusing `visited`, queues, or DP buffers rather than reallocating. One pattern:

~~~java
final boolean[] seen = new boolean[n];
final int[] queue = new int[n];

synchronized int components() {
    Arrays.fill(seen, false);
    int answer = 0;
    // Process and write values into seen/queue;
    // ensure no intermediate state leaks into later calls.
    return answer;
}
~~~

**Sequential correctness:** every field affecting output must be reset or **completely overwritten** before being read. Not every byte must be zeroed if the algorithm proves it never reads uninitialized slots, though proving and testing that is harder.

**Exception safety:** if a call throws mid-execution leaving scratch half-populated, the next call must reset before reading, or use `try/finally` to restore state. With `synchronized`, the JVM releases the monitor on exception exit, yet **does not reset your fields**.

**Performance trade-off:** `synchronized` serializes calls on **the same instance**; adding threads will not parallelize that work. For true concurrent reads, use local scratch or per-worker/per-thread buffers. `ThreadLocal` also has lifecycle and memory-retention risks in thread pools for large buffers, so it is not free.

### 9.1. Using a Generation Counter to Reduce Resets

Instead of `boolean[] seen`, maintain `int[] lastSeenEpoch`:

~~~text
startCall:
    epoch++
    if overflow / collision:
        Arrays.fill(lastSeenEpoch,0)
        epoch=1

visited(v)  <=> lastSeenEpoch[v] == epoch
mark(v): lastSeenEpoch[v] = epoch
~~~

Each call uses a fresh epoch. This avoids O(n) resets when visiting only a few vertices. However, **`epoch` is still shared mutable state**, not automatically thread-safe; synchronize it or give each caller its own epoch array. Overflow and default-zero collisions must also be handled carefully.

## 10. Test Suites Must Actively Trigger Failure Conditions

A single test like `assertEquals(2,components(graph))` only checks the first call. Strong tests deliberately vary **call history** and **ownership**.

| Test Group | Operation Sequence to Try | Bugs Exposed |
| --- | --- | --- |
| **Repeat call** | `f(x); f(x); f(x)` | Unreset `visited`/total/stack |
| **A–B–A** | `f(A); f(B); f(A)` on same service/cache | Incomplete cache key, state leak |
| **Multi-instance** | Create two instances, interleave calls | Static/global shared state |
| **Input mutation** | Snapshot `x`; mutate `x`; query old snapshot | Shallow copy, alias, stale-contract |
| **Output mutation** | Get result; mutate result; re-query | Exposed internal array/list |
| **Permutation of test order** | Shuffle test-case execution order | Global state causing order dependency |
| **Empty / singleton** | n=0, n=1, empty input | Bad init/reset, division by zero |
| **Duplicate / self-loop** | Self-loops, parallel edges | False input-shape assumptions |
| **Concurrent invocation** | Multiple threads calling same snapshot | Races on scratch/cache |
| **Failure recovery** | Invalid input or exception then valid case | Unrestored state |
| **Boundary / overflow** | Large sums, negative values, bad indices | Integer overflow, range bugs |
| **Differential oracle** | Compare BFS against independent DSU/DFS | Algorithm logic bugs |
| **Mutation assertion** | Snapshot input before/after | Function illegally mutates input |
| **Contract-specific updates** | Update via API then query | Missing cache invalidation/versioning |

**Do not check stdout only once.** Assert invariants: input unchanged, snapshot unchanged after caller mutation, second/third calls match, and results are independent of test order.

### 10.1. When to Use Random vs. Exhaustive Testing?

- **Small-domain exhaustive:** all small graphs, all short arrays, or all short operation sequences; easy to find minimal counterexamples and replay deterministically.
- **Randomized differential tests:** broaden coverage across n, shapes, mutations, call orders, and thread counts; use a fixed seed for reproducibility.
- **Property-based tests:** verify relationships such as `components(graph)` staying invariant across **repeated calls**, snapshot staying invariant after external mutation, or component count dropping by at most 1 when adding an edge.
- **Concurrency stress tests:** useful for surfacing races, though passing once **never proves** thread safety; analyze shared structures and the memory model.
- **Static review:** inspect for aliases, static mutable state, missing resets, raw-array returns, and undocumented mutations.

Finite tests can uncover bugs; **invariant proofs** establish behavior across all valid inputs under the contract.

## 11. Java 17: Demonstrating Bugs and Safe Implementations

The program **StateReuseAndInputSafetyDemo.java** includes:

1. `BuggyGraph` aliases **the caller's input matrix** and never resets `visited`: the second call fails.
2. `SafeGraph` **deep-copies** the matrix and uses **local `visited`/queue**: repeated calls, external input mutation, and concurrent calls all preserve snapshot results.
3. `ScratchGraph` also deep-copies but reuses `seen` and `queue`: resets completely each call and uses `synchronized` to prevent contention on the same instance.
4. `PrefixSumSnapshot`: snapshots prefix sums in `long[]`, validates indices, and uses `Math.addExact`/`subtractExact` to catch overflow rather than wrap.
5. `sortedCopy` and `sortInPlace`: demonstrate input ownership.
6. An **independent DSU oracle** (different algorithm from BFS) verifying all 33,867 small graph matrices.
7. Tests for repeated calls, caller input mutations, invalid matrices, multi-instance interaction, and concurrent calls.

**An intentional design choice:** the program permits size n=0 graphs and returns `components=0` for an empty graph; however, querying `connected(u,v)` on an empty graph is rejected since no valid vertices exist.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class StateReuseAndInputSafetyDemo {

    // Allow only square, undirected adjacency matrices.
    // Clone each row to break aliasing with caller's array.
    static boolean[][] snapshotMatrix(boolean[][] input) {
        Objects.requireNonNull(input, "matrix");
        int n = input.length;
        for (int i = 0; i < n; i++) {
            if (input[i] == null || input[i].length != n)
                throw new IllegalArgumentException(
                    "Matrix must be square and non-null");
        }
        for (int i = 0; i < n; i++) {
            for (int j = 0; j < n; j++) {
                if (input[i][j] != input[j][i])
                    throw new IllegalArgumentException(
                        "Undirected adjacency must be symmetric");
            }
        }
        boolean[][] copy = new boolean[n][];
        for (int i = 0; i < n; i++)
            copy[i] = input[i].clone();
        return copy;
    }

    static boolean[][] shallowIndependentCopy(boolean[][] x) {
        boolean[][] result = new boolean[x.length][];
        for (int i = 0; i < x.length; i++)
            result[i] = x[i].clone();
        return result;
    }

    static void vertex(boolean[][] data, int x) {
        if (x < 0 || x >= data.length)
            throw new IllegalArgumentException(
                "Vertex out of range: " + x);
    }

    // TWO BUGS: aliases source + reuses visited without reset.
    static final class BuggyGraph {
        final boolean[][] graph;
        final boolean[] visited;

        BuggyGraph(boolean[][] input) {
            graph = input;
            visited = new boolean[input.length];
        }

        int components() {
            int n = graph.length;
            int result = 0;
            int[] queue = new int[n];

            for (int start = 0; start < n; start++) {
                if (visited[start]) continue;
                result++;
                int head = 0, tail = 0;
                queue[tail++] = start;
                visited[start] = true;
                while (head < tail) {
                    int u = queue[head++];
                    for (int v = 0; v < n; v++) {
                        if (graph[u][v] && !visited[v]) {
                            visited[v] = true;
                            queue[tail++] = v;
                        }
                    }
                }
            }
            return result;
        }
    }

    // Immutable by API. graph is never exposed.
    // Each method call allocates its own visited/queue.
    static final class SafeGraph {
        private final boolean[][] graph;

        SafeGraph(boolean[][] input) {
            graph = snapshotMatrix(input);
        }

        int components() {
            int n = graph.length;
            boolean[] visited = new boolean[n];
            int[] queue = new int[n];
            int result = 0;

            for (int start = 0; start < n; start++) {
                if (visited[start]) continue;
                result++;
                int head = 0, tail = 0;
                visited[start] = true;
                queue[tail++] = start;
                while (head < tail) {
                    int u = queue[head++];
                    for (int v = 0; v < n; v++) {
                        if (graph[u][v] && !visited[v]) {
                            visited[v] = true;
                            queue[tail++] = v;
                        }
                    }
                }
            }
            return result;
        }

        boolean connected(int from, int to) {
            vertex(graph, from);
            vertex(graph, to);
            int n = graph.length;
            boolean[] visited = new boolean[n];
            int[] queue = new int[n];
            int head = 0, tail = 0;
            visited[from] = true;
            queue[tail++] = from;

            while (head < tail) {
                int u = queue[head++];
                if (u == to) return true;
                for (int v = 0; v < n; v++) {
                    if (graph[u][v] && !visited[v]) {
                        visited[v] = true;
                        queue[tail++] = v;
                    }
                }
            }
            return false;
        }
    }

    // Reuses buffers to avoid allocations, synchronized serializes calls.
    static final class ScratchGraph {
        private final boolean[][] graph;
        private final boolean[] seen;
        private final int[] queue;

        ScratchGraph(boolean[][] input) {
            graph = snapshotMatrix(input);
            seen = new boolean[graph.length];
            queue = new int[graph.length];
        }

        synchronized int components() {
            Arrays.fill(seen, false);
            int result = 0;
            for (int start = 0; start < graph.length; start++) {
                if (seen[start]) continue;
                result++;
                int head = 0, tail = 0;
                seen[start] = true;
                queue[tail++] = start;
                while (head < tail) {
                    int u = queue[head++];
                    for (int v = 0; v < graph.length; v++) {
                        if (graph[u][v] && !seen[v]) {
                            seen[v] = true;
                            queue[tail++] = v;
                        }
                    }
                }
            }
            return result;
        }
    }

    static final class PrefixSumSnapshot {
        private final long[] prefix;

        PrefixSumSnapshot(int[] source) {
            Objects.requireNonNull(source);
            prefix = new long[source.length + 1];
            for (int i = 0; i < source.length; i++) {
                prefix[i + 1] = Math.addExact(prefix[i], source[i]);
            }
        }

        long sum(int left, int rightExclusive) {
            if (left < 0 || rightExclusive < left
                || rightExclusive >= prefix.length)
                throw new IllegalArgumentException("Invalid range");
            return Math.subtractExact(
                prefix[rightExclusive], prefix[left]);
        }
    }

    static int[] sortedCopy(int[] source) {
        Objects.requireNonNull(source);
        int[] out = source.clone();
        Arrays.sort(out);
        return out;
    }

    static void sortInPlace(int[] source) {
        Objects.requireNonNull(source);
        Arrays.sort(source);
    }

    // Independent oracle: DSU union-by-size, not BFS.
    // Self-loops do not change components.
    static int oracleDsuComponents(boolean[][] matrix) {
        int n = matrix.length;
        int[] parent = new int[n];
        int[] size = new int[n];
        for (int i = 0; i < n; i++) {
            parent[i] = i;
            size[i] = 1;
        }

        int components = n;
        for (int i = 0; i < n; i++) {
            for (int j = i + 1; j < n; j++) {
                if (!matrix[i][j]) continue;
                int a = i, b = j;
                while (parent[a] != a) a = parent[a];
                while (parent[b] != b) b = parent[b];
                if (a == b) continue;
                if (size[a] < size[b]) {
                    int temp = a; a = b; b = temp;
                }
                parent[b] = a;
                size[a] += size[b];
                components--;
            }
        }
        return components;
    }

    static void require(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    static final class Counts {
        long graphs, repeatCalls, callerMutations;
    }

    // All undirected adjacency matrices including loops, n=0..5.
    // There are 2^(n*(n+1)/2) possible symmetric bit patterns.
    static Counts exhaustive() {
        Counts checked = new Counts();

        for (int n = 0; n <= 5; n++) {
            int edgeBits = n * (n + 1) / 2;
            long limit = 1L << edgeBits;
            for (long mask = 0; mask < limit; mask++) {
                boolean[][] matrix = new boolean[n][n];
                int bit = 0;
                for (int i = 0; i < n; i++) {
                    for (int j = i; j < n; j++) {
                        boolean active =
                            ((mask >>> bit) & 1L) != 0L;
                        matrix[i][j] = active;
                        matrix[j][i] = active;
                        bit++;
                    }
                }

                boolean[][] before = shallowIndependentCopy(matrix);
                SafeGraph safe = new SafeGraph(matrix);
                ScratchGraph scratch = new ScratchGraph(matrix);
                int expected = oracleDsuComponents(matrix);
                require(safe.components() == expected,
                    "safe first n=" + n + ",mask=" + mask);
                require(safe.components() == expected,
                    "safe repeat n=" + n + ",mask=" + mask);
                require(scratch.components() == expected,
                    "scratch first n=" + n + ",mask=" + mask);
                require(scratch.components() == expected,
                    "scratch repeat n=" + n + ",mask=" + mask);

                require(Arrays.deepEquals(matrix,before),
                    "Input was mutated by analysis");
                checked.graphs++;
                checked.repeatCalls += 4;

                if (n >= 2) {
                    // Mutate CALLER-owned matrix, not saved snapshot.
                    boolean next = !matrix[0][1];
                    matrix[0][1] = next;
                    matrix[1][0] = next;
                    require(safe.components() == expected,
                        "Snapshot changed unexpectedly");
                    require(scratch.components() == expected,
                        "Scratch snapshot changed");
                    require(new SafeGraph(matrix).components()
                            == oracleDsuComponents(matrix),
                        "Fresh snapshot does not match new input");
                    checked.callerMutations++;
                }
            }
        }

        require(checked.graphs == 33867L,
            "Unexpected number of graphs");
        require(checked.repeatCalls == 135468L,
            "Unexpected number of repeated calls");
        require(checked.callerMutations == 33864L,
            "Unexpected number of mutation cases");
        return checked;
    }

    static boolean invalidMatrixRejected(boolean[][] input) {
        try {
            new SafeGraph(input);
            return false;
        } catch (IllegalArgumentException expected) {
            return true;
        }
    }

    // Overlapping CALLS on the same immutable SafeGraph.
    // No timing or execution order is asserted.
    static boolean parallelCallsPass(
            SafeGraph graph, int expected) throws Exception {
        ExecutorService service =
            Executors.newFixedThreadPool(3);
        try {
            List<Callable<Integer>> tasks = new ArrayList<>();
            for (int i = 0; i < 120; i++)
                tasks.add(graph::components);

            List<Future<Integer>> futures =
                service.invokeAll(tasks);
            for (Future<Integer> f : futures) {
                if (f.get() != expected) return false;
            }
            return true;
        } finally {
            service.shutdown();
        }
    }

    public static void main(String[] args) throws Exception {
        boolean[][] callerMatrix = {
            {false,true, false,false},
            {true, false,false,false},
            {false,false,false,true },
            {false,false,true, false}
        };
        BuggyGraph buggy = new BuggyGraph(callerMatrix);
        SafeGraph safe = new SafeGraph(callerMatrix);
        ScratchGraph scratch =
            new ScratchGraph(callerMatrix);

        System.out.println("buggy.first=" + buggy.components());
        System.out.println("buggy.second=" + buggy.components());
        System.out.println("safe.first=" + safe.components());
        System.out.println("safe.second=" + safe.components());
        System.out.println("scratch.first=" + scratch.components());
        System.out.println("scratch.second=" + scratch.components());

        // Mutate input AFTER creating both snapshots.
        callerMatrix[1][2] = true;
        callerMatrix[2][1] = true;
        System.out.println("safe.afterCallerMutation="
            + safe.components());
        System.out.println("scratch.afterCallerMutation="
            + scratch.components());
        System.out.println("fresh.afterCallerMutation="
            + new SafeGraph(callerMatrix).components());
        System.out.println("safe.connected(0,3)="
            + safe.connected(0,3));

        int[] numbers = {2,-1,4,3};
        PrefixSumSnapshot pref = new PrefixSumSnapshot(numbers);
        System.out.println("prefix.sum[1,3)=" + pref.sum(1,3));
        numbers[1] = 99;
        System.out.println("prefix.afterCallerMutation="
            + pref.sum(1,3));
        System.out.println("prefix.fresh[1,3)="
            + new PrefixSumSnapshot(numbers).sum(1,3));

        int[] toSort = {3,1,2};
        int[] sorted = sortedCopy(toSort);
        System.out.println("sort.original="
            + Arrays.toString(toSort));
        System.out.println("sort.sortedCopy="
            + Arrays.toString(sorted));
        sorted[0] = 99; // mutate output, not source
        System.out.println("sort.originalAfterOutputMutation="
            + Arrays.toString(toSort));
        sortInPlace(toSort);
        System.out.println("sort.inPlace="
            + Arrays.toString(toSort));

        SafeGraph other = new SafeGraph(new boolean[][] {
            {false,true},
            {true,false}
        });
        boolean orderIndependent =
            safe.components() == 2
            && other.components() == 1
            && safe.components() == 2;
        System.out.println("callOrder.independent="
            + orderIndependent);
        System.out.println("sameInstance.parallelCallsPass="
            + parallelCallsPass(safe,2));

        int rejected = 0;
        if (invalidMatrixRejected(new boolean[][] {
                {false,true},{false,false}}))
            rejected++;
        if (invalidMatrixRejected(new boolean[][] {
                {false,true},{false}}))
            rejected++;
        if (invalidMatrixRejected(new boolean[][] {null}))
            rejected++;
        System.out.println("invalidMatricesRejected=" + rejected);

        Counts checked = exhaustive();
        System.out.println("enumerated.graphs=" + checked.graphs);
        System.out.println("enumerated.repeatCalls="
            + checked.repeatCalls);
        System.out.println("enumerated.callerMutations="
            + checked.callerMutations);

        require(rejected == 3
            && orderIndependent, "Contract tests failed");
        System.out.println("verification=PASS");
    }
}
~~~

### Run Commands

Save all code above as **StateReuseAndInputSafetyDemo.java**. With JDK 17 or higher:

~~~bash
javac StateReuseAndInputSafetyDemo.java
java StateReuseAndInputSafetyDemo
~~~

### Expected Output

~~~text
buggy.first=2
buggy.second=0
safe.first=2
safe.second=2
scratch.first=2
scratch.second=2
safe.afterCallerMutation=2
scratch.afterCallerMutation=2
fresh.afterCallerMutation=1
safe.connected(0,3)=false
prefix.sum[1,3)=3
prefix.afterCallerMutation=3
prefix.fresh[1,3)=103
sort.original=[3, 1, 2]
sort.sortedCopy=[1, 2, 3]
sort.originalAfterOutputMutation=[3, 1, 2]
sort.inPlace=[1, 2, 3]
callOrder.independent=true
sameInstance.parallelCallsPass=true
invalidMatricesRejected=3
enumerated.graphs=33867
enumerated.repeatCalls=135468
enumerated.callerMutations=33864
verification=PASS
~~~

**Meaning of Key Output Lines:**

- `buggy.first=2` yet `buggy.second=0`: one instance retains `visited` after visiting all vertices; on the second call, no vertices count as "unvisited."
- `safe.first=2`, `safe.second=2`: local `visited` prevents state leakage.
- `scratch.first=2`, `scratch.second=2`: reused scratch is fully reset and accessed under `synchronized`.
- After the caller adds edge 1–2, the old snapshot still reports 2 components, whereas a new instance built from the modified input has 1 component.
- `safe.connected(0,3)=false`: `SafeGraph` remains bound to its original two-component snapshot.
- Old prefix sum still returns 3 while a prefix rebuilt from the mutated array returns 103, showing clear snapshot semantics.
- `sortedCopy` does not modify source; modifying the returned array does not modify source either; `sortInPlace` is explicitly defined to modify source.
- `sameInstance.parallelCallsPass=true` checks **a set of actual calls**, not by itself proving race-freedom across all schedules; the design guarantee here is that `SafeGraph` only reads a private snapshot matrix and allocates local buffers.
- Three invalid matrices: one asymmetric, one non-square, one with a `null` row; all three are rejected.
- Exhaustive counts reflect **test inputs/relations** counted deterministically by the program itself. During authoring, the algorithms were verified with an independent JavaScript model; this does not imply `javac` was executed here.

## 12. Why Is Testing 33,867 Graphs Valuable?

An n-vertex undirected graph allowing self-loops has \(\frac{n(n+1)}2\) independent edge positions (n diagonal entries and n(n−1)/2 off-diagonal pairs). Each entry can be false/true, so the number of symmetric matrices is:

\[
2^{n(n+1)/2}.
\]

For n from 0 to 5:

| n | Symmetric Graphs |
| ---: | ---: |
| 0 | 1 |
| 1 | 2 |
| 2 | 8 |
| 3 | 64 |
| 4 | 1,024 |
| 5 | 32,768 |
| **Total** | **33,867** |

Each graph is tested as follows:
1. `SafeGraph.components()` twice;
2. `ScratchGraph.components()` twice;
3. All four results must match the **independent DSU oracle**; input must not be altered by counting;
4. If n≥2, flip edge `(0,1)` in **the caller-owned matrix**, keeping symmetry; both old snapshots must return **the same result as before**, while a new instance must match the oracle on the modified matrix.

This produces **33,867 × 4 = 135,468 calls** checking repeatability (plus post-mutation calls). There are **33,864 inputs** with n≥2 mutated after snapshotting. All checks passed in the independent model.

**What do these counts not prove?** Larger n>5, adjacency-list representations with different contracts, other Java data types, arbitrary concurrent interleavings, and all cache variants. Therefore tests must accompany **proofs and ownership contracts**, not replace them.

### 12.1. Correctness Proof for Graph Snapshots

- Constructor `snapshotMatrix` validates shape and symmetry, then clones **every row**.
- `graph` inside `SafeGraph` is private, with no API returning or mutating it.
- `components()` allocates fresh `visited`/`queue`, visiting each vertex once along snapshot edges.
- Each BFS started from an unvisited vertex identifies one connected component; total BFS launches equal the component count.
- Different calls share no scratch, so an earlier call cannot mark `visited` for a later call.
- External caller mutations do not touch internal clones because neither side shares row arrays; the snapshot stays intact.

**Concurrent constructor limit:** if a caller mutates input **concurrently while the constructor is validating/copying**, an inconsistent snapshot can result. APIs can require callers **not to mutate during snapshot construction**, or use synchronized/copy-on-write immutable handoffs. The demo does not promise an atomic snapshot from a freely mutated source.

## 13. Complexity Analysis and Trade-Offs

For an n×n adjacency matrix:
- Copying the matrix in the constructor: **O(n²)** time and **O(n²)** memory.
- `SafeGraph.components()`: O(n²) time scanning each vertex's row once, O(n) temporary memory for `visited` and `queue`.
- `SafeGraph.connected(u,v)`: O(n²) worst-case time and O(n) temporary memory.
- `ScratchGraph.components()`: O(n²) time, O(n) scratch held on the instance; `Arrays.fill` O(n) at start of each call; calls on the same instance are serialized by `synchronized`.
- Exhaustive DSU oracle: O(n² log n) worst-case with union-by-size **without path compression** in the demo oracle, though tests run only up to n≤5; it uses a different algorithm from BFS.
- `PrefixSumSnapshot`: O(n) build, O(n) space; range sum query takes O(1) integer operations after bounds validation.
- `sortedCopy`: O(n log n) time, O(n) result array; `sortInPlace` sorts the source directly without a full-size copy for primitive arrays; temporary sorting space depends on JDK sort implementation.
- `exhaustive()` is strictly for tiny sizes: symmetric graph counts grow **exponentially in n²** and must not run for large n.

**Trade-off between local scratch and shared scratch:** local scratch incurs O(n) allocation per call, yet stays simple and concurrent-friendly; shared scratch avoids repeated allocations, yet needs resets and isolation or synchronization, which can slow under thread contention. Choose via benchmarks on realistic workloads rather than assuming "buffer reuse is always faster."

## 14. Multiple Test Cases, Multiple Queries, and Object Lifecycles

In programming contests, `solve()` may run once per test case. In libraries, services, or web applications, the same instance can serve **thousands of requests**. This lifecycle difference easily turns contest-passing code into production bugs.

### 14.1. DP State Carried Over to New Cases

A `dp[n][state]` table holding results from an old input where `solve(newInput)` updates only a subset leaves stale values in unvisited cells. Fix this by identifying all **reachable states** needing initialization, resetting the exact domain, or allocating the DP table per call. With memoization, keys must include every parameter and input attribute influencing the answer.

### 14.2. Graph Search and `visited`

BFS/DFS `visited` arrays may need resetting per source query, unless intentionally computing **multi-source reachability in one pass** with an appropriate structure. Never carry `visited` from source A into source B and treat "already visited" as "no need to explore" when the new query seeks a different path.

### 14.3. DSU Across Multiple Graphs

A DSU that has unioned edges of graph A cannot be repurposed for graph B simply by calling more `union`s: merged sets do not split on their own. For a different graph, allocate a fresh DSU or use rollback/persistence with explicit timelines. Never keep a singleton DSU across queries for distinct graph IDs without separating state.

### 14.4. Maintaining Prefix Sums and Sorted Indices

These structures are typically computed once over a snapshot. If the source changes via an update API, **update the derived structure** accordingly or invalidate/rebuild. If a caller mutates the source "behind the back" of the object, the system may have no way to know cache invalidation is needed.

### 14.5. Backtracking and Mutable Stacks

In backtracking, a branch appends to `path` and must pop when finished. When exceptions can occur and state invariants must hold across calls, `try/finally` or local structures prevent half-unwound state. When recording answers, copy `path` instead of adding **a reference to the same mutable list** into `answers`; otherwise every recorded answer may end up pointing to one mutated list.

## 15. Code Audit Checklist

1. **Declare ownership explicitly:** does the function modify input, and who retains mutation rights?
2. **Identify state lifecycle:** local, instance, static, `ThreadLocal`, cache, or external storage.
3. **Prefer local scratch when possible** for straightforward repeatability, reentrancy, and concurrent reads.
4. **If reusing scratch:** reset all fields completely, never reading old entries before writing new ones.
5. **Ensure cleanup after exceptions**, especially for mutable buffers/stacks outliving a single call.
6. **Never mistake `final` for deep immutability**; inspect nested arrays/lists/maps.
7. **Copy every row** when snapshotting Java 2D matrices.
8. **Do not return raw internal mutable arrays** unless the contract explicitly intends it.
9. **Name APIs clearly:** `sortInPlace` and `sortedCopy` instead of an ambiguous `sort`.
10. **Include input version in cache keys** when memoization depends on mutable data.
11. **Do not share mutable state across test cases** without strict isolation.
12. **Distinguish repeatability, reentrancy, thread safety, and idempotency** when designing tests.
13. **Validate shape, bounds, and valid values** before the algorithm reads input.
14. **Verify intentional mutation**: assert input before and after per contract.
15. **Test repeated calls A–A–A and A–B–A**, interleaved instances, and permuted test order.
16. **Test caller source mutation after construction**, distinguishing the old snapshot from a rebuilt instance.
17. **Test caller output mutation** to ensure internal object state cannot change.
18. **Test concurrent calls** on immutable snapshots; never treat one passing run as proof of race freedom.
19. **Use a structurally different oracle** on small data, such as BFS vs. DSU.
20. **Check overflow, null, empty, ragged matrices, invalid indices, and self-loops.**
21. **Separate correctness from allocation optimization**; prove correctness first before reusing buffers.
22. **Benchmark realistically when optimizing**, measuring allocation/GC/CPU and throughput rather than a single run.

## 16. Practice Exercises with Answers

**Exercise 1.** Why does BFS return the right answer on the first call yet 0 on the second call when the graph hasn't changed?

*Answer:* `visited` is stored on the instance without resetting, so every vertex appears already visited from the first call.

**Exercise 2.** Two common ways to fix `visited`?

*Answer:* Allocate a local array per call, or fully reset the reused array before reading.

**Exercise 3.** Does `final int[] a` prevent `a[0]++`?

*Answer:* No. `final` only fixes the reference variable/field, not array elements.

**Exercise 4.** Does `boolean[][] copy = original.clone()` deep-copy the entire matrix?

*Answer:* Not yet. It only clones the outer array of row references; each `original[i]` must also be cloned.

**Exercise 5.** If the caller mutates the original matrix after building a safe snapshot, what should the old snapshot return?

*Answer:* The original result, because the snapshot captured data at construction time (assuming no concurrent write during copying).

**Exercise 6.** If an API must reflect input updates immediately, what is needed?

*Answer:* A mutable/live-view contract with clear update, invalidation, caching, versioning, and synchronization rules.

**Exercise 7.** What is the bug in returning `cachedDistances` directly?

*Answer:* Callers mutating the returned array corrupt internal state, breaking future queries.

**Exercise 8.** How does `sortedCopy` differ from `sortInPlace`?

*Answer:* `sortedCopy` returns a new array leaving input intact; `sortInPlace` intentionally mutates input.

**Exercise 9.** Does `List.copyOf(list)` deep-clone mutable elements?

*Answer:* No. It copies list structure and keeps references to the same element objects.

**Exercise 10.** Does `Collections.unmodifiableList(source)` take a snapshot of `source`?

*Answer:* No. It is a read-only view; changes to `source` remain visible through the view.

**Exercise 11.** Is a cache key using only `source` valid when the answer also depends on `limit`?

*Answer:* No. The cache key must distinguish every parameter affecting the output.

**Exercise 12.** What bug does `solve(A); solve(B); solve(A)` test for?

*Answer:* Mis-scoped cache reuse, state leaks, or broken instance isolation.

**Exercise 13.** Can `static visited` make test execution order affect results?

*Answer:* Yes. All instances share the state, so later cases can see marks left by earlier cases.

**Exercise 14.** Is repeatability synonymous with thread safety?

*Answer:* No. A function can work across sequential repeated calls yet race under concurrent calls.

**Exercise 15.** Are reentrancy and thread safety identical?

*Answer:* No. Reentrancy concerns overlapping/interrupted invocations not corrupting state; thread safety concerns multi-threaded access contracts and synchronization.

**Exercise 16.** What does `synchronized` on a scratch-reusing method achieve?

*Answer:* Prevents concurrent threads from entering that method on the same instance simultaneously; it serializes calls, without making scratch immutable.

**Exercise 17.** Does `volatile` on `boolean[]` make individual element accesses and compound updates atomic?

*Answer:* No; a `volatile` reference does not make array elements or compound operations atomic.

**Exercise 18.** Does deep-copying an array being concurrently modified by another thread guarantee consistency?

*Answer:* No. You need a no-concurrent-mutation contract, locking, versioning, or an atomic snapshot mechanism.

**Exercise 19.** How does idempotency differ from repeated deterministic output?

*Answer:* Idempotency asks whether applying an operation twice has the same effect as once; deterministic output asks whether identical inputs give identical outputs.

**Exercise 20.** In the two-component example `{0,1}`, `{2,3}`, what does `BuggyGraph` return on its two calls?

*Answer:* 2 on the first call and 0 on the second, because `visited` is never reset.

**Exercise 21.** After adding edge `(1,2)` to the caller's matrix, how many components does the old `SafeGraph` snapshot return?

*Answer:* 2.

**Exercise 22.** How many components does a new `SafeGraph` built after adding `(1,2)` return?

*Answer:* 1, since all four vertices are now connected.

**Exercise 23.** For prefix sums of `[2,-1,4,3]`, what is `sum(1,3)`?

*Answer:* −1+4=3, over half-open range `[1,3)`.

**Exercise 24.** After the caller changes `-1` to `99`, what do the old prefix snapshot and a new instance return for `sum(1,3)`?

*Answer:* Old snapshot: 3; new snapshot: 103.

**Exercise 25.** Why can reusing a DP table across two inputs produce wrong answers?

*Answer:* Cells not recomputed for the new input retain values derived from the previous input.

**Exercise 26.** What goes wrong if you forget to pop from `path` during backtracking?

*Answer:* Later branches inherit partial paths from earlier branches, yielding invalid solutions.

**Exercise 27.** What happens if you add a mutable `path` directly to `answers` multiple times without cloning?

*Answer:* Multiple entries reference the exact same list and mutate together.

**Exercise 28.** Can a DSU already unioned for graph A be reused directly for graph B?

*Answer:* Not automatically; DSU does not un-merge past unions, so it must be reset/rebuilt or rolled back properly.

**Exercise 29.** How many independent edge slots exist in an n-vertex undirected graph allowing self-loops?

*Answer:* `n(n+1)/2` pairs `(i,j)` with `i≤j`.

**Exercise 30.** How many symmetric boolean adjacency matrices exist for n=5?

*Answer:* `2^15=32,768`.

**Exercise 31.** How many total graphs exist for n=0..5 in the lesson?

*Answer:* 1+2+8+64+1,024+32,768=33,867.

**Exercise 32.** Checking four calls per graph produces how many repeated-call checks?

*Answer:* 33,867×4=135,468.

**Exercise 33.** Why are there 33,864 post-snapshot mutation cases rather than 33,867?

*Answer:* Edge `(0,1)` is only toggled when n≥2, excluding 1 graph at n=0 and 2 graphs at n=1.

**Exercise 34.** If a program passes all 33,867 small graphs, is every large graph proved correct?

*Answer:* Not yet. Finite tests complement proofs of ownership, BFS invariants, and resets.

**Exercise 35.** What does writing `result[0]=99` after receiving a result array help detect?

*Answer:* APIs returning aliases to input or internal caches without defensive copying.

**Exercise 36.** What does `Arrays.deepEquals` verify in the demo?

*Answer:* That the caller's matrix was not modified by `components()` during analysis.

**Exercise 37.** Why shouldn't an epoch counter be used without handling overflow?

*Answer:* Epoch values can wrap around to collide with old visited marks, causing vertices to look visited in a new call.

**Exercise 38.** How can a cache keyed by mutable objects fail?

*Answer:* If fields used in `equals`/`hashCode` mutate after insertion, subsequent bucket lookups can miss the key.

**Exercise 39.** What must a scratch-reusing method watch out for if a previous call threw an exception midway?

*Answer:* It must reset before reuse or clean up in `finally`; an exception does not automatically reset fields.

**Exercise 40.** When should local `visited` be preferred over shared `visited`?

*Answer:* When simple correctness is desired, concurrent calls occur, or allocation has not been measured as a bottleneck.

## Summary

**A correct algorithm is more than returning the right value once.** A robust API must define **who owns inputs, how long state lives, how derived state updates, and whether calls may overlap**. Bugs like unreset `visited`, static state leaking between tests, missing deep copies on nested arrays, stale caches, and returned internal buffers often surface only under repeated-call, mutation, or multi-instance tests.

A safe design pattern is **deep snapshots when inputs must not appear to change**, **per-call local scratch when concurrent calls are supported**, and **controlled resets if buffers are reused**. In-place functions must be clearly named and documented. Caches must bind to input versions/configurations; an old snapshot and a post-mutation new instance can return **two different answers that are both correct** under the stated contract.

Combining **A–A–A, A–B–A, pre/post-mutation, output-aliasing, and concurrent-call tests** with structurally distinct oracles and invariant proofs ensures Java algorithms behave reliably across **many test cases, many requests, and many calls** — not just on their very first run.
