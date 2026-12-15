# forEach and Per-Element Actions in Java Stream

## 1. Lesson Objectives

After this lesson, you can:

- Explain why `Stream.forEach` is a **terminal operation** and how it triggers preceding `filter` and `map` stages.
- Write a `Consumer` using a lambda or method reference to perform an action on each element.
- Distinguish between `forEach`, `forEachOrdered`, and `Iterable.forEach`; choose the right one when processing order matters.
- Recognize the risks of side effects, modifying the data source, shared mutable state, and parallel streams.
- Know when to use `map`, `collect`, `reduce`, `anyMatch`, or `findFirst` instead of `forEach`.

The Stream `forEach` APIs were introduced in Java 8 and remain applicable in modern Java versions. The examples in this lesson use Java 8-compatible syntax, so they run on JDK 17, 21, and newer JDKs.

## 2. What is `forEach`?

Method signature:

```java
void forEach(Consumer<? super T> action)
```

- `Stream<T>` supplies the elements; `action` is a function that accepts an element of type `T` (or a supertype of `T`).
- `Consumer<T>` is a functional interface with the abstract method `void accept(T value)`. The action can be logging, displaying output, or invoking an external task.
- `forEach` is a **terminal operation**: it starts the pipeline traversal, receives elements passing through intermediate stages, and invokes `action` on each processed element.
- Its return type is `void`: `forEach` does not create a new Stream, does not return a result list, and cannot be chained with `.map(...)` after `.forEach(...)`.
- Once a Stream has been consumed by a terminal operation, the same Stream object must not be reused. To run another operation, create a new Stream from the source.

Pipeline example:

```text
Data List
    → stream()
    → filter(...)      [intermediate, lazy]
    → map(...)         [intermediate, lazy]
    → forEach(action)  [terminal, triggers processing]
```

`filter` and `map` build the pipeline description and do not necessarily execute immediately when declared. When `forEach` is called, the required elements pass through the preceding stages and are handed to the `Consumer`. Because `forEach` is a non-short-circuiting terminal operation, it normally traverses all elements of a finite Stream if the action completes normally.

## 3. Runnable Example: Filter, Transform, Then Perform an Action

Save the program as `ForEachDemo.java`:

```java
import java.util.Arrays;
import java.util.List;
import java.util.Locale;

public class ForEachDemo {
    public static void main(String[] args) {
        List<String> names = Arrays.asList("An", "Binh", "Chi", "Duyen");

        names.stream()
                .filter(name -> name.length() >= 4)
                .map(name -> name.toUpperCase(Locale.ROOT))
                .forEachOrdered(name -> System.out.println("Ten: " + name));
    }
}
```

Compile and run:

```bash
javac ForEachDemo.java
java ForEachDemo
```

Exact output:

```text
Ten: BINH
Ten: DUYEN
```

Explanation: `filter` drops `An` and `Chi` because their length is less than 4; `map` converts the remaining two strings to uppercase; `forEachOrdered` prints each name. The example uses `forEachOrdered` to guarantee output order matches the original list. If replaced with `forEach` on a sequential Stream, the observed output is usually the same as above, but the `Stream.forEach` API contract **does not guarantee encounter order**; you should not rely on that common observation as a correctness condition of your program.

When no specific order is required, a concise way to write it with `forEach` is:

```java
names.stream()
        .filter(name -> name.length() >= 4)
        .forEach(System.out::println);
```

`System.out::println` is a method reference equivalent to `name -> System.out.println(name)`; the output depends on the filtered elements, but correctness must not depend on the printing order of `Stream.forEach`.

## 4. Passing Actions with `Consumer`

There are three common ways, all using Java 8 syntax still in use today:

```java
import java.util.Arrays;
import java.util.List;
import java.util.function.Consumer;

public class ConsumerDemo {
    public static void main(String[] args) {
        List<String> tasks = Arrays.asList("build", "test");

        // 1. Lambda: write the action inline.
        tasks.stream().forEachOrdered(task -> System.out.println(task));

        // 2. Method reference: pass the element directly into a method.
        tasks.stream().forEachOrdered(System.out::println);

        // 3. Named Consumer: reuse an action.
        Consumer<String> logTask = task -> System.out.println("Task: " + task);
        tasks.stream().forEachOrdered(logTask);
    }
}
```

Run with `javac ConsumerDemo.java` and `java ConsumerDemo`; stdout:

```text
build
test
build
test
Task: build
Task: test
```

Use a lambda when you need a condition or small piece of logic, a method reference when a matching method already exists, and a `Consumer` variable when you want to reuse or pass an action between methods. `Consumer.accept` has a `void` return type; a lambda that returns a value to produce new data belongs to `Function`, typically used with `map` rather than `forEach`.

For primitive streams, the corresponding methods accept specialized consumers: `IntStream.forEach(IntConsumer)`, `LongStream.forEach(LongConsumer)`, and `DoubleStream.forEach(DoubleConsumer)`. They avoid boxing just to iterate over primitive values.

## 5. Processing Order: `forEach` and `forEachOrdered`

**Encounter order** is the meaningful order determined by the Stream source and pipeline stages. `List`, arrays, and `IntStream.range(...)` have an encounter order; `HashSet` generally has no guaranteed order. Calling `unordered()` allows the pipeline to drop the requirement to preserve encounter order.

| API | Guarantees action order? | Primary behavior |
| --- | --- | --- |
| `Stream.forEach(action)` | No, even when the source has an encounter order | Terminal operation; may execute actions on different threads when parallel |
| `Stream.forEachOrdered(action)` | Yes, if the Stream has an encounter order | Terminal operation; executes actions in encounter order |
| `Iterable.forEach(action)` (e.g., `List.forEach`) | Follows the Iterable's iteration order if defined | Iterates the Iterable directly; no Stream pipeline needed |

For `forEachOrdered`, the action for an earlier element **happens-before** the action for the next element in encounter order. That does not mean all preceding `filter`/`map` steps run sequentially, nor does it guarantee all actions run on the same thread. With a source that has no encounter order, `forEachOrdered` does not invent a meaningful order; if you truly need an order, design an ordered source or sort the data by explicit criteria.

Parallel example with deterministic output:

```java
import java.util.stream.IntStream;

public class ParallelOrderDemo {
    public static void main(String[] args) {
        IntStream.rangeClosed(1, 5)
                .parallel()
                .forEachOrdered(System.out::print);

        System.out.println();
        System.out.println("Tong = " +
                IntStream.rangeClosed(1, 5).parallel().sum());
    }
}
```

```bash
javac ParallelOrderDemo.java
java ParallelOrderDemo
```

```text
12345
Tong = 15
```

In contrast, `IntStream.rangeClosed(1, 5).parallel().forEach(System.out::print)` may print digits in different orders across runs. `forEachOrdered` preserves action order but can reduce the performance benefits of parallelism due to ordering constraints; benchmark on real workloads before deciding to use parallel execution.

**Note:** `List.forEach` and `list.stream().forEach` are two different APIs. `List.forEach` follows the List's iterator order; `Stream.forEach` has its own ordering contract as shown in the table above. Meanwhile, `Map.forEach((key, value) -> ...)` takes a `BiConsumer` and belongs to the Map API, not a Stream terminal operation.

## 6. Side Effects: When Useful, When Dangerous?

`forEach` exists primarily to perform **side effects**: producing an effect outside the pipeline's return value, such as printing to the screen, logging, updating a controlled system, or sending an event. Not all side effects are wrong, but they must be designed carefully:

1. **Non-interference:** the action must not modify a Stream source that does not support concurrent modification. For example, iterating `list.stream()` and calling `list.remove(...)` inside `forEach` is a design error; it can cause exceptions, skipped elements, or undefined results.
2. **Thread safety:** when using `parallel()`, multiple invocations of `action` can run concurrently. Creating `new ArrayList<>()` and adding elements via `forEach(list::add)` from a parallel stream introduces a data race, potentially losing elements or throwing errors.
3. **Independence between elements:** each action should have minimal dependency on mutable state from other invocations. Do not assume an earlier element always finishes before a later element in `forEach`.
4. **I/O and external failures:** writing files, calling APIs, or sending notifications can fail partway through. `forEach` provides no transaction, retry, or rollback mechanism. When re-running tasks with external effects, consider idempotency, deduplication, and proper error reporting at the application layer.
5. **Do not overuse parallel:** many I/O operations or writes to the same resource increase contention; parallel streams do not automatically guarantee faster execution.

In particular, do not use `forEach` to manually build a result list when it can be expressed as transformation and collection:

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

public class CollectInsteadOfForEach {
    public static void main(String[] args) {
        List<Integer> numbers = Arrays.asList(1, 2, 3, 4, 5, 6);

        List<Integer> squares = numbers.stream()
                .filter(n -> n % 2 == 0)
                .map(n -> n * n)
                .collect(Collectors.toList());

        System.out.println(squares);
    }
}
```

```bash
javac CollectInsteadOfForEach.java
java CollectInsteadOfForEach
```

```text
[4, 16, 36]
```

`collect` clearly expresses the intent of **producing an aggregated result** and avoids writing into a shared `ArrayList` inside `forEach`. `Collectors.toList()` has been available since Java 8; specific guarantees about the list's concrete type and mutability are not guaranteed by this API. On JDK 16 and later, `Stream.toList()` is another option when appropriate, though it returns an unmodifiable list.

To compute a sum, count, or statistics, use `sum`, `count`, `reduce`, or the corresponding collector. For example, `IntStream.rangeClosed(1, 1_000).parallel().sum()` both expresses the exact intent and avoids a shared counter/sum variable across threads.

## 7. `forEach` Is Not a Loop with `break`

`forEach` does not return a boolean to stop iteration like a regular loop. A `return` inside a lambda only ends the current lambda invocation; it does not exit the enclosing method and does not force the entire Stream to stop.

If you want to:

- **Process at most N elements:** place `limit(N)` before the terminal operation, e.g., `stream.limit(3).forEach(action)`.
- **Check whether any element matches:** use `anyMatch(predicate)`, which can short-circuit.
- **Get the first element in encounter order:** use `findFirst()`; inspect the returned `Optional`.
- **Create a subset:** use `filter(predicate)` followed by `collect(...)` instead of controlling termination via side effects.
- **Custom loop control with complex `break`/`continue`:** a standard `for` loop can be clearer.

With an infinite Stream such as `Stream.iterate(0, n -> n + 1)`, calling `forEach` directly will never terminate on its own. Use an appropriate limit or a terminal operation with a stopping condition, such as `limit(5).forEachOrdered(...)`.

## 8. Exceptions and Resource Management

- If `action` throws an unchecked exception, the exception may propagate to the terminal call. Do not assume all remaining elements will be processed; when running in parallel, some other actions may already have started or completed.
- `Consumer.accept` does not declare checked exceptions. For operations that can throw checked exceptions, handle or convert the exception deliberately at an appropriate boundary rather than swallowing errors.
- If the Stream source holds a closeable resource (such as `Files.lines`), use `try-with-resources`. Calling `forEach` does not replace the responsibility of closing a Stream backed by an underlying resource.
- If `action` calls an external service, the fact that "`forEach` ran" does not prove all external effects succeeded; define an error policy for each task.

Sample pattern when reading lines from a file; **this snippet requires a real file** and must be placed inside a method declaring `throws IOException` or handling the exception:

```java
try (java.util.stream.Stream<String> lines =
             java.nio.file.Files.lines(
                     java.nio.file.Paths.get("input.txt"),
                     java.nio.charset.StandardCharsets.UTF_8)) {
    lines.filter(line -> !line.trim().isEmpty())
         .forEachOrdered(System.out::println);
}
```

`try-with-resources` closes the Stream (and the file-reading resource) after use, even if an error occurs. This is an illustrative snippet, not a standalone program; the examples in sections 3, 4, 5, and 6 are complete Java classes that compile and run as-is.

## 9. Distinguishing Commonly Confused Operations

| Need | Prefer | Why |
| --- | --- | --- |
| Perform an action on each element, order unimportant | `forEach` | Terminal, takes `Consumer`, returns `void` |
| Perform an action following existing encounter order | `forEachOrdered` | Guarantees action order when the source is ordered |
| Transform each element into another value | `map` | Intermediate, returns a resulting Stream |
| Filter by a condition | `filter` | Intermediate, retains only matching elements |
| Gather results into a list/map/group | `collect` | Terminal, performs structured reduction/collection |
| Combine into a single result | `reduce`, `sum`, `count` | Avoids shared accumulator variables |
| Inspect values flowing through the pipeline during development | `peek` (with caution) | Intermediate; do not rely on side effects as it may be elided by optimizations |
| Stop early when a result is found | `anyMatch`, `findFirst` | Short-circuiting terminal operations |

`peek` should not be where required business logic executes, because intermediate steps may be optimized away if they do not affect the final result. With `forEach` and `forEachOrdered`, the terminal action itself is the execution goal, so it is not eliminated the way intermediate side effects can be; limits still apply due to exceptions, infinite Streams, and application errors.

## 10. Self-Check Exercises

**Exercise 1.** Given `List<Integer> numbers = Arrays.asList(3, 4, 5, 6, 7);`. Use Stream to print the squares of even numbers in the order they appear in the list.

Solution:

```java
import java.util.Arrays;
import java.util.List;

public class ForEachExercise {
    public static void main(String[] args) {
        List<Integer> numbers = Arrays.asList(3, 4, 5, 6, 7);

        numbers.stream()
                .filter(n -> n % 2 == 0)
                .map(n -> n * n)
                .forEachOrdered(System.out::println);
    }
}
```

```bash
javac ForEachExercise.java
java ForEachExercise
```

```text
16
36
```

**Exercise 2.** A program runs `parallelStream().forEach(result::add)` where `result` is a shared `ArrayList`. What is the design flaw? The right alternative is to express the collection using `collect(Collectors.toList())` (or an appropriate collector) instead of concurrently writing to an unsynchronized list.

**Exercise 3.** Why does adding `forEachOrdered` to `HashSet.stream()` still fail to guarantee ascending order? Because `HashSet` does not promise an encounter order. To get ascending order, you must establish an explicit order using `sorted()` before `forEachOrdered`, assuming the elements are comparable.

**Exercise 4.** When do you choose `forEach` instead of `map`? Choose `forEach` when the desired outcome is the action performed on each element itself; choose `map` when you want to produce new values to continue the pipeline.

## 11. Checklist Before Using in Production

- Do I actually need a **side effect** on each element, or should I use `map`/`collect`/`reduce`?
- Does the source have an encounter order? Must the business result adhere to that order?
- If using `parallel()`, is the action thread-safe and independent?
- Could the action accidentally mutate the Stream source or a shared mutable variable?
- If an action fails partway through, are appropriate retry, idempotency, and error-reporting policies in place?
- Is the Stream finite, and does the source hold resources that must be closed?
- Am I trying to use `forEach` to `break`, return a result, or reuse a Stream?

## 12. Applicable API Documentation

- Oracle Java SE 26, `Stream.forEach` and `Stream.forEachOrdered`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html
- Oracle Java SE 26, `java.util.stream` (ordering, non-interference, side effects, parallelism): https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/package-summary.html
- Oracle Java SE 25, `Iterable.forEach`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Iterable.html

The documents above describe the current API contracts. Core principles to remember: `forEach` is a terminal operation for executing actions, action order is only guaranteed by `forEachOrdered` when the Stream has an encounter order, and side effects must be designed safely.