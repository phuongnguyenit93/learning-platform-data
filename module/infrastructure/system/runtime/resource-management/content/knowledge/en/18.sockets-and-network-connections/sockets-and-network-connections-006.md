# File Descriptors, Ephemeral Ports, and TCP TIME_WAIT State

A TCP connection consumes multiple types of resources across different layers. Inside a process, a socket is typically represented by a file descriptor on Unix or a socket handle on Windows. In the kernel, each connection has TCP state, send/receive buffers, and protocol management structures. When a client closes a connection, the file descriptor may already be released while the kernel retains TCP state in TIME_WAIT for a period of time.

If an application creates and closes too many short-lived connections, the number of TIME_WAIT connections and ephemeral port allocation rate can spike. This can exhaust available source ports for a network destination, cause connect errors, or put pressure on NAT. In the **RUNTIME_RESOURCE_MANAGEMENT** module, socket lifecycle, file descriptors, ephemeral ports, and TCP states must be distinguished to diagnose which resource is actually constrained.

## 1. Which Resources Does a Network Connection Consume?

A TCP connection typically involves the following resources:

- **Socket handle/file descriptor:** reference inside the process to the OS-managed socket.
- **TCP control block/state:** kernel metadata tracking handshake state, sequence numbers, retransmissions, and closing.
- **Ephemeral source port:** temporary port a client normally uses as source port for outbound connections.
- **Send/receive buffers:** kernel buffers for outgoing and incoming data.
- **Network/NAT state:** routing state or address/port mappings if traversing NAT, proxy, or load balancer.
- **Application resources:** Socket objects, channels, connection pool entries, TLS sessions, and associated callbacks/tasks.

These resources have related lifecycles that do not end simultaneously. For instance, closing a socket frees the process handle while the kernel may keep TCP state in TIME_WAIT. Conversely, a socket in ESTABLISHED can still be held open long-term by an application because a connection pool or callback has not released it.

## 2. File Descriptors and Socket Handles

On Unix-like OSes, a file descriptor (FD) is a small integer indexing into the process's descriptor table. Files, pipes, sockets, event descriptors, and other resources can all be accessed via FDs.

On Windows, a socket is represented by a SOCKET handle, while files normally use HANDLE. The concepts and APIs are not identical to POSIX file descriptors, though at the application layer they are often referred to generally as handles.

A TCP connection in a process typically requires one socket descriptor/handle. On a server, the listener socket and each accepted socket are distinct sockets. A process can thus hold many socket handles simultaneously even while listening on a single port.

### Descriptor Limits

On Linux, there are per-process limits like RLIMIT_NOFILE and system-wide file table limits. Exceeding the per-process limit causes file/socket opens to fail with EMFILE. Exhausting the global file table yields ENFILE.

On Windows, limits and socket handle management differ from RLIMIT_NOFILE; monitor handle counts and socket errors using OS tooling.

Do not treat connection count as the sole FD count of a process. FDs are also used for log files, data files, pipes, event loops, libraries, metrics exporters, and many other resources. Reserve headroom for descriptors created during deploys, log rotation, or error handling.

## 3. Socket Lifecycle in Applications

A TCP client typically passes through these steps:

1. Create socket.
2. Call connect to destination address and port.
3. Exchange bidirectional data.
4. End communication or decide to reuse the connection.
5. Close socket or return connection to pool.

In Java, a socket should be managed with clear scope:

~~~java
try (Socket socket = new Socket()) {
    socket.connect(
            new InetSocketAddress(host, port),
            2_000
    );
    socket.setSoTimeout(5_000);

    try (InputStream input = socket.getInputStream();
         OutputStream output = socket.getOutputStream()) {
        output.write(requestBytes);
        output.flush();

        byte[] response = input.readNBytes(expectedLength);
        process(response);
    }
}
~~~

This snippet omits imports and protocol handling. The 2-second timeout applies to connect; the 5-second SO_TIMEOUT applies to read operations. These are two distinct limits. SO_TIMEOUT does not limit connect or write duration.

Upon exiting the try block, streams and socket are closed. In real code, streams obtained from a socket are typically managed together with the socket lifecycle; there is no need to close the socket repeatedly across multiple owners if the API contract establishes a single owner.

## 4. Closing a Socket Does Not Make TCP State Disappear Immediately

When the application calls close(), the kernel begins the TCP closing procedure. Both endpoints exchange FIN/ACK or may use RST depending on state and close method. The connection does not simply vanish from the kernel the instant close() returns.

Key states include:

- **ESTABLISHED:** connection is active.
- **FIN_WAIT_1 / FIN_WAIT_2:** endpoint initiated closing and awaits next response.
- **CLOSE_WAIT:** endpoint received FIN from peer, but local application has not closed the socket yet.
- **LAST_ACK:** local endpoint sent FIN and awaits final ACK.
- **TIME_WAIT:** endpoint holds state after completing active close per the TCP state machine.

Exact states and lifetimes depend on closing progression, retransmissions, and the OS TCP implementation.

## 5. What Is TIME_WAIT?

TIME_WAIT is a TCP state held at the endpoint that typically performed the active close—that is, the endpoint that sent FIN to initiate closing in the normal sequence. This state helps TCP:

- Allow retransmission of the final ACK if the peer resends FIN because the previous ACK was lost.
- Wait for old delayed segments still on the network to expire before the same tuple is reused in a way that could cause confusion.
- Protect the correctness of new connections that may reuse the address and port.

In the TCP model, TIME_WAIT duration is commonly described as 2MSL (twice Maximum Segment Lifetime). Actual duration is determined by the OS implementation and configuration; do not assume a single fixed value across all OSes.

TIME_WAIT is a TCP state in the kernel. It does not mean the application still holds an open socket descriptor. The process may already have closed the socket and returned the FD while the kernel continues holding TCP state.

## 6. Which Side Enters TIME_WAIT?

In the normal closing sequence, the endpoint that actively sends the first FIN typically enters TIME_WAIT after completing the FIN/ACK exchange. The endpoint receiving FIN first typically transitions through CLOSE_WAIT, then LAST_ACK once the application closes the socket.

This explains why clients often accumulate TIME_WAIT when clients actively open and close outbound connections. However, servers can also enter TIME_WAIT if the server initiates close first. In a simultaneous close, both sides can enter TIME_WAIT.

You cannot conclude solely from "client" or "server" roles. Check which endpoint performs active close in the actual protocol.

### CLOSE_WAIT Differs from TIME_WAIT

CLOSE_WAIT warrants attention when continuously rising in a server process. It indicates the peer sent FIN, yet the local application has not closed the socket. Causes can include missing close calls, unfinished callbacks, or connection pools failing to handle EOF/close properly.

TIME_WAIT normally exists after the socket is already closed at the application layer. Thus, rising TIME_WAIT does not automatically prove an FD leak; rising CLOSE_WAIT more often indicates the application has not finished closing sockets that received FIN.

## 7. What Is an Ephemeral Port?

An ephemeral port is a temporary source port assigned by the OS to a client creating an outbound connection when the application does not bind a specific local port. This port combines with the source IP address and peer information to identify the TCP connection.

A TCP connection is typically identified by the 4-tuple:

~~~text
source IP : source port
destination IP : destination port
~~~

The TCP protocol is also part of the transport identity. The same source port can appear in different connections if the full tuple differs and OS bind/reuse rules allow. Therefore, do not treat ephemeral ports as a single global pool that can be allocated only once across all destinations.

For a client repeatedly calling the same server, new connections and tuples remaining in TIME_WAIT can reduce the source ports immediately available for that same destination.

## 8. Ephemeral Port Exhaustion

Ephemeral port exhaustion occurs when the OS or NAT layer has no available source address/port combination to establish new connections as requested. The application can experience connect failures or timeouts even while the target server is healthy.

Contributing factors:

- Size of the OS ephemeral port range.
- Number of source IP addresses available to the client.
- Rate of new connection creation.
- Time connections spend in ESTABLISHED and TIME_WAIT.
- Number of distinct destination IP/ports.
- Kernel port reuse policies.
- NAT gateways, container hosts, or proxies that may maintain separate port mapping tables.
- Unclosed concurrent connections.

This is typically a churn and tuple-availability issue, not necessarily the process hitting its FD limit. A process can have a low FD count yet still fail to establish new connections because ephemeral ports or NAT mappings are exhausted.

## 9. Estimating Port Pressure from Connection Churn

A rough calculation to visualize TIME_WAIT pressure:

~~~text
potential TIME_WAIT tuples
    ~= new connections per second
       x average TIME_WAIT duration
~~~

Suppose a client creates 250 new connections per second to the same destination, and each tuple stays in TIME_WAIT for ~60 seconds on average:

~~~text
250 x 60 = 15,000 tuples
~~~

If the source port range and other constraints allow fewer concurrent tuples for that destination, the client can encounter port allocation pressure.

This is a simplified estimate, not an exact formula for every kernel. Port allocation also depends on source addresses, destination tuples, active connections, reuse policies, and NAT. Use the calculation to spot high-churn risk; verify with OS/network metrics before concluding exhaustion.

## 10. TIME_WAIT Is Not Always an Error

Some amount of TIME_WAIT is normal when an application opens and closes TCP connections. TIME_WAIT is part of TCP to protect new connections and handle delayed segments.

Investigate when accompanied by additional evidence:

- TIME_WAIT climbs rapidly and stays high.
- Connect failures, timeouts, or port allocation errors rise concurrently.
- The client opens a new connection per request even when reuse is possible.
- NAT/proxy reports port mapping exhaustion.
- Throughput drops while connection creation rate rises.
- Destination tuples concentrate on a few endpoints.

Do not set alerts based on a single generic TIME_WAIT threshold across all services. A batch job opening many connections briefly may see high TIME_WAIT with zero errors. Combine alerts with connect failure rates, connection churn, port range, and headroom.

## 11. Reusing Connections with Keep-Alive and Connection Pools

The most effective way to reduce connection churn is usually reusing connections rather than opening a new TCP connection per request.

With HTTP, keep-alive lets multiple requests reuse a connection while valid. Connection pools manage open connections and distribute them across requests. With HTTP/2, multiple streams can multiplex over one TCP connection, reducing the need to open many connections to the same endpoint.

Do not instantiate a new HTTP client or connection pool per request. Reuse clients at the service/application scope and manage lifecycle on shutdown.

Parameters to manage in a pool:

- Maximum total connections and maximum per route/host.
- Idle timeout and maximum connection lifetime.
- Connection acquisition timeout.
- Connect timeout and read/response timeout.
- Number of requests waiting for a connection.
- Policies for validating or evicting stale connections.
- Retry policy and idempotency.
- Idle connection cleanup and shutdown.

A pool that is too small makes requests wait longer; a pool that is too large puts pressure on servers, NAT, FDs, and memory. Size pools according to downstream capacity and actual concurrency.

## 12. Do Not Confuse Connection Pools with Task Limits

A connection pool bounds how many connections are kept or used concurrently, but does not automatically cap how many tasks can wait to acquire a connection. Thousands of tasks can wait on a small pool simultaneously, holding threads, request contexts, and heap.

Set a connection acquisition timeout and enforce admission/concurrency limits at the application layer when load can spike uncontrollably. Monitor:

- Active connections.
- Idle connections.
- Pending/acquiring requests.
- Acquire wait time p50/p95/p99.
- Acquire timeouts and connection creation failures.
- Connection hold duration.
- Request latency and downstream error rate.

If pending grows while active sits at maximum, the pool may be saturated. Increasing max connections makes sense only if the target database/service has sufficient capacity.

## 13. CLOSE_WAIT, FIN_WAIT, and TIME_WAIT in Diagnostics

TCP states give clues about closing progression:

| State | General Meaning | Investigation Direction |
|---|---|---|
| ESTABLISHED | Connection is active | Pool usage, request lifetime, idle keep-alive |
| CLOSE_WAIT | Peer sent FIN; local app has not closed | Leak or unreleased callback/consumer |
| FIN_WAIT_1 | Local sent FIN and awaits ACK/FIN | Peer/network response, close progress |
| FIN_WAIT_2 | Local received ACK for FIN, awaits peer FIN | Peer has not closed; check protocol/lifetime |
| LAST_ACK | Local sent FIN, awaits final ACK | Network/peer behavior |
| TIME_WAIT | TCP holds state after active close | Connection churn, ephemeral ports, and NAT |

State names reflect the perspective of the observed endpoint. Know whether you are inspecting client or server, local/remote addresses, and closing direction to interpret accurately.

Some TIME_WAIT is normal; continuously climbing CLOSE_WAIT in a process usually warrants prompt investigation because the application may not be closing sockets.

## 14. Observing on Linux

Common commands:

~~~bash
# Overview of TCP socket states
ss -s

# List TIME_WAIT sockets
ss -tan state time-wait

# Count TIME_WAIT
ss -tan state time-wait | wc -l

# Inspect CLOSE_WAIT connections
ss -tan state close-wait

# Configured ephemeral port range
cat /proc/sys/net/ipv4/ip_local_port_range

# Process descriptor limits
cat /proc/<pid>/limits

# Count open descriptors of a process
ls /proc/<pid>/fd | wc -l

# Details of process sockets/files (if lsof is available)
lsof -nP -p <pid>
~~~

ss reports TCP state in the network stack. /proc/<pid>/fd and lsof show handles/descriptors held by the process. A TIME_WAIT socket typically no longer appears as an open FD in a process that closed the socket.

When inspecting containers, run commands inside the right network namespace or inspect the corresponding host namespace. Containers may share a pod network namespace or traverse SNAT on the node; available ports on the host/NAT can differ from what is visible inside the container.

## 15. Observing on Windows

On Windows, TCP states and dynamic port ranges can be inspected with PowerShell:

~~~powershell
# Count TIME_WAIT connections
Get-NetTCPConnection -State TimeWait | Measure-Object

# List connections by state
Get-NetTCPConnection -State Established
Get-NetTCPConnection -State CloseWait

# Inspect connections belonging to a running process
Get-NetTCPConnection -OwningProcess 1234

# Inspect dynamic TCP port range
netsh int ipv4 show dynamicport tcp

# Overview of sockets and PIDs
netstat -ano
~~~

Replace the example PID with the target process. Once a socket closes, a TIME_WAIT entry may no longer be tied to the owning process as an open handle. Use process handle counts and handle monitoring tools to inspect application resources as well.

Windows and Linux differ in port ranges, management, and state retention durations. Never copy configuration values from one OS to another without checking documentation and measuring in practice.

## 16. Distinguishing FD Exhaustion, Ephemeral Port Exhaustion, and NAT Exhaustion

All three issues manifest as connect failures but have different root causes:

| Limit Type | Exhausted Resource | Indicative Signs |
|---|---|---|
| FD/handle exhaustion | Descriptors or socket handles in process/system | EMFILE, ENFILE, open handles climbing steadily |
| Ephemeral port exhaustion | Available source ports/tuples in host/network namespace | Connect errors during high churn, heavy TIME_WAIT to target |
| NAT port exhaustion | Port mappings in NAT/proxy/gateway | One node or subnet fails outbound, gateway reports exhausted mappings |

Do not conclude ephemeral port exhaustion solely from high TIME_WAIT. Inspect port range, source addresses, remote endpoints, connect errors, and NAT telemetry.

A single process can suffer all three simultaneously: socket leaks raise FDs, continuous new connections raise TIME_WAIT, and NAT gateways exhaust mappings because multiple replicas share a source IP.

## 17. Why Widening the Ephemeral Port Range Is Not the First Fix

Expanding the ephemeral port range can increase available source ports in some environments. However, it is an OS configuration change and does not fix the root cause of creating too many new connections.

Before changing it:

1. Confirm the error is genuinely port allocation exhaustion.
2. Measure connection creation rate and TIME_WAIT by destination.
3. Audit connection reuse, keep-alive, and pooling.
4. Check source IP count and NAT port mappings.
5. Verify current port range and ports statically bound by applications.
6. Assess impacts on firewalls, NAT, load balancers, and network policies.
7. Test changes in staging and monitor after rollout.

Do not shorten TIME_WAIT duration or enable kernel reuse options just to make TIME_WAIT numbers drop. Those options carry specific kernel semantics and risks; misuse can affect the safety of TCP tuple reuse. Prioritize reducing connection churn via reuse and pooling.

## 18. SO_REUSEADDR Is Not a Delete Button for TIME_WAIT

SO_REUSEADDR affects address/port bind/reuse rules per OS semantics. It is often helpful for certain server restarts or listener binds, but it does not mean all TIME_WAIT states can be bypassed and is not a universal fix for client ephemeral port exhaustion.

SO_REUSEPORT serves a different purpose on supporting OSes, usually allowing multiple sockets to bind the same address/port to distribute traffic. Do not confuse these options with reusing closed TCP connections.

In Java applications, socket options can be set via appropriate APIs such as ServerSocket or StandardSocketOptions for channels. Read the API contract and test on the target OS. Never enable options merely because TIME_WAIT counts look high.

## 19. Connection Churn, TLS, and CPU Cost

Each new TCP connection carries costs:

- TCP handshake.
- TLS handshake when using HTTPS/TLS.
- DNS resolution if uncached or expired.
- Allocating sockets, buffers, and application objects.
- Protocol-layer authentication/session setup.
- Connection tracking in firewalls/NAT.
- Close and TCP state cleanup.

Creating a new connection per request increases CPU, latency, and tuple allocations. With TLS, handshakes can also consume substantial CPU; session resumption reduces part of the cost but does not replace connection reuse.

Connection pooling reduces churn, but stale connections must be purged properly and idle connections must not be kept too long when servers/networks have short idle timeouts. Client and server should have compatible timeouts/lifetimes to avoid failures on the first request after idle.

## 20. Budgeting Sockets and Connections

A service needs a socket budget broken down by category:

- Inbound listener sockets.
- Inbound accepted connections.
- Outbound connections to databases, caches, HTTP services, and message brokers.
- Idle and active connection pools.
- DNS, telemetry, health checks, and control plane.
- Transient sockets during reconnects or retries.

A simple budgeting approach:

~~~text
process socket budget
    = inbound active
    + outbound pool maximums
    + transient/retry headroom
    + control/health connections
~~~

Total FD budget must add log files, data files, pipes, and other descriptors. Do not set total pool maximums equal to the FD limit; reserve headroom for spikes, deployments, and errors.

At the host/NAT layer, sum load across all processes/containers sharing a source IP or gateway. An individual replica may stay within limits while the aggregate across replicas exhausts NAT port mappings.

## 21. Retries Can Make Connection Churn Worse

When connect fails or a request times out, immediate retries can spawn more new connections and increase pressure. If downstream is overloaded, synchronized retries create a retry storm.

Retry design should include:

- Exponential backoff and jitter.
- Maximum retry attempts.
- Overall request deadline.
- Retrying only operations with safe or idempotent semantics.
- Circuit breakers or load shedding during prolonged dependency failures.
- Concurrency limits on reconnects.
- Metrics for retry counts and connection creation rate.

Never retry connects infinitely in a tight loop. When ports or NAT mappings are running out, fast retries worsen the situation.

## 22. Monitoring Metrics and Alerts

A socket/network resource dashboard can include:

| Metric | Type | Purpose |
|---|---|---|
| open_socket_handles | Gauge | Socket handles currently held by process |
| open_file_descriptors | Gauge | Total descriptors of process |
| tcp_established | Gauge | Count of ESTABLISHED connections |
| tcp_time_wait | Gauge | Observed TIME_WAIT entries |
| tcp_close_wait | Gauge | Connections closed by peer but not yet closed locally |
| outbound_connect_total | Counter | Outbound connection creation count |
| outbound_connect_failure_total | Counter | Connection creation failures |
| connect_duration_seconds | Histogram | Connect latency |
| connection_pool_active/idle/pending | Gauge | Pool utilization |
| connection_acquire_wait_seconds | Histogram | Time spent waiting for a connection |
| connection_reuse_total | Counter | Requests reusing connections |
| retry_total | Counter | Retry count |

Labels should have low cardinality such as service, pool name, protocol, and destination group. Avoid putting full URLs, request IDs, dynamic client IPs, or ephemeral ports into labels. Investigative details belong in controlled logs/traces.

Alerts are useful when:

- FDs/handles climb continuously and approach limits.
- CLOSE_WAIT rises and does not drop after traffic subsides.
- TIME_WAIT rises alongside connect failures or NAT exhaustion.
- Connection pool pending and acquire timeouts increase.
- Connection creation rate rises while connection reuse drops.
- Connect latency or downstream error rate spikes.
- Established connections exceed the budgeted limit.

## 23. Connection Incident Investigation Workflow

1. **Identify symptoms:** connect failures, timeouts, slow requests, FD limits, or NAT alerts.
2. **Measure FDs/handles:** check how many descriptors the process holds and its limit.
3. **Count TCP states:** ESTABLISHED, CLOSE_WAIT, FIN_WAIT, and TIME_WAIT.
4. **Identify endpoints:** group by local/remote IP and port, especially high-churn destinations.
5. **Inspect pools:** active, idle, pending, acquire wait, and reuse ratio.
6. **Inspect ephemeral range:** read OS config and compare against required tuple count.
7. **Inspect NAT/proxy:** verify port mappings and gateway errors.
8. **Correlate timeline:** connect rate, TIME_WAIT, retries, and request latency on the same timeline.
9. **Find application root cause:** unclosed sockets, per-request client creation, unpooled connections, or misconfigured timeouts.
10. **Recover safely:** reduce churn, cap retries/concurrency, and monitor port/FD headroom.

Do not simply restart the process upon seeing high TIME_WAIT. Restarting releases process FDs, yet does not immediately clear TCP states retained by the kernel or NAT. If the root cause is connection churn, the application will reproduce the problem right after startup.

## 24. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Creating a new TCP connection per request | Increases handshakes, TIME_WAIT, and port churn | Use keep-alive and connection pools |
| Creating a new HTTP client/pool per request | Loses connection reuse | Reuse clients across service lifecycle |
| Thinking TIME_WAIT is an FD leak | Investigates wrong resource | Measure FDs and TCP states separately |
| Ignoring rising CLOSE_WAIT | Local sockets may remain unclosed | Find owner and cleanup path |
| Using SO_REUSEADDR to fix any port exhaustion | Does not fix churn or NAT limits | Verify cause and use reuse/pools |
| Retrying connects continuously | Increases load and churn when downstream fails | Backoff, jitter, deadline, and retry budget |
| Pool without acquisition timeout | Tasks wait forever and hold heap/threads | Set timeout and admission control |
| Pool maximum exceeding downstream capacity | Overloads servers/databases | Size limits to dependency budgets |
| Monitoring only TIME_WAIT count | False alarms or missed real failures | Combine connect failures, port range, NAT, and churn |
| Assuming close() removes TCP state immediately | Misunderstands kernel lifecycle | Distinguish FD close from TCP state transitions |

## 25. Review Checklist

- [ ] Distinguished FDs/handles from kernel TCP states.
- [ ] Identified which sockets are inbound, outbound, and pool-managed.
- [ ] Every socket/stream/channel has a clear owner and cleanup path.
- [ ] Connect timeout, read timeout, and request deadline are configured separately.
- [ ] Understood which endpoint initiates active close and why TIME_WAIT occurs.
- [ ] TIME_WAIT is not confused with CLOSE_WAIT or FD leaks.
- [ ] Keep-alive/connection reuse is used instead of opening connections per request.
- [ ] Pools have total/per-destination limits, idle/lifetime settings, and acquisition timeouts.
- [ ] Budgeted FDs and sockets with headroom.
- [ ] Checked ephemeral port range and NAT mappings when connect failures occur.
- [ ] Retries have backoff, jitter, deadlines, and concurrency limits.
- [ ] Avoided SO_REUSEADDR or kernel tuning as default fixes.
- [ ] Metrics exist for FDs, TCP states, connect rate, failures, pool pending, and reuse.
- [ ] Tested against the actual OS, container network, and production NAT path.

File descriptors, ephemeral ports, and TIME_WAIT belong to different resource layers. Closing a socket frees the process handle, while the kernel may retain TCP state; TIME_WAIT typically appears on the active-close endpoint to protect TCP, whereas prolonged CLOSE_WAIT often signals the application has not closed sockets. To avoid port exhaustion and reduce connection overhead, manage socket lifetimes explicitly, reuse connections, bound pools, and measure FDs, TCP states, connect failures, and NAT capacity together.
