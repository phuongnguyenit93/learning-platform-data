# Supplier, accumulator, combiner, and finisher

## Learning Objectives

In the Java Stream API, intermediate operations such as `map`, `filter`, and `flatMap` describe **how to transform individual elements**. Once we have a data stream, we still have to decide **what result to aggregate the stream into**: a list, set, map, statistics, text string, or a domain structure. That is the role of **`Collector`**, a structured description of the data collection process.

A `Collector<T, A, R>` has four core components:

1. **`supplier`**: creates a new accumulation container.
2. **`accumulator`**: puts an input element into the container.
3. **`combiner`**: merges two accumulated containers, especially needed when the stream is partitioned.
4. **`finisher`**: transforms the internal container into the final result.

Understanding these four components helps explain `Collectors.toList()`, `Collectors.groupingBy(...)`, as well as how to write custom collectors. More importantly, it enables reasoning about **associative combination, immutability at boundaries, splitting data for parallel processing, and algebraic laws** — central topics of Functional Programming.

After this lesson, learners can:

- Correctly read the three type parameters `T`, `A`, `R` and the signatures of the four components of `Collector`.
- Write custom collectors using `Collector.of(...)` with or without an explicit finisher.
- Distinguish **local mutation of a container** from side effects that leak state externally.
- Explain and test the **identity**, **associativity**, **non-interference**, and **thread confinement** contracts in the collect process.
- Understand why `combiner` is required even when code usually runs sequentially, as well as the limits of `CONCURRENT`, `UNORDERED`, and `IDENTITY_FINISH`.
- Identify collector bugs caused by sharing containers, dropping one branch's data, combining in the wrong order, or finishers exposing mutable objects.
- Compare `collect` with `reduce`, use built-in collectors, and write tests for custom collectors.

> **Version:** The foundational `Collector.of` and `Stream.collect` examples work from Java 8 onward; examples using `record`, `List.copyOf`, or `Stream.toList()` require newer versions. The consolidated program at the end targets **JDK 17+**. Standalone snippets in individual sections are not meant to be concatenated verbatim into a single file; the complete example provides all necessary types and imports.

## 1. Why Does a Stream Need a Collection Mechanism?

Suppose we have integer values:

```java
List<Integer> values = List.of(2, 4, 6, 8);
```

A pipeline can select numbers divisible by four:

```java
Stream<Integer> selected = values.stream()
    .filter(n -> n % 4 == 0);
```

However, `selected` is still a **Stream pipeline**, not a `List`, `Set`, or a complete business report. If we want a list, we can call:

```java
List<Integer> result = values.stream()
    .filter(n -> n % 4 == 0)
    .collect(Collectors.toList());

// [4, 8]
```

`collect` is a **terminal operation**. It consumes the stream to produce a result; once consumed, that Stream must not be reused for another terminal operation.

The argument `Collectors.toList()` is itself a `Collector`. It describes how to collect multiple elements into a `List`, including how to initialize the container, add elements, merge containers when needed, and return the result.

### 1.1. A Collector Does Not Necessarily Produce a List

```java
Set<Integer> unique = Stream.of(1, 2, 2, 3)
    .collect(Collectors.toSet());

long count = Stream.of("A", "B", "C")
    .collect(Collectors.counting());

String text = Stream.of("An", "Bình", "Chi")
    .collect(Collectors.joining(", "));
```

The same `collect` method can produce different result types. Therefore, **a Collector is a typed aggregation strategy**, not another name for a list.

### 1.2. Collection Is a Structured Reduction

We can picture it as:

```text
Stream<T>
   ↓ supplier()               → initial A
   ↓ accumulator(A, T)        → A after each element
   ↓ combiner(A, A)           → A after merging partitions
   ↓ finisher(A)              → final R
```

In a simple sequential pipeline, there may not be any call to `combiner`. In a parallel pipeline, an implementation may create multiple independent containers, accumulate each part, and use the combiner to merge them. **Do not infer exact invocation counts** of supplier, accumulator, combiner, or finisher solely from a single run.

## 2. Reading the `Collector<T, A, R>` Signature

Java defines the general interface:

```java
interface Collector<T, A, R> {
    Supplier<A> supplier();
    BiConsumer<A, T> accumulator();
    BinaryOperator<A> combiner();
    Function<A, R> finisher();
    Set<Collector.Characteristics> characteristics();
}
```

This is a **signature illustrating the key API parts**, not a full copy of the JDK declaration.

The three type parameters have distinct roles:

| Parameter | Meaning | Example |
| --- | --- | --- |
| `T` | Type of **input elements** of the Stream | `Integer` |
| `A` | Type of **intermediate accumulation container** (*mutable accumulation type*) | `ArrayList<Integer>` or `MutableStats` |
| `R` | Type of **final result** returned by `collect` | `List<Integer>` or `Stats` |

A collector may have `A = R`, but **this is not required**. For example, collecting numbers into `MutableStats` and then returning an immutable `Stats` record: `T = Integer`, `A = MutableStats`, `R = Stats`.

### 2.1. Functional-Type Model

```text
supplier    : ()       → A
accumulator : (A, T)   → void
combiner    : (A, A)   → A
finisher    : A        → R
```

Why does accumulator return `void` while combiner returns `A`?

- **Accumulator** is permitted to update an already allocated container `A`. Its contract is to **insert an element into that container**, not to return a new container every time.
- **Combiner** must indicate which container `A` represents the **merged result of two parts**. It may mutate the left container and return the left container, or allocate a new container according to the appropriate contract.
- **Finisher** produces the `R` result; it can be the identity operation if the intermediate container already matches the desired result type.

In Java, this mechanism typically combines **bounded mutation** with **a functional interface**. It is a practical trade-off between reasoning clarity and data accumulation performance.

### 2.2. Dataflow Diagram

```mermaid
flowchart LR
    A["Stream<T>"] --> P["Split into data partitions"]
    P --> S1["supplier() → A₁"]
    P --> S2["supplier() → A₂"]
    S1 --> C1["accumulator(A₁, T)"]
    S2 --> C2["accumulator(A₂, T)"]
    C1 --> M["combiner(A₁, A₂) → A"]
    C2 --> M
    M --> F["finisher(A) → R"]
```

The diagram depicts **one possible parallel arrangement**, not a rule that the Stream must create exactly two containers. The number of parts and splitting strategy are decided by the Stream implementation.

## 3. Supplier: Creating a New Accumulation Container

`supplier` has type `Supplier<A>` with SAM method `A get()`. Whenever the collector needs a new container, supplier is called to create it.

An illustrative example:

```java
Supplier<ArrayList<String>> supplier =
    ArrayList::new;

ArrayList<String> first = supplier.get();
ArrayList<String> second = supplier.get();

System.out.println(first == second); // false
```

Each `get()` call creates an **independent** container. This is a critical requirement: if computation parts share the same mutable object, the combiner can no longer merge independent parts properly.

### 3.1. Pitfall: Supplier Returning a Shared Container

```java
List<String> shared = new ArrayList<>();

Supplier<List<String>> brokenSupplier = () -> shared;

List<String> a = brokenSupplier.get();
List<String> b = brokenSupplier.get();

System.out.println(a == b); // true: the same object.
```

With a parallel stream, two execution parts may accumulate into the same list without synchronization. Even without a race, the combiner can accidentally merge a list **with itself**, duplicating data.

A supplier for a standard collector should create a **new and empty** container on every call:

```java
Supplier<List<String>> correctSupplier =
    ArrayList::new;
```

Do not confuse "a collector's supplier must create a new object" with "every `Supplier` in Java must create a new object". This is **a contract of accumulation**, not a general rule for all suppliers.

### 3.2. Intermediate Container Does Not Have to Be a List

```java
final class MutableStats {
    long count;
    long sum;
}

Supplier<MutableStats> makeStats =
    MutableStats::new;
```

This container can simply be an **internal object** holding count and sum. End callers do not need to see it.

### 3.3. Supplier Must Not Depend on External State in a Contract-Breaking Way

If the supplier fetches a globally shared mutable object, each invocation may not be independent. If the supplier initializes from unrelated random or time values, result determinism can also be compromised. Prefer **neutral initialization**, where no input elements have yet been accumulated.

## 4. Accumulator: Adding Each Element to the Container

`accumulator` is a `BiConsumer<A, T>`, taking a container `A` and a source element `T`, and folding that element's information into the container.

Example collecting strings into a list:

```java
BiConsumer<List<String>, String> accumulator =
    List::add;

List<String> target = new ArrayList<>();

accumulator.accept(target, "An");
accumulator.accept(target, "Bình");

System.out.println(target); // [An, Bình]
```

Even though `List.add` returns `boolean`, the method can be used in a `BiConsumer` context when **the return value is discarded** per Java's method reference compatibility rules.

### 4.1. Accumulator for Statistics

```java
final class MutableStats {
    long count;
    long sum;
}

BiConsumer<MutableStats, Integer> addNumber =
    (stats, value) -> {
        stats.count++;
        stats.sum += value;
    };

MutableStats stats = new MutableStats();
addNumber.accept(stats, 2);
addNumber.accept(stats, 4);

// stats.count = 2
// stats.sum   = 6
```

The `count` and `sum` fields are mutated, but only within a **container owned by the collect operation**. At the return boundary, we can convert to an immutable record so callers cannot edit intermediate state.

### 4.2. Accumulator Must Describe a Consistent Rule

Given input `[2, 4, 6]`, accumulating into one container from the supplier must produce the same semantic result as splitting `[2]` and `[4, 6]`, accumulating into two containers, and merging them. Hence the accumulator **must not depend arbitrarily** on partition counts, thread counts, or an external counter that alters the result depending on how the stream is split.

Unsuitable example:

```java
AtomicInteger globalCounter = new AtomicInteger();

BiConsumer<List<String>, String> unstable =
    (list, value) -> {
        int number = globalCounter.incrementAndGet();
        list.add(number + ":" + value);
    };
```

When changing partitioning or execution order, the numbering may no longer pair with the same elements. Although `AtomicInteger` avoids a race on the counter, it **does not make the accumulation rule stateless** as required for Stream reasoning.

### 4.3. Collector's Accumulator Is Not a Complete Collector

A `BiConsumer` only knows how to **add one element**. It does not itself specify how to create a new container, merge multiple containers, or convert to the final result. That is why a lone accumulator cannot be treated as a full collector.

## 5. Combiner: Merging Two Containers

`combiner` is a `BinaryOperator<A>`, receiving two accumulation states `A` and returning a state representing **all data from both**.

For an order-preserving list:

```java
BinaryOperator<List<String>> mergeLists =
    (left, right) -> {
        left.addAll(right);
        return left;
    };
```

Example:

```java
List<String> left = new ArrayList<>(List.of("A", "B"));
List<String> right = new ArrayList<>(List.of("C"));

List<String> merged = mergeLists.apply(left, right);

// merged = [A, B, C].
```

The left side is mutated and returned; this is **a valid implementation** provided no external references interfere with the collect process and containers are not reused as if they had not been merged.

### 5.1. Why Is a Combiner Needed in Parallel Processing?

Suppose the stream is split into:

```text
Source: [A, B, C, D]

Part 1: [A, B]  → container_1
Part 2: [C, D]  → container_2

combiner(container_1, container_2)
                 → [A, B, C, D]
```

If the combiner only returns `left` and drops `right`, elements from part 2 are lost. If the combiner appends `left` after `right`, a collector required to preserve order may produce wrong output.

### 5.2. Broken Combiner: Keeping Only One Side

```java
BinaryOperator<List<String>> brokenMerge =
    (left, right) -> left;

// If data is in right, it is lost.
```

On a sequential pipeline, an example using this broken collector **may still return the right answer** if the implementation does not invoke the combiner. But when using a parallel stream, output can miss many elements.

Therefore, **a collector running correctly in sequential mode is not sufficient proof that the combiner is correct**.

### 5.3. Combiner for Statistics

```java
final class MutableStats {
    long count;
    long sum;
}

BinaryOperator<MutableStats> mergeStats =
    (left, right) -> {
        left.count += right.count;
        left.sum += right.sum;
        return left;
    };
```

Merging statistics does not require keeping all original elements: to compute count and sum, it only needs to merge **the two intermediate values** `count` and `sum`. This is an example of choosing the right type `A` to save memory.

### 5.4. Combiner Is Not Forced to Use Mutation

A combiner can construct a new object from two old containers if the contract and cost are appropriate. However, standard collectors often prefer **controlled mutation on one container** to avoid allocating many intermediate objects. What is mandatory is **a correct merged result obeying the laws**, not a specific coding style.

## 6. Finisher: From Internal Container to External Result

`finisher` is a `Function<A, R>`. It processes the finished accumulation container to produce the result received by the caller.

### 6.1. When A and R Differ

Suppose container `MutableStats` has two mutable fields:

```java
final class MutableStats {
    long count;
    long sum;
}

record Stats(long count, long sum, double average) {}

Function<MutableStats, Stats> finish =
    acc -> new Stats(
        acc.count,
        acc.sum,
        acc.count == 0 ? 0.0 : (double) acc.sum / acc.count
    );
```

Type of the transformation:

```text
MutableStats → Stats
       A           R
```

`Stats` is a record carrying only result data and does not expose the accumulation object. Users can read `count`, `sum`, `average` without being able to directly mutate `acc.count` of the collection process.

### 6.2. When A and R Coincide: Identity Finisher

If you want to return the accumulated container directly, the finisher can be `Function.identity()`.

```java
Function<List<String>, List<String>> identityFinisher =
    Function.identity();
```

In that case:

```text
A = List<String>
R = List<String>

finisher(a) = a
```

This property relates to `Collector.Characteristics.IDENTITY_FINISH`, though we must be **more precise**: it should only be tagged with that characteristic when skipping the finisher to use `A` directly as `R` is genuinely valid, not merely because two types happen to share the same name.

### 6.3. Finisher Making the Result Immutable at the Boundary

```java
Function<List<String>, List<String>> immutableFinish =
    List::copyOf;
```

`List.copyOf` (Java 10+) creates or returns a list that cannot be modified via standard update operations and rejects `null` elements. It does not deep-copy mutable objects inside the list.

**Do not declare `IDENTITY_FINISH`** if the finisher must call `List.copyOf`: skipping the finisher would break the unmodifiable-result guarantee.

### 6.4. Finisher Should Not Depend on External State

If the finisher calls `Date.now()` or reads a shared mutable map to determine the result, the collect operation may return different answers even for identical elements. When time or configuration is needed, it is better to pass those values into a **controlled computation context** or move them to an outer layer after `collect`.

## 7. Creating Collectors with `Collector.of`

For custom collectors, `Collector.of` accepts the four components in exact order:

```java
Collector.of(
    supplier,
    accumulator,
    combiner,
    finisher
);
```

Conceptual signature:

```text
Collector.of(
    Supplier<A>,
    BiConsumer<A,T>,
    BinaryOperator<A>,
    Function<A,R>,
    Characteristics...
) → Collector<T,A,R>
```

Java also provides an overload **without an explicit finisher**:

```java
Collector.of(
    supplier,
    accumulator,
    combiner
);
```

This overload uses an **identity finish**, so `A` and `R` are the same result type by contract.

### 7.1. Simple Example: Self-Written List Collector

```java
Collector<String, ArrayList<String>, ArrayList<String>> listCollector =
    Collector.of(
        ArrayList::new,
        ArrayList::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );

ArrayList<String> names = Stream.of("An", "Bình", "Chi")
    .collect(listCollector);

// [An, Bình, Chi]
```

Here:

| Component | Lambda / method reference | Meaning |
| --- | --- | --- |
| `supplier` | `ArrayList::new` | Creates a new empty list |
| `accumulator` | `ArrayList::add` | Adds a String to the list |
| `combiner` | `left.addAll(right); return left` | Concatenates two result partitions |
| `finisher` | Implicit identity | Returns the accumulated list |

This is primarily a learning example for the mechanism. In real code, if you only need a list, `Collectors.toList()` or `Collectors.toCollection(ArrayList::new)` is usually **clearer and less error-prone**.

### 7.2. Example with a Finisher Producing an Unmodifiable Result

```java
Collector<String, ArrayList<String>, List<String>> immutableListCollector =
    Collector.of(
        ArrayList::new,
        ArrayList::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        },
        List::copyOf
    );

List<String> names = Stream.of("An", "Bình")
    .collect(immutableListCollector);

// names.add("Chi"); // UnsupportedOperationException.
```

Here `A = ArrayList<String>` but `R = List<String>`. More importantly, **the finisher is not identity** because it guarantees an unmodifiable result. Therefore this collector **must not carry the `IDENTITY_FINISH` characteristic**.

### 7.3. A Custom Method Is Not Necessarily Better Than a Built-in Collector

Java provides:

```java
List<String> names = Stream.of("An", "Bình")
    .collect(Collectors.toUnmodifiableList());
```

`Collectors.toUnmodifiableList()` has been available since Java 10 and rejects null elements. Do not write custom collectors just to replace operations the library already provides, unless a specific custom contract or teaching goal requires it.

## 8. Synthesis Example: Counting, Summing, and Averaging

This is a useful case to see `T`, `A`, and `R` in full:

```text
T = Integer       (each input value)
A = MutableStats  (internal container)
R = Stats         (result record)
```

### 8.1. Defining the Container and Result

```java
final class MutableStats {
    long count;
    long sum;

    void add(Integer value) {
        count += 1;
        sum += value;
    }

    MutableStats merge(MutableStats other) {
        count += other.count;
        sum += other.sum;
        return this;
    }
}

record Stats(long count, long sum, double average) {}
```

For `Integer` inputs, `sum` is `long` to reduce overflow risk compared to `int`; with very large volumes, `long` can still overflow. Floating-point rounding of `double` for the average must also be considered if the domain requires exact precision.

### 8.2. Creating the Collector

```java
Collector<Integer, MutableStats, Stats> statsCollector =
    Collector.of(
        MutableStats::new,       // Supplier<A>
        MutableStats::add,       // BiConsumer<A, Integer>
        MutableStats::merge,     // BinaryOperator<A>
        acc -> new Stats(
            acc.count,
            acc.sum,
            acc.count == 0 ? 0.0 :
                (double) acc.sum / acc.count
        )                       // Function<A, Stats>
    );
```

The method references fall into two forms:

- `MutableStats::add` is an **unbound instance method reference**: the first SAM parameter is the receiver `MutableStats`, and the second is `Integer`.
- `MutableStats::merge` is also an unbound instance method reference, though the combiner's SAM returns the `MutableStats` container.
- `MutableStats::new` is a constructor reference creating a new container.
- Finisher is a lambda converting to the `Stats` record.

### 8.3. Collecting Data Sequentially

```java
Stats result = Stream.of(2, 4, 6, 8)
    .collect(statsCollector);

// result.count()   = 4
// result.sum()     = 20
// result.average() = 5.0
```

Each input is folded into `MutableStats` via the `add` rule. Finally, `finisher` builds `Stats`.

### 8.4. Collecting Data in Parallel

```java
Stats result = IntStream.rangeClosed(1, 1_000)
    .parallel()
    .boxed()
    .collect(statsCollector);

// count = 1000
// sum = 500500
// average = 500.5
```

This collector **does not declare CONCURRENT**: each intermediate accumulation container is managed separately, and then `merge` combines partitions. Because `count` and `sum` use associative addition within a non-overflowing integer domain (and a suitable merge), the result stays consistent across partitions.

Nothing requires the `add` callback to be thread-safe when **one container is never updated concurrently by multiple threads**. If `CONCURRENT` were mistakenly added and the Stream shared one container across threads, `count++` and `sum += value` would no longer be safe.

### 8.5. Why Not Recompute the Average on Every Addition?

A broken approach is storing `average` and updating it by taking the simple mean of the old average and the new value:

```text
Wrong:
newAverage = (oldAverage + nextValue) / 2
```

For `[2, 4, 6]`, this fails to match the arithmetic mean of all three elements. When combining two containers, the average of two averages **cannot** be weighted equally if the two partitions have different element counts.

Keeping `count` and `sum` in the container makes combining straightforward to get right, and only then does the finisher compute `sum / count`. This is why choosing **type A** determines whether parallelization works correctly.

## 9. The Identity Law of a Collector

A Collector must obey conditions so results do not depend arbitrarily on how the Stream splits data.

The **identity** law states that an accumulated container `a` combined with a **fresh, empty** container from the supplier must be equivalent to `a`:

```text
combiner(a, supplier()) ≈ a
```

The symbol `≈` means **equivalent in terms of observable result** of the collector, not necessarily that the two objects share the same memory address.

### 9.1. List Example

```java
List<String> a = new ArrayList<>(List.of("A", "B"));
List<String> empty = new ArrayList<>();

a.addAll(empty);

// a still contains ["A", "B"].
```

Adding an empty container leaves the data unchanged. This is the desired property of a combiner using `addAll`.

### 9.2. Identity Violation Due to a Non-Neutral Supplier

```java
Supplier<List<String>> wrong = () ->
    new ArrayList<>(List.of("DEFAULT"));
```

If each partition of a parallel stream starts with `["DEFAULT"]`, the default value can appear **multiple times**, depending on how the source is split.

A supplier for a list-accumulating collector must normally return **an empty list**, while adding a default value (if required by business logic) should happen in an **explicit step independent of container count**.

### 9.3. When Identity Means Something Other Than "0"

- For numeric sums: the neutral element is `0`.
- For multiplication: the neutral element is `1`.
- For string concatenation: the neutral element is the empty string.
- For set union: the neutral element is the empty set.
- For `(count, sum)` statistics: the neutral element is `(0, 0)`.

The supplier must produce a neutral state **with respect to the designed merge operation**, not always the number `0`.

## 10. The Associativity Law and Merging Partial Data

The **associativity** law states that for the same elements, grouping into partitions and merging must preserve the contracted result.

Suppose inputs `t1, t2`:

```text
Sequential path:
a = supplier()
accumulator(a, t1)
accumulator(a, t2)

Split path:
b = supplier()
accumulator(b, t1)

c = supplier()
accumulator(c, t2)

d = combiner(b, c)

Expectation:
finisher(a) ≈ finisher(d)
```

For multiple groups, the combiner must be associative with respect to comparing results:

```text
combine(combine(a, b), c)
    ≈
combine(a, combine(b, c))
```

### 10.1. List Concatenation Is Associative but Not Commutative

```text
([A] ++ [B]) ++ [C] = [A, B, C]

[A] ++ ([B] ++ [C]) = [A, B, C]
```

List concatenation is **associative** but **not commutative**:

```text
[A] ++ [B] = [A, B]
[B] ++ [A] = [B, A]
```

If a collector must preserve encounter order, the combiner must preserve data order per Stream rules. **Swapping two containers** just because a merge "seems composable" is wrong when the result is ordered.

### 10.2. Merging via Subtraction as a Counterexample

If a collector uses:

```text
combine(a, b) = a - b
```

then:

```text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
```

The result changes depending on grouping. Such a subtraction-based combiner **does not satisfy associativity**; code can break under parallelization.

### 10.3. Floating Point and Associativity

In real arithmetic, addition is associative. Yet Java's `double` uses finite precision, so addition can differ due to rounding:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

// (a + b) + c is usually 1.0.
// a + (b + c) can be 0.0 due to rounding.
```

Collectors computing floating-point sums or averages can show minor discrepancies between sequential and parallel execution. If an application needs strict precision, consider `BigDecimal`, a deterministic summation order, or compensated summation algorithms, along with a clear rounding policy.

Do not confuse **a contract designed to merge properly** with a guarantee that every floating-point calculation produces bit-for-bit identical results under every grouping.

## 11. Mutable Reduction and the Boundary of Purity

Many FP newcomers are surprised when a collector uses `ArrayList.add` or updates a `count` field. Does using a mutable accumulator make **functional programming impossible**?

The answer depends on the **observation boundary**.

- At the core level, we can view the result as a data aggregation function.
- In the implementation, the collector can use **local mutation** to reduce allocations.
- If the container is privately allocated, never leaks outward, and the final result does not depend on execution scheduling, callers can reason at the level of an input → output transformation.
- If a mutable container is shared or callbacks read/write external state, reasoning power drops sharply.

### 11.1. Local Mutation Differs from Global Mutation

```java
List<String> names = Stream.of("A", "B")
    .collect(Collectors.toCollection(ArrayList::new));
```

The collector can mutate an internal list while accumulating. That differs from:

```java
List<String> external = new ArrayList<>();

Stream.of("A", "B").forEach(external::add);
```

In the second example, the `external` list belongs to a scope outside the pipeline. Switching to a parallel stream makes `external::add` prone to races and inconsistent results.

**Confining effects inside a managed container** is a design strategy, not an excuse to ignore thread-safety or data-ownership rules.

### 11.2. Finisher Can Produce an Immutable Result

```java
List<String> safe = Stream.of("A", "B")
    .collect(Collectors.collectingAndThen(
        Collectors.toList(),
        List::copyOf
    ));
```

Container `A` may be mutable during `collect`, yet `R` is a list unmodifiable through standard APIs.

However, if the elements are mutable objects, `List.copyOf` **does not lock deep internal state**. Deep immutability requires its own data policy.

### 11.3. A Collector Does Not Automatically Guarantee Pure Callbacks

If an accumulator also logs, writes to a DB, or emits asynchronous events, partitioning, short-circuiting, or changing execution modes can alter invocation counts and timing of effects. Keep **data accumulation rules** inside the collector; move I/O to the outer layer whenever possible.

## 12. Collector Characteristics: Three Characteristics to Understand Correctly

`Collector.Characteristics` supplies additional metadata so the Stream implementation can select an execution strategy.

The three primary characteristics:

| Characteristic | Meaning | Condition to watch |
| --- | --- | --- |
| `IDENTITY_FINISH` | Finisher is equivalent to the identity function and may be skipped | `A` must be usable as `R` per contract |
| `UNORDERED` | Result does not depend on element encounter order | Do not use when the result is an ordered list |
| `CONCURRENT` | Accumulator is designed for multiple threads updating **the same container** | Container and all update operations must actually be thread-safe |

### 12.1. IDENTITY_FINISH

For example, a collector returning its own internal `ArrayList` can have `IDENTITY_FINISH`. Using the `Collector.of(supplier, accumulator, combiner)` overload, the JDK creates a collector with identity finish.

Do not attach `IDENTITY_FINISH` to a collector whose finisher must convert `MutableStats → Stats` or `ArrayList → List.copyOf(...)`.

If declared wrongly, an implementation may bypass the finisher and cause **type errors or wrong results**.

### 12.2. UNORDERED

Collectors counting items or summing numbers typically do not care about element order. Conversely, a collector joining strings into `"A,B,C"` or collecting into an ordered list would change meaning if order were reversed.

`UNORDERED` does not mean "the result is a Set". A collector can return a Map, List, or statistics and still be allowed to disregard encounter order **if the data contract truly does not care about ordering**.

### 12.3. CONCURRENT

If a collector has `CONCURRENT`, an implementation may have multiple threads invoke the accumulator on **the same container `A`**. Declare it only when the data structure and updates guarantee safety.

With a `CONCURRENT` collector, concurrent reduction into the same container is typically applied when **the source has no encounter order** or the collector is also marked `UNORDERED`. If the source has an encounter order and the collector is not `UNORDERED`, the implementation cannot arbitrarily sacrifice ordering requirements.

The `MutableStats` collector with `long count; long sum;` and `count++` from earlier **is not safe if marked CONCURRENT**. It still works on a parallel stream when **not** declaring that characteristic, because separate containers are properly merged.

### 12.4. A Simple Concurrent Collector Example

```java
Collector<Integer, LongAdder, Long> concurrentSum =
    Collector.of(
        LongAdder::new,
        (adder, value) -> adder.add(value),
        (left, right) -> {
            left.add(right.sum());
            return left;
        },
        LongAdder::sum,
        Collector.Characteristics.CONCURRENT,
        Collector.Characteristics.UNORDERED
    );

long total = IntStream.rangeClosed(1, 1_000)
    .parallel()
    .boxed()
    .collect(concurrentSum);

// 500500
```

`LongAdder` allows multiple threads to accumulate safely on the same instance. This collector does not have `IDENTITY_FINISH` because the finisher converts `LongAdder` to `Long`.

Associativity and overflow policies still need consideration; `LongAdder` does not automatically solve precision requirements beyond the `long` range. Unless parallel thread optimization is genuinely needed, a non-concurrent collector with per-thread containers is usually easier to verify.

## 13. Comparing collect and reduce

Java has two key aggregation mechanisms:

- `reduce`: combines **result values** via a reduction operation typically designed in an immutable style.
- `collect`: uses a **mutable accumulation container** according to the Collector contract.

### 13.1. reduce for Simple Numeric Sums

```java
int total = Stream.of(2, 4, 6)
    .reduce(0, Integer::sum);

// 12
```

`0` is the identity element of addition; `Integer::sum` combines two `Integer` values. This pattern is clear for reducing to a numeric value.

### 13.2. collect for Accumulation Structures

```java
List<Integer> values = Stream.of(2, 4, 6)
    .collect(Collectors.toList());
```

Creating a list via a collector lets the Stream manage **multiple intermediate containers** and the appropriate combiner when needed.

### 13.3. Pitfall: Using reduce to Mutate a Shared List

```java
List<Integer> identity = new ArrayList<>();

// DO NOT DO THIS:
// List<Integer> result = Stream.of(1, 2, 3)
//     .parallel()
//     .reduce(
//         identity,
//         (list, value) -> {
//             list.add(value);
//             return list;
//         },
//         (left, right) -> {
//             left.addAll(right);
//             return left;
//         }
//     );
```

Here `identity` is **a single mutable object** that can be used across multiple branches in a parallel reduce. The result risks races or duplicated data, violating identity and associativity assumptions.

Replace with:

```java
List<Integer> result = Stream.of(1, 2, 3)
    .parallel()
    .collect(Collectors.toList());
```

Do not interpret "reduce is pure while collect is impure" in an absolute sense; the crux is using the operation **with the right contract** for the data type and accumulation style.

## 14. Built-in Collectors: The Same Four Roles Across Many Problems

Understanding the four components helps read standard collectors in `java.util.stream.Collectors` without having to implement everything from scratch.

### 14.1. toList, toSet, and toCollection

```java
List<String> list = Stream.of("A", "B", "A")
    .collect(Collectors.toList());

Set<String> set = Stream.of("A", "B", "A")
    .collect(Collectors.toSet());

ArrayList<String> arrayList = Stream.of("A", "B")
    .collect(Collectors.toCollection(ArrayList::new));
```

Notes:

- `Collectors.toList()` **does not guarantee the specific list class, mutability, or thread-safety** of the result under the general contract.
- `Collectors.toSet()` makes no promise on iteration order over set elements.
- `toCollection(ArrayList::new)` explicitly expresses the container type to allocate when the application truly needs an `ArrayList`.
- `Stream.toList()` (Java 16+) returns an unmodifiable list; it is not synonymous with `Collectors.toList()`.

### 14.2. joining: Accumulator and Combiner for Strings

```java
String csv = Stream.of("An", "Bình", "Chi")
    .collect(Collectors.joining(", "));

// "An, Bình, Chi"
```

Conceptually, the container can be a specialized string-joining object like `StringJoiner`: the accumulator adds a segment, the combiner merges existing segments, and the finisher returns `String`.

You can write a custom collector to see the mechanism clearly:

```java
Collector<String, StringJoiner, String> joiner =
    Collector.of(
        () -> new StringJoiner(", "),
        StringJoiner::add,
        StringJoiner::merge,
        StringJoiner::toString
    );

String joined = Stream.of("A", "B", "C")
    .collect(joiner);

// "A, B, C"
```

Do not replace `StringJoiner::merge` with delimiter-unaware concatenation; when merging partitions, the output will be wrong.

### 14.3. groupingBy and Downstream Collectors

```java
record Person(String name, String city) {}

List<Person> people = List.of(
    new Person("An", "Hà Nội"),
    new Person("Bình", "Huế"),
    new Person("Chi", "Hà Nội")
);

Map<String, Long> countByCity = people.stream()
    .collect(Collectors.groupingBy(
        Person::city,
        Collectors.counting()
    ));

// "Hà Nội" -> 2, "Huế" -> 1.
```

`groupingBy` organizes multiple sub-containers by key, while the `counting()` collector describes **how to aggregate elements within each group**. This is an example of **Collector composition**: no need to manually implement supplier/accumulator/combiner for every scenario.

### 14.4. mapping and collectingAndThen

```java
Map<String, List<String>> namesByCity = people.stream()
    .collect(Collectors.groupingBy(
        Person::city,
        Collectors.mapping(
            Person::name,
            Collectors.toList()
        )
    ));
```

`mapping` transforms each element before feeding it into a downstream collector. `collectingAndThen` appends a completion step after another collector:

```java
List<String> immutableNames = people.stream()
    .map(Person::name)
    .collect(Collectors.collectingAndThen(
        Collectors.toList(),
        List::copyOf
    ));
```

The `List::copyOf` finisher clearly expresses the immutability contract of the external result, instead of requiring callers to know about the internal intermediate container.

### 14.5. teeing: Two Collections on the Same Stream

Since Java 12, `Collectors.teeing` allows running two downstream collectors and using a function to combine their results:

```java
record CountAndSum(long count, long sum) {}

CountAndSum stats = Stream.of(2, 4, 6)
    .collect(Collectors.teeing(
        Collectors.counting(),
        Collectors.summingLong(Integer::longValue),
        CountAndSum::new
    ));

// stats = CountAndSum[count=3, sum=12].
```

This is an option when you do not need to design a mutable accumulator yourself. The `CountAndSum` result is a two-component record created via a **higher-order finalizing function** combining two downstream results.

Using `teeing` is not always more efficient than a custom collector; when processing large volumes of data, cost and readability should be weighed on the real problem.

## 15. Common Mistakes When Writing Custom Collectors

### 15.1. Supplier Sharing an Object

```java
List<Integer> shared = new ArrayList<>();

Collector<Integer, List<Integer>, List<Integer>> broken =
    Collector.of(
        () -> shared,
        List::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
```

Two "distinct" containers may actually point to `shared`. This violates the model of independent accumulation across splits.

### 15.2. Combiner Dropping One Side

```java
BinaryOperator<List<Integer>> broken =
    (left, right) -> left;
```

Testing a short sequential stream might not catch it. Tests must **manually construct two accumulated containers** and verify merging, or run a parallel stream on a sufficiently large set with full-data assertions — though parallel testing does not replace checking the laws.

### 15.3. Combiner Producing the Wrong Order

```java
BinaryOperator<List<String>> backwards =
    (left, right) -> {
        right.addAll(left);
        return right;
    };
```

For results requiring encounter order, this combiner can reverse the order of segments. Associativity does not mean you may **swap** the branches.

### 15.4. Wrongly Marking IDENTITY_FINISH

```java
// Do not attach IDENTITY_FINISH if the finisher returns Stats
// from MutableStats or returns List.copyOf(accumulator).
```

An implementation has the right to skip the finisher based on that characteristic; misdeclaring it can produce results of the wrong type or wrong contract.

### 15.5. Declaring CONCURRENT When the Container Is Not Thread-Safe

```java
// Do not mark CONCURRENT for List::add into an ArrayList
// or count++ on a shared accumulator.
```

It can pass thousands of runs and then fail under high load. Examine thread-safety contracts for **the entire accumulation path**, not just the container type.

### 15.6. Retaining a Reference to the Accumulator After Completion

If the finisher returns a mutable object shared with another internal part or keeps a reference to a container that external workers can continue modifying, results can change unexpectedly. When a snapshot is needed, create an immutable result or a copy with clear ownership rules.

### 15.7. Assuming an Ordered List Is UNORDERED

A `List`-producing collector can be defined with various semantics, but if users expect elements to keep source order, do not arbitrarily attach `UNORDERED`, as it permits the implementation to drop the collect's encounter-order guarantee.

## 16. Testing a Collector Through Its Four Components and Laws

Testing a collector should not stop at calling `collect` on a small list and seeing the expected answer. We must verify **initialization, accumulation, partial merging, and finalization**.

### 16.1. Directly Testing the Four Components

Suppose we have:

```java
Collector<Integer, MutableStats, Stats> collector =
    statsCollector;
```

Create two containers and accumulate:

```java
MutableStats left = collector.supplier().get();
MutableStats right = collector.supplier().get();

collector.accumulator().accept(left, 2);
collector.accumulator().accept(left, 4);
collector.accumulator().accept(right, 6);
collector.accumulator().accept(right, 8);

MutableStats merged =
    collector.combiner().apply(left, right);

Stats result = collector.finisher().apply(merged);

// count=4, sum=20, average=5.0.
```

This **forces the combiner to execute** in the test, instead of hoping a parallel stream happens to trigger the path under test.

### 16.2. Testing Identity with an Empty Container

```java
MutableStats accumulated = collector.supplier().get();
collector.accumulator().accept(accumulated, 10);

MutableStats empty = collector.supplier().get();
MutableStats combined =
    collector.combiner().apply(accumulated, empty);

Stats result = collector.finisher().apply(combined);

// Expect count=1, sum=10, average=10.0.
```

If the supplier initializes non-neutral state, this test can catch it.

### 16.3. Testing Three-Part Associativity

We can accumulate three separate sequences, then compare the two groupings:

```text
combine(combine(A, B), C)

and

combine(A, combine(B, C))
```

**Note when testing mutable containers:** the two expressions above must not share the same `A`, `B`, `C` instances, because the combiner can mutate containers. Create **independent sets of containers**, then compare their finished results.

### 16.4. Testing Both Sequential and Parallel

```java
List<Integer> input = IntStream.rangeClosed(1, 1_000)
    .boxed()
    .toList();

Stats sequential = input.stream().collect(statsCollector);
Stats parallel = input.parallelStream().collect(statsCollector);

if (!sequential.equals(parallel)) {
    throw new AssertionError("Statistics results differ");
}
```

This test helps catch certain errors, though it does not prove correctness for all data splits or all schedules. Combine testing with reasoning about **identity, associativity, thread confinement, and overflow handling**.

### 16.5. Edge Cases to Include

| Scenario | What to verify |
| --- | --- |
| Empty Stream | Result from supplier and finisher has the right meaning |
| Single element | Accumulator works accurately |
| Multiple elements, different orders | Result depends/does not depend on order per contract |
| Multiple partitions | Combiner neither loses nor duplicates data |
| Null values (if permitted) | Callback and finisher handle consistently |
| Very large numbers | No overflow or clear overflow policy |
| Parallel | No races within the allowed usage model |
| R = immutable value | Final result cannot be mutated directly via public API |

## 17. Complete Java 17+ Program: Statistics Collector

Place the following code in `CollectorComponentsDemo.java`. This standalone program defines all types, imports, and tests the four components; it requires no database or external framework.

```java
import java.util.List;
import java.util.Objects;
import java.util.stream.Collector;
import java.util.stream.IntStream;

public class CollectorComponentsDemo {

    static final class MutableStats {
        long count;
        long sum;

        void add(Integer number) {
            Objects.requireNonNull(number, "number");
            count++;
            sum += number;
        }

        MutableStats merge(MutableStats other) {
            count += other.count;
            sum += other.sum;
            return this;
        }
    }

    record Stats(long count, long sum, double average) {}

    static Collector<Integer, MutableStats, Stats> collector() {
        return Collector.of(
            MutableStats::new,
            MutableStats::add,
            MutableStats::merge,
            a -> new Stats(
                a.count,
                a.sum,
                a.count == 0
                    ? 0.0
                    : (double) a.sum / a.count
            )
        );
    }

    static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        Collector<Integer, MutableStats, Stats> c =
            collector();

        Stats sequential = List.of(2, 4, 6, 8).stream()
            .collect(c);

        check(
            sequential.equals(new Stats(4, 20, 5.0)),
            "Sequential statistics wrong"
        );

        Stats parallel = IntStream.rangeClosed(1, 1_000)
            .parallel()
            .boxed()
            .collect(c);

        check(parallel.count() == 1_000, "Wrong count");
        check(parallel.sum() == 500_500, "Wrong sum");
        check(parallel.average() == 500.5, "Wrong average");

        // Force combiner to run on two data partitions.
        MutableStats left = c.supplier().get();
        MutableStats right = c.supplier().get();

        c.accumulator().accept(left, 2);
        c.accumulator().accept(left, 4);
        c.accumulator().accept(right, 6);
        c.accumulator().accept(right, 8);

        MutableStats merged = c.combiner().apply(left, right);
        Stats manual = c.finisher().apply(merged);

        check(manual.equals(sequential), "Wrong combiner");

        // Supplier initializes neutral state.
        Stats empty = List.<Integer>of().stream().collect(c);
        check(
            empty.equals(new Stats(0, 0, 0.0)),
            "Wrong empty case"
        );

        System.out.println(sequential);
        System.out.println(parallel);
        System.out.println(empty);
    }
}
```

Representative output:

```text
Stats[count=4, sum=20, average=5.0]
Stats[count=1000, sum=500500, average=500.5]
Stats[count=0, sum=0, average=0.0]
```

### 17.1. Why Does This Program Fit Functional Programming?

- The aggregation rule is expressed as **a clearly typed Collector**.
- `MutableStats` is an **intermediate implementation detail**, never returned outside.
- The final result is the `Stats` record; computing the average resides in the finisher.
- There is no I/O in the accumulator and combiner; `System.out.println` appears only in the outer `main` layer.
- Data can be partitioned and merged because `count/sum` addition obeys the laws within the illustrated domain.
- Tests do not need to alter system time or random sources.

### 17.2. What the Example Leaves Unresolved

- No policy chosen when `long` sum overflows.
- Null errors are not represented as a `Result` type; the callback throws `NullPointerException` on null.
- Does not handle `double` inputs or decimal precision in financial calculations.
- Has not benchmarked performance before/after replacing with `Collectors.summarizingInt` or `teeing`.
- Has not run domain QA / integration testing with real workloads.

A good practice exercise is comparing the custom collector with `Collectors.summarizingInt(Integer::intValue)` to understand what the standard API already provides.

## 18. Design Choices When Using Collector in Real Software

When aggregating data, consider in order:

1. **Is there a suitable standard collector?** Try `toList`, `toSet`, `joining`, `groupingBy`, `partitioningBy`, `summarizingInt`, `mapping`, `collectingAndThen`, or `teeing`.
2. **What type must the final result have?** If an immutable record or typed report is needed, decide `R` first and then design `A`.
3. **Can partial results be merged?** Look for a merge operation with **identity** and **associativity**.
4. **Does the supplier create an independent, neutral container?** Do not use a shared mutable object.
5. **Does the accumulator mutate only internal state?** Avoid I/O and mutating external references.
6. **Does the combiner preserve all required information and ordering?** Test by splitting data manually.
7. **Must the finisher actually run?** If producing an immutable copy or changing types, do not mark `IDENTITY_FINISH`.
8. **Is concurrent reduction needed?** Use `CONCURRENT` only when the container and all updates truly support it; parallel does not imply a concurrent collector is needed.
9. **Are there empty inputs, nulls, duplicate keys, or numeric overflows?** Define the contract for each case.
10. **Have you measured performance?** A custom collector can be more complex or slower than standard JDK collectors.

### 18.1. Quick Selection Table

| Need | Suggestion |
| --- | --- |
| Collect elements into a list | `Collectors.toList()` or `Stream.toList()` depending on mutability contract |
| Need an exact collection class | `Collectors.toCollection(factory)` |
| Unmodifiable list result | `Collectors.toUnmodifiableList()` / `collectingAndThen` |
| Build a map by key, keys may duplicate | `Collectors.toMap` with an explicit merge function |
| Group by key and count | `groupingBy(key, counting())` |
| Join strings with delimiter | `joining(delimiter)` |
| Numeric statistics | `summarizingInt/Long/Double` |
| Two aggregations on the same data | `teeing` (Java 12+) |
| Domain-specific result | `Collector.of`, verify all four components thoroughly |

### 18.2. Caution with Duplicate Keys and Null

`Collectors.toMap(keyMapper, valueMapper)` can throw `IllegalStateException` when two elements produce the same key in the overload without a merge function. If duplicate keys are a normal business case, pass a **merge function** with an explicit policy (keep old, keep new, accumulate, or return an error at the boundary).

Other collectors have their own null rules. For example, `Collectors.toUnmodifiableList` disallows null elements. Do not assume all collectors accept null or handle duplicate keys the same way.

## 19. Common Misconceptions

1. **"A Collector is just a List."** False: `Collector<T,A,R>` is an aggregation specification and can return many types of `R`.
2. **"T, A, and R are always the same type."** False. `Integer → MutableStats → Stats` is a counterexample.
3. **"Supplier runs exactly once for every collect."** There is no such guarantee during partitioning or parallel execution.
4. **"Supplier can return a shared mutable singleton list."** False for collectors needing independent containers.
5. **"Accumulator must return A for the computation to work."** False: the SAM of accumulator is `void accept(A,T)`.
6. **"Combiner is just an optimization so it can be written arbitrarily."** False. It must merge partitions correctly and obey the laws.
7. **"If sequential runs fine, the collector definitely runs fine in parallel."** False: the combiner may never have been exercised.
8. **"Combiner must be commutative."** Not necessarily. List concatenation must preserve order, even though concatenation is associative.
9. **"Combiner can just return left because right will be handled automatically."** False: right's data is lost.
10. **"Finisher is always called and is always identity."** False: it can convert `A → R`, and `IDENTITY_FINISH` allows skipping the finisher.
11. **"Marking IDENTITY_FINISH when using List.copyOf is fine."** False: it breaks the immutable result contract.
12. **"Parallel Stream requires the collector to be CONCURRENT."** False: a non-concurrent collector can still be split into separate containers and merged.
13. **"CONCURRENT just requires using ArrayList in a parallel stream."** False: `ArrayList.add` is unsafe when multiple threads update the same instance.
14. **"UNORDERED means every result has its order scrambled."** No: it means the collector does not promise dependence on encounter order.
15. **"Mutation in accumulator makes the entire pipeline impossible to reason about."** Not necessarily: bounded local mutation can be a safe implementation detail under contract.
16. **"Collectors.toList always returns a mutable ArrayList."** The API does not guarantee that.
17. **"Stream.toList and Collectors.toList share the same contract."** No: `Stream.toList()` returns an unmodifiable list.
18. **"You can use reduce with the same mutable identity in a parallel stream."** Usually breaks the contract because partitions can share the identity object.
19. **"Adding doubles is always strictly associative like real numbers."** False due to rounding error.
20. **"One parallel test matching sequential is enough to prove a collector is right."** Not enough: you must check the laws and edge cases.

## 20. Practice Exercises

**Exercise 1 — Three types.** For `Collector<Integer, MutableStats, Stats>`, explain `T`, `A`, `R`. Why should `MutableStats` not be returned directly to callers if the goal is an immutable result?

**Exercise 2 — Supplier.** Create a valid `Supplier<List<String>>` for a collector. State the bug if the supplier always returns the same `ArrayList`.

**Exercise 3 — Accumulator.** Write a `BiConsumer<List<String>, String>` adding a string to a list. Why does it have a `void` return type even though `List.add` returns boolean?

**Exercise 4 — Combiner.** Write a `BinaryOperator<List<Integer>>` concatenating two lists with left before right. Give an input where `(left,right) -> left` loses data.

**Exercise 5 — Finisher.** Design `MutableStats(count,sum) → Stats(count,sum,average)`, handling `count = 0`. May `IDENTITY_FINISH` be declared?

**Exercise 6 — Collector.of.** Write `Collector<String, ArrayList<String>, List<String>>` using `Collector.of`: create a new list, add strings, merge lists, and return the result via `List.copyOf`.

**Exercise 7 — Identity law.** Explain why a supplier returning `new ArrayList<>(List.of("DEFAULT"))` can produce multiple `"DEFAULT"` entries if the Stream splits into multiple partitions.

**Exercise 8 — Associativity.** Given merge operation `a - b`. Prove with three numbers that it is not associative; why should it not be used to merge partial results?

**Exercise 9 — Ordering.** Use list concatenation to illustrate why `A ++ B` differs from `B ++ A` even though concatenation is associative.

**Exercise 10 — Parallel.** A collector has `count++` on `MutableStats` without marking `CONCURRENT`. Why can it work with a parallel stream when supplier/combiner are valid? If `CONCURRENT` is attached, what risk arises?

**Exercise 11 — Characteristics.** Distinguish `CONCURRENT`, `UNORDERED`, `IDENTITY_FINISH`. For a collector returning `List.copyOf`, which characteristic must definitely not be used?

**Exercise 12 — Reduce or collect.** Compare `reduce(0,Integer::sum)` with `collect(Collectors.toList())`. Why is using a mutable list as the identity of a parallel `reduce` dangerous?

**Exercise 13 — Built-in collector.** Given `Stream<Person>` with `name` and `city`. Write the collection `Map<String,Long>` counting people per city using built-in collectors.

**Exercise 14 — teeing.** Given `Stream<Integer>`, use `Collectors.teeing(counting(), summingLong(...), ...)` to build a record with `count` and `sum`.

**Exercise 15 — Testing.** Write a test accumulating two separate containers holding `[2,4]` and `[6,8]` respectively, invoke combiner then finisher, and compare against directly collecting `[2,4,6,8]`.

**Exercise 16 — Effect boundaries.** Why can an accumulator writing to a database per element become hard to reason about when switching to parallel mode? Propose a functional core – imperative shell organization.

### Suggested Answers

- **Exercise 1:** `T=Integer` is the source element; `A=MutableStats` is the accumulation state; `R=Stats` is the final result; returning a record avoids exposing mutable state.
- **Exercise 2:** `ArrayList::new` or `() -> new ArrayList<>()`. A mutable singleton causes partitions to share data.
- **Exercise 3:** `(list,s) -> list.add(s)` or `List::add`. `BiConsumer` ignores the return value of the add call.
- **Exercise 4:** `(left,right) -> {left.addAll(right); return left;}`; with `left=[1]`, `right=[2]`, returning just left loses `2`.
- **Exercise 5:** `count == 0 ? 0.0 : (double) sum/count`; do not use `IDENTITY_FINISH` because `A → R` changes.
- **Exercise 6:** `Collector.of(ArrayList::new, ArrayList::add, (l,r) -> {l.addAll(r);return l;}, List::copyOf)` with an appropriate target type.
- **Exercise 7:** Each new container starts with a default element, so the result depends on container count.
- **Exercise 8:** `(10-3)-2=5` differs from `10-(3-2)=9`, violating associativity.
- **Exercise 9:** `[A]++[B]=[A,B]` whereas `[B]++[A]=[B,A]`; encounter order must be preserved.
- **Exercise 10:** Without CONCURRENT, containers can be processed separately and then merged; attaching CONCURRENT allows multiple threads to run `count++` together and lose updates.
- **Exercise 11:** `CONCURRENT` describes updating the same container; `UNORDERED` describes encounter order; `IDENTITY_FINISH` describes whether the finisher can be skipped. With `List.copyOf`, do not use `IDENTITY_FINISH`.
- **Exercise 12:** `reduce` fits value combination with an identity and associative operator; `collect` accumulates into fresh containers. A shared mutable identity can cause races, duplication, or data loss.
- **Exercise 13:** `people.collect(groupingBy(Person::city, counting()))` with appropriate `Collectors` imports.
- **Exercise 14:** `Collectors.teeing(Collectors.counting(), Collectors.summingLong(Integer::longValue), CountAndSum::new)`.
- **Exercise 15:** Two independent containers, merged in order then finished, yielding `Stats(4,20,5.0)` just like direct collection.
- **Exercise 16:** Count, timing, and order of DB updates can depend on how the source is split/processed. Separate result computation from I/O writes, performing commits in the outer layer with clear transaction/retry policies.

## Conclusion

**`Supplier` creates a neutral container, `accumulator` folds each element into the container, `combiner` merges partial results, and `finisher` produces the final value.** Those four components form the mechanism of `Collector<T,A,R>` and explain why built-in collectors can aggregate data both sequentially and in parallel under one unified contract.

In Functional Programming thinking, what matters is not only writing a concise `Collector.of`, but **designing an intermediate type with enough information**, guaranteeing **identity and associativity**, isolating **mutation inside collector-owned containers**, declaring accurate **Characteristics**, and deciding when an **immutable result** is needed via the finisher. Understanding these principles lets us choose the right standard collector or write custom collectors that are reliable, testable, and maintainable.
