# Distinguishing unmountable I/O from operations that still occupy carriers on JDK 21

Virtual threads help applications handle many concurrent tasks when most of each task's time is spent waiting on I/O. However, **not every blocking operation releases the carrier**. On JDK 21, many socket operations in `java.net` and `java.nio.channels` are integrated so that virtual threads unmount while waiting. Conversely, many filesystem operations still hold the platform thread while the OS handles I/O; other operations hold the carrier because the virtual thread is pinned.

These three situations must be distinguished when designing applications:

1. **Unmountable:** the virtual thread pauses and releases its carrier; the scheduler can use that carrier for another virtual thread.
2. **Non-unmountable with scheduler compensation:** the operation still occupies the carrier, but certain operations recognized by the JDK cause the scheduler to temporarily increase the number of platform threads to compensate for the held carrier.
3. **Pinning:** the virtual thread cannot unmount because it is in a pinned execution region; the scheduler does not increase parallelism to compensate for the held carrier.

This article focuses on JDK 21 behavior while noting changes in newer JDKs where they affect operational guidance.

## 1. When is a carrier released?

A virtual thread is mounted by the scheduler onto a platform thread called a carrier. When the virtual thread enters a waiting operation that the JDK can suspend independently of the carrier, the runtime saves its execution state, unmounts the virtual thread, and returns the carrier to the scheduler.

When the operation completes, the virtual thread is rescheduled and mounted onto an available carrier. It continues with the same call stack and original `Thread` identity; the chosen carrier may differ from the previous one.

```mermaid
flowchart TD
    A[Virtual thread running on carrier] --> B{Blocking operation}
    B -->|JDK supports unmount| C[Unmount virtual thread]
    C --> D[Carrier runs another virtual thread]
    D --> E[I/O or wait condition completes]
    E --> F[Schedule virtual thread for execution]
    F --> G[Mount onto available carrier]
    G --> H[Continue after waiting point]
    B -->|Cannot unmount| I[Carrier remains occupied]
    I --> J{Compensation mechanism exists?}
    J -->|Yes| K[Scheduler temporarily increases parallelism]
    J -->|No, due to pinning| L[No automatic replacement carrier]
```

Describing a method as blocking only indicates that the call may wait. It does not by itself prove that a virtual thread will unmount. You need to know whether the specific API and implementation integrate with the JDK's virtual thread mechanism.

## 2. Network I/O operations that typically unmount

JDK 21 updated the networking APIs in `java.net` and `java.nio.channels` to work well with virtual threads. When a virtual thread performs a supported blocking network operation—such as waiting for a socket connection or socket data—the runtime can unmount it from the carrier.

Typical cases include:

- `Socket.connect(...)`: waiting to establish a TCP connection.
- `Socket` input/output streams: waiting to read or write socket data.
- `ServerSocket.accept()`: waiting for a client to connect to the server.
- `DatagramSocket.receive(...)`: waiting for an incoming datagram.
- Corresponding blocking operations on socket channels in `java.nio.channels`.

While a virtual thread waits on a socket, the carrier can execute another request. This is why the thread-per-request model with virtual threads can increase throughput for I/O-bound servers without rewriting the entire codebase into callback or non-blocking style.

### Example of reading a socket using a blocking API

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

static String readFirstLine(String host, int port) throws IOException {
    try (Socket socket = new Socket()) {
        socket.connect(new InetSocketAddress(host, port), 2_000);
        socket.setSoTimeout(3_000);

        try (BufferedReader reader = new BufferedReader(
                new InputStreamReader(
                        socket.getInputStream(), StandardCharsets.UTF_8))) {
            return reader.readLine();
        }
    }
}
```

This method can be called from a virtual thread:

```java
Thread request = Thread.ofVirtual().start(() -> {
    try {
        String response = readFirstLine("example.com", 80);
        System.out.println(response);
    } catch (IOException ex) {
        System.err.println("Network request failed: " + ex.getMessage());
    }
});

request.join();
```

When `connect` or `readLine` must wait on the network, the virtual thread can unmount; the carrier is released during the wait. `setSoTimeout` limits how long a socket read waits, while the timeout passed to `connect` limits connection establishment time. Timeouts keep a task from waiting forever; they do not change the unmounting nature of the operation.

In Java 21, blocking methods on `Socket`, `ServerSocket`, and `DatagramSocket` are specified to be interruptible when called from a virtual thread. Interrupting a virtual thread waiting on a socket wakes the thread and closes the corresponding socket. Therefore, handle `IOException` and manage socket lifecycles properly when using interrupts to cancel requests.

## 3. Filesystem I/O: may still occupy the carrier on JDK 21

Many filesystem operations lack a readiness-waiting mechanism like sockets. Depending on the OS and filesystem provider, file read/write calls may block the platform thread until the system operation finishes. In this case, the virtual thread **does not unmount** from the carrier while file I/O is blocking.

Common examples:

- Reading or writing files using `FileInputStream` and `FileOutputStream`.
- Reading or writing files via `Files.newInputStream`, `Files.newOutputStream`, or `Files.readString`.
- Synchronous operations on `FileChannel` and other OS-dependent filesystem operations.

This does not mean every file call always blocks for a long time. OS caching, device type, filesystem, data size, and I/O state all affect actual latency. The key point is never to assume a blocking file API will unmount a virtual thread the way a socket API does.

Example:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static String readConfig(Path path) throws IOException {
    return Files.readString(path);
}
```

If `readConfig` is called from a virtual thread, the file operation may still hold the carrier while the OS performs I/O. JDK 21 includes a compensation mechanism for certain blocking operations that cannot unmount: the scheduler temporarily increases parallelism to provide additional platform threads for other virtual threads. Thus, this file I/O case differs from pinning.

### Compensation mechanism on JDK 21

JEP 444 describes that certain blocking operations due to OS limitations (such as many filesystem operations) or JDK limitations cannot unmount virtual threads. The JDK compensates for the occupied platform thread by temporarily expanding the scheduler's parallelism. The number of platform threads in the scheduler's `ForkJoinPool` can therefore exceed the number of available processors. Besides I/O, the JEP also cites `Object.wait()` as an example of a blocking operation due to JDK limitations; this is a synchronization-specific case, not filesystem I/O.

The maximum number of platform threads the scheduler can use is configured via the system property:

```text
-Djdk.virtualThreadScheduler.maxPoolSize=<maximum>
```

This is a technical limit of the scheduler, not a way to make file I/O unmountable. Do not raise this value by default: more carriers also consume more OS resources. First measure the extent of file I/O, wait times, and impact on throughput.

## 4. Distinguishing carrier retention due to I/O from pinning

Both situations can prevent a carrier from serving other virtual threads for a period, but their mechanisms and mitigations differ.

| Scenario on JDK 21 | Does the virtual thread unmount? | Does the scheduler compensate by increasing parallelism? | Examples |
|---|---|---|---|
| Supported blocking socket I/O | Yes | Not needed | `Socket.read`, `ServerSocket.accept` |
| Certain blocking operations unable to unmount due to OS/JDK limits | No | Yes, temporarily | Many filesystem operations |
| Blocking while the virtual thread is pinned | No | No | I/O inside `synchronized`, blocking inside native/foreign calls |
| CPU-bound computation | No waiting operation to unmount on | No | Long computation loops |

**Carrier capture due to non-unmountable blocking operations** is a limitation of the operation itself. JDK 21 recognizes several such cases and provides compensation.

**Pinning** is a state where a virtual thread cannot unmount because it is in an execution region that requires keeping the same carrier. In Java 21, the two main causes are:

1. The virtual thread is executing inside a `synchronized` block or `synchronized` method.
2. The virtual thread is executing a native method or foreign function.

If blocking I/O occurs while pinned, the carrier is held until the operation finishes. The scheduler does not compensate for pinning by increasing parallelism. Brief pinning or pinning without waiting operations does not necessarily cause problems; frequent, long-duration pinning significantly reduces scalability.

Example of pinning in Java 21:

```java
Object lock = new Object();

Thread virtual = Thread.ofVirtual().start(() -> {
    synchronized (lock) {
        try {
            // In Java 21, the carrier is held while the virtual thread sleeps here.
            Thread.sleep(1_000);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        }
    }
});

virtual.join();
```

`Thread.sleep` normally allows unmounting. However, in Java 21, the virtual thread holds a monitor and is therefore pinned; the carrier is not released during the sleep.

## 5. Specific notes on java.io in Java 21

JDK 21 modified several `java.io` classes to avoid pinning caused by their internal monitors. When used directly, `BufferedInputStream`, `BufferedOutputStream`, `BufferedReader`, `BufferedWriter`, `PrintStream`, and `PrintWriter` use explicit locks instead of intrinsic monitors.

This change eliminates a source of unnecessary pinning when virtual threads use wrapper streams. However, it **does not guarantee that the underlying file operation can unmount**. For instance, a `BufferedReader` reading from a socket can benefit from virtual-thread-friendly socket I/O; a `BufferedReader` reading from a file can still invoke filesystem operations that occupy the carrier.

Therefore, distinguish between:

- Whether the wrapper class uses a monitor that pins the virtual thread.
- Whether the actual underlying I/O supports unmounting in the JDK or still blocks a platform thread.

Do not draw conclusions solely from the outermost stream type. Consider the data source and the implementation of the final I/O operation.

## 6. I/O through libraries and JDBC

A library with a synchronous API does not automatically guarantee that every internal operation unmounts. If the library uses socket APIs compatible with virtual threads, network waits can unmount. However, if it calls native code, performs filesystem I/O, holds a monitor while blocking, or uses a custom mechanism not integrated with the scheduler, the carrier may still be held.

With JDBC, the outcome depends on the driver and the actual execution path of the command. A query waiting for a response over a socket can leverage virtual-thread-friendly socket I/O. However, do not assume the entire duration of `executeQuery()` unmounts: the driver may perform CPU processing, file I/O, native calls, or hold locks during that time.

When evaluating a library:

1. Identify the blocking APIs the library calls internally.
2. Check the driver version and the vendor's virtual thread compatibility notes.
3. Use realistic workloads to measure throughput, latency, and carrier utilization.
4. Inspect pinning and thread dumps if there are signs of carriers being held for long periods.

Do not create a platform thread pool just to wrap every blocking operation without identifying the cause. If a library requires bounding concurrent tasks, use a semaphore or a dedicated resource limit. For databases, a connection pool already limits concurrent connections; avoid adding a duplicate limiting layer without a clear reason.

## 7. CPU-bound work is not blocking I/O

A virtual thread running a computation loop is not waiting on I/O and will not unmount simply because it has used the CPU for a while. The JDK 21 virtual thread scheduler does not preemptively time-slice running virtual threads. Hence, a long CPU-bound task can continue occupying a carrier until it finishes or reaches an appropriate waiting point.

Virtual threads target scalability when many concurrent tasks frequently wait on I/O. They do not make computations run faster and do not replace sizing CPU-bound concurrency to the number of available cores.

## 8. Timeouts, cancellation, and resource limits

Unmounting releases the carrier, but the waiting virtual thread still exists and may hold sockets, buffers, request contexts, or a database connection. Consequently, an application can spawn vast numbers of virtual threads and still exhaust external resources if concurrent requests are not bounded.

Combine the following:

- **Timeouts:** limit connection time, read time, and total request processing time.
- **Cancellation:** interrupt the virtual thread or close appropriate resources to cancel pending I/O.
- **Semaphore:** limit concurrent tasks accessing a service with a quota.
- **Connection pool:** limit database connections or expensive service connections.
- **Backpressure:** avoid accepting more work than the system can process.

Example using a semaphore to limit concurrent requests to a service:

```java
import java.util.concurrent.Semaphore;

final class RemoteService {
    private final Semaphore permits = new Semaphore(20);

    Result call() throws InterruptedException {
        permits.acquire();
        try {
            return performBlockingNetworkCall();
        } finally {
            permits.release();
        }
    }
}
```

A virtual thread waiting on `acquire()` can unmount. At most 20 tasks enter the service call section concurrently; remaining tasks wait for a permit without holding a dedicated platform thread. Ensure `release()` is in a `finally` block so permits are not leaked when an exception occurs.

## 9. Diagnostics on JDK 21

Do not look solely at the number of virtual threads to conclude that an application is utilizing I/O effectively. Observe virtual threads, carriers, and the types of blocking operations together.

### Java Flight Recorder

JFR provides events related to virtual threads:

- `jdk.VirtualThreadStart` and `jdk.VirtualThreadEnd`: start/end lifecycle of virtual threads.
- `jdk.VirtualThreadPinned`: a virtual thread was pinned while blocking long enough to exceed the event threshold; in the default JDK 21 configuration, the threshold is 20 ms.
- `jdk.VirtualThreadSubmitFailed`: failure when submitting or unparking a virtual thread, potentially resource-related.

`jdk.VirtualThreadPinned` focuses on pinning. It is not a general counter for every filesystem operation that occupies a carrier. Thus, the absence of pinning events does not mean all I/O unmounted.

### Monitoring thread dumps and stack traces

You can use `jcmd` to capture a thread dump while the application is running:

```bash
jcmd <pid> Thread.dump_to_file -format=text threads.txt
```

Inspect carriers currently executing virtual threads and their stack traces. If many carriers are stopped inside file operations or native calls, identify the corresponding APIs and libraries.

In Java 21, the following option prints stack traces when a virtual thread blocks while pinned:

```bash
-Djdk.tracePinnedThreads=full
```

This option helps locate pinning, not as a general tool to detect all non-unmounting blocking I/O. JFR and thread dumps should be read together to distinguish pinning from carrier capture caused by filesystem or other limitations.

## 10. Changes in newer JDKs to be aware of

The main content of this article applies to Java 21. Several behaviors have changed in newer JDKs:

- **JDK 24 / JEP 491:** virtual threads can unmount when blocking inside a `synchronized` block or method; Java 21-style monitor pinning is eliminated. Native methods and foreign functions can still cause pinning.
- **Filesystem I/O:** unmounting capabilities and compensation mechanisms depend on the JDK version, OS, and operation type. Do not extrapolate JDK 21 descriptions to all newer JDKs; check documentation and measure on the actual deployment runtime.
- **Diagnostics:** options and JFR events may change across versions. Consult the documentation of the running JDK when configuring production diagnostics.

If an application is compiled with `--release 21` but runs on a newer JDK, runtime behavior depends on the actual JDK, not solely the source/target level. When investigating carriers, always record the runtime version.

## 11. Process for evaluating a blocking operation

When encountering an I/O API in a virtual thread, you can answer the following questions in order:

1. Does the API belong to the socket/network group or the filesystem/native group?
2. Does JDK 21 support unmounting for this specific blocking operation?
3. If it does not unmount, does the JDK have a carrier compensation mechanism for that operation?
4. Is the virtual thread holding a monitor or inside a native/foreign call that pins it?
5. Are appropriate timeouts, cancellation, and request concurrency limits in place?
6. Do JFR, thread dumps, and benchmarks confirm whether carriers are held for long periods or throughput is impacted?

Do not replace a blocking API with an asynchronous API solely because you see the word "blocking". For JDK-supported socket I/O, blocking style in virtual threads is typically simple and scales well. Only change architecture when measurements or resource constraints show it is necessary.

## 12. Summary

On JDK 21, blocking socket I/O in supported networking APIs generally allows virtual threads to unmount and return carriers to the scheduler. Many filesystem operations do not unmount, so carriers remain occupied; the JDK may temporarily increase parallelism to compensate for some of these cases. If a virtual thread is pinned due to `synchronized` or native/foreign calls, the carrier is also held and the scheduler does not compensate by expanding parallelism.

Therefore, when evaluating a virtual-thread application, distinguish between unmountable operations, non-unmountable operations with compensation, and pinning. Combine timeouts, cancellation, resource limits, JFR, and thread dumps to identify root causes accurately. Always check against the actual runtime version, as pinning behavior and certain I/O mechanisms have changed after Java 21.

## References

- [JEP 444: Virtual Threads](https://openjdk.org/jeps/444) — scheduler, mount/unmount, blocking operations, filesystem limitations, compensation, and pinning in Java 21.
- [Oracle Java 21 — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html) — guide to using virtual threads, network I/O, pinning, and diagnostics.
- [Java SE 21 API — Socket](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/Socket.html), [ServerSocket](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/ServerSocket.html) and [DatagramSocket](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/DatagramSocket.html) — blocking socket APIs and interrupt behavior.
- [JDK-8295817: Virtual Threads](https://bugs.java.com/bugdatabase/view_bug?bug_id=8295817) — implementation details on non-unmounting blocking operations, filesystem operations, scheduler compensation, and networking APIs.
- [JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) — monitor pinning changes starting in JDK 24.
- [JDK Flight Recorder Runtime Events](https://docs.oracle.com/en/java/javase/21/troubleshoot/diagnostic-tools.html) — runtime and virtual thread diagnostic events on JDK 21.
