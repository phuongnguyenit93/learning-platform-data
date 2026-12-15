# Distinguishing I/O-Bound Tasks from CPU-Bound Tasks

In Java 27, **virtual threads** make it easier to write concurrent applications in a readable sequential style, especially when each request must **wait on the network, a database, or an I/O source**. However, virtual threads do not create additional CPU cores and do not make a heavy computation run faster merely by changing the thread type.

To choose the right execution model, you first need to distinguish two kinds of work:

- **I/O-bound**: most of the task's time passes while waiting for data or results from outside.
- **CPU-bound**: most of the task's time is spent executing computations on the processor.

These are two characteristics of the **workload**, not two thread types in Java. The same task can transition from an I/O-waiting phase to a CPU-computing phase, and vice versa.

This lesson uses stable APIs in Java 27: **Thread.ofVirtual()**, **Thread.isVirtual()**, **Executors.newVirtualThreadPerTaskExecutor()**, **ExecutorService**, **Future**, **Semaphore**, and JDK diagnostic tools. Virtual threads have been finalized since **Java 21 (JEP 444)**; no preview flags are needed.

## 1. How do I/O-bound and CPU-bound tasks differ?

### 1.1. I/O-bound tasks

Consider an order-processing request:

1. Read information from the database.
2. Call a payment service over HTTP.
3. Read the response and persist the updated status.
4. Return the result to the user.

In these steps, the application may spend most of its time **waiting** for the database or network service to respond. The CPU does not necessarily perform much computation during that wait.

A Java snippet might look like:

~~~java
Order order = repository.findById(orderId);
Payment payment = paymentClient.charge(order);
repository.save(order.withPayment(payment));
~~~

Although the statements appear to execute sequentially, multiple I/O waits can occur underneath. **If the library uses blocking operations supported by the JDK**, a virtual thread can suspend while waiting to yield its carrier to another virtual thread.

**Note:** **Order**, **Payment**, **repository**, and **paymentClient** here are hypothetical application objects, not built-in JDK APIs.

### 1.2. CPU-bound tasks

Examples:

- Parsing a large volume of data entirely in memory.
- Encrypting or hashing a large block of data.
- Mathematical computation, simulation, image processing.
- Sorting a very large dataset already in RAM.
- Compiling, complex parsing, or running optimization algorithms.

~~~java
long result = calculatePrimes(200_000);
~~~

If **calculatePrimes** continuously executes loops and arithmetic operations, the executing thread still needs the CPU throughout that interval. Switching from a platform thread to a virtual thread does not turn the computation asynchronous and does not consume less CPU merely because of the thread type.

### 1.3. Comparison table

| Criterion | I/O-bound | CPU-bound |
|---|---|---|
| Most time spent | Waiting for external data/results | Running computational instructions |
| Examples | HTTP calls, DB queries, socket waits | Encryption, simulation, data analysis |
| How can increasing concurrency help? | Hides wait time, increases in-flight requests served | Increases parallel processing up to the CPU core limit |
| Common bottlenecks | DB connections, bandwidth, external service speed | CPU, cache, memory, synchronization |
| Are virtual threads suitable? | **Very well suited** for common blocking I/O | **Does not automatically confer an advantage** for sustained CPU tasks |
| Starting model | One virtual thread per concurrent task | Executor with bounded parallelism or work-splitting algorithms |
| What to measure | I/O wait time, throughput, p95/p99 latency | CPU utilization, CPU time, throughput, contention |

A task that makes an I/O call is **not necessarily** I/O-bound. If it downloads 1 KB and then spends 30 seconds analyzing the data, the main bottleneck may still be the CPU.

## 2. Analyzing the time breakdown of a task

The completion time of a request can be modeled simply as:

\[
T_{\text{elapsed}} \approx T_{\text{CPU}} + T_{\text{wait}} + T_{\text{other}}
\]

Where:

- **T_CPU**: CPU time consumed executing logic.
- **T_wait**: time spent waiting for I/O, locks, semaphores, or results from external systems.
- **T_other**: other overhead such as scheduling, GC, or resource contention.

Hypothetical examples:

| Task | CPU | Wait | Total | Assessment |
|---|---:|---:|---:|---|
| Reading data from an API | 10 ms | 190 ms | 200 ms | Predominantly I/O-bound |
| Image processing | 190 ms | 10 ms | 200 ms | Predominantly CPU-bound |
| Downloading and parsing a file | 100 ms | 100 ms | 200 ms | Mixed |

The first two tasks have the same **200 ms** completion time, yet require different optimization strategies. For the first task, serving additional requests while one is waiting can increase throughput. For the second task, the available CPU cores are the resource that must be allocated effectively.

This is only a mental model. In real measurements, **T_elapsed** is also affected by the scheduler, concurrent tasks, resource contention, GC, and system latency.

## 3. How do platform threads and virtual threads use the CPU?

Java has two kinds of **java.lang.Thread**:

- **Platform threads** are typically bound to an operating system thread for their entire lifetime.
- **Virtual threads** are managed by the Java runtime and can run on platform threads acting as **carriers**.

When a virtual thread executes Java code, **it still executes on a real CPU** through a carrier. A virtual thread is not a virtual processor capable of independent computation.

### 3.1. When a virtual thread waits on blocking I/O

At a supported blocking operation, the runtime can **unmount** the virtual thread from its carrier. That carrier is then used to run another virtual thread while the first task waits for I/O to complete.

~~~mermaid
flowchart LR
    A["Virtual thread A"] --> B["Runs Java on carrier"]
    B --> C["Reads socket, must wait for I/O"]
    C --> D["A suspends, yields carrier"]
    D --> E["Carrier runs virtual thread B"]
    C -.-> F["I/O completes"]
    F --> G["A ready to resume"]
    E --> G
~~~

Because the carrier is not held during most of the wait, a relatively small number of platform threads can serve **a great many waiting virtual threads**.

The virtual thread is *remounted* by the runtime when it can continue. There is no guarantee that it will always run on the exact same initial carrier.

### 3.2. When a virtual thread is doing CPU computation

~~~mermaid
flowchart LR
    A["Virtual thread A"] --> B["Carrier: running CPU computation"]
    B --> C["Computing..."]
    C --> D["Computing..."]
    D --> E["Finishes or yields CPU"]
    F["Virtual thread B needs CPU"] -.-> B
~~~

If A computes continuously without entering a waiting operation or appropriate yield point, it **continues to require a carrier and CPU time**. Creating a thousand more virtual threads all computing does not create a thousand more CPU cores.

The runtime still has a scheduler, but virtual threads **are not designed as a mechanism to speed up CPU-intensive algorithms**. A handful of long-computing virtual threads can force other tasks to wait for a turn on a carrier.

### 3.3. Virtual threads do not make a single thread faster

Oracle's documentation emphasizes that virtual threads help **scale concurrent task counts and throughput**, not make an individual operation execute faster.

If a computation takes 800 ms on a platform thread, there is no basis to claim it will take less on a virtual thread. Conversely, if a request mainly waits 800 ms on HTTP, a virtual thread does not make the HTTP service respond faster either; the benefit lies in the ability to **serve other requests while waiting**.

## 4. From concurrency to throughput: understanding the real benefit

Three concepts are often confused:

- **Concurrency**: multiple tasks exist and make interleaved progress.
- **Parallelism**: multiple tasks actually run on multiple CPU cores at the exact same time.
- **Throughput**: the number of tasks or requests completed per unit of time.

A network-waiting application may need **hundreds or thousands of concurrent tasks**, even if it only has a few CPU cores.

### 4.1. Hypothetical load example

Suppose a service receives **500 requests/second**, and each request spends an average of **200 ms** in the system.

By Little's Law as an approximation when the system is in steady state:

\[
L \approx \lambda W
\]

We have:

\[
L \approx 500 \text{ requests/second} \times 0.2 \text{ seconds}
= 100 \text{ concurrent requests}
\]

This indicates the service may need to keep around 100 requests in progress or waiting, even though the number of requests actively needing CPU at the same instant is much lower.

If most of that time is I/O wait, virtual threads can lower the cost of maintaining a large number of concurrent tasks. However, actual outcomes depend on database capacity, network, server configuration, and per-request memory consumption.

Little's Law is **not** a guarantee that creating 100 virtual threads will make the service hit 500 requests/second. It only helps estimate the relationship between throughput, time in the system, and in-flight work.

## 5. Creating virtual threads with the Java 27 API

You can create a virtual thread directly:

~~~java
Thread worker = Thread.ofVirtual()
    .name("request-handler")
    .start(() -> {
        System.out.println(Thread.currentThread().isVirtual());
    });

worker.join();
~~~

Output:

~~~text
true
~~~

**Thread.ofVirtual()** creates a builder. **start(...)** creates and starts the virtual thread. **join()** waits until the thread finishes.

### 5.1. One virtual thread per task executor

For many independent tasks, you commonly use:

~~~java
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> result = executor.submit(() -> {
        Thread.sleep(100);
        return "Completed";
    });

    System.out.println(result.get());
}
~~~

This snippet can be placed inside a method declaring **throws Exception**, or handle **InterruptedException** and **ExecutionException** appropriately.

**Executors.newVirtualThreadPerTaskExecutor()** creates **a new virtual thread for each task**. It is **not** a pool that reuses virtual threads.

**ExecutorService.close()** in try-with-resources performs an orderly shutdown and **waits for tasks to finish**. If a task never finishes due to an unbounded wait, exiting the **try** block can also wait for a long time. Therefore, timeouts/cancellation appropriate to the application are needed.

### 5.2. Why not pool virtual threads?

Platform threads are relatively expensive to create and retain, so they are typically reused in pools. Virtual threads are significantly lighter and designed to represent individual tasks.

Preferred organization:

~~~java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    for (Request request : requests) {
        executor.submit(() -> handle(request));
    }
}
~~~

**Request**, **requests**, and **handle** in this example are application components whose details are omitted to illustrate the structure.

Do not create a "fixed 10-thread virtual thread pool" just to mimic a platform thread pool. If you want to limit the number of calls to an external service, use a resource-limiting mechanism such as **Semaphore** or a connection pool, as explained later.

## 6. Experiment: many waiting tasks

To see the difference between a small platform-thread pool and the virtual-thread-per-task model, we simulate tasks waiting for **200 ms**.

**Important:** **Thread.sleep** only simulates a waiting state. It is **not network or disk I/O**, so the results do not prove network or JDBC performance. It simply lets you visually observe the ability to avoid holding a carrier while waiting.

Create file **WaitingTasksDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.function.Supplier;

public class WaitingTasksDemo {

    private static final int TASKS = 20;
    private static final long WAIT_MILLIS = 200;

    static void run(
        String name,
        Supplier<ExecutorService> executorFactory
    ) throws Exception {
        long started = System.nanoTime();

        try (ExecutorService executor = executorFactory.get()) {
            List<Future<Void>> futures = new ArrayList<>();

            for (int i = 0; i < TASKS; i++) {
                Callable<Void> task = () -> {
                    Thread.sleep(WAIT_MILLIS);
                    return null;
                };

                futures.add(executor.submit(task));
            }

            for (Future<Void> future : futures) {
                future.get();
            }
        }

        double elapsedMs =
            (System.nanoTime() - started) / 1_000_000.0;

        System.out.printf("%s: %.1f ms%n", name, elapsedMs);
    }

    public static void main(String[] args) throws Exception {
        run("4 platform threads",
            () -> Executors.newFixedThreadPool(4));

        run("virtual thread per task",
            Executors::newVirtualThreadPerTaskExecutor);
    }
}
~~~

Compile and run with JDK 27:

~~~bash
javac WaitingTasksDemo.java
java WaitingTasksDemo
~~~

### 6.1. What do we expect to observe?

With **20 tasks**, each waiting around **200 ms**:

- A pool of **4 platform threads** typically splits the tasks into roughly **5 rounds of waiting**, so total time may be around **1 second** assuming negligible overhead.
- Virtual-thread-per-task can let many tasks wait concurrently, so total time may be close to **200 ms plus creation and scheduling overhead**.

These figures are **qualitative illustrations only**, not guaranteed results. JIT, CPU, scheduler, OS activity, and the host machine can change actual measurements.

### 6.2. Proper interpretation

The experiment contains no complex computation; all tasks only wait. Hence, what we observe is **the cost of occupying a thread while waiting**, not virtual threads computing faster.

To evaluate a real application, replace the simulated sleep with a representative **HTTP/JDBC** workload, and measure throughput, percentile latencies, CPU utilization, and resource limits.

## 7. Experiment: CPU-intensive tasks

With a prime-counting task, most of the work consists of division and loops on the CPU. This is a small example of a CPU-bound workload.

~~~java
static long countPrimes(int max) {
    long count = 0;

    for (int n = 2; n <= max; n++) {
        boolean prime = true;

        for (int divisor = 2; divisor <= n / divisor; divisor++) {
            if (n % divisor == 0) {
                prime = false;
                break;
            }
        }

        if (prime) {
            count++;
        }
    }

    return count;
}
~~~

If this method is called from hundreds of virtual threads, all of them still need the CPU to execute the arithmetic. Changing the thread type does not lower the algorithm's complexity.

For a set of independent CPU tasks, a starting approach is to **cap concurrent computational work** near the number of available processors:

~~~java
int parallelism =
    Math.max(1, Runtime.getRuntime().availableProcessors());

try (var executor = Executors.newFixedThreadPool(parallelism)) {
    List<Future<Long>> futures = new ArrayList<>();

    for (int i = 0; i < 8; i++) {
        futures.add(executor.submit(
            () -> countPrimes(100_000)
        ));
    }

    long total = 0;

    for (Future<Long> future : futures) {
        total += future.get();
    }

    System.out.println("Total result: " + total);
}
~~~

The snippets above require the corresponding imports from **java.util** and **java.util.concurrent**, or can be placed inside **WaitingTasksDemo.java** with the needed imports added to run.

### 7.1. Why is a fixed pool often reasonable for CPU-bound work?

On a machine with a finite number of CPU cores, having too many heavy tasks competing for the CPU can:

- Increase scheduling and context-switching overhead.
- Increase pressure on CPU caches.
- Increase the latency of short tasks.
- Fail to raise throughput in proportion to thread count.
- Cause many unfinished tasks to hold memory simultaneously.

**newFixedThreadPool(parallelism)** is a simple tool to bound parallel execution for CPU work. For divide-and-conquer algorithms, **ForkJoinPool** can be another option to evaluate based on workload characteristics.

**Do not treat availableProcessors() as an absolute optimal number.** A workload may be memory-bandwidth bound, make native calls, share CPUs, or run in a container. Measure in practice to choose parallelism.

### 7.2. Virtual threads can still run CPU code

There is no rule "forbidding" executing computations on virtual threads. An HTTP request handled on a virtual thread normally runs a small amount of CPU logic, such as validating input and building a response.

The key point is **not to expect increasing the number of virtual threads to speed up a long computation**. When a CPU stage becomes heavy enough to turn into a bottleneck, cap that stage's parallelism and optimize the algorithm or data structures.

### 7.3. Do not use this example as a production benchmark

Single-run results can be skewed by:

- JIT warmup and compiler optimizations.
- Core count and container CPU quotas.
- GC activity, OS background work, and other tasks.
- A problem size too small for stable measurement.
- The execution order of compared approaches.

To benchmark CPU accurately, use a dedicated tool such as **JMH** with warmup, multiple iterations, and designs that prevent dead-code elimination. This lesson focuses on the principles for choosing an execution model.

## 8. A real request is often a mixed task

Consider the processing flow of a file downloaded from an external service:

~~~mermaid
flowchart TD
    A["Receive request"]
    B["Call file-download service"]
    C["Wait on HTTP / network — I/O-bound"]
    D["Decode / parse content — CPU-bound"]
    E["Write result to DB"]
    F["Wait on DB — I/O-bound"]
    G["Return response"]
    A --> B --> C --> D --> E --> F --> G
~~~

A single virtual thread can handle the entire request sequentially. It shines when the task waits on HTTP or the database. Yet when parsing the content consumes heavy CPU, it still consumes a carrier and CPU like any other thread.

### 8.1. Do not judge by method name

For example, a name like **fetchAndAnalyze** may sound I/O-bound because of the word "fetch," yet if **analyze** takes 95% of the total time, the actual workload may lean toward CPU-bound.

Measure:

1. Network/database wait time.
2. CPU time for parsing, validation, compression, encryption.
3. Queue lengths and resource limits.
4. Throughput as concurrency increases.
5. Stage latencies when the system is under load.

### 8.2. Offload the CPU stage only when truly needed

For large, independent CPU stages, an architecture might combine:

- **Virtual threads** at each request boundary and synchronous I/O operations.
- An **executor with bounded parallelism** dedicated to CPU tasks.
- **Queue limits / backpressure** to avoid accepting unbounded work.

Architectural-level example:

~~~java
// cpuExecutor is created once for the application's lifecycle.
Future<Analysis> analysis = cpuExecutor.submit(
    () -> analyze(downloadedData)
);

Analysis result = analysis.get();
~~~

**Analysis**, **analyze**, and **downloadedData** are hypothetical application components. Having a virtual thread call **Future.get()** to wait for the CPU result is a valid waiting pattern, though by itself it does not bound the CPU executor's queue size.

Do not offload every tiny computation to another executor: coordination overhead can outweigh the benefit. Split stages only when metrics show a long CPU phase causes contention or needs its own resource policy.

## 9. Real I/O example: synchronous HTTP on virtual threads

Java's **HttpClient.send(...)** provides a synchronous HTTP API. When invoked on a virtual thread, waiting for the response can take advantage of the runtime's ability to suspend virtual threads.

Create file **VirtualHttpDemo.java**:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Semaphore;

public class VirtualHttpDemo {

    record FetchResult(
        URI uri,
        int status,
        int textLength
    ) {}

    static FetchResult fetch(
        HttpClient client,
        URI uri
    ) throws Exception {
        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(5))
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        return new FetchResult(
            uri,
            response.statusCode(),
            response.body().length()
        );
    }

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        List<URI> targets = List.of(
            URI.create("https://example.com/"),
            URI.create("https://www.example.org/")
        );

        Semaphore outboundLimit = new Semaphore(4);

        try (var executor =
                Executors.newVirtualThreadPerTaskExecutor()) {

            List<Future<FetchResult>> futures =
                new ArrayList<>();

            for (URI uri : targets) {
                futures.add(executor.submit(() -> {
                    outboundLimit.acquire();
                    try {
                        return fetch(client, uri);
                    } finally {
                        outboundLimit.release();
                    }
                }));
            }

            for (Future<FetchResult> future : futures) {
                System.out.println(future.get());
            }
        }
    }
}
~~~

Run:

~~~bash
javac VirtualHttpDemo.java
java VirtualHttpDemo
~~~

The example requires an **Internet connection** and reachable target addresses. HTTP status, body length, and response times are not fixed; the program may report errors if the network is unavailable.

### 9.1. What the example illustrates

- **HttpClient** is created once and shared across multiple tasks.
- Each **executor.submit(...)** call runs in its own virtual thread.
- **HttpClient.send** is a synchronous call: the task's code is easy to follow sequentially.
- **HttpRequest.timeout** and **HttpClient.connectTimeout** help prevent certain indefinite waits.
- **Semaphore** limits the number of tasks making outbound calls concurrently.
- **finally** always releases the permit when the inner work completes normally or with an exception.
- **Future.get()** propagates the task's result or exception back to the calling thread.

In real applications, you also need retry policies, cancellation, overall wait budgets, and protection for target systems. Connect and request timeouts do not replace an overall deadline policy across a multi-step workflow.

### 9.2. No need to convert every HTTP call to an async API

When an application already uses **HttpClient.send(...)** synchronously, running it on virtual threads can exploit wait times without rewriting everything into **CompletableFuture** chains.

That does not mean asynchronous APIs are wrong or obsolete. If an application already runs on an optimized event-loop/reactive framework, evaluate the existing architecture before mixing in virtual threads. The greatest benefit usually comes from structuring **thread-per-task with blocking I/O**.

## 10. Limiting concurrency: do not confuse thread counts with real resources

Being able to create many virtual threads does not mean every backend system can serve more requests.

Suppose a database has only **20 connections**. If the application spawns **5,000 virtual threads** querying concurrently, tasks still have to wait for connection access, DB resources, or server capacity. Virtual threads make waiting cheaper in thread overhead, but **they do not multiply connection pool capacity**.

### 10.1. Semaphores for bounded resources

~~~java
import java.util.concurrent.Semaphore;

final class LimitedGateway {
    private final Semaphore permits = new Semaphore(20);

    String callRemote() throws Exception {
        permits.acquire();

        try {
            return performBlockingCall();
        } finally {
            permits.release();
        }
    }

    private String performBlockingCall() {
        // Replace with an actual synchronous HTTP/JDBC call.
        return "OK";
    }
}
~~~

**callRemote()** can be invoked from many virtual threads, yet at most **20** tasks at a time hold a permit to enter **performBlockingCall**.

**Semaphore** controls a specific resource; do not use a fixed pool of virtual threads to achieve a similar side effect.

### 10.2. Do not limit twice unnecessarily

If a database connection pool already enforces a maximum of 20 connections with an appropriate waiting mechanism, adding a separate **Semaphore(20)** for the exact same purpose may be unnecessary.

Base your decision on:

- What limits are already enforced by the connection pool or HTTP client?
- Does the external system have quotas per client, tenant, or endpoint?
- Is there a need to cap total admitted tasks before creating virtual threads?
- Should overload wait, reject, or return an error?

### 10.3. Backpressure remains essential

A virtual-thread-per-task executor can accept many tasks and create many virtual threads. If incoming supply is unbounded, the application can still exhaust:

- Memory from retained state, request bodies, or queued results.
- File descriptors, sockets, DB connections.
- Network bandwidth and target system capacity.
- Logical queue capacity or timeout budgets.
- Memory in structures holding **Future**s, response payloads, and logs.

Define intake limits, payload size caps, total *in-flight* tasks, timeouts, and controlled rejection policies. **Virtual threads do not eliminate the need for backpressure**.

## 11. Managing CPU-bound workloads in systems using virtual threads

A server may use virtual threads per request while still needing to control heavy CPU-processing segments.

### 11.1. Start with bounded parallelism

~~~java
int cpuParallelism =
    Math.max(1, Runtime.getRuntime().availableProcessors());

ExecutorService cpuExecutor =
    Executors.newFixedThreadPool(cpuParallelism);
~~~

This executor is a **platform-thread pool** suited for independent, divisible CPU tasks. Manage its lifecycle at the application layer rather than creating and tearing down a pool on every small request.

When CPU demand can far exceed execution capacity, **bound queue submissions**. **Executors.newFixedThreadPool** uses an unbounded queue capacity by default; limiting worker count alone is **not enough** to prevent overload.

A system can use **ThreadPoolExecutor** with an **ArrayBlockingQueue** and an explicit rejection policy, or cap incoming work before submitting.

### 11.2. Do not raise parallelism blindly

Increasing from 4 to 40 parallel CPU tasks on a 4-core machine creates no additional compute power. Sometimes total completion time worsens due to contention.

To select parallelism:

1. Determine whether the task is genuinely parallelizable.
2. Check the number of CPU cores / CPU quota allocated to the process.
3. Observe CPU usage, memory bandwidth, GC, and contention.
4. Benchmark across multiple parallelism levels.
5. Choose configuration based on throughput and latency targets, not maximum thread counts.

Likewise, do not assume **every CPU task must run on a platform thread**. Virtual threads still execute CPU code functionally correctly. The real concern is **regulating parallelism and avoiding carrier starvation** for sustained, heavy CPU workloads.

## 12. Cancellation, timeouts, and interruption

An I/O task must not wait indefinitely just because it runs on a virtual thread. Workflows need clear maximum wait durations and ways to stop work.

Example with **Future**:

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

Future<String> future = executor.submit(
    () -> callSlowService()
);

try {
    String result = future.get(2, TimeUnit.SECONDS);
    System.out.println(result);
} catch (TimeoutException timeout) {
    future.cancel(true);
    throw timeout;
}
~~~

Here **executor** and **callSlowService** are components already initialized in application code.

- **Future.get(timeout, unit)** only bounds how long **the calling thread waits for the result**.
- On expiration, **get** throws **TimeoutException** but **does not automatically cancel the task**.
- **future.cancel(true)** requests interruption if the task is running; whether it actually stops depends on whether the task supports interruption/cancellation.
- I/O calls should have their own timeouts, and resources must be closed safely.

When catching **InterruptedException**, do not swallow the interrupt signal. If you cannot propagate the exception, restore the interrupt flag:

~~~java
try {
    waitForWork();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException(
        "Task was interrupted", interrupted
    );
}
~~~

These snippets illustrate the handling pattern; **waitForWork** should be replaced with an actual operation that can throw **InterruptedException**.

**Note:** **ExecutorService.close()** waits for tasks to finish; by itself it does not establish an overall timeout for the entire business operation. Do not rely on a single **get(timeout)** call and assume the system has definitely released all resources.

## 13. Pinning and important changes since JDK 24

A virtual thread can usually yield its carrier when entering a supported blocking operation. However, under certain conditions it can become **pinned** — unable to unmount from its carrier while waiting.

**Status applicable in Java 27:**

- Since **JDK 24, JEP 491 — Synchronize Virtual Threads without Pinning** eliminated routine pinning when virtual threads use **synchronized**.
- Do not repeat outdated guidance claiming that **any blocking inside synchronized necessarily pins the carrier** as in earlier Java versions.
- Pinning can still occur when executing **native code** or **foreign functions**, and in certain special runtime situations.
- Pinning does not automatically make code functionally incorrect, though it can restrict scalability when carriers are held for long periods.

When encountering poor performance, **measure and diagnose** before rewriting every use of **synchronized**.

### 13.1. Current diagnostic tools

Java 27 provides tools to inspect virtual threads:

| Tool | Purpose |
|---|---|
| **jcmd <pid> Thread.dump_to_file** | Exports thread dumps including virtual threads |
| **jcmd <pid> Thread.vthread_scheduler** | Inspects virtual thread scheduler activity |
| **jcmd <pid> Thread.vthread_pollers** | Information about virtual threads waiting on socket/network I/O |
| **JDK Flight Recorder (JFR)** | Records execution time, I/O, sleep, pinning, and related events |
| **JDK Mission Control** | Analyzes JFR recordings to find bottlenecks and behavior over time |

Example creating a thread dump:

~~~bash
jcmd <pid> Thread.dump_to_file -format=json threads.json
~~~

Replace **<pid>** with the actual Java process ID. The command above is illustrative in documentation and cannot be run verbatim without a PID.

Start a JFR recording when launching an application:

~~~bash
java -XX:StartFlightRecording:dumponexit=true,filename=recording.jfr MyApplication
~~~

Once **recording.jfr** exists, you can inspect pinning events:

~~~bash
jfr print --events jdk.VirtualThreadPinned recording.jfr
~~~

The JFR event **jdk.VirtualThreadPinned** helps diagnose pinning cases exceeding a configured duration threshold. Do not conclude a workload is CPU-bound solely from the presence or absence of a pinning event.

## 14. Distinguishing CPU saturation from I/O bottlenecks with data

When an application is slow, ask: **is the CPU busy running code, or are many tasks waiting on resources?**

### 14.1. Signs leaning toward CPU-bound

- Process CPU usage is consistently near its allowed quota.
- CPU time is large compared to wait time in profiles.
- Increasing concurrent tasks does not increase throughput or worsens p95/p99 latency.
- Hot methods in the profiler are loops, parsing, encryption, or calculations.
- Queues for the CPU stage grow as load increases.

Remediation direction: improve algorithms, reduce redundant work, check GC/memory, use bounded parallelism and backpressure.

### 14.2. Signs leaning toward I/O-bound

- CPU is underutilized yet requests wait a long time.
- Time in socket reads, database calls, or waiting for connections dominates.
- Many concurrent tasks are in waiting states.
- Downstream service latency or connection pool saturation is the bottleneck.
- Adding concurrency can increase throughput until a backend limit is hit.

Remediation direction: monitor network/database, timeouts, connection pools, caching, queries, and consider virtual threads for the thread-per-request model.

### 14.3. Do not treat a single metric as sufficient

An application at 100% CPU might be running **GC or spin locks**, not necessarily business calculations. An application with low CPU might be blocked on a semaphore, connection pool, or rate limit rather than pure network I/O.

When measuring, separate:

1. Average and p95/p99 **request latency**.
2. Thread/task **CPU time** or per-method CPU profiles.
3. **I/O wait** and dependency latencies.
4. **Error, timeout, and retry rates**.
5. **Waiting task counts, queues, and pool utilization**.
6. **Memory, GC, and in-flight task counts**.

Do not spawn a new virtual thread for every measurement point. Instrument the current processing flow and collect bounded metrics.

## 15. Task context does not determine CPU vs. I/O

In the virtual thread-per-task model, each virtual thread has the identity of a single task. Applications often need to attach data such as **request ID**, tracing info, or tenant ID to that task.

Java supports **ThreadLocal**, though storing large object caches in ThreadLocal can consume excessive memory when there are many virtual threads. Do not assume a virtual thread is reused across multiple requests like a worker in a fixed thread pool.

Since Java 25, **ScopedValue** is a finalized API and continues to apply in Java 27. It is suited for passing contextual data across an execution scope:

~~~java
import java.lang.ScopedValue;

static final ScopedValue<String> REQUEST_ID =
    ScopedValue.newInstance();

static void handle(String requestId) {
    ScopedValue.where(REQUEST_ID, requestId).run(() -> {
        System.out.println("Request: " + REQUEST_ID.get());
    });
}
~~~

This is a simple example of context propagation. ScopedValue **does not turn CPU-bound work into I/O-bound work**, and a binding in one thread should not be assumed to propagate automatically to every independently created virtual thread. When spawning child tasks, design context propagation according to the API in use.

For choosing an executor, **the ratio of I/O wait to CPU computation remains the primary criterion**; choosing a context-passing mechanism is a separate concern.

## 16. Decision tree for choosing a processing model

~~~mermaid
flowchart TD
    A["A task needs to run concurrently"]
    B{"Mostly waiting on blocking I/O?"}
    C["Prefer virtual-thread-per-task"]
    D{"Mostly CPU work?"}
    E["Bound CPU parallelism, use suitable executor"]
    F["Measure each I/O and CPU stage"]
    G["Cap external services, timeouts, backpressure"]
    H["Measure throughput, latency, CPU, and memory"]
    A --> B
    B -->|"Yes"| C
    C --> G
    G --> H
    B -->|"No / unclear"| D
    D -->|"Yes"| E
    D -->|"Mixed"| F
    F --> G
    E --> H
~~~

### 16.1. Sample decisions

| Situation | Reasonable starting choice |
|---|---|
| Server handling many requests, each calling DB or HTTP | Virtual thread per request, control connection counts and timeouts |
| Thousands of independent waiting HTTP calls | Virtual-thread-per-task, cap outbound concurrency when needed |
| Large matrix computation across multiple cores | CPU pool with bounded parallelism or appropriate math library |
| Reading data followed by heavy CPU processing | Virtual threads for request/I/O flow; consider offloading CPU stage |
| Running an already-tuned reactive/event-loop framework | Measure and evaluate before changing architecture |
| Calling a blocking native library for long periods | Evaluate pinning, throughput, and carrier impact |
| Recurring background scheduled jobs | Dedicated scheduling mechanism; pick thread model based on job profile |
| External service allows at most 10 concurrent calls | Semaphore or capacity limiter, do not pool virtual threads |
| A CPU calculation takes 2 seconds but runs once per minute | Simple execution may suffice; no need to optimize concurrency before a bottleneck exists |

## 17. Common mistakes

| Mistake or misconception | Why it is wrong | How to correct it |
|---|---|---|
| "Virtual threads make every Java function run faster" | CPU still executes on real hardware | Expect higher throughput when many tasks wait |
| "More virtual threads = more CPU cores" | Virtual threads run on carriers on finite CPUs | Bound parallelism for CPU-bound work |
| "Having an HTTP call means the whole task is I/O-bound" | Heavy CPU work may follow the download | Measure time spent in each stage |
| "Thread.sleep is a real I/O benchmark" | Sleep only simulates waiting | Use representative workloads for production evaluation |
| "Using virtual-thread-per-task means the DB won't bottleneck" | DB/connection pool still has its own capacity | Monitor pools, queries, timeouts, and quotas |
| "Pool virtual threads to save resources" | Virtual threads are designed per task | Do not pool virtual threads; use a capacity limiter |
| "A fixed CPU pool prevents overload on its own" | Queues can grow without bound | Add backpressure/bounded queues |
| "Future.get(timeout) cancels the task automatically" | Timeout only ends waiting on get | Use **cancel(true)** and I/O timeouts |
| "Every synchronized block on a virtual thread pins the carrier" | JEP 491 changed pinning semantics in JDK 24 | Rely on Java 27 docs and JFR |
| "Pinning always causes functional errors" | Pinning mainly limits scalability | Measure pin duration and throughput impact |
| "ThreadLocal caches save memory across millions of virtual threads" | One new virtual thread per task; caches multiply | Use shared immutable data or scoped context |
| "Lower latency comes from creating more threads" | Typically single I/O operation time is unchanged | Distinguish latency from throughput |
| "Low CPU means the system still has spare capacity" | Tasks may be waiting on DB, locks, network, or quotas | Observe external resources and queues |
| "ExecutorService.close() immediately cancels all tasks" | Close waits for completion under orderly shutdown | Design deadlines, cancellation, and lifecycles |
| "Running a CPU-bound task in a virtual thread is wrong" | Still functionally valid | Only bound/offload when it actually becomes a bottleneck |

## 18. Practice exercise

Build an application simulating a two-stage data processing system:

1. **Wait stage**: each task waits 200 ms (simulating I/O).
2. **CPU stage**: each task counts prime numbers within a specified range.

Perform the following:

- Run 20 waiting tasks using **Executors.newFixedThreadPool(4)**.
- Run the same 20 waiting tasks using **Executors.newVirtualThreadPerTaskExecutor()**.
- Measure total elapsed time with **System.nanoTime()**; record results without treating them as a rigorous benchmark.
- Switch the program to 20 CPU-only tasks. Observe how throughput changes with 2, 4, and 8 workers and with virtual-thread-per-task.
- Run a mixed pipeline: simulated wait followed by prime counting. Measure wait time and CPU time separately.
- Add **Semaphore(5)** to limit how many tasks can enter the service-call stage concurrently.
- Configure timeouts and ensure **finally** always releases the permit.
- Write an explanation of why adding 1,000 more virtual threads does not make a single CPU task finish faster.

**Self-check questions:**

1. Why can a virtual thread waiting on HTTP yield its carrier?
2. Does a virtual thread execute Java code on a real CPU?
3. When is a fixed platform-thread pool useful for CPU-heavy tasks?
4. Why is a Semaphore more appropriate than a virtual-thread pool for limiting connections?
5. What is the difference between increasing concurrency and increasing parallelism?
6. Does **Future.get(timeout)** automatically cancel the task?
7. How did pinning caused by **synchronized** change starting in JDK 24?
8. When you observe low CPU and high latency, which resources do you inspect first?

## 19. Takeaways

- **I/O-bound** mostly waits; **CPU-bound** mostly computes. These are properties of a task, not names of threads.
- Virtual threads fit large numbers of blocking I/O tasks; when waiting appropriately, they can yield their carrier so another task can run.
- Virtual threads **do not increase CPU core count** or reduce the computation time of a single CPU-intensive task.
- **Executors.newVirtualThreadPerTaskExecutor()** creates one virtual thread per task rather than reusing them in a pool.
- Limit **external resources** with connection pools, Semaphores, timeouts, and backpressure.
- For CPU-heavy tasks, use bounded parallelism, queue control, and measurements on real workloads.
- **Thread.sleep** simulates waiting, not an I/O performance benchmark.
- **Future.get(timeout)** bounds waiting for the result; cancellation is a separate operation.
- Since JDK 24, ordinary **synchronized** no longer causes pinning as before; on Java 27 you still need to watch for native/foreign pinning if present.
- Use JFR, jcmd, CPU profiling, I/O latency, latency percentiles, and connection metrics to pinpoint bottlenecks.
- For a task combining I/O and CPU, measure each stage; do not force the whole pipeline under a single label.
- Task context like request IDs can use the finalized **ScopedValue** API, though that is separate from choosing a thread model.

## References

- [Oracle Java SE 27 — Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html)
- [Java SE 27 API — Thread](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html)
- [Java SE 27 API — Executors](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executors.html)
- [Java SE 27 API — ExecutorService](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Java SE 27 API — Future](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Future.html)
- [Java SE 27 API — Semaphore](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Semaphore.html)
- [Java SE 27 API — ScopedValue](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html)
- [OpenJDK JEP 444 — Virtual Threads (Java 21)](https://openjdk.org/jeps/444)
- [OpenJDK JEP 491 — Synchronize Virtual Threads without Pinning (JDK 24)](https://openjdk.org/jeps/491)
- [OpenJDK JEP 506 — Scoped Values (Java 25)](https://openjdk.org/jeps/506)
