# ThreadLocal on Virtual Threads and Task-Scoped Data

In Java 21, **ThreadLocal** continues to work when code runs on a virtual thread. The value is associated with the **Thread** object representing the virtual thread, not with the platform thread serving as its carrier. Therefore, when a virtual thread pauses and later resumes on a different carrier, it still reads its own ThreadLocal value.

The one-task-per-virtual-thread model also keeps one task's ThreadLocal data isolated from another's when using **Executors.newVirtualThreadPerTaskExecutor()**. However, ThreadLocal is scoped to the thread lifecycle and does not inherently know a task's business boundaries. If a single virtual thread sequentially processes multiple units of work, a value that was set remains until it is replaced, removed, or the thread terminates.

## 1. ThreadLocal Stores Data per Thread

**ThreadLocal<T>** provides a variable with a separate value for each thread. Multiple threads can access the same ThreadLocal object, yet each thread holds an independent value.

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

In the example, **set()** sets the value for the current thread, **get()** reads that value, and **remove()** removes the value association for the current thread. Another thread calling get() on the same REQUEST_ID variable will not read the value just set on this thread.

If set() has not been called and no initial value is configured, get() returns null. You can create a ThreadLocal with a supplier:

~~~java
class BufferContext {
    private static final ThreadLocal<StringBuilder> BUFFER =
            ThreadLocal.withInitial(StringBuilder::new);
}
~~~

The supplier is invoked when a thread calls get() for the first time without an existing value. Each thread receives its own StringBuilder; it does not share a single StringBuilder across all threads.

## 2. Virtual Threads Preserve ThreadLocal Across Carrier Switches

Virtual threads are scheduled by the runtime onto platform threads called carriers. When a virtual thread performs a supported blocking operation, it can be unmounted from its carrier and later resumed on a different carrier.

ThreadLocal state still belongs to the virtual thread:

~~~java
class VirtualThreadContext {
    private static final ThreadLocal<String> TRACE_ID =
            new ThreadLocal<>();

    static void runTask(String traceId) {
        TRACE_ID.set(traceId);
        try {
            System.out.println(TRACE_ID.get());
            performBlockingOperation();
            System.out.println(TRACE_ID.get());
        } finally {
            TRACE_ID.remove();
        }
    }

    private static void performBlockingOperation() {
        try {
            Thread.sleep(100);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Task was interrupted", e);
        }
    }
}
~~~

After the virtual thread resumes execution, get() still returns the traceId set before blocking. There is no need to store ThreadLocal on the carrier or manually copy values when the virtual thread switches carriers.

Do not use **Thread.currentThread()** to infer the carrier. In application code running on a virtual thread, this method returns the executing virtual thread.

## 3. Task Scope When Using an Executor That Creates a Virtual Thread per Task

**Executors.newVirtualThreadPerTaskExecutor()** creates a new virtual thread for each submitted task. Because each task has its own thread, ThreadLocal values set in one task do not automatically become the values of the next task.

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

class TaskScopedContext {
    private static final ThreadLocal<String> REQUEST_ID =
            new ThreadLocal<>();

    static void handle(String requestId) {
        REQUEST_ID.set(requestId);
        try {
            process();
        } finally {
            REQUEST_ID.remove();
        }
    }

    private static void process() {
        System.out.println(
                Thread.currentThread().isVirtual() + ": " + REQUEST_ID.get()
        );
    }

    public static void main(String[] args) {
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {
            executor.submit(() -> handle("request-A"));
            executor.submit(() -> handle("request-B"));
        }
    }
}
~~~

The two tasks run on two separate virtual threads. Task A reads request-A and task B reads request-B; they do not share ThreadLocal values.

This is a consequence of the executor-per-task thread creation model, not a guarantee that ThreadLocal is always task-scoped. If an application manually creates a long-lived virtual thread and has it process multiple units of work, ThreadLocal data remains attached to that thread across those units of work.

## 4. Removing Values at the End of the Usage Scope

With task-per-virtual-thread, the thread typically terminates when the task finishes, so that thread's ThreadLocal value is not reused by a subsequent task as with a traditional thread pool worker. Even so, you should still call **remove()** in a finally block when the value is only meaningful within a processing scope.

Explicit cleanup is useful when:

- A virtual thread runs multiple units of work sequentially.
- A nested piece of code might overwrite the current context.
- The value holds a reference to a large object while the thread remains alive.
- Code is switched between a per-task executor and a mechanism that runs long-lived threads.

~~~java
class ScopedRequestId {
    private static final ThreadLocal<String> REQUEST_ID =
            new ThreadLocal<>();

    static void process(String id) {
        REQUEST_ID.set(id);
        try {
            handleRequest();
        } finally {
            REQUEST_ID.remove();
        }
    }

    private static void handleRequest() {
        System.out.println("Processing " + REQUEST_ID.get());
    }
}
~~~

**remove()** removes the current ThreadLocal value on the running thread. It does not remove values on other threads, nor does it close resources referenced by that value.

## 5. Do Not Use ThreadLocal as a Resource Pool for Virtual Threads

In applications using platform thread pools, some legacy systems store expensive objects in a ThreadLocal so workers can reuse them across multiple tasks. The virtual-thread-per-task model does not reuse threads for subsequent tasks, so this caching approach typically creates one copy per virtual thread instead of sharing a small pool.

For example, you should not create a **ThreadLocal** that opens a separate database connection per virtual thread. With thousands of concurrent tasks, this can open far too many connections, exceeding database capacity. Use a bounded connection pool and let each task borrow and return a connection for the duration of use:

~~~java
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;

class Repository {
    private final DataSource dataSource;

    Repository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    void loadData() throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            // Execute queries within the connection scope.
        }
    }
}
~~~

ThreadLocal is suited for small data tied to the execution flow, such as a request ID, trace ID, or logging information. It is not a concurrency-limiting mechanism or a lifecycle manager for connections, transactions, or files.

## 6. Distinguishing ThreadLocal and InheritableThreadLocal

**ThreadLocal** does not propagate values to child threads. **InheritableThreadLocal** is a separate class extending ThreadLocal that provides value inheritance when a new thread is created.

By default, virtual threads can inherit InheritableThreadLocal values from the thread that creates them. Inheritance can be disabled on the builder:

~~~java
class ChildThreadContext {
    private static final ThreadLocal<String> LOCAL =
            new ThreadLocal<>();
    private static final InheritableThreadLocal<String> INHERITED =
            new InheritableThreadLocal<>();

    static void startChild() throws InterruptedException {
        LOCAL.set("local-value");
        INHERITED.set("inherited-value");

        Thread child = Thread.ofVirtual()
                .inheritInheritableThreadLocals(false)
                .start(() -> {
                    System.out.println(LOCAL.get());     // null
                    System.out.println(INHERITED.get()); // null
                });

        child.join();
    }
}
~~~

Setting false only prevents inheriting InheritableThreadLocal values when creating the thread. Regular ThreadLocal is not inherited to begin with. Nor does it prevent the task from accessing data passed directly via parameters, lambda capture, or static fields.

If a task needs part of the parent request's context, consider passing that data explicitly. When inheritance is needed, review the lesson on Thread.Builder and InheritableThreadLocal to control the context-propagation policy.

## 7. Mutable Data in ThreadLocal Still Requires Proper Management

ThreadLocal creates per-thread storage, but it does not automatically make the stored object immutable or thread-safe. If an object is passed to another thread via parameters, static fields, or InheritableThreadLocal, multiple threads can still reference that same object.

~~~java
class PerThreadBuffer {
    private static final ThreadLocal<StringBuilder> BUFFER =
            ThreadLocal.withInitial(StringBuilder::new);

    static String format(String value) {
        StringBuilder buffer = BUFFER.get();
        buffer.setLength(0);
        buffer.append("Value: ").append(value);
        return buffer.toString();
    }
}
~~~

Each thread has its own StringBuilder. Resetting the length before reuse avoids retaining content from a previous call if the same thread handles multiple invocations. If the buffer does not need to live long, you can call remove() after processing.

Do not directly return a mutable object stored in a ThreadLocal for another component to retain long-term if the recipient might continue mutating it. Return an immutable value or a copy appropriate for the API contract.

## 8. Memory Overhead with Many Virtual Threads

Virtual threads are lighter than platform threads, but they are not free. Each virtual thread has its own state; ThreadLocal values and the objects retained by them also consume memory.

When running a large number of concurrent virtual threads:

1. Store only genuinely necessary values in ThreadLocal.
2. Avoid placing large caches or heavy objects in each ThreadLocal.
3. Remove values after their usage scope if the thread stays alive.
4. Do not use ThreadLocal to create an exclusive resource copy for every task.
5. Measure heap usage, live virtual thread count, and context data volume under realistic load.

There is no need to clear every ThreadLocal immediately after each I/O call if the task still needs that context in subsequent steps. Scope the data to a clear business operation and clean it up at the appropriate exit point.

## 9. When Should You Use ThreadLocal on Virtual Threads?

| Scenario | Recommended Approach |
|---|---|
| Request ID or trace ID that must be read across multiple synchronous call layers | ThreadLocal can be suitable; set and remove according to the processing scope |
| Caching large objects for reuse across multiple tasks | Unsuitable for the virtual-thread-per-task model; use an application-scoped cache |
| Connection or session requiring a bounded count | Use a dedicated pool; do not create one instance per virtual thread |
| Context that needs to be passed to child threads | Consider InheritableThreadLocal or explicit parameter passing |
| Data that must be shared across multiple threads | Use a safe sharing mechanism such as immutable objects or an appropriate synchronized structure |
| One virtual thread processing multiple sequential units of work | Clear ThreadLocal between units of work to avoid context leakage |

## 10. Task-Scoped ThreadLocal Management Checklist

- [ ] Understand that ThreadLocal values belong to the virtual Thread, not the carrier.
- [ ] Use ThreadLocal for small data tied to the execution flow.
- [ ] With a per-task executor, each task gets its own virtual thread and its own value.
- [ ] Do not assume ThreadLocal is automatically task-scoped if a thread can process multiple tasks.
- [ ] Set and remove values according to the business scope using try/finally.
- [ ] Do not use ThreadLocal to pool connections or expensive resources for virtual threads.
- [ ] Distinguish ThreadLocal from InheritableThreadLocal.
- [ ] Audit mutable data and avoid unsafe object sharing.
- [ ] Measure memory overhead when running many concurrent virtual threads.

## References

- [Java SE 21 API: ThreadLocal](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ThreadLocal.html)
- [Java SE 21 API: InheritableThreadLocal](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/InheritableThreadLocal.html)
- [Java SE 21 API: Executors](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html)
- [Java SE 21: Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html)
- [JEP 444: Virtual Threads](https://openjdk.org/jeps/444)
