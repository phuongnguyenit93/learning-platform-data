# Long-Lived Connection Lifecycle and Reuse Choices

TCP is designed to maintain a bidirectional connection between two endpoints. After completing the three-way handshake, two applications can exchange data multiple times over the same connection without re-establishing TCP for each message. This approach is commonly called a **long-lived connection** or **persistent connection**.

Keeping a connection open reduces handshake overhead, reduces socket allocations, and avoids repeatedly opening and closing new connections. However, long-lived connections also require management: one end may lose network connectivity without the other knowing, intermediate devices may expire idle connection state, servers may deploy a new version, or a socket may have expired in a pool before the application reuses it.

In the NETWORK_PROTOCOL_TCP_UDP module, TCP provides a reliable, ordered, full-duplex byte stream. Reusing connections must respect the TCP lifecycle, per-direction closing states, timeouts, and resource limits. This lesson focuses on how a connection is maintained, closed, validated, and safely returned to reuse.

## 1. How Is a TCP Connection Identified?

A TCP connection is typically identified by a four-tuple:

- Source IP address.
- Source TCP port.
- Destination IP address.
- Destination TCP port.

For example, client 192.0.2.15 uses source port 51000 to connect to server 198.51.100.20 on port 443. This four-tuple distinguishes the connection from another connection from the same client to the same server using a different source port.

A process can open multiple concurrent TCP connections to the same service. Each connection has its own state, sequence numbers, receive window, buffers, and timers. A listening socket can accept many connections; each time the application calls accept successfully, it receives a new socket for one specific connection.

A TCP connection is full-duplex: both sides can send data independently in both directions. Therefore, ending one side's sending direction does not necessarily end the other side's sending direction immediately.

## 2. Connection Lifecycle from Open to Close

A typical lifecycle includes these stages:

1. The application creates a socket and connects to the peer; TCP performs the three-way handshake.
2. Both sides exchange data as a byte stream. The connection can stay open to handle multiple requests.
3. One side decides to stop sending and emits FIN to close its sending direction.
4. The other side acknowledges FIN, may continue sending remaining data, and then emits FIN when closing its own sending direction.
5. TCP completes connection closing and releases state according to protocol rules.

~~~mermaid
sequenceDiagram
    participant A as Application A
    participant TA as TCP A
    participant TB as TCP B
    participant B as Application B
    A->>TA: connect()
    TA->>TB: SYN
    TB-->>TA: SYN-ACK
    TA->>TB: ACK
    Note over TA,TB: Connection established
    A->>TA: Data
    TA->>TB: TCP segments
    TB->>B: Byte stream
    A->>TA: shutdown(SHUT_WR)
    TA->>TB: FIN
    TB-->>TA: ACK
    Note over TB,B: B can still send data
    B->>TB: Remaining data
    TB->>TA: TCP segments
    B->>TB: Close sending direction
    TB->>TA: FIN
    TA-->>TB: ACK
    Note over TA,TB: Connection enters closing states
~~~

Applications can use a connection for minutes or hours if both ends and intermediate devices permit it. TCP does not automatically close a connection just because there is no data for a short period. Keeping or closing a connection also depends on application policy, OS timeouts, and timeouts of proxies, firewalls, NATs, or load balancers along the path.

## 3. FIN Closes One Direction, Not Necessarily the Entire Connection

FIN indicates that an endpoint has no more data to send in the corresponding direction. When TCP receives FIN, it informs the application that the peer has ended the byte stream sent toward it. The application can still send responses or data in the opposite direction if the socket is not completely closed.

For example, the client sends a request and calls shutdown with SHUT_WR. The server reads until EOF, processes the request, and sends the result back. The client can still read the result before closing the receiving direction. This is an orderly close when the application wants to signal it has finished sending while still needing to receive data.

~~~c
/* Illustration: stop sending while continuing to receive */
if (shutdown(sock, SHUT_WR) < 0) {
    perror("shutdown");
}

/* Continue recv() to read response until EOF or error */
~~~

**shutdown(SHUT_WR)** stops sending data on that direction of the socket and initiates sending FIN once queued data is processed per TCP rules. **close()** releases the process's descriptor; whether TCP emits FIN immediately or processes pending data also depends on socket state and configuration options such as SO_LINGER.

If an application closes the socket without reading all received data or uses an abortive close, the peer may observe RST instead of an orderly closing sequence. RST terminates the connection abruptly and can cause unread data to be discarded. Therefore, when data preservation is needed, applications should design clear shutdown procedures and application-layer confirmations.

## 4. Common TCP Closing States

TCP has multiple states so both ends can coordinate closing a connection. Some common states in diagnostics:

| State | General Meaning | What to Watch For |
|---|---|---|
| ESTABLISHED | Connection is active | Data can be transmitted bidirectionally |
| FIN-WAIT-1 | Active closer sent FIN and is waiting for confirmation | FIN may be waiting for ACK or simultaneous FIN reply |
| FIN-WAIT-2 | Active closer's FIN was acknowledged; waiting for FIN from peer | If peer does not close its sending direction, this state can persist |
| CLOSE-WAIT | Received FIN from peer and sent ACK; local application has not closed socket | Many prolonged CLOSE-WAIT sockets often suggest the application has not called close |
| LAST-ACK | Side that received FIN closed its sending direction via application and TCP waits for ACK for its FIN | If ACK is lost, FIN may be retransmitted |
| CLOSING | Both sides sent FIN nearly simultaneously and are waiting for confirmation | Can appear during simultaneous close |
| TIME-WAIT | Last closer retains wait state before full release | Helps handle old segments on the network and retransmission of final FIN |

Normally, the side that actively initiates closing passes through FIN-WAIT and TIME-WAIT; the side that receives FIN first may pass through CLOSE-WAIT and then LAST-ACK. However, both sides can close almost simultaneously, so the state path can differ.

### What Is the Purpose of TIME-WAIT?

TIME-WAIT is typically held for about 2MSL (twice the Maximum Segment Lifetime) in the classic TCP model. It helps:

- Allow the final closer to retransmit ACK if the final FIN is retransmitted.
- Reduce the risk of old segments from a previous connection being mistaken into a new connection reusing the same address/port four-tuple.

TIME-WAIT by itself is not a sign of a memory leak or server bug. A server or client creating many short-lived connections can have many TIME-WAIT sockets during normal operation. Check connection creation rate, concurrent connection count, and port limits before trying to change the behavior.

### What Does Prolonged CLOSE-WAIT Mean?

CLOSE-WAIT usually indicates that the peer sent FIN, but the local application has not closed the socket. If the number of CLOSE-WAIT sockets grows continuously, inspect EOF handling paths, error branches, and resource cleanup in the application. This is typically an issue in application logic or socket lifecycle management, not evidence that the peer failed to send FIN.

## 5. Why Reuse Connections?

Establishing TCP requires a handshake exchange before application data can normally be transmitted. If TLS is used, the application may also have to perform a security negotiation process. Closing a connection and opening a new one for each request increases the number of handshakes, sockets created, and states to manage.

Reusing connections can provide these benefits:

- Lower setup latency for subsequent requests.
- Fewer handshake packets and less processing load on clients, servers, proxies, and load balancers.
- Fewer short-lived connections, reducing pressure on ephemeral source ports and TIME-WAIT states.
- Maintaining an authenticated session or application-layer protocol context when the design allows.
- Leveraging the congestion window and RTT estimates already learned on an active connection, rather than starting over on every new connection.

However, reuse is not free. A long-lived connection may traverse a route or backend that has changed, be expired by an intermediate device, or retain state that is no longer appropriate after a service deploys a new version. A connection pool needs age limits and a way to handle stale connections.

## 6. Persistent Connections and Connection Pools

A **persistent connection** is a connection kept open to serve multiple exchanges. A **connection pool** is a group of established connections managed so multiple requests in an application can borrow and return them.

A pool typically needs limits and policies:

- **Maximum connections:** cap on the maximum number of connections to a server or target group.
- **Minimum idle connections:** minimum idle connections if the application needs to be ready for bursts.
- **Idle timeout:** how long a connection can remain unused before the pool closes it.
- **Maximum lifetime:** maximum age of a connection, even when still active.
- **Borrow validation:** how to verify a connection is usable before handing it to a new request.
- **Acquire timeout:** maximum time a request waits to borrow a connection when the pool is exhausted.

No single set of values fits every system. If the pool is too small, requests wait and throughput drops. If the pool is too large, servers, databases, or proxies can be overloaded by concurrent connections. Set limits based on backend capacity, load pattern, and number of application instances.

### Borrow and Return Flow

~~~mermaid
flowchart TD
    A["Application request"] --> B["Borrow connection from pool"]
    B --> C{"Connection available?"}
    C -->|Yes| D["Check state / expiration"]
    C -->|No| E["Wait until acquire timeout"]
    D --> F{"Connection still usable?"}
    F -->|Yes| G["Send request and read full response"]
    F -->|No| H["Close old connection, create new connection"]
    H --> G
    G --> I{"Transaction completed safely?"}
    I -->|Yes| J["Return connection to pool"]
    I -->|No / socket error| K["Discard connection from pool"]
    E --> L["Report wait timeout error"]
~~~

When returning a connection to the pool, the application must ensure the protocol on the connection is in a reusable state. With a TCP byte stream, never return a socket to the pool while unread responses, unprocessed leftover data, or an incomplete transaction remain. If multiple requests share one connection without multiplexing, ensure no two operations read/write simultaneously and interleave their bytes.

Broken connections or those in an unknown state must be removed from the pool. For example, if the server closes the connection while the client is waiting for a response, the application must determine whether the request can be safely resent before retrying. TCP cannot decide on its own whether a business operation may be executed twice.

## 7. Detecting Dead or Expired Connections

A socket can still show as ESTABLISHED on the local machine even if the peer powered off, lost network connectivity, or a NAT device cleared its state. TCP only learns of the issue when data needs to be sent/received and a timeout or keepalive mechanism detects the problem.

Three approaches are commonly used to verify ongoing reachability:

### TCP Keepalive

TCP keepalive is a TCP-layer mechanism. When a socket has SO_KEEPALIVE enabled, the operating system can send probes after a period of connection inactivity. If the peer still responds at TCP level, the connection continues to be considered alive at the transport layer. If no response is received after the configured number of probes, TCP can report an error to the application.

On Linux, common parameters include:

~~~bash
sysctl net.ipv4.tcp_keepalive_time
sysctl net.ipv4.tcp_keepalive_intvl
sysctl net.ipv4.tcp_keepalive_probes
~~~

Applications can also configure per-socket settings using SO_KEEPALIVE and options such as TCP_KEEPIDLE, TCP_KEEPINTVL, and TCP_KEEPCNT on supporting operating systems.

Keepalive typically has a fairly long default interval on many operating systems. It is suitable for detecting peers or paths lost over long periods, but you should not assume keepalive will detect failures within a few seconds. Exact configuration varies by operating system.

### Application-Layer Heartbeat

A heartbeat is a message defined by the application protocol—for example, the client sends PING and the server returns PONG. Applications can use heartbeats to check whether the service at the other end can still process requests, measure application-layer RTT, and keep state alive across certain intermediate devices.

Heartbeats carry higher meaning than TCP keepalive for confirming the application process is responsive, though they also have limits. If heartbeats are handled only by a healthy event loop while a database or backing service is failing, PONG can still succeed even when actual business logic is not working.

Set heartbeat interval, timeout, and miss count based on latency requirements, network cost, and recovery time. Overly frequent heartbeats can create significant load when millions of connections exist.

### Application and Intermediate Device Timeouts

Proxies, NATs, firewalls, and load balancers can expire idle connection state after a period of time. This duration can be much shorter than default TCP keepalive. When a client sends data again on a socket that has expired on an intermediate device, it may encounter timeouts, RST, or read/write errors.

Applications need to know the idle timeouts of components along the path. If a connection must stay open longer than those timeouts, use an appropriate heartbeat or proactively close and recreate connections before expiration. Do not send heartbeats more frequently than necessary without a specific requirement.

## 8. Connection Reuse in Application Protocols

### HTTP/1.1

HTTP/1.1 typically supports persistent connections by default unless one side requests closing. Multiple sequential request/response pairs can share a single TCP connection. Client-side connection pools help reuse sockets to the same origin. Servers can still close connections per idle timeouts or request-count limit policies.

Clients must handle cases where the server closes the connection after a response completes or while the client is waiting to reuse it. Resending a request is only safe when HTTP and business semantics permit; methods with side effects must consider idempotency.

### HTTP/2

HTTP/2 allows multiple concurrent streams over a single TCP connection. This reduces the need to open multiple connections to perform parallel requests. However, streams still share a single TCP byte stream. When a TCP segment is lost, subsequent data in the same connection can be blocked until the gap is recovered. This is a form of transport-layer head-of-line blocking.

### HTTP/3 and QUIC

HTTP/3 runs over QUIC, which uses UDP as its foundation and provides multiple streams with independent recovery at the QUIC layer. Data loss on one stream does not necessarily block delivery of other streams in the way a single TCP connection can experience. QUIC implements its own connection management, encryption, and congestion control; raw UDP does not provide these capabilities on its own.

These examples show that reuse choices depend on both the application protocol and requirements for concurrency, latency, compatibility, and operability.

## 9. Ephemeral Source Ports and the Cost of Continuous Connection Creation

When a client opens an outbound connection, the operating system typically assigns an ephemeral source port. Together with destination IP/port, this port forms the four-tuple identifying the connection.

If an application opens and closes very many short-lived connections to the same service, it can consume many source ports and create many TIME-WAIT sockets. In some situations, the client may temporarily run out of available source ports to create new connections to the same destination. An intermediate NAT also has its own port-mapping table and can exhaust resources before the client machine does.

On Linux, you can inspect ephemeral ports and TIME-WAIT states with:

~~~bash
sysctl net.ipv4.ip_local_port_range
ss -tan state time-wait
ss -s
~~~

Continuously creating new connections also increases handshake overhead, TLS handshake overhead if applicable, memory allocation, and server-side processing. Connection reuse and properly bounded pools typically reduce churn. However, increasing pool size excessively can drive up concurrent connections to the backend.

Do not try to solve port exhaustion by arbitrarily reducing TIME-WAIT or enabling legacy reuse options. TIME-WAIT serves a role in protecting TCP correctness. First reduce connection churn, check port limits, NAT, per-destination connection counts, and pool policies.

## 10. Socket Options Commonly Confused with Connection Reuse

Socket option names can mislead operators into thinking they allow reusing an active TCP connection. In reality, the following options primarily affect binding and listeners:

| Option | General Purpose | What It Does Not Mean |
|---|---|---|
| SO_REUSEADDR | Allows rebinding an address/port in certain situations per OS rules, often useful when restarting a server | Does not allow two active TCP connections with the same four-tuple to share one socket |
| SO_REUSEPORT | Allows multiple sockets to bind the same address/port when OS permits, often used to distribute connections across listeners | Is not a connection pool and does not reuse a connection's byte stream |
| SO_KEEPALIVE | Enables TCP keepalive for the socket if supported by the OS | Is not a business heartbeat and does not verify the application service is healthy |
| SO_LINGER | Adjusts close behavior regarding pending data and close wait duration | Is not a general way to make connections persistent or safely release every socket |

Distinguish **connection reuse** at the application layer from **address/port reuse on bind** at the socket layer. They solve different problems and have OS-dependent semantics.

## 11. Safe Retry and Reconnect Design

Long-lived connections can break due to network issues, server restarts, idle timeouts, or routing changes. Clients need a reconnect strategy to recover without triggering a burst of simultaneous connections.

Some principles:

- Use exponential backoff: gradually increase the wait interval between attempts on consecutive failures.
- Add random jitter so multiple clients do not reconnect at the exact same instant.
- Set an upper cap on wait time and a limit on total attempts according to business context.
- Distinguish transient errors, authentication errors, and configuration errors; do not retry indefinitely on non-recoverable errors.
- Upon reconnecting, re-establish session state and authentication per the application protocol.
- Only retry a request when it is known to be safe to resend or carries an identifier/idempotency key to avoid executing business logic twice.

Example of a simple backoff policy:

~~~text
attempt 1: wait about 1 second
attempt 2: wait about 2 seconds
attempt 3: wait about 4 seconds
attempt 4: wait about 8 seconds
...
cap the maximum wait time, then add jitter
~~~

Numbers are illustrative only. Real-time services may require shorter recovery times; background systems or batch clients may wait longer to avoid overloading a recovering service.

## 12. Diagnosing Long-Lived Connections

When an application occasionally encounters errors on reused sockets, gather evidence at both TCP and application layers.

| Symptom | Possibilities to Check | How to Verify |
|---|---|---|
| Socket shows ESTABLISHED but next write fails | Peer or intermediate device lost state | Capture packets on both ends, check RST, retransmissions, and timeouts |
| Errors only appear after idle periods | Idle timeout of NAT, proxy, or load balancer | Compare error timing against configured timeouts and test heartbeats |
| Many prolonged CLOSE-WAIT sockets | Application has not closed socket after receiving FIN | Inspect EOF handling paths, exceptions, and descriptor cleanup |
| Many TIME-WAIT sockets | Many short-lived connections or application actively closes frequently | Measure connection churn, new connections per second, and pool hit rate |
| Pool returns broken sockets | Stale connections or unread response left behind | Validate before borrowing, check protocol state, and log prior usage |
| Client runs out of source ports | Too many outbound connections or NAT exhausted mappings | Check ephemeral range, TIME-WAIT, and NAT tables |
| Latency rises even though TCP stays established | Slow server processing or backed-up application queues | Measure per-request latency, worker queues, and backend wait times |

Commonly useful Linux commands:

~~~bash
ss -tan
ss -tan state established
ss -tan state close-wait
ss -tan state time-wait
ss -s
~~~

In Wireshark, you can filter FIN, RST, and retransmissions:

~~~text
tcp.flags.fin == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.analysis.keep_alive
~~~

A capture on one side may not show whether a segment was lost on the network or dropped at the capture point. Correlate two-sided captures, socket counters, application logs, and expiration times of intermediate devices.

## 13. Real-World Scenarios

### API Client Calling a Service Continuously

A client sends hundreds of requests per minute to the same API. If each request creates a new TCP connection, client and server must perform many handshakes while generating many short-lived sockets and TIME-WAIT states. Using HTTP persistent connections or a bounded connection pool can reduce latency and connection churn.

The pool still must handle the server actively closing connections after an idle timeout. When borrowing a socket that has been idle for a long time, the client needs to detect errors and only retry the request if business-safe.

### Notification Service Holding Connections for Hours

A notification system holds TCP connections so the server can push events when needed. If a mobile network roams or NAT clears mappings due to idleness, the socket may appear open at one end while no real transmission path remains. Periodic heartbeats and appropriate timeouts help detect dead connections; reconnects with backoff and jitter help avoid load spikes when the network recovers.

### Server with Many CLOSE-WAIT Sockets

After a wave of client disconnects, the CLOSE-WAIT socket count rises and does not drop. Peers sent FIN, yet the server application failed to close sockets in an error-handling branch. Check EOF logs and cleanup paths, ensuring every exit path releases the socket after required data has been handled.

### TIME-WAIT Spike After an API Campaign

A batch job opens a new connection for each record. Upon completion, the machine running the job actively closes thousands of connections and produces many TIME-WAIT sockets. This can be improved with a bounded pool, persistent connection reuse, and concurrency limits. Verify whether the backend can sustain the pool's concurrent connection count.

## 14. Takeaways

- A TCP connection is identified by the four-tuple of source IP, source port, destination IP, and destination port; each connection has its own state.
- TCP is full-duplex; FIN closes one side's sending direction and does not necessarily end the opposite direction immediately.
- TIME-WAIT helps handle the final FIN and avoid confusing old segments with a new connection; prolonged CLOSE-WAIT usually warrants checking application socket closing.
- Reusing connections reduces handshakes and connection churn, but pools need count limits, idle timeouts, lifetimes, and stale socket eviction.
- TCP keepalive checks transport-layer responsiveness; application heartbeats check application-layer messaging. Both need appropriate timeouts.
- NATs, proxies, and load balancers have their own idle timeouts; an ESTABLISHED socket on one machine does not prove the entire path still retains state.
- Opening too many short-lived connections can put pressure on ephemeral ports, TIME-WAIT, and NAT tables.
- Retries need backoff, jitter, and business safety checks to avoid reconnect storms or executing an operation multiple times.

When deciding whether to keep or reuse a TCP connection, weigh handshake cost, session duration, idle timeouts along the path, backend capacity, and recovery when a socket expires. A bounded pool and reconnect policy help maintain performance while keeping resources and connection errors under control.
