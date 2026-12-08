# Controlling Overflow, Infinity Values, and Weight Precision Errors

In **shortest-path** algorithms, the state-transition formula is usually very short:

```text
newDistance = dist[u] + weight(u, v)

if newDistance < dist[v]:
    dist[v] = newDistance
```

Yet a single flaw involving **numeric types**, **representing “unreachable”**, **adding to infinity**, **weight signs**, or **floating-point precision error** can cause a conceptually right algorithm to return wrong answers. In particular, an overflowing addition can turn a huge positive distance negative; the solver then “discovers” a cheaper path that does not exist.

This lesson teaches how to design **safe, contract-explicit** arithmetic when implementing Dijkstra, Bellman–Ford, Floyd–Warshall, and optimal-path variants in **Java 17+**.

Main topics:

1. Distinguish **unreachable**, **zero distance**, **huge distances**, and **no finite minimum due to negative cycles**.
2. Understand integer overflow in `int`/`long` and why “just switch everything to `long`” is no absolute guarantee.
3. Choose among **sentinel `INF` with proven upper bounds**, **`boolean reachable + long`**, **`Math.addExact`**, and **`BigInteger`**.
4. Add two distances only when both states are truly reachable; never confuse `Long.MAX_VALUE` with a valid path whose weight happens to equal that number.
5. Handle **negative weights, negative cycles, and `double` floating point** according to algorithm assumptions.
6. Use a complete Java program featuring **`long` Dijkstra, `BigInteger` Dijkstra, Bellman–Ford, and Floyd–Warshall**, boundary cases, deterministic output, and concrete verification checks.

**Core message:** Graph algorithm correctness depends not only on how vertices and edges are traversed, but also on how **values are represented and how every comparison, addition, initialization, and error check is controlled**.

## 1. “Special” Values That Must Be Distinguished

With source `s`, the question is the shortest path from `s` to `v`. There are at least four distinct states:

| State | Meaning | Clear Representation |
| --- | --- | --- |
| **Reachable, finite distance** | Valid path exists with finite minimum value | An integer/decimal number, including 0 or huge values |
| **Unreachable** | No path exists from `s` to `v` | `INF` or `UNREACHABLE` |
| **Unbounded below by any finite value** | A negative-weight cycle lies on a route from `s` to `v`; extra loops decrease cost endlessly | `-INF` or `NEGATIVE_INFINITY` |
| **Representation-domain error** | Mathematical value exceeds numeric type capacity, or invalid input | Exception / wider numeric type, **never** report “unreachable” |

Examples:

- Edge `0→1` of weight **0**: `dist[1]=0`, **not** unreachable.
- No path from 0 to 2: `dist[2]=INF` in the sense of **unreachable status**, not a finite numeric value.
- Arc `0→1` of weight exactly `Long.MAX_VALUE`: vertex 1 is **reachable**, even though its distance coincides with a common sentinel in many codebases.
- A path to a negative cycle and from the cycle onward to `v`: no finite shortest distance exists for `v`; cost can be made arbitrarily small by repeating the cycle.
- Mathematical total cost `Long.MAX_VALUE + 10`: needs **`BigInteger`** or a numeric-domain error, never silent conversion to negative.

**`INF` is a logical concept**, not necessarily a specific integer. Choosing how `INF` is represented governs many boundary conditions in code.

## 2. Integer Overflow in Java

Important limits:

| Type | Bits | Range |
| --- | ---: | --- |
| `int` | 32 | −2,147,483,648 to 2,147,483,647 |
| `long` | 64 | −9,223,372,036,854,775,808 to 9,223,372,036,854,775,807 |
| `BigInteger` | Dynamic width | Integers limited only by memory, free of 64-bit bounds |

Java uses two's complement integer arithmetic with **wraparound** on ordinary `+`, `-`, `*` for `int` and `long`; it **does not automatically throw** on overflow in those expressions.

Example:

```java
int a = 2_000_000_000;
int b = 2_000_000_000;

System.out.println(a + b);          // -294967296 (overflowed)
System.out.println((long) a + b);   // 4000000000 (exact)
```

Two edges weighing 2 billion each sum to 4 billion. Stored in `int`, the negative result tricks Dijkstra's relaxation into thinking the new path is **shorter than every positive path**—a severe logic bug.

### 2.1. Cast to `long` Before Adding

```java
int w1 = 2_000_000_000;
int w2 = 2_000_000_000;

long correct = (long) w1 + w2;
```

However:

```java
long stillWrong = w1 + w2;
```

in the second snippet, `w1+w2` is evaluated **in `int` first**, overflows, and is then widened to `long`. Cast or use `long` **before computing** to prevent intermediate overflow.

**Rule:** The target variable's type does not retroactively change the arithmetic type of an already evaluated right-hand expression.

### 2.2. `long` Can Still Overflow

```java
long nearMax = Long.MAX_VALUE - 3;
long result = nearMax + 10; // wraparound, wrong mathematical value
```

Never deduce that `n≤100,000` guarantees path sums fit in `long`; you also need an **upper bound on each edge weight**. If a simple path has at most `n−1` edges, each nonnegative weight `≤W`, the simple upper bound on simple-path cost is:

```text
(n - 1) * W
```

The bound check multiplication itself must avoid overflow, using `BigInteger` or pre-multiplication checks. If `(n−1)×W≤Long.MAX_VALUE` and the algorithm only sums nonnegative simple-path segments, `long` is a sound choice.

In graphs with **negative weights or cycles**, bounding becomes subtler; never use the “simple path has at most `n−1` edges” bound to claim all **intermediate values** of an implementation fit in `long` when the algorithm can still inspect non-simple walks.

## 3. Three Designs for Distances and `INF`

### 3.1. Finite `INF` Sentinel

Many programs use:

```java
final long INF = Long.MAX_VALUE / 4;
long[] dist = new long[n];
Arrays.fill(dist, INF);
dist[source] = 0;
```

Pros: simple, minimal state, convenient when weight bounds are known.

Yet a contract is required:

> Every finite distance and every intermediate addition processed in the algorithm is proven **strictly less than `INF`** and within the numeric type's range.

If a real path costs `INF`, the expression:

```java
if (candidate < dist[v]) { ... }
```

cannot update `dist[v]` from `INF` to `candidate=INF`, so it **falsely reports unreachable**.

Using `Long.MAX_VALUE/4` merely to reduce addition-overflow risk **does not by itself prove all paths stay below that threshold**.

### 3.2. Using `Long.MAX_VALUE` as `INF`

```java
long INF = Long.MAX_VALUE;
```

Dual risks:

1. If a real distance **equals `Long.MAX_VALUE`**, it cannot be distinguished from “no path.”
2. With `dist[u]=INF`, `dist[u]+w` when `w>0` overflows and can turn negative.

Checking:

```java
if (dist[u] == INF) {
    continue;
}
```

prevents adding from an **unreachable vertex** under the sentinel contract, yet still **does not resolve** collisions with a finite distance equal to `INF`.

Thus, if using a sentinel, explicitly require **all valid distances strictly less than `INF`**. Without that assumption, use a separate state.

### 3.3. Separating `reachable` State from `long`

This is the safe choice when you want to **allow distances up to `Long.MAX_VALUE`**:

```java
boolean[] reachable = new boolean[n];
long[] dist = new long[n];

reachable[source] = true;
dist[source] = 0;

if (!reachable[v] || candidate < dist[v]) {
    reachable[v] = true;
    dist[v] = candidate;
}
```

When `reachable[v]=false`, the current number in `dist[v]` is **meaningless** and must never be compared as a real distance. When true, `dist[v]` is a `long`-representable distance, even `Long.MAX_VALUE`.

**Note:** Separating `reachable` prevents **sentinel collisions**, **not addition overflow**. When a new sum exceeds `long`, `Math.addExact`, `BigInteger`, or another checking contract is still required.

### 3.4. Using `OptionalLong`, `null`, or Dedicated Types

When states are few, `OptionalLong` or `Long[]` with `null` for unreachable works well. For graphs with many vertices, primitive arrays `boolean[] + long[]` usually save object allocations and are easier to control.

A result holding **`reachable` / `finite` / `negativeInfinity`** in separate fields clearly separates the three mathematical states. Never overload a single negative number to mean “unreachable,” “negative cycle,” and “negative edge” simultaneously.

## 4. Exact Addition and Policies When Exceeding `long`

Java provides:

```java
long candidate = Math.addExact(dist[u], weight);
```

If the mathematical sum cannot fit in `long`, `Math.addExact` throws `ArithmeticException` with a message such as `long overflow`.

Three common policies:

1. **Fail fast:** Stop and report that the problem exceeds the chosen numeric representation. Suitable when inputs must satisfy a concrete numeric contract, or silent wrong answers are unacceptable.
2. **`BigInteger`:** Store all distances as arbitrary-precision integers. Suitable when total costs can genuinely exceed `long` and exact answers are required.
3. **Proven saturation (clamping):** Use only when the problem defines a cap and proves all values `≥ cap` are equivalent for the objective. Never arbitrarily merge a finite distance with the unreachable state.

Example pre-addition check for two **nonnegative** numbers:

```java
if (a > Long.MAX_VALUE - b) {
    throw new ArithmeticException("long overflow");
}
long sum = a + b;
```

This assumes `a,b≥0`. With negative weights, the lower bound `Long.MIN_VALUE` must also be checked; `Math.addExact` is simpler and less error-prone.

### 4.1. What Does Fail-Fast Mean?

A `Math.addExact` Dijkstra implementation may throw when encountering **a huge candidate path**, even if another shortest path exists within `long`. Because the program is not designed to discard out-of-range candidates or use arbitrary precision, fail-fast is a **deliberate policy**: it refuses to return a plausible-looking wrong answer.

If the requirement is “return exact answers for any input with huge integer weights,” use `BigInteger` (or a representation proven to cover the range), rather than silently assuming throwing an exception constitutes a complete solution.

### 4.2. When Can an Oversized Candidate Path Be Skipped?

In **nonnegative-weight** Dijkstra, if the target already has a finite `long` distance smaller than a candidate exceeding `Long.MAX_VALUE`, that candidate cannot improve the target. In a separately proven implementation, overflow can be treated as a “non-improving candidate” when a finite target answer within `long` is **already known**.

However, if a vertex only has paths exceeding `long` while the problem requires representing real paths, silently dropping candidates and reporting unreachable is **wrong**. The policy must explicitly signal **unknown** due to overflow—never confuse it with no path.

## 5. Controlling `INF` Across Common Algorithms

### 5.1. Dijkstra

Dijkstra requires **nonnegative** edge weights so settling the vertex with the smallest tentative distance is valid.

Proper pattern with a bounded sentinel:

```java
if (dist[u] == INF) {
    continue; // never add from unreachable state
}

long cand = Math.addExact(dist[u], weight);
if (cand < dist[v]) {
    dist[v] = cand;
}
```

Pattern using `reachable + long`:

```java
if (!reachable[u]) {
    continue;
}

long cand = Math.addExact(dist[u], weight);
if (!reachable[v] || cand < dist[v]) {
    reachable[v] = true;
    dist[v] = cand;
}
```

With Java's `PriorityQueue`, **never compare two distances by subtracting and casting to `int`**:

```java
// WRONG: can overflow or invert ordering.
(a, b) -> (int) (a.distance() - b.distance())

// RIGHT: compare long values directly.
Comparator.comparingLong(State::distance)
```

A buggy comparator can pop a vertex with a huge distance before one with a small distance, breaking settled/finalized Dijkstra variants. When queues retain **stale entries**, verify the popped entry matches the current distance before relaxing.

**Negative arcs:** Never try to fix an erroneous Dijkstra by raising `INF` or switching `int` to `long`; with negative arcs, the algorithm's assumption itself is violated. Choose Bellman–Ford, Johnson, or an algorithm supporting negative weights.

### 5.2. Bellman–Ford

Bellman–Ford supports negative weights and detects **negative cycles reachable from the source**. With a sentinel:

```java
for (Edge e : edges) {
    if (dist[e.from] == INF) {
        continue;
    }

    long cand = Math.addExact(
            dist[e.from], e.weight);
    if (cand < dist[e.to]) {
        dist[e.to] = cand;
    }
}
```

**Prominent bug:** Omitting `dist[from] != INF`, then adding `INF` to a negative-weight edge, e.g., `INF−5`. That number is smaller than `INF` and assigns a fake finite distance to an **unreachable** vertex.

After up to `n−1` relaxation passes, run one extra pass to find edges that can still lower distances from a reachable vertex. That indicates a **negative cycle reachable from the source**. Vertices reachable **from those affected vertices** also have shortest distances unbounded below (`−∞`).

Never mark all vertices in the graph `−∞` merely because a negative cycle exists somewhere. If a negative cycle is **unreachable from the source**, it does not affect that single-source query. If a cycle is reachable yet cannot reach target `t`, it does not make `dist[s→t]` equal `−∞`.

**`Math.addExact` in Bellman–Ford:** Since weights can be negative, addition can overflow at both ends of `long`; fail-fast or `BigInteger` must be chosen explicitly.

### 5.3. Floyd–Warshall

Floyd–Warshall computes **all-pairs** shortest paths using:

```text
dist[i][j] =
    min(dist[i][j], dist[i][k] + dist[k][j])
```

**Mandatory** guard before adding:

```text
pair (i,k) must be reachable
AND
pair (k,j) must be reachable.
```

Pattern with `INF` sentinel:

```java
if (dist[i][k] != INF && dist[k][j] != INF) {
    long cand = Math.addExact(
            dist[i][k], dist[k][j]);

    if (cand < dist[i][j]) {
        dist[i][j] = cand;
    }
}
```

In graphs with negative weights, omitting the guard lets `INF + (-7)` become smaller than `INF` and invents a **nonexistent** path. With large positive weights, `INF + w` overflows. The guard is a logical requirement, **not merely an overflow trick**.

Floyd–Warshall can use `boolean[][] reachable` and `long[][] dist` to avoid sentinel collisions, as shown in the Java program below.

**Negative cycles:** If `dist[v][v] < 0` afterward, the graph has a negative cycle. Yet that **does not mean every pair `(i,j)` has distance `−∞`**. A pair `(i,j)` is affected if there exists a vertex `k` on a negative cycle such that `i` reaches `k` and `k` reaches `j`. Then one can repeat the negative cycle to reduce cost arbitrarily.

To return exact per-pair distances on graphs with negative cycles, **mark affected pairs separately**; the raw final `dist` table is not a valid finite answer for those pairs.

## 6. Notes on Negative Weights and Negative Cycles

| Algorithm | Negative Edges? | Negative Cycles? | Arithmetic Notes |
| --- | --- | --- | --- |
| **BFS** | Only directly for uniform edge weight, typically 1 | Not modeled under arbitrary weights | Edge-count distance; layer counts fit in `int`/`long` |
| **0–1 BFS** | Only weights **0 or 1** | No negative edges | Distinguish weight-0 edge from absent edge |
| **Dijkstra** | **No** under standard assumptions | Cannot exist if all weights nonnegative | Weights and sums must fit numeric range |
| **Bellman–Ford** | **Yes** | Detects reachable negative cycles and propagates impact | Guard unreachable, check overflow in both directions |
| **Floyd–Warshall** | **Yes** | Detects via negative diagonal; per-pair impact | Guard both halves before adding, never mix `INF` with numbers |

**Do not confuse zero-weight cycles with negative cycles.** A cycle totaling 0 can create many paths/walks of equal cost, yet does not drive distances to `−∞`. Dijkstra still handles weight-0 edges when no negative edges exist.

## 7. Floating-Point Precision Errors with `double` Weights

Weights are not always integers. Time, length, probability, or geometric data can be represented with `double`. Java's `double` typically follows IEEE 754 with 53 bits of significand precision, so many finite decimal fractions like `0.1` **cannot be represented exactly in binary**.

Example:

```java
double via = 0.1 + 0.2;
double direct = 0.3;

System.out.println(via);              // 0.30000000000000004
System.out.println(via == direct);     // false
```

Two paths with **mathematically equal decimal costs** can be ordered differently by `double` due to rounding.

### 7.1. When Is `double` Appropriate?

- When the problem **allows tolerance**, inputs are inherently approximate real numbers, and finite significant digits suffice.
- When weight/sum magnitudes are controlled and unwanted `NaN`/`Infinity` cannot occur.
- When correctness is defined under an **approximation model** or an error threshold specified by the problem.

Do not use `double` for **exact** currency totals, counts, huge integers, or distinguishing paths differing by one unit above `2^53`.

Integer example:

```text
9007199254740993 = 2^53 + 1

Converting to double:
9007199254740992  (lost 1 unit)
```

Around that magnitude, `double` steps exceed 1; two distinct integer sums round to the exact same `double` value.

### 7.2. Never Use Arbitrary “EPS” Inside `PriorityQueue`

An approximate comparison trick:

```text
a is close to b if:
abs(a-b) <= absTol + relTol * max(abs(a),abs(b))
```

can be useful when **evaluating numerical results** under a well-defined tolerance. However, “approximately equal” is generally **not transitive**:

```text
a ≈ b, b ≈ c
does not imply a ≈ c.
```

Comparators for `PriorityQueue`/`TreeMap` must satisfy Java's ordering contract. **Never arbitrarily return 0 in a comparator when `|a−b|≤EPS`**, as it violates transitivity and corrupts data-structure invariants.

For a `PriorityQueue` holding finite `double` distances, use:

```java
Comparator.comparingDouble(State::distance)
```

for deterministic ordering on `double` representations, with secondary tie-breaking if needed. If the problem demands exact mathematical cost comparisons, **changing the comparator alone is never enough**: choose an exact weight representation (scaled integer, `BigDecimal`, rationals, etc.).

### 7.3. Checking Non-Finite Values

Java offers:

```java
Double.isFinite(weight)
Double.isNaN(weight)
Double.POSITIVE_INFINITY
Double.NEGATIVE_INFINITY
```

If accepting `double` weights, **reject `NaN`**, verify `Double.isFinite(weight)` if inputs must be finite, and check that **new sums** remain finite after addition. Two huge finite numbers can still add up to `+Infinity`.

**`NaN` is especially treacherous:** `NaN < x`, `NaN > x`, and `NaN == x` all evaluate to `false`, causing relaxation branches to silently skip even after data is corrupted.

With negative edges stored as `double`, Dijkstra remains invalid by algorithmic assumption; that hazard is **independent** of floating-point rounding.

### 7.4. `±0.0` and Comparisons

`double` has `+0.0` and `-0.0`. `==` considers them equal, while `Double.compare(-0.0,+0.0)` distinguishes their ordering. If application cost semantics treat both as zero, normalize zero weights upon reading inputs. Never let zero's sign bit accidentally sway an algorithm expecting standard real-number ordering.

## 8. When Decimal Exactness Is Required: `BigDecimal` and Scaled Integers

If weights represent money with exactly two decimal places, a common option is scaling to **integer minor units**:

```text
12.34 units -> 1234 minor units
0.05 units  -> 5 minor units
```

Then algorithms use exact `long` or `BigInteger`, avoiding `double` addition. However, **convert from decimal inputs accurately**, never multiplying a rounded `double` and casting to `long`.

In Java:

```java
BigDecimal a = new BigDecimal("0.1");
BigDecimal b = new BigDecimal("0.2");
BigDecimal sum = a.add(b);

System.out.println(sum.toPlainString()); // 0.3
```

Using the original decimal string for `new BigDecimal("...")` preserves exact decimal meaning. `new BigDecimal(0.1)` represents the **exact binary value of `double` 0.1**, which is not decimal 0.1. `BigDecimal.valueOf(0.1)` is generally preferable over the `double` constructor, yet when raw input strings exist, parsing from strings is clearest.

### 8.1. `equals` Differs from `compareTo` in `BigDecimal`

```java
new BigDecimal("0.30")
    .equals(new BigDecimal("0.3"))      // false

new BigDecimal("0.30")
    .compareTo(new BigDecimal("0.3"))   // 0
```

`equals` considers **scale** too; `compareTo` compares numeric value. In path algorithms using `BigDecimal` to compare costs, use `compareTo`. If normalizing scale for currency, define rounding and scale rules explicitly before running the algorithm.

### 8.2. `BigDecimal` Does Not Solve Everything Automatically

`BigDecimal` preserves exact addition of accurately entered finite decimals, yet if division, square roots, or transcendental functions enter, **`MathContext`, precision, and rounding modes** become necessary. Addition/multiplication without a `MathContext` is exact on represented decimals, though time and memory grow.

For geometric distances computed via square roots, converting an **already rounded** `double` into `BigDecimal` cannot recover lost precision.

**Lesson:** Choose the representation **at the data source**, before precision loss or overflow happens.

## 9. Designing an Arithmetic Contract Before Coding

Before choosing `int`, `long`, `double`, or `BigInteger`, answer:

1. **What range do individual edge weights have?** Negative possible? Zero allowed? Integer or decimal?
2. **How many vertices/edges?** Maximum edges on a simple path or evaluated sum?
3. **Can the input be disconnected?** Must have a separate unreachable state.
4. **Can negative cycles exist?** If so, distinguish `−∞` from unreachable.
5. **Can intermediate sums exceed `long`?** If so, require `BigInteger` or a documented fail-fast policy.
6. **What precision is required?** Exact answers or tolerance-based comparisons?
7. **Is path reconstruction needed?** If so, `parent` must stay synchronized with valid distance updates.
8. **How are outputs formatted?** Separate `INF`, `-INF`, finite, and overflow—never lump them into negative numbers.
9. **Are any additions computed before checking reachability?** If so, fix the order.
10. **What numeric types are used in comparators/intermediates?** Avoid subtracting large numbers to compare order or adding in `int` before widening to `long`.

### Sample Contract for `long` Dijkstra

> Directed graph with nonnegative `long` edge weights, `n≥1`. Unreachable vertices are tracked by a separate boolean. All distance additions use `Math.addExact`. If a candidate path exceeds `long` range, the program throws `ArithmeticException` and does not claim to have solved the instance. To support sums larger than `long`, use the `BigInteger` Dijkstra version.

This is a **clear, testable, unambiguous** contract. It is far stronger than writing `INF=1e18` without stating input limits.

## 10. Complete Java 17+ Program

The program demonstrates four scenarios:

- **`long` Dijkstra without an `INF` sentinel:** Stores `reachable[]` and `dist[]` separately, updates via `Math.addExact`, and uses a `PriorityQueue` with a safe comparator. Can accurately represent a path costing `Long.MAX_VALUE`.
- **`BigInteger` Dijkstra:** Uses `BigInteger[]`, where `null` means unreachable. Accurately computes sums exceeding `long` range.
- **`long` Bellman–Ford:** Supports negative weights, distinguishes unreachable from **`−∞`** vertices caused by reachable negative cycles. Detects edges still relaxable after `n−1` rounds and propagates impact along outgoing arcs.
- **`long` Floyd–Warshall:** Uses separate `reachable[i][j]`, adds only reached distances, and checks negative cycles via the diagonal. Values at pairs affected by negative cycles must not be treated as final finite distances.

All `long` variants adopt a **fail-fast policy when `Math.addExact` detects overflow**. For problems needing exact integer answers beyond `long`, the `BigInteger` version directly solves the nonnegative Dijkstra case.

### Input Format and Validation

- Vertices numbered `0..n−1`. Single-source functions require `n≥1` and valid `source`.
- `Edge(from,to,weight)` represents a **real arc**, even when `weight=0`. Never use `-1` as a sentinel because **Bellman–Ford/Floyd–Warshall can have valid `-1` edges**.
- Edge lists may contain parallel arcs or self-loops; algorithms operate per directed semantics.
- Dijkstra rejects negative weights. Bellman–Ford and Floyd–Warshall accept negative `long` weights.
- In Floyd–Warshall, with parallel arcs `u→v`, pick the **smallest** weight as the direct distance.
- Bellman–Ford results carry a separate `negativeInfinity[]` array; never use `Long.MIN_VALUE` as a sentinel since it can also be a valid finite value.
- For `n=0`, Floyd–Warshall returns an empty table with no negative cycle; single-source algorithms reject because no valid `source` exists.

Save as **`ShortestPathNumericSafetyDemo.java`**:

```java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.PriorityQueue;
import java.util.StringJoiner;

public class ShortestPathNumericSafetyDemo {
    record Edge(int from, int to, long weight) {}
    record BigEdge(int from, int to, BigInteger weight) {}

    record LongState(int vertex, long distance) {}
    record BigState(int vertex, BigInteger distance) {}

    record LongPaths(
            boolean[] reached, long[] distance, int[] parent) {}

    record BigPaths(BigInteger[] distance) {}

    record BellmanResult(
            boolean[] reached, long[] distance,
            boolean[] negativeInfinity) {}

    record FloydResult(
            boolean[][] reached, long[][] distance,
            boolean negativeCycle) {}

    private static void checkSource(int n, int source) {
        if (n <= 0) {
            throw new IllegalArgumentException(
                    "vertexCount must be positive");
        }
        if (source < 0 || source >= n) {
            throw new IllegalArgumentException(
                    "source out of range");
        }
    }

    private static void checkEdges(
            int n, List<Edge> edges, boolean allowNegative) {
        Objects.requireNonNull(edges, "edges must not be null");
        for (Edge e : edges) {
            Objects.requireNonNull(e, "edge must not be null");
            if (e.from() < 0 || e.from() >= n
                    || e.to() < 0 || e.to() >= n) {
                throw new IllegalArgumentException(
                        "vertex index out of range");
            }
            if (!allowNegative && e.weight() < 0) {
                throw new IllegalArgumentException(
                        "negative edge not allowed in Dijkstra");
            }
        }
    }

    private static List<List<Edge>> adjacency(
            int n, List<Edge> edges) {
        List<List<Edge>> out = new ArrayList<>();
        for (int v = 0; v < n; v++) {
            out.add(new ArrayList<>());
        }
        for (Edge e : edges) {
            out.get(e.from()).add(e);
        }
        return out;
    }

    // Do not use Long.MAX_VALUE as INF.
    // reached[v] distinguishes 0/MAX_VALUE from unreachable.
    static LongPaths dijkstraLong(
            int n, List<Edge> edges, int source) {
        checkSource(n, source);
        checkEdges(n, edges, false);

        List<List<Edge>> out = adjacency(n, edges);
        boolean[] reached = new boolean[n];
        long[] dist = new long[n];
        int[] parent = new int[n];
        Arrays.fill(parent, -1);

        PriorityQueue<LongState> pq =
                new PriorityQueue<>(
                        Comparator.comparingLong(
                                LongState::distance)
                                .thenComparingInt(
                                        LongState::vertex));

        reached[source] = true;
        dist[source] = 0;
        pq.add(new LongState(source, 0));

        while (!pq.isEmpty()) {
            LongState state = pq.remove();
            int u = state.vertex();

            // Skip stale record when distance has improved.
            if (!reached[u]
                    || state.distance() != dist[u]) {
                continue;
            }

            for (Edge e : out.get(u)) {
                int v = e.to();
                long cand = Math.addExact(
                        dist[u], e.weight());

                if (!reached[v] || cand < dist[v]) {
                    reached[v] = true;
                    dist[v] = cand;
                    parent[v] = u;
                    pq.add(new LongState(v, cand));
                }
            }
        }
        return new LongPaths(reached, dist, parent);
    }

    // Return path from source to target via parent;
    // [] if unreachable. Source's parent is -1.
    static int[] reconstructPath(
            LongPaths paths, int target) {
        if (target < 0
                || target >= paths.reached().length) {
            throw new IllegalArgumentException(
                    "target out of range");
        }
        if (!paths.reached()[target]) {
            return new int[0];
        }

        int n = paths.parent().length;
        int[] reverse = new int[n];
        int length = 0;

        for (int at = target; at != -1;
                at = paths.parent()[at]) {
            if (length == n) {
                throw new AssertionError(
                        "cycle in parent pointers");
            }
            reverse[length++] = at;
        }

        int[] result = new int[length];
        for (int i = 0; i < length; i++) {
            result[i] = reverse[length - 1 - i];
        }
        return result;
    }

    static BigPaths dijkstraBig(
            int n, List<BigEdge> edges, int source) {
        checkSource(n, source);
        Objects.requireNonNull(edges, "edges must not be null");

        List<List<BigEdge>> out = new ArrayList<>();
        for (int v = 0; v < n; v++) {
            out.add(new ArrayList<>());
        }
        for (BigEdge e : edges) {
            Objects.requireNonNull(e, "edge must not be null");
            Objects.requireNonNull(
                    e.weight(), "weight must not be null");
            if (e.from() < 0 || e.from() >= n
                    || e.to() < 0 || e.to() >= n) {
                throw new IllegalArgumentException(
                        "vertex index out of range");
            }
            if (e.weight().signum() < 0) {
                throw new IllegalArgumentException(
                        "negative edge not allowed in Dijkstra");
            }
            out.get(e.from()).add(e);
        }

        // null = unreachable; never collides with any concrete number.
        BigInteger[] dist = new BigInteger[n];
        PriorityQueue<BigState> pq = new PriorityQueue<>(
                (a, b) -> {
                    int cmp = a.distance().compareTo(
                            b.distance());
                    return cmp != 0
                            ? cmp
                            : Integer.compare(
                                    a.vertex(), b.vertex());
                });

        dist[source] = BigInteger.ZERO;
        pq.add(new BigState(source, BigInteger.ZERO));

        while (!pq.isEmpty()) {
            BigState state = pq.remove();
            int u = state.vertex();

            if (dist[u] == null
                    || !state.distance().equals(dist[u])) {
                continue;
            }
            for (BigEdge e : out.get(u)) {
                BigInteger cand =
                        dist[u].add(e.weight());
                int v = e.to();

                if (dist[v] == null
                        || cand.compareTo(dist[v]) < 0) {
                    dist[v] = cand;
                    pq.add(new BigState(v, cand));
                }
            }
        }
        return new BigPaths(dist);
    }

    // Negative edges allowed, yet Math.addExact will
    // throw if any sum exceeds long range.
    static BellmanResult bellmanFord(
            int n, List<Edge> edges, int source) {
        checkSource(n, source);
        checkEdges(n, edges, true);

        boolean[] reached = new boolean[n];
        long[] dist = new long[n];
        reached[source] = true;
        dist[source] = 0;

        for (int pass = 1; pass < n; pass++) {
            boolean changed = false;

            for (Edge e : edges) {
                if (!reached[e.from()]) {
                    continue;
                }

                long cand = Math.addExact(
                        dist[e.from()], e.weight());

                if (!reached[e.to()]
                        || cand < dist[e.to()]) {
                    reached[e.to()] = true;
                    dist[e.to()] = cand;
                    changed = true;
                }
            }

            if (!changed) {
                break;
            }
        }

        List<List<Edge>> out = adjacency(n, edges);
        boolean[] negativeInfinity = new boolean[n];
        ArrayDeque<Integer> q = new ArrayDeque<>();

        // Edges still decreasing after n-1 passes:
        // edge destination is affected by negative cycle.
        for (Edge e : edges) {
            if (!reached[e.from()]) {
                continue;
            }

            long cand = Math.addExact(
                    dist[e.from()], e.weight());
            if ((!reached[e.to()]
                    || cand < dist[e.to()])
                    && !negativeInfinity[e.to()]) {
                negativeInfinity[e.to()] = true;
                q.addLast(e.to());
            }
        }

        // All vertices reachable from a negative cycle
        // also have distances unbounded below.
        while (!q.isEmpty()) {
            int u = q.removeFirst();
            for (Edge e : out.get(u)) {
                int v = e.to();
                if (!negativeInfinity[v]) {
                    negativeInfinity[v] = true;
                    q.addLast(v);
                }
            }
        }

        return new BellmanResult(
                reached, dist, negativeInfinity);
    }

    // Do not use numeric INF sentinel: reached[i][j]
    // is stored independently of dist[i][j].
    static FloydResult floydWarshall(
            int n, List<Edge> edges) {
        if (n < 0) {
            throw new IllegalArgumentException(
                    "vertexCount must be nonnegative");
        }
        checkEdges(n, edges, true);

        boolean[][] reached = new boolean[n][n];
        long[][] dist = new long[n][n];

        for (int i = 0; i < n; i++) {
            reached[i][i] = true;
            dist[i][i] = 0;
        }
        for (Edge e : edges) {
            int u = e.from();
            int v = e.to();

            if (!reached[u][v]
                    || e.weight() < dist[u][v]) {
                reached[u][v] = true;
                dist[u][v] = e.weight();
            }
        }

        for (int k = 0; k < n; k++) {
            for (int i = 0; i < n; i++) {
                if (!reached[i][k]) {
                    continue;
                }
                for (int j = 0; j < n; j++) {
                    if (!reached[k][j]) {
                        continue;
                    }

                    long cand = Math.addExact(
                            dist[i][k], dist[k][j]);

                    if (!reached[i][j]
                            || cand < dist[i][j]) {
                        reached[i][j] = true;
                        dist[i][j] = cand;
                    }
                }
            }
        }

        boolean negativeCycle = false;
        for (int v = 0; v < n; v++) {
            if (dist[v][v] < 0) {
                negativeCycle = true;
            }
        }
        return new FloydResult(
                reached, dist, negativeCycle);
    }

    private static String formatLong(LongPaths r) {
        StringJoiner sj = new StringJoiner(", ", "[", "]");
        for (int v = 0; v < r.distance().length; v++) {
            sj.add(r.reached()[v]
                    ? Long.toString(r.distance()[v])
                    : "INF");
        }
        return sj.toString();
    }

    private static String formatBig(BigPaths r) {
        StringJoiner sj = new StringJoiner(", ", "[", "]");
        for (BigInteger d : r.distance()) {
            sj.add(d == null ? "INF" : d.toString());
        }
        return sj.toString();
    }

    private static String formatBellman(
            BellmanResult r) {
        StringJoiner sj = new StringJoiner(", ", "[", "]");

        for (int v = 0; v < r.distance().length; v++) {
            if (r.negativeInfinity()[v]) {
                sj.add("-INF");
            } else if (!r.reached()[v]) {
                sj.add("INF");
            } else {
                sj.add(Long.toString(r.distance()[v]));
            }
        }
        return sj.toString();
    }

    private static String formatFloydRow(
            FloydResult r, int source) {
        StringJoiner sj = new StringJoiner(", ", "[", "]");
        for (int v = 0; v < r.distance().length; v++) {
            sj.add(r.reached()[source][v]
                    ? Long.toString(r.distance()[source][v])
                    : "INF");
        }
        return sj.toString();
    }

    public static void main(String[] args) {
        int a = 2_000_000_000;
        int b = 2_000_000_000;
        System.out.println("int wrap: " + (a + b));
        System.out.println(
                "long exact: " + ((long) a + b));

        List<Edge> large = List.of(
                new Edge(0, 1, 2_000_000_000L),
                new Edge(1, 2, 2_000_000_000L),
                new Edge(0, 2, 5_000_000_000L),
                new Edge(2, 3, 7L),
                new Edge(1, 3, 3_000_000_000L),
                new Edge(0, 3, 9_000_000_000L),
                new Edge(3, 4, 0L),
                new Edge(0, 4, 8_000_000_000L));

        LongPaths d = dijkstraLong(6, large, 0);
        System.out.println(
                "Dijkstra long: " + formatLong(d));
        System.out.println(
                "Path to 4: " + Arrays.toString(
                        reconstructPath(d, 4)));

        LongPaths maxPath = dijkstraLong(3, List.of(
                new Edge(0, 1, Long.MAX_VALUE),
                new Edge(1, 2, 0L)), 0);
        System.out.println(
                "Long.MAX_VALUE reachable: "
                        + formatLong(maxPath));

        LongPaths zero = dijkstraLong(3, List.of(
                new Edge(0, 1, 0),
                new Edge(1, 2, 0),
                new Edge(0, 2, 4)), 0);
        System.out.println(
                "Zero edges: " + formatLong(zero));

        LongPaths absent = dijkstraLong(3,
                List.of(new Edge(1, 2, 5)), 0);
        System.out.println(
                "Unreachable: " + formatLong(absent));

        BigInteger max =
                new BigInteger("9223372036854775807");
        BigPaths huge = dijkstraBig(3, List.of(
                new BigEdge(0, 1, max),
                new BigEdge(1, 2, BigInteger.TEN)), 0);
        System.out.println(
                "BigInteger path: " + formatBig(huge));

        BellmanResult negativeEdge = bellmanFord(4,
                List.of(
                        new Edge(0, 1, 4),
                        new Edge(0, 2, 5),
                        new Edge(1, 2, -3),
                        new Edge(2, 3, 2)), 0);
        System.out.println(
                "Bellman-Ford: " + formatBellman(negativeEdge));

        BellmanResult negativeCycle = bellmanFord(5,
                List.of(
                        new Edge(0, 1, 1),
                        new Edge(1, 2, -3),
                        new Edge(2, 1, 1),
                        new Edge(2, 3, 2)), 0);
        System.out.println(
                "Bellman-Ford negative cycle: "
                        + formatBellman(negativeCycle));

        FloydResult fw = floydWarshall(4, List.of(
                new Edge(0, 1, 7),
                new Edge(1, 2, -5),
                new Edge(0, 2, 10),
                new Edge(2, 3, 3),
                new Edge(3, 1, 4)));
        System.out.println(
                "Floyd row 0: " + formatFloydRow(fw, 0)
                        + ", negativeCycle="
                        + fw.negativeCycle());

        FloydResult badCycle = floydWarshall(2,
                List.of(
                        new Edge(0, 1, -2),
                        new Edge(1, 0, 1)));
        System.out.println(
                "Floyd negative cycle: "
                        + badCycle.negativeCycle());

        try {
            dijkstraLong(3, List.of(
                    new Edge(0, 1, Long.MAX_VALUE - 3),
                    new Edge(1, 2, 10)), 0);
        } catch (ArithmeticException ex) {
            System.out.println(
                    "Long overflow detected: "
                            + ex.getMessage());
        }

        try {
            dijkstraLong(2,
                    List.of(new Edge(0, 1, -1)), 0);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                    "Negative edge rejected: "
                            + ex.getMessage());
        }

        double via = 0.1 + 0.2;
        double direct = 0.3;
        System.out.println(
                "Double: " + via + " == " + direct
                        + " -> " + (via == direct));

        BigDecimal decimalSum =
                new BigDecimal("0.1").add(
                        new BigDecimal("0.2"));
        System.out.println(
                "BigDecimal: "
                        + decimalSum.toPlainString()
                        + ", compareTo(0.3)="
                        + decimalSum.compareTo(
                                new BigDecimal("0.3")));

        BigDecimal x = new BigDecimal("0.30");
        BigDecimal y = new BigDecimal("0.3");
        System.out.println(
                "Scale: equals=" + x.equals(y)
                        + ", compareTo=" + x.compareTo(y));

        long exact = 9_007_199_254_740_993L;
        long rounded = (long) (double) exact;
        System.out.println(
                "Double lost integer: " + rounded
                        + " vs " + exact);
    }
}
```

Compile with JDK 17 or later:

```bash
javac ShortestPathNumericSafetyDemo.java
java ShortestPathNumericSafetyDemo
```

**Exact expected stdout:**

```text
int wrap: -294967296
long exact: 4000000000
Dijkstra long: [0, 2000000000, 4000000000, 4000000007, 4000000007, INF]
Path to 4: [0, 1, 2, 3, 4]
Long.MAX_VALUE reachable: [0, 9223372036854775807, 9223372036854775807]
Zero edges: [0, 0, 0]
Unreachable: [0, INF, INF]
BigInteger path: [0, 9223372036854775807, 9223372036854775817]
Bellman-Ford: [0, 4, 1, 3]
Bellman-Ford negative cycle: [0, -INF, -INF, -INF, INF]
Floyd row 0: [0, 7, 2, 5], negativeCycle=false
Floyd negative cycle: true
Long overflow detected: long overflow
Negative edge rejected: negative edge not allowed in Dijkstra
Double: 0.30000000000000004 == 0.3 -> false
BigDecimal: 0.3, compareTo(0.3)=0
Scale: equals=false, compareTo=0
Double lost integer: 9007199254740992 vs 9007199254740993
```

### 10.1. Understanding Each Case in Stdout

**int wrap / long exact:** 2 billion + 2 billion exceeds `int` range. The negative wraparound value is an arithmetic bug, not evidence of negative edges.

**Dijkstra long:** Two 2-billion arcs chained yield distance 4 billion to vertex 2. The best path to 3 goes through 2 costing 4,000,000,007; to vertex 4 adds a weight-0 edge so cost remains identical. Vertex 5 is unreachable.

**`Long.MAX_VALUE` reachable:** Arc `0→1` weighs `Long.MAX_VALUE`, arc `1→2` weighs 0. Both 1 and 2 are **reachable**, with exact distance `Long.MAX_VALUE`. Using that number as an `INF` sentinel without a separate `reachable` flag loses this information.

**Zero edges:** Weight-0 edges are still real edges. Shortest path `0→1→2` costs 0, not unreachable.

**Unreachable:** Graph has only arc `1→2`; starting at 0 cannot reach 1 or 2. This outcome differs completely from a cost-0 path.

**`BigInteger` path:** Sum `Long.MAX_VALUE+10=9223372036854775817` exceeds `long` yet is computed accurately by `BigInteger`.

**Bellman–Ford:** Edge `1→2` of weight `−3` is valid; path `0→1→2` costs 1, continuing to 3 costs 3. Dijkstra must not be used for this negative-edge model.

**Bellman–Ford negative cycle:** Cycle `1→2→1` totals `−2`, reachable from 0. From the cycle, 3 is reachable, so vertices 1, 2, 3 have distance **`−∞`**. Vertex 4 is completely unreachable so it has status **`INF`**, not `−INF`. Source 0 retains distance 0 because no arc leads back to 0 from the negative cycle.

**Floyd row 0:** Negative edges still yield finite results when no negative cycle exists. Path `0→1→2` totals `7−5=2`, continuing to 3 totals 5. Cycle `1→2→3→1` costs 2, nonnegative.

**Floyd negative cycle:** Two arcs `0→1` weight `−2` and `1→0` weight 1 form a cycle summing to `−1`. The negative-cycle flag is raised; affected `dist` cells must not be treated as final finite distances.

**Overflow:** `Long.MAX_VALUE−3` plus 10 exceeds `long` range; `Math.addExact` throws. The program produces no fake negative number.

**Negative edge rejected:** Dijkstra rejects negative edges during input validation instead of trying to run and returning an unguaranteed result.

**Double:** `0.1+0.2` does not equal `0.3` in `double` representation. `BigDecimal` built from strings preserves exact decimal addition. Two `BigDecimal`s `0.30` and `0.3` are equal in **numeric value**, yet `equals` returns `false` because their scales differ.

**Double lost integer:** Integer `2^53+1` converted to `double` rounds to `2^53`, showing why `double` must not replace `long` integers when unit precision is required.

### 10.2. Why Does Dijkstra Use `parent` Yet Bellman–Ford Does Not Print Paths?

Dijkstra with nonnegative edges and no negative cycles can record `parent[v]=u` whenever a strictly smaller distance is found. On strictly smaller updates, resulting parent links come from valid paths; with a proper search structure, one can trace back to `source`.

In Bellman–Ford, if a negative cycle affects vertex `v`, **no finite shortest path exists to reconstruct**. Therefore the example prioritizes returning `negativeInfinity` status without promising a shortest `parent` path for `v`. For unaffected finite vertices, `parent` backtracking can be added under Bellman–Ford's update rule when needed.

### 10.3. Floyd–Warshall with Negative Cycles Demands Extra Care

The Java snippet returns a global `negativeCycle` flag. When true, **never print the table as a valid all-pairs finite shortest-distance matrix**. Each pair `(i,j)` must be classified by whether it can reach a negative cycle and exit it to reach `j`. Those pairs must be marked **`−INF`** in a separate logical layer.

This Floyd implementation illustrates **overflow protection and sentinel safety**, along with negative-cycle detection. It does not implement per-pair `−INF` marking itself; this is a stated boundary, not a hidden assumption.

### 10.4. Where Can Overflow Occur Before Finding the Solution?

If Dijkstra probes an overly large candidate path during execution, `Math.addExact` can throw even when another vertex's optimal path still fits in `long`. This is **intentional** under the fail-fast policy. The `BigInteger` version is provided when inputs cannot safely guarantee all evaluated sums fit in `long`.

If a problem demands maximum speed with known small weights, using `long` with input-range checks can be faster than `BigInteger`; do not switch entire programs to `BigInteger` blindly.

## 11. Systematic Overflow and `INF` Testing

### 11.1. An Edgeless Graph

Create `n=3`, `source=0`, empty edges. Result:

```text
[0, INF, INF]
```

If an algorithm returns 0 for 1 or 2, it may have confused a numeric array's default value with an actual distance.

### 11.2. Zero-Weight Edges

```text
0 --0--> 1 --0--> 2
```

Result `[0,0,0]`. Code checking `weight>0` to detect edge existence will wrongly drop 0-arcs.

### 11.3. Distance Equal to Sentinel

Create arc `0→1` of weight `Long.MAX_VALUE`. Systems checking only `dist[v]==Long.MAX_VALUE` for unreachable cannot tell the two cases apart; a `reachable[]` design answers accurately.

### 11.4. Sum Exceeding `int` Yet Within `long`

Two consecutive 2-billion edges. Result 4 billion. Verify operands widen to `long` **before addition**.

### 11.5. Sum Exceeding `long`

Arc `0→1` weight `Long.MAX_VALUE−3`; `1→2` weight 10. The fail-fast `long` policy must throw `ArithmeticException`; the `BigInteger` version must return the exact value if inputs are represented in `BigInteger`.

### 11.6. Negative Edges Without Negative Cycles

```text
0->1 = 4
0->2 = 5
1->2 = -3
2->3 = 2
```

Bellman–Ford returns `[0,4,1,3]`. Dijkstra must reject the input due to negative edges.

### 11.7. Reachable vs Unreachable Negative Cycles

If a negative cycle is reachable from `s` and `v` is reachable from the cycle, the distance to `v` is `−∞`. If a cycle sits in a component completely unreachable from `s`, it does not affect distances from `s`.

Case to distinguish:

```text
0 -> 1, weight 2

2 -> 3, weight -5
3 -> 2, weight 1
```

From `s=0`, the negative cycle between 2 and 3 is **unreachable**. `dist[0]=0`, `dist[1]=2`, `dist[2]=INF`, `dist[3]=INF`; no vertex is `−INF` in that single-source problem.

### 11.8. Testing Floating-Point and Comparator Ordering

Verify `0.1+0.2` differs from `0.3` in `double`. Also verify comparators use `Long.compare`/`Double.compare`, **never** subtract distances and cast to `int`, and never use approximate `EPS` equality as a heap comparator.

### 11.9. Comparing Against Exact Oracles

For small graphs with integer weights, use:

- **`BigInteger` Bellman–Ford** or brute-force simple paths on graphs without negative cycles as an oracle for large sums.
- For nonnegative Dijkstra and small `n`, compare against `BigInteger` Floyd–Warshall or a slower exact algorithm.
- For Floyd–Warshall with negative cycles, test negative-diagonal detection and per-pair impact, rather than checking just a few arbitrary cells.

If the `long` version throws `ArithmeticException` while the `BigInteger` version returns a result, that demonstrates **numeric-domain limits**, not a graph-algorithm bug.

## 12. Common Mistakes and Fixes

1. **Using `int` to sum multiple large weights.** Widen to `long` before adding or use `BigInteger`.
2. **Thinking declaring the target variable `long` suffices.** The right-hand side may have added in `int` and overflowed before assignment.
3. **Claiming `long` cannot overflow.** `long` still has bounds around `±9.22×10^18`.
4. **Using `Long.MAX_VALUE` as `INF` without bounding real path values.** Can misclassify a path costing exact `Long.MAX_VALUE`.
5. **Using `Long.MAX_VALUE/4` without proving distances stay below `INF`.** Even a lower threshold can collide with valid paths.
6. **Adding `INF` to a weight before checking unreachable.** Check reachability before adding.
7. **Using `Math.min(INF, candidate)` after `candidate` already overflowed.** A `min` cannot repair an already corrupted addition.
8. **Assuming `Math.addExact` falls back to `BigInteger`.** It only **throws an exception**; it does not auto-promote types.
9. **Catching `ArithmeticException` and printing `INF`.** Overflow does not mean no path exists.
10. **Folding `reachable` and `negativeInfinity` into one negative sentinel.** Those two states have distinct meanings.
11. **Marking all vertices `−INF` when a negative cycle exists anywhere.** Only vertices affected by a reachable negative cycle are `−∞`.
12. **Treating a 0-cycle as a negative cycle.** Cost cannot drop unboundedly by repeating a 0-sum cycle.
13. **Using Dijkstra on negative edges.** Algorithmic assumption failure, not an `INF` bug.
14. **Thinking Dijkstra must reject weight-0 edges.** 0-edges are valid and common.
15. **Using `-1` to represent “no edge” when `-1`-weight edges are allowed.** Separate edge existence from weight.
16. **Using a `Comparator` subtracting two `long`s and casting to `int`.** Can overflow or invert heap order.
17. **Not skipping stale `State`s in Dijkstra's `PriorityQueue`.** Wastes work; in certain `settled` variants it corrupts results.
18. **Storing default `dist` 0 yet forgetting `reachable`.** Unreachable vertices look like cost-0 vertices.
19. **Not guarding both `dist[i][k]` and `dist[k][j]` in Floyd–Warshall.** Invents paths through unreachable segments.
20. **Not handling parallel arcs.** Floyd must take minimum weight; Dijkstra can retain all arcs and relax normally.
21. **Treating Floyd's `dist[v][v]<0` as the answer for all pairs.** Classify pairs able to traverse a negative cycle.
22. **Converting `int` to `double` because “`double` is bigger.”** `double` loses unit integer precision above `2^53`.
23. **Using `EPS` inside `PriorityQueue`'s `Comparator`.** Can break transitivity and ordering contracts.
24. **Not rejecting `NaN` or `Infinity` in `double` inputs.** Comparisons/relaxations lose intended semantics.
25. **Using `BigDecimal(double)` expecting exact original decimals.** Parsing from decimal strings is explicit.
26. **Using `BigDecimal.equals` for cost comparisons regardless of scale.** Use `compareTo` for numeric ordering.
27. **Rounding each edge before adding without a rule.** Sum of rounded numbers can differ from the rounded sum.
28. **Thinking changing representation after `double` addition recovers precision.** Lost information does not return.
29. **Not validating source and target bounds.** With `n=0`, no source exists for single-source algorithms.
30. **Not checking negative weights when running Dijkstra.** Validate assumptions before execution.
31. **Not bounding edge counts on valid paths.** Hard to prove `long` suffices for intermediate sums.
32. **Confusing overflow on a candidate addition with no path existing.** Return an explicit status or error.
33. **Taking negative total weights and clamping to 0 because cost “cannot be negative.”** Bellman–Ford validly has negative finite paths.
34. **Not preserving exact original arc weights when converting units.** Arbitrary rounding/multiplying in `double` can alter optimality.
35. **Trusting plausible-looking output without testing near numeric boundaries.** Test `Long.MAX_VALUE`, `long` overflow, `INF`, 0-edges, negative edges, and closely spaced `double`s.

## 13. Guided Self-Practice Exercises with Answers

**Exercise 1.** With two edges each weighing 2 billion, what is the sum and which type fits?

**Answer:** Total **4,000,000,000**, exceeding `int` yet fitting in `long`. Widen one operand to `long` before adding.

**Exercise 2.** State the minimum condition to use `Long.MAX_VALUE/4` as an `INF` sentinel safely.

**Answer:** Every finite distance to represent and every candidate computation to compare must be proven strictly below `INF` without numeric overflow; additions occur only on reachable states.

**Exercise 3.** Given an arc from 0 to 1 of weight exactly `Long.MAX_VALUE`, can vertex 1 be treated as unreachable because `dist[1]==Long.MAX_VALUE`?

**Answer:** No. The arc is real and the path exists. Maintain `reachable[1]=true` or another collision-free representation.

**Exercise 4.** What does `Math.addExact(Long.MAX_VALUE,1)` do?

**Answer:** Throws `ArithmeticException` instead of returning a negative wraparound result. It **does not** automatically return a `BigInteger`.

**Exercise 5.** If a problem requires exact integer results larger than `Long.MAX_VALUE`, what should be used?

**Answer:** `BigInteger` or another exact representation with sufficient range. Never use a finite `INF` value in place of the true answer.

**Exercise 6.** Edge `0→1` has weight 0 and there is no edge from 0 to 2. What are the states?

**Answer:** `dist[1]=0` and `reachable[1]=true`; vertex 2 is unreachable. Zero is not a sentinel for “no path.”

**Exercise 7.** Bellman–Ford: Why does `INF+(-5)` cause a bug if unguarded?

**Answer:** It can produce a number smaller than `INF`, falsely relaxing an unreachable vertex to finite. Check reachability of the edge tail before adding.

**Exercise 8.** Is Dijkstra valid when an edge has weight `−1`?

**Answer:** Not under standard algorithmic assumptions. Changing numeric types or raising `INF` does not fix it. Use Bellman–Ford or an algorithm supporting negative edges.

**Exercise 9.** If the source can reach a negative cycle, does every vertex in the graph have `dist=−∞`?

**Answer:** No. Only vertices reachable from that negative cycle (which itself is reachable from the source) have distance `−∞`. Unreachable vertices stay `INF`.

**Exercise 10.** With edges `0→1=4`, `0→2=5`, `1→2=−3`, `2→3=2`, what is `dist` from 0 to 3?

**Answer:** `0→1→2→3` costs `4−3+2=3`; there is no negative cycle in this sample.

**Exercise 11.** Why must Floyd–Warshall check both states `(i,k)` and `(k,j)`?

**Answer:** Only when `i` reaches `k` **and** `k` reaches `j` does a combined path `i→k→j` exist. Adding `INF` creates bogus paths or overflows.

**Exercise 12.** Is `0.1+0.2==0.3` true or false in Java `double`?

**Answer:** False; `0.1+0.2` typically evaluates to `0.30000000000000004`.

**Exercise 13.** When should `BigDecimal` be used instead of `double`?

**Answer:** When source data are finite decimals (e.g., money) and exact decimal addition/comparison is required. Parse from strings or use scaled integers with explicit conversion rules.

**Exercise 14.** What do `new BigDecimal("0.30").equals(new BigDecimal("0.3"))` and `compareTo` return?

**Answer:** `equals=false` due to differing scale; `compareTo=0` because numeric values are equal.

**Exercise 15.** Should two distances in `PriorityQueue` be compared with `(int)(a-b)`?

**Answer:** No. Subtraction can overflow `long` or truncate bits. Use `Long.compare`/`Comparator.comparingLong` with tie-breaking rules.

**Exercise 16.** Why must approximate `EPS` equality not be used directly as a comparator?

**Answer:** Approximate equality may not be transitive, violating the comparator's ordering contract; heaps/trees may misbehave. Use a deterministic total ordering and apply tolerance checks at the result-evaluation layer.

**Exercise 17.** If Bellman–Ford finds a negative cycle in a component unreachable from the source, is the result from the source `−∞`?

**Answer:** No. An unreachable cycle cannot affect paths starting at the source. Vertices in that component remain unreachable.

**Exercise 18.** Floyd–Warshall detects a negative cycle. Should all `dist[i][j]` be marked `−∞`?

**Answer:** No. Only pairs `(i,j)` with paths `i→negative cycle→j` are affected. Other pairs can still have finite paths or be unreachable.

**Exercise 19.** Why must a path summing to `Long.MAX_VALUE−3+10` report overflow in the fail-fast `long` version?

**Answer:** The sum is `Long.MAX_VALUE+7`, exceeding `long` bounds; returning a wraparound value would be wrong. The `Math.addExact` version must throw, while the `BigInteger` version can return the exact answer.

**Exercise 20.** If an algorithm uses `Math.addExact` and throws on encountering a huge candidate path, can it be considered to have computed the minimum answer?

**Answer:** No. An exception means the implementation **declined to solve within the chosen numeric domain**, returning no result. If the problem requires answers on such inputs, use a wider-range version or proven overflow handling.

**Exercise 21.** A graph has arcs `0→1` weight 0, `1→2` weight 0, `0→2` weight 4. What is the shortest path `0→2`?

**Answer:** `0→1→2` costing **0**. Every correct algorithm for nonnegative edges must support weight-0 edges.

**Exercise 22.** Why avoid storing `Long.MIN_VALUE` as `−∞` if inputs support huge negative values?

**Answer:** `Long.MIN_VALUE` can also be a valid finite distance. Separating a `negativeInfinity` flag from numeric values prevents ambiguity.

**Exercise 23.** Can `double` represent every `long` integer accurately?

**Answer:** No. Above `2^53`, consecutive integers are no longer guaranteed distinct representations; for example, `2^53+1` rounds to `2^53`.

**Exercise 24.** State a minimal test suite for numeric safety in shortest paths.

**Answer:** 0-edges, unreachable paths, sums exceeding `int`, paths equaling an `INF` sentinel, sums exceeding `long`, negative edges, reachable/unreachable negative cycles, two paths with closely spaced `double` costs, and paths with parallel edges.

## 14. Quick Reference Table

| Situation | Proper Approach |
| --- | --- |
| Weights/sums fit in `int` | `int` may work if proven safe; `long` is usually simpler |
| Sums exceed `int` | Widen to `long` **before adding** |
| Sums may exceed `long` | `BigInteger` or documented fail-fast policy |
| Unreachable and distance may equal `Long.MAX_VALUE` | Separate `reachable[]`, or `Optional`/null |
| Using `INF` sentinel | Prove all valid distances are **strictly less than `INF`** |
| Floyd has an unreachable half | **Do not perform addition** |
| Dijkstra encounters negative edge | Reject or choose another algorithm |
| Bellman–Ford finds reachable negative cycle | Mark affected vertices as `−∞` |
| Floyd has negative cycle | Mark **pairs** passing through negative cycles, not every pair `−∞` |
| `double` has `NaN`/`Infinity` | Validate finiteness of inputs and sums |
| Decimal data requiring exactness | Scaled integers / `BigDecimal` from strings |
| Comparing in `PriorityQueue` | `Long.compare` / `Double.compare` / `BigInteger.compareTo` |
| Testing needed | Boundary values, 0, unreachable, negative cycles, and floating-point values |

## Conclusion

**Controlling overflow, infinity values, and weight precision errors** is part of the **correctness proof** of shortest-path algorithms, not merely Java syntax details.

- **Overflow:** Plain `int`/`long` addition wraps around. Use sufficiently wide types, pre-operation checks, or `Math.addExact`; pick `BigInteger` when exact integer answers beyond `long` are required.
- **Infinity:** Unreachable is a **state**, not an arbitrary finite number. When using an `INF` sentinel, prove true distances never reach the threshold; otherwise use a separate `reachable` flag.
- **Negative edges and cycles:** Dijkstra requires nonnegative weights; Bellman–Ford and Floyd–Warshall have explicit rules. A negative cycle reachable and leading to the target creates **`−∞`**, completely distinct from unreachable.
- **Floating point:** `double` has rounding error and finite integer precision; never use arbitrary `EPS` in comparators or accept out-of-contract `NaN`/`Infinity`. When exact decimals are required, pick an exact representation at the source.
- **Testing:** Never run only small numbers. Test 0, `int`/`long` limits, paths equaling `INF`, overflowing paths, negative edges, negative cycles, unreachable vertices, and closely spaced `double` values.

An algorithm with the right relaxation formula yet **wrong distance representation** can still fail completely. Defining value ranges and representations for unreachable, overflow, and `−∞` **before implementing** is the key step to building reliable shortest-path solvers.
