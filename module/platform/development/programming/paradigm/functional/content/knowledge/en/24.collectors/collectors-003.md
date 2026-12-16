# The IDENTITY_FINISH, UNORDERED, and CONCURRENT Characteristics

In the Java Stream API, a pipeline can turn many elements into an aggregated result: a list of products, a set of unique codes, a count map by status, a grouped report, or a computed metric. The `collect` operation uses a **Collector** to describe how to build that result. Alongside operations like creating containers and merging data, each Collector also publishes a set of **characteristics** telling the Stream runtime which execution strategies are valid.

The three standard characteristics in `java.util.stream.Collector.Characteristics` are:

- **`IDENTITY_FINISH`:** the finalization step is the identity function by contract; the accumulator can be used directly as the result.
- **`UNORDERED`:** the result does not depend on the source's **encounter order**.
- **`CONCURRENT`:** the result container supports **concurrent accumulator calls on the same container**.

These three names are easy to misread. `IDENTITY_FINISH` **does not mean** the result is immutable. `UNORDERED` **does not mean** the Stream will shuffle elements. `CONCURRENT` **does not mean** the Collector always runs in parallel or that every result object is safe when mutated from multiple threads by the application.

This lesson belongs to the **Collector** chapter in the **FUNCTIONAL_PROGRAMMING** module. We will examine the `Collector<T,A,R>` contract, analyze each of the three characteristics in turn, see how they interact under parallel processing, look at Java 17 examples, and review the conditions for a custom Collector to be **semantically correct**, not merely "working on a few sample inputs". This is also where functional programming meets **data folding** (*fold/reduction*), associativity, immutability modeling, and side-effect boundaries.

## Learning Objectives

After this lesson, you can:

1. Explain the roles of types `T`, `A`, `R` and the five parts of `Collector`: `supplier`, `accumulator`, `combiner`, `finisher`, and `characteristics`.
2. Recognize when `IDENTITY_FINISH` is valid, especially distinguishing accumulator type `A` from result type `R`.
3. Explain `UNORDERED` in terms of **result semantics**, without confusing it with lacking callback invocation order guarantees.
4. Understand `CONCURRENT` as a contract on the **accumulator and shared container**, not a switch to enable parallel execution.
5. State the usual conditions for a Stream to use **concurrent reduction**: a parallel pipeline, a `CONCURRENT` Collector, and one additional ordering condition.
6. Read the characteristics of `Collectors.toList()`, `toSet()`, `joining()`, `collectingAndThen()`, and concurrent collectors without guessing from method names.
7. Write a valid concurrent Collector for a set of unique elements and identify the anti-pattern of using a shared `ArrayList`.
8. Verify identity/associativity laws, ordering, and thread safety when defining a custom collector.
9. Distinguish thread-safety **during collection** from safe mutability of the result **after collect**.
10. Choose the right collector based on business outcome, clarity, resources, and benchmarks rather than adding characteristics merely to "optimize".

## 1. Revisiting the `Collector<T,A,R>` Model

`Collector<T,A,R>` is an interface describing a **mutable reduction** operation on a Stream:

\[
\mathrm{Stream}(T)\;\xrightarrow{\mathrm{collect}}\;R.
\]

The three type parameters:

| Symbol | Role | Example collecting names |
| --- | --- | --- |
| `T` | **Source element** type | `String` |
| `A` | **Intermediate accumulation container** type | `List<String>`, `StringBuilder`, `Map<...>` |
| `R` | **Final result** type | `List<String>`, `String`, `Map<...>` |

`A` and `R` **may be the same or different**. For instance, a `StringJoiner` or `StringBuilder` container can be used to concatenate text, while the final result is `String`. With `toList`, both container and result can conceptually be `List<T>`.

A Collector declares five components:

```java
import java.util.Set;
import java.util.function.BiConsumer;
import java.util.function.BinaryOperator;
import java.util.function.Function;
import java.util.function.Supplier;
import java.util.stream.Collector;

// Conceptual signature, not a redeclaration of the JDK interface:
interface CollectorShape<T, A, R> {
    Supplier<A> supplier();
    BiConsumer<A, T> accumulator();
    BinaryOperator<A> combiner();
    Function<A, R> finisher();
    Set<Collector.Characteristics> characteristics();
}
```

| Component | Function | What must be guaranteed? |
| --- | --- | --- |
| `supplier` | Provides a new `A` container | An independent container / valid initial state for reduction |
| `accumulator` | Adds a `T` into container `A` | Obeys reduction laws and thread-safety policy |
| `combiner` | Merges two `A` containers | Result must be equivalent to processing both parts sequentially |
| `finisher` | Transforms `A` into `R` | Correct type and result semantics |
| `characteristics` | Declares properties the runtime is allowed to exploit | Matches reality, not merely a performance hint |

A **multi-container** parallel processing model can be pictured as:

```text
               Stream<T>
               /      \
         left branch  right branch
             |             |
        supplier()     supplier()
             |             |
        accumulator     accumulator
             |             |
            A1            A2
              \           /
               combiner(A1,A2)
                      |
                      A
                      |
                   finisher
                      |
                      R
```

This diagram illustrates **one valid strategy**, not a guarantee that the Stream always creates two containers or always calls `combiner`. The runtime may pick another execution strategy depending on the characteristics of the Collector and the Stream.

## 2. Characteristics Are **Semantic Contracts**, Not Decorative Flags

The three enum constants in `Collector.Characteristics`:

```java
import java.util.EnumSet;
import java.util.Set;
import java.util.stream.Collector;

class CharacteristicNames {
    static final Set<Collector.Characteristics> ALL_NAMES =
        EnumSet.of(
            Collector.Characteristics.IDENTITY_FINISH,
            Collector.Characteristics.UNORDERED,
            Collector.Characteristics.CONCURRENT
        );
}
```

This snippet simply gathers **the names of the three enum constants** for API identification. Do **not** take this as a configuration to apply wholesale to every Collector; each Collector declares only the characteristics it genuinely satisfies.

You can inspect the characteristic set using `characteristics()`:

```java
import java.util.stream.Collector;
import java.util.stream.Collectors;

class InspectCharacteristics {
    public static void main(String[] args) {
        var list = Collectors.toList();
        var set = Collectors.toSet();
        var text = Collectors.joining(",");

        System.out.println(
            list.characteristics().contains(
                Collector.Characteristics.IDENTITY_FINISH
            )
        ); // true

        System.out.println(
            set.characteristics().contains(
                Collector.Characteristics.UNORDERED
            )
        ); // true

        System.out.println(
            text.characteristics().contains(
                Collector.Characteristics.IDENTITY_FINISH
            )
        ); // false
    }
}
```

The `characteristics()` set is **public information of the Collector**. When analyzing a specific library's collector, read its API documentation and check this set rather than guessing from method names containing "list" or "concurrent".

| Characteristic | What does it promise? | What does it NOT promise? |
| --- | --- | --- |
| `IDENTITY_FINISH` | Completion step equals identity on the container | Immutable result, fresh copy, or non-`null` |
| `UNORDERED` | Result does not depend on encounter order | Automatically shuffling elements, or being unordered at every layer |
| `CONCURRENT` | Accumulator is safe when the same container receives concurrent calls | Always running in parallel, or `R` always thread-safe for subsequent operations |

Getting a single characteristic wrong can cause the runtime to pick a strategy that **the algorithm cannot support**. Therefore, when writing custom collectors, declaring **fewer characteristics accurately** is always better than declaring extra wrong ones.

## 3. `IDENTITY_FINISH`: The Result Is the Accumulation Container Itself

`IDENTITY_FINISH` means the finishing step can be **skipped** because container `A` is already the result `R` by contract, and can be cast safely.

We can picture it as:

\[
\mathrm{finisher}(a) = a.
\]

The key condition is not merely "the two types look alike". You must ensure that **no final transformation is required** for the result to be correct.

### 3.1. Example: Collecting Elements into a List

```java
import java.util.List;
import java.util.stream.Collector;
import java.util.stream.Collectors;

class ListCollector {
    public static void main(String[] args) {
        Collector<String, ?, List<String>> collector =
            Collectors.toList();

        List<String> result = List.of("An", "Bình", "Chi")
            .stream()
            .collect(collector);

        System.out.println(result); // [An, Bình, Chi]
        System.out.println(
            collector.characteristics().contains(
                Collector.Characteristics.IDENTITY_FINISH
            )
        ); // true
    }
}
```

The `toList()` collector has the `IDENTITY_FINISH` characteristic because the list result can be used directly. **Do not infer that `result` is immutable or specifically an `ArrayList`.** `Collectors.toList()` does not guarantee the implementation class, mutability, concurrency, or serializability of the returned list. Contrast this with `Stream.toList()` (Java 16+), which contracts an unmodifiable result.

### 3.2. Writing a Custom Collector with an Identity Finisher

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collector;

class MutableListCollector {
    static <T> Collector<T, List<T>, List<T>> toMutableList() {
        return Collector.of(
            ArrayList::new,
            List::add,
            (left, right) -> {
                left.addAll(right);
                return left;
            }
        );
    }

    public static void main(String[] args) {
        var collector = MutableListCollector.<String>toMutableList();
        List<String> names = List.of("A", "B")
            .stream()
            .collect(collector);

        System.out.println(names); // [A, B]
        System.out.println(
            collector.characteristics().contains(
                Collector.Characteristics.IDENTITY_FINISH
            )
        ); // true
    }
}
```

This is the `Collector.of(supplier, accumulator, combiner, characteristics...)` overload **that takes no separate finisher**. It creates a Collector whose result is the accumulation container itself and automatically publishes `IDENTITY_FINISH`. In the example, `A = List<T>` and `R = List<T>`.

Notice there is no `CONCURRENT`: `ArrayList` is not safe for multiple threads calling `add` simultaneously on **the same list object**. A parallel stream can still use this collector by creating multiple separate containers and combining them. Thus **"not concurrent" does not mean "cannot collect from a parallel stream"**.

### 3.3. When `A` Differs from `R`

```java
import java.util.stream.Collector;
import java.util.stream.Collectors;

class JoiningCollector {
    public static void main(String[] args) {
        Collector<CharSequence, ?, String> joining =
            Collectors.joining(", ");

        String output = java.util.List.of("An", "Bình", "Chi")
            .stream()
            .collect(joining);

        System.out.println(output); // An, Bình, Chi
        System.out.println(
            joining.characteristics().contains(
                Collector.Characteristics.IDENTITY_FINISH
            )
        ); // false
    }
}
```

The semantics of finishing `joining` is to produce a final `String`, not simply return the mutable accumulator. Conceptually, `A` can be a type dedicated to string joining while `R = String`. If `IDENTITY_FINISH` were wrongly marked, the runtime could **skip the finisher** and return a container of the wrong type or wrong contract.

## 4. Finalizations That **Must Execute** Must Not Be Marked `IDENTITY_FINISH`

A pipeline needs more kinds of finalization than merely returning the container:

- Producing a copy with an immutability policy.
- Converting `StringBuilder`/`StringJoiner` to `String`.
- Converting an intermediate counter to `Long`.
- Converting a mutable map into a normalized report value.

### 4.1. `collectingAndThen` Adds a Finalization Step

```java
import java.util.List;
import java.util.stream.Collector;
import java.util.stream.Collectors;

class FinishingExample {
    public static void main(String[] args) {
        Collector<String, ?, List<String>> mutable =
            Collectors.toList();

        Collector<String, ?, List<String>> frozen =
            Collectors.collectingAndThen(
                Collectors.toList(),
                List::copyOf
            );

        List<String> result = List.of("A", "B")
            .stream()
            .collect(frozen);

        System.out.println(result); // [A, B]
        System.out.println(
            mutable.characteristics().contains(
                Collector.Characteristics.IDENTITY_FINISH
            )
        ); // true
        System.out.println(
            frozen.characteristics().contains(
                Collector.Characteristics.IDENTITY_FINISH
            )
        ); // false
    }
}
```

`List.copyOf` is invoked in the finalization step to return an unmodifiable list. Because that step **has semantic significance**, the collector returned by `collectingAndThen` **no longer has** `IDENTITY_FINISH`, even though both `A` and `R` are expressed as `List<String>`.

**Note:** `List.copyOf` rejects `null` elements. Thus this finishing step not only changes list mutability, it can also fail if the data contains `null`. You must define the input contract rather than treating a collector with a finisher as "infallible".

### 4.2. `toUnmodifiableList()` Differs from `toList()`

```java
import java.util.List;
import java.util.stream.Collector;
import java.util.stream.Collectors;

Collector<String, ?, List<String>> collector =
    Collectors.toUnmodifiableList();

List<String> result = List.of("A", "B")
    .stream()
    .collect(collector);

// result.add("C"); // UnsupportedOperationException at runtime.
```

`Collectors.toUnmodifiableList()` produces an unmodifiable list and rejects `null` elements; it does not have `IDENTITY_FINISH`. Read the API's promise carefully instead of assigning `IDENTITY_FINISH` just because both result and container look like lists.

### 4.3. Anti-Pattern: Marking Identity Finisher When the Result Is `String`

```java
import java.util.stream.Collector;

class WrongIdentityFinish {
    static Collector<String, StringBuilder, String> wrong() {
        return Collector.of(
            StringBuilder::new,
            StringBuilder::append,
            (left, right) -> left.append(right),
            StringBuilder::toString,
            Collector.Characteristics.IDENTITY_FINISH // WRONG!
        );
    }
}
```

The compiler may accept the characteristic declaration, but the promise is false: `A = StringBuilder`, `R = String`, and `toString()` must run. A runtime relying on `IDENTITY_FINISH` has the right to skip the finisher; the consequence can be a `ClassCastException` when using the result or contract-violating behavior. **Do not enable this characteristic just to save one function call.**

### 4.4. Distinguishing Type from Immutability

`IDENTITY_FINISH` does not mean "successful and immutable data". A result from `Collector.of` returning a mutable `ArrayList` can validly carry this characteristic. Conversely, a final result that is an unmodifiable `List` may lack this characteristic because a finisher must run to produce the final form.

## 5. `UNORDERED`: Result Does Not Depend on Encounter Order

A Stream can have an **encounter order**; for example, elements in `List.of("A","B","C")` have order `A → B → C`. `UNORDERED` states that **for the Collector's result**, that order is not a meaningful part that must be preserved.

### 5.1. `toSet()`: Caring Only About Unique Elements

```java
import java.util.List;
import java.util.Set;
import java.util.stream.Collector;
import java.util.stream.Collectors;

class UnorderedSet {
    public static void main(String[] args) {
        Collector<String, ?, Set<String>> collector =
            Collectors.toSet();

        Set<String> tags = List.of("java", "fp", "java")
            .stream()
            .collect(collector);

        System.out.println(tags.equals(Set.of("java", "fp"))); // true
        System.out.println(
            collector.characteristics().contains(
                Collector.Characteristics.UNORDERED
            )
        ); // true
    }
}
```

A `Set` is defined by **which elements are present**, not the order in which they were first encountered. `Collectors.toSet()` declares `UNORDERED`, and also has `IDENTITY_FINISH`; it does not declare `CONCURRENT`.

**Do not assert** that `System.out.println(tags)` must print `[java, fp]` or `[fp, java]` consistently. Printing a specific set can depend on the implementation. Proper tests should check **set membership/content** via `equals`/`contains`.

### 5.2. Conversely: String Joining Is an Order-Dependent Operation

```java
import java.util.List;
import java.util.stream.Collectors;

String joined = List.of("A", "B", "C")
    .stream()
    .collect(Collectors.joining(" -> "));

System.out.println(joined); // A -> B -> C
```

If you change the source order to `C, B, A`, the text output changes as well. `joining(" -> ")` **must not** declare `UNORDERED`: concatenation order is part of the meaning when the Stream has an encounter order.

Similarly, a result list preserving element order cannot arbitrarily declare `UNORDERED` just because the author wants fast execution. If **order is meaningful**, it is part of the data contract.

### 5.3. `UNORDERED` Does Not Mean "The Result Is Always Scrambled"

An `UNORDERED` Collector may happen to produce output printed in a specific order on a particular run; this characteristic does not require deliberate shuffling. Conversely, a result **sorted by a fixed key** can be semantically independent of encounter order, yet whether a specific Collector declares `UNORDERED` is still governed by its API.

This characteristic describes an **equivalence relation on results**: two collections from the same elements with different encounter orders are still considered equivalent under that collector's contract.

## 6. Distinguishing `Collector.UNORDERED` and `Stream.unordered()`

The two APIs have different scopes:

| API | Scope of effect | Meaning |
| --- | --- | --- |
| `Collector.Characteristics.UNORDERED` | Contract of the **collector** | Result does not depend on encounter order |
| `stream.unordered()` | Ordering property of the **stream pipeline** | Pipeline is permitted to drop encounter-order requirements, if any |
| `parallelStream()` / `stream.parallel()` | Pipeline evaluation mode | Allows parallel execution when appropriate |

Example:

```java
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

List<String> source = List.of("B", "A", "C", "A");

Set<String> set = source.stream()
    .collect(Collectors.toSet());

Set<String> parallelSet = source.parallelStream()
    .unordered()
    .collect(Collectors.toSet());

System.out.println(set.equals(parallelSet)); // true
```

Because the result is a set of unique elements, both ways are considered equivalent by Set value. Calling `unordered()` on the pipeline **does not automatically turn every collector into a concurrent collector**; it only relaxes the input ordering constraint. If the collector does not support concurrent shared-accumulator updates, the runtime must still respect its safety conditions.

Conversely, adding `unordered()` to a pipeline whose business requirement needs **to preserve result order** can corrupt semantics:

```java
// Do not promise "always preserve source List order" in a pipeline
// where you yourself allowed dropping encounter order:
List<String> result = source.parallelStream()
    .unordered()
    .map(String::toLowerCase)
    .toList();
```

The example might happen to return the original order on one run, but the program has **relinquished the pipeline's ordering requirement**. Avoid using `unordered()` as a mechanical speedup flag.

## 7. `CONCURRENT`: Multiple Accumulator Calls on **the Same Container**

The `CONCURRENT` characteristic is a very specific promise: the container `A` and the `accumulator` function can support concurrent calls from multiple threads **with the same `A` instance**.

This differs from multiple parallel branches each using **a separate container**, and then `combiner` merging the results. A **non-CONCURRENT** Collector can still run on a parallel stream using the separate-containers model:

```text
Parallel stream + non-CONCURRENT Collector:

 Thread 1: supplier() -> A1 -> accumulator(A1, ...)
 Thread 2: supplier() -> A2 -> accumulator(A2, ...)
                                     |
                       combiner(A1,A2)
                                     |
                                     R
```

With a `CONCURRENT` Collector and permissive ordering conditions, the runtime can choose:

```text
Parallel stream + valid CONCURRENT Collector:

               supplier() -> Shared A
                              ^
                  +-----------+-----------+
                  |           |           |
              Thread 1    Thread 2    Thread 3
              acc(A,x)    acc(A,y)    acc(A,z)
                  |           |           |
                  +-----------+-----------+
                              |
                          finisher
                              |
                              R
```

This model is commonly called **concurrent reduction**. Because multiple threads operate on the same `A`, marking `CONCURRENT` is valid only if the data structure and update operations are **genuinely safe under thread contention**, without losing data, corrupting the container, or breaking merge semantics.

### 7.1. `CONCURRENT` Does Not Mean Java Definitely Runs in Parallel

A sequential source:

```java
List<String> source = List.of("A", "B", "C");

// Using a CONCURRENT Collector does not by itself make this source run in parallel.
var result = source.stream().collect(someConcurrentCollector);
```

Here `someConcurrentCollector` is a **symbolic name** for a Collector supporting concurrent reduction; the snippet only illustrates the contract, not a standalone Java file. To permit parallel evaluation of the pipeline, `parallelStream()` or `parallel()` and other conditions are needed. Even with a parallel pipeline, the runtime reserves the right to choose an appropriate strategy, with no guarantee that each element runs on its own thread.

### 7.2. A Concurrent Container Must Synchronize the Right Operations

A `ConcurrentHashMap` has concurrent update operations designed for multi-threaded environments. Yet **using `ConcurrentHashMap` is not automatically enough** if the map's value is a shared `ArrayList` where multiple threads call `add` without synchronization.

Similarly, a local `final ArrayList<T>` variable only fixes the reference, not making `ArrayList` thread-safe. Safety must be examined across **the entire execution path of the accumulator**, including objects stored inside the container.

### 7.3. Supporting Concurrent Reduction Does Not Necessarily Mean Immutable Result

For example, a collector can collect into a mutable `ConcurrentMap`. That becomes **a result owned by the application** after `collect` finishes; the application must still respect the map's API and concurrency boundaries. Values inside the map may not be thread-safe, and a collector declaring `CONCURRENT` does not imply every client read/write operation is safe.

## 8. Conditions for Stream to Utilize **Concurrent Reduction**

A model to remember:

```text
Parallel pipeline?
    |
    +-- No --> No concurrent reduction needed.
    |
    +-- Yes --> Collector has CONCURRENT?
                   |
                   +-- No --> Can reduce using separate containers and combiner.
                   |
                   +-- Yes --> Collector UNORDERED
                                OR Stream has no encounter order?
                                  |
                                  +-- Yes --> Can reduce concurrently on shared A.
                                  |
                                  +-- No --> Must protect ordering semantics;
                                             do not use shared concurrent
                                             reduction based solely on CONCURRENT flag.
```

In typical Java Stream implementations, the conditions for the runtime to choose concurrent reduction on a single container are:

1. The pipeline is executed **in parallel**.
2. The Collector has `CONCURRENT`.
3. **The Collector has `UNORDERED` or the Stream has no encounter order**.

In other words, a Collector declaring only `CONCURRENT` but **not** `UNORDERED` cannot arbitrarily break the order of an ordered Stream. If the pipeline itself permits dropping order (for example via `unordered()`), opportunities for concurrent reduction may differ.

```java
import java.util.List;
import java.util.concurrent.ConcurrentMap;
import java.util.function.Function;
import java.util.stream.Collectors;

class ConcurrentExample {
    public static void main(String[] args) {
        List<String> words =
            List.of("java", "fp", "java", "stream", "fp");

        ConcurrentMap<String, Long> counts = words.parallelStream()
            .collect(Collectors.toConcurrentMap(
                Function.identity(),
                word -> 1L,
                Long::sum
            ));

        System.out.println(counts.get("java"));  // 2
        System.out.println(counts.get("fp"));    // 2
        System.out.println(counts.get("stream")); // 1
    }
}
```

`Collectors.toConcurrentMap` describes collecting elements into a concurrent map, with a merge operation for duplicate keys. Here `Long::sum` fits counting. Because the result is a count map by key, we **do not require** preserving encounter order.

**Key point:** `parallelStream` by itself does not prove the code is faster. With small lists, parallel overhead can actually slow things down. Choose the execution path based on work, contention, distinct key count, and benchmarks.

## 9. How Do the Three Characteristics Interact?

Not every Collector has all three characteristics. They describe **different** semantic axes:

| Collector / result type | `IDENTITY_FINISH` | `UNORDERED` | `CONCURRENT` |
| --- | --- | --- | --- |
| `Collectors.toList()` | Yes | No | No |
| `Collectors.toSet()` | Yes | Yes | No |
| `Collectors.joining(",")` | No | No | No |
| `Collectors.toUnmodifiableList()` | No | No | No |
| `Collectors.collectingAndThen(toList(), List::copyOf)` | No | No | No |
| `Collectors.toConcurrentMap(key, value, merge)` | Yes | Yes | Yes |

The table describes standard APIs in Java 17. **Do not assume** every Collector returning a `ConcurrentMap` behaves identically: composite collectors can inherit or alter characteristics based on downstream collectors, finishers, and their own contracts.

Looking pair by pair:

- **`IDENTITY_FINISH + UNORDERED`:** the container is the result, and encounter order does not affect the result. Example: `toSet()`.
- **`IDENTITY_FINISH + CONCURRENT`:** the thread-safe container can be used directly as the result, though ordering conditions still need checking.
- **`CONCURRENT + UNORDERED`:** the result does not depend on encounter order and the accumulator can be called concurrently on one container; this combination is often useful for key-based counters or sets of unique items.
- **Without `IDENTITY_FINISH`:** the finisher must run to produce the contracted result, even if the collector has other characteristics.

**None of the three characteristics by themselves prove data is pure, bug-free, or safe at every layer.** Collector is a controlled *mutable reduction* model: it may use mutation **inside the container**, provided it does not expose dependencies that corrupt results or break parallel contracts.

## 10. `groupingByConcurrent` and Result Thread-Safety Limits

A practical example is counting events by category. We receive decoded records and need to know how many times each category appears:

```java
import java.util.List;
import java.util.concurrent.ConcurrentMap;
import java.util.stream.Collector;
import java.util.stream.Collectors;

record Event(String category, String message) {}

class EventCounts {
    public static void main(String[] args) {
        List<Event> events = List.of(
            new Event("INFO", "A"),
            new Event("ERROR", "B"),
            new Event("INFO", "C"),
            new Event("WARN", "D"),
            new Event("ERROR", "E")
        );

        var collector = Collectors.groupingByConcurrent(
            Event::category,
            Collectors.counting()
        );

        ConcurrentMap<String, Long> counts = events.parallelStream()
            .collect(collector);

        System.out.println(counts.get("INFO"));  // 2
        System.out.println(counts.get("ERROR")); // 2
        System.out.println(counts.get("WARN"));  // 1

        System.out.println(
            collector.characteristics().contains(
                Collector.Characteristics.CONCURRENT
            )
        ); // true
        System.out.println(
            collector.characteristics().contains(
                Collector.Characteristics.UNORDERED
            )
        ); // true
        System.out.println(
            collector.characteristics().contains(
                Collector.Characteristics.IDENTITY_FINISH
            )
        ); // false, because downstream counting needs a finishing step.
    }
}
```

Three-point analysis:

1. `groupingByConcurrent` returns a `ConcurrentMap` for grouping by key. It is designed for concurrent reduction and declares **`CONCURRENT`, `UNORDERED`**.
2. The downstream `counting()` accumulates counts and must represent the result as `Long`. Therefore the composite Collector in the example **does not have `IDENTITY_FINISH`**.
3. Looking at the result, the values are **counts per category**, not event order. Hence dropping encounter order aligns with the business requirement.

### 10.1. `groupingByConcurrent(..., toList())` Does Not Make Lists Thread-Safe

```java
import java.util.List;
import java.util.concurrent.ConcurrentMap;
import java.util.stream.Collectors;

ConcurrentMap<String, List<Event>> grouped = events.parallelStream()
    .collect(Collectors.groupingByConcurrent(Event::category));

List<Event> info = grouped.get("INFO");
```

`groupingByConcurrent` manages accumulation into groups per the Collector contract, even when the downstream is not a concurrent Collector. **However, a `List` inside the resulting map is not promised to be a list that multiple application threads can safely mutate concurrently after `collect` finishes.**

In other words:

- **During collect:** the Collector implementation is responsible for coordinating accumulation per the downstream's contract, possibly using per-group synchronization.
- **After collect:** `ConcurrentMap` carries concurrent-map guarantees; the `List<Event>` instances are separate objects, may remain mutable, and **do not** have thread-safety guarantees for concurrent mutation.
- **Element order within each group:** `groupingByConcurrent` is a collector that does not require encounter order, so you must not rely on appearance order in the list to represent "the first event".

If the business requirement must **preserve order within groups**, consider `groupingBy` with an ordered source or an explicitly ordered result model. If the requirement needs only **counts**, use `counting()` instead of collecting all events into lists to save memory.

### 10.2. `ConcurrentMap` Does Not Replace Transaction Control

A count table using `Long::sum` can have a solid merge contract, yet if data comes from a mutating database, the result still reflects only **the records supplied by the Stream source**. `CONCURRENT` does not guarantee a consistent snapshot, authorization, exactly-once semantics, or atomic transactions with infrastructure.

## 11. Writing a Valid `CONCURRENT + UNORDERED + IDENTITY_FINISH` Collector

Let's try collecting tags into a unique set that can be updated concurrently.

### 11.1. Choosing an Appropriate Container

Java provides `ConcurrentHashMap.newKeySet()`: a `Set` backed by `ConcurrentHashMap`, with element-addition operations supported in multi-threaded environments.

```java
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.stream.Collector;

final class ConcurrentTagCollectors {
    private ConcurrentTagCollectors() {}

    static Collector<String, Set<String>, Set<String>> toConcurrentSet() {
        return Collector.of(
            () -> ConcurrentHashMap.<String>newKeySet(),
            (set, tag) -> set.add(tag),
            (left, right) -> {
                left.addAll(right);
                return left;
            },
            Collector.Characteristics.CONCURRENT,
            Collector.Characteristics.UNORDERED
        );
    }
}
```

**Why is the collector above valid?**

- **Supplier:** creates a fresh `Set` with concurrent-safe `add` operations.
- **Accumulator:** `set.add(tag)` can be called by multiple threads on the same `Set` without corrupting the data structure.
- **Combiner:** merges contents of two sets via `addAll` and returns a container. Duplicate elements appear only once.
- **UNORDERED:** the result is a set of elements, independent of encounter order.
- **IDENTITY_FINISH:** the three-function `Collector.of` overload uses an **identity finisher**, returning the `Set<String>` container directly.
- **CONCURRENT:** the accumulator itself on the Set created by the supplier is safe for concurrent calls.

Passing only the two constants `CONCURRENT` and `UNORDERED` to the overload above **does not mean `IDENTITY_FINISH` is missing**. This overload **always adds** the `IDENTITY_FINISH` characteristic because it does not accept a separate finisher function.

Usage:

```java
import java.util.List;
import java.util.Set;
import java.util.stream.Collector;

List<String> tags = List.of(
    "java", "stream", "java", "collector", "stream"
);

Collector<String, Set<String>, Set<String>> c =
    ConcurrentTagCollectors.toConcurrentSet();

Set<String> distinct = tags.parallelStream().collect(c);

System.out.println(
    distinct.equals(Set.of("java", "stream", "collector"))
); // true

System.out.println(
    c.characteristics().contains(
        Collector.Characteristics.CONCURRENT
    )
); // true

System.out.println(
    c.characteristics().contains(
        Collector.Characteristics.UNORDERED
    )
); // true

System.out.println(
    c.characteristics().contains(
        Collector.Characteristics.IDENTITY_FINISH
    )
); // true
```

**Data limitation:** `ConcurrentHashMap.newKeySet()` does not accept `null`. If the source may contain `null`, decide whether to **reject or normalize at the boundary**, rather than silently treating invalid data as a valid tag. If business logic does not need a mutable Set after collection, use a finisher to convert it into an unmodifiable Set as in the next section.

### 11.2. Adding a Finisher for an Unmodifiable Result

```java
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.stream.Collector;

final class FrozenTagCollectors {
    private FrozenTagCollectors() {}

    static Collector<String, Set<String>, Set<String>> toFrozenSet() {
        return Collector.of(
            () -> ConcurrentHashMap.<String>newKeySet(),
            (set, tag) -> set.add(tag),
            (left, right) -> {
                left.addAll(right);
                return left;
            },
            Set::copyOf,
            Collector.Characteristics.CONCURRENT,
            Collector.Characteristics.UNORDERED
        );
    }
}
```

This time we use the overload **with a `finisher`**. `Set.copyOf` produces an unmodifiable result, so `IDENTITY_FINISH` cannot be declared. The Collector can still declare `CONCURRENT` and `UNORDERED` because **the accumulation into the intermediate Set** supports concurrent reduction, while the completion step is applied **after** accumulation has finished.

Both result `R` and container `A` are expressed as `Set<String>` in the signature, yet that is **not enough** to conclude an identity finisher. The **behavior of converting to an immutable form** itself is a contract requirement to preserve.

### 11.3. The Merge Function Must Still Be Right Even If Concurrent Reduction May Skip It

During a concurrent reduction execution, the runtime may use **a single shared Set** and skip calling `combiner`. Yet `combiner` remains a **mandatory valid component** of the Collector: it may be used in other reduction strategies, and the Collector laws still require equivalence when splitting the source into parts and merging.

Do not write `combiner` as `throw new UnsupportedOperationException()` just because "my Collector has `CONCURRENT` so it will probably never need merging".

## 12. Anti-Pattern: Marking `CONCURRENT` on a Plain `ArrayList`

The following **compiles but declares a false contract**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collector;

class WrongConcurrentList {
    static <T> Collector<T, List<T>, List<T>> wrong() {
        return Collector.of(
            ArrayList::new,
            List::add,
            (left, right) -> {
                left.addAll(right);
                return left;
            },
            Collector.Characteristics.CONCURRENT,
            Collector.Characteristics.UNORDERED
        );
    }
}
```

There are **two separate problems**:

1. `ArrayList.add` is **not thread-safe** when multiple threads modify the same list. When the runtime exploits `CONCURRENT` during parallel reduction, there is risk of lost elements, corrupted structure, or runtime errors.
2. A `List<T>` result usually has **observable element order**. Marking `UNORDERED` without clearly defining that the result does not depend on order is an over-promise.

If the goal is an order-preserving list, use `Collectors.toList()` or a list collector **without** `CONCURRENT`, so the runtime can use separate containers when running in parallel. If you truly want an unordered set of unique elements, use `toSet()` or a properly contracted concurrent Set as in section 11.

### Why Not Simply Use `Collections.synchronizedList`?

A synchronized list can make individual `add` calls safe when invoked concurrently, yet **the order of additions** across multiple threads can still depend on scheduling. If the result must preserve the source's encounter order, merely guarding `add` with a lock does not solve the ordering requirement.

At the same time, centralized locking can introduce contention overhead. Design around **result semantics** first, then choose the appropriate data structure and collection strategy.

## 13. Collector Laws: Identity, Associativity, and Result Equivalence

A correct Collector must do more than just run on a sequential Stream. It must yield **equivalent results** when the runtime splits the source, accumulates using multiple containers, and merges them.

### 13.1. Combiner Identity Law

Suppose `a` is a container that has accumulated part of the source, and `supplier.get()` creates a valid empty container. Then:

\[
\mathrm{combiner}(a,\mathrm{supplier}()) \;\sim\; a.
\]

The symbol `~` means **equivalent in result semantics**, not necessarily `==` by object identity.

Example with sets:

```text
A = {"java","fp"}
empty = {}

combine(A, empty)  ~  {"java","fp"}
```

If the combiner always inserts a `"DEFAULT"` element whenever called, this equivalence breaks; the result can depend on how the runtime partitions the source.

### 13.2. Associativity Law When Splitting and Merging

When the source is split into segments, merging results from the segments must be equivalent to accumulating everything according to the Collector's rules.

```text
Source = [a, b, c, d]

Accumulating all:
  supplier -> acc(a) -> acc(b) -> acc(c) -> acc(d) -> result

Accumulating parts:
  supplier -> acc(a) -> acc(b) -> left
  supplier -> acc(c) -> acc(d) -> right
  combine(left, right) -> result

The two results must be equivalent per contract.
```

With `UNORDERED`, element order can be ignored when evaluating equivalence. With an ordered collector, merges must preserve the corresponding order of the source per contract.

### 13.3. Associativity Does Not Mean Commutativity

String concatenation is associative:

\[
(a+b)+c = a+(b+c),
\]

yet generally not commutative:

\[
a+b \neq b+a.
\]

For strings `"A"` and `"B"`, `"AB"` differs from `"BA"`. A string-concatenating collector must respect encounter order if the result requires that order. **You cannot rely solely on combiner associativity to mark `UNORDERED`.**

For sets, set union is associative, commutative, and deduplicating, making it well suited for order-independent results.

### 13.4. Laws by Design Do Not Guarantee Exact Machine Arithmetic

Java `int` and `long` have finite ranges; ordinary addition can overflow, and `double` addition is not strictly associative due to floating-point rounding:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

System.out.println((a + b) + c); // 1.0
System.out.println(a + (b + c)); // 0.0
```

Therefore, when aggregating financial data or requiring bit-for-bit reproducibility, you must consider **numeric types, reduction order, and rounding rules**. Adding `CONCURRENT` or `UNORDERED` does not magically turn an incorrect merge into a correct one.

For non-negative integer addition with overflow checks, `Math.addExact` can raise an error if the result exceeds the range. If mixing large positive and negative values, intermediate grouping order also affects whether overflow occurs before the final sum; `BigInteger` or a more exact statistical model may be needed.

## 14. Distinguishing `UNORDERED` from Order-Dependent Merging

A collector counting elements by key can use:

```java
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

Map<String, Long> counts = List.of("A", "B", "A")
    .stream()
    .collect(Collectors.groupingBy(
        Function.identity(),
        Collectors.counting()
    ));

System.out.println(counts.get("A")); // 2
```

The meaning of counting is independent of the encounter order of `A` and `B`. However, **do not assume** from this that a particular `groupingBy` Collector automatically has `UNORDERED` or `CONCURRENT`. Characteristics are published by the API, not guessed from a use case.

Example of a merge function **unsuitable for selecting "the last record by encounter order"** under concurrent unordered reduction:

```java
import java.util.List;
import java.util.concurrent.ConcurrentMap;
import java.util.function.Function;
import java.util.stream.Collectors;

record Version(String id, int revision) {}

List<Version> versions = List.of(
    new Version("X", 1),
    new Version("X", 2),
    new Version("X", 3)
);

ConcurrentMap<String, Version> arbitrarilyChosen = versions
    .parallelStream()
    .collect(Collectors.toConcurrentMap(
        Version::id,
        Function.identity(),
        (oldValue, newValue) -> newValue
    ));
```

The merge function `(oldValue, newValue) -> newValue` only picks whichever value came second **in a single merge call**, which does not mean picking the last record **by original `List` order** during concurrent collection. If the business logic wants **the highest revision**, express an order-independent selection rule:

```java
ConcurrentMap<String, Version> latest = versions
    .parallelStream()
    .collect(Collectors.toConcurrentMap(
        Version::id,
        Function.identity(),
        (left, right) ->
            left.revision() >= right.revision() ? left : right
    ));

System.out.println(latest.get("X").revision()); // 3
```

**Prerequisite:** if two records share the same `revision` with different contents, the selection rule above uses a tie-breaker depending on merge order. When that difference matters, provide an **explicit tie-breaking rule**, such as also comparing a unique version ID or using a total comparator that decides consistently.

### 14.1. Duplicate Keys and Errors in Map Collectors

`Collectors.toMap(keyMapper,valueMapper)` without a merge function throws an exception on duplicate keys by contract. `toConcurrentMap` with the no-merge overload must also handle duplicate keys. If the business contract allows multiple elements per key, choose explicitly:

- Pick one element by a **stable criterion**.
- Aggregate values using a suitable associative operation.
- Group elements into a list or set per group.
- Reject duplicate keys as a data error.

Do not randomly pick a merge function just to avoid exceptions; that choice is **a business decision**.

## 15. When Collectors Are Composed, Which Characteristics Are Preserved?

Java provides many higher-order collectors like `mapping`, `filtering`, `collectingAndThen`, `groupingBy`, and `groupingByConcurrent`. They accept a **downstream collector** and alter how elements are transformed/grouped.

### 15.1. `mapping` Transforms Elements Before Accumulation

```java
import java.util.List;
import java.util.Set;
import java.util.stream.Collector;
import java.util.stream.Collectors;

Collector<String, ?, Set<Integer>> lengthSet =
    Collectors.mapping(String::length, Collectors.toSet());

Set<Integer> lengths = List.of("An", "Bình", "Chi")
    .stream()
    .collect(lengthSet);

System.out.println(lengths.equals(Set.of(2, 3, 4))); // true
```

`mapping` applies `String::length` to each element and forwards the result to the downstream `toSet`. The composite Collector in this case retains the appropriate characteristics from the downstream: **`UNORDERED` and `IDENTITY_FINISH`**, without adding `CONCURRENT`.

**Note:** `mapping` only transforms data; it does not automatically make callbacks pure. If the mapper mutates shared state, it can still break the expected collection semantics.

### 15.2. `collectingAndThen` Removes `IDENTITY_FINISH`

```java
import java.util.List;
import java.util.Set;
import java.util.stream.Collector;
import java.util.stream.Collectors;

Collector<String, ?, Set<String>> frozenSet =
    Collectors.collectingAndThen(
        Collectors.toSet(),
        Set::copyOf
    );

System.out.println(
    frozenSet.characteristics().contains(
        Collector.Characteristics.IDENTITY_FINISH
    )
); // false

System.out.println(
    frozenSet.characteristics().contains(
        Collector.Characteristics.UNORDERED
    )
); // true
```

Adding a finisher makes result `R` differ in **behavior** from container `A`, so `IDENTITY_FINISH` must be dropped. However, creating an unmodifiable set **does not alter the order-independent semantics**.

### 15.3. `groupingByConcurrent` Does Not Automatically Mean a Concurrent Downstream

With `groupingByConcurrent(keyMapper, downstream)`, the outer collector has a thread-safe coordination mechanism and preserves results per downstream, yet **you cannot infer** that every downstream accumulator is safe when called from multiple threads on the same object without synchronization.

For instance, downstream `toList` is not concurrent, yet the grouping collector can still work properly because the implementation coordinates updates per group. However, the resulting Lists **do not automatically become thread-safe**.

Read `characteristics()` of **the final composite Collector**, while checking the contract of each layer, instead of inferring from a characteristic at an intermediate layer.

## 16. Practical Problem: Counting Keyword Occurrences

An internal system receives normalized words from messages. The goal is to return the occurrence count of each word, **without requiring encounter order**.

### 16.1. Source-Independent Transformation Core

```java
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ConcurrentMap;
import java.util.function.Function;
import java.util.stream.Collectors;

final class WordStatistics {
    private WordStatistics() {}

    static ConcurrentMap<String, Long> count(
        List<String> rawWords
    ) {
        return rawWords.parallelStream()
            .map(word -> word.strip().toLowerCase(Locale.ROOT))
            .filter(word -> !word.isEmpty())
            .collect(Collectors.toConcurrentMap(
                Function.identity(),
                word -> 1L,
                Long::sum
            ));
    }
}
```

With data:

```java
import java.util.List;

var counts = WordStatistics.count(
    List.of(" Java ", "fp", "JAVA", " Stream ", "fp", " ")
);

System.out.println(counts.get("java"));   // 2
System.out.println(counts.get("fp"));     // 2
System.out.println(counts.get("stream")); // 1
System.out.println(counts.size());        // 3
```

Pipeline analysis:

1. **Source** is a provided `List<String>`; the function knows nothing about databases, HTTP, or files.
2. `map` normalizes strings by a fixed rule.
3. `filter` drops empty strings **per the example contract** (not swallowing network errors).
4. `toConcurrentMap` creates a word counter, merging duplicate keys via addition.
5. Because the result meaning depends only on **occurrence counts**, input order does not matter.

This function acts as a **pure transformation with respect to its input contract** at the level of observable behavior, provided input strings are valid, non-`null`, source state is not mutated, and addition does not overflow. It uses mutation **internally** inside the Collector without mutating the source list.

**Do not equate purity with returning an immutable object as output.** The returned `ConcurrentMap` is mutable; callers can mutate it afterward. If the system wants to return an unmodifiable result to protect the core's boundary:

```java
import java.util.Map;

Map<String, Long> snapshot = Map.copyOf(counts);
```

`Map.copyOf` returns a map unmodifiable via the API and holds immutable `String`/`Long` values. In another design, freezing can be placed inside `collectingAndThen` or a custom finisher; in that case `IDENTITY_FINISH` must be reconsidered.

### 16.2. When Key Count Is Small, Concurrent Maps Can Experience Contention

If one million messages all contain the word `"java"`, multiple threads may merge on **the same key**. The computation remains correct under the merge function's contract, yet not necessarily efficient; contention can occur.

Consider the alternatives:

- **Sequential Stream:** simple, sometimes faster for small/medium data.
- **`groupingBy` with `counting`:** clear intent, no need to declare concurrent reduction.
- **`groupingByConcurrent`/`toConcurrentMap`:** worth considering when workload, source, and key count fit.
- **Batching and merging:** useful in large systems with resource controls and explicit error handling.

Do not choose solely by counting `CONCURRENT` constants in characteristics. Measure throughput, allocations, contention, and correctness on real data.

## 17. Testing Collector Characteristics and Laws

To test a custom Collector, do more than run a small list through `stream()`. Verify **results**, **declared characteristics**, and **partitioning/concurrency scenarios**.

### 17.1. Checking Declared Characteristics

```java
import java.util.stream.Collector;

var collector = ConcurrentTagCollectors.toConcurrentSet();
var characteristics = collector.characteristics();

if (!characteristics.contains(
    Collector.Characteristics.CONCURRENT
)) {
    throw new AssertionError("Must support concurrent accumulation");
}

if (!characteristics.contains(
    Collector.Characteristics.UNORDERED
)) {
    throw new AssertionError("Set result must be unordered");
}

if (!characteristics.contains(
    Collector.Characteristics.IDENTITY_FINISH
)) {
    throw new AssertionError("Must use identity finisher");
}
```

This check confirms **the promise made by the Collector**; it **does not prove** that promise holds. To test safety, behavioral tests and data-structure inspection are needed.

### 17.2. Comparing Sequential and Parallel Results

```java
import java.util.List;
import java.util.Set;
import java.util.stream.IntStream;

List<String> words = IntStream.range(0, 50_000)
    .mapToObj(index -> "tag-" + (index % 101))
    .toList();

Set<String> sequential = words.stream()
    .collect(ConcurrentTagCollectors.toConcurrentSet());

Set<String> parallel = words.parallelStream()
    .collect(ConcurrentTagCollectors.toConcurrentSet());

if (!parallel.equals(sequential) || parallel.size() != 101) {
    throw new AssertionError("Different results between reductions");
}
```

For an `UNORDERED` Collector, comparing via `Set.equals` is more appropriate than comparing `toString` strings. Size `101` reflects the exact number of codes `tag-0` through `tag-100`.

**Testing limitation:** a passing parallel test does not strictly prove the absence of race conditions across all schedules. You must rely on the thread-safety guarantees of the data structure, the accumulator contract, and appropriate concurrency testing tools when needed.

### 17.3. Testing Identity and Combiner with Separate Containers

```java
import java.util.Set;
import java.util.stream.Collector;

Collector<String, Set<String>, Set<String>> c =
    ConcurrentTagCollectors.toConcurrentSet();

Set<String> left = c.supplier().get();
c.accumulator().accept(left, "A");
c.accumulator().accept(left, "B");

Set<String> empty = c.supplier().get();
Set<String> combined = c.combiner().apply(left, empty);

if (!combined.equals(Set.of("A", "B"))) {
    throw new AssertionError("Combiner identity failed");
}
```

A similar test can accumulate `A,B` into `left`, `C,D` into `right`, and compare the merge against processing all four elements sequentially. What matters is **comparing by result meaning**, without forcing the container returned by `combiner` to preserve the initial object reference.

### 17.4. Scenario Matrix

| Case | What to test |
| --- | --- |
| Empty Stream | Supplier + finisher produce an empty result per contract |
| Single element | Accumulator adds exactly once semantically |
| Duplicate elements | Set deduplicates or Map merges properly |
| Split into multiple containers | Combiner produces an equivalent result |
| Ordered source | Ordered collector preserves order semantics |
| Source permitted unordered | UNORDERED collector does not depend on input order |
| Parallel stream | Logical result matches sequential |
| Duplicate keys in concurrent map | Merges properly; does not arbitrarily pick "last record" |
| `null` values | Rejected or handled per contract; never silently corrupts data |
| Collector with finisher | Does not declare IDENTITY_FINISH if finisher is required |
| Mutable result after collect | Do not assume thread-safe or immutable |

## 18. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "`IDENTITY_FINISH` means the collector uses no mutation." | It only says the accumulator can be used directly as the result; the accumulator may be mutable. |
| "`IDENTITY_FINISH` means an immutable result." | The result can be a mutable `ArrayList`; there is no immutability promise. |
| "When `A` and `R` have the same type name, `IDENTITY_FINISH` can always be marked." | No, the finisher may perform a copy/normalization/freeze even when the Java types match. |
| "`collectingAndThen` preserves `IDENTITY_FINISH`." | It adds a finisher and does not declare `IDENTITY_FINISH`. |
| "`UNORDERED` forces the runtime to scramble element order." | It only declares the result does not depend on encounter order. |
| "With `UNORDERED`, every result behaves like a `HashSet`." | Result semantics may be a set, count map, or other type; read the specific Collector. |
| "`Stream.unordered()` makes every Collector concurrent." | It relaxes the Stream's ordering requirement, not the accumulator's contract. |
| "`CONCURRENT` automatically spawns extra threads." | It permits certain reduction strategies; parallelism still depends on pipeline/runtime. |
| "A parallel stream can only use concurrent Collectors." | Non-concurrent collectors can still use separate containers and the combiner. |
| "`CONCURRENT` means every List in the result is thread-safe." | The promise applies only to the Collector's accumulation; values inside a map have their own contracts. |
| "`ConcurrentHashMap` makes all child-object updates thread-safe." | Mutable values such as `ArrayList` still require their own protection. |
| "If parallel passes once, the custom collector is definitely right." | Race conditions and law violations may surface only under other schedules. |
| "With `CONCURRENT`, the combiner doesn't need to work." | The combiner must still satisfy the Collector contract. |
| "`UNORDERED` fits when wanting the last record by source order." | Selection order can change during concurrent reduction; a stable selection rule is needed. |
| "`Collectors.toList` and `Stream.toList` have the same contract." | `Stream.toList()` is unmodifiable; `Collectors.toList()` makes no mutability/implementation promise. |
| "Concurrent reduction is always faster." | Contention, data size, and execution overhead can make it slower. |
| "A Collector without `IDENTITY_FINISH` is broken." | Many valid collectors need a finisher to produce `String`, `Long`, or unmodifiable copies. |

## 19. Practice Exercises with Answers

### Exercise 1 — Reading the Characteristic Trio

State which characteristics appear in:

```java
Collectors.toList();
Collectors.toSet();
Collectors.joining(",");
```

**Answer:** `toList()` has `IDENTITY_FINISH`; `toSet()` has `IDENTITY_FINISH` and `UNORDERED`; `joining(",")` has none of these three under the Java 17 contract.

### Exercise 2 — Why Does `collectingAndThen` Drop Identity Finisher?

```java
var c = Collectors.collectingAndThen(
    Collectors.toList(),
    List::copyOf
);
```

**Answer:** `List.copyOf` is a required final step to create an unmodifiable list, can check `null` elements, and alters the nature of the result. The runtime may not arbitrarily skip the finisher. Even though accumulator and result types can both be `List<T>`, the collector does not have `IDENTITY_FINISH`.

### Exercise 3 — Does a Concurrent Collector Require a Parallel Stream?

```java
List<String> words = List.of("a", "b", "a");
var result = words.stream()
    .collect(Collectors.toConcurrentMap(
        Function.identity(),
        word -> 1,
        Integer::sum
    ));
```

**Answer:** No. A `CONCURRENT` Collector still collects properly on a sequential Stream. The characteristic only permits concurrent accumulation when evaluation mode and ordering conditions allow; it does not enable parallel mode on behalf of the application.

### Exercise 4 — Can You Collect in Parallel with `toList`?

```java
List<Integer> result = List.of(1, 2, 3, 4)
    .parallelStream()
    .collect(Collectors.toList());
```

**Answer:** Yes. `toList()` does not have `CONCURRENT`, so the runtime can use multiple separate lists and merge them via the combiner; having threads avoid concurrently calling `add` on a single `ArrayList` avoids races without needing to mark `CONCURRENT`.

### Exercise 5 — Finding the Bug in a Custom Collector Declaration

```java
Collector<String, List<String>, List<String>> c = Collector.of(
    ArrayList::new,
    List::add,
    (a, b) -> { a.addAll(b); return a; },
    Collector.Characteristics.CONCURRENT,
    Collector.Characteristics.UNORDERED
);
```

**Answer:** `ArrayList` is not thread-safe when threads concurrently call `add` on one container; `CONCURRENT` is a false declaration. If the result is a list that needs to preserve source order, `UNORDERED` is also semantically wrong. Use `Collectors.toList()` or redesign the result/container to fit the contract.

### Exercise 6 — When Can Concurrent Reduction Use a Single Container?

A `parallelStream()` pipeline has encounter order and a Collector carries `CONCURRENT` but **not** `UNORDERED`. Can the runtime automatically drop order to accumulate concurrently on a single container?

**Answer:** It must not drop the ordering promise solely because of `CONCURRENT`. The general concurrent reduction model requires **an `UNORDERED` Collector or an unordered Stream**. If the application calls `unordered()` on the Stream and the business logic accepts dropping order, the ordering condition can be satisfied.

### Exercise 7 — Why Can `groupingByConcurrent` Return Non-Thread-Safe Lists?

```java
var grouped = events.parallelStream()
    .collect(Collectors.groupingByConcurrent(Event::category));
```

**Answer:** The outer Collector guarantees group collection under its own contract, possibly synchronizing when the downstream is not concurrent. However, the `List<Event>` values inside the `ConcurrentMap` are objects with their own contracts; after `collect`, you must not assume they can be mutated concurrently without synchronization.

### Exercise 8 — Fixing an `IDENTITY_FINISH` Bug

```java
Collector<String, StringBuilder, String> bad = Collector.of(
    StringBuilder::new,
    StringBuilder::append,
    (a, b) -> a.append(b),
    StringBuilder::toString,
    Collector.Characteristics.IDENTITY_FINISH
);
```

**Answer:** Remove `Collector.Characteristics.IDENTITY_FINISH` from the overload that has a finisher; `StringBuilder::toString` must run to produce `String`. If you want a JDK-tested text-joining collector, use `Collectors.joining()` with the appropriate delimiter configuration.

### Exercise 9 — Does the Result Need Encounter Order?

Two requirements:

1. Return the set of unique SKUs.
2. Return the list of SKUs in the exact order selected by the user.

When is `UNORDERED` reasonable?

**Answer:** (1) if the business logic only cares about set membership; (2) no, because selection order is part of the data to preserve. You can use `Collectors.toSet` for (1) and an order-preserving list collector for (2).

### Exercise 10 — Rule for Getting the Latest Record

```java
ConcurrentMap<String, Version> result = versions.parallelStream()
    .collect(Collectors.toConcurrentMap(
        Version::id,
        Function.identity(),
        (left, right) -> right
    ));
```

**Question:** Does this guarantee selecting the largest `revision`?

**Answer:** No. It only keeps whichever object was "right" during a merge call, not the record with the largest revision. Define the merge based on the revision field and a meaningful tie-breaker when revisions are equal.

### Exercise 11 — Designing a Collector Returning an Unmodifiable Set

We have a concurrent-safe `Set<String>` container. If after collection we want to return an **unmodifiable** `Set<String>`, can `CONCURRENT` and `UNORDERED` be kept? Can `IDENTITY_FINISH` be kept?

**Answer:** `CONCURRENT` and `UNORDERED` can be kept if the intermediate accumulator/set is genuinely safe and the result is independent of order. However, a finisher like `Set.copyOf` is needed, so `IDENTITY_FINISH` **must not** be declared. Refer to `FrozenTagCollectors.toFrozenSet()`.

### Exercise 12 — Statistics and Testing

Given:

```java
List<String> words =
    List.of(" Java ", "java", "FP", "fp", "Stream");
```

Normalize with `strip`/`toLowerCase(Locale.ROOT)`, then count each word using `toConcurrentMap` and test the results by key.

**Suggested answer:**

```java
var counts = words.parallelStream()
    .map(word -> word.strip().toLowerCase(java.util.Locale.ROOT))
    .collect(Collectors.toConcurrentMap(
        Function.identity(),
        word -> 1L,
        Long::sum
    ));

if (counts.get("java") != 2L ||
    counts.get("fp") != 2L ||
    counts.get("stream") != 1L) {
    throw new AssertionError("Wrong word counts");
}
```

Do not compare `counts.toString()` for key order because the collector does not promise encounter order on the map result. In a real project, validate `null` and data ranges before normalization.

## 20. Checklist When Using or Writing a Collector

1. **Read `T,A,R` correctly.** What is the intermediate container, what is the final result, and where might they differ?
2. **Identify the business result.** Do you need an ordered list, a unique set, a count map, or a computed value?
3. **Choose the right supplier.** Does it create a container in a valid empty state, independent of other containers?
4. **Write the accumulator per contract.** How does it add an element to the container, and are there side effects outside the container?
5. **Verify the combiner.** Is merging two parts equivalent to processing the whole source? Does an empty container alter the result?
6. **Define the finisher.** If converting to `String`, `Long`, or an unmodifiable list, do not falsely mark `IDENTITY_FINISH`.
7. **Use `IDENTITY_FINISH` only when valid.** Do not infer from matching Java type names for `A`/`R` and skip finisher behavior.
8. **Use `UNORDERED` only when order has no meaning.** Double-check string joining, chronological lists, "first", and "last".
9. **Do not confuse `Stream.unordered()` with `Collector.UNORDERED`.** The two APIs govern different commitments.
10. **Use `CONCURRENT` only when a shared accumulator is genuinely safe.** Check objects stored inside a `Map` too, not just the outer collection type.
11. **Distinguish parallel from concurrent reduction.** Non-concurrent parallel collectors remain valid via separate containers and combiner.
12. **Do not ignore the encounter-order condition.** Shared concurrent reduction on a parallel stream needs an `UNORDERED` collector or an unordered Stream.
13. **Do not turn merge into an arbitrary choice.** For duplicate keys, define merging by business rules, especially when selecting the latest record.
14. **Check arithmetic and invalid data.** Watch for overflow, `double` non-associativity, `null`, duplicate keys, missing data, and mapper errors.
15. **Do not confuse a concurrent result with an immutable result.** Safe mutability after collect has its own contract.
16. **Check characteristics of composed collectors.** `mapping`, `collectingAndThen`, and `groupingByConcurrent` can preserve or drop different characteristics.
17. **Test both sequentially and in parallel.** Use appropriate equality for ordered/unordered; test empty sources, duplicate keys, partitioning, and edge cases.
18. **Do not optimize by guessing.** Benchmark on representative data, measure contention and overhead; the word `CONCURRENT` is not a certificate of speed.
19. **Keep effect boundaries explicit.** A collector can use internal mutation, but callbacks should not secretly perform I/O or mutate the source in schedule-dependent ways.
20. **Prefer the standard library when it fits.** `toList`, `toSet`, `groupingBy`, `groupingByConcurrent`, and `toConcurrentMap` are usually easier to read and maintain than an unnecessary custom Collector.

**Conclusion:** The three characteristics `IDENTITY_FINISH`, `UNORDERED`, and `CONCURRENT` are promises about **how the container is finalized, the significance of order, and the capability for concurrent accumulation**. They let Java Streams select valid reduction strategies, yet they do not by themselves guarantee deep immutability, purity, system-wide synchronization, or speed. Understanding `Collector<T,A,R>` and data-merging laws helps you **design business-correct results** while leveraging parallel processing without breaking your program's contracts.
