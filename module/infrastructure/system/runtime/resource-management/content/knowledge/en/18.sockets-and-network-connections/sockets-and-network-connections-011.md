# Detecting Socket Leaks and Abnormally Long-Lived Connections

## 1. Sockets Are Bounded Runtime Resources

Every open network connection can hold a socket in the kernel and a file descriptor/handle in the process. Sockets also retain send/receive buffers, TCP state, peer information, timers, and sometimes TLS state, request contexts, or application-layer connection-pool entries.

A long-lived socket is not automatically a leak. HTTP keep-alive, WebSockets, gRPC streams, database connection pools, and message brokers routinely hold connections long-term for reuse. A problem arises when connection count or age exceeds intended policies, the owner loses track of them, or inactive connections continue occupying descriptors, memory, and dependency capacity.

In the **RUNTIME_RESOURCE_MANAGEMENT** module, you must identify:

- Which sockets belong to listeners, client requests, connection pools, or background workers.
- Which connections are active, legitimately idle, waiting on I/O, or have lost their peer.
- Who owns each socket and who must close it.
- How long connections have been held, when they last had activity, and why they have not closed.
- Whether socket counts fit within file descriptor limits, ephemeral ports, and dependency capacity.

A **socket leak** occurs when an application holds or loses management over a socket without closing it when the work lifecycle ends. A **long-lived connection** is a connection that stays open long-term; it can be legitimate when it has a clear owner, purpose, idle/lifetime limits, and health check mechanisms.

## 2. Sockets, File Descriptors, and Connection Pools

In Java, a **Socket** object represents a network connection endpoint. In the OS, a socket is typically backed by a file descriptor on Unix-like systems or a socket handle on Windows.

An application can open several types of sockets:

- **Listening sockets:** awaiting incoming connections, e.g., an HTTP server.
- **Accepted sockets:** specific connections accepted by the server.
- **Outbound sockets:** client connections to databases, HTTP services, brokers, or other endpoints.
- **Pooled sockets:** physical connections retained for reuse.
- **Datagram sockets:** UDP endpoints, which lack TCP connection states like ESTABLISHED/CLOSE_WAIT.

Distinguish three layers:

| Layer | Object | Lifecycle |
|---|---|---|
| Application handle | Java Socket, SocketChannel, HTTP response, JDBC Connection lease | Created and closed or returned by code/components |
| OS socket | TCP/UDP endpoint and file descriptor/handle | Created/closed via system calls, retains kernel state |
| Logical connection | Request, stream, transaction, or pool lease | May end before the physical socket closes |

In particular, **JDBC Connection.close()** in a connection pool typically returns the lease to the pool for reuse. It does not necessarily close the physical TCP socket right away. Conversely, closing a physical socket while the pool still considers the connection valid can cause the next borrow to fail.

HTTP/2 and multiplexing also change how counts work: one TCP socket can carry many concurrent logical streams. Do not treat active request count as socket count, nor assume one request equals one TCP connection.

## 3. Socket Leaks vs. Legitimate Long-Lived Connections

| Symptom | Potentially a Leak | Potentially Legitimate |
|---|---|---|
| Long-lived ESTABLISHED | No owner, no traffic, no timeout | WebSocket, gRPC, idle pool, or long-lived session |
| Steadily rising CLOSE_WAIT | App has not closed socket after peer sent FIN | Possible close handling bug on a specific call path |
| Many TIME_WAIT | Opening/closing connections too rapidly, ephemeral port pressure | Normal after client-initiated connection closes |
| FD count climbs without dropping | Lost handle to socket/stream or missing cleanup | Pool scaling up to max then stabilizing |
| Pool active climbs and does not drop | Leases unreturned or tasks stuck | Genuine workload increase |
| Many idle pool connections | Idle retention possibly configured too high | Pool keeping warm connections to reduce connect/TLS cost |
| High-age connection with traffic | Possibly missing max lifetime if peer caps age | Intentional connection reuse |

Do not apply one age threshold across all connections. WebSockets can live for hours; HTTP client pools may keep idle sockets for tens of seconds; database connections may be recycled per pool max lifetime. Evaluate by connection type and dependency contract.

## 4. TCP States Guide Investigation

TCP states reflect an endpoint's status during opening, data transfer, and closing. OS tools typically display state from the perspective of the host being inspected.

| State | Practical Meaning | What to Check |
|---|---|---|
| LISTEN | Server socket awaiting incoming connections | Whether listener count matches configuration |
| SYN_SENT | Sent SYN, waiting for connection open reply | Endpoint, firewall, connect timeout, network path |
| SYN_RECV | Received SYN, awaiting handshake completion | Backlog, incoming connection load, and peer |
| ESTABLISHED | TCP connection is open | Legitimate active/idle, age, traffic, and owner |
| CLOSE_WAIT | Peer sent FIN; local endpoint got EOF yet app has not closed socket | Call path missing close, stuck task, or unclosed response body |
| FIN_WAIT_1 | Local initiated close and awaits ACK/FIN | Whether connection closing is progressing |
| FIN_WAIT_2 | Local received ACK for FIN and awaits peer closing remaining direction | Half-close, peer keeping send open, or timeout policy |
| LAST_ACK | Local sent FIN and awaits final ACK | Whether peer/network is responding |
| TIME_WAIT | Kernel holds state post-active-close to handle delayed segments and avoid confusing new connections | Connection churn, ephemeral port pressure |

### 4.1. CLOSE_WAIT Usually Signals Inspecting Code

When the peer sends FIN, TCP signals EOF locally. The application must decide to end the session and close the socket. If sockets linger in CLOSE_WAIT, look for code paths that read EOF without closing the Socket/stream or tasks stuck before cleanup.

A few CLOSE_WAIT sockets may briefly appear while the application processes final data. What matters is a continuously climbing count, long state age, and counts failing to drop after load subsides.

### 4.2. TIME_WAIT Is Not a Leaked Socket Descriptor

TIME_WAIT normally appears after an endpoint actively closes a TCP connection. The kernel holds state briefly to handle late segments and protect connection tuple reuse.

A socket already closed at the process level may have no file descriptor left even while the kernel still displays TIME_WAIT. Therefore, high TIME_WAIT typically reflects connection churn or frequent connection closes, and does not by itself prove the application forgot to close sockets.

Rising TIME_WAIT can pressure ephemeral ports when a client opens too many new connections to the same endpoint. Mitigations usually lie in connection reuse, pools, keep-alive, and bounding connection creation; do not arbitrarily lower TCP timers or enable poorly understood kernel flags.

### 4.3. FIN_WAIT_2 and Half-Close

TCP allows one side to close its send direction while still receiving data. FIN_WAIT_2 can occur when the local side sent FIN and the peer has not closed the opposite direction. This may be valid half-close behavior or a sign the peer failed to terminate the session.

Check whether the protocol uses half-close, whether the application is awaiting EOF, and whether a deadline exists for the remainder of the session. Do not equate FIN_WAIT_2 with CLOSE_WAIT: the two states describe opposite sides and different stages of closing.

## 5. Common Causes of Socket Leaks

### 5.1. Not Closing Sockets on Every Branch

A method that opens a socket and closes it only at the end of the happy path can leak when connect, read, parsing, or business logic throws an exception. Fix this by scoping the resource with try-with-resources so close runs on every exit path.

### 5.2. Accepted Sockets Not Handed Off or Closed

A server accepts a connection and submits a handler to an executor. If the executor rejects the task, the accepted socket must still be closed. Omitting the rejection branch leaves the client socket open with no worker handling it.

### 5.3. HTTP Response Bodies Not Consumed/Closed

An HTTP client can reuse a connection once the response body is consumed. If the body is exposed as a stream and forgotten by the application, the connection may fail to return to reusable state or resources may remain held.

### 5.4. JDBC Connection Leases Not Returned

A method borrowing a Connection from a pool and forgetting close after an exception can exhaust the pool. Physical sockets remain pool-managed while leases stay held; at the TCP layer you may see long-lived ESTABLISHED connections while pool metrics report high active and low idle counts.

### 5.5. Tasks Hung While Holding Sockets

A worker may wait indefinitely on a read or wait for a protocol peer that never sends a full frame. Both socket and thread stay pinned. Without read timeouts, request deadlines, or cancellation, held connections climb with load.

### 5.6. Retries Opening New Connections Without Closing Old Ones

If each retry opens a new socket while leaving the previous socket behind on timeout/exception, descriptor counts can grow faster than active requests.

### 5.7. Unbounded Pools or Overly Long Idle Retention

A pool without a max size limit can open more connections than dependencies tolerate. A pool keeping idle connections forever consumes FDs and memory even after traffic drops. Configure max size, idle timeout, max lifetime, and connection validation rules as needed.

## 6. Socket Ownership and Lifecycle in Java

A component opening a Socket must define an owner responsible for closing it. Ownership can be transferred, provided there is a clear handoff point.

Simple rules:

- A method creating a Socket is responsible for closing it unless handed off.
- When transferring a Socket to a handler/task, the handler assumes ownership and must close it.
- Callers must not close a socket transferred to another owner unless the cancellation protocol specifies it.
- Pools own physical sockets; callers own leases and must return leases.
- Server components own ServerSocket listeners and close them on shutdown.
- Accepted sockets have separate lifecycles and do not close automatically merely because the listener closes.

### 6.1. Client Socket with Connect Timeout and Read Timeout

The example below assumes the protocol returns a known exact byte count. The socket closes even if connect, write, or read fails.

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.Socket;

byte[] exchange(
        InetSocketAddress endpoint,
        byte[] request,
        int expectedResponseBytes) throws IOException {

    try (Socket socket = new Socket()) {
        socket.connect(endpoint, 3_000);
        socket.setSoTimeout(5_000);

        OutputStream output = socket.getOutputStream();
        output.write(request);
        output.flush();

        InputStream input = socket.getInputStream();
        byte[] response = input.readNBytes(expectedResponseBytes);

        if (response.length != expectedResponseBytes) {
            throw new EOFException("Peer closed before full response arrived");
        }

        return response;
    }
}
~~~

In the example:

- **connect timeout** limits connection establishment time.
- **SO_TIMEOUT** limits a single blocking read wait.
- try-with-resources closes the socket on both success and failure paths.
- Protocol framing determines how many bytes to read; never use readAllBytes if the peer keeps the connection open without sending EOF.

SO_TIMEOUT is not an overall deadline for the entire request. Multiple reads can each wait up to the timeout. Use a monotonic request-layer deadline and pass remaining time to each step. Classic Java Socket also lacks a portable write timeout equivalent to SO_TIMEOUT; for writes that can block, consider non-blocking I/O, deadline-aware client APIs, or cancellation closing the socket per contract.

### 6.2. Server Accept and Transferring Ownership to Workers

The listener owns ServerSocket. Each accepted Socket must be transferred to a handler or closed if submission fails.

~~~java
import java.io.IOException;
import java.net.ServerSocket;
import java.net.Socket;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

void acceptLoop(ServerSocket listener, Executor executor)
        throws IOException {

    while (!Thread.currentThread().isInterrupted()) {
        Socket client = listener.accept();

        try {
            executor.execute(() -> handleClient(client));
        } catch (RejectedExecutionException rejected) {
            try {
                client.close();
            } catch (IOException closeFailure) {
                rejected.addSuppressed(closeFailure);
            }
            throw rejected;
        }
    }
}

void handleClient(Socket client) {
    try (Socket socket = client) {
        socket.setSoTimeout(10_000);
        processProtocol(socket.getInputStream(), socket.getOutputStream());
    } catch (IOException failure) {
        recordClientFailure(failure);
    }
}
~~~

This example illustrates ownership. In real services, the listener needs its own shutdown lifecycle: closing ServerSocket to unblock accept, stopping new task submissions, and awaiting the executor within a deadline. If the executor is shared, the component must close only rejected accepted sockets; never shut down the entire shared executor.

Once the task is submitted successfully, the handler owns the client socket and closes it inside try-with-resources. Do not retain extra references that allow another component to accidentally close it while the handler is using it.

## 7. HTTP Clients and Response Bodies

HTTP clients typically maintain a connection pool to reuse TCP/TLS connections. High ESTABLISHED counts can be normal when the pool enforces clear max size and idle policies.

For InputStream response bodies, always consume or close the body:

~~~java
import java.io.InputStream;
import java.net.http.HttpResponse;

HttpResponse<InputStream> response =
    client.send(request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    body.transferTo(destination);
}
~~~

Closing the body frees response-bound resources and lets the HTTP client manage the connection per implementation semantics. Using BodyHandlers.ofString() or ofByteArray() materializes the body before send returns, though watch memory costs for large payloads.

For async requests, completion stages must handle response bodies even if parents are canceled or error out. Never drop body references inside callbacks. With WebSockets or streaming responses, long-lived connections can be valid yet require explicit close handshakes, idle policies, and clear owners.

HTTP/2 can multiplex multiple streams over a single TCP connection. An old connection does not mean a request has been stuck for long. Monitor logical streams/requests and connections separately.

## 8. JDBC Connection Pools: Leases Differ from Physical Sockets

With a connection pool, the application borrows a logical Connection lease. Calling close typically returns the lease to the pool; the physical TCP connection may remain open for reuse.

~~~java
try (var connection = dataSource.getConnection();
     var statement = connection.prepareStatement(
         "select status from orders where id = ?")) {

    statement.setLong(1, orderId);

    try (var result = statement.executeQuery()) {
        if (result.next()) {
            return result.getString("status");
        }
    }
}
~~~

Failing to close Connection leases can exhaust the pool even while physical socket counts stay flat. Monitor both pool metrics and socket states.

Key metrics:

- Active/leased connections.
- Idle connections.
- Pending borrowers.
- Connection acquisition latency and timeouts.
- Usage/hold duration.
- Connection creation and validation failures.
- Physical connection age and idle duration if exposed by the pool.

A long-active connection can be a legitimate transaction or a leak. Treat leak detection thresholds as investigation signals rather than automatically assuming every threshold breach is a bug; long queries or valid transactions can take time.

### 8.1. Idle Timeout, Max Lifetime, and Keepalive

Pools commonly provide these policies:

- **Maximum pool size:** bounds physical connection count.
- **Idle timeout:** closes excess idle connections after a period.
- **Maximum lifetime:** replaces connections at max age to avoid holding sockets past proxy/database limits.
- **Keepalive/validation:** tests or maintains connections per policy.
- **Acquisition timeout:** bounds how long callers wait for a lease.

Choose values aligned with database, load balancer, NAT, and proxy timeouts. Max lifetime generally needs to be safely shorter than the dependency's connection age limit if the pool should proactively recycle before the peer closes. Do not set keepalive too aggressively, as probes consume network and database resources.

### 8.2. Returning Leases on Task Cancellation

If a task is interrupted during a query, the driver must respond to cancellation per contract. Use try-with-resources so Connection, Statement, and ResultSet close when the method exits. Query timeouts or driver-specific cancel calls may be needed; interrupting a thread alone does not guarantee every JDBC driver halts I/O immediately.

Never return a Connection to the pool while another thread is still using it. Cancellation must finish the operation before the lease is returned.

## 9. Abnormally Long-Lived Connections: Classifying by Age and Activity

Connection age and idle duration are two distinct concepts:

- **Connection age:** time since the TCP connection was created.
- **Idle duration:** time since the last activity.
- **Lease duration:** time a caller has held a pooled connection.
- **Request duration:** how long a request/stream has been running.
- **Time since last successful I/O:** time since the last successful byte send/receive.

A connection with an age of 4 hours and steady traffic may be completely legitimate. A connection with an age of 20 minutes and idle time of 19 minutes may breach idle policy. A JDBC lease held for only 30 seconds may be abnormal if its query already finished.

Set distinct policies per connection type:

| Type | Policies to Review |
|---|---|
| HTTP keep-alive pool | Max idle, max lifetime, pool size, stale validation |
| WebSocket | Ping/pong, idle timeout, max session age, close handshake |
| gRPC stream | Deadlines, keepalive, max connection age, graceful shutdown |
| JDBC pool | Max pool size, lease duration, idle timeout, max lifetime |
| Message broker | Heartbeats, consumer lifecycle, reconnect/backoff |
| Raw TCP client | Connect/read deadlines, framing, heartbeats, and close protocol |

## 10. Timeouts and Keepalives Across Layers

No single timeout solves every form of long-held connection.

### 10.1. Connect Timeout

Limits TCP connection setup duration. Without it, a single connect attempt can hang substantially depending on network path and OS behavior.

### 10.2. Read Timeout

Limits how long a blocking read waits. With Java Socket, SO_TIMEOUT applies to reads; expiration typically throws SocketTimeoutException without automatically closing the socket. The application must decide whether to retry, continue, or close.

### 10.3. Request Deadline

Limits total duration across DNS, connect, TLS handshake, sending request, awaiting response, and reading body. Deadlines must propagate across steps; individual timeouts must not sum past the total budget.

### 10.4. TCP Keepalive

TCP keepalive consists of OS-layer probes to detect unresponsive peers on idle connections. Default probe intervals can be long and vary by OS. It does not replace application heartbeats or request timeouts.

### 10.5. Application Heartbeats

WebSocket ping/pong, gRPC keepalive, or protocol heartbeats verify peers at the application layer. Bound frequency, timeouts, and failure actions. Do not send constant heartbeats on every connection if workload and network policy do not require them.

### 10.6. Idle Timeout and Maximum Lifetime

Idle timeout closes connections with no activity for a policy interval. Maximum lifetime recycles connections by age even while active, commonly used to stay within proxy/database age limits or rebalance connections.

Timeouts must align across client, pool, proxy, load balancer, and server. If the server closes after 60 seconds idle while the client pool holds for 5 minutes, callers can borrow stale connections and hit resets. Set client idle timeout safely below server idle timeout or enable validation/keepalive per contract.

## 11. Detecting Leaks via File Descriptors and Socket States

### 11.1. Linux

Common commands:

~~~bash
ss -tanp
ss -s
lsof -nP -p <pid> -iTCP
ls -l /proc/<pid>/fd
cat /proc/<pid>/limits
~~~

- **ss -tanp** shows TCP sockets and process associations when permissions allow.
- **ss -s** summarizes socket states.
- **lsof** maps sockets to processes/file descriptors.
- **/proc/<pid>/fd** lists descriptors currently held by the process.
- **/proc/<pid>/limits** shows resource limits, including open files.

Counting descriptors:

~~~bash
find /proc/<pid>/fd -maxdepth 1 -type l | wc -l
~~~

This gives total FDs, not just sockets. To count sockets specifically, inspect symlink targets matching socket inodes or filter via lsof/ss. Commands require appropriate permissions and outputs shift dynamically as the process opens/closes descriptors.

### 11.2. Windows

PowerShell can group TCP connections by state and owning process:

~~~powershell
Get-NetTCPConnection -OwningProcess <pid> |
    Group-Object State |
    Select-Object Name, Count
~~~

Or use:

~~~powershell
netstat -ano
~~~

PIDs in the output map connections to processes. Administrative privileges, Windows version, and network namespaces can affect visible data.

### 11.3. Containers and Network Namespaces

In containers, run tools inside the target PID/network namespace or use host-level tooling to inspect the corresponding process. Sockets may not appear across different namespaces. Correlate container PIDs with host PIDs and `/proc` access rights.

Do not compare socket counts inside a container with host-wide totals across different namespace scopes. Also account for process/container file descriptor limits and node ephemeral port ranges.

## 12. Reading TCP State Patterns to Narrow Scope

Common patterns:

| Observed Pattern | Investigation Direction |
|---|---|
| CLOSE_WAIT climbing over time | App failing to close after EOF, forgotten responses/streams |
| ESTABLISHED growing unexplained by pool idle/active | Unpooled sockets, orphan tasks, or unclosed clients |
| Idle ESTABLISHED exceeding policy | Keep-alive mismatch, pool idle timeout, or heartbeats |
| Very high TIME_WAIT | Connection churn, lack of reuse, clients opening/closing rapidly |
| SYN_SENT climbing | Connect timeouts, unresponsive endpoints, routing/firewalls |
| FD count climbing while socket count stays flat | Leaks of files, pipes, event handles, or non-socket resources |
| Pool active high, pending rising, socket count stable | Leases held too long, slow queries, or pool undersized for workload |
| High socket count with low requests | Oversized idle pool, long-lived streams, or orphan connections |

These are diagnostic signals, not definitive proof. Take multiple snapshots over time and correlate with application metrics.

## 13. Metrics for Early Detection of Socket Leaks

Collect across process, network clients, and pools.

| Metric | Meaning |
|---|---|
| process_open_fds | Total file descriptors held by process |
| process_fd_limit | Descriptor limit |
| tcp_connections_by_state | TCP connections broken down by state |
| sockets_open | Open socket handles per component |
| connection_age | Connection age |
| connection_idle_duration | Time since last I/O |
| active_connections | Connections currently serving work |
| idle_connections | Pooled connections retained yet unborrowed |
| pending_borrowers | Callers waiting for a connection |
| connection_acquire_duration | Time to acquire a connection |
| connection_lease_duration | Lease hold duration |
| connect_latency | Connection setup latency |
| tls_handshake_duration | TLS handshake duration |
| read_timeout_total | Read timeout occurrences |
| connection_reset_total | Reset connections |
| connection_close_total | Closes by component/reason |
| rejected_connections_total | Connections rejected due to capacity |

Never place high-cardinality remote IPs, ports, socket IDs, request IDs, or connection IDs into metric labels. Use bounded labels like service, pool, dependency name, protocol, and connection role. Traces/logs can record peer addresses when needed for investigation under proper redaction/protection.

### 13.1. Watch Trends, Not Just Snapshots

A pool with 100 idle connections may be normal if max size is 100 and the service just handled a burst. If connection count climbs steadily from 10 to 100 and then 200 while configured max is 100, multiple pool instances or unpooled sockets may exist.

Track:

- Current value and peak.
- Rate of change.
- Max age and max idle duration.
- Connections exceeding idle/lifetime policies.
- Discrepancy between OS socket counts and pool-reported physical connections.
- Connection open/close rates.
- FD usage relative to process limit.

When FD usage nears the limit, opening new files or sockets can fail even while CPU and heap look healthy.

## 14. Socket Leak Investigation Workflow

### Step 1: Identify Process and Limits

Record PID, container/namespace, open FD count, and file descriptor limit. Determine how many listeners, pools, and client components the service runs.

### Step 2: Capture TCP States and Peers

Use ss/lsof or platform tools to group connections by state, local port, remote endpoint, and owning process. Separate listeners, outbound clients, and accepted sockets.

### Step 3: Compare Against Application Metrics

Cross-check OS socket counts against HTTP/JDBC/broker pool sizes, active/idle/pending counts, and in-flight requests/streams. Large gaps point to unpooled sockets or client components missing metrics.

### Step 4: Isolate Anomalous Groups

Prioritize climbing CLOSE_WAIT, idle ESTABLISHED past policy, steadily rising FD counts, or connection ages past max lifetime. Never treat standalone TIME_WAIT as an FD leak.

### Step 5: Correlate with Threads/Tasks

Take thread dumps and locate workers blocked on socket reads, TLS handshakes, JDBC, HTTP bodies, or queues. Match stack traces to connection owners and request traces.

### Step 6: Find Uncleaned Call Paths

Audit exception, timeout, cancellation, rejection, and callback paths. Locate places opening sockets/responses/leases without try-with-resources or completion cleanup.

### Step 7: Fix and Verify

Establish clear owners, timeouts, pool limits, and cleanup. Run representative load; after load drops, verify FD/socket counts return to baseline and do not ratchet upward across cycles.

## 15. Example: Rising CLOSE_WAIT After Peer Close

An HTTP client or raw TCP client may read EOF without exiting its handler or closing its socket. Investigate:

1. Identify which PID and component own the CLOSE_WAIT sockets.
2. Find the threads or tasks handling those sockets.
3. Verify whether code checks for EOF and exits the loop.
4. Verify all exception/cancellation branches run cleanup.
5. Check whether response bodies/streams were left unclosed.
6. Enforce read timeouts and deadlines if the protocol could wait forever.
7. Ensure the handler closes the socket inside finally/try-with-resources.
8. Rerun the workload and confirm CLOSE_WAIT returns to baseline.

Example read loop that must terminate on EOF:

~~~java
void copyUntilEof(InputStream input, OutputStream output)
        throws IOException {
    byte[] buffer = new byte[8192];
    int count;

    while ((count = input.read(buffer)) != -1) {
        output.write(buffer, 0, count);
    }
    output.flush();
}
~~~

This function finishes only when the peer sends EOF or read throws an error/timeout. If the protocol uses keep-alive without EOF between messages, use framing (length prefix, delimiter, or protocol parser) instead of reading until EOF. The outer socket owner must still close the socket when the session ends.

## 16. Preventing Connection Leaks in Clients and Servers

Practical rules:

- Open sockets in scopes with clear owners and closes.
- Configure connect timeouts, read timeouts, and overall deadlines.
- Close HTTP client response bodies.
- Return JDBC leases via try-with-resources.
- Cap pool size, idle duration, and maximum lifetime.
- Close accepted sockets if the executor rejects the task.
- Close ServerSocket to unblock accept on shutdown.
- Do not hold connections across long CPU tasks or user waits.
- Do not create a new connection per request when protocol/pool supports reuse.
- Use backoff on reconnects to prevent connection storms.
- Use heartbeats and idle timeouts for long-lived protocols.
- Never rely on garbage collection/finalization to close sockets.

## 17. Sockets, Ephemeral Ports, and File Descriptor Limits

Every outbound TCP connection typically uses one local ephemeral port and one file descriptor. There are two distinct kinds of pressure:

- **FD exhaustion:** process hits its open files limit; cannot open more sockets/files.
- **Ephemeral port exhaustion:** no suitable tuple/port remains for new outbound connections, commonly seen when opening/closing connections rapidly to the same destination.

A process can have available FDs yet fail to open connections due to ephemeral port pressure. Conversely, a process can run out of FDs even with plenty of ephemeral ports remaining.

Mitigations must target the cause:

- Reuse connections via pools/keep-alive.
- Limit concurrent connections.
- Set connect timeouts and retry backoff.
- Reduce connection churn.
- Monitor FD limits and ephemeral port usage.
- Avoid opening new sockets inside every retry iteration.
- Do not arbitrarily raise ulimits or port ranges without checking system capacity.

## 18. Graceful Shutdown and Closing Connections

During service shutdown:

1. Stop accepting new requests/connections.
2. Close listeners or stop accepting.
3. Stop issuing new leases from pools.
4. Allow in-flight requests/streams to complete within a deadline.
5. Cancel remaining tasks per cancellation policy.
6. Close component-owned sockets and release pools.
7. Wait for executors and connection managers to terminate.
8. Record connections still open past the deadline.

Closing a listener does not automatically close all accepted sockets. Pools or HTTP clients must be closed per their owner's lifecycle. For WebSockets/gRPC, send close handshakes/GOAWAY or graceful protocol shutdown frames before closing TCP.

Never let shutdown wait indefinitely on silent peers. Deadlines and cancellations must propagate to operations holding sockets.

## 19. Common Mistakes

- **Treating every long ESTABLISHED as a leak:** may be valid keep-alive or long-lived streams.
- **Treating TIME_WAIT as an FD leak:** typically kernel-held state after active close.
- **Ignoring rising CLOSE_WAIT:** app may be failing to close after peer FIN.
- **Looking only at socket count:** compare against FDs, pools, requests, and thread/task metrics.
- **Omitting connect/read timeouts:** tasks can hold sockets indefinitely.
- **Treating SO_TIMEOUT as a request deadline:** timeout applies to a single blocking read.
- **Forgetting to close HTTP response bodies:** prevents connection reuse or pins resources.
- **Forgetting to return JDBC leases:** exhausts pools even while physical socket counts stay flat.
- **Shutting down shared executors or clients from a request:** breaks resources for other components.
- **Failing to close accepted sockets on task rejection:** leaves sockets without handler owners.
- **Relying on GC to reclaim sockets:** cleanup timing is non-deterministic.
- **Enabling TCP keepalive thinking it provides application heartbeats:** two mechanisms at different layers.
- **Retrying connects without backoff:** triggers connection storms and ephemeral port pressure.
- **Raising FD limits without finding leaks:** merely delays the outage.
- **Ignoring namespaces/containers:** host and process metrics may have different scopes.

## 20. Socket Leak Detection and Prevention Checklist

- [ ] Every Socket/SocketChannel has a clear owner and close point.
- [ ] Listeners, accepted sockets, and outbound sockets have separate lifecycles.
- [ ] All success, exception, timeout, cancellation, and rejection paths clean up.
- [ ] HTTP response bodies are consumed or closed.
- [ ] JDBC Connection leases are returned to the pool.
- [ ] Pools configure max size, idle timeout, max lifetime, and acquisition timeout.
- [ ] Connect timeouts, read timeouts, and request deadlines are configured.
- [ ] Long-lived connections have owners, heartbeat/idle policies, and close protocols.
- [ ] FD counts, FD limits, and TCP states are monitored per process.
- [ ] CLOSE_WAIT, TIME_WAIT, FIN_WAIT_2, and ESTABLISHED are distinguished.
- [ ] OS socket counts are reconciled with pool metrics and in-flight application work.
- [ ] Connection age, idle duration, lease duration, and pending borrowers are tracked.
- [ ] Ephemeral port pressure and connection churn are checked.
- [ ] Reconnect backoff and concurrency limits exist.
- [ ] Shutdown enforces deadlines, closes listeners, and awaits connection owners.
- [ ] Ran load/soak tests and confirmed socket counts return to baseline afterward.

## 21. Guiding Principles

- Sockets are bounded kernel resources; every connection needs a clear owner and lifecycle.
- Distinguish application handles, OS sockets, and logical connections/leases.
- Long-lived connections are not automatically leaks; evaluate by age, idle duration, traffic, and protocol policy.
- Prolonged CLOSE_WAIT usually points to missing application closes; TIME_WAIT is usually post-active-close kernel state.
- Idle ESTABLISHED may be valid pools or sessions; reconcile with owners and idle timeouts.
- Use try-with-resources for sockets and return connection leases on all paths.
- Enforce connect timeouts, read timeouts, overall deadlines, pool limits, and reconnect backoff.
- Close response bodies, rejected accepted sockets, and listeners on shutdown.
- Monitor FDs, TCP states, connection pools, tasks/threads, and ephemeral ports together.
- Verify post-load that socket/FD counts drop back to baseline without ratcheting upward across cycles.

Detecting socket leaks requires combining TCP state, file descriptor counts, age/idle durations, and pool/task-layer metrics. When every connection has a clear owner, timeouts, and cleanup, applications can reuse valid long-lived connections while still catching abandoned sockets, exhausted pools, and out-of-budget network resource growth.
