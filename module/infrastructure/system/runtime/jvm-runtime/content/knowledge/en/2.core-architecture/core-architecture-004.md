# Role of the Garbage Collector and Automatic Resource Management

The JVM automatically manages the lifecycle of most Java objects on the heap. The Garbage Collector (GC) locates objects that can no longer be used by the program and reclaims their memory. This mechanism relieves developers from manually freeing each object as in many manual memory management environments.

However, **GC only manages memory according to the JVM's model**. It does not replace closing files, sockets, database connections, locks, thread pools, or off-heap resources. These resources must be released promptly using lifecycle management APIs, typically `try-with-resources` and `AutoCloseable`. Understanding this boundary is fundamental to preventing memory leaks, resource leaks, and resource exhaustion errors in long-running applications.

## 1. Two Different Responsibilities: Reclaiming Memory and Closing Resources

In a Java application, multiple kinds of resources coexist:

| Kind | Examples | Primary Management Mechanism |
|---|---|---|
| Objects on Java heap | DTOs, collections, object graphs, arrays | GC reclaims when objects are no longer reachable under JVM rules. |
| Metadata and runtime memory | Class metadata, code cache, thread stacks | Managed by the JVM and runtime; some areas have separate configurations or limits. |
| Operating system resources | File descriptors, sockets, pipes, process handles | APIs must explicitly close or release, typically via `close()`. |
| External service resources | DB connections, transactions, cursors, sessions | Corresponding APIs or protocols must complete, commit/rollback, and close. |
| Native or off-heap memory | Direct buffers, memory allocated via JNI or Foreign Function & Memory API | Requires a release mechanism matching the owning API; GC does not guarantee release timing. |
| Concurrent execution resources | Executors, schedulers, threads, pending tasks | Requires managing shutdown, task cancellation, interruption, and awaiting termination when appropriate. |

A Java object may act as a *wrapper* representing an external resource. When the wrapper becomes unreachable, GC can reclaim the wrapper on the heap, yet that does not mean the underlying file descriptor or external connection was closed on time. Therefore, "letting GC clean up" must not be used as a strategy for closing resources.

## 2. How Does GC Determine Which Objects Can Be Reclaimed?

### 2.1 Reachability Instead of Counting References Pointing to an Object

The JVM determines object reachability by tracing references from starting points called **GC roots**. If an object can still be accessed from a root through a valid chain of references, that object remains reachable and must be retained according to the corresponding rules.

GC roots commonly include:

- References in stack frames of active threads, such as live local variables and method parameters.
- References in `static` fields of loaded classes.
- JNI references held by native code, depending on global/local reference types and their lifecycles.
- Certain internal JVM references, such as objects held by the runtime to perform work.

Simplified diagram:

```mermaid
flowchart TD
    R[GC roots] --> A[Active service]
    A --> B[Current request]
    B --> C[Data object]
    A --> D[Cache]
    D --> E[Object retained by cache]
    X[Temporary object with no reference path]:::dead
    Y[Objects with only cyclic references]:::dead
    classDef dead stroke-dasharray: 4 3;
```

Object `X` and group `Y` have no path from GC roots and can therefore be reclaimed. A reference cycle does not keep objects alive forever: if objects only reference each other yet cannot be reached from any root, GC still identifies them as unreachable.

This differs from simple reference counting. With reference counting, two objects holding cyclic references can maintain non-zero counts. Reachability-based GC can detect the entire cyclic group.

### 2.2 Conceptual Collection Steps

A GC cycle can be described at a high level by the following activities:

1. Identify roots and trace references that must be kept.
2. Mark or classify memory regions containing live objects.
3. Reclaim memory of objects that are no longer reachable.
4. In collectors that support it, move or compact live objects to reduce fragmentation and create contiguous allocation regions.

This is a conceptual model, not a mandatory step sequence for every collector. There are mark-and-sweep collectors, copying collectors, region-based collectors, collectors operating concurrently with the application, or hybrids combining multiple strategies. Some work can run in parallel or concurrently; some phases still need to pause application threads for a period of time.

### 2.3 Unreachable Objects Are Not Reclaimed Immediately

When an object loses its strong reference paths from GC roots, it becomes eligible for reclamation. GC may run later as decided by the runtime. Java does not specify that memory must be reclaimed at the exact statement where the last reference disappears.

Example:

```java
public class AllocationExample {
    public static void main(String[] args) {
        byte[] payload = new byte[10 * 1024 * 1024];
        System.out.println(payload.length);

        payload = null;
        // The array is no longer referenced via payload,
        // but GC is not required to run immediately here.
    }
}
```

Assigning `null` only removes the reference through the variable `payload`. If another place still holds the array, the array remains reachable. Even when the array is truly unreachable, reclamation timing is still decided by GC.

`System.gc()` is merely a request or hint for the runtime to consider collection; the JVM may ignore it or handle it according to configuration. You should not invoke it after every request or every object creation expecting instant memory release.

## 3. Reference Types and Their Effect on Reachability

Java provides several reference types to express different strengths of association between a program and an object.

| Reference Type | High-Level Meaning | Use Cases and Limitations |
|---|---|---|
| Strong reference | Normal reference; object stays alive as long as a strong reachable path from a root exists. | Default reference type in variables, fields, and collections. |
| Soft reference | Allows the runtime to reclaim the object when memory is needed according to VM policy. | Historically used for memory-sensitive caches, but eviction timing is unpredictable; should not replace explicitly bounded caches. |
| Weak reference | Does not keep an object alive against GC solely due to the weak reference. | Useful in certain registries, maps, or structures tied to object lifecycles; must handle entries disappearing. |
| Phantom reference | Allows tracking an object after it is no longer normally accessible and has passed relevant reference conditions. | Used with `ReferenceQueue` for advanced cleanup workflows; cannot retrieve the referent via `get()`. |

Example of a weak reference:

```java
import java.lang.ref.WeakReference;

public class WeakReferenceExample {
    public static void main(String[] args) {
        Object value = new Object();
        WeakReference<Object> weak = new WeakReference<>(value);

        System.out.println(weak.get() != null); // true while value is strongly held
        value = null;

        // Once no strong references remain, weak.get() may become null
        // after a GC cycle; there is no guarantee on exact timing.
    }
}
```

These reference types are not substitutes for closing resources. A weak reference to a socket wrapper does not close the socket when the referent is reclaimed. Resource management APIs must be used to call `close()`.

## 4. What Bugs Does GC Prevent, and What Issues Can It Not Solve?

GC reduces the burden of manual memory management. Developers do not have to free every object manually and avoid many bugs such as premature freeing or accessing freed memory common in manually managed environments.

GC cannot prevent all forms of memory leaks. If an application retains references to data that is no longer needed, the objects remain reachable and GC must keep them. This is a common cause of memory leaks in Java.

Unbounded cache example:

```java
import java.util.HashMap;
import java.util.Map;

public class UnboundedCache {
    private static final Map<String, byte[]> CACHE = new HashMap<>();

    public static void put(String key, byte[] value) {
        CACHE.put(key, value);
    }
}
```

Because `CACHE` is a `static` field, the map and its values are kept reachable from a root. If the application continuously inserts data without size limits or eviction policies, the heap can grow until `OutOfMemoryError` occurs, even though GC is working properly.

Common causes of unintended object retention:

- Collections or caches without size limits, time-to-live, or eviction policies.
- Listeners, callbacks, or observers not unregistered after the consuming component finishes.
- Thread-locals retaining large data on long-lived worker threads.
- Task queues accumulating tasks or payloads when processing speed falls behind submission rate.
- Class loaders or static registries retaining references to classes and objects of redeployed applications.

Therefore, when observing continuous heap growth, trace the reference paths retaining objects rather than merely switching GC or increasing `-Xmx`.

## 5. Why Can GC Not Replace Deterministic Resource Management?

Off-heap resources can become scarce even while the heap still has plenty of free space. The operating system limits file descriptors, sockets, and process handles; databases limit connections; remote services limit sessions or transactions. If an application waits for GC to close wrappers, the number of open resources can exceed limits.

File-reading stream example:

```java
import java.io.BufferedReader;
import java.io.FileReader;

public class FileExample {
    public static void main(String[] args) throws Exception {
        BufferedReader reader = new BufferedReader(new FileReader("input.txt"));
        System.out.println(reader.readLine());
        // Without calling close(), the file handle may remain open
        // even after the reader variable is no longer used.
    }
}
```

The `reader` object may become unreachable after the method returns, yet there is no guarantee GC will run immediately or that reclaiming the wrapper will close the file promptly. If a program opens files in a loop, it can hit file descriptor exhaustion before GC reclaims the wrappers.

Similarly, a neglected JDBC connection can occupy a slot in a connection pool or hold transactions and locks. Letting the wrapper lose references is not a way to finish transactions or return connections to the pool.

The principle is: **close a resource as soon as the end of its ownership scope is known**. GC continues managing the memory of the wrapper and related Java objects.

## 6. `AutoCloseable` and `try-with-resources`

### 6.1 The `AutoCloseable` Contract

`AutoCloseable` is Java's standard interface for closeable objects. It defines the `close()` method:

```java
public interface AutoCloseable {
    void close() throws Exception;
}
```

Many APIs such as streams, readers/writers, channels, sockets, and JDBC resources implement `AutoCloseable` directly or through related interfaces. Users can also implement this interface for custom resource wrappers.

The `close()` method should release the underlying resource owned by the object, handle an already-closed state consistently, and avoid failing on repeated releases. `AutoCloseable` does not automatically force every implementation to be idempotent, so each class's contract should be read carefully.

### 6.2 `try-with-resources` Syntax

`try-with-resources` automatically calls `close()` on resources declared in the `try` header, even when the block throws an exception or exits early:

```java
import java.io.BufferedReader;
import java.nio.file.Files;
import java.nio.file.Path;

public class ReadConfig {
    public static void main(String[] args) throws Exception {
        Path path = Path.of("application.properties");

        try (BufferedReader reader = Files.newBufferedReader(path)) {
            String line;
            while ((line = reader.readLine()) != null) {
                System.out.println(line);
            }
        }
    }
}
```

Upon exiting the `try` block, `reader.close()` is called automatically. This is the preferred approach for most resources with a clear closing lifecycle.

Multiple resources can be declared in a single statement:

```java
try (var input = Files.newInputStream(Path.of("input.bin"));
     var output = Files.newOutputStream(Path.of("copy.bin"))) {
    input.transferTo(output);
}
```

Resources are closed in reverse order of declaration: `output` closes first, then `input`. This suits cases where a later resource depends on an earlier one.

Since Java 9, previously declared resource variables can be used if they are `final` or effectively final:

```java
var reader = Files.newBufferedReader(Path.of("input.txt"));
try (reader) {
    System.out.println(reader.readLine());
}
```

### 6.3 Exceptions During Resource Closing

The `try` body may throw an exception and `close()` may also throw an exception. `try-with-resources` preserves the exception from the body as the primary exception, while any exception thrown during closing is recorded as a *suppressed exception* when a primary exception exists.

You can inspect suppressed exceptions via `getSuppressed()`:

```java
try (var resource = openResource()) {
    use(resource);
} catch (Exception primary) {
    System.err.println("Primary failure: " + primary);

    for (Throwable suppressed : primary.getSuppressed()) {
        System.err.println("Close failure: " + suppressed);
    }
}
```

This preserves both the primary processing failure and cleanup failures. When investigating, do not ignore suppressed exceptions because they may indicate a resource was not closed cleanly.

## 7. Implementing a Custom Resource Wrapper

The following example illustrates a closeable resource management class. In real applications, allocating and freeing native resources must invoke the corresponding native APIs; the example focuses solely on lifecycle structure:

```java
public final class ManagedResource implements AutoCloseable {
    private boolean closed;

    public void use() {
        if (closed) {
            throw new IllegalStateException("Resource is closed");
        }
        System.out.println("using resource");
    }

    @Override
    public void close() {
        if (closed) {
            return;
        }

        // Release the actual resource here.
        closed = true;
        System.out.println("resource released");
    }
}
```

Usage:

```java
public class ResourceUsage {
    public static void main(String[] args) {
        try (ManagedResource resource = new ManagedResource()) {
            resource.use();
        }
        // close() has already been called upon exiting the try block.
    }
}
```

In real designs, clearly establish who owns the resource, who is allowed to close it, and whether `close()` can be invoked concurrently from multiple threads. If multiple wrappers refer to the same resource, a clear ownership rule is needed to prevent premature closing or double freeing.

## 8. Managing Thread Pools and Background Tasks

GC does not terminate a thread pool merely because a reference variable to the executor goes out of use. Worker threads may stay alive waiting for new tasks and holding resources. For an `ExecutorService`, you must request shutdown and handle appropriate timeouts.

Example compatible with common JDKs:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class ExecutorLifecycle {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(4);

        try {
            executor.submit(() -> System.out.println("background work"));
        } finally {
            executor.shutdown();

            try {
                if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                    executor.shutdownNow();

                    if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                        System.err.println("Executor did not terminate");
                    }
                }
            } catch (InterruptedException interrupted) {
                executor.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
    }
}
```

`shutdown()` stops accepting new tasks and allows already-submitted tasks to complete. `shutdownNow()` requests stopping by interrupting running workers and returning unstarted tasks; it cannot force a task that ignores interrupts to exit. Therefore, tasks must respond to interrupts and enforce timeouts on I/O or lock waits.

If `awaitTermination()` is interrupted, the application must decide its shutdown policy and typically restore the interrupt status after handling it appropriately. Do not swallow `InterruptedException` and continue running as if no cancellation request occurred.

For application-created threads, provide a stop signal, call `interrupt()` when appropriate, and `join()` to wait for termination. Running threads can hold references to many objects, so an unstopped worker can also keep data reachable.

## 9. Native Resources, Direct Buffers, and Cleaner

Some APIs allocate off-heap memory for I/O or native interoperability. For example, `ByteBuffer.allocateDirect()` creates a direct buffer that may use native memory. This memory is not fully reflected in ordinary heap metrics.

```java
import java.nio.ByteBuffer;

public class DirectBufferExample {
    public static void main(String[] args) {
        ByteBuffer buffer = ByteBuffer.allocateDirect(16 * 1024 * 1024);
        buffer.putInt(42);
        buffer.flip();
        System.out.println(buffer.getInt());

        // ByteBuffer has no public close() method.
        // Do not assume native memory is reclaimed as soon as the variable leaves scope.
    }
}
```

Direct buffers have a lifecycle tied to internal runtime management and may be subject to a separate direct memory limit. Creating many large buffers or holding references too long can cause errors such as `OutOfMemoryError: Cannot reserve ... bytes of direct buffer memory`, even when the Java heap is not full.

For native memory allocated through APIs with explicit ownership, use the corresponding release mechanism and bound the usage scope. The Foreign Function & Memory API in modern JDKs provides `MemorySegment` and `Arena` models to manage the lifecycle of certain native memory regions by scope; check API details and support against the target JDK version.

`Cleaner` and phantom references can support fallback cleanup when an object becomes unreachable. However, cleanup may occur late, run on a cleaner thread, and fail to complete before abrupt process exit. Thus, Cleaner does not replace explicit close or release calls on normal execution paths.

Do not rely on `finalize()`. Finalization has been deprecated for removal since JDK 18 due to unpredictable execution timing, hard-to-control performance impact, and security/lifecycle risks. Prefer `try-with-resources`, `AutoCloseable`, Cleaner as a controlled fallback, or appropriate scope-management APIs.

## 10. Identifying Memory Leaks and Resource Leaks

These two bugs can appear together, yet their symptoms and investigation methods differ:

| Indicator | Memory Leak | Resource Leak |
|---|---|---|
| Nature | Objects no longer needed remain reachable. | External resources are not closed or released on time. |
| Symptoms | Rising heap occupancy, frequent GC, possibly `OutOfMemoryError: Java heap space`. | `Too many open files`, exhausted connection pools, inability to open sockets, long-lived transactions/locks. |
| Useful evidence | Heap dumps, class histograms, dominator trees, paths to GC roots. | File descriptor/socket/connection counts, thread dumps, open/close logs, pool metrics, and traces. |
| Remediation direction | Remove unneeded references, bound caches/queues, unregister listeners, fix object lifecycles. | Close resources deterministically, use `try-with-resources`, complete transactions, shut down executors. |

An application can have a stable heap yet continuously open files without closing them, resulting in a resource leak. Conversely, an application can close every file properly yet retain millions of objects in a cache, resulting in a memory leak.

## 11. Observing GC and Resources at Runtime

### 11.1 GC Logs

On HotSpot using unified logging, GC logs can be enabled at startup:

```bash
java -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar service.jar
```

GC logs help observe collection timestamps, event types, heap usage before/after, and durations of GC phases. This unified logging syntax is specific to HotSpot/OpenJDK; other runtimes may use different flags and log formats.

When reading logs, interpret events in the context of application load. A single GC event does not imply a memory leak. Track post-GC heap trends, pause frequency and duration, allocation rates, live set size, and heap limits.

### 11.2 Heap Dumps and Histograms

With HotSpot, `jcmd` can provide heap information and generate heap dumps:

```bash
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram
jcmd <pid> GC.heap_dump /path/to/heap.hprof
```

A histogram shows which classes have the most instances or consume the most bytes. A heap dump enables analysis of dominators, retained sizes, and paths to GC roots. This is sensitive data because it may contain tokens, user information, or business data in the heap; store and share it according to the system's data protection policy.

### 11.3 Thread Dumps and Java Flight Recorder

Thread dumps help detect live workers, unshut-down thread pools, and blocked or resource-waiting threads. With HotSpot you can use:

```bash
jcmd <pid> Thread.print
```

Java Flight Recorder (JFR) can record allocation, GC, thread scheduling, lock contention, and I/O events depending on recording settings. On JDKs supporting JFR, start a recording using `jcmd`:

```bash
jcmd <pid> JFR.start name=runtime-diagnostics settings=profile duration=60s filename=runtime.jfr
```

Once the recording finishes, open the file with Java Mission Control or a JFR-capable tool to correlate allocations, GC pauses, thread activity, and bottlenecks. Supported commands and event sets may vary by runtime, JDK version, and attach permissions.

### 11.4 Native Memory Diagnostics on HotSpot

When the heap is not growing yet RSS or process memory rises, inspect native memory. HotSpot provides Native Memory Tracking (NMT), which must be enabled at startup:

```bash
java -XX:NativeMemoryTracking=summary -jar service.jar
```

You can then query:

```bash
jcmd <pid> VM.native_memory summary
```

NMT incurs overhead and tracks only areas managed by HotSpot; it does not necessarily capture every allocation made directly by third-party native libraries. This is a HotSpot-specific tool, not a JVMS requirement.

## 12. Workflow When an Application Exhausts Resources

When receiving a memory or resource exhaustion alert, classify before changing configuration:

1. **Identify the resource type:** heap, metaspace, direct/native memory, stack, file descriptors, sockets, or connection pool.
2. **Observe trends:** Does post-GC memory grow steadily? Do open connections/files drop after each request? Are worker counts in thread pools growing abnormally?
3. **Gather evidence:** GC logs, heap dumps, thread dumps, JFR, and OS or pool metrics.
4. **Find the owner:** Identify the component creating the resource, the component responsible for closing it, and exit paths on exceptions, cancellations, or timeouts.
5. **Fix the lifecycle:** use `try-with-resources`, bound caches/queues, return connections to pools, shut down executors, or free native allocations.
6. **Re-verify under load:** monitor resource counts over multiple request cycles as well as failure, timeout, retry, and shutdown paths.

Increasing `-Xmx` only makes sense if the current heap limit is genuinely too low for the legitimate live set and the container/host still has sufficient budget for native memory, stacks, and other regions. If the root cause is unclosed resources or unintentionally retained objects, raising limits usually only delays the failure.

## 13. Principles to Remember

- GC manages object memory based on reachability from GC roots; it does not count references and can also reclaim cyclic object groups that have no path to a root.
- Unreachable objects become candidates for reclamation; when GC runs and when memory is reused are not guaranteed to happen immediately.
- GC does not deterministically close files, sockets, JDBC connections, transactions, executors, or all native memory regions.
- Use `AutoCloseable` and `try-with-resources` to close resources as soon as the owning scope ends; understand close ordering and suppressed exceptions.
- Manage thread pools, threads, tasks, and native memory under their own lifecycles; Cleaner should only serve as a fallback, not the primary cleanup path.
- A memory leak is unneeded objects remaining reachable; a resource leak is external resources left unreleased. The two types require different evidence and fixes.
- Combine GC logs, heap dumps, thread dumps, JFR, and OS metrics to pinpoint exactly which resource is being exhausted.