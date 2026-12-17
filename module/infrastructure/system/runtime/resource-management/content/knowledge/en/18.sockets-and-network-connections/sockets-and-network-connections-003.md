# Connect Timeout, Read Timeout, and Idle Timeout

## Why a Single Timeout Is Not Enough for Network Connections

A network request passes through multiple stages: DNS resolution, acquiring a connection from a pool, TCP setup, TLS handshake, sending the request, waiting for response data, reading the response, and returning the connection to the pool. Each stage can stall for a different reason. If only one timeout is set on one API, the remaining stages can still wait indefinitely or hold resources longer than the request deadline.

Three commonly confused concepts are:

- **Connect timeout**: limits the time to establish a connection to the endpoint.
- **Read timeout**: limits the time a single blocking read operation waits for data.
- **Idle timeout**: limits how long a connection or task has no activity as defined by the application/pool/server.

They do not replace one another. Connect timeout does not limit reading the response; read timeout does not limit total time to download a file; a connection pool's idle timeout is not TCP keepalive. A service needs an overall deadline for the request and separate timeouts per dependency, along with a policy to close/release resources upon expiration.

## 1. Stages in a Connection Lifecycle

A typical TCP/TLS/HTTP request can include:

1. Resolving the hostname to an IP address.
2. Waiting for the connection pool to provide a usable connection.
3. Establishing the TCP connection.
4. Performing the TLS handshake if using HTTPS.
5. Sending the request or protocol frames.
6. Waiting for the first byte of the response.
7. Reading the response body; this may involve multiple reads.
8. Closing or returning the connection to the pool.
9. If retained, the connection may sit idle before reuse or eviction.

```mermaid
flowchart TD
    A[Request starts] --> B[DNS resolution]
    B --> C[Acquire connection from pool]
    C --> D[TCP connect]
    D --> E[TLS handshake if any]
    E --> F[Send request]
    F --> G[Wait/read response]
    G --> H[Consume body]
    H --> I{Connection reusable?}
    I -->|Yes| J[Return to pool]
    I -->|No| K[Close connection]
    J --> L[Idle in pool]
    L --> M[Reuse or idle eviction]
```

Each step requires an appropriate timeout. The overall deadline must cover pool wait, DNS, TCP, TLS, send/read, and necessary processing; setting a timeout only for TCP connect still allows the request to hang in another step.

## 2. Connect Timeout

### 2.1. What Does Connect Timeout Limit?

Connect timeout is the maximum time allowed to establish a connection to the endpoint. With TCP, the client sends a connection request and waits for connection establishment to succeed or fail. Failures can result from an unreachable host, non-listening port, firewall packet drops, or network packet loss.

Connect timeout is not a timeout for the whole request. After the TCP connection succeeds, the client can still hang during TLS handshake, request sending, waiting for response, or reading the body if those phases lack their own timeouts.

### 2.2. Setting Connect Timeout with java.net.Socket

`Socket.connect(SocketAddress endpoint, int timeout)` accepts a timeout in milliseconds:

```java
import java.io.InputStream;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.net.SocketTimeoutException;

String fetch(String host, int port) throws Exception {
    try (Socket socket = new Socket()) {
        socket.connect(new InetSocketAddress(host, port), 1_500);
        socket.setSoTimeout(3_000);

        InputStream input = socket.getInputStream();
        byte[] buffer = new byte[8 * 1024];
        int count = input.read(buffer);
        if (count < 0) {
            return "EOF";
        }
        return new String(buffer, 0, count, java.nio.charset.StandardCharsets.UTF_8);
    }
}
```

In this example, TCP connect has a 1.5-second limit; each read operation has a 3-second wait limit. These are two independent limits. `Socket.connect(..., 0)` means no connect timeout is set. Avoid using zero if the application needs bounded response times.

This code reads only the first chunk of data returned by the socket; it illustrates setting connect/read timeouts, not a complete response parser. Real protocols need framing/EOF delimiters or content length and a loop to read the entire message properly.

If the connect timeout expires, the API typically throws `SocketTimeoutException`; other connection errors may be `ConnectException`, `NoRouteToHostException`, or `SocketException` depending on cause and OS.

### 2.3. DNS Is Not Necessarily Included in Connect Timeout

When constructing `new InetSocketAddress(host, port)`, hostname resolution can happen before calling `Socket.connect()`. DNS time is therefore not necessarily counted within the timeout passed to `connect()`.

If the DNS resolver is slow, requests can exceed the deadline despite a short TCP connect timeout. Measure DNS separately, use a resolver/client with appropriate timeouts, or enforce an overall deadline at the calling layer. With multiple IP addresses, the client may try multiple endpoints per its strategy; total time can also exceed a single connect timeout.

### 2.4. TLS Handshake Is a Separate Stage

A successful TCP connect does not mean HTTPS is ready. The TLS handshake still exchanges certificates, key material, and protocol negotiation. If the handshake is slow, the TCP connect timeout does not automatically bound that phase.

With `SSLSocket`, you can configure a socket read timeout before calling `startHandshake()` to bound blocking read operations during the handshake; specific behavior should be verified against the provider/JDK. High-level HTTP clients may manage the TLS handshake internally and expose request/connect timeouts according to their own contracts.

Do not assume a single `connectTimeout` property in every library covers DNS + TCP + TLS combined. Read the contract of the client in use and test on the actual JDK/provider.

## 3. Read Timeout

### 3.1. Read Timeout Bounds a Single Read Wait

Read timeout limits the time a blocking read operation waits for data. With `java.net.Socket`, call `setSoTimeout(milliseconds)` to set the timeout for `InputStream.read()`.

```java
socket.setSoTimeout(2_000);
int count = socket.getInputStream().read(buffer);
```

If no data arrives within the allowed wait window, the read throws `SocketTimeoutException`. A value of `0` means infinite. This timeout does not automatically close the socket; the application can decide to retry reading, send a protocol ping, or close the connection depending on protocol state.

### 3.2. Read Timeout Is Not Total Response Read Time

Suppose the read timeout is 2 seconds and the server sends a chunk of data every 1.5 seconds. Each read receives data before timing out, and the next read starts a new wait window. The entire response can drag on for a very long time even though no individual read exceeds 2 seconds.

Therefore, distinguish between:

- **Per-read timeout**: limits one wait for data.
- **Response/body deadline**: limits total time to receive the entire response.
- **Idle timeout**: limits the duration with no progress/activity under a specific definition.

For file downloads or multi-frame protocols, enforce an overall deadline or progress-updated idle deadline rather than relying solely on a fixed `SO_TIMEOUT`.

### 3.3. Reading a Complete Frame with an Overall Deadline

If a protocol requires exactly `length` bytes, a single `read()` does not guarantee returning all those bytes. Loop and set each read's timeout to the remaining deadline time:

```java
import java.io.EOFException;
import java.io.IOException;
import java.io.InputStream;
import java.net.Socket;
import java.net.SocketTimeoutException;
import java.util.concurrent.TimeUnit;

static byte[] readExactly(
        Socket socket,
        int length,
        long timeout,
        TimeUnit unit) throws IOException {

    if (length < 0 || timeout <= 0) {
        throw new IllegalArgumentException("Invalid length or timeout");
    }

    long deadline = System.nanoTime() + unit.toNanos(timeout);
    byte[] result = new byte[length];
    InputStream input = socket.getInputStream();
    int offset = 0;

    while (offset < length) {
        long remaining = deadline - System.nanoTime();
        if (remaining <= 0) {
            throw new SocketTimeoutException("Frame deadline exceeded");
        }

        long millis = Math.max(1,
                TimeUnit.NANOSECONDS.toMillis(remaining));
        int readTimeout = (int) Math.min(Integer.MAX_VALUE, millis);
        socket.setSoTimeout(readTimeout);

        int count = input.read(result, offset, length - offset);
        if (count < 0) {
            throw new EOFException("Connection closed before frame completed");
        }
        offset += count;
    }

    return result;
}
```

The deadline uses `System.nanoTime()` to measure elapsed time without relying on system wall clock. `SO_TIMEOUT` is in milliseconds, so remaining time is rounded up to at least 1 ms; actual elapsed time may vary slightly due to OS/scheduler jitter. In production, check timeout ranges and overflow when converting `Duration` to nanoseconds.

This example bounds total frame read time, even when the peer trickles small chunks. For multi-frame protocols, you can set a per-frame deadline and an overall deadline for the entire request.

### 3.4. Read Timeout Does Not Limit Writes

`Socket.setSoTimeout()` applies only to blocking read operations. It does not set a write timeout for `OutputStream.write()`. If the peer stops reading data, the TCP send buffer can fill up and write can block according to OS/API behavior.

To bound writes, use a client/channel with write timeouts or non-blocking APIs with a `Selector` and deadlines. Never assume read timeout protects both data transfer directions.

`SO_TIMEOUT` is tied to blocking reads via socket streams; do not assume it creates timeouts for `SocketChannel.read()` in all modes. With non-blocking NIO, use `Selector` and compute deadlines manually; with asynchronous channels/clients, use that API's timeout/cancellation contract.

## 4. Idle Timeout

Idle timeout is the duration a connection or task has no activity under a chosen definition. There are several distinct types of idle timeouts; always specify whether you mean request, socket, pool, or server idle.

### 4.1. Application-Level Idle Timeout

An application can treat a connection as idle if no bytes are sent/received or no progress occurs within a window. For example, a streaming protocol may require at least one heartbeat or data frame every 30 seconds.

Application-level idle timeouts are typically implemented by recording the last activity timestamp and computing remaining time before each wait. When expired, the application cancels the task and closes resources according to ownership.

With socket reads, a fixed `SO_TIMEOUT` can detect a single read waiting too long. However, if idle is measured since the last received bytes, update last-activity on progress and set timeout to the remaining time. If the application processes data for 10 seconds before calling the next read, resetting `SO_TIMEOUT=30s` right before the read will fail to account for those 10 elapsed seconds.

The following loop sets `SO_TIMEOUT` based on time remaining since the last data reception. Chunk processing time is included in the idle window because `lastProgress` is updated only when read returns data:

```java
import java.io.InputStream;
import java.net.Socket;
import java.net.SocketTimeoutException;
import java.util.concurrent.TimeUnit;

long idleNanos = TimeUnit.SECONDS.toNanos(30);
long lastProgress = System.nanoTime();
byte[] buffer = new byte[8 * 1024];
InputStream input = socket.getInputStream();

while (true) {
    long remaining = idleNanos - (System.nanoTime() - lastProgress);
    if (remaining <= 0) {
        throw new SocketTimeoutException("No read progress within idle limit");
    }

    long millis = Math.max(1, TimeUnit.NANOSECONDS.toMillis(remaining));
    socket.setSoTimeout((int) Math.min(Integer.MAX_VALUE, millis));

    int count = input.read(buffer);
    if (count < 0) {
        break; // Peer closed stream normally.
    }
    if (count > 0) {
        lastProgress = System.nanoTime();
        processChunk(buffer, count);
    }
}
```

This is an idle deadline based on read progress observed by the application, not the exact timestamp bytes arrived at the NIC. If bidirectional idle tracking is needed, update activity on successful both reads and writes; `SO_TIMEOUT` only bounds reads, while writes still need a separate mechanism.

### 4.2. Connection Pool Idle Timeout

Connection pools keep open connections for reuse. An idle connection is one sitting in the pool not currently held by a borrower.

A pool can:

- Close a connection if idle longer than `idleTimeout`.
- Maintain a minimum number of idle connections (`minimumIdle`).
- Validate connections before lending or run periodic keepalive/validation.
- Close connections when reaching `maxLifetime`.

Idle eviction frees sockets/FDs and avoids holding unnecessary connections. This is a pool policy, not a socket read timeout. Configuration names and semantics depend on the pooling library.

### 4.3. Server-Side Idle Timeout

Servers, reverse proxies, load balancers, or API gateways can close connections if no requests/bytes arrive within a configured period. Clients must handle connections closed or reset by the peer upon reuse.

Idle timeouts on the server/proxy and client pool must be coordinated. If the pool holds connections longer than the server allows, clients may pick up stale connections. Set client max idle safely below server/proxy limits, enable appropriate validation/keepalive, and handle stale connection errors with conditional retries.

### 4.4. TCP Keepalive Is Not Application Idle Timeout

TCP keepalive is a TCP-layer mechanism to check whether a peer still responds after a period with no traffic. It usually sends probes after a long idle period and may require multiple retries. Timings depend on OS socket options and system configuration.

TCP keepalive:

- Can detect some dead peers or broken paths on silent connections.
- Does not guarantee fast detection within a few seconds under long default settings.
- Does not verify whether the remote application is still processing requests.
- Does not replace request timeouts, read timeouts, or application-level heartbeats.

HTTP keep-alive refers to keeping a connection open for reuse across multiple requests. This is a different concept from TCP keepalive. Never use the bare word "keepalive" without specifying the protocol layer.

## 5. Comparing Timeouts

| Timeout | Starts Counting From | Ends When | Typically Configured At |
|---|---|---|---|
| DNS timeout | Hostname resolution begins | Address obtained or resolution fails | Resolver/runtime/client |
| Pool acquisition timeout | Request asks for a connection | Connection acquired or timeout expires | Connection pool |
| Connect timeout | Endpoint connection begins | TCP connect succeeds or fails | Socket/HTTP client |
| TLS handshake timeout | TLS handshake begins | Handshake finishes or fails | TLS/socket/client |
| Read timeout | A read operation starts waiting | Data arrives or timeout expires | Socket/client/driver |
| Write timeout | A write operation starts waiting | Write succeeds or timeout expires | Specific client/channel |
| Request/response timeout | Request starts per client contract | Request/response completes or times out | HTTP/RPC client |
| Idle timeout | Last activity or connection enters pool | Activity resumes or closed/evicted | Application/pool/server |
| Max lifetime | Connection is created | Maximum age reached | Connection pool |
| Overall deadline | Request/task starts | Entire work completes | Application/request context |

Not every client exposes a separate option for every row. If a timeout is missing at one layer, choose another API, wrap with an outer deadline, or change the I/O approach.

## 6. Designing Overall Timeouts and Propagating Deadlines

### 6.1. Individual Timeouts Do Not Automatically Sum to an Overall Deadline

Suppose connect timeout is 2 seconds, read timeout is 3 seconds, and a request performs 10 reads. The request can take longer than 3 seconds because each read may receive partial data before timing out. DNS, pool acquisition, and TLS handshake add additional time.

An overall deadline bounds total request duration. Before each step, compute remaining time and pass the remainder to the dependency. Once the deadline expires, do not start new operations; cancel pending operations per the API and clean up resources.

### 6.2. Calculating Remaining Time with a Monotonic Clock

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

final class Deadline {
    private final long deadlineNanos;

    private Deadline(long deadlineNanos) {
        this.deadlineNanos = deadlineNanos;
    }

    static Deadline after(Duration duration) {
        if (duration.isNegative() || duration.isZero()) {
            throw new IllegalArgumentException("duration must be positive");
        }
        return new Deadline(System.nanoTime() + duration.toNanos());
    }

    Duration remaining() throws TimeoutException {
        long nanos = deadlineNanos - System.nanoTime();
        if (nanos <= 0) {
            throw new TimeoutException("Overall deadline exceeded");
        }
        return Duration.ofNanos(nanos);
    }
}
```

This is a simple example for deadlines shorter than nanosecond addition overflow limits. For very long durations or APIs using other units, check for overflow and clamp values to API limits.

### 6.3. Example Budget Allocation

A request with a 5-second deadline could allocate:

| Stage | Initial Max Budget |
|---|---:|
| DNS | 300 ms |
| Pool acquire | 400 ms |
| TCP connect | 800 ms |
| TLS handshake | 700 ms |
| Request/response and body | Remaining time |

These values are illustrative only. Do not blindly sum stage timeouts and forget processing overhead. Each step should use `min(configuredTimeout, remainingDeadline)`; if remaining time is insufficient, stop early.

## 7. Configuring Timeouts in Java APIs

### 7.1. java.net.Socket

| API | Function |
|---|---|
| `socket.connect(endpoint, timeout)` | Connect timeout in milliseconds; `0` is infinite |
| `socket.setSoTimeout(timeout)` | Blocking read timeout; `0` is infinite |
| `socket.setKeepAlive(true)` | Enables TCP keepalive; probe timings governed by OS/configuration |
| `socket.setTcpNoDelay(true)` | Disables Nagle; not a timeout |
| `socket.close()` | Closes socket and releases resources |

The Java `Socket` API does not provide a portable `setWriteTimeout()` equivalent to `setSoTimeout()`. For write deadlines, consider non-blocking NIO, async clients, or libraries with explicit write timeouts.

### 7.2. java.net.http.HttpClient

With JDK `HttpClient`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(4))
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
```

`connectTimeout` applies when the client needs to establish a new connection. `HttpRequest.timeout` bounds request duration per the JDK client contract. If a connection is reused, connect timeout may not apply to that request. Check the target JDK implementation and distinguish request timeout from body processing timeout depending on the BodyHandler.

With `sendAsync()`, callers can use `orTimeout()` or a scheduler/deadline to bound waiting on the future, but timing out the future does not necessarily stop all network activity immediately. Use the client's cancellation API and close response bodies/resources according to ownership.

### 7.3. JDBC and Connection Pools

In JDBC, different timeouts serve different stages:

- Pool acquisition timeout: waiting for a connection from the pool.
- `Connection.setNetworkTimeout(executor, milliseconds)`: limits waiting for database/network responses per JDBC/driver contract.
- `Statement.setQueryTimeout(seconds)`: limits query execution time per driver/database support.
- Login timeout: limits connection establishment per DriverManager/DataSource implementation.

Pools like HikariCP also provide settings like `connectionTimeout`, `idleTimeout`, `maxLifetime`, and `keepaliveTime`. These are pool configurations, not synonymous with JDBC query timeout or TCP keepalive. Check values and applicability against the pool version in use.

### 7.4. Do Not Lump All Timeouts Under One Generic Name

When configuring, use specific metric and log names: `pool_acquire_timeout`, `tcp_connect_timeout`, `tls_handshake_timeout`, `socket_read_timeout`, `http_request_deadline`, `db_query_timeout`, `pool_idle_eviction`. This helps distinguish network errors, pool saturation, and slow server processing.

## 8. Idle Timeout in Connection Pools

### 8.1. Idle Eviction and Max Lifetime

Connection pools typically retain a number of idle connections to reduce connect/TLS/authentication costs. However, connections left idle too long can be closed by the server, proxy, or NAT. Pools need policies for:

- Idle timeout to remove connections unused for a period.
- Max lifetime to cap total connection age.
- Keepalive/validation to detect or maintain connections per contract.
- Minimum idle to balance connection creation latency and socket resources.

Idle timeout should not be set significantly longer than server/proxy idle limits if the pool needs to reuse connections. Some pools only apply idle eviction when connection count exceeds `minimumIdle`; read exact semantics rather than assuming every idle connection closes immediately.

### 8.2. Stale Connections and Retries

A connection closed by the server while idle may only surface when the client sends the next request. You should:

- Configure idle/max lifetime compatibly with server/proxy.
- Use validation/keepalive per pool/driver recommendations.
- Handle stale connection errors and remove broken connections from the pool.
- Retry only when the operation is safe to retry or has an idempotency key.
- Never retry infinitely or immediately when downstream is failing.

Avoid running a ping query on every borrow if the pool/driver already has suitable validation; overly frequent checks add database load.

## 9. Keepalive, Heartbeats, and Application-Level Idle Timeouts

### 9.1. TCP Keepalive

`SO_KEEPALIVE` enables TCP-layer probes. Java enables it via `Socket.setKeepAlive(true)`. Idle time before probing, probe interval, and retry count are usually configured at the OS level; the portable Java Socket API does not expose all these timing parameters.

Keepalive helps detect some silently dead connections, but can take many minutes under default configurations. It is not an SLA for fast failure detection.

### 9.2. Application Heartbeats

With WebSockets, streaming RPCs, or custom protocols, applications can send periodic pings/heartbeats and require a pong/ack within a timeout. Heartbeats test both the transport path and protocol-level processing better than TCP keepalive, while still needing timeouts and retry limits.

Heartbeats also generate traffic and can prevent connections from ever becoming idle in pool terms. Enable them only when required by the protocol/infra; set the interval reasonably below proxy/server idle timeouts and account for concurrent connection count.

### 9.3. HTTP Keep-Alive

HTTP/1.1 persistent connections allow multiple requests to reuse one TCP connection. HTTP/2 can multiplex multiple streams over one connection; one idle stream does not necessarily mean the connection is idle. HTTP keep-alive is connection reuse, not a TCP keepalive probe.

Pools/clients must understand the protocol in use. With HTTP/2, closing the entire connection affects multiple requests/streams; cancellation should target the specific stream/request if the API supports it.

## 10. Timeouts, Retries, and Circuit Breakers

Timeouts prevent callers from waiting forever, but uncontrolled retries can amplify incidents. When downstream slows down:

1. Requests wait longer and hold workers/connections/buffers.
2. Timeouts trigger caller retries.
3. Retries generate new requests while old requests may still be running on the server.
4. Downstream receives heavier load and slows down further.

Necessary policies:

- Overall deadline for requests.
- Finite retry budget.
- Exponential backoff and jitter.
- Idempotency keys for operations with side effects.
- Circuit breakers or load shedding when a dependency fails persistently.
- Bulkheads/concurrency limits per dependency.
- Cancellation/close to release client-side resources when results are no longer needed.

Do not retry all `SocketTimeoutException` errors identically. A read timeout after sending a request with side effects may occur when the server already processed it but the response was lost; blind retries can execute the business action twice.

## 11. Diagnosing Timeouts with Metrics and Logs

### 11.1. Metrics to Monitor

| Metric | Meaning |
|---|---|
| DNS latency/failure | Slow resolver or hostname resolution failure |
| Pool acquisition latency/timeout | Pool exhaustion or undersized pool |
| TCP connect latency/timeout | Network, routing, firewall, or server listen backlog |
| TLS handshake latency/failure | TLS negotiation, certificate, or crypto overhead |
| Time to first byte | Time from sending request to receiving first response byte |
| Read gap/inter-byte delay | Interval between data receptions |
| Total response duration | Total time to receive response/body |
| Pool idle count/eviction | Idle connections and count closed by idle/max lifetime |
| Connection age | Detect overly old or stale connections |
| Reset/refused/closed count | Distinguish resets, non-listening ports, and peer closes |
| Retry/circuit breaker count | Detect retry storms or unhealthy downstream |

### 11.2. Error Classification

| Symptom | Possible Cause | Next Check |
|---|---|---|
| Connect timeout | TCP handshake failed to complete in time | DNS, routing, firewall, server accept/backlog, packet loss |
| Connection refused | Host reachable but port rejects/terminates connection | Service listener, port, deployment health |
| Read timeout | No data within read wait window | Server processing, queries, network, response streaming |
| EOF/reset | Peer closed or reset connection | Server restarts, proxy timeout, protocol mismatch |
| Pool acquire timeout | Unable to obtain connection from pool | Active/idle/pending, leaks, slow queries, pool size |
| TLS handshake timeout | TLS negotiation slow or peer unresponsive | Certificates, protocols, crypto, proxy |
| Idle eviction | Pool proactively closed idle connection | Pool idle policy and server idle limit |

Never conclude "slow network" solely from a read timeout. Read timeouts can stem from slow server processing, lock contention, database queries, thread pool exhaustion, or server-side queue backlogs.

### 11.3. Contextual Timeout Logging

Record host/port or service ID, phase, configured timeout, elapsed time, remaining deadline, connection reused/new, request ID, and exception class. Do not log credentials, tokens, sensitive payloads, or entire response bodies.

## 12. Example Timeout Budget Design for a Request

A request has a 4-second overall deadline and calls an HTTP service. After input validation, 3.8 seconds remain. Pool acquisition has a 300 ms budget; connect max 800 ms; TLS max 700 ms; the remainder goes to response/body and cleanup.

If pool acquisition took 250 ms, remaining time must be recalculated before connecting. If TCP connect and TLS nearly exhausted the deadline, do not start a new body read with a default 3-second timeout. The client must use the remaining deadline or fail fast.

When streaming a response body, limit all of:

- Total bytes received.
- Time without new bytes (idle/inter-byte timeout).
- Total download time.
- Concurrent download count.
- Hold duration for file descriptors, sockets, and buffers.

A peer sending 1 byte every 2 seconds may never trigger a 3-second read timeout yet hold the connection for hours. Overall deadlines and idle policies solve two distinct problems.

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Setting only connect timeout | Read/TLS/request can still wait forever | Per-phase timeouts and overall deadline |
| Assuming connect timeout includes DNS | Slow DNS exceeds deadline | Measure/bound DNS separately and enforce outer deadline |
| Assuming TCP connect success means TLS is done | Handshake can still hang | TLS/request timeout per client contract |
| Using SO_TIMEOUT as total response timeout | Trickling peer extends duration indefinitely | Overall deadline and idle progress timeout |
| Assuming SO_TIMEOUT limits writes | Write can block when send buffer is full | Write timeout API or non-blocking I/O |
| Setting timeout to 0 | Disables bounds in Java Socket API | Use deliberate finite timeouts |
| Confusing TCP keepalive with HTTP keep-alive | Misconfigured layer | Specify TCP probe vs HTTP connection reuse |
| Confusing pool idleTimeout with socket read timeout | Idle pool connections mismanaged | Configure pool eviction/max lifetime |
| Pool keeps connections longer than proxy | Reuses stale connections | Coordinate idle/max lifetime and validation |
| Infinite retries after read timeout | Retry storms and duplicate side effects | Retry budget, backoff, idempotency |
| Timing out only caller without canceling task | Background task keeps holding socket/worker | Cancel request and close task-owned resources |
| Using wall clock for deadlines | Clock adjustments skew elapsed time | `System.nanoTime()` |

## 14. Timeout Configuration Checklist for Sockets and Network Connections

Before deployment, verify:

1. Is DNS resolution accounted for in the overall deadline?
2. Does pool acquisition have a finite timeout?
3. Is TCP connect timeout appropriate for the network and service?
4. Is the TLS handshake bounded according to the client contract?
5. Is the read timeout finite and properly understood as per-read?
6. Is write timeout handled separately if workloads can block on sends?
7. Is there an overall deadline for the request/response body?
8. Is idle timeout clearly scoped to active requests, pooled connections, or server connections?
9. Are TCP keepalive, application heartbeats, and HTTP keep-alive distinguished?
10. Are pool idle timeout/max lifetime coordinated with server/proxy/NAT limits?
11. On timeout, does the task cancel and close resources according to ownership?
12. Do retries have appropriate budgets, backoff, jitter, and idempotency?
13. Are per-phase metrics and remaining deadline logs captured?
14. Have slow DNS, connect drops, slow TLS, slow responses, trickling bytes, peer resets, and pool exhaustion been tested?

## Conclusion

Connect timeout bounds connection establishment; read timeout bounds a single blocking read; idle timeout bounds periods of inactivity under application, pool, or server policies. TCP keepalive is a TCP-layer probe, whereas HTTP keep-alive is a connection reuse mechanism. They serve different purposes and lifecycles.

Configure timeouts for DNS, pool acquisition, TCP, TLS, read/write, and requests according to actual APIs; propagate overall deadlines using a monotonic clock; bound both inter-byte idle gaps and total processing duration; and cancel/close resources via the proper owner upon timeout. Combining per-phase metrics, retry budgets, and pool idle policies prevents infinitely hanging tasks, stale connections, and retry storms.
