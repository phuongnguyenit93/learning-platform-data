# Gatherers.mapConcurrent and Limiting Concurrent Tasks

## Objective

A Stream pipeline typically processes elements one by one through intermediate operations such as `map`, `filter`, or `flatMap`. When each element requires calling a remote service, querying a database, or performing an I/O operation with latency, processing elements sequentially can significantly increase total waiting time.

`Gatherers.mapConcurrent(maxConcurrency, mapper)` allows running the mapping function for multiple elements simultaneously, with a cap on the number of tasks executing at once. The API uses virtual threads and preserves the output order according to the stream's order.

Key points to remember:

- `maxConcurrency` sets an upper bound on the number of concurrently running mapper invocations.
- The mapper is executed concurrently using virtual threads.
- For streams with an encounter order, results are still emitted in input order even if tasks complete out of order.
- When downstream no longer needs more elements, running tasks are requested to cancel on a best-effort basis.
- If a mapper completes abnormally and its result needs to be emitted downstream, the error is rethrown as a `RuntimeException` and remaining tasks are canceled.

`mapConcurrent` is an official API starting in JDK 24. In JDK 22, Gatherers was in preview under JEP 461; JDK 23 continued the preview under JEP 473. Examples in this lesson use the stable API from JDK 24 onward without enabling preview features.

## Why Limit the Number of Concurrent Tasks?

Suppose an application needs to load details for 100 customers from an HTTP service. If executed sequentially, the application sends the second request only after the first finishes. If each request takes 200 ms, total wait time can be roughly 20 seconds, excluding other overhead.

Launching all 100 requests at once can put heavy pressure on the target service, connection pool, memory, or account limits. We need a controlled level of concurrency, such as at most 8 in-flight requests.

`mapConcurrent` handles that situation:

~~~java
List<Customer> customers =
    customerIds.stream()
        .gather(Gatherers.mapConcurrent(
            8,
            customerRepository::load
        ))
        .toList();
~~~

In this example, each customer ID is passed to `customerRepository.load`. Multiple loads can occur simultaneously, yet the number of active mapper invocations never exceeds 8. When one task finishes, the pipeline can proceed to process the next element.

## Syntax and API Contract

Method signature:

~~~java
public static <T, R> Gatherer<T, ?, R> mapConcurrent(
    int maxConcurrency,
    Function<? super T, ? extends R> mapper
)
~~~

| Parameter | Meaning |
|---|---|
| `T` | Input element type |
| `R` | Output element type after mapping |
| `maxConcurrency` | Maximum number of mapper tasks executed concurrently |
| `mapper` | Function that takes one input element and produces a result |

Input preconditions:

- `maxConcurrency` must be greater than or equal to 1. If less than 1, the method throws `IllegalArgumentException`.
- `mapper` must not be `null`. If `null`, the method throws `NullPointerException`.
- The method returns a `Gatherer`, so it can be placed in a pipeline using `Stream.gather(...)`.

Example with numeric data:

~~~java
List<Integer> doubled =
    Stream.of(1, 2, 3, 4, 5)
        .gather(Gatherers.mapConcurrent(3, number -> number * 2))
        .toList();
~~~

Result:

~~~text
[2, 4, 6, 8, 10]
~~~

For very fast mappers such as integer multiplication, concurrent execution usually brings no meaningful benefit. More suitable scenarios are mappers with I/O wait time or independent operations with noticeable latency.

## Virtual Threads and How It Works

`mapConcurrent` executes the mapper using virtual threads. Virtual threads are JVM-managed threads with lower creation and blocking overhead than platform threads in many blocking I/O scenarios. When a virtual thread waits on a supported I/O operation, the JVM can release the underlying platform thread to do other work.

With `maxConcurrency = 8`, at most 8 mapper tasks are being processed at any one time. This is a concurrency limit on the operation, not a guarantee that the application creates strictly 8 virtual threads over the entire pipeline lifecycle.

The process can be visualized as follows:

~~~text
Input element
      |
      v
  mapConcurrent(3, mapper)
      |
      +---- task A ---- virtual thread
      |
      +---- task B ---- virtual thread
      |
      +---- task C ---- virtual thread
      |
      | When a task finishes, accept the next element
      v
Results in encounter order
~~~

Tasks are allowed to finish in any order. The gatherer coordinates results to preserve stream order.

### No Need to Call parallel()

You do not need to convert the stream into a parallel stream to use `mapConcurrent`:

~~~java
List<Response> responses =
    requests.stream()
        .gather(Gatherers.mapConcurrent(8, this::sendRequest))
        .toList();
~~~

`mapConcurrent` manages concurrent mapper execution on its own. Calling `.parallel()` is not required for this API to work.

Virtual threads are especially helpful for I/O-bound waiting tasks. For heavy CPU-bound computations, virtual threads do not increase CPU compute capacity. In that case, measure and choose a suitable CPU strategy, such as a parallel stream or an executor whose parallelism matches the processor core count.

## Result Order Is Preserved

An important characteristic of `mapConcurrent` is that it preserves stream order. The start and finish order of mapper invocations may differ, yet results are pushed downstream in encounter order.

For example, a stream with three elements:

~~~text
Input:         A     B     C
Duration:    300ms  50ms  80ms
Completion:    C     B     A
Output:        A     B     C
~~~

When the mapper takes longer to process A than B and C, tasks B and C can still finish earlier. However, the pipeline must wait for result A before emitting B and C to preserve order.

This keeps the correspondence between inputs and outputs intact. For instance, a list of customer IDs and the mapped list of profiles remain aligned at matching positions.

On the flip side, *head-of-line blocking* can occur: a slow earlier task delays emitting subsequent results even after they have finished. If order does not matter, re-evaluate business requirements and alternative approaches; do not assume `mapConcurrent` automatically drops ordering to maximize throughput.

## Practical Example: Bounded Concurrent HTTP Fetching

The example below sends synchronous HTTP requests to illustrate a mapper with I/O latency. `mapConcurrent(8, ...)` allows up to 8 `HttpClient.send` calls to execute concurrently.

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.List;
import java.util.concurrent.CompletionException;
import java.util.stream.Gatherers;

public class ConcurrentHttpFetch {

    private static String fetch(
            HttpClient client,
            URI uri
    ) {
        HttpRequest request = HttpRequest.newBuilder(uri)
            .GET()
            .build();

        try {
            return client.send(
                request,
                HttpResponse.BodyHandlers.ofString()
            ).body();
        } catch (InterruptedException e) {
            // Preserve interrupt status so the caller can detect it.
            Thread.currentThread().interrupt();
            throw new CompletionException(e);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    public static void main(String[] args) {
        HttpClient client = HttpClient.newHttpClient();

        List<URI> endpoints = List.of(
            URI.create("https://example.com/api/a"),
            URI.create("https://example.com/api/b"),
            URI.create("https://example.com/api/c"),
            URI.create("https://example.com/api/d"),
            URI.create("https://example.com/api/e"),
            URI.create("https://example.com/api/f")
        );

        List<String> bodies = endpoints.stream()
            .gather(Gatherers.mapConcurrent(
                8,
                uri -> fetch(client, uri)
            ))
            .toList();

        System.out.println("Received " + bodies.size() + " responses");
    }
}
~~~

In this example:

1. `HttpClient` is created once and reused across multiple requests.
2. Each URI is an input element.
3. The mapper calls `fetch` to send the request and read the response body.
4. Up to 8 mapper calls execute concurrently.
5. `toList()` is the terminal operation triggering pipeline execution.
6. The `bodies` list preserves the order corresponding to `endpoints`.

This example illustrates the concurrency mechanism. In real applications, configure timeouts, authentication, HTTP status code handling, connection limits, and retry policies appropriate for the target service.

## How to Choose maxConcurrency?

There is no single number that fits every application. A reasonable value depends on wait times, local resources, and target service limits.

| Factor | Impact on Choice |
|---|---|
| HTTP client or connection pool connection limit | Do not set concurrency higher than the pool's actual serving capacity without a clear reason. |
| Remote API limits | Respect provider quotas and concurrent request limits. |
| Database | Consider available connections and database load limits. |
| I/O wait time | Tasks that wait longer can leverage higher concurrency, but measure under real load. |
| Per-task memory | Each task may hold request, response, or buffer objects; increasing concurrency increases retained resources. |
| CPU-bound tasks | Increasing concurrency does not make the CPU compute faster and can increase resource contention. |

A practical rollout approach:

1. Start with a small limit, such as 4 or 8.
2. Measure throughput, latency, error rate, and resource usage.
3. Increase gradually if the system still has headroom.
4. Stop increasing when latency or error rate rises, or when the target service hits its limit.
5. Externalize the configured value so it can be tuned per deployment environment.

### Concurrency Is Not a Rate Limit

`maxConcurrency` limits the number of tasks running simultaneously. It does not limit the number of requests sent per second or per minute.

For instance, if each request finishes in 10 ms and the concurrency limit is 10, the application can still send many requests per second. If an API enforces a maximum of 100 requests/minute, simply setting `maxConcurrency(10)` does not guarantee compliance with that quota.

When a rate limit is needed, combine it with a time-based rate-limiting mechanism, token bucket, request scheduler, or limits provided by the network client/library.

## Task Cancellation When Downstream Needs No More Data

Some terminal operations can stop early, such as `findFirst`, `anyMatch`, or `limit`. When downstream no longer wants additional elements, `mapConcurrent` attempts to cancel running tasks on a best-effort basis.

Example:

~~~java
Optional<String> firstAvailable =
    endpoints.stream()
        .gather(Gatherers.mapConcurrent(8, this::fetchStatus))
        .filter(this::isHealthy)
        .findFirst();
~~~

Once downstream finds a matching element and needs no more input, the remaining tasks are requested to cancel.

Understand the limitations clearly:

- Cancellation is best effort; there is no guarantee that all running operations stop immediately.
- The mapper may have already sent a request or caused side effects before receiving the cancellation signal.
- A native call, library call, or I/O operation that does not respond to interruption may continue running.
- For cancelable operations, use APIs that support interruption or dedicated timeout/cancel mechanisms.

Therefore, mappers should favor producing values and minimize irreversible side effects. If a mapper submits payment commands, writes data, or creates remote resources, ensure idempotency and independent state handling.

## Exception Handling in the Mapper

The mapper takes a `Function`, so it cannot declare checked exceptions in its signature. If an inner operation throws a checked exception, convert it into an appropriate unchecked exception, such as `UncheckedIOException` or `CompletionException`.

By API contract, if a mapper task completes abnormally and its result needs to be pushed downstream, the corresponding exception is rethrown as a `RuntimeException`. Afterward, the remaining tasks are canceled.

Example:

~~~java
List<String> contents =
    paths.stream()
        .gather(Gatherers.mapConcurrent(4, path -> {
            try {
                return Files.readString(path);
            } catch (IOException e) {
                throw new UncheckedIOException(e);
            }
        }))
        .toList();
~~~

If a file cannot be read, the pipeline fails rather than silently skipping that file. If business logic requires skipping errors, handle them explicitly inside the mapper and return a result type representing success/failure, such as a `LoadResult` record.

Do not swallow all exceptions and return `null`; doing so makes errors hard to distinguish from missing data and can cause failures in subsequent steps.

## Concurrent Mappers Must Be Thread-Safe

Because the mapper can be invoked concurrently on multiple virtual threads, treat it as a function that may be called simultaneously by many threads.

Do:

- Use local variables for per-invocation temporary data.
- Use shared clients or repositories if their API documentation confirms they are thread-safe.
- Avoid writing to shared collections or mutable variables without proper synchronization.
- Do not rely on mapper execution order to update business state.
- Keep operations independent across elements whenever possible.

Unsafe example:

~~~java
List<String> results = new ArrayList<>();

List<String> values =
    inputs.stream()
        .gather(Gatherers.mapConcurrent(8, input -> {
            String result = process(input);
            results.add(result); // Multiple mappers may write concurrently.
            return result;
        }))
        .toList();
~~~

An auxiliary collection is unnecessary in this example because `toList()` already collects pipeline results in encounter order:

~~~java
List<String> values =
    inputs.stream()
        .gather(Gatherers.mapConcurrent(8, this::process))
        .toList();
~~~

If shared state is genuinely required, choose a thread-safe data structure or proper synchronization and evaluate contention costs. Passing results through the pipeline instead of introducing side effects is best.

## Comparing map, parallel, and mapConcurrent

| Approach | Characteristics | When to Consider |
|---|---|---|
| `stream.map(mapper)` | Sequential mapping on a sequential stream | Fast mapper, small data, or simple execution order needed |
| `stream.parallel().map(mapper)` | Parallel processing via the parallel stream mechanism | CPU-bound work that can be split and combined efficiently |
| `stream.gather(Gatherers.mapConcurrent(n, mapper))` | Mapper runs concurrently on virtual threads with limit `n`; preserves result order | Many independent tasks, typically involving I/O wait time |

`mapConcurrent` is not a drop-in replacement for every use of `parallel().map()`. Choose based on the nature of the work: I/O waiting, CPU computation, ordering requirements, service limits, and error handling.

## Common Mistakes

| Mistake or Assumption | Resolution |
|---|---|
| Setting `maxConcurrency` to 0 or a negative number | Use a positive integer; the API throws `IllegalArgumentException` if less than 1. |
| Assuming results arrive in completion order | Results preserve the stream's encounter order. |
| Thinking concurrency equals requests per second | Add a rate limiter if throughput rate must be capped. |
| Maximizing concurrency to always go faster | Measure service load, connection pool, memory, and latency before increasing. |
| Using a mapper with unsafe mutable state | Isolate state per invocation or use thread-safe mechanisms. |
| Assuming `findFirst()` immediately cancels all remaining tasks | The API only attempts best-effort cancellation; the mapper must respond to cancellation. |
| Using it for heavy CPU-bound math without benchmarking | Evaluate parallel streams or an executor sized to CPU cores. |
| Swallowing exceptions and returning null | Represent errors explicitly or throw an appropriate unchecked exception. |

## Adoption Checklist

- [ ] Mapper processes each element independently and can run concurrently.
- [ ] `maxConcurrency` is a positive number suited to resource limits.
- [ ] Whether results need to preserve encounter order has been determined.
- [ ] Timeouts and error handling are in place for I/O operations.
- [ ] Mapper does not unsafely mutate shared mutable state.
- [ ] Cancelable tasks respond to interruption or have a dedicated cancellation mechanism.
- [ ] Concurrency limit is distinguished from request rate limit.
- [ ] Project uses JDK 24 or later to use the official API without preview flags.

## References

- [JEP 461 – Stream Gatherers (Preview in JDK 22)](https://openjdk.org/jeps/461)
- [JEP 473 – Stream Gatherers (Second Preview in JDK 23)](https://openjdk.org/jeps/473)
- [JEP 485 – Stream Gatherers (Final in JDK 24)](https://openjdk.org/jeps/485)
- [Gatherers.mapConcurrent – Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html)
- [Gatherer – Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html)
- [Virtual Threads – Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html)
