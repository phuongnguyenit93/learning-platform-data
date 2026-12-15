# Blocking I/O and Its Impact on the Common Pool in Parallel Streams (Java 8+)

## 1. Problem and objectives

**Parallel Stream** can split data into multiple chunks for concurrent processing. When elements require substantial independent CPU computation, this can bring benefits. However, if the mapper must wait on **blocking I/O** such as synchronous HTTP, JDBC queries, slow socket or file reads, the thread running the mapper is held during the wait. **parallel() does not automatically turn synchronous I/O calls into asynchronous ones.**

In common JDK implementations, Parallel Streams may use **ForkJoinPool.commonPool()**, a pool shared among components in the JVM. If many workers are held by blocking I/O, other tasks sharing the pool can slow down, even if they only do CPU processing.

After this lesson, you can explain that mechanism, identify the limits of worker compensation, and choose when to use sequential streams, dedicated executors, async APIs, or virtual threads. The lesson focuses on knowledge still applicable in modern Java; features available only from Java 21 are explicitly noted.

## 2. Parallel Streams and the common pool

~~~java
int squares = java.util.stream.IntStream.rangeClosed(1, 4)
        .parallel()
        .map(n -> n * n)
        .sum(); // 30
~~~

In this example, the result is **1 + 4 + 9 + 16 = 30**. The squaring operations are independent and pure CPU; the software can split work and combine results.

**ForkJoinPool** is an ExecutorService optimized for splitting work into small tasks. It uses **work stealing**: an idle worker can take work from another worker. **ForkJoinPool.commonPool()** is a shared pool that components within the same JVM can use.

~~~text
                         Single JVM
                             |
        +--------------------+--------------------+
        |                    |                    |
   Parallel Stream     CompletableFuture      ForkJoinTask
    (typical)           default async       using common pool
        |                    |                    |
        +--------------------+--------------------+
                             |
                    ForkJoinPool.commonPool()
                             |
                       Shared workers
~~~

This is a **common implementation model**, not a contract guaranteeing that every parallel stream in every context runs in a fixed pool. **Stream.parallel() does not take an Executor parameter.** Do not assume worker names, thread counts, or lambda execution order.

**commonPool().getParallelism()** returns *target parallelism*, not HTTP/JDBC connection counts or safe concurrent request levels. This value also depends on CPU resources, configuration, and JVM environment.

## 3. Distinguishing CPU-bound vs. I/O-bound

| Work type | What does the thread do? | Examples | Usually suitable organization |
| --- | --- | --- | --- |
| CPU-bound | Performs computation | Independent math, pure data transformation | Consider Parallel Stream after benchmarking |
| Blocking I/O | Waits for external source to complete | Sync HTTP, JDBC, sockets, slow file reads | Dedicated executor or virtual threads depending on context |
| Asynchronous I/O | API returns future completion | HttpClient.sendAsync | Coordinate futures, timeouts, and concurrency level |
| Mixed workload | Both waits on I/O and computes CPU | Load data then process | Define limits for each phase |

The following illustrative snippet **is not a standalone program** because repository and Item are only examples:

~~~java
List<Item> items = ids.parallelStream()
        .map(repository::findById)
        .collect(Collectors.toList());
~~~

If **findById** runs a synchronous DB query, the worker executing the mapper must wait. **Do not equate running in parallel with non-blocking threads.**

## 4. What happens when workers are held by I/O?

~~~text
Worker A: [ HTTP call ] ...... waiting ...... [ resume ]
Worker B: [ JDBC call ] ...... waiting ...... [ resume ]
Worker C: [ socket ] ......... waiting ...... [ resume ]
                  |
          Other tasks wait for workers
~~~

When multiple workers are held:

- **Throughput** can drop because fewer tasks complete per second.
- **Latency** increases because other tasks may have to wait.
- **p95/p99** can degrade when slow I/O calls cause bottlenecks.
- **Unrelated** components sharing the common pool can be affected.
- If a running task waits on a Future that the same pool must execute to complete, there is a risk of lack of progress or prolonged waiting.

Visual example: **12** independent tasks, each holding a worker for **200 ms**, at most **4** concurrent. If split into three ideal waves, ignoring overhead, total time is about **3 × 200 ms = 600 ms**. This is a **hypothetical model**, not a prediction of real ForkJoinPool worker counts or latency.

Blocking I/O in a Parallel Stream does not automatically cause deadlock or always run slower than sequential. The issue is resource utilization and isolation under rising load.

## 5. Does ForkJoinPool automatically compensate workers?

ForkJoinPool has mechanisms to support progress of fork/join tasks and the **ForkJoinPool.managedBlock(ManagedBlocker)** API. When a blocking call is properly integrated into this protocol, the pool **may** add spare workers to maintain parallelism within allowed limits.

However, API documentation states clearly: **there is no guarantee of worker compensation for unmanaged I/O or synchronization**. A synchronous HTTP/JDBC call or **Thread.sleep** inside a mapper does not automatically become managed blocking.

~~~text
Fork/join or properly coordinated ManagedBlocker
    -> pool may compensate workers

Unmanaged blocking HTTP/JDBC/sleep
    -> no guarantee of compensating enough workers
~~~

**ManagedBlocker** remains a current API. It has **isReleasable()** and **block()** methods that must be implemented properly. It is an advanced tool for fork/join code, not a default fix for all I/O pipelines. For external service I/O, choosing a dedicated executor or async API is usually clearer.

## 6. Complete Java program: simulating blocking I/O

To run without depending on network or DB, **Thread.sleep(40)** is used to simulate a waiting operation. This **is not an HTTP/JDBC performance measurement**.

Create file **BlockingIoCommonPoolDemo.java**:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

public class BlockingIoCommonPoolDemo {
    static String simulatedIo(int id) {
        try {
            Thread.sleep(40);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted while waiting", ex);
        }
        return "item-" + id;
    }

    public static void main(String[] args) {
        List<Integer> ids = Arrays.asList(1, 2, 3, 4);

        List<String> viaParallelStream = ids.parallelStream()
                .map(BlockingIoCommonPoolDemo::simulatedIo)
                .collect(Collectors.toList());

        ExecutorService ioExecutor = Executors.newFixedThreadPool(4);
        List<String> viaDedicatedPool;
        try {
            List<CompletableFuture<String>> futures = ids.stream()
                    .map(id -> CompletableFuture.supplyAsync(
                            () -> simulatedIo(id), ioExecutor))
                    .collect(Collectors.toList());

            viaDedicatedPool = futures.stream()
                    .map(CompletableFuture::join)
                    .collect(Collectors.toList());
        } finally {
            ioExecutor.shutdown();
        }

        int cpuSum = IntStream.rangeClosed(1, 4)
                .parallel()
                .map(n -> n * n)
                .sum();

        System.out.println("parallel stream: " + viaParallelStream);
        System.out.println("dedicated I/O: " + viaDedicatedPool);
        System.out.println("CPU sum: " + cpuSum);
    }
}
~~~

Compile and run with Java 17+:

~~~bash
javac BlockingIoCommonPoolDemo.java
java BlockingIoCommonPoolDemo
~~~

Verified stdout:

~~~text
parallel stream: [item-1, item-2, item-3, item-4]
dedicated I/O: [item-1, item-2, item-3, item-4]
CPU sum: 30
~~~

The sample uses APIs available since Java 8; the code uses no preview features.

## 7. Analyzing the example: same result, different worker management

### 7.1. Parallel Stream containing a blocking operation

~~~java
List<String> viaParallelStream = ids.parallelStream()
        .map(BlockingIoCommonPoolDemo::simulatedIo)
        .collect(Collectors.toList());
~~~

Each mapper waits 40 ms. In an implementation using the common pool, the worker executing the mapper can be held while waiting. The result is still right: the List source has an encounter order and **Collectors.toList()** preserves element order. However, **mapper completion order is not necessarily input order**.

### 7.2. Separating waiting tasks onto a dedicated ExecutorService

~~~java
ExecutorService ioExecutor = Executors.newFixedThreadPool(4);

List<CompletableFuture<String>> futures = ids.stream()
        .map(id -> CompletableFuture.supplyAsync(
                () -> simulatedIo(id), ioExecutor))
        .collect(Collectors.toList());
~~~

**ids.stream()** simply submits work sequentially, while the dedicated executor decides what runs concurrently. **You do not need parallelStream() to submit tasks into an executor that already supports concurrency.**

~~~java
List<String> results = futures.stream()
        .map(CompletableFuture::join)
        .collect(Collectors.toList());
~~~

**join()** in the example is called from the main thread; main waits for each future in turn and reassembles results in input order. Which order tasks complete in does not affect the resulting List. **shutdown()** closes the executor to new tasks after Futures have been joined on the success path.

The key point is **controlling the pool serving I/O**, not just changing Stream syntax. In real systems you need timeouts, cancellation, error handling, and application-scoped executor lifecycles.

**Limitation:** **Executors.newFixedThreadPool(4)** limits the worker count, yet by default its queue can grow very large. Do not submit hundreds of thousands of I/O tasks into an executor and hold all futures unboundedly. Apply bounded queues, batching, or backpressure matching the target resource.

## 8. Default CompletableFuture may still use the common pool

~~~java
// Form without specifying Executor:
CompletableFuture<String> first =
        CompletableFuture.supplyAsync(() -> simulatedIo(1));

// Form explicitly specifying Executor:
CompletableFuture<String> second =
        CompletableFuture.supplyAsync(
                () -> simulatedIo(1), ioExecutor);
~~~

This is an **illustrative** snippet placed inside a class with an active simulatedIo method and ioExecutor variable.

Async methods of CompletableFuture that do not accept an Executor **typically run on ForkJoinPool.commonPool()**; API documentation notes exceptions for certain low-parallelism configurations. Therefore, do not treat this as an absolute rule in every environment. If you call **supplyAsync** to wrap sync I/O without passing an Executor, you may still share resources with Parallel Streams.

**Do not create a new pool for every element or every HTTP request.** A dedicated pool should belong to a component's lifecycle, be bounded, and shut down at the proper time.

## 9. Choosing tools by work type

| Need | Suggestion | What to verify |
| --- | --- | --- |
| Independent CPU computation, sufficiently large work | Parallel Stream | Associativity of reduction, benchmark |
| A few simple I/O calls, no concurrency needed | Sequential Stream or loop | Readability, timeouts |
| Lots of blocking I/O, bounded platform threads | Dedicated ExecutorService + Future/CompletableFuture | Queue size, errors, resource lifecycle |
| HTTP client supporting non-blocking API | HttpClient.sendAsync | Request limits and callbacks |
| Many I/O-waiting tasks on Java 21+ | Virtual threads | Scalability, connection limits, quotas |
| Fork/join with actively managed blocking step | ManagedBlocker | block/isReleasable contract |

A Parallel Stream with blocking I/O is not automatically broken; the main issue is whether it uses shared resources uncontrollably and achieves required throughput/latency under real load.

## 10. Asynchronous I/O: HttpClient.sendAsync since Java 11

**HttpClient.sendAsync(...)** returns **CompletableFuture<HttpResponse<T>>**, so the calling thread does not have to block for the entire response time.

Illustrative example (**uri** is an existing valid URI; requires importing **java.net.http** and **java.time.Duration**):

~~~java
HttpClient client = HttpClient.newHttpClient();

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();

CompletableFuture<String> body = client
        .sendAsync(request, HttpResponse.BodyHandlers.ofString())
        .thenApply(HttpResponse::body);
~~~

This **is not a standalone program**. In real applications check endpoints, errors, timeouts, and request limits. Do not assume **thenApply** always runs on a separate thread; executor/continuation depends on contract and invocation.

**CompletableFuture.allOf** can coordinate multiple futures. Calling **join/get** to wait for results can still block the calling thread. Do not create dependencies where all workers in one pool wait on a task not yet executed by that very same pool.

**orTimeout(...)** (Java 9+) can complete a future with a timeout error; this **does not automatically guarantee** the underlying I/O call has been cancelled. Network timeouts and cancellation must be configured/checked on the real I/O API.

## 11. Java 21+ Virtual threads: modern way to organize blocking I/O

**Virtual threads** are an official feature since Java 21. They are lightweight threads scheduled by the JVM onto carrier threads (platform threads). When a virtual thread executes a supported blocking operation, the JVM can typically park the virtual thread and return the carrier to other work.

Virtual threads are useful for many tasks that are **mostly waiting on I/O**. They help improve scalability/throughput without holding a platform thread for each waiting request. **They do not make a single HTTP/SQL call faster by itself.**

Principles that still apply:

- One virtual thread per task; **do not create a fixed pool to reuse virtual threads** like platform threads.
- Still bound DB connections, API quotas, memory, timeouts, and in-flight tasks.
- They do not automatically turn Parallel Streams into a separate I/O mechanism.
- Some native/foreign blocking calls may pin a carrier; observe according to the JVM/libraries used.

### Runnable Java 21+ code

Create file **VirtualIoDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class VirtualIoDemo {
    static String simulatedIo(int id) throws InterruptedException {
        Thread.sleep(30);
        return "item-" + id;
    }

    public static void main(String[] args) throws Exception {
        List<Integer> ids = List.of(1, 2, 3);
        List<String> results = new ArrayList<>();

        try (ExecutorService executor =
                Executors.newVirtualThreadPerTaskExecutor()) {

            List<Future<String>> futures = new ArrayList<>();
            for (int id : ids) {
                futures.add(executor.submit(() -> simulatedIo(id)));
            }

            for (Future<String> future : futures) {
                results.add(future.get());
            }
        }

        System.out.println("virtual I/O: " + results);
    }
}
~~~

Compile and run on JDK 21 or later:

~~~bash
javac VirtualIoDemo.java
java VirtualIoDemo
~~~

Stdout:

~~~text
virtual I/O: [item-1, item-2, item-3]
~~~

One virtual thread is created per task. **Future.get()** in main retrieves results in futures order, even though actual completion order may differ. **try-with-resources** closes the executor under its current contract. This simulates waiting via sleep and does not prove network or DB speed.

## 12. Concurrency, quotas, queues, and backpressure

Limiting worker count **does not mean** limiting requests to a safe level. A DB may allow only a certain number of connections, or an API may have rate limits. Pay attention to:

1. JDBC/HTTP client connection counts and connection wait times.
2. Quotas/rate limits and in-flight request counts.
3. Queue size; fixed platform thread pools can still queue too much work.
4. Timeouts, retry/backoff, cancellation, and policies when dependencies fail.
5. Memory for requests/responses/futures when a large batch is unfinished.
6. Executor lifecycle and application shutdown mechanism.

**ThreadPoolExecutor** can use bounded queues and rejection policies as needed. With virtual threads, use resource limits such as connection pools or **Semaphore** when no corresponding limit exists; remember to release in finally and handle interruption. No need to try limiting virtual threads like a fixed platform thread pool.

## 13. Timeouts and error handling while waiting

When making blocking I/O calls, specify timeouts at the HTTP/DB/socket layer. **Future.join()** can throw **CompletionException** when a task fails; do not assume all succeed. **Future.cancel()** or future timeouts are not guaranteed to cancel all underlying I/O.

The runnable program snippet handles interrupts as follows:

~~~java
static String simulatedIo(int id) {
    try {
        Thread.sleep(40);
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException("Interrupted while waiting", ex);
    }
    return "item-" + id;
}
~~~

When catching InterruptedException, the method restores the interrupted flag and then rethrows an error. This is an example of not swallowing interruption; the application's error policy must be explicit. Do not use **Thread.sleep** in production hoping to throttle speed: design proper limiters/backpressure.

## 14. Common mistakes

- **Assuming parallel() opens one thread per element:** Stream only selects parallel mode; worker counts and scheduling are not promised in advance.
- **Wrapping sync I/O with supplyAsync without passing an Executor:** may still contend for the common pool.
- **Waiting on a Future inside workers whose Future depends on the same pool:** can raise latency or cause lack of progress.
- **Tuning java.util.concurrent.ForkJoinPool.common.parallelism as a general fix:** changes JVM-wide scope, affects other components, and does not eliminate the blocking nature of I/O.
- **Relying on running a Parallel Stream inside a custom ForkJoinPool as choosing the pool by contract:** Stream.parallel() provides no Executor parameter; pick APIs with Executor overloads when explicit control is needed.
- **Calling shutdown() or shutdownNow() to stop commonPool:** per API, those calls do not stop the common pool; only shut down executors you own.
- **Writing shared mutable variables from map/forEach:** race risk; lambdas should be stateless and non-interfering.
- **Believing lambda log order is data order:** execution order may differ from encounter order; the resulting List from an ordered Stream with a proper collector can still preserve order.
- **Believing virtual threads remove connection/rate limits:** no; they mainly reduce the cost of waiting on platform threads.

## 15. Observing and verifying under real load

Low CPU does not mean the system is not I/O-bottlenecked. Observe:

| Signal | How to use |
| --- | --- |
| Latency p95/p99 | Inspect tail latency when dependencies slow down |
| Throughput and queue depth | See if work is piling up |
| HTTP/JDBC latency, connection saturation | Find external service bottlenecks |
| Thread dumps/stack traces | Identify which API workers are blocking on |
| Active/queued commonPool estimates | Observe pool load and queue status |
| Pending future counts, memory/GC | Detect creating too many concurrent tasks |

Instantaneous metrics can be read via API:

~~~java
ForkJoinPool pool = ForkJoinPool.commonPool();

int parallelism = pool.getParallelism();
int active = pool.getActiveThreadCount();
int queued = pool.getQueuedSubmissionCount();
~~~

This is an **illustrative snippet** requiring java.util.concurrent.ForkJoinPool, placed inside a method/class. Numbers are instantaneous/estimates and have no fixed stdout.

Use Java Flight Recorder (JFR), thread dumps, tracing, profilers, and client metrics to find where waiting occurs. Benchmark with the same data, timeouts, and test services across sequential, parallelStream, dedicated executors, async APIs, and virtual threads (if JDK 21+ is available). Measure error rate, throughput, p95/p99, and verify correctness. **A single four-element run is not enough to decide production optimizations.**

## 16. Practice and answers

**Question 1.** Why can a Parallel Stream performing synchronous HTTP reads slow down other CPU tasks?

**Answer:** Some workers may wait on HTTP. If those workers belong to the common pool, other tasks sharing the pool may have to wait. ForkJoinPool does not guarantee worker compensation for unmanaged blocking I/O.

**Question 2.** Does simply switching to CompletableFuture.supplyAsync without specifying an Executor isolate I/O?

**Answer:** Not necessarily; default async typically uses the common pool. If isolation is needed, choose the overload passing a dedicated executor or an appropriate async/virtual-thread model.

**Question 3.** Does a fixed thread pool with 4 workers limit all pending work to at most 4?

**Answer:** No. Running workers are four, but the queue can grow large. Bounded queues, batching, or backpressure are needed.

**Question 4.** There are 12 tasks waiting 200 ms each, at most 4 per wave; in an ideal model, how long does it take?

**Answer:** Three waves, **600 ms**, ignoring overhead. This is not a real runtime prediction.

**Question 5.** Do virtual threads speed up a single SQL query?

**Answer:** Not automatically. They allow serving many I/O-waiting tasks without holding a dedicated platform thread per task; SQL and DB connections still have limits.

**Question 6.** Is a CompletableFuture timeout guaranteed to cancel a socket operation?

**Answer:** No. Timeouts and cancellation must be designed per real HTTP/JDBC/socket contracts.

## 17. Key takeaways

1. **Parallel Streams suit independent CPU-bound work** when there is enough work and benchmarks confirm it.
2. **Blocking I/O can hold common pool workers**, interfering with other work sharing the resource.
3. **ForkJoinPool does not guarantee automatic worker compensation for unmanaged blocking I/O**; ManagedBlocker is a specialized mechanism.
4. **Default async CompletableFuture typically uses the common pool**; pass an executor if waiting workloads need isolation.
5. **HttpClient.sendAsync (Java 11+)** and **virtual threads (Java 21+)** are current approaches depending on needs.
6. **Virtual threads help scale waiting workloads**, not replace connection limits, quotas, timeouts, and backpressure.
7. Evaluate by correctness, throughput, p95/p99 latency, and real resources; do not infer performance solely from demos.

### Still-applicable official Java documentation

- ForkJoinPool: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ForkJoinPool.html
- CompletableFuture: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html
- Stream package: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/stream/package-summary.html
- ExecutorService: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html
- HttpClient: https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.html
- Virtual Threads: https://docs.oracle.com/en/java/javase/25/core/virtual-threads.html
