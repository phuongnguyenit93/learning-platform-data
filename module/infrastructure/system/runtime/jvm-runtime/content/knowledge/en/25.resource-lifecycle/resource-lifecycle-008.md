# File Descriptor, Connection, and Operating System Resource Limits

A Java process can have plenty of heap memory left and still fail to open a file, create a socket, or accept another connection. The reason is that the process and operating system manage many finite resources outside the Java heap: file descriptors, sockets, TCP ports, connection pools, native memory, threads, and handles. The garbage collector neither raises these limits nor fixes resource leaks automatically.

On Linux and Unix-like systems, a file descriptor (FD) is a small non-negative integer representing an open resource inside a process. Files, sockets, pipes, and several kernel objects can all be accessed via FDs. On Windows, the common model uses kernel handles and socket handles; the terminology and inspection tools differ, yet the principle is the same: operating system resources are finite and require explicit lifecycles.

This lesson helps you understand limits at the process, user, and system levels; distinguish FD limits from TCP port exhaustion and connection-pool exhaustion; calculate connection budgets; configure Java timeouts, close paths, and backpressure; and diagnose issues using Linux/Windows tools and JVM diagnostics.

After this lesson, you will be able to:

- Explain how file descriptors and handles are used by a process.
- Distinguish soft/hard `RLIMIT_NOFILE`, system-wide limits, and container limits.
- Recognize common TCP states such as `ESTABLISHED`, `TIME_WAIT`, and `CLOSE_WAIT`.
- Distinguish FD exhaustion, ephemeral port exhaustion, listen backlog overload, and connection pool exhaustion.
- Build an FD/socket/connection budget for a Java service.
- Use try-with-resources, timeouts, connection pools, and admission control to bound resources.
- Investigate using `/proc`, `lsof`, `ss`, `netstat`, PowerShell, and JVM diagnostics.
- Establish a runbook for handling "Too many open files" and connection exhaustion errors.

## 1. Operating System Resources Used by a Java Process

Java APIs abstract away many OS details, yet I/O operations still consume real resources.

| Resource | Examples | Limits or Risks |
|---|---|---|
| File descriptor/handle | Files, logs, sockets, pipes | Process or OS runs out of open slots |
| TCP connection | HTTP client, JDBC, server socket | FDs, ports, memory, peer capacity |
| Ephemeral port | Temporary port for outbound connections | Port range and TCP tuple exhaustion |
| Listen backlog | Connections waiting to be accepted | Queue fills up; clients retry or time out |
| Native memory | Direct buffers, JNI, TLS | Native allocation failure or RSS growth |
| OS thread | Platform threads, native workers | Thread/process limits, native stack memory |
| Kernel socket buffers | Send/receive buffers | Kernel memory pressure |
| Connection pool slot | JDBC/HTTP client pool | Requests queue or time out when pool is full |

These limits are relatively independent. For example, raising `RLIMIT_NOFILE` lets the process open more sockets, yet does not increase database capacity or the number of available ephemeral ports.

### 1.1. Free Heap Does Not Mean Free FDs

A process can have:

- Heap used at only 40%.
- Stable GC pauses.
- Moderate CPU usage.
- Yet opening a new file fails because it hit `RLIMIT_NOFILE`.

This is not a heap allocation issue. Increasing `-Xmx` will not fix file descriptor exhaustion.

### 1.2. Virtual Threads Do Not Eliminate OS Limits

Virtual threads make managing concurrency of I/O-waiting tasks more efficient in many cases. However, every open socket still requires kernel resources and normally one FD/handle. Creating too many outbound connections can still exhaust FDs or ephemeral ports.

## 2. File Descriptors on Linux/Unix

A file descriptor is an index in the process's descriptor table. Common FDs include:

- `0`: standard input.
- `1`: standard output.
- `2`: standard error.
- Higher FDs: files, sockets, pipes, event descriptors, and other resources.

FDs are process-local. Two processes can both hold FD 12 while pointing to completely different resources.

### 2.1. An FD Is Not a Filename

Calling `open()` makes the kernel create an open file description and return an FD. The FD is a reference in the process table to that kernel object. A path can be renamed or unlinked while the FD stays open.

Therefore, listing files in a directory does not reveal how many file handles a process is holding.

### 2.2. An FD Can Represent a Socket

On Linux, sockets are also accessed through file descriptors. Thus, a process opening many HTTP connections consumes FDs just as it does when opening many files.

Running `lsof -p <pid>` can display regular files, sockets, pipes, and many other FD types.

### 2.3. When Is an FD Released?

When an application calls close on the corresponding resource, the FD is typically removed from the process descriptor table. If multiple FDs or processes reference the same underlying open file description, kernel resources are only released when the final reference closes.

Do not rely on Java wrapper objects becoming unreachable as an FD-closing mechanism. Always call close per ownership contracts.

## 3. Soft Limits and Hard Limits: RLIMIT_NOFILE

On Linux, the per-process FD limit is usually represented by `RLIMIT_NOFILE`.

- **Soft limit:** the active threshold enforced on the process when opening FDs.
- **Hard limit:** the ceiling to which an unprivileged process can raise its soft limit.

Check in a shell:

~~~bash
ulimit -Sn
ulimit -Hn
~~~

Set the soft limit in the current shell (if allowed by the hard limit):

~~~bash
ulimit -n 65535
~~~

This applies only to the shell and child processes launched from it. It does not automatically alter an already-running Java process or a service managed by systemd.

### 3.1. Checking Limits of a Specific Process

~~~bash
cat /proc/<pid>/limits
~~~

Look for `Max open files`. This is more direct evidence than `ulimit` in your current terminal, since your interactive shell may have different limits than the service process.

### 3.2. Changing Limits via systemd

For services managed by systemd, configure the unit or a drop-in:

~~~ini
[Service]
LimitNOFILE=65535
~~~

After changing the unit, reload systemd and restart the service per your environment's operational procedures. Re-check `/proc/<pid>/limits` after the new process starts.

Do not blindly set enormous limits. Every open FD still consumes kernel resources and memory. Pick limits based on capacity, actual usage, and system constraints.

### 3.3. System-Wide Limits

Linux also enforces system-wide file handle limits. Inspect them with:

~~~bash
cat /proc/sys/fs/file-nr
cat /proc/sys/fs/file-max
~~~

`file-max` relates to the maximum number of file handles allocated system-wide. `file-nr` reports allocated handles, unused-but-allocated handles as reported by the kernel, and the maximum limit; exact fields depend on the kernel version.

Distinguish:

- `RLIMIT_NOFILE`: per-process limit.
- `fs.file-max`: system-wide file handle limit.

Raising a process limit will not fix a kernel hitting its system-wide limit.

## 4. Container and Process Limits

In containers, distinguish limits visible inside the container from host-level limits.

Relevant limit groups include:

- Process RLIMITs.
- cgroup memory limit.
- cgroup PID limit.
- CPU quota.
- Network namespace and port range.
- File descriptors and kernel resources on the host.

### 4.1. PID Limits Are Not FD Limits

The cgroup PID controller bounds how many tasks/processes a cgroup can create. On Linux, threads also count toward task counts in many PID-controller contexts.

An application can hit the PID limit when creating too many platform threads even with plenty of FDs left. Conversely, it can exhaust FDs with a low thread count.

### 4.2. Memory Limits and Native Memory

Container memory limits account for memory tracked by cgroup accounting, not just the Java heap. Native memory, thread stacks, direct buffers, metaspace, and certain kernel-accounted memory can trigger an OOM kill even when `-Xmx` has not been reached.

### 4.3. Checking from Inside a Container

~~~bash
cat /proc/self/limits
cat /proc/self/cgroup
cat /proc/self/status
~~~

With cgroup v2, files like `memory.max`, `pids.max`, and `cpu.max` may reside under the corresponding cgroup mount point. Exact paths depend on the container runtime and namespace.

Do not read one hardcoded path assuming every cluster uses the same layout. Determine the process's cgroup path before drawing conclusions.

## 5. TCP Connections and Socket Lifecycle

A TCP connection is identified by a 4-tuple:

- Source IP.
- Source port.
- Destination IP.
- Destination port.

With TCP, a process can open many connections to the same server as long as the 4-tuples differ and resource limits allow.

### 5.1. Common TCP States

| State | General Meaning | What to Check |
|---|---|---|
| `LISTEN` | Server socket waiting for connections | Accept loop, backlog, server capacity |
| `SYN-SENT` | Client sent SYN and awaits response | Network, firewall, peer availability |
| `SYN-RECV` | Server received SYN and awaits handshake completion | SYN backlog, traffic bursts |
| `ESTABLISHED` | Connection established | Active/idle connections and pool usage |
| `FIN-WAIT-1/2` | Local endpoint in the middle of closing | Close sequence and peer behavior |
| `CLOSE-WAIT` | Peer closed; local application has not closed the socket | Did the application forget to close? |
| `LAST-ACK` | Waiting for final FIN acknowledgement | TCP close progression |
| `TIME-WAIT` | Endpoint waiting to ensure safe TCP close | Connection churn, port reuse, traffic pattern |

A TCP state is a protocol state, not automatic proof of an application leak. Cross-check the socket owner, duration, and code lifecycle.

### 5.2. CLOSE_WAIT

`CLOSE_WAIT` typically appears when the peer sent FIN and the local TCP stack received it, yet the local application has not closed the socket. If `CLOSE_WAIT` counts climb steadily and persist long, check:

- Code paths failing to call close.
- Unclosed reader/writer wrappers.
- Connections retained in collections or `ThreadLocal`.
- Exception paths skipping cleanup.
- Pools/clients failing to release connections.

A small number of brief `CLOSE_WAIT` sockets during normal processing is normal; uncontrolled growth in count and age is the issue.

### 5.3. TIME_WAIT

`TIME_WAIT` is a normal part of the TCP lifecycle after an endpoint initiates an active close in certain close sequences. It handles stray old segments and prevents old connections from colliding with new ones.

Many `TIME_WAIT` sockets do not necessarily indicate an FD leak in the application; a socket already closed by the process can still have kernel-maintained TCP state. However, high connection churn can put pressure on port ranges and kernel state.

Do not disable or shorten `TIME_WAIT` arbitrarily. First inspect connection reuse, keep-alive, pool behavior, and traffic patterns.

## 6. Ephemeral Ports and Outbound Connection Exhaustion

When a client opens an outbound TCP connection without binding a specific source port, the OS typically chooses an ephemeral port from a configured range.

On Linux, view the port range:

~~~bash
cat /proc/sys/net/ipv4/ip_local_port_range
~~~

If an application repeatedly opens and closes connections to the same destination, tuples and `TIME_WAIT` states can restrict port reuse for a period. Creating new connections can then fail even while the process still has plenty of FDs.

### 6.1. Symptoms of Port Exhaustion

You may see:

- Bind or connect failures citing unavailable addresses/ports.
- Connection creation failing during traffic spikes.
- Many sockets in `TIME_WAIT`.
- High outbound connection counts.
- Connect failing even though FD counts are below the process limit.

Exact error messages depend on the OS, network stack, client library, and scenario.

### 6.2. Connection Reuse

HTTP keep-alive and connection pooling reuse TCP connections rather than opening a fresh connection for every request.

For databases, a connection pool maintains a bounded set of physical connections and lends/returns them to requests.

Connection reuse can reduce:

- TCP handshake overhead.
- TLS handshake overhead.
- Connection churn and `TIME_WAIT`.
- Ephemeral port pressure.
- Pressure on downstream accept queues.

However, an overly large pool can overload downstream services. Reuse must go hand-in-hand with proper pool sizing, idle timeouts, max lifetimes, and health checks.

## 7. Listen Backlog and Accept Loops

A server socket has a queue for connections waiting to be accepted by the application. In Java, a server can create a socket with a backlog:

~~~java
ServerSocket server = new ServerSocket(port, 256);
~~~

The backlog is a hint/requested limit for pending connections; the actual effective limit depends on the OS and kernel settings.

### 7.1. Backlog Is Not Worker Pool Size

The backlog holds connections awaiting `accept` temporarily. The worker pool processes connections/requests after the application accepts them. These are two different limits:

- Backlog too small: connection bursts may be dropped or retried before accept.
- Worker pool too small: the application accepts connections but cannot process them fast enough.
- Dependency pool too small: requests enter workers but stall waiting on database/HTTP clients.

### 7.2. Linux Backlog Settings

Related settings include:

~~~bash
cat /proc/sys/net/core/somaxconn
cat /proc/sys/net/ipv4/tcp_max_syn_backlog
~~~

`somaxconn` caps the accept backlog allowed by kernel configuration. `tcp_max_syn_backlog` relates to the queue of connections that have not completed the handshake. Exact behavior depends on kernel version and syncookie settings.

Do not raise the backlog mechanically. If the application cannot accept/handle fast enough, a larger backlog merely lengthens queue wait times and retains more state.

### 7.3. The Accept Loop Must Keep Making Progress

The server must accept connections promptly and hand off work to a bounded executor. If the accept loop blocks by handling requests inline or waiting on dependencies, the backlog can fill up.

A common design:

1. Accept the connection.
2. Apply admission control.
3. Dispatch processing to an appropriate executor.
4. Set timeouts and connection limits.
5. Close the socket when finished or cancelled.

## 8. Connection Pools Are an Independent Limit

A service can still have FDs and ephemeral ports yet fail to borrow a connection from a JDBC or HTTP pool.

Key metrics:

- Maximum pool size.
- Active/borrowed connections.
- Idle/available connections.
- Pending/waiting borrowers.
- Acquire latency.
- Usage duration.
- Timeouts/rejections.

### 8.1. JDBC Pools

If a pool has a maximum of 40 connections, up to roughly 40 borrowed connections can be active simultaneously per configuration. Additional requests must wait or time out.

When `Connection.close()` is called on a pooled connection, the connection is normally returned to the pool instead of closing the physical TCP connection immediately.

### 8.2. HTTP Client Pools

An HTTP client can limit:

- Total connections.
- Connections per route/host.
- Concurrent requests per connection with HTTP/2.
- Pending requests.
- Connection acquisition timeout.

Do not equate one "HTTP connection" with one request in all cases. HTTP/2 can multiplex multiple streams over a single TCP connection.

### 8.3. Connection Pools Are Not Infinite Queues

When a pool runs out of slots, determine:

- How long do requests wait?
- Is the pending queue bounded?
- On overload, do we reject or load shed?
- Are timeouts propagated from request deadlines?
- Do retries amplify pressure?

A pool with an unbounded pending queue turns resource exhaustion into latency spikes and heap growth.

## 9. Budgeting File Descriptors and Connections

Before setting limits, estimate resource usage for a single instance.

Illustrative budget example:

| Component | Estimated FDs |
|---|---:|
| stdin/stdout/stderr, runtime, and log files | 30 |
| HTTP server listening sockets | 4 |
| JDBC connections | 40 |
| Outbound HTTP connections | 120 |
| DNS/metrics/tracing/other sockets | 30 |
| Files, pipes, and transient operations | 80 |
| Estimated baseline/peak total | 304 |
| Reserve for bursts, log rotation, and diagnostics | 196 |
| Illustrative target limit | 500 |

These numbers are examples only. Measure the actual process, account for instance counts and traffic peaks, and choose an appropriate reserve.

### 9.1. Budget Formula

One budgeting approach:

~~~text
FD_budget =
    runtime_and_logs
  + inbound_listeners_and_connections
  + outbound_http_connections
  + database_connections
  + files_and_pipes
  + transient_and_diagnostic_reserve
~~~

Set the process limit above the expected peak with a reasonable buffer. Do not set the limit equal to the baseline; log rotation, deployment overlap, traffic spikes, and diagnostics may require extra FDs.

### 9.2. Multiply by Instance Count

If each instance opens up to 40 DB connections and a deployment runs 8 instances, the database may face up to 320 connections from this service alone, excluding other services, migrations, admin tasks, and monitoring.

Calculate downstream capacity:

~~~text
total_possible_connections =
    max_connections_per_instance * max_instance_count
~~~

Account for rolling deployments when old and new replicas run concurrently. Per-instance pool sizes must fit system-wide capacity.

### 9.3. Little's Law and Concurrency

Little's Law:

\[
L = \lambda W
\]

Where:

- \(L\): average number of requests in the system.
- \(\lambda\): average throughput / arrival rate.
- \(W\): average time a request spends in the system.

For example, if the arrival rate is 200 requests/second and average connection hold time is 0.1 seconds, the average concurrent connections under that workload is approximately:

\[
L = 200 \times 0.1 = 20
\]

This is average steady-state concurrency, not the maximum pool size to configure. Account for bursts, tail latency, transaction durations, and downstream limits.

### 9.4. Enforce Limits at the Right Layer

- FD limits protect the process from opening too many OS handles.
- Connection pools bound specific resources.
- Admission control bounds total in-flight requests.
- Rate limiters bound request rates to dependencies.
- Timeouts bound wait durations.
- Backpressure/load shedding handles offered load exceeding capacity.

Never rely on a single limit to solve every form of exhaustion.

## 10. Java APIs: Proper File and Socket Lifecycle Management

### 10.1. File I/O

~~~java
import java.io.BufferedReader;
import java.nio.file.Files;
import java.nio.file.Path;

static long countLines(Path path) throws java.io.IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        long count = 0;
        while (reader.readLine() != null) {
            count++;
        }
        return count;
    }
}
~~~

Try-with-resources closes the reader on both success and exception paths. The reader wrapper closes the underlying stream/file resource per the API contract.

### 10.2. Outbound Sockets with Connect/Read Timeouts

~~~java
import java.net.InetSocketAddress;
import java.net.Socket;
import java.io.IOException;

static void connect(String host, int port) throws IOException {
    try (Socket socket = new Socket()) {
        socket.connect(new InetSocketAddress(host, port), 1_000);
        socket.setSoTimeout(2_000);
        // Send/receive data per protocol.
    }
}
~~~

`connect(..., timeout)` bounds connection establishment time. `setSoTimeout()` sets the timeout on blocking socket reads. These two timeouts are not an overall deadline for the entire request.

### 10.3. HTTP Client

With Java's `HttpClient`, you can configure connect and request timeouts:

~~~java
import java.net.URI;
import java.net.http.*;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://example.invalid/health"))
        .timeout(Duration.ofSeconds(2))
        .GET()
        .build();

HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());
~~~

In real applications, reuse `HttpClient` instead of creating a new client per request so connection reuse works. Read the body and close/release stream bodies per contract when using streaming body handlers.

### 10.4. JDBC

~~~java
try (var connection = dataSource.getConnection();
     var statement = connection.prepareStatement(
             "select id from orders where id = ?")) {
    statement.setLong(1, orderId);
    try (var result = statement.executeQuery()) {
        if (result.next()) {
            return result.getLong(1);
        }
    }
}
~~~

The connection returns to the pool on close. Do not hold a connection while waiting on an HTTP call unrelated to the transaction.

## 11. Admission Control and Backpressure

Virtual threads allow creating many waiting tasks, yet ingress should never admit unbounded requests. Total in-flight work must be bounded.

### 11.1. Limiting Requests Before Creating Tasks

~~~java
import java.util.concurrent.*;

final class RequestAdmission implements AutoCloseable {
    private final Semaphore permits = new Semaphore(500);
    private final ExecutorService executor =
            Executors.newVirtualThreadPerTaskExecutor();

    boolean submit(Runnable task) {
        if (!permits.tryAcquire()) {
            return false;
        }

        try {
            executor.submit(() -> {
                try {
                    task.run();
                } finally {
                    permits.release();
                }
            });
            return true;
        } catch (RuntimeException e) {
            permits.release();
            throw e;
        }
    }

    @Override
    public void close() {
        executor.close();
    }
}
~~~

This illustrates an admission gate. Production code must define the HTTP rejection status, metrics, shutdown behavior, and ensure task lifecycles are managed.

### 11.2. Limiting Each Dependency

You can use semaphores or pools to bound specific databases or APIs. A request may pass admission yet still wait for a concrete resource. Set timeouts on permit acquisition and propagate request deadlines.

### 11.3. Avoid Stacked Unbounded Queues

If the ingress queue, executor queue, and connection-pool pending queue are all unbounded, requests can wait across multiple layers, holding payloads/contexts and expiring before work even starts.

Pick an explicit overload strategy:

- Reject early.
- Bound queues.
- Time out acquisitions.
- Shed load per tenant/route.
- Retry with budgets and backoff.
- Shed load when dependencies are overloaded.

## 12. Diagnostics on Linux

When a service hits file-open or socket-creation errors, collect data from the right PID.

### 12.1. Checking Process Limits

~~~bash
cat /proc/<pid>/limits
~~~

Look up `Max open files` to inspect the running process's soft/hard limits.

### 12.2. Counting FDs

~~~bash
find /proc/<pid>/fd -maxdepth 1 -type l | wc -l
~~~

Detailed list:

~~~bash
ls -l /proc/<pid>/fd
~~~

An FD symlink can point to a file path, socket inode, pipe, or other resource.

### 12.3. Using lsof

~~~bash
lsof -p <pid>
lsof -p <pid> -a -i
lsof -p <pid> | wc -l
~~~

Group by resource type:

~~~bash
lsof -p <pid> | grep TCP
lsof -p <pid> | grep REG
~~~

Output may be restricted by permissions and namespaces. Some FDs may disappear while the snapshot is being gathered.

### 12.4. Inspecting Socket States

~~~bash
ss -tanp
ss -tan state established
ss -tan state close-wait
ss -tan state time-wait
ss -s
~~~

`-t` filters TCP, `-a` shows both listening and non-listening sockets, `-n` skips name resolution, and `-p` shows processes when permitted. Verify flags for your version of `ss`.

### 12.5. Inspecting Port Range and Backlog

~~~bash
cat /proc/sys/net/ipv4/ip_local_port_range
cat /proc/sys/net/core/somaxconn
cat /proc/sys/net/ipv4/tcp_max_syn_backlog
~~~

These are current kernel configuration values. Do not change them before identifying the bottleneck and host-wide impact.

### 12.6. Monitoring System-Wide File Handles

~~~bash
cat /proc/sys/fs/file-nr
cat /proc/sys/fs/file-max
~~~

Compare usage against the system-wide limit. If only one process hits `RLIMIT_NOFILE`, fix that process's usage or limit. If the host exhausts global handles, identify the top consuming processes and coordinate host operations.

## 13. Diagnostics on Windows

Windows uses kernel handles and socket resources with its own tooling.

### 13.1. Process Handle Count

PowerShell:

~~~powershell
Get-Process -Id 12345 | Select-Object Id, ProcessName, HandleCount, Threads, WorkingSet64
~~~

`HandleCount` is the handle count held by the process as reported by Windows; it does not directly equal the TCP connection count.

### 13.2. Inspecting TCP Connections

~~~powershell
Get-NetTCPConnection -OwningProcess 12345 |
    Group-Object State |
    Select-Object Name, Count
~~~

Details:

~~~powershell
Get-NetTCPConnection -OwningProcess 12345 |
    Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State
~~~

Or:

~~~powershell
netstat -ano
netstat -ano | findstr 12345
~~~

### 13.3. GUI Tools

- Process Explorer: inspect handles and objects held by a process.
- TCPView: observe TCP endpoints and states.
- Resource Monitor: view network activity and connections.
- Performance Monitor: track process handle counts and system counters.

Do not directly equate Windows `HandleCount` with Linux FD counts; the two operating systems have different semantics and object types.

## 14. JVM Diagnostics and Resource Usage

The JVM provides visibility into part of resource usage, but does not replace OS-level inspection.

### 14.1. Native Memory Tracking

If the JVM was started with NMT:

~~~bash
jcmd <pid> VM.native_memory summary
~~~

NMT shows several JVM-managed native memory categories such as Thread, Class, Code, GC, and Internal. It is not a general counter for all FDs, sockets, or kernel resources, and incurs mode-dependent overhead.

### 14.2. Thread Count and Stacks

~~~bash
jcmd <pid> Thread.print
jcmd <pid> VM.flags
~~~

Platform threads consume OS threads and native stacks. Increasing thread count raises native memory and OS task count. Virtual threads reduce the need for one OS thread per waiting task, yet do not eliminate socket, FD, and downstream connection limits.

### 14.3. Heap and GC

~~~bash
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram
~~~

Heap diagnostics check object retention and memory pressure. If FD count climbs while heap remains flat, a resource leak can still be occurring.

## 15. Identifying Failures from Symptoms

| Symptom / Error | Likely Cause | Evidence to Collect |
|---|---|---|
| `Too many open files` / `EMFILE` | Process hit FD limit | `/proc/<pid>/limits`, FD count, `lsof` |
| `ENFILE` | System hit file handle limit | `file-nr`, `file-max`, per-process usage |
| Socket creation/connect fails while FDs remain | Port exhaustion or network constraint | TCP states, ephemeral range, connect errors |
| Rising `CLOSE_WAIT` sockets | Application not closing sockets | Socket owner, close paths, thread dumps |
| Many `TIME_WAIT` sockets | Connection churn or close pattern | Outbound rate, keep-alive, tuple distribution |
| JDBC acquire timeout | Pool out of connections or slow DB | Active/idle/pending, usage duration, DB metrics |
| HTTP pool pending growing | Pool/route capacity or downstream latency | Pool metrics, per-host limits, remote latency |
| Server drops connections during bursts | Accept backlog or handler capacity | Listen queue, accept loop, worker saturation |
| Thread creation failed | OS PID/thread limit or native memory | Thread count, cgroup pids, native memory, `-Xss` |
| Stable heap but growing RSS | Native memory or OS resources | NMT, direct buffers, process maps, container metrics |

One symptom can have multiple causes. For instance, `Too many open files` may stem from a leak, a low limit, a legitimate connection burst, or other processes inside the same container depending on how limits apply.

## 16. Runbook for Investigating "Too many open files"

Follow these steps in order to separate usage, limits, and resource types.

### Step 1: Identify the PID and Exact Error

Record:

- PID / process / container.
- Timestamp and stack trace.
- Failing API: file open, socket accept, connect, or logging.
- Traffic level and replica count at failure time.

### Step 2: Read the Exact Process Limits

~~~bash
cat /proc/<pid>/limits
~~~

Do not rely on `ulimit -n` in an arbitrary shell as sole evidence.

### Step 3: Count and Categorize FDs

~~~bash
ls -l /proc/<pid>/fd
lsof -p <pid>
~~~

Look for repeating groups of sockets, files, pipes, and descriptors. Determine whether FDs grow with requests or stay steady.

### Step 4: Separate Leaks from Legitimate Load

Sample FD counts over time:

- While the service is idle.
- Under normal traffic.
- During peak traffic.
- After traffic subsides.

If counts return to baseline, usage may reflect normal load. If counts climb steadily after every batch without dropping, suspect a leak or unreleased pool resources.

### Step 5: Inspect Socket States and Pool Metrics

~~~bash
ss -tanp
~~~

Correlate:

- `ESTABLISHED` connections.
- `CLOSE_WAIT`.
- `TIME_WAIT`.
- Listening sockets.
- JDBC/HTTP active and pending connections.

### Step 6: Fix Lifecycles or Capacity

- Close resources on all success and exception paths.
- Reuse HTTP clients and connection pools.
- Bound concurrency and connection counts.
- Set acquire/read/connect timeouts.
- Increase FD limits if usage is legitimate and the host has capacity.

### Step 7: Verify After Fixing

Re-run the workload and verify FD counts, socket states, pool metrics, error rates, and latency. Never conclude an issue is fixed merely because a restart cleared the error.

## 17. Lab A — Tracking File Descriptors of a Java Process

Create a program that opens many files and retains the streams in a collection. This is an intentional leak lab; run it only in a test environment.

~~~java
import java.io.FileInputStream;
import java.util.ArrayList;
import java.util.List;

public final class DescriptorLab {
    private static final List<FileInputStream> OPEN =
            new ArrayList<>();

    public static void main(String[] args) throws Exception {
        String path = args[0];
        int count = Integer.parseInt(args[1]);

        for (int i = 0; i < count; i++) {
            OPEN.add(new FileInputStream(path));
            if (i % 50 == 0) {
                System.out.println("opened=" + OPEN.size());
            }
        }

        System.out.println("pid=" + ProcessHandle.current().pid());
        Thread.sleep(120_000);
    }
}
~~~

Run:

~~~bash
javac DescriptorLab.java
java DescriptorLab ./sample.txt 500
~~~

In another terminal:

~~~bash
ls -l /proc/<pid>/fd
find /proc/<pid>/fd -maxdepth 1 -type l | wc -l
lsof -p <pid>
~~~

### 17.1. Fixing the Program

Replace the retaining collection with:

~~~java
for (int i = 0; i < count; i++) {
    try (FileInputStream input = new FileInputStream(path)) {
        input.read();
    }
}
~~~

Re-run and compare FD counts. In the fixed version, the FD count does not grow linearly with the number of files processed.

## 18. Lab B — Creating Outbound Connections and Observing TCP States

Create a client opening sockets to a test server and holding connections for a period:

~~~java
import java.net.InetSocketAddress;
import java.net.Socket;
import java.util.ArrayList;
import java.util.List;

public final class SocketCountLab {
    public static void main(String[] args) throws Exception {
        String host = args[0];
        int port = Integer.parseInt(args[1]);
        int count = Integer.parseInt(args[2]);
        List<Socket> sockets = new ArrayList<>();

        try {
            for (int i = 0; i < count; i++) {
                Socket socket = new Socket();
                socket.connect(new InetSocketAddress(host, port), 1_000);
                sockets.add(socket);
                System.out.println("connected=" + sockets.size());
            }
            Thread.sleep(30_000);
        } finally {
            for (Socket socket : sockets) {
                try {
                    socket.close();
                } catch (Exception ignored) {
                    // Lab: continue closing remaining sockets.
                }
            }
        }
    }
}
~~~

Connect only to a lab server you control. Observe:

~~~bash
ss -tanp
lsof -p <pid> -a -i
~~~

After the client closes the sockets, the process FD count can drop right away while the kernel continues displaying some TCP states such as `TIME_WAIT` per the close sequence. This helps distinguish open process FDs from kernel-maintained TCP state.

## 19. Multi-Tier Connection Limits and Sizing

A service typically manages several types of connections:

~~~mermaid
flowchart TD
    A["Incoming clients"] --> B["Server accept / FD budget"]
    B --> C["Request admission"]
    C --> D["Application tasks"]
    D --> E["JDBC pool"]
    D --> F["HTTP client pool"]
    E --> G["Database capacity"]
    F --> H["Remote service capacity"]
~~~

Each tier has its own limit. Total request concurrency may exceed the number of DB connections, provided requests waiting for DB have timeouts and admission budgets.

### 19.1. Multi-Instance Capacity Example

Suppose:

- 6 replicas.
- JDBC max pool of 30 per replica.
- HTTP max connections of 80 per replica.

Total configured maximum connection capability:

~~~text
JDBC: 6 * 30 = 180
HTTP: 6 * 80 = 480
~~~

If a rolling deployment temporarily runs 8 replicas, JDBC connections can climb to 240. The database needs capacity for the entire application fleet, not just a single replica.

### 19.2. Reserve for Operational Activities

Do not consume the entire connection/FD budget on the request path. Reserve capacity for:

- Health checks.
- Metrics/tracing.
- Admin/diagnostic endpoints.
- Log rotation.
- Deployments/rolling restarts.
- DB migrations and operator access.

If a service consumes all database connections, health checks or background maintenance may also fail to acquire a connection.

## 20. Operational Principles

- Set FD limits based on peak usage plus reserve, not heap size.
- Monitor FD/handle counts over time.
- Reuse HTTP clients and connection pools.
- Bound connections according to downstream capacity.
- Configure connect, read, acquire, and request timeouts.
- Use try-with-resources and clear ownership.
- Keep queues bounded and apply backpressure.
- Avoid retry storms when dependencies are already overloaded.
- Distinguish `CLOSE_WAIT` from `TIME_WAIT`.
- Sum pool sizes across all replicas and rolling deployments.
- Verify cgroup and host limits inside containers.
- Never tune kernel TCP settings without evidence.

## 21. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| FD limits are heap limits | FDs are OS resources; raising `-Xmx` does not increase `RLIMIT_NOFILE` |
| `ulimit` in your terminal is the service's limit | Check `/proc/<pid>/limits` or process configuration |
| Raising `RLIMIT_NOFILE` fixes every connect error | It does not fix ephemeral port exhaustion, downstream capacity, or pool exhaustion |
| `TIME_WAIT` is always a socket leak | `TIME_WAIT` can persist after the process has already closed the socket |
| `CLOSE_WAIT` is the same as `TIME_WAIT` | `CLOSE_WAIT` usually indicates the peer closed while the local app has not closed yet |
| Raising the backlog always boosts throughput | A larger backlog does not make the application accept or handle requests faster |
| Per-instance pool size is system-wide capacity | Multiply by replica count and rolling-deployment overlap |
| Virtual threads need no connection limits | Sockets, FDs, and downstream dependencies remain finite |
| Pooled connection close always closes the physical connection | On pooled handles, close typically returns the lease to the pool |
| A heap dump is enough to diagnose FD exhaustion | You need OS FD/socket metrics and process limits |
| Process FD count equals total TCP states | Kernel TCP states like `TIME_WAIT` can exist after FDs are closed |
| Setting limits to infinity is safe | FDs and sockets still consume kernel memory and downstream resources |

## 22. Production Readiness Checklist

### Capacity

- [ ] Measured baseline FD/handle count after startup.
- [ ] Measured peak inbound and outbound connections.
- [ ] Calculated total JDBC/HTTP pool capacity across all replicas.
- [ ] Reserved headroom for logs, metrics, health checks, and diagnostics.
- [ ] Verified soft/hard `RLIMIT_NOFILE` of the actual service process.
- [ ] Verified cgroup PID, memory, and CPU limits.
- [ ] Confirmed database and remote service capacity.

### Lifecycle

- [ ] Files, sockets, channels, and JDBC resources have explicit close/release paths.
- [ ] Exception and cancellation paths perform cleanup.
- [ ] HTTP clients and connection pools are reused.
- [ ] Timeouts exist at connect, read, acquire, and request boundaries.
- [ ] Connections are never held while waiting on unrelated work.
- [ ] Shutdown is ordered and bounded by deadlines.

### Observability

- [ ] FD/handle count metrics or alerts are in place.
- [ ] Active/idle/pending connection metrics are collected.
- [ ] TCP states are tracked when needed.
- [ ] Alerts exist for pool acquisition timeouts.
- [ ] Process/container memory and thread metrics are collected.
- [ ] Thread dumps and JFR can be captured during incidents.
- [ ] Runbooks exist for `EMFILE`/`ENFILE` and connection exhaustion.

## Key Takeaways

File descriptors, sockets, TCP ports, connection pools, native memory, and OS threads are finite resources independent of the Java heap. On Linux, `RLIMIT_NOFILE` bounds FDs per process; `fs.file-max` relates to system-wide file handle limits. Always inspect the limits of the actual service process rather than inferring from your current shell. Containers also enforce separate memory, PID, and CPU limits.

Distinguish FD exhaustion from port exhaustion, backlog overload, and pool exhaustion. `CLOSE_WAIT` typically suggests the local application has not closed a socket after the peer closed; `TIME_WAIT` can persist after the process has already closed the socket. Connection reuse reduces churn, but pools must fit downstream capacity and replica counts.

Budget FDs/connections from baseline, peak workload, and reserve; multiply pool size by instance count and account for rolling deployments. Use try-with-resources, explicit close/release, timeouts, admission control, bounded queues, and backpressure. When investigating, combine process limits, `/proc/<pid>/fd`, `lsof`, `ss`, pool metrics, thread dumps, and JVM diagnostics. Raising limits only helps when usage is legitimate and the host/dependencies have capacity; it does not substitute for fixing resource leaks or overload design.
