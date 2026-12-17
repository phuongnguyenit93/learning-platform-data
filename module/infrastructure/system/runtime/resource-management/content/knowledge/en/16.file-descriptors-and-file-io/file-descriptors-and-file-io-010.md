# Recognizing "Too Many Open Files" Errors and Tracing Descriptor Holders

The **too many open files** error occurs when a process cannot open another file, socket, pipe, or other resource requiring a file descriptor. In Java, the error can occur when opening a file, creating a socket, accepting a new connection, or initializing a component that uses operating system resources. The heap may still have plenty of free memory; the root cause lies in the process's descriptor limit or the system-wide file handle limit.

Some long-lived descriptors are completely legitimate: server listeners, connection pools, log files, selectors, or file caches. What needs investigation are descriptors growing unexpectedly, failing to close after work completes, or being held by a lifecycle that no longer has an owner. To pinpoint the source, compare descriptor counts over time, classify them by file/socket/pipe, and trace back where they are opened without being closed.

This lesson explains what descriptors are, distinguishes `EMFILE` from `ENFILE`, monitors process limits, inspects `/proc` and `lsof`, identifies common leak sources in Java, and designs lifecycles and alerts to prevent descriptor exhaustion in production.

## Learning Objectives

After this lesson, learners can:

- Explain file descriptors and the types of resources they represent.
- Distinguish a process's `RLIMIT_NOFILE` limit from the system-wide file handle limit.
- Identify `EMFILE` and `ENFILE` from "too many open files" errors.
- Monitor open descriptor counts and limit utilization ratios using JVM metrics.
- Classify descriptors using `/proc/<PID>/fd`, `lsof`, and `ss`.
- Trace open/close descriptor sources via syscall tracing when needed.
- Recognize leaks from streams, channels, sockets, selectors, watchers, process pipes, and drivers.
- Use try-with-resources and clear ownership to guarantee close on every path.
- Distinguish legitimate pool connection retention from descriptor leaks.
- Design baselines, alerts, backpressure, and incident response workflows.

## 1. What Is a File Descriptor?

On Unix/Linux, a file descriptor (FD) is a small integer that a process uses to reference an open resource. A descriptor typically represents:

- Regular files.
- TCP/UDP sockets.
- Pipes or FIFOs.
- Terminals and standard input/output/error.
- Event descriptors such as `epoll`, `eventfd`, `timerfd`.
- `inotify` descriptors or other kernel resources.

A descriptor is an entry in the process's descriptor table. The entry references an open file description or corresponding kernel object. Multiple descriptors can reference the same open file description, for example after `dup()` or through certain forms of process inheritance.

Example on Linux:

~~~bash
ls -l /proc/<PID>/fd
~~~

A process may display links such as:

~~~text
0 -> /dev/null
1 -> /var/log/application.log
2 -> /var/log/application-error.log
3 -> /app/config/application.yml
4 -> socket:[1843921]
5 -> pipe:[1844010]
6 -> anon_inode:[eventpoll]
~~~

Numbers 0, 1, and 2 are typically standard input, standard output, and standard error. The remaining numbers can be files, sockets, pipes, or internal descriptors created by the runtime/libraries.

The term "open files" in OS limits has a broader meaning than regular files. A server can run out of descriptors from opening too many sockets even when it has very few data files open.

### A Descriptor Number Is Not a Long-Term Identity

The kernel can reuse an FD number after the old descriptor is closed. For example, if FD 17 is closed, the next open may receive 17 again. Therefore, never use the FD number alone to conclude two snapshots refer to the same resource.

When comparing, also inspect the path, socket inode, resource type, process, and timestamp. A `/proc/<PID>/fd` snapshot reflects only a single instant; descriptors can change while the command runs.

## 2. Distinguishing EMFILE and ENFILE

Two errors are often lumped together as "too many open files", yet their limit scopes differ.

| Error | Meaning | Scope to Check |
|---|---|---|
| `EMFILE` | Process has reached its allowed open descriptor limit | Process `RLIMIT_NOFILE` |
| `ENFILE` | System has exhausted the global file handle limit | Kernel file handle usage and `fs.file-max` |

### EMFILE: Process Hits RLIMIT_NOFILE

On Linux, each process has a soft limit and a hard limit for file descriptors:

- **Soft limit:** the limit currently enforced on the process.
- **Hard limit:** the maximum level to which the process can raise its soft limit if permissions allow.

Shell commands:

~~~bash
ulimit -Sn
ulimit -Hn
~~~

`ulimit -n` usually displays the soft limit. A running Java process inherits limits from its startup environment; changing `ulimit` in another shell does not automatically alter the limit of a running process.

This limit applies at the process level; threads within the same JVM share the process descriptor table. Creating more Java threads does not create a separate FD table per thread.

Check the JVM's actual limits:

~~~bash
cat /proc/<PID>/limits
~~~

Look for the `Max open files` line. This is more direct evidence than looking only at shell configuration.

In Java, the error may appear as `IOException`/`FileSystemException` when opening a file or `SocketException` when creating/accepting a socket. The text message typically includes `Too many open files`; if distinguishing `EMFILE`/`ENFILE` is necessary, correlate with syscalls or `errno` in OS logs.

### ENFILE: System-Wide Limit

Linux enforces a kernel-level file handle limit. Inspect with:

~~~bash
cat /proc/sys/fs/file-max
cat /proc/sys/fs/file-nr
~~~

`file-max` is the system-wide file handle limit. `file-nr` reports current allocation counts and limits per kernel. Display structure can vary by kernel version; consult OS documentation to interpret columns.

When many processes open large numbers of files/sockets simultaneously, the system can hit the global limit even if no single process has reached `RLIMIT_NOFILE`.

### Do Not Infer from Heap

`OutOfMemoryError: Java heap space` is a Java heap allocation failure. `OutOfMemoryError: unable to create native thread` typically relates to thread/native resources. `Too many open files` relates to descriptors. They can appear together when a system is overloaded, but you must check the right limit rather than just increasing `-Xmx`.

## 3. Descriptors Are Bound to Resource Lifecycles

A descriptor is typically created when an application opens a resource and released when the resource is closed. Example:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    return input.readAllBytes();
}
~~~

When the block ends normally or via exception, `close()` is called automatically. If not closed, the descriptor can outlive the work that created it.

Java APIs commonly associated with descriptors:

| API/Resource | OS Resource Potentially Held | Required Endpoint |
|---|---|---|
| `Files.newInputStream`, `FileInputStream` | File descriptor | Close stream |
| `Files.newOutputStream`, `FileOutputStream` | File descriptor | Flush if needed, then close |
| `FileChannel` | File descriptor/channel | Close channel |
| `Socket`, `ServerSocket` | Socket descriptor | Close socket/listener |
| `SocketChannel`, `ServerSocketChannel` | Socket descriptor | Close channel |
| `DatagramSocket`, `DatagramChannel` | Socket descriptor | Close socket/channel |
| `Selector` | Native selector/epoll resource | Close selector |
| `WatchService` | Native watch resource | Close watcher |
| `DirectoryStream` | Directory handle | Close stream |
| `ZipFile`, `JarFile` | File handle and native metadata | Close archive |
| Process streams | Pipe/handle to child process | Close stdin/stdout/stderr per ownership |
| JDBC connection | Socket to database or driver resource | Return connection to pool/close per contract |

A reachable Java object does not necessarily correspond to an open descriptor, and vice versa. For example, a connection pool may hold sockets long-term for reuse; that is intentional behavior if the pool is bounded and owned.

### GC Does Not Replace Close

Do not rely on garbage collection to close files/sockets on time. An unreferenced object may only be reclaimed during a future GC cycle; that timing does not satisfy descriptor lifecycle requirements.

`Cleaner`/finalization or library fallback cleanup does not replace explicit ownership and closing. When a resource is no longer needed, close it in the appropriate scope.

## 4. Signs of a Descriptor Leak

A descriptor leak typically exhibits these signs:

- Descriptor count rises with request count or over time.
- Load drops yet descriptors do not return to baseline.
- Each file/socket processing cycle leaves behind another group of descriptors.
- Sockets in `CLOSE_WAIT` state grow and persist.
- `lsof` shows many files matching the same pattern or many sockets to one dependency.
- File-open/accept errors start appearing as descriptor count approaches the soft limit.
- Restarting the process drops descriptors back down, after which they climb again over time.

Some signs do not by themselves prove a leak:

- Descriptor count rises during server warm-up and then stabilizes.
- A connection pool keeps a fixed number of sockets once it reaches maximum size.
- A log appender keeps the active log file open.
- A `Selector` keeps one descriptor for the lifetime of an event loop.
- Many file descriptors are expected given concurrent client counts.
- High TCP `TIME_WAIT` counts after sockets close; TCP `TIME_WAIT` state does not mean the process still holds an FD.

The key is comparing descriptor counts against workload, pool sizes, baseline, and resource lifetimes.

## 5. Common Sources Holding Descriptors in Java

### Unclosed Streams

Leak-prone code:

~~~java
InputStream input = Files.newInputStream(path);
return parse(input);
~~~

If `parse` throws an exception or the caller forgets to close the stream, the descriptor can be retained.

Safe approach:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    return parse(input);
}
~~~

If an API returns a stream to the caller, clearly specify that the caller receives ownership and must close it. An API may also close the resource internally before returning the read data; never return an already-closed stream.

### Streams Returned by Files

APIs such as `Files.lines()`, `Files.list()`, `Files.walk()`, and `Files.find()` return `Stream`s that can hold file/directory resources. The stream must be closed:

~~~java
try (Stream<String> lines = Files.lines(path)) {
    return lines.filter(this::isRelevant).toList();
}
~~~

Finishing a terminal operation does not automatically replace calling `close` on these streams. Use try-with-resources even when the pipeline completes normally.

`Stream.toList()` was introduced in Java 16. On older JDKs, use `collect(Collectors.toList())` or the corresponding collector.

### Sockets and Server Accept

Each successfully created or accepted socket can hold a descriptor. Accepted sockets must be closed after processing:

~~~java
try (ServerSocket server = new ServerSocket(port)) {
    while (!Thread.currentThread().isInterrupted()) {
        try (Socket client = server.accept()) {
            handle(client);
        }
    }
}
~~~

This simple example processes sequentially. Real servers may dispatch sockets to workers, but when transferring ownership, ensure the worker closes the socket on every success, error, and cancellation path. Do not close the socket on the accept thread while the worker is still using it.

### Channels, Selectors, and WatchService

NIO can hold native descriptors even when code does not directly instantiate `FileInputStream`.

~~~java
try (Selector selector = Selector.open();
     ServerSocketChannel server = ServerSocketChannel.open()) {
    server.configureBlocking(false);
    server.register(selector, SelectionKey.OP_ACCEPT);
    runEventLoop(selector, server);
}
~~~

Selectors and channels have their own lifecycles. If a component creates a selector per request without closing it, descriptors can climb. An event loop normally owns a long-lived selector; this is a legitimate resource if the component closes it on shutdown.

Similarly, `WatchService` must be closed when no longer watching directories.

### ZipFile, JarFile, and ClassLoaders

Archives can hold file handles while reading entries. Close `ZipFile`/`JarFile` when finished. Plugins/classloaders can open JARs and outlive modules if undeployment does not clean up properly. When investigating, check open JAR files as well as classloader/plugin lifecycles.

### Processes and Pipes

`ProcessBuilder.start()` can create pipes for stdin/stdout/stderr. If the application fails to read or close those streams properly, pipes and child processes can persist longer than intended.

~~~java
Process process = new ProcessBuilder("tool", "--version")
    .redirectOutput(ProcessBuilder.Redirect.DISCARD)
    .redirectError(ProcessBuilder.Redirect.DISCARD)
    .start();

try (OutputStream stdin = process.getOutputStream()) {
    // Write input if command requires it; exit scope to send EOF.
}

if (!process.waitFor(5, TimeUnit.SECONDS)) {
    process.destroy();
    if (!process.waitFor(1, TimeUnit.SECONDS)) {
        process.destroyForcibly();
        process.waitFor(1, TimeUnit.SECONDS);
    }
}

if (process.isAlive()) {
    logWarning("Child process did not terminate before the deadline");
}
~~~

The example uses `ProcessBuilder.Redirect.DISCARD` (JDK 9+) to avoid creating stdout/stderr pipes that need draining. If output must be captured, read stdout and stderr concurrently or redirect them to appropriate files/consumers; merely waiting on the process while pipes fill can block the child. On timeout, `destroy()` requests process termination; if it does not exit, `destroyForcibly()` is requested and the caller still must wait/record exit state.

### JDBC and Connection Pools

A JDBC connection typically wraps a socket to the database. `Connection.close()` on a pooled connection normally returns the connection to the pool rather than closing the physical socket. Therefore:

- Descriptors growing up to pool maximum and stabilizing can be normal.
- Active connections rising without dropping can indicate a connection leak.
- Continuously creating new pools or creating a pool per request can spike descriptors.
- A hung query can hold a connection and socket longer than expected.

Monitor pool active/idle/pending counts, acquisition timeouts, pool leak detection, and actual socket counts. Do not compare descriptor count directly to request count; one request may use several sockets or none.

### HTTP Clients and Connection Managers

HTTP clients typically manage socket pools and keep-alive. Creating a new client/pool per request can multiply sockets and descriptors. Use a client with a clear owner and reuse it per an appropriate lifetime; close the client/connection manager when the owner terminates if the API exposes close/shutdown.

Do not close a shared HTTP client from a single request. A request may cancel its own exchange; the application owner decides when to close the shared client.

## 6. Using try-with-resources to Guarantee Close

Common Java resource types implement `AutoCloseable` or `Closeable`. Try-with-resources closes automatically when exiting the block, even on exceptions:

~~~java
try (InputStream input = Files.newInputStream(inputPath);
     OutputStream output = Files.newOutputStream(outputPath)) {

    input.transferTo(output);
}
~~~

If both resources open successfully, they close in reverse order of declaration. If opening the second resource fails, the first resource is still closed.

`InputStream.transferTo()` and `InputStream.readAllBytes()` exist since Java 9. On older JDKs, use a buffered read loop.

### Rules When Writing Resource-Returning APIs

A method returning `InputStream`, `FileChannel`, `Socket`, or `DirectoryStream` must clarify who owns the resource:

- **Method owns:** the method opens and closes the resource before returning the result.
- **Caller owns:** the method opens and transfers ownership to the caller; the caller must close.
- **Borrowed:** the caller only borrows the resource; must not close if an owner/pool manages the lifecycle.

Example of a method returning a stream owned by the caller:

~~~java
InputStream openDocument(Path path) throws IOException {
    return Files.newInputStream(path);
}

try (InputStream document = openDocument(path)) {
    consume(document);
}
~~~

Never return an open resource without an ownership contract. Never store resources in static fields or unbounded caches without an eviction/close policy.

### Close on Every Error Path

A common bug is closing only at the end of the success path:

~~~java
InputStream input = Files.newInputStream(path);
Result result = parse(input);
input.close();
return result;
~~~

If `parse` throws an exception, `close` never runs. Try-with-resources handles this properly.

If ownership of a resource transfers to another component, only the component receiving ownership closes it. Never let both sides assume the other will close.

## 7. Counting Descriptors in a Linux Process

On Linux, each process has a `/proc/<PID>/fd` directory. Each entry corresponds to a descriptor open at the moment of observation.

Count entries:

~~~bash
find /proc/<PID>/fd -mindepth 1 -maxdepth 1 -type l | wc -l
~~~

List descriptors and targets:

~~~bash
ls -l /proc/<PID>/fd
~~~

Read the target of one descriptor:

~~~bash
readlink /proc/<PID>/fd/<FD>
~~~

Counting is a snapshot and can change between commands. If the process opens/closes descriptors during inspection, counts can shift slightly. Compare multiple samples over an appropriate window.

### Distinguishing FDSize from Open Descriptor Count

`/proc/<PID>/status` contains an `FDSize` field. This is the allocated size of the descriptor table, not the number of currently open descriptors. Do not use `FDSize` in place of open descriptor count.

Open descriptor counts can be counted from `/proc/<PID>/fd` or read via appropriate process management tools.

### Containers and PID Namespaces

In containers, the PID visible inside may differ from the PID on the host. The `/proc/<PID>/fd` path must use the PID in the exact PID namespace shown by procfs. When inspecting from the host, map the exact process/container before drawing conclusions.

Access to `/proc` may be restricted by user, namespace, `ptrace` policy, or security profiles.

## 8. Using lsof to Classify Descriptors

`lsof` lists files opened by a process. For a JVM:

~~~bash
lsof -nP -p <PID>
~~~

Option meanings:

- `-n`: do not resolve IP addresses to hostnames.
- `-P`: do not resolve port numbers to service names.
- `-p`: filter by PID.

Quickly preview descriptors:

~~~bash
lsof -nP -p <PID> | head -n 40
~~~

`lsof` helps distinguish:

- Regular files and log files.
- TCP/UDP sockets.
- Pipes.
- Files unlinked yet still kept open by the process.
- JARs/archives and data files.
- Internal descriptors such as `eventpoll`/`inotify`.

This command can be slow on processes with huge FD counts; avoid running it repeatedly at high frequency while a process is near its limit. If a container lacks `lsof`, use `/proc/<PID>/fd` or run tools from the host with appropriate permissions.

### Classifying Sockets

`lsof` can show local/remote addresses and socket states. You can combine with:

~~~bash
ss -tanp
~~~

Or filter by process/port depending on `ss` version:

~~~bash
ss -tanp | grep '<PID>'
~~~

Pay attention to:

- `ESTABLISHED` may be connections actively used by the application or retained in a pool.
- `CLOSE_WAIT` typically indicates the peer closed its send side while the local application has not yet closed the socket; this is a signal to check the lifecycle.
- `TIME_WAIT` is a TCP state after the socket has already been closed at the application layer; it does not mean the process still holds a descriptor.
- `LISTEN` is usually an intentional server socket.
- `SYN_SENT`/`SYN_RECV` reflect connection establishment states and do not by themselves prove an FD leak.

Several TCP states are managed in the kernel after the descriptor is already closed. Do not count `TIME_WAIT` lines to deduce the JVM's open FD count.

## 9. Finding Deleted Files Still Held Open

On Unix, deleting a directory entry does not necessarily free file data if a process still holds an open descriptor. `lsof` may display the target with `(deleted)`.

Find unlinked files still kept open by a process:

~~~bash
lsof -nP +L1 -p <PID>
~~~

This situation can prevent disk space from being reclaimed even though the file no longer appears in the directory. Only when the last descriptor closes can the kernel free the file data.

Common causes:

- A log file was rotated/deleted while the appender kept writing to the old file.
- A temporary file was deleted before its stream/channel closed.
- A process holds a data file longer than its business lifetime.
- A library opens a file and fails to close it upon completion.

Do not delete more files or restart blindly before understanding the owner; identify the process/descriptor, verify the file, and check log rotation mechanisms before acting.

## 10. Monitoring Descriptors with JVM Metrics

On supported Unix JVMs, `com.sun.management.UnixOperatingSystemMXBean` provides:

- `getOpenFileDescriptorCount()`: currently open descriptor count.
- `getMaxFileDescriptorCount()`: maximum descriptor limit seen by the JVM.

Example:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.OperatingSystemMXBean;
import com.sun.management.UnixOperatingSystemMXBean;

public final class FileDescriptorMetrics {
    public void report() {
        OperatingSystemMXBean bean =
            ManagementFactory.getOperatingSystemMXBean();

        if (bean instanceof UnixOperatingSystemMXBean unix) {
            long open = unix.getOpenFileDescriptorCount();
            long max = unix.getMaxFileDescriptorCount();

            double ratio = max > 0
                ? (double) open / max
                : Double.NaN;

            System.out.printf(
                "openFD=%d maxFD=%d ratio=%.3f%n",
                open, max, ratio
            );
        }
    }
}
~~~

Pattern matching for `instanceof` in the example requires Java 16+. On older JDKs, cast after an `instanceof` check using standard syntax. The interface belongs to the JDK's extended management API; support depends on OS/JVM.

If using a metrics exporter, check the actual metric names. Do not assume every exporter uses identical names or units.

### Measure Trends, Not Just Instantaneous Values

Collect periodically:

- Open descriptor count.
- Max descriptor count.
- Open/max ratio.
- Descriptor delta per interval.
- Request rate and in-flight requests.
- Socket/connection counts per pool.
- File watcher, selector, and child process counts if applicable.
- Open/accept errors and timeouts.

If descriptor count rises with load and then stabilizes, that may be normal pooling or concurrency. If count rises cycle after cycle and fails to drop when load ends, investigate what is holding descriptors.

Do not run `System.gc()` to force descriptors closed. GC is not a lifecycle manager and does not guarantee closing at the needed time.

## 11. Detecting Leaks via Time Series

A controlled testing procedure:

1. Start the application and wait for warm-up.
2. Record baseline descriptor count alongside socket/pool counts.
3. Run a workload with a defined number of requests or files.
4. Record descriptor count under high load.
5. Stop load and wait for requests/tasks to finish.
6. Record count again once the system is idle.
7. Repeat the same workload multiple times.
8. Compare the residual increase after each cycle.

Example:

| Time | Open FDs | In-Flight Requests | Notes |
|---|---:|---:|---|
| Baseline | 120 | 0 | Baseline after warm-up |
| After 10,000 requests | 420 | 300 | Rises under high load |
| After idle | 125 | 0 | Near baseline |
| Cycle 2 under load | 430 | 300 | Similar to cycle 1 |
| Cycle 2 after idle | 128 | 0 | No significant upward trend |

This pattern is likely normal.

Another pattern:

| Time | Open FDs | In-Flight Requests | Notes |
|---|---:|---:|---|
| Baseline | 120 | 0 | Baseline |
| Cycle 1 after idle | 180 | 0 | 60 FDs remaining |
| Cycle 2 after idle | 240 | 0 | Increased by another 60 |
| Cycle 3 after idle | 300 | 0 | Continues rising |
| Cycle 4 after idle | 360 | 0 | Steady upward trend |

The second pattern is suspicious because remaining descriptors grow each cycle even after requests finish. Classify the open descriptors to identify the resource type and owner.

### Distinguishing Leaks from Pools/Caches

A connection pool can grow sockets up to `maxPoolSize` and retain them for reuse. This is an intentional plateau. If a pool has no bound or every request creates a new pool, descriptor counts can climb continuously.

Correlate counts with:

- Pool maximum/active/idle.
- Listener and selector counts.
- Log/JAR/watcher file counts.
- Child process and pipe counts.
- Concurrent request count.
- Sockets in `ESTABLISHED`/`CLOSE_WAIT`.

## 12. Tracing Open and Close Sources via Syscall Tracing

When snapshots show descriptors exist without revealing what code opened them, trace syscalls on Linux.

Example attaching `strace` to a process:

~~~bash
strace -f -tt -T -yy \
  -e trace=openat,close,socket,accept,accept4,pipe,pipe2,dup,dup2,dup3 \
  -p <PID> -o /tmp/fd-trace.log
~~~

Meaning:

- `openat`: opens files.
- `close`: closes descriptors.
- `socket`/`accept`/`accept4`: creates or accepts sockets.
- `pipe`/`pipe2`: creates pipes.
- `dup`/`dup2`/`dup3`: duplicates descriptors.
- `-tt`: timestamps.
- `-T`: syscall duration.
- `-yy`: attempts to show descriptor target info.
- `-f`: follows threads/child processes per `strace` capabilities.

Run for a short window, reproduce a small workload, and stop tracing. Appropriate `ptrace` permissions are required; production environments may block attachment. Syscall tracing adds overhead and logs can grow large, so do not leave it running long on heavily loaded processes.

Inspect the trace to find:

- Many open/socket syscalls without matching `close`.
- A code path opening repeatedly per request.
- Open/accept errors with `EMFILE` or `ENFILE`.
- Files/sockets opened by child processes.
- Descriptors duplicated and unclosed on one branch.

`strace` shows syscalls and timestamps, but does not automatically map every syscall to a Java line. Combine timestamps, thread dumps, JFR, application logs, or profilers to find the call path.

## 13. Correlating FD Leaks with Threads, Tasks, and Connection Pools

A descriptor is usually held by an operation or component. These metrics help narrow the search:

| Metric Rising Alongside Open FDs | Possibility to Check |
|---|---|
| Thread count rising | Each worker may open sockets/files or retain resources |
| In-flight requests rising | Unfinished requests may legitimately hold descriptors |
| Connection pool active/pending rising | Connections not returned or queries hung |
| Process count rising | Child processes and pipes remain open |
| Selector/WatchService count rising | Component repeatedly creating watchers/selectors |
| `CLOSE_WAIT` rising | Application not closing sockets after peer closes |
| `(deleted)` files rising | Files rotated/deleted while descriptors remain unclosed |
| Native memory rising | May involve native libraries; does not by itself prove an FD leak |

A stuck thread can hold a socket open. Therefore, when FDs grow, take thread dumps to see which API workers are blocked in and who owns the resource. Yet not every FD is tied to a thread; listeners, selectors, and shared clients can be managed independently by components.

## 14. Handling EMFILE on a Server

A server can hit `EMFILE` when calling `accept()` to accept new connections. If code immediately retries continuously, the server can create a hot error loop, burning CPU and flooding logs.

Approach:

1. Record the error and open FD count.
2. Reduce admission or pause accept/retry with backoff.
3. Identify descriptors that can be safely closed, such as temporary resources or expired connections.
4. Check for pool, socket, and file leaks.
5. Never arbitrarily close descriptors still used by other workers.
6. Once headroom returns, resume accept in a controlled manner.
7. Investigate root cause before merely raising limits.

Some native servers keep a reserved descriptor to handle `EMFILE` on the accept path. That is a specialized technique and should not be implemented manually in a Java application without fully understanding server/runtime contracts. For Java applications, prioritize bounding connections, closing resources properly, and handling backoff appropriately.

If encountering `ENFILE`, raising the process's own limit may not help because the kernel hit the system-wide limit. Identify which processes hold many file handles and evaluate host-wide load.

## 15. Is Raising the Descriptor Limit a Fix?

Raising `RLIMIT_NOFILE` may be necessary if legitimate load exceeds the current configuration. However, raising the limit does not fix a leak; it only delays when the error occurs.

Before raising:

- Measure baseline and peak open FDs under legitimate load.
- Determine whether descriptor growth comes from legitimate pools/concurrency or a leak.
- Check memory and kernel resource budgets.
- Inspect process, service manager, and container runtime limits.
- Verify the application has backpressure and maximum connection caps.
- Leave headroom for spikes, logs, health checks, and operational tasks.

### systemd

For services run by systemd, inspect the current configuration:

~~~bash
systemctl show <service-name> -p LimitNOFILE
~~~

In the unit file, configuration may sit under `[Service]`:

~~~ini
[Service]
LimitNOFILE=65535
~~~

After modifying the unit, reload systemd and restart the service per operational procedure so the new process receives the limit. Re-verify using `/proc/<PID>/limits`; do not rely solely on config files.

The typical unit reload command is `systemctl daemon-reload`; restart the service only per approved procedures after verifying the change.

### Shell Launch

If the application starts from a shell, the shell's soft/hard limits can pass to the child process:

~~~bash
ulimit -Sn 65535
java -jar application.jar
~~~

The command must run in the same shell before starting the JVM. Running `ulimit` after the JVM is already running does not change the current process's limit.

### Containers

Containers can inherit limits from the runtime/host or service manager. Do not assume shell configuration inside the container is the sole source. Check `/proc/<PID>/limits` from the exact PID namespace and check runtime/orchestrator settings of the deployment environment.

Descriptor limits are part of the OS budget; raising them requires considering the number of processes/containers on the same host and the global file handle limit.

## 16. Windows Specifics

File descriptors and `/proc`, `lsof`, `ulimit`, and `strace` are Unix/Linux models/diagnostics. On Windows, Java uses OS handles; errors and observability tools differ. You can use Process Explorer, Windows Performance Monitor, or Sysinternals `handle` to inspect handle counts and handle types.

Java APIs such as try-with-resources, `InputStream.close()`, `Socket.close()`, and `FileChannel.close()` remain the portable management approach. Differences lie in OS representation, limits, and diagnostic tools.

Do not use `RLIMIT_NOFILE` to describe Windows handle limits.

## 17. Metrics and Alerting

A useful dashboard should include:

### Process/JVM

- Open file descriptor count.
- Maximum descriptor count.
- Open/max ratio.
- Descriptor delta per minute.
- `EMFILE`/`ENFILE` error count.
- Process uptime and restart count.

### File/Socket

- File descriptors by type.
- Sockets by TCP state.
- `(deleted)` files still open.
- Log files, JARs, watchers, and selectors count.
- Child processes/pipes count.

### Dependency/Pool

- Connection pool active/idle/pending/max.
- HTTP connection count and in-flight requests.
- Socket acquisition/connection timeouts.
- Tasks holding resources longer than thresholds.

### Trend-Based Alerts

Alert when:

- Open/max ratio remains high across multiple intervals.
- Open FDs rise continuously while request rate does not increase.
- Descriptor count after idle fails to return to baseline.
- `CLOSE_WAIT` or `(deleted)` files rise persistently.
- Pool active hits max alongside acquisition timeouts.
- `EMFILE` or `ENFILE` occurs.
- Open FDs rise alongside threads/child processes or selectors.

Ratios such as 70% for warning or 85% for critical are only illustrative starting points. Choose thresholds based on baseline, legitimate peaks, headroom, and response time needed. Avoid alerting on a single brief spike or solely on historical peak counts.

## 18. Investigation Workflow for Too Many Open Files

When the error occurs in production, proceed in order:

1. **Identify the error:** capture exception and syscall/error code; distinguish `EMFILE` from `ENFILE` if available.
2. **Identify the process:** exact PID, container, and namespace.
3. **Read limits:** `/proc/<PID>/limits`, soft/hard `Max open files`.
4. **Count open FDs:** `/proc/<PID>/fd` or JVM `UnixOperatingSystemMXBean`.
5. **Classify:** use `lsof -nP -p <PID>` and `/proc/<PID>/fd` to inspect files/sockets/pipes.
6. **Group by owner:** logs, listeners, connection pools, HTTP clients, selectors, process pipes, JARs.
7. **Compare with workload:** requests, in-flight, pool active/idle, thread and process counts.
8. **Compare over time:** re-capture after idle and after a similar workload cycle.
9. **Trace if needed:** use short-lived `strace` to pinpoint open/close syscalls.
10. **Fix lifecycle:** add close/ownership, pool limits, timeouts, and backpressure.
11. **Verify:** repeat the workload and confirm descriptor counts reach a plateau.
12. **Adjust limits:** only after understanding legitimate usage and headroom.

If the host reports `ENFILE`, broaden the investigation to other processes and system-wide file handles. Do not focus solely on the JVM reporting the error.

## 19. Example: Tracing a Stream Leak in a Batch Job

Suppose a batch job reads each file in a directory. After every run, open FDs increase by roughly 200.

Buggy code:

~~~java
for (Path path : files) {
    InputStream input = Files.newInputStream(path);
    processFile(input);
}
~~~

If `processFile` does not own or close the stream, each loop iteration leaves a descriptor behind.

Fix:

~~~java
for (Path path : files) {
    try (InputStream input = Files.newInputStream(path)) {
        processFile(input);
    }
}
~~~

Verification steps:

1. Record open FD count before the batch.
2. Run the batch with a fixed number of files.
3. Wait for all processing tasks to finish.
4. Record open FD count after the batch.
5. Repeat for several cycles.
6. Inspect `/proc/<PID>/fd` or `lsof` to see which file descriptors remain held.
7. Confirm FD count returns to baseline or the designed plateau.

If the batch runs in parallel, each task must own the stream for the file it reads and close it within that task. Do not close the stream in the parent while a child is still processing.

## 20. Example: A Connection Pool Is Not Always a Leak

Suppose a service uses a pool with at most 40 database connections. After warm-up, open FDs rise from 90 to 130 and stabilize. `lsof` shows roughly 40 sockets to the database.

This may simply be the pool creating enough connections and retaining them for reuse. To confirm:

- Pool maximum is indeed 40.
- Active/idle counts stay within bounds.
- Connection count does not climb across load cycles.
- Connections are returned to the pool after requests.
- Pool shutdown closes connections when the application stops.

If open FDs climb 40, 80, 120 after every cycle because each request creates a new pool, that indicates an incorrect pool owner/lifecycle. Find where the `DataSource`/client is created and ensure one owner manages the pool for an appropriate lifetime.

## 21. Testing for Descriptor Leaks

A good test should measure actual resources rather than merely asserting Java objects were GC'd.

Scenario:

- Capture baseline FD count.
- Open and close N files/sockets per workload.
- Repeat for multiple rounds.
- Wait for tasks to finish.
- Capture FD count after each round.
- Verify the count reaches a plateau within an acceptable margin.
- Trigger error paths with exceptions and cancellation to verify close still runs.
- Check socket/connection pools and child process pipes.
- Check shutdown to verify shared resources are closed.

On Linux, integration tests can read counts from `/proc/self/fd` of the test process itself or use `UnixOperatingSystemMXBean`. Avoid using `System.gc()` as a mandatory step before measuring; the goal is verifying explicit closing.

Also distinguish background descriptors of the test framework, logging, and runtime from descriptors created by the code under test. Capture baseline after warm-up and use repeated workloads to filter out noise.

## 22. Common Mistakes

| Mistake | Consequence | Right Approach |
|---|---|---|
| Only raising `ulimit` | Leak persists; failure merely occurs later | Identify FD holders first |
| Thinking open files means only regular files | Misses sockets, pipes, selectors, and event FDs | Classify all descriptors |
| Relying on GC to close | Close timing is non-deterministic | try-with-resources and ownership |
| Not closing `Stream` from `Files.lines`/`walk` | File/directory resources remain held | Close `Stream` in try-with-resources |
| Creating an HTTP client/pool per request | Sockets climb per request | Reuse an owned client |
| Closing a connection pool from a borrower | Impacts other components | Only the owner closes the pool |
| Treating `TIME_WAIT` as an FD leak | Miscounts TCP states that no longer hold process FDs | Check open FDs separately |
| Ignoring `CLOSE_WAIT` | Sockets may not be closed by the app | Trace stacks and socket lifecycles |
| Taking only one snapshot | Cannot see rising/plateau trends | Measure across multiple cycles |
| Running `lsof`/`strace` continuously | Adds overhead during incidents | Use bounded snapshots/tracing |
| Using `FDSize` as open FD count | Reads descriptor table capacity instead | Count `/proc/<PID>/fd` |
| Closing shared resources while tasks still run | Workers use closed or reused descriptors | Wait for consumers to finish before cleanup |

## 23. Operational Checklist

- [ ] Distinguished `EMFILE` and `ENFILE`.
- [ ] Checked soft/hard `RLIMIT_NOFILE` of the exact process.
- [ ] Read `/proc/<PID>/limits` instead of checking only the shell's `ulimit`.
- [ ] Measured open FD count and max FD count.
- [ ] Did not confuse `FDSize` with open descriptor count.
- [ ] Classified files, sockets, pipes, selectors, and internal descriptors.
- [ ] Checked `CLOSE_WAIT`, `(deleted)` files, and sockets to dependencies.
- [ ] Correlated connection pool active/idle/max.
- [ ] Checked `Stream`, `Channel`, `Socket`, `Selector`, `WatchService`, and process streams.
- [ ] Every resource has an explicit owner and close point.
- [ ] Resource-returning APIs define an ownership contract for callers.
- [ ] Cancellation does not close resources while tasks are still using them.
- [ ] Established a post-warm-up baseline and monitored after workload idle.
- [ ] Set alerts on open/max ratio and upward trends.
- [ ] Enforced backpressure/timeouts when pools or descriptors near exhaustion.
- [ ] Used `lsof`/`strace` in bounded fashion with overhead evaluated.
- [ ] Raised limits only after understanding legitimate demand and headroom.
- [ ] Tested exception, cancellation, and shutdown paths.

## Conclusion

"Too many open files" usually signals that a process or the kernel has no descriptors left to allocate. `EMFILE` points to the process limit; `ENFILE` points to the system-wide file handle limit. Descriptors can represent files, sockets, pipes, selectors, or many other resources, so counting data files alone misses the root cause.

To trace holders, measure open FD counts and limits over time, classify `/proc/<PID>/fd` with `lsof`, correlate sockets/pools/processes, and use short-lived syscall tracing when needed. In Java, prefer try-with-resources, explicit ownership, and cleanup on all exception/cancellation paths. Connection pools and selectors can legitimately hold descriptors; what needs detection is unbounded growth or failure to return to a plateau after work completes.

Raising limits is appropriate only when legitimate load needs extra headroom. It does not replace closing resources, bounding concurrency, setting timeouts, and managing lifecycles. When every file, socket, channel, process pipe, and pool has a defined owner and close point, the application reduces the risk of descriptor exhaustion and preserves its ability to accept work in production.
