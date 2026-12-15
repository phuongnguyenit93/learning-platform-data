# Identity, Associativity, and Non-Deterministic Update Ordering in Java 8+ Accumulation

An accumulation combines multiple elements into a single result: computing a sum, counting, finding min/max, merging lists, building a frequency map, concatenating strings, or grouping objects. When moving from a sequential loop to `Stream.reduce`, `Stream.collect`, or `parallelStream()`, three concepts form the foundation of correctness:

1. **Identity:** a starting value that must not alter the result of the combination operation, even when applied to individual parallel branches.
2. **Associativity:** changing parenthesization / how partial results are combined must not change the valid result.
3. **Update/execution order:** a stream having an **encounter order** does not mean callbacks will execute or update state in that order, especially in a parallel pipeline.

In Java 8, `reduce` and `collect` are designed so the source can be split into segments, partial results computed locally, and then combined; correctness depends on the **mathematical and stateful contracts** of the functions supplied by the programmer. This remains true in modern JDKs. Most illustrated APIs date from Java 8; the complete program at the end compiles with JDK 17+ using `javac --release 17`.

**Business contract before speed:** if you need an exact sum, result set, display order, or latest record, you must specify the result type and ordering requirements clearly. `parallel()` is not an automatic speed-up button for a computation relying on a shared mutable accumulation variable.

## 1. Where do sequential and parallel accumulation differ?

A sequential loop has an obvious update order:

~~~java
int sum = 0;
for (int number : Arrays.asList(1, 2, 3, 4)) {
    sum += number;
}
// sum = 10.
~~~

Converting to `Stream.reduce`:

~~~java
int sum = Arrays.asList(1, 2, 3, 4).stream()
    .reduce(0, Integer::sum);
// 10.
~~~

Running in parallel:

~~~java
int sum = Arrays.asList(1, 2, 3, 4).parallelStream()
    .reduce(0, Integer::sum);
// Still 10 when the operation satisfies the contract.
~~~

**Mental model** for data `[1, 2, 3, 4]`:

~~~text
Sequential: (((0 + 1) + 2) + 3) + 4 = 10

One valid split:
  group A = 0 + 1 + 2 = 3
  group B = 0 + 3 + 4 = 7
  result  = 3 + 7 = 10

Another valid split:
  group A = 0 + 1 = 1
  group B = 0 + 2 + 3 = 5
  group C = 0 + 4 = 4
  result  = (1 + 5) + 4 = 10
~~~

This is an *illustrative splitting model*, not a promise that the JVM will create those exact branches. Splitting, scheduling, and combining are implementation details free to vary. A valid identity and an associative combining operation ensure **the final result does not depend on the shape of the reduction tree**.

## 2. Identity: the initial value must be the unit element

For a binary combining operator `op`, the identity `e` must satisfy the condition over valid values:

~~~text
op(e, x) = x
op(x, e) = x
~~~

For an operation to have a **two-sided identity**, both equations must hold. For `Stream.reduce(identity, accumulator)`, the Javadoc specifically requires `identity` to satisfy `accumulator.apply(identity, t).equals(t)`; when splitting and combining in parallel, it is crucial that the identity is compatible with the entire operation and every branch.

| Operation | Valid identity | Why |
| --- | --- | --- |
| Integer addition | `0` | `0 + x = x + 0 = x` |
| Number multiplication | `1` | `1 × x = x × 1 = x` |
| String concatenation | `""` | `"" + s = s + "" = s` |
| List concatenation | Fresh empty list | Appending empty adds no elements |
| Set union | Empty set | Union with empty does not change set |
| Boolean OR | `false` | `false || x = x` |
| Boolean AND | `true` | `true && x = x` |
| Taking min | Domain-appropriate upper bound, or no identity | Identity must not alter result |
| Taking max | Domain-appropriate lower bound, or no identity | Identity must not alter result |

**Min/max require caution:** over the full `int` domain, `Integer.MAX_VALUE` can serve as identity for `Math::min` and `Integer.MIN_VALUE` for `Math::max`. However, if you need to distinguish an empty stream from a stream containing a value right at that bound, use `min(Comparator)`, `max(Comparator)`, or `reduce(BinaryOperator)` returning `Optional` instead of a fake sentinel value.

Empty streams expose identity behavior:

~~~java
int zero = Stream.<Integer>empty().reduce(0, Integer::sum);
// zero = 0.

Optional<Integer> none = Stream.<Integer>empty().reduce(Integer::sum);
// none.isPresent() = false.
~~~

`reduce(identity, op)` always yields a value of type `T` (even on empty input); `reduce(op)` has no explicit identity and returns `Optional<T>` to indicate absence of elements. Do not receive `0` from an empty stream and assume the real data contained `0`.

### Counterexample: using identity 100 for addition

~~~java
int wrongSequential = Stream.of(1, 2, 3)
    .reduce(100, Integer::sum);
// 106 under simple sequential folding.
~~~

However, `100` is not the identity for addition. If input is split into two parts `[1]` and `[2,3]` and each starts at 100:

~~~text
Group A    = 100 + 1 = 101
Group B    = 100 + 2 + 3 = 105
Combined   = 101 + 105 = 206
Sequential = 100 + 1 + 2 + 3 = 106
~~~

**The actual result of a `parallelStream().reduce(100,Integer::sum)` call is not guaranteed to be 206**; this simply demonstrates that a wrong identity causes different partitionings to yield different results. Do not explain that every parallel stream "always adds 100 twice": the number of segments and merge tree are implementation-dependent.

## 3. Associativity: regrouping without changing the answer

An operator `op` is associative when:

~~~text
op(op(a, b), c) = op(a, op(b, c))
~~~

For example, integer addition in a **non-overflowing** range:

~~~text
(10 + 3) + 2 = 10 + (3 + 2) = 15
~~~

Multiplication, min/max, and string concatenation are all associative operations under appropriate semantics. **Associativity does not mean commutativity.**

### Counterexample: subtraction

~~~java
int leftGrouping = (10 - 3) - 2; // 5.
int rightGrouping = 10 - (3 - 2); // 9.
~~~

Because `5 != 9`, subtraction **is not associative**. Writing:

~~~java
int result = Stream.of(10, 3, 2)
    .parallel()
    .reduce(0, (a, b) -> a - b); // VIOLATES reduce CONTRACT.
~~~

does not mean Java promises a correct result. If the requirement is "subtract all elements from the second onward from the first", you can process sequentially or convert it into an explicit signed-sum model (for instance taking the first element and subtracting the sum of the rest) after also defining the empty-stream case.

### Associative is different from commutative

String concatenation:

~~~text
("a" + "b") + "c" = "a" + ("b" + "c") = "abc"
"a" + "b" != "b" + "a"
~~~

String concatenation is **associative** but **not commutative**. If the stream **has an encounter order**, a valid reduction can still return elements in that order even when work is computed in parallel. For example:

~~~java
String s = Stream.of("a", "b", "c")
        .parallel()
        .reduce("", String::concat);
// "abc" for a source with encounter order.
~~~

You do not need to assume the combining function must be commutative for every parallel reduction; encounter order and `UNORDERED` determine whether element order may be reordered.

## 4. Mathematical associativity and floating-point numbers

Addition of `double` numbers can be **not strictly associative** at the bit level because every addition performs binary rounding:

~~~java
double left = (1e16 + -1e16) + 1.0;   // 1.0.
double right = 1e16 + (-1e16 + 1.0);  // 0.0.
~~~

In the second expression, `-1e16 + 1.0` rounds back to approximately `-1e16`, so adding `1e16` yields 0. This discrepancy can occur when summing many numbers grouped in different orders, even without a data race.

If reports require **exact decimal accuracy**, consider `BigDecimal` with explicit value construction and scale. `BigDecimal.add` **without passing a `MathContext` for intermediate rounding** performs exact decimal addition; when using a context that rounds at each operation, practical associativity can still be affected by precision/rounding. If totals can exceed `int`/`long`, use appropriate types and overflow-checking strategies.

Do not treat "parallel `double` sum differs by a few ulps" as a JVM bug and try to force callback order to match one accidental observation. Define tolerance, summation method, and accuracy requirements according to the domain.

## 5. Three forms of `Stream.reduce` to distinguish

`Stream<T>` provides three related overloads:

| Form | Return type | Key requirements |
| --- | --- | --- |
| `reduce(BinaryOperator<T>)` | `Optional<T>` | Associative accumulator, non-interfering with source |
| `reduce(T identity, BinaryOperator<T>)` | `T` | Valid identity; associative, stateless accumulator |
| `reduce(U identity, BiFunction<U,T,U>, BinaryOperator<U>)` | `U` | Identity for combiner; associative combiner compatible with accumulator |

All three are **terminal operations**, consuming the stream; the same stream instance cannot be reused after a terminal operation.

### 5.1. Form one: no explicit identity

~~~java
Optional<Integer> result = Stream.of(4, 8, 2)
        .reduce(Integer::sum);
// Optional[14].

Optional<Integer> empty = Stream.<Integer>empty()
        .reduce(Integer::sum);
// Optional.empty.
~~~

This is a good choice when the result of an empty collection means **non-existent** rather than `0`.

### 5.2. Form two: same data type

~~~java
int total = Stream.of(4, 8, 2)
        .reduce(0, Integer::sum);
// 14.

int product = Stream.of(4, 8, 2)
        .reduce(1, (a, b) -> a * b);
// 64.
~~~

Sums or products are associative within the modeled arithmetic range. Do not use `reduce(new ArrayList<>(), ...)` mutating a list inside the lambda to build a list, because this `reduce` expects a value-type identity and may split/combine.

### 5.3. Form three: accumulator with different element type

~~~java
List<String> words = Arrays.asList("java", "stream", "api");

int totalCharacters = words.parallelStream().reduce(
        0,
        (sum, word) -> sum + word.length(),
        Integer::sum);
// 13.
~~~

Here it is a `Stream<String>` while the result `U` is `Integer`. The accumulator folds a new element into the sum; the combiner merges two partial sums. The API's compatibility requirement (explained next) guarantees splitting the source does not corrupt the result.

In this simple case, a more readable form is usually:

~~~java
int totalCharacters = words.parallelStream()
        .mapToInt(String::length)
        .sum();
// 13.
~~~

Use the three-argument form when fusing mapping and reduction offers a concrete benefit or domain logic genuinely calls for it; do not assume it is "always faster".

## 6. Three-argument `reduce(identity, accumulator, combiner)`: compatibility contract

With result type `U` and source element `T`, Java requires:

~~~text
combiner(identity, u) = u

combiner(combiner(a, b), c)
    = combiner(a, combiner(b, c))

combiner(u, accumulator(identity, t))
    = accumulator(u, t)
~~~

The final equation is **compatibility between combiner and accumulator**. If branches use the accumulator to compute partial sums and then the combiner uses a different operation, the result can be wrong even if each function individually looks reasonable.

Valid example for total string length:

~~~java
int totalLength = words.parallelStream().reduce(
    0,
    (subtotal, word) -> subtotal + word.length(),
    Integer::sum);
~~~

Check assuming `u = 7`, `t = "java"`:

~~~text
accumulator(identity=0, "java") = 4
combiner(7, 4) = 11

accumulator(7, "java") = 11
=> Both sides are compatible.
~~~

**Common mistake:** the accumulator adds `subtotal + word.length()`, while the combiner multiplies the two results. Even though multiplication is associative with identity 1, it is **incompatible** with an accumulator designed to sum lengths; parallel splitting produces a different answer from sequential execution.

The identity element must also carry the right semantics when accumulating a first element:

~~~java
// CORRECT: identity = 0, combiner = addition.
int chars = words.parallelStream().reduce(
    0, (sum, w) -> sum + w.length(), Integer::sum);

// WRONG: identity = 1, combiner = addition, because 1 is not an identity.
int wrong = words.parallelStream().reduce(
    1, (sum, w) -> sum + w.length(), Integer::sum);
~~~

The variable `wrong` is a **counterexample**; never use it as a business result; the JVM makes no promise that its value matches sequential execution because the contract was violated.

### Accumulators must be non-interfering and stateless

Beyond mathematical formulas, functions passed to Streams must be **non-interfering** (do not modify the data source being traversed unless the source is specifically designed for concurrent modification) and **stateless** (do not rely on external mutable state). For example:

~~~java
int sum = numbers.parallelStream()
    .reduce(0, Integer::sum);
~~~

meets the goal better than:

~~~java
// DO NOT USE: accumulator has a side effect on shared state.
AtomicInteger counter = new AtomicInteger();
int sum = numbers.parallelStream()
    .reduce(0, (partial, x) -> {
        counter.incrementAndGet();
        return partial + x;
    }, Integer::sum);
~~~

Even if `AtomicInteger` avoids lost updates on the counter variable, the code still relies on a side effect outside the reduction result contract; some pipelines can optimize away callbacks, and execution order/threads are not guaranteed. If you need a computed value, **return it via the reduction**; if you need an independent metric, design observability with proper scope and concurrency.

## 7. Mutable reduction: `collect` differs from `reduce`

`reduce` is **value-based** folding: each step produces a semantically new or immutable value `U`. `collect` is designed for **mutable accumulation**: using a container such as `ArrayList`, `HashMap`, or a dedicated mutable statistics object, inserting elements into containers, and merging local containers.

Three arguments of `Stream.collect`:

~~~java
<R> R collect(
    Supplier<R> supplier,
    BiConsumer<R, ? super T> accumulator,
    BiConsumer<R, R> combiner)
~~~

This is a conceptual signature; in `Stream`'s exact generic declaration, `R` is also the method's type parameter.

Three roles:

- **`supplier`:** creates a **fresh** empty container for each result group when needed.
- **`accumulator`:** adds an element `T` into container `R`.
- **`combiner`:** merges elements from the second container into the first container.

Valid example:

~~~java
List<String> values = Arrays.asList("java", "stream", "api");

List<String> result = values.parallelStream().collect(
    ArrayList::new,
    ArrayList::add,
    ArrayList::addAll);
// [java, stream, api] for a List source with encounter order.
~~~

`collect` can split the source, supply local `ArrayList`s, add elements, and merge **without multiple threads mutating the same shared list**. That is why a non-thread-safe `ArrayList` can still be a valid container for a **non-concurrent** collector, provided the implementation maintains thread confinement per the `Collector` contract.

### Why not use a mutable identity with `reduce`?

**Counterexample to avoid:**

~~~java
List<String> identity = new ArrayList<>();

List<String> wrong = values.parallelStream().reduce(
    identity,
    (acc, word) -> {
        acc.add(word);
        return acc;
    },
    (left, right) -> {
        left.addAll(right);
        return left;
    });
~~~

This snippet may compile, yet **violates the reduction contract**: `identity` is a mutable instance **shared as the starting input** across accumulations, and the lambda mutates that object. In parallel reduction, splitting/combining can cause the same list to be mutated from multiple branches, duplicating elements or producing unstable results. Never run this sample expecting stdout as a "guaranteed behavior".

Use `collect` or a standard `Collector` instead:

~~~java
List<String> safe = values.parallelStream()
        .collect(Collectors.toList());
// Preserves encounter order when the stream is ordered.
~~~

**Note on `Collectors.toList()`:** the documentation makes no guarantee on the exact `List` implementation type, mutability, or thread safety of the **returned result**. If you specifically need an `ArrayList`, use `Collectors.toCollection(ArrayList::new)`. `Stream.toList()` was added in Java 16 and returns an unmodifiable `List`; do not confuse it with `Collectors.toList()` when targeting Java 8 APIs.

## 8. Identity and associativity contracts of `Collector`

A `Collector<T, A, R>` describes four functions:

~~~text
supplier:    () -> A          creates accumulator container
accumulator: (A, T) -> void   adds element to container
combiner:    (A, A) -> A      merges two containers
finisher:    A -> R           final result (may be identity)
~~~

There are also `Characteristics` such as `CONCURRENT`, `UNORDERED`, and `IDENTITY_FINISH`. The key **laws**:

**Identity law:** for a partial accumulator `a`, combining with a **fresh empty** container must yield an **equivalent** result:

~~~text
a ≡ combiner(a, supplier())
~~~

**Associativity law:** processing all elements sequentially versus splitting into branches, accumulating, and combining containers must yield equivalent results:

~~~text
a1 = supplier()
accumulate(a1, t1)
accumulate(a1, t2)
r1 = finish(a1)

a2 = supplier()
accumulate(a2, t1)

a3 = supplier()
accumulate(a3, t2)

r2 = finish(combine(a2, a3))

=> r1 ≡ r2
~~~

Equivalence is generally defined via `equals`; for an `UNORDERED` collector, equivalence can **disregard order** when order is not part of the result contract.

### Valid custom Collector

~~~java
Collector<String, ?, List<String>> listCollector =
    Collector.of(
        ArrayList::new,
        ArrayList::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        });

List<String> list = values.parallelStream().collect(listCollector);
~~~

This example uses `java.util.stream.*` and `java.util.*`. `supplier` creates a fresh list; `accumulator` appends each element; `combiner` joins left to right. The combiner returns `left` after merging; the code does not attempt to reuse `right` after its contents have been moved into `left`.

**Do not declare this collector `CONCURRENT`**, because `ArrayList` is not safe when multiple threads concurrently call the accumulator on the **same container**. A collector being usable with parallel streams **does not mean it is a concurrent collector**.

### Combiner mistakes

~~~java
// WRONG: discards the right part during merge.
(left, right) -> left

// WRONG if the result requires left -> right order:
// reverses the order of partitions.
(left, right) -> {
    right.addAll(left);
    return right;
}
~~~

When merging to build an ordered `List`, the combiner must concatenate partial results following encounter order. Given two partitions `[a,b]` and `[c,d]`, the valid result is `[a,b,c,d]`; reversing to `[c,d,a,b]` is wrong for an order-preserving collector.

### How important is a fresh supplier?

~~~java
// WRONG: every supplier invocation returns the exact same shared list.
List<String> shared = new ArrayList<>();
Supplier<List<String>> wrongSupplier = () -> shared;
~~~

For a non-concurrent collector, each supplied container must be fresh and isolated so the implementation can manage partitions. A supplier returning the same shared state destroys isolation. Use `ArrayList::new` or `() -> new ArrayList<>()`.

## 9. `Collector.Characteristics` do not override mathematical laws

| Characteristic | True meaning | Does NOT mean |
| --- | --- | --- |
| `CONCURRENT` | Accumulator can be called concurrently on the same result container | Every parallel collector automatically updates one shared container concurrently |
| `UNORDERED` | Result does not promise to preserve encounter order | Can arbitrarily corrupt the element set or sum |
| `IDENTITY_FINISH` | Finisher is the identity function and may be elided | Can arbitrarily mutate or share inputs |

According to the Stream documentation, a **concurrent reduction** can be used when:

1. The stream runs in parallel.
2. The collector has `CONCURRENT`.
3. **The stream is unordered OR the collector has `UNORDERED`**.

Therefore, `CONCURRENT` alone does not mean a concurrent reduction will run for every ordered stream. For an ordered stream with a `CONCURRENT` collector that is **not `UNORDERED`**, the implementation may still use partition-and-combine to preserve order constraints.

Do not attach `IDENTITY_FINISH` if the finisher actually transforms the accumulator from type `A` to type `R` (e.g., wrapping into a different summary object), because casting/eliding the finisher can fail with type errors. Do not attach `UNORDERED` to a collector expected to produce a `List` in encounter order.

## 10. Encounter order vs. callback execution order

For Streams, there are at least three distinct notions of order:

- **Encounter order:** the logical order defined by the source and operations. `List`/arrays have an encounter order; `HashSet` does not promise encounter order. `sorted` imposes an order; `unordered()` removes the ordering constraint.
- **Execution order:** the actual chronological order in which `map`/`filter`/`forEach` and accumulator branches are **invoked**. A parallel pipeline can interleave across multiple threads.
- **Result order:** the guaranteed order of the **terminal operation's result**. An ordered collector can reconstruct the result in encounter order even when per-element steps execute out of order.

Example:

~~~java
List<Integer> source = Arrays.asList(1, 2, 3, 4, 5, 6);

List<Integer> orderedResult = source.parallelStream()
    .map(x -> x * 2)
    .collect(Collectors.toList());
// [2, 4, 6, 8, 10, 12].
~~~

**Do not infer from an ordered result list that `map` was called strictly on 1, then 2, then 3 ...**. The implementation may compute `map(5)` before `map(2)` and still assemble the final `List` in encounter order.

### `forEach` and `forEachOrdered`

~~~java
source.parallelStream().forEach(System.out::println);
~~~

`forEach` **does not guarantee update order**; printed output can vary across runs, and callbacks can execute on multiple threads. Never expect deterministic linear `1→6` stdout for that pipeline.

~~~java
source.parallelStream().forEachOrdered(System.out::println);
~~~

`forEachOrdered` enforces **encounter order** when the stream is ordered; with the `List` source above, printed values follow `1→6`. However, it **does not promise to use the same thread**, and forcing side-effect ordering can reduce parallel speedup.

Even when the goal is an ordered `List`, the better approach is usually:

~~~java
List<Integer> values = source.parallelStream()
    .collect(Collectors.toList());
~~~

rather than `forEachOrdered(result::add)` into an external variable. `collect` makes container ownership and merging rules explicit; external side effects make designs harder to test.

## 11. `peek` and `map` with side effects: do not trust update counts

The Stream Javadoc advises that behavioral parameters be **stateless and non-interfering**. In some pipelines, the implementation can elide intermediate operations entirely if they do not affect the terminal result. Thus:

~~~java
AtomicInteger observed = new AtomicInteger();

long count = Stream.of("a", "b", "c")
        .peek(x -> observed.incrementAndGet())
        .count();
~~~

Never use `observed.get()` as the business count of processed elements. Given a sized source and terminal `count()`, the JVM can compute the count directly without executing every `peek`. `AtomicInteger` makes increments thread-safe, **not mandatory for side-effect callbacks**.

Use:

~~~java
long count = Stream.of("a", "b", "c").count();
// 3.
~~~

If debug logging is needed, `peek` can be useful, provided you understand that observed behavior depends on pipeline optimizations and other stages. For terminal operations `forEach` and `forEachOrdered`, the action itself is the direct purpose of the operation, though ordering and concurrency must still match the contract.

Use `LongAdder` or `AtomicInteger` for **independent counters** where systems genuinely require them, not as a substitute for result reduction.

## 12. Shared accumulation variables: thread safety does not mean correctness

A local variable in a sequential loop is a valid accumulator:

~~~java
int total = 0;
for (int value : numbers) {
    total += value;
}
~~~

When switching to a parallel stream:

~~~java
// WRONG: never use a shared int as an accumulator in parallel forEach.
int[] total = {0};
numbers.parallelStream().forEach(x -> total[0] += x);
~~~

`total[0] += x` is a read-modify-write operation and **is not atomic**: multiple threads can read the same stale value, overwrite each other's updates, and lose updates. Even if a small test passes once, the code still contains a data race. A single-element array merely bypasses the `final`/effectively-final lambda capture rule; **it creates zero thread safety**.

### 12.1. `volatile` does not make an increment atomic

~~~java
// Example illustrating a conceptual bug in a class with a field:
volatile int count;

// count++ is not an atomic operation.
~~~

`volatile` provides visibility/happens-before properties under the Java Memory Model, whereas `++` involves separate read, add, and write steps. To update a counter atomically, use `AtomicInteger.incrementAndGet()`, `AtomicLong.addAndGet(...)`, or `LongAdder.add(...)` as appropriate.

### 12.2. When are `AtomicLong`/`LongAdder` useful?

- **`AtomicLong`:** atomic add/fetch operations, suitable for counting outside a stream when shared state is genuinely needed; `getAndAdd`/`addAndGet` can be used. However, if the goal is summing a fixed stream, `mapToLong(...).sum()` or `reduce` is clearer.
- **`LongAdder`:** optimized to reduce contention on hot counters updated by many threads. `sum()` is not an **atomic snapshot** during concurrent updates, so do not use it where an instantaneous consistent committed sum is required under load.
- **`ConcurrentHashMap`:** per-key updates with `compute`/`merge` can be safe if used per contract; this does not imply values read out are ordered, nor does it make a non-associative operation valid.

Do not add a thread-safe counter merely to make mutations inside `map`/`peek` "safe enough"; correctness also depends on **whether** the callback runs, **how many times** it runs, and whether order affects the result.

### 12.3. Accumulating into `synchronizedList` does not preserve order

~~~java
List<Integer> output = Collections.synchronizedList(new ArrayList<>());

numbers.parallelStream().forEach(output::add);
~~~

List insertions are synchronized, preventing races on internal structure, yet **insertion order is still not guaranteed to match encounter order**. The output can be a permutation of the input without losing elements.

To obtain a `List` in source order, use:

~~~java
List<Integer> output = numbers.parallelStream()
        .collect(Collectors.toList());
~~~

If order does not matter, use a collector/collection with matching semantics and compare in an order-independent manner; never rely on a single run to "prove" ordering.

## 13. `groupingByConcurrent`, `CONCURRENT`, and observed order

Java includes standard collectors for grouped reduction:

~~~java
List<String> colors =
    Arrays.asList("red", "blue", "red", "green", "blue", "red");

ConcurrentMap<String, Long> counts = colors.parallelStream()
    .collect(Collectors.groupingByConcurrent(
        Function.identity(), Collectors.counting()));
~~~

For this data, the frequency table means:

~~~text
blue  -> 2
green -> 1
red   -> 3
~~~

**Do not print `counts.toString()` directly and expect a fixed key order**: `ConcurrentHashMap` does not promise sorted iteration order. If stable output is needed for tests or UI:

~~~java
System.out.println(new TreeMap<>(counts));
// {blue=2, green=1, red=3}
~~~

`groupingByConcurrent` is a concurrent, unordered collector returning `ConcurrentMap`. However, **do not assume every `List` grouped per key preserves source order**. If value order matters, consider `groupingBy` with an ordered source, or collect and sort by a well-defined field.

Key points to remember:

1. A concurrent collector allows multiple threads to update **the same result container**, avoiding separate maps per branch.
2. A concurrent collector does not promise that nested structures inside the map can be concurrently modified by clients **after `collect` finishes**; check the result's contract.
3. `groupingByConcurrent(..., counting())` fits well when only per-key frequencies are needed without key ordering.
4. `groupingBy(...)` returns `Map` and merges per-branch maps, which can incur merge cost in parallel; do not assume `groupingByConcurrent` is always faster without measuring on real data.
5. Results can be **equivalent by key and count** even when update order per key is non-deterministic.

### Where does each update happen?

With a non-concurrent collector, the stream framework can maintain per-partition containers and merge them. With a concurrent collector eligible for concurrent reduction, the framework can insert elements directly into a shared map. These are **two distinct mechanisms**; collector authors must declare accurate characteristics so the framework acts properly, never slapping `CONCURRENT` on a non-thread-safe container to "force performance".

## 14. Order-preserving results: associative does not mean freely reversible

Concatenating `List`s is **associative**:

~~~text
([a] + [b]) + [c] = [a] + ([b] + [c]) = [a,b,c]
~~~

Yet concatenation is not commutative:

~~~text
[a] + [b] = [a,b]
[b] + [a] = [b,a]
~~~

Therefore, for an encounter-ordered `List`, **the combiner must preserve left-to-right order**. In a collector:

~~~java
(left, right) -> {
    left.addAll(right);
    return left;
}
~~~

merging in partition order differs from reversing with `right.addAll(left)`. If using `unordered()` for optimization, do so only when **business logic genuinely does not need order**. `unordered()` is not a fix for a collector with a race condition.

### What does needing a "latest" element mean?

If `latest` means the element with the largest timestamp, **do not use "whichever element was updated last in a parallel `forEach`"** to infer latest. Which thread finishes last reflects execution scheduling, not timestamps or encounter order.

~~~java
Optional<Event> latest = events.stream()
        .max(Comparator.comparing(Event::getOccurredAt));
~~~

This snippet illustrates an application-defined `Event` class whose `getOccurredAt()` method returns an ordered time type (such as `Instant`). If timestamps can tie, add a tie-breaker on ID/sequence for a unique, deterministic result.

If you need the **last element in encounter order** of an ordered stream, preserve encounter order and pick an algorithm with a clear contract. Do not apply `unordered()` and expect a terminal operation to recover discarded order.

## 15. Designing custom accumulators: verify every law

Before deploying a custom collector on real data, verify its properties with a small test suite:

**Identity with empty container**

~~~text
accumulate([a,b]) = [a,b]
combine([a,b], emptyList) = [a,b]
=> valid.
~~~

**Associativity / split equivalence**

~~~text
Single pass: add(a), add(b), add(c) => [a,b,c]

Split:
  left: add(a), add(b) => [a,b]
  right: add(c)       => [c]
  combine(left,right) => [a,b,c]

=> equivalent to single pass.
~~~

**Non-shared supplier**

~~~java
// CORRECT:
Supplier<List<String>> supplier = ArrayList::new;

// WRONG: all calls return one shared object.
List<String> shared = new ArrayList<>();
Supplier<List<String>> wrong = () -> shared;
~~~

**Accurate characteristics**

~~~text
Mutable ArrayList accumulator:
    works normally in parallel collect
    but MUST NOT carry the CONCURRENT characteristic.

Safely designed ConcurrentHashMap accumulator:
    can consider CONCURRENT if the full contract also holds.
    if result needs no encounter order, consider UNORDERED.
~~~

**Finisher**

If the finisher simply returns the accumulator itself at completion, `IDENTITY_FINISH` can be used. If the finisher converts a mutable container into an immutable summary, let the finisher run and **do not** declare `IDENTITY_FINISH`.

### A manual sanity check for the combiner

~~~java
List<String> left = new ArrayList<>(Arrays.asList("a", "b"));
List<String> right = new ArrayList<>(Collections.singletonList("c"));

left.addAll(right);
System.out.println(left);
// [a, b, c].
~~~

This is a basic check, not sufficient for every case. Also test empty sources, single-element sources, the same data split across many partitions, duplicate elements, and domain edge cases.

## 16. Integer correctness under overflow

`Integer::sum` is associative over **32-bit `int` integers with wrap-around addition**. However, if a system computes a mathematical sum of money, overflow produces wrong numbers even if results remain bit-level consistent. For instance, `Integer.MAX_VALUE + 1` cannot be represented as a positive `int`.

Solutions:

- If the sum fits safely in `long`, use `mapToLong(...).sum()` or `reduce(0L, Long::sum)`.
- If overflow is unacceptable, use `Math.addExact` and handle `ArithmeticException`, or use `BigInteger` when the range is very large.
- For money, pick an exact decimal or small-unit integer representation (`BigDecimal` or smallest-unit integers) with explicit scale/rounding policies; never use `double` when exact reconciliation is needed.
- Regardless of type, verify identity and combiner compatibility. A wider numeric type **does not fix** a side-effecting accumulator or non-associative combiner.

## 17. Performance and observability

A parallel stream can be faster, slower, or comparable to sequential execution depending on data size, per-element work cost, split/merge overhead, `Spliterator` divisibility, core count, and contention. There is no guarantee that `parallel()` automatically speeds things up.

Good practices:

- Measure with warmed-up benchmarks and representative data; for serious Java benchmarking, use a dedicated tool such as JMH.
- Avoid heavy logging or I/O inside `map`, `filter`, `reduce`, or `combiner` that defeats parallelism.
- Do not infer encounter order from log order.
- Do not mark a collector `CONCURRENT` merely to skip merging; the container must genuinely support concurrent accumulation.
- Over `forEachOrdered`, when the goal is simply producing a result `List`, `collect` usually has a clearer contract and optimizes better.
- Testing with `parallelStream()` **does not guarantee** every race condition will surface in a single run. Verify laws and thread-safety assumptions upfront.

## 18. Complete Java program: verifying accumulation laws

Create the file **`AccumulatorLawsDemo.java`**. The code is standalone, uses only APIs available since Java 8, compiles/runs on JDK 17+, and needs no external libraries.

Design notes for the example:

- Printed outputs come from valid `reduce`/`collect` operations and fixed data.
- Wrong-identity and non-associative subtraction cases are computed via **two explicit illustrative groupings**, independent of non-deterministic parallel stream scheduling.
- `forEach` does not print thread-scheduling order; it collects all elements into a `ConcurrentLinkedQueue` and **sorts before printing**, yielding stable stdout. `forEachOrdered` demonstrates preserved encounter order on an ordered source.
- The concurrent frequency map is copied into a `TreeMap` **solely for display** with deterministic key order.
- `check(...)` assertions throw `AssertionError` if expectations fail; the final `all checks passed` line prints only when every check passes.

~~~java
import java.util.*;
import java.util.concurrent.*;
import java.util.function.*;
import java.util.stream.*;

public final class AccumulatorLawsDemo {
    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        List<Integer> numbers = Arrays.asList(1, 2, 3, 4, 5, 6);
        List<String> words = Arrays.asList("java", "stream", "api");

        int sequentialSum = numbers.stream().reduce(0, Integer::sum);
        int parallelSum = numbers.parallelStream().reduce(0, Integer::sum);
        int product = numbers.parallelStream().reduce(1, (a, b) -> a * b);
        boolean optionalPresent = Stream.<Integer>empty()
                .reduce(Integer::sum).isPresent();
        int emptySum = Stream.<Integer>empty().reduce(0, Integer::sum);

        System.out.println("sum sequential: " + sequentialSum);
        System.out.println("sum parallel: " + parallelSum);
        System.out.println("product parallel: " + product);
        System.out.println("empty reduce Optional present: " + optionalPresent);
        System.out.println("empty reduce with identity: " + emptySum);

        int wrongSequential = 100 + 1 + 2 + 3;
        int wrongSplit = (100 + 1) + (100 + 2 + 3);
        System.out.println("wrong identity sequential model: " + wrongSequential);
        System.out.println("wrong identity split model: " + wrongSplit);
        System.out.println("subtraction left grouping: " + ((10 - 3) - 2));
        System.out.println("subtraction right grouping: " + (10 - (3 - 2)));

        int mapped = words.parallelStream().reduce(
                0, (sum, word) -> sum + word.length(), Integer::sum);
        System.out.println("three-arg reduce length: " + mapped);
        System.out.println("mapToInt sum length: " +
                words.parallelStream().mapToInt(String::length).sum());

        String joined = Stream.of("a", "b", "c")
                .parallel().reduce("", String::concat);
        System.out.println("parallel ordered concatenation: " + joined);

        List<String> collected = words.parallelStream()
                .collect(ArrayList::new, ArrayList::add, ArrayList::addAll);
        List<String> collectedWithStandard = words.parallelStream()
                .collect(Collectors.toList());
        System.out.println("collect three args: " + collected);
        System.out.println("collect toList: " + collectedWithStandard);

        List<String> usingCustomCollector = words.parallelStream().collect(
                Collector.of(
                    () -> new ArrayList<String>(),
                    ArrayList::add,
                    (left, right) -> { left.addAll(right); return left; }));
        System.out.println("custom collector: " + usingCustomCollector);

        ConcurrentMap<String, Long> counts = Arrays.asList(
                "red", "blue", "red", "green", "blue", "red")
                .parallelStream()
                .collect(Collectors.groupingByConcurrent(
                        Function.identity(), Collectors.counting()));
        System.out.println("concurrent counts sorted keys: " +
                new TreeMap<>(counts));

        Queue<Integer> observed = new ConcurrentLinkedQueue<>();
        numbers.parallelStream().forEach(observed::add);
        List<Integer> sortedObserved = new ArrayList<>(observed);
        Collections.sort(sortedObserved);
        System.out.println("parallel forEach observed sorted: " + sortedObserved);

        List<Integer> orderedEffects =
                Collections.synchronizedList(new ArrayList<>());
        numbers.parallelStream().forEachOrdered(orderedEffects::add);
        System.out.println("parallel forEachOrdered: " + orderedEffects);

        double left = (1e16 + -1e16) + 1.0;
        double right = 1e16 + (-1e16 + 1.0);
        System.out.println("floating left group: " + left);
        System.out.println("floating right group: " + right);

        check(sequentialSum == 21 && parallelSum == 21, "addition reduction");
        check(product == 720, "multiplication reduction");
        check(!optionalPresent && emptySum == 0, "empty reduction");
        check(wrongSequential != wrongSplit, "wrong identity demonstrator");
        check(mapped == 13, "reduce accumulator compatibility");
        check(joined.equals("abc"), "ordered concat");
        check(collected.equals(words)
                && collectedWithStandard.equals(words)
                && usingCustomCollector.equals(words), "encounter order");
        check(counts.get("red") == 3L && counts.get("blue") == 2L
                && counts.get("green") == 1L, "concurrent counting");
        check(sortedObserved.equals(numbers) && observed.size() == 6,
                "parallel forEach values");
        check(orderedEffects.equals(numbers), "forEachOrdered encounter order");
        check(left != right, "floating grouping caution");
        System.out.println("all checks passed");
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 -encoding UTF-8 AccumulatorLawsDemo.java
java AccumulatorLawsDemo
~~~

**Verified exact stdout output:**

~~~text
sum sequential: 21
sum parallel: 21
product parallel: 720
empty reduce Optional present: false
empty reduce with identity: 0
wrong identity sequential model: 106
wrong identity split model: 206
subtraction left grouping: 5
subtraction right grouping: 9
three-arg reduce length: 13
mapToInt sum length: 13
parallel ordered concatenation: abc
collect three args: [java, stream, api]
collect toList: [java, stream, api]
custom collector: [java, stream, api]
concurrent counts sorted keys: {blue=2, green=1, red=3}
parallel forEach observed sorted: [1, 2, 3, 4, 5, 6]
parallel forEachOrdered: [1, 2, 3, 4, 5, 6]
floating left group: 1.0
floating right group: 0.0
all checks passed
~~~

### Analysis of key outputs

1. **Both sums equal 21:** `0` is the additive identity; `int` addition for `1–6` does not overflow, so reduction is valid both sequentially and in parallel.
2. **Product equals 720:** `1` is the multiplicative identity; integer multiplication in this range does not overflow.
3. **Empty stream:** the no-identity overload returns `Optional.empty`; the overload with identity `0` returns `0`, carrying different business meanings.
4. **Wrong identity 100:** with the same three elements, a single pass gives 106 while a two-partition model gives 206. Do not assert the JVM must split identically to the model.
5. **Subtraction:** two parenthesizations return 5 and 9, proving non-associativity.
6. **Three-argument `reduce`:** total length `4 + 6 + 3 = 13`; `mapToInt(...).sum()` yields the same result and is usually easier to read.
7. **String concatenation:** `"abc"` preserves the ordered source's encounter order even though string concatenation is non-commutative.
8. **Three ways to `collect`:** fresh containers and a left-to-right combiner produce `[java, stream, api]`.
9. **Concurrent map:** frequencies are right, and `TreeMap` orders keys for printing. Do not infer update order from sorted key order.
10. **`forEach`:** results are **sorted before printing**; never claim the underlying actions executed in ascending order.
11. **`forEachOrdered`:** preserves encounter order for this `List` source; does not promise the same thread.
12. **Floating point:** two groupings give `1.0` and `0.0` due to rounding, even though mathematical addition is associative. Do not use bitwise equality of `double` sums as the sole test condition for all parallel reductions.
13. **`all checks passed`:** printed only after all 11 checks on results, identities, frequencies, result ordering, and floating-point effects succeed.

The wrong-identity and mutable-accumulator failure cases in earlier explanations are presented as **counterexamples**, not executed as production pipelines; that avoids claiming fixed expected stdout for unspecified behavior.

## 19. Common mistakes

| Mistake | Why wrong or unstable | Right approach |
| --- | --- | --- |
| Using `100` as additive identity | Identity gets added per partition; not a unit element | Use `0` |
| Using `0` as multiplicative identity | Every product collapses to `0` | Use `1` |
| Using subtraction in parallel `reduce` | Subtraction is non-associative | Reformulate as a valid associative operation or process sequentially |
| Assuming associative and commutative are identical | Concatenation is associative but not commutative | Preserve encounter order with an appropriate collector/`reduce` |
| Using a mutable `ArrayList` as `reduce` identity | Shared state mutated across branches | Use `collect` with a fresh-container supplier |
| Supplier returning one global shared object | Removes isolation between branches | `ArrayList::new` or a fresh factory |
| Combiner returning `left` without merging `right` | Drops data from other partitions | Merge all elements |
| Combiner reversing `right.addAll(left)` for ordered `List` | Breaks encounter order of result | Maintain left-then-right order |
| Declaring `CONCURRENT` on an `ArrayList` collector | Same container can be mutated by multiple threads | Leave non-concurrent or use a genuinely thread-safe structure |
| Using `UNORDERED` when order is meaningful | Results may be permuted despite having all elements | Preserve ordered semantics |
| Assuming `CONCURRENT` always runs concurrently | Still depends on unordered source/collector and implementation | Understand concurrent reduction requirements |
| Printing `ConcurrentHashMap` and comparing string by key order | Map does not guarantee iteration order | Copy to `TreeMap` when sorted output is needed |
| Using `parallelStream().forEach(list::add)` on `ArrayList` | Races, lost updates, corrupted list | `collect(Collectors.toList())` |
| Replacing `ArrayList` with `synchronizedList` expecting order | Thread-safe `add` does not fix thread call order | Use ordered collector / `forEachOrdered` when truly needed |
| Thinking `forEachOrdered` forces all callbacks onto one thread | Only promises encounter order/happens-before, not thread identity | Do not depend on thread identity |
| Using `volatile int` with `count++` | `volatile` does not make read-modify-write atomic | `AtomicInteger`/`LongAdder` when a shared counter is needed |
| Using `AtomicInteger` inside `peek` and treating count as result | Side effects may be optimized away in some pipelines | Terminal `count()` to count |
| Observing log order to infer encounter order | Parallel scheduling does not equal encounter order | Rely on result data and terminal contract |
| Using `Integer::sum` when sums exceed `int` | Mathematical result overflows | `long`/`BigInteger`/checked arithmetic |
| Assuming `double` addition is strictly associative | Floating rounding depends on grouping | Define accuracy/tolerance or exact decimals |
| Assuming `reduce` on empty stream returns `0` in all overloads | No-identity overload returns `Optional.empty` | Pick the overload matching your domain |
| Reusing a stream after a terminal operation | Streams can be traversed only once | Create a new stream from the source |
| Treating one passing run as proof of parallel safety | Races and ordering can vary with scheduler | Verify laws, thread safety, and test under varied configs |
| Adding `parallel()` expecting automatic speedup | Split/combine overhead can outweigh gains | Benchmark with realistic data |
| Declaring wrong finisher characteristics on collector | May return wrong type or skip needed conversion | Declare `IDENTITY_FINISH` only when contract holds |

## 20. Self-practice exercises with answers

### Exercise 1 — Choosing an additive identity

A stream contains `[4, 5, 6]` and you want a sum of 15 both sequentially and in parallel. What are the identity and accumulator?

**Answer:** `0` and `Integer::sum`. Because `0 + x = x`, and addition in this range is associative, you can write `stream.reduce(0,Integer::sum)`.

### Exercise 2 — Why is `100` invalid?

Suppose you run `reduce(100,Integer::sum)` on `[1,2,3]`. What do the sequential model and two-partition model return?

**Answer:** A simple sequential pass yields 106; if partitioned as `[1]` and `[2,3]` with each starting at 100 and combined by addition, the result is 206. Other splits can give other values. `100` is not an identity, so parallel reduction has no guaranteed equivalent result.

### Exercise 3 — Checking associativity

Is `a - b` associative? Test with 10, 3, and 2.

**Answer:** No: `(10-3)-2=5` and `10-(3-2)=9`. Avoid using it as the accumulator in a parallel `reduce` intending "sequential subtraction".

### Exercise 4 — Parallel string concatenation

Is concatenating `"a"`, `"b"`, `"c"` associative? Is it commutative? If the source is ordered, can `reduce("",String::concat)` be used?

**Answer:** Associative, not commutative. With an ordered source and a contract-compliant reduction, the result is `"abc"`, without requiring concatenations to execute on a single thread or in chronological order.

### Exercise 5 — Result type different from element type

Given a `Stream<String>` containing `"java"` and `"api"`, write a three-argument `reduce` returning total length.

**Answer:**

~~~java
int length = Stream.of("java", "api")
    .reduce(0, (sum, s) -> sum + s.length(), Integer::sum);
// 7.
~~~

Here identity is `0`, combiner adds, and accumulator adds lengths; compatibility laws are satisfied. It can be written more concisely as `mapToInt(String::length).sum()`.

### Exercise 6 — Mutable list in reduce

Why should you not write `reduce(new ArrayList<>(), (list,x)->{list.add(x);return list;}, ...)` to accumulate a list?

**Answer:** The mutable identity instance can be shared across partitions; the callback mutates state, violating value-reduction semantics and risking duplicates or races. Use `collect(ArrayList::new,ArrayList::add,ArrayList::addAll)` or `Collectors.toList()`.

### Exercise 7 — Combiner in a Collector

Two containers hold `[a,b]` and `[c,d]`. If the target is an ordered `List`, what should a valid combiner return?

**Answer:** `[a,b,c,d]` in left-to-right order. Returning `left` without adding `right` drops data; reversing right-then-left breaks encounter order.

### Exercise 8 — `forEach` and `forEachOrdered`

With source `List` `[1,2,3,4]`, must `parallelStream().forEach(print)` print `1→4`? What about `forEachOrdered`?

**Answer:** `forEach` does not guarantee order; `forEachOrdered` preserves the encounter order of an ordered stream. `forEachOrdered` does not promise callbacks run on the same thread.

### Exercise 9 — Does `volatile` fix a race?

A `volatile int sum` field is updated across threads with `sum += value`. Is it atomically safe?

**Answer:** No. `volatile` does not guarantee atomic read-modify-write. Even if replaced with `AtomicInteger`, the recommended way to accumulate stream results remains `reduce` or `collect`; an atomic counter does not guarantee ordering or intermediate callback invocation counts.

### Exercise 10 — Concurrent collector

A collector has `CONCURRENT` but not `UNORDERED`, and a parallel stream has encounter order without `unordered()` called. Can you assert it always updates the same single container from multiple threads?

**Answer:** No. Under concurrent reduction conditions, either the stream must be unordered or the collector must be `UNORDERED` in addition to `CONCURRENT`. Implementations are also free to choose a suitable reduction strategy without guaranteeing specific thread scheduling.

### Exercise 11 — Logging from `peek`

Does `stream.peek(x -> counter.incrementAndGet()).count()` guarantee `counter` equals the count?

**Answer:** No. For some sources/pipelines, terminal `count()` can compute size without invoking intermediate stages. `counter` is unreliable. Count with `count()`, and use `peek` only for debugging while understanding its limitations.

### Exercise 12 — Differing double sums

Why do `(1e16 + -1e16) + 1.0` and `1e16 + (-1e16 + 1.0)` differ?

**Answer:** Floating-point rounding can lose the `1` when added to a huge value. When additions are grouped differently, results can differ; specify tolerance or use exact decimals when exactness is required.

### Exercise 13 — Frequencies and key order

`groupingByConcurrent(..., counting())` returns a map with exact frequencies, yet printing it yields different key orders. Does this violate collector laws?

**Answer:** No, if the domain does not require key ordering. For stable display, use `new TreeMap<>(map)`. If you need to preserve element order **within each group**, do not rely on an unordered concurrent collector.

### Exercise 14 — Getting the latest record

In a parallel `forEach`, is a `lastSeen` variable updated last guaranteed to be the element with the largest timestamp?

**Answer:** No. Thread scheduling does not reflect event timestamps or encounter order. Use `max(Comparator.comparing(...))` plus a deterministic domain tie-breaker for equal timestamps.

## 21. Review and testing checklist

- [ ] Is the identity truly a unit element for the merge operation? Tested on both left and right?
- [ ] For three-argument `reduce`, are combiner identity, associativity, and compatibility with the accumulator verified?
- [ ] Is the operation associative under **actual type semantics** (`double` rounding, `int` overflow)?
- [ ] Not confusing associativity with commutativity?
- [ ] Avoiding mutable shared identity with `reduce`?
- [ ] For `collect`, does each `supplier` call return an independent container?
- [ ] Does the accumulator insert elements into the exact container provided?
- [ ] Does the combiner merge all data, in encounter order when required?
- [ ] Does the collector obey identity/split-equivalence when tested across multiple partitions?
- [ ] Do `CONCURRENT`/`UNORDERED`/`IDENTITY_FINISH` characteristics match the implementation?
- [ ] Are side-effect callbacks truly stateless and non-interfering?
- [ ] Avoiding shared `ArrayList`, shared primitive arrays, or `volatile++` for parallel accumulation?
- [ ] When using `AtomicLong`/`LongAdder`, distinguishing thread safety from snapshot requirements?
- [ ] Distinguishing encounter order, callback execution order, and result order?
- [ ] Choosing `forEachOrdered` only when side effects genuinely require order?
- [ ] Not using `peek` counters as business data?
- [ ] For unordered `Map`/`Set`, testing by key/value/set equality rather than `toString` order?
- [ ] For ordered `List`, testing by encounter order rather than thread logs?
- [ ] Tested empty, single-element, duplicate, large inputs, negative numbers, overflow, and floating-point rounding?
- [ ] When domain needs the "latest" record, is there an explicit comparator on timestamp/sequence?
- [ ] Measured performance rather than assuming parallel streams are always faster?
- [ ] Not reusing a stream after a terminal operation?
- [ ] Sample code and stdout actually compiled and verified?

**Conclusion:** Proper accumulation in Java Streams is more than "adding to a variable in a loop". `Identity` must be neutral to combination; `associativity` allows regrouping partitions equivalently; `accumulator`/`combiner` must be compatible; mutable reductions need fresh containers from `supplier` and truthful concurrency characteristics. Finally, **callback execution order is not encounter order**, even when the collected result of an ordered stream stays properly ordered. Design against the result contract, not accidental thread scheduling.

### Official documentation (Java SE 26, supported APIs)

- [`java.util.stream` package summary](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html): reduction, identity, associativity, parallel ordering, side effects, stateless/non-interfering behavior, and concurrent reduction.
- [`Stream`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html): three forms of `reduce`, `collect`, `forEach`/`forEachOrdered`, `peek`, and `unordered`.
- [`Collector`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collector.html): identity constraint, associativity constraint, supplier/accumulator/combiner/finisher, and thread confinement.
- [`Collector.Characteristics`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collector.Characteristics.html): `CONCURRENT`, `UNORDERED`, `IDENTITY_FINISH`.
- [`Collectors`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html): `toList`, `toCollection`, `groupingBy`, and `groupingByConcurrent`.
- [`LongAdder`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html): updating counters under contention and `sum()` atomic snapshot limitations.