# `ss` and `netstat`: Ports, States, and Socket Queues

When an application cannot open a port, a client connects but receives no response, or a server has many hanging connections, the first step is to inspect the socket state directly on the host running the service. On Linux, `ss` is the modern tool for reading the socket table; `netstat` remains common on many older systems and is available on Windows with different syntax.

Both tools report which sockets are listening, what state TCP connections are in, the local and peer addresses/ports, which process owns each socket (if permissions allow), along with some queue information. They help narrow down the scope of an issue, but they do not replace packet capture: the socket table describes the state on the host at the moment of observation and does not show all packets that traversed each router or middlebox.

After this lesson, you will be able to:

- Use `ss` to list TCP listeners, TCP connections, and UDP sockets on Linux.
- Use `netstat` on Linux/Windows and understand platform differences.
- Read `Local Address`, `Peer Address`, `State`, `Recv-Q`, and `Send-Q`.
- Distinguish TCP states such as `LISTEN`, `SYN-SENT`, `ESTAB`, `CLOSE-WAIT`, and `TIME-WAIT`.
- Explain the meaning of the accept queue, receive queue, and send queue.
- Find the process holding a port and detect bind conflicts.
- Diagnose backlog pressure, slow-reading applications, improperly closed connections, and UDP endpoints.
- Combine `ss`, `netstat`, `lsof`, PowerShell, and packet capture to verify hypotheses.

## 1. What does the socket table tell you?

A socket is a communication endpoint that an application uses to send and receive data. The operating system maintains socket state and exposes information such as the local address, local port, peer, protocol, TCP state, and buffers.

A TCP socket can be:

- **Listening socket:** the server has bound and listened, waiting for new connections.
- **Connecting socket:** the client has called `connect()` and is establishing a connection.
- **Established socket:** an established TCP connection with a specific peer.
- **Closing socket:** one or both sides are terminating the connection.

A UDP socket typically binds to a local address/port and receives datagrams from multiple peers. UDP does not have TCP states such as `ESTABLISHED`; Linux usually displays an unconnected UDP socket (without an attached peer) as `UNCONN`. If an application calls `connect()` on a UDP socket, the kernel associates a default peer at the API level but still does not perform a TCP handshake.

Model example:

```text
TCP server
  0.0.0.0:8080  LISTEN
       |
       +-- 192.0.2.10:8080 <-> 198.51.100.20:53001  ESTAB
       +-- 192.0.2.10:8080 <-> 198.51.100.21:53002  ESTAB

UDP service
  0.0.0.0:50000  UNCONN
  (one socket can receive datagrams from multiple peers)
```

## 2. `ss` on Linux

`ss` belongs to the `iproute2` suite and is typically preinstalled on modern Linux distributions. It queries socket information from the kernel and is generally faster and offers richer filtering than legacy `netstat`.

### Common commands

```bash
# TCP listeners, numeric output and process info
sudo ss -ltnp

# All TCP sockets, including listeners
sudo ss -tanp

# UDP sockets
sudo ss -uanp

# Socket summary by protocol/state
ss -s

# Established TCP connections only
ss -tan state established

# TCP sockets in TIME-WAIT only
ss -tan state time-wait

# TCP sockets in CLOSE-WAIT only
ss -tan state close-wait
```

Meaning of common options:

| Option | Meaning |
|---|---|
| `-l` | Listening sockets only (for TCP) or sockets waiting for datagrams (for UDP) |
| `-a` | Display all matching sockets, including listeners and non-listening sockets |
| `-t` | TCP |
| `-u` | UDP |
| `-n` | Display addresses/ports numerically without DNS or service name resolution |
| `-p` | Display process/PID and file descriptor if permissions allow |
| `-s` | Summary statistics by socket/protocol |
| `-o` | Display TCP timer information |
| `-i` | Display extended internal TCP information |
| `-m` | Display socket memory information |
| `-4` / `-6` | IPv4 or IPv6 only |

`-p` may require root privileges or permission to inspect the corresponding process. The absence of process information does not mean a socket belongs to no process; it may simply be due to insufficient permissions or the socket belonging to another namespace.

## 3. Reading `ss` output

Illustrative example:

```text
State   Recv-Q  Send-Q  Local Address:Port  Peer Address:Port  Process
LISTEN  0       128     0.0.0.0:8080        0.0.0.0:*
ESTAB   0       0       192.0.2.10:8080    198.51.100.20:53001
```

Columns:

- **State:** the TCP state or socket state displayed by the tool.
- **Recv-Q:** data/connections waiting on the receive side, with different meanings depending on whether the socket is a listener or an established connection.
- **Send-Q:** data waiting to be sent/acknowledged, or the backlog limit for a listener.
- **Local Address:Port:** the local address and port that the socket is bound to or using.
- **Peer Address:Port:** the address and port of the remote peer; listeners usually show wildcard `*`.
- **Process:** the process name, PID, and FD if permissions permit.

### Recv-Q and Send-Q on established TCP connections

For an established TCP connection, the values are typically interpreted as follows:

- `Recv-Q`: the number of bytes received from the peer that the application has not yet read from the receive buffer.
- `Send-Q`: the number of bytes passed into TCP that have not yet been acknowledged by the peer, as reported by the tool/kernel.

If `Recv-Q` grows continuously, the application may be reading the socket slowly, blocked in other processing, or not calling `recv()` fast enough. If `Send-Q` grows and persists, the peer may be reading slowly, the network path may have issues, congestion may be occurring, or ACKs may be delayed/lost. Further inspection of RTT, retransmissions, receive window, and packet captures is needed.

### Recv-Q and Send-Q on listeners

With Linux `ss` and common `netstat` builds, a listener displays information about the queue of connections waiting for `accept()` and the configured/kernel-enforced backlog limit. In listener output, `Recv-Q` typically represents the number of connections currently in the accept queue; `Send-Q` represents the backlog limit. Exact details and formatting may vary across kernel/tool versions.

The queue of completed connections waiting for the application to call `accept()` is distinct from the SYN queue holding connections currently in the handshake. Therefore, do not infer the entire SYN backlog state from the single `Recv-Q` column alone. When suspecting a SYN flood or listen overflow, combine `nstat`, `netstat -s`, kernel counters, and packet capture.

## 4. Filtering sockets by port, address, and state

`ss` supports filter expressions for addresses and ports. Examples:

```bash
# Process listening on TCP port 8080
sudo ss -ltnp 'sport = :8080'

# TCP sockets with source or destination port 443
ss -tan '( sport = :443 or dport = :443 )'

# Connections to a specific peer address
ss -tan dst 198.51.100.20

# TCP sockets bound to a local address
ss -tan src 192.0.2.10

# IPv6 listeners
ss -ltnp -6

# UDP socket on port 50000
sudo ss -uanp 'sport = :50000'
```

`ss` filters have their own syntax; do not copy Wireshark display filters verbatim. If a complex expression fails on your version, check `man ss` or start with a simple command and narrow it down step by step.

## 5. TCP states to recognize

The socket table is useful when you know what each TCP state indicates.

| State | Meaning | What to check |
|---|---|---|
| `LISTEN` | Server is waiting for new connections | Bind address, port, backlog, owning process |
| `SYN-SENT` | Client has sent SYN and is waiting for a reply | Route, firewall, server listener, SYN/SYN-ACK in capture |
| `SYN-RECV` | Server has received SYN and is waiting for ACK to complete handshake | SYN queue, client ACK, SYN flood or packet loss |
| `ESTAB` / `ESTABLISHED` | Connection is established | Queues, RTT, retransmissions, application read/write |
| `FIN-WAIT-1` | Local side sent FIN and is waiting for ACK/FIN from peer | Whether peer receives FIN and responds |
| `FIN-WAIT-2` | Local FIN was ACKed; waiting for peer to send FIN | Whether peer still has its send direction open or peer app has not closed |
| `CLOSE-WAIT` | Local side received FIN from peer; waiting for local app to close socket | Whether the application forgot to close or is holding the connection |
| `CLOSING` | Both sides sent FIN nearly simultaneously | Closing sequence and timing |
| `LAST-ACK` | Local side sent FIN after receiving peer's FIN, waiting for final ACK | Whether ACK arrives, packet loss, or peer path |
| `TIME-WAIT` | Endpoint holds state after an active close | Connection churn, port reuse, and state lifetime |
| `CLOSED` | No active TCP connection remains | Usually does not appear as an open socket in the table |

### Persistent `CLOSE-WAIT`

`CLOSE-WAIT` means the local TCP stack has received a FIN from the peer, but the local application has not closed the socket yet. A few sockets in `CLOSE-WAIT` can be normal while the application finishes processing. If the count grows continuously and does not drop, the application may be missing cleanup or workers may be stuck.

### `TIME-WAIT` does not automatically mean an FD leak

`TIME-WAIT` normally appears after an endpoint performs an active close. The kernel retains the state for a period to handle delayed segments and the final ACK. The application's socket descriptor may already be closed; `TIME-WAIT` alone does not prove a process is still holding an FD.

## 6. Analyzing listen backlog

A TCP server calls `listen(backlog)` to ask the kernel to manage the connection queue. On Linux, the backlog is bounded by kernel limits such as `net.core.somaxconn`; the SYN queue has its own limit and mechanism. The value passed to `listen()` may be capped by the kernel.

Inspecting a listener:

```bash
sudo ss -ltnp 'sport = :8080'
```

If a listener's `Recv-Q` is frequently near `Send-Q`, the accept queue may be filling up or the application may be accepting slowly. However, combine this with kernel counters and accept rate before concluding.

Linux counters can be viewed with:

```bash
nstat -az | grep -E 'ListenOverflows|ListenDrops|Syncookies|TCPReqQFull'
netstat -s
```

Counter names may vary across kernels. Increasing `ListenOverflows`/`ListenDrops` indicates a need to investigate listen queue pressure; SYN cookie and request queue counters help inspect the SYN backlog state. Do not simply raise the backlog without checking workers and the accept loop, as an application that accepts slowly can continue to cause overload.

### Distinguishing the SYN queue and accept queue

- **SYN queue:** holds state for connections currently in the handshake, typically after the server receives SYN and sends SYN-ACK.
- **Accept queue:** holds connections that have completed the handshake and are waiting for the application to call `accept()`.

`ss` displays listener information, but not every kernel/tool presents the two queues as two separate columns. Use counters, `tcpdump`, and application metrics to determine which queue is under pressure.

## 7. UDP sockets and receive queues

UDP does not have a TCP state machine. A UDP socket bound to a port typically appears with state `UNCONN`, even though the application can send and receive datagrams normally.

```bash
sudo ss -uanp
sudo ss -uanp 'sport = :50000'
```

A single UDP socket can receive datagrams from multiple peers. `ss` shows the local socket and owning process, but it does not list individual datagrams sitting in the buffer like a list of TCP connections.

If the receiver processes slowly, the socket's receive buffer can fill up and the kernel will drop new datagrams. To investigate:

- Verify the UDP socket is bound to the right address/port.
- Check `Recv-Q`/memory information provided by the kernel/tool.
- Check UDP receive errors and buffer errors in `netstat -su` or `/proc/net/snmp` on Linux.
- Compare packet captures at the interface against the counters received by the application.
- Check `SO_RCVBUF`, socket read rate, and the application's internal queues.

There is no separate UDP connection per client unless the application builds its own session layer or uses dedicated sockets. Calling UDP `connect()` sets a default peer for the socket; it does not turn UDP into TCP.

## 8. Viewing TCP timers and extended info with `ss`

`ss -o` can display TCP-related timers; `ss -i` displays additional internal details such as RTT, retransmissions, and congestion control depending on the kernel.

```bash
# TCP timers
ss -tanpo

# Extended TCP info for established sockets
ss -ti state established

# Combined with memory information
ss -tamn
```

Displayed information may include:

- Estimated RTT and RTT variance.
- Congestion window (`cwnd`) and advertised receive window.
- Retransmission counters or retransmission state.
- Active RTO/timers.
- Congestion control algorithm.
- Socket memory and buffer allocation.

Which fields are shown depends on the kernel, permissions, and `iproute2` version. This is a snapshot at the moment the command runs; values change with traffic. Use packet captures or time-series telemetry when you need to analyze a sequence of events.

## 9. Reading socket memory with `ss -m`

`ss -m` displays socket memory accounting on Linux. Output usually takes the form `skmem:(r...,rb...,t...,tb...,f...,w...,o...,bl...,d...)`.

Common fields:

| Field | General meaning |
|---|---|
| `r` | Receive memory currently used by the socket |
| `rb` | Receive buffer limit |
| `t` | Transmit memory currently used by the socket |
| `tb` | Send buffer limit |
| `f` | Forward-allocated memory |
| `w` | Queued send memory waiting |
| `o` | Memory for socket options |
| `bl` | Backlog memory |
| `d` | Packet drops recorded by socket accounting, if the field is present |

Field names and accounting behavior can differ across kernels. Do not sum these fields as if they were all payload bytes; they are memory accounting metrics. Cross-check with `SO_RCVBUF`, `SO_SNDBUF`, kernel counters, and application metrics before concluding memory exhaustion.

## 10. `netstat` on Linux

`netstat` belongs to the `net-tools` package. Many modern Linux systems recommend `ss`, but `netstat` remains useful when working with older machines or existing operational runbooks.

```bash
# All TCP/UDP sockets, numeric
netstat -an

# TCP listeners
sudo netstat -lntp

# All TCP connections
sudo netstat -antp

# UDP endpoints
sudo netstat -anup

# Protocol statistics
netstat -s

# TCP-only or UDP-only statistics
netstat -st
netstat -su

# Routing table and interface counters
netstat -rn
netstat -i
```

Common options:

| Option | Meaning |
|---|---|
| `-a` | All sockets or endpoints |
| `-n` | Do not resolve names |
| `-t` | TCP |
| `-u` | UDP |
| `-l` | Listening sockets |
| `-p` | PID/program name if permissions allow |
| `-s` | Protocol statistics |
| `-r` | Routing table |
| `-i` | Interface statistics |

`netstat` output and options can vary by OS and build. On Linux, some process information requires root privileges. `netstat -s` reports cumulative counters; take two readings over time or compare before/after a test to tell whether a counter is increasing.

## 11. `netstat` on Windows

Windows includes a built-in `netstat` command. Common options:

```powershell
# All connections and listeners, numeric
netstat -ano

# TCP only
netstat -ano -p tcp

# UDP endpoints only
netstat -ano -p udp

# Show executable (requires appropriate privileges)
netstat -abno

# Protocol statistics
netstat -s

# Routing table
netstat -r
```

Meaning:

- `-a`: display connections and listening ports.
- `-n`: numeric addresses/ports.
- `-o`: display the PID owning the connection.
- `-b`: display the associated executable; usually requires administrative privileges and can run slowly.
- `-p tcp` or `-p udp`: filter by protocol.
- `-s`: per-protocol statistics.
- `-r`: routing table.

Example TCP output:

```text
Proto  Local Address       Foreign Address      State        PID
TCP    0.0.0.0:8080        0.0.0.0:0            LISTENING    4321
TCP    192.0.2.10:8080     198.51.100.20:53001  ESTABLISHED  4321
```

After obtaining the PID, you can look up the process:

```powershell
Get-Process -Id 4321
```

`netstat -ano` does not provide full queue/memory details like `ss -m` on Linux. Additionally use `Get-NetTCPConnection`, `Get-NetUDPEndpoint`, `Get-Process`, and Event/Performance Monitor tools when needed.

## 12. PowerShell: cleaner socket filtering

PowerShell NetTCPIP cmdlets enable structured connection queries:

```powershell
# All TCP connections
Get-NetTCPConnection

# TCP listener on port 8080
Get-NetTCPConnection -LocalPort 8080 -State Listen

# Established connections to a peer
Get-NetTCPConnection -RemoteAddress 198.51.100.20 -State Established

# UDP endpoints on port 50000
Get-NetUDPEndpoint -LocalPort 50000

# Look up process from PID
Get-Process -Id 4321
```

To view key columns:

```powershell
Get-NetTCPConnection -LocalPort 8080 |
    Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess
```

State names in Windows can differ from the abbreviated names in Linux `ss`, such as `Listen`, `Established`, `TimeWait`, or `CloseWait`. Do not compare state strings in a case-sensitive way without normalization.

## 13. Finding the process holding a port and bind conflicts

A common error is an application reporting `Address already in use` or `Only one usage of each socket address...` when binding a port. Find the process holding the port before concluding the port is blocked by a firewall.

### Linux

```bash
sudo ss -ltnp 'sport = :8080'
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN
```

If you see a PID/program, inspect the process and service manager configuration. Do not kill a process merely because it holds a port; verify whether it is a stale instance, another service, or a legitimate listener.

### Windows

```powershell
netstat -ano -p tcp | Select-String ':8080'
Get-NetTCPConnection -LocalPort 8080 -State Listen |
    Select-Object LocalAddress, LocalPort, OwningProcess
```

Then:

```powershell
Get-Process -Id <PID>
```

If the PID is `4`/System, the port may be owned by a kernel component or system service. Use appropriate tools to identify the service, and do not stop system processes arbitrarily.

## 14. Wildcard addresses and port binding

A `0.0.0.0:8080` listener typically binds across all applicable IPv4 interfaces. A `127.0.0.1:8080` listener receives loopback traffic only. A listener bound to a specific IP receives traffic only on that address.

For IPv6, `:::8080` usually represents the IPv6 wildcard. Whether an IPv6 socket also accepts IPv4-mapped connections depends on `IPV6_V6ONLY` and OS configuration.

Examples:

| Local endpoint | Common meaning |
|---|---|
| `127.0.0.1:8080` | IPv4 loopback only |
| `192.0.2.10:8080` | Specific IPv4 address on the host |
| `0.0.0.0:8080` | IPv4 wildcard |
| `[::1]:8080` | IPv6 loopback |
| `[::]:8080` or `:::8080` | IPv6 wildcard; dual-stack depends on configuration |

A socket may fail to bind if the address is not assigned on the host or if the port is occupied under reuse rules. `SO_REUSEADDR`/`SO_REUSEPORT` have different semantics across OSes; do not use them to mask a bind conflict without understanding the goal.

## 15. Diagnosing with states and queues

### Case A: Service fails to open a port

1. Check listeners with `ss -ltnp 'sport = :PORT'` or `Get-NetTCPConnection`.
2. If a listener exists, identify the PID and process.
3. Check the bind address: loopback, wildcard, or specific IP.
4. Check IPv4/IPv6 and port reuse settings.
5. Read the application's exact bind error log.

### Case B: Client cannot connect

1. Verify the server has `LISTEN` on the right IP/port/protocol.
2. Check whether the client remains stuck in `SYN-SENT`.
3. Check whether the server sees `SYN-RECV`.
4. Capture SYN/SYN-ACK/ACK on both ends to distinguish route, firewall, listener, and return-path issues.
5. Check security groups, host firewall, NAT, and load balancers.

If there is no listener, an incoming SYN to the host may receive RST or be dropped depending on the firewall/kernel. The socket table only reports local listeners; it does not prove packets from the client reached the host.

### Case C: Server has many `CLOSE-WAIT` sockets

1. Filter with `ss -tan state close-wait`.
2. Check the PID/FD and process holding the sockets.
3. Inspect the code path receiving EOF (`recv()` returning `b""`) to verify it closes the socket.
4. Check whether workers are stuck in queues, callbacks, or exception paths.
5. Track the count over time to distinguish a normal burst from a leak.

### Case D: Listener queue grows

1. Check `Recv-Q` and `Send-Q` on the listener.
2. Check whether the accept loop is blocked by request handling or job enqueuing.
3. Inspect worker count, queue depth, and processing time.
4. Check `ListenOverflows`/`ListenDrops` or corresponding counters.
5. Adjust the accept architecture/backpressure before blindly raising the backlog.

### Case E: UDP datagrams are lost

1. Confirm the UDP socket is bound to the right local address/port with `ss -uanp`.
2. Capture at the interface to confirm packets arrive at the host.
3. Check the UDP receive buffer, socket drop counters, and whether the application reads fast enough.
4. Check internal bounded queues and application drop metrics.
5. Check firewall, NAT timeouts, and rate limiting.

## 16. Socket queues are not packet captures

`ss` and `netstat` provide a snapshot of socket state. They do not fully show:

- Which packets were dropped at a router or firewall along the path.
- How many times a specific TCP segment was retransmitted.
- Application payload contents.
- Whether packets reached the NIC but were dropped before being queued to a socket.
- Flow mappings inside an external NAT/load balancer off the host.

Combining tools:

| Question | Appropriate tool |
|---|---|
| Which process holds the port? | `ss -p`, `lsof`, `netstat -ano`, PowerShell |
| What state is TCP in? | `ss -tan`, `netstat -ant`, `Get-NetTCPConnection` |
| Is the listener queue under pressure? | `ss -ltn`, kernel counters, application accept metrics |
| Did packets arrive at the interface? | `tcpdump`, Wireshark, pktmon |
| Are there retransmissions/duplicate ACKs? | Wireshark, TCP info from `ss -i`, endpoint counters |
| Are UDP packets dropped at the socket? | `netstat -su`, `/proc/net/snmp`, socket memory/counters, application metrics |
| Does the NAT/LB mapping still exist? | conntrack or load balancer/middlebox tools |

## 17. Example of reading a snapshot

Suppose `ss -tanp` returns:

```text
State       Recv-Q Send-Q Local Address:Port  Peer Address:Port
LISTEN      12     128    0.0.0.0:8080        0.0.0.0:*
ESTAB       65536  0      10.0.0.5:8080      10.0.2.8:52100
ESTAB       0      32768  10.0.0.5:8080      10.0.2.9:52101
CLOSE-WAIT  0      0      10.0.0.5:8080      10.0.2.10:52102
TIME-WAIT   0      0      10.0.0.5:8080      10.0.2.11:52103
```

Possible interpretation:

- The listener has 12 connections waiting for accept in the accept queue compared to a displayed backlog of 128; examine the trend and accept rate.
- The first connection has 65,536 bytes in the receive queue unread by the application; check workers, the event loop, and read speed.
- The second connection has 32,768 bytes in the send queue unacknowledged by the peer; check the peer, RTT, retransmissions, and congestion.
- `CLOSE-WAIT` indicates the peer has closed its send direction; the local application needs to finish processing and close the socket.
- `TIME-WAIT` can be a normal state after an active close; do not count it as an FD leak.

These numbers are illustrative only. A single snapshot is insufficient to conclude root cause; collect multiple samples over time and correlate with metrics/captures.

## 18. Namespace and container considerations

The socket table of a host and a container can differ due to network namespaces. A process inside a container sees its own namespace's socket table, whereas a command run on the host shows endpoints in another namespace or on veth/bridge interfaces.

When diagnosing:

- Run `ss` inside the right network namespace/container if possible.
- On Linux, `nsenter -t <PID> -n ss -ltnp` can query the process's network namespace if you have permissions and the tool.
- Identify port publishing/mapping from the container to the host; a listener inside a container does not necessarily appear with the same local port on the host.
- Check service mesh, sidecar proxies, and NAT rules if connections traverse multiple layers.

Do not confuse `localhost` inside a container with the host's loopback. `127.0.0.1` in each network namespace is a separate loopback.

## 19. Security when using socket diagnostics tools

Output from `ss -p`, `netstat -b`, or `lsof` can reveal process names, command lines, PIDs, internal ports, and topology. When sharing results:

- Run with elevated privileges only when necessary; do not use root/admin for routine operations.
- Redact usernames, command lines, paths, and unnecessary internal addresses.
- Do not post raw output to public channels or tickets with inappropriate audiences.
- Keep timestamps and enough context for responders to interpret the results.
- Avoid killing processes or closing sockets based on a single unverified output line.

Socket diagnostics normally do not require reading payloads. If additional packet capture is needed, apply appropriate PCAP and log protection rules.

## 20. Common misconceptions

- **"`LISTEN` means clients are already connected."** No. It only indicates the server is waiting for new connections.
- **"UDP `UNCONN` means the UDP socket is inactive."** No. This is normally the state of a UDP socket without a default peer attached.
- **"`Recv-Q` is always a packet count."** No. For established TCP, it is typically bytes unread by the application; for a listener, it relates to connections waiting for accept.
- **"Listener `Send-Q` is bytes sent."** No. For a listener, it usually represents the backlog limit; for established TCP, it relates to data unacknowledged by the peer.
- **"Many `TIME-WAIT` sockets mean the application forgot to close."** No. `TIME-WAIT` is normally retained by the kernel after the descriptor is closed.
- **"Many `CLOSE-WAIT` sockets are normal just like TIME-WAIT."** No. Persistent CLOSE-WAIT usually requires checking why the local application has not closed the socket.
- **"`ss` showing a listener means the firewall allows clients."** No. A local listener does not prove packets reach the host or responses return to the client.
- **"`netstat` and `ss` show the exact same fields on all OSes."** No. Syntax, state names, and queue details differ by platform/version.
- **"A full listener queue means the SYN queue is definitely full."** No. The accept queue and SYN queue are two separate queues.
- **"UDP has no queue because it has no connection."** No. A UDP socket has a receive buffer where datagrams can wait for the application to read.
- **"The socket table shows which packets were lost on the Internet."** No. You need captures at network points and relevant counters.
- **"Missing PID means the socket has no process."** No. It may be due to insufficient permissions or the socket belonging to a different namespace.

## 21. Lab exercises

1. **List listeners:** start a lab TCP server on port `8080`, run `ss -ltnp`, and identify the local address, port, PID, and process.
2. **Observe connections:** create a TCP client, run `ss -tan state established`, and record the two-ended tuple.
3. **Find a port conflict:** run two servers binding the same port in the lab. Use `ss` or `netstat` to find the process holding the port and read the second process's bind error.
4. **Observe TCP states:** close the client/server in different directions and observe `FIN-WAIT`, `CLOSE-WAIT`, and `TIME-WAIT` if they appear. Do not assume transient states always stay long enough to catch.
5. **Create a receive queue:** build a slow-reading TCP receiver in the lab, send controlled data, and watch `Recv-Q` grow. Stop sending before exhausting resources.
6. **Observe the listener queue:** make the accept loop slow in the lab with a small number of clients. Watch listener `Recv-Q` and kernel counters; compare with fast accepting.
7. **UDP endpoints:** bind a UDP receiver and use `ss -uanp`/`netstat -anu` to find the port. Send datagrams from two peers and explain why there is no separate TCP connection per peer.
8. **Windows comparison:** run `netstat -ano`, `Get-NetTCPConnection`, and `Get-NetUDPEndpoint`; map PIDs to processes with `Get-Process`.
9. **Correlate with capture:** generate a lab TCP handshake, use `ss` to view state and Wireshark to view SYN/SYN-ACK/ACK. Explain what different questions each tool answers.

Generate traffic only on machines or networks you control. Do not intentionally fill listen queues, socket buffers, or exhaust ports on user-facing production systems.

## 22. Mastery check

Before moving on to the next diagnostic tool, answer these yourself:

- [ ] How do `ss -ltnp`, `ss -tanp`, and `ss -uanp` differ?
- [ ] Why should `-n` be used when diagnosing ports?
- [ ] What do `Local Address` and `Peer Address` represent?
- [ ] How do Recv-Q/Send-Q meanings differ between a listener and an established socket?
- [ ] How do `LISTEN`, `SYN-SENT`, `SYN-RECV`, and `ESTAB` differ?
- [ ] Why can persistent `CLOSE-WAIT` indicate a cleanup bug?
- [ ] Why does `TIME-WAIT` not automatically prove an FD leak?
- [ ] How does the accept queue differ from the SYN queue?
- [ ] Why does a UDP socket usually show `UNCONN` even while receiving datagrams?
- [ ] How do you use `ss` or `netstat` to find the process holding a port?
- [ ] On Windows, how is a PID from `netstat -ano` mapped to a process?
- [ ] When do you need `ss -i`, `ss -o`, or `ss -m`?
- [ ] Why does the socket table not replace packet capture?
- [ ] How do you distinguish a host issue from a firewall/NAT/middlebox issue?

You have mastered this topic when you can read a socket snapshot, identify the process/port/state/queue, formulate a testable hypothesis, and choose the right next tool to verify it.

## Key glossary

| Term | Meaning |
|---|---|
| Socket table | Table of socket states exposed by the operating system for diagnostic tools |
| `ss` | Linux/iproute2 tool for inspecting sockets and extended TCP information |
| `netstat` | Tool displaying connections, listeners, routes, and protocol statistics |
| Local Address | IP address/port on the observed host |
| Peer Address | IP address/port on the remote side |
| Recv-Q | Data or connections waiting in the receive/accept queue depending on socket type |
| Send-Q | Data waiting to be sent/acknowledged or the backlog limit for listeners |
| Listen backlog | Limit/queue of completed connections waiting for the application to accept, per kernel semantics |
| SYN queue | Queue of connection state currently undergoing the TCP handshake |
| Accept queue | Queue of handshake-completed connections waiting for the application to call `accept()` |
| `CLOSE-WAIT` | Peer has sent FIN; local application has not yet closed the socket |
| `TIME-WAIT` | TCP state retained by the kernel after active close to handle delayed segments/final ACK |
| UDP endpoint | UDP socket bound to a local address/port; has no TCP connection state |
| Socket buffer | Kernel memory allocated for a socket's send/receive data |
| `ListenOverflows` | Linux counter related to listen queue overflows |
| Network namespace | Isolated network space with its own socket table and interfaces |
