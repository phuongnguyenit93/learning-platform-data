# `Gatherers.mapConcurrent`: Concurrency Level, Ordering, and Errors

`Gatherers.mapConcurrent` is an intermediate gatherer that maps each element using bounded concurrent tasks. It is suitable when each element requires an independent operation, especially waiting I/O such as HTTP calls or service queries. The API uses virtual threads, limits the number of in-flight mapping operations, and preserves the stream's element order when emitting results to the next step.

`Gatherers.mapConcurrent` is a stable API as of Java 24, finalized alongside Stream Gatherers via JEP 485. When using JDK 24 or later, `--enable-preview` is not needed. The examples below apply to the current stable API.

## 1. Signature and Basic Behavior

API signature:

```java
public static <T, R> Gatherer<T, ?, R> mapConcurrent(
        int maxConcurrency,
        Function<? super T, ? extends R> mapper)
```

- `T`: input element type.
- `R`: output element type after mapping.
- `maxConcurrency`: maximum number of mapping operations allowed to execute concurrently.
- `mapper`: function that processes one element and returns the corresponding result.

This gatherer maps one input to one output. Invocations of `mapper` may run concurrently on virtual threads; the number of concurrent tasks is bounded by `maxConcurrency`. Results are forwarded downstream in the stream's encounter order.

Example of loading profiles from an external service:

```java
import java.util.List;
import java.util.stream.Gatherers;

List<UserProfile> profiles = userIds.stream()
        .gather(Gatherers.mapConcurrent(
                8,
                userId -> profileClient.load(userId)))
        .toList();
```

In this example, at most eight `profileClient.load` calls are processed concurrently. The value `8` is only an illustrative configuration; choose a limit based on the target service's capacity, connection pool, and application resource budget.

The Stream pipeline remains lazy. Mapper calls are only executed when a terminal operation such as `toList()`, `forEach()`, or `count()` begins consuming the stream.

## 2. Choosing `maxConcurrency`

`maxConcurrency` is the limit on concurrently running mapping operations, not the maximum number of elements in the stream and not requests per second. This value must be greater than or equal to `1`; values less than `1` cause the method to throw `IllegalArgumentException`. If `mapper` is `null`, the method throws `NullPointerException`.

Configuration tiers can be chosen according to your goals:

| Value | Practical Meaning | When to Consider |
| --- | --- | --- |
| `1` | No multiple mappers running concurrently | Want to keep the pipeline simple or verify sequential behavior |
| `2` to `4` | A small number of I/O operations waiting at the same time | Service has a low quota or small connection pool |
| `8` to `16` | Multiple independent I/O operations progressing together | Service permits many concurrent requests and wait time is significant |
| Larger | Many tasks waiting concurrently | Increase only after measuring load, latency, connection pool, and service limits |

The ranges above are starting points for experimentation, not universal standards. Several factors to consider:

- **Target service capacity:** limits on in-flight requests, quotas, connection limits, and overload rejection policies.
- **Connection pool:** if an HTTP client or JDBC pool only has a finite number of connections, setting concurrency too high may simply cause many tasks to wait for a connection.
- **I/O wait time:** network wait operations generally suit virtual threads better than pure CPU computation.
- **Application resources:** each task may retain input data, request bodies, responses, and related resources while waiting.
- **Latency and throughput:** measure p95/p99 latency, timeout errors, in-flight requests, and throughput before increasing the limit.

Virtual threads make managing many I/O-waiting tasks cheaper than dedicating a platform thread per task. They do not make a CPU-bound computation run faster and do not create extra CPU processing capacity. For primarily computational mappers, benchmark performance and consider `map`, parallel streams, or an executor suited to the workload.

## 3. Distinguishing Concurrency from Rate Limit

Concurrency limits and rate limits solve two different problems:

- **Concurrency limit:** bounds the number of operations happening at the same point in time. `mapConcurrent` enforces this limit.
- **Rate limit:** bounds the number of operations started within a time interval, such as 100 requests per second. `mapConcurrent` is not a QPS throttle.

If each request takes 500 ms on average, a concurrency of 10 can sustain roughly 10 in-flight requests at once. When response times vary, the number of requests started per second also varies. Therefore, `maxConcurrency` does not guarantee a fixed requests-per-second ceiling.

If an external API has a time-based quota, combine a separate rate limiter or token bucket mechanism with the concurrency limit. Also configure timeouts, backoff retries, and retry caps to avoid amplifying load spikes when a service degrades.

## 4. Result Ordering: Input Order, Not Completion Order

`mapConcurrent` preserves the stream's encounter order. Mappers run concurrently so completion times may differ from input order, yet results are still emitted downstream in the original order.

Illustrative example:

| Input Element | Hypothetical Completion Order | Position in Result |
| --- | ---: | ---: |
| `A` | 3 | 1 |
| `B` | 2 | 2 |
| `C` | 1 | 3 |
| `D` | 4 | 4 |

Even though `C` completes first, the resulting stream is still `[A, B, C, D]`. This is useful when you need to increase concurrency while keeping record order, such as fetching info for a list of IDs and displaying them in the user-selected order.

In return, ordered output can introduce head-of-line blocking: if the mapper for the first element is slow, subsequent results that have already finished must still wait for their turn to be emitted. Thus, the latency of the first element can affect when downstream receives later elements, even after later tasks finish.

This rule applies according to the encounter order provided by the source stream. With a source that inherently lacks encounter order, do not assume a stable business order. If order is required, use an ordered source and avoid dropping order with operations like `unordered()`.

## 5. Handling Exceptions from the Mapper

Because `mapper` has type `Function`, it cannot declare checked exceptions directly. If an I/O operation throws a checked exception, handle it inside the mapper and wrap it in an appropriate unchecked exception, or return a result type representing the error if business logic wants to continue processing other elements.

Example converting `IOException` into `UncheckedIOException`:

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.List;
import java.util.stream.Gatherers;

List<Document> documents = documentIds.stream()
        .gather(Gatherers.mapConcurrent(6, id -> {
            try {
                return documentClient.fetch(id);
            } catch (IOException exception) {
                throw new UncheckedIOException(
                        "Cannot fetch document " + id,
                        exception);
            }
        }))
        .toList();
```

By the API contract, if a mapper completes abnormally and its result's turn arrives to be emitted downstream, `mapConcurrent` rethrows the error as a `RuntimeException`; remaining tasks are then cancelled. Because output preserves encounter order, an error for a later element may only be observed once preceding elements allow the pipeline to advance to that position. Do not assume an error is always reported at the exact instant the corresponding mapper finishes.

If the application needs to translate the error into a service response or log it at an appropriate boundary, catch `RuntimeException` around the terminal operation such as `toList()`. Do not catch and swallow the error inside the mapper if that error is supposed to fail the pipeline.

Cancelling running tasks when downstream no longer needs additional elements is performed on a best-effort basis. Cancellation is not a transaction rollback and does not guarantee recalling a request already sent to a remote system. The mapper should use appropriate timeouts, release resources in `finally` or try-with-resources, and respect interruption if the underlying library supports that mechanism.

If the business requirement is to record errors per element and continue, do not let the mapper fail the entire pipeline. Return a result type such as `Result<Document>` with success and failure branches:

```java
import java.io.IOException;
import java.util.List;
import java.util.stream.Gatherers;

record FetchResult(String id, Document document, IOException error) {
    boolean succeeded() {
        return error == null;
    }
}

List<FetchResult> results = documentIds.stream()
        .gather(Gatherers.mapConcurrent(6, id -> {
            try {
                return new FetchResult(id, documentClient.fetch(id), null);
            } catch (IOException exception) {
                return new FetchResult(id, null, exception);
            }
        }))
        .toList();
```

In a real application, you can replace the illustrative record with your project's `Result`/`Either` type. Catch only exceptions that the application intentionally handles; do not catch `Throwable` to mask serious runtime errors.

## 6. Early Downstream Termination and Task Cancellation

A short-circuiting terminal or intermediate operation may not need all results. For example:

```java
List<UserProfile> firstTen = userIds.stream()
        .gather(Gatherers.mapConcurrent(
                8,
                userId -> profileClient.load(userId)))
        .limit(10)
        .toList();
```

Once downstream has received ten results, running tasks that are no longer needed will be attempted to be cancelled on a best-effort basis. Because the gatherer may have already launched additional mappers to maintain concurrency, do not infer that exactly ten mapper invocations were started. If every invocation incurs cost or irreversible side effects, consider limiting the input before the gatherer or designing a dedicated API for that operation.

## 7. Mappers Must Be Safe Under Concurrent Execution

Mappers may run concurrently on different virtual threads. Do not assume they are called sequentially or always run on the same thread. Ensure that you:

- Avoid writing to shared mutable variables without synchronization or thread-safe structures.
- Use HTTP clients, repositories, and connection pools with appropriate thread-safety guarantees.
- Do not use a shared `ArrayList` or `HashMap` to collect results inside the mapper. Return the result from the mapper and let downstream collect it.
- Avoid depending on the completion order or start timing of mappers.
- Set I/O timeouts and ensure responses/bodies/streams are closed after use.
- Minimize non-idempotent side effects, as application-level retries or re-running the pipeline may execute the operation multiple times.

Unsafe example:

```java
List<String> shared = new java.util.ArrayList<>();

ids.stream()
        .gather(Gatherers.mapConcurrent(8, id -> {
            String value = client.load(id);
            shared.add(value); // Multiple mappers concurrently modify ArrayList
            return value;
        }))
        .toList();
```

Safer example returning results directly from the mapper:

```java
List<String> values = ids.stream()
        .gather(Gatherers.mapConcurrent(8, client::load))
        .toList();
```

## 8. When to Use `mapConcurrent` vs. Another Approach?

| Need | Suitable Choice | Reason |
| --- | --- | --- |
| Lightweight, fast mapping, no concurrency needed | `map` | Simple, no concurrent tasks created |
| Many independent I/O operations, needing bounded concurrency and preserved order | `Gatherers.mapConcurrent` | Virtual threads, concurrency cap, and encounter order preserved |
| CPU-bound computation needing multiple cores | Benchmark with parallel stream or an appropriate executor | Virtual threads do not increase CPU capacity |
| Need per-task retries, timeouts, scheduling, cancellation, and custom error policies | `ExecutorService` or `CompletableFuture` with suitable orchestration | Finer-grained lifecycle control and error handling |
| Need to cap requests per second | Separate rate limiter, optionally combined with `mapConcurrent` | Concurrency cap is not a QPS cap |

`mapConcurrent` works best when mapper work is independent and primarily I/O-bound. If complex control is required—such as priorities, per-element retries, scheduling, or completion-order results—an explicit task orchestration mechanism can be easier to control.

## 9. Pre-Production Checklist

- [ ] `maxConcurrency` is greater than or equal to `1` and configured according to target service capacity.
- [ ] Concurrency limit is distinguished from requests-per-second quota.
- [ ] The mapper does not mutate shared mutable data without synchronization.
- [ ] Whether encounter order is needed has been decided, and head-of-line blocking cost is understood.
- [ ] Policy when a mapper fails is defined: fail the pipeline or return per-element errors.
- [ ] I/O operations have timeouts and release resources.
- [ ] Impact of best-effort cancellation and remote side effects has been considered.
- [ ] Latency, throughput, error counts, and connection pool pressure have been measured with realistic data.

## References

- [Gatherers — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html): signature and contract of `mapConcurrent`, ordering, virtual threads, errors, and cancellation.
- [Gatherers — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html): first stable version of the API, `Since: 24`.
- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485): goals and finalization status of Stream Gatherers in Java 24.
- [Stream Gatherers — Java SE 24 Developer's Guide](https://docs.oracle.com/en/java/javase/24/core/stream-gatherers.html): how to use built-in gatherers and apply `mapConcurrent`.
- [Virtual Threads — Java SE 27 Guide](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html): virtual threads model and considerations for I/O-waiting tasks.
