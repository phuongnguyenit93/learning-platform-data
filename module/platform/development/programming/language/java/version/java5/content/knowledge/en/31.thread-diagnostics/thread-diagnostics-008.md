# Naming Threads to Trace Tasks and Executors

## 1. Why name threads?

When an application runs multiple threads, logs and thread dumps often show generic names like `Thread-0`, `pool-1-thread-1`. Those names show that a thread is running, but make it hard to tell which component it belongs to or what kind of work it is serving.

Java lets you name a thread at creation time or rename a running thread with `Thread.setName()`. With `ExecutorService`, you can supply a custom `ThreadFactory` to name the worker threads created by the pool. These are APIs from Java 5 and remain useful in modern Java.

A thread name is metadata for observation and diagnostics. Good names help operators quickly identify which pool a worker belongs to, which thread is waiting, or what kind of task is being processed. Thread names do not replace unique identifiers, synchronization mechanisms, trace IDs, or security information.

After this lesson, you will be able to:

- Name threads via constructor or `setName()`.
- Create a `ThreadFactory` with a stable naming convention for an executor.
- Distinguish worker thread names from the name of the task running on the worker.
- Temporarily rename during task execution and restore the name in `finally`.
- Choose useful information for logs and thread dumps without exposing sensitive data.
- Apply naming rules to both platform threads and virtual threads.

## 2. Naming a thread upon creation

`Thread` has constructors accepting a name:

```java
Thread worker = new Thread(new Runnable() {
    public void run() {
        System.out.println(Thread.currentThread().getName());
    }
}, "report-worker-1");

worker.start();
```

The name passed to the constructor appears via `getName()`. You can read the current thread's name with:

```java
String currentName = Thread.currentThread().getName();
```

Naming at creation is usually the clearest choice for self-managed threads. For executor-created threads, name them in `ThreadFactory` so every worker in the pool follows the same convention.

### 2.1. Renaming a running thread

A thread can rename itself or another thread when holding a reference to that thread:

```java
Thread.currentThread().setName("report-worker-1");
```

`setName()` changes the thread's name; the new name can be seen in logs and thread observation tools after the rename occurs. When renaming a thread-pool worker to reflect the current task, restore the original name before the worker takes the next task.

Do not use thread names as a business state variable. Code should not check `getName()` to decide access permissions, user types, or security flows.

## 3. Creating a ThreadFactory that names workers for ExecutorService

`ThreadFactory` is the standard abstraction for creating threads. The executor calls `newThread(Runnable)` when it needs to create a worker; the factory decides how to create the thread, its name, daemon policy, and appropriate initial properties.

Example factory naming by component and sequence number:

```java
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

public final class NamedThreadFactory implements ThreadFactory {
    private final String prefix;
    private final AtomicInteger sequence = new AtomicInteger(1);

    public NamedThreadFactory(String prefix) {
        if (prefix == null || prefix.length() == 0) {
            throw new IllegalArgumentException("prefix must not be empty");
        }
        this.prefix = prefix;
    }

    public Thread newThread(Runnable task) {
        String threadName = prefix + "-" + sequence.getAndIncrement();
        Thread thread = new Thread(task, threadName);
        thread.setDaemon(false);
        return thread;
    }
}
```

Using the factory with a fixed thread pool:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class NamedPoolDemo {
    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(
                3, new NamedThreadFactory("billing-worker"));

        for (int i = 1; i <= 5; i++) {
            final int taskId = i;
            pool.execute(new Runnable() {
                public void run() {
                    System.out.println(
                            "Task " + taskId + " on "
                            + Thread.currentThread().getName());
                }
            });
        }

        pool.shutdown();
    }
}
```

Workers created by the factory will have names such as:

```text
billing-worker-1
billing-worker-2
billing-worker-3
```

The executor can reuse the same worker for many tasks. Thus, `billing-worker-1` may sequentially process task 1, task 4, or another task depending on execution scheduling. This name identifies the worker, not the task.

### 3.1. Why use AtomicInteger for sequence numbers?

An executor can ask the factory to create multiple threads from different threads. `AtomicInteger.getAndIncrement()` assigns a unique sequence number across concurrent calls to the same factory.

Do not use an ordinary `int` increment if multiple `newThread()` calls can occur concurrently:

```java
// Không an toàn khi nhiều thread cùng gọi:
int sequence = nextSequence++;
```

Reading, incrementing, and writing a plain `int` variable do not form an atomic operation. Using `AtomicInteger` avoids assigning duplicate numbers due to race conditions.

### 3.2. Naming by component and role

An easily readable name usually has a short, stable structure:

```text
<component>-<role>-<sequence>
```

Examples:

| Prefix | Meaning |
| --- | --- |
| `http-client-worker` | Worker handling HTTP client tasks |
| `billing-worker` | Worker of the billing executor |
| `report-scheduler` | Thread of the report scheduler |
| `cache-refresh` | Thread serving cache refreshes |
| `event-consumer` | Worker receiving and processing events |

If an application has multiple instances or multiple pools with the same prefix, add a service name or pool name to avoid identical names within the same process. There is no need to cram every configuration detail into the name; the goal is to let readers recognize the thread's origin in seconds.

## 4. Worker name differs from task name

This is a key distinction when diagnosing executors:

- **Worker name** belongs to the long-lived thread created by the pool. It usually stays unchanged throughout the worker's lifecycle.
- **Task name** describes the logical unit of work currently being executed by the worker. A single worker may process hundreds of different tasks.

`ThreadFactory` only sees the `Runnable` used to create the worker. It is not called back for each task submitted to the executor. Therefore, naming workers in ThreadFactory does not automatically change the thread name per task.

If logs need to show which task is running, record the task ID in log context or wrap the task in a `Runnable`/`Callable` capable of temporarily renaming the worker during execution.

## 5. Temporarily renaming per task and restoring afterward

A `Runnable` wrapper can save the original worker name, append a task label while running, and restore it in `finally`:

```java
public final class NamedTask implements Runnable {
    private final String taskLabel;
    private final Runnable delegate;

    public NamedTask(String taskLabel, Runnable delegate) {
        if (taskLabel == null || delegate == null) {
            throw new NullPointerException();
        }
        this.taskLabel = taskLabel;
        this.delegate = delegate;
    }

    public void run() {
        Thread current = Thread.currentThread();
        String originalName = current.getName();

        current.setName(originalName + "/" + taskLabel);
        try {
            delegate.run();
        } finally {
            current.setName(originalName);
        }
    }
}
```

Usage:

```java
pool.execute(new NamedTask("invoice-4821", new Runnable() {
    public void run() {
        generateInvoice();
    }
}));
```

While the task runs, a thread dump may show a name like `billing-worker-1/invoice-4821`. When the task completes or throws an exception, `finally` restores the name `billing-worker-1` before the worker picks up the next task.

Do not leave an old task name on a worker after the task finishes. If you forget to restore it, the next task may be mistakenly recorded under the previous task's name, skewing diagnostics.

### 5.1. Wrapper for Callable

If the task returns a result via `Callable<V>`, the same principle applies:

```java
import java.util.concurrent.Callable;

public final class NamedCallable<V> implements Callable<V> {
    private final String taskLabel;
    private final Callable<V> delegate;

    public NamedCallable(String taskLabel, Callable<V> delegate) {
        if (taskLabel == null || delegate == null) {
            throw new NullPointerException();
        }
        this.taskLabel = taskLabel;
        this.delegate = delegate;
    }

    public V call() throws Exception {
        Thread current = Thread.currentThread();
        String originalName = current.getName();
        current.setName(originalName + "/" + taskLabel);
        try {
            return delegate.call();
        } finally {
            current.setName(originalName);
        }
    }
}
```

Submitting the task via `submit()`:

```java
Future<String> result = pool.submit(
        new NamedCallable<String>("customer-lookup-73",
                new Callable<String>() {
                    public String call() {
                        return lookupCustomer();
                    }
                }));
```

Task names should be short, stable labels containing no sensitive payload. If a task ID is an internal identifier, include it in the name only when logging and operational policies permit.

## 6. ThreadFactory is not the place to name individual tasks

A common design mistake is trying to take the task name from the `Runnable` inside `ThreadFactory`:

```java
public Thread newThread(Runnable task) {
    return new Thread(task, task.toString());
}
```

This does not name tasks submitted to the pool. The `Runnable` passed to the factory is the worker loop that the executor uses to launch the thread; in a thread pool, a worker is typically a loop pulling and executing many tasks.

`Runnable.toString()` is also not a stable identification contract. It may contain object addresses, unhelpful text, or unwanted data. Set the worker name in the factory and pass explicit task labels via a wrapper or logging context.

## 7. Combining thread names with logs and thread dumps

Thread names provide value when they appear where operations actually observe:

- Logs should record the thread name along with timestamp, log level, and logger.
- Thread dumps show the thread's name, state, and stack trace.
- Monitoring tools can group threads by prefix to identify pools.
- When multiple workers wait on a lock, names help identify which component they belong to.

Log example:

```text
2026-12-05 10:15:12.401 INFO [billing-worker-2] InvoiceService - started
2026-12-05 10:15:12.428 INFO [billing-worker-2/invoice-4821] InvoiceService - generated
```

Thread names should be used together with stack traces and task/trace info in logs. Looking only at the thread name is not enough to conclude whether a thread is deadlocked, starved, or merely waiting normally.

### 7.1. Observing via thread dumps

On modern JDKs, you can capture a thread dump of a Java process using JDK tools:

```text
jcmd <pid> Thread.print
```

The thread name appears in each thread's header line alongside its state and stack trace. When locating a bottlenecked pool, filtering by a prefix like `billing-worker` helps focus on the right group of workers.

When reading a thread dump, combine:

1. Thread name and pool/role.
2. Thread state.
3. Current stack trace.
4. Whether the thread is waiting on a monitor, lock, condition, or I/O.
5. Number of threads sharing a similar stack trace.

Clear names guide the investigation, while the cause must be confirmed by state and stack trace.

## 8. Safe and useful naming rules

- Use a prefix indicating the service, component, or pool.
- Use roles such as `worker`, `scheduler`, `consumer`, or `io`.
- Add sequence numbers to distinguish workers within the same pool.
- Keep names short, searchable, and consistent across environments.
- Use short task labels when needing to see the currently running task.
- Restore the worker name in `finally` after the task finishes.
- Do not put passwords, tokens, session IDs, emails, phone numbers, or sensitive business payloads into names.
- Do not use thread names as keys, access permissions, or unique identifiers of a request.
- Do not assume thread number order reflects the order tasks are executed.

Thread names can be written into logs, dumps, and monitoring systems, so treat them as operational data that may be shared.

## 9. Virtual threads in modern Java

Since Java 21, applications can use virtual threads for a thread-per-task model. The `Thread.Builder` API allows naming with a prefix and starting sequence number:

```java
ThreadFactory virtualFactory =
        Thread.ofVirtual().name("api-task-", 1).factory();

ExecutorService executor =
        Executors.newThreadPerTaskExecutor(virtualFactory);
```

This example uses modern Java 21+ APIs, distinct from the Java 5-compatible examples above. Each task is run by the executor on a new virtual thread from the factory. The prefix helps identify task groups in observability tools; names still do not replace trace IDs or request metadata.

With platform thread pools, names typically describe long-lived workers and may temporarily change per task. With virtual threads per task, the name can directly describe the task because a dedicated thread is created per task and not reused like a traditional pool worker.

## 10. Common mistakes

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| Keeping default names `Thread-0` or `pool-1-thread-1` in every component | Hard to tell which service or pool a thread belongs to | Use a ThreadFactory with a component prefix |
| Thinking ThreadFactory names each task in the pool | Confusing worker identity with task identity | Use a wrapper or logging context for tasks |
| Renaming a worker per task without restoring | Later tasks appear under the previous task's name | Restore the name in `finally` |
| Using `Runnable.toString()` as the name | Unstable or meaningless names | Pass an explicit task label |
| Using a plain `int` for sequence in a shared factory | Can assign duplicate numbers under concurrent calls | Use `AtomicInteger` |
| Putting tokens or personal data into names | Leaking data via logs and thread dumps | Use only controlled labels |
| Using thread names as synchronization conditions | Names can change and lack synchronization semantics | Use locks, atomics, or suitable primitives |
| Assuming thread number 1 always processes the first task | Executor does not guarantee that relationship | Use task IDs and logs to track work |
| Relying on name to conclude deadlock | Names do not show full wait states | Inspect stack traces and thread states |

## 11. Self-check exercises

1. Create a `Thread` named `report-worker-1`, call `getName()` from inside `run()`, and explain the output.
2. Write a `ThreadFactory` using `AtomicInteger` to generate names `payment-worker-1`, `payment-worker-2`, ...
3. Why does `ThreadFactory` not automatically know the name of each task submitted to a fixed thread pool?
4. Write a `Runnable` wrapper that saves the old worker name, appends a task label while running, and restores the name in `finally`.
5. If the task throws an unchecked exception, what guarantees the worker name is still restored?
6. State the difference between worker name and task name in a thread dump.
7. Why should access tokens or user emails not be placed in thread names?
8. When seeing many threads with the same prefix in a waiting state, what additional information should you read before concluding the pool is bottlenecked?
9. Compare naming platform workers in a pool with naming virtual threads created individually per task.
10. Design a unified naming convention for the web request pool, scheduler, and event consumer of the same service.

## 12. Principles for modern Java

- Name threads at creation time; use `ThreadFactory` for executor-managed workers.
- Use short prefixes describing component and role, paired with a thread-safe sequence when multiple threads may be created concurrently.
- Distinguish long-lived worker names from short-lived task labels.
- Only temporarily rename workers inside tasks when truly useful for thread dumps; always restore in `finally`.
- Combine thread names with logs, states, and stack traces for diagnostics.
- Do not use thread names as security identifiers or synchronization mechanisms.
- Do not put sensitive info in names since names can appear in logs and dumps.
- With Java 21+ virtual threads, you can use `Thread.ofVirtual().name(...).factory()` to name via ThreadFactory.

## References

- [Java SE 25 API – Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html) — constructors taking names, `getName()`, and `setName()`.
- [Java SE 25 API – ThreadFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadFactory.html) — thread creation contract for executors.
- [Java SE 25 API – Executors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html) — creating executors and thread-per-task executors.
- [Java SE 25 API – AtomicInteger](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html) — assigning sequence numbers safely across threads.
- [Java SE 25 API – Thread.Builder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.Builder.html) — naming and creating platform/virtual threads via builder.
- [JDK Tools – jcmd](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html) — collecting JVM diagnostic information, including thread dumps.
