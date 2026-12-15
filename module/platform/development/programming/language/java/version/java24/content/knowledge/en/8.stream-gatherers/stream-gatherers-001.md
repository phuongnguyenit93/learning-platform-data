# JEP 485: Stream Gatherers Become a Standard API in Java 24

> **Chapter:** Stream Gatherers · **Module:** `JAVA_VERSION_JAVA24` · **Updated:** 2026-11-29.  
> Stream Gatherers allow extending a `Stream` pipeline with stateful intermediate transformations, producing many or few elements, processing data windows, and limiting concurrent execution. This lesson focuses on the **standard API introduced in Java 24** and still present in newer JDKs, while clearly distinguishing the boundary from Java 24 mechanisms that are preview-only, incubator, or runtime-configuration dependent.

## 1. Standardization Status of JEP 485 and How to Read the Documentation Correctly

**JEP 485 — Stream Gatherers** was introduced in **Java SE 24 on 2025-03-18 as a standard (final) API**, following two preview rounds:

| Java | JEP | Status at Release | Requires `--enable-preview` to call Gatherers? |
| --- | --- | --- | --- |
| Java 22 | [JEP 461](https://openjdk.org/jeps/461) | First Preview | **Yes** |
| Java 23 | [JEP 473](https://openjdk.org/jeps/473) | Second Preview | **Yes** |
| **Java 24** | **[JEP 485](https://openjdk.org/jeps/485)** | **Final / Standard API** | **No** |
| Java 25 and Java 27 | API inherited from Java 24 | Standard API remains available | **No** |

Stable types and methods in module `java.base`:

- `java.util.stream.Gatherer<T,A,R>`: describes an intermediate transformation.
- `java.util.stream.Gatherers`: five built-in gatherers.
- `Stream<T>.gather(Gatherer<? super T, ?, R>)`: attaches a gatherer to the pipeline.
- `Gatherer.andThen(anotherGatherer)`: composes two gatherers for reuse.

**Version-accurate evidence:** [Oracle JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24all-relnotes.html) list “Stream Gatherers” separately from JEPs labeled Preview; [Javadoc `Gatherer` Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.html), [Javadoc `Gatherers` Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html), and [Javadoc `Stream.gather` Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Stream.html) all state `Since: 24` with **no preview notice**. [Javadoc `Gatherers` Java 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html) continues to publish the same API.

> **Note on older documentation:** The [Oracle Core Libraries — Stream Gatherers](https://docs.oracle.com/en/java/javase/24/core/stream-gatherers.html) page still contains the line “This is a preview feature”, even though its examples are helpful. This line reflects content that was not updated consistently after JEP 485 was finalized. From Java 24 onward, **prioritize JEP 485, release notes, and the official Javadoc of the target release**: using standard Stream Gatherers does **not** require `--enable-preview`.

Java 24 is a **non-LTS** release and should not be chosen as a long-term runtime for new systems in late 2026. You can learn, compile, and deploy this API with a **still-supported JDK**, such as **JDK 25 LTS**, and verify on the target runtime. If you need to verify the exact changes from JDK 23 preview to Java 24 final, use a dedicated test environment for that exact release.

## 2. Why Does the Stream API Need a New Extension Point?

Traditional intermediate operations usually process each element independently:

```java
Stream.of("a", "bb", "ccc", "dd")
        .filter(s -> s.length() >= 2)
        .map(String::toUpperCase)
        .toList(); // [BB, CCC, DD]
```

When requirements ask to “group every three events into a batch”, “create sliding windows”, “compute a running total after each record”, “drop consecutive duplicate elements”, or “stop after an element matching a condition while still keeping that element”, using `map`, `filter`, and `flatMap` alone often leads to complex code or buffering all data into memory.

**A Gatherer is an *intermediate operation***, similar in pipeline position to `map` and `filter` but more flexible in input/output cardinality and state. It can:

1. Emit **0, 1, or many** results per input; it can also hold results until the end of the source.
2. Create **private state** for each execution or each processing partition.
3. Call `downstream.push(result)` to emit data to the next stage of the pipeline.
4. **Short-circuit** by returning `false` from `integrator` when it does not want to receive further elements.
5. Support **parallel** evaluation if designed with an appropriate `combiner`.

### How does `gather` differ from `collect`?

| Aspect | `Stream.gather(...)` | `Stream.collect(...)` |
| --- | --- | --- |
| Position | **Intermediate**, returns `Stream<R>` | **Terminal**, returns a single aggregated result |
| Number of results | 0, 1, or many elements per stage | Usually produces one container / aggregated value |
| Pipeline continues with `filter`/`map`/`limit` | **Yes** | No (must create a new Stream to continue) |
| Windows, running totals, consecutive deduplication | Uses a gatherer directly | Often requires writing a custom collector/other conversion |
| Parallelism | Depends on `combiner` and gatherer semantics | Depends on collector characteristics and combiner |

There is no need to replace every `map`/`filter`/`reduce` with `gather`. Basic operations are already concise, efficient, and well-optimized; a gatherer is most useful when a pipeline requires **state across multiple elements or unusual emission patterns**.

### General Data Flow

```mermaid
flowchart LR
    A["Source Stream<T>"] --> B["filter / map (optional)"]
    B --> C["gather(Gatherer<T,A,R>)"]
    C --> D["Emit 0..n elements R"]
    D --> E["map / filter / limit ..."]
    E --> F["terminal: toList / collect ..."]
```

Even though a gatherer can hold state, a Stream pipeline remains **lazy**: if no terminal operation such as `toList`, `count`, or `forEach` has been called yet, there is no reason to expect source processing to have executed.

## 3. Five Built-in Gatherers in `Gatherers`

Java 24 provides **exactly five** useful factories. The following examples use object `Stream`s in `java.util.stream`; to start from `IntStream`, `LongStream`, or `DoubleStream`, use `boxed()` when needed to convert to `Stream<Wrapper>` before calling `gather`.

| Factory | Function | Result Count | Important Notes |
| --- | --- | --- | --- |
| `windowFixed(n)` | Groups into **non-overlapping batches** in encounter order | One `List<T>` per group | Last group may be smaller; `n >= 1` |
| `windowSliding(n)` | Groups into **sliding windows**, shifting one element at a time | Many overlapping `List<T>`s | Source shorter than n produces **one** short window; `n >= 1` |
| `fold(initial, folder)` | Folds in order, emitting only **one final result** if successful | One element | Suits order-dependent accumulation; simple `reduce` is still preferred |
| `scan(initial, scanner)` | Progressive accumulation, **emitting each new state** | One element per input | Does not emit the initial value separately |
| `mapConcurrent(max, mapper)` | Runs mapping concurrently using **virtual threads** | One result per input on success | Preserves result order; must manage I/O, timeouts, and cancellation |

### 3.1. `windowFixed` — Grouping by Count

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class FixedWindows {
    public static void main(String[] args) {
        List<List<Integer>> batches = Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
                .gather(Gatherers.windowFixed(3))
                .toList();

        System.out.println(batches);
        // [[1, 2, 3], [4, 5, 6], [7, 8]]
    }
}
```

Use cases: sending logs in batches, splitting events into groups of at most n elements, processing orders in batches. When the source is empty, no windows are produced; **the final window is kept**, even if it has fewer than n elements. Each window is an **unmodifiable `List`**; do not call `add`/`remove` directly on lists emitted by the gatherer.

If you only need to slice an existing `List` by index, a loop or `List.subList` may be simpler. `windowFixed` is beneficial when you are processing a **Stream** and have subsequent intermediate operations.

### 3.2. `windowSliding` — Sliding Windows for Trend Analysis

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class MovingAverage {
    public static void main(String[] args) {
        List<Double> averages = Stream.of(10, 20, 30, 40, 50)
                .gather(Gatherers.windowSliding(3))
                .map(window -> window.stream()
                        .mapToInt(Integer::intValue)
                        .average()
                        .orElseThrow())
                .toList();

        System.out.println(averages);
        // [20.0, 30.0, 40.0]
    }
}
```

The corresponding windows are `[10,20,30]`, `[20,30,40]`, and `[30,40,50]`. Elements appear in multiple windows, so expensive computations may be repeated. If the source has **fewer than three elements**, `windowSliding(3)` returns a single window containing the available elements; if the source is **empty**, it returns an empty stream.

When business logic requires **only** windows with all n elements, filter explicitly:

```java
var complete = Stream.of(1, 2)
        .gather(Gatherers.windowSliding(3))
        .filter(window -> window.size() == 3)
        .toList(); // []
```

Do not assume every sliding window has the full size if the initial data is too short.

### 3.3. `fold` — One Final Result

```java
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class FoldExample {
    public static void main(String[] args) {
        String joined = Stream.of("A", "B", "C")
                .gather(Gatherers.fold(
                        () -> "",
                        (current, next) -> current + next))
                .findFirst()
                .orElseThrow();

        System.out.println(joined); // ABC
    }
}
```

`fold` has **ordered folding** semantics and only emits the result once accumulation completes (unless an error occurs). For simple integer summing, `mapToInt(...).sum()` or `reduce` is usually shorter and more appropriate. `fold` is useful when an intermediate pipeline step needs to emit a **different type** while continuing to process the result as a Stream.

### 3.4. `scan` — Running Total After Each Event

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class RunningTotals {
    public static void main(String[] args) {
        List<Integer> totals = Stream.of(2, 3, -1, 5)
                .gather(Gatherers.scan(() -> 0, Integer::sum))
                .toList();

        System.out.println(totals); // [2, 5, 4, 9]
    }
}
```

The initial value **`0` only initializes the state** and is not emitted as the first element. If the source has n elements, a successful `scan` emits n accumulated values. Use cases: balance after each transaction, inventory level per event, cumulative error count.

If the sum can exceed `Integer.MAX_VALUE`, replace `Integer` with `Long` or `BigInteger` according to precision requirements. The Gatherers API does not enforce overflow protection automatically.

### 3.5. `mapConcurrent` — Concurrent Mapping with Virtual Threads

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class ConcurrentLookups {
    static String simulateBlockingCall(int id) {
        try {
            Thread.sleep(100); // illustrates an I/O-waiting operation
            return "record-" + id;
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted", e);
        }
    }

    public static void main(String[] args) {
        List<String> records = Stream.of(1, 2, 3, 4, 5)
                .gather(Gatherers.mapConcurrent(3, ConcurrentLookups::simulateBlockingCall))
                .toList();

        System.out.println(records);
        // [record-1, record-2, record-3, record-4, record-5]
    }
}
```

`maxConcurrency=3` limits the number of concurrent `mapper` invocations within **that gatherer stage**; the API uses virtual threads and **preserves emission order according to an ordered source**. You do not need to call `parallel()` to enable concurrency in `mapConcurrent`. It suits tasks with **I/O wait times** (service calls, controlled queries); it does not automatically speed up CPU-bound computation.

Keep in mind:

- `maxConcurrency` must be **≥ 1**, just like `windowSize`; invalid values are rejected with `IllegalArgumentException`.
- Tasks may complete **out of order**, but results pushed downstream follow source order; an earlier slow task can delay output.
- When downstream stops or an error occurs, canceling running tasks is **best effort**. For HTTP/database calls, set **timeouts**, propagate cancellation signals where possible, and manage connection limits/rate limits separately.
- When `mapper` fails, the gatherer throws at the point where that result would be emitted, and remaining tasks are canceled on a best-effort basis; test your system's retry/exception policies.
- `mapper` may run concurrently: avoid unsynchronized shared mutable data; size limits to actual resources, and **do not equate virtual thread count with database connection count**.

[Consult the `Gatherers.mapConcurrent` Javadoc directly](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html) for guarantees on order preservation, concurrency scope, and task cancellation semantics.

## 4. Writing Your Own Gatherer: Four Functional Components

The `Gatherer<T,A,R>` type describes:

| Component | Responsibility | Can it be omitted? |
| --- | --- | --- |
| `initializer()` | Creates state `A` for an execution/partition | Can use default for stateless gatherers |
| `integrator()` | Receives input `T`, updates state, emits `R` via `downstream.push` | **Required** |
| `combiner()` | Merges states of partitions during parallel execution | Defaults to `defaultCombiner()` => **runs sequentially** |
| `finisher()` | Emits final results after the source ends | Not needed when no final processing is required |

The factories `Gatherer.ofSequential(...)` and `Gatherer.of(...)` build gatherers without manually implementing the interface. `ofSequential` is the right choice for state that strictly depends on order. `of` is for stateless, parallelizable transformations; true parallel stateful execution requires providing a **valid combiner** and verifying associative semantics.

### 4.1. Custom Example: Dropping **Consecutive** Duplicate Records

`Stream.distinct()` deduplicates across the **entire** stream, whereas log/event requirements sometimes only drop records identical to the **immediately preceding** one: `A,A,B,A,A,C` → `A,B,A,C`.

```java
import java.util.List;
import java.util.Objects;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class AdjacentDistinct {
    static <T> Gatherer<T, ?, T> distinctAdjacent() {
        class State {
            boolean hasPrevious;
            T previous;
        }

        return Gatherer.<T, State, T>ofSequential(
                State::new,
                (state, element, downstream) -> {
                    if (!state.hasPrevious || !Objects.equals(state.previous, element)) {
                        state.hasPrevious = true;
                        state.previous = element;
                        return downstream.push(element);
                    }
                    return true;
                });
    }

    public static void main(String[] args) {
        List<String> result = Stream.of("A", "A", "B", "A", "A", "C")
                .gather(distinctAdjacent())
                .toList();

        System.out.println(result); // [A, B, A, C]
    }
}
```

Explanation:

1. `State` tracks whether a previous element has been seen; `synchronized` is unnecessary because the gatherer is declared with `ofSequential`.
2. For an element different from the previous value, `downstream.push(element)` pushes the data to the next stage.
3. `push` returns `false` if downstream accepts no more results; the integrator forwards this value to allow **early termination**.
4. For an element dropped as a consecutive duplicate, the integrator returns `true` to keep reading the source.
5. State is created fresh per execution, without mutable `static` variables shared across streams.

**Pitfall:** `stream.parallel().gather(distinctAdjacent())` does not make this gatherer process in parallel, because the default combiner only permits sequential evaluation. Switching to `Gatherer.of(...)` and merging state arbitrarily would break “adjacent” semantics at partition boundaries. Only parallelize when you have a correct combining algorithm tested across multiple input splits.

### 4.2. Custom Example: Stopping Right After a Matching Element

`Stream.takeWhile(predicate)` **does not keep** the first element where the predicate is false. When business logic requires keeping the terminating marker element (for example, status `DONE`), a custom gatherer can stop **after emitting** that element:

```java
import java.util.List;
import java.util.function.Predicate;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

public class StopInclusive {
    static <T> Gatherer<T, ?, T> untilInclusive(Predicate<? super T> stop) {
        return Gatherer.ofSequential((unused, element, downstream) ->
                downstream.push(element) && !stop.test(element));
    }

    public static void main(String[] args) {
        List<String> result = Stream.of("QUEUED", "RUNNING", "DONE", "IGNORED")
                .gather(untilInclusive("DONE"::equals))
                .toList();

        System.out.println(result); // [QUEUED, RUNNING, DONE]
    }
}
```

This method stores no private state, so it uses the stateless overload of `ofSequential`. After emitting the terminating element, the integrator returns `false`, causing the pipeline to stop requesting further elements. **Note:** data sources with prefetching or upstream side effects may still have done partial work; short-circuiting does not mean rolling back all prior operations.

### 4.3. Composing Multiple Gatherers with `andThen`

```java
import java.util.List;
import java.util.stream.Gatherer;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class CompositeGatherers {
    public static void main(String[] args) {
        Gatherer<Integer, ?, List<Integer>> pairWindows = Gatherers.windowFixed(2);
        Gatherer<List<Integer>, ?, Integer> pairSums =
                Gatherer.ofSequential((unused, pair, downstream) ->
                        downstream.push(pair.stream()
                                .mapToInt(Integer::intValue).sum()));

        var pairsThenSums = pairWindows.andThen(pairSums);

        System.out.println(Stream.of(1, 2, 3, 4, 5)
                .gather(pairsThenSums)
                .toList());
        // [3, 7, 5]
    }
}
```

When two gatherers are composed with `andThen`, they create a new gatherer taking the input type of the first step and producing the output type of the second step. You can also write two consecutive `gather` calls; the JVM **may** optimize/fuse them depending on the implementation, though you should not write tests relying on internal optimization details.

For readability, do not turn every `map` into a Gatherer: in typical production code, the example above can be written more concisely as `.gather(Gatherers.windowFixed(2)).map(pair -> ...)`. `andThen` shines when **packaging reusable Gatherers**.

## 5. Parallelism Limits, Ordering, and Early Termination

**A gatherer does not automatically run in parallel just because upstream has `parallel()`.** By the `Gatherer` contract, when the combiner is `defaultCombiner()`, the gather operation is only evaluated sequentially. To support stateful parallelism correctly, state must be isolated across partitions and `combiner` must merge states deterministically; do not access state already handed to the combiner/finisher as active working state.

```mermaid
flowchart TD
    A["Read transformation requirement"] --> B{"Is there a suitable built-in Gatherer?"}
    B -- "Yes" --> C["Use window / fold / scan / mapConcurrent"]
    B -- "No" --> D{"Need state or short-circuit?"}
    D -- "No" --> E["Prefer map / filter / flatMap"]
    D -- "Yes" --> F["Create Gatherer.ofSequential"]
    F --> G{"Genuine need for parallelism?"}
    G -- "No" --> H["Keep sequential, verify correctness"]
    G -- "Yes" --> I["Design proper initializer + combiner"]
    I --> J["Verify partitioning, ordering, and performance"]
```

Common error-prone scenarios:

- **Computations depending on encounter order:** `scan` and adjacent deduplication require ordered state. Parallel evaluation does not guarantee faster execution and is sometimes forced to run sequentially.
- **Downstream stops accepting:** `downstream.push(...)` can return `false`; custom integrators should honor this signal and stop emitting results.
- **End-of-source finisher:** use only when the operation needs to emit results after input ends; there is no guarantee that finisher runs “exactly once for the whole pipeline” in every parallel implementation due to partitioning and optimizations.
- **Infinite sources:** `windowFixed`, `scan`, or custom gatherers can work on infinite sources if downstream provides a stopping condition. Conversely, `fold` waits for the source to end, making it unsuitable for unbounded input.
- **Memory:** `windowSliding(n)` retains window data and may allocate many lists; overly large n increases memory consumption. `mapConcurrent(n, ...)` keeps at most n mappers running, though output may have to wait for earlier results.
- **Exceptions:** Exceptions in mapper/integrator/finisher can terminate the pipeline; applications should clearly define retries, timeouts, resource cleanup, and test failure paths.

### Contracts to Uphold When Writing Custom Gatherers

- Each `initializer` call must return an independent state; never share mutable state outside the pipeline.
- `integrator` should avoid mutating the upstream collection and must not retain a reference to `downstream` after the invocation returns.
- Behavior must remain consistent if the gatherer is invoked repeatedly on different streams.
- Do not assume callback invocation order, partition count, or execution timing before a terminal operator.
- With `mapConcurrent`, concurrency happens **inside the gatherer**, which does not mean upstream/downstream stages run in parallel.

Authoritative sources: [`Gatherer` Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.html) and [`Stream.gather` Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Stream.html).

## 6. Compiling, Building, and Running on Java 24 and Later

### Running Examples with `javac`, No Preview Needed

Example using `FixedWindows.java` created above:

```text
java -version
javac -version

javac --release 24 FixedWindows.java
java FixedWindows
```

Output: `[[1, 2, 3], [4, 5, 6], [7, 8]]`.

`--release 24` can only be used with a compiler that understands release 24. If you are using a JDK 21 `javac`, `Gatherer`/`Stream.gather` will not exist and you cannot specify `--release 24`. If using **JDK 25 LTS** or newer, you can still compile with `--release 24` to target Java 24 APIs/class files; test on the target runtime.

**Do not add `--enable-preview` just to use JEP 485 on JDK 24+.** Preview flags are only needed for **other features** not yet standardized in that release. On JDK 22/23, preview Stream Gatherers differed in release status and required preview flags; do not use old preview bytecode as a runtime library for new production workloads.

### Gradle

Choose an appropriate JDK for the toolchain and configure compatibility to match your target:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25) // JDK 25 LTS
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(24) // Minimum API and bytecode for Gatherers
}
```

For applications actually running on JDK 25 LTS, you can use `options.release.set(25)` according to the project's compatibility policy. The example above illustrates **compiling with a supported JDK while targeting the Java 24 API**; there is no `--enable-preview` because JEP 485 is standard.

If running the **Gradle daemon on Java 24**, you need a compatible Gradle version: the [Gradle Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html) notes that running Gradle on Java 24 is supported starting from **8.14**. An older Gradle wrapper may run on another JDK while using toolchain 24 depending on version capabilities; always check `./gradlew -version` and `./gradlew -q javaToolchains` before drawing conclusions.

### Maven

For projects using JDK 25 as the compiler and targeting Java 24:

```xml
<properties>
    <maven.compiler.release>24</maven.compiler.release>
</properties>
```

Ensure `mvn -version` shows Maven running on an appropriate JDK, or use **Maven Toolchains** to select the compiler. `enablePreview` is not needed for JEP 485. During testing, configure the runtime JDK to match the target environment; if the project targets JDK 24 while production uses JDK 25+, run integration tests on at least one production-matching runtime.

### Class Files and Library Compatibility

`javac --release 24` generates class-file major version **68** when no other preview features are used. A Java 21 JVM (max major version 65) cannot load major 68 classes. Conversely, JDK 25+ understanding major 68 only confirms format compatibility; you must still verify APIs, providers, native dependencies, and runtime behavior.

If the **mandatory deployment target is Java 21**, you cannot call standard `Stream.gather` on Java 21 because this API was introduced in Java 24; refactor using Java 21-compatible Stream operations/data structures or upgrade the deployment JVM. Do not expect `--release 21` to call an API first introduced in 24.

## 7. Real-World Application Example: Windowed Event Processing and Result Verification

Suppose a monitoring service receives time-ordered temperature readings and needs the average of every **three consecutive samples** to detect overheating periods. The entire pipeline can remain lazy up to the terminal operator:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class TemperatureAlerts {
    public record Reading(int second, double celsius) {}
    public record WindowAlert(int endSecond, double average) {}

    public static void main(String[] args) {
        List<Reading> readings = List.of(
                new Reading(0, 28),
                new Reading(1, 34),
                new Reading(2, 38),
                new Reading(3, 40),
                new Reading(4, 31));

        List<WindowAlert> alerts = readings.stream()
                .gather(Gatherers.windowSliding(3))
                .filter(window -> window.size() == 3)
                .map(window -> {
                    double avg = window.stream()
                            .mapToDouble(Reading::celsius)
                            .average()
                            .orElseThrow();
                    int ending = window.getLast().second();
                    return new WindowAlert(ending, avg);
                })
                .filter(alert -> alert.average() >= 35.0)
                .toList();

        System.out.println(alerts);
        // [WindowAlert[endSecond=3, average=37.333333333333336],
        //  WindowAlert[endSecond=4, average=36.333333333333336]]
    }
}
```

The first window `[28,34,38]` averages 33.333… and is filtered out; the second window `[34,38,40]` averages 37.333…; the third `[38,40,31]` averages 36.333…. `windowSliding` builds the windows, `map` transforms them into DTOs, and `filter` keeps alerts meeting the threshold.

**Precondition of the example:** `readings` already has an encounter order matching time. If data arrives **out of order**, windows reflect the Stream source's order and do not automatically sort by timestamp; you must sort or define a late-event handling strategy before computing.

### Tests to Perform

| Test Group | Input | Expected |
| --- | --- | --- |
| Incomplete fixed batch | `[1,2,3,4,5]` with `windowFixed(3)` | `[[1,2,3],[4,5]]` |
| Sliding shorter than n | `[1,2]` with `windowSliding(3)` | `[[1,2]]`; after `filter(size==3)` gives `[]` |
| Empty sliding | Empty stream with `windowSliding(3)` | Emits no windows |
| Scan with negative numbers | `[2,3,-1,5]` | `[2,5,4,9]` |
| Adjacent deduplication | `A,A,B,A,A,C` | `A,B,A,C` |
| Short-circuit keeping marker | `QUEUED,RUNNING,DONE,IGNORED` | `QUEUED,RUNNING,DONE` |
| `mapConcurrent` | 5 inputs, concurrency 3, varying processing times | Results preserve encounter order; concurrent mappers never exceed limit |
| Infinite input data | `Stream.iterate(...)` with stopping gatherer or `limit` | Pipeline terminates, does not hang forever |
| Mapper failure | One mapper throws exception | Pipeline reports error; check timeouts, running tasks canceled on best-effort basis |

When using `mapConcurrent` for API calls, measure **throughput, tail latency, actual connection count, timeout errors, and head-of-line ordering delay**, then choose a suitable `maxConcurrency`. Do not assume higher is always better.

## 8. When to Choose Gatherers in a JDK-Upgrading Project?

| Requirement | Recommended Choice | Why |
| --- | --- | --- |
| Independent filtering or transformation | `filter`, `map` | Concise and already optimized |
| Reducing an entire stream to one result | `reduce` or `collect` | Direct terminal operation, easy to understand |
| Splitting Stream data into batches | `Gatherers.windowFixed` | Available since Java 24, keeps final partial batch |
| Element-count windows | `Gatherers.windowSliding` | Maintains sliding windows in encounter order |
| Running totals/metrics at each step | `Gatherers.scan` | Emits intermediate states |
| Order-dependent fold into one Stream element | `Gatherers.fold` | Can continue downstream in the pipeline |
| Bounded concurrent I/O calls preserving order | `Gatherers.mapConcurrent` | Bounded concurrency using virtual threads |
| Adjacent deduplication or stop after marker | Custom sequential gatherer | Full control over state and short-circuiting |
| Mandatory deployment on Java 21 | Code without `Gatherer` or upgrade runtime | Java 21 does not provide this API |
| Building new system in late 2026 | Still-supported JDK LTS (e.g., 25) with standard Gatherers | Avoids tying system lifecycle to non-LTS JDK 24 |

## 9. Common Pitfalls and Misconceptions

**“JEP 485 requires `--enable-preview`.”** False for **Java 24 and later**. That was a requirement of **JEP 461/473** in JDK 22/23. If a guide still mentions preview, verify against the official Java API Specification for your version.

**“`windowSliding(3)` always emits three-element lists.”** False when input has fewer than three elements: it emits **one short window** (if the source is non-empty). If only full three-element windows are valid, add `filter(window -> window.size() == 3)`.

**“`parallel().gather(...)` makes every gatherer faster.”** False: a gatherer without a parallelizable combiner is still evaluated sequentially. Benchmark on realistic workloads; ordered stages and new list allocations can increase memory usage.

**“`mapConcurrent` guarantees all I/O calls cancel immediately.”** False. Cancellation is **best effort** and does not replace timeouts, connection limits, retry policies, or idempotency handling.

**“With Gatherers, collectors should be abandoned.”** False. `Collector` excels at ending a pipeline with a `Map`, `List`, statistics, or single aggregate result; Gatherer solves **intermediate** transformation requirements.

**“`Gatherer` is a type of virtual thread.”** False. `Gatherer` is a Stream extension API; only specific operations such as `Gatherers.mapConcurrent` **use virtual threads**. This API is also not directly tied to AOT, Class-File API, or post-quantum cryptography algorithms. Those are **independent changes** in Java 24 with distinct support statuses.

## 10. Practical Usage Checklist

- [ ] Confirm Java runtime is **24 or later**, preferring a **still-maintained** branch in production.
- [ ] Confirm the API is **JEP 485 final**, and do not add preview flags for Gatherers.
- [ ] Choose a suitable built-in gatherer before writing a custom one.
- [ ] Verify semantics for final windows, empty streams, duplicate data, encounter order, and short-circuiting.
- [ ] For custom state, use `ofSequential` unless you have designed a valid combiner and tested partitioning.
- [ ] With `mapConcurrent`, set concurrency limits, timeouts, and check cancellation/error handling.
- [ ] Run unit/integration tests with edge cases on the JDK the application actually runs on.
- [ ] Measure performance on representative datasets; do not assume Gatherers always outperform existing Stream operations.
- [ ] If the application must run on Java 21, do not try to compile `Stream.gather` with `--release 21`; evaluate the cost of upgrading the runtime.

## Official Documentation and Version Verification

1. [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485) — final milestone in Java 24 and Stream API extension goals.
2. [JEP 461 — Stream Gatherers (Preview)](https://openjdk.org/jeps/461), [JEP 473 — Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473) — pre-Java 24 history, **do not treat as current API status**.
3. [Javadoc Java 24 — `Gatherer`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherer.html) — concepts, components, `ofSequential`/`of`, combiner, short-circuiting.
4. [Javadoc Java 24 — `Gatherers`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html) — five standard factories and windowing/concurrency behavior.
5. [Javadoc Java 24 — `Stream.gather`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Stream.html) — stateful intermediate operation, `Since: 24`.
6. [Javadoc Java 27 — `Gatherers`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html) — verifies the API still exists as of 11/2026.
7. [Oracle JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24all-relnotes.html) — confirms JEP 485 released in Java 24 and distinguishes preview/incubator JEPs.
8. [Oracle Core Libraries — Stream Gatherers](https://docs.oracle.com/en/java/javase/24/core/stream-gatherers.html) — additional article and examples; **the preview note on that page is inconsistent** with the final Java 24 API.
9. [Gradle Java Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html), [Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/) — build tools compatible with target versions.

> **Takeaway:** `JEP 485` makes `Stream.gather` and `Gatherers` a **standard API from Java 24 onward**, remaining usable on newer JDKs like 25/27 without a preview flag. Its lasting value is enabling stateful, windowed, and bounded-concurrent intermediate transformations; runtime compatibility and testing strategies must be decided based on the **actual deployment JDK**.
