# Half-Alive Connections, Silent Network Loss, and Failure Detection

A TCP socket can remain in the **ESTABLISHED** state while the network path has failed, the remote machine has powered off, or a NAT device has purged the connection state. The application sees an open socket yet receives no response. This scenario is commonly called a **half-alive connection** or a stale connection. TCP has no way to instantly notify you that a peer has vanished if no segments are sent and no replies arrive.

When the application sends data, TCP can detect the failure through retransmissions and timeouts. When a connection is idle, TCP keepalive or application-layer heartbeats can actively probe it. Failure-detection design must balance detection speed, probe traffic overhead, tolerance for transient faults, and the risk of falsely declaring a slow peer dead.

In module NETWORK_PROTOCOL_TCP_UDP, TCP provides a reliable byte stream between two endpoints, yet connection state on one side does not prove the entire path and the process on the other side are still alive. This lesson distinguishes half-open from half-closed connections and explains silent network loss, keepalive, heartbeats, timeouts, and safe recovery.

## 1. A TCP connection can go stale while remaining ESTABLISHED

After the three-way handshake, both TCP stacks store connection state. Each side tracks sequence numbers, receive windows, timers, and peer close state. If no FIN or RST arrives, one side can continue showing the socket in the **ESTABLISHED** state.

However, this state only reflects what the local TCP stack knows. It is not a continuous check that:

- The remote machine is still powered on and the application process is still running.
- The bidirectional network path is still working.
- Routers, firewalls, NATs, proxies, or load balancers still retain connection state.
- The peer application is still reading and processing data.
- The most recent business request succeeded.

For example, a client connects to a server over Wi-Fi. Later, the laptop switches networks or a router loses power. No FIN or RST is sent back to the client. The client's socket can continue displaying ESTABLISHED until data needs to be transmitted, retransmissions fail, or a probe discovers the peer is unresponsive.

A successful `send()` call also does not prove the peer received the data. That call usually only indicates that the data was accepted into the local kernel send buffer. The data still has to traverse the network, be received by the peer's TCP stack, and possibly be read and processed by the peer application.

## 2. Distinguishing half-open and half-closed

These two terms describe different phenomena and should not be used interchangeably.

### Half-open connection

**Half-open** is a situation where connection state at the two ends is out of sync. One side still believes the connection exists, whereas the other side has lost its TCP state or restarted. For example:

1. Client and server establish a TCP connection successfully.
2. The server reboots, or its process/OS abruptly loses socket state.
3. The client receives neither FIN nor RST because the path is disrupted right as the server disappears.
4. The client still holds an ESTABLISHED socket while the server no longer has a matching socket.
5. When the client sends data, it may receive an RST, or get no ACK and retransmit until timeout, depending on network and peer state.

Half-open state can also appear after a network partition or when an intermediate device drops connection state. One side keeps the socket, while the other side or path can no longer continue the old TCP session.

### Half-closed connection

**Half-closed** is an intentional close in one direction of a full-duplex TCP connection. One application calls `shutdown(SHUT_WR)` to signal it has finished sending data. TCP transmits a FIN on that send direction, yet the application can still continue receiving data from the peer.

For example, a client sends its entire request and then half-closes its send direction. The server reads until EOF, processes the request, and sends the result back. The client keeps reading the result until the server closes the remaining send direction.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Request bytes
    C->>S: FIN (shutdown send direction)
    S-->>C: ACK
    Note over C,S: Client sends no more but can still receive
    S-->>C: Response bytes
    S-->>C: FIN
    C->>S: ACK
    Note over C,S: Both directions closed
~~~

Half-close is valid TCP behavior and useful in certain protocols. Half-open is usually an out-of-sync or stale state caused by one side losing state. A half-closed connection is not automatically an error; a half-open connection can leave an application waiting indefinitely without timeouts or probes.

## 3. Silent network loss differs from normal connection closure

When an application closes a socket normally, TCP typically exchanges FIN and ACK to close both directions. If a severe error occurs or one side aborts the connection, the peer may receive an RST.

Silent network loss (silent failure) differs because packets do not reach the peer and no error notification comes back. Examples:

- A router or link loses power.
- A firewall silently drops packets.
- A NAT expires an idle connection mapping.
- A laptop roams networks or loses signal.
- A server hangs so its TCP stack stops responding.
- One direction of the path fails, creating a unidirectional blackhole.

| Client-side observation | Possible explanation |
|---|---|
| Received FIN | Peer actively closed its send direction; usually an orderly close |
| Received RST | Peer or network device refused/aborted the connection |
| Repeated retransmissions, no ACK | Packets or ACKs cannot get through; peer may be gone or path blackholed |
| Socket remains ESTABLISHED while idle | No event has yet caused TCP to detect the lost peer/path |
| `send()` succeeds but no response arrives | Local kernel accepted data into buffer; no application-level confirmation yet |

An RST does not always mean the peer application actively refused the connection either. Firewalls or middleboxes can synthesize RSTs. Check the source address, capture location, and logs at both ends before determining the cause.

## 4. TCP cannot instantly detect a dead peer

TCP is designed to deliver data reliably over a network that can drop, delay, and reorder packets. It uses ACKs, retransmissions, RTO, and connection state to recover. Yet TCP cannot always distinguish immediately between:

- A peer that has completely powered off.
- A peer that is temporarily stalled.
- A link that is down for a few seconds.
- ACKs being dropped even though data arrived.
- A peer that is processing slowly or overloaded.

From one endpoint's perspective, receiving no reply for a period of time can have many causes. To detect failures faster, applications must pick timeouts or send active probes. Short timeouts detect quickly but risk false errors when the network is merely slow temporarily; long timeouts reduce false positives but hold resources longer.

No single timeout fits every application. Systems must choose based on latency requirements, recovery time, tolerance for transient faults, and concurrent connection counts.

## 5. TCP retransmission and RTO detect errors when data is sent

When a sender transmits data without receiving an ACK, TCP can retransmit segments. The retransmission timeout (RTO) is calculated from RTT estimates and RTT variance, along with TCP stack rules. If subsequent retransmissions still go unacknowledged, the wait interval typically grows via backoff.

This helps TCP survive transient packet loss. However, if the path becomes a blackhole, the application may wait quite a long time before the kernel reports an error. Actual duration depends on OS, configuration, connection state, pending data, and timeout limits.

Key distinctions:

- **RTO** is TCP's mechanism waiting for an ACK of transmitted data.
- **Keepalive** is a probe checking an idle connection when enabled.
- **Application heartbeat** is an application-defined message checking the peer or service.
- **Application deadline** is the time limit an application is willing to wait for an operation.

Without an application deadline, an application may keep waiting even while the kernel is still retrying retransmissions. An application-layer deadline lets the system stop waiting, cancel the operation, or reconnect according to policy.

## 6. How does TCP keepalive work?

**TCP keepalive** is a transport-layer mechanism for checking an idle TCP connection. The application enables the `SO_KEEPALIVE` option on the socket. When the connection sees no activity for the configured idle period, the TCP stack sends a keepalive probe to the peer.

If the peer still holds TCP state and the path works, it typically replies to the probe. If no reply arrives after the configured number of attempts, the TCP stack can report an error to the application and close the socket.

Keepalive characteristics:

- Operates only when the application enables `SO_KEEPALIVE` or the platform enables it via a corresponding mechanism.
- Typically starts probing only after an idle period; it is not a continuous heartbeat.
- Can detect an unresponsive peer or path when the socket has no application data traffic.
- Does not prove the application process is handling business requests normally. A TCP stack can answer probes even while the application process is hung.
- Default settings are often quite long; check your specific operating system.

### Keepalive on Linux

On Linux, common system parameters are:

~~~bash
sysctl net.ipv4.tcp_keepalive_time
sysctl net.ipv4.tcp_keepalive_intvl
sysctl net.ipv4.tcp_keepalive_probes
~~~

Meaning:

| Parameter | Meaning |
|---|---|
| `tcp_keepalive_time` | How long a connection must be idle before sending the first probe |
| `tcp_keepalive_intvl` | Interval between probes when no reply is received |
| `tcp_keepalive_probes` | Number of unacknowledged probes before declaring the connection unresponsive |

Common Linux defaults are 7,200 seconds for `tcp_keepalive_time`, 75 seconds for `tcp_keepalive_intvl`, and 9 probes. These are common defaults, not a guarantee across every kernel or distribution; inspect the actual values on the host in operation.

With those values, detection time can take over two hours from when the connection goes idle, depending on how the kernel schedules timers and handles replies. Consequently, default keepalive usually cannot satisfy requirements to detect failures within seconds.

A Linux application can enable keepalive and configure per-socket options when supported by the OS:

~~~c
int enabled = 1;
setsockopt(fd, SOL_SOCKET, SO_KEEPALIVE,
           &enabled, sizeof(enabled));

int idle_seconds = 60;
int interval_seconds = 10;
int probe_count = 3;

setsockopt(fd, IPPROTO_TCP, TCP_KEEPIDLE,
           &idle_seconds, sizeof(idle_seconds));
setsockopt(fd, IPPROTO_TCP, TCP_KEEPINTVL,
           &interval_seconds, sizeof(interval_seconds));
setsockopt(fd, IPPROTO_TCP, TCP_KEEPCNT,
           &probe_count, sizeof(probe_count));
~~~

This example is for Linux; socket option constants and semantics may differ on Windows, BSD, or other platforms. Applications must check return values from `setsockopt()` and not assume every OS supports the same option set.

## 7. Keepalive can help maintain NAT mappings, with no guarantee

NATs, firewalls, proxies, and load balancers often track state for TCP connections. Some devices purge state if a connection is inactive past an idle timeout. After the entry expires, a client socket can still show ESTABLISHED, yet subsequent packets are no longer forwarded properly.

Keepalive probes can generate enough traffic for some middleboxes to keep the mapping alive. However:

- Probes must be sent before the device purges state.
- Middleboxes might not count keepalives the way you expect.
- Timeout policies can differ by direction, connection type, and load.
- A device may proactively drop or reset connections even while keepalives are active.
- Keepalive only confirms TCP responsiveness, not that the application is processing requests.

Therefore, know your infrastructure's idle timeouts and test over the real path. Never assume enabling `SO_KEEPALIVE` is enough to keep every connection alive forever.

## 8. What does an application heartbeat check?

A **heartbeat** is a message defined by the application protocol. One side sends a small message such as PING, HEARTBEAT, or a check request; the peer replies with PONG or an application-layer ACK.

Depending on implementation, a heartbeat can verify multiple layers:

1. **TCP path:** the peer receives bytes and can reply.
2. **Application process:** the application process is running and its event loop can process heartbeats.
3. **Service readiness:** components needed to serve requests, such as databases or dependencies, are functional.
4. **Session liveness:** the user session or application state remains valid.

A heartbeat only checks what its handler actually exercises. If a handler returns PONG straight from the event loop without checking the database, a successful PONG does not prove the database is healthy. If heartbeats pass through the same saturated worker pool, missing a PONG may reflect overload rather than a dead peer.

A heartbeat protocol should specify:

- Who sends the probe and who responds.
- Send interval.
- Response deadline.
- Allowed miss count.
- How to distinguish stale replies from the current probe's reply, typically using a sequence number or nonce.
- Action on timeout: mark unhealthy, close socket, reconnect, or shift traffic.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Service
    loop Per heartbeat interval
        C->>S: PING(id=42)
        alt Service responds
            S-->>C: PONG(id=42)
            Note over C: Update last-responsive timestamp
        else No response before deadline
            Note over C: Increment miss counter
            C->>C: Evaluate timeout / reconnect policy
        end
    end
~~~

Heartbeats require timeouts and a miss threshold. Sending PING without setting a deadline does not help the application detect failures.

## 9. How do TCP keepalive and application heartbeat differ?

| Aspect | TCP keepalive | Application heartbeat |
|---|---|---|
| Operating layer | TCP stack / operating system | Application protocol |
| Payload | TCP probe, not a business request | Application-defined message |
| Enabled via | `SO_KEEPALIVE` and platform options | Application logic and configuration |
| What it checks at peer | Whether the remote TCP stack responds | Whether the application handler responds as specified |
| Detects hung app | Not reliably | Possible, if handler exercises the target components |
| Preserves NAT mapping | Possibly, depending on device and probe interval | Possibly, as it generates traffic across the path |
| Primary goal | Detect idle TCP connections that stopped responding | Detect service or session health per application logic |

The two mechanisms can be used together. Keepalive catches certain unresponsive peer/path conditions; heartbeats verify the service according to application semantics. Applications should still enforce per-request deadlines rather than relying solely on background probes.

## 10. TCP_USER_TIMEOUT limits wait time for unacknowledged data

On Linux, the `TCP_USER_TIMEOUT` option lets an application specify the maximum duration that transmitted data may remain unacknowledged, or queued data may remain unsent due to a peer advertising zero window, before TCP forcefully closes the connection and reports an error.

Unlike keepalive:

- `TCP_USER_TIMEOUT` does not send periodic probes on an idle connection.
- It bounds how long data can wait for acknowledgment or remain blocked by zero window.
- It does not alter the retransmission schedule; it caps how long the application tolerates unacknowledged data.
- It is useful when an application does not want to keep a connection open too long while data is stuck.

Linux example:

~~~c
unsigned int timeout_ms = 15000;
setsockopt(fd, IPPROTO_TCP, TCP_USER_TIMEOUT,
           &timeout_ms, sizeof(timeout_ms));
~~~

This snippet sets a 15-second limit. Check return values and documentation for your kernel. This option is not an end-to-end application request deadline; the application still needs to manage processing and response timeouts separately.

## 11. Zero Window and persist probes do not mean the peer is dead

A receiver can advertise **zero window** when its receive buffer is full. The sender pauses sending new data because the receiver has no room to accept it. TCP can use a **persist timer** and zero-window probes to check when the receiver reopens its window.

This is a flow control condition, not automatically a connection failure:

- The receiver may be busy and slow to read from the socket.
- The receiving application may have paused processing.
- The receive buffer may fill up because the sender transmits faster than the consumer drains it.
- The receiver can send a window update once the application reads more data.

If zero window persists too long, the application may need a timeout or backpressure policy. Do not assume the peer is dead solely because the sender cannot transmit more data. Distinguish zero window from missing ACKs due to a blackhole.

## 12. Designing timeouts and heartbeats

A failure-detection policy balances speed and reliability. Suppose an application sends a heartbeat every 10 seconds, waits up to 3 seconds for a reply, and flags the peer suspect after three misses. In that setup, it can take tens of seconds to conclude the peer is unresponsive, depending on when the fault occurs.

Design principles:

- Choose a heartbeat interval suited to infrastructure idle timeouts and detection requirements.
- Set clear deadlines for each probe and each request.
- Allow a small miss count to tolerate jitter and transient packet loss.
- Add jitter to probe intervals or reconnect timing so many clients do not probe/reconnect simultaneously.
- Avoid overly frequent heartbeats across millions of connections unless necessary; calculate total packet rate and CPU cost.
- Distinguish healthy, suspect, and unhealthy states rather than tearing down every connection after a single miss.
- On reconnect, use backoff and jitter to avoid creating a reconnect storm.
- For requests with side effects, retry only with idempotency or a way to determine the prior attempt's outcome.

Pseudocode example:

~~~text
missed = 0

periodically:
    id = generate_probe_id()
    send PING(id)

    if PONG with matching id arrives before deadline:
        missed = 0
        state = healthy
    if deadline expires:
        missed = missed + 1
        if missed < threshold:
            state = suspect
        if missed >= threshold:
            state = unhealthy
            close or evict socket from pool
            reconnect with backoff + jitter
~~~

This is high-level logic. A production implementation must handle late replies, overlapping probes, race conditions during socket closure, timer cancellation, and state transitions when a new connection is established.

## 13. Detecting a failure is not the same as knowing the business outcome

Suppose a client sends an order-creation command. The server processes and commits the data, but the response is lost when the network drops. The client times out and does not know whether the command succeeded.

If the client immediately resends the command without an idempotency key, the server could create a duplicate order. TCP guarantees reliable byte delivery within a connection, yet it cannot guarantee the application knows the business outcome if the connection breaks between processing and response delivery.

Applications should design:

- Request IDs or idempotency keys to identify retried operations.
- A status-lookup API by request ID when outcomes are uncertain.
- Application responses confirming the operation was processed per business semantics.
- Retry policies that distinguish safe reads from mutating writes.
- Overall deadlines covering pool wait, connect, send, processing, and response read time.

When a timeout occurs, the accurate state may be **unknown** rather than **failed**. Have a way to resolve unknown outcomes instead of assuming the server definitely did not execute the operation.

## 14. Diagnosing half-alive connections

When an application reports a socket still appears open while requests hang, inspect TCP state, packets, and application logic together.

| Symptom | Possibilities to check | Useful evidence |
|---|---|---|
| Socket ESTABLISHED, no new packets | Idle connection; no probes or requests | `ss`, last-activity timestamps in logs |
| Data sent, no ACK, repeated retransmissions | Network loss, blackhole, dead peer, or firewall drop | Dual-sided captures, RTO/retransmission counters |
| Immediate RST on send after long idle | NAT/proxy purged state or peer lost socket | Client/server captures and middlebox logs |
| FIN arrives from peer | Peer closed send direction normally | TCP flags, application state |
| Prolonged Zero Window | Receiver not draining socket or buffer full | Window field, zero-window probes, application logs |
| TCP keepalive succeeds yet requests still time out | Peer TCP stack responds, but app/dependency may be hung | Application heartbeats, dependency health checks |
| Heartbeat misses then later recovers | Jitter, overload, or overly tight timeout | RTT percentiles, CPU, queues, heartbeat history |

On Linux, these commands are often helpful:

~~~bash
ss -tin
ss -tinm
sysctl net.ipv4.tcp_keepalive_time
sysctl net.ipv4.tcp_keepalive_intvl
sysctl net.ipv4.tcp_keepalive_probes
~~~

Exact `ss` fields and `sysctl` parameters depend on kernel/iproute2 versions. Compare values over time and inspect the exact socket, peer address, port, and process.

## 15. Analyzing packet captures

Wireshark helps identify FIN, RST, retransmissions, keepalives, and zero windows. Useful display filters:

~~~text
tcp.flags.fin == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.analysis.keep_alive
tcp.analysis.zero_window
tcp.analysis.window_update
~~~

When reading a capture:

1. Identify the connection's IP/port 4-tuple and traffic direction.
2. Locate the last segment successfully ACKed before the issue appeared.
3. Check for FIN or RST flags.
4. If data was sent with no ACK, trace retransmissions and intervals between attempts.
5. If keepalive probes appear, check whether matching replies arrive.
6. If zero window appears, check whether the receiver later sends window updates.
7. Compare captures at both ends to verify whether packets leaving the sender reach the receiver.

A single-sided capture cannot always locate where packets were dropped. If the sender capture shows segments leaving yet the receiver capture does not, loss occurred along the path or at an intermediate device. If the receiver saw the segment and replied yet the sender never saw the ACK, the return path may be broken. Captures can also be affected by TSO, GSO, GRO, and OS hook placement.

## 16. Real-world scenarios

### Laptop switching from Wi-Fi to cellular

A client holds a TCP connection to an API. When switching networks, the IP address or route changes; the old NAT mapping no longer exists. Locally, the socket may still show ESTABLISHED. The next request retransmits without receiving ACKs. The application deadline expires, the client evicts the stale socket, and reconnects over the new network. Write requests require idempotency to handle cases where a prior response was lost.

### NAT purging an idle connection

An application keeps a socket open for hours without sending data. The NAT deletes the mapping after its idle timeout. The client still believes the socket is open. When sending the next request, packets fail to reach the server or get dropped. Heartbeats/keepalives at a suitable interval can help, or the connection can be closed and recreated before the idle timeout. Test real NAT policies, as not all devices handle probes identically.

### Server reboot while client holds socket

The server abruptly loses connection state. The client receives no FIN because the server stopped before sending one. When the client sends data, it may get an RST once the server is back up without the matching socket, or only see retransmission timeouts if the path is unresponsive. The client must treat the socket as unusable after the error and open a new connection.

### TCP keepalive replies while the service cannot serve requests

The server kernel is alive and answers keepalives, yet request-handling threads are deadlocked or a database dependency is hung. TCP keepalive fails to detect the business issue. An application-layer heartbeat must traverse the components being monitored, or separate health checks must verify critical dependencies.

### Receiver hitting zero window

A client sends rapidly while the server cannot read fast enough. The server advertises zero window; the client pauses new data and runs TCP persist probes. This is flow control protecting the receiver, not necessarily a network outage. The application must drain data, apply backpressure, or close the connection under a deadline if the condition persists abnormally.

## 17. Summary

- An ESTABLISHED socket only indicates the local TCP stack has not recorded a closure or error; it does not prove the peer and entire path are healthy.
- Half-open is an out-of-sync connection state between two ends; half-closed is an intentional one-way close via FIN while still able to receive in the reverse direction.
- Silent network loss can occur without FIN/RST; failures surface only when sending data, when retransmissions expire, or via probes.
- A successful `send()` usually only confirms the local kernel queued the data into its buffer, not that the peer or peer application processed it.
- TCP keepalive checks TCP-layer responsiveness after an idle period; defaults can be very long and do not prove the application is healthy.
- Application heartbeats check application-layer logic according to what the handler exercises; they need probe IDs, deadlines, and miss thresholds.
- `TCP_USER_TIMEOUT` on Linux caps how long transmitted data can remain unACKed or blocked by zero window; it is not keepalive and does not change the retransmission schedule.
- Zero Window/persist probes are flow control mechanisms and do not automatically mean the peer is dead.
- NATs, firewalls, proxies, and load balancers have their own idle timeouts; keepalive can only help keep mappings alive if devices accept the probe traffic.
- A timeout does not prove a business operation failed. Use request IDs/idempotency to resolve uncertain outcomes and retry safely.
- When diagnosing, combine `ss`, `sysctl`, dual-sided packet captures, application logs, and last-activity timestamps.

When a TCP connection appears open yet stops responding, determine whether it is half-open, a valid half-close, zero window, or a silent path failure. Choose keepalives, heartbeats, and deadlines according to the layer you need to monitor; after timeout, discard stale sockets and recover per your application's safe-retry policy.
