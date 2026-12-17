# File Descriptors, Handles, and Process Open-File Limits

## 1. File Descriptors as Process Resources

When an application opens a file, creates a socket, creates a pipe, or requests the operating system to allocate certain other I/O objects, the process needs a reference to interact with that object. On Unix and Linux, this reference is typically represented by a non-negative integer called a file descriptor (FD).

An FD is neither file content nor a file path. It is an index in the process descriptor table pointing to kernel-managed open state. The application uses the FD to read, write, query, or close the resource.

In Java, applications usually do not manipulate operating system FD numbers directly. Classes such as `InputStream`, `OutputStream`, `FileChannel`, `Socket`, and `SocketChannel` wrap the underlying native resources. Even though the descriptor number is not visible, every open stream, channel, or socket still consumes process resources and must be closed at the right time.

In the `RUNTIME_RESOURCE_MANAGEMENT` module, FDs and handles must be managed alongside threads, heap, off-heap memory, sockets, connection pools, and buffers. A process may still have plenty of heap memory available and yet fail to open a new file or socket because it has run out of descriptors. This lesson focuses on FDs, handles, open-file description state, the open/close lifecycle, per-process/system-wide limits, resource budgeting, and leak diagnosis.

## 2. FDs, Handles, and Open-File Descriptions

### 2.1. An FD Is an Index in a Single Process's Table

On Unix/Linux, an `open()` call typically returns the lowest available FD in the process descriptor table. For example:

    int fd = open("/var/log/app.log", O_WRONLY | O_APPEND);

The `fd` value is meaningful only within the process that owns that descriptor. FD 12 in process A does not necessarily point to the same resource as FD 12 in process B.

Common standard FDs:

| FD | Name | Typical Purpose |
|---:|---|---|
| 0 | stdin | Standard input stream |
| 1 | stdout | Standard output stream |
| 2 | stderr | Standard error stream |
| 3 and above | Application descriptors | Files, sockets, pipes, and other resources |

This is a common convention; not every process retains all three standard FDs throughout its entire lifecycle.

### 2.2. Descriptors Point to Kernel-Managed Open State

On Linux, this can be visualized as:

    Process descriptor table
        FD 5 --------+
                     |
                     v
               Open file description
               - current file offset
               - file status flags
                     |
                     v
               Kernel file object / inode

An open-file description holds the state of a single file open, such as the file offset and status flags. A descriptor is a reference from the process table to that open state.

Two FDs created via `dup()` can point to the same open-file description and therefore share the file offset and certain open state. Conversely, two independent `open()` calls on the same path typically create two separate open-file descriptions, each with its own offset.

It is necessary to distinguish descriptor flags such as `FD_CLOEXEC` from file status flags such as `O_APPEND`. A descriptor flag is attached to each individual FD; a status flag belongs to the open-file description and can be shared across descriptors pointing to the same open state.

### 2.3. dup(), fork(), and exec()

Operations that create additional references can keep a resource open even after an initial FD has been closed:

- `dup()`/`dup2()`/`dup3()`: creates another descriptor pointing to the same open-file description.
- `fork()`: the child process inherits open descriptors according to operating system semantics.
- `exec()`: replaces the program image; descriptors with `FD_CLOEXEC` are closed upon a successful `exec`, while other descriptors may continue to exist.

When an FD is closed via `close()`, only that reference is closed. The open-file description and kernel resource may remain alive if another descriptor or another process still holds a reference.

This explains why a file or pipe does not end its lifecycle simply because one code path closed the descriptor it saw.

### 2.4. Handle Is a Broader Concept

Many platforms use the term handle to refer to a token representing an operating system object. On Windows, a `HANDLE` is typically an opaque value used for files, processes, threads, events, registry keys, and many types of kernel objects. Windows sockets use `SOCKET` and have their own closing API such as `closesocket()`.

Java may wrap different native handles depending on the OS. Not every handle should be treated as a POSIX FD number, nor should Linux `RLIMIT_NOFILE` limits be applied to Windows.

## 3. Which Resources Consume File Descriptors?

The name file descriptor can easily lead operators to count only regular files. On Linux, many other types of I/O resources also appear in the FD table.

| Resource | Examples | Why a Descriptor Is Needed |
|---|---|---|
| Regular file | Logs, configs, uploaded files | Read/write contents |
| Directory | Directory stream, watcher | Traverse or monitor a directory |
| TCP/UDP socket | HTTP client, database connection | Network communication |
| Unix domain socket | IPC, local agent | Inter-process communication |
| Pipe/FIFO | Pipelines, process communication | Transfer bytes between read/write ends |
| epoll/eventfd | Event loops, notifications | Monitor or wake up I/O |
| inotify instance | File watcher on Linux | Receive filesystem events |
| Device file | Devices or pseudo-devices | Access kernel interfaces |
| memfd or anonymous file | Temporary memory/file in kernel | Some APIs use a file descriptor as a handle |

Certain other limits may apply separately to the associated resource. For example, the number of watches in an inotify instance has its own limit; increasing the FD limit does not automatically increase the watch limit. Thread counts, process counts, socket buffers, and connection pools also have separate quotas.

## 4. Lifecycle of a Descriptor

A descriptor typically passes through the following stages:

1. Open/create: the process requests the kernel to open a file, socket, pipe, or resource.
2. Acquire: the API returns an FD or handle for the process to use.
3. Use: read, write, poll, accept, connect, or pass the descriptor.
4. Transfer/duplicate: the descriptor may be duplicated (`dup`), inherited, or sent over IPC.
5. Close: the owner closes the descriptor when it is no longer in use.
6. Release: the kernel frees the open state once no relevant references remain.

The lifecycle must have a clear owner. Code that opens a resource must know who is responsible for closing it, whether ownership is transferred to another component, and what the cleanup path is when initialization fails.

### 4.1. Close Exactly Once and by the Right Owner

If two components both think they own a descriptor or wrapper, one component may close it while the other is still using it. Conversely, if no component takes responsibility for closing it, the descriptor leaks.

With Java APIs, determine which object owns the stream/channel and which object only borrows it. If one wrapper closes the underlying stream, other wrappers sharing the same stream can become invalid.

### 4.2. Close on Every Execution Path

Resources must be closed whether processing succeeds or throws an exception. In Java, use try-with-resources:

    try (InputStream input = Files.newInputStream(path)) {
        process(input);
    }

With multiple resources:

    try (InputStream input = Files.newInputStream(source);
         OutputStream output = Files.newOutputStream(target)) {
        copy(input, output);
    }

Java calls `close()` when exiting the block, even if the body throws an exception. If `close()` also fails, the close error is typically recorded as a suppressed exception on the primary error.

Do not rely on finalizers or `Cleaner` to close bounded file/socket resources. When GC runs is not guaranteed, and resources can be held until the process nearly runs out of FDs.

### 4.3. Closing a Wrapper Can Close the Underlying Resource

`BufferedInputStream`, `DataInputStream`, `Reader`, `Writer`, or channel wrappers often own or close the underlying resource according to the API contract. When creating multiple wrappers around the same stream, agree on which component is the owner and which wrappers are only borrowing it.

Avoid closing the same resource from multiple places without an ownership protocol. Some close implementations may be idempotent, but you should not rely on that to hide an unclear lifecycle.

## 5. Descriptor Limits on Linux

Linux has per-process FD limits and system-wide file resource limits.

### 5.1. RLIMIT_NOFILE: Soft Limit and Hard Limit

`RLIMIT_NOFILE` is the descriptor limit for a process:

- Soft limit: the limit currently enforced on the process; the process generally cannot exceed this level when opening new FDs.
- Hard limit: the ceiling that a process without special privileges cannot raise itself above.

You can check the current shell's limits with:

    ulimit -Sn
    ulimit -Hn

These two commands report the shell's limits, not necessarily the limits of a running JVM service. A process inherits limits from its launch environment and may have a different configuration.

Inspect a specific process on Linux:

    cat /proc/<pid>/limits

Look for the `Max open files` line to see the soft/hard limit of that process.

### 5.2. Counting Open FDs

You can count a process's descriptors:

    ls -1 /proc/<pid>/fd | wc -l

This listing is a snapshot at the moment of inspection; FDs may be opened/closed while the command runs. Do not use a single count alone to conclude there is a leak.

To inspect the target of each FD:

    ls -l /proc/<pid>/fd

Symlinks may show a file path, socket, pipe, or another type of kernel object. For files that have been unlinked while still open, the output may contain a `deleted` suffix.

### 5.3. System-Wide Limits

Linux also has a system-wide file handle limit, typically observed via:

    cat /proc/sys/fs/file-max
    cat /proc/sys/fs/file-nr

`file-max` is the system-wide file handle threshold. `file-nr` shows the number of allocated file handles and related fields depending on the kernel version. This is host-level accounting, distinct from the FD count of a single process.

When many processes simultaneously open large numbers of files/sockets, the system can hit the global limit even if no individual process has reached `RLIMIT_NOFILE`.

### 5.4. EMFILE and ENFILE

Two errors that are frequently confused:

| Error | Typical Meaning | Scope |
|---|---|---|
| EMFILE | The process has reached its own FD limit | Per-process |
| ENFILE | The system has exhausted the global file table/file handles | System-wide |

When `open()`, `socket()`, `accept()`, or a related API fails with `EMFILE`, raising the process limit may be part of the solution, but first you need to find why descriptors are being held.

If `ENFILE` occurs, examine the total file handle load on the host and other processes. Raising `RLIMIT_NOFILE` on a single process alone will not resolve a system-wide limit.

## 6. Configuring Limits for Services and Containers

A process's limits are set from its launch environment. Changing them in a shell after the JVM is already running does not automatically change that process's limits.

### 6.1. systemd

For services running under systemd, configure `LimitNOFILE` in the unit or an appropriate override. You can check the effective configuration with:

    systemctl show <service-name> -p LimitNOFILE

After modifying the unit, reload configuration and restart the service according to operational procedures. Re-verify `/proc/<pid>/limits` after the new process starts.

### 6.2. Container Runtime

Docker can set the `nofile` ulimit when creating a container, for example via runtime configuration or the `--ulimit nofile=soft:hard` option. The actual value must be verified inside the process/container.

In Kubernetes, limits can depend on the container runtime, node configuration, and how the workload is launched. Do not assume that declaring CPU/memory resources in a Pod automatically sets `RLIMIT_NOFILE`. Verify the process's limits inside the running container.

### 6.3. Do Not Blindly Set Overly Large Limits

Increasing `nofile` can help a service that has many legitimate sockets/files, but it also allows the process to consume more kernel resources. If a host runs multiple replicas, the total number of descriptors can exceed system capacity.

Set limits based on host capacity, process count, maximum replica count, connection pools, and headroom. At the same time, enforce limits at the application layer so the process cannot create an uncontrolled number of connections or files.

## 7. Creating an FD Budget for an Application

Do not set the limit based solely on the number of open log files. List every group of descriptors that can exist concurrently.

A model:

    FD budget
      = standard descriptors
      + log and application files
      + inbound sockets
      + outbound sockets
      + database connections
      + message broker connections
      + pipes and event-loop descriptors
      + file watchers and temporary resources
      + diagnostic/control descriptors
      + safety headroom

Illustrative example for a JVM service:

| Group | Expected FD Count |
|---|---:|
| stdin/stdout/stderr and control | 10 |
| Logs, configs, and regular files | 30 |
| HTTP inbound sockets | 300 |
| Outbound HTTP connections | 180 |
| Database pool | 40 |
| Broker and cache connections | 50 |
| Pipes, event loops, watchers | 30 |
| File uploads and temporary work | 60 |
| Base total | 700 |
| 40% headroom | 280 |
| Target budget | 980 |

These numbers are only to illustrate how to build a budget. Measure actual FD counts during peak traffic and during deploys/rotations. If the configured soft limit is 1,024, a budget of 980 may be too tight because workloads experience bursts and temporary resources.

### 7.1. Accounting by Replica Count

If each replica can open 700 FDs and the system runs up to 8 replicas, the total FD count at the host/cluster level can reach 5,600, not counting sidecars, agents, and other processes.

Determine whether replicas reside on the same node or are distributed. Per-process limits apply individually to each JVM, whereas the system-wide limit is shared across processes on the host.

### 7.2. Connection Pools Multiplied by Dependencies

An application may have multiple pools: primary database, read replica, HTTP client, Redis, broker, and service discovery. Each pool has its own capacity and each connection/socket can consume an FD.

The total budget must sum the configured maximums of each pool rather than taking only the largest pool. Also account for connections kept open when a pool is idle if the implementation retains sockets for reuse.

### 7.3. Headroom for Operational Activities

Reserve FDs for log rotation and new files, health checks, metrics exporters, admin endpoints, deploys/reloads, temporary files, recovery connections after network failures, and authorized diagnostic tools.

Do not consume the entire soft limit during normal operation. When a process hits the ceiling, even opening a log file or creating a recovery socket can fail.

## 8. File Descriptors and Java I/O

Java provides abstractions to open and close resources without forcing the application to manage native FD numbers directly.

### 8.1. Files and Streams

File reading example:

    try (BufferedReader reader =
             Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
        String line;
        while ((line = reader.readLine()) != null) {
            process(line);
        }
    }

`Files.newBufferedReader()` creates a reader backed by the file. On `close()`, the reader closes the stream and underlying file resource according to the API contract.

Similar APIs include `Files.newInputStream()`, `Files.newOutputStream()`, `Files.lines()`, and `DirectoryStream`. For APIs returning a `Stream` or `DirectoryStream`, close them when done:

    try (Stream<String> lines = Files.lines(path)) {
        lines.forEach(this::process);
    }

Do not assume a terminal operation on a `Stream` automatically closes a file-backed stream. Use try-with-resources.

### 8.2. FileChannel

`FileChannel` provides read/write, positioning, truncate, force, and mapping operations. The channel must be closed:

    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.READ)) {
        ByteBuffer buffer = ByteBuffer.allocate(8192);
        while (channel.read(buffer) >= 0) {
            buffer.flip();
            consume(buffer);
            buffer.clear();
        }
    }

A `FileChannel` may be shared or wrapped depending on the API; understand how closing the channel affects the underlying resource and any associated views.

### 8.3. Sockets and Channels

`Socket`, `ServerSocket`, `DatagramSocket`, `SocketChannel`, and `ServerSocketChannel` all own operating system resources. Use try-with-resources or the client/server framework lifecycle to close them.

A connection pool may keep a socket open after a request completes. That is valid behavior if the pool owns and manages the connection. Do not close the socket after every request if the client pool expects reuse; instead, return the connection to the pool according to the API.

### 8.4. Asynchronous APIs

`AsynchronousFileChannel` or asynchronous socket operations may continue using the resource after the initiating method returns. The owner must keep the channel alive throughout the operation and close it after completion handlers no longer need it.

Do not close the channel just because the caller timed out if callbacks or operations are still using the resource, unless the API defines `close()` as the cancellation mechanism and the code handles completion/error accordingly.

## 9. File Descriptor Leaks in Java

An FD leak occurs when the application opens a file/socket/channel without closing it, or when references keep the resource alive longer than intended.

Common causes:

- Missing try-with-resources.
- An exception occurs before `close`.
- File-backed `Stream` is not closed.
- Socket/HTTP response body is not consumed or closed per the client contract.
- A connection acquired from a pool is not returned.
- `WatchService` or `DirectoryStream` is not closed.
- Async callbacks retain a channel after a request finishes.
- Native libraries open FDs without exposing or having a close API called.
- Threads or caches hold wrapper objects, preventing resource reclamation.

### 9.1. Why GC Is Not Enough

A Java object may hold a `FileInputStream` or `SocketChannel`. If the object remains reachable, GC cannot reclaim the wrapper. Even when the object becomes unreachable, reclaiming native resources via fallback mechanisms does not happen immediately and must not be used in place of explicit close.

Kernel resources have finite limits. A small leak per request can accumulate until the process hits `EMFILE`.

### 9.2. Leaks Can Emerge Over Time

For example, each request opens an uploaded file but closes it only on success. If 1% of requests throw an exception before `close` at a load of 500 requests/second, the number of held FDs can grow significantly over time.

Measure the FD count over time and correlate it with request rate, errors, deployments, file uploads, and connection pools. An FD increase under load followed by a decrease when load drops may be normal workload behavior; a continuous increase even when load is steady or falling is a sign that requires investigation.

## 10. Diagnosing FD Exhaustion on Linux

### 10.1. Confirm Whether the Process Is Hitting the Limit

Check:

    cat /proc/<pid>/limits
    ls -1 /proc/<pid>/fd | wc -l

Compare the currently open FD count against `Max open files`. Do not confuse the shell's limit with the JVM process's limit.

### 10.2. Classify Descriptors

Use:

    ls -l /proc/<pid>/fd

You may see log or config file paths, `socket:[inode]`, `pipe:[inode]`, `anon_inode:[eventpoll]` or other anonymous inode types, and files with a `deleted` suffix.

Counting by group helps identify whether sockets are growing, uploaded files are being retained, or event-loop resources are increasing.

### 10.3. Using lsof

Common command:

    lsof -p <pid>

You can filter by type or path to see which files/sockets the process holds. Some production systems do not have `lsof` installed; `/proc/<pid>/fd` is the alternative on Linux.

To find files that have been deleted yet remain open, look for entries containing `deleted` in the output. An unlinked file still occupies resources and disk space until the last descriptor is closed.

### 10.4. Tracing open/close Over Time

`strace` can observe the relevant syscalls:

    strace -f -p <pid> -e trace=openat,close,dup,dup2,dup3,socket,accept4,pipe2,eventfd2,inotify_init1,epoll_create1

Use it within a controlled investigation window because tracing can introduce overhead and generate large volumes of logs. If opens increase without matching closes, narrow down by thread, syscall, and code path.

Do not run long-lived tracing in production without evaluating the performance impact and sensitive data in file paths.

## 11. Distinguishing Leaks from Legitimate Load and Resource Pooling

Not every FD increase is a leak.

| Observed Pattern | Likelihood | How to Verify |
|---|---|---|
| Socket count rises with active requests and then drops | Normal concurrency | Correlate active requests and connections |
| Socket count stabilizes at pool max | Connection pool retaining connections for reuse | Check pool size and idle connections |
| FD grows across deploys and never drops | Leak or missing cleanup | Compare processes, threads, loaders, and file paths |
| Deleted files still appear in `/proc/PID/fd` | File unlinked while still open | Find owner and close path |
| File FDs increase with batch processing then drop | Temporary workload | Compare batch size and peak concurrency |
| `EMFILE` yet FD count looks lower than expected | Actual limit is low or race/namespace issue | Check `/proc/PID/limits` and snapshot timing |
| `ENFILE` | System-wide limit may be exhausted | Check `file-nr`, `file-max`, and other processes |

Connection pools intentionally keep sockets open. Do not close every idle connection just to lower the FD count if doing so defeats pool efficiency. Compare against configured max, idle timeout, and total capacity.

## 12. Handling EMFILE and ENFILE

### 12.1. When Encountering EMFILE

Remediation steps:

1. Verify the process and soft/hard `RLIMIT_NOFILE`.
2. Count and classify open FDs.
3. Identify the abnormally growing group: sockets, files, pipes, watchers, or native resources.
4. Inspect logs, uploads, connection pools, and async task lifecycles.
5. Fix missing close paths or limit concurrency.
6. Increase the limit only if legitimate workloads require higher capacity and the host has sufficient headroom.
7. Perform a controlled restart if the process can no longer recover, while preserving diagnostic evidence.

Some servers use a fallback technique such as keeping a spare FD reserved so they can accept a connection and immediately close it upon hitting `EMFILE`. This is a mitigation technique in certain server loops, not a fix for a leak. Java applications should generally rely on the framework/server that handles this condition.

### 12.2. When Encountering ENFILE

Check system-wide file handles, the number of processes on the node, and other workloads. Another process may be holding a large number of files/sockets.

Coordinate with node administrators to evaluate system-wide limits and kernel capacity. Do not raise the system-wide limit without understanding total memory/kernel resources and what processes could consume.

### 12.3. Return Errors Controlledly

When unable to open a new file or socket, the application should return an appropriate retryable error, avoid immediate infinite retries, reduce admission/concurrency if a dependency or FD budget is saturated, keep logging/metrics minimal, and avoid opening unnecessary diagnostic files.

## 13. Windows Handles and Platform Differences

On Windows, `HANDLE` is an opaque value representing many types of kernel objects. File handles, process handles, thread handles, events, and registry keys can all be reflected in a process's handle count. Sockets use `SOCKET` and the Winsock API.

Therefore:

- A process's handle count is not equivalent to a POSIX file descriptor count.
- `RLIMIT_NOFILE` and `EMFILE`/`ENFILE` are POSIX/Linux concepts and do not apply directly.
- `CloseHandle()` and `closesocket()` have their own contracts.
- Some Java APIs hide these differences, but objects still must be closed according to their lifecycle.

You can use Process Explorer, Handle, or corresponding OS tools to inspect open handles and the objects being held. On Windows, examine handle count, file handles, and socket resources separately if the tool supports it.

## 14. Monitoring and Alerting

Recommended metrics:

- Open FDs/handles per process.
- Soft/hard limit and FD utilization ratio.
- Socket count by state if measurable.
- Active/idle connections in each pool.
- Open file streams/channels per component.
- Open/close counts and resource open errors.
- `EMFILE`/`ENFILE` or equivalent error counts.
- Count of deleted files that remain open.
- Number of tasks holding resources and hold duration.
- Watcher, pipe, and event-loop descriptor counts.

An alert can be based on the ratio:

    FD utilization = open FD / soft limit

Alert thresholds should be based on baseline and headroom. For example, alert when exceeding 70% over a sustained period or when rising continuously even while traffic is not increasing. Do not alert only at 100%, because by then the process may already be unable to open logs or recovery sockets.

### 14.1. Per-Component Metrics

If FDs are measured only at the process level, identifying the owner is difficult. You can instrument wrappers managing files/sockets or pools to record the number of open resources per component.

Avoid high-cardinality labels such as full file paths or request IDs. Use component name, resource type, and pool name; path details can reside in controlled logs.

### 14.2. Correlating with Other Resources

FD exhaustion can appear alongside thread leaks or connection pool saturation. Monitor thread count, heap/off-heap and RSS, connection pool active/pending/idle, request concurrency and queue depth, CPU/I/O wait, container memory, and node-level resource pressure in parallel.

A process opening too many sockets can simultaneously increase FDs, kernel memory, socket buffers, and waiting tasks.

## 15. Common Mistakes

1. Counting only regular files and forgetting sockets, pipes, `eventfd`, or watchers.
2. Thinking an FD is a file path or file content.
3. Thinking closing one FD always closes the open-file description even when other descriptors still reference it.
4. Using the shell's limit to conclude the JVM process's limit.
5. Confusing `EMFILE` with `ENFILE`.
6. Raising `nofile` without finding the FD leak or calculating host capacity.
7. Using GC/`Cleaner` instead of deterministic close.
8. Forgetting to close `Files.lines()`, `DirectoryStream`, or file-backed streams.
9. Closing sockets after every request even though a connection pool needs to retain them for reuse.
10. Returning pooled connections via the wrong API or leaving response bodies unclosed.
11. Closing a channel while an async operation is still using it.
12. Failing to sum FDs across pools and replicas.
13. Ignoring deleted files whose descriptors are still open.
14. Looking at a single snapshot instead of trends over time.
15. Running `strace`/`lsof` tracing too long without evaluating overhead.
16. Applying Linux limits directly to Windows `HANDLE`s.

## 16. Review and Operations Workflow

When designing or investigating FDs, verify:

1. List all resource types that can be opened: files, sockets, pipes, watchers, event loops, and native handles.
2. Identify the owner of every stream/channel/socket.
3. Use try-with-resources or an explicit close lifecycle.
4. Check every exception, timeout, cancellation, and shutdown branch.
5. Determine which wrapper closes the underlying resource.
6. Verify async operations do not use resources after `close`.
7. Read the actual `RLIMIT_NOFILE` of the process.
8. Check system-wide file handle capacity on Linux.
9. Build a budget based on pool sizes, peak concurrency, replicas, and headroom.
10. Set admission/concurrency limits so too many resources cannot be opened simultaneously.
11. Monitor open count, close count, utilization, and `EMFILE`/`ENFILE` errors.
12. When suspecting a leak, classify `/proc/PID/fd` or use `lsof` to find the growing group.
13. Use controlled syscall tracing to pinpoint unbalanced opens/closes.
14. Test peak load, deployments, log rotation, uploads, and shutdown.
15. Verify the FD count stabilizes after the workload finishes.

File descriptors and handles are finite process resources. Proper management requires knowing which types of resources are open, who owns them, and when they must be closed. Calculate limits based on total files, sockets, pipes, watchers, and connection pools; verify actual process limits; and monitor open/close trends. When the FD budget is tied to admission control and a clear lifecycle, the application avoids `EMFILE`/`ENFILE` and maintains resilience as load increases.
