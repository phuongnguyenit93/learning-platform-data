# Stateless and Non-Interfering Requirements and Shared-State Pitfalls in Parallel

The mapper passed to `Stream.mapMulti` is a behavioral parameter: it describes how to turn each source element into zero, one, or many output elements. By the Stream API contract, behavioral parameters must be **stateless** and **non-interfering**. This is especially important when the pipeline runs in parallel, because mappers for multiple elements may execute concurrently and out of encounter order.

A safe mapper typically depends only on the current element along with immutable configuration, and emits results directly through the Consumer. Do not modify the source being traversed, and do not use shared mutable variables, collections, or objects to coordinate across mapper invocations.

## 1. What Does Stateless Mean?

A mapper is *stateless* when the result of processing an element does not depend on any state that can change while the pipeline is running.

Stateless example: each number emits itself and its square:

```java
import java.util.stream.IntStream;

int[] values = IntStream.of(2, 3, 4)
    .mapMulti((number, emit) -> {
        emit.accept(number);
        emit.accept(number * number);
    })
    .toArray();
```

The result from each element depends only on that number itself. Processing 2 does not alter the result of processing 3.

A mapper can read immutable configuration created before the pipeline. For example:

```java
import java.util.Set;
import java.util.stream.IntStream;

Set<Integer> allowed = Set.of(2, 3, 5, 7);

int[] selected = IntStream.of(1, 2, 3, 4, 5, 6, 7)
    .mapMulti((number, emit) -> {
        if (allowed.contains(number)) {
            emit.accept(number);
        }
    })
    .toArray();
```

The set `allowed` does not change while the Stream runs. Each element's result depends solely on the source value and this stable configuration.

Stateless does not mean a mapper is strictly forbidden from declaring local variables. A mutable object newly created within each mapper invocation and used only inside that invocation can be safe because it is not shared across elements:

```java
import java.util.List;

record Person(String firstName, String lastName) {}

List<Person> people = List.of(
    new Person("An", "Nguyen"),
    new Person("Binh", "Tran")
);

List<String> labels = people.stream()
    .<String>mapMulti((person, emit) -> {
        StringBuilder label = new StringBuilder();

        label.append(person.lastName())
            .append(", ")
            .append(person.firstName());

        emit.accept(label.toString());
    })
    .toList();
```

Each mapper invocation creates its own `StringBuilder`. The builder is neither saved externally nor shared with other elements; the output is emitted as a `String`.

## 2. Stateful Mappers Make Results Depend on Previous Processing

A mapper becomes *stateful* when it reads or modifies shared state across invocations.

Example using an array as a counter:

```java
import java.util.stream.IntStream;

int[] counter = {0};

int[] sequence = IntStream.of(10, 20, 30, 40)
    .mapMulti((number, emit) -> {
        emit.accept(++counter[0]);
    })
    .toArray();
```

The result depends on how many times the mapper has already run previously. The value emitted for an element is no longer determined solely by the source element.

With a sequential Stream, the example might happen to produce 1, 2, 3, 4. Yet if switched to a parallel Stream, mapper invocations may execute concurrently and execution order is not guaranteed. The counter array also risks a race condition because incrementing is not an atomic operation.

Do not rely on the order in which mappers are called to assign sequence numbers, allocate IDs, or build accumulated state. If business logic needs stable indices, include the index in the source data or use a pure transformation based on that index.

## 3. AtomicInteger Does Not Turn a Stateful Mapper into a Stateless One

You can replace the counter array with `AtomicInteger` to avoid a race condition when incrementing the counter:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;

AtomicInteger counter = new AtomicInteger();

int[] sequence = IntStream.of(10, 20, 30, 40)
    .parallel()
    .mapMulti((number, emit) -> {
        emit.accept(counter.incrementAndGet());
    })
    .toArray();
```

`AtomicInteger` ensures each increment is atomic, yet the mapper still depends on shared mutable state. Which value gets assigned to which source number depends on parallel execution scheduling; results can differ across runs.

Thread-safe and stateless are two distinct requirements:

- **Thread-safe** addresses whether concurrent access avoids race conditions.
- **Stateless** addresses whether the processing result for an element depends on mutable state from other invocations.

Using `AtomicInteger` can resolve counter update contention, but it does not make the mapper's result independent per element. If deterministic order is needed, redesign the input data to carry indices or IDs assigned before running the pipeline.

## 4. Wrong Approach: Modifying the Source Collection Inside the Mapper

*Non-interfering* means not interfering by modifying the data source while the pipeline is consuming that source, unless the source is explicitly designed to support concurrent modification under its own contract.

The following example modifies the very `List` being traversed:

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> source = new ArrayList<>(List.of(1, 2, 3));

List<Integer> expanded = source.stream()
    .<Integer>mapMulti((number, emit) -> {
        emit.accept(number);

        if (number == 2) {
            source.add(4);
        }
    })
    .toList();
```

The mapper calls `source.add(4)` while the Stream is iterating over `source`. For standard collections like `ArrayList`, this can cause `ConcurrentModificationException` or invalidate traversal behavior under the non-interference requirement.

The right way is to emit data into the pipeline and collect results separately:

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> source = new ArrayList<>(List.of(1, 2, 3));

List<Integer> expanded = source.stream()
    .<Integer>mapMulti((number, emit) -> {
        emit.accept(number);

        if (number == 2) {
            emit.accept(4);
        }
    })
    .toList();
```

If you need to update a collection after processing completes, do so in a separate step after the terminal operation. Do not alter the source structure while the Stream is traversing it.

## 5. Do Not Mutate Objects Belonging to the Source Being Processed

Interfering with the source is not limited to adding or removing elements from a collection. Mutating the state of objects in the source while the pipeline is running can also make results depend on execution order and timing.

Example to avoid:

```java
import java.util.List;

class Account {
    private long balance;

    Account(long balance) {
        this.balance = balance;
    }

    long balance() {
        return balance;
    }

    void addBonus(long amount) {
        balance += amount;
    }
}

List<Account> accounts = List.of(
    new Account(1_000L),
    new Account(2_000L)
);

long[] balances = accounts.stream()
    .mapMultiToLong((account, emit) -> {
        account.addBonus(100L);
        emit.accept(account.balance());
    })
    .toArray();
```

The mapper both mutates the source object and emits a value. If the same object is used elsewhere or multiple tasks read it concurrently, results may become timing-dependent and cause race conditions.

A safer design is creating new result values without modifying input objects:

Continuing with the `Account` class and `accounts` list declared in the example above:

```java
long[] adjustedBalances = accounts.stream()
    .mapMultiToLong((account, emit) -> {
        emit.accept(account.balance() + 100L);
    })
    .toArray();
```

The calculation only reads the current balance and emits a new value. `Account` is not modified inside the pipeline.

## 6. Shared Mutable State Pitfalls When Using Parallel Streams

In a parallel Stream, multiple mapper invocations can run on different threads simultaneously. If they all write to a regular mutable collection, the program can suffer race conditions, lost elements, or collection structure corruption.

Unsafe example:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.IntStream;

List<Integer> sideEffects = new ArrayList<>();

int[] values = IntStream.rangeClosed(1, 1_000)
    .parallel()
    .mapMulti((number, emit) -> {
        sideEffects.add(number);
        emit.accept(number);
    })
    .toArray();
```

`ArrayList` does not support multiple threads adding elements concurrently without synchronization. Mappers may call `add` simultaneously, so `sideEffects` may miss elements or enter an unexpected state.

Even if you replace `ArrayList` with a thread-safe collection, writing shared side effects inside a mapper still makes logic depend on external state and execution order. Let the Stream collect results through a terminal operation.

## 7. Use Pipeline Results Instead of Collection Side Effects

If the goal is collecting emitted values, use `toList()` or a collector:

```java
import java.util.List;
import java.util.stream.IntStream;

List<Integer> values = IntStream.rangeClosed(1, 1_000)
    .parallel()
    .mapMulti((number, emit) -> {
        emit.accept(number);
        if (number % 2 == 0) {
            emit.accept(-number);
        }
    })
    .boxed()
    .toList();
```

The Stream framework manages combining the results of parallel processing partitions. The mapper does not need to write into a shared `ArrayList` itself.

If you need an `ArrayList` that can be modified after collection, use a collector:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

List<Integer> values = IntStream.rangeClosed(1, 1_000)
    .parallel()
    .mapMulti((number, emit) -> {
        emit.accept(number);
    })
    .boxed()
    .collect(Collectors.toCollection(ArrayList::new));
```

The collector creates separate accumulation containers for processing partitions and combines them according to the Collector contract. There is no need to share an external `ArrayList` across mappers.

With primitive Streams, you can also use specialized terminal operations such as `sum()`, `count()`, `summaryStatistics()`, or `toArray()` instead of creating wrapper collections just to aggregate numbers.

## 8. Computing Sums and Statistics via Reduction Instead of Shared Counters

Do not update a shared total variable inside the mapper:

```java
import java.util.concurrent.atomic.AtomicLong;
import java.util.stream.IntStream;

AtomicLong total = new AtomicLong();

IntStream.rangeClosed(1, 1_000)
    .parallel()
    .mapMulti((number, emit) -> {
        emit.accept(number);
        total.addAndGet(number);
    })
    .toArray();

long result = total.get();
```

Even though `AtomicLong` protects the addition, the mapper still has side effects and depends on shared state. If the goal is summing numbers, emit data into the pipeline and use reduction:

```java
import java.util.stream.IntStream;

long total = IntStream.rangeClosed(1, 1_000)
    .parallel()
    .mapMulti((number, emit) -> {
        emit.accept(number);
    })
    .asLongStream()
    .sum();
```

If each number emits multiple results, reduction still applies after the mapper:

```java
import java.util.stream.IntStream;

long total = IntStream.rangeClosed(1, 100)
    .parallel()
    .mapMulti((number, emit) -> {
        emit.accept(number);
        if (number % 2 == 0) {
            emit.accept(number * 10);
        }
    })
    .asLongStream()
    .sum();
```

The total is computed from values emitted by the pipeline. This expresses the goal directly and allows the Stream framework to perform parallel-friendly reduction.

Note: `IntStream.sum()` adds using `int` and can overflow. Convert to `LongStream` before summing if the total range may exceed `int`. `LongStream.sum()` can also overflow if the total exceeds `long` limits; when larger exact sums are needed, use `BigInteger`.

## 9. Mapper Execution Order Is Not Encounter Order

For a Stream with encounter order, certain terminal operations such as `toList()` and `toArray()` preserve result element order according to encounter order. However, that does not mean mappers in a parallel Stream are invoked in source order.

For example, each number emits itself and its negative counterpart if it is even:

```java
import java.util.List;
import java.util.stream.IntStream;

List<Integer> values = IntStream.rangeClosed(1, 4)
    .parallel()
    .mapMulti((number, emit) -> {
        emit.accept(number);

        if (number % 2 == 0) {
            emit.accept(-number);
        }
    })
    .boxed()
    .toList();
```

With an encounter-ordered source and an order-preserving terminal operation, the resulting list is `[1, 2, -2, 3, 4, -4]`. The mapper for 4 may still start or finish before the mapper for 2.

Therefore:

- Do not use mapper invocation order to assign sequence numbers or create business timestamps.
- Do not assume side effects happen in encounter order.
- If ordered results are required, use an encounter-ordered source and an order-preserving terminal operation.
- If `unordered()` is used, do not rely on result order.

`forEachOrdered()` can request that the terminal action execute in encounter order, yet it does not turn a stateful mapper into a safe callback nor make modifying the source valid.

## 10. Stateless Mappers with Multiple Emissions in Parallel

A mapper can emit multiple values for one element and remain stateless if all results depend solely on the current element and immutable configuration data.

```java
import java.util.List;
import java.util.Set;

record OrderLine(String sku, int quantity) {}

List<OrderLine> lines = List.of(
    new OrderLine("BOOK-01", 2),
    new OrderLine("PEN-02", 3),
    new OrderLine("BAG-03", 1)
);

Set<String> trackedSkus = Set.of("BOOK-01", "BAG-03");

List<String> events = lines.parallelStream()
    .<String>mapMulti((line, emit) -> {
        if (trackedSkus.contains(line.sku())) {
            for (int index = 0; index < line.quantity(); index++) {
                emit.accept(line.sku() + "#" + (index + 1));
            }
        }
    })
    .toList();
```

Each mapper invocation reads only one `OrderLine`, reads the immutable `trackedSkus` set, and emits result strings. No state is updated to affect the mapper of another order line.

Because `lines` has an encounter order and `toList()` preserves order, the resulting list also preserves line order and emission order within each line. Mapper execution itself can still run in parallel.

## 11. When to Use collect, reduce, or a Separate Stateful Component?

Choose the mechanism according to the goal:

| Goal | Suitable approach |
|---|---|
| Emit and transform each element independently | `mapMulti` with a stateless mapper |
| Compute integer sum | `sum()` or `mapToLong(...).sum()` |
| Compute min, max, average, and count | `summaryStatistics()` |
| Collect results into a list | `toList()` or `collect(...)` |
| Group data by key | `Collectors.groupingBy(...)` or a suitable collector |
| Compute a combined result from elements | `reduce(...)` with an appropriate accumulator/combiner |
| Manage ordered state or dependency on prior elements | Explicit loop or clearly designed stateful component |

`reduce` requires the identity, accumulator, and combiner to satisfy the associativity contract; do not use an accumulator with side effects or external state dependencies. For problems that collect multiple elements, a collector is usually better suited than manually managing a shared collection.

If an algorithm genuinely needs the previous element to compute the next one—such as generating sequential numbers or computing meaningful accumulated business state—consider a clear sequential loop. Do not force a stateful algorithm into a parallel Stream using mutable variables or atomic counters.

## 12. Rules Applying to Streams and Primitive Streams

Stateless and non-interfering requirements do not apply only to `Stream<T>.mapMulti`. They also apply to behavioral parameters of other Stream operations and primitive variants:

| Method | Mapper/Consumer | Result type |
|---|---|---|
| `Stream<T>.mapMulti` | `BiConsumer` and `Consumer<R>` | `Stream<R>` |
| `Stream<T>.mapMultiToInt` | `BiConsumer` and `IntConsumer` | `IntStream` |
| `Stream<T>.mapMultiToLong` | `BiConsumer` and `LongConsumer` | `LongStream` |
| `Stream<T>.mapMultiToDouble` | `BiConsumer` and `DoubleConsumer` | `DoubleStream` |
| `IntStream.mapMulti` | `IntMapMultiConsumer` and `IntConsumer` | `IntStream` |
| `LongStream.mapMulti` | `LongMapMultiConsumer` and `LongConsumer` | `LongStream` |
| `DoubleStream.mapMulti` | `DoubleMapMultiConsumer` and `DoubleConsumer` | `DoubleStream` |

Primitive Streams reduce the need for boxing numeric values, but they do not automatically make a mapper safe under parallel execution. An `IntConsumer` or `LongConsumer` can still be invoked from different mapper calls during parallel processing. Do not use a shared mutable array, counter, or collection merely because the output is primitive.

## 13. Checklist for Reviewing a Mapper Before Running in Parallel

Before switching a pipeline to `.parallel()` or `.parallelStream()`, check:

1. **Does the result depend on prior elements?** If so, the mapper is using external state or order.
2. **Does the mapper read shared mutable state?** If state can change while the pipeline runs, results can be unstable.
3. **Does the mapper write to an external collection or counter?** Move collection into a terminal operation or collector.
4. **Does the mapper modify the source or objects belonging to the source?** Do not interfere with the source while traversing it.
5. **Can multiple threads modify the same object?** Eliminate shared mutability or design separate synchronization outside the mapper.
6. **Does result order matter?** Use an encounter-ordered source and an order-preserving terminal operation when needed.
7. **Can it be expressed as a reduction?** Use `sum`, `summaryStatistics`, `reduce`, or a collector instead of a stateful counter.
8. **Does the mapper rely only on the current element and immutable configuration?** That is a good sign of a stateless mapper.

Do not choose a parallel Stream just because it is available. If the mapper has stateful logic, data is small, or processing cost is low, a sequential Stream or clear loop may be more appropriate.

## 14. Common Mistakes

**Using a counter variable outside the mapper.** Each element mutates shared state, making the mapper stateful and risking race conditions. Put indices in the source or use an appropriate reduction.

**Replacing a regular variable with AtomicInteger and thinking the mapper is stateless.** Atomics only protect concurrent updates; the mapper still depends on changing state and value assignment per element is order-non-deterministic.

**Adding elements to the source collection inside the mapper.** This is source interference and can cause errors during traversal. Emit results through the Consumer and collect separately after the pipeline.

**Writing to a shared ArrayList in a parallel mapper.** ArrayList is not safe for concurrent updates. Use `toList()` or a collector so the Stream manages collection.

**Assuming a synchronized collection solves everything.** Synchronization protects the data structure, but does not make the mapper stateless, does not guarantee business order, and can create a performance bottleneck.

**Relying on mapper invocation order.** Parallel Streams do not guarantee mappers run in encounter order. Rely on result order only when both source and terminal operation preserve order.

**Thinking local mutable objects are always wrong.** Objects created privately inside a mapper invocation, not shared, and not mutating the source can be safe. The problem is shared mutable state or making results depend on other invocations.

**Using side effects in intermediate operations for logging or mandatory business updates.** Pipelines can short-circuit or optimize stages; do not rely on a mapper being called once per element to guarantee side effects.

**Using double for values requiring decimal precision.** Primitive specialization does not fix IEEE 754 rounding errors. For currency or exact decimals, choose `BigDecimal` or an integer representation in smallest units when appropriate.

## 15. Key Takeaways

- Stream behavioral parameters, including `mapMulti` mappers, should be **stateless** and **non-interfering**.
- Stateless means each element's result does not depend on mutable state from other executions.
- Non-interfering means not modifying the data source while the pipeline is consuming it, except for concurrent sources with specific contracts.
- Local mutable objects can be safe if created privately in the mapper and neither shared nor mutating the source.
- Parallel Streams may run multiple mappers concurrently; do not write to shared mutable arrays, counters, or collections.
- `AtomicInteger` and synchronized collections do not automatically make a stateful mapper stateless.
- Use `toList()`, collectors, `sum()`, `summaryStatistics()`, or `reduce()` to gather and aggregate results.
- Encounter order of results does not mean mapper execution order.
- If an algorithm depends on prior element state or order, use an explicit loop or separate stateful component instead of forcing it into a parallel mapper.

A `mapMulti` mapper is suited for parallel Streams when each invocation can process independently: reading only the current element and stable configuration, emitting results via the Consumer, never modifying the source, and never updating shared mutable state. Such a design keeps pipelines predictable and safer under parallel execution while still taking advantage of `mapMulti`'s ability to emit zero, one, or many elements.
