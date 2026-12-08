# Documenting Assumptions, Invariants, and Usage Limits of a Solution

An algorithmic solution **is not unconditionally correct just because it compiles and passes sample examples**. Binary search requires sorted inputs; a sliding window seeking the shortest segment meeting a threshold requires monotonicity, such as nonnegative elements; Dijkstra requires nonnegative edge weights. If those assumptions are left undocumented, the solution is easily reused on invalid inputs and silently returns wrong answers without raising errors.

This lesson belongs to **Implementation and Testing**, focusing on how to document and verify **assumptions (preconditions)**, **invariants**, **postconditions**, and **usage limits (limitations)**. A well-written algorithm README must answer: what inputs it accepts, what outputs it returns, why it is correct, why it terminates, what resources it consumes, whether arithmetic can overflow, and how it behaves when data falls outside the valid domain.

The lesson uses **three standalone Java 17+ examples**: `lowerBoundAssumingSorted` (boundary search on sorted arrays), `minimumWindowAtLeast` (sliding window on nonnegative sequences), and `dijkstra` (nonnegative weighted graphs with reserved `INF` sentinel). Test suites compare against independent oracles across **800 arrays**, **600 window cases**, and **400 graphs**. Empirical tests strengthen confidence without replacing invariant-based correctness proofs.

## 1. Four Concepts That Must Not Be Conflated

| Concept | When It Must Hold | Question | Example |
| --- | --- | --- | --- |
| **Precondition** | Before the call | What must the input and environment satisfy? | Array is sorted nondecreasing |
| **Invariant** | At state/loop boundaries | What is always preserved? | Every position before `lo` is `< target` |
| **Postcondition** | Upon successful return | What does the output guarantee? | First index with value `≥ target` |
| **Limitation** | In design and usage | What does the algorithm/representation not support? | Fast API does not check sortedness |

For instance, "the array is sorted" is a **precondition**, not an invariant created by binary search. "The function returns an index in `[0,n]`" is a **postcondition**. "The array can hold at most as many elements as fit in the JVM heap" is a **resource limit**. A program can preserve its loop invariant and still fail if preconditions are violated or integer addition overflows.

### 1.1. Must Assumptions Be Checked or Promised by the Caller?

Both API designs are legitimate:

- **Fast API**: the caller guarantees a sorted array, and the function skips scanning; preserves `O(log(n+1))` complexity.
- **Checked API**: validates sortedness in `O(n)`, then searches in `O(log(n+1))`; total cost is `O(n)`.

Never document a Checked API's complexity as `O(log n)` because validation raises the overall bound. Conversely, never advertise a Fast API as "catching all unsorted inputs" when no validation runs. The contract states **who is responsible for guaranteeing the precondition**.

### 1.2. Invalid Input vs. "No Answer" Are Different

In `lower_bound`, when no element is ≥ target, returning **n** is a valid result. In `minimumWindowAtLeast`, when no qualifying window exists, returning **0** is valid. In graphs, unreachable vertices return **`INF`** in their slot. None of those are input errors; distinguish them from `IllegalArgumentException` on unsorted arrays or negative edges, and `ArithmeticException` on arithmetic outside representable bounds.

## 2. Template for an Implementation- and Review-Ready Specification

Use this template filled with the problem's concrete conditions:

```text
NAME/GOAL:
    Mathematical problem and meaning of the result.

INPUT:
    Data types, indexing, empty/null, signs, format.

PRECONDITIONS:
    Ordering / monotonicity / structure / domain / immutability.
    What does the caller promise? What does the API validate?

STATE/INVARIANTS:
    Loop state, observation boundaries, preserved predicates.

TERMINATION:
    Which nonnegative quantity decreases until stopping?

POSTCONDITIONS:
    Exact output specification.
    How are no-solution, duplicates, and ties handled?
    Is input mutated?

NUMERIC/REPRESENTATION LIMITS:
    int/long/BigInteger, INF, overflow, modulo, precision.

COMPLEXITY:
    Time, auxiliary space, recursion stack, I/O if applicable.
    Are validation and preprocessing included?

UNSUPPORTED/FAILURE:
    Throw, return status, fallback, or caller responsibility.

TEST EVIDENCE:
    Boundaries, invalid inputs, independent oracle, random seeds.
```

This structure is far more actionable than a vague comment like "works in most cases," because reviewers and tests can derive checks **directly from each contract clause**. Key preconditions belong in public docs or Javadoc; deeper proofs can live in the README.

### 2.1. Formal Notation

In Hoare logic, a basic specification reads:

```text
{P} algorithm {Q}
```

where `P` is the precondition and `Q` is the postcondition. For a loop, supply invariant `I` and ranking function `V` to establish:

1. **Initialization**: From `P`, `I` holds before the first iteration.
2. **Maintenance**: From `I` and the loop guard, every update branch preserves `I`.
3. **Termination**: `V` is a nonnegative integer (or well-founded value) that strictly decreases.
4. **Correctness on exit**: On loop exit, `I` plus negated loop guard imply `Q`.
5. **Operation validity**: Every index and intermediate arithmetic operation stays within representable bounds.

Having `I` without a termination proof gives only **partial correctness**. Proving an algorithm on unbounded mathematical integers while implementing in overflow-prone Java `long` leaves the actual implementation unproved.

## 3. Categories of Assumptions to Audit Before Choosing an Algorithm

**Shape and size:** can `n` be 0? Can matrices be jagged or must they be rectangular? Can graphs have `V=0`, self-loops, parallel edges, or isolated vertices? Can records be null?

**Order and monotonicity:** is the array sorted under the active comparator? Are duplicate keys allowed? Does sliding window require nonnegative elements or a different form of window-sum monotonicity? Does an A* heuristic satisfy the conditions required for optimality?

**Signs and numeric representation:** can negatives, zeros, `Integer.MIN_VALUE`, or `Long.MAX_VALUE` occur? Do **intermediate** sums and products fit in the type? For modulo `m`, is `m` positive? How is infinity represented, and can it collide with finite answers?

**Data mutability:** is input immutable during execution or can concurrent modifications happen? Are online updates needed? Does the structure fit in RAM or require external-memory algorithms?

**Result semantics:** return one solution, the smallest solution, all solutions, or a count? First occurrence or any occurrence? Set semantics or multiset semantics? What represents "no solution"?

**Resource bounds:** does complexity include input validation? How does auxiliary memory scale with input size? Can recursion overflow the call stack? Does parallelism require synchronization and happens-before guarantees?

A tiny change in problem wording can shatter the contract. Changing "nonnegative edge weights" to "may be negative" **changes Dijkstra's correctness domain**, rather than merely requiring one extra test.

## 4. Example 1: Binary Search Requires a Sorted Array

Problem: find the smallest index `i` with `a[i]>=target`; if none exists, return `n`. Array is nondecreasing `int[]`, possibly empty and possibly containing negatives or duplicates.

### 4.1. Pre-Coding Specification

```text
PRE:
  array != null.
  array[i] <= array[i+1] for all valid i.

POST:
  0 <= result <= n.
  For all i < result: array[i] < target.
  For all i >= result: array[i] >= target.

LIMITS:
  Fast API trusts caller sortedness without validating.
  Checked wrapper scans O(n) before searching.
  Does not mutate input.
```

For `[1,2,2,2,5]`:

```text
target=2 -> result=1
target=3 -> result=4
target=7 -> result=5
```

If `n=0`, always return `0`, still satisfying `0<=result<=n`.

### 4.2. Loop Invariant

We maintain:

```text
0 <= lo <= hi <= n.
Every element at index < lo is < target.
Every element at index >= hi is >= target.
```

Initially `lo=0`, `hi=n`; both classified regions are empty. Each iteration:

```java
int mid = lo + (hi - lo)/2;
if (array[mid] < target) lo = mid+1;
else hi = mid;
```

If `array[mid] < target`, **by sortedness** every element up through `mid` is `< target`, so raising `lo` is sound. If `array[mid] >= target`, every element from `mid` onward is `>= target`, so lowering `hi` is sound. The invariant holds. `hi-lo` shrinks strictly when `lo<hi`, terminating at `lo==hi`, which by the invariant is the exact first qualifying boundary.

`lo+(hi-lo)/2` avoids `(lo+hi)/2` overflow on nonnegative `int` indices.

### 4.3. Counterexample Without the Precondition

On `[3,1,2]`, no ordering allows inferring anything about half an array from its middle element. Binary search can discard the wrong half and break the invariant. For untrusted inputs, the checked wrapper scans adjacent pairs and throws `IllegalArgumentException` upon finding a decreasing pair.

**Complexity:** Fast API is `O(log(n+1))` time and `O(1)` space; Checked API is `O(n)` total time due to the O(n) sortedness check. Never advertise both as O(log n).

## 5. Example 2: Sliding Window Requires Nonnegative Inputs

Problem: find the minimum length **of a nonempty contiguous subarray** with sum ≥ `target`. This version requires:

```text
data != null.
target > 0.
Every data[i] >= 0.
All intermediate sums in long must fit within long.
```

If no subarray qualifies, return **0**. If `target=0`, problems might permit empty subarrays or insist on nonempty ones; instead of guessing, the sample **rejects nonpositive thresholds**. On negative numbers, this two-pointer implementation **rejects**; supporting arbitrary signs requires a different algorithm such as prefix sums with a monotonic deque.

### 5.1. Two-Pointer Invariant

After adding `data[end]`, `sum` spans `[start,end]` when nonempty. Whenever `sum>=target`, record window length, subtract `data[start]`, and increment `start`. **Because every element is nonnegative**, dropping from the left cannot increase the sum. Once the shrinking loop stops:

```text
sum < target.
All qualifying candidates starting before start
were already recorded while still valid windows.
```

Both pointers advance monotonically; each index is added at most once and removed at most once. Time O(n), space O(1), plus an O(n) sign check.

Example `[2,3,1,2,4,3]`, `target=7` yields length 2 from `[4,3]`.

### 5.2. Why Do Negative Numbers Break the Proof?

With `data=[1,-1,5]`, `target=5`, the true answer is `[5]` of length 1. A nonnegative-assuming window can expand right to sum 5 across all three elements, record length 3, drop `1` to get sum 4, and stop shrinking. It misses `[5]` because **dropping a negative element** from the left increases the sum, violating the monotonicity premise.

Hence documentation must state `nonnegative` explicitly rather than advertising "O(n) sliding window for any array."

### 5.3. Numeric Limits Belong in the Contract Too

The code uses:

```java
sum = Math.addExact(sum, data[end]);
```

and `Math.subtractExact` to prevent silent wraparound. On `data=[Long.MAX_VALUE-1,2]`, `target=Long.MAX_VALUE`, adding the second element overflows `long` and the function **throws `ArithmeticException`**. That does not mean no mathematical window exists; it means the implementation hit **the representation limit** its README promised to detect. If sums exceeding `long` must work, use `BigInteger` or another proved representation.

## 6. Example 3: Dijkstra Requires Nonnegative Weights and Valid `INF`

Problem: **directed** graph represented as adjacency lists with nonnegative edge weights. Find shortest distances from `source` to every vertex.

### 6.1. Preconditions

```text
graph != null; n=graph.size()>0.
source in [0,n).
Every adjacency list and Edge is non-null.
Every Edge.to in [0,n).
Every Edge.weight >= 0 and < INF.
Every processed relaxation produces candidate < INF.
```

In the implementation:

```java
static final long INF = Long.MAX_VALUE/4;
```

`INF` means **unreachable**, not a real distance. Every finite distance in results lies in `[0,INF)`. If an inspected candidate reaches or exceeds `INF`, the code **fails fast** with `ArithmeticException` rather than returning a corrupt distance. This domain is stricter than theoretical Dijkstra on unbounded integers.

### 6.2. Invariants

- Every finite `dist[v]` equals the length of an actual path discovered from `source` to `v`.
- When popping the minimum-label current entry from the priority queue, nonnegative edge weights ensure its distance is optimal.
- Stale queue entries differing from `dist[v]` are skipped.
- Additions never treat `INF` as a finite value; candidates never reach `INF`.
- Unreachable vertices retain label `INF`.

**Proof sketch:** if popped minimum vertex `u` had a shorter path, consider the first unfinalized vertex along that shorter path. The prefix reaching it from finalized vertices was already relaxed, and by nonnegative weights has a label no larger than the prefix length, contradicting `u` being minimum. Hence `u`'s distance is optimal.

### 6.3. Example, `INF`, and Error Conditions

Graph:

```text
0 -> 1 (8)
0 -> 2 (1)
2 -> 1 (2)
1 -> 3 (1)
2 -> 3 (10)
vertex 4 unreachable from 0
```

Result:

```text
[0, 3, 1, 4, INF]
```

A negative edge `-1` is rejected rather than warned. A candidate path with `dist=INF-1`, `weight=1` hits `INF` and is rejected because it collides with the reserved sentinel.

**Additional limitation:** the program rejects **any inspected candidate** whose sum reaches/exceeds `INF`, even if the destination already has a shorter path. That is a deliberate fail-fast contract choice, not a mathematical necessity. To support arbitrary nonnegative `long` weights and huge sums, use `BigInteger` with a separate `reachable` flag.

**Complexity:** with V vertices and E edges, graph validation takes O(V+E). A lazy-insertion heap can hold O(E) entries, giving `O((V+E)log(V+E))` time and `O(V+E)` auxiliary space under O(1) integer operations. On simple graphs, this simplifies to `O((V+E)log V)`. Never use subtraction comparators on `long`s due to overflow; use `Comparator.comparingLong`.

## 7. Identifying Usage Limits Across Four Domains

### 7.1. Correctness Domain

Violating a mathematical premise usually breaks the proof:

- Binary search requires sorted input.
- Two-pointer threshold sliding windows require monotonicity; nonnegative elements are a sufficient premise for this variant.
- Dijkstra requires nonnegative weights.
- Topological order exists iff the graph is a DAG; cyclic inputs must report absence of a full order.
- An A* heuristic carries optimality guarantees only when meeting required algorithmic conditions.
- A greedy algorithm must rest on a proved greedy-choice property rather than "looking right on small samples."

### 7.2. Resource Domain

A mathematically right algorithm still fails practically when `O(n²)` is too slow, deep recursion overflows the call stack, or `O(n)` structures exceed RAM. External-memory algorithms must account for block I/O beyond CPU ops. Parallel algorithms incur task creation, synchronization, and data movement; more workers do not automatically yield linear speedup.

Promising "supports 10 million records" requires checking data types, bytes per record, actual memory, runtime, and representative benchmarks rather than inferring from Big-O alone.

### 7.3. Arithmetic and Representation Domain

- `int*int` overflows **before** assignment to `long` unless an operand is widened upfront.
- Adding weights to `INF` is invalid because `INF` denotes a state, not a number.
- Modular counts are not exact counts.
- `double` has rounding error, `NaN`, and `Infinity`; it cannot represent every 64-bit integer accurately.
- Sentinels `-1`, `0`, or `INF` must never collide with valid outputs.
- When outputs can exceed `long`, use `BigInteger` or document bounds and throw.

### 7.4. Mutation and Concurrency Domain

Often-overlooked contracts: does the function mutate input, can another thread mutate input mid-run, are duplicates/self-loops/parallel edges/nulls allowed, and does output preserve order and multiset semantics? Under multithreading, state publication and happens-before requirements or require immutable inputs; single-threaded correctness does not survive data races automatically.

## 8. Contract-Driven Testing Instead of Happy-Path Testing

Every pre/postcondition should motivate concrete tests:

| Condition | Valid-Contract Test | Invalid / Boundary Test |
| --- | --- | --- |
| Sorted array | Empty, singleton, all duplicates | `[3,1,2]` |
| Lower bound | Key < min / key > max | Returns index `n` |
| Nonnegative window | Contains zero, small/large target | `[1,-1,5]` |
| Window `target>0` | `target=1`, empty array | `target=0` |
| Window `long` sum | Values fitting in `long` | `[MAX-1,2]` with `target=MAX` |
| Nonnegative Dijkstra | Zero-weight edges, multiple paths, disconnected | Negative edge |
| Distinct `INF` | Distances `< INF` | Candidate `== INF` |
| Exact output | Matches oracle | Off-by-one counterexamples |

**Independent oracles:** binary search compares against **linear scan**. Sliding window compares against **O(n²) enumeration of all subarrays** on small inputs. Dijkstra compares against **`BigInteger` Bellman–Ford**. Never invoke the optimized algorithm itself to compute "expected" outputs, as both would share bugs.

**Seeded random tests:** generate small valid inputs, archive the seed, and test reproducibility. 800 binary searches, 600 window tests, and 400 graphs cover only the generated samples — **not a proof that every input in the domain works**.

**Invalid-input tests:** assert the intended exception type instead of merely checking whether code crashes. If negative edges must be rejected, verify the exact exception type. If a valid input simply has no solution, verify the contracted sentinel/status rather than throwing.

## 9. Standalone Java 17+: Contracts Expressed Directly in Code

`SolutionContractsDemo.java` uses standard Java 17 with no external libraries. `lowerBoundAssumingSorted` states its precondition in comments; `checkedLowerBound` illustrates the validation/time trade-off. `minimumWindowAtLeast` guards target, negative values, and exact arithmetic. `dijkstra` guards indices, weights, and `INF`. Oracles `linearLowerBound`, `bruteWindow`, and `bellmanFordOracle` deliberately use **different algorithms** from the implementations under test.

### 9.1. Full Source Code

```java
import java.math.BigInteger;
import java.util.*;

public class SolutionContractsDemo {
    static final long INF = Long.MAX_VALUE / 4;

    record Edge(int to, long weight) {}
    record State(int vertex, long distance) {}

    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    static boolean failsAs(
            Class<? extends Throwable> expected, Runnable action) {
        try {
            action.run();
            return false;
        } catch (Throwable error) {
            if (expected.isInstance(error)) return true;
            throw new AssertionError("Unexpected failure: " + error);
        }
    }

    // PRE: array != null and sorted nondecreasing.
    // POST: first index i with array[i] >= target, or n.
    // Loop invariant: [0,lo) < target; [hi,n) >= target.
    // TIME: O(log(n+1)); does not verify the sortedness promise.
    static int lowerBoundAssumingSorted(int[] array, int target) {
        Objects.requireNonNull(array, "array");
        int lo = 0, hi = array.length;
        while (lo < hi) {
            int mid = lo + (hi - lo) / 2;
            if (array[mid] < target) lo = mid + 1;
            else hi = mid;
        }
        return lo;
    }

    // Explicit input validation costs O(n), not O(log n).
    static int checkedLowerBound(int[] array, int target) {
        Objects.requireNonNull(array, "array");
        for (int i = 1; i < array.length; i++) {
            if (array[i-1] > array[i]) {
                throw new IllegalArgumentException(
                        "Binary search requires sorted input");
            }
        }
        return lowerBoundAssumingSorted(array, target);
    }

    // PRE: target>0; data!=null; every element >=0.
    // POST: minimum NONEMPTY window length with sum>=target,
    // or 0 when no such window exists.
    // Throws if any intermediate sum is outside long.
    // TIME O(n) because both pointers only move right.
    static int minimumWindowAtLeast(long[] data, long target) {
        Objects.requireNonNull(data, "data");
        if (target <= 0) {
            throw new IllegalArgumentException("target must be positive");
        }
        for (long value : data) {
            if (value < 0) {
                throw new IllegalArgumentException(
                        "Sliding window requires nonnegative elements");
            }
        }
        long sum = 0;
        int start = 0, best = data.length + 1;
        for (int end = 0; end < data.length; end++) {
            sum = Math.addExact(sum, data[end]);
            while (sum >= target) {
                best = Math.min(best, end - start + 1);
                sum = Math.subtractExact(sum, data[start++]);
            }
        }
        return best == data.length + 1 ? 0 : best;
    }

    // PRE: graph is directed, non-null, all weights nonnegative
    // and < INF. Every visited candidate must remain < INF.
    // POST: exact shortest nonnegative distances; INF for
    // unreachable vertices. Throws instead of concealing
    // a path candidate that crosses the reserved INF range.
    static long[] dijkstra(List<List<Edge>> graph, int source) {
        Objects.requireNonNull(graph, "graph");
        int n = graph.size();
        if (n == 0 || source < 0 || source >= n) {
            throw new IllegalArgumentException("invalid source/graph");
        }
        for (List<Edge> edges : graph) {
            if (edges == null) {
                throw new IllegalArgumentException("null adjacency");
            }
            for (Edge edge : edges) {
                if (edge == null || edge.to() < 0 || edge.to() >= n
                        || edge.weight() < 0 || edge.weight() >= INF) {
                    throw new IllegalArgumentException(
                            "Dijkstra needs valid nonnegative weights");
                }
            }
        }
        long[] distance = new long[n];
        Arrays.fill(distance, INF);
        distance[source] = 0;
        PriorityQueue<State> queue = new PriorityQueue<>(
                Comparator.comparingLong(State::distance));
        queue.add(new State(source, 0));
        while (!queue.isEmpty()) {
            State current = queue.remove();
            if (current.distance() != distance[current.vertex()]) continue;
            for (Edge edge : graph.get(current.vertex())) {
                if (edge.weight() >= INF - current.distance()) {
                    throw new ArithmeticException(
                            "path candidate outside finite distance range");
                }
                long candidate = current.distance() + edge.weight();
                if (candidate < distance[edge.to()]) {
                    distance[edge.to()] = candidate;
                    queue.add(new State(edge.to(), candidate));
                }
            }
        }
        return distance;
    }

    static List<List<Edge>> graph(int vertices) {
        List<List<Edge>> result = new ArrayList<>();
        for (int i = 0; i < vertices; i++) {
            result.add(new ArrayList<>());
        }
        return result;
    }

    static void edge(List<List<Edge>> graph,
                     int from, int to, long weight) {
        graph.get(from).add(new Edge(to, weight));
    }

    static int linearLowerBound(int[] sorted, int target) {
        for (int i = 0; i < sorted.length; i++) {
            if (sorted[i] >= target) return i;
        }
        return sorted.length;
    }

    // Oracle O(n^2), independent of the sliding-window method.
    static int bruteWindow(long[] data, long target) {
        int answer = data.length + 1;
        for (int left = 0; left < data.length; left++) {
            long sum = 0;
            for (int right = left; right < data.length; right++) {
                sum = Math.addExact(sum, data[right]);
                if (sum >= target) {
                    answer = Math.min(answer, right - left + 1);
                }
            }
        }
        return answer == data.length + 1 ? 0 : answer;
    }

    // Independent exact Bellman-Ford oracle, null = unreachable.
    static BigInteger[] bellmanFordOracle(
            List<List<Edge>> graph, int source) {
        int n = graph.size();
        BigInteger[] distance = new BigInteger[n];
        distance[source] = BigInteger.ZERO;
        for (int pass = 0; pass < n - 1; pass++) {
            boolean changed = false;
            for (int from = 0; from < n; from++) {
                if (distance[from] == null) continue;
                for (Edge e : graph.get(from)) {
                    BigInteger candidate = distance[from].add(
                            BigInteger.valueOf(e.weight()));
                    if (distance[e.to()] == null
                            || candidate.compareTo(distance[e.to()]) < 0) {
                        distance[e.to()] = candidate;
                        changed = true;
                    }
                }
            }
            if (!changed) break;
        }
        return distance;
    }

    static String printDistances(long[] distance) {
        List<String> out = new ArrayList<>();
        for (long d : distance) {
            out.add(d == INF ? "INF" : Long.toString(d));
        }
        return out.toString();
    }

    static void examples() {
        int[] sorted = {1, 2, 2, 2, 5};
        check(lowerBoundAssumingSorted(sorted, 2) == 1,
                "lower bound for duplicate keys");
        check(checkedLowerBound(sorted, 3) == 4,
                "lower bound for insertion point");
        System.out.println("Lower bound: x=2 -> 1, x=3 -> 4");

        boolean unsortedRejected = failsAs(IllegalArgumentException.class,
                () -> checkedLowerBound(new int[] {3, 1, 2}, 2));
        check(unsortedRejected, "Unsorted input must be rejected");
        System.out.println("Checked binary search rejects unsorted: "
                + unsortedRejected);

        long[] window = {2, 3, 1, 2, 4, 3};
        int minimum = minimumWindowAtLeast(window, 7);
        check(minimum == 2, "Window example is wrong");
        System.out.println(
                "Nonnegative window: target=7 -> minLength=" + minimum);

        boolean negativeRejected = failsAs(
                IllegalArgumentException.class,
                () -> minimumWindowAtLeast(
                        new long[] {1, -1, 5}, 5));
        check(negativeRejected, "Negative element must fail");
        System.out.println("Negative window input rejected: "
                + negativeRejected);

        boolean overflowRejected = failsAs(ArithmeticException.class,
                () -> minimumWindowAtLeast(
                        new long[] {Long.MAX_VALUE - 1, 2},
                        Long.MAX_VALUE));
        check(overflowRejected, "Overflow must be explicit");
        System.out.println("Window sum overflow rejected: "
                + overflowRejected);

        List<List<Edge>> g = graph(5);
        edge(g, 0, 1, 8);
        edge(g, 0, 2, 1);
        edge(g, 2, 1, 2);
        edge(g, 1, 3, 1);
        edge(g, 2, 3, 10);
        long[] result = dijkstra(g, 0);
        check(Arrays.equals(result, new long[] {0, 3, 1, 4, INF}),
                "Dijkstra sample result");
        System.out.println("Dijkstra: "
                + printDistances(result));

        List<List<Edge>> invalid = graph(2);
        edge(invalid, 0, 1, -1);
        boolean negativeEdgeRejected = failsAs(
                IllegalArgumentException.class,
                () -> dijkstra(invalid, 0));
        check(negativeEdgeRejected, "Negative edge must fail");
        System.out.println("Negative Dijkstra edge rejected: "
                + negativeEdgeRejected);

        List<List<Edge>> tooLarge = graph(3);
        edge(tooLarge, 0, 1, INF - 1);
        edge(tooLarge, 1, 2, 1);
        boolean largeDistanceRejected = failsAs(
                ArithmeticException.class,
                () -> dijkstra(tooLarge, 0));
        check(largeDistanceRejected, "Reserved INF must fail");
        System.out.println("Reserved INF distance rejected: "
                + largeDistanceRejected);

        boolean invalidTargetRejected = failsAs(
                IllegalArgumentException.class,
                () -> minimumWindowAtLeast(new long[] {1}, 0));
        check(invalidTargetRejected, "target<=0 must fail");
        System.out.println("Nonpositive target rejected: "
                + invalidTargetRejected);
    }

    static void randomOracles() {
        SplittableRandom random = new SplittableRandom(5482026L);
        for (int trial = 0; trial < 800; trial++) {
            int n = random.nextInt(0, 101);
            int[] values = new int[n];
            for (int i = 0; i < n; i++) {
                values[i] = random.nextInt(-25, 26);
            }
            Arrays.sort(values);
            int target = random.nextInt(-30, 31);
            int oracle = linearLowerBound(values, target);
            check(lowerBoundAssumingSorted(values, target) == oracle,
                    "Binary search differs from linear oracle");
            check(checkedLowerBound(values, target) == oracle,
                    "Checked binary search differs from oracle");
        }
        for (int trial = 0; trial < 600; trial++) {
            int n = random.nextInt(0, 41);
            long[] values = new long[n];
            for (int i = 0; i < n; i++) {
                values[i] = random.nextInt(0, 21);
            }
            long target = random.nextInt(1, 151);
            check(minimumWindowAtLeast(values, target)
                    == bruteWindow(values, target),
                    "Sliding window differs from quadratic oracle");
        }
        for (int trial = 0; trial < 400; trial++) {
            int n = random.nextInt(1, 10);
            List<List<Edge>> g = graph(n);
            for (int from = 0; from < n; from++) {
                for (int to = 0; to < n; to++) {
                    if (from != to && random.nextInt(4) == 0) {
                        edge(g, from, to, random.nextInt(0, 51));
                    }
                }
            }
            int source = random.nextInt(n);
            long[] actual = dijkstra(g, source);
            BigInteger[] expected = bellmanFordOracle(g, source);
            for (int i = 0; i < n; i++) {
                long oracle = expected[i] == null
                        ? INF : expected[i].longValueExact();
                check(actual[i] == oracle,
                        "Dijkstra differs from Bellman-Ford oracle");
            }
        }
        System.out.println(
                "Random oracle QA: PASS (800 binary searches, "
                + "600 sliding windows, 400 graphs)");
    }

    public static void main(String[] args) {
        examples();
        randomOracles();
    }
}
```

### 9.2. How to Run

Save the code in `SolutionContractsDemo.java` and run:

```bash
javac SolutionContractsDemo.java
java SolutionContractsDemo
```

**Exact stdout with the seed in code:**

```text
Lower bound: x=2 -> 1, x=3 -> 4
Checked binary search rejects unsorted: true
Nonnegative window: target=7 -> minLength=2
Negative window input rejected: true
Window sum overflow rejected: true
Dijkstra: [0, 3, 1, 4, INF]
Negative Dijkstra edge rejected: true
Reserved INF distance rejected: true
Nonpositive target rejected: true
Random oracle QA: PASS (800 binary searches, 600 sliding windows, 400 graphs)
```

### 9.3. Explaining the Output

1. Lower bound of 2 in `[1,2,2,2,5]` is 1, not an arbitrary position holding 2. Lower bound of 3 is 4 because the value at index 4 is 5.
2. The checked wrapper rejects `[3,1,2]` with an exception instead of silently running fast search.
3. Window with target 7 gives minimum length 2, from `[4,3]`.
4. `[1,-1,5]` is rejected because the negative element violates the nonnegative precondition.
5. `[Long.MAX_VALUE-1,2]` cannot wrap; `Math.addExact` catches the overflow.
6. Dijkstra returns `[0,3,1,4,INF]`; the last vertex has no path.
7. Dijkstra rejects negative edges instead of returning an unproved path.
8. A candidate reaching `INF` is rejected to avoid colliding with unreachable.
9. Target 0 is rejected because the algorithm's target domain is positive.
10. Random QA verified **800 arrays**, **600 windows**, and **400 graphs** against independent oracles.

### 9.4. Actual Complexity of the Code

| Method | Time | Auxiliary Space |
| --- | --- | --- |
| `lowerBoundAssumingSorted` | O(log(n+1)) | O(1) |
| `checkedLowerBound` | O(n) including validation | O(1) |
| `minimumWindowAtLeast` | O(n) | O(1) |
| `dijkstra` | O((V+E)log(V+E)) | O(V+E) |
| `linearLowerBound` oracle | O(n) | O(1) |
| `bruteWindow` oracle | O(n²) | O(1) |
| `bellmanFordOracle` | O(VE) relaxations, plus big-int cost | O(V) beyond graph |

`BigInteger` inside the oracle incurs bit-length-dependent cost; not every addition is O(1) on arbitrary-precision integers. Upper bounds describe **valid runs**, excluding calls that fail immediately during input validation.

## 10. Practicing Loop and Termination Proofs

**Binary search:** ranking function `hi-lo` is nonnegative and strictly decreases when `lo<hi`; the invariant partitions the two settled regions, and `lo==hi` implies the first index ≥ target.

**Sliding window:** `end` only advances; `start` only advances. Although `sum` is not globally nondecreasing, each element enters and leaves at most once. Nonnegativity guarantees shrinking left never increases `sum`; while `sum<target`, expanding right is needed to reach the threshold.

**Dijkstra:** whenever popping the minimum current entry, its label is finalized optimally thanks to nonnegative weights; safe arithmetic ensures relaxations never fabricate fake labels. With finite vertices/edges, entries and relaxations are finite and the queue empties. Dropping nonnegativity or letting overflow turn distances negative invalidates this argument.

**Invariants and code must match:** if a README writes `[start,end)` while code adds `data[end]` and treats `[start,end]` as closed, the proof has a boundary bug. State 0-based indices, closed/half-open intervals, and sentinel meanings explicitly.

## 11. Why Error Behavior Must Be Documented Explicitly

No single policy fits every API:

- **Fail-fast** with exceptions fits contract-violating inputs that cannot be repaired silently.
- **Validate and normalize** fits inputs convertible to canonical form without altering semantics.
- **Fallback** to a more general algorithm is great when broadening the domain; update complexity and tests too.
- **Caller responsibility** is appropriate for optimized primitives called behind another layer's validation, provided it is clearly documented.

For example, `lower_bound` cannot detect unsortedness while always guaranteeing O(log n), because verifying global sortedness in general requires inspecting many elements. Similarly, supporting negative numbers in sliding window requires a more general algorithm, not just deleting the guard. Supporting negative edges in shortest paths requires switching algorithms, not just raising `INF`.

## 12. Common Mistakes When Documenting Assumptions, Invariants, and Limits

1. Claiming "works for all inputs" without specifying the domain.
2. Describing only the high-level idea while omitting output definitions.
3. Confusing preconditions with invariants.
4. Confusing invariants with postconditions.
5. Writing an invariant too weak to imply the postcondition.
6. Forgetting to prove invariant initialization.
7. Forgetting to prove every update branch preserves the invariant.
8. Omitting a ranking function to prove termination.
9. Mixing half-open and closed indices.
10. Confusing lower bound with exact-target search.
11. Omitting the case where no element qualifies.
12. Omitting empty arrays or duplicate keys.
13. Documenting fast binary search as O(log n) while secretly running O(n) sortedness validation.
14. Treating passing tests as proof that sortedness is checked.
15. Applying nonnegative two-pointer sliding window to arrays with negatives.
16. Forgetting `target>0` and nonempty window requirements.
17. Using `0` for both a valid length and "no solution" without defining them.
18. Failing to check intermediate sum overflow.
19. Widening `int` to `long` after `int` multiplication already overflowed.
20. Treating `INF` as a finite distance safe to add to arbitrarily.
21. Allowing finite paths equal to `INF` and mislabeling them unreachable.
22. Running Dijkstra with negative edges.
23. Skipping vertex-ID and null-adjacency validation.
24. Forgetting to skip stale priority-queue entries in lazy implementations.
25. Subtracting two `long`s in a comparator, risking overflow.
26. Confusing directed graphs with undirected graphs.
27. Omitting isolated vertices when testing shortest paths.
28. Omitting time/heap limits.
29. Ignoring DFS/DP recursion stack depth.
30. Omitting validation cost from complexity bounds.
31. Reusing the same algorithm as its own oracle.
32. Testing only happy paths while skipping invalid inputs.
33. Swallowing exceptions and substituting fake values.
34. Treating 1,000 passing random tests as a mathematical proof.
35. Failing to record seeds for random test replay.
36. Running O(n²) oracles on huge production inputs.
37. Confusing resource limits with correctness limits.
38. Omitting whether a function mutates its input.
39. Ignoring concurrent-modification assumptions.
40. Omitting `NaN`/`Infinity` policies in floating-point algorithms.
41. Relying on disableable `assert` statements instead of public input validation.
42. Dropping preconditions when copying code into another problem.
43. Writing vague limits like "handles large data" without numbers or models.
44. Leaving `n`, `V`, `E` undefined in Big-O bounds.
45. Conflating logical data correctness with tested sample coverage.
46. Confusing caller errors with implementation bugs.
47. Leaving output tie-breaking and duplicates unspecified.
48. Advertising a checked wrapper as O(log n) despite scanning input.
49. Silently sorting input in-place without noting it alters the problem and cost.
50. Claiming to stream huge files while loading the entire input into a RAM array.

## 13. Practice Exercises with Answers

**Exercise 1.** What is a precondition?

**Answer:** A condition that must hold at the start of a call for the algorithm's correctness guarantees to apply.

**Exercise 2.** What is an invariant?

**Answer:** A state predicate preserved across defined loop or state boundaries.

**Exercise 3.** What is a postcondition?

**Answer:** What is guaranteed about the result and state upon successful return.

**Exercise 4.** Why do we need a ranking function?

**Answer:** To prove termination, typically using a strictly decreasing nonnegative integer quantity.

**Exercise 5.** What precondition does binary search `lower_bound` require?

**Answer:** Array sorted in nondecreasing order under the appropriate comparator.

**Exercise 6.** Lower bound of 2 in `[1,2,2,2,5]`?

**Answer:** 1.

**Exercise 7.** Lower bound of 3 in that array?

**Answer:** 4.

**Exercise 8.** Lower bound of 7 in that array?

**Answer:** 5, equal to `n`.

**Exercise 9.** What does `lower_bound` return on an empty array?

**Answer:** 0.

**Exercise 10.** Write the invariant for binary search `lower_bound`.

**Answer:** `0<=lo<=hi<=n`; every element before `lo` is `< target`; every element from `hi` onward is `>= target`.

**Exercise 11.** What is the complexity of fast search when the caller guarantees sortedness?

**Answer:** `O(log(n+1))` time, `O(1)` auxiliary space.

**Exercise 12.** How does adding sortedness validation change complexity?

**Answer:** `O(n)` total time.

**Exercise 13.** Why is `[3,1,2]` invalid for fast binary search?

**Answer:** It is unsorted; you cannot safely discard half the range from the middle element.

**Exercise 14.** What properties does the lesson's sliding window require?

**Answer:** All elements nonnegative, `target>0`, and intermediate sums fitting in `long`.

**Exercise 15.** Sequence `[2,3,1,2,4,3]`, `target=7` yields what answer?

**Answer:** Length 2, subarray `[4,3]`.

**Exercise 16.** What is the mathematical answer for `[1,-1,5]`, `target=5`?

**Answer:** 1, subarray `[5]`; however, the sample function rejects it due to the negative element.

**Exercise 17.** Why do negative numbers break this two-pointer sliding window?

**Answer:** Removing a negative element can increase the sum, breaking monotonicity of shrinking.

**Exercise 18.** For an empty array and `target=7`, what does the sample function return?

**Answer:** 0, because no qualifying nonempty window exists.

**Exercise 19.** What if `target=0`?

**Answer:** `IllegalArgumentException`, since the contract requires positive `target`.

**Exercise 20.** Why use `Math.addExact`?

**Answer:** To detect overflow instead of silently wrapping and returning wrong answers.

**Exercise 21.** What happens on `[Long.MAX_VALUE-1,2]` with `target=MAX`?

**Answer:** `ArithmeticException` when the addition overflows `long`.

**Exercise 22.** What edge-weight signs does Dijkstra require?

**Answer:** Nonnegative; zero-weight edges are permitted.

**Exercise 23.** What does `INF=Long.MAX_VALUE/4` mean in the code?

**Answer:** A reserved sentinel for unreachable vertices, not a finite distance.

**Exercise 24.** How is a candidate equal to `INF` handled?

**Answer:** Throws `ArithmeticException` per the demo's representation limit.

**Exercise 25.** What does the sample Dijkstra return from source 0?

**Answer:** `[0,3,1,4,INF]`.

**Exercise 26.** Why avoid `long`-subtraction comparators?

**Answer:** Subtraction can overflow and corrupt ordering; use `Long.compare`/`comparingLong`.

**Exercise 27.** Simple independent oracle for lower bound?

**Answer:** Linear scan finding the first element `>=target`.

**Exercise 28.** Oracle for shortest qualifying window on small inputs?

**Answer:** Enumerate all subarrays in O(n²) and take the minimum length.

**Exercise 29.** Oracle for the sample Dijkstra?

**Answer:** Bellman–Ford with `BigInteger` on small graphs.

**Exercise 30.** Does a passing random test prove all cases work?

**Answer:** No; it verifies only tested cases, still requiring invariants and proofs.

**Exercise 31.** When should you test inputs violating preconditions?

**Answer:** Whenever code promises to validate/throw or fall back, verifying it does not silently return wrong results.

**Exercise 32.** If a correct algorithm is O(n²) and too slow for large n?

**Answer:** That is a resource limit, not a mathematical correctness error.

**Exercise 33.** If a new problem allows negatives in sliding window, should you simply delete the guard?

**Answer:** No; switch to a more general algorithm and re-prove correctness.

**Exercise 34.** List four sections that must always appear in a solution description.

**Answer:** Preconditions, invariants/correctness, postconditions, and limitations/complexity; failure behavior and test evidence are also recommended.

**Exercise 35.** Why shouldn't a checked wrapper be documented as O(log n)?

**Answer:** It scans the entire array in O(n) before searching in O(log n), making total time O(n).

**Exercise 36.** When can `assert` not replace input validation?

**Answer:** Whenever assertions can be disabled or fail to guard all untrusted inputs at trust boundaries.

**Exercise 37.** Can unreachable vertices in Dijkstra have weights added to them like normal numbers?

**Answer:** No; `INF` denotes a state, not a path length.

**Exercise 38.** If a graph has negative edges, what must change?

**Answer:** Choose a suitable algorithm like Bellman–Ford, and update contracts and complexity.

**Exercise 39.** When copying code to another project, what must be checked?

**Answer:** Input domain, output/sentinels, arithmetic bounds, resource limits, concurrency, and an oracle on the new workload.

**Exercise 40.** How do explicit contracts reduce integration bugs?

**Answer:** They separate bad data, algorithmic bugs, and resource limits, while defining exactly how callers must interpret results and errors.

## 14. Solution Handoff Checklist

- [ ] Are problem definition, inputs/outputs, and indexing clear?
- [ ] Are signs, null, empty, duplicates, and valid sizes specified?
- [ ] Are mathematical preconditions stated and validation vs. caller responsibility separated?
- [ ] Is the invariant strong enough and preserved on every update branch?
- [ ] Does a ranking function prove termination?
- [ ] Do postconditions cover the "no solution" case completely?
- [ ] Does intermediate arithmetic avoid overflow and sentinel collisions?
- [ ] Does complexity include validation and preprocessing?
- [ ] Are auxiliary space, recursion stack, and I/O accounted for where relevant?
- [ ] Is input mutation or concurrency dependence documented?
- [ ] Is failure behavior on invalid/out-of-range inputs explicit?
- [ ] Are code, class name, `javac`/`java` commands, and verified stdout documented?
- [ ] Are empty, duplicates, negatives, no-solution, `INF`, and overflow tested?
- [ ] Are independent oracles, seeds, and random test counts recorded?
- [ ] Is it clear that passing tests do not equate to absolute mathematical proof?
- [ ] When expanding the input domain, were the algorithm and proof revisited?

## Conclusion

**A trustworthy solution has explicit scope and evidence.** Assumptions answer *when it may be used*, invariants answer *why each transition works*, postconditions answer *what the answer means*, and usage limits tell you *when to reject inputs, switch algorithms, or change representations*. Big-O formulas hold only when accounting for validation and the stated resource model.

Binary search requires sortedness; two-pointer sliding windows here require nonnegativity; Dijkstra requires nonnegative edges and safe distance representation. None of those premises vanish just because a program compiles or passes small samples. Writing explicit contracts, proving invariants, verifying against independent oracles, and stating limits openly are essential practices of **algorithm implementation and testing**.
