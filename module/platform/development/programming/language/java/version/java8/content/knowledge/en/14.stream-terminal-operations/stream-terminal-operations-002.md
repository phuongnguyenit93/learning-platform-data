# forEachOrdered and Preserving Encounter Order in Java Stream

## 1. Problem and Role in Stream

`forEachOrdered(Consumer<? super T> action)` is a **terminal operation** of `Stream<T>` (also available on `IntStream`, `LongStream`, and `DoubleStream`): it executes an action for each element and terminates the pipeline, returning `void`. The crucial difference from `forEach` is: **if the stream has an encounter order, `forEachOrdered` invokes the action in that exact encounter order, even when the pipeline executes in parallel**.

For example, consider a list storing the steps `[load, validate, save]`. You can compute intermediate steps in parallel, but if the final output must be printed in `load → validate → save` order, `forEachOrdered` is appropriate. Conversely, if order does not matter, `forEach` typically allows more flexible parallel execution.

Distinguish three concepts:

- **Encounter order:** the element order *defined by the stream's source and transformations*, not the order in which CPUs start or finish processing.
- **Processing order:** the order in which intermediate operations such as `map` and `filter` execute; in a parallel stream, these operations may execute out of encounter order.
- **Action order:** the order in which the `Consumer` runs in the terminal operation; `forEachOrdered` constrains this order to match the encounter order if an encounter order exists.

## 2. When Does a Stream Have an Encounter Order?

Ordering depends on the **source** and **intermediate operations**:

| Source or operation | Encounter order |
| --- | --- |
| `List.stream()`, `List.parallelStream()`, `Arrays.stream(array)`, `Stream.of(...)` | Yes; follows the order of elements in the source. |
| `LinkedHashSet.stream()` | Yes; follows the iteration order of `LinkedHashSet` (typically insertion order). |
| `TreeSet.stream()` | Yes; follows the sorted order of the set. |
| `HashSet.stream()` | No encounter order guarantee; do not infer order from a specific run. |
| `filter(...)`, `map(...)` on an ordered stream | Preserves the encounter order of the remaining elements / corresponding results. |
| `sorted()` | Establishes sorted order for the output, even if the original source was unordered. |
| `unordered()` | Drops the encounter order constraint; **does not mean shuffling** the data randomly. |

`parallel()` **does not automatically remove encounter order**. For instance, `list.parallelStream()` is still an ordered stream; `forEach` may ignore that order when running actions, whereas `forEachOrdered` must still respect it.

For `limit(n)` on an ordered stream, it means selecting **the first n elements in encounter order**; if you explicitly switch to an unordered stream, you cannot expect them to be the first n elements of the original list. Do not call `unordered()` when the result must preserve business ordering.

## 3. Contract of forEachOrdered vs. forEach

| Aspect | `forEach(action)` | `forEachOrdered(action)` |
| --- | --- | --- |
| Operation kind | Terminal, returns `void` | Terminal, returns `void` |
| Parallel + ordered stream | Does not guarantee action call order | Guarantees actions follow encounter order |
| Unordered stream | No order to preserve | Cannot create an order either |
| Thread running action | May belong to different threads | May also belong to different threads |
| Relationship between consecutive actions | No corresponding ordering guarantee | Earlier element's action **happens-before** next element's action |
| Parallel execution flexibility | Usually higher | May incur synchronization, buffering, or reduced parallel speedup |

**Happens-before** here is an ordering/memory-visibility relationship between consecutive action executions of `forEachOrdered` itself; it **does not mean** all of `map`, `filter`, or work outside the pipeline runs on the same thread or in that order. Each action may be executed by Java on a different thread, yet the actions of `forEachOrdered` are processed sequentially one after another.

On a sequential stream from a `List`, `forEach` usually yields the iteration order. However, if code must **guarantee action order**, especially if switched to parallel later, express that intent with `forEachOrdered` or use a collection operation that preserves order.

## 4. Example 1 — Ordered Output Even When Parallel

Save the program as **ForEachOrderedDemo.java**:

```java
import java.util.Arrays;
import java.util.List;

public class ForEachOrderedDemo {
    public static void main(String[] args) {
        List<String> steps = Arrays.asList("A", "B", "C", "D");

        System.out.print("sequential: ");
        steps.stream().forEachOrdered(System.out::print);
        System.out.println();

        System.out.print("parallel: ");
        steps.parallelStream()
             .filter(step -> !step.equals("B"))
             .forEachOrdered(System.out::print);
        System.out.println();
    }
}
```

Run with a modern JDK (the program also works on Java 8):

```bash
javac ForEachOrderedDemo.java
java ForEachOrderedDemo
```

Deterministic output:

```text
sequential: ABCD
parallel: ACD
```

Explanation:

1. The list `steps` has encounter order `A, B, C, D`.
2. `filter` removes `B` while preserving the relative order of the remaining elements: `A, C, D`.
3. `parallelStream()` may process elements across multiple threads; `forEachOrdered` still invokes `System.out.print` sequentially for `A, C, D`.
4. If `forEachOrdered` is replaced with `forEach` in the parallel branch, the printed character sequence **has no guaranteed order**. One run happening to print `ACD` does not prove `forEach` preserves encounter order.

To observe the difference without relying on a specific random run:

```java
// Illustrative snippet: printed output order may differ on each run.
java.util.stream.IntStream.rangeClosed(1, 8)
    .parallel()
    .forEach(i -> System.out.print(i + " "));
```

This is only an illustrative snippet, not a standalone Java program. Every number from 1 to 8 is processed, but **there is no fixed stdout to assert order**. Switching to `forEachOrdered` prints `1 2 3 4 5 6 7 8 ` in order (with a trailing space due to the print expression).

## 5. Example 2 — forEachOrdered Does Not Sort a HashSet

Suppose data starts from a `HashSet`. The iteration order of `HashSet` is not an API guarantee, so:

```java
// Illustrative snippet only: result has no deterministic order.
java.util.Set<String> codes =
    new java.util.HashSet<>(java.util.Arrays.asList("C", "A", "B"));
codes.parallelStream().forEachOrdered(System.out::print);
```

Even though `forEachOrdered` is used, this code **must not expect** `ABC`, `CAB`, or any particular order. If business requirements demand alphabetical order, **establish the order before the terminal operation**.

Save **EncounterOrderDemo.java**:

```java
import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;

public class EncounterOrderDemo {
    public static void main(String[] args) {
        Set<String> codes =
            new HashSet<>(Arrays.asList("C", "A", "B"));

        System.out.print("sorted: ");
        codes.parallelStream()
             .sorted()
             .forEachOrdered(System.out::print);
        System.out.println();
    }
}
```

```bash
javac EncounterOrderDemo.java
java EncounterOrderDemo
```

Deterministic output:

```text
sorted: ABC
```

`sorted()` establishes the order `A, B, C`; `forEachOrdered` preserves that order in the output. If an order other than default alphabetical is needed, use `sorted(Comparator)` with an appropriate comparison rule. Keep in mind that the relative order of elements comparing equal may need separate consideration when the source is unordered.

## 6. Choosing forEachOrdered, forEach, or collect?

Choose based on the **business outcome** rather than merely whether `parallel()` is called:

- Use **`forEachOrdered`** when the action genuinely requires side effects in exact element order: displaying sequential messages, emitting records in a defined sequence, or calling an external API where call order is required.
- Use **`forEach`** when the action is order-independent, such as updating a thread-safe counter or acting on independent elements, and ordered output is not required. With parallel streams, you must still ensure thread safety for any shared state yourself.
- Use **`collect(...)`** when the goal is to **produce a result value or collection**. Do not use `forEachOrdered` merely to concatenate strings or push elements into an external list outside the pipeline.
- If **intermediate computation steps themselves** must also run sequentially due to dependency constraints, consider `stream()` or `sequential()`; `forEachOrdered` only guarantees the order of the terminal action.

Example of joining strings in exact encounter order without mutating external state. Save **CollectInsteadOfPrint.java**:

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

public class CollectInsteadOfPrint {
    public static void main(String[] args) {
        List<String> stages = Arrays.asList("read", "check", "write");

        String result = stages.parallelStream()
                              .map(String::toUpperCase)
                              .collect(Collectors.joining(" -> "));

        System.out.println(result);
    }
}
```

```bash
javac CollectInsteadOfPrint.java
java CollectInsteadOfPrint
```

Deterministic output:

```text
READ -> CHECK -> WRITE
```

`Collectors.joining` combines elements in the encounter order of the ordered stream in this example. For a list result, you can use `collect(Collectors.toList())`; both belong to the Stream API, remain widely used today, and have been available since Java 8.

## 7. Common Pitfalls and Limits to Understand

**Pitfall 1 — thinking `parallelStream()` means losing order.** Incorrect: an ordered source still has an encounter order; internal processing order and `forEach` action order are separate matters. `forEachOrdered` can maintain exact action order despite parallel processing.

**Pitfall 2 — thinking `forEachOrdered` creates order for an unordered source.** It only **preserves an order that already exists**. With a `HashSet` or a pipeline after calling `unordered()`, you must re-establish order if business logic requires it, such as with `sorted()`.

**Pitfall 3 — placing side effects in `map`/`peek` and expecting order.** `forEachOrdered` does not force intermediate callbacks to run in encounter order. With parallel streams, `map`/`filter` callbacks can execute at arbitrary times; `peek` is likewise unsuitable for relying on business side effects.

**Pitfall 4 — mutating the source being traversed.** For example, adding/removing elements from an `ArrayList` inside the action can throw errors or cause unreliable behavior. Stream actions must be **non-interfering** with the source; operations on shared state must be designed carefully.

**Pitfall 5 — using `parallel().forEach(...)` to write into a shared `ArrayList`.** `ArrayList` is not thread-safe, creating a race condition risk. If you want a result list, use an appropriate collector; if you need sequential ordered actions, `forEachOrdered` serializes the action invocations but still does not make all other side effects in the pipeline safe.

**Pitfall 6 — assuming `parallel().forEachOrdered(...)` is faster than sequential.** Requiring ordered output can force the runtime to wait and coordinate across branches, even negating parallel gains. Benchmark on real data/workloads; for lightweight actions like printing strings, a sequential stream is often simpler.

**Pitfall 7 — reusing a terminated stream.** After calling `forEachOrdered` or another terminal operation, the pipeline is consumed. To process again, create a new stream from the source.

## 8. Self-Check

1. What does `Arrays.asList("x", "y", "z").parallelStream().forEachOrdered(System.out::print)` print? → **`xyz`**: `List` has an encounter order, and the terminal action preserves that order.
2. What if it is changed to `forEach(System.out::print)` on a parallel stream? → It still processes the elements, but **cannot guarantee** stdout will always be `xyz`.
3. What happens when calling `unordered().forEachOrdered(...)` on an ordered stream? → Because the encounter order requirement was dropped, `forEachOrdered` **does not restore** the original order.
4. How to print values from a `HashSet` in ascending order? → Use `stream().sorted().forEachOrdered(...)`, with elements having a well-defined comparison rule.
5. Want to build a string result in order instead of printing directly? → Prefer `collect(Collectors.joining(...))`.

**Key takeaway:** `forEachOrdered` guarantees **action order according to encounter order if encounter order exists**; it does not make upstream operations sequential, does not sort unordered sources, and does not automatically improve performance with parallel streams.

## API Reference Documentation

- Oracle Java SE 21 — [`Stream.forEachOrdered` and `Stream.forEach`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/Stream.html).
- Oracle Java SE 21 — [Stream package: ordering, side effects, parallelism](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/stream/package-summary.html).

The core APIs in this lesson (`forEachOrdered`, `forEach`, `parallelStream`, `sorted`, `unordered`, `Collectors.joining`) remain supported and used in modern Java versions.