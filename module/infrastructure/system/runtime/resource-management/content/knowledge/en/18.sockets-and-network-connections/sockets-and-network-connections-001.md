# Socket Lifecycle from Opening a Connection to Closing a Connection

In the **RUNTIME_RESOURCE_MANAGEMENT** module, learners manage CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; control allocation, reclamation, timeouts, and load limits across their lifecycle; and monitor JVM/container metrics to handle bottlenecks or leaks. A socket is a runtime resource that connects a process to the network. An open socket can hold a file descriptor/handle, kernel send/receive buffers, TCP state, local address and port, and associated Java objects.

The connection lifecycle must be managed from socket creation, bind or connect, data transfer, and timeout/cancellation handling through shutdown and close. Closing a socket releases the application's resource ownership and requests the operating system to terminate the connection according to the protocol. However, closing a socket does not mean all TCP state disappears immediately, and a caller timeout does not automatically close the socket or stop the task using it.

## 1. Sockets and Network Connections

A **socket** is a network communication endpoint that an application uses to send and receive data. With TCP, a socket represents a byte stream connection between two endpoints. Each endpoint is identified by an IP address and a port; a TCP connection is identified by the 4-tuple of source and destination addresses/ports (along with the protocol).

A Java socket is typically associated with:

- A file descriptor on Unix/Linux or a corresponding handle on Windows.
- Kernel send buffer and receive buffer.
- TCP or UDP protocol state.
- Local and remote addresses/ports.
- Timeouts, keepalive, and socket options.
- Streams/channels and application objects referencing the socket.

A socket therefore consumes multiple budgets simultaneously: FDs, ephemeral ports, kernel memory, connection pool slots, threads/tasks, and heap objects. Creating a new connection for every request can increase handshakes, CPU usage, latency, and the number of sockets in incomplete closing states.

### How TCP and UDP Differ in Lifecycle

- **TCP** is connection-oriented, providing an ordered byte stream and retransmission. Both sides establish a connection before exchanging data and go through a connection closing process.
- **UDP** sends independent datagrams, has no TCP handshake, and has no similar FIN/TIME_WAIT connection states. `DatagramSocket` is still an operating system resource that must be closed, but a single UDP socket can send/receive datagrams to multiple peers.

This lesson focuses on TCP sockets and commonly used Java APIs; UDP is mentioned at a distinguishing level to avoid misapplying TCP states.

## 2. General Lifecycle of a TCP Socket

On the client side, the basic flow is:

1. Create the socket.
2. Choose a local address/port if needed; typically the operating system selects an ephemeral port automatically.
3. Connect to the server and complete the TCP handshake.
4. Configure/verify socket options and TLS if applicable.
5. Send and receive data according to the application protocol's framing.
6. End the exchange: perform a one-way shutdown if needed, or close the entire socket.
7. Release references/slots in the connection pool and update metrics.

On the server side:

1. Create a `ServerSocket` or `ServerSocketChannel`.
2. Bind to a local address/port and start listening.
3. Accept incoming connections.
4. Receive a separate socket for each accepted connection.
5. Serve the protocol on the accepted socket.
6. Close the client socket when the session ends.
7. Close the server socket when the server stops accepting new connections.

The server socket and the accepted socket are two different resources. Closing `ServerSocket` stops the listener and causes a waiting `accept()` to exit; it does not automatically close all accepted sockets currently being handled by workers. The server must manage the lifecycle of accepted connections separately.

## 3. Creating and Connecting a Client Socket

`java.net.Socket` is the familiar blocking API for a TCP client. You can create an unconnected socket and then call `connect()` with a timeout:

```java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.util.concurrent.TimeUnit;

try (Socket socket = new Socket()) {
    socket.connect(new InetSocketAddress("api.example.internal", 8443),
        (int) TimeUnit.SECONDS.toMillis(3));

    // Use the socket after connecting successfully.
    communicate(socket);
}
```

When exiting the try block, `Socket.close()` is called even if connect or data processing throws an exception. Because the socket is created before connect, try-with-resources still closes it if connect fails.

### Connect Timeout

`Socket.connect(endpoint, timeout)` limits the wait time for establishing a connection at the socket API level. A value of `0` means waiting indefinitely. A timeout may throw `SocketTimeoutException`; other errors may include `ConnectException`, `NoRouteToHostException`, or `UnknownHostException` depending on the phase and environment.

Hostnames may require DNS resolution before socket connect. You should not assume the connect timeout also bounds all DNS resolution time across every implementation. If an end-to-end deadline is needed, measure and limit DNS/endpoint discovery separately or use a client with an overall deadline.

### Binding Local Address/Port

Normally the OS chooses the local ephemeral port automatically. Only bind a local address/port explicitly when required, such as selecting a network interface, source IP, or firewall policy:

```java
Socket socket = new Socket();
socket.bind(new InetSocketAddress("192.0.2.10", 0));
socket.connect(new InetSocketAddress("198.51.100.20", 443), 3000);
```

Port `0` asks the OS to pick an available port. Do not bind a fixed local port for all outbound connections without a clear reason; doing so can create conflicts and limit the ability to open multiple connections.

## 4. ServerSocket: Bind, Listen, and Accept

`ServerSocket` owns the listener endpoint. Creating a server socket, binding an address, and accepting connections:

```java
import java.io.IOException;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.InetSocketAddress;

try (ServerSocket server = new ServerSocket()) {
    server.setReuseAddress(true);
    server.bind(new InetSocketAddress("0.0.0.0", 8080), 128);

    while (!Thread.currentThread().isInterrupted()) {
        Socket client = server.accept();
        dispatch(client);
    }
}
```

`bind()` attaches the listener to an address/port and puts the server socket into the listen state. `accept()` waits for an incoming connection and returns a new `Socket` representing that connection. The server socket continues listening for other connections. When the server needs to shut down, closing `ServerSocket` causes a blocking `accept()` to exit with an I/O error; the accept loop must recognize the shutdown state instead of treating this as an ordinary serving error.

In a real server, `dispatch(client)` must transfer ownership of the accepted socket to a handler/connection manager. If dispatch fails before transferring ownership, the caller must close the socket to prevent leaks. Never leave an accepted socket without an owner.

### Backlog Is Not an Application Queue

The backlog parameter is a hint/limit for the queue of unaccepted connections maintained by the OS. Actual behavior and limits depend on the OS, kernel configuration, and network stack. Backlog is not a queue holding business requests after a connection has been accepted.

A backlog that is too small can cause new connections to be delayed or rejected when the server accepts slowly. Increasing backlog does not solve an overloaded worker pool or application queue. Connection accept rate, active connections, and request queue must be measured separately.

### Timeout for Accept

`ServerSocket.setSoTimeout(ms)` sets a timeout for `accept()`. If the time expires, `accept()` throws `SocketTimeoutException`, while the listener remains open and can continue accepting. This timeout does not automatically set a read timeout for accepted sockets; if the handler needs a read timeout, configure it on each accepted socket.

## 5. Ownership of Accepted Sockets

An accepted socket needs a clear owner. A worker can be used directly:

```java
void handleAccepted(Socket client) {
    try (client) {
        serve(client);
    } catch (IOException error) {
        recordConnectionFailure(error);
    }
}
```

This snippet assumes the handler is invoked by a worker and ownership has been transferred to the handler. If `serve()` spawns asynchronous read/write child tasks, the socket may only be closed after all child operations have finished or cancellation is confirmed.

### Dispatching to an Executor

```java
import java.io.IOException;
import java.util.concurrent.RejectedExecutionException;

Socket client = server.accept();
try {
    connectionExecutor.execute(() -> handleAccepted(client));
} catch (RejectedExecutionException rejected) {
    try {
        client.close();
    } catch (IOException closeFailure) {
        rejected.addSuppressed(closeFailure);
    }
    throw rejected;
}
```

When the executor accepts the task successfully, the worker handler is responsible for closing the socket. If submission is rejected, the accept loop remains the owner and must close the socket. For high-load servers, bounded admission/concurrency is needed so the server does not accept more sockets than the number of sessions it can serve.

## 6. Reading and Writing: TCP Is a Byte Stream

TCP does not preserve application message boundaries. A single `write()` does not correspond to a single `read()`. The receiver may get a partial message, multiple messages coalesced together, or data split across multiple reads.

Therefore, the application protocol needs framing, for example:

- Fixed length: every message has a fixed size.
- Length prefix: send the length before the payload.
- Delimiter: terminate messages with a properly escaped delimiter.
- Structured framing: formats like HTTP or self-describing binary protocols.

Example of reading a length-prefixed message:

```java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.net.Socket;

void exchange(Socket socket) throws IOException {
    DataInputStream input = new DataInputStream(socket.getInputStream());
    DataOutputStream output = new DataOutputStream(socket.getOutputStream());

    byte[] payload = "hello".getBytes(java.nio.charset.StandardCharsets.UTF_8);
    output.writeInt(payload.length);
    output.write(payload);
    output.flush();

    int length = input.readInt();
    if (length < 0 || length > 1_048_576) {
        throw new IOException("Invalid message length");
    }
    byte[] response = new byte[length];
    input.readFully(response);
    processResponse(response);
}
```

In the example, streams are obtained from the socket and the socket is the owner; closing the socket closes the associated streams. If wrapping streams with `BufferedInputStream`/`BufferedOutputStream`, you must flush output before waiting for a response or shut down output when the protocol requires it.

### Limiting Message Size

Do not allocate a byte array based on a length received from a peer without validation. A buggy or malicious peer can send a very large length to cause heap exhaustion. Set a max frame size, check for integer overflow, and limit total buffered data per connection.

## 7. EOF and Half-Close

TCP supports half-close: one side can stop sending data while continuing to receive data from the peer.

- `socket.shutdownOutput()` signals the end of the send stream (FIN) after previously written data, while still allowing reads.
- `socket.shutdownInput()` stops receiving data on the local side; subsequent incoming data may be discarded according to socket semantics.
- `socket.close()` closes the entire socket and releases resources.

Example of a client sending a request and signaling end of send data while still waiting for a response:

```java
try (Socket socket = new Socket("service.internal", 9000)) {
    socket.getOutputStream().write(requestBytes);
    socket.getOutputStream().flush();
    socket.shutdownOutput();

    byte[] response = socket.getInputStream().readAllBytes();
    handleResponse(response);
}
```

This pattern is only suitable for protocols where the server interprets EOF on the send side as the end of the request. `readAllBytes()` waits until EOF and can hold memory proportional to the response size; for large or unbounded responses, read in chunks and enforce a max size/deadline.

### EOF When Reading

With `InputStream`, `read()` returns `-1` when the peer has closed its send side and there is no more data to read. EOF does not necessarily mean the entire socket is closed on both sides; the peer may have half-closed its output while still reading the response.

## 8. Closing Sockets and TCP FIN/RST

Calling `Socket.close()` closes the local socket. In normal TCP closing, the network stack typically performs the FIN sequence to signal one-way termination and receive a FIN from the peer according to connection state. Applications should not assume close means the peer has immediately received/read every byte.

Several factors affect the closing process:

- Remaining data in the send buffer.
- Whether the peer is still reading or has already closed the connection.
- `SO_LINGER` and linger timeout.
- Network errors, resets, or sudden process termination.
- Firewalls/NATs/load balancers with their own idle timeouts.

### SO_LINGER

`Socket.setSoLinger(true, seconds)` changes `close()` behavior when unsent data remains. With a positive linger, close may block up to the configured duration waiting for data to be sent; once expired, it may force-close. Enabling linger with value `0` typically requests an abortive close/reset. Do not enable linger arbitrarily because it can block request threads or cause the peer to receive a reset instead of a normal close.

### Close Terminates Ownership

After closing, a socket cannot be reused for a new connection. If a new connection is needed, create a new socket. Some `close()` APIs may be idempotent when called multiple times, but you should not rely on multiple owners closing the same socket; a single lifecycle owner helps avoid races with active I/O.

## 9. Timeouts: Connect, Accept, Read, and Write

Timeouts must be set per specific operation. A single caller timeout does not automatically bound every phase of a socket.

| Timeout | API/Mechanism | Limit |
|---|---|---|
| Connect timeout | `Socket.connect(endpoint, timeout)` | Time to establish the connection at the socket API |
| Accept timeout | `ServerSocket.setSoTimeout(ms)` | Wait time for an incoming connection in `accept()` |
| Read timeout | `Socket.setSoTimeout(ms)` | Wait time for data in a blocking read |
| Write timeout | No equivalent portable socket write timeout in classic `Socket` | Use appropriate deadline/client API or non-blocking I/O with progress control |
| Overall deadline | Compute monotonic deadline manually and propagate to each operation | Bounds the entire operation if all layers cooperate |

`Socket.setSoTimeout()` applies only to blocking reads on the socket; a value of `0` means infinite. It does not limit connect, write, or CPU processing time after data has been read. When a read timeout occurs, the socket usually remains open; the caller must decide whether to retry reading, cancel the protocol session, or close the socket based on business state.

### Read Timeout Is Not a Connection-Wide Idle Timeout

A single read timeout only limits one wait for data. If code loops over multiple reads, total duration can exceed the per-read timeout. If an overall deadline is required, use `System.nanoTime()` and calculate the remaining time before each wait.

### Write Can Block

Blocking `OutputStream.write()` can block when the send buffer is full and the peer is not reading. Classic `Socket` does not provide a general portable write timeout. Control this via application-level deadlines, protocol flow control, payload size limits, client libraries supporting write timeouts, or non-blocking `SocketChannel` with a selector/deadline.

## 10. Keepalive and Connection Reuse

`SO_KEEPALIVE` allows the kernel to send TCP keepalive probes when a connection is idle according to OS policy. It can detect some dead connections, but default intervals are usually long and OS-dependent. Keepalive is not a business health check and does not replace request timeouts.

Distinguish between:

- **TCP keepalive:** a TCP-layer mechanism to check the peer on an idle connection.
- **HTTP keep-alive/persistent connection:** an application-protocol policy allowing reuse of one TCP connection across multiple requests.
- **Connection pool:** a component holding and allocating established connections to reduce connect/TLS handshake overhead.

Configuration example:

```java
socket.setKeepAlive(true);
socket.setTcpNoDelay(true);
```

`TCP_NODELAY` disables Nagle's algorithm to reduce coalescing small segments; this can be useful for latency-sensitive protocols but increases packet count. Benchmark according to workload rather than enabling it blindly for all sockets.

### Connection Pooling

For HTTP/JDBC, prefer clients/drivers with managed connection pools and lifecycles. Do not create a new TCP socket for every request if the protocol supports reuse. A pool needs to limit:

- Maximum total and maximum per destination.
- Connection acquisition timeout.
- Idle timeout and maximum lifetime.
- Appropriate validation/health checks.
- Eviction and cleanup when the server/load balancer closes idle connections.
- Number of concurrent requests or transactions per connection according to the protocol.

Raw sockets do not automatically have safe semantics for concurrent sharing across multiple requests. With TCP byte streams, multiple writers need clear framing/serialization; multiple readers can contend for data. Only reuse when both the protocol and client library support it.

## 11. Stale Connections and Idle Timeouts

A connection in a pool can be closed while idle by the server, NAT, firewall, or load balancer. The pool still holds the Java object, but the underlying socket is stale. The next request may encounter `SocketException`, EOF, or a timeout.

Mitigations:

- Set the pool's idle timeout lower than the server/network idle limit when possible.
- Use validation or keepalive according to client semantics.
- Set a maximum connection lifetime to rotate old connections.
- Retry only for safe/idempotent operations or with deduplication mechanisms.
- Do not retry blindly when it is unknown whether the server processed the request before the connection dropped.

A stale socket is not necessarily an FD leak. Distinguish between connection objects remaining in the pool, open FDs, TCP state in the kernel, and request failures.

## 12. TLS Sockets and Handshake

`SSLSocket` wraps a TCP socket with TLS. In addition to the TCP connection lifecycle, TLS has a handshake, session state, record buffers, and TLS closing (`close_notify`) according to the protocol.

```java
import javax.net.ssl.SSLSocket;
import javax.net.ssl.SSLSocketFactory;

SSLSocketFactory factory = (SSLSocketFactory)
    SSLSocketFactory.getDefault();

try (SSLSocket socket = (SSLSocket) factory.createSocket(
        "api.example.com", 443)) {
    socket.setSoTimeout(5_000);
    socket.startHandshake();
    communicateSecurely(socket);
}
```

In this example, the TLS socket is closed when leaving scope. Hostname verification and trust/key material must be configured properly in real clients; never disable certificate validation to "fix" connection errors. `SO_TIMEOUT` can affect read operations during the handshake, but it is not an overall deadline for DNS, connect, TLS, and application exchange combined.

### Closing TLS

Closing `SSLSocket` allows the implementation to perform a TLS shutdown/close alert depending on capability and state. If the application closes the raw TCP connection or resets it abruptly, the peer may report TLS truncation/incomplete close. Use TLS client/server APIs and close according to the library's contract.

## 13. SocketChannel and Non-Blocking I/O

`SocketChannel` provides a channel API for TCP and can operate in blocking or non-blocking mode. In non-blocking mode, `connect()` may return `false` if incomplete; the application registers `OP_CONNECT` with a `Selector`, then calls `finishConnect()` when the channel is ready.

```java
import java.net.InetSocketAddress;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.nio.channels.SocketChannel;

try (Selector selector = Selector.open();
     SocketChannel channel = SocketChannel.open()) {
    channel.configureBlocking(false);
    boolean connected = channel.connect(
        new InetSocketAddress("api.example.com", 443));
    channel.register(selector,
        connected ? SelectionKey.OP_READ : SelectionKey.OP_CONNECT);

    // Event loop handles OP_CONNECT and calls finishConnect() if not yet connected.
    // Once connect completes, switch interest ops to OP_READ/OP_WRITE as appropriate.
}
```

This is an illustrative skeleton, not a complete event loop. In non-blocking mode, `read()`/`write()` can return `0`; code must retain buffers and continue when the selector signals readiness. A single `write()` does not guarantee the entire buffer was sent, so the remaining portion must be managed.

### Selector Is Also a Resource

`Selector` must be closed. `SelectionKey` must be canceled when a channel no longer participates in the event loop. When a channel is closed, associated keys become invalid per NIO semantics; the event loop must clean up state and remove keys. One selector/event loop can manage many sockets, but limits on connection count, buffers, and queued bytes per connection are still needed.

## 14. AsynchronousSocketChannel

`AsynchronousSocketChannel` provides an asynchronous I/O API via `Future` or completion handlers. The channel must be closed and in-flight operations must be managed according to lifecycle.

When using completion handlers:

- Buffers passed to an operation must not be reused until the completion/failure callback is invoked.
- Partial reads/writes must be handled, continuing operations if the protocol requires complete data.
- If the channel closes, pending operations may complete abnormally.
- Do not close buffers/channels from another owner while an operation can still access them, unless the cancellation contract guarantees safety.
- Limit the number of in-flight operations and buffer capacity.

Async APIs do not make resources infinite. Each connection still consumes an FD, kernel memory, channel objects, and operation state.

## 15. Cancellation and Closing Sockets from Another Thread

A request may time out while a worker is reading/writing a socket. Canceling a `Future` or interrupting a worker does not always stop all I/O in every API/native library. With Java interruptible channels, interrupting during blocking I/O can close the channel and throw `ClosedByInterruptException`; closing a channel from another thread can cause a blocking operation to receive `AsynchronousCloseException`. With classic `Socket`, close can cause blocking read/write operations to fail.

Cancellation design must determine:

1. Who owns the socket and has the authority to close it?
2. Which task is currently reading/writing the socket?
3. Are other operations using the same stream/channel?
4. On timeout, should a protocol cancellation be sent or should the TCP connection simply be closed?
5. Have resources been released and workers stopped before the pool slot is returned?

If a socket is shared across multiple tasks, arbitrary closing by a caller can break other tasks. Prefer a single connection owner coordinating request queues, cancellation, and close. With a connection pool, the pool manager is responsible for removing the connection from the pool and returning the slot only after the connection is no longer in use.

## 16. TCP Connection States After Close

Closing a socket in the application does not make kernel state disappear immediately. TCP has states such as:

| State | General Meaning | What to Check |
|---|---|---|
| `LISTEN` | Server is waiting for new connections | Listener lifecycle and bind address |
| `ESTABLISHED` | Connection is active | Owner, pool usage, traffic, and idle duration |
| `FIN_WAIT_1` / `FIN_WAIT_2` | Local side initiated close and awaits closing progression | Whether peer/network is responding to FIN |
| `CLOSE_WAIT` | Peer sent FIN; local app has not closed socket | Whether app forgot to close or session is stuck |
| `LAST_ACK` | Local sent FIN after receiving FIN and awaits final ACK | Whether network/peer completes close |
| `TIME_WAIT` | Kernel retains state after active closer closes | Usually normal TCP behavior; check connection churn rate |
| `CLOSED` | No TCP connection remains | Resource has terminated |

### CLOSE_WAIT Often Indicates Missing Close

When the peer sends FIN, the local side receives EOF on read. If the application does not close the socket, the local side can remain in `CLOSE_WAIT` for a long time. Many `CLOSE_WAIT` sockets often suggest the owner failed to close after the peer finished, tasks are stuck, or connection lifecycle is mishandled.

### TIME_WAIT Does Not Mean an FD Leak

`TIME_WAIT` is normally held by the kernel after one side actively closes to handle delayed segments and protect new connections. The Java socket may already be closed and the FD released while the kernel retains TCP state. A high `TIME_WAIT` count can reflect high connection churn, without proving the application is holding FDs.

## 17. Ephemeral Ports and Connection Churn

Outbound TCP connections typically use an OS-selected local ephemeral port. When an application opens/closes connections continuously, ports and TCP state can be held for a period of time. Creating too many short-lived connections to the same destination can exhaust ephemeral ports or increase `TIME_WAIT`.

Mitigations:

- Reuse persistent connections via a client pool when the protocol supports it.
- Limit connection creation rate and concurrency.
- Avoid opening a new connection inside every loop iteration or for every small request.
- Set pool idle/max lifetimes compatible with server/network timeouts.
- Monitor local ephemeral port usage, connect failures, and `TIME_WAIT`.
- Do not attempt to reduce `TIME_WAIT` via arbitrary kernel changes; understand protocol risks first.

## 18. Socket Buffers and Memory Budget

TCP sockets have send and receive buffers managed by the kernel. In addition, frameworks/clients can hold application buffers in heap or direct memory. A connection can therefore consume significant memory even when no request is actively running.

Rough estimate:

\[
M_{connections} \approx N_{active} \times (B_{send} + B_{receive} + B_{application})
\]

This is an approximate model; the kernel can allocate buffers dynamically, and autotuning and accounting vary by OS. Do not directly sum socket option values to get exact RSS.

With 5,000 connections, if the application holds an average of 64 KiB of buffers per connection, application buffers alone total roughly 312.5 MiB—before counting kernel buffers and object graphs. Thus, limiting connection count and per-connection buffered bytes matters for both event-loop servers and virtual-thread servers.

### Backpressure on Sockets

If a producer generates data faster than the peer reads it, send buffers and application queues grow. Limit queued bytes, apply flow control, and stop reading further from upstream when downstream is slow. Do not hold unbounded payloads in heap simply because socket write is blocking.

## 19. Connection Pools and Ownership

A pool manages open connections and issues leases to callers. The caller does not own the physical lifecycle of a pooled socket; the caller owns the lease and must return the lease exactly once. The pool manager decides whether to keep an idle connection, validate, evict, or close it.

| Component | Responsibility |
|---|---|
| Pool manager | Create, validate, allocate, reclaim, and close physical connections |
| Borrower/caller | Use the connection within the lease and return the lease in `finally` |
| Physical socket owner | Ensure the socket closes only when removed from service and no borrower remains |
| Evictor | Close stale/idle/expired connections according to policy |
| Shutdown hook/service lifecycle | Stop new borrows, wait for borrowers, close all physical connections |

Do not call `Socket.close()` directly if the socket belongs to a pool and the API requires returning a lease. With JDBC, `Connection.close()` on a pooled connection typically returns the logical connection to the pool rather than closing the physical socket; behavior depends on the datasource/pool implementation. Follow the pool's contract.

## 20. Limits and Admission Control

Maximum connection count should not be based solely on thread count. Consider:

- Process/container FD limit.
- Ephemeral port range for outbound connections.
- Kernel memory and socket buffers.
- Server-side connection limit and backlog.
- Connection pool max total / per destination.
- CPU, TLS handshake, and request processing capacity.
- Application buffers and queued bytes.
- Database/HTTP downstream concurrency and rate limits.

Place limits at both the connection acceptance layer and the request layer. Reject early when active connections exceed capacity, cap in-flight requests per connection, and apply per-client/tenant rate limits. Increasing `ulimit` or pool size does not add capacity to downstream services.

## 21. Common Connection Errors

| Error | Possible Meaning | Investigation Direction |
|---|---|---|
| `ConnectException: Connection refused` | No listener or firewall actively rejecting | Check service, port, bind address, and network policy |
| `SocketTimeoutException: connect timed out` | Connect did not complete within timeout | Check route, firewall drops, server load, and timeout |
| `SocketTimeoutException: Read timed out` | No data within read timeout | Check server latency, protocol, peer health, and deadline |
| `NoRouteToHostException` | No route / host unreachable per network stack | Check routing, subnet, policy, and target address |
| `UnknownHostException` | DNS resolution failed | Check DNS, resolver, and hostname |
| `EOFException` / read `-1` | Peer closed send side or stream ended | Check protocol, peer restarts, and framing |
| `Broken pipe` / `Connection reset` | Peer or network closed/reset while app wrote/read | Check idle timeout, stale pool connections, and peer logs |
| `Too many open files` | Process hit FD limit | Check socket/file leaks and FD budget |
| `BindException: Address already in use` | Local address/port cannot be bound | Check duplicate listeners, port lifecycle, and reuse semantics |

A single exception alone is insufficient to pinpoint root cause. Log the remote endpoint, phase (DNS/connect/TLS/read/write/close), configured timeout, connection age, and correlation ID while avoiding logging sensitive data.

## 22. Diagnosing Sockets on Linux

Common commands:

```bash
# List TCP sockets and states
ss -tanp

# Summarize socket count by state
ss -tan | awk 'NR > 1 {count[$1]++} END {for (s in count) print s, count[s]}'

# FDs of a process
ls -1 /proc/<PID>/fd | wc -l

# Inspect sockets/files held by a process
lsof -nP -p <PID>

# Open files limit of a process
grep -i "open files" /proc/<PID>/limits
```

`ss` helps distinguish `ESTABLISHED`, `CLOSE_WAIT`, `TIME_WAIT`, `SYN-SENT`, and other states. `lsof` maps socket FDs back to processes. Appropriate privileges are required to view PID/process details.

### Reading Numbers in Context

- High `ESTABLISHED`: could be legitimate load, a large connection pool, or idle sessions not yet evicted.
- Continuously rising `CLOSE_WAIT`: check whether the app receives EOF without closing the socket.
- High `TIME_WAIT`: check connection churn and which side initiates close; do not assume an FD leak.
- Rising `SYN-SENT`: connects are waiting, potentially related to routing/firewalls/server accept capacity.
- FD count rising while TCP socket count is stable: may be leaking files/pipes or other resources, not just sockets.

## 23. Operational Metrics

Monitor by process, destination, and pool:

| Metric | Purpose |
|---|---|
| Open socket/FD count | Measure socket resources currently held by the process |
| Active/idle/leased connections | Measure connection pool state |
| Connection creation/close rate | Detect churn or leaks |
| Connect latency/failure | Measure connection establishment quality |
| TLS handshake duration/failure | Detect TLS cost or errors |
| Read/write timeout count | Detect slow peers or misconfigured deadlines |
| Connection age/idle age | Detect stale connections or unsuitable pool lifetimes |
| Pending acquire/wait duration | Detect pool exhaustion |
| Bytes queued/read/written | Track backpressure and buffer growth |
| TCP states | Distinguish active connections, half-closed, and churn |
| Rejected connections/requests | Measure admission control and overload |
| Per-destination error rate | Identify failing dependencies |

Metrics should distinguish physical sockets from logical leases. A pool with 100 physical connections that served 1,000 sequential requests does not mean 1,000 sockets.

## 24. Review and Operations Checklist

When reviewing code that opens or uses sockets, check:

1. Who creates and owns the socket; who closes it on success, exception, timeout, and shutdown?
2. Do the server socket and accepted sockets have separate lifecycles/owners?
3. Are connect timeout, accept timeout, read timeout, and overall deadline distinguished?
4. Are payload/frame size and queued bytes bounded?
5. Does the protocol have clear framing, handling partial reads/writes and EOF properly?
6. Is half-close used only when the protocol requires it?
7. Does the connection pool have size limits, acquire timeout, idle timeout, and max lifetime?
8. Do callers return leases instead of closing pooled physical sockets?
9. Are TLS handshake, hostname verification, and close lifecycle implemented properly?
10. Does cancellation coordinate workers, socket close, and resource cleanup?
11. Are FDs, ephemeral ports, kernel buffers, connections, and downstream concurrency bounded?
12. Are there metrics for connect/read/write timeouts, connection age, pool wait, TCP states, and FD count?
13. Is `CLOSE_WAIT` investigated differently from `TIME_WAIT`?
14. Does shutdown stop accepting new connections, drain/cancel sessions, and close accepted sockets?

## 25. Key Takeaways

- A socket is an operating system resource; one connection can hold an FD/handle, kernel buffers, TCP state, and Java objects.
- Clients open a socket then connect; servers bind/listen then accept; accepted sockets have separate lifecycles from the server listener.
- TCP is a byte stream and does not preserve message boundaries; applications must implement framing and frame size limits.
- `shutdownInput()`/`shutdownOutput()` close one direction; `close()` terminates the local socket.
- Connect, accept, read, and overall timeouts are distinct limits; `SO_TIMEOUT` applies only to blocking read/accept depending on socket type.
- Caller timeouts do not automatically close sockets or stop tasks using them; cancellation requires owner coordination.
- TCP keepalive differs from HTTP persistent connections and connection pools.
- Pool callers return leases; the pool manager owns physical sockets and closes them on eviction/shutdown.
- Prolonged `CLOSE_WAIT` often suggests the local app did not close after peer FIN; `TIME_WAIT` is typically a normal post-close TCP state and does not by itself prove an FD leak.
- Connection churn can increase ephemeral port pressure, handshake cost, and `TIME_WAIT`.
- Bound connections, buffers, FDs, tasks, and downstream concurrency; virtual threads do not make these resources infinite.
- Track sockets/FDs, pool wait, connect latency, read/write timeouts, TCP states, and connection age to detect leaks or bottlenecks.

Proper socket management is managing a resource with clear ownership, timeouts, and protocol state. Combining try-with-resources, bounded connection pools, per-phase deadlines, safe framing, and TCP/FD metrics visibility enables applications to avoid connection leaks, reduce connection churn, and protect downstream services.
