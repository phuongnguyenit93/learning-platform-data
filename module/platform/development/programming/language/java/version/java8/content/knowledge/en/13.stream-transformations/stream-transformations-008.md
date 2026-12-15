# Stream.peek(): Observing Processing Flow and Usage Limitations

`Stream.peek(Consumer<? super T> action)` has been available since Java 8 and remains a current API of `java.util.stream.Stream`. It is an **intermediate operation** used primarily to **observe elements as they pass through a position in a pipeline**: printing debug information, logging a processing step, or verifying an assumption during development. `peek` is not a data transformation tool, not an event hook guaranteed to run for every element, and not a place to put business logic with required side effects.

## 1. Nature and API Contract

Method signature:

~~~java
Stream<T> peek(Consumer<? super T> action)
~~~

- `action` is a `Consumer`: it accepts an element and performs an action without returning a new value.
- The result of `peek` is a `Stream<T>` containing **the exact elements passing through**; `peek` does not change the type, does not add or remove elements, and does not transform their values on its own.
- `peek` is **lazy**: merely declaring the pipeline does not mean the callback has to run yet. Processing usually begins when there is a terminal operation, such as `toList()`, `collect(...)`, `forEach(...)`, `findFirst()`, or `count()`.
- When the pipeline actually traverses an element past the `peek` stage, the callback may be invoked to observe the element at that point. However, **there is no guarantee that the callback will be called for every source element**: short-circuiting and optimizations may skip part or all of the callbacks.
- `action` must be **non-interfering**: do not modify the Stream source while the pipeline is running. Avoid relying on shared mutable state, especially when the pipeline runs in parallel.

Quick comparison of common operations:

| Operation | Role | Key point to remember |
|---|---|---|
| `map(x -> f(x))` | Transforms an element into another value | Use when a new value is actually needed |
| `filter(x -> test(x))` | Keeps elements matching a condition | Use when deciding which elements proceed |
| `peek(x -> log(x))` | Observes elements passing through a stage | Useful for debugging; callback is not guaranteed to always run |
| `forEach(action)` | Terminal operation performing an action on traversed elements | Use when the final goal is an intentional side effect; note ordering and thread safety |

**Mental model:** `peek` is like an observation window placed between steps, not a mandatory checkpoint that every element is guaranteed to pass through.

## 2. Runnable Example: Observing Before and After `filter`

Create the file `PeekDemo.java` (JDK 17 or later):

~~~java
import java.util.List;

public class PeekDemo {
    public static void main(String[] args) {
        List<String> input = List.of("  java  ", "   ", " stream ");

        List<String> result = input.stream()
                .map(String::trim)
                .peek(value -> System.out.println("After trim: [" + value + "]"))
                .filter(value -> !value.isEmpty())
                .peek(value -> System.out.println("Passed filter: [" + value + "]"))
                .map(String::toUpperCase)
                .toList();

        System.out.println("Result: " + result);
    }
}
~~~

Compile and run:

~~~text
javac -encoding UTF-8 PeekDemo.java
java PeekDemo
~~~

Output for this sequential pipeline:

~~~text
After trim: [java]
Passed filter: [java]
After trim: []
After trim: [stream]
Passed filter: [stream]
Result: [JAVA, STREAM]
~~~

**Reading the output step by step:**

1. `map(String::trim)` produces strings with leading/trailing whitespace removed, so the first `peek` sees `java`, an empty string, and then `stream`.
2. `filter(value -> !value.isEmpty())` blocks the empty string, so the second `peek` only sees `java` and `stream`.
3. `map(String::toUpperCase)` is the step that actually transforms the data to uppercase. `peek` only prints the content; if both `peek` calls are removed, the resulting list is still `[JAVA, STREAM]`.
4. In this sequential pipeline consisting of stateless steps, operations are executed element-by-element through the pipeline, so the logs of the two `peek` calls interleave. **Do not generalize this observation into a guarantee of callback execution order for all pipelines**, especially when `parallel()` or operations like `sorted()` are involved.

`List.of(...)` was added in Java 9 and `Stream.toList()` in Java 16; they are used here because the example runs on JDK 17+. `peek`, `map`, `filter`, and the principles explained here have existed since Java 8. If a project must compile on Java 8, replace `List.of(...)` with `Arrays.asList(...)` and `toList()` with `collect(Collectors.toList())`; `peek` does not need to change.

## 3. Laziness: Declaring `peek` Does Not Mean Executing It

Consider the following code placed inside `main`:

~~~java
var pipeline = java.util.stream.Stream.of("A", "B")
        .peek(value -> System.out.println("peek: " + value));

System.out.println("Pipeline created");
pipeline.forEach(value -> System.out.println("forEach: " + value));
~~~

With a sequential Stream, the output is:

~~~text
Pipeline created
peek: A
forEach: A
peek: B
forEach: B
~~~

The first line appears before the `peek` lines because when the pipeline was created, there was no terminal operation yet. `forEach` triggers traversal; each element passes through `peek` before entering the action in `forEach`. You cannot reuse the `pipeline` variable for another terminal operation after the Stream has been consumed; create a new Stream from the source if you want to run it again.

This also explains why putting a breakpoint or `println` inside `peek` and seeing nothing **is not necessarily a bug**: either no terminal operation was called, or that element did not need to be evaluated by the pipeline.

## 4. Important Limitations When Observing

### 4.1. `count()` May Optimize Away `peek` Completely

Consider the following code placed inside `main`:

~~~java
long total = java.util.List.of("A", "B", "C").stream()
        .peek(value -> System.out.println("Observing: " + value))
        .count();

System.out.println("Total = " + total);
~~~

`total` equals `3`. However, **there is no guarantee** that the `Observing: ...` lines will appear. The `List` source has a known size and `peek` does not change the number of elements; a Stream implementation may compute `count()` directly without traversing elements, and therefore skip calling `peek`. This exact example is noted directly in the current `Stream.count()` API documentation.

Consequence: **do not use `peek` to update accurate counters, write mandatory audit logs, process payments, synchronize data, or send critical messages**. If the needed result is the element count, use `count()` directly. If a guaranteed action is needed on elements processed by a terminal operation, design it at the appropriate processing step rather than relying on an intermediate operation's side effect.

### 4.2. Short-Circuiting Only Processes Necessary Elements

Terminal operations such as `findFirst()`, `findAny()`, `anyMatch()`, `allMatch()`, and `noneMatch()` can terminate early. `limit(n)` also restricts the number of elements passed to the rest of the pipeline.

~~~java
boolean found = java.util.stream.Stream.of(8, 3, 5)
        .peek(value -> System.out.println("Seen: " + value))
        .anyMatch(value -> value % 2 == 0);

System.out.println("found = " + found);
~~~

In the **sequential** pipeline above, `8` is the first even number, so `anyMatch` can finish immediately with `found = true` without observing `3` or `5`. Do not infer the source element count from the number of log lines. With a parallel pipeline, which elements are evaluated and when the callback runs can also differ.

The position of `peek` also matters:

~~~java
stream.filter(predicate).peek(logger);  // Observes elements that pass the filter.
stream.peek(logger).filter(predicate);  // Observes at a position before the filter.
~~~

These two lines are **illustrative patterns**, not a standalone runnable program: `stream`, `predicate`, and `logger` must be defined in the application. Even `peek` placed before a short-circuiting step does not become a promise to observe the entire source.

### 4.3. Parallel Streams Do Not Guarantee Callback Order or Thread

~~~java
java.util.stream.IntStream.rangeClosed(1, 6)
        .parallel()
        .peek(value -> System.out.printf(
                "%s -> %d%n", Thread.currentThread().getName(), value))
        .sum();
~~~

This snippet is placed in `main` for **exploration** and has no fixed stdout: when running in parallel, the callback may execute at different times and on different threads. The order of log lines is not necessarily `1, 2, 3, 4, 5, 6`. Even when a terminal operation produces results in encounter order, **the order of side effects inside `peek` is still not guaranteed**.

If you need a terminal action in the encounter order of an ordered source, `forEachOrdered` is more appropriate than `forEach`; that **does not turn logs inside `peek` into ordered logs**. For shared state, thread safety and synchronization overhead must be considered; a better choice is usually to avoid side effects in the pipeline.

### 4.4. Optimizations and Stateful Operations Make Logs Hard to Reason About

`sorted()` may need to buffer elements before emitting results; `distinct()` changes which elements are passed downstream. Therefore, `peek` logs placed **before** and **after** such steps may reflect two different sets or orders. In a parallel pipeline, even when the final result is correct, do not infer evaluation order from the order of printed lines.

Current Stream documentation allows omitting intermediate steps altogether when doing so does not change the **computed result**. Side effects of `peek` are not considered results that must be preserved. Do not write logic assuming that "every source element will invoke `peek` exactly once."

## 5. Do Not Use `peek` to Mutate the Source or Transform Objects

**Wrong by design intent:**

~~~java
// Anti-pattern example; do not put in application logic.
List<String> names = new ArrayList<>(List.of("Ana", "Binh"));
names.stream()
        .peek(names::remove) // Mutating the traversed source itself: violates non-interference.
        .forEach(System.out::println);
~~~

The snippet above only illustrates the bug and is **not an example to run**. Modifying a non-concurrent source during traversal can cause incorrect results, `ConcurrentModificationException`, or behavior violating the Stream contract.

Even without modifying the list, calling `peek(person -> person.setActive(true))` to mutate the state of objects flowing through a Stream easily leads to skipped side effects, difficult testing, and thread-safety issues. If the goal is to produce new data, use `map` with new result objects:

~~~java
List<String> normalized = names.stream()
        .map(String::trim)
        .map(String::toUpperCase)
        .toList();
~~~

Here `names` is an already-declared `List<String>`; `map` clearly expresses the transformation, and `toList()` collects the results. When mutable objects genuinely need to be updated, handle it explicitly and under control outside the pipeline or in a business step designed for that purpose.

**Additional note:** `peek` does not copy elements automatically. For mutable object elements, `peek` still receives a reference to that object. Mutating the object inside the callback can make downstream steps see the modified state, but that neither guarantees the callback will run nor makes that behavior a recommended way to transform data.

## 6. Logging and Instrumentation: Use in Moderation

`peek` is suitable for **temporary observation during development or troubleshooting**: inspecting data entering or leaving `map` or `filter`, spotting abnormal values, or identifying which stage drops an element. For logging in real applications:

- Prefer logging at `DEBUG`/`TRACE` level and control scope and frequency; invoking a logger or formatting strings for every element can increase CPU and I/O usage and alter execution timing.
- Do not log tokens, passwords, personal information, or sensitive data just because elements pass through a pipeline; only log fields that are genuinely needed and properly masked.
- When using `parallelStream()`, logs may interleave; include a correlation identifier if you truly need to investigate a task.
- Do not use the number of `peek` log lines as an exact metric. To get the total output element count, use `count()` or the size of the collected collection; to measure a business operation, place instrumentation where that operation actually executes with clear guaranteed semantics.
- Do not use `System.out.println` as a production logging mechanism: the examples use `println` for ease of learning; in applications, use a logging framework and configure appropriate log levels.

Example of **observing at two checkpoints** (snippet placed in `main`):

~~~java
List<Integer> output = java.util.List.of(2, 5, 8, 11).stream()
        .peek(n -> System.out.println("Input: " + n))
        .filter(n -> n % 2 == 0)
        .peek(n -> System.out.println("After filter: " + n))
        .map(n -> n * n)
        .toList();

System.out.println("output = " + output);
~~~

With this sequential pipeline, the resulting list is `[4, 64]`; `peek` before `filter` helps trace which item is being examined, while `peek` after `filter` only observes even numbers. Removing the `peek` calls does not change the computed result.

## 7. Choosing Operations Based on Practical Requirements

| Requirement | Choice | Why |
|---|---|---|
| Inspect values after a step while debugging | `peek(...)` | Quick observation by pipeline position; do not rely on the callback always running |
| Transform strings, compute values, create new objects | `map(...)` or `flatMap(...)` | The new result is part of the pipeline's meaning |
| Remove invalid data | `filter(...)` | Element selection condition is explicit and testable |
| Count output elements | `count()` or size of collected result | Do not rely on side effects for counting |
| Collect data into a list or set | `toList()`, `collect(...)` | Terminal operation producing the desired data |
| Perform a side-effecting action on selected elements | `forEach(...)` / `forEachOrdered(...)` with safe design | Side effects are the explicit purpose of the terminal operation; consider ordering and threading |
| Verify a pipeline with tests | Assert results of `toList()`, `count()`, `findFirst()`, etc. | Test contract relies on API-guaranteed results |

`Stream.toList()` was added in Java 16 and returns a list that cannot be modified by operations like `add`/`remove`. If a modifiable list is needed, the choice must match the mutability requirement, such as collecting into an `ArrayList` with a collector. That is a decision about the output data, unrelated to `peek`.

## 8. Common Mistakes and How to Check Yourself

**Mistake 1 — Seeing no logs and thinking `peek` is broken.** Check whether the pipeline has a terminal operation, whether a `filter` stage dropped the elements, whether the terminal short-circuits, and whether the terminal can compute the result via an optimization (especially `count()` on a sized source).

**Mistake 2 — Treating `peek` like `map`.** The callback receives a value without returning a replacement; to transform data, use `map` or `flatMap`. Mutating fields inside an object via `peek` is a side effect, not a pure functional transformation.

**Mistake 3 — Using `peek` to increment counters or write critical audit records.** The callback might not be called, or might be short-circuited; avoid relying on this side effect. Choose a counting, auditing, or processing mechanism with a clear contract.

**Mistake 4 — Relying on log order to infer parallel results.** Results and callback execution order are two distinct concepts; `parallel()` makes execution order and threads unpredictable. Verify the final data and the ordering guarantees of each operation.

**Mistake 5 — Mutating the source or shared state inside the callback.** This can violate non-interference or cause race conditions. Avoid mutating the source during traversal; for new results, use operations that express transformations.

**Mistake 6 — Testing the invocation count of `peek` as a Stream contract.** Reliable tests should assert output values. Use `peek` only as a diagnostic aid, not to force an implementation to retain callbacks that the API allows optimizing away.

## 9. Practice and Self-Check

1. In the pipeline `Stream.of("a", "bb", "ccc").filter(s -> s.length() >= 2).peek(System.out::println).findFirst()`, what is the result of `findFirst()`? Does it need to print both `bb` and `ccc`?
2. Why is `List.of(1, 2, 3).stream().peek(System.out::println).count()` not a reliable way to prove all three numbers were traversed?
3. To turn `" java "` into `"JAVA"`, should you use `map` or `peek`? If you want to inspect the value before and after transformation for debugging, where should you insert `peek`?

**Suggested answers:** (1) `Optional[bb]`; in a sequential pipeline, there is no need to evaluate `ccc` after finding the first matching element. (2) `count()` can be deduced directly from the source size without traversing elements. (3) Use `map(String::trim)` and `map(String::toUpperCase)` to produce new values; place `peek` at the checkpoints you want to observe, such as before and after the `map` chain.

## Takeaways

`peek` is a convenient observation tool in a Stream pipeline **when the callback actually executes**. It is a lazy intermediate operation that leaves elements unchanged, depends on the traversal needs of the terminal operation, and may be optimized away. **Business results must be expressed using Stream operations with appropriate contracts**, not by relying on logs or side effects inside `peek`.

### Current API Documentation

- [Oracle Java SE 25 — `Stream.peek` and `Stream.count`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html)
- [Oracle Java SE 25 — `java.util.stream`: laziness, non-interference, statelessness, and side effects](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html)
