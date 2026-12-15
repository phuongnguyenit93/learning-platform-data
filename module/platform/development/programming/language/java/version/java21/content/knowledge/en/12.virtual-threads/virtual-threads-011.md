# Criteria for choosing virtual threads for a specific execution path

Virtual threads are best suited for execution paths with many concurrent tasks where each task spends most of its time waiting on I/O or waiting on an operation that can park the thread. They help applications retain a synchronous, per-task programming model without holding a dedicated platform thread throughout the wait time.

Virtual threads do not make the CPU run faster and do not eliminate limits of databases, remote services, connection pools, or memory. Therefore, the decision to use them must be based on the actual characteristics of the execution path, how libraries behave, and the resources the execution path consumes.

## 1. Understanding the benefits of virtual threads accurately

A virtual thread is a `Thread` object scheduled by the JVM onto a smaller number of platform threads, called carrier threads. When a virtual thread performs a blocking operation supported by the JDK that can unmount, the carrier thread is freed to run another virtual thread.

This is beneficial for the one-task-per-thread model:

- Each request or unit of work can run in its own virtual thread.
- Code can use sequential calls, try/catch, and normal stack traces.
- When a task waits on I/O, the JVM can let the carrier thread process another task.
- The application can support many concurrently waiting tasks without creating a corresponding number of platform threads.

A virtual thread is still a thread executing Java code. When it runs CPU-bound code, it still requires CPU time like any other thread. Creating more virtual threads does not increase the machine's core count or compute capacity.

## 2. Evaluating the execution path by work type

Before migrating, analyze every stage in the execution path: computation, I/O, lock waiting, library calls, and access to shared resources.

| Execution path characteristic | Are virtual threads suitable? | Reason |
|---|---|---|
| Many concurrent requests, each waiting on HTTP or socket I/O | Very suitable | Wait time can free carrier threads |
| Many tasks calling JDBC or remote services via blocking APIs | Usually suitable | Can keep synchronous style, but must check driver and connection limits |
| Tasks primarily doing CPU-bound computation | Little benefit | Concurrently executing work remains bounded by CPU |
| Tasks waiting on supported semaphores, queues, or park operations | Potentially suitable | Virtual threads can yield the carrier while waiting |
| Tasks holding locks for long periods while blocking | Needs inspection | On Java 21, some code regions can pin carrier threads |
| Tasks depending on native libraries or code with thread affinity | Needs careful inspection | Native calls can keep the virtual thread bound to the carrier during the call |
| Tasks using finite resources like connections or API quotas | Suitable if resources are bounded | Virtual threads do not automatically limit requests to those resources |

An execution path can be both CPU-bound and I/O-bound. Analyze which stage dominates time and where the real bottleneck lies rather than labeling the entire application as I/O-bound or CPU-bound.

## 3. Typical case: many blocking I/O tasks

Suppose a service needs to call multiple independent HTTP endpoints. Each call may wait on the network without performing much computation. You can create one virtual thread per request using the dedicated executor:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.List;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class ParallelHttpCalls {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        List<URI> endpoints = List.of(
                URI.create("https://service-a.example"),
                URI.create("https://service-b.example"),
                URI.create("https://service-c.example")
        );

        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            List<Future<Integer>> results = endpoints.stream()
                    .map(uri -> executor.submit(() -> {
                        HttpRequest request = HttpRequest.newBuilder(uri)
                                .GET()
                                .build();
                        return client.send(
                                request,
                                HttpResponse.BodyHandlers.ofString()
                        ).statusCode();
                    }))
                    .toList();

            for (Future<Integer> result : results) {
                System.out.println(result.get());
            }
        }
    }
}
~~~

The example uses `send()`, which is `HttpClient`'s blocking API. Calls can wait on the network in separate virtual threads, while the executor creates one virtual thread per submitted task. The executor is closed via try-with-resources; closing waits for submitted tasks to complete.

This is an example of execution structure. In real applications, add timeouts, per-request error handling, concurrent request limits matching target service capacity, and appropriate retry policies.

## 4. Do not choose virtual threads to speed up CPU-bound work

If each task primarily performs computation such as encryption, compression, image processing, or numerical calculation, the task does not spend much time waiting to release its carrier. Creating very many virtual threads for this work does not increase CPU throughput; it can increase scheduling, memory, and state-transition overhead.

For CPU-bound work, a bounded platform-thread executor is usually more appropriate:

~~~java
int parallelism = Runtime.getRuntime().availableProcessors();

try (var executor = Executors.newFixedThreadPool(parallelism)) {
    // Submit CPU-bound compute tasks to this bounded executor.
}
~~~

Actual size needs to be measured and tuned based on task characteristics, container CPU quota, other work in the process, and latency requirements. `availableProcessors()` is a starting point for evaluation, not a mandatory formula for every application.

## 5. Virtual threads do not replace resource limits

`Executors.newVirtualThreadPerTaskExecutor()` creates a new virtual thread for each task. This executor is not a fixed-size pool that limits how many tasks run simultaneously. If the application accepts requests faster than the database or target service can handle them, the number of waiting tasks can climb high and consume memory.

Limit scarce resources right at their boundaries. For example, if a database should receive at most 20 concurrent queries from this execution path, a `Semaphore` can be used:

~~~java
import java.util.concurrent.Semaphore;

final class DatabaseGate {
    private final Semaphore permits = new Semaphore(20);
    private final Repository repository;

    DatabaseGate(Repository repository) {
        this.repository = repository;
    }

    Result query() throws InterruptedException {
        permits.acquire();
        try {
            return repository.query();
        } finally {
            permits.release();
        }
    }
}
~~~

`Repository` and `Result` in the example represent application types. The semaphore limits the number of queries passing through the protected region. If a task has to wait for a permit, the virtual thread can park instead of occupying a carrier thread for the entire wait time.

In addition to `Semaphore`, you may need:

- Limiting accepted requests or tasks permitted to wait.
- Using a connection pool sized appropriately for the database.
- Applying timeouts and deadlines to outbound calls.
- Using rate limiters when target services enforce time-based quotas.
- Designing backpressure so the system rejects or slows intake when overloaded.

Do not create a virtual thread for every item in an unbounded queue without an admission control policy. Virtual threads are cheaper than platform threads, but they are not free in terms of stack, objects, context, memory, and application resources.

## 6. Inspecting libraries and blocking code

Virtual threads only help free carriers when blocking operations can unmount the virtual thread. Before switching an execution path to virtual threads, inspect the components inside:

- **HTTP and socket clients:** confirm the APIs in use support blocking in a virtual-thread-compatible manner; verify timeouts, retries, and connection limits.
- **JDBC drivers:** verify driver version, pool, and internal native calls or locking regions. Virtual thread count cannot bypass database connection limits.
- **Third-party libraries:** look for native operations, locks held across waits, large thread-local caches, or assumptions that a task always runs on the same platform thread.
- **Synchronization:** identify `synchronized` regions that might perform I/O or long waits on Java 21.
- **Per-thread resources:** avoid creating heavy resources in `ThreadLocal` for every virtual thread if concurrent tasks can be very numerous.

Virtual threads still support `ThreadLocal`. However, the one-thread-per-task model allows thread counts to rise substantially; a cache or connection kept in `ThreadLocal` can multiply by the number of virtual threads. Place limits at resource pools or manage resource lifecycles explicitly rather than relying on thread reuse.

## 7. Pinning on Java 21

On Java 21, a virtual thread can become pinned to its carrier thread in certain situations. When a virtual thread is pinned and blocks, the carrier thread is also held back, reducing scheduler utilization.

Two cases to watch for on Java 21:

1. The virtual thread performs a blocking operation while inside a `synchronized` block or `synchronized` method.
2. The virtual thread is executing a native method; the virtual thread cannot unmount from the carrier while running that native method.

Example to review when targeting the Java 21 runtime:

~~~java
synchronized (lock) {
    // Avoid holding an intrinsic monitor while waiting long on I/O.
    remoteClient.callBlockingService();
}
~~~

If the `synchronized` region wraps a prolonged blocking call, the carrier thread can be pinned. Shorten the monitor-held region, perform I/O outside the lock if correctness can be ensured, or evaluate `ReentrantLock` for appropriate cases. Do not replace `synchronized` mechanically: locks still need to protect invariants and atomicity of shared data.

Version note: JDK 24 changed the mechanism so virtual threads are no longer pinned solely by blocking inside a `synchronized` block or method (JEP 491). Because this lesson targets Java 21, Java 21's pinning behavior still needs to be considered when the deployed runtime is JDK 21; do not apply the monitor pinning warning as a blanket rule to newer JDKs. Native methods remain a case requiring separate inspection.

On Java 21, pinning can be investigated using Java Flight Recorder with the `jdk.VirtualThreadPinned` event or by enabling the diagnostic option:

~~~shell
java -Djdk.tracePinnedThreads=full -jar application.jar
~~~

Only use tracing during investigation or in test environments because log volume can be high. Combine observations with realistic load to determine whether pinning is actually a bottleneck.

## 8. Shared state and ThreadLocal

When moving from a small platform-thread pool to many virtual threads, many code sections that previously ran with low concurrency may begin accessing shared state simultaneously. Review:

- Are mutable singletons, caches, and shared collections properly synchronized?
- Might a task inadvertently hold a monitor while calling an external service?
- Does `ThreadLocal` hold large objects, buffers, or resources needing closure?
- Is there any assumption that code always runs on a specific thread or specific thread ID?
- Is `ThreadLocal` being used as a way to cap concurrent connections or sessions?

Virtual threads do not automatically make code thread-safe. Each task needs clear data ownership rules, immutable objects where appropriate, and shared state protected by proper synchronization mechanisms.

## 9. Decision workflow for an execution path

You can evaluate in the following order:

1. **Measure wait time and CPU time.** If tasks are primarily computational, virtual threads usually do not bring throughput benefits.
2. **Identify blocking types.** Check whether I/O, locks, semaphores, native calls, and libraries can unmount virtual threads.
3. **List constrained resources.** Identify connections, quotas, external workers, and queue capacities.
4. **Check pinning and shared state.** Especially `synchronized` and native code if the runtime is Java 21.
5. **Run a trial with the appropriate executor.** Use one virtual thread per blocking task; keep bounded executors for CPU-bound work.
6. **Compare under representative load.** Measure latency, throughput, CPU, heap, waiting tasks, connection wait times, and downstream errors.

Do not decide based solely on an empty thread-creation benchmark. Measurements must represent the real execution path, including libraries, network, database, resource limits, and expected load levels.

## 10. Quick selection table

| Question | If yes | Action to take |
|---|---|---|
| High concurrency and mostly waiting on I/O? | Yes | Try virtual threads |
| Can each task use a simple blocking model? | Yes | An executor creating a virtual thread per task is a suitable choice |
| Tasks mainly using CPU continuously? | Yes | Prefer a bounded platform-thread executor |
| Database or target service has quota/connection limits? | Yes | Add `Semaphore`, connection pool, rate limit, or backpressure |
| Library holds locks while blocking or calls native code? | Yes | Measure pinning and verify compatibility on the deployed JDK |
| `ThreadLocal` holds heavy resources? | Yes | Change lifecycle or move to a bounded resource pool |
| No realistic load metrics yet? | Yes | Measure a baseline before broad migration |

Virtual threads are a good choice when an execution path has many waiting tasks and can release carriers while waiting. The benefits are only sustainable when the application simultaneously manages resource limits, checks libraries, handles shared state, and measures effectiveness on the actual deployed runtime.
