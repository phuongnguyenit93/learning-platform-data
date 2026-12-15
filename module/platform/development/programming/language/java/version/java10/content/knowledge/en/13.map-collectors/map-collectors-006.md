# Associativity Contract of the Merge Function in Parallel Processing

## 1. Context: Map Collectors in Java 10

`Collectors.toUnmodifiableMap(keyMapper, valueMapper, mergeFunction)`, added in **Java 10**, collects elements of a `Stream` into an **unmodifiable `Map`**. When multiple source elements produce **the same key**, `mergeFunction` determines how conflicting values are combined.

With a sequential Stream, it is easy to picture values being processed one after another. However, a **parallel Stream** can split data into multiple branches, accumulate intermediate maps, and combine those branches. If `mergeFunction` depends on how computations are grouped, the number of threads, or external mutable state, results can differ between sequential and parallel runs.

**Key takeaway:** For per-key value merging to comply with the `Collector` contract, the merge function must be **associative**, **independent of external state**, and satisfy the application's policies on ordering, nulls, and numeric domains.

After this lesson, you will be able to:

- Understand the three-argument `toUnmodifiableMap` signature and the role of `BinaryOperator<U>`.
- Distinguish `mergeFunction` (combining values with the same key) from `Collector.combiner` (merging **two accumulator containers**).
- Check **associativity**, and distinguish it from **commutativity**.
- Explain why subtraction, pairwise averaging, and `double` addition may not yield identical results across arbitrary partitions.
- Write pure, parallel-safe mergers; choose `Integer::sum`, `Integer::max`, or `BigDecimal::add` in the right scenarios.
- Understand `Map.merge`, handling duplicate keys, nulls, and the limitations of unmodifiable maps.
- Run a complete Java 17+ program with exact stdout and contract checks.

This lesson uses only knowledge that **still applies in modern Java**, without relying on deprecated APIs or JDK implementation details as language rules.

## 2. Exact Syntax of the Collector

General signature:

~~~java
public static <T, K, U> Collector<T, ?, Map<K, U>> toUnmodifiableMap(
        Function<? super T, ? extends K> keyMapper,
        Function<? super T, ? extends U> valueMapper,
        BinaryOperator<U> mergeFunction)
~~~

| Argument | Function | Example |
| --- | --- | --- |
| `keyMapper` | Produces key of type `K` from each source element `T`. | `Sale::category` |
| `valueMapper` | Produces value of type `U` from each source element. | `Sale::quantity` |
| `mergeFunction` | Combines **two values with the same key**, returning one value of type `U`. | `Integer::sum` |

Illustrative example placing `record` in a valid type-declaration position:

~~~java
record Sale(String category, int quantity) {}

// Inside a method:
var sales = java.util.List.of(
        new Sale("books", 4),
        new Sale("games", 8),
        new Sale("books", 3)
);

var totals = sales.stream().collect(
        java.util.stream.Collectors.toUnmodifiableMap(
                Sale::category, Sale::quantity, Integer::sum
        )
);

System.out.println(totals.get("books")); // 7
System.out.println(totals.get("games")); // 8
~~~

`"books"` appears twice, so the two values `4` and `3` are merged with `Integer::sum`.

Do not confuse the two overloads:

~~~java
// 2-argument version: duplicate keys throw IllegalStateException.
Collectors.toUnmodifiableMap(keyMapper, valueMapper);

// 3-argument version: duplicate keys are handled by mergeFunction.
Collectors.toUnmodifiableMap(keyMapper, valueMapper, mergeFunction);
~~~

In both cases, the final result is a `Map` that cannot be modified via its own API. The Map being unmodifiable **does not prove** that the merger satisfies associativity.

## 3. Why Does Parallel Reduction Need to Combine Partial Results?

### 3.1. Sequential accumulation

Suppose three transactions with the same key `"books"` have values `10`, `5`, and `2`. A sequential process can be visualized as:

~~~text
Empty Map
  gets (books,10)  -> books = 10
  gets (books,5)   -> books = merge(10, 5)
  gets (books,2)   -> books = merge(merge(10,5),2)
~~~

The difference is that parallel reduction **does not necessarily** group parentheses the same way as this sequential example.

### 3.2. Partitioning in parallel execution

~~~text
Input:         (books,10)    (books,5)    (books,2)
                   |            \          /
Partition A:  {books=10}    Partition B: {books=merge(5,2)}
                   \                /
Combiner:            {books=merge(10,merge(5,2))}
                               |
                          Final Map
~~~

Another partitioning could lead to:

~~~text
books = merge(merge(10,5),2)
~~~

The Java Stream API reserves the right to choose how to partition and combine according to the collector; it does not promise a fixed reduction tree. Therefore, **all valid groupings must produce equivalent results**.

### 3.3. `mergeFunction` and `combiner()` are not the same

`Collector<T,A,R>` has four main functions:

1. **`supplier()`** creates a temporary accumulator container.
2. **`accumulator()`** adds one source element into the container.
3. **`combiner()`** merges two accumulated containers.
4. **`finisher()`** transforms the container into the final result.

In `toUnmodifiableMap`:

- `mergeFunction` supplied by you combines **two `U` values when keys collide**.
- `combiner()` of the collector merges **two intermediate maps**. When both maps contain a key, merging their values must follow the merger's policy.

This means `mergeFunction` can receive **two aggregated values already merged from multiple records**, rather than strictly two raw values directly from `valueMapper`. A merger that only works for two individual records but fails on intermediate results is unsuitable for parallelization.

## 4. Associativity: The Mathematical Contract of Merging

A `BinaryOperator<U> op` is called **associative** if for any triple of valid values `a`, `b`, `c`:

~~~text
op(op(a,b),c) = op(a,op(b,c))
~~~

This is a requirement for **equivalence of results**, not necessarily the exact same object reference in memory.

### 4.1. Integer addition: an associative example

~~~java
java.util.function.BinaryOperator<Integer> sum = Integer::sum;

int left = sum.apply(sum.apply(10, 5), 2);  // 17
int right = sum.apply(10, sum.apply(5, 2)); // 17
~~~

Java's `int` addition is associative in 32-bit `int` arithmetic (values may wrap on overflow), although **exact mathematical sums are not guaranteed beyond the `int` range**.

If overflow detection is needed, you can use `Math.addExact` with an exception-handling policy; if unbounded sums are needed, use `BigInteger` or an appropriate numeric domain. Associativity of addition does not imply the result cannot overflow.

### 4.2. `min` and `max`

~~~java
java.util.function.BinaryOperator<Integer> max = Integer::max;

int left = max.apply(max.apply(4, 9), 3);  // 9
int right = max.apply(4, max.apply(9, 3)); // 9
~~~

`Integer::max` and `Integer::min` are associative. They are well suited when you need the largest/smallest value per key.

### 4.3. Ordered string concatenation

~~~java
java.util.function.BinaryOperator<String> join =
        (a, b) -> a + "|" + b;

String left = join.apply(join.apply("A", "B"), "C");
String right = join.apply("A", join.apply("B", "C"));

// Both are "A|B|C".
~~~

String concatenation with delimiter `"|"` is **associative**: different groupings do not alter the final string, provided the order of values is preserved. However, it is **not commutative** because `"A|B"` differs from `"B|A"`.

## 5. Associativity vs. Commutativity: When Does Order Matter?

Two concepts:

~~~text
Associativity:  op(op(a,b),c) = op(a,op(b,c))
Commutativity:  op(a,b)       = op(b,a)
~~~

| Merge Operation | Associative | Commutative | Notes |
| --- | --- | --- | --- |
| `Integer::sum` | Yes in `int` arithmetic | Yes | Watch out for overflow if exact sum is needed. |
| `Integer::max` | Yes | Yes | Selects largest value. |
| `Integer::min` | Yes | Yes | Selects smallest value. |
| `BigInteger::add` | Yes | Yes | Exact integer addition. |
| `BigDecimal::add`, without per-step rounding | Yes in value | Yes | Exact decimal addition. |
| `(a,b) -> a + "|" + b` | Yes | **No** | Preserves order only when source/collector guarantees order. |
| `(a,b) -> a - b` | **No** | No | Different partitions can yield different values. |
| `(a,b) -> (a+b)/2` | **No** | Yes | Does not represent the true mean of the group. |
| `Double::sum` | **Not always** | Insufficient to guarantee result | Floating-point rounding can cause different groupings to produce different results. |

**Associativity** governs **grouping** of operations; **commutativity** governs **swapping the order** of operands.

With `List.parallelStream()`, which has an encounter order, an order-preserving collector can concatenate strings in element order even when executed in parallel internally. If the source is **unordered** (such as `HashSet`) or the pipeline has `unordered()`, you should not rely on the order in which values enter the merger; for string concatenation, the output can vary with order.

**The resulting Map itself does not guarantee entry iteration order.** Do not use `map.toString()` to test order; verify the value of specific keys or sort keys before printing.

## 6. Subtraction as an Intuitive Counterexample

~~~java
java.util.function.BinaryOperator<Integer> subtract =
        (a, b) -> a - b;

int left = subtract.apply(subtract.apply(10, 5), 2);
int right = subtract.apply(10, subtract.apply(5, 2));

System.out.println(left);  // 3
System.out.println(right); // 7
~~~

Because:

~~~text
(10 - 5) - 2 = 3
10 - (5 - 2) = 7
~~~

`subtract` is **not associative**. Using a merger like the following can produce results depending on the partition tree:

~~~java
var result = java.util.List.of(10, 5, 2)
        .parallelStream()
        .collect(java.util.stream.Collectors.toUnmodifiableMap(
                ignored -> "total",
                value -> value,
                (a, b) -> a - b
        ));
~~~

You cannot guarantee that the value at `"total"` will always be `3` or `7` across all runs and implementations. Never use one run that happened to yield the expected value to prove subtraction is a valid parallel merger.

If business logic needs the **difference between sums**, first compute each group's sum using an associative merge, and then subtract once at an explicit step. If the process is truly a sequential chain of non-associative operations, model it explicitly instead of expecting parallel reduction to preserve left-to-right evaluation.

**Adding `synchronized` does not fix non-associativity.** A mutex only serializes concurrent access; it does not change mathematical identities.

## 7. `double` Addition Does Not Guarantee Strict Associativity

In mathematical real numbers, addition is associative. However, `double` uses finite-precision floating point: **each addition can round**, making grouping affect the outcome.

~~~java
java.util.function.BinaryOperator<Double> add = Double::sum;

double left = add.apply(
        add.apply(1.0e16, -1.0e16), 1.0);
double right = add.apply(
        1.0e16, add.apply(-1.0e16, 1.0));

System.out.println(left);  // 1.0
System.out.println(right); // 0.0
~~~

Explanation:

- Left grouping: `(1e16 + -1e16) + 1` → `0 + 1` → `1.0`.
- Right grouping: `1e16 + (-1e16 + 1)` → adding `-1e16 + 1` loses the units digit due to precision limits, giving `0.0`.

Consequently, a Map holding `double` totals per key obtained from a parallel reduction can differ by a few rounding units from a sequential calculation. Differences are sometimes small, yet must be understood in applications requiring precision.

Options:

- Statistics tolerating error: use a justified tolerance in tests.
- Exact monetary/decimal arithmetic: `BigDecimal` from an appropriate decimal source, using `BigDecimal::add` **without applying a rounding `MathContext` on each step**.
- Large floating-point computations: choose an appropriate numerical algorithm and avoid asserting `Double::sum` always produces bit-for-bit identical results to sequential execution.

`BigDecimal` also cannot fix problems if constructed from an already-imprecise `double`; for monetary values, typically parse from decimal strings or integers representing minor units by design.

## 8. Do Not Use Mergers with Side Effects or Shared Mutable State

The Stream API expects behaviors in the pipeline to be **stateless and non-interfering**. For mergers, prefer pure functions:

- Same two input values → same resulting value.
- No dependence on time, thread ID, scheduler, global variables, counters, or uncontrolled `Random`.
- Do not modify the Stream source or an external shared Map.
- Do not mutate values of other records in place without a strict ownership design.
- Do not treat the number of merger invocations as a deterministic business metric.

### Anti-pattern: adding a counter inside a merger

~~~java
// ANTI-PATTERN: using a side effect to count invocations.
var calls = new java.util.concurrent.atomic.AtomicInteger();
java.util.function.BinaryOperator<Integer> bad =
        (a, b) -> {
            calls.incrementAndGet();
            return a + b;
        };
~~~

Even though `AtomicInteger.incrementAndGet()` is atomic, the merger **is no longer pure**. How many times and when it is called can depend on partitioning or implementation details. If the counter influences the returned value, the logic becomes even less stable. Use `Integer::sum` for business values and observe metrics in a separate layer.

### Anti-pattern: mutating a shared `StringBuilder`

~~~java
// ANTI-PATTERN unless ownership and safety are proven:
(a, b) -> {
    a.append(b);
    return a;
}
~~~

A mutable value could be accessed by multiple branches or reused elsewhere. If you design a custom mutable reduction, you must ensure isolated containers, a valid combiner, and no state leakage. For small string concatenation, a merge returning immutable values `(a,b) -> a + "|" + b` is easier to verify.

Do not confuse **the final result being an unmodifiable Map** with **all intermediate operations and values being thread-safe**.

## 9. The Identity Constraint Belongs to the Collector, Not a Dummy Value for the Merger

According to the `Collector` Javadoc, two important properties are:

1. **Identity constraint:** combining an accumulated result with an empty container does not change the result's meaning.
2. **Associativity constraint:** splitting work into multiple parts and combining them must be equivalent to not splitting.

Identity description:

~~~text
combine(partialMap, emptyMap) ≈ partialMap
~~~

For Map collectors, the container identity element is the **empty map**, not a required `U` value like `0` for every merge operation. Thus, you do not need to invent an "identity value" for `Integer::max` when using `toUnmodifiableMap`.

A key is created on its first value; `mergeFunction` resolves subsequent value collisions. What matters is that **resulting Maps across different accumulation and combination paths are equivalent**, not that the merger is always seeded from a neutral value.

Equivalence of regular Maps should be checked with `Map.equals`, not reference identity or iteration order.

## 10. Duplicate, Null, and `Map.merge` Policies

### 10.1. Duplicate keys

~~~java
var numbers = java.util.List.of(1, 2, 3);

// With merger:
var sum = numbers.stream().collect(
        java.util.stream.Collectors.toUnmodifiableMap(
                value -> "total",
                value -> value,
                Integer::sum
        ));
System.out.println(sum.get("total")); // 6
~~~

If `Integer::sum` is omitted and the two-mapper overload is used, key `"total"` collides; the collector throws **`IllegalStateException`**. A mapper producing non-unique keys requires an explicit merge policy.

### 10.2. Mapped `null` keys/values are rejected

`toUnmodifiableMap` creates a Map that forbids `null` keys and `null` values. If `keyMapper` or `valueMapper` returns `null`, `collect` throws **`NullPointerException`**. This differs from ordinary Maps that may permit `null` keys/values depending on implementation.

Missing data should be handled in the mapper/pipeline or through intentional validation. Do not silently turn every `null` into an empty string if doing so erases a business distinction.

### 10.3. Merger returning `null` has special meaning

Under the `Map.merge` contract, if the remapping function returns `null`, the current mapping **is removed**. A merger returning `null` to mean "temporarily no result" can delete the key, and later values can re-insert it.

In numeric aggregations, **use a merger that returns a non-null value** over valid inputs. Do not exploit null-removal unless you have proven the rule is associative and compatible with how the parallel combiner operates.

### 10.4. Do not guess merger invocation counts

A key appearing only once may never trigger the merger. In a parallel Stream, a key may be merged within each partition and merged again when the combiner combines Maps. Call count, calling thread, and callback execution order must not be part of business logic.

## 11. Ordered/Unordered Streams and the Resulting Map

Example of joining labels in input order:

~~~java
record LogEvent(String category, String label) { }

var logs = java.util.List.of(
        new LogEvent("books", "A"),
        new LogEvent("books", "B"),
        new LogEvent("books", "C")
);

var labels = logs.parallelStream().collect(
        java.util.stream.Collectors.toUnmodifiableMap(
                LogEvent::category,
                LogEvent::label,
                (a, b) -> a + "|" + b
        ));
System.out.println(labels.get("books")); // A|B|C
~~~

With a Stream from an ordered `List` and an order-preserving collector, values are combined in initial sequence order per key. However, when the source lacks an encounter order or `unordered()` is called, you cannot assume `A` precedes `B`. If order-independence is required, use a commutative merge or sort the data first.

Additionally, **an unmodifiable Map does not mean an ordered-iteration Map**. For `Collectors.toUnmodifiableMap`, do not expect `map.keySet().iterator().next()` to return a specific key. When asserting, call `map.get(key)` or sort entries before printing.

## 12. Parallel Stream Does Not Mean Concurrent Collector

| Concept | Meaning |
| --- | --- |
| `parallelStream()` | Allows the pipeline to split work into parallel tasks. |
| `Collector.combiner()` | Merges intermediate results into the final result. |
| `Collectors.toUnmodifiableMap(...)` | Produces an unmodifiable Map; uses a merger to resolve duplicate keys. |
| `Collectors.toConcurrentMap(...)` | Collector designed for concurrent accumulation, with a different contract. |
| `Collections.unmodifiableMap(existing)` | View blocking mutation through the view, yet reflecting changes in the backing map. |

Parallel reduction with a non-concurrent collector typically uses **separate containers per branch** and combines them via `combiner`. It does not give you permission to write to a global `HashMap` or `ArrayList` from parallel lambdas.

Do not replace `toUnmodifiableMap` with `toConcurrentMap` just because you added `parallel()`. Choose based on the output requirement: an unmodifiable Map or a Map supporting concurrent updates, while also considering ordering and collector characteristics.

**Correctness before performance:** for small element counts or costly map merges, parallel execution can be slower than sequential. If performance matters, benchmark with realistic data.

## 13. Choosing a Merge Strategy for the Problem

### 13.1. Counting occurrences per key

~~~java
var counts = events.parallelStream().collect(
        Collectors.toUnmodifiableMap(
                Event::category,
                ignored -> 1,
                Integer::sum
        )
);
~~~

This is an illustrative snippet assuming `Event` and `events` exist. For small counts within `int`, `Integer::sum` is a concise, associative, side-effect-free merger. For counts exceeding `int`, choose a wider range or exact counting mechanism.

### 13.2. Taking max/min per key

~~~java
var maximum = sales.parallelStream().collect(
        Collectors.toUnmodifiableMap(
                Sale::category,
                Sale::quantity,
                Integer::max
        )
);
~~~

If values are business objects and you need the highest-scoring object, define an explicit **tie-breaker** when two objects have equal scores; otherwise, you may get an arbitrary one among tied objects.

### 13.3. Exact decimal sum

~~~java
var totals = payments.parallelStream().collect(
        Collectors.toUnmodifiableMap(
                Payment::currency,
                Payment::amount,        // BigDecimal
                java.math.BigDecimal::add
        )
);
~~~

This assumes `Payment.amount()` returns valid non-null `BigDecimal` values. `BigDecimal::add` without per-step rounding is an appropriate exact addition. For monetary data, use decimal strings or minor integer units, avoiding constructing `BigDecimal` from imprecise `double` values.

### 13.4. Computing averages: do not use pairwise averaging

~~~text
merge(a,b) = (a+b)/2

merge(merge(2,4),10) = merge(3,10) = 6.5
merge(2,merge(4,10)) = merge(2,7) = 4.5
~~~

Thus, this is **not** a valid merger for a group mean. The right way is to store intermediate state **`(sum,count)`**, combine two states by adding `sum` and `count`, and compute `sum/count` at the end. Where appropriate, use built-in statistical collectors (`averagingInt`/`averagingLong` with grouping), understanding their floating-point policy.

## 14. Testing the Contract Systematically

A simple triple check:

~~~java
static <T> boolean associative(
        java.util.function.BinaryOperator<T> op,
        T a, T b, T c) {
    T left = op.apply(op.apply(a, b), c);
    T right = op.apply(a, op.apply(b, c));
    return java.util.Objects.equals(left, right);
}
~~~

Example:

~~~java
System.out.println(associative(Integer::sum, 10, 5, 2)); // true
System.out.println(associative((a, b) -> a - b, 10, 5, 2)); // false
~~~

This check only **finds a counterexample**; it does not prove associativity for all values. Expand testing across varied dataset sizes, boundary values, negatives, zero, large numbers, nulls, duplicate keys, and the ordered/unordered combinations your application supports.

For a properly designed merger:

~~~java
var seq = sales.stream().collect(
        Collectors.toUnmodifiableMap(
                Sale::category, Sale::quantity, Integer::sum));

var par = sales.parallelStream().collect(
        Collectors.toUnmodifiableMap(
                Sale::category, Sale::quantity, Integer::sum));

System.out.println(seq.equals(par)); // true
~~~

`Map.equals` compares key/value mappings without depending on entry order. With a non-associative merge, `seq.equals(par)` happening to be true on a single run **does not** prove the merger is safe.

Other good checks:

- **Associativity** across multiple triples `a,b,c`.
- Mappers and merger do not mutate the source or shared state.
- Explicit handling of `null` and exceptions.
- If values contain mutable structures, verify ownership and desired immutability level.
- Do not assume speed, runtime class, or Map iteration order.
- If using floating-point numbers, specify precision/tolerance or use an appropriate numeric type.

## 15. Complete Verified Java 17+ Program

Create the file **`ParallelMapMergeDemo.java`** with the following contents:

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.function.BinaryOperator;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

public class ParallelMapMergeDemo {
    record Sale(String category, int quantity, String label) {}

    static <T> void check(String name, T left, T right) {
        if (!left.equals(right)) {
            throw new AssertionError(
                    name + " not equivalent: " + left + " vs " + right);
        }
        System.out.println(name + "=equivalent");
    }

    public static void main(String[] args) {
        var sales = List.of(
                new Sale("books", 4, "A"),
                new Sale("games", 8, "X"),
                new Sale("books", 3, "B"),
                new Sale("books", 2, "C"));

        var sequential = sales.stream().collect(
                Collectors.toUnmodifiableMap(
                        Sale::category, Sale::quantity, Integer::sum));
        var parallel = sales.parallelStream().collect(
                Collectors.toUnmodifiableMap(
                        Sale::category, Sale::quantity, Integer::sum));
        check("sum", sequential, parallel);
        System.out.println("books=" + parallel.get("books"));
        System.out.println("games=" + parallel.get("games"));

        try {
            parallel.put("bonus", 1);
        } catch (UnsupportedOperationException ex) {
            System.out.println("map update blocked");
        }

        var max = sales.parallelStream().collect(
                Collectors.toUnmodifiableMap(
                        Sale::category, Sale::quantity, Integer::max));
        System.out.println("max books=" + max.get("books"));

        var names = sales.parallelStream().collect(
                Collectors.toUnmodifiableMap(
                        Sale::category, Sale::label, (a, b) -> a + "|" + b));
        System.out.println("labels books=" + names.get("books"));

        BinaryOperator<Integer> subtract = (a, b) -> a - b;
        System.out.println("subtract left=" +
                subtract.apply(subtract.apply(10, 5), 2));
        System.out.println("subtract right=" +
                subtract.apply(10, subtract.apply(5, 2)));

        BinaryOperator<Double> sumDouble = Double::sum;
        System.out.println("double left=" +
                sumDouble.apply(sumDouble.apply(1.0e16, -1.0e16), 1.0));
        System.out.println("double right=" +
                sumDouble.apply(1.0e16, sumDouble.apply(-1.0e16, 1.0)));

        var countItems = IntStream.range(0, 1000).parallel()
                .boxed()
                .collect(Collectors.toUnmodifiableMap(
                        i -> i % 2 == 0 ? "even" : "odd",
                        i -> 1,
                        Integer::sum));
        System.out.println("even=" + countItems.get("even")
                + ", odd=" + countItems.get("odd"));

        var big = List.of(
                new BigDecimal("10000000000000000000"),
                new BigDecimal("2"),
                new BigDecimal("3")).parallelStream()
                .collect(Collectors.toUnmodifiableMap(
                        ignored -> "total",
                        item -> item,
                        BigDecimal::add));
        System.out.println("exact=" + big.get("total"));

        try {
            sales.parallelStream().collect(
                    Collectors.toUnmodifiableMap(
                            Sale::category, Sale::quantity));
        } catch (IllegalStateException ex) {
            System.out.println("duplicate key rejected");
        }
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac -encoding UTF-8 ParallelMapMergeDemo.java
java ParallelMapMergeDemo
~~~

**Exact stdout:**

~~~text
sum=equivalent
books=9
games=8
map update blocked
max books=4
labels books=A|B|C
subtract left=3
subtract right=7
double left=1.0
double right=0.0
even=500, odd=500
exact=10000000000000000005
duplicate key rejected
~~~

### 15.1. Result Explanation

1. **`sum=equivalent`**: `sequential.equals(parallel)` holds for this data and `Integer::sum`; verified by Map entries, not iteration order.
2. **`books=9`, `games=8`**: `books` sums `4+3+2`; `games` has a single value `8`.
3. **`map update blocked`**: `toUnmodifiableMap` rejects `put` with `UnsupportedOperationException`.
4. **`max books=4`**: max selection is associative and independent of grouping.
5. **`labels books=A|B|C`**: string concatenation is associative though not commutative; the `List` source is ordered.
6. **`subtract left=3` and `subtract right=7`**: non-associative counterexample computed directly rather than relying on an unstable parallel partition.
7. **`double left=1.0` and `double right=0.0`**: floating-point rounding makes the outcome depend on grouping.
8. **`even=500, odd=500`**: parallel run over 1000 elements with `Integer::sum` produces exact counts.
9. **`exact=10000000000000000005`**: `BigDecimal::add` without rounding gives the exact decimal value.
10. **`duplicate key rejected`**: the two-mapper overload rejects key collisions.

To keep stdout deterministic, the program **does not print** subtraction run through a parallel map collector or the iteration order of resulting Maps. It only prints contract conditions or explicitly calculated counterexample values.

## 16. Common Pitfalls

| Mistake | Problem | Fix |
| --- | --- | --- |
| Any two-arg merger is automatically parallel-safe | Does not prove associativity. | Check `op(op(a,b),c) == op(a,op(b,c))`. |
| Using subtraction in `mergeFunction` and trusting the result | Grouping can change the result. | Aggregate sums by addition, subtract once at a meaningful final step. |
| Using `(a+b)/2` for group means | Non-associative; drops partition weights. | Combine `(sum,count)` and divide once. |
| Using `Double::sum` while expecting bit-identical results | Rounding depends on grouping. | Define tolerance or use an exact model. |
| Confusing associativity with commutativity | String joining is associative yet order-sensitive. | Use an ordered stream when needed, or a commutative operation. |
| Assuming merger only receives raw initial values | Parallel combiner may merge intermediate totals. | Design mergers to accept any valid accumulated results. |
| Merger increments an external counter/Map for "logging" | Side effects depend on execution schedule. | Use pure functions and separate metrics. |
| Merger returns `null` to "ignore" | `Map.merge` may delete the key. | Use explicit exclusion policies, avoid ambiguous nulls. |
| Forgetting the 3-arg overload on duplicate keys | `IllegalStateException`. | Define a merge policy when duplicates exist. |
| Thinking an unmodifiable Map makes all values immutable | Mutable values can still be modified. | Design immutable values / defensive copies. |
| Comparing Maps via `toString()` | Key order is not guaranteed. | Use `Map.equals`, `get(key)`. |
| Assuming parallel is always faster | Splitting/merging maps has overhead. | Benchmark on realistic workloads. |

## 17. Exercises and Answers

**Question 1.** Are the following two mergers associative?

~~~java
BinaryOperator<Integer> plus = Integer::sum;
BinaryOperator<Integer> minus = (a, b) -> a - b;
~~~

**Answer:** `plus` is associative in Java `int` arithmetic (though values can overflow). `minus` is not; the triple `10,5,2` yielded `3` and `7`.

**Question 2.** Is `(a,b)->a+"|"+b` associative and commutative?

**Answer:** It is associative but not commutative. To keep strings in source order, you need the pipeline/collector's encounter-order contract. With an unordered source, do not assume a fixed value order.

**Question 3.** Why might `mergeFunction` receive a value already aggregated from multiple records?

**Answer:** Parallel Streams build intermediate maps per partition, and `Collector.combiner` merges them. A key's value in an intermediate map may already have been merged multiple times.

**Question 4.** Do you need to declare an identity value of `0` when using `Integer::max`?

**Answer:** No. `toUnmodifiableMap` accumulates into a Map container, where the empty map is the container-level identity; the merger resolves value collisions and takes no explicit identity value.

**Question 5.** Why does `Double::sum` not guarantee the same result across different reduction trees?

**Answer:** Floating-point arithmetic rounds on each addition. `(1e16-1e16)+1` and `1e16+(-1e16+1)` evaluate to `1.0` and `0.0` respectively.

**Question 6.** Should you use `AtomicInteger` in a merger to prioritize records by call count?

**Answer:** No. Atomic only makes counter updates thread-safe, whereas invocation count and call order are not part of the reduction contract.

**Question 7.** What happens when mapped keys collide and no merger is passed to `toUnmodifiableMap`?

**Answer:** The two-argument collector throws `IllegalStateException`. If duplicate keys are valid, use the three-argument overload with an associative merger.

**Question 8.** If the merger returns `null`, is a `null` value written into the resulting Map?

**Answer:** No. Under `Map.merge` semantics, `null` from the remapping function can delete the mapping; do not use it as a way to "store a null value" in an unmodifiable Map.

**Question 9.** What checks are valid when comparing sequential vs. parallel execution?

**Answer:** `seq.equals(par)` and per-key/value checks, alongside property tests for associativity. Do not compare Map string representations or reference identity.

**Question 10.** Why does `parallelStream()` not mean you must use `toConcurrentMap`?

**Answer:** Parallel reduction can use independent containers and invoke `combiner`; concurrent collectors have a different contract. If an unmodifiable Map result is required, `toUnmodifiableMap` remains suitable as long as the merger is sound.

## 18. Project Adoption Checklist

- [ ] I chose the three-argument overload when mapped keys can collide.
- [ ] The merger handles **two intermediate values**, not only raw original records.
- [ ] I verified **associativity** over the valid data domain.
- [ ] I distinguished **associativity** from **commutativity** and checked encounter-order requirements.
- [ ] Key/value mappers and the merger have no unsafe side effects and do not mutate the Stream source.
- [ ] I do not depend on merger call counts, threads, or scheduling order.
- [ ] I know `null` values are rejected and how `Map.merge` handles a `null` returned by the merger.
- [ ] I have policies for integer overflow and floating-point rounding.
- [ ] I understand the resulting Map is unmodifiable, yet mutable values inside can still be modified.
- [ ] I do not use Map iteration order or `toString()` in result assertions.
- [ ] If exact decimals are required, I considered `BigDecimal` and avoided rounding on each merge step.
- [ ] I tested both sequential and parallel runs with heavy duplicate keys and boundary values.
- [ ] I only enable parallel execution after verifying correctness and benchmarking on realistic data.

## 19. Current Official References

- [Java SE 26 — `Collectors.toUnmodifiableMap`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html): three-argument overload, duplicate keys, `mergeFunction`, and null policy; API introduced in Java 10.
- [Java SE 25 — `Collector`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Collector.html): supplier, accumulator, combiner, finisher; identity and associativity constraints.
- [Java SE 26 — Stream package, Associativity](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html#Associativity): why reduction requires associativity for parallel partitioning.
- [Java SE 26 — `Map.merge`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html#merge(K,V,java.util.function.BiFunction)): merge contract and the case where the merger returns null.
- [Java SE 26 — `Stream`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html): encounter order, parallel, stateless/non-interfering.
- [Java SE 26 — `BigDecimal`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/math/BigDecimal.html): exact decimal arithmetic and `MathContext` when needed.
- [Java SE 26 — `Collectors.toConcurrentMap`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html): concurrent collector with a different purpose than an unmodifiable Map.

**Remember:** In Java Map Collectors, a parallel Stream is free to **split and combine** intermediate results. A reliable `mergeFunction` must be **associative**, free of schedule-dependent side effects, handle order properly when needed, and obey policies on `null`, duplicates, and numeric types. Never treat a single run returning the right value as proof that the merge contract is sound.
