# Using ss, netstat, and OS Tools to Inspect Sockets

In network troubleshooting, asking "is port 443 open?" is not enough to diagnose an issue. You need to know **which process is listening on which IP/port**, what state the TCP connection is in, whether the host is actually attempting to reach the destination, and **in which network namespace and at what timestamp** that state was observed. The `ss`, `netstat`, `lsof` toolkit and built-in OS commands answer these questions directly on the source or destination host.

This lesson belongs to the **Diagnostic Toolkit** chapter in `NETWORK_TROUBLESHOOTING`. Its goal is to use socket observations to isolate DNS, IP, routing, TCP, TLS, and HTTP faults with evidence rather than guessing configuration fixes. After this lesson, you will be able to:

- Read source/destination addresses, ports, protocols, states, and PID/process details from socket listings.
- Distinguish a port with a listening process from a connection actually reachable from another host.
- Use `ss` on Linux, `netstat`/`lsof` when needed, PowerShell on Windows, and equivalent tools on macOS.
- Recognize TCP states that help locate bottlenecks: `LISTEN`, `SYN-SENT`, `SYN-RECV`, `ESTAB`, `CLOSE-WAIT`, `TIME-WAIT`.
- Combine socket state with routes, connection probes, packet captures, and logs to validate hypotheses.

> Illustrative commands and outputs are written for test environments with appropriate permissions. Addresses `203.0.113.10` and `198.51.100.25` are reserved for documentation; `10.20.0.15` is a hypothetical private address. Replace them with addresses from systems you are authorized to diagnose.

## 1. What Do Sockets Tell Us?

A **socket** is a network communication endpoint managed by the operating system. For TCP, a connection is identified by a 5-tuple: protocol, source IP, source port, destination IP, destination port. When inspected from a host, tools typically display:

| Field | Meaning | Things to Watch For |
|---|---|---|
| `Netid` / protocol | TCP, UDP, UNIX socket… | UDP has no TCP three-way handshake and does not share the TCP state machine. |
| `State` | Socket/connection state at observation time | `LISTEN` differs from `ESTAB`; `TIME-WAIT` does not mean an application is actively using the connection. |
| `Local Address:Port` | IP and port on **the host running the command** | For servers, usually the service port; for clients, usually an *ephemeral* source port. |
| `Peer Address:Port` / `Foreign Address` | The remote end of the connection | May be a proxy, load balancer, or NAT device, not necessarily the final application. |
| `PID/Program` / `OwningProcess` | Process owning or associated with the socket | May be hidden due to lack of privileges, PID namespaces, or closed sockets; PIDs can be reused. |
| `Recv-Q`, `Send-Q` | Receive/send queues depending on socket type, state, and kernel | Never infer link latency or packet loss solely from a single queue number. |

Illustrative example on Linux:

```text
State   Recv-Q Send-Q Local Address:Port     Peer Address:Port Process
LISTEN  0      4096   0.0.0.0:8080           0.0.0.0:*         users:(("api",pid=742,fd=8))
ESTAB   0      0      10.20.0.15:8080        10.20.0.25:51748 users:(("api",pid=742,fd=12))
ESTAB   0      0      10.20.0.15:48316       10.20.0.30:5432  users:(("api",pid=742,fd=23))
```

From these lines you can state:

- Process `api` has a TCP socket **listening on all IPv4 addresses of the observed namespace** at port 8080.
- There is an established connection from `10.20.0.25:51748` to `10.20.0.15:8080`.
- Process `api` also has an outbound connection from ephemeral port `48316` to `10.20.0.30:5432`, which may be a database if architecture confirms it.

**Cannot yet state:** Internet clients can definitely reach port 8080; the API returns HTTP 200; database queries succeed; TLS is verified; or all requests succeed. Sockets are only one layer of evidence; subsequent legs still require verification.

### 1.1. Distinguishing Listening Sockets from Connected Sockets

A server normally creates a socket in `LISTEN` state to accept new connections. When a client connects successfully, the kernel creates a new TCP socket for that connection in `ESTAB` state while the `LISTEN` socket remains to accept others.

Example on the same server:

```text
LISTEN  0.0.0.0:8080            0.0.0.0:*            # listening socket
ESTAB   10.20.0.15:8080         10.20.0.25:51748    # accepted connection
```

On the client machine, the same connection appears in reverse direction:

```text
ESTAB   10.20.0.25:51748        10.20.0.15:8080
```

Thus **filtering `sport = :8080`** on the server and **filtering `dport = :8080`** on the client mean different things. Understanding address/port direction prevents mistakenly concluding "the server has no connections" when looking from the wrong side.

### 1.2. Meaning of Bind Addresses

| Listening Address | Typical Meaning | Additional Checks Needed |
|---|---|---|
| `127.0.0.1:8080` | Accepts only IPv4 loopback traffic within the namespace | Requests from external hosts/gateways to the NIC IP will not reach this listener. |
| `10.20.0.15:8080` | Bound to a specific IPv4 address | Verify the IP/interface exists and routes/ACLs/firewalls allow access. |
| `0.0.0.0:8080` | Wildcard across eligible IPv4 interfaces in the namespace | Does not prove the port is open through firewall, NAT, cloud security group, or ingress. |
| `[::1]:8080` | IPv6 loopback | IPv4 access requires another socket/bind. |
| `[::]:8080` | IPv6 wildcard | Whether it accepts IPv4-mapped addresses depends on `IPV6_V6ONLY`, config, and OS; test both address families. |

A wildcard socket inside a container or separate network namespace is **not equivalent** to a listener across all host IPs.

## 2. Linux: Using ss as the Primary Tool

`ss` (*socket statistics*) is normally part of `iproute2` and queries socket info directly from the kernel. Compared to `netstat` from the legacy `net-tools` package, `ss` is generally preferred on modern Linux. Depending on distribution, certain extended flags may vary; verify with `ss --help` and the installed version.

### 2.1. Essential Flags

| Flag | Purpose | Example |
|---|---|---|
| `-t` | Show TCP | `ss -t` |
| `-u` | Show UDP | `ss -u` |
| `-l` | Only listening / receiving sockets supported by socket type | `ss -lnt`, `ss -lun` |
| `-a` | All sockets, both listening and non-listening | `ss -ant` |
| `-n` | Numeric IPs and ports; avoids slow or misleading name/service lookups | `ss -nt` |
| `-p` | Show associated process if permissions and namespace scope allow | `sudo ss -lntp` |
| `-4`, `-6` | IPv4 only or IPv6 only | `ss -4 -lnt`, `ss -6 -lnt` |
| `-s` | Socket summary statistics | `ss -s` |
| `-o` | TCP timer information if available | `ss -nto` |
| `-i` | Internal TCP info such as RTT, retransmissions, congestion (kernel-dependent) | `ss -tin` |
| `-m` | Socket memory usage | `ss -tnm` |
| `-H` | Omit header line for easier scripting | `ss -Hnt` |

For consistent diagnostic output, always use `-n`. Name resolution inside display tools can hide real IPs, slow down inspection, or trick readers into thinking two distinct connections share one name.

### 2.2. Checking Whether a Server Is Listening on a Port

```bash
# List TCP listeners with process details
sudo ss -lntp

# Only listeners on local port 8080
sudo ss -lntp '( sport = :8080 )'

# Separate the two address families
sudo ss -4 -lntp '( sport = :8080 )'
sudo ss -6 -lntp '( sport = :8080 )'
```

Hypothetical sample output:

```text
State  Recv-Q Send-Q Local Address:Port Peer Address:Port Process
LISTEN 0      128    127.0.0.1:8080      0.0.0.0:*    users:(("api",pid=742,fd=7))
```

**Correct interpretation:** the app is listening on `127.0.0.1:8080`. If the gateway calls `10.20.0.15:8080`, this loopback listener will not receive connections sent to the NIC IP. Next steps are confirming the exact IP the gateway calls, testing from the gateway, and checking bind config; do not change the bind address before verifying the service's security requirements.

Note that `Recv-Q` and `Send-Q` on a `LISTEN` line in Linux mean something different than on an `ESTAB` line: for a TCP listener, they generally reflect the completed-connection accept queue depth and its backlog limit; for an established socket, they relate to unread received data and unacknowledged sent data. Representation depends on the kernel. **Do not interpret `Send-Q=4096` on a listener as "4096 unsent bytes".**

### 2.3. Inspecting Active TCP Connections

```bash
# All TCP sockets (including LISTEN), numeric output
ss -ant

# Active non-listening TCP connections, with processes if permitted
sudo ss -tnp

# Connections to remote port 443 (client side)
sudo ss -tnp '( dport = :443 )'

# Connections with local port 8080 (server side)
sudo ss -tnp '( sport = :8080 )'

# Filter by specific TCP state
ss -nt state established
ss -nt state syn-sent
ss -nt state close-wait
ss -nt state time-wait
```

`ss -tnp` does not enable `-a` or `-l`, so by default you cannot use it to conclude "there is no listener". Use `-l` for listeners or `-a` to list all states.

An outbound HTTPS connection typically looks like:

```text
ESTAB 0 0 10.20.0.25:51638 203.0.113.10:443 users:(("curl",pid=2113,fd=5))
```

Here `51638` is the client's ephemeral port; `443` is the destination port. Seeing `ESTAB` confirms **the TCP handshake completed for that displayed socket**, without guaranteeing valid TLS certificates or an HTTP response.

### 2.4. Matching Address, Port, State, and Process

When multiple apps connect to the same IP, filter by address/port to avoid blaming the wrong process:

```bash
# TCP connections to a specific remote host IP
sudo ss -ntp '( dst 203.0.113.10 )'

# TCP connections with remote port 5432
sudo ss -ntp '( dport = :5432 )'

# TCP queues/connections on a local service port
sudo ss -ant '( sport = :8080 )'

# Overall summary statistics (not mapped per application)
ss -s
```

When filtering by IP, observe **the actual IP of the session**. If the app uses a proxy, `ss` on the client only shows client → proxy. To see proxy → origin, inspect on the proxy or request logs from its administrators. Not finding `api.example.net:443` in the socket table does not mean the app never sent a request: the name may have resolved to another IP, the connection may have closed or been reused, or the app may be talking to a proxy.

### 2.5. What Hypotheses Do TCP States Suggest?

| TCP State | Mechanism | Reasonable Investigation Direction | What You Must **Not** Conclude from State Alone |
|---|---|---|---|
| `LISTEN` | Socket ready to accept connections on matching local IP/port | Bind address, backlog, process, network namespace | Other hosts can definitely connect |
| `SYN-SENT` | Active opener sent SYN, handshake not yet complete | IP/route, ACL, NAT, packet loss, remote listener, return path | Definitely blocked by a firewall |
| `SYN-RECV` | Passive receiver got SYN, mid-handshake | SYN backlog status, SYN-ACK/ACK replies, load, and network path | Definitely under attack |
| `ESTAB` | TCP handshake complete and connection still open | TLS, application, I/O, queues, and in-flight data | HTTPS authenticated or request succeeded |
| `CLOSE-WAIT` | Kernel received FIN from peer; local app has not closed socket yet | Whether app properly closes file descriptors/connections or is hung | Automatically proves a memory leak |
| `FIN-WAIT-1` / `FIN-WAIT-2` | Local side closing connection, awaiting peer FIN/ACK | Closing behavior, timeouts, peer, network | Error if seen only briefly |
| `LAST-ACK` | Local side sent final FIN and awaits ACK | Whether peer responds, whether sockets linger long | A single state reveals the root cause |
| `TIME-WAIT` | Active closer temporarily holds state to absorb delayed packets | Open/close frequency, connection reuse, ephemeral port pressure | High `TIME-WAIT` always needs kernel tuning |

`SYN-SENT` appears briefly during normal connection setup; many `TIME-WAIT` sockets on high-traffic machines can also be normal behavior. When in doubt, **take multiple snapshots over time** and compare against baseline, incoming request rate, latency, client errors, and OS logs. An elevated count in one state does not immediately prove cause.

### 2.6. Inspecting Timers, Retransmissions, RTT, and Socket Memory

```bash
# Add internal TCP metrics for established connections
ss -tin state established

# View TCP timers to help evaluate retries/retransmissions
ss -nto state established

# Socket memory statistics when suspecting resource pressure
ss -tnm state established
```

Depending on kernel and timing, `ss -i` may show `rtt`, `rto`, `cwnd`, `bytes_sent`, `retrans`, or similar metrics. These represent **TCP state observed by the local kernel**; they are not HTTP latency measurements or proof pointing to which router caused packet loss. A connection showing retransmissions can still stem from remote peer issues, queuing, congestion, or link problems. Avoid concluding from one snapshot; compare multiple intervals on the same connections.

Example questions:

- Did `rtt` rise across multiple sessions to the same destination compared to baseline?
- Is `retrans` climbing over time or just historical from an earlier event in that session?
- Is high `Recv-Q` on `ESTAB` caused by the app failing to read fast enough or intentional pacing?
- Does persistent `Send-Q` backlog correlate with application-level wait times?

To prove where packets are dropped, correlate captures/logs at relevant points rather than relying solely on socket metrics.

## 3. UDP and UNIX Sockets: Do Not Apply TCP Assumptions

### 3.1. UDP Sockets

UDP lacks a TCP-equivalent handshake and commonly displays `UNCONN` when bound. A UDP socket can send/receive datagrams without ever showing `ESTAB`. `ss -ulpn` is useful to inspect where service-side UDP sockets are bound:

```bash
# UDP sockets belonging to processes using ports
sudo ss -uanp

# UDP socket on local port 53 (e.g., DNS service)
sudo ss -ulpn '( sport = :53 )'
```

Hypothetical example:

```text
State  Recv-Q Send-Q Local Address:Port Peer Address:Port Process
UNCONN 0      0      127.0.0.53:53       0.0.0.0:*    users:(("resolver",pid=521,fd=13))
```

This only confirms a UDP socket is bound to `127.0.0.53:53` in the observed namespace. It **does not prove** the DNS resolver answers accurately, UDP packets from remote hosts can reach it, or upstream queries succeed. Send an actual DNS query, e.g., `dig @127.0.0.53 example.net A` from the proper location, and compare with logs/captures if issues occur. Even UDP sockets calling `connect()` do not perform a TCP handshake; displayed state varies by API/kernel.

### 3.2. UNIX Domain Sockets

A service may communicate via a local socket file instead of TCP:

```bash
# UNIX domain sockets
ss -xap
```

For example, a web server may proxy to an app's UNIX socket at `/run/app.sock`. Checking only for TCP port 8080 would miss the app's actual entry point. Verify whether the gateway config uses TCP/IP or UNIX sockets, check socket file permissions, and inspect app logs. Existence of the socket file path does not prove the process is healthy.

## 4. netstat, lsof, and Linux OS Data Sources

### 4.1. netstat — Found on Legacy Systems

Some hosts still carry `netstat` from `net-tools`:

```bash
# Listening TCP and UDP sockets, PID/program if permitted
sudo netstat -tulpn

# All TCP connections and states (numeric)
netstat -ant

# Numeric TCP listeners (check local address column for port 8080)
sudo netstat -lntp
```

Note that the last command lists **all** TCP listeners; filter by port by reading the local address column or piping to a suitable filter. Do not mechanically compare `netstat` flags across Linux, Windows, and macOS: the command shares a name, yet flags and columns differ. If a Linux host lacks `net-tools`, there is no need to install it just to inspect sockets when `ss` is already present.

### 4.2. lsof — Mapping Sockets to File Descriptors and Processes

`lsof` answers "which PID holds this port?" and helps inspect file descriptors:

```bash
# Process listening on TCP 8080
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN

# Network connections belonging to a specific PID (e.g., 742)
sudo lsof -nP -p 742 -i

# All TCP sockets
sudo lsof -nP -iTCP
```

`-nP` suppresses DNS and service-name resolution, keeping IPs and ports numeric. If `lsof` is absent, use `ss -p` or the appropriate OS API. A PID attached to a socket is not necessarily the "culprit": it identifies the local process involved at measurement time, while the root cause may sit across the network.

### 4.3. /proc, OS Logs, and Visibility Limits

On Linux, `/proc/net/tcp`, `/proc/net/tcp6`, and `/proc/net/udp` expose kernel tables in a harder-to-read format (e.g., hex-encoded IPs/ports). These are advanced sources useful when CLI tools are absent, though they require decoding formats, inodes, and namespaces accurately; in most incidents, start with `ss`.

If you suspect a process recently restarted or failed to bind a port, inspect service logs where permitted:

```bash
# Replace my-api with the actual service name
systemctl status my-api --no-pager

# Narrow down the failure time window
journalctl -u my-api --since '2026-12-08 09:00:00' \
  --until '2026-12-08 09:30:00' --no-pager
```

Timestamps here are illustrative. Verify log host timezones and clock synchronization between client and server before correlating events.

## 5. Windows: netstat, PowerShell, and PIDs

### 5.1. Checking TCP and UDP on Windows

From Command Prompt or PowerShell:

```powershell
# All TCP connections and UDP endpoints numerically, with PID
netstat -ano

# Only TCP connections and listeners (Windows syntax)
netstat -ano -p TCP

# Filter via findstr, while reading all columns carefully
netstat -ano | findstr ":8080"

# Run PowerShell with appropriate privileges for full process details
Get-NetTCPConnection -State Listen
Get-NetTCPConnection -LocalPort 8080
Get-NetUDPEndpoint -LocalPort 53
```

On Windows, `netstat -a` lists connections and listeners, `-n` displays numeric addresses/ports, `-o` adds PID, and `-p TCP` filters for TCP. **Do not carry Linux's `-t` flag over to Windows:** depending on version, `-t` on Windows displays TCP offload state instead of selecting TCP. For UDP or structured objects, use:

```powershell
netstat -ano -p UDP

# Select fields for TCP endpoints
Get-NetTCPConnection -State Established |
  Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,State,OwningProcess
```

In PowerShell, to find outbound connections to DB port 5432:

```powershell
Get-NetTCPConnection |
  Where-Object { $_.RemotePort -eq 5432 } |
  Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,State,OwningProcess

# Look up the actual PID discovered, e.g., 4240
Get-Process -Id 4240
```

Never use `$PID` as a temporary variable for an investigated PID because it is an automatic PowerShell variable. A single `OwningProcess` column also cannot prove which specific request belonged to that process; correlate timestamps and application logs.

**Important when filtering with `findstr`:** `:8080` can match either the local or remote column; read the entire row and direction before claiming the host is *listening* on port 8080. Likewise, netstat cannot show connections that already closed before the snapshot ran.

### 5.2. Combining Socket Checks with Real Connection Probes

```powershell
# Test from the exact failing client machine
Test-NetConnection api.example.net -Port 443 -InformationLevel Detailed

# Check DNS and routes if suspecting either
Resolve-DnsName api.example.net -Type A
Get-NetRoute -AddressFamily IPv4
```

`TcpTestSucceeded: True` only proves a TCP connection to the tested target completed at that instant. If the client reports TLS or HTTP errors, proceed with `curl.exe -v` or application logs. If `TcpTestSucceeded: False`, test the actual IP and inspect DNS, proxies, network policies, routes, and server state rather than assuming a specific firewall is blocking it.

### 5.3. Resource Monitor and GUI Tools

Windows **Resource Monitor** (`resmon.exe`) features a **Network** tab showing TCP connections, listening ports, and owning processes. Sysinternals TCPView can help observe rapidly changing sessions if approved for use/installation. Record endpoints, PIDs, timestamps, and outcomes; GUIs are likewise **point-in-time or interval snapshots** and do not establish root cause alone.

## 6. macOS: lsof and netstat with Platform-Specific Syntax

macOS typically includes `lsof` and `netstat`; `ss` is not built in as on Linux. Examples:

```bash
# TCP listeners and processes
sudo lsof -nP -iTCP -sTCP:LISTEN

# Only TCP listener on port 8080
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN

# TCP endpoints/states using macOS netstat syntax
netstat -anv -p tcp

# Route to a specific IP address
route -n get 203.0.113.10
```

If `lsof` shows the service listening only on `127.0.0.1`, tests from other hosts may fail even when `curl http://127.0.0.1:8080` succeeds locally on the Mac. Check network interfaces, firewalls, and upstream proxies just as on Linux.

## 7. Containers and Kubernetes: Same Port, Different Network Namespace

A frequent mistake that derails investigations is running `ss` on the **host** when the app lives inside a **container/pod network namespace**.

```text
[Host namespace]                         [Pod / container namespace]
ss -lntp                                 ss -lntp
port publish / ingress?  ---->          app listens on 0.0.0.0:8080
                                             |
                                      127.0.0.1 belongs to pod namespace
```

With Docker (if the image includes `ss`):

```bash
docker exec example-api ss -lntp
```

With Kubernetes (with permissions and `ss` inside the container):

```bash
kubectl exec -n demo pod/example-api -- ss -lntp
```

Container/pod names are illustrative. Kubernetes pods share a network namespace across containers in the pod, though not necessarily the PID namespace; `ss -p` may not show expected PIDs/processes. Minimal images often omit `ss` and `netstat`. When tools are missing, operators can use authorized debug containers, platform telemetry/logs, or host tools attached to the proper namespace; never infer from host-namespace output alone.

On Linux with suitable admin rights, you can inspect a process's namespace from the host:

```bash
# PID 742 is illustrative: verify it belongs to the target namespace first
sudo nsenter -t 742 -n ss -lntp
```

This runs `ss` inside the target's **network namespace**, though PID/process visibility still depends on PID namespace and privileges. If a container uses port mapping/NAT, the service listens only in the container namespace while the host handles forwarding; verify port publishing/Service/ingress, IPs, and traffic direction together. Seeing no listener on the host does not prove the app inside the pod has stopped.

## 8. Turning a Socket Snapshot into a Diagnostic Test

### 8.1. Four-Question Observation Sequence

**Question 1 — Is there a socket at the expected point?**

On the server, run `ss -lntp` or `Get-NetTCPConnection -State Listen`. Record exact local IP:port, protocol, PID, namespace, and timestamp. If no listener exists, check whether the process is running, failed to bind, or uses a UNIX socket/UDP/different namespace.

**Question 2 — What state is the socket in?**

On the client while the app executes a request, check for `SYN-SENT`, `ESTAB`, or a vanished socket. States change rapidly; a command run **after** a timeout may leave no trace. Taking a few well-timed snapshots is helpful, while avoiding tight loops that create noise or capture sensitive data.

**Question 3 — What does the other end see?**

Over the same time window, check listeners/connections on the server or proxy. Behind NAT/LB/proxies, account for translated addresses/ports, TLS/HTTP termination, and connection reuse. Never assume "remote addresses don't match" means the request never arrived.

**Question 4 — Do higher layers respond?**

If TCP is `ESTAB`, run an appropriate check such as `curl -v` for TLS/HTTP or a protocol-specific DB client, alongside request IDs/logs. **TCP success does not mean the application works.** If TCP fails to connect, prioritize IP, routes, firewalls, listeners, network policies, and captures first.

### 8.2. Correlating Evidence Across Layers

| Client Socket Result | Server/Gateway Observation | Next Step |
|---|---|---|
| No socket visible in snapshot | No request logs | Verify test timing, DNS, proxy, and whether the process actually issued a request; snapshots can miss short-lived sessions. |
| Persistent `SYN-SENT` | No SYN seen at destination interface | Check routes, NAT, ACLs, and capture at both ends of the suspected segment. |
| `SYN-SENT` | Server receives SYN but sends no SYN-ACK | Inspect host firewall, kernel, listener, SYN queue, and relevant captures/flows. |
| `ESTAB` to proxy | Origin sees no connection | Inspect proxy policies, upstream logs, and how the proxy initiates upstream connections. |
| `ESTAB` with HTTPS endpoint | `curl` reports certificate/handshake error | Inspect TLS: SNI, CA, hostname, system clock, and termination point. |
| `ESTAB`, HTTP 504 | Gateway logs `upstream_connect_timeout` | Measure gateway→backend; check upstream IP, route, policy, listener, and logs. |
| Many lingering `CLOSE-WAIT` over time | Same PID holds sockets | Investigate whether app properly handles FIN/closes connections or blocks; do not automatically blame the network. |
| Many `TIME-WAIT` | No application errors | Compare against baseline and connection rate; no grounds yet to tune kernel timeouts. |

This table lists **investigative directions**, not single-line root-cause deductions. When logs or captures conflict, verify timezones, address families, network namespaces, filters, and sampling times first.

## 9. Practice Case 1: App Is Listening Yet Gateway Cannot Connect

### 9.1. Symptom

After a new release, clients hitting `https://api.example.net/health` receive HTTP 502. The gateway logs `connect() failed: connection refused` toward upstream `10.20.0.15:8080`. An operator says: "I checked on the server, `curl http://127.0.0.1:8080/health` returns 200."

### 9.2. Gathering Evidence from the Right Side

On the server:

```bash
sudo ss -4 -lntp '( sport = :8080 )'
curl -sS -i --connect-timeout 2 --max-time 8 http://127.0.0.1:8080/health
```

Suppose you see:

```text
LISTEN 0 128 127.0.0.1:8080 0.0.0.0:* users:(("api",pid=742,fd=7))
HTTP/1.1 200 OK
```

On the gateway, from its **actual network namespace and source IP**:

```bash
ip route get 10.20.0.15
nc -vz -w 3 10.20.0.15 8080
```

Suppose TCP is refused; packet capture/gateway logs show SYN to `10.20.0.15:8080` receives RST, consistent with no listener on the NIC IP and no masking policy. **Strong conclusion:** the service only binds loopback on the server; under these conditions, the gateway connecting to the NIC IP cannot reach a listener. This explains the discrepancy between the loopback test and the gateway access path.

Before changing anything, verify the intended design: is a local reverse proxy/sidecar required instead of exposing port 8080 on the NIC? If architecture requires direct gateway access and the change is approved, update the bind address to match the intended scope and retest. Never casually switch to `0.0.0.0` on sensitive ports without reviewing ACLs and network policies.

**Post-change verification:** `ss` shows the expected bind IP, gateway TCP connect succeeds, HTTP requests through the gateway return expected status and body, and original clients no longer receive 502 across repeated tests.

## 10. Practice Case 2: Database Connections Time Out

### 10.1. Symptom

An application on `10.20.0.25` calls database `10.20.0.30:5432` and times out. The DBA says the database "is running". You must distinguish "the DB process is running" from "clients can reach the DB port".

On the client while attempting connection:

```bash
ss -nt state syn-sent '( dport = :5432 )'
ip route get 10.20.0.30
nc -vz -w 3 10.20.0.30 5432
```

Suppose `SYN-SENT` persists and `nc` times out. On the DB host:

```bash
sudo ss -lntp '( sport = :5432 )'
```

If a listener exists on `10.20.0.30:5432`, you **cannot** conclude the client path is healthy: the listener only proves the DB kernel has a socket ready to accept. Next, correlate SYN/SYN-ACK captures on both sides, return routes, host firewall, security groups, and source-IP ACLs. If the client runs in a container, verify the post-NAT source IP and namespace.

Conversely, if the DB only listens on `127.0.0.1:5432`, that evidence supports a bind-address mismatch for network access. Still verify whether that was intentional design or a misconfiguration before proposing a safe fix.

### 10.2. Why `ESTAB` Does Not Prove Queries Succeed

Suppose the client holds an `ESTAB` socket to `10.20.0.30:5432` yet the app still times out. The TCP handshake finished; investigation shifts to database TLS/auth, connection pools, slow queries, locks, resource contention, and server logs. The app may simply be waiting on a slow query over a working TCP stream. Use the real DB protocol client and measure actual execution times; `nc` and `ss` do not replace business-layer checks.

## 11. Practice Case 3: CLOSE-WAIT Grows After Every API Call Batch

A `worker` service makes continuous outbound HTTP requests. Operators notice many `CLOSE-WAIT` sockets held by a single PID.

```bash
sudo ss -ntp state close-wait
sudo lsof -nP -p 742 -i
```

Suppose the `CLOSE-WAIT` count on `worker` climbs after each processing batch and does not drop for several minutes. This shows peers sent FIN, while the local application has not closed the corresponding sockets. Prioritize inspecting how the app closes response bodies/connections, exception cleanup paths, blocked threads, and timeouts; use application profilers/logs if appropriate.

However, **the mere presence of `CLOSE-WAIT` is not enough to prove a bug**: some sockets remain briefly during legitimate processing. Warning signs are abnormal accumulation compared to baseline, rising file descriptor counts, "too many open files" errors, degrading throughput, or steady growth over time.

Another case is elevated `TIME-WAIT` under short-lived connection workloads. Usually this is normal TCP teardown. Before considering sysctl changes, measure new connections per second, available ephemeral ports, connection reuse/keep-alive, actual errors, and baseline. Tuning kernel parameters without evidence can mask symptoms, add risk, and complicate rollback.

## 12. Limitations of Socket Snapshots and Correlating Evidence

### 12.1. Socket Snapshots Are Momentary

A `curl` call finishing in 40 ms may be gone before `ss` executes. Connection pooling keeps sockets open beyond one request; a single `ESTAB` socket can serve many sequential HTTP requests or multiplexed HTTP/2 streams. Therefore:

- Run checks during the failure window; record timestamps with timezone.
- For intermittent issues, take spaced samples at controlled rates.
- Correlate endpoints and PIDs with application logs, request IDs, and connection IDs when present.
- Never match two socket rows solely by port: ephemeral source ports are reused after sockets close.

### 12.2. Permissions and Visibility Scope

`ss -p`, `lsof`, and `netstat -o` can differ due to permissions, container/PID namespaces, or exited processes. Missing process names **do not mean sockets have no owner**. On Linux, run with appropriate privileges when process info is needed, avoiding overly broad sweeps on production hosts. On Windows, admin privileges may be required for certain process details.

### 12.3. Do Not Treat Socket Output as TLS/HTTP Verification

Example:

```bash
curl -v --connect-timeout 3 --max-time 10 \
  https://api.example.net/health
```

`Connected to ...` in `curl -v` reflects TCP connection establishment for TCP-based requests; certificate/TLS errors or HTTP status codes appear **later**. Never use `curl -k` to bypass certificate errors and call HTTPS healthy. If requests actually use HTTP/3/QUIC, that runs over UDP: verify the protocol and use matching tools/captures rather than inferring QUIC health from `ss -t`.

### 12.4. When Packet Captures and Logs Are Needed

If the client sits in `SYN-SENT` while the server has a listener, determine:

1. Does the client send SYN on the right interface?
2. Does the server **receive the matching SYN**?
3. Does the server send SYN-ACK or RST?
4. Does the client receive the reply?
5. Does NAT, a proxy, or an LB alter the 5-tuple or terminate the connection in between?

A small capture sample when authorized:

```bash
# Run at the proper observation point, capped at 40 packets
sudo tcpdump -ni any -tttt -c 40 \
  'host 10.20.0.30 and tcp port 5432'
```

Capturing on one side alone cannot prove exactly where packets are lost. Socket inspection is the opening step; decisions on ACLs, firewalls, routing, TLS, or app code should rest on multi-point evidence aligned by timestamp and traffic direction.

## 13. Practice Exercises and Solutions

### Exercise 1 — Reading Local/Peer Columns

Client output shows:

```text
ESTAB 0 0 10.20.0.25:52120 203.0.113.10:443
```

**Question:** Is port 52120 a server listening on the client? **Answer:** No; in this connection, it is the client's local ephemeral port. The host is connected to peer `203.0.113.10:443`. To check whether the client listens on 52120, run `ss -lnt` separately; an `ESTAB` line does not show listeners.

### Exercise 2 — Server Listener vs. Client Timeout

Server shows:

```text
LISTEN 0 4096 0.0.0.0:8080 0.0.0.0:*
```

Client `nc -vz -w 3 10.20.0.15 8080` still times out. **Question:** Is the server definitely healthy and the fault definitely a firewall?

**Answer:** Neither can be confirmed yet. The listener only proves a socket is bound in the server's network namespace. Verify the client uses the right IP/port, bidirectional routes, host/container namespaces, firewall/NAT/policies, and collect packets/logs on both ends. Even if TCP completes, healthy HTTP responses are still unproven.

### Exercise 3 — Finding the Owning Process on Windows

`Get-NetTCPConnection -State Listen` shows `LocalPort=9000`, `OwningProcess=4240`. **Question:** Which commands identify the process and test from a client?

**Answer:** Run `Get-Process -Id 4240` on the Windows host with admin access while also checking the local bind address; from the client run `Test-NetConnection <server-ip> -Port 9000` and record output. If TCP succeeds, verify the application protocol on port 9000.

### Exercise 4 — Container vs. Host

Running `sudo ss -lntp` on the host shows no port 8080. Inside the pod, `ss -lntp` shows `0.0.0.0:8080`. **Question:** Do these two outputs contradict each other?

**Answer:** Not necessarily. Host and pod have distinct network namespaces; pod listeners do not automatically appear as host listeners. Trace traffic through Service/ingress/port mapping and test from the real request source. Also check app logs and the appropriate endpoint.

### Exercise 5 — Separating SYN-SENT and CLOSE-WAIT

A service shows many `SYN-SENT` sockets to DB A and many `CLOSE-WAIT` sockets to HTTP server B. **Question:** Should both groups be addressed with the same network timeout change?

**Answer:** No. `SYN-SENT` points to incomplete TCP handshakes on path A, requiring route/firewall/listener/packet evidence. `CLOSE-WAIT` involves sockets that received FIN but were not closed by the local app, requiring inspection of connection handling and process resources. Arbitrary timeout tweaks can obscure two completely different issues.

## 14. Socket Inspection Checklist for Incidents

- [ ] Identified **which host and which network namespace** the command ran in; recorded time and timezone.
- [ ] Recorded protocol TCP/UDP/UNIX, local IP:port, peer IP:port, state, and PID/process if available.
- [ ] For servers: checked `LISTEN`, bind address, IPv4/IPv6, and reachability from **the real client**.
- [ ] For clients: observed outbound connections to **the actual destination IP**, remote port, state, and proxy/VPN.
- [ ] Distinguished `SYN-SENT`, `ESTAB`, `CLOSE-WAIT`, `TIME-WAIT` accurately; avoided inferring root cause from one state alone.
- [ ] For UDP: avoided assuming TCP handshake/`ESTAB`; tested real application requests/responses.
- [ ] For containers: reconciled host/pod namespaces, Service/ingress, NAT/port mapping, and PID namespaces.
- [ ] When needed: correlated sockets with routes, DNS, TCP connect, TLS/HTTP, logs, and multi-point packet captures.
- [ ] Compared failing cases against healthy controls and baselines; clearly separated proven facts from hypotheses.
- [ ] After an approved fix: retested from the failing client and intermediate/server points, verifying app codes and error rates over time.

**Practical conclusion:** `ss` and `netstat` act as a "microscope" for **the operating system's socket state at the observation point**. Their value lies in clearly answering "who is listening, who is connected, to where, in what state, and when?", then using those facts to pick the next test. In network troubleshooting, socket details must be joined with DNS, routes, TCP/TLS/HTTP, packet captures, and logs to isolate faults accurately rather than guessing from error names.
