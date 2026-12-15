# Daemon status and its impact on JVM termination

In Java 21, every virtual thread is a daemon thread. This means virtual threads do not keep the Java Virtual Machine (JVM) running once all non-daemon threads have terminated. If an application has only virtual threads left doing work, the JVM can begin shutting down without waiting for those tasks to complete.

This characteristic directly affects how application lifecycles are structured. Virtual threads are suited for executing many concurrent tasks, but the application must still manage awaiting results, closing executors, and keeping coordinating threads alive long enough for critical work to finish.

## 1. How do daemon threads affect the JVM lifecycle?

Java classifies threads into two groups:

- **User threads (non-daemon):** threads without daemon status. While a user thread is still running, the JVM does not terminate simply because the `main` thread has returned.
- **Daemon threads:** background threads that do not keep the JVM alive. When no user threads remain, the JVM can initiate shutdown even if daemon threads are still running.

This rule applies to both platform threads and virtual threads. What is specific to virtual threads in Java 21 is that they always have daemon status.

For example, a platform thread created in the conventional way defaults to non-daemon if created from a non-daemon thread. Its daemon status can be changed before starting via `setDaemon(...)`. Virtual threads, however, are always daemon and cannot be changed to non-daemon.

When all non-daemon threads have finished, the JVM begins the shutdown process. Registered shutdown hooks may run during this process; however, applications must not treat shutdown hook execution as a guarantee that all in-flight virtual threads will complete.

## 2. Virtual threads are always daemon threads

Virtual threads created using official Java 21 APIs, such as `Thread.ofVirtual()` or `Thread.startVirtualThread()`, always have `isDaemon()` return `true`.

~~~java
Thread worker = Thread.ofVirtual().unstarted(() -> {
    System.out.println("Working in a virtual thread");
});

System.out.println(worker.isVirtual()); // true
System.out.println(worker.isDaemon());  // true
~~~

Daemon status can be checked before starting. There is no need to call `setDaemon(true)` because a virtual thread already has this status upon creation.

You cannot change a virtual thread to non-daemon with `setDaemon(false)`. Java rejects requests to alter a virtual thread's daemon status with an `IllegalArgumentException`. Therefore, do not design an application's lifecycle around the assumption that you can keep the JVM alive by turning a virtual thread into a user thread.

Daemon status does not mean virtual threads have lower priority, are not executed by the scheduler, or are automatically stopped when idle. It solely determines the thread's role in JVM termination rules.

## 3. What happens if main finishes before a virtual thread?

A common mistake is starting a virtual thread and letting the `main` method finish immediately without awaiting the work. If no other non-daemon threads remain, the JVM can initiate shutdown before the virtual thread completes.

~~~java
public class Main {
    public static void main(String[] args) {
        Thread worker = Thread.startVirtualThread(() -> {
            try {
                Thread.sleep(2_000);
                System.out.println("Task completed");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        System.out.println("Main is ending");
    }
}
~~~

In this example, `main` does not wait for `worker`. The line `Main is ending` may be printed, and then the JVM can terminate while only the sleeping virtual thread remains. There is no guarantee that `Task completed` will be printed.

Do not rely on accidental timing to conclude that a virtual thread will always execute in time. On one run, the task might finish before `main` exits; on another run, the JVM might initiate shutdown before the task finishes.

If a task's result is needed, await the thread or manage tasks via an executor and `Future`.

## 4. Using join() to wait for a virtual thread to complete

`Thread.join()` causes the calling thread to wait until the target thread terminates. This is the direct approach when the application creates and manages an individual virtual thread manually.

~~~java
public class Main {
    public static void main(String[] args) throws InterruptedException {
        Thread worker = Thread.ofVirtual().start(() -> {
            try {
                Thread.sleep(1_000);
                System.out.println("Task completed");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        worker.join();
        System.out.println("Main continues after worker");
    }
}
~~~

The guaranteed output order is:

1. The virtual thread executes the task and prints `Task completed`.
2. `worker.join()` returns after `worker` has finished.
3. The `main` thread continues and prints `Main continues after worker`.

In the example, `main` is a non-daemon thread so the JVM stays alive while `main` is waiting. `join()` does not change the virtual thread's daemon status; it simply coordinates lifecycles by waiting for the task to finish.

If the thread calling `join()` is interrupted, the method throws `InterruptedException`. The application must decide whether to handle wait cancellation or restore interrupt status per the current method's contract.

## 5. Using ExecutorService to manage multiple virtual threads

For multiple tasks, `Executors.newVirtualThreadPerTaskExecutor()` provides an `ExecutorService` that creates one virtual thread per submitted task. Manage the executor with try-with-resources so closing the executor is tied to the scope of work.

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class Main {
    public static void main(String[] args) {
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {
            executor.submit(() -> {
                System.out.println("Task A");
            });

            executor.submit(() -> {
                System.out.println("Task B");
            });
        }

        System.out.println("All submitted tasks have completed");
    }
}
~~~

When exiting the `try` block, `ExecutorService.close()` initiates an orderly shutdown and waits for submitted tasks to complete before returning. Thus, `main` does not leave the executor management scope while submitted tasks are still incomplete.

`ExecutorService.close()` is an API present since Java 19/prior to Java 21's finalization and works normally with the virtual-thread-per-task executor. No preview APIs are needed to manage the executor's lifecycle.

This pattern is especially helpful when there are many independent tasks. It consolidates submission, awaiting, and closing the executor into a clear scope, rather than creating threads and tracking each thread manually.

## 6. Using Future.get() when a specific result is needed

`submit()` returns a `Future`. Calling `get()` makes the current thread wait until the task completes and retrieves the task's result or failure.

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class Main {
    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {

            Future<String> future = executor.submit(() -> {
                Thread.sleep(500);
                return "Result from virtual thread";
            });

            String result = future.get();
            System.out.println(result);
        }
    }
}
~~~

`future.get()` has two key purposes:

- Waiting for the corresponding task to finish before continuing.
- Returning the result or reporting an execution failure via `ExecutionException`.

If the thread calling `get()` is interrupted, the method throws `InterruptedException`. You can use `get(timeout, unit)` when a wait timeout is needed; upon timeout, `TimeoutException` is thrown, but the task is not automatically canceled merely because the wait timed out.

`Future.get()` is appropriate when the program needs the result of a specific task. If you only need to ensure all tasks within an executor scope finish, try-with-resources with `ExecutorService.close()` can be a simpler management approach.

## 7. Distinguishing main finishing, closing an executor, and task completion

These three events have different meanings:

| Event | Meaning |
|---|---|
| `main` method ends | The `main` thread has completed; other non-daemon threads can still keep the JVM alive |
| Virtual thread ends | A specific task has completed; this does not by itself terminate the JVM if non-daemon threads remain |
| `ExecutorService.close()` returns | The executor has shut down and submitted tasks have completed according to the executor's close contract |

Do not infer that `main` ending means all virtual threads have finished. Conversely, do not infer that a running virtual thread guarantees the JVM will keep running.

Clearly identify which component is responsible for awaiting work. In simple applications, `main` can call `join()` or `Future.get()`. In applications using an executor, a try-with-resources scope can take responsibility for awaiting and closing the executor.

## 8. Shutdown hooks do not replace task lifecycle management

The JVM supports registering shutdown hooks via `Runtime.addShutdownHook(...)`. Hooks are run when the JVM begins shutdown under runtime conditions. Hooks are commonly used to release resources or complete bounded cleanup operations.

~~~java
Runtime.getRuntime().addShutdownHook(
    new Thread(() -> System.out.println("Shutdown hook running"))
);
~~~

A shutdown hook does not turn virtual threads into non-daemon threads and does not guarantee that a background task will finish before JVM shutdown. Do not use shutdown hooks as a substitute for `join()`, `Future.get()`, or properly closing executors.

If an application needs to finish writing data, sending results, or closing resources before exiting, coordinate those tasks in the main control flow and exit only after completion or after handling timeouts/task cancellation as required.

## 9. Common misconceptions

| Misconception | Actual behavior in Java 21 |
|---|---|
| A virtual thread is non-daemon if created from `main` | Virtual threads are always daemon, regardless of what thread created them |
| You can call `setDaemon(false)` to keep the JVM alive | Cannot change a virtual thread's daemon status; the request is rejected |
| An executor automatically keeps the JVM alive because it has tasks | The virtual-thread-per-task executor runs tasks on virtual threads; the executor must be properly managed and awaited |
| Once `main` finishes, all virtual threads are done | `main` can finish while virtual threads are still running |
| Simply starting a virtual thread makes the JVM wait | The JVM does not wait for daemon threads when no non-daemon threads remain |
| `Future.get(timeout, unit)` timing out cancels the task | Timeout only ends the wait; to cancel, request cancellation explicitly and handle interruption |
| Shutdown hooks guarantee every virtual thread completes | Shutdown hooks are a shutdown cleanup mechanism, not a substitute for task coordination |

## 10. Virtual thread lifecycle management checklist

When designing a Java 21 application using virtual threads, verify:

1. Must tasks complete before the application exits?
2. If yes, which thread awaits the result: `main`, a coordinator thread, or `Future.get()`?
3. If using an executor, is the executor closed in the proper scope via try-with-resources or an appropriate shutdown?
4. Can any task wait indefinitely and cause `join()`, `get()`, or `close()` to hang?
5. Are timeouts handled separately from task cancellation?
6. When catching `InterruptedException`, does the code handle interrupt status and stop work appropriately?
7. Are shutdown hooks being misused in place of properly awaiting tasks?

## Conclusion

In Java 21, virtual threads are always daemon threads and do not keep the JVM alive once all non-daemon threads have terminated. Therefore, starting a virtual thread does not mean the JVM will wait for the task to complete. Use `join()` for individual threads, `Future.get()` when results are needed, and manage `ExecutorService` with try-with-resources when running multiple tasks. The application's lifecycle must actively await or cancel work by contract rather than relying on daemon status.

## References

- [Java SE 21 API — Thread](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html)
- [Java SE 21 API — ExecutorService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Java SE 21 API — Executors](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html)
- [Java SE 21 API — Future](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html)
- [Java Language Specification, Java SE 21 — Program Exit (§12.8)](https://docs.oracle.com/javase/specs/jls/se21/html/jls-12.html)
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444)
