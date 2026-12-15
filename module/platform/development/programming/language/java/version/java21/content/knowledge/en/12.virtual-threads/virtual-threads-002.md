# The problem of scaling concurrency for I/O-bound workloads

## Objective

Server applications often receive many requests simultaneously. Each request may need to call a database, read a file, send an HTTP request, or wait for an external service to respond. During I/O waits, the CPU may be nearly idle, yet the execution flow still needs to be maintained to continue when data becomes ready.

If each request occupies a platform thread throughout its processing lifecycle, the number of concurrent requests is limited by the operating system's cost of creating and maintaining threads. Java 21 provides **virtual threads** to preserve the familiar sequential, blocking processing model while allowing applications to sustain a large number of I/O-waiting tasks at a lower thread cost.

This lesson analyzes the problem of I/O-bound workloads, how virtual threads change concurrency capacity, how to use the Java 21 API, and the limits to account for when bringing them into real-world applications.

## 1. What are the characteristics of I/O-bound workloads?

A web request can go through several steps:

1. Receive the request and validate input data.
2. Call the database to read information.
3. Call another HTTP service.
4. Combine results and return a response.

During database or HTTP service calls, the application typically has to wait for results. Wait time can be much longer than the CPU time actually used to process data.

This is an **I/O-bound** workload: processing capacity is significantly governed by wait times for I/O operations, networking, or dependent services. Examples:

- An API gateway calling multiple downstream services.
- Applications reading/writing files or object storage.
- Web servers querying a database on each request.
- Tasks sending requests to payment systems, search engines, or internal services.

I/O-bound workloads differ from **CPU-bound** workloads. A CPU-bound task spends most of its time performing computation, encryption, compression, or image processing. In this case, CPU is the primary limiting resource; creating more threads does not make the CPU compute faster.

## 2. Limitations of the one-request-per-platform-thread model

In the traditional thread-per-request model, the server assigns each active request to a platform thread. A platform thread maps to an operating system thread, so each thread carries corresponding resource and management costs.

When a request performs blocking I/O, the platform thread typically enters a waiting state. Even though it does not use CPU during that time, the thread still exists and occupies resources. If the number of concurrent requests rises high, the application can encounter issues:

- **Thread count limit:** the operating system and JVM cannot create unlimited platform threads.
- **Memory:** each thread requires a stack and management metadata; total cost scales with thread count.
- **Scheduling:** too many threads increase scheduling overhead and can increase context switching.
- **Request queuing:** if a thread pool has only a finite number of workers, new requests must wait until a worker becomes free.
- **Difficult pool tuning:** increasing pool size can shift pressure onto memory, the operating system, or dependent services.

For example, a service has 200 platform threads and each request waits on an external service for several seconds. When all 200 threads are waiting, the next request may have to wait even though the CPU still has plenty of idle time.

This does not mean thread pools are wrong. Platform thread pools remain useful for CPU-bound workloads, resource limiting, and tasks requiring a fixed number of workers. The problem arises when using a small number of platform threads to represent very many requests with long I/O wait times.

## 3. How virtual threads change thread usage

A virtual thread is a thread managed by the JVM. Many virtual threads can be scheduled to run on a smaller number of platform threads, known as *carrier threads*.

With blocking operations where the JDK supports unmounting, when a virtual thread has to wait, the JVM can temporarily unmount the virtual thread from its carrier thread. The carrier thread is then used to run another virtual thread. When the wait operation completes, the virtual thread can be scheduled to resume running.

As a result, an application can create very many virtual threads for tasks with wait times without holding a dedicated platform thread for each task for the entire wait duration.

```mermaid
flowchart TB
    subgraph P[Traditional platform threads]
        R1[Request 1] --> T1[Platform thread 1]
        R2[Request 2] --> T2[Platform thread 2]
        R3[Request 3] --> T3[Platform thread 3]
        T1 --> W1[Waits on I/O still holding thread]
        T2 --> W2[Waits on I/O still holding thread]
        T3 --> W3[Waits on I/O still holding thread]
    end
    subgraph V[Virtual threads]
        A[Request A] --> VA[Virtual thread A]
        B[Request B] --> VB[Virtual thread B]
        C[Request C] --> VC[Virtual thread C]
        VA --> S[Carrier thread scheduler]
        VB --> S
        VC --> S
        S --> U[Unmounts virtual thread during supported I/O wait]
    end
```

The diagram illustrates the scheduling idea: a waiting virtual thread can yield its carrier so another virtual thread can continue. This is a mechanism that increases concurrency capacity, not a way to make an individual I/O operation complete faster.

## 4. Creating one virtual thread per task

In Java 21, a convenient way to run many independent tasks is using `Executors.newVirtualThreadPerTaskExecutor()`. This executor creates one virtual thread for each submitted task.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

class VirtualThreadTaskExample {
    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {

            Future<String> first = executor.submit(() -> loadProfile("user-101"));
            Future<String> second = executor.submit(() -> loadProfile("user-202"));

            System.out.println(first.get());
            System.out.println(second.get());
        }
    }

    private static String loadProfile(String userId) throws InterruptedException {
        // Represents an I/O wait operation in the example.
        Thread.sleep(500);
        return "Profile of " + userId;
    }
}
```

`Thread.sleep()` here only simulates a wait duration, not an actual I/O operation. When run, each task executes on its own virtual thread. `Future.get()` waits for the result sequentially in the example; while waiting, the thread calling `get()` may block according to the program's control flow.

`ExecutorService` is used in try-with-resources. When exiting the block, `close()` initiates executor shutdown and waits for submitted tasks to complete. This lifecycle management prevents tasks from continuing to run outside the scope intended by the application.

You can create a virtual thread directly when you only need to run a single task:

```java
class DirectVirtualThreadExample {
    public static void main(String[] args) throws InterruptedException {
        Thread thread = Thread.startVirtualThread(() -> {
            System.out.println("Running on virtual thread: "
                    + Thread.currentThread());
        });

        thread.join();
    }
}
```

With many requests or tasks, `newVirtualThreadPerTaskExecutor()` generally expresses the one-task-per-virtual-thread model clearly and helps centralize lifecycle management.

This executor is not a pool with a bounded number of workers: each submitted task gets a new virtual thread. Therefore, it does not automatically limit the number of waiting requests or operations accessing a dependency. Set admission limits, timeouts, and backpressure at the layer appropriate for the application.

## 5. Example with blocking HTTP I/O

Virtual threads allow writing code that calls APIs in a familiar blocking style. The following example sends multiple HTTP requests concurrently using `HttpClient.send()`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

class ConcurrentHttpRequests {
    private static final HttpClient CLIENT = HttpClient.newHttpClient();

    private static String fetch(URI uri) throws Exception {
        HttpRequest request = HttpRequest.newBuilder(uri).GET().build();
        HttpResponse<String> response = CLIENT.send(
                request, HttpResponse.BodyHandlers.ofString());
        return response.body();
    }

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {
        List<URI> endpoints = List.of(
                URI.create("https://example.com/api/profile/101"),
                URI.create("https://example.com/api/profile/202"),
                URI.create("https://example.com/api/profile/303")
        );

        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            List<Future<String>> results = endpoints.stream()
                    .map(uri -> executor.submit(() -> fetch(uri)))
                    .toList();

            for (Future<String> result : results) {
                System.out.println(result.get());
            }
        }
    }
}
```

The URLs above are illustrative addresses only; real applications replace them with their own endpoints. `send()` is a synchronous API so code can be read sequentially, while each call runs in its own virtual thread. When a request waits on network I/O on JDK-supported execution paths, the carrier thread can be used for other work.

In this example, `fetch()` declares `throws Exception` to keep the illustration concise. In real applications, you should declare and handle `IOException`, `InterruptedException`, timeouts, HTTP status codes, and business errors specifically. Do not ignore interrupts if the task needs to support cancellation.

## 6. Virtual threads increase concurrency, not dependent system capacity

Virtual threads reduce the cost of maintaining many waiting tasks. They do not increase the number of connections a database allows, do not increase an external service's request limit, and do not make the network faster.

For example, if an application creates 20,000 virtual threads and all of them access a database that only allows 100 connections, the database connection pool still issues only the configured number of connections. The remaining tasks will wait to acquire a connection or could cause overload if the system is uncontrolled.

Therefore, it is important to distinguish:

- **Concurrency:** the number of tasks that can be in progress at the same time.
- **Throughput:** the number of tasks completed per unit of time.
- **Latency:** the time a task takes to complete.
- **Dependency capacity:** the limit that a database, external API, connection pool, or other service can serve.

Virtual threads primarily help increase the ability to sustain concurrency at lower cost in I/O-waiting workloads. Throughput and latency still depend on response times, CPU capacity, dependent service limits, and application design.

## 7. Limiting concurrency at dependent resources

You should not use the number of platform threads as the sole limiting mechanism for a database or external service. With virtual threads, there can be very many waiting tasks; the application needs to limit constrained resources directly.

Example of using `Semaphore` to allow at most 20 concurrent tasks into a region calling a limited service:

```java
import java.util.concurrent.Semaphore;

class DownstreamConcurrencyLimit {
    private static final Semaphore PERMITS = new Semaphore(20);

    static String callDownstream() throws InterruptedException {
        PERMITS.acquire();
        try {
            return performBlockingCall();
        } finally {
            PERMITS.release();
        }
    }

    private static String performBlockingCall() throws InterruptedException {
        // Replace with an actual database or external service call.
        Thread.sleep(300);
        return "completed";
    }
}
```

`Semaphore` limits the number of concurrent tasks in the protected resource region. A virtual thread can wait for a permit without occupying a platform thread for the entire wait time. In real applications, prefer connection management mechanisms or concurrency limits tailored to the dependency, while configuring timeouts and error handling.

Limiting concurrency also needs to go hand in hand with a backpressure policy: if the request arrival rate exceeds the dependency's processing rate over a long period, the waiting queue can grow and consume memory. You must define a limit on waiting requests, timeouts, early rejection, or intake throttling depending on the service contract.

## 8. Do not use a virtual thread pool like a platform thread pool

Virtual threads are designed around creating one thread per task, not reusing threads from a fixed-size pool. Typically, use:

```java
import java.util.concurrent.Executors;

class VirtualThreadPerTaskUsage {
    public static void main(String[] args) {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            executor.submit(() -> processRequest());
        }
    }

    private static void processRequest() {
        // Process a single independent request or task.
    }
}
```

There is no need to create a small pool like `newFixedThreadPool(20)` just to reuse virtual threads. If you need to limit operations to a database, external API, or other resource, limit that resource itself using a connection pool, semaphore, or backpressure mechanism.

This does not mean all work must run on virtual threads. Platform threads remain suitable for CPU-bound tasks, long computation loops, or components requiring fixed worker control. Choose the thread type according to the work characteristics and measure in a realistic environment.

## 9. When do virtual threads not solve the bottleneck?

Virtual threads are particularly useful when an application has many independent tasks, significant I/O wait times, and code using blocking APIs. They offer little benefit when:

- The work is primarily CPU-bound computation; CPU core count is the main limit.
- External dependencies are already overloaded or have low concurrency limits.
- Code holds scarce resources for a long time, such as connections or locks.
- A blocking operation does not allow the virtual thread to yield its carrier under the JVM/JDK mechanism.
- The bottleneck lies in algorithms, database queries, network, or payload size rather than thread overhead.

When migrating an application to virtual threads, monitor CPU, heap, live virtual thread count, wait times, active connections, queues, and dependency latency. Increasing concurrent tasks without measuring these limits may simply shift the bottleneck to another component.

## 10. How to evaluate before and after adoption

A meaningful test should use a workload close to production traffic and compare at least these metrics:

| Metric | What to observe |
|---|---|
| Throughput | Number of requests completed per second under the same load conditions |
| Latency p50/p95/p99 | Median response time and high percentiles |
| CPU utilization | Whether CPU is the bottleneck or most time is spent waiting on I/O |
| Heap and allocation | Memory cost when many requests are active |
| Platform thread count | JVM carrier/platform thread usage |
| Dependency saturation | Connection pools, request rates, timeouts, and errors from dependent services |
| Queue/wait time | Wait time in executors, semaphores, connections, or request queues |

Compare under the same load level, same dependency configuration, and same network conditions. Increasing concurrency alone without measuring latency and dependency errors can produce benchmark results that appear improved while the real system is already approaching overload.

## 11. Checklist for adopting virtual threads for I/O workloads

Before migrating a service to virtual threads, check:

1. Do requests spend most of their time waiting on database, HTTP, file, or other I/O?
2. Can each request/task run independently on a virtual thread?
3. Are the key blocking APIs supported by the JDK so virtual threads yield their carrier when waiting?
4. Are connection pools and dependency concurrency limits clearly configured?
5. Are proper timeouts, task cancellation, interrupt handling, and backpressure in place?
6. Is there a limit on waiting requests to avoid accumulating too many tasks?
7. Have throughput, latency, CPU, heap, and dependency saturation been measured before and after the change?
8. Are CPU-bound tasks evaluated separately rather than expecting virtual threads to speed them up automatically?

## Conclusion

I/O-bound workloads are often constrained when each request must hold a platform thread throughout its wait time. Virtual threads in Java 21 allow sustaining many concurrent tasks at a lower thread cost by temporarily yielding the carrier during supported blocking operations. `Executors.newVirtualThreadPerTaskExecutor()` is a practical way to implement the one-task-per-virtual-thread model. The main benefits are scaling concurrency and keeping blocking code readable; applications must still manage dependencies, backpressure, timeouts, and performance measurements. Virtual threads do not give the CPU, database, or external services additional processing capacity.
