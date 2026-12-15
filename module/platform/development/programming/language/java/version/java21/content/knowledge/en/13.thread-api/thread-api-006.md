# Checking Thread.isVirtual and Thread Identity in Diagnostics

In Java 21, `Thread.isVirtual()` indicates whether a `Thread` object is a virtual thread or a platform thread. When you need to identify the thread executing a piece of code, use `Thread.currentThread()` together with `isVirtual()`, `threadId()`, and `getName()` to record diagnostic information. This is especially useful when an application uses both platform threads and virtual threads concurrently.

Java 21 standardized Virtual Threads under JEP 444. Both thread kinds are instances of `java.lang.Thread`, so most thread inspection APIs are still used in the same way. However, default names, identifiers, and monitoring tools have certain differences that must be understood properly so logs and thread dumps do not cause confusion.

## 1. Distinguishing Virtual Threads and Platform Threads

`Thread.isVirtual()` is an instance method that returns:

- `true` if the object is a virtual thread.
- `false` if the object is a platform thread.

Example:

```java
static void printThreadKind() {
    Thread current = Thread.currentThread();

    if (current.isVirtual()) {
        System.out.println("Running on a virtual thread");
    } else {
        System.out.println("Running on a platform thread");
    }
}
```

You can create both types of threads to observe the output:

```java
Thread platform = Thread.ofPlatform()
        .name("platform-worker")
        .start(MyService::printThreadKind);

Thread virtual = Thread.ofVirtual()
        .name("virtual-worker")
        .start(MyService::printThreadKind);

platform.join();
virtual.join();
```

`isVirtual()` only classifies the thread type. It does not tell you whether the virtual thread is currently mounted on a carrier or unmounted while waiting; mount/unmount state changes during execution and is not the purpose of this method.

## 2. Which Thread Does Thread.currentThread() Return?

`Thread.currentThread()` returns the `Thread` object representing the thread executing the call. When code runs inside a virtual thread, the method returns that virtual thread itself, not the platform thread serving as its carrier.

```java
static void inspectCurrentThread() {
    Thread current = Thread.currentThread();

    System.out.println("virtual = " + current.isVirtual());
    System.out.println("name = " + current.getName());
    System.out.println("id = " + current.threadId());
}

public static void main(String[] args) throws InterruptedException {
    Thread.ofVirtual()
            .name("order-request")
            .start(MyService::inspectCurrentThread)
            .join();
}
```

Do not use `Thread.currentThread()` inside a virtual thread to infer the OS thread or carrier thread. Java manages mounting and unmounting virtual threads onto and off carriers; the application sees the virtual thread object at the Java level.

## 3. Identifying Threads with threadId()

`Thread.threadId()` returns a positive `long` integer identifying the thread. The ID is generated when the thread is created and remains unchanged throughout the thread's lifecycle.

```java
static void logCurrentThread() {
    Thread current = Thread.currentThread();

    System.out.printf(
            "threadId=%d, name=%s, virtual=%s%n",
            current.threadId(),
            current.getName(),
            current.isVirtual()
    );
}
```

`threadId()` was introduced in Java 19 and is the API to use in Java 21. `Thread.getId()` has been deprecated since Java 19; the API documentation recommends replacing it with `threadId()` because `getId()` is not final and could be overridden to return a value that is not the actual thread ID.

Thread IDs have important limitations:

- An ID is only unique while the thread still exists.
- After a thread terminates, the JVM may reuse that ID for another thread.
- This is a Java thread ID, not an OS thread ID or carrier ID.
- Do not use this ID as a request ID, transaction ID, or persistent database identifier.

When you need to trace a request across multiple threads or services, use an application-level correlation ID/trace ID. The thread ID only adds information about which thread was executing the code at the time the log was written.

## 4. Naming Virtual Threads for Readable Logs

Virtual threads have no default name. If no name is set, `getName()` returns an empty string. As a result, logs that only print the thread name can lack useful information when an application uses virtual threads.

You can set a name when creating a thread with `Thread.Builder`:

```java
Thread worker = Thread.ofVirtual()
        .name("payment-request-42")
        .start(MyService::logCurrentThread);

worker.join();
```

For multiple threads of the same kind, use a prefix and counter to generate distinguishable names:

```java
var builder = Thread.ofVirtual().name("http-request-", 0);

Thread first = builder.start(MyService::logCurrentThread);
Thread second = builder.start(MyService::logCurrentThread);

first.join();
second.join();
```

Names are generated sequentially as `http-request-0`, `http-request-1`, ... You can create a `ThreadFactory` from the builder to use with an executor:

```java
ThreadFactory factory = Thread.ofVirtual()
        .name("job-", 0)
        .factory();

try (ExecutorService executor = Executors.newThreadPerTaskExecutor(factory)) {
    Future<?> future = executor.submit(MyService::logCurrentThread);
    future.get();
}
```

A thread name is a label to help humans read logs and thread dumps. Names can be changed with `setName()` and are not inherently unique across factories or processes. Do not use thread names in place of business IDs; also do not put tokens, personal data, or sensitive information in thread names, as names can appear in logs and monitoring tools.

## 5. Creating a Useful Diagnostic Log Line

In an application with both kinds of threads, log the thread type, name, and ID together. If the application has a request ID or trace ID, log that ID as well to correlate logs across processing stages.

```java
static void logExecution(String traceId, String operation) {
    Thread current = Thread.currentThread();

    System.out.printf(
            "traceId=%s operation=%s threadType=%s threadName=%s threadId=%d%n",
            traceId,
            operation,
            current.isVirtual() ? "virtual" : "platform",
            current.getName(),
            current.threadId()
    );
}
```

Example output (specific IDs and names vary per run):

```text
traceId=tr-7a21 operation=load-order threadType=virtual threadName=order-request threadId=42
traceId=tr-7a21 operation=write-audit threadType=platform threadName=audit-worker threadId=31
```

Both log lines share the same trace ID but run on two different threads. This is why trace IDs are suitable for tracking an entire request, while thread IDs only help diagnose which thread executed each step.

## 6. Reading Thread State for Its Intended Purpose

`Thread.getState()` returns a `Thread.State` value, such as `NEW`, `RUNNABLE`, `BLOCKED`, `WAITING`, `TIMED_WAITING`, or `TERMINATED`.

```java
Thread current = Thread.currentThread();
System.out.println(current.getState());
```

The state is a snapshot at the moment of the call and can change immediately afterward. The API documentation specifies that `getState()` is intended for monitoring, not as a synchronization mechanism. Do not write business logic such as "if the thread is WAITING then call method X", because the state can change between checking and acting.

`isVirtual()` and `getState()` answer two different questions:

| Method | Question Answered |
|---|---|
| `isVirtual()` | Is this a virtual thread or a platform thread? |
| `getState()` | What execution/waiting state is the thread in at the time of observation? |
| `isAlive()` | Has the thread started and not yet terminated? |
| `isInterrupted()` | Is the thread's interrupt flag currently set? |

Do not infer the thread kind from `Thread.State`. Both virtual threads and platform threads can be in states such as `RUNNABLE`, `WAITING`, or `TIMED_WAITING`.

## 7. Limitations of ThreadMXBean and getAllStackTraces()

A common source of confusion when adopting virtual threads is that traditional thread monitoring APIs in Java 21 do not include virtual threads.

`ThreadMXBean` in `java.lang.management` only supports monitoring and managing platform threads. Metrics such as `getThreadCount()`, `getPeakThreadCount()`, `getAllThreadIds()`, and `dumpAllThreads()` results do not count virtual threads. `ThreadMXBean` CPU time measurement APIs are likewise for platform threads.

Example:

```java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();

System.out.println("Platform thread count: " + bean.getThreadCount());
System.out.println("Platform thread IDs: " + Arrays.toString(bean.getAllThreadIds()));
```

These numbers are not the total number of Java threads if the application is running virtual threads. Similarly, `Thread.getAllStackTraces()` only returns stack traces of live platform threads; virtual threads are absent from the returned map.

Therefore, do not rely solely on `ThreadMXBean` or `Thread.getAllStackTraces()` to conclude an application has no virtual threads, or to count all currently running requests.

## 8. Capturing Thread Dumps Including Virtual Threads with jcmd

Java 21 provides the `Thread.dump_to_file` command in `jcmd` to generate thread dumps containing both platform threads and virtual threads:

```bash
# Plain-text thread dump for direct reading
jcmd <pid> Thread.dump_to_file -format=text threads.txt

# JSON thread dump for tool analysis
jcmd <pid> Thread.dump_to_file -format=json threads.json
```

Replace `<pid>` with the process ID of the JVM to inspect. Use a compatible JDK version and ensure appropriate access permissions for that process. JSON is well suited for tools to parse and aggregate when there is a large number of virtual threads.

This thread dump lists both platform threads and virtual threads. However, it does not include object addresses, lock information, JNI statistics, heap statistics, and certain details present in traditional thread dumps. It is a supplementary format for observing large numbers of threads; when investigating locks or deadlocks, combine appropriate diagnostic tools and data rather than relying solely on this file.

Monitoring APIs and commands to distinguish:

| Tool | Includes Virtual Threads in Java 21? | Notes |
|---|---|---|
| `Thread.isVirtual()` | Yes, checks each object | Direct way to classify the current thread or a thread with a reference |
| `ThreadMXBean` | No | Only manages and monitors platform threads |
| `Thread.getAllStackTraces()` | No | Only returns stack traces of platform threads |
| `jcmd <pid> Thread.dump_to_file` | Yes | Dumps both platform and virtual threads; omits some lock/JVM details found in traditional dumps |

## 9. Using JFR to Observe Virtual Thread Lifecycles

JDK Flight Recorder (JFR) provides events to help diagnose virtual threads:

| Event | Meaning | Default in Java 21 |
|---|---|---|
| `jdk.VirtualThreadStart` | A virtual thread started running | Disabled |
| `jdk.VirtualThreadEnd` | A virtual thread terminated | Disabled |
| `jdk.VirtualThreadPinned` | A virtual thread was pinned to a carrier longer than the threshold | Enabled, default threshold 20 ms |
| `jdk.VirtualThreadSubmitFailed` | Failed to submit/start or unpark a virtual thread due to resource issues | Enabled |

You can view events recorded in a JFR file:

```bash
jfr print --events jdk.VirtualThreadStart,jdk.VirtualThreadEnd,jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed recording.jfr
```

The Start and End events must be enabled in JFR configuration or via JDK Mission Control if you want them recorded. The `VirtualThreadPinned` event is useful when investigating cases where a virtual thread performs a blocking operation but cannot unmount from its carrier, such as blocking inside a `synchronized` block or a native/foreign call under JDK 21 conditions.

JFR provides visibility into lifecycles and pinning; it does not replace logging trace IDs, meaningful thread names, or thread dumps when investigating a specific request.

## 10. Practical Diagnostic Workflow

When a log or thread dump leaves you unsure which thread type a task is running on, follow these steps:

1. Call `Thread.currentThread()` at the execution point to obtain the task's actual thread object.
2. Log `isVirtual()`, `threadId()`, and `getName()`; include the application's trace ID/request ID.
3. If an instantaneous state is needed, read `getState()`, but do not use that result to drive synchronization.
4. If you need to inspect all virtual threads, use `jcmd <pid> Thread.dump_to_file` rather than relying solely on `ThreadMXBean` or `Thread.getAllStackTraces()`.
5. If pinning or virtual thread lifecycle errors are suspected, capture a JFR recording and inspect the relevant `jdk.VirtualThread*` events.
6. When correlating logs across multiple processes or requests, use a trace ID; do not treat thread IDs as global or long-lived identifiers.

## 11. Things to Remember

- `isVirtual()` identifies the thread type; it does not tell you whether a virtual thread is mounted or unmounted.
- `Thread.currentThread()` inside a virtual thread returns the virtual thread, not the carrier.
- Use `threadId()` instead of `getId()`; `getId()` has been deprecated since Java 19.
- Virtual threads have no default name; assign names with `Thread.ofVirtual().name(...)` if names aid diagnostics.
- Thread IDs are unique only during a thread's lifetime and may be reused after the thread terminates.
- `ThreadMXBean` and `Thread.getAllStackTraces()` in Java 21 only include platform threads.
- Use `jcmd Thread.dump_to_file` to capture a dump containing virtual threads; use JFR to observe start/end/pinning/submit failures.

## Official References

- [Oracle Java SE 21 API — Thread](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html)
- [Oracle Java SE 21 API — ThreadMXBean](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/ThreadMXBean.html)
- [Oracle Java SE 21 — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html)
- [OpenJDK JEP 444 — Virtual Threads](https://openjdk.org/jeps/444)
- [Java SE 21 API — Thread.threadId()](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html#threadId())
