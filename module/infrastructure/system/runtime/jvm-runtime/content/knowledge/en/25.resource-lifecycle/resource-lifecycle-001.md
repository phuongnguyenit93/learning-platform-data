# Distinguishing Memory Reclamation from Closing Files, Sockets, and Connections

Java automatically manages most objects on the heap using the garbage collector (GC), but that does not mean every resource attached to an object will be released at the exact moment the object is no longer used. A `FileInputStream` object can become unreachable on the heap while the operating system file descriptor remains open. An object representing a socket can no longer be referenced by the application while the kernel socket still consumes resources. A JDBC connection can still hold a transaction, a session, and a slot in a connection pool if it is not returned.

GC solves the lifecycle of Java memory based on reachability. Closing a resource solves the lifecycle of resources outside the JVM according to an explicit protocol. These two activities are related, but they do not replace each other.

This lesson helps you distinguish heap memory from file descriptors, sockets, and database connections; identify who owns a resource; use `AutoCloseable` and try-with-resources; handle exceptions and cancellation; understand connection pooling; and diagnose resource leaks in a Java process.

After this lesson, you will be able to:

- Explain why an unreachable object does not mean a file, socket, or connection has been closed.
- Distinguish a memory leak from a resource leak.
- Manage resources using `try-with-resources` and `AutoCloseable`.
- Determine ownership when passing a stream, socket, or connection across multiple layers.
- Understand the close semantics of stream wrappers, sockets, and JDBC connection pools.
- Design timeouts, cancellation, and shutdown so that resources are released.
- Properly evaluate the limited role of finalization and `Cleaner`.
- Use metrics, thread dumps, JFR, and operating system tools to investigate leaks.

## 1. Two Different Lifecycles

A Java object typically resides on the heap and is reclaimed by GC when it is no longer reachable from GC roots. The resource that the object represents may reside elsewhere:

- A file descriptor or OS handle.
- A socket and kernel buffers.
- A database session or connection.
- Native memory or a handle allocated by a native library.
- A file lock, pipe, process handle, or device.

~~~mermaid
flowchart TD
    A["Java reference"] --> B["Java object on heap"]
    B --> C["GC manages reachability"]
    B --> D["Resource outside the JVM"]
    C --> E["Object may be reclaimed"]
    D --> F["Must close/release per protocol"]
    E -. "does not guarantee timing" .-> F
~~~

GC may reclaim the object without guaranteeing the timing or the action of closing the external resource. The application must proactively terminate the resource when work is complete.

### 1.1. Object Lifecycle

An object may go through:

1. Allocation on the heap.
2. Being kept reachable by one or more references.
3. Becoming no longer reachable from GC roots.
4. Becoming eligible for GC reclamation in an appropriate cycle.

Being "eligible" does not mean GC will run immediately. The JVM decides when collection happens based on heap pressure, the collector, and runtime state.

### 1.2. External Resource Lifecycle

A resource typically has its own lifecycle:

1. Acquire/open.
2. Use.
3. Flush/commit/shutdown if required by the protocol.
4. Close/release.
5. Confirm or handle errors on close.

The resource needs to be closed at the point where the application knows the work is done, rather than waiting for GC to notice that the wrapper object is no longer referenced.

## 2. What Does GC Manage and What Does It Not Manage?

GC manages object memory in the Java heap. It tracks reachability, moves objects depending on the collector, and reclaims reusable memory regions.

GC is not a general-purpose lifecycle manager for:

- OS file descriptors.
- Open sockets in the kernel.
- Connections occupying a slot in a pool.
- Uncommitted/unrolled-back transactions.
- Native handles allocated by a library.
- File locks or device resources.

A Java object may merely be a wrapper holding a handle to an external resource. When the wrapper is no longer reachable, the external handle may continue to exist until an appropriate release action occurs.

### 2.1. File Descriptor Leak Example

~~~java
import java.io.FileInputStream;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

public final class FileHandleLeakDemo {
    private static final List<FileInputStream> OPEN_STREAMS =
            new ArrayList<>();

    public static void main(String[] args) throws IOException {
        for (int i = 0; i < 1_000; i++) {
            // Intentionally omitted close to demonstrate a leak in the lab.
            OPEN_STREAMS.add(new FileInputStream(args[0]));
        }
        System.out.println("open streams=" + OPEN_STREAMS.size());
    }
}
~~~

The streams remain held in the static list, so both the wrapper objects and the file descriptors stay alive. If the number of opens increases, the process can hit the file descriptor limit even though the heap still has plenty of capacity.

In real applications, the bug is often subtler: an exception occurs before close, a return branch forgets to release, or ownership is passed across multiple layers without anyone taking responsibility for closing.

### 2.2. An Unreachable Object Is Not a Reliable Close Signal

If you drop the reference:

~~~java
FileInputStream input = new FileInputStream(path);
input = null;
~~~

the application has lost its explicit reference to the stream, but there is no guarantee that GC will run immediately or that the resource will be closed at a deterministic time. If the OS continues holding the file descriptor, repeated iterations like this can exhaust resources before GC reclaims the wrapper.

Do not use `System.gc()` in place of close. Requesting GC is only a hint to the runtime and provides no lifecycle guarantee for files, sockets, or connections.

## 3. Memory Leaks and Resource Leaks

These two types of leaks can occur separately or at the same time.

| Type | What Is Retained or Exhausted | Common Symptoms |
|---|---|---|
| Memory leak | Objects/arrays remain reachable though no longer needed | Post-GC heap grows, large retained heap, OOM |
| File handle leak | File descriptors/handles are not closed | File open failures, hitting process/OS limits |
| Socket leak | Sockets are not closed or connections do not terminate | Socket count grows, port/FD exhaustion, many idle connections |
| JDBC connection leak | Connections are not returned to the pool | Pool active hits max, pending acquisitions increase |
| Native resource leak | Native memory/handles are not released | RSS grows, native allocation failure, process OOM |

### 3.1. A Resource Leak May Not Be a Memory Leak

An application can hold a small number of wrapper objects while opening thousands of sockets or file handles. A heap histogram does not necessarily show significant heap growth while OS resources are already exhausted.

### 3.2. A Memory Leak Can Extend Resource Lifetime

If a cache or static collection keeps stream or connection wrappers reachable, GC cannot reclaim the wrappers and the resources may also remain open. This is both object retention and a resource leak.

### 3.3. A Heap Dump Alone Is Not Enough to Find Every Resource Leak

A heap dump helps find objects holding references and paths to GC roots. It does not always show complete kernel, file descriptor, or pool state. Heap evidence must be combined with OS/process metrics and connection-pool metrics.

## 4. Ownership: Who Must Close the Resource?

A well-designed resource-management API must have clear ownership rules:

- Which component opens/acquires the resource?
- Which component is responsible for closing/releasing it?
- When passing a resource to another component, is ownership transferred?
- Is the caller allowed to continue using the resource after the method returns?
- Is close idempotent?

### 4.1. A Simple Rule

Normally, the component that acquires the resource is responsible for closing it. If a method receives a stream passed in by the caller, that method should usually not close the stream itself unless the contract explicitly states that it takes ownership.

Example of a method that only reads data without owning the stream:

~~~java
static long countBytes(InputStream input) throws IOException {
    long count = 0;
    byte[] buffer = new byte[8 * 1024];
    int read;
    while ((read = input.read(buffer)) != -1) {
        count += read;
    }
    return count;
}
~~~

The caller opens and closes the stream:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    long size = countBytes(input);
    System.out.println(size);
}
~~~

### 4.2. Ownership Transfer

If a method returns a newly created resource, the contract must make clear that the caller receives ownership:

~~~java
static InputStream openDocument(Path path) throws IOException {
    return Files.newInputStream(path);
}

try (InputStream input = openDocument(path)) {
    process(input);
}
~~~

The `openDocument` method opens the resource and transfers management responsibility to the caller. The caller must close the stream.

### 4.3. Borrowed Resource

A borrowed resource is a resource passed to a method for temporary use where the method does not own or close it:

~~~java
static void writeHeader(OutputStream output) throws IOException {
    output.write("HEADER\n".getBytes(java.nio.charset.StandardCharsets.UTF_8));
    output.flush();
    // Do not close because the caller still owns output.
}
~~~

Note: flush also has semantics and cost; only flush when the contract requires data to be pushed down to the underlying layer immediately. Not every helper method needs to flush.

## 5. AutoCloseable and Closeable

`AutoCloseable` is the interface for closeable resources:

~~~java
public interface AutoCloseable {
    void close() throws Exception;
}
~~~

`Closeable` extends `AutoCloseable` and declares `close()` with `IOException`. Many Java I/O APIs implement `Closeable`; JDBC `Connection`, `Statement`, and `ResultSet` implement `AutoCloseable`.

### 5.1. Close Contract

A good implementation should define:

- Which resources does close release?
- Can close be called multiple times?
- After close, which methods are no longer valid?
- If close fails, what is the state of the object?
- Can close block?

Idempotent close means repeated calls to close do not cause dangerous side effects or release the wrong resource. Not all APIs guarantee the exact same behavior; read the contract for each resource type.

### 5.2. Creating a Custom Resource Wrapper

Example of a wrapper with an explicit lifecycle:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

final class IndexedFile implements AutoCloseable {
    private final FileChannel channel;

    IndexedFile(Path path) throws IOException {
        this.channel = FileChannel.open(
                path, StandardOpenOption.READ);
    }

    long size() throws IOException {
        return channel.size();
    }

    @Override
    public void close() throws IOException {
        channel.close();
    }
}
~~~

Caller usage:

~~~java
try (IndexedFile file = new IndexedFile(path)) {
    System.out.println(file.size());
}
~~~

Implementing `AutoCloseable` allows callers to use try-with-resources and makes ownership explicit.

## 6. Try-with-resources

Try-with-resources automatically calls `close()` on resources declared in the header when exiting the block, even if the block terminates via an exception or a return.

~~~java
try (InputStream input = Files.newInputStream(path)) {
    process(input);
}
~~~

This is the preferred approach when using resources that implement `AutoCloseable`.

### 6.1. Multiple Resources

~~~java
try (
    InputStream input = Files.newInputStream(source);
    OutputStream output = Files.newOutputStream(target)
) {
    input.transferTo(output);
}
~~~

Resources are closed in the reverse order of their declaration: `output` is closed first, then `input`. This typically matches interdependent wrappers/resources.

### 6.2. Exceptions in the Body and in Close

Suppose `process(input)` throws an exception, and then `input.close()` also throws an exception. Try-with-resources preserves the exception thrown in the body as the primary exception; the exception from close is attached to the list of suppressed exceptions.

You can inspect them:

~~~java
try {
    processFile(path);
} catch (IOException e) {
    System.err.println("primary: " + e);
    for (Throwable suppressed : e.getSuppressed()) {
        System.err.println("close failure: " + suppressed);
    }
}
~~~

Do not ignore suppressed exceptions when investigating I/O failures. They can explain why a resource failed to close or why external state is not as expected.

### 6.3. Do Not Write Sloppy Manual finally Blocks

Error-prone pattern:

~~~java
InputStream input = null;
try {
    input = Files.newInputStream(path);
    process(input);
} finally {
    input.close(); // Can NPE; close failure can mask the primary error.
}
~~~

Try-with-resources handles acquisition failures, close ordering, and suppressed exceptions more safely.

### 6.4. Using Existing Resource Variables

Java allows using final or effectively final variables in the resource specification:

~~~java
InputStream input = Files.newInputStream(path);
try (input) {
    process(input);
}
~~~

After the block ends, the stream is closed. The caller should not continue using that variable.

## 7. Closing Files and Stream Wrappers

Many streams are wrapped across multiple layers:

~~~java
try (
    InputStream file = Files.newInputStream(path);
    BufferedInputStream buffered = new BufferedInputStream(file);
    DataInputStream data = new DataInputStream(buffered)
) {
    readRecords(data);
}
~~~

Standard I/O wrappers typically propagate close down to the underlying stream. When closing the outermost wrapper, the wrapped streams are closed according to the wrapper's contract.

### 7.1. Only Own the Underlying Resource Once

A clearer example is declaring the outermost wrapper as the primary resource:

~~~java
try (DataInputStream data = new DataInputStream(
        new BufferedInputStream(Files.newInputStream(path)))) {
    readRecords(data);
}
~~~

Closing `data` closes the underlying wrappers via close propagation.

### 7.2. Flush Is Different from Close

- `flush()` pushes buffered data down to the lower layer according to the stream's semantics.
- `close()` ends usage of the resource and usually flushes before releasing if required by the contract.

Do not use flush instead of close. A flushed output stream can still hold an open file descriptor or socket.

### 7.3. Do Not Close Streams Owned by the Caller

If a helper receives an `OutputStream` from a caller, closing the stream inside the helper can prevent the caller from writing further. Define ownership through the API contract.

If you need a wrapper without letting the wrapper close the underlying stream, you can use a wrapper with explicit close-shield semantics. Do not invent this behavior silently if callers do not understand the contract.

## 8. Socket Lifecycle

A socket represents a network connection endpoint. A socket typically consumes:

- A file descriptor or handle.
- Kernel send/receive buffers.
- TCP state and port.
- Connection state on the peer.
- Possibly TLS/native buffers in the client stack.

Ending an object reference does not mean the TCP connection has been closed. You must call close according to the socket's lifecycle.

### 8.1. Using Socket with Try-with-resources

~~~java
import java.io.*;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

static String request(String host, int port, String message)
        throws IOException {
    try (Socket socket = new Socket(host, port)) {
        socket.setSoTimeout(2_000);
        OutputStream output = socket.getOutputStream();
        InputStream input = socket.getInputStream();

        output.write((message + "\n").getBytes(StandardCharsets.UTF_8));
        output.flush();

        ByteArrayOutputStream response = new ByteArrayOutputStream();
        byte[] buffer = new byte[1024];
        int count = input.read(buffer);
        if (count > 0) {
            response.write(buffer, 0, count);
        }
        return response.toString(StandardCharsets.UTF_8);
    }
}
~~~

When the block ends, the socket is closed. Streams obtained from the socket are tied to the socket's lifecycle; there is no need to treat them as independent sockets.

### 8.2. Input/Output Shutdown and Close

- `shutdownOutput()` signals that no more data will be sent in the output direction; TCP can send a FIN after the written data.
- `shutdownInput()` stops receiving data from the input direction according to Socket API semantics.
- `close()` closes the socket and releases socket resources.

Half-close is useful in protocols that need to signal the end of a request while still reading the response. It does not replace the final close.

### 8.3. Timeouts Do Not Automatically Close Every Resource

`setSoTimeout()` sets a timeout for certain socket read operations. It is not an overall deadline for the entire request and does not automatically ensure a connection is returned to a pool if the code does not close it.

Design timeouts at each boundary:

- Connect timeout.
- Read timeout.
- Write timeout if supported by the client.
- Overall request deadline.
- Timeout for acquiring a connection from the pool.

On timeout or exception, you must still close the socket or return the connection to the pool.

### 8.4. SocketChannel and Selectable I/O

With NIO, `SocketChannel` also implements `Channel`/`Closeable` and needs to be closed. Non-blocking I/O does not mean resources release themselves; channels, selectors, and keys also have their own lifecycles.

~~~java
try (var channel = java.nio.channels.SocketChannel.open()) {
    channel.connect(new java.net.InetSocketAddress(host, port));
    // Perform I/O according to mode/blocking configuration.
}
~~~

If using a `Selector`, close the selector and channels according to the ownership contract. Do not keep keys or channels registered indefinitely after the connection ends.

## 9. JDBC Connections and Connection Pools

JDBC `Connection`, `Statement`, and `ResultSet` can all be used with try-with-resources.

~~~java
String sql = "select id, name from customer where id = ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {

    statement.setLong(1, customerId);
    try (ResultSet result = statement.executeQuery()) {
        if (result.next()) {
            return result.getString("name");
        }
    }
}
~~~

When the block ends:

1. `ResultSet` is closed.
2. `PreparedStatement` is closed.
3. `Connection` is closed according to the JDBC API contract.

### 9.1. What Does close() on a Pooled Connection Mean?

If the `DataSource` uses a connection pool, the `Connection` object the application receives is usually a proxy or wrapper. Calling `close()` typically returns the physical connection to the pool for reuse, rather than immediately closing the physical TCP connection.

This is still a mandatory release action. If close is not called, the pool continues treating the connection as borrowed, and other requests can block waiting even while the database is healthy.

### 9.2. A Connection Pool Does Not Exempt Ownership

The application must:

- Acquire a connection from the `DataSource`.
- Use it within an appropriate transaction.
- Commit or roll back per contract.
- Close the connection to return it to the pool.
- Not use the connection after close.

The pool is responsible for managing physical connections; the application is responsible for returning borrowed connections.

### 9.3. Transaction Lifecycle

Closing a connection should not be used in place of an explicit commit/rollback decision. With manual transactions:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        updateAccount(connection);
        insertAuditRecord(connection);
        connection.commit();
    } catch (Exception e) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            e.addSuppressed(rollbackFailure);
        }
        throw e;
    }
}
~~~

This example illustrates transaction boundaries; production code needs appropriate exception types and API signatures. If commit fails, the transaction state may be ambiguous to the caller; handle it according to database/driver semantics.

### 9.4. Do Not Hold Connections During Long Processing

Do not acquire a connection and hold it while:

- Waiting for user input.
- Calling a slow remote API unrelated to the transaction.
- Serializing large payloads.
- Sleeping or retrying without bounds.
- Enqueuing a task for later processing.

Holding connections for a long time reduces pool capacity. Acquire the connection close to when it is needed, keep transactions short, and release early.

## 10. Resource Pools, Borrowed Objects, and Physical Resources

A pool manages physical resources while handing the application a handle or lease. This can be depicted as:

~~~mermaid
flowchart TD
    A["Application"] --> B["Borrow connection"]
    B --> C["Pool proxy / lease"]
    C --> D["Physical connection"]
    D --> E["Database session"]
    A --> F["close()"]
    F --> G["Return lease to pool"]
    G --> C
~~~

In a pool, `close()` on a borrowed handle usually returns the lease to the pool. Only when the application shuts down or the pool decides to retire a connection is the physical connection closed.

### 10.1. Do Not Keep a Borrowed Resource After Returning It to the Pool

After calling close, do not pass the connection proxy to another thread or continue using it. The pool may assign that physical connection to another request. Using a stale handle can cause data corruption or transaction cross-talk.

### 10.2. Pool Sizing

A pool that is too small creates queuing and waiting; a pool that is too large can overload the database. Choose the size based on DB capacity, transaction duration, workload, and the number of application instances.

Virtual threads do not increase database capacity. Thousands of virtual threads waiting on a small pool still create pending acquisitions and keep request contexts on the heap.

## 11. Cancellation, Timeouts, and Shutdown

A resource must be released even when a task terminates abnormally.

### 11.1. Exception Path

Try-with-resources handles closing when the body throws an exception. This is why you should never close resources only on the happy path.

### 11.2. Interruption

When a thread is interrupted while waiting:

- Stop the work if the contract allows.
- Restore the interrupt status if catching `InterruptedException` without propagating it.
- Close or return owned resources.
- Do not swallow the interrupt and continue waiting indefinitely.

~~~java
try (Socket socket = new Socket(host, port)) {
    performRequest(socket);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    // try-with-resources still closes the socket before exiting the block.
}
~~~

This illustrates the concept; the `Socket` API does not throw `InterruptedException` for every operation. Cancellation behavior depends on the API/client in use.

### 11.3. Ordered Shutdown

When an application shuts down:

1. Stop accepting new requests/tasks.
2. Give running tasks a window to finish.
3. Cancel or interrupt tasks past the deadline.
4. Close pools/executors and application-owned resources.
5. Close clients, connection pools, and shared resources.
6. Terminate the process.

If you close the database pool before running requests finish, requests can fail when they need a connection. If you wait for tasks indefinitely, shutdown can hang. You need a deadline and an explicit lifecycle order.

### 11.4. Shutdown Hooks Do Not Replace Ownership

A shutdown hook can close shared resources during a normal JVM shutdown, but it is not guaranteed to run if the process is forcefully killed, the host loses power, or the JVM crashes. Resources must be closed in normal control flow; hooks are only an additional layer of protection for application-wide lifecycles.

## 12. Cleaner and Finalization

Finalization and `Cleaner` are often misunderstood as automatic resource-closing mechanisms.

### 12.1. Finalization

Java finalization was deprecated for removal in JDK 18 under JEP 421. Finalizers have non-deterministic execution timing, can slow down GC, and cause complex security/lifecycle issues. Do not use `finalize()` to close files, sockets, or connections.

### 12.2. Cleaner

`java.lang.ref.Cleaner` allows registering a cleanup action to run when an object becomes eligible for cleanup. This is a best-effort/fallback mechanism, not a replacement for explicit close:

- Cleanup timing is non-deterministic.
- The cleaner action may run late.
- The process may terminate before the action runs.
- The cleanup action must not hold a strong reference to the object being cleaned.
- The action must be simple, safe, and not depend on state of an already-reclaimed object.

`Cleaner` can act as a safety net for native resource wrappers, but callers must still call close explicitly.

### 12.3. Comparing Cleaner with Try-with-resources

| Mechanism | Timing | Purpose |
|---|---|---|
| try-with-resources | When control flow exits the block | Deterministic resource closing |
| Explicit `close()` | When the caller decides | Ending resource lifecycle |
| `Cleaner` | When the runtime runs the cleanup action | Fallback if explicit cleanup was missed |
| GC | When the collector decides | Reclaiming heap memory of unreachable objects |

Do not write code assuming `Cleaner` runs immediately after a variable goes out of scope.

## 13. Direct Memory and Native Resources

Some Java objects manage native resources or direct memory. For example, `ByteBuffer.allocateDirect()` creates a buffer that can use native memory for I/O.

A direct buffer still has a Java object on the heap, while its data storage can live off-heap. Dropping the reference does not mean the native memory is released immediately; reclamation depends on the runtime's implementation and cleanup mechanism.

### 13.1. Why Can Heap Usage Be Low While Process Memory Is High?

A process can consume:

- Java heap.
- Metaspace / class metadata.
- Thread stacks.
- Direct buffers.
- JIT code cache.
- JNI / native allocations.
- Native library memory.
- Socket / file / kernel accounting.

Therefore, low heap usage does not prove the process still has ample memory or native resources.

### 13.2. Monitoring Direct Buffers

You can observe buffer pools via:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.printf(
            "%s count=%d used=%d capacity=%d%n",
            pool.getName(),
            pool.getCount(),
            pool.getMemoryUsed(),
            pool.getTotalCapacity());
}
~~~

These are metrics from the JVM's `BufferPoolMXBean`. They do not replace full native memory accounting.

## 14. Diagnosing File Descriptor and Socket Leaks

When a process opens too many files or sockets:

- Opening new files or sockets can fail.
- Requests creating new connections time out or throw `IOException`.
- Handle count grows over time while heap may remain stable.
- Sockets in the `CLOSE_WAIT` state can suggest the application has not closed the socket after the peer closed.
- A pool or queue may be holding connections longer than expected.

### 14.1. Linux

Check the file descriptor limit:

~~~bash
ulimit -n
~~~

View the process descriptors:

~~~bash
ls -l /proc/<pid>/fd
~~~

Count them:

~~~bash
find /proc/<pid>/fd -maxdepth 1 -type l | wc -l
~~~

Using `lsof`:

~~~bash
lsof -p <pid>
lsof -p <pid> -a -i
~~~

View socket states:

~~~bash
ss -tanp
~~~

Commands and permissions depend on the distro and container. Inside a container, process namespaces and host visibility can produce different results.

### 14.2. Windows

You can use:

- Process Explorer to inspect process handles.
- Resource Monitor to view network connections.
- TCPView to observe TCP endpoints and states.
- Performance Monitor for process handle counts.

Tool names and permissions depend on the Windows version and environment.

### 14.3. Comparing Over Time

A single snapshot only shows the current count. Capture snapshots over time and correlate them with:

- Request rate.
- Connection pool active/idle/pending counts.
- Error rate and timeouts.
- Thread count.
- GC/heap metrics.
- Deployments or traffic bursts.

If handle count climbs steadily after each request batch without dropping after load subsides, that is a sign to investigate ownership and close paths.

## 15. Diagnosing JDBC Connection Leaks

Common symptoms:

- Active connections hit maximum pool size.
- Idle connections drop to 0.
- Pending borrowers increase.
- Connection acquisition timeouts.
- Database sessions live longer than expected for the request/transaction.

### 15.1. Pool Metrics

Monitor:

- Active/borrowed connections.
- Idle/available connections.
- Pending/waiting threads.
- Acquire latency.
- Usage duration.
- Timeouts/rejections.
- Leak detection warnings if supported by the pool.

Metric names depend on the pool implementation. Read the documentation for HikariCP, the application server pool, or whichever pool is in use.

### 15.2. Leak Detection Threshold

Some pools support a leak detection threshold to warn when a connection is borrowed for too long. This is a suspicion-detection tool, not a mechanism to safely auto-close connections. A valid long-running transaction that exceeds the threshold can also trigger warnings.

Investigate the stack trace at borrow time and the close code path. Do not raise the threshold just to make warnings disappear.

### 15.3. Transaction and Connection Lifetime

A connection should generally be held within a short transaction. If a transaction wraps network calls or waits for user input, pool capacity is held unnecessarily. Measure transaction duration and connection usage time separately.

## 16. Using JFR and JVM Diagnostics

JFR can provide a timeline for file/socket I/O, thread activity, allocation, and GC depending on the event set and JDK.

Capture a recording:

~~~bash
jcmd <pid> JFR.start name=resource-lifecycle settings=profile duration=3m filename=resource-lifecycle.jfr
~~~

Or:

~~~bash
jcmd <pid> JFR.start name=resource-lifecycle settings=profile
jcmd <pid> JFR.check
jcmd <pid> JFR.dump name=resource-lifecycle filename=resource-lifecycle-snapshot.jfr
jcmd <pid> JFR.stop name=resource-lifecycle
~~~

Check supported commands:

~~~bash
jcmd <pid> JFR.help
jcmd <pid> help JFR.start
~~~

### 16.1. Events to Inspect

Depending on the JDK and recording settings, look for related events:

- File read/write.
- Socket read/write.
- Thread park/sleep/monitor wait.
- Allocation and GC.
- Thread start/end.
- Exceptions and execution samples.

JFR events do not necessarily record every close operation or every resource handle. The absence of a close event does not prove a resource was not closed. Use JFR to inspect I/O duration and blocking; use pool and OS metrics to confirm resource counts.

### 16.2. Thread Dumps

Thread dumps are useful for identifying:

- Threads blocked in file/socket I/O.
- Threads waiting on a connection pool or future.
- Threads holding a monitor while performing I/O.
- Workers stuck on resource acquisition.

Correlate stack traces with pool metrics. A thread in `WAITING` does not by itself prove a leak; it may simply be a worker normally waiting for work.

### 16.3. Heap Dumps

Heap dumps help locate:

- Stream/socket wrappers that remain reachable.
- Connection proxies retained by static collections or `ThreadLocal`.
- Queues holding tasks and request contexts.
- Object graphs preventing resource owners from being reclaimed.

A heap dump does not replace `lsof`, Process Explorer, or pool metrics because OS resources are not necessarily fully represented on the heap.

## 17. Lab — Creating and Fixing a File Handle Leak

This experiment opens a file multiple times and retains the streams in a collection. Run it only in a lab directory with a small file.

### 17.1. Creating an Intentional Leak

~~~java
import java.io.FileInputStream;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

public final class ResourceLeakLab {
    private static final List<FileInputStream> OPEN =
            new ArrayList<>();

    public static void main(String[] args) throws Exception {
        String path = args[0];
        int count = Integer.parseInt(args[1]);

        for (int i = 0; i < count; i++) {
            OPEN.add(new FileInputStream(path));
            if (i % 100 == 0) {
                System.out.println("opened=" + OPEN.size());
            }
        }

        System.out.println("done; press Ctrl+C to stop");
        Thread.sleep(300_000);
    }
}
~~~

Compile and run:

~~~bash
javac ResourceLeakLab.java
java ResourceLeakLab ./sample.txt 1000
~~~

In another terminal, monitor the descriptor/handle count of the process. On Linux, use `/proc/<pid>/fd` or `lsof`; on Windows, use Process Explorer.

### 17.2. Fixing with Try-with-resources

~~~java
for (int i = 0; i < count; i++) {
    try (FileInputStream input = new FileInputStream(path)) {
        input.read();
    }
}
~~~

This version closes the stream after each iteration. The handle count does not grow linearly with the number of iterations because each file descriptor is released after reading completes.

### 17.3. Testing the Exception Path

Place an exception after opening the stream:

~~~java
try (FileInputStream input = new FileInputStream(path)) {
    throw new IOException("simulated failure");
}
~~~

Even though the body throws an exception, try-with-resources still calls close. Try catching the exception and checking the handle count after many iterations.

## 18. Lab — Simulating Connection Pool Exhaustion

You can simulate a connection limit using a semaphore:

~~~java
import java.util.concurrent.*;

public final class PoolCapacityLab {
    private static final Semaphore CONNECTIONS = new Semaphore(3);

    static void handle(int id) {
        boolean acquired = false;
        try {
            acquired = CONNECTIONS.tryAcquire(
                    500, TimeUnit.MILLISECONDS);
            if (!acquired) {
                System.out.println(id + " timed out waiting");
                return;
            }

            System.out.println(id + " acquired connection");
            Thread.sleep(2_000);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } finally {
            if (acquired) {
                CONNECTIONS.release();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            for (int i = 0; i < 10; i++) {
                final int id = i;
                executor.submit(() -> handle(id));
            }
        }
    }
}
~~~

At most three tasks can hold a permit concurrently. Other tasks wait with a timeout. This is a simplified model of pool exhaustion, not a full connection pool implementation.

Observe:

- Number of submitted tasks.
- Number of tasks currently holding a permit.
- Number of pending tasks.
- Timeouts while waiting.
- Duration permits are held.

If you omit `finally` or release only on the happy path, an exception can cause permits to be lost and capacity to shrink over time. This simulates a resource leak at the semaphore layer.

## 19. Common Design Mistakes

- Waiting for GC to close files or sockets.
- Opening a resource before a branch that can return or throw without using try-with-resources.
- Closing a stream owned by the caller.
- Forgetting to close the outermost wrapper or misunderstanding close propagation.
- Calling flush and assuming the file or socket is closed.
- Holding a JDBC connection while calling a remote API.
- Failing to roll back a transaction when an operation fails.
- Using `Cleaner` as the primary lifecycle mechanism.
- Swallowing exceptions from close without recording them.
- Using a shutdown hook instead of closing in normal control flow.
- Not setting timeouts for resource acquisition and I/O.
- Not releasing a semaphore permit in `finally`.
- Creating unbounded virtual threads while a dependency pool is very small.
- Looking only at heap dumps without checking OS handles and pool metrics.

## 20. Resource Management Checklist

### When Designing APIs

- [ ] Ownership of each resource is clearly documented.
- [ ] Methods receiving a borrowed resource do not arbitrarily close it.
- [ ] Methods returning a new resource explicitly state that the caller receives ownership.
- [ ] Resource wrappers implement `AutoCloseable` where appropriate.
- [ ] Close contract, idempotency, and post-close behavior are defined.
- [ ] Shared resources have clear lifecycle and shutdown owners.

### When Writing Code

- [ ] Use try-with-resources for files, sockets, JDBC, and channels.
- [ ] Close on both exception paths and early returns.
- [ ] Avoid holding locks while waiting for I/O or connections unless necessary.
- [ ] Flush only when the protocol requires it, and still close afterward.
- [ ] Commit or roll back transactions intentionally.
- [ ] Return pool leases/permits in `finally`.
- [ ] Configure timeouts/deadlines and cancellation behavior.
- [ ] Do not rely on `finalize` or `Cleaner` to close primary resources.

### When Operating in Production

- [ ] Monitor process file descriptor / handle counts.
- [ ] Monitor socket states and connection counts.
- [ ] Monitor connection pool active/idle/pending metrics.
- [ ] Monitor acquire latency, timeouts, and usage duration.
- [ ] Correlate metrics with thread dumps / JFR / heap dumps when needed.
- [ ] Check native memory and RSS if heap usage does not explain memory growth.
- [ ] Verify for leaks across multiple load cycles and after traffic subsides.

## 21. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| When an object becomes unreachable, the file closes immediately | GC does not guarantee the timing of closing external resources |
| `System.gc()` is a way to release file descriptors | `System.gc()` is only a GC request/hint and does not replace explicit close |
| Free heap means the process still has resources | File descriptors, sockets, native memory, and pool capacity have separate limits |
| `close()` on a pooled JDBC connection always closes TCP | It usually returns the borrowed connection to the pool |
| `flush()` is equivalent to `close()` | Flush pushes buffered data; close ends the lifecycle |
| A method receiving an `InputStream` must always close it | Depends on the ownership contract; borrowed streams are usually closed by the caller |
| `Cleaner` runs immediately when a variable leaves scope | `Cleaner` is best-effort and its timing is non-deterministic |
| Finalizers are a safe fallback | Finalization is deprecated for removal and unsuitable as a primary lifecycle mechanism |
| No deadlock in a thread dump means no resource leak | Resource leaks can happen without any deadlock |
| A heap dump is enough to find socket/file leaks | You also need OS handle/socket and pool metrics |
| Virtual threads eliminate connection limits | Dependency capacity still requires pools, semaphores, and admission control |
| Closing the connection pool is enough for every borrowed connection | The application must still close each borrowed lease |

## Key Takeaways

The garbage collector manages reachability and object memory on the Java heap. File descriptors, sockets, JDBC connections, native memory, and external resources have their own lifecycles; they must be closed or released when work finishes. An unreachable object does not mean the resource is closed, and `System.gc()` is not a resource-closing API.

Establish clear ownership: whoever acquires a resource is usually responsible for closing it; methods receiving borrowed resources should not close them arbitrarily; methods returning new resources must state that the caller receives ownership. Use `AutoCloseable` and try-with-resources to close on both returns and exceptions, and understand close ordering and suppressed exceptions. With JDBC pools, close typically returns the lease to the pool; transactions still require explicit commit or rollback.

Timeouts, cancellation, and shutdown must release resources on all execution paths. `Cleaner` is only a best-effort fallback; finalization is deprecated for removal. When investigating, combine heap evidence with OS file handles/socket states, connection-pool metrics, thread dumps, and JFR. A healthy system controls heap, native/OS resources, and dependency capacity simultaneously.
