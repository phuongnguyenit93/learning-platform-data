# `mapConcurrent` with Virtual Threads: Concurrency Limits and Result Ordering

## 1. Objectives and Feature Status

In the **`JAVA_VERSION_JAVA24`** module, the **Stream Gatherers** chapter focuses on new data transformation operations ready to evaluate and deploy on modern JDKs. This lesson dives into **`Gatherers.mapConcurrent(int maxConcurrency, Function mapper)`**: running independent transformations on **virtual threads**, bounding the number of active `mapper` invocations, and **preserving the result order** of an ordered input stream.

You will learn how to:

- Use `mapConcurrent` without manually creating an executor, `Future`, or `parallelStream()`.
- Distinguish **concurrent execution** from **emitting results in source order**.
- Choose `maxConcurrency` based on service capacity and available resources.
- Write safe code with respect to shared data, task cancellation, and exceptions.
- Evaluate when this approach fits I/O workloads and when it does not help CPU-bound computation.

**Current status:** **JEP 485: Stream Gatherers** was **standardized in Java 24** following preview rounds in Java 22–23. `Stream.gather`, `Gatherers`, and `Gatherers.mapConcurrent` are standard APIs starting in JDK 24 and continue to appear in JDK 25–27 API documentation. **`--enable-preview` is not needed** just to use `mapConcurrent` on JDK 24 and later. This differs from Java 24 features that remain in preview, such as certain language syntax or APIs released in the same timeframe.

> **Version recommendation:** Examples using the standard Java 24 API remain valid on compatible newer JDKs, especially JDK 25 LTS. If an application also uses features specific to another version, verify the deployment version and corresponding flags. Java 24 is a non-LTS release; in production, use an appropriate supported JDK release.

## 2. What Does `mapConcurrent` Do?

API signature in `java.util.stream.Gatherers`:

```java
public static <T, R> Gatherer<T, ?, R> mapConcurrent(
    int maxConcurrency,
    Function<? super T, ? extends R> mapper
)
```

An input stream of `T` is transformed into an output stream of `R` in a **one-to-one mapping**. Unlike regular `Stream.map`, `mapConcurrent`'s `mapper` can execute **concurrently** across multiple elements using library-managed **virtual threads**.

Key Javadoc guarantees:

| Property | Practical Meaning |
| --- | --- |
| `maxConcurrency` | Desired maximum number of concurrent `mapper` calls within this gather operation |
| `mapper` | Transforms one `T` element into one `R` result; may perform synchronous blocking I/O calls |
| Virtual threads | Mapper invocations run on virtual threads, suitable for many I/O-bound wait tasks |
| Result order | For sources **with an encounter order**, results flow downstream in **input order**, even when mappers finish out of order |
| Task cancellation | When downstream needs no more results, running tasks are **attempted to be canceled on a best-effort basis** |
| Exceptions | When a result is ready to be pushed downstream and its mapper failed, an exception is thrown as a `RuntimeException` and remaining tasks are canceled |

**Preconditions:** `maxConcurrency` must be **1 or greater**, otherwise `IllegalArgumentException` is thrown; `mapper == null` throws `NullPointerException`. No default limit is chosen automatically for the application: the caller must supply an appropriate bound.

### Minimal Usage

```java
import java.util.List;
import java.util.stream.Gatherers;

public class SimpleConcurrentMap {
    public static void main(String[] args) {
        List<String> output = List.of("a", "bb", "ccc")
            .stream()
            .gather(Gatherers.mapConcurrent(3, String::length))
            .map(length -> "Length: " + length)
            .toList();

        System.out.println(output);
    }
}
```

Output:

```text
[Length: 1, Length: 2, Length: 3]
```

This is just an API illustration; **computing string lengths is so cheap** that running concurrently usually costs more than `stream().map(String::length)`. Benefits appear when each mapper waits on I/O or performs work with substantial latency.

## 3. Why Are Virtual Threads a Good Fit?

Virtual threads are lightweight JVM-managed threads standardized since **Java 21 (JEP 444)**. When a virtual thread blocks on supported I/O mechanisms, the JVM can unmount its **carrier thread** (the platform thread running the virtual thread) to serve other virtual threads.

With `mapConcurrent`, the idea is that **one mapper can wait for a response** while other mappers keep making progress. You can still write synchronous, straightforward code:

```java
List<Result> results = inputs.stream()
    .gather(Gatherers.mapConcurrent(
        8,
        input -> service.fetch(input) // Example synchronous I/O function
    ))
    .toList();
```

In the snippet above, `Result`, `inputs`, and `service.fetch` represent real-world application types and clients; the snippet simply illustrates pipeline composition.

**No `.parallel()` needed:** concurrent mapper execution is built into the gatherer itself, even when the input stream uses normal `.stream()`. Conversely, `parallelStream().map(...)` typically schedules work onto the ForkJoinPool and **lacks a parameter to directly bound active I/O calls like `mapConcurrent`**.

| Approach | How Mapper Runs | Concurrency Control | Preserves Result Order on `toList()` for Ordered Source |
| --- | --- | --- | --- |
| `stream().map(fn)` | Sequential in a sequential pipeline | 1 | Yes |
| `parallelStream().map(fn)` | Splits work via parallel stream mechanics | Indirect via runtime environment and data source | Yes |
| `stream().gather(mapConcurrent(n, fn))` | Virtual threads execute mappers concurrently | **`n` is configured directly** | **Yes** |

Distinguish **bounding active mapper invocations** from **bounding actual network queries**: if *each mapper spawns additional asynchronous subtasks* and returns early, `maxConcurrency` does **not** bound total external subtasks. Treat it strictly as the concurrency bound on the gatherer-managed mappers.

## 4. Completion Order Differs from Output Order

Suppose the input source is ordered `[A, B, C]`. Task A takes 400 ms, B takes 100 ms, and C takes 250 ms; all three may run concurrently when the limit is 3:

```text
Ordered input:         A ---------- B ---------- C

Running mappers:      A [................] finishes late
                     B [....]             finishes early
                     C [.........]        finishes middle

Possible completion order: B, C, A
Source-ordered output:     A, B, C
```

`mapConcurrent` allows **concurrent** execution, but Javadoc requires **preserving the ordering of the stream**. Consequently:

- `mapper(B)` may finish earlier than `mapper(A)`.
- The downstream pipeline **never receives B before A** if the source order is A–B–C.
- Result B or C may have to **wait for result A** before being pushed downstream: a form of *head-of-line blocking*.
- Preserving output order does **not** mean side effects inside mappers happen in order.

If the input has no encounter order — for example, you called `.unordered()` or the source is inherently unordered — **there is no specific source order to rely on**. If your application requires deterministic ordering, supply an ordered source or attach a sort key and sort explicitly.

### Observational Example with `Thread.sleep`

Create `OrderedConcurrentDemo.java`:

```java
import java.util.List;
import java.util.stream.Gatherers;

public class OrderedConcurrentDemo {
    static String slowWork(int id) {
        long delayMs = (4L - id) * 150;
        try {
            Thread.sleep(delayMs); // Simulate I/O wait
            System.out.printf(
                "Completed %d, virtual=%s%n",
                id, Thread.currentThread().isVirtual()
            );
            return "Result " + id;
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted while processing " + id, e);
        }
    }

    public static void main(String[] args) {
        List<String> results = List.of(1, 2, 3)
            .stream()
            .gather(Gatherers.mapConcurrent(3, OrderedConcurrentDemo::slowWork))
            .toList();

        System.out.println("Output: " + results);
    }
}
```

Run with **JDK 24 or newer**:

```bash
java OrderedConcurrentDemo.java
```

Under normal conditions, the `Completed` lines may print in order **3, 2, 1**, with `virtual=true`; **log ordering depends on scheduling and should not be asserted in tests**. The final output line always has the structure:

```text
Output: [Result 1, Result 2, Result 3]
```

Note that `Thread.sleep` only simulates latency and does not prove real-world network or database efficiency. If your terminal does not yet support Java 24+, re-check `java --version`.

## 5. `maxConcurrency`: A Concurrency Cap, Not Requests Per Second

The call:

```java
Gatherers.mapConcurrent(4, mapper)
```

means the gatherer may execute **at most four concurrent mapper calls**. There is no guarantee that all four slots are always busy; the actual count depends on source length, latency, resources, downstream demand, and pipeline evaluation.

### 5.1. Effects of Different Limits

| Limit | Behavior | When to Consider |
| --- | --- | --- |
| `1` | At most one mapper running at a time; results remain ordered | Testing the API or when the source/service permits only one query at a time |
| `2`–`8` | Several calls can overlap wait times | Starting point for benchmarking small I/O workloads |
| `16`, `32`, … | May increase throughput if resources and service capacity have headroom | Increase only based on measurements, SLAs, pools, and upstream limits |
| `0` or negative | **Invalid** | Throws `IllegalArgumentException` |

**Important:** `maxConcurrency` is **not** a requests-per-second *rate limit*. If each mapper returns very quickly, a small concurrency limit can still issue many consecutive calls within one second. If a service enforces QPS limits, add a separate rate limiter or backoff policy.

### 5.2. Verifying the Limit Yourself

The example below uses `AtomicInteger` to measure active mappers, avoiding unsynchronized shared `int` counters:

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Gatherers;
import java.util.stream.IntStream;

public class ConcurrencyLimitDemo {
    public static void main(String[] args) {
        int maxConcurrency = 3;
        AtomicInteger active = new AtomicInteger();
        AtomicInteger peak = new AtomicInteger();

        List<Integer> results = IntStream.rangeClosed(1, 12)
            .boxed()
            .gather(Gatherers.mapConcurrent(maxConcurrency, id -> {
                int now = active.incrementAndGet();
                peak.accumulateAndGet(now, Math::max);
                try {
                    Thread.sleep(100);
                    return id * 10;
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException("Mapper interrupted", e);
                } finally {
                    active.decrementAndGet();
                }
            }))
            .toList();

        System.out.println("Results: " + results);
        System.out.println("Peak concurrency: " + peak.get());
        if (peak.get() > maxConcurrency) {
            throw new AssertionError("Exceeded configured concurrency limit");
        }
    }
}
```

The list output is **deterministic**:

```text
Results: [10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120]
```

`peak` reflects a specific run and **need not equal 3**, but it must **not exceed 3** for the measured mappers in the pipeline. This independently verifies both concurrent task count and result ordering; measurement counters use atomic classes to guarantee thread safety.

### 5.3. This Limit Does Not Replace Resource Management

When calling JDBC, HTTP APIs, or storage backends:

1. Size `maxConcurrency` to match **connection pools**, API quotas, CPU, RAM, and downstream capacity.
2. Set a **timeout** on every I/O operation; never treat lightweight virtual threads as a license to wait indefinitely.
3. If time-based **rate limiting** or retries are needed, add dedicated bounded policies with clear stop conditions.
4. Monitor p95/p99 latency, error counts, timeouts, pool utilization, queues, host resources, and downstream failures.
5. Re-measure after upgrading the JDK, drivers, or changing service configuration.

There is no single “universally optimal” `maxConcurrency`. Choose it via **realistic benchmarks** and safe dependency limits.

## 6. Usage Pattern with Synchronous I/O: HTTP Client

Suppose the application has a list of valid, permitted URIs to query. Java's `HttpClient.send` provides a **synchronous** call well-suited to demonstrating virtual threads when each call waits on the network.

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;
import java.util.stream.Gatherers;

public class FetchStatuses {
    static int fetchStatus(HttpClient client, URI uri) {
        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(5))
            .GET()
            .build();

        try {
            return client.send(
                request,
                HttpResponse.BodyHandlers.discarding()
            ).statusCode();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted calling " + uri, e);
        } catch (IOException e) {
            throw new UncheckedIOException("Failed querying " + uri, e);
        }
    }

    public static void main(String[] args) {
        // Convert valid application URLs into URIs passed via args.
        List<URI> uris = java.util.Arrays.stream(args)
            .map(URI::create)
            .toList();

        try (HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build()) {

            List<Integer> statuses = uris.stream()
                .gather(Gatherers.mapConcurrent(
                    8, uri -> fetchStatus(client, uri)
                ))
                .toList();

            System.out.println(statuses);
        }
    }
}
```

The example **compiles on JDK 24+** and can be run against URLs you are authorized to call:

```bash
java FetchStatuses.java https://example.com/ https://www.iana.org/
```

Status codes depend on the target sites and network, so no hardcoded outcome is assumed. The `statuses` list **preserves input URI positions** when all succeed. A URI returning an HTTP error status (like 404) still yields a normal status code result; only I/O errors or timeouts cause the mapper to throw an exception as written here.

A single `HttpClient` is **shared** across the pipeline to reuse connection management; never instantiate a new client per URI. The example uses `args` to avoid hardcoding internal URLs or credentials. In production systems, add policies for unexpected HTTP statuses, bounded retries, logging, and downstream protection per your API contract.

## 7. Exceptions and Early Termination: Understand the Limits

### 7.1. Mapper Throwing an Exception

`mapConcurrent` accepts a standard `Function`, so lambdas **cannot declare checked exceptions directly**. For `IOException`, catch and wrap it in an unchecked form such as `UncheckedIOException`. For `InterruptedException`, usually **restore the interrupt flag** and throw a runtime exception as shown in the examples.

Intentional failure example:

```java
import java.util.List;
import java.util.stream.Gatherers;

public class FailureDemo {
    public static void main(String[] args) {
        try {
            List<Integer> out = List.of(1, 2, 3)
                .stream()
                .gather(Gatherers.mapConcurrent(2, n -> {
                    if (n == 2) {
                        throw new IllegalStateException("Cannot process 2");
                    }
                    return n * 10;
                }))
                .toList();
            System.out.println(out);
        } catch (RuntimeException ex) {
            System.err.println("Pipeline failed: " + ex);
        }
    }
}
```

Per Javadoc: if a **result about to be pushed downstream** corresponds to a failed mapper, the gatherer **throws a `RuntimeException`** and attempts to cancel remaining tasks. Do not depend on the **exact exception class** or exact `getCause()` chain across all versions: test your application's error propagation on the deployment JDK version.

### 7.2. `limit`, `findFirst`, and Best-Effort Cancellation

```java
var firstTwo = java.util.stream.IntStream.range(0, 1_000)
    .boxed()
    .gather(Gatherers.mapConcurrent(8, n -> load(n)))
    .limit(2)
    .toList();
```

Here `load(n)` is an application I/O operation returning a value. Because the gatherer has **concurrent in-flight tasks**, once `limit(2)` receives enough results the library **attempts to cancel** excess work. However:

- **More than 2 mappers may already have started** before downstream stopped.
- Cancellation is only **best effort**; there is no guarantee of blocking already-sent requests or rolling back side effects.
- If a task ignores interrupts or a remote service continues processing, work may proceed after downstream stops needing it.
- Do not rely on short-circuiting to guarantee **exactly-once** semantics, rollback, or immediate stoppage of side-effecting tasks.

If an application needs transactions, deterministic cancellation, or per-element failure isolation, design explicit **idempotency**, timeouts, resource controls, and error-handling strategies.

### 7.3. Collecting Per-Item Errors Instead of Failing the Whole Pipeline

Instead of letting exceptions escape the mapper, you can return a **typed outcome**:

```java
import java.util.List;
import java.util.stream.Gatherers;

public class PerItemResult {
    sealed interface Outcome permits Success, Failure {}
    record Success(int input, int value) implements Outcome {}
    record Failure(int input, String message) implements Outcome {}

    static Outcome transform(int input) {
        try {
            if (input == 3) {
                throw new IllegalArgumentException("Invalid input");
            }
            return new Success(input, input * 10);
        } catch (IllegalArgumentException e) {
            return new Failure(input, e.getMessage());
        }
    }

    public static void main(String[] args) {
        List<Outcome> results = List.of(1, 2, 3, 4).stream()
            .gather(Gatherers.mapConcurrent(2, PerItemResult::transform))
            .toList();
        System.out.println(results);
    }
}
```

Results stay ordered, containing `Success` at positions 1, 2, and 4 and `Failure` at position 3. This fits when **each item can fail independently** and business rules call for per-item outcomes. Only catch expected failures; never turn every `Throwable` into a fake success.

## 8. Common Application Pitfalls

### 8.1. Ordering of Side Effects

Because mappers run concurrently, `System.out.println`, database writes, message publishing, or external object updates can occur **out of order**. `mapConcurrent` only preserves the **order of elements pushed downstream**.

If writes must follow input order, let mappers **compute results without order-sensitive side effects**, then write sequentially from the collected `toList()` result or via a downstream stage matching your ordering semantics.

### 8.2. State Accessed Concurrently

Do not directly mutate a shared `ArrayList` or `HashMap` inside mappers without synchronization. Use immutable data, mapper-local state, `AtomicInteger`, `ConcurrentHashMap`, or suitable synchronization primitives. Avoid holding locks across long I/O calls, as this **serializes** execution and eliminates concurrency benefits.

Java 24 also introduced **JEP 491 — Synchronize Virtual Threads without Pinning**, eliminating common carrier-thread pinning when virtual threads block inside `synchronized` on modern JDKs. Do not blindly apply outdated advice claiming all I/O inside `synchronized` pins carrier threads on JDK 24+. Still, locks cause **contention/sequential waiting**, and native I/O or class initialization paths must be measured separately.

### 8.3. Head-of-Line Blocking

If the first item is unusually slow, earlier results from later items must still **wait to be emitted in order**. For real-time streaming pipelines serving users, this can be a major bottleneck. Consider emitting results tagged with an ID/sequence via an asynchronous receiver if you need **completion order** rather than **source order**. Do not expect `mapConcurrent` to turn into a completion-order API.

### 8.4. Virtual Threads Do Not Speed Up CPU-Bound Math

If a mapper performs heavy CPU computation without waiting, CPU remains bounded by core count. Measure and consider parallel streams or an execution model suited for compute workloads; do not assume raising `maxConcurrency` will reduce runtime. For I/O tasks, library overhead, timeouts, and the target service dictate real gains.

### 8.5. Forgetting a Terminal Operation Means the Pipeline Never Runs

`gather(...)` is an **intermediate operation**, so it only declares a pipeline. Mappers do not execute until a terminal operation like `toList()`, `count()`, or `findFirst()` runs. Furthermore, Stream optimizations can skip stages in some cases, so **never rely on mapper side effects** to execute mandatory business logic in every pipeline.

### 8.6. `maxConcurrency` Has Local Scope

If multiple concurrent requests each create **their own pipeline** with `mapConcurrent(8, ...)`, total active mappers across the application can exceed 8. To enforce a global service-wide cap, control concurrency **at the application/resource level**, such as with a shared semaphore or properly sized connection pool.

## 9. Measuring and Verifying Correct Behavior

A practical verification checklist for real application integration:

1. **Compatibility check:** run `java --version` and `javac --version` to confirm JDK 24+; compile and run examples **without** `--enable-preview`.
2. **Ordering check:** pass `List.of(1, 2, 3, ...)`, introduce varying delays, and confirm the output list always matches input order.
3. **Concurrency check:** use an `AtomicInteger` to count active mappers; verify the peak never exceeds `maxConcurrency`.
4. **Failure check:** simulate a mapper throwing an exception and confirm the pipeline propagates failure/cancellation according to your application contract.
5. **Early-stop check:** attach `limit` or `findFirst` and measure how many mappers started; **never** assume that count equals the requested output count.
6. **Realistic benchmark:** measure throughput, p95/p99, connection counts, and errors across `maxConcurrency` settings while observing the remote system.

**Avoid drawing wrong conclusions from a single run**: out-of-order completion logs merely reflect scheduling, not performance. Benchmarks should warm up the JVM, repeat sufficiently, and monitor downstream systems. To inspect blocking and scheduling behavior, use Java Flight Recorder / JDK Mission Control with appropriate events.

### Self-Check Questions

1. With source `[1,2,3]`, `mapConcurrent(3, fn)`, and `fn(3)` finishing before `fn(1)`, can `toList()` return `[3,1,2]`? **No:** output retains input order when the source has an encounter order.
2. Does `mapConcurrent(5, fn)` guarantee **exactly five** tasks always run? **No:** that is the upper concurrency limit; the actual number may be smaller.
3. Is a limit of 5 equivalent to **5 HTTP requests per second**? **No:** those are two different kinds of limits.
4. Does `limit(1)` after the gatherer guarantee only one mapper is invoked? **No:** other mappers may already have started due to concurrent execution, and cancellation is best effort.
5. Is `.parallel()` required for `mapConcurrent` to use virtual threads? **No**.
6. Will a mapper doing 2 seconds of continuous CPU work without I/O wait necessarily speed up with virtual threads? **No**.
7. Is this API a preview feature in JDK 24? **No:** Stream Gatherers are a **standard feature starting in Java 24 (JEP 485)**.

## 10. Official References

- [Oracle JDK 24 API — `Gatherers.mapConcurrent`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html#mapConcurrent(int,java.util.function.Function)): signature, bounds, ordering, virtual threads, cancellation, and exceptions.
- [Oracle JDK 26 API — `Gatherers.mapConcurrent`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherers.html#mapConcurrent(int,java.util.function.Function)): confirms the API remains present on newer JDKs.
- [Oracle JDK 27 API — `Gatherers.mapConcurrent`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html#mapConcurrent(int,java.util.function.Function)): verifies API status and contract in JDK 27.
- [OpenJDK JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485): feature standardized in JDK 24.
- [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): lists Stream Gatherers and JEP 485 in the release.
- [OpenJDK JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): foundation of virtual threads standardized in Java 21.
- [OpenJDK JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491): synchronized pinning improvements since Java 24.
- [Oracle JDK 26 API — `Stream.gather`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer)): confirms it is a stateful intermediate Stream operation.

**Takeaway:** `mapConcurrent(n, fn)` allows **up to `n` mappers to run concurrently on virtual threads** while **preserving result order for ordered sources**. It is a simple way to overlap I/O wait times; it does not guarantee rate limits, side-effect ordering, or instantaneous task cancellation.
