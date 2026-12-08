# File Descriptor, Socket, and Native Memory Exhaustion

An Apache Tomcat instance can still have plenty of free Java heap yet stop accepting new requests, log **Too many open files**, fail to connect to the database, or be killed by the operating system without writing any Java stack trace. These symptoms usually point to resources **outside the Java heap**: file descriptors (FDs), TCP sockets, native/direct memory, thread stacks, and container memory limits. Mechanically raising `-Xmx` or `maxThreads` fails to fix them and can even make incidents worse.

This lesson belongs to the **Memory and JVM** chapter of module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, set in the context of Tomcat operating as a servlet container running Java web applications with Connectors, WAR deployments, JNDI, TLS, sessions, logging, and production workloads. The emphasis is on **identifying the exact exhausted resource, investigating across OS → JVM → Tomcat → application layers, mitigating safely, and fixing root causes**.

Hands-on examples use Linux and HotSpot/OpenJDK. Exact procfs paths, JVM properties, cgroups, and numbers vary by OS, version, JDK vendor, Tomcat Connector, and launch mechanism (systemd/Docker/Kubernetes). Always verify configuration examples against your real environment; never treat illustrative thresholds as production defaults.

## 1. Three Related Yet Distinct Resource Groups

| Resource | Measurement unit | Who allocates/manages? | Typical exhaustion symptoms |
|---|---|---|---|
| File descriptor | Open FD count per process | Linux kernel, process, and libraries | `Too many open files`, unable to open files or accept sockets |
| TCP/Unix socket | Connections/sockets by state, port, queue | Kernel TCP/IP stack and application | Connection refused/timeout/reset, rising `CLOSE_WAIT`, outbound connect failures |
| Native memory | Resident/committed/reserved bytes per counter | JVM, native libraries, kernel, cgroup | Native/direct/thread OOME, rising RSS, cgroup `OOMKilled` |

The three groups intersect: an open socket normally consumes **one FD** in its owning process; each socket incurs JVM and kernel memory costs; each thread requires a stack and native structures; buffers and file mappings raise RSS or cgroup memory. However:

- **Not every FD is a socket.** Log files, pipes, `eventfd`, `epoll`, and file streams also use FDs.
- **Not every socket in `TIME_WAIT` still holds a Tomcat FD.** The kernel retains TCP state after the application closes the descriptor.
- **Java heap does not reflect total native memory.** Metaspace, code cache, thread stacks, direct buffers, and library `malloc`s all push RSS up.
- **High native memory does not imply an FD leak.** A workload can hold constant FDs while accumulating direct buffers or thread stacks.
- **Spare FDs/sockets do not rule out network exhaustion.** NAT/conntrack, ephemeral ports, listen backlogs, or upstream services can be the bottleneck.

### Combined Incident Example

An upload API opens a `FileInputStream` and forgets to close it on an exception path. Open FDs climb per failed request; log handlers start failing to open files; Tomcat stops accepting sockets; clients see proxy 502s. Meanwhile, heap usage looks normal, fooling heap-only dashboards into reporting green health. In another incident, FD counts stay flat while thousands of connections hold oversized buffers, getting the container `OOMKilled`.

**Step one is always identifying which resource actually ran out**, rather than picking JVM flags from the final HTTP error code.

## 2. Which Layers Consume Resources?

~~~mermaid
flowchart TD
    C["Clients / load balancer"] --> N["Kernel network stack: listen backlog, TCP state"]
    N --> K["Socket FDs in Tomcat process"]
    K --> CO["Tomcat Connector: connections, buffers, worker threads"]
    CO --> S["Servlet / WebSocket / filters"]
    S --> O["Outbound HTTP / DB / cache / broker clients"]
    S --> F["File streams / multipart temp / logs / resources"]
    O --> K
    F --> D["FD table and filesystem"]
    CO --> M["Heap, direct/native buffers, thread stacks"]
    S --> M
    M --> G["RSS and cgroup memory limit"]
    N --> G
    K --> L["RLIMIT_NOFILE"]
~~~

Tomcat Connectors expose limits like **`maxConnections`**, **`acceptCount`**, and **`maxThreads`/Executor**, yet they cap **different things**:

| Limit | Primary effect | Is NOT |
|---|---|---|
| `maxConnections` | Connections the Connector manages per version/protocol | Total JVM FDs |
| `acceptCount` | OS connection backlog queue when busy per Connector/OS semantics | Servlet business queue |
| `maxThreads` or `Executor` | Worker threads processing tasks per config | TCP connection count |
| `connectionTimeout`/`keepAliveTimeout` | Timeouts per connection/request phase | Universal deadline for all transactions and outbound sockets |
| `RLIMIT_NOFILE` | Maximum FDs a process is allowed to open | Limit solely for HTTP client connections |
| `-Xmx` | Maximum Java heap size | Total JVM/container RAM limit |
| cgroup `memory.max` | Memory charge ceiling for that cgroup | Java heap max |

With HTTP/1.1 keep-alive, an idle connection does not continuously occupy a worker thread; with WebSocket, sockets can persist for hours. HTTP/2 adds multiplexing, so **request count, stream count, connection count, and FD count are not 1:1**. Check real metrics rather than assuming one request = one thread = one FD.

## 3. What Is a File Descriptor?

On Linux, a process tracks open resources via non-negative integers like `0, 1, 2, 3...`, where `0/1/2` are normally `stdin`, `stdout`, and `stderr`. Other FDs may point to:

- Inbound TCP sockets on Tomcat HTTP/HTTPS Connectors.
- Outbound sockets to databases, Redis, HTTP APIs, message brokers.
- Log files opened by JULI, Logback, Log4j2, or apps.
- Content files, temp uploads, JARs/libraries, or mmap'd files.
- Pipes, `eventfd`, `epoll`, and runtime/event-loop internals.

The **per-process** cap is typically `RLIMIT_NOFILE`, split into an active *soft limit* and an upper *hard limit* up to which the process has authority to raise soft. Linux also enforces system-wide file-handle caps and kernel memory limits.

### Checking FDs of the Exact Tomcat PID

~~~bash
# Replace 12345 with the verified Tomcat PID.
ls -U /proc/12345/fd | wc -l
grep 'Max open files' /proc/12345/limits
grep -E 'FDSize|Threads|VmRSS|VmHWM' /proc/12345/status

# System-wide file handle limits/totals, interpreted per kernel version.
cat /proc/sys/fs/file-max
cat /proc/sys/fs/file-nr
~~~

**`FDSize` is not the open FD count**: it is the size of the allocated descriptor table. Counting entries in `/proc/PID/fd` closely approximates open descriptors at sampling time; it may fluctuate during listing. Running `ulimit -n` in an operator shell also **does not prove** the soft limit of an already-running Tomcat service.

For example, if a process has 7,600 open FDs against a soft limit of 8,192:

~~~text
7,600 / 8,192 x 100% = 92.77%
~~~

This signals shrinking headroom, **not yet proof of a leak**. A Tomcat serving many WebSocket sessions can legitimately hold many FDs. Classify FDs and monitor connection counts, traffic, and whether FDs drop when load subsides.

### Inspecting FD Types

~~~bash
# Output can reveal paths or peer IPs; inspect only in authorized environments.
ls -l /proc/12345/fd

# If lsof is installed:
lsof -nP -p 12345
~~~

The line count of `lsof` **does not necessarily equal the FD count** because it lists memory mappings, `cwd`, `root`, and non-numeric FD entries. To break down sockets/files/pipes accurately, filter by descriptor type or use an exporter that classifies them cleanly.

## 4. Exhaustion Errors: `EMFILE` and `ENFILE`

Classic errors:

~~~text
java.io.IOException: Too many open files
java.net.SocketException: Too many open files
~~~

On Linux, distinguish two error classes:

- **`EMFILE`:** the process hit its own allowed open descriptor limit.
- **`ENFILE`:** the system hit the kernel-wide open-file table/file-handle limit; multiple processes can suffer together.

In Java logs, the exception message is not always enough to distinguish the final `errno`; inspect **`/proc/PID/limits`, open FD count, and `file-nr`** across processes.

Cascading consequences:

1. Tomcat fails to accept new connections or open outbound sockets.
2. JDBC pools fail to open new database connections.
3. New log files fail to open or log rotation breaks.
4. Upload parsers fail to create temporary files.
5. Monitoring agents fail to read resources needed to emit metrics.
6. Proxies return 502/503/504 because they cannot reach the backend, even with spare Java heap.

**Not every HTTP 502 comes from FDs.** Proxies also hit DNS/TLS/routing/downstream timeouts; verify with Tomcat and OS evidence before concluding.

## 5. TCP Sockets and Key States

A socket is a communication endpoint; for TCP, connections have lifecycles and states managed by the kernel.

| State | Meaning | When worth attention? |
|---|---|---|
| `LISTEN` | Server socket awaiting incoming connections | Is port 8080/8443 listening on the right interface? |
| `SYN_RECV` | Server-side TCP handshake in progress | Unusual spikes alongside `ListenDrops`/retransmits |
| `ESTABLISHED` | Active TCP connection | Normal for keep-alive, WebSocket, and outbound pools |
| `CLOSE_WAIT` | Peer sent FIN; local side hasn't closed socket yet | Sustained growth per PID suggests slow cleanup/leak |
| `FIN_WAIT1`/`FIN_WAIT2` | Local side initiated close and awaits peer phase | Watch if sockets linger longer than expected |
| `TIME_WAIT` | Kernel retains post-close state per TCP rules | Can be high without any FD leak |
| `LAST_ACK` | Waiting for final ACK during close handshake | Prolonged growth warrants checking peer/network |

~~~bash
ss -s
ss -ltn '( sport = :8080 )'
ss -tan '( sport = :8080 or dport = :8080 )'
ss -tan state close-wait
ss -tan state time-wait

# Include processes where authorized; avoid sharing sensitive peer IPs.
ss -tnp
~~~

**Prolonged `CLOSE_WAIT`** usually means the local application still needs to close sockets, though a single `CLOSE_WAIT` snapshot does not prove a leak. **`TIME_WAIT`** is kernel-maintained post-close state per TCP rules; never count host-wide `TIME_WAIT` sockets as JVM FDs. Filter sockets by network namespace, PID, local/remote port, and timestamp.

### Seen from the Tomcat Connector

If an HTTP Connector manages many keep-alive connections, `ESTABLISHED` counts can far exceed running requests. For WebSocket, long-lived `ESTABLISHED` sockets are normal given heartbeats and memory/FD budgets. If `ESTABLISHED` grows while sessions stay flat, inspect HTTP keep-alives, outbound sockets, idle timeouts, auth handshakes, and exporter definitions.

## 6. Ephemeral Port Exhaustion, NAT/Conntrack, and Connection Churn

Tomcat also acts as a **TCP client** when calling databases, Redis, HTTP APIs, or brokers. An outbound connection is identified by the 4-tuple:

~~~text
(source IP, source port, destination IP, destination port)
~~~

If an app rapidly opens and closes TCP connections to the same destination, source ports on a namespace/IP or NAT mappings can run out. `TIME_WAIT` and active connections constrain port reuse per TCP/kernel rules.

~~~bash
cat /proc/sys/net/ipv4/ip_local_port_range

# Example checking connections to PostgreSQL on port 5432.
ss -tan '( dport = :5432 or sport = :5432 )'

# Kernel TCP counters; compare deltas over time.
cat /proc/net/netstat
cat /proc/net/snmp
~~~

High `TIME_WAIT` **does not automatically prove** ephemeral port exhaustion. Inspect local/remote 4-tuples, connection creation rates, port ranges, NAT/conntrack capacity, real connect errors, and connection pools. Behind proxies/Service Meshes/Kubernetes, conntrack or NAT gateways often exhaust before Tomcat FDs do.

Better remedies than tweaking TCP sysctls are **reusing HTTP/database connections**, sizing pools and concurrency sensibly, avoiding creating a fresh `HttpClient` per request, and bounding retries/backoff. Never tweak `tcp_tw_reuse`, `tcp_fin_timeout`, or force port reuse from legacy guides without understanding kernel versions and security/operational impacts.

## 7. Where Does JVM Memory Live Outside the Java Heap?

The JVM uses multiple memory regions. **Low heap used does not mean total process memory is safe.**

| Region | Function | Common metrics/tools |
|---|---|---|
| Java heap | GC-managed Java objects | `MemoryMXBean`, GC metrics, JFR, `jcmd` |
| Metaspace/class metadata | Class/classloader metadata and related structures | JMX `MemoryPool`, NMT |
| Code cache/JIT | Compiled machine code and metadata | JIT/code cache metrics, NMT |
| Java thread stacks & native thread data | Stacks/OS structures for threads | Thread count, `/proc`, NMT |
| Direct/native buffers | `ByteBuffer.allocateDirect`, NIO/TLS, and native libraries | `BufferPoolMXBean`, NMT, RSS |
| JNI and off-JVM `malloc` | Native libraries or frameworks with own allocators | Process RSS, `smaps`, native profilers |
| Memory-mapped files/libraries | `mmap` and file-backed pages | `/proc/PID/smaps_rollup`, `pmap` |
| Kernel socket memory | Kernel-managed TCP buffers/state | Kernel/cgroup/network metrics |

### Three Easily Confused Quantities

- **Reserved:** virtual address space or region set aside; may not consume RAM yet.
- **Committed:** memory committed by JVM/OS in some form; not necessarily fully resident.
- **Resident (RSS):** physical pages of the process currently in RAM; can include shared/file-backed pages.

Therefore:

~~~text
RSS != Java heap used
RSS != total NMT committed in all cases
VSZ/VIRT != real RAM consumed
~~~

Never subtract `RSS - heap used` and call the remainder a memory leak. Break down memory categories, compare against same-load baselines, and watch whether usage drops when requests/connections subside.

## 8. Direct Buffers and Off-Heap `OutOfMemoryError`

Tomcat uses NIO Connectors, TLS, and network buffers for transport. Applications may also call `ByteBuffer.allocateDirect` or native libraries. Direct buffers use native memory, can be capped by policies like `-XX:MaxDirectMemorySize` per HotSpot/JDK, and rely on runtime cleanup, references, and GC/cleaner cycles for reclamation.

Messages you may see:

~~~text
java.lang.OutOfMemoryError: Cannot reserve ... bytes of direct buffer memory
java.lang.OutOfMemoryError: Direct buffer memory
~~~

Exact wording varies by JDK; avoid matching fixed substrings to infer all causes. Errors can occur even with ample heap because direct-buffer budgets or available native memory ran dry.

### Direct Buffer Pool Metrics

Many JVMs expose `BufferPoolMXBean` to monitor buffer counts and used/capacity for pools like `direct` or `mapped`:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.printf("%s count=%d used=%d capacity=%d%n",
        pool.getName(), pool.getCount(),
        pool.getMemoryUsed(), pool.getTotalCapacity());
}
~~~

This is observation code, not a preset budget or alert. `BufferPoolMXBean` metrics **may omit native allocations** from Tomcat, TLS/JNI, or third-party libraries. If direct pool used stays flat while RSS climbs, inspect other regions instead of declaring there is no native-memory issue.

### Is Adjusting `MaxDirectMemorySize` Safe?

Never set `-XX:MaxDirectMemorySize` equal to the entire cgroup limit. Giving direct buffers too much alongside heap, metaspace, threads, and other native allocations can get the container `OOMKilled`. Setting it too low triggers `Direct buffer memory` errors before RAM is truly full. Measure peak direct usage, connections, message sizes, and headroom, then roll out changes via canary.

## 9. Thread Stacks and Native Thread Creation Errors

Each Java platform thread normally maps to an OS/native thread with associated resources. Spawning too many threads exhausts stack/structure memory or hits process/user/pids cgroup caps:

~~~text
java.lang.OutOfMemoryError: unable to create native thread
pthread_create failed (EAGAIN)
~~~

Possible causes go beyond "heap shortage":

- Unbounded thread creation by application spawning threads per request.
- Unstopped executors/background jobs after redeployments.
- Hitting cgroup `pids.max`, `RLIMIT_NPROC`, or thread/task caps.
- Insufficient native memory for thread stacks and structures.
- Container/host memory pressure or JVM permission/config restrictions.

~~~bash
# Linux thread count of the process.
grep -E '^Threads:' /proc/12345/status
ls /proc/12345/task | wc -l

# Cgroup v2 where applicable.
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.events

# Controlled JVM thread dump.
jcmd 12345 Thread.print
~~~

Cgroup files must belong to **Tomcat's exact cgroup**; never read host root cgroups and apply them to a container. Thread limits differ by JDK/platform, and virtual threads (where supported by app/JDK/Tomcat) differ from platform threads—though virtual threads **do not remove CPU costs, carrier thread stacks, or socket/FD limits**.

**Lowering `-Xss` reduces per-platform-thread stack reservation** yet increases `StackOverflowError` risk for deep call stacks; never shrink it recklessly just to fit more threads. Fix unbounded thread creation and manage Executor lifecycles instead.

## 10. Container `OOMKilled` vs Java `OutOfMemoryError`

In Kubernetes, a Pod can be killed by **kernel/cgroup OOM** before the JVM throws `OutOfMemoryError` or writes a heap dump. Distinguish:

| Case | Evidence | Investigation method |
|---|---|---|
| Java heap OOME | Java exception, heap used near `Xmx`, GC pressure | Policy-approved heap dump, allocation/class histogram, GC logs |
| Direct memory OOME | Direct-buffer exception | `BufferPoolMXBean`, `MaxDirectMemorySize`, native buffers |
| Metaspace OOME | `OutOfMemoryError: Metaspace` | Class count, classloader lifecycle, NMT |
| Native thread OOME | `unable to create native thread`, `pthread_create` failure | Thread count, pids cgroup, stacks, OS limits |
| Kernel/cgroup OOM kill | Container reports `OOMKilled`/SIGKILL, `memory.events` `oom_kill` climbs | cgroup `memory.current`/`max`, RSS, kernel logs, co-located processes |

Cgroup v2 example:

~~~bash
# Illustrative paths inside the target cgroup.
cat /proc/12345/cgroup
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.pressure
~~~

**`memory.current` is not Java heap used**; it reflects cgroup accounting (anonymous memory, file cache, kernel memory, and co-located cgroup processes). **`memory.max=max`** only shows that cgroup lacks a direct hard cap—ancestor cgroups or other caps may still apply.

Never assign 100% of container memory limit to `-Xmx`. Reserve room for direct buffers, metaspace, code cache, thread stacks, JVM native allocations, JNI, TLS, file-backed pages, and co-located consumers. Headroom percentages must be **measured per workload**, not guessed identically for every Tomcat.

## 11. RSS, `smaps`, and Native Memory Tracking

Observing a Linux process:

~~~bash
ps -p 12345 -o pid,rss,vsz,%mem,nlwp,etime,cmd
grep -E 'VmRSS|VmHWM|VmSwap|VmSize|Threads' /proc/12345/status

# If kernel/permissions allow.
cat /proc/12345/smaps_rollup
~~~

**`VmHWM`** is peak RSS observed via procfs. RSS can include file-backed/shared pages; never sum RSS across multiple JVMs as exact physical RAM if pages are shared.

### Enabling Native Memory Tracking (NMT)

On supporting HotSpot/OpenJDK builds, NMT categorizes JVM-managed memory. It generally requires activation **at JVM startup**:

~~~text
-XX:NativeMemoryTracking=summary
~~~

Once enabled:

~~~bash
# Take a summary snapshot.
jcmd 12345 VM.native_memory summary scale=MB

# Set a baseline to compare deltas after a load window.
jcmd 12345 VM.native_memory baseline

# Read delta against baseline.
jcmd 12345 VM.native_memory summary.diff scale=MB
~~~

NMT adds overhead; `detail` costs more than `summary`. It **cannot show all native allocations from off-JVM libraries**, so NMT committed need not equal RSS/cgroup memory. Do not try enabling NMT dynamically via `jcmd` if the runtime requires startup flags; schedule a controlled restart instead.

### Interpreting NMT Properly

- If `Thread` climbs alongside thread count, inspect Executor lifecycles and current threads.
- If `Class`/Metaspace climbs after each redeploy, inspect classloader leaks and static references.
- If `Arena`/`Internal`/`Other` climbs, gather targeted data and profilers before concluding.
- If NMT is flat while RSS climbs, check native libraries/JNI, `mmap`, page cache, or memory outside NMT tracking.
- If RSS climbs alongside WebSocket/TLS connections, check buffer ownership and native/direct pools.

**NMT is an evidence-driven hypothesis tool**, not a magic "diagnose every memory leak" button.

## 12. Resource Exhaustion Can Cascade from Native to Java

A common production failure chain:

~~~mermaid
flowchart TD
    A["Unclosed upload/stream or outbound connection"] --> B["FD count and socket states climb"]
    B --> C["FDs approach RLIMIT_NOFILE"]
    C --> D["Tomcat accept/connect/open file fails"]
    D --> E["HTTP errors, proxy 502/503, log handler fails"]
    E --> F["Client retries add more load"]
    F --> B
    B --> G["Buffers/native memory/thread state accumulate"]
    G --> H["RSS/cgroup memory hits limit"]
    H --> I["OOMKilled or JVM native allocation failure"]
~~~

This chain is one **possible scenario**; not every FD incident causes native OOM or vice versa. The key risk is the feedback loop: unbounded retries from clients, proxies, or apps multiply connection churn and load right when the backend is already starved.

Combine defenses: admission control, bounded concurrency, grounded timeouts, bounded queues, proper lifecycle cleanup, circuit breakers, jittered/backoff retries, and early-warning metrics.

## 13. Preventing File Stream Leaks via Proper Lifecycle Management

Risky code example:

~~~java
InputStream in = Files.newInputStream(filePath);
byte[] content = in.readAllBytes();   // Never closes if an exception is thrown.
return content;
~~~

Besides leaking the stream on errors, `readAllBytes` pulls entire large files onto the heap. Safer lifecycle handling:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

public final class FileReader {
    public byte[] readSmallFile(Path filePath) throws IOException {
        // Use readAllBytes only for files with sensible size limits.
        try (InputStream input = Files.newInputStream(filePath)) {
            return input.readAllBytes();
        }
    }
}
~~~

`try-with-resources` calls `close` even when reading fails. **This example still does not fit unbounded files**: enforce size caps, streaming, and path/permission checks to protect heap and data. For multipart uploads, ensure parser/temp file cleanup runs on success, error, cancellation, and timeouts—not just happy paths.

### Log Appenders and Resources on Redeploy

A WAR can create background logging appenders, watchers, or custom threads. On Context stop/redeploy, shut them down via framework lifecycle hooks. If a thread or static registry holds the old classloader, file handles/FDs and native memory climb across deployments. Tomcat warns on some leaks, yet cannot guarantee closing every app-created resource.

## 14. Outbound HTTP, JDBC, and Connection Pool Leaks

A Servlet calling multiple downstream services can multiply outbound sockets faster than inbound HTTP connections. Two common mistakes:

1. **Creating a new client/pool per request**, skipping connection reuse and shutdown lifecycles.
2. **Borrowing a connection/stream from a pool without returning it** on exceptions or timeouts.

### Example Reusing `HttpClient`

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class CatalogClient {
    // Created once per service lifecycle, not per request.
    private final HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .build();

    public String fetch(String url) throws Exception {
        HttpRequest request = HttpRequest.newBuilder(URI.create(url))
            .timeout(Duration.ofSeconds(5))
            .GET()
            .build();
        return client.send(request,
            HttpResponse.BodyHandlers.ofString()).body();
    }
}
~~~

This example assumes URLs are **allowlisted/validated**; never pass raw user-controlled URLs into `HttpClient` (SSRF risk). It also omits rate limits, metrics, retry budgets, and JDK-specific client shutdown. Client libraries differ in pool/close APIs; follow the exact API for your library/version. Reusing clients **does not remove** the need for concurrency caps and timeouts.

### JDBC Pools

In Tomcat, JDBC `DataSource`s may be configured via JNDI or frameworks. `Connection`s borrowed from a pool must be **returned after every unit of work**, typically via `close` inside `try-with-resources`:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import javax.sql.DataSource;

public final class OrderRepository {
    private final DataSource dataSource;

    public OrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean exists(long id) throws Exception {
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(
                 "SELECT 1 FROM orders WHERE id = ?")) {
            statement.setLong(1, id);
            try (ResultSet result = statement.executeQuery()) {
                return result.next();
            }
        }
    }
}
~~~

With pooled connections, `close` typically **returns the logical connection to the pool** instead of forcing an immediate TCP close. Forgetting `close` exhausts the pool and stalls requests even before JVM FDs touch `RLIMIT_NOFILE`. Many pools expose leak detection and metrics; monitor **active/idle/pending connections, max pool size, and acquisition timeouts** alongside socket counts.

Never raise pool max unboundedly to silence `"Connection is not available"`. Larger pools overload databases and grow FDs/native memory on both Tomcat and the DB.

## 15. Servlet Async, WebSocket, and Cancellation

Long-lived workloads require special care to **close resources on every exit path**:

- Servlet async must call `complete` or `dispatch` per contract and clean up on timeouts/errors.
- Streaming uploads must close inputs/outputs and purge temp files when clients cancel.
- WebSocket `Session`s must be removed from registries and queues; handle timeout/close/error cleanly.
- WAR-created `ScheduledExecutorService`/`ExecutorService`s must shut down on Context stop.
- Listeners, `Timer`s, `WatchService`, file observers, and driver/resource registries must unregister.
- Outbound HTTP/DB calls need timeouts/connection cleanup even when callers cancel requests.

Anti-pattern:

~~~text
@OnOpen -> spawn new Thread and open outbound socket
@OnClose -> do nothing
redeploy WAR -> old threads and sockets stay alive
~~~

After repeated redeploys, threads, FDs, and native memory climb; old classloaders stay pinned so metaspace rises too. Manage resources via explicit lifecycle services, bounded executors, cancellation, close callbacks, and active-resource-count metrics.

### Beware Callbacks Not Guaranteed to Run

Sudden network drops, JVM `SIGKILL`, or container `OOMKilled` can skip clean Java callback order. Design systems to tolerate dead peers, enforce socket timeouts, and bound distributed resource leases with deadlines/TTLs/heartbeats rather than relying solely on a Java callback.

## 16. Backpressure: Preventing Both FD and Native Memory Explosions

Request size and `maxThreads` caps are not enough when requests hold sockets long or outbound retries surge. Defense layers separate:

| Limit | Target | Example enforcement |
|---|---|---|
| Request rate | New requests over time | Edge/API gateway rate limits |
| In-flight concurrency | Concurrent operations | Semaphores, bounded executors, ingress caps |
| Connection count | Live TCP/WebSocket connections | Connector `maxConnections`, per-user caps |
| Queue depth/bytes | Queued work/messages | Bounded queues, backpressure |
| Request/message size | Bytes per request/message | Proxy body caps, Servlet multipart, WS limits |
| Timeout/deadline | Max lifetime per stage | Client connect/read, pool acquire, app deadlines |
| Retries | Retry count and spacing | Exponential backoff + jitter + circuit breakers |
| Resource quota | Total bytes/files/connections per tenant | App quotas + atomic accounting |

If a downstream DB slows down, raising HTTP concurrency makes Tomcat hold more threads, sockets, and memory while retries slow the DB further—a **cascading failure**. Prefer bounded concurrency, controlled fail-fast where appropriate, and downstream protection.

### Do Not Equate Threads and Connections

NIO Connectors manage far more connections than worker threads. Yet each connection still holds an OS socket, FD, and buffers. With WebSocket/TLS, connection overhead can be substantial even when callback threads are idle. Before raising `maxConnections`, check **`RLIMIT_NOFILE`, native memory, TLS buffers, cgroup limits, proxy capacity, and node failover headroom**.

## 17. Calculating FD, Socket, and Native Memory Budgets

Capacity budgets start from real workloads:

~~~text
FD budget ~ inbound connection FDs
          + outbound pool connection FDs
          + file/log/temp/selector/pipe FDs
          + diagnostic/rotation/redeploy headroom

Native memory budget ~ metaspace + JIT/code cache + thread stacks
                     + direct/TLS/network buffers + JVM internals
                     + native libraries + runtime headroom

Container total memory ~ heap resident + native resident
                       + file/cache/kernel accounting
                       + other processes in the same cgroup
~~~

These formulas are **rough sizing models**, not exact arithmetic due to shared mappings, reserved vs committed gaps, kernel ownership, and differing connection profiles.

### FD Budget Example

Suppose an instance serves:

- 4,000 WebSocket connections.
- 900 HTTP keep-alive connections.
- 300 outbound database/HTTP/Redis sockets.
- 200 FDs for logs, files, temp, `eventfd`, `epoll`, and miscellaneous.

Rough estimate:

~~~text
4,000 + 900 + 300 + 200 = 5,400 FD
~~~

Against a soft `RLIMIT_NOFILE` of 8,192, roughly 2,792 FDs remain in the estimate; **that is not guaranteed safe headroom** during TLS handshake bursts, uploads, lingering old connections, or draining sibling instances. Multi-instance hosts and proxies also need separate FD budgets per process.

### Per-Connection Buffer Cost Example

Suppose 4,000 connections hold an average **24 KiB of native/user-space buffers per connection** from measurements:

~~~text
4,000 x 24 KiB = 96,000 KiB ~= 93.75 MiB
~~~

These numbers illustrate the math only. **There is no universal rule that each WebSocket/Tomcat connection takes 24 KiB.** Actual cost varies by HTTP/2, TLS, send/receive buffers, compression, message queues, JDK, and kernel. Measure by ramping connections safely while watching RSS, direct pools, and cgroup memory.

### Failover Budget

If one node in a 3-node cluster holds 5,000 connections and leaves the cluster, reconnecting clients surge onto the two remaining nodes. Headroom must cover **reconnect storms, TLS handshakes, session rehydration, and outbound pools**, not just steady state. Use connection admission control, jittered reconnects, and pre-scaling before rolling deploys.

## 18. Configuring Limits in systemd, Containers, and Tomcat

### systemd `LimitNOFILE`

When Tomcat runs under systemd, `RLIMIT_NOFILE` can be set in the unit or drop-in:

~~~ini
[Service]
LimitNOFILE=65536
~~~

Configuration snippet only, not a mandate to set every Tomcat to 65,536. After editing a unit, run `daemon-reload` and restart the service per runbook; **never** assume `ulimit -n` in an open shell updates a live process. Verify `/proc/PID/limits`.

### Docker/Kubernetes

In containers, FD limits come from container runtime/OCI rlimits and host policies. Kubernetes has no universal Pod-spec `ulimit` field to override `RLIMIT_NOFILE` across all runtimes; configuration depends on runtime, image/entrypoint, and cluster policies. Inspect the PID's actual limits inside the container.

Cgroup memory/CPU/pids caps can be tighter than host hardware. Raising FD caps or `maxConnections` without expanding memory headroom may stop `EMFILE` only to trigger `OOMKilled` from extra sockets/buffers.

### Tomcat Connector

~~~xml
<!-- Capacity-oriented example, not a production preset -->
<Connector port="8080"
           protocol="HTTP/1.1"
           maxConnections="4000"
           acceptCount="200"
           connectionTimeout="20000"
           keepAliveTimeout="15000" />
~~~

This example omits `maxThreads` to avoid implying one fixed thread number is always right; with a shared `Executor`, per-Connector `maxThreads` does not govern capacity as expected. Attributes and defaults vary by version/protocol.

**No single setting solves FDs, sockets, and native memory at once.** `maxConnections` and timeouts guard inbound connections; outbound pools, open files, worker threads, and JNI allocations remain managed by applications and runtimes.

## 19. Which Metrics Catch Exhaustion Early?

| Group | Metrics | What to observe |
|---|---|---|
| File descriptors | Open FD count, soft/hard limit, growth rate | Remaining headroom and leak trends |
| Socket states | `ESTABLISHED`, `CLOSE_WAIT`, `TIME_WAIT`, `LISTEN` | Connection lifecycles by PID/port |
| Kernel networking | `ListenDrops`, `ListenOverflows`, TCP retransmits/resets | Backlog/network path pressure |
| Outbound pools | Active/idle/pending, acquire timeouts, connect errors | Pool saturation and leaks |
| Tomcat | `maxConnections`, current/busy threads, request/error rate | Connector/Executor bottlenecks |
| JVM heap | Used/committed/max, GC pauses, allocation rate | Heap pressure and GC |
| Native/direct memory | Buffer pools, NMT categories, thread counts | Rising native allocations |
| Process/OS | RSS, `VmHWM`, `VmSwap`, memory PSI, FD types | Actual process footprint |
| Cgroup | `memory.current`/`max`/`events`, `pids.current`/`max`, CPU throttling | Limits and kernel OOMs |
| User impact | p95/p99 latency, 5xx/502, connect failures | Are users affected? |

Bind metrics to the **right PID, node, container, Context, application, and timeframe**. Pod restarts reset cumulative counters; dashboards must handle resets. Having only host-wide FD counts while Tomcat fails cannot isolate the JVM. If process RSS climbs while `memory.current` does not match, check metric/cgroup scopes, shared mappings, and sibling processes.

### Common Metric Names You May Encounter

~~~text
process_open_fds
process_max_fds
process_resident_memory_bytes
process_cpu_seconds_total
container_memory_working_set_bytes
jvm_buffer_memory_used_bytes
jvm_threads_live_threads
~~~

**Metric names are not guaranteed** across every JMX exporter/Prometheus/Micrometer version. For instance, `jvm_buffer_memory_used_bytes` appears only when corresponding instrumentation is enabled; `process_open_fds` may not exist or may differ semantically on Windows. Verify metric discovery and real labels before writing alerts.

### PromQL Checking FD Usage Ratio

~~~promql
100 * process_open_fds{job="tomcat"}
    / process_max_fds{job="tomcat"}
~~~

Ensure vectors match instance/process labels and the denominator exceeds zero. Approaching 90% FDs is a **capacity signal**, not automatic proof of a leak. Pair it with FD growth rate, request/connection counts, and timeouts.

### Native Memory Climbing While Throughput Stays Flat?

Plot **process RSS + cgroup memory + JVM heap + `BufferPool` + thread count + WebSocket active sessions** on one timeline. If RSS grows across deploys under steady load, hunt classloader/thread/resource leaks. If native memory tracks active connections and falls when connections close, it reflects expected capacity cost. If RSS does not drop immediately post-GC, that alone doesn't prove a leak because JVM allocators keep committed regions for reuse.

## 20. First 15 Minutes Runbook: Tomcat Stops Accepting Connections

### Step 1: Record Impact and Check Traffic Routing

Log UTC timestamp, service, instance/pod, route, HTTP status/errors from proxy, request IDs, and latest deployment time. Check:

- Is the proxy logging **upstream connect refused/timeout**, or is Tomcat actually returning 503?
- Is the failure isolated to one node, route, client subnet, or cluster-wide?
- How did connection/request counts, busy threads, and p95/p99 latency shift?
- Were there restarts/`OOMKilled`, DB disconnects, network policy changes, or certificate changes?

Never equate a single 502 with a JVM bug. If the proxy cannot reach Tomcat, the cause could be networking, DNS, TLS, an unlistening backend, full backlog, or exhausted resources.

### Step 2: Confirm the Right Process

~~~bash
# List Tomcat JVMs if authorized.
jcmd -l
ps -eo pid,ppid,user,etime,%cpu,%mem,args | grep '[o]rg.apache.catalina.startup.Bootstrap'

# Assume verified PID is 12345 in subsequent examples.
ps -p 12345 -o pid,ppid,stat,nlwp,%cpu,%mem,rss,vsz,etime
~~~

In Kubernetes or systemd, confirm PID/process identity and `CATALINA_BASE` for the target instance. Commands may reveal secrets in JVM options if poorly configured; **never paste raw process command lines into public tickets**.

### Step 3: Snapshot FDs and Sockets

~~~bash
ls -U /proc/12345/fd | wc -l
grep 'Max open files' /proc/12345/limits
ss -s
ss -ltn '( sport = :8080 )'
ss -tan state close-wait

# Socket stats per PID where authorized and non-sensitive.
ss -tnp
~~~

If open FDs near soft limits, classify FDs. If `CLOSE_WAIT` climbs steadily on the JVM, audit outbound cleanup. If listener `Recv-Q` grows, check accept backlog and proxy upstream errors. One snapshot isn't enough; re-sample after 30–60 seconds to see trends where permitted.

### Step 4: Snapshot Memory and Threads

~~~bash
grep -E 'VmRSS|VmHWM|VmSwap|VmSize|Threads' /proc/12345/status
grep -E 'MemAvailable|SwapFree' /proc/meminfo

# Cgroup v2 if mounted and pointing to the right cgroup.
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max

# Only with JDK tools and appropriate permissions.
jcmd 12345 VM.native_memory summary scale=MB
~~~

If NMT wasn't enabled, NMT reports disabled; **that is not something to "fix" mid-incident by restarting the JVM**. When threads are high, inspect pids cgroup/limits; when `memory.current` hugs max, check RSS/heap/direct pools.

### Step 5: Pick Remediation Direction Before Touching Config

| Primary signal | Next investigation step |
|---|---|
| FDs near limit and regular files growing | Stream/temp/log/resource leak |
| FDs near limit and `CLOSE_WAIT` sockets growing | Outbound socket/client cleanup |
| High FDs yet `ESTABLISHED` matches online clients | Capacity/connect timeouts, headroom, and admission control |
| Normal FDs, growing listener backlog | CPU/GC/Connector saturation or traffic burst |
| Normal heap, rising RSS + direct pool | Native buffers/threads/classloaders/JNI |
| cgroup `memory.events` `oom_kill` climbs | Container memory pressure/OOM |
| Native thread OOME and high Threads/pids | Executor leak, stack/pids limits |
| Outbound connect errors with high `TIME_WAIT` | Client pooling, ephemeral ports/NAT/conntrack |

### Step 6: Mitigate Impact Safely

Consider rate/admission limits, pausing leaky traffic, isolating a single bad node, rolling back recent releases, scaling within remaining headroom, or restarting with **draining** after capturing evidence. Changes need recovery criteria, rollback plans, and metric tracking. **Never raise every FD/thread/connection/memory cap at once**, because relaxing one limit pushes load onto the next bottleneck.

## 21. Scenario A: `Too many open files` After an Upload Surge

**Context:** Tomcat's `POST /documents/upload` receives many files. After an hour, users see 503s, logs print `Too many open files`, and new log files fail to open.

Hypothetical observations:

~~~text
Tomcat process open FD      8,100
Process soft RLIMIT_NOFILE  8,192
Active HTTP connections    400
JVM heap used              still normal
Open regular file FDs      rising after every failed upload
~~~

**Analysis:** 8,100 FDs cannot be explained by 400 HTTP connections; rising regular-file FDs indicate streams/parsers/upload staging are not closed on exception paths.

**Steps:**

1. Confirm target instance and incident start time; avoid deleting files/logs mid-incident.
2. Count and classify FDs by PID in an authorized shell; spot which paths/temp files climb.
3. Align with upload success/failure rates, cancellations, and exception spikes.
4. Audit code: streams outside `try-with-resources`, temp files skipped in `finally`/`onError`, cleanup running only on success.
5. Cap concurrent uploads and total bytes; keep temp storage under quotas.
6. Fix resource lifecycles, test error/cancel/timeout paths, and verify FDs return to baseline.
7. Raise `RLIMIT_NOFILE` only if legitimate capacity falls short after fixing leaks and measuring real peaks.

**Never** think adding 32 GiB of heap will cure `EMFILE`. Heap and FDs are completely separate limits.

## 22. Scenario B: Rising `CLOSE_WAIT` from an Outbound HTTP Client

**Context:** A Servlet calls a payment service over HTTP. The remote service drops idle/timed-out connections while Tomcat accumulates thousands of `CLOSE_WAIT` sockets.

Illustrative metrics:

~~~text
Web traffic                      steady
Tomcat FD count                  climbing steadily
Outbound socket CLOSE_WAIT       rising toward same remote destination
Connection pool active/pending   rising abnormally
Connector inbound connections    well below maxConnections
~~~

**Hypothesis:** HTTP client/response streams are not closed cleanly on error paths, or the pool fails to release connections. Verify PID/ports and library behavior first: brief `CLOSE_WAIT` can be normal transient state.

**Remediation:**

1. Group sockets by remote IP/port, state, and PID.
2. Check pool active/idle/leased/pending metrics, timeouts, and error rates.
3. Verify response bodies/streams are consumed or closed properly per client library rules.
4. Audit retry code: does it issue a new request without closing the prior response?
5. Standardize client lifecycles, timeouts, and bounded pools; test under downstream fault injection.
6. Monitor FDs and `CLOSE_WAIT` after traffic drops, not just right after a restart.

Raising Tomcat Connector `maxConnections` **does not fix** outbound leaks. If mitigating via restart, drain gracefully per runbook so WebSocket sessions and in-flight requests are protected.

## 23. Scenario C: Direct Buffer Memory OOME While Heap Has Space

**Context:** A Tomcat NIO streaming app uses direct `ByteBuffer`s and WebSocket messages. As throughput climbs, logs throw `Direct buffer memory` while heap sits at only 55% of `Xmx`.

Example:

~~~text
Heap max                   1.5 GiB
Heap used                  0.8 GiB
Direct pool used           climbing with active streams
RSS                        climbing rapidly
Process FD                 below limit
~~~

**Explanation:** Direct buffer memory sits off-heap. If code/transport holds buffers too long or unbounded streams/messages queue up, the direct pool or native memory runs dry. Having spare FDs does not rule out this error.

**Remediation:**

1. Inspect the full exception, JDK version, and active direct-memory settings.
2. Monitor `BufferPoolMXBean`, RSS, cgroup memory, active streams, send queues, and message sizes.
3. Trace buffer allocations/ownership; confirm release when connections close or fail.
4. Enforce bounded in-flight messages/bytes and slow-consumer drop/close policies to cut buffer retention.
5. Canary-test `MaxDirectMemorySize`, `Xmx`, and native headroom **together**.
6. Measure response latency and throughput so you don't "fix" OOME by slowing every request.

Never call `System.gc()` after every request to "free direct memory"; it is not a lifecycle strategy and adds severe latency/GC overhead.

## 24. Scenario D: `unable to create native thread` After Redeploys

**Context:** After several WAR redeployments, Tomcat fails to spawn new threads. Heap and FDs aren't maxed out, yet thread counts climb with each deploy.

**Hypothesis:** Each WAR spins up a `ScheduledExecutorService` or background thread without shutting it down; old classloaders stay pinned by live threads. Also cgroup `pids` may be nearing its limit.

**Investigation:**

1. Compare thread counts before/after deploys, checking names, stacks, and lifecycles.
2. Inspect `/proc/PID/status`, `/proc/PID/task`, and `pids.current`/`max` of the exact cgroup.
3. Run controlled `Thread.print`/JFR to identify threads spawned by apps/libraries.
4. Audit `ContextListener`/`PreDestroy`/managed lifecycles and executor `shutdown`/`awaitTermination`.
5. Check metaspace and NMT `Thread`/`Class` categories if enabled.
6. Apply fixes in staging and run multiple deploy/redeploy cycles verifying flat thread counts.

Do not patch this by raising Tomcat `maxThreads`/Executors or dropping `-Xss` ultra-low if runaway executors cause the thread climb.

## 25. Scenario E: JVM `OOMKilled` Without Any Java Exception

**Context:** Tomcat Pod has a 2 GiB memory limit. Java heap used is only 850 MiB, yet the Pod gets `OOMKilled` under traffic spikes. Java logs stop abruptly with no `OutOfMemoryError`.

Hypothetical numbers:

~~~text
memory.max               2 GiB
memory.current           ~2 GiB before kill
memory.events oom_kill   +1
Process RSS              ~1.8 GiB
Heap used                ~850 MiB
Threads                  ~650
~~~

**Assessment:** Clear **kernel/cgroup OOM** signature, not necessarily a heap leak. Off-heap memory may include direct buffers, metaspace, stacks, JVM internals, file-backed pages, and co-located cgroup consumers.

**Remediation:**

1. Confirm Pod `OOMKilled` reason and `memory.events`; align restart timestamps.
2. Compare process RSS, heap/GC, direct pools, thread counts, and native allocations.
3. Check `memory.current`/`max`/`stat` and whether sidecars or helper processes share the cgroup.
4. If NMT was enabled, check `Thread`/`Class`/`Other` while remembering NMT excludes some native memory.
5. Reduce concurrency/buffer footprints or raise memory limits/headroom with evidence.
6. Ensure `Xmx` plus the native budget never exhausts the container cap.
7. Run canary/soak tests and confirm `memory.events` stays clean under matched load.

Never trigger multi-gigabyte heap dumps across every pod during CPU/disk saturation just to hunt an issue likely sitting off-heap.

## 26. Scenario F: Resource Leaks Emerging After Repeated WAR Reloads

**Context:** One Tomcat instance runs weekly under steady traffic. Every `/orders` redeploy bumps RSS and thread counts slightly, while post-full-GC heap may or may not rise. Outbound sockets also climb per WAR version.

**Hypothesis:** Old-version classloaders stay referenced by threads, JDBC drivers, timers, caches, static registries, or logging appenders, keeping old objects/resources alive past Context lifetimes.

**Verification steps:**

1. Capture pre-deploy baseline: thread count, FD count/types, `BufferPool`, heap/classes, RSS, cgroup memory.
2. Redeploy once in staging under matching traffic and re-measure.
3. Repeat 3–5 times to separate a one-time step from an **accumulating trend**.
4. Cross-check `Thread.print`/NMT, Tomcat webapp-stop warnings, classloader instances, and app cleanup hooks.
5. Pinpoint old-WAR resources (classloader, thread names, loggers, outbound pools); **never** rely on non-dropping RSS as sole proof.
6. Add shutdown/close/unregister logic in proper lifecycle hooks, handle cleanup exceptions, and enforce task timeouts.
7. Re-run soak/redeploy tests confirming flat resource counts without harming sibling WARs on the same JVM.

**Diagnostic limitation:** Heap dumps reveal references pinning classloaders yet miss full native memory; NMT flags rising `Class`/`Thread` categories yet cannot identify offending code paths. Both tools complement each other.

## 27. Fix by Limit Type—Avoid Treating the Wrong Layer

| Verified root cause | Priority intervention | Do NOT rely on as sole fix |
|---|---|---|
| File/stream FD leak | Close/clean up on success/error/cancel paths | Only raising `ulimit` |
| Outbound pool leak | Return connections/responses to pool; bound concurrency | Raising Tomcat `maxConnections` |
| Valid WebSocket count exceeds capacity | Admission control, per-user limits, scaling, verified FD/memory budgets | Skipping socket measurements, raising all caps |
| Ephemeral port/NAT exhaustion | Connection reuse/pooling, curbing churn and retries, checking gateways | Arbitrary `TIME_WAIT` sysctl tweaks |
| Accept backlog saturation | Check CPU/GC/capacity, `maxConnections`/`acceptCount`, and proxy limits | Unbounded backlog increases |
| Direct buffer growth | Bounded queues, proper buffer lifecycles, native headroom | Raising `-Xmx` |
| Excessive native threads | Clean up Executors/threads, `pids` budgets, pool sizing | Dropping `-Xss` ultra-low |
| Metaspace/classloader leak | Fix lifecycles/references retaining old WARs | Only raising `MaxMetaspaceSize` |
| cgroup `OOMKilled` | Classify heap/native/cache/processes, add headroom or shed load | Assuming `OOMKilled` means heap leak |
| Log handler fails to open files | Check FDs/disk/permissions and logger lifecycles | Disabling all logging |

A solid fix **stops abnormal resource climb** or proves legitimate usage fits within capacity budgets. Restarts offer only fleeting relief if code keeps leaking. Conversely, never delay draining/restarting during severe customer impact once sufficient policy-compliant evidence is captured.

## 28. Controlled Regression and Soak Testing

Leaks often surface only after thousands of requests, hours of open connections, or multiple redeployments. Unit tests closing streams are necessary yet **insufficient** to prove a full runtime is leak-free.

### Test Matrix

| Test | Scenario | Pass criteria |
|---|---|---|
| HTTP keep-alive | Clients sending repeated requests | FDs/sockets stay steady with active connections |
| WebSocket idle | Ramp connections, hold idle, then close | FDs/queues drop cleanly post-close and timeout |
| Upload success/failure | Small/large files, parser rejects, client cancels | Zero lingering open file/temp leaks over time |
| Outbound downstream timeout | Simulated slow/failing DB/API | Pool active/pending returns to baseline |
| Exception paths | Faults injected mid-file read/write or JDBC call | Resources still close cleanly |
| High connection churn | Bounded bursts of short-lived connections | Ephemeral ports/NAT and retry budgets hold up |
| Native buffer stress | Large message streaming within quota | Direct pool/RSS stays under capped ceilings |
| Multi-redeploy | Repeated Context stop/start cycles | Threads/FDs/classloaders do not accumulate |
| Rolling restart | Drain one node under active traffic | Reconnects use backoff; remaining nodes keep headroom |
| Memory pressure | Ramp load up to safe threshold | Graceful backpressure instead of `OOMKilled` |

### Measurement Rules

1. Compare under **identical load profiles and runtime versions**.
2. Track open FDs, FD types, socket states, and counts per outbound destination.
3. Track process RSS, direct `BufferPool`, JVM heap/GC, thread counts, and `memory.events`.
4. Track Tomcat connections/busy threads, request p99, and 5xx.
5. After stopping load/closing clients, wait long enough for timeouts/GC/cleanup to execute.
6. Repeat across multiple cycles to separate cache warm-up from sustained leaks.
7. Never demand RSS return to the exact starting byte: allocators/JVMs retain committed regions for reuse.
8. If resources climb unboundedly across cycles, capture stacks/heap/NMT per procedure to isolate the component.

**Run load/soak tests strictly in authorized environments with quotas and stop criteria.** Never blast tens of thousands of sockets or huge payloads at production just to reproduce `EMFILE`/OOM.

### A Measurement Separating Leaks from Capacity

Suppose traffic ramps from 1,000 to 3,000 WebSocket connections and FDs climb proportionally; after clients disconnect, FDs return near baseline aside from pooled connections. That looks like valid capacity scaling. If after every open/close cycle the "floor" FD count rises from 200 to 400 to 600 with zero active clients, that is a leak requiring root-cause tracing.

## 29. Production Checklist: Protecting FDs, Sockets, and Native Memory

1. Identify exact Tomcat PID, `CATALINA_BASE`, Context, JVM vendor/version, and node/container.
2. Measure **actual open FDs**, soft/hard `RLIMIT_NOFILE`, and file/socket/pipe breakdown.
3. Never treat `FDSize` as FD count or shell `ulimit` as the service process's limit.
4. Distinguish `EMFILE` from `ENFILE` using process and system metrics.
5. Track socket states within the exact network namespace and PID, never confusing `TIME_WAIT` with FD leaks.
6. Track sustained `CLOSE_WAIT` alongside downstream errors and pool active/leased/pending counts.
7. Protect outbound clients with connection reuse, bounded pools, timeouts, and retry budgets.
8. Enforce admission/concurrency/connection caps for HTTP, WebSocket, and heavy routes.
9. Budget FD headroom for peaks, failover, TLS/reconnect bursts, and file/log/temp handles.
10. Monitor RSS, `VmHWM`, and cgroup `memory.current`/`max`/`events` alongside JVM heap/GC.
11. Monitor direct buffer pools, thread counts, metaspace, and NMT if enabled.
12. Never set `-Xmx` or direct-memory budgets equal to the entire container memory limit.
13. Verify cgroup `pids` and native thread budgets before raising `Executor`/`maxThreads`.
14. Ensure streams, sockets, JDBC `Connection`s, `AsyncContext`, and temp resources clean up on all error paths.
15. Ensure loggers, schedulers, background executors, and classloader-bound resources shut down on redeploy.
16. Monitor `ListenDrops`/`ListenOverflows`, client resets, upstream connect failures, and proxy 5xxs.
17. Check connection churn, ephemeral port ranges, and NAT/conntrack when outbound connects fail.
18. Share unified labels/time axes across user impact, Tomcat Connectors, JVM, process, and cgroups.
19. Alert on **trends and headroom** rather than single snapshots or generic cluster-wide constants.
20. Never expose public remote JMX for metrics; secure monitoring endpoints and diagnostic outputs.
21. Restrict access to `lsof`, `/proc`, JFR, heap dumps, and crash logs due to sensitive data.
22. Test high connections, canceled/errored uploads, downstream failures, and repeated redeploys in staging.
23. During incidents, gather lightweight evidence first; never trigger heavy dumps/profiling recklessly.
24. Change one variable at a time with canary, rollback, and proof that resource trends stabilized.

## 30. References

- Apache Tomcat 10.1 — HTTP Connector Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 10.1 — Executor Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/executor.html
- Apache Tomcat 10.1 — Memory Leak Protection: https://tomcat.apache.org/tomcat-10.1-doc/memoryleakprotection.html
- Apache Tomcat 10.1 — Monitoring and Management: https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html
- Linux proc PID limits: https://man7.org/linux/man-pages/man5/proc_pid_limits.5.html
- Linux proc PID fd: https://man7.org/linux/man-pages/man5/proc_pid_fd.5.html
- Linux `ss` manual: https://man7.org/linux/man-pages/man8/ss.8.html
- Linux `getrlimit`/`setrlimit`: https://man7.org/linux/man-pages/man2/getrlimit.2.html
- Linux socket TCP states: https://man7.org/linux/man-pages/man7/tcp.7.html
- Linux cgroup v2 (memory, CPU, and pids): https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html
- Oracle Java 21 — Native Memory Tracking: https://docs.oracle.com/en/java/javase/21/vm/native-memory-tracking.html
- Java SE — `BufferPoolMXBean`: https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/BufferPoolMXBean.html
- Java SE — `java.net.http.HttpClient`: https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html

Links are starting points for verification and do not assert which Tomcat/JDK/kernel version you run. Always verify against your exact patch level, Connector handler (NIO, HTTP/2, TLS), startup wrapper, cgroup v1/v2, container runtime, and network policies before changing settings.

## Conclusion

**File descriptors, sockets, and native memory are separate budgets that can accelerate each other's exhaustion** inside a Tomcat JVM. One socket typically consumes an FD and buffers; connection-heavy workloads climb in FDs, RSS, and kernel memory simultaneously; unbounded executors hit native/pids caps even with plenty of free heap. Conversely, high `TIME_WAIT` does not prove an FD leak, and high RSS cannot be diagnosed from `-Xmx` alone.

When incidents strike, verify **which resource actually ran out**, read real limits and metrics across **process, JVM, cgroup, Connector, and network**, and distinguish **legitimate load exceeding capacity** from **resource leaks or abnormal connection churn**. Durable fixes require proper close lifecycles, bounded concurrency, timeouts, controlled retries, headroom-backed native/FD budgets, and failure/redeploy testing. **Raising limits helps only when the cause is understood and supporting CPU/RAM/network capacity is accounted for.**
