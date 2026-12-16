# Associativity, Commutativity, and Conditions for Reduction Operations

## Learning Objectives

In **Dataflow Programming**, data is often split into parts, processed across multiple nodes, and merged into a single result. For reductions (aggregations/reductions) to execute in parallel or across distributed nodes while preserving semantics, two algebraic properties must be understood: **associativity** and **commutativity**.

These two properties answer two distinct questions:

- Can we change the **grouping** of operations while keeping the same result?
- Can we change the **order** of operands while keeping the same result?

After this lesson, the learner can:

- Distinguish associativity, commutativity, identity elements, and idempotency.
- Determine which operations can be split into local reductions and merged afterward.
- Understand why addition suits parallel reduction whereas standard subtraction or division does not.
- Design stateful accumulators containing sufficient data to merge accurately, such as computing an average via `(sum, count)`.
- Analyze the effects of ordering, floating-point arithmetic, overflow, retries, and duplicate data in pipelines.
- Implement and verify reductions using Java Streams and in distributed environments.

## 1. Reductions in a Dataflow Graph

Suppose a source emits transactions and the system needs the total amount:

~~~mermaid
flowchart LR
    S["Source: transactions"] --> P["Partition by region"]
    P --> A["Local aggregate A"]
    P --> B["Local aggregate B"]
    P --> C["Local aggregate C"]
    A --> M["Merge partial results"]
    B --> M
    C --> M
    M --> K["Sink: final total"]
~~~

Rather than sending every transaction to a single node, the pipeline can compute local results per partition and then merge them. This reduces data movement and increases parallelism.

Example:

~~~text
Partition A: 10 + 20 + 30 = 60
Partition B:  5 + 15      = 20
Partition C:  7           =  7

Final result: 60 + 20 + 7 = 87
~~~

For this split to remain valid, the merge operation must have suitable properties. If the result depends on how the runtime partitions data, which worker finishes first, or the reduction tree shape, the same input can yield different outputs.

### Two Ways of Grouping the Same Sequence

Given values `a`, `b`, `c`, a binary merge `⊕` can be grouped in two ways:

~~~text
(a ⊕ b) ⊕ c
a ⊕ (b ⊕ c)
~~~

This changes **grouping**. It does not necessarily change operand order: both expressions keep `a, b, c` in order.

Changing order is separate:

~~~text
a ⊕ b
b ⊕ a
~~~

An operation can be associative without being commutative. Take string concatenation:

~~~text
("A" + "B") + "C" = "ABC"
"A" + ("B" + "C") = "ABC"

"A" + "B" = "AB"
"B" + "A" = "BA"
~~~

String concatenation is associative, yet not commutative.

## 2. Associativity

A binary operation `⊕` is **associative** if for all valid values `a`, `b`, `c`:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

In other words, parentheses can be moved without altering the result. This allows the runtime to split data into groups, reduce each group locally, and combine intermediate results.

### Examples of Associative Operations

| Operation | Associative? | Explanation |
|---|---|---|
| Integer addition modulo fixed width | Yes | Modular addition is associative |
| Integer multiplication modulo fixed width | Yes | Modular multiplication is associative |
| `min` / `max` on an ordered domain | Yes | Result does not depend on grouping |
| Set union | Yes | `(A ∪ B) ∪ C = A ∪ (B ∪ C)` |
| String concatenation | Yes | Left or right grouping preserves character sequence |
| Subtraction | No | `(10 - 3) - 2 = 5`, `10 - (3 - 2) = 9` |
| Division | No | `(24 / 4) / 2 = 3`, `24 / (4 / 2) = 12` |

With subtraction, computing local differences and subtracting them generally does not match sequential subtraction. Thus, you cannot arbitrarily attach a parallel combiner to subtraction while preserving sequential semantics.

### Why Does Associativity Matter for `reduce`?

Given `[1, 2, 3, 4]` and addition:

~~~text
Sequential:
(((1 + 2) + 3) + 4) = 10

Two partitions:
Partition A: 1 + 2 = 3
Partition B: 3 + 4 = 7
Merge: 3 + 7 = 10

Different reduction tree:
(1 + 2) + (3 + 4) = 10
~~~

Because addition is associative, the runtime can pick different reduction trees while preserving the mathematical result.

**Note:** associativity is a property of an operation on a specific domain and semantics. Do not assume an operator in code is associative solely from a name like `sum` or `merge`; data types, overflow, rounding, and side effects can alter actual behavior.

## 3. Commutativity

A binary operation `⊕` is **commutative** if for all valid values `a`, `b`:

\[
a \oplus b = b \oplus a
\]

It allows swapping operand order without changing the result.

| Operation | Commutative? | Example |
|---|---|---|
| Non-overflowing or modular integer addition | Yes | `2 + 5 = 5 + 2` |
| Modular integer multiplication | Yes | `2 × 5 = 5 × 2` |
| `min` / `max` | Yes | `min(2, 5) = min(5, 2)` |
| Set union | Yes | `A ∪ B = B ∪ A` |
| String concatenation | No | `"AB" != "BA"` |
| Subtraction | No | `8 - 3 != 3 - 8` |
| Division | No | `8 / 2 != 2 / 8` |
| Ordered list concatenation | No | `[A] ++ [B] != [B] ++ [A]` |

### Associativity Does Not Imply Commutativity

This is a critical distinction when optimizing dataflow:

~~~text
String concatenation:
("A" + "B") + "C" = "A" + ("B" + "C")   // associative
"A" + "B" != "B" + "A"                 // not commutative
~~~

String concatenation can be split into segments, computed in parallel, and combined **provided segment order is preserved**. If the runtime reorders segments freely, the output deviates from input order.

### When Is Commutativity Useful?

If an operation is both associative and commutative, the runtime gains extra flexibility:

- Merge partitions in whatever order they finish.
- Accept partial results from workers out of original order.
- Reshape the reduction tree for load balancing.
- Merge results across nodes or replicas without retaining input order.

With associativity alone, parallel execution is still possible, provided segment order is kept. For example, ordered-partition string concatenation merges partition 0 before partition 1, then partition 2.

## 4. Identity Elements and Monoid Structure

A reduction often also needs an **identity element** `e` such that:

\[
e \oplus a = a \oplus e = a
\]

Examples:

| Merge Operation | Identity Element |
|---|---|
| Numeric addition | `0` |
| Numeric multiplication | `1` |
| String concatenation | Empty string `""` |
| Set union | Empty set `∅` |
| `max` on extended reals | `−∞` |
| `min` on extended reals | `+∞` |
| `max` on Java `long` | `Long.MIN_VALUE` |
| `min` on Java `long` | `Long.MAX_VALUE` |

A value set paired with a closed, associative operation and an identity element forms a **monoid**. For reductions, monoids are valuable because the runtime can:

1. Initialize any partition with the identity value.
2. Combine elements in a partition into a partial result.
3. Combine partial results using the same operation.
4. Handle empty partitions without special-casing, provided the identity truly holds.

A **semigroup** has an associative operation without requiring an identity. In practice, when pipelines can encounter empty partitions, having an identity simplifies APIs and merge schedules.

### The Identity Must Fit the Data Domain

For instance, `Long.MIN_VALUE` is a valid identity for `max` over `long`. Yet if an application accepts only values from 0 to 1,000, using 0 as identity for `max` works **only if** the domain guarantees no negative values. Picking the wrong identity yields wrong answers on empty partitions.

Similarly, `0` is the identity for numeric addition, not multiplication. An identity is not an arbitrary default chosen "so reduce runs"; it must satisfy the algebraic laws.

## 5. Conditions for Splitting and Merging a Reduction

To execute a reduction safely in a partition → partial result → combine pattern, verify these conditions.

| Condition | Question to Answer | Consequence If Violated |
|---|---|---|
| **Closure** | Does merging two valid values always yield a value in the same result domain? | Partial results cannot keep merging under the same contract |
| **Associativity** | Can grouping change without changing the result? | Result depends on reduction tree / partitioning |
| **Identity** | Is there a neutral value for an empty group? | Empty partitions or accumulator initialization break |
| **Commutativity when reordering** | Can partial results be merged in arbitrary order? | Must preserve original or keyed order |
| **Deterministic/pure** | Do identical inputs yield identical outputs without mutating shared state? | Results depend on schedule or worker |
| **Combiner matches accumulator** | Does merging partial results equal processing raw elements? | Parallel result differs from sequential result |
| **Same grouping semantics** | Do partial results share key, window, schema, and version? | Mixes distinct business groups |
| **Duplicate policy** | Can retries or replays resend an element? | Double-counts or repeats side effects |

### Valid Merge That Still Requires Ordering

If the operation is associative but not commutative, the runtime must keep segment order:

~~~text
Input: [A, B, C, D, E, F]

Partial 1: [A, B] -> "AB"
Partial 2: [C, D] -> "CD"
Partial 3: [E, F] -> "EF"

Combine in partition order:
("AB" + "CD") + "EF" = "ABCDEF"
~~~

Merging `EF`, `AB`, `CD` gives a different answer. That is not a flaw in associativity; it violates ordering required by a non-commutative operation.

### Non-Associative Reduction

For subtraction:

~~~text
Input: [20, 5, 2]

Sequential left-reduce:
(20 - 5) - 2 = 13

Different grouping:
20 - (5 - 2) = 17
~~~

No free combiner can alter grouping while preserving general sequential subtraction. If business logic really means "opening balance + total inflows − total outflows", express inflows and outflows as separate additive components before evaluating the final formula, or design an accumulator with a proven-correct combine.

## 6. Designing Accumulators Instead of Merging Final Outputs Too Early

A common bug is taking partially summarized results and applying the same final formula to them, even though those values lack sufficient information.

### Example: Computing an Average

You cannot average local averages when partitions hold different numbers of elements:

~~~text
Partition A: [10, 20]     average = 15
Partition B: [100]        average = 100

Average of the two averages:
(15 + 100) / 2 = 57.5        // WRONG

Average of the whole dataset:
(10 + 20 + 100) / 3 = 43.333...  // RIGHT
~~~

The accumulator must keep **sum and count**:

~~~text
Stats = (sum, count)

add((sum, count), value)
  = (sum + value, count + 1)

combine((sumA, countA), (sumB, countB))
  = (sumA + sumB, countA + countB)

average(Stats) = sum / count
~~~

Combining `(sum, count)` pairs is associative with identity `(0, 0)` under exact arithmetic. Only at the end do we divide to obtain the average. With bounded integers, watch for overflow in `sum`; with floats, rounding effects still apply.

### Example: Counting and Summing

An accumulator can store:

~~~java
record Stats(long count, long sum) {
    static Stats empty() {
        return new Stats(0, 0);
    }

    Stats add(long value) {
        return new Stats(count + 1, sum + value);
    }

    Stats combine(Stats other) {
        return new Stats(count + other.count, sum + other.sum);
    }

    double average() {
        if (count == 0) {
            throw new IllegalStateException("No values");
        }
        return (double) sum / count;
    }
}
~~~

Identity is `Stats.empty()`, and `combine` merges two states without losing element counts. In applications where the sum might overflow `long`, use `BigInteger` for the sum or specify an overflow policy rather than assuming addition is always safe.

### Example: Variance Statistics

For variance, keeping only each partition's mean is insufficient. One stateful merge approach is:

~~~text
State = (n, mean, M2)

n    : sample count
mean : mean
M2   : sum of squared deviations from the mean
~~~

When merging states A and B:

~~~text
delta = meanB - meanA
n     = nA + nB
mean  = meanA + delta * nB / n
M2    = M2A + M2B + delta² * nA * nB / n
~~~

Sample variance can then be computed from `M2 / (n - 1)` when `n > 1`. The formula requires handling empty states and numeric bounds separately; it illustrates the key principle: **design intermediate state carrying enough information to merge**, rather than combining final display values.

## 7. Floating-Point Numbers and Practical Associativity

Mathematically, addition is associative. On computers, `float` and `double` have finite precision. Because each operation may round, floating-point addition is **not strictly associative**.

~~~java
double a = 1e16;
double b = -1e16;
double c = 1.0;

System.out.println((a + b) + c); // 1.0
System.out.println(a + (b + c)); // often 0.0
~~~

A parallel reduction tree can group additions differently from a sequential loop; thus `double` results may vary slightly across runs or worker configurations.

### Choosing an Arithmetic Policy

| Requirement | Option | Limitation |
|---|---|---|
| Measurement calculations tolerating error | `double` with error tolerance | Result can depend on reduction tree |
| Currency needing exact minor units | `long` storing cents / smallest unit | Must check for overflow |
| Exact decimals per business rules | `BigDecimal` with defined precision/rounding | Rounding at every step can break associativity |
| Bit-for-bit reproducible results | Deterministic reduction order or specialized arithmetic | Can reduce parallelism |

`BigDecimal.add` does not round when using unlimited precision and thus preserves exact-addition associativity. However, applying a `MathContext` that rounds on every addition can make results depend on grouping again. For money, usually store integers in minor units, sum in a sufficiently wide type, and apply rounding rules at defined business boundaries.

### Accuracy Within Tolerance Is Not Exact Equality

If the problem permits numerical error, specify clearly:

- Maximum absolute/relative tolerance.
- Value range and element count.
- What ordering/grouping of operations is permitted.
- Whether identical results across runs are required or staying within tolerance suffices.

Never assert `actual == expected` on floating-point results when the contract allows tolerance; conversely, never inflate tolerance arbitrarily to hide algorithm bugs.

## 8. Java Streams: `reduce` and `collect`

### `reduce` with Addition

~~~java
import java.util.List;

public class ReduceDemo {
    public static void main(String[] args) {
        List<Long> values = List.of(10L, 20L, 30L, 40L);

        long sequential = values.stream()
            .reduce(0L, Long::sum);

        long parallel = values.parallelStream()
            .reduce(0L, Long::sum);

        System.out.println(sequential); // 100
        System.out.println(parallel);   // 100
    }
}
~~~

`long` addition here uses Java's wrap-around integer semantics; it is associative modulo `2^64`. However, if business rules require **detecting overflow and throwing**, `Math.addExact` can throw at different intermediate groupings depending on the reduction tree. In that case, define consistent overflow handling—for example using `BigInteger` and range-checking at the end, or an accumulator with an explicit contract.

### Three-Argument `reduce` and Combiner

Java Stream provides the overload:

~~~java
U reduce(
    U identity,
    BiFunction<U, ? super T, U> accumulator,
    BinaryOperator<U> combiner
)
~~~

To use it properly in parallel execution:

- `identity` must be an identity element for the accumulated value.
- `combiner` must be associative.
- `accumulator` and `combiner` must be compatible: combining `identity` accumulated with one element must equal applying that element directly to the accumulator.
- Never mutate a shared `identity` as global state.

String concatenation example:

~~~java
String result = List.of("A", "B", "C", "D")
    .parallelStream()
    .reduce(
        "",
        (partial, item) -> partial + item,
        (left, right) -> left + right
    );

System.out.println(result); // ABCD on an ordered stream
~~~

String concatenation is associative yet not commutative. An ordered stream and `reduce`'s contract preserve encounter order; if ordering is dropped or the source has no defined order, you cannot assume the result remains `"ABCD"`.

### Never Use `reduce` to Mutate a Container

Error-prone pattern:

~~~java
// Avoid: StringBuilder is a mutable identity.
StringBuilder bad = words.parallelStream().reduce(
    new StringBuilder(),
    StringBuilder::append,
    StringBuilder::append
);
~~~

`reduce` is designed for combining values under identity/associativity laws; using a mutable container can cause accumulation branches to share or mutate state unexpectedly.

When collecting elements into a mutable container, use **`collect`**:

~~~java
String joined = words.parallelStream()
    .collect(
        StringBuilder::new,
        StringBuilder::append,
        StringBuilder::append
    )
    .toString();
~~~

`collect` uses a supplier to create separate containers for accumulation regions, an accumulator to update a container, and a combiner to merge them. This is the right contract for mutable structures. Custom collectors must still follow `Collector`'s associativity/identity rules and match the concurrency/order characteristics they declare.

## 9. Merging Results in Distributed Systems

In distributed systems, workers can finish partial results at different times. If the merge operation is associative and commutative, the coordinator can accept results in any order:

~~~mermaid
flowchart TD
    S["Input events"] --> P["Partition"]
    P --> W1["Worker 1: partial state"]
    P --> W2["Worker 2: partial state"]
    P --> W3["Worker 3: partial state"]
    W1 --> C["Coordinator: combine"]
    W2 --> C
    W3 --> C
    C --> K["Final result"]
~~~

### Merges Must Match the Right Group

Two partial results may be merged only when they belong to the same business contract, such as:

~~~text
key        = storeId
window     = 2026-12-06T10:00/10:05
currency   = VND
schema     = revenue-v2
dimension  = paid-orders
~~~

Never merge revenue from two different stores, two windows, or two currencies merely because both accumulators share the same data type. **Keys and group context** are part of the reduction contract.

### Commutativity Does Not Solve Duplicates

Suppose two workers both send partial result `sum = 100` because a message was retried and processed twice. Addition is associative and commutative, yet:

~~~text
100 + 100 = 200
~~~

The result is still double-counted. This is why we must distinguish:

- **Associative:** changing grouping does not change the result.
- **Commutative:** changing order does not change the result.
- **Idempotent:** applying the same value multiple times does not change the result after the first time.

An idempotent operation satisfies:

\[
a \oplus a = a
\]

Set union is associative, commutative, and idempotent. Ordinary addition is not idempotent except in special domains with that property. If the system must tolerate replays/duplicates, use `eventId` and deduplication, transactions/checkpoints, or an accumulator backed by identified event sets. Never rely on commutativity to handle duplicates.

### Retries of Partial Aggregates

If a worker computes a partial sum and sends it to a coordinator, a retry may resend the same result. Design options include:

1. Attach `partitionId`, `epoch/checkpointId`, and `attempt`; the coordinator accepts only one committed result per partition/epoch.
2. Persist partial results by idempotent key using upserts instead of unchecked increments.
3. Use checkpoints/barriers to define which input set belongs to one consistent computation pass.
4. When using event-level deduplication, track `eventId`s with appropriate retention and account for state cost.

Identifiers must bind to the **computation scope**: the same partition across two different epochs represents two distinct valid results.

## 10. Ordering, Windows, and Late Results

In stream processing, reductions are often performed by key and window:

~~~text
aggregate(key = storeId, window = 5 minutes)
~~~

Associativity/commutativity enables merging partial states within the same window, yet does not decide **when the window closes** or how late events are handled. That belongs to the separate contracts of event time, watermarks, allowed lateness, and triggers.

For example, an event with event time 10:02 reaches a worker after the 10:00–10:05 window has emitted its result. The system might:

- Update the prior result (late update).
- Emit a correction/retraction.
- Route the event to a late-event branch.
- Drop it under a monitored policy.

If workers aggregate under different windows and a coordinator merges them, the result is wrong regardless of how clean the algebraic operator is. Verify **key, window, watermark/checkpoint, and version** compatibility before combining.

## 11. Testing Algebraic Laws and Reduction Correctness

A single example does not prove an operation is associative. Test across diverse datasets and partitioning schemes.

### Laws to Test

For value domain `D`, operation `combine`, and identity `e`:

~~~text
Closure:
  a, b ∈ D => combine(a, b) ∈ D

Associativity:
  combine(combine(a, b), c)
    == combine(a, combine(b, c))

Identity:
  combine(e, a) == a
  combine(a, e) == a

Commutativity (if arbitrary reordering is required):
  combine(a, b) == combine(b, a)

Idempotency (if duplicate tolerance via the operation itself is required):
  combine(a, a) == a
~~~

Not every problem needs commutativity or idempotency. Test the exact properties the scheduler/runtime relies on.

### Testing Invariance Between Sequential and Partitioned Runs

A practical strategy:

1. Generate datasets including empty, single-element, multi-element, boundary values, and duplicates.
2. Compute the sequential result as a baseline per contract.
3. Split data under multiple partition layouts, including empty and skewed partitions.
4. Combine partial results across different reduction trees.
5. Compare against the baseline using equality or specified tolerance.
6. Permute partial result order if the design claims commutativity.
7. Resend a partial result to verify the duplicate policy—never assume results match if the merge is not idempotent.

Illustrative test for `Stats`:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class StatsTest {
    @Test
    void combinePreservesSumAndCount() {
        Stats a = new Stats(2, 30); // [10, 20]
        Stats b = new Stats(1, 100);

        Stats left = a.combine(b);
        Stats right = Stats.empty().combine(a).combine(b);

        assertEquals(new Stats(3, 130), left);
        assertEquals(left, right);
    }
}
~~~

This test assumes `Stats` from the earlier example is in the same project alongside JUnit 5. It verifies one case; property-based testing or randomized state generation is even better at catching combine bugs.

### Tolerance for Floating Point

If the contract allows error within `ε`, compare:

~~~text
abs(actual - expected) <= ε
~~~

For numbers spanning wide magnitudes, combine absolute and relative tolerance:

~~~text
abs(actual - expected)
  <= absTolerance + relTolerance * abs(expected)
~~~

Tolerances must come from business requirements and numerical analysis, never picked arbitrarily just to make tests pass.

## 12. Common Design Mistakes

| Mistake | Why It Is Wrong | Fix |
|---|---|---|
| Using subtraction as a free combiner | Not associative | Reformulate with associative state/operations or keep sequential order |
| Assuming associative means order can be swapped | Associativity only allows regrouping | Verify commutativity separately |
| Computing average by averaging averages | Loses element-count weighting | Merge `(sum, count)` before dividing |
| Using `0` as identity for every operation | Identity depends on the operation | Prove the identity law over the value domain |
| Using `double` while expecting bit-for-bit fixed results | Floating point is not strictly associative | Define tolerance or deterministic reduction order |
| Merging partial results across different keys/windows | Violates group semantics | Attach key, window, currency, and schema/version |
| Confusing commutativity with idempotency | Duplicates still inflate sums | Deduplication, idempotent sinks, or per-`eventId` state |
| Mutating shared accumulator objects | Race conditions and unpredictable results | Use immutable state or contract-compliant collectors |
| Merging already-rounded results multiple times | Accumulates error and depends on grouping | Keep precision in accumulator; round at boundary |
| Ignoring overflow | Wrap-around or exceptions vary by tree | Define arithmetic domain and overflow policy |

## 13. Applied Exercises

### Exercise 1 — Classify Properties

For each operation below, determine whether it is associative, commutative, has an identity (and what it is), and whether it is idempotent:

- Non-overflowing integer addition.
- String concatenation.
- `max` over integers.
- Subtraction.
- Set union.
- Taking the first element in input order.

**Hint:** string concatenation is associative but not commutative; `max` is associative, commutative, and idempotent with a suitable identity; set union satisfies all three (associative/commutative/idempotent) with empty set as identity. "First element" depends on order so inputs cannot be freely reordered.

### Exercise 2 — Distributed Average

Three partitions hold:

~~~text
A = [4, 8]
B = [10]
C = [12, 16, 20]
~~~

Compute the true average by merging `(sum, count)`. Compare with taking the unweighted average of the three local averages.

**Hint:** A has `(12, 2)`, B has `(10, 1)`, C has `(48, 3)`; total is `(70, 6)`, average `11.666...`. The unweighted average of `6, 10, 16` is `10.666...`, which is wrong.

### Exercise 3 — Parallel String Concatenation

String concatenation is associative yet not commutative. Describe how to split `[A, B, C, D]` into two partitions and combine them to keep `"ABCD"`. What happens if worker 2 finishes before worker 1?

**Hint:** attach sequence/partition indices, store partial results by position, and combine in order—never concatenate immediately in worker completion order.

### Exercise 4 — Floating Point

With `a = 1e16`, `b = -1e16`, `c = 1.0`, explain why `(a + b) + c` can differ from `a + (b + c)` in `double`. Propose a test contract for aggregating physical measurements.

### Exercise 5 — Duplicates in Distributed Systems

Worker A sends `sum=500`; the coordinator adds it successfully, yet the ACK is lost. A resends the same partial result. Explain why associativity and commutativity do not prevent the sum from doubling; propose using partition/epoch IDs or idempotent writes.

### Exercise 6 — Designing an Accumulator

A report needs `count`, `sum`, `min`, `max`, and `average` per `storeId` in 5-minute windows. Design the intermediate state, identity, `add` function, and `combine` function. State the conditions allowing two partial states to merge.

**Hint:** state can be `(count, sum, min, max)`; average is derived from `sum/count` at the end. Identity is `(0, 0, +∞, −∞)` over the appropriate numeric domain. Merge only when `storeId`, window, currency, schema version, and checkpoint match.

### Checklist Before Enabling Parallel Reduction

- Is the merge closed over the data domain and associative under real execution semantics?
- Is there a correct identity, even for empty partitions?
- Can the runtime reorder partial results; if so, is the operation commutative?
- If not commutative, is partition index / encounter order preserved during combining?
- Does the accumulator store enough information for the final result, such as `(sum, count)` instead of local averages?
- Can arithmetic overflow, round, or suffer floating-point drift?
- Do partial results share key/window/schema/version?
- Do retries/replays create duplicates; is the operation idempotent or backed by deduplication?
- Can accumulators be shared/mutated concurrently?
- Do tests cover varied partitions, groupings, orderings, empty inputs, and boundary values?

Once these conditions are established, the scheduler can split work, run partial aggregations across multiple workers, and combine results reliably. **Associativity lets you change grouping; commutativity lets you change order; identity lets you initialize empty groups; and contracts around data, arithmetic, and retries determine whether a reduction is truly safe in a pipeline.**
