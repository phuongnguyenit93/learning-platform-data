# Compatibility with the Thread API and existing blocking code

A virtual thread in Java 21 is a **java.lang.Thread** object. Therefore, most application code using Thread, Runnable, ExecutorService, ThreadLocal, and blocking I/O APIs can continue operating when tasks run on virtual threads. The areas needing review lie in assumptions tied to platform threads, such as thread pools reusing workers, ThreadLocal used as a cache, daemon/priority settings, and blocking sections that hold monitors.

Virtual threads are suited for tasks with significant time spent waiting on I/O or waiting for resources. They help increase concurrency capacity; by themselves, they do not make a CPU computation run faster. When migrating existing code, keep business logic unchanged first, then inspect places that rely on platform-thread-specific behavior.

## 1. A virtual thread is still a Thread

A virtual thread is an instance of Thread and uses the same fundamental programming model. Code calling **Thread.currentThread()**, **Thread.interrupt()**, **Thread.join()**, **Thread.sleep()**, or using Runnable can still run on virtual threads.

~~~java
class ThreadCompatibility {
    static void handleRequest() throws InterruptedException {
        Thread current = Thread.currentThread();

        System.out.println("Thread: " + current);
        System.out.println("Virtual: " + current.isVirtual());

        Thread.sleep(100);
    }
}
~~~

**Thread.currentThread()** returns the Thread object representing the executing virtual thread. The **isVirtual()** method lets you check the thread type when branching behavior is genuinely needed. Avoid using this check to maintain two versions of business logic unless there is a specific technical requirement.

You can create a virtual thread using the Thread Builder:

~~~java
class StartVirtualThread {
    static void startTask(Runnable task) {
        Thread thread = Thread.ofVirtual()
                .name("request-handler")
                .start(task);
    }
}
~~~

Or use the convenience method **Thread.startVirtualThread(task)** when no extra configuration is needed. Public constructors such as **new Thread(task)** still create platform threads; they do not automatically switch to virtual threads.

If an existing API requires a **ThreadFactory**, you can supply a factory that creates virtual threads:

~~~java
import java.util.concurrent.ThreadFactory;

class VirtualThreadFactoryExample {
    static ThreadFactory requestThreads() {
        return Thread.ofVirtual()
                .name("request-", 0)
                .factory();
    }
}
~~~

## 2. Using ExecutorService to run existing blocking code

A low-impact way to migrate existing code is to keep the **ExecutorService** API and replace the platform-thread executor with **Executors.newVirtualThreadPerTaskExecutor()**. Each submitted task will run on its own virtual thread.

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

class VirtualThreadExecutorExample {
    static String loadProfile(String userId) throws InterruptedException {
        // Represents a blocking I/O call.
        Thread.sleep(100);
        return "Profile of " + userId;
    }

    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {
            Future<String> result =
                    executor.submit(() -> loadProfile("user-42"));

            System.out.println(result.get());
        }
    }
}
~~~

Familiar methods like **submit()**, **invokeAll()**, **Future.get()**, **shutdown()**, and **awaitTermination()** remain part of the ExecutorService contract. Hence, code depending on this interface can often switch executors without rewriting task submission.

The executor created by **newVirtualThreadPerTaskExecutor()** creates a new virtual thread for every task and places no limit on the number of threads created. It is not a thread pool that reuses workers. If existing code casts the executor to ThreadPoolExecutor, inspects an internal queue, or relies on a fixed worker count, that portion must be redesigned to match the new contract.

Do not create pools to reuse virtual threads. The recommended model is creating one virtual thread per task; limit the resources that tasks consume rather than limiting the number of virtual threads.

## 3. Blocking I/O can usually keep its writing style

A virtual thread can suspend when calling a blocking operation supported by the runtime. When that happens, the virtual thread is detached from its carrier platform thread while waiting; the carrier can run another virtual thread. When the operation finishes, the runtime schedules the virtual thread to continue.

This allows retaining the familiar sequential programming style:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

class BlockingClient {
    static String readResponse(String host, int port) throws IOException {
        try (Socket socket = new Socket(host, port);
             BufferedReader reader = new BufferedReader(
                     new InputStreamReader(
                             socket.getInputStream(),
                             StandardCharsets.UTF_8
                     )
             )) {
            return reader.readLine();
        }
    }
}
~~~

When **readLine()** has to wait for data from the socket, the virtual thread can yield its carrier so another task can proceed. There is no need to turn every blocking call into callbacks or CompletableFuture chains solely to achieve high concurrency.

Many blocking APIs in the JDK, including socket operations, are integrated to cooperate with virtual threads. For third-party libraries, database drivers, or libraries calling native code, check documentation and test under realistic workloads. A call advertised as blocking does not automatically mean it always yields the carrier.

## 4. Interrupts and cancellation still use the Thread model

Virtual threads support interruption. Code using **Thread.interrupt()**, **Thread.isInterrupted()**, and **InterruptedException** can continue to be used. Blocking methods such as sleep, join, and wait respond to interrupts according to the Thread contract.

~~~java
class InterruptibleTask {
    static void run() {
        try {
            while (!Thread.currentThread().isInterrupted()) {
                performBlockingStep();
            }
        } catch (InterruptedException e) {
            // Restore interrupt status before exiting.
            Thread.currentThread().interrupt();
        }
    }

    private static void performBlockingStep() throws InterruptedException {
        Thread.sleep(500);
    }
}
~~~

When catching InterruptedException, decide explicitly whether the task will exit, retry, or propagate interrupt status to the caller. Do not swallow the exception and continue running indefinitely; doing so loses the task cancellation signal.

With ExecutorService, calling **Future.cancel(true)** requests interrupting the thread executing the task. The task stops cleanly only if its code responds to interrupts or the blocking API in use has an appropriate cancellation contract. Interrupting does not guarantee immediately stopping a native call or a library that does not support cancellation.

## 5. ThreadLocal still works, but cache usage may change

Virtual threads support **ThreadLocal** and **InheritableThreadLocal** just like platform threads. Each virtual thread has its own thread-local values; values from the creating thread can be inherited when creating a child thread if inheritance is enabled.

However, the one-task-per-virtual-thread model changes a common assumption in applications using thread pools. With a platform thread pool, one worker may process many sequential tasks, so ThreadLocal is sometimes used to cache expensive objects. With virtual threads, each task typically gets a new thread; ThreadLocal-based caches are not reused across tasks and can create very many copies.

~~~java
class RequestContext {
    private static final ThreadLocal<String> REQUEST_ID =
            new ThreadLocal<>();

    static void handle(String requestId) {
        REQUEST_ID.set(requestId);
        try {
            processRequest();
        } finally {
            REQUEST_ID.remove();
        }
    }

    private static void processRequest() {
        System.out.println(REQUEST_ID.get());
    }
}
~~~

ThreadLocal remains useful for context data bound to a single execution, such as a request identifier or logging metadata. For shared caches, consider application-scoped caches, immutable objects, or dedicated resource management mechanisms instead of creating a cache per virtual thread.

If you do not want virtual threads to inherit InheritableThreadLocal values from the creating thread, the Thread Builder provides **inheritInheritableThreadLocals(false)**. Explicitly identify which context data needs to cross thread creation boundaries and avoid inheriting large objects or unnecessary references.

## 6. Daemon and priority have fixed behavior

A virtual thread is always a daemon thread and has a fixed priority of **Thread.NORM_PRIORITY**. Calling **setDaemon()** cannot turn a virtual thread into a non-daemon thread; calling **setPriority()** does not change its priority level.

This matters for legacy applications that rely on a non-daemon worker to keep the JVM alive. If only virtual threads remain running, they do not prevent the JVM from starting the shutdown sequence. Manage task lifecycles with ExecutorService, Future, or an appropriate coordination mechanism; do not rely on a virtual thread's daemon status to keep the process alive.

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

class ManagedVirtualTasks {
    static void runTasks() throws InterruptedException {
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {
            executor.submit(() -> doWork());
        } // close() waits for submitted tasks to complete
    }

    private static void doWork() {
        System.out.println(Thread.currentThread().isVirtual());
    }
}
~~~

Thread Builder allows naming virtual threads to aid logging and diagnostics. Do not use priority as a mechanism to control processing order among virtual threads.

## 7. Notes on synchronized and pinning by JDK version

From a synchronization perspective, virtual threads can still use **synchronized**, monitors, and existing locking APIs. Pinning is an issue regarding the ability to yield a carrier in certain blocking situations, not a lock-correctness bug.

**When running on JDK 21:** when a virtual thread performs a blocking operation while holding the monitor of a synchronized block or method, the virtual thread can be pinned to its carrier. The carrier is not freed to run other virtual threads during that time. If this situation occurs frequently and lasts long, throughput may drop.

~~~java
class LegacyMonitor {
    private final Object lock = new Object();

    void updateAndWait() throws InterruptedException {
        synchronized (lock) {
            // If this operation blocks for a long time on JDK 21,
            // the virtual thread may pin the carrier while holding the monitor.
            Thread.sleep(500);
        }
    }
}
~~~

There is no need to replace every synchronized with ReentrantLock. For JDK 21, only consider changing regions that both hold a monitor and perform long, frequent blocking operations, after measuring the impact. Short synchronized blocks protecting only in-memory operations are usually not a problem.

**Starting in JDK 24:** JEP 491 changes how the runtime manages monitors so virtual threads can yield the carrier when blocking inside synchronized. Therefore, pinning caused by holding a monitor is no longer a limitation as on JDK 21. Native methods and foreign functions can still pin a virtual thread when the runtime cannot detach it from its carrier.

When reading code or documentation for the Java 21 module, clearly note the runtime version under consideration. If an application is compiled for Java 21 but runs on JDK 24 or later, monitor pinning behavior is governed by the newer runtime, not solely by the source/target level.

## 8. Inspecting pinning and library behavior

On JDK 21, JDK Flight Recorder can be used to observe the **jdk.VirtualThreadPinned** event. This event helps locate instances where a virtual thread is pinned for a long duration; the default threshold documented for JDK 21 is 20 ms. Look at stack traces and frequency rather than seeing a single event and rewriting all locking mechanisms.

When migrating an existing blocking library, verify:

1. Whether the library uses JDK blocking APIs or calls native/foreign functions.
2. Whether calls actually yield the carrier on the deployed runtime.
3. Whether synchronized monitors are held while waiting for I/O or resources, especially when running JDK 21.
4. Whether cancellation and interrupts are handled properly by the library.
5. Whether ThreadLocal, context class loader, or thread identity is used as a cache or shared state.

Debuggers can still work with virtual threads. JFR and current JDK diagnostic tools support observing virtual threads; use tools matching the deployed runtime version.

## 9. Limiting concurrency at real resources

Virtual threads allow creating many concurrent tasks, but do not infinitely increase database connections, sockets, file descriptors, or external service quotas. The per-task executor does not cap the number of tasks created, so the application must still control finite resources.

**Semaphore** can be used to limit concurrent calls to a service:

~~~java
import java.util.concurrent.Semaphore;

class DownstreamLimiter {
    private final Semaphore permits = new Semaphore(20);

    String callService() throws InterruptedException {
        permits.acquire();
        try {
            return performBlockingCall();
        } finally {
            permits.release();
        }
    }

    private String performBlockingCall() throws InterruptedException {
        Thread.sleep(100);
        return "done";
    }
}
~~~

A virtual thread waiting for a permit can yield its carrier. The semaphore limits the number of tasks entering the service-call region at the same time; it does not limit the total number of virtual threads created. For databases, configure the connection pool according to database capacity and let tasks wait for connections under an appropriate policy.

For prolonged CPU-bound work, virtual threads do not create extra CPU processing capacity. Use an executor with parallelism matched to the core count and measure under realistic load.

## 10. Checklist when migrating Thread and blocking code to virtual threads

- [ ] Code using the Thread API, Runnable, and ExecutorService can run with virtual threads without relying on platform-thread-specific details.
- [ ] Use Thread.ofVirtual() or Executors.newVirtualThreadPerTaskExecutor(); new Thread(task) still creates a platform thread.
- [ ] Do not cast the per-task executor to ThreadPoolExecutor or rely on reused workers.
- [ ] Check interrupts, Future.cancel(true), and how libraries respond to cancellation.
- [ ] Review ThreadLocal caches since each task typically gets its own virtual thread.
- [ ] Do not rely on daemon status or priority to coordinate virtual threads.
- [ ] Check blocking inside synchronized when running JDK 21; distinguish JEP 491 changes starting in JDK 24.
- [ ] Check libraries calling native/foreign code and I/O behavior on the real runtime.
- [ ] Limit downstream connections and resources using semaphores, connection pools, or appropriate rate limiters.
- [ ] Use virtual threads for mostly waiting tasks; use an appropriately bounded executor for CPU-bound work.

## References

- [Java SE 21: Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html)
- [Java SE 21 API: Thread](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html)
- [Java SE 21 API: Thread.Builder.OfVirtual](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.Builder.OfVirtual.html)
- [Java SE 21 API: Executors](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html)
- [JEP 444: Virtual Threads](https://openjdk.org/jeps/444)
- [JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491)
- [Oracle: Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html)
