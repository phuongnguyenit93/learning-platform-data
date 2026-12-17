# Inspecting Sockets, Queues, and Related Processes with ss

## Learning Objectives

In the **Linux Diagnostics** chapter of the **NETWORK_TROUBLESHOOTING** module, situations arise where a service is listening on a port yet clients still time out, TCP connects yet TLS/HTTP returns nothing, or a process accumulates thousands of sockets. To isolate the cause accurately, you must know **which sockets exist, which queues are backing up, and which process actually holds each socket**.

`ss` (socket statistics) is a Linux utility that queries socket information directly from the kernel. It helps investigate **TCP, UDP, listeners, accepted connections, TCP states, Recv-Q/Send-Q, RTT, timers, memory, and process owners**, though it does not replace application logs, DNS, TLS, HTTP, or packet captures. This lesson follows **observe first, form hypotheses, correlate evidence**; never adjust network settings by guesswork.

After completing this lesson, you will be able to:

1. Correctly read `State`, `Recv-Q`, `Send-Q`, `Local Address:Port`, `Peer Address:Port`, and `Process`.
2. Distinguish **TCP LISTEN** queues from **TCP ESTAB** and UDP queues.
3. Use `ss -ltnp`, `-tanp`, `-uanp`, `-ti`, `-o`, `-m`, and `-s` with targeted filters.
4. Understand `SYN-SENT`, `SYN-RECV`, `ESTAB`, `CLOSE-WAIT`, `TIME-WAIT`, and other closing states.
5. Map sockets to PID/process/fd, systemd socket activation, and network namespaces/containers.
6. Evaluate listeners bound to loopback, IPv4/IPv6 wildcards, proxies, ports, and upstream connections.
7. Interpret TCP RTT, RTO, MSS, PMTU, congestion window, retransmissions, timers, and memory within their true limits.
8. Design bounded snapshots, correlate packet captures/logs, and deliver well-grounded conclusions.

> **Principle:** `ss` provides a **snapshot of kernel socket state within one network namespace**. Missing a socket in one snapshot does not prove a connection never occurred; `ESTAB` does not prove TLS/HTTP succeeded; a large queue alone does not identify which router dropped packets.

## 1. Where ss Fits in the Diagnostic Workflow

~~~text
DNS returns A/AAAA, client picks destination IP
                    |
                    v
Route/source IP and TCP SYN/SYN-ACK/ACK handshake
                    |
                    v
Server TCP listener (LISTEN, accept backlog)
                    |
                    v
Accepted socket (ESTAB, Recv-Q, Send-Q)
                    |
                    v
TLS handshake, HTTP/gRPC request, workers and upstreams
                    |
                    v
Response, ACK/FIN/RST, connection close
~~~

| Question | Information from `ss` | Additional Cross-Checks Needed |
| --- | --- | --- |
| Is there a TCP listener on port 8443? | `ss -ltnp` | Application/service logs, bind address, firewall |
| Which process owns the port? | `-p`, PID, FD | systemd, process/container mapping |
| Does the client have sockets waiting on handshake? | `SYN-SENT` | TCP SYN packet, route, ACL |
| Is the server under accept pressure? | LISTEN Recv-Q/Send-Q | ListenOverflows/Drops, CPU, accept loop |
| Is the application draining incoming data fast enough? | TCP ESTAB Recv-Q | Worker logs/CPU/flow control |
| Is outbound data backing up? | TCP ESTAB Send-Q, `-i` | ACK/retrans trace, receiver logs |
| Did TLS validate the certificate? | Not measured | cURL/openssl/TLS logs |
| Where did HTTP 504 originate? | Can inspect proxy→backend sockets | Request IDs, reverse proxy logs, upstream |
| Is the WAN dropping packets? | Partial hints via retrans/RTT | Two-point capture, NIC/router counters |

**Do not run every tool at once.** Start with the original symptom, UTC timestamp, client/server IP:port, and read sockets only where they help distinguish competing hypotheses.

## 2. ss Flags and Core Commands

~~~bash
# Kernel summary of TCP/UDP sockets and states.
ss -s

# TCP listeners with owner process if permitted.
sudo ss -ltnp

# UDP sockets, numeric IP:port, owner.
sudo ss -uanp

# All TCP sockets including LISTEN/TIME-WAIT.
ss -tan

# Current TCP ESTAB sockets.
ss -tn state established

# IPv4 or IPv6 only.
ss -4 -ltn
ss -6 -ltn
~~~

| Flag | Effect | Limitation |
| --- | --- | --- |
| `-t` | TCP sockets | Does not show UDP/QUIC |
| `-u` | UDP sockets | UDP `UNCONN` is not a handshake error |
| `-l` | Listening sockets | LISTEN queues differ from ESTAB queues |
| `-a` | All sockets in selected scope | Output can be huge |
| `-n` | Keep numeric IPs/ports | Prevents confusing DNS/service names |
| `-p` | Owner process/PID/FD if backend permits | Missing PID does not mean orphan socket |
| `-i` | TCP internals | Fields vary by kernel/iproute2 |
| `-o` | Timer information | One timer alone does not prove root cause |
| `-m` | Socket memory | Not the same as Recv-Q/Send-Q |
| `-e` | Extended info, possibly UID/inode | Output varies by version/permissions |
| `-s` | Summary | Does not replace application logs |
| `-H` | Suppress header | Be careful when exporting reports |
| `-4` / `-6` | Restrict address family | Does not automatically prove connectivity |

### 2.1. Targeted Filters

~~~bash
# TCP listener on local port 8443.
sudo ss -ltnp '( sport = :8443 )'

# ESTAB TCP connections with local or remote port 443.
ss -Htn state established '( dport = :443 or sport = :443 )'

# Only connections to a specific destination IP.
ss -tn 'dst 198.51.100.20'

# TCP sockets waiting for handshake completion.
ss -Htn state syn-sent
~~~

`sport` and `dport` are **source/destination ports in socket filter syntax**; whether each refers to local or peer depends on the output row and socket direction. `ss` filters are not tcpdump BPF or Wireshark display filters.

The ranges `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` in this lesson are documentation examples. During hands-on work, substitute only authorized endpoints.

### 2.2. Why Prefer -n and Narrow Filters?

`-n` prevents resolving addresses/ports into names that obscure ports or add overhead. Running `ss -tanp` on a host with hundreds of thousands of sockets produces massive output containing sensitive IPs and process details; filtering by state/port/peer first keeps analysis clean and focused.

## 3. Reading a Single Output Line

Illustrative data:

~~~text
State      Recv-Q Send-Q Local Address:Port         Peer Address:Port       Process
LISTEN     0      128    127.0.0.1:8080            0.0.0.0:*               users:(("api",pid=2345,fd=9))
LISTEN     122    128    0.0.0.0:8443              0.0.0.0:*               users:(("proxy",pid=2460,fd=6))
ESTAB      0      1536   192.0.2.10:48014         198.51.100.20:443      users:(("client",pid=3001,fd=11))
ESTAB      512    0      192.0.2.10:8443          203.0.113.55:52000     users:(("proxy",pid=2460,fd=18))
CLOSE-WAIT 0      0      192.0.2.10:8080          203.0.113.60:49000     users:(("api",pid=2345,fd=13))
~~~

- **State**: TCP/UDP socket state at the time of reading.
- **Recv-Q/Send-Q**: queue values, whose **units/meaning depend on state and protocol**.
- **Local Address:Port**: local endpoint in the inspected namespace.
- **Peer Address:Port**: remote peer when connected; listeners normally show wildcard.
- **Process**: process name, PID, and fd when `-p` and permissions allow.

Clients normally use an **ephemeral local port** like `48014` when connecting to remote `:443`. A server's accepted socket at local `:8443` has peer `:52000`. Across NAT or an L7 proxy, both ends may see different IPs/ports; correlate mappings/logs rather than pairing one client line and one proxy line as the same TCP connection.

### 3.1. TCP ESTAB Does Not Mean API Success

TCP `ESTAB` only shows the transport handshake finished. The TLS certificate might fail verification, ALPN might mismatch, the HTTP request might not have reached a worker, the DB backend might be hung, or the server might return HTTP 503. Never cite `ss` to "prove HTTPS 200."

### 3.2. Missing Process Does Not Mean an Orphan Socket

Process metadata may be hidden by permissions, an already-exited PID, kernel-managed `TIME-WAIT`, procfs restrictions, namespace mismatches, or backend limitations. `sudo ss -p` often reveals more, though not every case.

## 4. Recv-Q and Send-Q: TCP LISTEN vs. TCP ESTAB

### 4.1. ESTAB Sockets: Byte Counts

For TCP **ESTAB**, fundamentally:

- **Recv-Q**: bytes already placed in the local TCP receive buffer **that the local application has not yet read**.
- **Send-Q**: queued/unacknowledged outbound TCP data as reported by the kernel. Includes send-buffering/ACK state and can vary across TCP stack versions.

~~~text
Remote TCP DATA ----> Kernel receive queue ----> App read()/recv()
                              ^
                           Recv-Q

App send()/write() --> Kernel TCP send path ----> Peer ACK
                              ^
                           Send-Q
~~~

`Recv-Q=0` can simply mean the app drains fast, not that the server received no data. `Send-Q=0` can mean the peer ACKed or the connection is idle, not that the network has zero loss.

### 4.2. LISTEN Sockets: Connection Count and Backlog

For TCP **LISTEN** on Linux:

- **Recv-Q** is normally the **number of handshake-completed connections waiting for the application to call `accept()`**.
- **Send-Q** is normally the **effective accept backlog limit** reported by the kernel, constrained by app and kernel settings.

~~~text
State  Recv-Q  Send-Q  Local Address:Port
LISTEN 0       128     127.0.0.1:8080
LISTEN 124     128     0.0.0.0:8443
~~~

The second line shows a nearly full accept queue: worth checking **whether the app calls `accept()` fast enough**. Yet a single snapshot does not prove sustained bottlenecking; a transient connection burst may have just arrived.

**Never say `LISTEN Recv-Q=124` means 124 bytes of unread payload.** Nor does `LISTEN Send-Q=128` mean 128 bytes awaiting peer ACK.

### 4.3. SYN Backlog Is Not the Accept Backlog

~~~text
Client SYN → server half-open/SYN-RECV tracking
Client ACK → TCP handshake completes
           → established connection moves to accept queue
Application accept() → connection leaves accept queue
~~~

The SYN backlog tracks incomplete handshakes per TCP stack mechanics; the accept backlog holds completed connections waiting for `accept()`. `ss -ltn` does not directly measure the entire SYN backlog. When SYN cookies are active, counting `SYN-RECV` also fails to reflect all incoming SYNs.

### 4.4. UDP Queues Have Different Meaning

UDP has no TCP accept handshake. `UNCONN` on UDP normally indicates an active unconnected UDP endpoint; `ESTAB` on a connected UDP socket is also **not** a TCP three-way handshake. UDP `Recv-Q` reflects datagram bytes queued for the app per kernel reporting; never apply TCP LISTEN backlog rules to UDP.

## 5. TCP States: Pinpointing Stage, Avoiding Premature Blame

| State | What It Describes Locally | What It Does Not Prove |
| --- | --- | --- |
| `LISTEN` | Socket is passively listening | Remote traffic can get past firewalls |
| `SYN-SENT` | Local host is attempting TCP connect | SYN actually reached the server |
| `SYN-RECV` | Server is handling handshake phase | Application called `accept()` |
| `ESTAB` | TCP connection is established | TLS, HTTP/gRPC succeeded |
| `FIN-WAIT-1` | Local sent FIN, awaiting confirmation | Remote crashed |
| `FIN-WAIT-2` | Local FIN was ACKed, waiting for remote close | Definite socket leak |
| `CLOSE-WAIT` | Remote FIN received, local app hasn't closed | Definite application bug |
| `CLOSING` | Both sides closing nearly simultaneously | Router is dropping |
| `LAST-ACK` | Local sent FIN after remote FIN, awaiting ACK | Socket must be killed |
| `TIME-WAIT` | TCP holds state to ensure close semantics | Process still holds an fd |
| `CLOSED` | Socket closed, usually no active entry remains | Host never saw the connection |

### 5.1. Rising SYN-SENT

~~~bash
ss -Htn state syn-sent
sudo ss -Htnp state syn-sent
~~~

Many `SYN-SENT` entries to the same remote `IP:443` can stem from a missing remote listener, firewall, routing, silent server, lost SYN-ACK on the return path, wrong DNS target, or app retry storms. State alone cannot locate the dropping hop; check client SYN capture, server ingress, return ACK/route, and counters.

### 5.2. Absence of SYN-RECV in One Snapshot

`SYN-RECV` can be extremely brief or bypassed under SYN cookies/implementation details. Seeing zero `SYN-RECV` in `ss` **does not prove the server never received a SYN**. Confirm with firewall/NIC ingress counters or a timed, bounded packet capture.

### 5.3. Steadily Growing CLOSE-WAIT

If the same PID accumulates hundreds of `CLOSE-WAIT` sockets across multiple snapshots, suspect the app fails to close sockets after FIN, has cleanup/connection-pool bugs, or blocked workers. However, **a brief single `CLOSE-WAIT`** is normal. Verify with trends, FD/CPU metrics, and app/thread logs.

### 5.4. Numerous TIME-WAIT Entries

`TIME-WAIT` is a normal TCP design mechanism. High counts after bursts of short connections are not automatically an incident. Investigate ephemeral port exhaustion only when paired with connect/bind errors, source-port usage, and resource counters. **Never tweak `tcp_tw_reuse`/timers or kill sockets on speculation.**

## 6. Checking Bind Addresses and Matching Address Families

~~~bash
sudo ss -ltnp '( sport = :8443 )'
sudo ss -4 -ltnp
sudo ss -6 -ltnp
sudo ss -ulnp
~~~

| Listener Local Address | Typical Interpretation | What to Verify |
| --- | --- | --- |
| `127.0.0.1:8080` | IPv4 loopback | Requires a local proxy/forwarding to serve remote clients |
| `192.0.2.10:8443` | Specific IPv4 bind | Does this IP exist in this namespace? |
| `0.0.0.0:8443` | IPv4 wildcard | Do ACLs/firewalls allow remote traffic? |
| `[::1]:8080` | IPv6 loopback | Not a public listener |
| `[::]:8443` | IPv6 wildcard | Could be IPv6-only or dual-stack |
| `[2001:db8:10::20]:8443` | Specific IPv6 bind | IPv6 routing/source/security policy |

### 6.1. [::] Does Not Guarantee IPv4 Listening

An IPv6 wildcard socket can accept IPv4-mapped connections when `IPV6_V6ONLY` is off, or IPv6-only when enabled. Behavior depends on OS/kernel/app socket options. Never assert `[::]:8443` means both IPv4 and IPv6 are reachable. Check app bind configs and run bounded per-family TCP connect tests when authorized.

### 6.2. LISTEN Does Not Prove Remote Reachability

A port in `LISTEN` on the host can still be blocked by firewalls/security groups, mis-NATed, unrouted, bound only to loopback, sitting in a container namespace, or hitting a full accept backlog. Never drop firewalls or switch bindings to `0.0.0.0` just because you see a listener; review security design and the end-to-end path.

## 7. Correlating PID, fd, Process, and systemd Socket Activation

~~~text
LISTEN 0 128 127.0.0.1:8080 0.0.0.0:* users:(("api",pid=2345,fd=9))
~~~

- `pid=2345` is the PID in the current system/namespace view.
- `fd=9` is the file descriptor held by that process.
- `api` is the process name, not proof the request handler is healthy.
- When sockets are forked/inherited or use `SO_REUSEPORT`, multiple owners/listeners can share one port.

~~~bash
# Inspect the PID returned by ss, read-only.
ps -p 2345 -o pid,ppid,user,stat,comm

# May show additional UID/inode/socket details depending on backend.
sudo ss -ltnpe '( sport = :8080 )'
~~~

PIDs can be recycled, so entries from far-apart timestamps may not be the same process; check start time, systemd unit, or container identity.

### 7.1. Running with sudo

`ss -p` may require elevated privileges to show PIDs owned by other users. Even with `sudo`, **missing process info does not mean an orphan socket**, due to kernel-managed `TIME-WAIT`, exited processes, procfs restrictions, or namespaces.

### 7.2. systemd Socket Activation

systemd can open the listening socket first and hand the fd to the service on demand. Seeing a listener **does not prove the application worker is already running and accepting properly**.

~~~bash
# Unit names are illustrative; run when authorized with real unit names.
systemctl status my-api.socket --no-pager
systemctl status my-api.service --no-pager
~~~

Check unit history, processes, and logs. Do not restart services before confirming the fault or obtaining approval.

### 7.3. Protecting Sensitive Data

`ss -p` can expose remote IPs, internal ports, process names, PIDs, and UIDs. Apply narrow filters, store outputs in authorized locations, and avoid pasting raw logs with sensitive details outside the operations team.

## 8. Containers and Linux Network Namespaces

`ss` inspects sockets in the **network namespace where the command runs**. The host may not see listeners inside a container's isolated netns.

~~~text
Host namespace:
  0.0.0.0:443  --> Nginx/port forward
       |
       v
Container namespace:
  0.0.0.0:8080 --> Application worker
~~~

### 8.1. Read-Only Namespace Inspection

~~~bash
# Use a real PID from an authorized system.
readlink /proc/2345/ns/net
readlink /proc/1/ns/net

# Run ss inside process 2345's netns without altering config.
sudo nsenter -t 2345 -n ss -ltnp
~~~

PIDs inside containers can differ from host PIDs due to PID namespaces. `ss -p` also depends on procfs/permissions. Do not match numeric PIDs blindly across environments without verifying the mapping.

### 8.2. Published Ports vs. Real Listeners

Container port 8080 might not be published, could be blocked by NAT/NetworkPolicy, or misrouted by a proxy. An `ESTAB` socket on host `:443` does not prove container app `:8080` is `ESTAB`; an L7 proxy creates two separate TCP connections. Diagnose each hop and namespace independently.

### 8.3. Do Not Enter Namespaces Arbitrarily

`nsenter` requires privileges and switches observation context; use it only on authorized PIDs/containers. Never alter routes, iptables, namespaces, or restart containers just to "see what happens" before preserving evidence.

## 9. TCP Handshake: State Does Not Replace Capture

~~~text
Client                         Server
  | SYN ------------------------>|
  |          server SYN-RECV       |
  |<---------------------- SYN-ACK |
  | ACK ------------------------>|
  |          accept queue          |
  |                 app accept()   |
  | client/server may show ESTAB   |
~~~

On the client:

~~~bash
ss -Htn state syn-sent
ss -Htn state established
~~~

On the server:

~~~bash
sudo ss -ltnp '( sport = :8443 )'
ss -Htn state syn-recv
~~~

**Not seeing `SYN-SENT`/`SYN-RECV`** in a snapshot does not prove no SYN was sent. To pinpoint packets on the wire, take a bounded capture with matching timestamps and device counters.

### 9.1. Connection Refused Despite Server Listener

The client may target the wrong IP/port/family, the listener may bind only loopback, an RST may be generated by a middlebox, server state may have changed between checks, or NAT/proxy forwarding may be missing. Correlate timestamps, TCP RST source, and listener state at **the exact time and namespace**.

### 9.2. Timeout Despite Server in LISTEN

A server in `LISTEN` can still suffer from ACLs, return routing, firewalls, SYN/accept backlog saturation, or kernel resource pressure. Never blame the ISP or declare the server healthy solely from the `LISTEN` column.

## 10. Diagnosing Accept Backlog Pressure

Example:

~~~text
State  Recv-Q Send-Q Local Address:Port
LISTEN 122    128    0.0.0.0:8443
~~~

The accept queue is near its reported limit. To distinguish a brief burst from sustained saturation, gather snapshots and kernel counters in the **same window**.

~~~bash
# Read-only commands.
ss -ltn '( sport = :8443 )'

# Current limits/kernel settings (do not modify).
sysctl net.core.somaxconn
sysctl net.ipv4.tcp_max_syn_backlog

# TCP counters when nstat is available.
nstat -az | grep -E 'TcpExtListenOverflows|TcpExtListenDrops|TcpExtTCPSynRetrans'
~~~

**Note:** `net.core.somaxconn` caps the accept backlog; `tcp_max_syn_backlog` relates to SYN tracking, a different queue. `ListenDrops`/`ListenOverflows` are cumulative counters; take T0/T1 deltas and verify kernel version semantics to confirm increases during the incident.

### 10.1. Competing Hypotheses

- Application worker/accept loop experiencing CPU starvation, lock contention, or blocked I/O.
- File descriptor exhaustion or resource pressure.
- Legitimate connection burst or health check storm.
- Abnormal proxy/backend connection pooling.
- `SO_REUSEPORT` creating multiple independent listeners with uneven backlog distribution.
- SYN cookies, half-open tracking, or firewall policies.

**Do not bump `somaxconn` by guesswork.** A larger buffer can mask or delay the symptom without fixing a worker that fails to call `accept()`.

## 11. TCP ESTAB Recv-Q: Is the Application Reading Slowly?

~~~text
ESTAB 65536 0 192.0.2.10:8443 203.0.113.55:52000
~~~

A large `Recv-Q` on an accepted TCP socket can indicate data reached the kernel yet the app **has not drained it**. Check time trends, traffic volume, worker CPU, GC pauses, event loop, thread/connection pools, and app logs.

- `Recv-Q` spiking then dropping quickly can be a normal burst.
- `Recv-Q` climbing steadily alongside read/backpressure suggests slow app consumption.
- `Recv-Q=0` does not prove the app is fast: it may drain TCP bytes quickly and then block on a DB or HTTP worker.
- A high `Recv-Q` is not packet loss: the queued data **already arrived at the local TCP stack**.

If the TCP receive window shrinks, the sender faces backpressure; inspect ACK/window captures and sender state if authorized. Never name root cause from `Recv-Q` alone.

## 12. TCP ESTAB Send-Q: Outbound Data Backing Up

~~~text
ESTAB 0 262144 192.0.2.10:48014 198.51.100.20:443
~~~

A high `Send-Q` across multiple snapshots can result from unacknowledged bytes, send buffering, high RTT, congestion, retransmissions, a small remote receive window, tunnel/NIC bottlenecks, or rapid local app writes.

To isolate, filter to the specific connection and read:

~~~bash
# TCP metrics and internal info.
ss -tin state established '( dport = :443 )'

# Timers and process (requires privileges for PID).
sudo ss -tnpo state established '( dport = :443 )'

# Socket memory, distinct from Recv-Q/Send-Q.
ss -tnm state established '( dport = :443 )'
~~~

**A large `Send-Q` does not mean a firewall is dropping that exact number of bytes.** Correlate `ss -ti`, remote `Recv-Q`, TCP ACK/retransmission traces, and host NIC counters over the same window. If sender `Send-Q` and receiver `Recv-Q` grow together, slow receiver consumption becomes a strong hypothesis; still verify you are matching **the exact flow/tuple** rather than conflating NAT/proxy legs.

## 13. Reading ss -i: RTT, RTO, cwnd, MSS, PMTU, and Retransmissions

`ss -i` displays internal TCP socket parameters exposed by the kernel. This is valuable when TCP is `ESTAB` yet requests stall or outbound data backs up.

~~~bash
# TCP flows to port 443; fields vary by kernel.
ss -tin state established '( dport = :443 )'

# With owner info if needed and authorized.
sudo ss -tinp state established '( dport = :443 )'
~~~

**Illustrative** output, not an invariant format:

~~~text
ESTAB 0 8192 192.0.2.10:48014 198.51.100.20:443
  cubic wscale:7,7 rto:240 rtt:32.4/3.1 ato:40 mss:1448
  pmtu:1500 rcvmss:1448 advmss:1460 cwnd:20
  bytes_sent:... bytes_acked:... retrans:0/2 ...
~~~

| Field | Diagnostic Meaning | Does Not Prove by Itself |
| --- | --- | --- |
| `rtt` | Estimated RTT of this TCP flow | RTT to each router or other applications |
| `rto` | Current TCP retransmission timeout | Packets are dropped by a firewall |
| `cwnd` | Congestion window per TCP algorithm | Receive window or total link bandwidth |
| `mss` | Maximum Segment Size/segment limit per kernel | Total IP packet length |
| `pmtu` | Path MTU known to the stack for this socket | MTU of every link/hop |
| `advmss` | MSS advertised/computed by kernel | Every packet carries that exact TCP payload |
| `bytes_acked` | TCP bytes acknowledged | HTTP response is complete |
| `retrans` | TCP retransmission info per build | A router dropped exactly N packets |
| `delivery_rate` | Estimated delivery rate, if present | Maximum WAN capacity |

### 13.1. Interpreting RTT and RTO in Scope

`rtt` is the TCP stack's smoothed round-trip estimate for **this socket**; it can differ from ICMP ping, total HTTP time, and other apps' latency. `rto` incorporates variance and backoff logic, not "raw network latency."

If `cwnd` is small or `rtt` rises, examine **connection history**: did TCP just start, recover from loss, or is the app sending too little data (app-limited)? Never declare congestion from one snapshot.

### 13.2. Do Rising Retransmissions Prove WAN Packet Loss?

No. TCP retransmits due to lost ACKs or data, packet reordering, congestion, PMTU black holes, or timer/recovery behavior. Depending on version, `retrans` prints current/total counts; do not read `retrans:0/2` as "two packets dropped by a firewall." Correlate timestamps, packet captures, and counters on both ends.

### 13.3. MSS, PMTU, and IPv6

MSS is the **maximum TCP payload** fitting IP/TCP headers and PMTU. Flows traversing VPNs/overlays have smaller PMTU than physical NICs; IPv6 uses larger headers than IPv4. **An MSS below 1460 is not automatically an error.** Never adjust TCP MSS clamping, interface MTU, or ICMP filters based on one number.

## 14. Reading ss -o: TCP Timers and Their Limits

~~~bash
# Timers of established flows to port 443.
ss -ton state established '( dport = :443 )'

# TIME-WAIT timers, read-only.
ss -ton state time-wait
~~~

Conceptual example:

~~~text
ESTAB ... timer:(on,1.20sec,2)
ESTAB ... timer:(keepalive,35sec,0)
TIME-WAIT ... timer:(timewait,42sec,0)
~~~

Common timer labels:

- `on`: relates to retransmission/early-retransmission/tail-loss-probe mechanisms depending on kernel and TCP state; does not prove a specific packet is being dropped.
- `keepalive`: relates to TCP keepalive if enabled.
- `timewait`: timer governing the `TIME-WAIT` state.
- Other timers such as `persist` may appear depending on state and version.

**Do not infer** "`timer` has 1.2 seconds left so the app will time out in exactly 1.2 seconds." HTTP/gRPC, TLS, reverse proxy, and TCP timeouts are independent clocks; check application deadlines.

## 15. Reading ss -m: Socket Memory Differs from Recv-Q and Send-Q

~~~bash
# Kernel socket memory for matching TCP flows.
ss -tnm state established '( dport = :443 )'
~~~

Example format:

~~~text
skmem:(r0,rb131072,t0,tb2626560,f4096,w0,o0,bl0,d0)
~~~

Labels generally relate to receive allocated memory, receive buffer limit, transmit allocated memory/limit, forward allocations, write queue, opt/backlog memory, and socket drops. **Verify exact names and semantics for your kernel/iproute2 version.** Never assume all counters represent queued TCP payload bytes.

### 15.1. Why skmem:rb Is Not Recv-Q

`rb` represents receive buffer limit or memory accounting, whereas **TCP ESTAB Recv-Q** reflects unread payload bytes queued for the app per kernel tracking. A socket with `rb=131072` does not mean `Recv-Q=131072`.

### 15.2. Process Memory Exceeds Socket Memory

TLS structures, heap, HTTP parsers, application queues, and caches do not live inside `skmem`. When a process hits OOM or worker stalls, inspect process/container memory metrics and logs; `ss -m` does not show the full memory footprint.

## 16. UDP and Unix Domain Sockets: Pick the Right Protocol

### 16.1. UDP Sockets

~~~bash
# UDP sockets, numeric IP:port, PID if authorized.
sudo ss -uanp

# UDP listeners as represented by tool/kernel.
sudo ss -ulnp

# Local UDP port 53.
sudo ss -uanp '( sport = :53 )'
~~~

UDP has no SYN/SYN-ACK/ACK. State `UNCONN` is normal for a UDP socket not connected to a single remote peer; even a connected UDP socket does not prove the peer received datagrams.

- Large UDP `Recv-Q` can reflect slow datagram reads, bursts, or CPU scheduling.
- UDP `Send-Q`/queue memory must be read per kernel reporting; do not apply TCP established rules mechanically.
- A listening DNS UDP/53 socket whose queries time out requires checking DNS query IDs/RCODEs, captures, ACLs, EDNS/fragmentation, and resolver logs.
- QUIC/HTTP3 uses UDP/443; `ss -tn` does not display QUIC state, ACKs, or packet loss inside the QUIC stack.

### 16.2. Unix Domain Sockets

A reverse proxy may talk to a backend via a path like `/run/my-api.sock` rather than TCP/8080.

~~~bash
# Unix domain sockets; output depends on permissions/backend.
sudo ss -xlnp
sudo ss -xap
~~~

Unix sockets have different queue/state semantics from TCP and have no TCP RTT/MSS/PMTU. If Nginx logs `permission denied` or `connection refused` on an upstream Unix socket, seeing no TCP/8080 in `ss -ltnp` may be completely expected: inspect the Unix socket path, owner, and permissions.

## 17. Take Multiple Short Snapshots Instead of Trusting One Moment

Socket states and queues change rapidly. One `Recv-Q=0` snapshot can miss a spike; conversely, a brief burst during measurement can make things look worse than steady state.

~~~bash
# Just three snapshots, one second apart; generates no new traffic.
for i in 1 2 3; do
  date -u '+UTC %Y-%m-%dT%H:%M:%SZ'
  ss -ltn '( sport = :8443 )'
  ss -Htn state established '( sport = :8443 )'
  sleep 1
done
~~~

**Avoid very high-frequency polling** or continuously dumping `ss -tanp` with hundreds of thousands of lines on production. Broad/frequent socket table reads add overhead and expose sensitive info.

### 17.1. Burst in the Accept Queue Example

~~~text
T0  LISTEN  Recv-Q=1    Send-Q=128
T1  LISTEN  Recv-Q=118  Send-Q=128
T2  LISTEN  Recv-Q=126  Send-Q=128
T3  LISTEN  Recv-Q=2    Send-Q=128
~~~

Evidence supports **a burst of connections awaiting `accept()`** that then drained. To prove it caused errors, correlate client failures, `ListenDrops`/`Overflows` deltas, and worker accept timings.

### 17.2. Steadily Growing ESTAB Recv-Q Example

~~~text
Flow local :8443 <-> remote :49100
T0  ESTAB Recv-Q=0       Send-Q=0
T1  ESTAB Recv-Q=32768   Send-Q=0
T2  ESTAB Recv-Q=65536   Send-Q=0
T3  ESTAB Recv-Q=131072  Send-Q=0
~~~

This supports the hypothesis that **the local app drains slower than data arrives**; it does not yet prove why: blocked worker, intentional backpressure, CPU/GC, socket read loop, or handling a prior request.

### 17.3. Tracking the Same Socket Across Samples

With thousands of connections, two rows on local port `:8443` can be different accepted sockets. Match by **local/peer IP:port, protocol, namespace, PID/inode if available, and UTC timestamp**. If a client or NAT later reuses a port, use application request/connection IDs from logs to separate sessions.

## 18. Symptom-Driven Diagnostic Workflow

### Step 1 — Record the Original Symptom

For example: `Connection refused`, `Operation timed out`, `TLS handshake timeout`, HTTP 502/504, or gRPC `DEADLINE_EXCEEDED`. Record UTC timestamp, client/server, chosen DNS IP, source/destination ports, proxy path, and affected users.

### Step 2 — Verify Exact Namespace, Route, and Family

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'

# Route/source in current namespace.
ip route get 198.51.100.20
ip -6 route get 2001:db8:20::10
~~~

If the service runs inside a container/VRF/VPN, host-namespace commands may not reflect the failing process's route. Do not modify routes.

### Step 3 — Check Listener and Owner

~~~bash
sudo ss -ltnp '( sport = :8443 )'
sudo ss -ulnp '( sport = :53 )'
~~~

If the listener is missing, check **bind IP, port, family, stopped process, systemd activation, and namespace**. If present, do not assume remote clients can reach it.

### Step 4 — Read Failing Connection States

~~~bash
# On client.
ss -Htn state syn-sent
ss -tn state established '( dport = :443 )'

# On server.
ss -tn state established '( sport = :8443 )'
~~~

Confirm the exact flow using remote IP:port and namespace; avoid conflating `client→proxy` with `proxy→backend` as a single connection.

### Step 5 — Inspect Queues, TCP Info, and Timers

If `ESTAB` exists yet stalls, inspect `Recv-Q`/`Send-Q` and `ss -ti/-o/-m` for that socket. Form at least two competing hypotheses—such as **slow remote app read** vs. **TCP loss/congestion**—and pick discriminating evidence.

### Step 6 — Cross-Check Logs and Process Metrics

Examine worker/accept loops, threads, CPU, FDs, connection pools, reverse proxy request IDs, and TLS/HTTP statuses. An `ESTAB` socket is transport only; application processing lives elsewhere.

### Step 7 — Capture on the Wire If Evidence Is Needed

To confirm whether SYN/SYN-ACK/ACK/FIN/RST actually traverse the interface, take a short, filtered, authorized capture and check collector dropped packets. Compare client/server timestamps, NAT/return routes, and firewall counters.

### Step 8 — Scoped Conclusion

Do not tune `somaxconn`, SYN backlog, socket buffers, `TIME-WAIT` options, firewalls, or restart processes from a single `ss` line. If a change is required, ensure an owner, baseline, canary, monitoring, and rollback plan.

## 19. Reasoning Pitfalls to Avoid

| Incorrect Claim | Accurate Explanation |
| --- | --- |
| "LISTEN means all clients can connect" | Still depends on bind IP, namespace, ACL, firewall, route, backlog |
| "ESTAB means the API returned HTTP 200" | TCP state does not prove TLS/HTTP |
| "LISTEN Recv-Q is unread bytes" | Normally the count of connections waiting for `accept()` |
| "LISTEN Send-Q is TCP bytes awaiting ACK" | Normally the accept backlog limit |
| "No SYN-RECV means no SYN arrived" | State can be brief/SYN cookies/different capture point |
| "Any CLOSE-WAIT is a connection leak" | Requires an upward trend and process logs |
| "Lots of TIME-WAIT must be disabled via sysctl" | Valid TCP state; prove user impact/port exhaustion first |
| "Large Send-Q means router drops" | Could be receiver window, congestion, RTT, send buffers |
| "Recv-Q=0 means the app is fast" | App may read quickly then block on DB |
| "Missing PID means an orphan socket" | Permissions/procfs/namespace/TIME-WAIT |
| "Host ss sees every container socket" | Network namespaces isolate socket tables |
| "UDP UNCONN means handshake failed" | UDP has no TCP handshake |
| "`ss -m:rb` is Recv-Q" | Buffer limit/memory accounting differs from queue |
| "High RTT pinpoints which router is broken" | TCP RTT measures the whole flow, not per-hop |
| "`ss -K` is a status command" | `ss -K` can **close/kill sockets**; never use for observation |
| "Tweaking sysctl first is faster" | Destroys baseline and impacts multiple services |

**Critical warning:** `ss -K` can terminate active connections; **never run it in diagnostic exercises**. Likewise, never kill/restart processes or change routes/firewalls/TCP tuning just to see if errors "temporarily vanish."

## 20. Twelve Diagnostic Scenarios with Solutions

### Scenario A — Listener Bound Only to Loopback

~~~text
Server ss -ltnp:
LISTEN 0 128 127.0.0.1:8080 0.0.0.0:* users:(("api",pid=2345,fd=7))

Local health check to 127.0.0.1:8080 -> HTTP 200
Remote client to 192.0.2.10:8080 -> refused/timeout
~~~

**Interpretation:** The socket is bound solely to loopback; remote hosts cannot hit that listener directly via the external NIC. Check the reverse proxy/port forwarding design before proposing binding `0.0.0.0`. Never open ports unilaterally if doing so violates security boundaries.

### Scenario B — IPv6 Wildcard Yet IPv4 Fails

Server `ss -6 -ltn` shows `[::]:8443`. IPv6 clients connect, IPv4 clients get refused.

**Interpretation:** `IPV6_V6ONLY` may be enabled, no IPv4 socket exists, or ACL/NAT/bind configs differ. Check socket settings and run an authorized IPv4-specific check; never assume `[::]` covers every family.

### Scenario C — Accept Queue Nearly Full

~~~text
T0: LISTEN Recv-Q=6   Send-Q=128  0.0.0.0:8443
T1: LISTEN Recv-Q=124 Send-Q=128  0.0.0.0:8443
T2: LISTEN Recv-Q=127 Send-Q=128  0.0.0.0:8443
~~~

**Interpretation:** Consistent with accept backlog pressure; verify `ListenOverflows`/`ListenDrops` deltas, worker/accept-loop CPU, FDs, and wait times. Do not raise `somaxconn` before finding why the app is not accepting.

### Scenario D — SYN-SENT Rising Despite Server LISTEN

Client shows many `SYN-SENT` entries to `server:443`. Server shows the listener, yet no matching `ESTAB` across snapshots.

**Interpretation:** Trace all four stages: client SYN egress → server SYN ingress → server SYN-ACK egress → client SYN-ACK ingress, plus return routes and firewalls. Listening alone does not prove SYN/ACK traverse the path.

### Scenario E — Recv-Q Climbing on API Server

Accepted socket `:8443` has `Recv-Q` growing 0 → 64 KiB → 128 KiB; process CPU is high.

**Interpretation:** App may be draining TCP bytes slowly, event loop blocked, or under backpressure. Check logs/thread dumps/CPU and time patterns; high `Recv-Q` does not prove on-wire loss.

### Scenario F — Send-Q Rising with Retransmissions

Client `Send-Q` stays ~500 KiB across three snapshots; `ss -ti` shows rising RTT and TCP retransmissions.

**Interpretation:** Suspect network congestion/loss, PMTU, remote window, or CPU/tunnel bottleneck. Correlate ACK/retrans captures on that exact flow with receiver logs; never blame a single hop from `ss` alone.

### Scenario G — CLOSE-WAIT Growing Continuously

The same proxy PID grows from 20 to 200 to 1,000 `CLOSE-WAIT` sockets while FD usage climbs.

**Interpretation:** Fits the hypothesis that the local app fails to close sockets after peer FIN—possible cleanup leak or blocked threads. Inspect application code paths/logs; never use `ss -K` in production to "clean up."

### Scenario H — Many TIME-WAIT Sockets Without Errors

Host holds 15,000 `TIME-WAIT` entries after a batch of short HTTP calls; connect latency, error rate, FDs, and CPU stay normal.

**Interpretation:** Insufficient grounds to call an incident. `TIME-WAIT` is normal TCP state; investigate impact only when paired with bind/connect errors, port-range exhaustion, or abnormal traffic patterns.

### Scenario I — DNS UDP Listener Exists, Yet Queries Time Out

Server `ss -uanp` shows UDP `UNCONN` on `:53`, yet client DNS times out.

**Interpretation:** A UDP socket does not guarantee requests arrive, get processed, or replies return. Check DNS logs/RCODEs, query IDs, firewalls, captures, EDNS/fragmentation, and resolver behavior.

### Scenario J — Host Does Not See Container Listener

Host `ss -ltnp` shows no `:8080`, yet container logs state it listens on `0.0.0.0:8080`.

**Interpretation:** Network namespaces isolate socket tables. Inspect inside the right netns when authorized, then verify published ports, proxy/NAT, and NetworkPolicy.

### Scenario K — TCP ESTAB, Yet TLS Fails

Client/server show `ESTAB` on TCP/443; `curl` reports certificate verify failure or TLS alert.

**Interpretation:** TCP is established; inspect SNI, certificate SAN/chain/trust store, mTLS, TLS versions, ALPN, and server logs. Do not tune TCP backlog or MTU for a certificate mismatch.

### Scenario L — Proxy Has Two Independent Sockets

`Client→Nginx` is `ESTAB` on `:443`, while `Nginx→backend :8080` sits in `SYN-SENT` or high `Send-Q`; client gets HTTP 504.

**Interpretation:** Distinguish the two **TCP connections**, matching request IDs, upstream `address:port`, and logs. `Client→proxy ESTAB` does not mean the backend connection is healthy.

## 21. ss Investigation Report Template

~~~text
Incident ID / recorder:
Verbatim error, application URL/RPC, UTC timestamp:
Client/server, IP:port, TCP/UDP/Unix socket:
Observation node and network namespace/container/VRF:
Linux/kernel, iproute2/ss version if needed:
DNS A/AAAA, actual source/destination, IPv4/IPv6:
Route/interface/VPN/NAT/proxy mapping:
ss command, state, filter, T0/T1/T2 timestamps:
Listener bind/state, Recv-Q/Send-Q:
ESTAB socket local/peer tuple, Recv-Q/Send-Q:
PID/fd/process/UID and systemd socket activation:
TCP -i: RTT/RTO/cwnd/MSS/PMTU/retrans:
TCP -o timers, -m socket memory if relevant:
TCP ListenOverflows/ListenDrops deltas:
Process CPU/thread/FD/worker/connection pool:
TLS/HTTP/gRPC logs and request/trace IDs:
Packet capture point/filter/time/capture drops:
Corresponding remote process/socket observations:
Observed facts E1/E2/E3:
Competing hypotheses H1/H2:
Evidence supporting/refuting each hypothesis:
Safe next read-only measurement:
If changing config: owner, baseline, canary, rollback:
Scoped conclusion and what remains unproven:
~~~

### 21.1. Properly Scoped Sample Conclusion

> From 02:10:00 to 02:10:15 UTC, Linux backend S in the service's namespace had a TCP listener `0.0.0.0:8443` owned by PID 2345. Three `ss -ltnp` samples showed `LISTEN Recv-Q` climbing from 9 to 124/128. `ListenOverflows` rose during the same window, and application logs recorded blocked accept workers. These facts **support accept backlog pressure on S**, though they do not yet prove why workers blocked or which packets dropped. Next steps are inspecting thread/CPU logs and ingress SYN/ACK; no speculative changes were made to `somaxconn` or firewalls.

A strong conclusion separates **what the kernel reported at measurement time** from **the root cause still requiring verification**.

## 22. Self-Assessment Exercises with Answers

### Exercise 1 — LISTEN Recv-Q

Does `LISTEN Recv-Q=40 Send-Q=128` mean 40 payload bytes are unread by the app?

**Answer:** No. For TCP `LISTEN`, `Recv-Q` is normally **40 handshake-completed connections waiting for `accept()`**, and `Send-Q` is the reported backlog limit.

### Exercise 2 — ESTAB Recv-Q

What does TCP `ESTAB Recv-Q=65536` on a server suggest?

**Answer:** The kernel received bytes that the local app has not yet read. Check trends and app logs; it does not prove packet loss.

### Exercise 3 — ESTAB Send-Q

Does a large `ESTAB Send-Q` prove an outbound firewall is dropping packets?

**Answer:** No. It could be ACK/RTT/congestion/remote window/send rate or buffer behavior; check `ss -ti`, receiver, and captures.

### Exercise 4 — ESTAB and HTTP

TCP is `ESTAB`, yet HTTP returns 503. Can you claim `ss` shows the service is healthy?

**Answer:** No. `ESTAB` is transport only; HTTP 503 requires proxy/backend/application logs.

### Exercise 5 — Missing SYN-SENT in Snapshot

The client times out, yet `ss state syn-sent` returns zero rows. Does that prove the client never sent a SYN?

**Answer:** No. The state may have transitioned too quickly; check matching timestamps/packet traces.

### Exercise 6 — Growing CLOSE-WAIT

The same PID jumps from 20 to 800 `CLOSE-WAIT` sockets in minutes. Direction of investigation?

**Answer:** The app is not closing sockets after remote FIN—likely a cleanup leak or blocked worker; check FD/thread logs and trends.

### Exercise 7 — Many TIME-WAIT Entries

10,000 `TIME-WAIT` sockets, zero connect errors. Should you disable `TIME-WAIT`?

**Answer:** No. That is valid TCP behavior; prove user impact or port exhaustion before tuning.

### Exercise 8 — Loopback Listener

Does `127.0.0.1:8080` directly serve clients on another machine via the NIC IP?

**Answer:** Not directly through that loopback listener. A reverse proxy/forwarder may exist; check architecture before changing bind addresses.

### Exercise 9 — IPv6 Wildcard

Does `[::]:8443` prove IPv4 is reachable?

**Answer:** No. Verify `IPV6_V6ONLY`, IPv4 sockets, and network/firewall policies.

### Exercise 10 — Missing PID in TIME-WAIT

Does a `TIME-WAIT` socket with no process field mean a process leak?

**Answer:** No. Kernel maintains `TIME-WAIT` after close; process mapping is not required.

### Exercise 11 — Container Socket

Host `ss` does not show TCP `:8080`, yet the container has a listener. Why?

**Answer:** Different network namespaces. Run `ss` inside the right netns and check host port publishing/NAT/proxy.

### Exercise 12 — UDP UNCONN

UDP `:53` shows `UNCONN`; does that mean TCP handshake failed so DNS is down?

**Answer:** No. UDP has no TCP handshake; `UNCONN` is a normal UDP listener state.

### Exercise 13 — Nearly Full Backlog

`LISTEN Recv-Q=126 Send-Q=128` persists. What cross-checks do you need?

**Answer:** `ListenOverflows`/`Drops` deltas, worker/accept-loop CPU, FDs, connection rate, and ingress packet traces if needed.

### Exercise 14 — RTT in ss -i

Does `rtt=30ms` prove every intermediate router has latency under 30 ms?

**Answer:** No. `rtt` is an end-to-end estimate for that TCP flow, not broken down per hop.

### Exercise 15 — skmem rb

Is `skmem:rb131072` definitely 131,072 bytes of unread app data?

**Answer:** No. That reflects kernel receive buffer limit/accounting, distinct from TCP `Recv-Q`.

### Exercise 16 — Two Flows Through a Proxy

`Client→proxy` is `ESTAB`, `proxy→backend` is `SYN-SENT`. Can you conclude the backend is `ESTAB`?

**Answer:** No. Two independent sockets; check upstream/backend listeners, routes, firewalls, and proxy logs.

## 23. Checklist Before Concluding from ss

- [ ] Recorded verbatim error, actual IP:port, protocol, and UTC timestamp.
- [ ] Identified which network namespace/container/VRF the socket table belongs to.
- [ ] Distinguished TCP, UDP, and Unix domain sockets.
- [ ] Used `-n` and narrow filters; avoided exporting unnecessary sensitive data.
- [ ] Checked state before interpreting `Recv-Q`/`Send-Q`.
- [ ] Did not read `LISTEN Recv-Q` as payload bytes or `LISTEN Send-Q` as bytes awaiting ACK.
- [ ] Did not conflate SYN backlog with accept backlog.
- [ ] Understood `ESTAB Recv-Q` as unread bytes in the local stack at snapshot time.
- [ ] Understood `ESTAB Send-Q` as queued/unacknowledged outbound data per kernel, not router drops.
- [ ] Verified local/remote IP:port and real NAT/proxy paths.
- [ ] Checked whether listeners bind loopback, wildcard, or specific IPs.
- [ ] Did not assume `[::]` always serves IPv4.
- [ ] Did not equate `ESTAB` with TLS/HTTP/gRPC success.
- [ ] Did not treat UDP `UNCONN` as a failed TCP handshake.
- [ ] When `-p` lacks PID, considered permissions/procfs/`TIME-WAIT`/namespaces.
- [ ] Considered systemd socket activation and multiple listeners via `SO_REUSEPORT`.
- [ ] Did not treat numerous `TIME-WAIT` or isolated `CLOSE-WAIT` as an instant bug.
- [ ] Where needed, read `ss -ti/-o/-m` within field/version caveats.
- [ ] Took multiple bounded snapshots instead of generalizing from one capture.
- [ ] Correlated queues with process CPU/FD/worker/app logs.
- [ ] If capturing packets, verified filters, timestamps, and capture drops.
- [ ] Avoided running `ss -K`, killing/restarting, or editing sysctl/firewall as an observation step.
- [ ] If changing config, ensured owner, baseline, canary, metrics, and rollback.
- [ ] Report separates kernel observations from unproven causes.

**Lesson Conclusion:** `ss` is essential for **inspecting sockets, queues, and owning processes** on Linux. To avoid false conclusions, interpret queues strictly within their **protocol/TCP state**, verify exact addresses/ports, PIDs, and network namespaces, and inspect RTT/RTO/cwnd/retrans/timers/memory when investigating specific questions. A listener does not guarantee remote reachability, `ESTAB` does not guarantee TLS/HTTP success, and one large `Send-Q` snapshot does not locate packet loss on a router. Combining `ss` observations with application logs, device counters, and bounded packet captures isolates root causes **without changing configurations on speculation**.
