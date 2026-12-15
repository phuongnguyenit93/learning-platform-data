# Result Ordering, Exceptions, and Overhead in Concurrent Mapping

When a Stream pipeline needs to call multiple services, query databases, or perform independent I/O operations, sequential processing can force the program to wait for each task to complete one by one. `Gatherers.mapConcurrent(...)` enables executing a mapper concurrently with a cap on the number of active tasks, while still preserving result ordering according to the stream's encounter order.

This is a built-in gatherer in the Stream Gatherers API. The feature was first previewed in JDK 22 via JEP 461, previewed a second time in JDK 23 via JEP 473, and became an official API in JDK 24 via JEP 485. When working in modern Java, use the final API from JDK 24 onward without enabling preview features.

## 1. What Problem Does `mapConcurrent(...)` Solve?

`Stream.map(...)` invokes the mapper sequentially in a sequential pipeline. If the mapper must wait on network or disk, the wait time of each element adds up. For example, loading details for 20 accounts where each service call takes 200 ms can take around 4 seconds if all calls occur sequentially.

`Gatherers.mapConcurrent(...)` allows multiple mapper calls to happen at the same time. You specify the maximum number of tasks allowed to run concurrently via `maxConcurrency`:

```java
Stream<T> input = ...;

Stream<R> output = input.gather(
        Gatherers.mapConcurrent(8, value -> loadRemoteData(value))
);
```

The API signature is:

```java
static <T, R> Gatherer<T, ?, R> mapConcurrent(
        int maxConcurrency,
        Function<? super T, ? extends R> mapper
)
```

Key points:

- Each input element is passed through the mapper to produce a corresponding output element.
- Mapper invocations can run concurrently using virtual threads.
- `maxConcurrency` limits the number of concurrently executing mapper invocations.
- The gatherer preserves the stream's encounter order.
- `maxConcurrency` must be greater than or equal to 1; if less than 1, the API throws `IllegalArgumentException`.
- If `mapper` is `null`, the API throws `NullPointerException`.

`mapConcurrent` is an intermediate operation applied via `Stream.gather(...)`. It does not turn the entire stream into a parallel stream and does not require calling `.parallel()` to achieve concurrency.

## 2. Completion Order vs. Result Order

When tasks run concurrently, completion times may differ from input order. A task submitted later can finish before an earlier task. However, `Gatherers.mapConcurrent(...)` keeps the output ordered according to the stream's encounter order.

The following example simulates three requests with different wait durations:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class OrderedConcurrentMapping {
    static String fetch(String id) {
        long delay = switch (id) {
            case "A" -> 300;
            case "B" -> 50;
            default -> 100;
        };

        try {
            Thread.sleep(delay);
            return "result-" + id;
        } catch (InterruptedException exception) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                    "Request interrupted: " + id, exception);
        }
    }

    public static void main(String[] args) {
        List<String> results = Stream.of("A", "B", "C")
                .gather(Gatherers.mapConcurrent(3,
                        OrderedConcurrentMapping::fetch))
                .toList();

        System.out.println(results);
    }
}
```

Output:

```text
[result-A, result-B, result-C]
```

In this example, `B` and `C` may finish before `A`, yet the result list still preserves the order `A`, `B`, `C`. The sleep delays only illustrate the difference between completion order and output order; in real applications, the mapper typically calls an HTTP client, queries a database, or performs an I/O operation with latency.

### What Is Encounter Order?

Encounter order is the order in which a stream specifies elements are encountered. For `List.stream()` or `Stream.of(...)`, this order is usually determined by the initial element order. `mapConcurrent` preserves that order when emitting results.

If the stream source has no encounter order or the pipeline drops ordering constraints via `unordered()`, do not expect a fixed business order to be preserved.

Order is preserved at the output of the gatherer. If the pipeline is subsequently switched to parallel mode and uses the `forEach` terminal operation, `forEach` itself does not guarantee action invocation order. When order must be observed in a parallel stream terminal operation, use `forEachOrdered` or collect results with an ordered collector/list.

### Result Order Does Not Imply Side-Effect Order

Because the mapper runs concurrently, side effects inside the mapper—such as logging, updating external systems, or writing to a database—can occur in a different order than the input. Only the order of elements emitted downstream is preserved by the gatherer.

For example, a log line `finished B` may appear before `finished A`, even though the final result list still places result A before B. If business logic requires side effects to be sequential, perform them in a sequential downstream step or design explicit synchronization.

## 3. Limiting Concurrent Tasks

The `maxConcurrency` parameter caps the number of mapper invocations running simultaneously. It is useful when exploiting concurrent I/O while controlling pressure on external services.

For example, a system might allow at most 10 concurrent requests to a service:

```java
List<CustomerProfile> profiles = customerIds.stream()
        .gather(Gatherers.mapConcurrent(10, customerClient::loadProfile))
        .toList();
```

If there are 1,000 customer IDs, the gatherer does not launch 1,000 concurrent mapper invocations. Active calls are capped at 10; as one task finishes, the next element can be processed.

Do not pick `maxConcurrency` arbitrarily. An appropriate value depends on:

- Connection limits of the HTTP client or connection pool.
- Throughput capacity and quota of the target service.
- Number of concurrent queries allowed by the database.
- Memory capacity and payload size per result.
- Average latency and variance of the I/O operation.

Limiting concurrency does not equal limiting requests per second. For example, 10 concurrent requests can generate hundreds of requests per second if each request finishes very quickly. If a service enforces a time-based quota, combine this with a rate limiter or appropriate throttling mechanism.

## 4. Handling Exceptions from the Mapper

The mapper of `mapConcurrent` has type `Function`, so it cannot declare checked exceptions directly. If the inner operation can throw a checked exception, handle it inside the mapper, typically by wrapping it in an unchecked exception.

For example, an HTTP client may throw `IOException`:

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.List;
import java.util.stream.Gatherers;

public class ConcurrentFetch {
    @FunctionalInterface
    interface TextClient {
        String get(String url) throws IOException;
    }

    static List<String> loadBodies(List<String> urls, TextClient httpClient) {
        try {
            return urls.stream()
                    .gather(Gatherers.mapConcurrent(8, url -> {
                        try {
                            return httpClient.get(url);
                        } catch (IOException exception) {
                            throw new UncheckedIOException(
                                    "Cannot fetch " + url, exception);
                        }
                    }))
                    .toList();
        } catch (RuntimeException exception) {
            throw new IllegalStateException(
                    "One or more requests failed", exception);
        }
    }
}
```

`Gatherers.mapConcurrent(...)` has a specific rule when a mapper completes abnormally: if a mapper's result needs to be emitted downstream but that mapper completed with an exception, the gatherer throws the corresponding exception as a `RuntimeException`; afterward, the remaining tasks are canceled.

Therefore:

- Do not assume errors will be handled identically to a sequential `map(...)` call.
- Do not rely on the exact order in which multiple failing mappers will be observed; mappers run concurrently and results are emitted in encounter order.
- Place error-handling boundaries appropriately, typically around terminal operations like `toList()`.
- If error context must be preserved, attach input details to the exception when converting a checked exception into an unchecked one.
- Do not swallow errors inside the mapper by returning `null` or a default value if business logic must distinguish failures from valid results.

### Can Remaining Tasks Be Stopped?

When a mapper completes exceptionally and the error must be emitted downstream, the gatherer cancels the remaining tasks. When downstream no longer wants additional elements, running tasks are also attempted to be canceled on a best-effort basis.

Best effort means a cancellation request does not guarantee every operation stops immediately. Mappers should respect interruption when appropriate and use clients with timeout/cancellation support. An HTTP request already sent to a server or a side effect already completed is not automatically rolled back simply because the Java task was canceled.

## 5. Handling `InterruptedException` Properly

Virtual threads may be interrupted during task cancellation. If the mapper calls a blocking API such as `Thread.sleep`, or an API throwing `InterruptedException`, do not ignore this signal.

A common approach is to restore the interrupt status and convert the error into an unchecked exception:

```java
static Result load(Request request) {
    try {
        return blockingClient.load(request);
    } catch (InterruptedException exception) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException(
                "Loading was interrupted", exception);
    }
}
```

In real applications, prefer client APIs that support timeouts and cancellation. Merely restoring the interrupt flag while continuing to perform other blocking operations can delay task termination.

## 6. Overhead and Performance Limits

`mapConcurrent` uses virtual threads to run mappers concurrently. Virtual threads have much lower overhead than creating a platform thread per blocking task, yet concurrency still carries costs and limits.

### Coordination and Result-Buffering Overhead

Each mapper invocation must be scheduled, tracked for status, and have its result returned to the pipeline. When tasks finish out of input order, earlier-finishing results may have to wait for preceding tasks to preserve encounter order. This creates *head-of-line blocking*:

```text
Input order:          A -------- B ---- C ---
Completion time:                 B     C        A
Emission order:       A -------- B     C
```

If A is very slow, B and C—even though already finished—cannot be emitted before A. Waiting results can consume memory, especially when each result is large or `maxConcurrency` is high.

### I/O-Bound vs. CPU-Bound Mappers

`mapConcurrent` typically fits when the mapper spends most of its time waiting on I/O:

- Calling REST APIs or RPCs.
- Reading data from remote services.
- Running independent database queries.
- Calling blocking libraries that operate safely on virtual threads.

For mappers performing mostly CPU computation, virtual threads do not add CPU processing capacity. Core count still bounds throughput; setting `maxConcurrency` too high can increase scheduling overhead, CPU contention, and memory usage without meaningful speedup. When parallel CPU work is needed, consider a parallel stream or an executor with worker count matched to machine resources.

### Not Always Faster Than `map(...)`

If a mapper only converts types, normalizes strings, or performs a tiny calculation, the overhead of creating and coordinating concurrent tasks can exceed the processing time. In that case, sequential `map(...)` is usually simpler and more efficient.

Measure actual elapsed time, memory usage, concurrent request counts, and p95/p99 latency before choosing `maxConcurrency` for production.

## 7. Choosing `maxConcurrency` Based on System Limits

A practical starting guide:

| Mapper Type | Initial Choice |
| --- | --- |
| Calling an API with a small quota | Start low, without exceeding the service's concurrency quota. |
| Querying a database via a connection pool | Do not exceed the number of connections allocatable to this task. |
| High-latency blocking I/O | Gradually increase while monitoring throughput, timeouts, errors, and memory. |
| Heavy CPU computation | Usually unsuitable; consider a parallel stream or worker-bounded executor. |
| Very lightweight mapper | Use `map(...)` unless concurrency is specifically needed. |

There is no single optimal number for every application. If the target service allows only 5 concurrent requests, setting `maxConcurrency` to 100 will not usefully speed up the system; it may only cause connection contention, timeouts, or throttling errors.

## 8. Comparing `map`, `parallel()`, and `mapConcurrent`

| Approach | Execution Model | Best Suited For |
| --- | --- | --- |
| `stream.map(mapper)` | Calls mapper in a sequential pipeline. | Lightweight transformations or when sequential execution is needed. |
| `stream.parallel().map(mapper)` | Splits stream work via the parallel stream mechanism, usually using the common ForkJoinPool. | Independent CPU calculations that can be partitioned. |
| `stream.gather(Gatherers.mapConcurrent(n, mapper))` | Runs mapper on virtual threads, capped at `n` concurrent calls, preserving encounter order. | Blocking I/O or independent operations needing bounded concurrency. |

`mapConcurrent` is useful when you want to increase the number of in-flight I/O operations without turning the entire pipeline into a parallel stream. Conversely, parallel streams fit CPU calculations that can be split and combined.

Do not combine both concurrency mechanisms just to get "more threads." Mixing `.parallel()` with `mapConcurrent(...)` can make execution less predictable and does not automatically improve throughput. Choose one concurrency model matching the workload and benchmark in a production-like environment.

## 9. Practical Example: Loading Multiple Customer Profiles

Suppose a system has a list of customer IDs and needs to call a profile service for each ID. The service permits at most 12 concurrent requests.

```java
import java.util.List;
import java.util.stream.Gatherers;

public class CustomerProfileService {
    private final CustomerClient customerClient;

    public CustomerProfileService(CustomerClient customerClient) {
        this.customerClient = customerClient;
    }

    public List<CustomerProfile> loadProfiles(List<String> customerIds) {
        return customerIds.stream()
                .filter(id -> id != null && !id.isBlank())
                .gather(Gatherers.mapConcurrent(
                        12, customerClient::loadProfile))
                .toList();
    }
}
```

With this pipeline:

- The filter runs before the gatherer to remove invalid IDs.
- `mapConcurrent` invokes `loadProfile` concurrently, up to 12 times at once.
- The resulting list preserves the order of filtered customer IDs.
- If a mapper fails in a way that requires propagating an exception, the pipeline reports the error and remaining tasks are canceled per the gatherer contract.
- `CustomerClient` must support concurrent invocations; if the client is not thread-safe, configure or protect it appropriately.

If the API needs to return individual success and failure outcomes per ID instead of aborting the whole pipeline, the mapper can translate exceptions into a domain result type such as `LoadResult`. That approach must clearly distinguish success, transient failure, and unrecoverable failure; do not turn every exception into a generic empty value.

## 10. Situations Requiring Caution Before Use

Do not use `mapConcurrent` if:

- The mapper depends on the result of the previous element.
- Side-effect order must strictly follow input order.
- The mapper uses a resource that is unsafe for concurrent access.
- The target service does not allow multiple parallel requests.
- The work is so trivial that coordination overhead outweighs the benefit.
- The mapper is CPU-bound and already has an appropriate CPU parallelism strategy.

If the mapper has side effects, check whether operations can run concurrently and be canceled mid-flight. If transactions or write ordering must be guaranteed, place the write logic in a sequential step after collecting results or use an appropriate transactional mechanism.

## 11. Java Versions and Current Usage

Stream Gatherers went through three milestones:

| Version | JEP | Status |
| --- | --- | --- |
| JDK 22 | [JEP 461](https://openjdk.org/jeps/461) | First preview. |
| JDK 23 | [JEP 473](https://openjdk.org/jeps/473) | Second preview. |
| JDK 24 | [JEP 485](https://openjdk.org/jeps/485) | Official API. |

In modern projects, use `java.util.stream.Gatherers` and `Stream.gather(...)` on JDK 24 or later. `--enable-preview` is not needed when compiling or running with the final API.

Compilation example:

```bash
javac --release 24 -d out src/OrderedConcurrentMapping.java
java -cp out OrderedConcurrentMapping
```

If a project must run on JDK 22 or 23, the Gatherers API in those releases was still in preview and signatures could change between previews. Choose a Java baseline that already supports the final API when developing new features; do not mix old preview code with final code.

## 12. Key Takeaways

- `Gatherers.mapConcurrent(maxConcurrency, mapper)` performs concurrent mapping using virtual threads.
- `maxConcurrency` limits the number of concurrently running mapper invocations; it is not a requests-per-second quota.
- The gatherer preserves the stream's encounter order even when mappers finish in a different order.
- Side effects inside mappers still happen concurrently and may occur out of input order.
- When a mapper completes exceptionally, the corresponding exception is rethrown as a `RuntimeException` and remaining tasks are canceled.
- When downstream needs no more elements, canceling running tasks is performed on a best-effort basis.
- Virtual threads fit blocking I/O; they do not make CPU calculations run faster than the machine's core count.
- Earlier-finishing results may have to wait for preceding elements to preserve order, causing head-of-line blocking and memory consumption.
- Use the final API from JDK 24 via JEP 485 rather than JDK 22/23 previews in new code.

## References

- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) — standardizing Stream Gatherers in JDK 24.
- [JEP 461: Stream Gatherers (Preview)](https://openjdk.org/jeps/461) — first preview milestone in JDK 22.
- [JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473) — second preview milestone in JDK 23.
- [Class `Gatherers` — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html) — signature, result ordering, virtual threads, exception handling, and task cancellation for `mapConcurrent`.
- [Stream Gatherers — Java SE 24 Developer Guide](https://docs.oracle.com/en/java/javase/24/core/stream-gatherers.html) — how to use Gatherers, concurrency limits, and examples.
- [Class `Stream` — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Stream.html) — intermediate operation `gather(...)`.
