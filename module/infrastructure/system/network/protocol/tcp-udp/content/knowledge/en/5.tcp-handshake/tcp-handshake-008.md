# SYN Backlog, Accept Queue, and Connection Acceptance Limits

When a TCP server receives many connection requests in a short period, its acceptance capacity does not depend solely on bandwidth or the application's worker thread count. The operating system's TCP stack must also retain state for connections currently performing the handshake and queue connections that have finished the handshake for the application to call **accept()**. These two queues are commonly called the **SYN backlog** and the **accept queue**.

Understanding both queues helps explain why clients can experience timeouts or slow connections even when the server is pingable, why **listen(backlog)** is not synonymous with the number of active connections being served, and why simply increasing backlog does not solve an application processing connections too slowly.

In the NETWORK_PROTOCOL_TCP_UDP module, TCP is a connection-oriented byte-stream protocol. Before applications exchange data streams, both ends complete the three-way handshake. The operating system manages most handshake state and connection queues; the application retrieves connected sockets through the **accept()** API.

## 1. Reviewing the Three-Way Handshake

A new TCP connection is typically established across three segments:

1. The client sends **SYN** to request opening a connection and announce its Initial Sequence Number (ISN).
2. The server responds with **SYN-ACK**, confirming the client's SYN and announcing the server's ISN.
3. The client sends **ACK** to confirm SYN-ACK. Once the handshake completes, both sides can transfer data over the TCP stream.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant K as Server TCP stack
    participant A as Server application
    C->>K: SYN
    Note over K: Create connection request state
    K-->>C: SYN-ACK
    C->>K: ACK
    Note over K: Connection complete, waiting for accept()
    K->>A: accept() returns new socket
    Note over C,A: Application exchanges data
~~~

A server application typically calls **socket()**, **bind()**, and **listen()** before calling **accept()** in a loop. The socket passed to **listen()** is the **listening socket**. Each time **accept()** succeeds, the operating system returns a new socket representing a specific TCP connection; the listening socket continues waiting for other connections.

The key point is that the TCP handshake is handled by the operating system's network stack. The application does not manually read each SYN and send SYN-ACK. However, the application must call **accept()** to dequeue completed connections and begin handling them at the application layer.

## 2. Two Queues Have Different Roles

On Linux, connection acceptance can be pictured using two separate queues:

- **SYN backlog (incomplete connection queue):** holds state for requests that have received SYN and are waiting to finish the handshake, typically requests in the SYN-RECEIVED state.
- **Accept queue (completed connection queue):** holds sockets that have completed the TCP handshake but have not yet been retrieved by the application via **accept()**.

~~~mermaid
flowchart TD
    S["SYN from client"] --> Q1["SYN backlog<br/>Handshaking requests"]
    Q1 -->|Send SYN-ACK, receive valid ACK| Q2["Accept queue<br/>Established connections"]
    Q2 -->|Application calls accept()| A["Connected socket returned to application"]
    A --> W["Application processes connection"]
    Q1 -->|Timed out / dropped| X["Request not completed"]
    Q2 -->|Queue full| Y["Acceptance pressure / overflow"]
~~~

Names and internal implementations can differ across operating systems. The two-queue model above describes how Linux organizes incomplete handshake requests and completed connections waiting for **accept()**. One should not apply Linux sysctl names or counting conventions verbatim to Windows, BSD, or other operating systems.

### SYN Backlog

When SYN arrives, the TCP stack must store state tracking which address and port sent the request, which sequence number was proposed, and how to handle retransmitting SYN-ACK if needed. This state consumes kernel memory and resources.

If the server receives many SYNs simultaneously, the incomplete request queue can grow rapidly. Some requests are legitimate connections with slow-responding clients; some may suffer packet loss; some may be spoofed traffic during a SYN flood attack.

If the SYN queue can no longer accept entries, the kernel may ignore or handle new requests restrictively depending on the OS and configuration. Legitimate clients may have to retransmit SYN or face timeouts. A SYN backlog that is too small leaves the server vulnerable to connection bursts.

### Accept Queue

After the handshake completes, the connection must wait for the application to call **accept()**. If the application processes new connections slowly, or the accept loop is blocked for too long, the number of completed connections waiting grows.

When the accept queue is full, the kernel cannot enqueue new connections normally. Clients may see delayed connections, retransmissions, or resets depending on the operating system and configuration. On Linux, behavior when the accept queue overflows is also influenced by **tcp_abort_on_overflow**.

A connection completing the handshake at the TCP layer does not mean the application has called **accept()** and is ready to process requests. The socket may sit in the accept queue while the client has already received the handshake reply.

## 3. What Does listen(backlog) Control?

In the socket API, **listen()** transitions a bound socket to a connection-listening state. The **backlog** parameter asks the operating system to reserve space for connections waiting to be accepted by the application.

Example:

~~~c
int backlog = 256;
if (listen(server_fd, backlog) < 0) {
    perror("listen");
}
~~~

On modern Linux, the **backlog** parameter primarily limits the number of connections that have completed the handshake but have not yet been retrieved via **accept()**. The effective value is also capped by **net.core.somaxconn**. If an application requests a backlog larger than the system allows, the kernel may enforce the system limit.

The SYN backlog is a separate mechanism for incomplete handshake requests. On Linux, it is influenced by **net.ipv4.tcp_max_syn_backlog**, alongside kernel resources and other protective mechanisms. Therefore, one should not interpret the **listen(backlog)** parameter as a single number representing the sum of handshaking connections plus connections awaiting accept.

Exact details of **backlog** and how the kernel limits queues depend on the operating system, version, and configuration. The documentation of the deployed platform is the authoritative source for specific semantics and limits.

## 4. Distinguishing Queues from Active Connections

Backlog is neither a limit on total connected sockets nor the application's worker count. At least four groups should be distinguished:

| Group | State | Primary Manager |
|---|---|---|
| Incomplete SYN requests | Handshake not completed | TCP stack/kernel |
| Completed connections waiting for accept | TCP established, application has not taken socket yet | TCP stack/kernel |
| Accepted connections | Application received socket and is processing or waiting | Application and TCP stack |
| Closed or closing connections | Freeing resources or waiting for TCP termination states | TCP stack/kernel |

A server can have thousands of active accepted connections while the accept queue is nearly empty, if the application accepts connections quickly and keeps sockets open long-term. Conversely, the accept queue can fill up even when total served connections are small, if the application stops calling **accept()** for a period.

Therefore, when investigating faults, measure incomplete handshake requests, connections awaiting accept, accepted connections, and actually busy workers separately.

## 5. What Fills Up the Queues?

### Sudden Connection Traffic Spikes

A burst of concurrent access, reconnects after an outage, or retry tasks from many clients can sharply spike SYN volume in a short period. Even if subsequent data traffic is low, the cost of creating connections and completing handshakes can still grow the queues.

### Application Accepting Too Slowly

For example, an accept loop receives a connection and then executes a synchronous database query taking several seconds before returning to accept the next connection. Meanwhile, new connections continue completing handshakes and waiting in the accept queue.

Another bug is when an application calls **accept()** only after finishing work for an earlier connection. If that work has variable processing time, the queue can fill up during traffic bursts.

### Server Resource Exhaustion

Overloaded CPU, insufficient memory, file descriptor limits, or socket allocation errors can prevent the application from dequeuing new connections fast enough. Increasing backlog may temporarily absorb bursts, but also lets more connections wait longer and consume more resources.

### SYN Flood

In a SYN flood attack, an attacker sends many SYNs without completing the handshake. If sources are spoofed or unresponsive, the server must hold request state for a period and may experience pressure on the SYN backlog.

A SYN flood primarily targets incomplete handshake state, unlike an accept queue filling up because the application cannot accept fast enough. Both phenomena can happen together during an overload event, but they must be diagnosed separately.

## 6. What Do SYN Cookies Help With and Not Help With?

**SYN cookies** are a technique to reduce the need to store state for each SYN request before the client proves it can receive SYN-ACK. Instead of storing full handshake state immediately upon receiving SYN, the server encodes part of the needed information into the sequence number value in SYN-ACK. When a valid final ACK returns, the server can verify the cookie and create the connection state.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant K as TCP stack with SYN cookies
    C->>K: SYN
    Note over K: Generate cookie in sequence number
    K-->>C: SYN-ACK containing cookie
    C->>K: Valid ACK
    Note over K: Verify cookie, create connection state
    Note over K: Connection complete, waiting for accept()
~~~

SYN cookies reduce memory pressure on the SYN queue during situations with many incomplete requests. They do not speed up application processing and do not directly solve a full accept queue. Once a valid ACK arrives, the connection still must be created and placed into the normal acceptance workflow.

Because the cookie must encode information into the sequence number, certain TCP options can be difficult to preserve fully in older implementations or modes. Modern operating systems can support certain options via extended cookie mechanisms, though support depends on the version. SYN cookies should not be treated as a substitute for load monitoring and resource configuration.

SYN cookies are one layer of defense when the SYN backlog is under pressure. They are not a filter against all types of DDoS, do not stop high traffic volume from saturating bandwidth, and do not replace firewalls, rate limiting, edge filtering, or infrastructure absorption capacity.

## 7. Observing Queues on Linux

The following tools help inspect queues and connection states. Command names, displayed fields, and counters may vary on other operating systems.

### Inspecting Listening Sockets

~~~bash
ss -lnt
~~~

On Linux, for a socket in LISTEN, the **Recv-Q** column typically shows the number of completed connections waiting for the application to accept; **Send-Q** shows the backlog limit currently enforced for that queue. If **Recv-Q** frequently approaches **Send-Q**, the application may be failing to accept fast enough or the configured backlog may be too low for bursts.

Illustrative example output:

~~~text
State  Recv-Q Send-Q Local Address:Port
LISTEN  180    256   0.0.0.0:8080
~~~

In the example, 180 connections are waiting for accept out of a maximum backlog of 256 as displayed by Linux. This is a point-in-time snapshot; observe over time to determine whether the queue is persistently full or only spiking briefly.

### Inspecting Incomplete Handshake Requests

~~~bash
ss -nt state syn-recv
~~~

This command lists TCP sockets or requests in the SYN-RECV state observable by the tool. A persistently large count may suggest pressure on the SYN backlog, slow-responding clients, packet loss, or a SYN flood. Cross-reference with actual traffic and kernel counters before concluding it is an attack.

You can filter by service port:

~~~bash
ss -nt state syn-recv sport = :8080
~~~

### Inspecting Kernel Limits and Counters

On Linux, commonly checked parameters include:

~~~bash
sysctl net.core.somaxconn
sysctl net.ipv4.tcp_max_syn_backlog
sysctl net.ipv4.tcp_syncookies
sysctl net.ipv4.tcp_abort_on_overflow
~~~

General meanings:

- **net.core.somaxconn**: system upper limit for the backlog an application passes to **listen()**.
- **net.ipv4.tcp_max_syn_backlog**: limit/configuration related to the number of incomplete connection requests held per listener.
- **net.ipv4.tcp_syncookies**: controls SYN cookie behavior as supported by the kernel.
- **net.ipv4.tcp_abort_on_overflow**: controls how the kernel reacts to certain accept queue overflow cases.

Extended TCP counters can provide further evidence:

~~~bash
nstat -az | grep -E 'TcpExt(ListenOverflows|ListenDrops|Syncookies)'
~~~

Among these, **ListenOverflows** and **ListenDrops** can help identify listening-queue pressure or drops; **SyncookiesSent**, **SyncookiesRecv**, and **SyncookiesFailed** provide information about SYN cookie activity. These are cumulative counters since boot or the corresponding reset; compare the rate of increase over a time interval rather than looking only at a single absolute value.

## 8. Reading Signs in Packet Captures

A capture on the server side or a mirror port can help distinguish errors during the handshake from errors after the connection is established.

| Symptom | Possibilities to Check |
|---|---|
| Many incoming SYNs but few SYN-ACK replies | Overloaded server, SYN backlog under pressure, firewall, or filtering policy |
| SYN-ACK sent repeatedly | Final ACK lost, client unresponsive, or path issue |
| Three-way handshake completes but application responds slowly | Connection may be waiting in accept queue or application has not processed it yet |
| Many long-lived SYN-RECV connections | Clients not completing handshakes, packet loss, or SYN flood |
| Listener Recv-Q frequently equals Send-Q | Accept queue hitting limit; inspect accept loop and application load |
| ListenOverflows/ListenDrops increasing | Acceptance pressure at listener; correlate queues with traffic spike timing |

Do not conclude the accept queue is full solely from seeing many SYN-ACKs. SYN-ACK may be retransmitted because the final ACK was lost in transit. Combine bidirectional captures, **ss**, kernel counters, and application logs.

Several useful Wireshark display filters:

~~~text
tcp.flags.syn == 1
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.ack == 1 && tcp.flags.syn == 0
tcp.analysis.retransmission
tcp.analysis.syn_retransmission
~~~

These filters help locate segments by flags and Wireshark analysis tags. Retransmission tags are inferred from the capture; if the capture point missed a segment, the analysis may not accurately reflect what both ends actually received.

## 9. Designing Applications to Accept Promptly

A high-load TCP server should separate accepting connections from long-running work. The accept loop should dequeue new sockets rapidly, set up minimal state, and hand off work to a worker pool or event loop.

Illustrative example:

~~~c
for (;;) {
    int client_fd = accept4(
        server_fd,
        NULL,
        NULL,
        SOCK_NONBLOCK | SOCK_CLOEXEC
    );

    if (client_fd >= 0) {
        if (enqueue_connection(client_fd) < 0) {
            close(client_fd);
        }
        continue;
    }

    if (errno == EINTR) {
        continue;
    }

    if (errno == EAGAIN || errno == EWOULDBLOCK) {
        break;
    }

    perror("accept4");
    break;
}
~~~

This illustrates a non-blocking accept loop, assuming **server_fd** is configured appropriately and **enqueue_connection()** is an application function. In a server using an edge-triggered event loop, you must continue calling accept until receiving **EAGAIN**/**EWOULDBLOCK**, otherwise pending connections may be missed. In a thread-per-connection or blocking-accept model, loop organization differs.

Generally helpful design practices:

- Keep processing immediately after **accept()** short; do not run long queries or synchronous external service calls inside the connection-accepting loop.
- Use a worker pool or event loop with explicit limits on concurrency.
- Monitor accepted socket count, busy worker count, internal queue length, and wait time before processing.
- Set timeouts and resource limits for idle connections or overly slow senders.
- When the internal worker queue is full, apply an appropriate rejection or connection-closing policy instead of holding sockets indefinitely.
- Use backpressure mechanisms so the application and upstream do not open connections faster than capacity allows.

Increasing worker count does not always help. If CPU, database, or backend services are already overloaded, more workers can increase resource contention and latency. Find the bottleneck before changing concurrency levels.

## 10. Controlled Backlog Tuning

On Linux, the application sets backlog in the **listen()** call, while the system enforces limits like **somaxconn**. If the accept queue frequently fills up while the application continues accepting steadily and spare resources remain, increasing backlog and corresponding system limits may be warranted.

Before increasing, verify:

1. Is the application calling **accept()** continuously?
2. Are the worker pool or internal queues already full?
3. Are CPU, memory, and file descriptor limits still sufficient?
4. Is the fullness a short burst or sustained?
5. At what exact times did ListenOverflows/ListenDrops increase?
6. Is the SYN backlog under separate pressure, or is the issue strictly in the accept queue?

A larger backlog can absorb short-term bursts, but also permits more connections to wait. If the application remains slow over a long period, users simply wait longer before timing out. Backlog does not create additional CPU, workers, memory, or throughput for the service.

Do not change **tcp_max_syn_backlog**, **somaxconn**, **tcp_syncookies**, or **tcp_abort_on_overflow** blindly. Record values before changing, adjust in a controlled manner, observe counters and run load tests, then verify connection behavior on both client and server sides.

## 11. Real-World Scenarios

### Newly Started Server Receives a Large Traffic Burst

Many clients simultaneously reconnect after service recovery. Both SYN backlog and accept queue grow briefly. If the SYN backlog hits its limit, some requests may be delayed or dropped. If the accept queue hits its limit, handshaked connections may not be dequeued by the application in time.

The investigation path is to observe SYN-RECV count, listener Recv-Q/Send-Q, and ListenOverflows/ListenDrops counters separately. Applications may need staggered client reconnects, increased accept capacity, or backlog tuning after verifying sufficient resources.

### connect() Succeeds but Service Responds Slowly

The client calls **connect()** and completes the handshake, yet the server application is busy or fails to call **accept()** fast enough. The connection may sit in the accept queue before the process receives the socket. This explains why a successful handshake does not prove the application layer is ready to process requests.

Compare the handshake timestamp in the capture against application logs for when **accept()** was called and when the first response was sent. If the gap is large, inspect the accept loop, worker pool, and internal processing queues.

### SYN Flood Increases SYN-RECV

The server records many lingering SYN-RECV requests while valid connections remain low. Inspect traffic sources and patterns, SYN cookie counters, firewalls, and edge protection systems. SYN cookies can reduce handshake state pressure, though traffic filtering and overall network capacity protection are still required.

### Accept Queue Repeatedly Hits Limit

**ss -lnt** shows **Recv-Q** frequently matching **Send-Q**; ListenOverflows increases concurrently. If SYN-RECV does not rise correspondingly, the bottleneck may be the application's accept rate or connection processing speed. Check CPU time in accept callbacks, synchronous backend service calls, worker counts, and internal queue limits before raising backlog.

## 12. Key Points to Remember

- The SYN backlog holds connection requests that have not completed the handshake; the accept queue holds completed connections not yet retrieved by the application via **accept()**.
- On Linux, **listen(backlog)** primarily caps the completed connection queue waiting for accept and is bounded by **net.core.somaxconn**.
- **net.ipv4.tcp_max_syn_backlog** relates to the incomplete SYN queue; it does not replace the **listen()** backlog.
- Backlog is neither total active connections nor the application's worker count.
- SYN cookies reduce the need to retain state for incomplete SYN requests; they do not fix a full accept queue.
- **ss**, **nstat**, sysctl, packet captures, and application logs should be used together to identify which queue is under pressure.
- Raising backlog only absorbs bursts within resource bounds; the application must still accept promptly and handle connections in a controlled manner.

When diagnosing a TCP server unable to accept new connections, determine whether requests are stuck at the SYN stage or have completed the handshake and are waiting for **accept()**. Correctly distinguishing the two queues helps choose the right remediation across the kernel, listener configuration, and application architecture.
