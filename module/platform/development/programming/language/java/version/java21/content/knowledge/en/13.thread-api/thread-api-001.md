# Creating and Starting with Thread.startVirtualThread

Java 21 provides the static method `Thread.startVirtualThread(Runnable task)` to create a virtual thread and begin running the task immediately. The method returns the `Thread` object representing the started virtual thread, allowing the caller to wait for completion with `join()`, check its state, or send an interrupt request with `interrupt()`.

This is a concise way to run an independent task on a virtual thread. The API was finalized in Java 21 via JEP 444 and does not require enabling Preview features.

## 1. Syntax and Behavior of startVirtualThread

Syntax:

```java
public static Thread startVirtualThread(Runnable task)
```

The method accepts a `Runnable`, creates a new virtual thread, schedules it to execute the task, and returns the `Thread` object. When the method returns, the thread has already been started; the caller does not need to and must not call `start()` again on that object.

Minimal example:

```java
public class StartVirtualThreadDemo {
    public static void main(String[] args) throws InterruptedException {
        Thread worker = Thread.startVirtualThread(() -> {
            System.out.println("Running in virtual thread: "
                    + Thread.currentThread().isVirtual());
            loadData();
        });

        worker.join();
        System.out.println("Worker finished");
    }

    private static void loadData() {
        System.out.println("Loading data...");
    }
}
```

`Thread.currentThread().isVirtual()` returns `true` inside the task. `join()` makes the calling thread wait until the virtual thread terminates. If `join()` is omitted and the `main` thread finishes, the JVM may exit while the virtual thread is still running because virtual threads are daemon threads.

## 2. How startVirtualThread Differs from Calling run()

`Thread.startVirtualThread(task)` creates a separate thread and starts the task on that virtual thread. Calling `task.run()` directly only executes the task body on the current thread; it does not create a new thread.

```java
Runnable task = () -> {
    System.out.println(Thread.currentThread().isVirtual());
};

// Run the task on a new virtual thread.
Thread worker = Thread.startVirtualThread(task);

// Wait for the started thread.
worker.join();
```

Do not call `worker.start()` after `startVirtualThread()`: the thread has already been started, and calling `start()` again throws `IllegalThreadStateException`. There is also no need to call `run()` on the returned object to begin the task.

## 3. Keeping the Thread to Manage Its Lifecycle

The return value is a regular `Thread` in the Java API. An application can use it to:

- `join()` to wait for the task to complete.
- `isAlive()` to check whether the thread is still running.
- `interrupt()` to request that the thread stop or cancel an interruptible blocking operation.
- `getName()` to get the thread name for logging and diagnostics.
- `isVirtual()` to confirm that the thread is a virtual thread.

Example of starting multiple tasks and waiting for all of them to finish:

```java
static void runTasks() throws InterruptedException {
    Thread first = Thread.startVirtualThread(() -> process("first"));
    Thread second = Thread.startVirtualThread(() -> process("second"));
    Thread third = Thread.startVirtualThread(() -> process("third"));

    first.join();
    second.join();
    third.join();
}

static void process(String taskName) {
    System.out.println("Processing " + taskName);
}
```

Virtual threads can run concurrently; do not rely on log output order to infer completion order. Calling `join()` on each thread only guarantees that the corresponding thread has terminated when the call returns.

According to the Java Memory Model, every action prior to calling `startVirtualThread` happens-before any action in the new virtual thread. Similarly, actions in a thread happen-before another thread detects that the thread has terminated, such as when `join()` returns normally. Therefore, `join()` also acts as a synchronization point for the calling thread to observe results written by the task before it finished.

## 4. Naming Virtual Threads When Needed

`Thread.startVirtualThread(Runnable)` is a concise convenience method and does not take a naming parameter. If you need to assign a name to track logs or thread dumps, use the virtual thread builder:

```java
Thread worker = Thread.ofVirtual()
        .name("order-loader")
        .start(() -> loadOrder(42));

worker.join();
```

`Thread.ofVirtual()` returns a builder for virtual threads. Calling `name(...)` configures the name before `start(...)` creates and starts the thread. Use the builder when additional configuration is needed; use `Thread.startVirtualThread(...)` when you only need to quickly create and run a `Runnable`.

## 5. Handling Interruption

`interrupt()` sends an interrupt request to the thread. This is a cooperative signal: the task must check the interrupt status or handle `InterruptedException` from blocking operations that support interruption.

```java
static void runInterruptibleTask() throws InterruptedException {
    java.util.concurrent.CountDownLatch ready =
            new java.util.concurrent.CountDownLatch(1);
    Thread worker = Thread.startVirtualThread(() -> {
        try {
            ready.countDown();
            Thread.sleep(10_000);
            doSmallUnitOfWork();
        } catch (InterruptedException e) {
            // Sleep received the interrupt request and cleared the interrupt status.
            releaseResources();
            Thread.currentThread().interrupt();
        }
    });

    // Illustrative example: request the task to stop.
    ready.await();
    worker.interrupt();
    worker.join();
}
```

When a method throws `InterruptedException`, the interrupt status is typically cleared. If the exception cannot be propagated to the caller, handler code typically restores the status with `Thread.currentThread().interrupt()` after cleanup. Do not use interrupts as a way to force the JVM to immediately terminate an uncooperative task.

## 6. Virtual Threads Are Daemon Threads

Virtual threads are always daemon threads. The JVM does not keep the process alive merely to wait for daemon threads to finish. Therefore, if `main` exits and no non-daemon platform threads remain running, the JVM may begin shutting down even if virtual threads have not finished.

```java
public static void main(String[] args) throws InterruptedException {
    Thread worker = Thread.startVirtualThread(() -> {
        performImportantWork();
    });

    worker.join(); // Wait for the important work to finish.
}
```

Retain the `Thread` and wait with `join()` when the calling thread must ensure the task completes. In server applications, the lifecycle of platform threads serving requests is typically already managed by the runtime; it is still necessary to clearly define who is responsible for waiting on, canceling, and handling errors from the task.

## 7. startVirtualThread Only Accepts Runnable

`Runnable` does not return a value. `startVirtualThread` returns a `Thread`, not a `Future<T>`, so there is no `get()` method to retrieve the task's result.

If you need a result or need to propagate an exception back to the calling thread, you can use `CompletableFuture` alongside `startVirtualThread`, or use an `ExecutorService` with `submit(Callable<T>)`.

Example with `CompletableFuture`:

```java
import java.util.concurrent.CompletableFuture;

static CompletableFuture<String> loadAsync() {
    CompletableFuture<String> result = new CompletableFuture<>();

    Thread.startVirtualThread(() -> {
        try {
            result.complete(loadFromService());
        } catch (Exception e) {
            result.completeExceptionally(e);
        }
    });

    return result;
}
```

The method returns the `CompletableFuture` immediately after starting the virtual thread; the caller can attach a continuation or call `join()` where the result is actually needed. `CompletableFuture.join()` waits for the result and propagates completion errors as a `CompletionException`. For multiple tasks that need to be managed together, `Executors.newVirtualThreadPerTaskExecutor()` generally provides a clearer lifecycle structure.

## 8. Handling Errors Inside Tasks

An uncaught exception inside a task causes the virtual thread to terminate abnormally and is passed to the thread's uncaught exception handler. `Thread.join()` only waits for the thread to terminate; it does not rethrow exceptions that occurred inside that thread.

```java
Thread worker = Thread.startVirtualThread(() -> {
    throw new IllegalStateException("Cannot process request");
});

worker.join();
// join() completes when worker terminates; worker's exception
// is handled by the uncaught exception handler.
```

For business tasks, actively catch and propagate errors through an appropriate result mechanism, log with context, or complete a `CompletableFuture` exceptionally. Do not assume that a successful `join()` means the task body ran successfully.

## 9. Limitations and Usage Guidelines

- Create one virtual thread per independent task; do not pool virtual threads for reuse.
- Use virtual threads primarily for workloads with significant I/O wait time or compatible blocking operations.
- Virtual threads do not make CPU-bound computations run faster and do not increase the number of CPU cores.
- Bound finite resources such as database connections, API quotas, or concurrent request counts using semaphores, connection pools, or backpressure; do not use the number of virtual threads as a resource limit.
- Virtual threads are always daemon threads and have priority `NORM_PRIORITY`; do not use priority to schedule or control task execution order.
- If you need to configure the name or builder properties before starting, use `Thread.ofVirtual()` instead of the convenience method.

## 10. startVirtualThread and Related APIs

| API | Purpose |
|---|---|
| `Thread.startVirtualThread(Runnable)` | Create and immediately start a virtual thread |
| `Thread.ofVirtual()` | Obtain a builder to configure a virtual thread before starting |
| `Thread.isVirtual()` | Check whether the current thread or a given thread is a virtual thread |
| `Thread.join()` | Wait for a thread to terminate |
| `Thread.interrupt()` | Send an interrupt request to a thread |
| `Executors.newVirtualThreadPerTaskExecutor()` | Create an executor that runs each task on a virtual thread; suitable for managing a group of tasks |

## 11. Compiling with Java 21

`Thread.startVirtualThread(Runnable)` is provided in Java 21 and is not a Preview API. Compile the example targeting release 21:

```bash
javac --release 21 -d out src/StartVirtualThreadDemo.java
java -cp out StartVirtualThreadDemo
```

Set the compiler release or toolchain to Java 21 to ensure the API is checked against the target version. Do not pass `--enable-preview` for virtual threads.

## 12. References

- [Java SE 21 API — Thread.startVirtualThread(Runnable)](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html#startVirtualThread(java.lang.Runnable))
- [Java SE 21 API — Thread.Builder.OfVirtual](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.Builder.OfVirtual.html)
- [Java SE 21 API — Executors](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html)
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444)
- [Oracle — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html)
