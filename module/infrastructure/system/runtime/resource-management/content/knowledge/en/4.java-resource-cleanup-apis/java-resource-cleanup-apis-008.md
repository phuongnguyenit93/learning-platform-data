# Limits of Garbage Collection for Off-Heap Resources

## 1. What Problem Does Garbage Collection Solve?

Garbage collection (GC) manages the JVM's heap memory. GC identifies Java objects still reachable from GC roots, retains live objects, and reclaims memory occupied by unreachable objects according to the collector's algorithm. This mechanism spares applications from manually freeing every object on the heap.

However, a Java object may merely be a **handle or wrapper** representing a resource managed by the operating system, a database, a native library, or another runtime. For example:

- `FileInputStream` represents a file descriptor allocated by the operating system.
- `Socket` represents a socket and network connection state.
- `Connection` represents a connection borrowed from a connection pool or managed by a driver.
- `DirectByteBuffer` is a Java object on the heap, yet its primary data buffer may reside off-heap.
- A JNI object may hold a pointer to native memory allocated via `malloc` or a C/C++ library API.

When the wrapper becomes unreachable, GC can reclaim the wrapper's heap memory. That does not mean the off-heap resource is closed or returned on time. External resources have their own limits: file descriptors, sockets, connections, native allocations, and container memory can all be exhausted before the heap experiences pressure.

In the `RUNTIME_RESOURCE_MANAGEMENT` module, GC should be viewed as part of Java memory management, whereas off-heap resource lifecycles must be controlled via intentional cleanup APIs. GC may assist with fallback reclamation in certain APIs, but it is not a deterministic clock for when resources are closed.

## 2. Heap Objects and Off-Heap Resources

| Type | Managed By | Examples | Primary Lifecycle Termination |
|---|---|---|---|
| Heap objects | JVM/GC | DTOs, collections, business objects | Drop unneeded references; GC reclaims when unreachable |
| File descriptors | OS and Java APIs | Files, pipes, sockets | Call `close()` |
| Network sockets | OS, network stack, and Java APIs | TCP connections | Close socket/stream or return connection per contract |
| Database connections | JDBC driver and connection pool | `Connection` | Call `Connection.close()` to return to pool or close per driver contract |
| Native memory | Native library/JVM | JNI allocations, native structs | Call matching release function or close managing scope |
| Direct buffers | JVM and direct buffer management | `ByteBuffer.allocateDirect()` | Release via API/runtime mechanism; do not rely on GC timing |
| Threads and executors | JVM and application | Worker threads, schedulers | Stop accepting work, shut down, await completion, and release related resources |

A wrapper on the heap can become unreachable while the resource it represents remains open. Conversely, a reachable object may no longer need a resource yet still hold a file, socket, or connection. Therefore, reachability does not fully express external resource usage state.

For example, a cache holds a `Socket` in a map indefinitely. The socket remains reachable, so GC has no reason to collect the wrapper. If the application removes the entry but forgets to close the socket, the wrapper can become unreachable; GC collecting the wrapper still does not guarantee the socket closes immediately. Both cases require clear ownership and cleanup rules.

## 3. Why You Cannot Rely on GC to Close Resources on Time

### 3.1. GC Operates on Reachability and Memory Policy

GC does not track business semantics such as "request completed", "file finished reading", or "connection no longer needed". It only observes the reference graph and memory state according to collector rules. A resource may no longer be useful while its wrapper is still retained by a collection, static field, callback, listener, thread-local, or stack frame.

Even when a wrapper is unreachable, when GC runs is not determined by when the application finishes its work. The JVM may not need to reclaim heap yet, may be mid-collection cycle, or may be constrained by CPU budget. Consequently, the time from when a wrapper becomes unreachable to when secondary cleanup executes can stretch arbitrarily with no reliable application deadline.

### 3.2. Heap Pressure and Off-Heap Resource Pressure Differ

A process can still have plenty of free heap while already out of file descriptors or sockets. It can also face native memory pressure even when the heap is not full. Looking only at `Heap Used` or GC frequency can lead operators to miss why opening files, creating direct buffers, or borrowing connections fails.

For example, an application repeatedly opens files while forgetting `close()`. Each Java wrapper may be small and eventually collected by GC, yet opened file descriptors remain held until the OS or a specific cleanup mechanism closes them. Once the descriptor count hits the limit, opening new files or sockets can fail even while the heap looks normal.

### 3.3. Delayed Cleanup Increases Peak Usage

Suppose an application allocates 500 native buffers per second, 1 MiB each, and wrappers are reclaimed only after an unpredictable delay. Retained native memory can spike rapidly while waiting for cleanup. GC may eventually detect that wrappers are unreachable, but that event arrives after the application has already suffered memory pressure.

Similarly, connections held too long can leave a pool with no idle connections. Waiting for GC to process wrappers cannot substitute for returning connections immediately when database operations finish.

### 3.4. No Guarantee on Cleanup Timing or Ordering

GC does not provide a schedule for closing files, sockets, connections, or native allocations in application dependency order. Objects can be collected across different cycles. If resource B requires resource A to remain active to release cleanly, the application must not leave termination order to GC.

Operational conclusion: **GC reclaims heap memory when objects become unreachable; the application must actively terminate off-heap resource lifecycles.**

## 4. Using Explicit Closing APIs: `AutoCloseable` and `try-with-resources`

Java provides `AutoCloseable` for objects with a lifecycle-ending operation. `Closeable` extends `AutoCloseable` and is commonly used for I/O. The `try-with-resources` syntax calls `close()` upon exiting scope, even if the block exits via an exception or `return`.

```java
import java.io.BufferedReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public String readFirstLine(Path path) throws Exception {
    try (BufferedReader reader = Files.newBufferedReader(
            path, StandardCharsets.UTF_8)) {
        return reader.readLine();
    }
}
```

In this example, `reader` owns the stream created by `Files.newBufferedReader`. Upon exiting the `try` block, Java calls `reader.close()`, which in turn closes the underlying stream layers per their contract. Callers do not wait for GC for the file to be released.

### 4.1. Closing Multiple Resources in Order

When declaring multiple resources in a single `try` statement, Java closes them in reverse order of declaration:

```java
try (var input = Files.newInputStream(source);
     var output = Files.newOutputStream(target)) {
    input.transferTo(output);
}
// output closes first, then input.
```

If the block body throws an exception and one or more `close()` operations also fail, the body's exception remains the primary error; close errors are saved as suppressed exceptions. This avoids losing the initial cause while retaining cleanup failure details.

### 4.2. Using `finally` When try-with-resources Cannot Be Used

For legacy APIs or resource types not implementing `AutoCloseable`, place the release operation in `finally`:

```java
LegacyHandle handle = legacyApi.open();
try {
    legacyApi.process(handle);
} finally {
    legacyApi.release(handle);
}
```

Ensure the release operation is never skipped on exceptions or early paths. If `release()` can also throw errors, decide how to preserve the primary exception and cleanup errors. For new resources, prefer creating an abstraction implementing `AutoCloseable` so callers can use `try-with-resources`.

## 5. Applying to Files, Sockets, and Database Connections

### 5.1. Files and Streams

APIs in `java.nio.file.Files` return streams or channels that must be closed upon completion. Example:

```java
try (var lines = Files.lines(Path.of("application.log"))) {
    long errors = lines.filter(line -> line.contains("ERROR")).count();
    System.out.println(errors);
}
```

`Files.lines()` can hold a file handle throughout the stream's usage. Close the stream even when the pipeline terminates via exception. Leaving the stream for GC to handle can keep descriptors alive longer than necessary.

### 5.2. Sockets

Sockets represent OS resources and connection state. When communication finishes, close the socket or streams according to the API contract:

```java
import java.net.Socket;
import java.nio.charset.StandardCharsets;

try (Socket socket = new Socket(host, port)) {
    var input = socket.getInputStream();
    var output = socket.getOutputStream();
    output.write("PING\n".getBytes(StandardCharsets.UTF_8));
    output.flush();
    int response = input.read();
}
```

In real code, explicitly configure connection and read timeouts, handle protocol framing, and distinguish closing a single stream from closing the entire socket. If the socket belongs to a pool or a shared client, components that only borrow the socket must follow the pool's return or release contract rather than unilaterally closing a resource owned by another component.

### 5.3. JDBC Connections and Connection Pools

With JDBC, `Connection.close()` usually returns the connection handle to the pool for reuse. It does not necessarily close the physical TCP connection. What matters is calling `close()` as soon as the transaction or database operation completes:

```java
try (var connection = dataSource.getConnection();
     var statement = connection.prepareStatement(
         "SELECT id, email FROM account WHERE id = ?")) {

    statement.setLong(1, accountId);
    try (var result = statement.executeQuery()) {
        if (result.next()) {
            return result.getString("email");
        }
    }
}
```

Holding a connection during HTTP calls, user waits, or long CPU work increases connection hold time and reduces how many requests the pool can serve. GC cannot know when a transaction has finished to return the connection to the pool.

### 5.4. Executors and Threads

Threads and executors have their own lifecycles. In Java versions where `ExecutorService` supports `AutoCloseable`, try-with-resources can be used per that version's semantics. In other versions, call `shutdown()`, wait for completion with `awaitTermination()`, and use `shutdownNow()` per policy if the deadline expires. Do not rely on GC to stop worker threads or background tasks.

## 6. Direct Buffers and Native Memory

`ByteBuffer.allocateDirect()` allocates an off-heap data region to support I/O with fewer copy steps in certain scenarios. The `DirectByteBuffer` itself remains a Java object on the heap. When the wrapper becomes unreachable, the JVM has an internal cleanup mechanism to free the corresponding native region, but cleanup timing is tied to collection cycles and is not an application-level immediate release contract.

```java
ByteBuffer buffer = ByteBuffer.allocateDirect(8 * 1024 * 1024);
// Use buffer for I/O...
buffer = null;
// Setting null does not mean native memory is freed immediately.
```

Do not use `buffer = null`, call `System.gc()`, or induce heap pressure as a way to release direct memory by a deadline. Manage the count of active buffers, bound sizes, reuse buffers in a controlled way, and monitor direct/native memory.

### 6.1. Configuration Limits Do Not Replace Cleanup

The JVM has limits related to direct buffers, such as `-XX:MaxDirectMemorySize` in supported environments. This limit can help cap JVM-managed direct buffer capacity, but it is not a total cap for all JNI native allocations, third-party libraries, thread stacks, or memory mappings. Check documentation for the exact JVM version in use and compare against container memory limits.

### 6.2. Native Allocations via JNI

If native code allocates via `malloc`, `new`, or a C/C++ library API, that native memory must be freed via the corresponding function such as `free`, `delete`, or a library-published release API. GC does not understand native pointers and cannot replace the library's ownership contract.

A Java wrapper can provide `close()` to invoke the native release function. The wrapper must maintain a valid address or handle, prevent duplicate releases, block post-close access, and coordinate threads using the native resource. When native allocation fails or release throws an error across JNI, handle state according to the library's contract.

## 7. Foreign Function & Memory API and Arena

For applications using the Foreign Function & Memory API finalized in JDK 22, `Arena` provides a lifecycle management scope for `MemorySegment` instances. When closing an arena, segments belonging to the arena are no longer accessible and memory managed by the arena is released per the API contract.

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(1024);
    // Read/write segment while the arena remains open.
}
// Arena is closed when exiting the try block; segment is no longer valid.
```

`Arena.ofConfined()` binds the arena to its creating thread; only the owning thread may access or close it per confinement rules. For sharing across multiple threads, the API provides shared arenas such as `Arena.ofShared()`, with different synchronization and closing rules. Choose the arena type based on actual usage patterns.

Arena clearly demonstrates the benefits of explicit cleanup: memory has a deterministic scope, callers know when it ends, and segments are invalidated after close. This still requires managing order properly and not letting segments escape scope and continue being used.

Not every native resource belongs to an arena. File descriptors, sockets, JDBC connections, or library-managed handles must still be closed with their respective APIs. Do not lump different resource types under a vague notion that "GC will handle it".

## 8. Cleaner: A Fallback Mechanism, Not the Primary Lifecycle

`java.lang.ref.Cleaner` allows registering a cleaning action to run when the registered object becomes unreachable, or when the caller explicitly invokes `Cleanable.clean()`. This mechanism helps mitigate consequences when a caller forgets to close a native wrapper, yet automatic execution timing still depends on unreachability detection and the cleaner's schedule.

Cleaning actions must be designed carefully:

- Do not retain a strong reference to the registered object; if the action retains the referent, the object will never become unreachable.
- Do not perform long or blocking work on the cleaner thread.
- Ensure release runs only once, even if explicit `close()` and Cleaner trigger concurrently.
- Do not rely on Cleaner to meet deadlines for closing sockets, returning connections, or releasing resources needed for shutdown.
- Do not let exceptions in the cleaning action lose information; record errors appropriately, since there is no synchronous caller to receive exceptions like when calling `close()`.

Example illustrating a native wrapper with an independent action:

```java
import java.lang.ref.Cleaner;
import java.util.concurrent.atomic.AtomicLong;

public final class NativeHandle implements AutoCloseable {
    private static final Cleaner CLEANER = Cleaner.create();

    // State does not hold a reference to NativeHandle.
    private static final class State implements Runnable {
        private final AtomicLong address;

        State(long address) {
            this.address = new AtomicLong(address);
        }

        @Override
        public void run() {
            long value = address.getAndSet(0L);
            if (value != 0L) {
                try {
                    NativeApi.release(value);
                } catch (RuntimeException failure) {
                    CleanupLog.record(failure);
                }
            }
        }

        void releaseExplicitly() throws Exception {
            long value = address.getAndSet(0L);
            if (value != 0L) {
                NativeApi.release(value);
            }
        }
    }

    private final State state;
    private final Cleaner.Cleanable cleanable;

    public NativeHandle(long address) {
        this.state = new State(address);
        this.cleanable = CLEANER.register(this, state);
    }

    @Override
    public void close() throws Exception {
        try {
            state.releaseExplicitly();
        } finally {
            // Cleaner registration is removed; action sees address already taken.
            cleanable.clean();
        }
    }
}
```

`NativeApi.release` represents a native function provided by the application or library; `CleanupLog.record` represents a mechanism for recording cleanup errors. `State` is a static class holding only the native address; it holds no back-reference to `NativeHandle`. `getAndSet(0L)` ensures competing cleanup invocation paths cannot release the same address twice. `close()` calls the explicit release path so errors can return to the caller, then calls `cleanable.clean()` to deregister; the Cleaner action sees the address already taken and does not release a second time. If the caller fails to call `close()` and the wrapper becomes unreachable, the fallback action can run and record errors per application policy.

This simplified example illustrates state sharing between the active close path and the fallback. Production code must also synchronize so threads using the handle do not access the native address while release is underway, and so multiple `close()` calls have consistent completion-waiting semantics. The native release function needs a clear contract for errors and retryability; extracting the address from state before releasing expresses a try-release-once policy.

Calling `cleanable.clean()` inside `close()` makes cleanup happen on the active path. If the caller forgets close, Cleaner can serve as a fallback layer once the wrapper is unreachable. Never invert this priority.

## 9. Why Finalization Is Not a Cleanup Solution

Finalization previously allowed an object to override `finalize()` to run logic before the object was reclaimed. This mechanism offered no timing guarantees, no ordering guarantees across objects, and could resurrect an object by creating a new reference to itself. A slow or blocked finalizer could also build up a cleanup backlog.

Finalization has been deprecated for removal in modern Java versions. Do not use `finalize()` to close files, sockets, connections, or native allocations. For new code, use `AutoCloseable`, `try-with-resources`, explicit release APIs, and consider Cleaner only as a fallback measure.

`System.gc()` is likewise not a resource-release command. It is only a hint for the JVM to consider running GC; the JVM may ignore or delay it, and invoking GC creates no contract to close off-heap resources. Forcing GC on a request path can also increase pauses and reduce throughput.

## 10. Closing Resources on Application Shutdown

Shutdown requires a clear sequence so in-flight work does not access closed resources:

1. Stop accepting new requests or tasks.
2. Stop generating new background work and close queue admission.
3. Wait for running requests/tasks to finish within a bounded time window.
4. Cancel or stop remaining tasks per policy and deadline.
5. Close application-owned resources in dependency order: streams, clients, schedulers, connection pools, and native handles.
6. Record cleanup errors, shutdown duration, and any unreleased resources.

Exact ordering depends on architecture. For example, schedulers may need to stop before connection pools so no new queries are issued while the pool is closing. An HTTP client needs in-flight requests to finish before the connection manager is closed. The goal is blocking new work first, finishing active work, and only then closing the resources they depend on.

Shutdown has a deadline, so every step needs an appropriate timeout. Never block a shutdown thread indefinitely waiting on an unfinishable task. If the deadline expires, log sufficient context and let the runtime/orchestrator apply its process-termination policy.

## 11. Observability to Detect Retained Off-Heap Resources

Heap usage does not represent total process memory or resources. Monitor these groups concurrently:

| Group | Suggested Metrics | Investigation Trigger |
|---|---|---|
| Heap | Heap used/committed, live set after GC, allocation rate | Heap leak or allocation pressure |
| Direct buffers | Direct buffer count and memory used, direct memory limit if set | Native buffers growing while heap stays flat |
| Native memory | RSS, NMT by category, application-managed native handle count | Native allocations rising or failing to drop after workload |
| Container | Memory working set, memory limit, OOM events | Total memory exceeding container limit while heap stays below `-Xmx` |
| File descriptors | Open descriptor count, file/socket open errors | Descriptors climbing steadily across load cycles |
| Sockets | Open connections, TCP states, connection age and timeouts | Unclosed sockets or long-held connections |
| JDBC pool | Active/idle/pending counts, acquire latency, connection hold duration | Connection leak or pool exhaustion |
| Threads | Thread count, thread states, executor queue, and task age | Threads not stopping or background tasks holding resources |

On the JVM, Java Flight Recorder can assist in investigating allocations, I/O, and thread activity. Native Memory Tracking (NMT) helps analyze certain JVM-tracked native memory categories when enabled appropriately. NMT does not necessarily cover every allocation made by external native libraries outside the JVM. Always cross-check against RSS, container metrics, and library/pool-specific metrics.

A helpful signal is resource usage after a workload ends. If heap returns to baseline while direct memory, descriptors, or active connections do not drop, investigate off-heap resource lifecycles. If counts only climb during load spikes and drop slowly, measure cleanup latency and peak capacity to determine whether headroom is sufficient.

## 12. Investigation Example: Normal Heap Yet Out of File Descriptors

A service reads many files in a batch. Each file is opened with `Files.newInputStream()`, yet the code does not use try-with-resources. After several batches, the file descriptor count climbs and the application starts failing when opening new files. Heap usage still fluctuates within normal bounds.

Investigation steps:

1. Correlate file-open failure timestamps with open descriptor counts.
2. Inspect stream-opening paths and exception/return branches to locate missing `close()` calls.
3. Identify the component owning the stream; avoid having multiple layers close or no layer close.
4. Switch to `try-with-resources` so streams close immediately after each file.
5. Re-run the workload and verify descriptor counts return to baseline after each batch.

GC may reclaim unreachable stream wrappers, but provides no deadline for descriptors to be returned. Fixing the lifecycle in code addresses the direct cause and makes descriptor usage predictable.

## 13. Common Mistakes

- **Assuming an unreachable object immediately closes all resources it represents:** GC does not guarantee off-heap resource cleanup timing.
- **Assigning `null` to a wrapper to release a socket or file:** this only drops a reference; it does not replace `close()`.
- **Calling `System.gc()` in request handling paths:** this is not a cleanup API and can cause pauses.
- **Using finalizers to release native memory:** finalization is non-deterministic and deprecated for removal.
- **Relying solely on Cleaner:** Cleaner is a fallback mechanism; automatic run timing does not fit business deadlines.
- **Monitoring only the heap:** native memory, direct buffers, descriptors, sockets, and connection pools have separate limits.
- **Closing resources borrowed from another component:** distinguish ownership from usage rights.
- **Holding resources when unnecessary:** holding a connection during HTTP calls or holding streams across multiple phases increases occupancy time.
- **Ignoring close errors:** cleanup failures can mask unreleased resources.

## 14. Principles for Choosing a Cleanup Mechanism

| Need | Preferred Mechanism | Role of GC |
|---|---|---|
| Closing files/streams/channels | `AutoCloseable` and `try-with-resources` | Do not use GC as primary mechanism |
| Closing sockets | `close()` with clear ownership and timeouts | Does not guarantee close timing |
| Returning JDBC connections | `Connection.close()` immediately after work finishes | Does not return connections by deadline |
| Releasing JNI/native allocations | Explicit release API, `AutoCloseable` wrapper | Can support fallback if designed explicitly |
| Direct buffers | Limits, reuse, and runtime-appropriate APIs | Internal cleanup may depend on GC, non-deterministic timing |
| Scoped native memory | `Arena`/`MemorySegment` when matching JDK and API | No need to wait on GC to close arena |
| Fallback cleanup when caller forgets close | `Cleaner` with independent, idempotent action | Triggers after referent becomes unreachable, no deadline |

Before selecting an API, determine who owns the resource, when it must be released, how errors are handled, and how to measure whether the resource was returned. A wrapper class should explicitly document whether `close()` is idempotent, thread-safe, and what happens on post-close usage. For critical resources, explicit closing must be the normal path.

## 15. Operational Checklist

- Every file, socket, connection, and native handle has an owner responsible for releasing it.
- Use `try-with-resources` for `AutoCloseable`/`Closeable` within synchronous scopes.
- Return connections to the pool immediately when database work finishes.
- Set timeouts for I/O and dependencies; never hold resources indefinitely while waiting.
- Do not rely on GC, `System.gc()`, or finalization to meet cleanup deadlines.
- If using Cleaner, actions hold no referent, execute safely, and serve strictly as fallback.
- For direct/native memory, monitor off-heap memory and container limits separately.
- When using `Arena`, keep `MemorySegment` within its proper scope and close the arena explicitly.
- Shut down in dependency order, with deadlines, and record cleanup errors.
- Measure descriptors, sockets, active/pending connections, direct memory, RSS, and heap together.

Garbage collection is the foundation of heap memory management, but it does not replace off-heap resource lifecycle management. Using explicit cleanup APIs, clear ownership, and proper telemetry helps applications avoid exhausting file descriptors, sockets, connections, and native memory even while the heap still has capacity.
