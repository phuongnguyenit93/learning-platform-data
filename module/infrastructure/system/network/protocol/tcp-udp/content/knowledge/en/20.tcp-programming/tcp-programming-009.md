# Connection Pools, Persistent Connections, and Detecting Broken Connections

Establishing a TCP connection requires a handshake and creating state at both ends. If an application opens a new connection for every short request, it repeatedly pays the cost of the TCP handshake, TLS handshake (if used), socket allocation, and connection teardown. **Connection pools** and **persistent connections** reuse already-open connections, reducing startup latency and bounding concurrent socket counts.

Persistent connections also carry risks: the peer may close the connection while the application is idle, NAT or a firewall may expire its mapping, the server may restart, or the network may silently drop without immediate signaling to the client. A socket sitting in a pool is not guaranteed to still work. Applications need timeouts, appropriate health checks, and safe handling of broken connections.

This lesson explains the connection pool lifecycle, pool limits, TCP keepalive and application-layer checks, detecting stale connections, retry choices, and diagnostic tools. The focus is managing bounded connections in real TCP environments.

## 1. Why Reuse TCP Connections?

A new TCP connection typically requires a three-way handshake before application data flows. When TLS is used, both ends must also complete a TLS handshake or appropriate session resumption. Opening and closing a connection for every short request generates many control packets and increases latency.

Example of a client calling the same service multiple times:

~~~text
Without reuse:
Request 1 -> TCP handshake -> TLS handshake -> request/response -> close
Request 2 -> TCP handshake -> TLS handshake -> request/response -> close
Request 3 -> TCP handshake -> TLS handshake -> request/response -> close

With reuse:
TCP handshake -> TLS handshake
                    |
                    +-> Request 1 / Response 1
                    +-> Request 2 / Response 2
                    +-> Request 3 / Response 3
                    |
                 close when no longer needed
~~~

When keeping connections open, the handshake cost is amortized across multiple requests. The application also avoids repeated socket creation and state churn. Real-world benefits depend on requests per connection, idle durations, server load, and timeout policies.

### Persistent Connection vs. Connection Pool

Two related concepts that are not identical:

- **Persistent connection:** a single connection kept open to be reused across multiple exchanges.
- **Connection pool:** a collection of open or ready-to-open connections managed so multiple requests can borrow and return them.

A single-threaded application might hold one persistent connection. A server handling concurrent requests usually needs a pool or multiplexing mechanism to manage multiple connections. Pools typically provide limits on connection count, borrow wait time, idle time, maximum lifetime, and rules for evicting broken connections.

Pooling does not turn TCP into a connectionless protocol. Each TCP socket in the pool remains a separate connection with its own sequence numbers, ACK state, send/receive buffers, and TCP state.

## 2. Lifecycle of a Pooled Connection

A connection pool typically manages these logical states:

1. **Create:** open socket, establish TCP connection to endpoint, and perform TLS if needed.
2. **Idle:** connection is open but not currently borrowed by any request.
3. **In use (leased):** a request or worker is actively using the connection.
4. **Return (release):** request finishes and returns the connection to the pool if the protocol permits reuse.
5. **Evict/Close:** close the connection when the peer closed it, an error occurred, it expired, it is no longer valid, or the pool shrinks.

~~~text
                 +--------------------+
                 | Create / connect   |
                 +----------+---------+
                            |
                            v
                      +-----+-----+
             +------->| Idle pool |<----------------+
             |        +-----+-----+                 |
             |              | borrow                | release
             |              v                       |
             |        +-----+------+                |
             |        | In use     |----------------+
             |        +-----+------+
             |              |
             |              | error / stale / expired
             |              v
             |        +-----+------+
             +--------| Close      |
                      +------------+
~~~

Not every library uses these exact state names, but the borrow, use, release, and evict cycle is universal.

### When Must a Connection Not Be Returned to the Pool?

A connection must be discarded if:

- The peer sent FIN or reset the connection.
- Read/write calls encountered errors indicating the socket is unusable.
- The TLS session or application protocol reported an error making the stream unsafe to continue.
- A request timed out and stream state cannot be determined or resynchronized.
- The connection exceeded its max lifetime or was invalidated by the pool.
- The application partially read a response and aborted in a way that broke framing alignment.

Especially with TCP byte streams, if a request is canceled mid-response, leftover bytes may remain in the stream. Returning that socket to the pool without draining or resynchronizing leftover bytes can cause the next request to read stale response fragments. Whenever framing cannot be reliably recovered, closing the socket is safer.

## 3. Critical Connection Pool Limits

Pools require limits to prevent creating too many connections or stalling requests indefinitely. Common parameters:

| Parameter | Meaning | When misconfigured |
|---|---|---|
| Maximum pool size | Maximum number of connections in the pool | Too high pressures server, file descriptors, and memory; too low causes borrow queuing |
| Minimum idle | Number of idle connections to keep warm | Too high wastes sockets; too low increases connection creation latency during bursts |
| Connection acquire timeout | How long a request waits to borrow a connection | Unbounded waits can stall requests/workers indefinitely |
| Idle timeout | Time a connection sits idle before the pool considers closing it | Too long keeps stale connections; too short loses reuse benefits |
| Maximum lifetime | Max connection age from creation | Unbounded keeps connections across infrastructure changes; too short causes churn |
| Validation timeout | Max time for connection health check | Too long slows borrow; too short triggers false failures |
| Connect timeout | Max time to establish a new connection | Too long stalls requests when endpoint is unreachable |

Parameter names and calculations differ across libraries. For instance, one library measures idle timeout from the last return to the pool; another uses last activity time. Read the specific pool's documentation rather than assuming identical names imply identical behavior.

### Pool Size Should Not Be Chosen Solely by Thread Count

An undersized pool queues requests even when the server still has capacity. An oversized pool opens too many concurrent connections, increases memory usage, and overloads the server. Connection counts should be based on latency, concurrency, throughput, server limits, and application instance count.

Little's Law provides a useful estimate:

\[
L = \lambda W
\]

Where:

- \(L\) is the average number of requests in the system.
- \(\lambda\) is the average throughput (requests per second).
- \(W\) is the average time a request holds a resource.

For example, if a service handles 200 requests/second on average and each request holds a connection for 50 ms (0.05 seconds), the average number of active connections is roughly:

\[
L = 200 \times 0.05 = 10
\]

This is an average, not the optimal pool size. Add headroom for bursts, tail latency, and connection setup/unavailability, while capping total connections system-wide.

If 20 application instances each set max pool size to 50, total potential connections can reach 1,000. The upstream server must withstand that aggregate load, not just one instance's count.

## 4. How Can Persistent Connections Break?

A TCP socket can linger in client memory even though the peer or network path has changed. Common scenarios:

**Normal peer closure.** The server sends FIN when closing a connection. The client may receive EOF on read once remaining data is consumed. The connection is no longer valid for sending new requests.

**Peer reset.** The server or a network device sends RST. Read/write calls may return connection reset or broken pipe errors depending on OS and timing.

**Silent network drop.** A router, Wi-Fi link, or path disappears without sending FIN/RST to the client. The socket may appear open until an I/O operation, retransmission timeout, or probe detects the failure.

**NAT/firewall state expiration.** A translation mapping or firewall state for an idle connection may be evicted. When the client later sends data, packets may be dropped or trigger RST/ICMP depending on the device.

**Server restart or deployment.** Old connections are closed, reset, or invalidated. The pool must evict old sockets and open new ones as needed.

**Application-layer overload or timeout.** The server may still hold the TCP connection open while failing to process requests on time. A TCP connection in `ESTABLISHED` state does not prove the application service is healthy.

### FIN, RST, and Socket State

- **FIN** signals one side finished sending data in its direction. TCP supports half-close: the other side can keep sending until its direction closes as well.
- **RST** aborts the connection immediately at the TCP level; unprocessed data may be lost.
- **EOF on read** typically means the peer closed its send direction and no bytes remain to read. The application must still handle write state and upper-layer protocol rules.
- **ESTABLISHED** only describes TCP state at the moment observed. A network path may already be dead before the kernel detects it.

Never check a single flag or state and conclude a connection is usable. Connection validity also depends on timing, the next operation, and the application protocol.

## 5. TCP Keepalive: Detecting Unresponsive Peers

TCP keepalive is a transport-layer probing mechanism. After a connection sits idle long enough, the kernel can send probes to test whether the peer still responds. If no response arrives after a configured number of retries and intervals, the OS reports an error on the socket.

Keepalive helps with long-lived, low-traffic connections, but has limitations:

- Not necessarily enabled by default on every socket.
- Default OS timers can be very long.
- Probes test only TCP reachability at the peer/path; they do not prove the server application is processing requests.
- A peer kernel can still ACK TCP probes even if application threads are deadlocked or dependencies failed.
- NATs and firewalls may have shorter timeouts; probe intervals must fit the network environment.

### Configuring Keepalive at the Socket Level

On many POSIX systems, applications can enable `SO_KEEPALIVE`:

~~~c
int enabled = 1;
setsockopt(fd, SOL_SOCKET, SO_KEEPALIVE,
           &enabled, sizeof(enabled));
~~~

Some operating systems also allow configuring idle time before probes, probe interval, and probe count. Option names and units vary; for example, Linux typically provides `TCP_KEEPIDLE`, `TCP_KEEPINTVL`, and `TCP_KEEPCNT`. Windows configures keepalive differently via Winsock. Never copy option names or values across platforms without checking documentation.

Keepalive is suitable for detecting dead connections after idle periods. It does not replace request timeouts, application health checks, or end-to-end deadlines.

## 6. Detecting Broken Connections at the Application Layer

Applications may need faster detection than TCP keepalive or deeper verification of service responsiveness. Several approaches:

### Health Checks or Heartbeats

The client sends a small application-layer message, and the server replies per protocol. Example:

~~~text
Client                         Server
  |                               |
  |-------- PING / nonce -------->|
  |                               |
  |<------- PONG / nonce ---------|
  |                               |
~~~

Heartbeats verify more than TCP keepalive when the server returns PONG only after the application processes the message. However, they still require careful design: PONG might prove only that the event loop is alive, not that databases or downstream dependencies are healthy.

Heartbeats need:

- An ID or nonce to match replies to probes.
- Explicit timeouts.
- Limits on concurrent probes.
- Cadence tuned to network idle timeouts.
- Rules for handling late or duplicate replies.
- Jitter/staggering so all clients do not send heartbeats simultaneously and create bursts.

### Validation on Borrow

The pool can test an idle connection before handing it to a request. Two common methods:

- **Validation query/message:** send a protocol-level check message and wait for a reply.
- **Lightweight socket check:** inspect socket status or use library APIs to detect closed sockets.

Validation queries check peer health better at the application layer, at the cost of an extra round trip and higher borrow latency. Local socket status checks are fast but cannot prove the peer is alive if the network path dropped silently.

No check eliminates race conditions completely: a connection can be healthy during validation and closed by the peer immediately afterward, before the request finishes sending. Therefore, applications must still handle I/O errors during active use.

### Active vs. Passive Checks

| Check method | When it occurs | Advantages | Limitations |
|---|---|---|---|
| TCP keepalive | Kernel probes after idle time | Requires no custom application protocol | Can be slow to detect; does not check application logic health |
| Application heartbeat | Periodically or when idle | Tests application-layer processing | Adds traffic and requires timeout/false-positive handling |
| Validate on borrow | Right before pool hands out socket | Reduces chance of handing out stale sockets | Increases borrow latency; race condition remains after check |
| Detection via real I/O | When request reads/writes | Zero extra probe overhead | First request after connection breaks may fail |

Good designs typically combine request timeouts, I/O error handling, and an appropriate idle-checking policy. You do not need to enable every mechanism for every application.

## 7. Coordinating Timeouts with Pools

A pooled request can wait at several stages:

1. Waiting to borrow a connection from the pool.
2. If none are available, waiting to open a new TCP connection.
3. Performing the TLS handshake if applicable.
4. Sending the request and waiting for the response.
5. Reading the response to completion.

Timeouts must have clear scopes:

| Timeout | Scope |
|---|---|
| Acquire timeout | Time spent waiting to borrow a socket from the pool |
| Connect timeout | Time to establish a new TCP connection |
| TLS handshake timeout | Time for the security handshake |
| Write timeout | Time for write operations to progress or finish |
| Read/idle timeout | Time waiting for data or gaps without data |
| Request deadline | Total end-to-end time, including pool wait and all I/O steps |

Do not give each step an independent timeout that allows total request time to grow unbounded. Create a deadline at the start of the request, then allocate only the remaining time budget to each stage:

~~~text
deadline = monotonic_now() + request_budget

remaining = deadline - monotonic_now()
connection = pool.acquire(timeout=min(acquire_limit, remaining))

remaining = deadline - monotonic_now()
if remaining <= 0:
    fail_deadline()

perform_request(connection, timeout=remaining)
~~~

This is pseudocode. Real code must pass cancellation/deadlines into the I/O library and ensure in-use connections are closed or evicted from the pool if stream state is no longer safe.

### Idle Timeout and Max Lifetime

Idle timeout bounds how long a connection sits unborrowed or inactive per pool definition. Max lifetime bounds the total age of a connection from creation, even while actively used. These two settings solve different problems:

- Idle timeout reduces idle socket counts and avoids keeping sockets across long quiet periods.
- Max lifetime rotates connections before intermediate infrastructure or servers proactively expire them.

If a load balancer or firewall closes idle connections after 10 minutes, the pool can set an idle timeout below that threshold with a safety margin. If the server caps connection age, client max lifetime should fit within it to avoid borrowing sockets about to be closed by the server. Base values on actual infrastructure configuration rather than generic defaults.

## 8. Handling Stale Connections and Safe Retries

A **stale connection** is one the pool believes is usable, yet the peer or network path has already rendered it invalid. Failures often surface only when the next request reads or writes.

When I/O fails:

1. Mark the socket as unusable.
2. Do not return that socket to the pool.
3. Close or release the socket per API.
4. Classify the error and determine how far the request progressed toward the server.
5. Retry only if the operation can be repeated safely and deadline budget remains.
6. When retrying, borrow a different connection or open a new one.

### Why Can Retries Cause Duplicate Side Effects?

Suppose a client sends an order-creation request. The server processes and commits it, but the response is lost due to a broken path. The client hits a timeout and cannot tell whether the server executed the request. Resending on a new connection may cause the server to create a second order.

TCP retransmission handles byte delivery within the same connection; it does not ensure a business operation executes only once. When a connection resets after sending a request, the client generally cannot prove the server never received or committed it.

For operations with side effects, use application-defined idempotency keys or request IDs. The server stores results keyed by ID and returns the stored outcome upon receiving the same operation again. For read-only or inherently idempotent operations, retrying is simpler, though attempt caps and deadlines are still required.

### Retries Must Not Cause Connection Storms

If an upstream is failing, all clients evicting stale connections and opening new ones simultaneously can trigger a connection storm. Use backoff with jitter, cap retry counts, rate-limit connection creation, and apply circuit breakers where appropriate. Pools must also prevent multiple concurrent threads from opening connections beyond max pool size.

## 9. TCP Keepalive, Heartbeats, and HTTP Keep-Alive Are Different

These terms sound similar but operate at different layers:

| Mechanism | Layer | Meaning |
|---|---|---|
| TCP keepalive | TCP/kernel | Probes idle connections to detect lost peers or paths |
| Application heartbeat | Application protocol | `PING`/`PONG` or health messages checking peer application logic |
| HTTP persistent connection / keep-alive | HTTP over TCP or appropriate transport | Reuses connections for multiple HTTP exchanges per HTTP version rules |
| Connection pool | Library/application | Manages multiple connections for requests to borrow and return |

HTTP/1.1 uses persistent connections by default unless explicitly closed; HTTP/2 multiplexes multiple streams over one TCP connection; HTTP/3 uses QUIC over UDP. Pooling and keepalive semantics differ across protocols. Never confuse HTTP keep-alive with TCP `SO_KEEPALIVE`.

## 10. Observing Connections with System Tools

### Linux

Inspect TCP connections and states:

~~~bash
ss -tan
ss -tan state established
ss -tan state time-wait
~~~

Inspect processes owning sockets (requires appropriate privileges):

~~~bash
ss -tanp
~~~

These commands check `ESTABLISHED`, `TIME-WAIT`, `CLOSE-WAIT` counts and endpoints. Persistent `CLOSE-WAIT` sockets may indicate the application forgot to close sockets after receiving peer FIN. Many `TIME-WAIT` sockets can appear when opening and closing many connections; check which side initiates active close and connection creation rates before concluding there is an error.

### Windows

~~~powershell
Get-NetTCPConnection
Get-NetTCPConnection -State Established
Get-NetTCPConnection -State TimeWait
netstat -ano
~~~

Correlate PIDs with application processes to find which pool holds many connections. Certain state names and display formats vary across operating systems.

### Wireshark and tcpdump

In Wireshark, you can filter:

~~~text
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.fin == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
~~~

These filters identify connection setup, closure, resets, and retransmissions. When investigating stale connections, check whether the peer sent FIN/RST before the new request or whether the client detected failure only after a series of retransmissions.

On Linux:

~~~bash
sudo tcpdump -nn -i any 'host 198.51.100.20 and tcp'
~~~

`198.51.100.20` is a documentation address used as an example. Substitute your server address in your test environment. Capturing on both client and server shows whether packets left the client, reached the server, and returned replies.

## 11. Connection Pool Troubleshooting Workflow

When requests occasionally fail after idle periods, check:

1. **Is the pool handing out old sockets?** Log connection age, last active time, pool return time, and re-borrow time.
2. **Did the peer or a middlebox close first?** Look for FIN/RST or quiet intervals in packet captures; check server, NAT, and firewall idle timeouts.
3. **Is TCP keepalive enabled?** Check actual OS timers and probe intervals relative to network idle timeouts.
4. **Are heartbeats or validate-on-borrow enabled?** Check their overhead, timeouts, and ability to detect unhealthy apps.
5. **Is an overall timeout enforced?** Ensure acquire, connect, TLS, write, and read all fit within the request deadline.
6. **Are failed sockets returned to the pool?** Any socket that saw RST or stream desynchronization must be evicted.
7. **Are retries safe?** Determine whether the server might have processed the request; use idempotency keys if side effects exist.
8. **Is the pool overloaded?** Monitor active, idle, pending acquires, acquire latency, connection creation rate, and timeout counts.
9. **Does aggregate connection count exceed upstream limits?** Multiply max pool size by instance count and include other client services.

### Metrics to Track

| Metric | What it helps detect |
|---|---|
| Active connections | Connections currently leased by requests |
| Idle connections | Connections waiting in the pool |
| Pending acquires | Requests waiting to borrow a connection |
| Acquire latency / timeouts | Pool too small or upstream holding connections too long |
| Connection creation rate | Connection churn or frequent closures |
| Connection validation failures | Rate of stale sockets caught before use |
| I/O errors by type | Resets, broken pipes, EOF, timeouts, or TLS errors |
| Retry rate and request deadline exceeded | Whether retries amplify incidents or requests overrun budgets |

Logs should include internal connection ID, peer IP/port, socket age, borrow/release timestamps, request ID, and eviction reason. Never log sensitive data or secret payloads solely for diagnostics.

## 12. Example Pool Policy

Suppose a client calls an internal upstream frequently. An initial policy might look like:

| Parameter | Illustrative value |
|---|---:|
| Max pool size per instance | 30 |
| Min idle | 3 |
| Acquire timeout | 200 ms |
| Connect timeout | 500 ms |
| Validation timeout | 150 ms |
| Idle timeout | 4 minutes |
| Max lifetime | 25 minutes |
| Request deadline | 1.5 seconds |

These numbers only illustrate how parameters differ, not universal defaults. Tune them using real latency, upstream limits, load balancer/NAT timeouts, instance count, and concurrency. With 10 instances, a max pool size of 30 can create up to 300 connections from this service.

A helpful timing rule is setting the pool's idle timeout shorter than intermediate infrastructure idle timeouts with a safety margin, so the pool proactively closes sockets before NATs/firewalls silently drop mappings. Max lifetime should also be shorter than upstream connection age limits if the upstream enforces them. Do not set values by guesswork; verify against infrastructure configs or packet observations.

## 13. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| An `ESTABLISHED` socket is guaranteed to succeed on the next request. | The path may have broken without the kernel knowing yet; the next I/O exposes the failure. |
| TCP keepalive checks server application health. | It checks TCP reachability at the peer/path, not application logic or dependency health. |
| HTTP keep-alive and TCP `SO_KEEPALIVE` are the same. | One reuses HTTP connections; the other is a kernel-level TCP probe. |
| Validate-on-borrow eliminates all stale connections. | A race exists between check and use; I/O errors must still be handled. |
| Retrying a failed request after sending is always safe. | The server may have processed it while the response was lost; side effects need idempotency. |
| Larger pools always yield higher throughput. | Oversized pools overload servers and resources; size based on concurrency and latency. |
| Max pool size 50 per instance means the server sees at most 50 connections. | Total connections equal max pool size times instance count, plus other clients. |

## 14. Key Takeaways

- Persistent connections keep one TCP connection open for reuse; connection pools manage multiple connections for requests to borrow and return.
- Reusing connections amortizes TCP/TLS handshake costs, though each socket still maintains its own TCP state.
- Pools need max size, acquire timeout, idle timeout, max lifetime, and appropriate validation policies.
- Connections can break due to FIN, RST, silent network drops, NAT/firewall timeouts, server restarts, or application errors.
- TCP keepalive probes at the kernel layer; application heartbeats check at the protocol layer; HTTP keep-alive is HTTP's persistent connection mechanism.
- No check eliminates race conditions entirely. Handle read/write errors even after validation passes.
- When a stream loses synchronization or a socket errors, never return it to the pool.
- Retrying after connection errors can repeat side effects if the server already processed the request. Use idempotency keys and retry budgets.
- Track active/idle/pending connections, acquire latency, connection churn, validation failures, and I/O errors for diagnostics.
- Aggregate connections across all instances must remain within what upstream and network infrastructure can sustain.

### Self-Check

1. Which costs does a connection pool reduce when a client sends multiple requests to the same server?
2. Distinguish persistent connections and connection pools. When can an application use a persistent connection without needing a pool?
3. Why can a socket in `ESTABLISHED` state still be a stale connection?
4. How does TCP keepalive differ from application heartbeats and HTTP keep-alive?
5. Why can validate-on-borrow not strictly guarantee the next request will succeed?
6. A request sends a transaction creation command and times out. Why can you not conclude the server did not execute the transaction, and what mechanism enables safe retries?
7. If 12 instances each have a max pool size of 40, what is the maximum connection count from the service? What additional upstream limits must be checked?
8. When a packet capture shows the server sent FIN while a socket was idle, how should the pool handle that connection before the next borrow?
