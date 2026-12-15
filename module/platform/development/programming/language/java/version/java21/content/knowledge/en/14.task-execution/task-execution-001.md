# Executors.newVirtualThreadPerTaskExecutor and the One-Thread-Per-Task Model

In Java 21, `Executors.newVirtualThreadPerTaskExecutor()` creates an `ExecutorService` that executes each accepted task in a new virtual thread. Each submitted or executed task gets its own virtual thread. When the task completes, the virtual thread terminates; the executor does not keep a fixed pool of virtual threads for reuse like a traditional thread pool.

This model fits applications with many concurrent tasks that frequently wait on I/O, such as HTTP calls, database queries, or reading and writing data. Virtual threads reduce thread management overhead at scale, but they do not increase CPU capacity, do not automatically limit concurrent requests, and do not replace external resource management.

## 1. API for Creating a Virtual-Thread-Per-Task Executor

The `Executors.newVirtualThreadPerTaskExecutor()` method belongs to the `java.util.concurrent` package and has been available since Java 21:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

ExecutorService executor =
        Executors.newVirtualThreadPerTaskExecutor();
~~~

The return type is `ExecutorService`. Therefore, you can use standard operations such as `execute()`, `submit()`, `invokeAll()`, `shutdown()`, and `close()` to manage tasks.

The key aspect of this executor is its execution model:

- Each task handed to the executor runs on a new virtual thread.
- The virtual thread terminates when the task completes.
- The executor does not reuse a fixed group of virtual threads across tasks.
- The executor can create a large number of virtual threads; it does not impose a fixed concurrency limit like a fixed thread pool.

You can visualize it as:

~~~text
ExecutorService
    |
    +-- task A --> virtual thread A --> terminates
    |
    +-- task B --> virtual thread B --> terminates
    |
    +-- task C --> virtual thread C --> terminates
    |
    +-- task D --> virtual thread D --> terminates
~~~

Each task has its own thread lifecycle. This supports a familiar synchronous programming style: a task can call blocking methods such as reading from a socket or waiting for a response without needing to organize callbacks for every I/O step.

## 2. Submitting and Executing Tasks

You can hand off a task that does not need to return a result using `execute()`:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class Main {
    public static void main(String[] args) {
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {
            executor.execute(() -> {
                System.out.println(
                        "Running on virtual thread: "
                                + Thread.currentThread().isVirtual());
            });
        }
    }
}
~~~

In the example, the executor creates a virtual thread to run the task. The `try-with-resources` block closes the executor when the scope ends; `close()` waits for all handed-off tasks to complete before returning.

If you need to obtain a result or check for task failures, use `submit()`:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class Main {
    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {
            Future<String> future = executor.submit(() -> {
                Thread.sleep(300);
                return "Completed";
            });

            System.out.println(future.get());
        }
    }
}
~~~

`submit()` returns a `Future`. Calling `get()` waits for the task to complete and retrieves the result. If the task finishes with an exception, `get()` throws `ExecutionException`, and the root cause can be retrieved via `getCause()`.

With `submit(Runnable)`, a `Future<?>` can be used to wait for completion or check for errors, even though the task does not return a value. If you only call `execute()`, the application does not receive a `Future` for that task; choose the API based on your result and error management needs.

## 3. Managing the Executor Lifecycle

`ExecutorService` is a resource that needs to be closed after all tasks have been submitted. A straightforward way in Java 21 is using `try-with-resources`:

~~~java
try (ExecutorService executor =
             Executors.newVirtualThreadPerTaskExecutor()) {
    executor.submit(() -> processOrder("ORD-1001"));
    executor.submit(() -> processOrder("ORD-1002"));
    executor.submit(() -> processOrder("ORD-1003"));
}

// Submitted tasks complete before control flow proceeds past here.
System.out.println("All orders processed");
~~~

`ExecutorService` implements `AutoCloseable`. When `close()` is called, the executor initiates an orderly shutdown: it stops accepting new tasks and waits for already submitted tasks to complete before `close()` returns.

You can manage it manually using `shutdown()`:

~~~java
ExecutorService executor =
        Executors.newVirtualThreadPerTaskExecutor();

try {
    executor.submit(() -> processOrder("ORD-1001"));
    executor.submit(() -> processOrder("ORD-1002"));
} finally {
    executor.shutdown();
}
~~~

`shutdown()` stops accepting new tasks while allowing already submitted tasks to continue running. If you need to wait for the executor to finish, you can call `awaitTermination()` after `shutdown()`.

`shutdownNow()` requests running tasks to stop by sending an interrupt to their executing threads and returns tasks that have not yet started, if any. This is a best-effort cancellation request under the executor contract; tasks must cooperate with interruption. You cannot assume every task will stop immediately if it ignores interrupts or is performing an unresponsive operation.

For typical code, `try-with-resources` helps reduce the risk of forgetting to close the executor. If an application needs a specific shutdown deadline or custom cancellation policy, explicitly design the wait timeout, interruption, and handling of incomplete tasks.

## 4. One Virtual Thread Per Task Does Not Mean Unlimited Resources

Virtual threads have lower overhead than platform threads in many scenarios, but each task still consumes real resources. For example:

- Each HTTP request may require a socket and memory for processing state.
- Each database query may occupy a connection in the connection pool.
- External services may limit concurrent requests or requests per second.
- A task may hold buffers, result data, transactions, or other resources while waiting.

If tens of thousands of tasks are sent simultaneously to a database with only 30 connections, virtual threads do not create extra database connections. The remaining tasks may have to wait for connections, consume memory, and increase latency.

Therefore, distinguish between two limits:

1. **Number of tasks that can be created:** the virtual-thread-per-task executor does not impose a fixed concurrency limit.
2. **Number of operations allowed to access a shared resource:** the application must limit access according to the actual capacity of the database, remote service, file descriptors, or other systems.

Virtual threads help handle many concurrently waiting tasks with low thread overhead; they do not replace backpressure, rate limiting, or connection limits.

## 5. Limiting Concurrency with Semaphore When Needed

If an external service only allows up to a certain number of concurrent requests, you can use a `Semaphore` to limit the number of tasks entering the section that accesses that resource.

~~~java
import java.util.concurrent.Semaphore;

Semaphore permits = new Semaphore(20);

void callRemoteService() throws InterruptedException {
    permits.acquire();
    try {
        // Perform the request to the remote service.
        invokeRemoteApi();
    } finally {
        permits.release();
    }
}
~~~

When integrated with a virtual-thread-per-task executor:

~~~java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    for (Request request : requests) {
        executor.submit(() -> {
            permits.acquire();
            try {
                processRequest(request);
            } finally {
                permits.release();
            }
            return null;
        });
    }
}
~~~

In this example, many virtual threads may be created, but at most 20 tasks simultaneously hold a permit to perform the constrained processing section. Other tasks wait for a permit. When a task completes or fails, `finally` ensures the permit is released.

If `acquire()` is interrupted before obtaining a permit, the task exits along its exception path and must not call `release()` for a permit it never acquired. Placing `acquire()` before `try-finally` as shown helps avoid releasing a permit erroneously.

`Semaphore` is one way to limit concurrency per resource. Depending on the system, it may be more appropriate to directly use a connection pool, a networking library bulkhead, or a rate limiter. Do not pick an arbitrary limit without basing it on system capacity and latency targets.

## 6. What Workloads Are Virtual Threads Best Suited For?

Virtual threads are especially useful for tasks with significant wait time:

- Calling multiple independent HTTP services.
- Handling web requests with synchronous I/O steps.
- Querying databases or message brokers.
- Reading/writing files or waiting on sockets.
- Combining multiple blocking operations in a readable control flow.

For example, each request can call two independent services and wait for their results:

~~~java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<Customer> customerFuture =
            executor.submit(() -> customerService.find(customerId));

    Future<List<Order>> ordersFuture =
            executor.submit(() -> orderService.findByCustomer(customerId));

    Customer customer = customerFuture.get();
    List<Order> orders = ordersFuture.get();

    return new CustomerSummary(customer, orders);
}
~~~

Both operations can proceed concurrently. The current thread waits for the results using `Future.get()`, while each task runs in its own virtual thread.

Virtual threads do not make a CPU-bound task run faster simply by changing the thread type. If each task mainly performs continuous computation, the number of tasks running concurrently is still bounded by CPU cores and machine resources. For CPU-bound work, an executor with a number of platform thread workers bounded to CPU capacity is usually more suitable.

## 7. Do Not Use a Virtual-Thread-Per-Task Executor Like a Traditional Thread Pool

A fixed thread pool typically reuses a fixed number of platform threads to execute many tasks. A virtual-thread-per-task executor uses a different model: creating a new virtual thread for each task.

| Characteristic | Fixed thread pool | Virtual-thread-per-task executor |
|---|---|---|
| Execution thread | Reuses a fixed group of platform threads | Creates a new virtual thread for each task |
| Concurrency | Bounded by worker count | No fixed concurrency limit |
| I/O-waiting task | Worker is occupied during wait time | Virtual thread can yield its carrier when the blocking operation supports unmounting |
| External resource limits | Must be managed | Still must be managed |
| Best suited for | CPU-bound work or when worker count must be bounded | Many concurrent tasks, mostly waiting on I/O |

You should not create a pool of virtual threads for reuse. The virtual thread model is designed around the principle of one virtual thread per task; when the task finishes, the thread terminates. If you need to limit the number of concurrent operations, constrain the resource or work section using a semaphore, connection pool, or equivalent mechanism instead of keeping a group of virtual threads waiting to be reused.

## 8. Handling Results and Errors of Multiple Tasks

When submitting multiple `Callable` instances, each `Future` represents the result of one task. You can store the `Future` objects to collect results afterward:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

try (ExecutorService executor =
             Executors.newVirtualThreadPerTaskExecutor()) {
    List<Future<String>> futures = new ArrayList<>();

    for (String id : orderIds) {
        futures.add(executor.submit(() -> loadOrder(id)));
    }

    for (Future<String> future : futures) {
        String result = future.get();
        System.out.println(result);
    }
}
~~~

The `get()` loop here collects results in the order the `Future` objects were added to the list. It does not mean the tasks run sequentially: the virtual threads were launched independently by the executor and may complete in a different order.

If a task fails, its corresponding `Future` reports the error via `ExecutionException` when `get()` is called. The application must decide whether to continue processing other results, cancel remaining tasks, or propagate the error to the caller.

If you only use `execute()` or `submit()` and ignore the `Future`, the executor still waits for tasks to finish when closing, but the application may fail to observe exceptions as needed. When results and errors matter, keep and inspect the `Future`.

## 9. invokeAll and invokeAny

`ExecutorService` also provides `invokeAll()` and `invokeAny()` to execute a group of `Callable` tasks:

- `invokeAll()` submits a collection of tasks and returns a list of `Future` objects after all tasks complete. If the call is interrupted while waiting, incomplete tasks are cancelled and the method throws `InterruptedException`.
- `invokeAny()` returns the result of one task that completes successfully and cancels the remaining tasks. If no task succeeds, the method throws `ExecutionException`.

Example with `invokeAll()`:

~~~java
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

List<Callable<Integer>> tasks = List.of(
        () -> calculate(10),
        () -> calculate(20),
        () -> calculate(30)
);

try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    List<Future<Integer>> results = executor.invokeAll(tasks);

    for (Future<Integer> result : results) {
        System.out.println(result.get());
    }
}
~~~

The tasks in the list can run concurrently on different virtual threads. `invokeAll()` is appropriate when you need to wait for all results. If you only need the first successful result, `invokeAny()` may be more suitable, though you must consider cancellation and side effects of the remaining tasks.

These methods do not create a business concurrency limit on their own. If the list contains a very large number of tasks, the executor may still create a very large number of virtual threads; bound the load according to system capacity.

## 10. Task Cancellation and Handling Interruption

You can request cancellation of a task via `Future.cancel(true)`. The `true` argument requests interrupting the thread executing the task if the task has already started.

~~~java
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<Void> future = executor.submit(() -> {
        try {
            performLongOperation();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            cleanup();
        }
        return null;
    });

    // Cancel the task and request interruption if the task has started.
    future.cancel(true);
}
~~~

Interruption is a cooperative mechanism. A task needs to check or respond to interrupts, especially when waiting on APIs that can throw `InterruptedException`. If a task ignores interrupts and keeps running, a cancel request cannot guarantee an immediate stop.

When writing tasks, you should:

- Not swallow `InterruptedException` and continue as if nothing happened.
- If `InterruptedException` cannot be thrown to the caller, restore the interrupt status with `Thread.currentThread().interrupt()`.
- Release resources in `finally` or using an appropriate resource management mechanism.
- Design I/O operations and service calls with timeouts if they could otherwise wait indefinitely.

Cancelling a task also does not automatically undo side effects that have already occurred, such as data written to a database or requests sent to a remote service. Design idempotency or compensation mechanisms when business requirements demand it.

## 11. Blocking Considerations and Virtual Thread Limitations in Java 21

Virtual threads allow code to use familiar blocking operations. For many blocking operations in the JDK libraries, a virtual thread can unmount from its carrier thread while waiting, allowing the carrier to serve other virtual threads.

However, not every blocking operation can yield its carrier in every situation. In Java 21, a virtual thread can become pinned to its carrier when executing a blocking operation inside certain `synchronized` blocks or native methods. When pinning happens frequently, scalability can degrade.

For tasks using virtual threads:

- Avoid holding monitors for long periods while calling remote services or performing blocking I/O.
- Measure performance with a workload close to production.
- Use Java Flight Recorder and appropriate observability tools to detect pinning or bottlenecks.
- Do not fix the number of virtual threads based on the carrier thread count; the scheduler manages scheduling virtual threads onto underlying platform threads.

Virtual threads reduce thread overhead for I/O-waiting workloads, but they do not eliminate lock contention, connection limits, file descriptor limits, service response times, or memory pressure.

## 12. Common Design Mistakes

| Inappropriate approach | Consequence | Remedy |
|---|---|---|
| Assuming the executor limits the number of concurrent tasks | Too many tasks may wait on a database or service simultaneously | Use a semaphore, connection pool, or rate limiter |
| Using virtual threads as pooled worker threads | Goes against the one-task-one-thread model | Create an executor via `newVirtualThreadPerTaskExecutor()` for the work scope |
| Using virtual threads for heavy CPU-bound computation with very high task counts | Increases CPU and memory contention without increasing compute capacity | Bound CPU-bound tasks according to CPU capacity |
| Forgetting to close the executor | Tasks and threads may outlive the intended scope | Use `try-with-resources` or shutdown with waiting |
| Ignoring the `Future` when tasks can fail | Unable to observe results or exceptions as needed | Keep the `Future` and call `get()` |
| Swallowing `InterruptedException` | Tasks are hard to stop on timeout or shutdown | Restore the interrupt status or propagate the exception |
| Assuming `cancel(true)` undoes side effects | External state may already have been updated | Design idempotency and compensating actions |
| Submitting unbounded tasks from input | Increases memory, socket usage, and downstream pressure | Apply admission control and backpressure |

## 13. Adoption Workflow in an Application

When migrating a group of tasks to a virtual-thread-per-task executor, you can follow this sequence:

1. Identify the unit of work: a request, an I/O task, or an independent unit of processing.
2. Check whether the task primarily waits on I/O or consumes CPU.
3. Create the executor using `Executors.newVirtualThreadPerTaskExecutor()`.
4. Submit tasks with `execute()` if no `Future` is needed, or `submit()` if results and completion status are needed.
5. Identify limits of databases, HTTP clients, brokers, and shared resources.
6. Add a semaphore, connection pool, or rate limiter at resource boundaries that require throttling.
7. Manage the executor with `try-with-resources` or appropriate `shutdown`/`awaitTermination`.
8. Define how to collect errors, handle timeouts, cancel tasks, and handle interruption.
9. Measure latency, throughput, memory, connection count, and behavior under increasing load.

## Conclusion

`Executors.newVirtualThreadPerTaskExecutor()` provides a virtual-thread-per-task model in Java 21. This model makes it easier to write concurrent applications with many blocking tasks, especially I/O, using straightforward control flow. The executor does not reuse virtual threads like a fixed pool and does not automatically limit concurrency. Applications must still manage executor lifecycle, collect results and errors, handle interruption, and enforce limits according to the capacity of external resources.

## References

- [Java SE 21 API — Executors](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html)
- [Java SE 21 API — ExecutorService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Java SE 21 API — Future](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html)
- [Java SE 21 API — Semaphore](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Semaphore.html)
- [Java SE 21 API — Thread](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html)
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444)
