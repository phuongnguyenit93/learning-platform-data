# Measuring Open File Descriptors, Sockets, and Connection States

## 1. Why Observe File Descriptors and Sockets?

On Linux, processes use file descriptors (FDs) to access files, sockets, pipes, terminals, event descriptors, and other kernel objects. Each FD is a small integer in the process's descriptor table referencing an open file description or kernel object.

A Java service opens FDs when reading files, accepting TCP connections, making HTTP calls, opening JDBC connections, creating pipes for child processes, or registering `epoll`/`eventfd`. If FDs are held longer than expected, the process can hit `Too many open files`, fail to accept new connections, fail to open log/temp files, or fail to create sockets.

Observability must answer four questions:

1. How many FDs does the process hold relative to its effective limit?
2. Which types are those FDs: regular files, sockets, pipes, `eventfd`, `epoll`, or others?
3. What TCP/Unix states are sockets in, and are counts trending upward abnormally?
4. Are connection pools holding more active/idle connections or pending callers than designed?

Do not collapse these numbers into one metric. FD count, socket states, pool active connections, and in-flight requests measure different lifecycle layers.

## 2. What Is a File Descriptor?

In Unix/Linux, an FD is an index in a process's descriptor table. APIs such as `open()`, `socket()`, `accept()`, `pipe()`, or `eventfd()` return new FDs. When the application calls `close()`, the descriptor is released from the process table; the underlying kernel object may persist if other references remain or protocol state requires it.

A Java process typically holds FDs for:

- Configuration files, logs, temporary files, and uploads/downloads.
- TCP sockets for HTTP, JDBC, message brokers, or service-to-service calls.
- Unix domain sockets for IPC.
- Pipes between parent/child processes and `Process` streams.
- `epoll`, `eventfd`, `timerfd`, `inotify`, or descriptors opened by native libraries.
- JAR/ZIP files, `FileChannel`, `WatchService`, and library resources.

FD count does not equal request count. An HTTP/1.1 keep-alive connection can serve many sequential requests; HTTP/2 multiplexes multiple streams over one socket; conversely, a single request may open multiple files or sockets during processing.

## 3. Process and System-Wide FD Limits

Linux enforces multiple layers of limits:

| Limit | Scope | How to Check |
|---|---|---|
| `RLIMIT_NOFILE` soft/hard | Per process | `/proc/<pid>/limits`, `prlimit`, `ulimit -n` in the right shell/session |
| `fs.nr_open` | Kernel ceiling for a single process's FD limit | `/proc/sys/fs/nr_open` |
| `fs.file-max` | Total file handles allowed system-wide by the kernel | `/proc/sys/fs/file-max` |
| File handles in use | System-wide | `/proc/sys/fs/file-nr` |

`ulimit -n` only shows the limit for the current shell running the command. It does not necessarily reflect the limit applied to a Java process started by systemd, a container runtime, or an orchestrator. When investigating production, prefer `/proc/<pid>/limits` or `prlimit --pid <pid>`.

Inspect system-wide limits and state with:

```bash
cat /proc/sys/fs/nr_open
cat /proc/sys/fs/file-max
cat /proc/sys/fs/file-nr
prlimit --pid 12345 --nofile
```

On Linux, `file-nr` typically displays three numbers: allocated file handles, unused allocated handles, and the maximum limit. Interpretation of the second field varies across kernels; on many modern kernels it is always 0. Compare the first number against the third limit to watch host-wide file handle pressure, keeping in mind this is not the JVM's private open FD count.

Common errors:

- `EMFILE`: the process hit its own FD limit.
- `ENFILE`: the system-wide file handle limit was reached.
- `EADDRNOTAVAIL`: no suitable local address/ephemeral port available for bind/connect; not purely an FD error.
- `ENOBUFS`/`ENOMEM`: kernel could not allocate network buffers/resources; inspect socket memory and memory pressure.

Raising `nofile` fixes an overly low limit, not an FD leak. A higher limit also lets a process hold more sockets/files, increasing host pressure.

## 4. Counting Process FDs on Linux

The kernel exposes a process's descriptors under `/proc/<pid>/fd`. Each entry is a symbolic link to a file or kernel object.

```bash
PID=12345

# List FDs and symlink targets
ls -l /proc/$PID/fd

# Count open descriptors
find /proc/$PID/fd -mindepth 1 -maxdepth 1 -type l | wc -l

# Check the open files limit of the exact process
grep -i 'open files' /proc/$PID/limits
```

Common symlink targets:

- `/var/log/app.log`: regular file.
- `socket:[123456]`: socket inode.
- `pipe:[123456]`: pipe.
- `anon_inode:[eventpoll]`: epoll descriptor.
- `anon_inode:[eventfd]`: eventfd.
- `/path/to/file (deleted)`: file unlinked from directory while the process still holds an open FD.

Permissions to read `/proc/<pid>/fd` may be restricted by user, ptrace access checks, container PID namespaces, or security policies. If unreadable from inside the container, collect from the host or an agent with proper privileges.

## 5. Classifying FDs with lsof

`lsof` lists open files/objects held by a process. Useful commands:

```bash
# All FDs of a process
lsof -nP -p 12345

# Only network endpoints of a process
lsof -nP -a -p 12345 -i

# TCP/UDP sockets on the host
lsof -nP -i

# Files deleted from directories but still held open
lsof -nP +L1 -p 12345
```

Flag meanings:

- `-n`: skip hostname resolution.
- `-P`: skip port-to-service-name resolution.
- `-p`: filter by PID.
- `-i`: filter network files.
- `+L1`: find files with link count below 1 (typically deleted-but-open).

When output is large, group by `TYPE`, `NAME`, socket endpoint, or inode to see which FD category is growing. `lsof` can be slow on processes with tens of thousands of FDs; during major incidents, start with `/proc/<pid>/fd` counts and `ss -s`, then drill down selectively.

Deleted-but-open files are an important case: the directory entry is gone, yet disk blocks are not freed until the last FD closes. This can keep disk usage high even though files no longer appear in `ls`.

## 6. Inspecting Individual FDs via fdinfo

`/proc/<pid>/fdinfo/<fd>` provides descriptor metadata depending on FD type:

```bash
cat /proc/12345/fdinfo/17
```

Fields such as `pos`, `flags`, `mnt_id`, and `ino` appear, with specialized metadata for certain descriptor types. This helps identify files/descriptors and open flags, though it is not a portable API across all FD types.

If a process holds many FDs pointing to the same file path or socket inode, verify whether that is intentional design (multiple workers/channels) or repeated opens without closing.

## 7. Counting Sockets and Checking States with ss

On Linux, `ss` is the primary tool for inspecting sockets. Useful commands:

```bash
# Host socket summary
ss -s

# All TCP sockets, numeric, with process info if permitted
ss -tanp

# Established TCP connections
ss -tan state established

# Listening sockets
ss -ltnp

# UDP sockets
ss -uanp

# Unix domain sockets
ss -xap
```

Common options:

- `-t`: TCP.
- `-u`: UDP.
- `-x`: Unix domain sockets.
- `-a`: show all states, not just default connected/listening.
- `-l`: listening sockets.
- `-n`: numeric addresses/ports.
- `-p`: process owning the socket if permitted.
- `-i`: internal TCP info such as RTT/retransmission/congestion details depending on kernel.
- `-m`: socket memory accounting.
- `-o`: socket timer details.

To investigate one process, filter `ss -tanp` by PID and inspect endpoints/PIDs. `ss` inspects sockets in the current network namespace; running inside a container may show only the container's namespace. To inspect the whole host or another container, run in the appropriate namespace/host.

## 8. TCP States to Understand

TCP uses a state machine. Common states in `ss` output:

| State | General Meaning | What to Check |
|---|---|---|
| `LISTEN` | Server socket awaiting new connections | Listener count, backlog, and accept rate |
| `SYN-SENT` | Client sent SYN and awaits SYN-ACK | Connect timeout, route/firewall, server reachability |
| `SYN-RECV` | Server received SYN and awaits handshake completion | Connection bursts, backlog, SYN flood/proxy/load balancer |
| `ESTAB` | Established connection | Active/idle pool, request multiplexing, connection lifetime |
| `FIN-WAIT-1` | Local endpoint initiated close and awaits ACK/FIN | Slow peer closing or network issues |
| `FIN-WAIT-2` | Received ACK for FIN, awaiting peer close | Prolonged half-close, peer lifecycle |
| `CLOSE-WAIT` | Peer closed; local application has not closed the socket | Often indicates app forgot to close |
| `LAST-ACK` | Local awaiting final ACK after sending FIN | Incomplete close handshake |
| `TIME-WAIT` | Kernel retains state post-close to handle delayed segments and protect sequence reuse | Connection churn, ephemeral port pressure |
| `CLOSING` | Both sides sent FIN nearly simultaneously | Simultaneous close; inspect with other FIN states |

State names in `ss` are typically formatted as `ESTAB`, `SYN-SENT`, `CLOSE-WAIT`, and `TIME-WAIT`.

## 9. CLOSE_WAIT and TIME_WAIT Are Not the Same

Two frequently confused states:

- **CLOSE_WAIT:** the peer sent FIN and the local TCP stack received it. The local application must close the socket to complete teardown. If `CLOSE_WAIT` climbs steadily and persists, check code paths that forget to close response bodies, sockets, or connections.
- **TIME_WAIT:** the local endpoint completed TCP close and the kernel holds state briefly. The process's socket FD is usually already closed; thus, many `TIME_WAIT` entries do not automatically mean the process holds many open FDs.

High `TIME_WAIT` often reflects connection churn: creating and closing too many short-lived connections. This can strain ephemeral ports, NAT/conntrack tables, or kernel networking state. Remediation typically involves connection reuse/keep-alive, proper pool sizing, and lifecycle fixes—not simply raising FD limits.

Persistent high `CLOSE_WAIT` is more suspicious for an application-level FD/socket leak, though you should confirm the owning process and intended lifecycle. Some protocols/apps intentionally keep half-closed states; compare against expected behavior.

## 10. Listeners, Accepted Sockets, and Backlogs

A TCP server normally has at least one listening socket and many accepted sockets. Listener FDs do not grow per client; each accepted connection gets its own socket FD.

Observe:

```bash
# TCP listeners and owning processes
ss -ltnp

# Overview of socket queues and states
ss -tanp
```

In `ss -ltn` output, `Recv-Q` and `Send-Q` mean different things depending on socket state. For listeners, the queues reflect connections awaiting `accept` and the configured/supported backlog; for established sockets, they reflect data queued for receive/send. Check socket type before interpreting queue columns.

If a listener backlog fills or accept rate drops, the bottleneck may be a worker/accept loop falling behind rather than an FD leak. Monitor accepted connection rates, active handlers, executor queues, and latency alongside socket metrics.

## 11. Socket Count Does Not Equal Application Connection Count

One TCP socket can carry many logical requests:

- HTTP/1.1 keep-alive reuses one connection across sequential requests.
- HTTP/2 multiplexes multiple concurrent streams on one TCP connection.
- JDBC pools keep idle physical connections for reuse.
- Proxies/load balancers may open two sockets for one logical client request.
- An application connection pool may manage logical leases atop physical sockets.

Therefore, `ESTAB` socket count does not equal in-flight requests, HTTP streams, or active pool leases. Measure both OS sockets and application-level pool/stream metrics.

## 12. Observing Connection Pools

For JDBC pools, track at a minimum:

- `active`: connections currently held by borrowers.
- `idle`: physical connections ready for borrowers.
- `total`: total connections managed by the pool.
- `pending`/waiters: threads waiting for connections.
- Acquire latency and acquire timeout counts.
- Connection usage duration and leak detection events.
- Connection creation/validation failures and eviction counts.

For instance, with HikariCP, `HikariPoolMXBean` exposes active, idle, total connections, and threads awaiting connection; metrics integrations can expose these via Micrometer/JMX depending on configuration.

For HTTP client pools, look for equivalent metrics: leased/available/pending connections, per-route/host pool sizes, connection creations, reuses, idle evictions, max-per-route, and total max. Exact metric names/APIs vary by client library.

Do not look solely at `total connections`. Pools legitimately retain idle sockets; bottlenecks typically appear as sustained active near max, rising pending, high acquire latency, and timeouts. Conversely, rising OS FDs with flat pool metrics point to other FDs such as files, pipes, native libraries, or unpooled sockets.

## 13. Measuring FDs Directly from the JVM via JMX

On JVMs supporting the Unix management extension, you can read open and max FD counts via `com.sun.management.UnixOperatingSystemMXBean`:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.OperatingSystemMXBean;
import com.sun.management.UnixOperatingSystemMXBean;

public final class FileDescriptorMetrics {
    public static void report() {
        OperatingSystemMXBean bean = ManagementFactory.getOperatingSystemMXBean();
        if (bean instanceof UnixOperatingSystemMXBean unix) {
            long open = unix.getOpenFileDescriptorCount();
            long max = unix.getMaxFileDescriptorCount();
            double ratio = max > 0 ? (double) open / max : Double.NaN;
            System.out.printf("fd_open=%d fd_max=%d fd_ratio=%.3f%n",
                    open, max, ratio);
        }
    }
}
```

This is a JDK management extension on Unix-like systems, not a portable Java SE API across all OSes/JVMs. Verify JDK/vendor and the `jdk.management` module in your runtime image. Do not assume Windows provides the same interface/semantics.

JMX provides a process-level snapshot. It does not classify FDs by file vs. socket; combine with `/proc`, `lsof`, and `ss` to drill down. When exporting metrics, use gauges `process_open_fds`, `process_max_fds`, and ratio; never put paths or FD numbers into labels due to high cardinality.

## 14. Measuring Socket Memory and TCP Pressure

Socket count does not tell the whole network-resource story. Each socket holds send/receive buffers, TCP control state, and kernel memory. Use:

```bash
# Socket summary
ss -s

# Socket memory details
ss -tanm

# Internal TCP details
ss -tani
```

`ss -m` can show receive allocations, send allocations, forward allocations, backlogs, and socket memory depending on kernel. This reflects kernel socket accounting, not Java process heap/native memory.

When socket counts are stable yet memory/network pressure climbs, check buffer sizes, throughput, retransmissions, receive queues, send queues, and whether the application reads/writes fast enough. A slow peer can keep send queues/buffers occupied longer.

## 15. Distinguishing FD Leaks, Socket Leaks, and Pool Saturation

| Symptom | Hypothesis | What to Verify |
|---|---|---|
| FD count climbs steadily with requests, stays high after traffic drops | FD leak | `/proc/<pid>/fd`, `lsof` by type/path, ownership/close paths |
| `CLOSE_WAIT` climbs and persists | Local app fails to close sockets | PID/FD mapping, HTTP body/stream/connection close |
| High `TIME_WAIT` while process FDs stay low | Connection churn | Client connect rate, keep-alive/pool reuse, ephemeral ports |
| Pool active near max, pending rising, FD count flat | Pool saturation | Borrow duration, slow queries, leaked leases, downstream latency |
| FDs near `RLIMIT_NOFILE`, low socket count | File/pipe/event FD leak or file-heavy workload | `lsof` types, `/proc/<pid>/fd`, deleted-open files |
| Low FD count yet `EMFILE` occurs in child process | Child has different `RLIMIT` or FD inheritance | `/proc/<child>/limits`, process launch configuration |
| `ENFILE` or high system-wide file handles | Host-wide file handle pressure | `/proc/sys/fs/file-nr`, host processes and kernel limit |
| `EADDRNOTAVAIL` with high `TIME_WAIT` | Ephemeral port exhaustion/churn | Local address/port range, NAT/conntrack, connect rate |

These patterns are hypotheses, not verdicts. A healthy service under peak load can legitimately have high FD counts and pool active near max; compare against baselines, capacity, and hold durations.

## 16. Workflow for Investigating Abnormal FD Growth

1. **Identify process and namespace:** obtain host/container PID, user, and network namespace.
2. **Read limits:** check `/proc/<pid>/limits` and system-wide limits.
3. **Establish baseline:** open FD count, socket counts, pool active/idle/pending, and traffic.
4. **Classify FDs:** `/proc/<pid>/fd`, `lsof -p`, group by `TYPE`/`NAME`/inode.
5. **Classify sockets:** `ss -tanp`, `ss -uanp`, `ss -xap`; inspect TCP states and endpoints.
6. **Check growth patterns:** compare over time, after traffic subsides, and after workload completion.
7. **Map to owners:** trace FDs/sockets back to the component, connection pool, stream, or library creating them.
8. **Audit close paths:** success, exceptions, timeouts, cancellations, retries, and shutdown.
9. **Verify with tests:** repeat the workload and verify FD counts plateau or return to baseline.
10. **Fix root cause:** ownership/cleanup, pool config, keep-alive, concurrency, or appropriate OS limits.

Do not declare a leak from a single snapshot. Pools and keep-alive intentionally retain idle resources; leaks show unbounded growth or fail to settle after workloads stop.

## 17. Example: Analyzing CLOSE_WAIT

Suppose `ss -tanp state close-wait` shows hundreds of `CLOSE-WAIT` sockets owned by the Java PID. Workflow:

1. Check local/peer addresses and ports to identify dependencies/routes.
2. Use `lsof -nP -p <pid> -i` or `/proc/<pid>/fd` to map socket FDs/inodes.
3. Check whether client code closes `InputStream`, response bodies, `Socket`s, channels, or JDBC proxy connections.
4. Check exception/cancel paths; happy paths may close properly while timeout paths skip cleanup.
5. Track `CLOSE_WAIT` counts over time alongside pool active/idle/pending.
6. Write tests exercising response body errors/cancellations and confirm FDs do not grow steadily.

With HTTP clients, an unconsumed or unclosed response body prevents connection reuse and keeps the socket open. With JDBC, failing to return proxy connections raises pool active even though OS sockets stay `ESTAB`.

## 18. Example: Analyzing TIME_WAIT and Ephemeral Ports

If `ss -tan state time-wait` shows high counts while `/proc/<pid>/fd` does not climb correspondingly, the service may be creating and closing many short-lived connections. The kernel holds `TIME_WAIT` after FDs close.

Check:

- Does the client enable HTTP keep-alive/connection pooling?
- Does each request instantiate a new `HttpClient`, JDBC pool, or socket?
- Are pools closed/recreated per request?
- Local ephemeral port range and connects/closes per second.
- NAT/conntrack tables if traffic passes through proxies/container networks.
- Whether connect timeouts and retries are fueling a connection storm.

Prefer connection reuse, cap connection creation rates, and fix pool lifecycles. Never blindly lower TCP `TIME_WAIT` or toggle reuse flags without understanding impacts on TCP correctness and network topology.

## 19. Resource Ownership in Java

Every API opening an FD needs an owner to close it promptly. Resources to audit:

| Java API/Resource | Cleanup |
|---|---|
| `FileInputStream`, `FileOutputStream` | try-with-resources/`close` |
| `FileChannel` | `close` after I/O and borrowers complete |
| `Socket`, `ServerSocket` | `close` when connection/listener ends |
| `SocketChannel`, `ServerSocketChannel` | `close` and deregister from selector |
| `Selector` | `close` when event loop shuts down |
| `WatchService` | `close` and stop watcher thread |
| `Process` streams | close stdin/stdout/stderr and reap process |
| `JarFile`, `ZipFile` | `close` after reading resource |
| HTTP response body stream | consume or close per client contract |
| JDBC `Connection`, `Statement`, `ResultSet` | try-with-resources; return proxy connection to pool |

Example:

```java
try (InputStream body = response.body();
     OutputStream file = Files.newOutputStream(target)) {
    body.transferTo(file);
}
```

With async APIs, method return does not mean the body has been consumed. Transfer ownership to the callback/stream consumer and close on completion or cancellation. If a task is rejected before starting, the caller must still clean up resources opened prior to submission.

## 20. Pooling and FD Lifecycles

Connection pools keep physical connections open to cut connect latency. An idle pooled connection still holds an open socket FD. Therefore, FDs not dropping to 0 when idle is normal if the pool maintains minimum idle connections or keep-alive.

Pools need:

- Maximum physical connections.
- Appropriate minimum idle or idle target.
- Acquire timeouts and waiter caps.
- Idle timeouts, max lifetimes, and keep-alive policies.
- Validation/eviction for broken connections.
- Leak detection or usage-duration telemetry.
- Shutdown/close when the application context stops.

Do not raise pool max excessively just to dodge acquire timeouts; that can exhaust database/server connections. Pool sizing must multiply across replicas: `replica_count × max_pool_size` plus other clients sharing the dependency.

## 21. Metrics to Collect

Monitor process, OS sockets, and application pools together:

| Metric | Meaning |
|---|---|
| `process_open_fds` | Currently open FDs of the process |
| `process_max_fds` | Process `RLIMIT_NOFILE` max if exposable |
| `process_fd_utilization` | Open/max ratio |
| `process_fd_growth_rate` | Rate of FD growth over time |
| `process_sockets` | Sockets belonging to the process if measurable |
| `tcp_established` | Established TCP connections in scope |
| `tcp_close_wait` | `CLOSE_WAIT` socket count |
| `tcp_time_wait` | `TIME_WAIT` socket count |
| `tcp_syn_sent` / `tcp_syn_recv` | Handshaking connections |
| `tcp_listen_queue` | Listener queue per metric/kernel exporter |
| `socket_memory` | Kernel socket memory if supported by exporter |
| `connection_pool_active` | Borrowed connections |
| `connection_pool_idle` | Idle pooled connections |
| `connection_pool_pending` | Callers waiting for connections |
| `connection_pool_acquire_duration` | Time to acquire a connection |
| `connection_pool_timeout_total` | Acquire timeout count |
| `connection_usage_duration` | Connection hold duration |
| `open_deleted_files` | Deleted-but-open files if collected |

Process/container metrics should carry finite-cardinality labels such as `service`, `instance`, `pool`, and `protocol`. Never attach FD numbers, inodes, full paths, remote ephemeral ports, or connection IDs as metric labels.

## 22. Alerting and Thresholds

Do not apply a single absolute FD count threshold to every process. Use open/max ratio, growth rate, baselines, and workload headroom:

- Warning when FD utilization remains in a high zone established by load tests (for example, starting investigation around 70–80%).
- Critical when near the hard limit or when `EMFILE`/`ENFILE`/accept failures appear.
- Alert on growth rate when FDs climb steadily despite flat or falling traffic.
- Alert on sustained `CLOSE_WAIT` growth per process/endpoint.
- Alert on high `TIME_WAIT` paired with connect rate/ephemeral port pressure, not raw count alone.
- Alert on pool pending/acquire timeouts and sustained active near max.
- Alert on large deleted-open files if disk space remains held.

70–80% is only a starting point for investigation, not a universal rule. Budget headroom for log rotation, overlapping deploys, connection bursts, health checks, and temp files. A process with max 1,024 FDs and one with 1,000,000 FDs require different policies.

## 23. Testing FD/Socket Lifecycles

A test suite should include:

1. Repeatedly opening/closing files and verifying FD count returns to baseline.
2. Consuming/closing HTTP response bodies across successes, errors, timeouts, and cancellations.
3. Returning JDBC connections to the pool across acquire/use/exception/rollback/close.
4. Graceful client/server socket closure without accumulating `CLOSE_WAIT`.
5. Keep-alive load tests verifying FDs plateau at pool size.
6. Connection churn tests observing `TIME_WAIT` and ephemeral ports.
7. Executor rejection/cancel-before-start still closing pre-opened resources.
8. Shutdown closing listeners, clients, selectors, and pools in proper order.
9. Deleted-but-open file tests verifying FDs hold disk blocks until close.
10. Near-limit FD tests producing controlled errors and firing alerts before exhaustion.
11. Soak tests tracking FDs, socket states, pool metrics, and threads across multiple traffic cycles.

Compare counts before/after workloads, but do not require FDs to hit 0 if pools/keep-alive retain idle resources by design. What matters is that counts plateau at expected levels and drop when pools close/evict.

## 24. Common Mistakes

- **Treating every request as one FD:** keep-alive and HTTP/2 multiplex requests/streams over sockets; measure each layer.
- **Using the shell's `ulimit -n` as the JVM's limit:** read `/proc/<pid>/limits`.
- **Treating `TIME_WAIT` as an FD leak:** the process usually closed the FD; check connection churn and ephemeral ports.
- **Ignoring `CLOSE_WAIT`:** the peer closed, yet the app hasn't closed its local socket; trace ownership/close paths.
- **Counting sockets to infer pool active:** idle connections are sockets too; HTTP/2 streams are not separate sockets.
- **Watching only pool total:** monitor active, idle, pending, acquire latency, and usage duration.
- **Raising FD limits to mask leaks:** leaks keep growing and can pressure kernel/system-wide limits.
- **Relying on one snapshot:** pools legitimately retain idle connections; watch trends and plateaus.
- **Forgetting response bodies/streams on async paths:** methods return before resources close.
- **Closing shared resources when one borrower finishes:** enforce clear owners and leases.
- **Ignoring deleted-but-open files:** paths vanish while disk blocks stay held.
- **Reading sockets from the wrong namespace:** container network namespaces can differ from the host.
- **Using remote endpoints/FDs/inodes as metric labels:** causes high cardinality and operational pain.

## 25. Investigation and Operations Checklist

- Have open FD counts and exact process soft/hard limits been measured?
- Have they been compared with `fs.file-max`, `fs.nr_open`, and system-wide file handles?
- Have FDs been classified by file/socket/pipe/eventfd/epoll?
- Are deleted-but-open files holding disk space?
- Are sockets inspected inside the right network namespace?
- Are `ESTAB`, `CLOSE_WAIT`, `TIME_WAIT`, `SYN-SENT`, and listener backlogs distinguished?
- Does high `TIME_WAIT` correlate with connection churn or ephemeral port pressure?
- Is `CLOSE_WAIT` rising over time and mapped to an owner?
- Do pool active/idle/total/pending and acquire latency match capacity?
- Do HTTP response bodies, JDBC connections, files/channels, and sockets close on every path?
- Do async cancellations/rejections clean up resources opened before task handoff?
- Does shutdown close listeners, clients, selectors, and pools in proper order?
- Do metrics cover FD utilization/growth, socket states, and pool pending/timeouts?
- Do alerts leave enough headroom before hitting `EMFILE`/`ENFILE`?
- Have load/soak tests verified that FD/socket counts plateau?

## 26. Conclusion

FDs, sockets, and connection pools are related yet non-interchangeable perspectives. FDs tell you how many kernel descriptors the process holds; `ss` shows socket states inside the network namespace; connection pools show logical connections that are active, idle, or awaited by callers. Persistent `CLOSE_WAIT` usually suggests the local application has not closed sockets, whereas high `TIME_WAIT` usually reflects connection churn even after process FDs are closed.

Start from `/proc/<pid>/limits` and `/proc/<pid>/fd`, use `lsof` to classify descriptors, `ss` to inspect TCP/Unix socket states, JMX to track open/max FDs inside the JVM, and pool metrics to follow borrower lifecycles. Correlate trends over time with traffic and pool capacity; raise limits only after confirming legitimate workloads and host headroom. Every file, stream, socket, channel, and connection needs an owner to close it promptly across success, exception, timeout, cancellation, and shutdown paths.
