# Java 8 Capabilities Still Used in Modern Java

Java 8 introduced the foundations that shaped how modern Java is written: lambdas and functional interfaces, Streams, `Optional`, the `java.time` API, `CompletableFuture`, `default` methods in interfaces, and useful collection operations. They are still used in Java applications running on modern JDKs. This guide focuses on **capabilities that remain valuable, how to apply them, and common pitfalls to avoid**. Examples run on JDK 17 or later; the main APIs demonstrated have been available since Java 8, unless noted otherwise.

## 1. Knowledge Map

| Capability | Why It Still Matters | Where to Use It |
| --- | --- | --- |
| Lambdas, method references, functional interfaces | Express behavior as arguments; write clear filtering and transformation rules | `Comparator`, callbacks, `Predicate`, `Function` |
| Stream API, collectors | Filter, transform, group, and aggregate data in pipelines | In-memory data, reports, query results |
| `Optional<T>` | Express the potential absence of a result in an API | Lookup methods, `findFirst`, `max` |
| `java.time` | Distinguish calendar dates, instants, time zones, and durations | Schedules, deadlines, logs, APIs |
| `CompletableFuture` | Compose asynchronous steps and handle errors | Services calling async APIs, I/O tasks |
| Interface `default`/`static` methods | Evolve library contracts with default behavior | Interface design, API compatibility |
| `Map`/`Collection` methods | Manipulate data collections purposefully with less boilerplate | `computeIfAbsent`, `merge`, `removeIf` |

This is not a syntax checklist to memorize. Understand the **behavioral contract, usage conditions, costs, and edge-case handling** of each API. A regular loop remains a good choice when a pipeline makes logic harder to read.

## 2. Lambdas, Functional Interfaces, and Method References

A *functional interface* is an interface with a single abstract method; the `@FunctionalInterface` annotation lets the compiler enforce this contract. A lambda provides the inline implementation of that method. Local variables captured by a lambda must be `final` or *effectively final*, meaning they are not reassigned after initialization.

Key types in `java.util.function`:

- `Predicate<T>` takes `T` and returns `boolean`; use `and`, `or`, and `negate` to combine conditions.
- `Function<T,R>` transforms `T` into `R`; use `andThen`/`compose` to chain transformations.
- `Consumer<T>` accepts input and performs an action without returning a value; `Supplier<T>` supplies a value.
- `UnaryOperator<T>`, `BinaryOperator<T>`, and primitive specializations (`IntPredicate`, `ToIntFunction`, ...) express specific contracts and can avoid unnecessary boxing.

```java
Predicate<String> present = s -> s != null && !s.isEmpty();
Function<String, String> normalize = String::trim;
Comparator<String> order =
        Comparator.comparingInt(String::length)
                  .thenComparing(Comparator.naturalOrder());
```

This is an **illustrative snippet**; a complete program requires importing `java.util.Comparator` and `java.util.function.*`. `String::trim` is a *method reference*: passing a method invocation with a matching signature instead of the lambda `s -> s.trim()`. A method reference fits when it makes the intent clear; a lambda may be better if you need to express a compound expression or condition.

**Common mistakes:** cramming multiple behaviors and side effects into a single lambda; mutating shared variables or collections inside a Stream; overusing multi-line lambdas that make code hard to follow. Extract complex business logic into named methods and use method references where appropriate.

## 3. Stream API and Collectors

A Stream is a sequence of elements for performing aggregate operations, not a storage collection. A pipeline has a **source → intermediate operations → terminal operation**.

- Intermediate: `filter`, `map`, `flatMap`, `distinct`, `sorted`, `limit`. Most of these operations are *lazy*: they execute only when a terminal operation runs.
- Terminal: `collect`, `reduce`, `count`, `findFirst`, `anyMatch`, `max`. After a terminal operation, **never reuse the same Stream**.
- `Collectors.groupingBy` groups by key; `mapping` transforms elements within each group; `counting` and `summingInt` aggregate; `joining` concatenates strings.
- `IntStream`, `LongStream`, and `DoubleStream` handle numeric data to reduce boxing and provide aggregations like `sum`/`average`.

Conceptual example: from a list of orders, use `filter` to keep orders meeting a minimum amount, then `groupingBy` and `summingInt` to compute totals per customer. Reading from left to right reveals the data-processing intent.

**Result contract:** `collect(Collectors.toList())` has existed since Java 8 but does not guarantee the list implementation type or mutability. If a mutable list is required, choose `collect(Collectors.toCollection(ArrayList::new))`. `Stream.toList()` was added in Java 16 and returns an unmodifiable list: useful on modern JDKs, but not a Java 8 method.

**Do not parallelize blindly.** `parallelStream()` incurs coordination overhead and is especially counterproductive for small datasets, pipelines containing I/O, or operations on shared state. Use it only when operations are safe, the aggregation suits parallel execution, and benchmarks prove a benefit. `forEach` is not a good way to assemble results by mutating an external container; prefer a collector/reduction or a clear loop.

## 4. Optional: Representing Potential Absence

`Optional<T>` lets an API return a value that **may be absent**, forcing the caller to account for it. It is especially suited for single-element lookups, such as the result of `stream.findFirst()`, `min()`, or `max()`.

- `Optional.of(value)` requires a non-`null` value; `ofNullable(value)` turns `null` into `Optional.empty()`.
- `map` applies a transformation when a value is present; `flatMap` is used for functions returning an `Optional` to avoid producing `Optional<Optional<T>>`.
- `orElse(defaultValue)` evaluates the default expression eagerly when called; `orElseGet(supplier)` computes the fallback value only when the `Optional` is empty.
- `orElseThrow(...)` fits when missing data must become an error with a clear message. `ifPresent` is used for a small action when a value exists.

```java
Optional<String> name = Optional.ofNullable(null);
String display = name.map(String::trim).orElseGet(() -> "Guest");
System.out.println(display); // Guest
```

This is an **illustrative snippet** and requires importing `java.util.Optional`. Avoid calling `get()` without verifying presence, and avoid mechanically using `Optional` for every field or parameter. When a method returns multiple results, an empty collection is usually preferable to `Optional<List<T>>`. Do not treat `Optional` as a silver bullet for every `null` issue; the API contract must still be explicit.

## 5. java.time: Right Time Type, Right Time Zone

The core date-time types in `java.time` are immutable and carry distinct semantics:

| Meaning | Type |
| --- | --- |
| Calendar date without time or time zone | `LocalDate` |
| Time of day without a date | `LocalTime` |
| Local date and time without a time zone | `LocalDateTime` |
| An instant on the timeline (UTC) | `Instant` |
| Date and time in a region with time-zone rules | `ZonedDateTime` with `ZoneId` |
| Duration in seconds/minutes/hours; or period in days/months/years | `Duration`; `Period` |

`LocalDateTime` lacks enough information to identify a global instant: zone/offset and transition rules are needed. `ZoneId.of("Asia/Ho_Chi_Minh")` represents a region with time-zone rules; a fixed offset like `+07:00` indicates only the offset. Use `DateTimeFormatter` for formatting/parsing and specify the time zone explicitly at API boundaries or storage layers.

```java
Instant event = Instant.parse("2026-11-05T12:00:00Z");
ZonedDateTime local = event.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));
System.out.println(local.format(DateTimeFormatter.ofPattern("dd/MM/uuuu HH:mm")));
// 05/11/2026 19:00
```

This is an **illustrative snippet** requiring `import java.time.*;` and `import java.time.format.DateTimeFormatter;`. When calculating deadlines in days, use `LocalDate.plusDays` or `Period` for calendar days; when measuring elapsed physical time, use `Instant`/`Duration`. Avoid manually shifting timestamps by adding a fixed number of hours when the system must handle DST-observing regions.

## 6. CompletableFuture and Asynchronous Coordination

`CompletableFuture<T>` represents a result that may complete later or fail. It helps organize dependent computations:

- `supplyAsync` produces a result from an async task; `runAsync` executes a task with no return value.
- `thenApply` transforms a result; `thenCompose` chains a function returning a `CompletionStage` to flatten async steps.
- `thenCombine` combines two independent results; `allOf` signals when a group completes, while retrieving each future's value is a separate step.
- `exceptionally` provides a fallback on error; `handle` inspects both success and failure. Never use a fallback to mask serious errors.
- `join()` waits for the result and can block the calling thread; you must manage executors, timeouts, resources, task cancellation, and error-handling policies at appropriate boundaries.

Standalone program example:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class AsyncExample {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<String> result =
                    CompletableFuture.supplyAsync(() -> "java", executor)
                            .thenApply(String::toUpperCase)
                            .exceptionally(error -> "ERROR");
            System.out.println(result.join());
        } finally {
            executor.shutdown();
        }
    }
}
```

Save as `AsyncExample.java`; run `javac AsyncExample.java` then `java AsyncExample`. Output:

```text
JAVA
```

In real systems, executor sizing and timeout strategies must fit the workload characteristics. `CompletableFuture` remains useful when you need to **compose result flows**, even in projects that also use virtual threads: blocking thread-per-task programming and asynchronous composition have different trade-offs.

## 7. Default Methods in Interfaces and Collection Operations

A `default` method allows an interface to provide a default implementation; it supports API evolution and reuse of small, well-defined behavior. A `static` method in an interface is a utility tied to that contract. If a class inherits two conflicting `default` methods with the same signature from multiple interfaces, the class must override the method to resolve the conflict.

```java
interface Named {
    String name();

    default String label() {
        return "Name: " + name();
    }

    static boolean validName(String value) {
        return value != null && !value.isEmpty();
    }
}
```

The snippet above is an interface definition, not a standalone program. Use `default` to extend a meaningful contract; avoid placing heavy business logic or mutable state inside default methods.

`Map`/`Collection` operations that remain useful every day:

- `getOrDefault(key, fallback)` retrieves a fallback when no mapping exists.
- `computeIfAbsent(key, mapper)` computes and inserts a value when absent, commonly used for caching or grouping.
- `merge(key, value, combiner)` combines an existing value, such as counting frequencies.
- `removeIf(predicate)` removes elements matching a condition; `List.replaceAll(operator)` transforms elements in place; `Map.forEach` iterates over key–value pairs.

Notes on mutability and concurrency: not every collection is modifiable; `HashMap` is not thread-safe for concurrent writes by default. For concurrent access, consider synchronization or `ConcurrentHashMap` and understand the atomicity guarantees of each method. Avoid having a `computeIfAbsent` callback modify the same map it is operating on.

## 8. Comprehensive Example: From Collection to Report

Problem: filter orders of 80 or more, compute totals per customer, find the customer of the largest order, and calculate a date seven days later. This example uses only APIs available since Java 8 and runs directly on JDK 17+.

Create `Java8Foundations.java`:

```java
import java.time.LocalDate;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class Java8Foundations {
    static final class Order {
        private final String customer;
        private final int amount;

        Order(String customer, int amount) {
            this.customer = customer;
            this.amount = amount;
        }

        String getCustomer() { return customer; }
        int getAmount() { return amount; }
    }

    public static void main(String[] args) {
        List<Order> orders = Arrays.asList(
                new Order("An", 120),
                new Order("Binh", 50),
                new Order("An", 80)
        );

        Map<String, Integer> totals = orders.stream()
                .filter(order -> order.getAmount() >= 80)
                .collect(Collectors.groupingBy(
                        Order::getCustomer,
                        TreeMap::new,
                        Collectors.summingInt(Order::getAmount)
                ));

        Optional<Order> biggest = orders.stream()
                .max(Comparator.comparingInt(Order::getAmount));

        System.out.println(totals);
        System.out.println(biggest.map(Order::getCustomer).orElse("None"));
        System.out.println(LocalDate.of(2026, 11, 5).plusDays(7));
    }
}
```

Compile and run:

```bash
javac Java8Foundations.java
java Java8Foundations
```

Expected output:

```text
{An=200}
An
2026-11-12
```

An's two orders have amounts 120 and 80, so the total is 200; Binh's order of 50 does not pass the filter. `TreeMap` guarantees key order when printing the result; `max` selects the 120 order, `Optional.map` extracts the customer name; `LocalDate.plusDays(7)` calculates by calendar days. All inputs are fixed, so stdout does not depend on the system clock.

## 9. Checklist for Applying in Modern Java

**Recommended learning order:** lambdas and functional interfaces → Streams and collectors → `Optional` → `java.time` and time zones → `CompletableFuture` → default methods and collection operations. Pair each step with small exercises and evaluate code readability.

When writing or reviewing code, ask yourself:

1. Does the lambda express a clear behavior, or does it hide side effects and shared state?
2. Does the Stream have the right terminal operation, avoid being consumed twice, and produce a result with the required mutability?
3. Did you avoid using `parallelStream` on intuition, reserving it only for cases backed by correctness checks and benchmarks?
4. Is `Optional` used where a result can genuinely be absent, handled safely, and never unwrapped with an unchecked `get()`?
5. Does date-time handling clearly distinguish `LocalDate`, `LocalDateTime`, `Instant`, and `ZoneId`?
6. Does the `CompletableFuture` have an explicit executor, error handling, timeout, and waiting point?
7. Are `Map`/`Collection` operations safe with respect to concurrency and data mutability?

Newer Java features add more ways to solve problems, but these Java 8 foundations remain essential for reading and designing modern application code. Prioritize semantically accurate APIs, maintainability, and verification through real tests.

### Official API Documentation

- [Stream, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/Stream.html)
- [Optional, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Optional.html)
- [java.time, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/package-summary.html)
- [CompletableFuture, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
- [java.util.function, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/package-summary.html)
