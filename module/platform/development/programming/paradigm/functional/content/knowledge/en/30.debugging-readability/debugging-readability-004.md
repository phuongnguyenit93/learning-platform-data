# Limitations of `peek` and Diagnostic Side Effects

In the Java Stream API, code like `orders.stream().filter(...).map(...).toList()` is often easy to read because it expresses **data flowing through transformations** rather than listing mutation steps. However, when the output is wrong, developers often want to see intermediate values: which records were dropped, what `map` returned, and how many times an operation ran.

`Stream.peek` frequently shows up in this situation:

```java
List<String> normalized = names.stream()
    .peek(name -> System.out.println("input = " + name))
    .map(String::strip)
    .peek(name -> System.out.println("cleaned = " + name))
    .filter(name -> !name.isEmpty())
    .toList();
```

The idea of “peeking into a pipeline without altering values” is convenient, yet easily leads to a dangerous misconception: **`peek` is not a promise that the callback will run once for every element**. Streams are **lazy**, can **short-circuit**, have **stage-skipping optimizations** when terminal results do not depend on them, and can **execute in parallel**. If a `peek` callback writes audits, updates balances, sends messages, writes to a database, or maintains business counters, critical effects can be skipped or occur in unguaranteed order.

This lesson belongs to the **Debugging and Readability** chapter in the **FUNCTIONAL_PROGRAMMING** module. Its goal is to use `peek` as a **diagnostic observation aid**, understand **its limits**, and separate **mandatory side effects** from data transformations we want to keep pure, clear, and easy to test. Examples use **Java 17**. Listings with `main` and full declarations can run standalone; short snippets illustrating signatures or ideas belong inside an appropriate context.

## Learning Objectives

After this lesson, you will be able to:

1. Explain `peek` as an **intermediate operation** taking a `Consumer` and returning a Stream, not a terminal operation.
2. Distinguish **pipeline construction** from **element consumption**; understand why callbacks generally do not run without a terminal.
3. Identify cases where `peek` may **not run at all**, run for **fewer than all source elements**, or execute without stable ordering.
4. Explain why `count()` can read size directly from a sized source without calling `peek`.
5. Analyze `limit`, `findFirst`, `findAny`, `anyMatch`, and `takeWhile` through the lens of **short-circuiting**.
6. Evaluate side effects inside `peek` under **parallel streams**, shared mutable state, thread safety, interleaved logs, and the limits of `forEachOrdered`.
7. Distinguish **best-effort diagnostic logging** from **audits, metrics, events, or mandatory side effects**.
8. Replace `peek` with proper boundaries: **terminal `forEach`**, Collector aggregations, intermediate value snapshots, or I/O-layer instrumentation.
9. Write **pure** transformations over immutable data and confine side effects to an **imperative shell** with clear contracts.
10. Test pipelines without depending on `peek` invocation counts, while still verifying values, errors, ordering, and business execution counts when needed.
11. Use structured logging, correlation IDs, and log-level controls without leaking sensitive data into output.
12. Diagnose performance issues caused by `println`/logging inside pipelines without distorting what is being measured.

## 1. What Is `peek` Really?

Primary signature on object Streams:

```java
Stream<T> peek(Consumer<? super T> action);
```

Where:

- `Stream<T>` represents a consumable data pipeline.
- `Consumer<? super T>` accepts an element of type `T` and returns `void`.
- `peek` **returns a Stream** for further composition; it does not return a `List`, `Optional`, count, or final value.
- Regarding the **values** flowing through the pipeline, `peek` does not intentionally replace an element with a new one.
- The callback is called **if and when** the pipeline actually needs an element at that stage, according to whatever execution strategy the Stream chooses.

Java also provides `IntStream.peek(IntConsumer)`, `LongStream.peek(LongConsumer)`, and `DoubleStream.peek(DoubleConsumer)`; the same laziness, evaluation limits, and side-effect rules apply.

### 1.1. Distinguishing `map`, `filter`, and `peek`

| Operation | Callback | Effect on result | Primary purpose |
| --- | --- | --- | --- |
| `map(Function<T,R>)` | `T → R` | Transforms element into new type/value | Data transformation |
| `filter(Predicate<T>)` | `T → boolean` | Keeps only matching elements | Element selection |
| `peek(Consumer<T>)` | `T → void` | Not meant to alter stream elements | Diagnostic observation |
| `forEach(Consumer<T>)` | `T → void` | **Terminal**; consumes stream | Performing actions on elements |
| `collect(Collector)` | Collector with accumulator functions | **Terminal**; produces aggregated result | Collecting lists, Maps, statistics |

Syntactically, Java allows a lambda inside `peek` to mutate objects:

```java
// Anti-pattern: mutating elements inside an observation operation.
// orders.stream()
//     .peek(order -> order.setStatus("SENT"))
//     .toList();
```

Doing so means `peek` is no longer just “looking”. It **mutates external data**, making pipeline behavior depend on whether the runtime traverses that stage. If you need to update order statuses, organize an **explicit business step** with controlled errors, transactions, and execution guarantees.

### 1.2. `peek` was designed primarily to support debugging

```java
import java.util.List;

class PeekSimple {
    public static void main(String[] args) {
        List<Integer> result = List.of(1, 2, 3, 4).stream()
            .filter(x -> x % 2 == 0)
            .peek(x -> System.out.println("selected: " + x))
            .map(x -> x * 10)
            .toList();

        System.out.println(result); // [20, 40]
    }
}
```

In ordinary sequential pipeline execution, diagnostic messages can show values after `filter`. Still, **the business result is the list `[20,40]`**, not the number of printed log lines. Valid callers depend on the output and terminal contract, not on how many times `peek` prints.

## 2. A Stream Is a Lazy Computation Description, Not a Pre-Processed List

A Stream pipeline generally has three parts:

```text
             Source
       List / Array / I/O
                 |
                 v
     Intermediate operations
      filter -> map -> peek
                 |
                 v
      Terminal operation
      toList / count / reduce
                 |
                 v
         Result produced
```

Intermediate operations such as `map`, `filter`, `sorted`, `peek`, and `limit` typically only **build a pipeline description**, without executing transformations when called.

### 2.1. Without a terminal: do not expect callbacks to run

```java
import java.util.List;
import java.util.stream.Stream;

class NoTerminal {
    public static void main(String[] args) {
        Stream<Integer> pipeline = List.of(1, 2, 3).stream()
            .peek(x -> System.out.println("peek: " + x))
            .map(x -> x * 2);

        System.out.println("pipeline constructed");
        // No terminal operation yet: never rely on peek/map
        // to execute any business action.

        System.out.println(pipeline.toList()); // [2, 4, 6]
    }
}
```

Do not read code as “`peek` runs first, `map` runs next, and finally `toList`” at pipeline construction time. The **terminal operation** initiates consumption according to the execution plan.

### 2.2. A Stream is not a container you can re-traverse arbitrarily

```java
import java.util.List;
import java.util.stream.Stream;

class StreamSingleUse {
    public static void main(String[] args) {
        Stream<Integer> stream = List.of(1, 2, 3).stream();
        System.out.println(stream.count()); // 3

        // Cannot reuse the same stream after a terminal:
        // stream.toList(); // IllegalStateException when used.
    }
}
```

If you need to debug multiple passes, create a **new pipeline from a re-traversable source**, or materialize an intermediate snapshot when necessary and within memory budget. For one-shot I/O sources (cursors/files/networks), never assume you can re-read without side effects or extra cost.

### 2.3. Laziness also separates failure sites from pipeline construction sites

```java
import java.util.List;
import java.util.stream.Stream;

class LazyError {
    public static void main(String[] args) {
        Stream<Integer> numbers = List.of("10", "bad").stream()
            .map(Integer::parseInt);

        // Creating numbers does not parse immediately.
        // NumberFormatException appears when the terminal
        // actually traverses "bad":
        try {
            System.out.println(numbers.toList());
        } catch (NumberFormatException error) {
            System.out.println("Invalid input detected");
        }
    }
}
```

This impacts debugging: setting a breakpoint where `map` is **declared** is not when the callback runs; you must watch when the terminal consumes elements and passes them through the stage.

## 3. A Terminal Operation Is Necessary, Yet Does Not Guarantee Every `peek` Runs

A common misconception:

> “I already called `count()`, so `peek` is guaranteed to run once per element.”

Incorrect. The Stream API allows **omitting stages or callback invocations** if the runtime can prove skipping them does not alter the **terminal operation's result**. Side effects in `peek` will not be preserved when they are not part of the committed result.

### 3.1. `count()` on a sized source

```java
import java.util.List;

class CountMaySkipPeek {
    public static void main(String[] args) {
        long count = List.of("A", "B", "C").stream()
            .peek(value -> System.out.println("observed: " + value))
            .count();

        System.out.println("count = " + count); // 3
        // The observed: ... lines might NOT appear.
    }
}
```

With a `List` source of **known size**, `peek` does not change element count, so `count()` can deduce the answer from the size **without traversing each element**. This is not a JVM bug: it is a valid Stream optimization.

Crucially: **never assert that a given JVM version always skips or always runs `peek`**. The contract allows skipping callbacks when doing so leaves the result unchanged.

### 3.2. `map` is also not the place for mandatory effects

```java
import java.util.List;

class CountMaySkipMap {
    public static void main(String[] args) {
        long size = List.of("A", "B", "C").stream()
            .map(value -> {
                System.out.println("mapping: " + value);
                return value.toLowerCase();
            })
            .count();

        System.out.println(size); // 3
        // Mapping does not need to execute to know the count.
    }
}
```

Moving email sending or database writes into `map` instead of `peek` **does not solve the problem**. If the terminal only needs the count, mapping may not execute; mandatory side effects are still at risk of being skipped.

### 3.3. When size can no longer be deduced directly

```java
import java.util.List;

class FilterCount {
    public static void main(String[] args) {
        long count = List.of("A", "BB", "CCC").stream()
            .filter(value -> value.length() >= 2)
            .count();

        System.out.println(count); // 2
    }
}
```

Here, to know how many elements pass `filter`, the runtime normally needs to **evaluate the filter predicate on the data**. Even so, that still **creates no general guarantee** that an arbitrary `peek` placed before/after `filter` runs for every element; Streams retain optimization and short-circuit rights depending on terminal and source.

**Rule:** if an **accurate count is business data**, use `count()` or a Collector to produce the number; do not increment an `AtomicInteger` inside `peek` and read it as reliable data.

## 4. Short-Circuiting: Pipelines Can Stop Before Seeing the Whole Source

Some terminal operations need only **part of the data** to answer:

- `findFirst`: takes the first element in encounter order, if present.
- `findAny`: takes any matching element.
- `anyMatch`: needs only one element satisfying the predicate.
- `allMatch`: needs only one element failing the predicate.
- `noneMatch`: needs only one element satisfying the predicate.

Intermediate operations such as `limit` and `takeWhile` (on sources with encounter order) can also **reduce how many elements are consumed**.

### 4.1. `anyMatch` example

```java
import java.util.List;

class ShortCircuitMatch {
    public static void main(String[] args) {
        boolean found = List.of(1, 2, 3, 4, 5).stream()
            .peek(value -> System.out.println("seen = " + value))
            .anyMatch(value -> value >= 3);

        System.out.println(found); // true
        // No need to check 4 and 5 to determine true.
    }
}
```

In this sequential stream, the terminal has enough information upon seeing `3`; there is no business reason to keep traversing the entire source. Do not treat the count of `seen` lines as proof every record was processed.

### 4.2. `findFirst` needs only the first match

```java
import java.util.List;
import java.util.Optional;

class FindFirstExample {
    public static void main(String[] args) {
        Optional<String> first = List.of("A", "BB", "CCC").stream()
            .filter(s -> s.length() > 1)
            .peek(s -> System.out.println("candidate: " + s))
            .findFirst();

        System.out.println(first.orElse("none")); // BB
        // Finding the first match does not need to check CCC.
    }
}
```

With a parallel stream, the pipeline may start processing additional elements while determining the result, so **never rely on callback counts** to infer how many elements were “examined” in business terms.

### 4.3. `limit` does not mean “run earlier stages on the whole list”

```java
import java.util.List;

List<Integer> result = List.of(1, 2, 3, 4, 5).stream()
    .map(x -> x * 2)
    .limit(2)
    .toList();

System.out.println(result); // [2, 4]
```

There is no need to map all 5 elements to produce the first 2. A `peek` in the middle may observe only the elements the runtime actually needs. If `toList` is replaced with `count` on a sized source, the runtime might even deduce the count **without running transformations**.

### 4.4. `takeWhile` and `dropWhile` change the observation window

```java
import java.util.List;

List<Integer> prefix = List.of(1, 2, 3, 0, 4, 5)
    .stream()
    .takeWhile(x -> x > 0)
    .toList();

System.out.println(prefix); // [1, 2, 3]
```

For ordered sources, `takeWhile` takes the longest contiguous prefix matching the condition. A `peek` placed before versus after it observes different sets of elements. Debugging must **state clearly which stage is being observed afterward**, rather than just saying “logged the list”.

## 5. `peek` Before vs. After `filter` Have Different Diagnostic Meanings

```text
Source            [A, "", B, ""]
   |
   +-- peek BEFORE filter  --> sees elements consumed upstream
   |
   v
filter(nonBlank)
   |
   +-- peek AFTER filter   --> sees remaining elements consumed downstream
   |
   v
toList()          [A, B]
```

If your goal is **finding which input values were filtered out**, a `peek` after `filter` cannot show dropped elements; it only sees elements that passed. Yet placing a `peek` before `filter` does not turn it into a guaranteed full audit either when terminals can short-circuit or skip traversal.

### 5.1. Observing both sides to understand the pipeline

```java
import java.util.List;

class BeforeAfterFilter {
    public static void main(String[] args) {
        List<String> result = List.of("An", "", "Bình", " ")
            .stream()
            .peek(x -> System.out.println("raw: [" + x + "]"))
            .map(String::strip)
            .filter(x -> !x.isEmpty())
            .peek(x -> System.out.println("kept: [" + x + "]"))
            .toList();

        System.out.println(result); // [An, Bình]
    }
}
```

In a sequential debugging session, these log lines are very helpful for seeing where data gets dropped. Still, tests must assert **`result`**, not assume there are always four “raw” lines and two “kept” lines under every valid optimization.

### 5.2. To count dropped elements, produce diagnostic statistics data

Instead of:

```java
// Do not use counters inside peek as mandatory metrics:
// AtomicInteger dropped = new AtomicInteger();
// source.stream()
//     .peek(x -> { if (!valid(x)) dropped.incrementAndGet(); })
//     .filter(this::valid)
//     .toList();
```

design an **aggregated result** containing `kept` and `dropped` via a controlled loop or Collector. Concrete examples appear in sections 15 and 16.

## 6. `peek` Ordering Does Not Equal Output Ordering

A pipeline may preserve encounter order in its **result**, yet diagnostic callbacks have no such guarantee regarding **timing, execution order, or thread**, especially under parallel execution.

### 6.1. `sorted` shifts the observation point

```java
import java.util.List;

class SortObservation {
    public static void main(String[] args) {
        List<Integer> sorted = List.of(4, 1, 3, 2).stream()
            .peek(x -> System.out.println("before sort: " + x))
            .sorted()
            .peek(x -> System.out.println("after sort: " + x))
            .toList();

        System.out.println(sorted); // [1, 2, 3, 4]
    }
}
```

Data-wise, the first `peek` observes elements before `sorted` establishes the new order, while the second `peek` sits on the stream of sorted elements. To check **input values against final output**, explicit snapshots are often easier to read than piecing together interleaved logs:

```java
List<Integer> input = List.of(4, 1, 3, 2);
List<Integer> result = input.stream().sorted().toList();

System.out.println("input:  " + input);
System.out.println("sorted: " + result);
```

Both lists are kept clearly at the boundary so readers know **exactly which data they are comparing**. In return, materializing intermediate snapshots increases memory; add them only when needed for diagnosis or business requirements.

### 6.2. `forEachOrdered` guarantees terminal action ordering by encounter order

```java
import java.util.List;

class OrderedTerminal {
    public static void main(String[] args) {
        List.of(1, 2, 3, 4)
            .parallelStream()
            .map(x -> x * 10)
            .forEachOrdered(System.out::println);
        // 10, 20, 30, 40 in encounter order.
    }
}
```

`forEachOrdered` is a **terminal operation** with an ordering contract if the Stream has encounter order. In a parallel stream, actions are coordinated to follow encounter order, yet they **do not necessarily run on one fixed thread**.

Crucially: `forEachOrdered` at the end **does not make earlier `peek` callbacks log in guaranteed order**. When a sequence of business events must occur in order, place the action at a **step with an ordering contract** and account for retries and failures.

### 6.3. `unordered()` changes ordering optimization permissions

```java
import java.util.List;

List<Integer> result = List.of(3, 1, 2)
    .parallelStream()
    .unordered()
    .map(x -> x * 2)
    .toList();
```

`unordered()` allows the pipeline to drop the source's encounter-order constraint where applicable. If downstream does not require order, this can speed up certain parallel operations; however, if the domain requires ordered results, **never add `unordered()` just to go faster**. A debugger seeing values printed in a different order is not by itself proof of a bug—check the **ordering contract of source and terminal**.

## 7. Parallel Streams Make `peek` Hard to Use for Sequencing

`parallelStream()` or `stream().parallel()` allows elements to be processed by multiple workers, depending on source, size, terminal, resources, and execution policy. It **does not mean each element gets its own thread**.

```java
import java.util.List;

class ParallelPeek {
    public static void main(String[] args) {
        List<Integer> result = List.of(1, 2, 3, 4, 5, 6)
            .parallelStream()
            .peek(x -> System.out.println(
                Thread.currentThread().getName() + " saw " + x
            ))
            .map(x -> x * x)
            .toList();

        System.out.println(result); // [1, 4, 9, 16, 25, 36]
    }
}
```

The output list preserves encounter order, yet the order of `saw` lines **must not be read as source order**. Callbacks can execute on different threads and interleave. When debugging, thread names only describe one **specific run**, not a permanent contract.

### 7.1. Shared `ArrayList` in `peek` is an anti-pattern

```java
import java.util.ArrayList;
import java.util.List;

class UnsafeParallelPeek {
    public static void main(String[] args) {
        List<Integer> observed = new ArrayList<>();

        List<Integer> result = List.of(1, 2, 3, 4)
            .parallelStream()
            .peek(observed::add) // Not safe for concurrent writers.
            .map(x -> x * 2)
            .toList();

        System.out.println(result);
        // observed has no guarantee of right count or order.
    }
}
```

`ArrayList` is not designed for concurrent unsynchronized `add` calls from multiple threads. Even if small runs **appear to work**, that proves no safety. Swapping in a thread-safe collection **only fixes the write race**, without restoring any guarantee on how many times `peek` is called.

### 7.2. `AtomicInteger` does not turn `peek` counts into business counts

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

class AtomicCounterObservation {
    public static void main(String[] args) {
        AtomicInteger observed = new AtomicInteger();

        long count = List.of(1, 2, 3, 4).parallelStream()
            .peek(x -> observed.incrementAndGet())
            .count();

        System.out.println(count); // 4
        System.out.println(observed.get());
        // No contract guarantees observed == 4.
    }
}
```

`AtomicInteger` prevents **lost increments due to races** when the callback runs, yet does not force the Stream to run the callback. If `count` can deduce the element count directly, `observed` may remain untouched. **Synchronizing state and guaranteeing side-effect execution are two different issues.**

### 7.3. Parallelism plus short-circuiting makes “counting callbacks” even harder

`parallelStream().anyMatch(...)` may start evaluating multiple elements before one worker finds a match. Other callbacks may be in flight or unstarted when the answer is settled. Never use log counts from one run to deduce:

- How many elements **semantically had to be evaluated**.
- First/second ordering of a business event.
- Which effects are guaranteed to run exactly once.
- Concurrency and memory visibility of shared data.

If you need those guarantees, define measurements or actions **at the layer that actually owns the work** with an appropriate concurrency model.

## 8. Stateful Lambdas and Aliasing Defeat Clear Diagnosis

In Java, a lambda can capture an *effectively final* reference, yet the object behind that reference may still be mutable.

```java
import java.util.ArrayList;
import java.util.List;

class CapturedMutable {
    public static void main(String[] args) {
        List<Integer> state = new ArrayList<>();

        List<Integer> values = List.of(1, 2, 3).stream()
            .peek(state::add)
            .toList();

        System.out.println(values);
        System.out.println(state);
    }
}
```

This example intentionally uses observable mutable state. Although it behaves as expected in one run, it **couples diagnostic outcomes to Stream evaluation scheduling**. Switching the terminal from `toList` to `count` or adding short-circuiting can alter `state` updates; switching to parallel risks races.

### 8.1. Do not use `peek` to mutate elements in place

```java
import java.util.List;

final class MutableUser {
    private boolean active;

    void setActive(boolean active) {
        this.active = active;
    }

    boolean isActive() {
        return active;
    }
}

// Anti-pattern if every User must be guaranteed activated:
// List<MutableUser> users = ...;
// long size = users.stream()
//     .peek(u -> u.setActive(true))
//     .count();
```

`count()` can be deduced from size without calling `peek`, so **there is no guarantee any user gets updated**. If updating is mandatory, implement it as an **explicit side-effect step** with clear results/errors, or better yet, build **new immutable user states** when the domain allows instead of mutating objects in place.

### 8.2. Replace mutable domain objects with new values

```java
import java.util.List;

record User(String id, boolean active) {}

class ImmutableUsers {
    public static void main(String[] args) {
        List<User> updated = List.of(
            new User("u1", false),
            new User("u2", false)
        ).stream()
            .map(user -> new User(user.id(), true))
            .toList();

        System.out.println(updated);
        // [User[id=u1, active=true], User[id=u2, active=true]]
    }
}
```

Here `map` describes transforming a **value** into a new record. When the terminal truly requires the resulting list, values are produced per contract. It updates no database records: if DB persistence is required, that is a **separate effect** performed at the orchestration layer.

### 8.3. Observation callbacks can mutate data without replacing Stream elements

`peek` takes `Consumer<T>` returning `void`, so it cannot swap the **element reference** in the stream for another value; however, the callback can still mutate **the object's internal state**, modify static fields, write files, or perform I/O. Thus, saying “`peek` does not transform data” is only true regarding **pipeline shape**, not a runtime guarantee of callback purity.

## 9. Diagnostic Side Effects Differ from Business Side Effects

Not all side effects are bad. Real applications need logs, metrics, tracing, audits, emails, payments, and database writes. What matters is the **purpose and contract** of the side effect.

| Purpose | Can `peek` be used? | Why? |
| --- | --- | --- |
| Printing a few values while hunting a local bug | **Maybe**, as a temporary observation tool | Printed lines are not guaranteed output |
| Watching a pipeline in a test environment | Maybe, if missing/extra observations & overhead are acceptable | Do not treat as sole source of truth |
| Counting processed records accurately | **Should not** | Callback can be skipped via optimization/short-circuiting |
| Writing mandatory audit per transaction | **No** | Needs execution, error, retry, and idempotency contracts |
| Sending business emails or messages | **No** | Cannot rely on `peek` to guarantee side effects |
| Logging requests at service boundaries | **Do at service/adapter** | That layer owns events, outcomes, and errors |
| Counting elements matching a condition | **Use `count`/Collector** | The count is computed data |
| Emitting events after commit | **At transaction/outbox layer** | Needs atomicity and failure handling |

### 9.1. Diagnostic logs are “best-effort”, not audits

**Diagnostic logs** help operators understand what happened during **an observed run**. They can be sampled, disabled by level, rate-limited, or dropped when the logging system fails. That is usually acceptable for debug logs.

**Audit records** can be a business or legal obligation requiring reliable data, event IDs, durability, access control, and retry rules. Never turn a debug `peek` into an audit mechanism just because it takes fewer lines.

### 9.2. “Logged” does not mean “business processing succeeded”

```java
// Anti-pattern:
// orderStream
//     .peek(order -> logger.info("Processed " + order.id()))
//     .map(this::charge)
//     .toList();
```

Logging “Processed” **before `charge`** does not prove payment succeeded. If `charge` throws, that log line becomes misleading. Record events at **boundaries holding actual success/failure status**: e.g., after charging succeeds or through a proper event/transaction system.

### 9.3. Do not swap `peek` for `map` and call it guaranteed

```java
// Still wrong when the side effect is mandatory:
// stream.map(item -> {
//     audit.send(item); // Hidden effect inside mapper.
//     return transform(item);
// }).count();
```

If terminal `count()` can be deduced from size without calling the mapper, `audit.send` is still not guaranteed. The fix is **changing the orchestration model**, not renaming the operation.

## 10. `println` and Logger Costs Can Mask Performance Bugs

`System.out.println` is an **I/O operation** with synchronization and output-writing costs. Called for every element in a large pipeline, it can:

- Add far more latency than the calculation itself.
- Cause multiple workers to contend on the same output stream.
- Shift execution timing, scheduling, and race conditions.
- Allocate many temporary strings, increasing allocation/GC pressure.
- Leak personal data, tokens, or sensitive info when printing whole objects.
- Flood logs, hiding real events.

### 10.1. Do not measure throughput with `peek(System.out::println)` and blame Stream

```java
import java.util.stream.IntStream;

// Benchmark anti-pattern if measuring map cost:
// long total = IntStream.range(0, 1_000_000)
//     .peek(System.out::println)
//     .map(x -> x * 2)
//     .asLongStream()
//     .sum();
```

This mixes **computation cost** with **printing 1 million lines**, besides `peek` having no universal invocation count guarantee. To benchmark algorithms, compare versions with **the same inputs and contracts**, keep logging out of measured code when possible, use JMH, and measure allocation/GC too.

### 10.2. Levels and lazy messages

With `java.util.logging.Logger`, use a `Supplier` to avoid constructing strings when a log level is disabled:

```java
import java.util.logging.Level;
import java.util.logging.Logger;

class LoggingExample {
    private static final Logger LOG =
        Logger.getLogger(LoggingExample.class.getName());

    static void reportResult(String requestId, int count) {
        LOG.log(
            Level.FINE,
            () -> "request=" + requestId + " count=" + count
        );
    }
}
```

Lazy message construction is a **logging optimization**; it does not make `peek` more reliable. Putting `LOG.log(...)` inside `peek` still depends on the callback running. Modern production logging also requires sampling, rate limiting, structured fields, and access control.

### 10.3. Prefer logging minimal, non-sensitive data

Instead of logging full `User` objects, card numbers, credentials, or request bodies, log fields with clear diagnostic value: **correlation/request ID**, normalized error codes, record counts, latency, schema version, stage, and sanitized info.

```text
Prefer: requestId=R-42 stage=parse outcome=FAILED error=INVALID_NUMBER
Avoid:  requestId=R-42 rawPayload=<all personal details>
```

In this document, `println` examples illustrate technical mechanics—**not production logging patterns**.

## 11. Exceptions in `peek` Callbacks Can Break the Pipeline

A diagnostic callback is still Java code. It can throw a `RuntimeException`; when it does, the terminal operation can fail even though data and business transformations were valid.

```java
import java.util.List;

class PeekFailure {
    public static void main(String[] args) {
        try {
            List<Integer> data = List.of(1, 2, 3).stream()
                .peek(x -> {
                    if (x == 2) {
                        throw new IllegalStateException(
                            "debug callback failed"
                        );
                    }
                })
                .map(x -> x * 10)
                .toList();

            System.out.println(data);
        } catch (IllegalStateException error) {
            System.out.println(error.getMessage());
            // debug callback failed
        }
    }
}
```

In a sequential stream where `toList` needs all values, the callback reaches `2` and throws. Because a Stream is one pipeline, the debugging bug **interferes with the business data path**.

### 11.1. In parallel pipelines, effects may have happened elsewhere

If a `peek` callback throws in a parallel pipeline, other tasks may have partially executed; do not assume side effects were rolled back. Diagnostic logs may already be written before failure is reported, and log appearance order does not necessarily reflect business causality.

### 11.2. Do not “fix” by catching all logging errors

```java
// Anti-pattern:
// .peek(x -> {
//     try {
//         sendAudit(x);
//     } catch (Exception ignored) {
//         // Audit data lost, yet outcome is still reported as success.
//     }
// })
```

If the side effect is purely **optional diagnostic logging**, logging errors can be isolated/bounded per policy. If it is a **mandatory audit**, swallowing errors fakes a success state. Design an independent event-recording mechanism with durability, idempotency, failure, and retry contracts rather than hiding errors inside `peek`.

### 11.3. Do not use log errors to validate business data

When invalid elements must fail, place validation inside a **transformation with an explicit result/error contract**, e.g.:

```java
static int parsePositive(String input) {
    int value = Integer.parseInt(input);
    if (value <= 0) {
        throw new IllegalArgumentException(
            "Expected positive integer"
        );
    }
    return value;
}
```

Then:

```java
List<Integer> values = raw.stream()
    .map(MyParser::parsePositive)
    .toList();
```

In this snippet, `raw` and `MyParser` are application variables/classes. Here validation errors are **part of `map`'s semantics when results are requested**, not diagnostic side effects placed in `peek`.

## 12. `forEach` and `forEachOrdered`: When Action Is the Terminal Goal

When the program's intent is **performing an action on elements** rather than producing a result list, a terminal operation expresses that intent more directly than `peek`:

```java
import java.util.List;

class ForEachAction {
    public static void main(String[] args) {
        List<String> events = List.of("A", "B", "C");

        // Terminal action: consumes the Stream.
        events.stream().forEach(
            event -> System.out.println("event=" + event)
        );
    }
}
```

`forEach` is a terminal operation executing an action on consumed Stream elements. Unlike `peek(...).count()`, the action here is **the terminal's purpose**, not an effect skippable while computing something else.

### 12.1. Limits still remain

Never leap from “`forEach` expresses action intent” to “exactly once under all circumstances”:

- If the callback throws midway, remaining elements may go unprocessed.
- If the program crashes after writing to DB but before replying, callers may retry and duplicate effects.
- `parallelStream().forEach(...)` does not guarantee encounter order and may invoke the action concurrently.
- I/O systems fail independently; `forEach` does not provide transactions, retries, or idempotency.

For audits or payments, you need **application- and storage-layer contracts**; `forEach` is merely a clearer way to express action iteration within a scope.

### 12.2. Need ordering? Use `forEachOrdered` on ordered sources

```java
import java.util.List;

List<String> events = List.of("start", "validate", "finish");
events.parallelStream().forEachOrdered(
    event -> System.out.println(event)
);
// start, validate, finish in encounter order.
```

If order matters, you must also consider the **order of external effects**. Two HTTP calls dispatched in order are not guaranteed to commit in order at the destination if processed asynchronously; the Stream API does not create distributed transactions.

### 12.3. If you want a result, use a result-producing terminal

```java
import java.util.List;

List<String> names = List.of("  An ", " Bình ");
List<String> normalized = names.stream()
    .map(String::strip)
    .toList();
```

When the goal is building a new list, `toList` reflects that intent. Avoid writing:

```java
// Anti-pattern: using forEach just to secretly build an external mutable result.
// List<String> result = new ArrayList<>();
// names.stream().forEach(name -> result.add(name.strip()));
```

Especially with parallel Streams, such a shared accumulator may not be thread-safe. Using `map(...).toList()` or a proper `collect(...)` keeps structure and outputs clear.

## 13. To Reliably Inspect Intermediate Values, Create Materialized Boundaries

When suspecting a bug in filtering or conversion, the easiest way to reason is often splitting the pipeline into **named intermediate results**:

```java
import java.util.List;

class NamedSnapshots {
    public static void main(String[] args) {
        List<String> input = List.of("  An ", " ", "  Bình");

        List<String> cleaned = input.stream()
            .map(String::strip)
            .toList();

        System.out.println("cleaned = " + cleaned);

        List<String> nonBlank = cleaned.stream()
            .filter(text -> !text.isEmpty())
            .toList();

        System.out.println("nonBlank = " + nonBlank);
    }
}
```

Unlike guessing from `peek` line order:

- `cleaned` is an **already-materialized result**, not waiting on another terminal.
- `nonBlank` is the result of filtering `cleaned`.
- You can set breakpoints, check `equals`, and assert invariants at each step.
- Knowing the list contents does not depend on whether logs executed.

**Trade-off:** each snapshot uses extra memory and adds another traversal pass. In production on large datasets, remove unneeded diagnostic snapshots or compute aggregated stats in a single pass. During bug investigation, however, **clarity and reproducibility** usually outweigh avoiding a few allocations prematurely.

### 13.1. A collection snapshot does not imply deep immutability

`Stream.toList()` returns a list **unmodifiable via its List API**, yet if elements are mutable objects, another alias can still mutate an element inside. When debugging to prove state did not change, snapshot **meaningful field values** too—for example by mapping to immutable records rather than keeping mutable references.

### 13.2. When I/O sources can only be read once

Not every Stream can be re-traversed by calling `stream()` on a List. For instance, `Files.lines` reads lazily using a file handle; a database cursor may permit only a single pass. Materializing a snapshot chooses to **hold data in RAM** so it can be re-inspected; for huge files, enforce element limits, clearly marked sampling, or compact statistics.

## 14. Debugging at Business Boundaries: Log a Named Outcome

Instead of logging every item inside a pure core function, you can:

1. Have the core accept immutable data and return a result under a clear contract.
2. At the orchestrator, log an event **before and after the call** with request ID, counts, timing, and success/failure status.
3. When needed, include non-sensitive summary statistics at the boundary.

```java
import java.util.List;
import java.util.Objects;
import java.util.logging.Level;
import java.util.logging.Logger;

record NormalizationResult(List<String> values, int dropped) {
    NormalizationResult {
        values = List.copyOf(values);
        if (dropped < 0) {
            throw new IllegalArgumentException("Negative drop count");
        }
    }
}

final class NameNormalizer {
    static NormalizationResult normalize(List<String> names) {
        Objects.requireNonNull(names, "names");

        List<String> cleaned = names.stream()
            .map(s -> Objects.requireNonNull(s, "name").strip())
            .toList();

        List<String> retained = cleaned.stream()
            .filter(s -> !s.isEmpty())
            .toList();

        return new NormalizationResult(
            retained,
            Math.subtractExact(cleaned.size(), retained.size())
        );
    }
}

final class NormalizationService {
    private static final Logger LOG =
        Logger.getLogger(NormalizationService.class.getName());

    NormalizationResult execute(
        String requestId,
        List<String> names
    ) {
        Objects.requireNonNull(requestId, "requestId");
        NormalizationResult result = NameNormalizer.normalize(names);

        LOG.log(
            Level.FINE,
            () -> "requestId=" + requestId
                + " retained=" + result.values().size()
                + " dropped=" + result.dropped()
        );
        return result;
    }
}
```

This snippet does not use `peek` to count. `dropped` is derived from **two materialized Stream results**; the boundary log runs **after the core completes normally**. If the core fails due to a `null` element, the service propagates the error instead of emitting a misleading “retained=...” log as if it had succeeded.

**Note:** this is an easy-to-read example, not allocation-optimal for huge data. Section 16 uses a single pass with local accumulators and a **data result carrying diagnostics**.

### 14.1. Observing errors at the right layer

```java
// Idea at application boundary:
// try {
//     Result result = core.calculate(input);
//     logSuccess(requestId, result.summary());
//     return result;
// } catch (KnownDomainException error) {
//     logFailure(requestId, error.code());
//     throw error;
// }
```

This is a **sketch**, without defining application types. The application layer knows the final outcome, so logging `SUCCESS` or `FAILED` is far more reliable than an arbitrary `peek` mid-pipeline. Never log sensitive payloads or swallow errors just to emit a “clean” message.

### 14.2. Metrics must define clear measurement units

“Number of records processed” can mean multiple things:

- Records **read from source**.
- Records **valid after validation**.
- Records **persisted successfully**.
- Requests **completed after retries**.

A `peek` before `filter` and a `peek` after `filter` look at **different stages**. If a dashboard needs a trustworthy metric, define **which state transition increments it** and measure right at that boundary.

## 15. Using Collectors for Exact Statistics Instead of `peek`

When you want to know how many elements satisfy a condition, a Collector can **return statistics as data**.

### 15.1. `partitioningBy` with `counting`

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

class CountPartition {
    public static void main(String[] args) {
        List<String> names = List.of("An", "", "Bình", " ");

        Map<Boolean, Long> countByValidity = names.stream()
            .collect(Collectors.partitioningBy(
                s -> !s.isBlank(),
                Collectors.counting()
            ));

        System.out.println(countByValidity.get(true));  // 2
        System.out.println(countByValidity.get(false)); // 2
    }
}
```

Here the **result of the computation** is a Map containing counts for both groups. The terminal operation must evaluate the predicate to build the accurate Map, rather than “hoping `peek` updates a counter”.

`true` is defined here as `!s.isBlank()`; if business rules differ, change the predicate and tests. On `null`, `isBlank` throws; do not assume `null` means an empty string unless specified by contract.

### 15.2. `teeing`: single pass for both results and count

Java 12+ offers `Collectors.teeing` to apply **two downstream collectors** to one stream and merge both results:

```java
import java.util.List;
import java.util.stream.Collectors;

record CollectedNames(List<String> values, long count) {
    CollectedNames {
        values = List.copyOf(values);
    }
}

class TeeExample {
    public static void main(String[] args) {
        CollectedNames output = List.of("An", "", "Bình")
            .stream()
            .filter(s -> !s.isEmpty())
            .collect(Collectors.teeing(
                Collectors.toList(),
                Collectors.counting(),
                CollectedNames::new
            ));

        System.out.println(output.values()); // [An, Bình]
        System.out.println(output.count());  // 2
    }
}
```

`teeing` turns **post-filter values and count** into two outputs computed under Collector contracts. `List.copyOf` in the record makes an unmodifiable list; the example assumes no `null` elements (since `List.copyOf` rejects nulls).

If you also need to count **elements rejected by `filter`**, a Collector placed **after `filter`** cannot see them. Collect statistics **before filtering** or use a fold/collector returning both buckets in one pass.

### 15.3. Collectors do not fix unlawful reduction rules

A `Collector` has a supplier, accumulator, combiner, and finisher. In parallel streams, the implementation may create **multiple independent containers** and combine them; the accumulator and combiner must obey Collector laws. Never capture a shared mutable Map outside a Collector and pretend it is a safe merge.

If a business task fails midway, a Collector may have built a **partial internal buffer**. Never publish that buffer as a successful result; handle errors and publish snapshots only at valid boundaries.

## 16. Single Pass with Mutable Local Accumulator and Immutable Result

When you need accepted elements, rejected elements, and rejection reasons, a local loop is often **easier to read and clearer in contract** than stacking `peek` calls and counters.

### 16.1. Standalone Java 17 example

Create `NameDiagnostics.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class NameDiagnostics {
    private NameDiagnostics() {}

    record Rejection(int index, String reason) {
        Rejection {
            if (index < 0) {
                throw new IllegalArgumentException("Negative index");
            }
            Objects.requireNonNull(reason, "reason");
        }
    }

    record Batch(
        List<String> accepted,
        List<Rejection> rejected
    ) {
        Batch {
            accepted = List.copyOf(accepted);
            rejected = List.copyOf(rejected);
        }

        int total() {
            return Math.addExact(accepted.size(), rejected.size());
        }
    }

    static Batch process(List<String> input) {
        Objects.requireNonNull(input, "input");

        List<String> accepted = new ArrayList<>();
        List<Rejection> rejected = new ArrayList<>();

        for (int i = 0; i < input.size(); i++) {
            String value = input.get(i);

            if (value == null) {
                rejected.add(new Rejection(i, "MISSING_NAME"));
                continue;
            }

            String cleaned = value.strip();
            if (cleaned.isEmpty()) {
                rejected.add(new Rejection(i, "BLANK_NAME"));
                continue;
            }

            accepted.add(cleaned);
        }

        return new Batch(accepted, rejected);
    }

    public static void main(String[] args) {
        List<String> input = new ArrayList<>();
        input.add(" An ");
        input.add("");
        input.add(null);
        input.add(" Bình ");

        Batch result = process(input);

        System.out.println(result.accepted()); // [An, Bình]
        System.out.println(result.rejected());
        // [Rejection[index=1, reason=BLANK_NAME],
        //  Rejection[index=2, reason=MISSING_NAME]]
        System.out.println(result.total()); // 4

        input.set(0, "Changed");
        if (!result.accepted().equals(List.of("An", "Bình"))) {
            throw new AssertionError("Snapshot unexpectedly changed");
        }

        System.out.println("PASS");
    }
}
```

**Significance:**

1. Every input element is examined **once** during a normal call.
2. `accepted` and `rejected` are mutable yet **owned exclusively by `process`**.
3. `Batch` freezes both lists with `List.copyOf`; their elements are `String` or records with immutable components.
4. `Rejection` records **input position and reason code**, instead of hard-to-correlate log lines.
5. No `peek` and no file/network/console side effects inside `process`.
6. Callers can **test the returned data directly**, without capturing stdout.

This is a simple `List` example; when processing massive files, holding **every rejected item** in RAM may not be feasible. In that case, specify error-list caps, sampling, chunked outputs, or a separate error stream in the contract. Resource optimization must never turn “fully processed” into “silently dropped elements”.

### 16.2. Local mutation does not automatically make a function impure

A major reason pure functions are favored in FP is **zero externally observable mutation**. `process` can use `ArrayList.add` internally and still behave purely with respect to its inputs provided:

- Inputs are not mutated concurrently while being read.
- Local buffers do not escape scope before freezing.
- No global state, network, or clock is read or written.
- Return values contain no mutable aliases outsiders can alter.

This balances **ease of reasoning** with **allocation cost and performance**, without forcing list copying on every loop iteration.

### 16.3. If you only need a count, do not store lists

```java
import java.util.List;

static long countValid(List<String> input) {
    return input.stream()
        .filter(s -> s != null && !s.isBlank())
        .count();
}
```

This function returns **the count of elements matching the predicate**. It provides neither the accepted list nor rejection reasons; when that matches the requirement, it is concise and easy to test. Do not add item-by-item tracking permanently just because you were debugging.

## 17. A “tap” Helper Still Has the Same Limits as `peek`

Sometimes teams write a helper to inject a `Consumer` into a pipeline:

```java
import java.util.function.Consumer;
import java.util.function.UnaryOperator;

static <T> UnaryOperator<T> tap(Consumer<? super T> observer) {
    return value -> {
        observer.accept(value);
        return value;
    };
}
```

Used with `map`:

```java
List<Integer> result = numbers.stream()
    .map(tap(System.out::println))
    .map(x -> x * 2)
    .toList();
```

It looks like an identity transformation, yet **the side effect still sits inside an intermediate `map`**. With a terminal like `count` deducible from size, the callback can be skipped. A prettier helper name does not change Stream execution contracts.

If a team provides a “tap” helper for **best-effort** debugging, document clearly that it:

- May not execute for elements not needed by the terminal.
- Does not guarantee invocation counts across pipelines.
- Must not be used for audits, database writes, or mandatory metrics.
- Requires extra care with parallel Streams or shared sources.

A **diagnostic convenience** helper must never be marketed as making arbitrary side effects safe.

## 18. Testing Pipelines: Assert Data, Not `peek` Invocation Counts

A proper test for a pure function compares **inputs, outputs, and invariants**, such as:

```java
import java.util.List;

class NormalizeTest {
    static List<String> normalize(List<String> input) {
        return input.stream()
            .map(String::strip)
            .filter(s -> !s.isEmpty())
            .toList();
    }

    public static void main(String[] args) {
        List<String> source = List.of(" An ", "", " Bình ");
        List<String> actual = normalize(source);

        if (!actual.equals(List.of("An", "Bình"))) {
            throw new AssertionError("Wrong normalization");
        }
        if (!source.equals(List.of(" An ", "", " Bình "))) {
            throw new AssertionError("Input mutated");
        }
    }
}
```

This test does not care which thread ran the mapper or how many log lines were emitted. It checks **the contracted result** and input immutability.

### 18.1. Do not write tests depending on `count()` optimization

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

class BadTestIdea {
    public static void main(String[] args) {
        AtomicInteger seen = new AtomicInteger();

        long size = List.of(1, 2, 3).stream()
            .peek(x -> seen.incrementAndGet())
            .count();

        if (size != 3) {
            throw new AssertionError("Wrong count");
        }

        // DO NOT assert seen.get() == 3:
        // peek invocation count is not part of count()'s contract.
    }
}
```

If a test **needs to prove a mandatory action was invoked**, move that action out of `peek` to a dedicated API/function with an explicit contract and verify it with a spy or fake.

### 18.2. For diagnostic counts, use an explicit result type

```java
import java.util.List;

NameDiagnostics.Batch actual = NameDiagnostics.process(
    List.of(" An ", " ", "Bình")
);

if (!actual.accepted().equals(List.of("An", "Bình"))) {
    throw new AssertionError("Wrong accepted list");
}
if (actual.rejected().size() != 1 ||
    actual.rejected().get(0).index() != 1 ||
    !actual.rejected().get(0).reason().equals("BLANK_NAME")) {
    throw new AssertionError("Wrong diagnostics");
}
```

In this snippet, `NameDiagnostics` is the class from section 16 placed in an accessible package/test file. The `Batch` result holds diagnostics under its **output contract**, independent of whether a terminal optimizes callbacks away.

### 18.3. Checking the total-element conservation property

For `NameDiagnostics.process`, assuming no error and stable input:

\[
|\mathrm{accepted}| + |\mathrm{rejected}| = |\mathrm{input}|.
\]

This is a **testable invariant**: every input element lands in exactly one of the two buckets. If a branch accidentally skips an element, a property test will catch it.

### 18.4. Testing concurrency without relying on `Thread.sleep`

When logic runs in parallel, test:

- Resulting list values and order match the contract.
- No shared mutable state is updated outside contract.
- Immutable data is safely published when read across threads.
- Worker failures are not turned into fake empty results.
- Where actions must be guaranteed, spies at **effect boundaries** verify invocation counts per policy.

A test using `Thread.sleep(50)` and asserting a counter can flake on CI under scheduler jitter and does not prove absence of races. Prefer futures/latches or test-controlled executors, and separate **dependency correctness tests** from **parallel performance benchmarks**.

## 19. Debugging Pipelines with I/O Sources: Closing Resources Is Still Mandatory

With a file-reading Stream:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

final class LogFileReader {
    static List<String> firstErrors(Path path)
        throws IOException {
        try (Stream<String> lines = Files.lines(path)) {
            return lines
                .filter(line -> line.startsWith("ERROR"))
                .limit(10)
                .toList();
        }
    }
}
```

`Files.lines` returns a Stream holding an open resource. `try-with-resources` closes it on scope exit, even when the pipeline stops early via `limit` or throws. `Stream.toList` creates output independent of keeping the I/O Stream open; since `String` is immutable, the output forms a clean value-level snapshot.

### 19.1. Do not assume terminals automatically close resource-backed Streams

```java
// Anti-pattern with Files.lines when forgetting to close:
// Stream<String> lines = Files.lines(path);
// List<String> first = lines.limit(10).toList();
// // No try-with-resources / close.
```

Stream terminal operations **do not guarantee calling `close()` on an arbitrary `BaseStream`**. For streams holding external resources, callers should use `try-with-resources` or clear ownership management.

### 19.2. `onClose` does not mean “every element was processed”

```java
import java.util.List;
import java.util.stream.Stream;

class OnCloseExample {
    public static void main(String[] args) {
        try (Stream<Integer> stream =
                 List.of(1, 2, 3).stream()
                     .onClose(() ->
                         System.out.println("stream closed")
                     )) {
            System.out.println(stream.findFirst().orElse(-1)); // 1
        }
        // onClose runs when try-with-resources closes the stream.
    }
}
```

`onClose` registers a **close handler**, not a per-element processing callback. It helps clean up or observe Stream lifecycle **when `close` is actually invoked**, but does not replace `peek` and does not prove all elements were visited. If the Stream is never closed, do not expect the handler to run just because the terminal returned.

### 19.3. Infinite sources require explicit bounds

```java
import java.util.List;
import java.util.stream.Stream;

List<Integer> firstFive = Stream.iterate(1, x -> x + 1)
    .limit(5)
    .toList();

System.out.println(firstFive); // [1, 2, 3, 4, 5]
```

With potentially infinite sources, terminals like `toList` **cannot finish** without a limit or early-termination mechanism. Adding `peek` to print every element risks infinite logging. The design must specify termination, record limits, backpressure, and cleanup.

## 20. Observability in Async/Parallel: Request IDs and Context Do Not Follow Every Thread Automatically

In larger applications, a pipeline may execute across multiple threads or Executors. Logging only thread names lets lines from concurrent requests interleave:

```text
worker-1 processed A
worker-2 processed X
worker-1 processed B
worker-2 processed Y
```

You cannot tell which request A or B belongs to without a **correlation ID** or explicit context. With `CompletableFuture`, parallel streams, and executors, never assume a `ThreadLocal` on the request-creating thread **propagates automatically** to every worker. Propagation depends on the framework and how Executors are wired.

### 20.1. Put identifiers inside diagnostic data

```java
import java.util.List;

record TaggedValue(String requestId, int index, int value) {}

class ContextData {
    static List<TaggedValue> tag(
        String requestId,
        List<Integer> source
    ) {
        return java.util.stream.IntStream
            .range(0, source.size())
            .mapToObj(i -> new TaggedValue(
                requestId, i, source.get(i)
            ))
            .toList();
    }
}
```

`TaggedValue` carries **request ID and index** as data, so interpreting results does not rely on hidden thread state. If logs must be emitted in index order, **collect the records and sort by index at an appropriate boundary** rather than relying on `peek`'s print order.

### 20.2. Log per request at the layer owning the pipeline

```java
// Sketch inside a service:
// List<Result> results = core.transform(taggedInputs);
// logger.info("requestId={} stage={} resultCount={}",
//             requestId, "transform", results.size());
```

This sketch uses placeholder syntax from a logging framework; **it is not `java.util.logging.Logger` syntax** and must match your project's library. The service layer can log `resultCount` once computation completes, instead of relying on whichever thread invoked `peek`.

### 20.3. Diagnostics need enough detail without exposing sensitive content

A structured line like:

```text
requestId=R-42 stage=normalize inputCount=120 accepted=117 rejected=3
```

is usually far more helpful than printing all 120 payloads. If a failing item must be looked up, record an **error code + allowed index/key**, never dumping passwords, tokens, health data, or unnecessary user details.

## 21. Choosing the Right Debug Tool for the Question Under Investigation

| Question | Appropriate tool | Misleading inference to avoid |
| --- | --- | --- |
| What is the value after a `map`? | Temporary `peek`, breakpoint, intermediate snapshot | `peek` does not promise printing every element |
| Why was an element dropped? | Named predicate, classification result with reason | `peek` after `filter` cannot see dropped items |
| How many valid values exist? | `filter(...).count()` or statistical Collector | Never read counts from `AtomicInteger` in `peek` |
| Is output order right? | Assert `List.equals`, indexed snapshot | Never infer order from parallel worker logs |
| At which stage did failure occur? | Small named functions, contextual exceptions, breakpoints | Do not catch all errors and return empty |
| How many API calls occurred? | Spy/metric at the I/O adapter | `peek` count does not equal I/O count |
| Did DB save or message send succeed? | Confirm at boundary/transaction/outbox | A `peek` log saying “processed” is insufficient |
| Is a file/connection leaking? | `try-with-resources`, profiler/resource metrics | Stream terminals do not auto-close |
| Why is the pipeline slow? | Profiler, JMH, summary logs, tracing | Per-element `println` can shift the bottleneck |
| Is there a parallel race? | Ownership design, deterministic tests, load tools | One clean log run does not prove race freedom |
| Need to reproduce bad data? | Immutable snapshot/seed, sanitization | Never print entire sensitive payloads |

### 21.1. A five-step debugging workflow

1. **State the symptom in terms of data:** e.g., “output is missing SKU A” or “valid record count is lower than expected”.
2. **Verify the contract:** ordering, record count, errors, `null`, and source state.
3. **Split the pipeline into named stages** or place temporary `peek` checkpoints at explicit spots to isolate the faulty stage.
4. **Turn observations into assertions/tests**: which output is wrong, what minimal input reproduces it, which property broke?
5. **Remove temporary logs/breakpoints**; if ongoing visibility is needed, add boundary instrumentation with clear contracts, sampling, and security controls.

### 21.2. When to keep `peek` in production code?

There can be pipelines where a `peek` performing **best-effort observation non-essential to correctness** is kept for diagnostic support. Conditions to uphold:

- Performs no mandatory business effects.
- When skipped, business outcomes and state remain completely valid.
- Callback is stateless or thread-safe for how it is used.
- Logging cost is bounded and controlled by level/sampling.
- No sensitive data enters logs.
- `peek` invocation count is never used as a metric for decisions.

Even then, for critical operational instrumentation, **stage-level metrics or application boundary logging** are usually much clearer.

## 22. Java 17 Case Study: Diagnosing Data Imports Without Relying on `peek`

A system receives transaction lines formatted as `id=amountCents`. Requirements:

1. Valid lines have a non-blank ID and a non-negative `long` cents value.
2. Invalid lines must carry a **reason code and input index**; never put raw payloads into logs.
3. **No line may be lost**: every input belongs to either accepted or rejected.
4. Preserve **order of appearance** within each group.
5. Return a **publicly immutable value** result.
6. The data-processing layer sends no emails/logs/network calls; the outer layer may log **one summary** after processing succeeds.

A wrong approach is updating an error counter inside `peek` and ending with `count()`:

```java
// Anti-pattern: never use peek invocation count for error stats.
// AtomicInteger invalid = new AtomicInteger();
// long inputCount = lines.stream()
//     .peek(line -> {
//         if (!valid(line)) invalid.incrementAndGet();
//     })
//     .count();
```

When the source is a sized `List` and `peek` does not alter cardinality, `count()` **may skip traversal**. `invalid` cannot be trusted for business decisions.

### 22.1. Designing a function returning a structured result

Create `ImportDiagnosticsDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.logging.Level;
import java.util.logging.Logger;

public final class ImportDiagnosticsDemo {

    record Accepted(String id, long cents) {
        Accepted {
            Objects.requireNonNull(id, "id");
            if (id.isBlank() || cents < 0) {
                throw new IllegalArgumentException(
                    "Invalid accepted row"
                );
            }
        }
    }

    record Rejected(int index, String reason) {
        Rejected {
            if (index < 0) {
                throw new IllegalArgumentException(
                    "Negative index"
                );
            }
            Objects.requireNonNull(reason, "reason");
        }
    }

    record Batch(
        List<Accepted> accepted,
        List<Rejected> rejected
    ) {
        Batch {
            accepted = List.copyOf(accepted);
            rejected = List.copyOf(rejected);
        }

        int totalCount() {
            return Math.addExact(
                accepted.size(), rejected.size()
            );
        }
    }

    static Batch parse(List<String> source) {
        Objects.requireNonNull(source, "source");

        List<Accepted> accepted = new ArrayList<>();
        List<Rejected> rejected = new ArrayList<>();

        for (int index = 0; index < source.size(); index++) {
            String line = source.get(index);

            if (line == null) {
                rejected.add(
                    new Rejected(index, "MISSING_LINE")
                );
                continue;
            }

            String[] pair = line.split("=", -1);
            if (pair.length != 2 ||
                pair[0].isBlank() ||
                pair[1].isBlank()) {
                rejected.add(
                    new Rejected(index, "BAD_FORMAT")
                );
                continue;
            }

            final long cents;
            try {
                cents = Long.parseLong(pair[1].strip());
            } catch (NumberFormatException parseError) {
                rejected.add(
                    new Rejected(index, "INVALID_AMOUNT")
                );
                continue;
            }

            if (cents < 0) {
                rejected.add(
                    new Rejected(index, "NEGATIVE_AMOUNT")
                );
                continue;
            }

            accepted.add(
                new Accepted(pair[0].strip(), cents)
            );
        }

        return new Batch(accepted, rejected);
    }

    private static final Logger LOG =
        Logger.getLogger(ImportDiagnosticsDemo.class.getName());

    static Batch execute(
        String requestId,
        List<String> source
    ) {
        Objects.requireNonNull(requestId, "requestId");

        Batch batch = parse(source);
        LOG.log(
            Level.INFO,
            () -> "requestId=" + requestId
                + " inputCount=" + batch.totalCount()
                + " accepted=" + batch.accepted().size()
                + " rejected=" + batch.rejected().size()
        );
        return batch;
    }

    public static void main(String[] args) {
        List<String> input = new ArrayList<>();
        input.add("ORDER-1=1500");
        input.add("bad-line");
        input.add(null);
        input.add("ORDER-2=250");
        input.add("ORDER-3=-1");
        input.add("ORDER-4=abc");

        Batch batch = execute("REQ-42", input);

        if (batch.totalCount() != input.size()) {
            throw new AssertionError(
                "Every source row must be classified"
            );
        }

        if (batch.accepted().size() != 2 ||
            batch.rejected().size() != 4) {
            throw new AssertionError("Wrong classification");
        }

        System.out.println(batch.accepted());
        // [Accepted[id=ORDER-1, cents=1500],
        //  Accepted[id=ORDER-2, cents=250]]

        System.out.println(batch.rejected());
        // [Rejected[index=1, reason=BAD_FORMAT],
        //  Rejected[index=2, reason=MISSING_LINE],
        //  Rejected[index=4, reason=NEGATIVE_AMOUNT],
        //  Rejected[index=5, reason=INVALID_AMOUNT]]
    }
}
```

### 22.2. Why is this more reliable than `peek`?

| Property | Side effects in `peek` | `Batch` with diagnostic data |
| --- | --- | --- |
| Error count | Depends on whether callback ran | `rejected.size()` is a concrete result |
| Knowing which row failed | Must grep potentially missing/interleaved logs | `Rejected(index,reason)` preserves index & code |
| Testability | Likely requires capturing stdout/counters | Compares records & invariants directly |
| No payload leaks | Easy to print raw lines accidentally | Report exposes only index/error code |
| Parallel order | Logs can interleave | Current version intentionally loops sequentially, preserving order |
| Immutable output | Not guaranteed by `peek` | `Batch` copies both lists |
| Logic vs. I/O | Mixed inside callback | `parse` handles data; `execute` logs at boundary |

`parse` uses **local** mutable `ArrayList`s without mutating input or logging, and returns a record holding snapshots. This combines **pure-function thinking** with efficient result construction in Java.

### 22.3. Disclosed boundaries and limitations

- `String.split` and `Long.parseLong` carry CPU/allocation costs; this illustrates diagnostic contracts, not the fastest possible parser.
- Values like `" ORDER-1 =1500 "` might need stricter ID trimming rules; currently `pair[0].isBlank()` and `Accepted` validate IDs, without canonicalizing identifiers beyond stripping on output.
- Duplicate IDs **remain preserved with their occurrences**; the example does not define duplicates as errors.
- `Batch` keeps all accepted/rejected items in RAM. For multi-million-line files, apply memory bounds, streaming, or chunked I/O with managed error reports.
- `execute` logging a summary **does not mean** “all transactions were saved to the database”: no write step exists here.
- If the input `List` is mutated by another thread during iteration, the app needs an explicit snapshot/ownership mechanism; `parse` cannot conjure an atomic snapshot from a concurrently mutating list.

### 22.4. Extending when real auditing is required

If after parsing a service must **save each `Accepted` to a database** and record successful audits, organize the steps explicitly:

```text
Input
  |
  v
Parse -> Batch(accepted, rejected)      [pure core]
  |
  v
Validate policy / decide next step      [application]
  |
  v
Commit accepted rows                    [database / I/O]
  |
  v
Record audit outcome                    [transaction/outbox]
  |
  v
Respond with confirmed state            [API boundary]
```

In a real model, transactions and outboxes must be designed around infrastructure, retries, and idempotency; `peek(audit::send)` can never achieve exactly-once semantics. On DB write errors, the system must return failure or partial status per contract—never treat an “accepted” log line from parsing as proof of persistence.

## 23. Table of Misconceptions vs. Facts

| Misconception | Accurate understanding |
| --- | --- |
| “`peek` is a terminal operation.” | It is an **intermediate operation** returning a Stream. |
| “Adding `peek` traverses the Stream immediately.” | Intermediate operations are generally lazy; a terminal consumes them. |
| “Calling a terminal guarantees `peek` runs for every item.” | Streams may skip callbacks that do not affect the terminal result. |
| “`count()` must visit every element.” | For sized sources and cardinality-preserving pipelines, `count` can use size directly. |
| “`map` always runs, so putting audits in `map` beats `peek`.” | `map` is also intermediate and can be skipped when mapped values aren't needed. |
| “`peek` always runs once per source element.” | Short-circuiting, optimizations, and parallelism break that assumption. |
| “`peek` after `filter` shows dropped elements too.” | It sits downstream of `filter` and never sees dropped elements. |
| “`peek` before `filter` counts the full input.” | Terminals can short-circuit or skip traversal. |
| “Adding `limit` only changes output count.” | It can reduce how many elements earlier stages evaluate. |
| “`findAny` and `findFirst` are identical.” | `findAny` does not promise the first element in encounter order. |
| “`peek` has no side effects since it returns the same Stream.” | Consumers can do I/O or mutate state/objects; only pipeline shape stays unchanged. |
| “`final` makes closures immutable.” | A `final` reference can still point to a mutable object. |
| “`AtomicInteger` in `peek` gives exact metrics.” | Atomicity only protects increments that run; it does not force callbacks to run. |
| “Parallel Streams always log in input order.” | Callbacks may run across multiple threads and interleave logs. |
| “`forEachOrdered` makes all earlier `peek`s run in order.” | It enforces encounter order on the terminal action, not intermediate callbacks. |
| “`forEach` guarantees exactly-once transactions.” | It expresses terminal iteration, not crash, retry, or I/O failure recovery. |
| “Replacing `peek` with `map(tap(...))` fixes it.” | The side effect still lives inside an intermediate operation. |
| “`peek(System.out::println)` measures performance accurately.” | Per-element logging can dominate runtime and alter scheduling. |
| “Adding logging cannot fail the program.” | Logging callbacks can throw exceptions and fail the terminal. |
| “Logging ‘processed’ means DB committed.” | Logs do not verify commit state or idempotency. |
| “Capturing stdout is the best way to test Streams.” | Test values and contracts; stdout is only a temporary observation aid. |
| “One parallel test without races proves thread safety.” | Races depend on scheduling; design ownership/thread safety and test properly. |
| “`onClose` runs right after any terminal finishes.” | `onClose` runs only when the Stream is explicitly closed. |
| “Terminal `toList` closes all file Streams automatically.” | Use `try-with-resources` or ownership-based closing. |
| “Logging thread names suffices to trace requests.” | Use request/correlation IDs or explicit context; threads are reused. |
| “Disabling the log level makes `peek` pure.” | The callback remains a potential side effect, not a semantic guarantee. |
| “Having typed data in `Batch` requires Streams.” | Local loops can be clearer and enforce contracts better. |
| “Eliminating all local mutability is required for FP.” | Local mutation that never escapes scope can coexist with pure observable behavior. |
| “When debugging, log entire payloads.” | Prefer error codes, indices, request IDs, and sanitized data to avoid secret leaks. |
| “Log snapshots are free.” | Materialization, string building, and memory retention all cost resources. |

## 24. Worked Practice Exercises

### Exercise 1 — Classify `peek`

```java
Stream<String> pipeline = names.stream()
    .peek(System.out::println)
    .map(String::strip);
```

**Question:** Is `peek` intermediate or terminal? When creating `pipeline`, does it force printing all of `names`?

**Answer:** `peek` is an **intermediate operation** taking a `Consumer` and returning a Stream. Constructing the pipeline does not consume data; without a terminal, do not count on it printing anything. All examples using `names` assume a List variable already in scope.

### Exercise 2 — Why might `peek` print nothing?

```java
long n = List.of("A", "B", "C").stream()
    .peek(System.out::println)
    .count();
```

**Question:** What is `n`? Is printing A, B, C guaranteed?

**Answer:** `n == 3`, yet **printing is not guaranteed**. With a sized source and a pipeline containing only cardinality-preserving `peek`, `count()` can deduce the count without traversing elements.

### Exercise 3 — Count elements actually matching a condition

Input `["An", "", "Bình", " "]`. Count non-blank strings without using a counter in `peek`.

**Answer:**

```java
long valid = List.of("An", "", "Bình", " ")
    .stream()
    .filter(s -> !s.isBlank())
    .count();

System.out.println(valid); // 2
```

`count()`'s result is data produced per the filter contract, not an observer side effect.

### Exercise 4 — Short-circuiting with `anyMatch`

```java
boolean found = List.of(1, 2, 3, 4).stream()
    .peek(x -> System.out.println(x))
    .anyMatch(x -> x >= 2);
```

**Question:** Does it need to visit `3` and `4` to know the answer?

**Answer:** No. On a sequential Stream, encountering `2` suffices to prove `anyMatch` is true; the runtime can stop early. Never treat `peek` logs as proof the entire list was processed.

### Exercise 5 — `peek` before or after `filter`?

To see which values **remain after `filter`** during a debugging session, where should `peek` go?

**Answer:** Place it right **after `filter`** and before the terminal being used to observe elements surviving that stage. To find dropped elements, compare inputs with outputs or design a reason-bearing classification result. Even `peek` before `filter` **does not make logs a complete statistic** across all terminals.

### Exercise 6 — Does `AtomicInteger` solve everything?

```java
AtomicInteger count = new AtomicInteger();
long result = List.of(10, 20, 30).stream()
    .peek(x -> count.incrementAndGet())
    .count();
```

**Question:** Why should you not assert `count.get() == result`?

**Answer:** `AtomicInteger` prevents lost updates when callbacks run, yet the Stream can skip `peek` to compute `count` from source size. `result == 3` is the reliable terminal result.

### Exercise 7 — Shared mutable list with parallel stream

```java
List<Integer> seen = new ArrayList<>();

List<Integer> result = List.of(1, 2, 3).parallelStream()
    .peek(seen::add)
    .map(x -> x * 2)
    .toList();
```

**Question:** What are the two independent problems?

**Answer:** (1) `ArrayList` is not thread-safe when multiple callbacks add concurrently; (2) `peek` is not guaranteed to run in every scenario even if `ArrayList` is swapped for a thread-safe structure. If you need `[2,4,6]`, just use `map(...).toList()`; if you need stats, compute them via a Collector or a contracted pass.

### Exercise 8 — Does `forEachOrdered` fix `peek`?

```java
List.of(1, 2, 3).parallelStream()
    .peek(x -> log(x))
    .forEachOrdered(x -> save(x));
```

**Question:** Can you assume `log(1)`, `log(2)`, `log(3)` always occur in that exact order?

**Answer:** No. `forEachOrdered` enforces encounter order on the **terminal action** when the source has encounter order. It makes no ordering guarantee for earlier `peek` callbacks. `log` and `save` are hypothetical application functions; real persistence also needs I/O, retry, and idempotency policies.

### Exercise 9 — When action is the goal

A program needs to call `notifyUser` for each selected user. Should it write `stream.peek(this::notifyUser).count()`?

**Answer:** No. Actions belong in a **step with an explicit execution contract**, such as terminal `forEach` with proper error handling or an orchestration layer managing transactions/message publishers. `forEach` still **does not guarantee exactly-once across crashes/retries**; use idempotency/outbox/transactions as required.

### Exercise 10 — Side effects inside `map`

```java
long count = orders.stream()
    .map(order -> {
        sendAudit(order);
        return order.total();
    })
    .count();
```

**Question:** Does moving from `peek` to `map` guarantee auditing?

**Answer:** No. `map` is an intermediate operation; if `count` can determine element count without mapped values, the callback can be skipped. Audits require a dedicated effect path with clear contracts. `orders`, `sendAudit`, and `total` are domain placeholders in the snippet, not a standalone file.

### Exercise 11 — Logging failure

```java
List<Integer> result = List.of(1, 2, 3).stream()
    .peek(x -> {
        if (x == 2) {
            throw new IllegalStateException("log failed");
        }
    })
    .toList();
```

**Question:** Is the result guaranteed to still be `[1,2,3]`?

**Answer:** No. When the terminal traverses `2` and the callback throws, the pipeline can fail. Diagnostics in `peek` can break the success path. Never assume “just logging” cannot fail your code.

### Exercise 12 — Counting two groups with a Collector

Given `List<String> names`, return two counts: blank and non-blank, without updating counters in `peek`.

**Answer:**

```java
Map<Boolean, Long> counts = names.stream()
    .collect(Collectors.partitioningBy(
        s -> !s.isBlank(),
        Collectors.counting()
    ));

long nonBlank = counts.get(true);
long blank = counts.get(false);
```

If data can contain `null`, add a null classification policy or reject null inputs rather than letting `isBlank` throw unexpectedly or swallowing errors. The snippet assumes non-null names.

### Exercise 13 — What is `teeing` for?

You want to return both the post-filter `List<String>` and the count of **remaining** elements in a single collection pass. Which API should you use?

**Answer:** `Collectors.teeing(Collectors.toList(), Collectors.counting(), merger)` after `filter`. With two downstream collectors, one pass yields both list and count, and the merger builds a record holding both. To count **dropped elements**, a collector after `filter` cannot see them; classify upstream of `filter`.

### Exercise 14 — Metric measurement units

A dashboard shows `processed=100`, yet it is unclear whether that is records read, valid records, or DB-persisted records. What is the issue?

**Answer:** The metric lacks a **semantic definition**. One number could represent three different stages. Place metrics at corresponding boundaries—e.g., `input_count`, `validated_count`, `persisted_count`—based on real success states rather than `peek` line counts.

### Exercise 15 — Designing diagnostic invariants

For `NameDiagnostics.process` receiving `["An", "", "Bình"]`, state the invariants to verify.

**Answer:** `accepted.size() + rejected.size() == input.size()`; `accepted` holds `["An","Bình"]` in order; `rejected` has one entry with `index=1` and `reason=BLANK_NAME`; input is unmutated; output Lists are unmodifiable. These are diagnostic data **returned under contract**.

### Exercise 16 — I/O sources and short-circuiting

Does `Files.lines(path).filter(...).limit(10).toList()` close the file automatically after reading 10 lines?

**Answer:** Do not rely on the terminal to close the Stream. Use:

```java
try (Stream<String> lines = Files.lines(path)) {
    return lines.filter(...).limit(10).toList();
}
```

This is a **contextual sketch**: replace predicate `...` with a concrete lambda. `try-with-resources` closes upon exiting scope, even if the terminal stops early or throws.

### Exercise 17 — Does `onClose` run right after `count()`?

```java
Stream<String> stream = Stream.of("A", "B")
    .onClose(() -> System.out.println("closed"));

long n = stream.count();
```

**Question:** Is printing “closed” guaranteed?

**Answer:** No. `onClose` handlers run when the Stream is **closed**; terminal `count()` does not promise calling `close()`. Use explicit `try-with-resources`/`close` whenever a Stream holds resources.

### Exercise 18 — Request-scoped logs in parallel pipelines

Logs show only `Thread.currentThread().getName()` while the system serves multiple requests on one executor. Why is reproducing a bug hard?

**Answer:** Workers are shared across requests and logs interleave; thread names do not identify transactions. Include request/correlation IDs and specific stages, propagate context safely when using `ThreadLocal`, and avoid logging sensitive data. For business ordering, rely on contracted indices/event sequences rather than log line order.

### Exercise 19 — Is `peek` a good tool for benchmarking?

```java
long sum = IntStream.range(0, 1_000_000)
    .peek(System.out::println)
    .asLongStream()
    .sum();
```

**Answer:** No. Printing every element dominates runtime, creates contention, and alters execution scheduling. To benchmark addition, keep logging out of measured code, use JMH or a suitable profiler, and never extrapolate speed from a single run.

### Exercise 20 — Choosing an import error-handling strategy

An import file has 1,000 lines, 20 of which are malformed. The business needs an error list with indices so users can fix them; the program currently calls `peek(System.out::println)` on bad lines and drops them.

**Answer:** Create a **structured result type** (e.g., `Batch(accepted,rejected)`), retain `Rejected(index,reason)`, and assert `accepted.size()+rejected.size()==input.size()`. Logging is only a **diagnostic aid**, not a user-facing error API. With sensitive data, never dump raw lines into logs.

### Exercise 21 — Equivalence assumptions when going parallel

`stream().filter(...).map(...).toList()` is changed to `parallelStream().filter(...).map(...).toList()`. All functions are pure and the input is an immutable `List`. Can you expect the same result list?

**Answer:** If functions are pure and total on valid inputs, with no shared mutable state, an encounter-ordered `List`, order-preserving intermediate ops, and `toList` collecting in encounter order, you can expect **the same list of values**. Never assume it is automatically faster or that `peek` logs keep order; execution differs in threads/scheduling and needs benchmarking. If map/reduce involves floating-point grouping, failures, or effects, analyze each case further.

### Exercise 22 — Diagnosis must not alter outcomes

A team proposes adding `peek(x -> expensiveRemoteLogger.log(x))` to a stable pipeline.

**Answer:** Reconsider. Remote logging is costly I/O that can fail, create load pressure, and expose sensitive data; `peek` does not guarantee uniform invocation, making it unfit for mandatory observability. For temporary debugging, prefer bounded boundary logging with levels/sampling; for mandatory event capture, design a shell event publisher with error, buffering, retry, and idempotency contracts.

## 25. Checklist for Safely Using `peek` and Diagnostic Side Effects

### 25.1. Understand the data path before adding debug code

1. **Have you identified source, intermediate ops, and terminal?** `peek` does not consume a Stream by itself.
2. **What does the terminal need?** With `count` on sized sources, mappers/`peek` may not run.
3. **Are `limit`, `findFirst`, `anyMatch`, or `takeWhile` present?** Short-circuiting can skip most of the source.
4. **Is `peek` before or after `filter`?** The two positions observe different stages.
5. **Are `sorted`, `distinct`, `unordered`, or parallel mode used?** Results/traces may shift order or counts.
6. **Does the source have encounter order?** Never assume ordering from a `HashSet` or intentionally unordered stream.
7. **Can stages be skipped or stopped early?** Never treat callbacks as mandatory processing contracts.

### 25.2. Separate diagnostics from business logic

8. **Is the `peek` callback strictly for temporary observation?** If not, redesign.
9. **Is `peek` writing audits, charging payments, sending messages, or updating DB?** Move effects to application/adapter boundaries.
10. **Is a counter in `peek` treated as an exact metric?** Use terminal count/Collectors or typed results.
11. **Are side effects hidden inside `map`/`filter`?** Moving from `peek` to another intermediate op creates no execution guarantee.
12. **Are you confusing “logged” with “committed”?** Logs do not represent transaction state.
13. **Are missing data and infrastructure failures separated?** Never catch errors and return fake empty values.
14. **If exactly-once is needed, are idempotency/transactions/outboxes in place?** Stream terminals do not survive crashes/retries.

### 25.3. Correctness and reasoning

15. **Are processing functions pure and non-mutating on inputs where possible?** Prefer immutable inputs and outputs.
16. **Are mutable aliases or shared states present?** Capturing a `final` reference does not make the underlying object immutable.
17. **Is a parallel pipeline thread-safe?** Shared `ArrayList`/`HashMap` inside callbacks is hazardous.
18. **Is action ordering required?** `forEachOrdered` protects terminal encounter order on ordered sources, not earlier logs.
19. **Can the diagnostic callback throw?** If so, it can alter pipeline state and failure reporting.
20. **Can diagnostics be modeled as a typed result?** E.g., `Batch(accepted,rejected)` is easier to test than logs.
21. **Can you split the pipeline into named snapshots to isolate bugs?** Materialize only within memory budgets.
22. **Are there testable invariants?** E.g., `accepted.size()+rejected.size()==input.size()`.

### 25.4. Observability and resources

23. **Are log volume, levels, and sampling bounded?** Per-element `println` can stall the program.
24. **Is sensitive data being logged?** Prefer IDs, stages, error codes, and sanitized stats.
25. **Is a request/correlation ID present?** Do not rely on thread names to link multi-threaded events.
26. **Did you account for string/I/O logging cost in benchmarks?** Measure the pure algorithm separately when benchmarking speed.
27. **Are file/cursor/connection Streams closed?** Terminals do not auto-close; use `try-with-resources`.
28. **Are you treating `onClose` as a guarantee all items were processed?** It is a close handler, not a terminal count.
29. **Could the source be infinite?** Enforce limits, cancellation, and avoid infinite log output.
30. **Are logs placed at the layer owning real outcomes and failures?** Application boundaries beat `peek`.

### 25.5. Testing and maintainability

31. **Do tests assert domain results rather than stdout?** Values and invariants are the source of truth.
32. **Do tests depend on how many times `peek` ran?** If so, fix the test or design.
33. **Are short-circuit and error paths tested?** Empty input, bad values, limits, failures, and results.
34. **Did you verify inputs are unmutated and outputs match immutability contracts?** Watch out for nested mutable objects.
35. **Do parallel tests mistake one lucky run for race freedom?** Review ownership and synchronization.
36. **After fixing the bug, were unnecessary debug `peek` calls removed?** Keep pipelines readable and low-cost.
37. **If instrumentation stays, is its contract documented?** State best-effort, sampling, and non-authoritative for audits.

## 26. Conclusion: Observing a Computation Differs from Guaranteeing an Effect

`Stream.peek` is valuable for **getting a quick look at intermediate data** in a pipeline: which values survive a filter, whether a mapper produces strange results, or what shape an element has before sorting. Yet it is a **lazy intermediate operation**, and Streams are permitted to evaluate only the elements needed for the final result. `count()` can optimize traversal away; short-circuiting terminals can stop early; parallel streams can interleave callbacks. Therefore, **`peek` is not a trustworthy mechanism for guaranteeing audits, business counts, or mandatory side effects**.

When the goal is **data**, use pure transformations like `map`/`filter` and produce results via `toList`, `reduce`, or `collect`. When the goal is **statistics**, return structured counts/records from a Collector or a loop with local accumulators. When the goal is **performing effects**, place actions at a terminal or business boundary with defined error, ordering, and idempotency contracts; `forEach` still does not replace transactions. When the goal is **debugging**, use `peek` temporarily, breakpoints, or named snapshots, without making diagnostic traces a precondition for program correctness.

Functional programming thinking separates two worlds: the **pure core** receives data and produces verifiable results; the **imperative shell** handles I/O, logs, metrics, and external state observation. This separation forbids neither logging nor local mutation. It clarifies **what is a mandatory business outcome** versus **what is merely diagnostic support**, keeping Java code readable, debuggable, and behaviorally sound under runtime optimizations and parallel execution.
