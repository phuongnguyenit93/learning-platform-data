# Why not use a thread pool to reuse virtual threads

Virtual threads are designed around the **one thread per task** (thread-per-task) model. In Java 21, programs typically create a new virtual thread for each task using `Executors.newVirtualThreadPerTaskExecutor()`. When the task finishes, the virtual thread terminates as well; the runtime automatically manages scheduling and reusing platform threads as carriers to execute virtual threads.

Traditional thread pools were created primarily to reuse platform threads because creating and managing an OS thread carries substantial overhead. Virtual threads are far lighter, so pooling them generally yields no corresponding benefit. Capping the number of virtual threads in a pool also defeats the ability to serve a large number of I/O-waiting tasks concurrently. When you need to limit load or protect shared resources, limit the resource itself or the amount of incoming work accepted, rather than reusing virtual threads.

## 1. What problem do thread pools solve?

With platform threads, creating one thread per task can put pressure on memory, operating system resources, and scheduling overhead as concurrent tasks increase. Thread pools solve this by maintaining a fixed or bounded number of worker threads. Multiple tasks are executed sequentially across those workers.

Example of a fixed thread pool:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

class Main {
    public static void main(String[] args) {
        try (ExecutorService executor = Executors.newFixedThreadPool(8)) {
            for (int i = 0; i < 100; i++) {
                int taskId = i;
                executor.submit(() ->
                    System.out.println("Task " + taskId
                            + " on " + Thread.currentThread())
                );
            }
        }
    }
}
```

The pool has at most eight worker threads running tasks at a time; remaining tasks wait in a queue. This approach can be suitable when you want to cap the number of platform threads, especially for CPU-bound work or systems needing an explicit concurrency cap.

Virtual threads change the equation because the runtime can manage very many lightweight threads atop a smaller number of platform threads. Thus, there is no need to maintain a group of long-lived virtual threads just to save thread creation overhead.

## 2. Virtual threads are designed around one task per thread

A virtual thread is a `Thread` object scheduled by the Java runtime. It does not map one-to-one to an OS thread for its entire lifetime. When a virtual thread performs a blocking operation supported by the runtime, it can be unmounted from its carrier platform thread; the carrier can then run another virtual thread.

This model allows source code to retain a synchronous, readable per-task programming style while the runtime manages sharing platform threads.

Recommended API in Java 21:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

class Main {
    static String fetch(String resource) throws InterruptedException {
        Thread.sleep(100);
        return "Loaded " + resource;
    }

    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {

            var first = executor.submit(() -> fetch("profile"));
            var second = executor.submit(() -> fetch("orders"));

            System.out.println(first.get());
            System.out.println(second.get());
        }
    }
}
```

Each `submit` call creates a new virtual thread to execute the corresponding task. `ExecutorService` here manages task submission and execution lifecycle; it is not a pool that reuses virtual threads.

When closing the executor with try-with-resources, the executor stops accepting new tasks and waits for already submitted tasks to complete. This lifecycle management gives a group of tasks clear start and end boundaries.

## 3. Why should you not pool virtual threads?

### 3.1. Virtual threads have low creation cost

Traditional thread pools reduce how often platform threads are created because platform threads are relatively expensive. Virtual threads are designed to be lightweight so they can be created per task. Creating a new virtual thread is usually simpler and more appropriate than keeping a long-lived virtual thread for reuse.

If you create a pool containing only a fixed number of virtual threads, the number of tasks that can run concurrently is capped by that worker count. When all workers are waiting on I/O, other tasks must wait in a queue even though the runtime could run many more virtual threads on carriers.

### 3.2. Pooling breaks the one-task-per-thread model

One benefit of virtual threads is that each task has its own thread. Stack, execution state, cancellation handling, and thread-attached data have lifetimes tied to the task.

When reusing one virtual thread across multiple tasks, the program reverts to a long-lived worker model. Tasks no longer have a one-to-one relationship with virtual threads, and you may have to manage cleaning up state between runs.

A terminated virtual thread also cannot be restarted. Therefore, a "virtual thread pool" in practice means keeping long-lived worker virtual threads where each worker runs multiple tasks sequentially; it is not putting a terminated virtual thread back into a ready state.

### 3.3. Pooling adds unnecessary queuing and limits

A pool with a fixed number of workers forces tasks to wait whenever all workers are busy. This is precisely the limitation virtual threads were designed to alleviate for workloads with many waiting operations.

If the goal is to protect a database that allows only 20 concurrent queries, capping the entire application at 20 virtual threads is overly broad: tasks that do not access the database are throttled as well. Create a virtual thread per task and limit only the database access section with a semaphore or an appropriate resource control mechanism.

### 3.4. The runtime already reuses carrier platform threads

Virtual threads run on carrier platform threads managed by the scheduler. The runtime is responsible for scheduling virtual threads onto carriers and can reuse carriers across many virtual threads over time.

Hence, the application does not need to create a virtual thread pool to achieve platform thread reuse. Low-level execution resource reuse is already handled by the runtime.

## 4. Do not confuse the virtual-thread-per-task executor with a thread pool

The name `ExecutorService` sometimes leads learners to think every executor is a thread pool. In reality, `ExecutorService` is an abstraction for submitting tasks and managing execution lifecycles; implementations can use different models.

| Executor | Execution model | Does it reuse virtual threads? |
|---|---|---|
| `Executors.newFixedThreadPool(n)` | Uses a fixed number of platform thread workers by default | Not applicable; default workers are platform threads |
| `Executors.newVirtualThreadPerTaskExecutor()` | Creates a new virtual thread for each task | No |
| `Executors.newFixedThreadPool(n, Thread.ofVirtual().factory())` | Uses a fixed number of long-lived virtual thread workers to run multiple tasks | Yes; this is usually not the recommended model |

The example below creates a fixed pool with a virtual thread factory:

```java
var executor = Executors.newFixedThreadPool(
        8,
        Thread.ofVirtual().factory()
);
```

This configuration can create long-lived virtual thread workers that execute multiple tasks sequentially. It recreates worker-pool usage atop virtual threads, caps concurrency at the worker count, and fails to take full advantage of the thread-per-task model.

In Java 21, if you want each task to have its own virtual thread, use:

```java
var executor = Executors.newVirtualThreadPerTaskExecutor();
```

## 5. When you need to limit a resource, limit that resource

Not pooling virtual threads does not mean allowing all tasks to call external resources simultaneously. Virtual threads are lightweight, yet database connections, file descriptors, API quotas, memory, and external service capacity remain finite.

You can use `Semaphore` to limit how many tasks access a resource at the same time:

```java
import java.util.concurrent.Semaphore;

class DatabaseService {
    private final Semaphore permits = new Semaphore(20);

    String loadRecord(String id) throws InterruptedException {
        permits.acquire();
        try {
            // Assume this is an I/O operation to the database.
            return queryDatabase(id);
        } finally {
            permits.release();
        }
    }

    private String queryDatabase(String id) {
        return "record-" + id;
    }
}
```

Once 20 permits are in use, subsequent virtual threads wait at `acquire()`. When a task finishes and calls `release()`, a waiting task can proceed.

This can be combined with the virtual-thread-per-task executor:

```java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    for (String id : recordIds) {
        executor.submit(() -> databaseService.loadRecord(id));
    }
}
```

In this example, each task gets its own virtual thread, while the semaphore limits concurrent database operations to 20. You must ensure `release()` is always called after acquiring a permit; placing it in `finally` handles cases where the operation throws an exception.

A semaphore is only one way to limit concurrency. Depending on requirements, applications can also use connection pools for database connections, rate limiters for time-based request quotas, bounded queues, or backpressure at the intake layer.

## 6. Virtual threads are lightweight, not free

Not pooling virtual threads does not mean you can create unlimited tasks without caring about resources. Each virtual thread still consumes memory, and tasks can hold many objects, buffers, request bodies, or I/O resources while waiting.

`newVirtualThreadPerTaskExecutor()` creates a virtual thread for every submitted task. If the application receives an unbounded flood of tasks, the number of waiting virtual threads can also grow high and put pressure on memory or dependent systems.

Design admission control and backpressure when input can spike:

- Limit the number of requests accepted or in flight.
- Use a bounded queue when business requirements allow tasks to wait in a capacity-limited queue.
- Reject or delay requests when the system is overloaded.
- Limit concurrent connections or operations to each external service.
- Monitor live virtual threads, latency, memory, and resource wait times.

The key distinction is limiting **the number of admitted tasks** versus limiting **the number of operations to a resource**. Do not use a virtual thread pool to inadvertently apply the same limit across every type of work.

## 7. Which workloads suit virtual threads?

Virtual threads are particularly useful for applications with many concurrent tasks where each task spends most of its time on runtime-supported blocking operations such as waiting for HTTP responses, databases, sockets, or file I/O.

For example, a server can handle many concurrent requests. Each request runs in a virtual thread; when a request waits on an external service, the virtual thread can yield its carrier so the runtime can execute another task.

Virtual threads do not make a CPU-bound calculation run faster. If thousands of tasks perform heavy computation simultaneously, they still compete for finite CPU cores. In this case, bound parallelism with an executor of suitable worker count or use parallel processing mechanisms designed for CPU-bound workloads.

| Workload characteristic | Selection guidance |
|---|---|
| Many I/O-waiting tasks, high concurrency needed | Virtual thread-per-task |
| Tasks primarily CPU-bound computation | Bounded platform-thread executor or suitable parallelism mechanism |
| Need to limit concurrent database queries | Virtual thread-per-task combined with semaphore/connection pool |
| Need to limit requests by per-second quota | Rate limiter or admission control |
| Need bounded queues and overload protection | Bounded queue/backpressure |

## 8. ThreadLocal and state across tasks

Virtual threads support `ThreadLocal`, and the one-task-per-virtual-thread model avoids having a worker thread reused for another task and accidentally carrying over thread-local state from the previous task.

When using virtual threads, avoid relying on `ThreadLocal` to cache an expensive resource across many tasks, because each task may get its own virtual thread and the number of virtual threads can be very large. That approach can increase resource copies or retained memory.

Manage resources according to their proper lifecycles:

- Use try-with-resources for per-task closeable resources.
- Use a connection pool for database connections if connection reuse is needed.
- Pass context explicitly or use an appropriate context mechanism rather than relying on reused worker threads.
- Avoid storing large objects in thread-locals unnecessarily.

Pooling virtual threads also complicates cleaning up `ThreadLocal` between tasks, because state attached to a thread can persist across multiple task executions on the same worker.

## 9. Task lifecycle and cancellation handling

With thread-per-task, a virtual thread's lifecycle is bound to a specific task. When the task ends, the virtual thread ends; there is no need to return it to a pool to await the next task.

Use `ExecutorService` with an explicit scope to manage tasks:

```java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    var result = executor.submit(() -> performOperation());

    // Can retrieve the result, handle errors, or cancel the task via Future.
    System.out.println(result.get());
}
```

If you need to cancel a task, you can use `Future.cancel(true)` and ensure task code responds to interruption properly. Virtual threads still obey Java's interrupt mechanism; using virtual threads does not automatically make arbitrary I/O operations or arbitrary code safely cancellable.

Do not keep a virtual thread in a pool just to reuse it after a task completes. If multiple related tasks need to share state, manage that state in an object or component with an appropriate lifecycle rather than tying it to a worker thread.

## 10. Common misconceptions

| Misconception | Reality |
|---|---|
| Virtual threads need a pool like platform threads | Virtual threads have low creation cost and are designed for thread-per-task |
| `newVirtualThreadPerTaskExecutor()` is a virtual thread pool | This executor creates a new virtual thread for each task |
| Not pooling means no need to limit concurrency | You still need resource limits, admission control, and backpressure |
| Virtual threads make CPU-bound tasks faster | They primarily improve scalability for I/O-waiting workloads |
| Virtual threads are lighter OS threads | Virtual threads are scheduled by the runtime onto carrier platform threads |
| You can create infinite virtual threads with no limit | Threads are lightweight but still consume memory and task resources |
| ThreadLocal is always a good place to cache connections | Pool connections at the resource level, do not pool virtual threads |

## 11. Selection rules in Java 21

When building Java 21 applications, you can apply the following principles:

1. Create one virtual thread per task using `Executors.newVirtualThreadPerTaskExecutor()`.
2. Do not use a fixed pool to reuse virtual thread workers.
3. Let the runtime schedule virtual threads onto carrier platform threads.
4. Use semaphores, connection pools, rate limiters, or backpressure to protect finite resources.
5. Control the number of admitted tasks if input can grow without bound.
6. Use bounded parallelism for CPU-bound workloads.
7. Manage state and resources according to task lifecycle; avoid using ThreadLocal to cache shared resources.
8. Manage executor lifecycle and handle interruption/task cancellation properly.

Virtual threads deliver their benefits when used as thread-per-task. Thread pools originally solved the cost and limits of platform threads; reusing virtual threads reduces concurrency and brings back the long-lived worker model. Let the runtime reuse carrier threads, while the application creates virtual threads per task and limits the specific resources that need protection.

## References

- [Oracle Java 21 — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html)
- [Oracle Java SE 21 API — Executors](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html)
- [Oracle Java SE 21 API — Thread](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html)
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444)
