# Keepalive and Detecting Unusable Connections

A socket can remain alive in the JVM and appear in the TCP ESTABLISHED state even when the network path is broken or the peer can no longer process requests. When one end loses power, a process hangs, a NAT/proxy deletes its mapping, or a firewall drops connection state, the application may not receive FIN/RST to immediately learn the connection is lost. The next read/write may wait a long time, time out, or fail after TCP retransmissions.

Keepalive helps detect some idle TCP connections that are no longer responding via transport-layer probes. However, TCP keepalive does not prove the remote application is healthy; the peer kernel can reply to probes even if the application process is deadlocked. To verify application-layer processing capability, protocol-level heartbeats or health requests with responses are required.

This lesson distinguishes TCP keepalive from HTTP connection reuse and application heartbeats; explains half-open connections, timeouts, and stale connections in pools; and guides configuring Java sockets, monitoring network state, and designing connection lifecycles to avoid retaining unusable sockets.

## Learning Objectives

After this lesson, learners can:

- Explain TCP keepalive and why a connection can enter a half-open state.
- Distinguish TCP keepalive, HTTP persistent connections, and application heartbeats.
- Understand the limitations of Socket.isConnected(), isClosed(), and TCP ESTABLISHED.
- Configure SO_KEEPALIVE in Java and recognize platform-dependent extended options.
- Distinguish connect timeout, read timeout, write deadline, and request deadline.
- Detect stale connections in HTTP clients, JDBC pools, and socket pools.
- Choose between validation-on-borrow, keepalive for idle connections, and connection lifetimes.
- Design ping/pong, missed-heartbeat policies, and safe retries.
- Diagnose issues with ss, lsof, thread dumps, JFR, and metrics.
- Close, replace, or return connections to pools according to ownership and protocol state.

## 1. Why Can a Connection Become Unusable?

TCP provides a stateful byte stream connection. After the handshake completes, both sides can send data. However, kernel state is not proof that the application at the other end is still processing work.

A connection can become unusable because:

- The peer process was killed or crashed.
- The peer machine lost power or network connectivity without sending FIN/RST.
- A firewall, NAT, or load balancer evicted idle connection state.
- A proxy closed the connection after an idle timeout.
- Network routes changed or an intermediary dropped packets.
- The peer application is alive, yet processing threads are hung.
- The server restarted and the old connection is no longer valid.
- The connection pool held the socket longer than the server allows.

### Half-Open Connections

Half-open typically describes a situation where the two endpoints no longer share the same view of connection state. One side still thinks the connection exists; the other side or the network path has been lost.

Example:

1. The client opens a TCP connection to the server.
2. The server or network drops abruptly.
3. The client receives neither FIN nor RST.
4. The socket on the client may still show as ESTABLISHED.
5. The client later sends data and waits for ACK/response.
6. Only upon retransmission failure, timeout, failed keepalive probe, or application deadline does the client detect the problem.

No simple local property read guarantees immediate detection of every half-open connection.

## 2. How Does TCP Keepalive Work?

TCP keepalive is a transport-layer mechanism. When a TCP socket has no traffic for long enough, the OS can send probes to check whether the peer still responds at the TCP level.

If the peer TCP stack is active and the network path permits, the peer typically replies with an ACK. If no response arrives after the configured number of attempts and intervals, the kernel may consider the connection dead and report an error to the application on the next I/O operation or via the corresponding socket mechanism.

Common parameters:

| Parameter | Meaning |
|---|---|
| Keepalive idle time | Time the socket has no traffic before the first probe |
| Probe interval | Interval between subsequent probes |
| Probe count | Number of failed probes before the kernel concludes the connection is unresponsive |
| SO_KEEPALIVE | Enables/disables TCP keepalive for the socket |

Keepalive normally operates only when the socket is idle. Normal TCP traffic resets the idle timer. Probes carry no business payload and do not test application responses.

### Estimating Detection Time

A simple estimation model:

**Detection time ≈ idle time + probe interval × probe count**

This is only an approximation. The kernel may have its own retransmission rules, scheduling, and retry counting. Verify against the actual OS and measure detection time in the target deployment environment.

If idle time is set too long, the application may retain broken connections for a long time. If set too short, probes generate traffic and may falsely close connections across networks with temporary latency or packet loss.

### TCP Keepalive Is Not an Application Health Check

TCP ACKs can be answered by the peer kernel without the application process running. Therefore:

- TCP keepalive can detect an unresponsive peer host/network.
- TCP keepalive cannot reliably detect an application deadlock.
- TCP keepalive does not confirm the latest request was processed.
- TCP keepalive does not verify whether database queries or service dependencies can complete.
- TCP keepalive does not replace read timeouts, request deadlines, or application heartbeats.

If the requirement is knowing whether the service can still process work, an application-layer check request with protocol-valid response verification is needed.

## 3. Distinguishing TCP Keepalive, HTTP Keep-Alive, and Heartbeats

These terms sound similar but carry different meanings.

| Mechanism | Layer | Purpose | Confirms Application Processing? |
|---|---|---|---|
| TCP keepalive | TCP/OS | Check peer/network on idle socket | No |
| HTTP persistent connection/reuse | HTTP and client connection manager | Reuse TCP connection across multiple requests | Not by itself |
| HTTP/2 PING | HTTP/2 | Check transport path and peer activity per protocol | Protocol response, yet does not prove all dependencies are healthy |
| WebSocket Ping/Pong | WebSocket | Check peer responds to control frames | Protocol response |
| Application heartbeat | Application layer | Check service or session can still process messages | Yes, if peer executes heartbeat logic |
| JDBC validation | JDBC/driver/database | Check connection is usable for database operations | Driver/database response per validation mechanism |

### HTTP Persistent Connections

HTTP/1.1 typically enables persistent connections, allowing clients to send multiple requests over the same TCP connection per protocol. HTTP connection reuse reduces handshakes and connection setup overhead.

The Keep-Alive header or pool configuration governs how long and under what conditions connections are reused; it does not mean TCP SO_KEEPALIVE is enabled. An idle HTTP connection can still be closed by a proxy/server unbeknownst to the client until the next request.

### HTTP/2 PING and WebSocket Ping/Pong

HTTP/2 PING is an HTTP/2-layer frame. WebSocket Ping/Pong are WebSocket control frames. They help verify protocol-layer responsiveness, though health check scope depends on the peer implementation.

If an HTTP/2 connection carries multiple streams, a connection failure can affect multiple concurrent requests. The client must handle connection failures and retry according to each request's semantics.

### Application Heartbeats

Application heartbeats can carry session info, version, load, or dependency status. They can confirm the application process is handling messages. However, if heartbeats are answered solely by a dedicated thread, they can still succeed while worker pools or databases are saturated.

Heartbeat design must target the right component to check: TCP peer, protocol endpoint, event loop, worker pool, or business dependency.

## 4. Enabling TCP Keepalive in Java

With java.net.Socket, TCP keepalive can be enabled via setKeepAlive(true):

~~~java
try (Socket socket = new Socket()) {
    socket.connect(
        new InetSocketAddress(host, port),
        2_000
    );

    socket.setKeepAlive(true);
    socket.setSoTimeout(3_000);

    InputStream input = socket.getInputStream();
    OutputStream output = socket.getOutputStream();

    sendRequest(output);
    Response response = readResponse(input);
    return response;
}
~~~

This example demonstrates the core steps:

- connect timeout limits connection establishment time.
- setKeepAlive(true) enables TCP keepalive on the socket.
- setSoTimeout(3000) sets the timeout for read operations on InputStream.
- The Socket is closed when try-with-resources exits.

This is an illustrative example; sendRequest/readResponse depend on the protocol. Do not retain the Socket after the method returns unless ownership is transferred to another component.

### Sockets Do Not Enable Keepalive by Default

Do not assume every Java socket enables TCP keepalive automatically. Verify actual configuration and enable explicitly when needed.

Default keepalive interval/idle/count values are determined by the OS if the application only calls setKeepAlive(true). Defaults can differ across Linux, Windows, macOS, kernel versions, and host configurations.

### Extended TCP Keepalive Options

Some JDKs/platforms support extended options in jdk.net.ExtendedSocketOptions, such as:

- TCP_KEEPIDLE: idle time before the first probe.
- TCP_KEEPINTERVAL: interval between probes.
- TCP_KEEPCOUNT: number of probes before concluding failure.

Example on a JDK/platform supporting these options:

~~~java
import jdk.net.ExtendedSocketOptions;

socket.setKeepAlive(true);
socket.setOption(ExtendedSocketOptions.TCP_KEEPIDLE, 60);
socket.setOption(ExtendedSocketOptions.TCP_KEEPINTERVAL, 10);
socket.setOption(ExtendedSocketOptions.TCP_KEEPCOUNT, 5);
~~~

The illustrative values are in seconds. This API belongs to the jdk.net module and support depends on the JDK, OS, and socket implementation. Modular applications may need to declare requires jdk.net. If an option is unsupported, the call may fail; handle IOException or UnsupportedOperationException per configuration policy.

Do not force these values blindly across all platforms. Verify option support and test actual detection times.

## 5. OS-Level Keepalive Configuration

On Linux, default TCP keepalive values can be inspected:

~~~bash
sysctl net.ipv4.tcp_keepalive_time
sysctl net.ipv4.tcp_keepalive_intvl
sysctl net.ipv4.tcp_keepalive_probes
~~~

These parameters generally mean:

- tcp_keepalive_time: idle time before first probe.
- tcp_keepalive_intvl: interval between probes.
- tcp_keepalive_probes: probe count before dropping connection.

Sysctl values are system-wide defaults for sockets using keepalive unless overridden by socket-specific options. They do not necessarily apply to a single JVM alone.

Inspect current values inside containers/hosts according to namespace and kernel. Do not alter host-wide sysctls solely for one connection pool before assessing impacts on other services.

### Choosing Appropriate Timings

Suppose a load balancer closes idle connections after 10 minutes. If the client wants to keep the connection alive, the probe or heartbeat cycle must be shorter than that idle threshold with ample headroom. If the client does not need to hold the connection open, the pool can retire the connection before upstream closes it.

No single set of keepalive values fits every system. Consider:

- Server idle timeout.
- Proxy/load balancer/NAT idle timeout.
- Network latency and packet loss.
- Requirements for detecting peer disconnect.
- Socket count and probe traffic.
- Request deadline duration.
- Reconnect and retry capability.

## 6. Keepalive and Timeouts Are Different Protection Layers

Keepalive does not replace operation timeouts. A socket may not be idle long enough to trigger probes yet a request has already waited past its deadline. Conversely, a socket with keepalive enabled where the application does not read/write still needs request timeouts to bound work hold times.

| Timeout | What It Controls | Java Example / Mechanism |
|---|---|---|
| Connect timeout | Time to establish TCP connection | Socket.connect(address, timeout) |
| Read timeout | Wait time for data in one read | Socket.setSoTimeout(ms) |
| Write deadline | Allowed time for data write to finish | NIO non-blocking/selector or client-specific timeout |
| Request deadline | Total time for the entire request | Deadline propagated across layers |
| Pool acquisition timeout | Time waiting to obtain a connection from pool | Pool configuration |
| Idle timeout | Unused connection duration before close | Pool/server/proxy policy |
| TCP keepalive | Time to detect some unresponsive peers/networks on idle sockets | SO_KEEPALIVE and OS options |

### Connect Timeout

~~~java
try (Socket socket = new Socket()) {
    socket.connect(new InetSocketAddress(host, port), 2_000);
}
~~~

This timeout bounds the connect operation per API. Hostname DNS resolution may happen before or outside the connect timeout depending on resolver/runtime; if DNS also needs a deadline, manage it separately.

If connect fails, close the unconnected socket and handle retries per policy. Never keep failed objects/sockets in the pool.

### Read Timeout

~~~java
socket.setSoTimeout(3_000);
int firstByte = socket.getInputStream().read();
~~~

SO_TIMEOUT applies to reads from Socket's InputStream. On expiration, read throws SocketTimeoutException; the socket does not close automatically merely due to timeout.

Read timeout generally applies per read call, not as an overall response deadline. A peer trickling one byte before each timeout can stretch the operation far beyond the intended duration. Use an overall deadline for the protocol/request.

With SocketChannel, asynchronous channels, or networking frameworks, timeout semantics depend on the corresponding API; do not assume setSoTimeout governs all channel read paths.

### Write Timeout

Classic java.net.Socket does not provide an SO_TIMEOUT equivalent for writes. Writes can block when the send buffer is full or the peer stops reading. When a write deadline is required, use a client/framework API with write timeouts, or non-blocking SocketChannel combined with Selector/deadlines. Closing the socket can cancel I/O in some APIs, but check the contract and handle indeterminate write outcomes.

### Timeout Does Not Prove the Request Was Not Processed

If the client times out after sending a request, the server may have received and executed it while the response was lost. Retrying a non-idempotent operation can cause duplicate transactions.

Use idempotency keys, operation IDs, or deduplication mechanisms when retrying requests with side effects.

## 7. Socket Properties Are Not Liveness Checks

Several Socket methods describe only local state:

- isConnected(): the socket successfully connected at some point; does not verify the peer is alive.
- isClosed(): the socket has been closed locally.
- isInputShutdown(): the socket's input half was shut down locally.
- isOutputShutdown(): the socket's output half was shut down locally.

A Socket with isConnected() == true and isClosed() == false can still point to a stale connection. Only actual I/O, protocol heartbeats, or transport probes provide further evidence.

### TCP ESTABLISHED Does Not Guarantee Application Activity

The ss command may show ESTABLISHED for a socket the application can no longer use. That only indicates the kernel currently retains TCP state as observed.

Possible scenarios:

- The peer host is alive, yet the application process is deadlocked.
- A network middlebox lost state, yet the client has not noticed.
- The peer sent FIN, yet the local application has not processed it yet.
- The connection remains established, yet the server has no capacity left to process requests.

Never rely on a single TCP state to judge service health.

## 8. FIN, RST, and TCP States to Understand

When a peer closes a connection orderly, TCP sends FIN. The receiving side typically observes read returning -1 after consuming all data prior to FIN. If the peer resets the connection, I/O operations may throw IOException/SocketException depending on timing.

Common states:

| State | General Meaning | What to Check |
|---|---|---|
| ESTABLISHED | TCP connection maintained by kernel | Does not mean peer application is healthy |
| LISTEN | Socket waiting for new connections | Typically an intentional listener |
| CLOSE_WAIT | Peer sent FIN; local endpoint has not closed | Check whether app forgot to close socket |
| FIN_WAIT1/FIN_WAIT2 | Local endpoint is in closing process | Check close/shutdown and peer response |
| TIME_WAIT | Kernel retains state post-close to handle delayed segments | Does not mean process still holds FD |
| SYN_SENT | Waiting to complete outbound connection | Check connect timeout and network |
| SYN_RECV | Processing handshake on server side | Check backlog and connection load |

### Half-Close

TCP supports closing one direction. A peer can close its send direction while continuing to receive data in the opposite direction. When InputStream.read() returns -1, the entire socket has not necessarily lost write capability; that depends on protocol and application semantics.

Do not treat EOF as a valid response if the protocol is expecting a message. Distinguish graceful shutdown, half-close, and connection failure.

### CLOSE_WAIT and TIME_WAIT Differ

CLOSE_WAIT typically indicates the peer closed its send side and the local application has not yet closed its socket. Steadily rising CLOSE_WAIT counts can suggest the app is failing to close sockets or workers are not completing cleanup.

TIME_WAIT is normally maintained by the kernel after the socket is already closed. It is not an open process descriptor. Do not add TIME_WAIT entries to the JVM's open socket FD count.

## 9. Application Heartbeats and Ping/Pong

When you need to confirm the peer application can still process messages, use protocol-level heartbeats.

A cycle:

1. Client sends a ping with a sequence or nonce.
2. Server receives the ping at the application layer.
3. Server produces a corresponding pong.
4. Client verifies the pong matches the pending ping.
5. Client measures round-trip time and updates last-success time.
6. If past deadline, client marks the connection suspect and executes policy.

Pseudocode example:

~~~java
long sentAt = System.nanoTime();
long nonce = nextNonce();

protocol.sendPing(nonce);

Pong pong = protocol.awaitPong(nonce, heartbeatTimeout);

long rttNanos = System.nanoTime() - sentAt;
recordHeartbeatRtt(rttNanos);
~~~

Protocol methods are illustrative abstractions, not standard Java APIs. Implementations must ensure ping/pong are serialized per protocol and prevent unintended overlapping heartbeats.

### Choosing Heartbeat Interval and Timeout

Heartbeat interval must balance:

- Idle timeouts of NAT/proxy/load balancer.
- Required speed of failure detection.
- Connection count.
- Background traffic already keeping connections active.
- Network latency and jitter.
- Server capacity to process heartbeats under heavy load.

Heartbeat timeout should be based on latency distributions and SLOs rather than an arbitrary number. Requiring multiple consecutive missed heartbeats before closing can reduce false positives from transient packet loss.

### Avoiding Heartbeat Storms

If tens of thousands of connections ping at the exact same moment, the system can generate CPU/network spikes. Add jitter to heartbeat schedules, cap outstanding pings, and avoid sending new pings while previous pings remain unresolved.

When the server is overloaded, heartbeats can also be delayed. Distinguish a dead peer from an alive-but-overloaded peer using queue, CPU, and response latency metrics.

## 10. Detecting Stale Connections in Connection Pools

Connection pools typically keep idle sockets for reuse. However, servers, databases, proxies, or load balancers can close connections after an idle period. The pool may still hold Connection objects locally unaware they are dead.

Common policies:

- Validation on borrow: test connection when checked out from pool.
- Keepalive for idle connections: send periodic validation/heartbeat on idle connections.
- Idle timeout: close connections unused for a configured duration.
- Max lifetime: retire connections after maximum age.
- Connection validation after failure: evict faulty connection and create a new one.
- Leak detection: detect connections borrowed for too long.

### Validation on Borrow

With JDBC, Connection.isValid(timeoutSeconds) can test a connection via the driver:

~~~java
try (Connection connection = dataSource.getConnection()) {
    if (!connection.isValid(2)) {
        throw new SQLException("Connection validation failed");
    }

    runQuery(connection);
}
~~~

Illustrative example; pools typically provide built-in validation. Manual validation on every borrow is unnecessary if the pool already manages it, since validation queries add latency and database load.

Validation still has a race: a connection can be valid at check time yet closed by the server right afterward. Code must still handle SQLException/connection reset during actual execution.

### Keepalive for Idle Connections

Some pools support sending a validation query or ping for idle connections. The goal is keeping connections alive past infrastructure idle timeouts or catching broken connections before borrowers receive them.

Keepalive interval should be shorter than upstream idle timeouts with headroom. Do not set heartbeats too frequently, as extra queries/traffic create unnecessary database load.

### Max Lifetime and Idle Timeout

A common policy:

- maxLifetime shorter than maximum connection lifetime enforced by database/proxy.
- idleTimeout shorter than infrastructure idle timeout if the pool should proactively retire connections.
- keepaliveTime short enough to keep idle connections alive when reuse is needed.
- Jitter or staggered retirement to prevent mass simultaneous closes/reconnects.

Exact values depend on the pool implementation, server, and proxy. Never apply one fixed set of numbers across all systems.

## 11. HTTP Clients and Stale Keep-Alive Connections

An HTTP client may retain connections in a pool after responses finish. The server or proxy can close idle sockets; the client discovers this only when sending the next request.

A well-behaved client typically enforces:

- Evicting idle connections after a period.
- Retiring connections before upstream maximum lifetime.
- Validating or checking state on borrow if supported by the client.
- Handling retries/reconnects on stale sockets.
- Limiting total connections and connections per route/host.
- Closing the pool when the application owner shuts down.

Do not create a new HTTP client per request if the client is designed for reuse. Conversely, do not leave pools open indefinitely once the owning component terminates.

### HTTP/1.1 and HTTP/2

HTTP/1.1 clients can reuse a connection for subsequent requests. If the server closes an idle socket, the next request may encounter EOF/reset.

HTTP/2 multiplexes multiple streams over a single connection. One connection failure can fail multiple streams simultaneously. The client can open a new connection, but must distinguish whether requests were already processed by the server before retrying.

An HTTP Keep-Alive timeout is not a guarantee the server will keep the socket open for that exact duration. Clients should treat connection reuse as an optimization that can fail and handle errors gracefully.

## 12. Heartbeats for WebSockets and Long-Lived Connections

WebSockets are long-lived connections, typically requiring Ping/Pong to detect unresponsive peers or broken paths. If an application only sends messages on events, an idle connection can be silently closed by a proxy without either side noticing.

Design requires:

- Ping interval shorter than proxy/NAT idle timeout.
- Pong timeout large enough for network jitter.
- Tracking last ping and last pong.
- Capping outstanding pings.
- Closing the connection when policy determines the peer is unresponsive.
- Cleaning up sessions and buffers when the connection closes.
- Reconnecting with backoff and jitter.
- Distinguishing transport errors from authentication/protocol errors.

Do not send heartbeats once the connection enters CLOSING/CLOSED state. When reconnecting, do not reuse session state or sequences if the protocol requires a fresh handshake.

## 13. Handling Errors When a Connection Becomes Unusable

When read/write fails or heartbeat times out:

1. Mark the connection suspect/closing so no new requests are dispatched to it.
2. Stop submitting new work onto that connection.
3. Determine whether in-flight requests can finish or are in an indeterminate state.
4. Cancel or terminate connection-dependent operations per contract.
5. Close the socket/channel once the owner determines it cannot be reused.
6. Return/evict the connection from the pool properly.
7. Reconnect with backoff and jitter.
8. Retry only safe operations or those with idempotency keys.
9. Record errors, detection time, and recovery time.

### Do Not Retry Blindly

If the client sent a request without receiving a response, the server may already have executed side effects. Retrying can create duplicate transactions.

Protections:

- Idempotent HTTP methods or idempotent business semantics.
- Idempotency keys.
- Operation IDs and server-side deduplication.
- Transaction IDs.
- Querying operation status before resending.
- Retrying only errors and request types known to be safe.

### Backoff and Jitter

When many connections die together due to a proxy restart or network outage, simultaneous reconnects can trigger a connection storm. Use bounded exponential backoff with jitter:

~~~text
delay = random(0, min(maxDelay, baseDelay * 2^attempt))
~~~

Set maximum attempts or transition to a circuit breaker/admission control when a dependency keeps failing. Do not retry infinitely across all layers, which can multiply request volume manyfold.

## 14. Diagnosing Sockets and Connections on Linux

### ss

Inspect TCP sockets:

~~~bash
ss -tanp
~~~

Useful flags:

- -t: TCP.
- -a: all socket states.
- -n: do not resolve names.
- -p: show process if permissions allow.
- -o: timers/socket timers.
- -i: internal TCP info.

Inspect socket details to a specific peer:

~~~bash
ss -ti dst <IP>
~~~

Output can reveal RTT, retransmissions, and timers depending on kernel. Never conclude liveness solely from ESTABLISHED.

### lsof

List sockets belonging to a JVM:

~~~bash
lsof -nP -iTCP -p <PID>
~~~

Correlate local/remote addresses, ports, and states. lsof carries overhead when a process has many sockets; take bounded snapshots.

### Thread Dumps

~~~bash
jcmd <PID> Thread.print -l
~~~

Look for workers waiting in SocketInputStream, SocketDispatcher, channel read/write, drivers, or HTTP clients. Thread dumps show where Java threads are blocked; they do not confirm whether packets traverse the network or the peer is alive.

### Packet Capture

When distinguishing packet loss, retransmissions, and peer responses, tcpdump can be used where permitted:

~~~bash
tcpdump -i any host <IP> and port <PORT>
~~~

Packet captures may contain sensitive payloads unless filters/snaplen are restricted. Use specific filters, short durations, and follow security policies. TLS obscures payloads, yet TCP flags, timing, and retransmissions remain visible.

## 15. Monitoring Connections with Metrics

A useful dashboard should cover these groups:

### Socket/Transport

- Open sockets by service and remote endpoint.
- Connections in ESTABLISHED, CLOSE_WAIT, and SYN states.
- Connection creation/close rate.
- Connect timeouts, resets, and read timeouts.
- TCP retransmissions or RTT if OS telemetry is available.
- Connection age and idle age.

### Application Heartbeat

- Last successful ping/pong.
- Heartbeat RTT p50/p95/p99.
- Missed heartbeat count.
- Heartbeat timeout count.
- Suspect/closing connection count.
- Reconnect success/failure rate.

### Connection Pool

- Active/idle/pending/max.
- Acquisition wait time.
- Validation failures.
- Connection lifetime and idle duration.
- Connection leak detection.
- Connection creation rate.

### Request

- In-flight requests per connection/host.
- Request timeout and error rates.
- Retry count.
- Idempotency conflicts/dedup counts if applicable.
- p95/p99 latency.

Metric labels must be stable such as service, pool, host group, and connection type. Never create labels per socket ID, request ID, or remote ephemeral port because cardinality can grow unbounded.

## 16. Distinguishing Common Symptoms

| Symptom | Possibility | Evidence to Look For |
|---|---|---|
| Socket ESTABLISHED yet first request after idle times out | Stale connection closed by proxy/server | First read/write error, upstream idle timeout |
| TCP keepalive probe succeeds yet request hangs | TCP stack replies ACK while app does not process | Application heartbeat/worker queue/CPU |
| CLOSE_WAIT climbs continuously | App has not closed local socket after FIN | Thread dump, ownership, close path |
| TIME_WAIT spikes after reconnect burst | Many connections closed at TCP layer | Do not treat as open FD leak; check connection churn |
| Many idle pool connections, validation fails on borrow | Upstream closed idle connections | Pool idle timeout/keepalive/max lifetime |
| Heartbeat RTT climbs before timeout | Network or peer slowing down | RTT, retransmissions, server load |
| Multiple requests fail on the same HTTP/2 connection | Single connection failure affects multiple streams | GOAWAY/RST_STREAM/connection error |
| Reconnects spike sharply | Network/proxy/server restart or retry storm | Backoff, deployment events, endpoint health |

## 17. Example: TCP Keepalive and Application Heartbeat Serving Two Goals

Suppose a service maintains a long-lived TCP socket to a gateway.

- TCP keepalive is enabled so the kernel detects unresponsive peers/networks after an idle interval.
- Application heartbeat sends ping/pong on an interval shorter than the gateway's idle timeout.
- Request deadlines bound how long a business operation waits for a response.
- Reconnects use exponential backoff and jitter.
- Sockets are marked suspect when heartbeats exceed threshold; new requests avoid that socket.
- Operations already sent without a response retry only if idempotent or keyed by idempotency key.

~~~mermaid
flowchart TD
    A[Socket connected] --> B[Idle or exchange traffic]
    B --> C[TCP keepalive probe]
    B --> D[Application ping]
    C --> E{TCP peer responds?}
    D --> F{Pong received before deadline?}
    E -- No --> G[Transport failure]
    E -- Yes --> H[TCP peer reachable]
    F -- No --> I[Application connection suspect]
    F -- Yes --> J[Protocol peer responds]
    H --> K[Continue with request deadline]
    J --> K
    G --> L[Stop new work and close socket]
    I --> L
    L --> M[Reconnect with backoff and jitter]
~~~

The diagram illustrates two independent check layers. A successful TCP probe does not replace a pong; a successful pong likewise does not guarantee every downstream dependency behind the peer is healthy.

## 18. Workflow for Choosing a Keepalive Policy

1. Identify connection type: database, HTTP, WebSocket, raw TCP, or message broker.
2. Identify idle timeouts of server, proxy, NAT, and load balancer.
3. Identify failure detection requirements: transport or application.
4. Choose TCP keepalive if transport-layer peer/network checking is needed.
5. Choose application heartbeats if protocol/application responsiveness confirmation is needed.
6. Set appropriate connect/read/write/request timeouts.
7. Configure pool idle timeout and max lifetime aligned with upstream limits.
8. Choose validation-on-borrow or idle keepalive based on latency and dependency load.
9. Configure safe backoff/jitter and retry policies.
10. Measure RTT, missed heartbeats, validation failures, connection age, and reconnects.
11. Test proxy idle close, peer restart, packet drop, and app stalls.
12. Verify old sockets close and pools do not accumulate stale connections.

Do not enable every type of heartbeat on every connection. Choose mechanisms based on failure modes to detect and the traffic/CPU overhead the system can afford.

## 19. Testing Unusable Connections

A test suite should include:

- Peer closing gracefully with FIN.
- Peer resetting connection with RST.
- Peer process terminating abruptly.
- Network dropping packets without sending FIN/RST.
- NAT/proxy closing idle connections.
- Peer TCP stack alive while application handler hangs.
- Read timeout when server sends no response.
- Write deadline when peer stops reading.
- Delayed or lost heartbeat responses.
- Connection pool serving a stale socket after idle.
- Server restart with many in-flight requests.
- Reconnect storms and backoff.
- Request timeout after side effects may already have executed.

Observe:

- Time from actual fault to client detection.
- Count of suspect/stale connections handed to callers.
- Socket/FD count after connections close.
- Retried requests and duplicate side effects.
- Pool active/idle/pending after recovery.
- Heartbeat RTT and missed counts.
- Workers still running after cancellation.
- Reconnect rate and recovery duration.

Do not merely test that SocketException occurs. Verify broken connections are evicted from pools, resources are closed, and requests adhere to retry semantics.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating isConnected() as peer alive | Reuses stale sockets | Use I/O, validation, or heartbeats |
| Treating TCP ESTABLISHED as healthy app | Misses application deadlocks | Application-level health responses |
| Thinking HTTP Keep-Alive enables TCP keepalive | Misconfigured layer | Distinguish connection reuse and SO_KEEPALIVE |
| Enabling SO_KEEPALIVE with overly long OS timeouts | Slow failure detection | Check and configure appropriate intervals |
| Overly frequent heartbeats | Increases traffic and CPU | Choose interval, jitter, and outstanding cap |
| Treating per-read timeout as request deadline | Slow peer drags out operation | Overall request deadline |
| Assuming read timeout auto-closes socket | Stale socket remains in pool | Evict/close per policy |
| Assuming passing validation guarantees next request succeeds | Connection can die right after validation | Handle I/O failures normally |
| Retrying every request after timeout | Duplicate side effects | Idempotency keys and retry policies |
| Retiring entire pool simultaneously | Reconnect storm | Jitter and rolling lifetimes |
| Counting TIME_WAIT as open FDs | Misdiagnoses leaks | Count process FDs separately |
| Failing to close CLOSE_WAIT | Retains sockets/FDs long-term | Clean up sockets on all error paths |

## 21. Operations Checklist

- [ ] Distinguished TCP keepalive from HTTP connection reuse.
- [ ] Identified whether transport or application health checks are required.
- [ ] SO_KEEPALIVE enabled explicitly where needed.
- [ ] Verified keepalive defaults of the target OS/JDK.
- [ ] TCP_KEEPIDLE/INTERVAL/COUNT used only when platform-supported.
- [ ] Connect timeout configured.
- [ ] Read timeout and request deadline distinguished.
- [ ] Write timeout/deadline has an appropriate mechanism.
- [ ] Pool idle timeout and max lifetime aligned with upstream timeouts.
- [ ] Validation/heartbeats configured for idle connections where needed.
- [ ] Heartbeats have timeouts, jitter, and outstanding ping caps.
- [ ] Socket.isConnected() and TCP ESTABLISHED not treated as liveness.
- [ ] CLOSE_WAIT and TIME_WAIT interpreted accurately.
- [ ] Faulty connections removed from pool.
- [ ] Retries applied only to safe or idempotent operations.
- [ ] Reconnects use backoff and jitter.
- [ ] Metrics track connection age, idle age, RTT, validation, and reconnects.
- [ ] Shared clients/pools closed only by their owner.
- [ ] Tested peer crashes, network drops, idle closes, and application stalls.

## Conclusion

TCP keepalive helps the kernel check whether some idle connections still respond at the TCP layer. It does not prove the peer application is healthy or able to process requests. HTTP persistent connections describe connection reuse only; protocol/application heartbeats provide higher-level responsiveness feedback.

In Java, enable SO_KEEPALIVE via Socket.setKeepAlive(true), and configure connect/read timeouts and separate request deadlines. Granular keepalive options depend on the JDK/OS. For connection pools, combine idle timeout, max lifetime, validation, or keepalive aligned with server/proxy timeouts. Validation still carries races, so code must handle errors during actual usage.

When a connection becomes unusable, stop dispatching new work, remove the socket from the pool, handle in-flight requests per semantics, close resources via the right owner, and reconnect with backoff. Monitoring heartbeat RTT, missed pongs, pool states, socket states, and reconnect rates distinguishes network failures, stale connections, and application stalls. This discipline keeps sockets useful within intended lifetimes and prevents broken connections from occupying descriptors, threads, or connection slots in production.
