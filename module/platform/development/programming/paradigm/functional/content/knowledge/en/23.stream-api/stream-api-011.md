# Encounter Order, forEach, and forEachOrdered

When working with Java Streams, it is easy to observe that a pipeline running with `stream()` produces “ordered” output, yet switching to `parallelStream()` makes log lines appear scrambled. Did Stream reverse elements? Do we need `sorted()` to fix it? And does `forEachOrdered()` force the entire pipeline to run sequentially?

To answer, we must distinguish **encounter order** (element ordering defined by the source and pipeline), **execution order of individual transformations**, and **execution order of the final actions**. These are three related yet distinct concepts.

This lesson belongs to the **Stream API** chapter of the **`FUNCTIONAL_PROGRAMMING`** module. We use Java 17 examples to understand composing Stream operations, lazy evaluation, pure functions, immutable data, and trade-offs around side effects. The goal is designing behavior properly, not treating `forEachOrdered` as a cure-all for every ordering issue.

After this lesson, you can:

- Explain **encounter order** and determine whether a Stream source has deterministic ordering.
- Distinguish `forEach`, `forEachOrdered`, `sorted`, `toList`, and `unordered`.
- Accurately predict what is guaranteed when using `parallelStream()`.
- Understand the scope of the **happens-before** guarantee in `forEachOrdered`.
- Choose how to collect data and execute I/O without relying on unguaranteed callback ordering.
- Write tests verifying correctness of ordered pipelines without asserting a specific parallel execution schedule.

## 1. What Is Encounter Order?

**Encounter order** is the order in which a Stream is defined to “encounter” its elements. This order typically originates from the **data source**, though it can be altered or discarded by operations in the pipeline.

For example, a `List` has positional order:

```java
import java.util.List;

List<String> names = List.of("Lan", "An", "Minh");

System.out.println(names);
// [Lan, An, Minh]

System.out.println(names.stream().toList());
// [Lan, An, Minh]
```

A Stream created from a `List` has encounter order `Lan → An → Minh`. Applying pure `map` or `filter` normally preserves the relative order of surviving elements:

```java
List<String> result = names.stream()
        .filter(name -> name.length() >= 3)
        .map(name -> name.toUpperCase(java.util.Locale.ROOT))
        .toList();

System.out.println(result);
// [LAN, MINH]
```

Here `filter` drops `An`, while `map` transforms each element's content. Output still follows the relative order of retained elements from `names`.

**Having encounter order** does not mean Stream always evaluates every callback sequentially from start to finish. It means the Stream carries a **logical ordering constraint** that order-respecting operations must honor.

## 2. Which Sources Have Encounter Order?

Stream sources differ in ordering traits:

| Source | Deterministic encounter order? | Notes |
| --- | --- | --- |
| `List.of(...)`, `ArrayList` | Yes | By element position in the list |
| `LinkedHashSet` | Yes | By insertion order, under standard iteration configuration |
| `TreeSet` | Yes | By comparator or natural ordering |
| `HashSet` | No guaranteed encounter order | Iteration order may look stable in one run, yet is not contracted |
| `HashMap.entrySet()` | No guaranteed order | `HashMap` does not promise entry traversal order |
| `IntStream.range(1, 5)` | Yes | Sequence `1, 2, 3, 4` |
| `Stream.of("A", "B")` | Yes | By order of supplied arguments |

Testing with an insertion-ordered set:

```java
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

Set<Integer> insertionOrdered =
        new LinkedHashSet<>(List.of(30, 10, 20));

insertionOrdered.stream().forEachOrdered(System.out::println);
// 30
// 10
// 20
```

Meanwhile, `HashSet` promises no order:

```java
import java.util.HashSet;
import java.util.List;
import java.util.Set;

Set<Integer> unorderedSource =
        new HashSet<>(List.of(30, 10, 20));

unorderedSource.stream().forEachOrdered(System.out::println);
// No specific order is guaranteed.
```

In the `HashSet` example, `forEachOrdered` **does not invent** insertion order or ascending order. If the source lacks encounter order, this method has no defined element order to preserve.

> **Key rule:** An order observed incidentally in one run does not mean the API guaranteed that order.

## 3. Three Kinds of Order Not to Conflate

At least three kinds of order can be observed when a pipeline runs:

| Kind of order | Question | Can differ under parallel execution? |
| --- | --- | --- |
| **Encounter order** | Which element logically precedes another? | Can remain preserved even when processed in parallel |
| **Processing order** | For which element did `map`/`filter` callbacks actually run first? | Yes; threads can process out of encounter order |
| **Terminal action order** | In what order are `forEach`/`forEachOrdered` callbacks executed? | Depends on terminal operation and source |

For example, a Stream has encounter order `4 → 1 → 3 → 2`. `map` calls can run `3` before `4` in parallel. Yet when collected with an order-preserving terminal operation, the result can still be `40, 10, 30, 20` matching the original order.

```mermaid
flowchart TD
    A["List source: 4 → 1 → 3 → 2"] --> B["Parallel pipeline: map(x → x × 10)"]
    B --> C["map callbacks may run out of order"]
    B --> D["toList: result 40, 10, 30, 20"]
    B --> E["forEachOrdered: actions 40 → 10 → 30 → 20"]
    B --> F["forEach: no action order guarantee"]
```

This is why **output order can be deterministic** while **execution order of intermediate callbacks is nondeterministic**.

## 4. What Does `forEach` Do, and What Does It Not Promise?

`Stream.forEach(Consumer<? super T> action)` is a **terminal operation**: it consumes the Stream to execute an action on elements.

```java
import java.util.List;

List<Integer> values = List.of(4, 1, 3, 2);

values.stream().forEach(System.out::println);
```

In this familiar sequential usage, output normally matches list traversal order:

```text
4
1
3
2
```

However, `Stream.forEach`'s contract is designed for an action **not forced to follow encounter order**, especially in parallel execution. Do not extrapolate ordered printing in sequential code into a guarantee for `parallelStream()`.

Try:

```java
values.parallelStream().forEach(System.out::println);
```

Output might be `3, 2, 1, 4`, or another permutation. **There is no single fixed output order.** The runtime is free to execute actions for different elements at different times and on different threads.

This is not a Stream bug; it is an API design choice freeing `forEach` from synchronization costs when tasks can run independently.

### 4.1. `List.forEach` Is Not `Stream.forEach`

These two look similar yet belong to different APIs:

```java
List<String> codes = List.of("A", "B", "C");

codes.forEach(System.out::println);            // Iterable.forEach
codes.stream().forEach(System.out::println);   // Stream.forEach
codes.parallelStream().forEach(System.out::println);
```

On a standard `List`, `Iterable.forEach` iterates in list iteration order. `Stream.forEach` follows the Stream contract, whose parallel version does not guarantee encounter order.

Do not treat `collection.forEach` and `collection.parallelStream().forEach` as equivalent merely because both share the name `forEach`.

## 5. What Does `forEachOrdered` Guarantee?

`Stream.forEachOrdered(Consumer<? super T> action)` is also a **terminal operation**, yet it executes the action **in encounter order if the Stream has a defined encounter order**.

```java
import java.util.List;

List<Integer> values = List.of(4, 1, 3, 2);

values.parallelStream().forEachOrdered(System.out::println);
```

Output follows `List` element order:

```text
4
1
3
2
```

Even though the pipeline may process in parallel, the action for `4` must execute before `1`, then `3`, then `2`.

This **is not ascending sorting**. For ascending order, use `sorted()` in the pipeline:

```java
values.parallelStream()
      .sorted()
      .forEachOrdered(System.out::println);
// 1
// 2
// 3
// 4
```

### 5.1. Scope of the Happens-Before Guarantee

For `forEachOrdered`, Java specifies that executing the action for one element **happens-before** executing the action for the next element in encounter order.

Practical implications:

- `forEachOrdered` actions execute **element by element in logical order**.
- The runtime may still pick **different threads** to run actions for different elements.
- The happens-before guarantee applies to the **terminal action**; it does not force upstream `map`, `filter`, and source reads to run sequentially.

The next snippet appends digits to a `StringBuilder` purely to illustrate action ordering:

```java
import java.util.stream.IntStream;

StringBuilder trace = new StringBuilder();

IntStream.rangeClosed(1, 5)
        .parallel()
        .forEachOrdered(n -> trace.append(n));

System.out.println(trace); // 12345
```

Here `StringBuilder` is not thread-safe in general; the snippet relies specifically on **`forEachOrdered` actions occurring sequentially with a happens-before relationship**. That **does not** mean you can touch the same `StringBuilder` from parallel intermediate callbacks or unsynchronized external threads.

When **building string output**, pure composition via `collect` or `Collectors.joining` is far clearer than mutating an external `StringBuilder`:

```java
import java.util.stream.Collectors;
import java.util.stream.IntStream;

String result = IntStream.rangeClosed(1, 5)
        .parallel()
        .mapToObj(String::valueOf)
        .collect(Collectors.joining());

System.out.println(result); // 12345
```

## 6. `forEachOrdered` Does Not Force Preceding Stages to Run Sequentially

This is a very common misconception. Consider:

```java
import java.util.stream.IntStream;

IntStream.rangeClosed(1, 6)
        .parallel()
        .map(n -> {
            System.out.println("map: " + n);
            return n * 10;
        })
        .forEachOrdered(n -> System.out.println("out: " + n));
```

Lines starting with `out:` execute in order:

```text
out: 10
out: 20
out: 30
out: 40
out: 50
out: 60
```

However, **do not expect the program's entire stdout to match just that block**. `map:` lines can appear out of order and interleaved with `out:` lines because upstream `map` executes in parallel.

More importantly, if `map` updates shared state without synchronization, `forEachOrdered` **does not fix upstream race conditions**.

```java
// Code illustrating broken design; do not use for accumulation.
int[] total = {0};

IntStream.rangeClosed(1, 1_000)
        .parallel()
        .map(n -> {
            total[0] += n; // Race condition: concurrent callbacks mutate together.
            return n;
        })
        .forEachOrdered(n -> { /* do nothing */ });

// total[0] is not guaranteed to hold the right sum.
```

If the goal is summing, use a pure reduction:

```java
int sum = IntStream.rangeClosed(1, 1_000)
        .parallel()
        .sum();

System.out.println(sum); // 500500
```

When transforming data, use `map`, `filter`, `reduce`, or `collect` to return results instead of treating `forEachOrdered` as a patch for shared-variable mutations.

## 7. `sorted`, `unordered`, and `forEachOrdered` Are Three Different Things

These three tools are often confused because all relate to “order”:

| Tool | Role | Creates ascending order? |
| --- | --- | --- |
| `sorted()` | Sorts elements by natural order or comparator; establishes sorted encounter order | Yes, per sort criterion |
| `unordered()` | Removes the pipeline's encounter-order constraint, **without shuffling data** | No |
| `forEachOrdered(action)` | Executes action in existing encounter order, if defined | No |

Example on an initially non-ascending list:

```java
List<Integer> values = List.of(30, 10, 20);

values.parallelStream().forEachOrdered(System.out::println);
// 30, 10, 20 (one per line)

values.parallelStream().sorted().forEachOrdered(System.out::println);
// 10, 20, 30
```

Now with `unordered()`:

```java
values.parallelStream()
      .unordered()
      .forEachOrdered(System.out::println);
// No guarantee of 30, 10, 20 order.
```

`unordered()` is a **strong semantic hint** that the program does not require preserving encounter order. It can let the runtime optimize order-sensitive stages, especially in parallel. Yet `unordered()` **is not a shuffle function**: even if multiple runs print `30, 10, 20`, never treat that as a contract.

To get deterministic order by rule, use `sorted(comparator)` with an appropriate comparator instead of `unordered()` or relying on `HashSet` iteration order.

### 7.1. Imposing Order on an Unordered Source

`HashSet` promises no encounter order, yet `sorted` establishes a sorted order for the output:

```java
import java.util.HashSet;
import java.util.List;
import java.util.Set;

Set<Integer> numbers = new HashSet<>(List.of(30, 10, 20));

numbers.parallelStream()
       .sorted()
       .forEachOrdered(System.out::println);
// 10
// 20
// 30
```

Here `sorted()` itself defines output order. `forEachOrdered()` simply makes the print actions follow that order.

## 8. `toList` Still Preserves Encounter Order Even in Parallel

To produce an **ordered result value**, you do not need to write manually into an external list via `forEachOrdered`.

```java
import java.util.List;

List<Integer> source = List.of(40, 10, 30, 20);

List<Integer> scaled = source.parallelStream()
        .map(n -> n / 10)
        .toList();

System.out.println(scaled); // [4, 1, 3, 2]
```

With an ordered `List` source and order-preserving `map`, `toList` returns results in encounter order, **regardless of which element's callback finished first**.

In Java 16+, `Stream.toList()` returns a structurally unmodifiable list. `Collectors.toList()` makes no guarantees on concrete implementation or mutability; if a mutable `ArrayList` is needed, use `Collectors.toCollection(ArrayList::new)`.

Approach **not to use** for collecting in parallel:

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> result = new ArrayList<>();

source.parallelStream()
      .map(n -> n / 10)
      .forEach(result::add); // Unsafe: ArrayList mutated concurrently.
```

Here there are two independent flaws: `ArrayList` is not thread-safe for concurrent `add` calls, and `forEach` does not preserve encounter order in parallel.

Even changing to `Collections.synchronizedList(new ArrayList<>())` only synchronizes individual adds; **insertion order still does not follow source order**.

You could use `forEachOrdered(result::add)` on an ordered pipeline so additions happen in order, yet **`toList` or an appropriate collector** is far clearer and avoids external mutable state.

> **Distinguish goals:** Want **result data** → prefer `map`/`filter`/`collect`/`toList`. Want **to execute actions** → evaluate `forEach`/`forEachOrdered` and the effect's contract.

## 9. Complete Business Example: Exporting Events in Order Sequence

Suppose a system has a list of events that must be sorted by **business sequence**. The requirement is creating an export sequence to store or display, while optionally writing them synchronously in exact list order.

The following Java 17 code runs standalone:

```java
import java.util.Comparator;
import java.util.List;
import java.util.Locale;

public class EncounterOrderDemo {

    record OrderEvent(long sequence, String orderId, String status) {}

    record ExportLine(long sequence, String text) {}

    static ExportLine formatEvent(OrderEvent event) {
        String status = event.status().toUpperCase(Locale.ROOT);
        return new ExportLine(
                event.sequence(),
                event.orderId() + "," + status
        );
    }

    public static void main(String[] args) {
        List<OrderEvent> events = List.of(
                new OrderEvent(30, "O-03", "paid"),
                new OrderEvent(10, "O-01", "created"),
                new OrderEvent(20, "O-02", "paid")
        );

        // List source has encounter order: 30 -> 10 -> 20.
        List<ExportLine> inInputOrder = events.parallelStream()
                .map(EncounterOrderDemo::formatEvent)
                .toList();

        System.out.println(inInputOrder);
        // [ExportLine[sequence=30, text=O-03,PAID],
        //  ExportLine[sequence=10, text=O-01,CREATED],
        //  ExportLine[sequence=20, text=O-02,PAID]]

        // Establish a new encounter order by business sequence.
        List<ExportLine> bySequence = events.parallelStream()
                .sorted(Comparator.comparingLong(OrderEvent::sequence))
                .map(EncounterOrderDemo::formatEvent)
                .toList();

        System.out.println(bySequence);
        // [ExportLine[sequence=10, text=O-01,CREATED],
        //  ExportLine[sequence=20, text=O-02,PAID],
        //  ExportLine[sequence=30, text=O-03,PAID]]

        // Print sequentially in the newly established order.
        bySequence.parallelStream()
                .forEachOrdered(line -> System.out.println(line.text()));
        // O-01,CREATED
        // O-02,PAID
        // O-03,PAID
    }
}
```

### 9.1. Three Separate Decisions

1. **`events` has positional encounter order**, here `30 → 10 → 20`. That does not mean the list is sorted by business sequence.
2. **`sorted` establishes order by `sequence`**, so `bySequence` is `10 → 20 → 30`. `toList` keeps that order even if `map` executes in parallel.
3. **`forEachOrdered` performs printing** in `bySequence`'s encounter order. If only export data is needed, skip printing; the list already has the desired order.

This pattern separates **pure decisions** (selecting and ordering records) from **side effects** (writing output). This is a core principle of **functional core, imperative shell**.

### 9.2. What If Multiple Events Share the Same Sequence?

`Comparator.comparingLong(OrderEvent::sequence)` only distinguishes `sequence` values. If strict deterministic business ordering is required, add a tie-breaker such as `orderId`:

```java
Comparator<OrderEvent> bySequenceThenId =
        Comparator.comparingLong(OrderEvent::sequence)
                  .thenComparing(OrderEvent::orderId);
```

Do not implicitly assume “input lists always have unique sequences” if export correctness relies on it. Any input invariants (unique sequence, non-missing `orderId`, non-missing `status`) must be validated at appropriate boundaries.

## 10. Short-Circuiting, limit, and findFirst Also Depend on Encounter Order

Encounter order does not affect only `forEachOrdered`. Several other operations also have contracts depending on whether a Stream is ordered.

### 10.1. `limit` on an Ordered Stream

```java
import java.util.List;
import java.util.stream.IntStream;

List<Integer> firstFive = IntStream.rangeClosed(1, 100)
        .parallel()
        .limit(5)
        .boxed()
        .toList();

System.out.println(firstFive); // [1, 2, 3, 4, 5]
```

`IntStream.rangeClosed` has encounter order. `limit(5)` must pick **the first five elements in encounter order**, even when executed in parallel.

When order is unnecessary:

```java
List<Integer> anyFive = IntStream.rangeClosed(1, 100)
        .parallel()
        .unordered()
        .limit(5)
        .boxed()
        .toList();

// Rely only on receiving at most 5 elements from the source.
// Never assert it will always be [1, 2, 3, 4, 5].
```

`unordered()` can reduce ordering coordination cost when combined with `limit` in parallel pipelines, yet should be used only if business logic **genuinely does not require “the first five elements”**.

### 10.2. `findFirst` and `findAny`

```java
import java.util.OptionalInt;
import java.util.stream.IntStream;

OptionalInt first = IntStream.rangeClosed(1, 100)
        .parallel()
        .filter(n -> n % 7 == 0)
        .findFirst();

OptionalInt any = IntStream.rangeClosed(1, 100)
        .parallel()
        .filter(n -> n % 7 == 0)
        .findAny();

System.out.println(first.orElseThrow()); // 7
// any.orElseThrow() is a multiple of 7 in 1..100;
// no specific multiple is guaranteed.
```

`findFirst` must respect encounter order on ordered sources. `findAny` may return any matching element and is useful when the “first” constraint is unnecessary.

### 10.3. `distinct` and Encounter Order

`distinct()` eliminates duplicates per `equals`. On ordered streams, output preserves **the first occurrence** of each value:

```java
List<Integer> distinct = List.of(3, 1, 3, 2, 1)
        .parallelStream()
        .distinct()
        .toList();

System.out.println(distinct); // [3, 1, 2]
```

Relaxing ordering with `unordered()` lets the runtime choose duplicate representatives and output order more flexibly. Do not use it if “first occurrence” carries business meaning.

## 11. Callback Order Is Not External Completion Order

`forEachOrdered` governs the order of **executing actions in Java**. It cannot guarantee an external service **completes work** in that order if the action merely launches asynchronous tasks.

Example:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;

List<String> messages = List.of("first", "second", "third");

messages.parallelStream().forEachOrdered(message -> {
    // Only schedules work; does not wait for completion!
    CompletableFuture.runAsync(() -> sendMessage(message));
});
```

Here `sendMessage` represents an application-provided messaging API. `forEachOrdered` only ensures actions **invoke `runAsync`** in encounter order; scheduled tasks can execute and finish in different orders. Once the terminal operation returns, async tasks may still be running.

If the system requires sequential delivery **and waiting for each send to finish before starting the next**, coordinate tasks and await completion explicitly per contract:

```java
// Example: sendMessage is synchronous,
// returning only after completing its committed work.
for (String message : messages) {
    sendMessage(message);
}
```

If `sendMessage` returns a `CompletableFuture`, chain dependencies with `thenCompose` or use a sequential queue/worker with error, timeout, and retry policies. Simply using `forEachOrdered` **does not** turn async calls into an ordered awaiting workflow.

For email, network, or message-broker systems, also distinguish:

- Order of **request initiation**.
- Order of **processing completion** per request.
- Order **observed by recipients** in external systems.

Do not conflate these three levels. When delivery order is a critical invariant, external distribution mechanisms must provide matching guarantees.

## 12. Cost of Preserving Order in Parallel Pipelines

In parallel pipelines, not needing to preserve order typically lets the runtime split and merge work more flexibly. Meanwhile, `forEachOrdered` must coordinate actions in encounter order.

Possible consequences:

- **Fewer opportunities to run terminal actions concurrently** than with `forEach`.
- Extra synchronization or result buffering to preserve order.
- Upstream parallel gains can still exist if transformations are sufficiently heavy.
- On small datasets, parallel stream overhead can outweigh benefits regardless of terminal choice.

There is no universal law saying “`forEachOrdered` is always slower than `forEach`”. If actions are slow I/O or per-element work is tiny, cost profiles differ entirely. **Measure with real data** before optimizing.

If business logic needs no order, `forEach` with independent, thread-safe actions can be used, understanding execution order is nondeterministic. If business logic requires order, never sacrifice correctness hoping for parallel speedup.

## 13. How to Test Without Depending on Parallel Scheduling

Good tests verify **contracts**, not accidental run-time ordering.

### 13.1. Testing `forEachOrdered` on an Ordered Source

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> encountered = new ArrayList<>();

List.of(4, 1, 3, 2)
    .parallelStream()
    .forEachOrdered(encountered::add);

if (!encountered.equals(List.of(4, 1, 3, 2))) {
    throw new AssertionError("Encounter order was not preserved");
}
```

Appending sequentially to `encountered` here is safe under `forEachOrdered`'s action contract; no intermediate callbacks or external threads touch the list. Still, **in business code prefer `toList`** when you just want a result list.

### 13.2. Testing Parallel `forEach` by Result Set

When using parallel `forEach` purely to observe actions, never assert a fixed order:

```java
import java.util.List;
import java.util.concurrent.ConcurrentLinkedQueue;

ConcurrentLinkedQueue<Integer> seen =
        new ConcurrentLinkedQueue<>();

List.of(4, 1, 3, 2)
    .parallelStream()
    .forEach(seen::add);

// Do not check seen.equals(List.of(4, 1, 3, 2)).
// When order is meaningless, check value set instead of order:
if (!seen.containsAll(List.of(4, 1, 3, 2)) ||
    seen.size() != 4) {
    throw new AssertionError("Missing element");
}
```

This example uses `ConcurrentLinkedQueue` because actions can run across multiple threads. This check suits sample data **without duplicates**. If duplicates exist, verify frequency counts too—for example, sort the observed list before comparing against expected values.

In production code, never manually collect into an external collection when `toList`/`collect` expresses the result directly.

### 13.3. Never Test “map must run before filter per log”

In sequential streams, observing logs can aid learning. Yet in parallel streams, different callbacks run across threads and interleave. Some pipelines also apply optimizations skipping unnecessary operations when computing results. Therefore, testing intermediate callback counts or call order must never replace testing **final values and invariants**.

## 14. Common Misconceptions

**“`forEachOrdered` always sorts ascending.”** False. It preserves existing encounter order; to sort, add `sorted()` with appropriate criteria.

**“`forEach` on `parallelStream` still preserves `List` order.”** False. An ordered source does not force terminal `forEach` to honor that order in parallel.

**“`forEachOrdered` makes the entire pipeline sequential.”** False. It constrains **terminal action** ordering; intermediate operations can still run in parallel.

**“`forEachOrdered` always runs on one fixed Java thread.”** False. The runtime can pick different threads; the key contract is order and happens-before between consecutive actions.

**“`HashSet.stream().forEachOrdered` prints in set insertion order.”** False. `HashSet` guarantees no encounter order, so there is no insertion order for `forEachOrdered` to preserve.

**“`unordered()` shuffles data like `Collections.shuffle`.”** False. It merely drops encounter-order requirements; observed order in one run may still look unchanged.

**“`parallelStream().toList()` returns elements in `map` completion order.”** False. With an ordered source and order-preserving pipeline, `toList` preserves encounter order, not execution timing.

**“Changing `forEach` to `forEachOrdered` fixes race conditions.”** False. If a race lives in `map` or external threads mutate shared state, the terminal does not fix it.

**“`forEachOrdered` guarantees emails arrive in order.”** False. It controls Java-side action invocation order; external processing and delivery order can differ.

**“Using `Collections.synchronizedList` inside parallel `forEach` is both safe and ordered.”** It only synchronizes single `add` calls, without preserving encounter order. For result data, use a collector or `toList`.

## 15. Practice Exercises

### Exercise 1 — Predict and Explain Order

Given:

```java
List<Integer> values = List.of(9, 2, 7, 4);

values.parallelStream().forEach(System.out::println);
values.parallelStream().forEachOrdered(System.out::println);
values.parallelStream().sorted().forEachOrdered(System.out::println);
```

State what is guaranteed for each call. **Suggested answer:** the first guarantees no print order; the second prints `9, 2, 7, 4`; the third prints `2, 4, 7, 9` (one per line). Do not guess a fixed order for the first call.

### Exercise 2 — Which Sources Have Encounter Order?

Examine: `ArrayList`, `LinkedHashSet`, `HashSet`, `TreeSet`, `IntStream.range`, and `HashMap.entrySet()`. Classify which have guaranteed encounter order. For `HashSet`, design a pipeline producing ascending results without relying on internal set order.

**Hint:** `hashSet.stream().sorted().toList()` when elements have natural order or an explicit comparator.

### Exercise 3 — Does `forEachOrdered` Fix `map` Order?

Predict the lines starting with `result:` below, and explain why the order of `processing:` lines cannot be guaranteed:

```java
IntStream.rangeClosed(1, 4)
        .parallel()
        .map(n -> {
            System.out.println("processing: " + n);
            return n * n;
        })
        .forEachOrdered(n -> System.out.println("result: " + n));
```

**Answer:** the order of `result:` actions is `1, 4, 9, 16`. Yet `processing:` lines can interleave in different orders; putting logs inside `map` is not a pure design pattern.

### Exercise 4 — Choosing the Terminal Operation

You need a `List<String>` of order IDs after `filter` and `map`, preserving source list order even when processing elements in parallel. Choose among `forEach(result::add)`, `forEachOrdered(result::add)`, and `toList()`. Explain why your choice avoids shared state.

**Suggested answer:** `toList()` is the direct choice with a clear output contract, preserving encounter order on ordered sources without external mutable lists.

### Exercise 5 — `unordered` and “First” Elements

```java
List<Integer> first = IntStream.rangeClosed(1, 100)
        .parallel()
        .limit(5)
        .boxed()
        .toList();

List<Integer> any = IntStream.rangeClosed(1, 100)
        .parallel()
        .unordered()
        .limit(5)
        .boxed()
        .toList();
```

State which computation always takes the first five elements in encounter order. If the business rule is “pick any five records for sampling”, which can be considered? Can `unordered()` be called fair random sampling?

**Guided answer:** `first` returns `[1, 2, 3, 4, 5]`. `any` does not promise the first five elements, yet **is not fair random sampling**; if genuine random sampling is needed, use an algorithm with an explicit probability distribution contract.

### Exercise 6 — Asynchronous I/O

A pipeline uses `forEachOrdered` to call `CompletableFuture.runAsync(() -> send(message))`. Why can messages still complete out of order? Propose using synchronous sending awaiting each completion, or building a `thenCompose` chain with a clear error policy.

### Exercise 7 — Designing an Ordered Event Report

Given events with `sequence` values `20, 10, 30` and corresponding IDs. Design:

1. A pure pipeline returning `List<ExportLine>` sorted by `sequence`.
2. An I/O boundary outputting records in encounter order.
3. A test independent of intermediate callback scheduling.

Explain why using `forEachOrdered` for printing does not replace `sorted` in the data-computation step.

## 16. Summary

**Encounter order** is the logical element order defined by a source and pipeline. `forEach` executes actions without guaranteeing order preservation in parallel streams; `forEachOrdered` executes actions in encounter order if present, with a happens-before guarantee between consecutive actions. Both are **action-oriented terminal operations**.

Three practical rules to remember:

1. **When wanting ordered result data:** keep an ordered source, sort when business rules require, and use `toList`/`collect`.
2. **When wanting an effect in element order:** use `forEachOrdered` on a stream with encounter order, remembering upstream stages can still run in parallel.
3. **When needing guaranteed external I/O completion or delivery order:** design explicit coordination, awaiting, and error handling—never rely on `forEachOrdered` alone.

By separating **pure data transformations** from **side-effecting actions**, we can leverage the Stream API and parallelization appropriately without trading away business ordering correctness.
