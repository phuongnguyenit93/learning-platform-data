# Identifying Services Bound Only to Loopback or the Wrong Address

## 1. When an App Runs on the Server Yet Other Machines Cannot Reach It

Suppose an API reports "started successfully," and on the server itself `http://localhost:8080/health` returns `200 OK`. However, a machine on the same LAN trying `http://192.0.2.10:8080/health` gets connection refused. The API might be **listening only on a loopback address** (`127.0.0.1` or `::1`), or it might bind the right address while a firewall, NAT, container networking, or routing blocks traffic. "The process is running" and "the port is open for the right source/destination address" are two separate claims.

In the **NETWORK_TROUBLESHOOTING** module, the goal is evidence-based isolation, progressing from symptoms and blast radius through IP/routing, DNS, TCP, TLS, to HTTP. This **IP Configuration** topic focuses on determining **which local address a service's socket listens on**, thereby separating bind errors from firewall, route, or application errors.

After this lesson, you will be able to:

1. Distinguish `127.0.0.1`, `::1`, a specific NIC address, `0.0.0.0`, and `::` when used as bind addresses.
2. Use `ss`/`lsof` on Linux or `Get-NetTCPConnection`/`netstat` on Windows to verify process, protocol, local address, and local port.
3. Design tests from the server itself, from another machine, and from the exact container/VM network space rather than trusting `curl localhost` alone.
4. Recognize IPv4/IPv6, DNS, reverse proxy, container, multi-NIC, and changing-IP situations that make bind bugs easy to miss.
5. Write conclusions with calibrated certainty, paired with contemporaneous measurements, and propose controlled fixes.

> **Note on examples:** `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` are documentation address ranges. In real environments, replace them with valid addresses of the actual host/service you are authorized to test. `app.example.test` is also purely illustrative.

## 2. A Listening Socket Does Not Equal the Address Clients Connect To

When a TCP service starts, the program normally:

1. Creates a socket of the appropriate address family (**IPv4 or IPv6**).
2. Attaches the socket to a **local address** and **port** with an operation equivalent to `bind()`.
3. Places the TCP socket into **LISTEN** state and accepts incoming connections via `accept()`.

On the client side, each connection also has a **destination address and destination port**. A connection can enter the service when the incoming packet's destination address matches the listening socket, alongside network namespace, route, firewall, and other policy conditions.

~~~mermaid
flowchart LR
    C["Client<br/>192.0.2.20"] -->|"TCP to 192.0.2.10:8080"| N["Server NIC<br/>192.0.2.10"]
    N --> L{"Where is the service socket listening?"}
    L -->|"127.0.0.1:8080"| X["Only accepts loopback connections<br/>in same network namespace"]
    L -->|"192.0.2.10:8080"| Y["Matches this destination address"]
    L -->|"0.0.0.0:8080"| Z["Matches local IPv4 addresses"]
    Y --> F["Still subject to network policy,<br/>TCP, and app processing"]
    Z --> F
~~~

**LISTEN** state is a TCP socket state; **UDP has no connection handshake and no LISTEN state in the same sense**. Tools inspecting UDP must check which address/port the socket is bound to and test with actual UDP messages.

### 2.1. Bind Address Meaning Table

| Bind Address | Common Meaning | Who Can Reach It, Considering Address Scope Alone? |
| --- | --- | --- |
| `127.0.0.1:8080` | IPv4 loopback in the process's network namespace | Clients in the **same namespace** connecting to that loopback; other machines cannot use a NIC IP to reach a loopback-only socket |
| `::1:8080` | IPv6 loopback | Clients in the same namespace using IPv6 loopback; does not serve IPv4 by default |
| `192.0.2.10:8080` | One specific host IPv4 address in the example | Connections targeting `192.0.2.10:8080` if the IP truly belongs to the host, routes/firewalls allow, and service is running |
| `0.0.0.0:8080` | IPv4 wildcard: listens on eligible local IPv4 addresses | Can accept via IPv4 loopback and IPv4 NIC IPs; **does not mean port is automatically open on the Internet** |
| `[::]:8080` | IPv6 wildcard | Listens on local IPv6 addresses; whether it accepts IPv4 via IPv4-mapped addresses depends on socket/platform config |
| `[2001:db8::10]:8080` | One specific IPv6 address | Only the matching IPv6 destination; check actual address scope and routing |

**Two common misconceptions:**

- `0.0.0.0` is used as a **wildcard bind address**, not a destination address users on other machines should type. On clients, use the **actual server IP or a properly resolved hostname**.
- "Binding all addresses" refers only to **which local addresses the socket can accept**, and does not bypass firewalls, NAT, ACLs, cloud policies, reverse proxy configs, or app auth.

`127.0.0.0/8` is the IPv4 loopback range; `127.0.0.1` is commonly used. `::1` is IPv6 loopback. In networks with namespaces/containers, "localhost" always refers to the **client's running namespace**, not automatically the physical host or another container.

### 2.2. Specific Bind Does Not Mean Only One Client Is Accepted

For example, a server binding `192.0.2.10:8080` means it serves packets **arriving at destination address `192.0.2.10:8080`** on that host, from many different source addresses if policy permits. It is **not** a restriction that the client must have IP `192.0.2.10`.

On multi-NIC hosts, a service bound to `192.0.2.10` may not listen on `198.51.100.10` even though both IPs belong to the same host. If DNS or a load balancer sends clients to the second address, a bind mismatch easily looks like "the network works intermittently."

### 2.3. Distinguishing Listen Address from Source/Outbound Address

The **bind listener address** determines which destination addresses the socket accepts inbound. The **source address of outbound connections** may be chosen by routing, policy routing, NAT, or application settings. Thus `ss -ltnp` answers "where is the service listening?", while route/flow commands help answer "which path do replies take?" Never assume from a listener alone that the return path is right.

## 3. Five Observations That Identify the Exact Fault Domain

For a TCP/8080 API failing from other machines, gather these five pieces of evidence **within the same timeframe**:

| Observation | Exact Question Answered |
| --- | --- |
| List of IPs on the host | Does the IP the client calls belong to the **service's host/namespace**? |
| TCP listener table and PID/process | Which address/port/protocol is the `LISTEN` socket bound to, and which process owns it? |
| Call from server to `127.0.0.1`, `::1`, NIC IP | Does the service respond on each **local destination address**? |
| Call from **another machine** to NIC IP and exact port | Does connectivity succeed over LAN/VPN/WAN along the real path? |
| Logs, packet capture, or firewall flows | Did SYN arrive at the host; was it refused, timed out, or did TCP finish and fail at a higher layer? |

Do not run checks during **normal times** and draw conclusions about intermittent peak-hour failures. For multi-replica services, inspect **each instance** or supplement with load balancer logs to know which instance the client hit.

### 3.1. Typical Signs of Loopback-Only

Example service with hypothetical results:

~~~text
ss -ltnp on server:
LISTEN 0 128 127.0.0.1:8080 0.0.0.0:* users:(("api",pid=2140,fd=8))

curl http://127.0.0.1:8080/health         -> HTTP 200
curl http://192.0.2.10:8080/health        -> Connection refused
curl from another PC to 192.0.2.10:8080   -> Connection refused
~~~

Looking at the socket table, we have strong evidence: **no TCP/8080 listener exists on `192.0.2.10` or wildcard IPv4 in the measured namespace**. Loopback access succeeding reinforces the loopback-only hypothesis.

However, seeing one line on the server may not suffice if another container/namespace, a reverse proxy on another port, or firewall/NAT forwarding exists. Your report must confirm the process and **intended access path**; some systems **intentionally** bind backends to loopback and expose only a reverse proxy externally.

### 3.2. Signs Pointing Away from a Bind Fault

If the socket table shows `0.0.0.0:8080`, and both `curl 127.0.0.1:8080` and `curl 192.0.2.10:8080` **on the server** succeed, while remote clients time out, prioritize investigating: server firewall, ACLs/VLAN, routes, VPN/NAT, cloud security groups, port mappings, or the return path. A wildcard listener was observed, making "loopback-only bind" far less likely within the scope of that measurement.

## 4. Linux: Identifying IPs, Listeners, Processes, and Logs

### 4.1. Confirm Interface IP Addresses

~~~bash
# IPv4 and IPv6 addresses across interfaces
ip -br -4 addr
ip -br -6 addr

# Interfaces and link states
ip -br link

# Check route for a sample client address
ip route get 192.0.2.20
~~~

`ip route get` checks route selection to the **client** in the current context; if policy routing, VRF, containers, or multiple routing tables exist, inspect the corresponding rules. An address present on the physical host is not guaranteed to exist inside the network namespace of a containerized process.

Do not infer from `ip route get` that a service is listening on that IP; those are two distinct components.

### 4.2. Check Listening TCP Sockets

~~~bash
# List TCP listeners, numeric addresses/ports, and processes if permitted
sudo ss -ltnp

# Manually filter example port while preserving local address column
sudo ss -ltnp | grep ':8080'

# Alternative tool for TCP listeners
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN
~~~

`ss` flags explained:

- `-l`: listening sockets only (for TCP).
- `-t`: TCP; use `-u` for UDP.
- `-n`: do not resolve hostnames or service names, avoiding port misreads.
- `-p`: process/PID when permitted to inspect it.

Hypothetical example output:

~~~text
State  Recv-Q Send-Q Local Address:Port Peer Address:Port Process
LISTEN 0      511    127.0.0.1:8080       0.0.0.0:*      users:(("api",pid=2140,fd=8))
LISTEN 0      128    0.0.0.0:9090         0.0.0.0:*      users:(("metrics",pid=2250,fd=3))
LISTEN 0      128    [::1]:7070          [::]:*         users:(("worker",pid=2300,fd=7))
~~~

Here **API:8080** listens on IPv4 loopback; **metrics:9090** has wildcard IPv4; **worker:7070** listens on IPv6 loopback. Match the **exact PID and port the client uses**. Note that `Peer Address:Port` for a listener is typically wildcard, not an allowlist of permitted clients.

`ss` may display `*:8080`, `0.0.0.0:8080`, or `[::]:8080` depending on version and socket family. If the process is hidden even though the socket exists, that may be due to permissions or namespaces; do not conclude "no owner."

**Do not confuse `ESTAB`, `TIME-WAIT`, or outbound connections with `LISTEN`.** A line `192.0.2.10:53412 -> 198.51.100.20:443 ESTAB` is an **outbound** connection, not an API listening on port 53412.

### 4.3. UDP: Check Bound Sockets, Do Not Look for LISTEN

~~~bash
# UDP sockets, e.g. DNS/service discovery
sudo ss -lunp

# Find UDP sockets with local port 5353
sudo ss -lunp | grep ':5353'
~~~

UDP has no 3-way handshake, so you may see `UNCONN` sockets instead of `LISTEN`. Sending a UDP packet and getting no reply does not prove the server socket bound wrongly: the application might not respond, a firewall might drop it, or routing/return path might fail. Check captures or application logs.

### 4.4. Check Startup Config and Logs of the Exact Service

Once you know the process/PID, inspect the service config you are authorized to view. Some services accept `--host`, `--bind`, `--listen`, environment variables, or similar config directives. **Illustrative** syntax, not a universal config:

~~~text
listen_address = "127.0.0.1"
listen_port    = 8080
~~~

Or logs:

~~~text
INFO API server listening on http://127.0.0.1:8080
ERROR bind 192.0.2.99:8080: cannot assign requested address
ERROR bind 0.0.0.0:8080: address already in use
~~~

`Cannot assign requested address` usually indicates the process tried binding an address **not available in the namespace at startup**, such as an unassigned VPN IP, stale IP, or moved interface. `Address already in use` means another socket already holds that port/address under OS rules; it is not evidence of a firewall block. Inspect live listeners and processes rather than reading only "service started" logs.

With systemd (if used), a log inspection command:

~~~bash
# Replace unit name with the authorized service unit
journalctl -u api.service --since "30 minutes ago" --no-pager
~~~

Some services use **socket activation**: systemd or another process owns the listener first and passes the file descriptor to the app. In that case the process shown by `ss` and the app's bind config may not match directly; check the socket/service units and activation path.

## 5. Windows: Distinguishing Loopback, NIC IP, and Wildcard

### 5.1. View IPs and TCP Listeners via PowerShell

~~~powershell
# IPv4/IPv6 on host, including virtual adapters if present
Get-NetIPAddress |
    Select-Object InterfaceAlias, AddressFamily, IPAddress, PrefixLength

# IP/gateway/DNS config per interface
Get-NetIPConfiguration

# TCP listeners on port 8080
Get-NetTCPConnection -LocalPort 8080 -State Listen |
    Select-Object LocalAddress, LocalPort, State, OwningProcess
~~~

Hypothetical example output:

~~~text
LocalAddress LocalPort State  OwningProcess
------------ --------- ----- -------------
127.0.0.1         8080 Listen         4120
~~~

This is evidence the server only created an IPv4 listener **on loopback** for that example port (assuming no listeners in other namespaces/containers or protocols). To identify the process:

~~~powershell
$connections = Get-NetTCPConnection -LocalPort 8080 -State Listen
$connections | ForEach-Object {
    Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue
}
~~~

On busy hosts, PID mappings can change if apps restart. Collect listeners, PIDs, and logs within the same window; if you lack permissions to read process info, note that limitation explicitly.

### 5.2. `netstat` Alternative and UDP

~~~powershell
# Observe address/port/PID, look for actual LISTENING lines
netstat -ano -p tcp | findstr :8080

# UDP endpoints have no TCP LISTENING state
Get-NetUDPEndpoint -LocalPort 5353 |
    Select-Object LocalAddress, LocalPort, OwningProcess
~~~

`findstr :8080` can also match a **remote port** on an active connection; always read the `Local Address` and `State` columns carefully. `netstat` does not tell you whether the process serves HTTP logic properly—only socket state.

### 5.3. Test Exact Addresses and Ports

~~~powershell
# On the Windows server itself: test IPv4 loopback
curl.exe --noproxy "*" -v http://127.0.0.1:8080/health

# On server: test actual NIC IP (illustrative address)
curl.exe --noproxy "*" -v http://192.0.2.10:8080/health

# On another client, test TCP service port
Test-NetConnection -ComputerName 192.0.2.10 -Port 8080
~~~

`Test-NetConnection` checks TCP reachability to the specified address/port; success **does not prove HTTP/TLS/app correctness**. `curl.exe` usually shows clearer errors and performs an actual HTTP request. Depending on the app, `/health` may exercise only a minimal path; test the failing operation under matching conditions too.

`--noproxy "*"` avoids accidentally sending the `curl` test through a configured HTTP proxy; when **the system is designed to use a proxy**, document that difference and also run tests through the real proxy path. Avoid equating a proxy-bypassed measurement with client experience through the proxy.

Do not rush to edit Windows Firewall just because remote connections fail. First prove the process listens on the **right destination address** and check firewall logs/flows if needed.

## 6. Test Matrix: From Localhost to Real Client

Suppose **server A** owns IP `192.0.2.10`, application port TCP/8080; **client B** has IP `192.0.2.20`. Measure in order:

1. **On A**, inspect listeners and process for port 8080.
2. **On A**, test `127.0.0.1:8080`.
3. **On A**, test `192.0.2.10:8080`.
4. **On B**, test `192.0.2.10:8080`.
5. If TCP connects, test HTTP/TLS/application on the exact endpoint and check logs.

Example outcomes to understand:

| Listener Observed on A | A → Loopback | A → NIC IP | B → NIC IP | Investigation Direction |
| --- | --- | --- | --- | --- |
| `127.0.0.1:8080` | Succeeds | Fails to connect | Fails to connect | **Loopback-only** is a strong hypothesis. Check whether architecture expects a reverse proxy/forwarder |
| `192.0.2.10:8080` | May fail | Succeeds | Succeeds | NIC-specific bind is valid; check application layers if errors remain |
| `192.0.2.10:8080` | May fail | Succeeds | Times out | Listener is valid; investigate firewall/ACL/route/NAT/return path |
| `0.0.0.0:8080` | Succeeds | Succeeds | Fails to connect | Check filtering/routing/network domains, and verify no other process/forwarding interferes |
| No TCP LISTEN on 8080 | Fails | Fails | Fails | Service hasn't started listener, wrong port/protocol, crashed, or runs in another namespace |
| `[::1]:8080` | IPv4 may fail | IPv4 fails | IPv4 fails | Check IPv6 loopback and IPv4/IPv6 bind configuration |

These outcomes are **illustrative patterns without special proxies/NAT**. Do not treat the table as an absolute formula: a local firewall can block tests right on the server, the service might return HTTP errors despite TCP succeeding, or redirects/reverse proxies may exist.

### 6.1. Reading Error Messages at the Right Layer

- **Connection refused**: a component actively rejected the connection (usually TCP RST), e.g., no listener on that address/port or an explicit reject policy. Cannot automatically conclude it's a bind issue.
- **Connection timed out**: the client did not complete the exchange before timeout; packets may be dropped, no route exists, or replies never arrive. Insufficient evidence to name a specific firewall.
- **No route to host / network unreachable**: inspect routes, interfaces, policies, and network error responses; exact wording depends on OS and ICMP.
- **TLS certificate/handshake error**: TCP may have already succeeded; check hostname, SNI, certificate, and TLS termination point.
- **HTTP 403/404/502/503**: an endpoint returned an HTTP response; inspect the right app/proxy layer and request ID rather than reverting to "no TCP listener."

**Separate socket-port failures from application failures.** An API returning `HTTP 500` proves an HTTP exchange reached a responder, though the request may have traversed a reverse proxy and failed at a downstream backend.

## 7. IPv4, IPv6, and `localhost`: Missing One Address Family Breaks Things

### 7.1. `localhost` Does Not Always Mean IPv4

The name `localhost` can resolve to **`127.0.0.1` and `::1`**; the application or client chooses which address family to try first and whether to fall back. Therefore:

~~~bash
# On Linux/macOS with curl
curl --noproxy '*' -v http://127.0.0.1:8080/health
curl --noproxy '*' -v 'http://[::1]:8080/health'

# Test localhost with each IP family explicitly to see behavior
curl --noproxy '*' -4 -v http://localhost:8080/health
curl --noproxy '*' -6 -v http://localhost:8080/health
~~~

On Windows use `curl.exe` with the same flags. If `curl -4` works while `curl -6` fails, check `ss`/`Get-NetTCPConnection` for `127.0.0.1`, `::1`, and wildcard. A program listening only on IPv4 works when clients pick IPv4, yet fails when clients attempt IPv6.

### 7.2. IPv6 Wildcard Does Not Guarantee Serving IPv4

`[::]:8080` may be IPv6-only, or on some OS/socket configurations may accept IPv4-mapped connections into the IPv6 listener. Behavior depends on socket options like **IPV6_V6ONLY**, OS policy, and runtime framework; never read one `ss` line and assume dual-stack works.

A clear test checks both:

~~~bash
curl --noproxy '*' -4 -v http://127.0.0.1:8080/health
curl --noproxy '*' -6 -v 'http://[::1]:8080/health'
~~~

For remote clients, test the **server's actual IPv4 and IPv6 addresses**, including routes/firewalls per family. When testing literal IPv6 URLs, square brackets are required: `http://[2001:db8::10]:8080/`. Measurements against `::1` describe only the test machine's IPv6 loopback.

### 7.3. DNS Returning Multiple Addresses Can Cause Intermittent Symptoms

For example, `api.example.test` has both A and AAAA, yet the service binds only IPv4:

~~~text
DNS A     -> 192.0.2.10
DNS AAAA  -> 2001:db8::10
TCP LISTEN -> 0.0.0.0:8080 (IPv4)
~~~

A client choosing IPv4 connects if the network path permits; a client choosing IPv6 fails. Some clients use parallel/fallback logic, making symptoms inconsistent across devices, OSes, or networks.

Check **DNS A/AAAA**, the IP actually picked by the client, and listeners per family:

~~~bash
dig api.example.test. A
dig api.example.test. AAAA
sudo ss -ltnp
~~~

Use the same hostname and port when testing HTTP/TLS; do not simply switch to an IP literal for HTTPS and conclude a cert mismatch is a bind bug, because hostname/SNI changed.

## 8. Reverse Proxies, Containers, and NAT: Whose "localhost" Is It?

### 8.1. Loopback-Only Backend Can Be Intentional Design

A very common architecture:

~~~mermaid
flowchart LR
    C["External client<br/>HTTPS 443"] --> P["Reverse proxy<br/>192.0.2.10:443"]
    P --> B["Backend API<br/>127.0.0.1:8080"]
~~~

In a **same-host/same-network-namespace** setup, a reverse proxy accepts external connections and forwards to an API bound solely to `127.0.0.1:8080`. This can be **intentional security hardening**. If a client tries calling `192.0.2.10:8080` directly, failing to connect may be completely by design.

Identify the **published client entry point**. If HTTPS/443 returns `502 Bad Gateway`, inspect proxy logs and the **upstream address**. For instance, if the proxy points to `127.0.0.1:8080` while running inside a different container network namespace, the proxy's `127.0.0.1` is **not** the backend's loopback. The fix is pointing to the proper upstream address/service discovery per design, not blindly exposing every backend externally.

### 8.2. Docker: Two Distinct Bind Layers

In standard containers (without `--network host`), an app binding `127.0.0.1:8080` **inside the container** can only accept loopback connections inside that namespace. Publishing the port on the host does not automatically make that socket listen on the container's network IP.

Distinguish:

1. **Address the app binds inside the container:** `127.0.0.1`, `0.0.0.0`, container IP, etc.
2. **Host address/port published:** e.g., host loopback `127.0.0.1:8080` or wildcard `0.0.0.0:8080`.
3. **Path to container:** bridge/network, port mapping, firewall, and service names between containers.

Reference inspection commands:

~~~bash
# View published port mappings on the Docker host
docker ps --format 'table {{.Names}}\t{{.Ports}}'
docker port <container-name>

# Check listeners inside the container, if image includes ss
docker exec <container-name> ss -ltn
~~~

Example tests:

| App Inside Container | Host Publish | Expected Scope Result |
| --- | --- | --- |
| `127.0.0.1:8080` | `0.0.0.0:8080 -> 8080` | App can answer `localhost` **inside the container** but does not receive packets forwarded to the container's network IP |
| `0.0.0.0:8080` | `127.0.0.1:8080 -> 8080` | App serves on container IP; host publishes port only on host loopback per publish config |
| `0.0.0.0:8080` | `0.0.0.0:8080 -> 8080` | Bind and publish align to accept on permitted host IPv4s, still subject to firewall/route/NAT |

**Do not infer from `docker ps` that the app is listening:** it typically shows port mappings/config, not proof that the process opened a socket. Nor does binding `0.0.0.0` inside a container guarantee every external client can connect: host publishing, network policies, and firewalls still apply.

### 8.3. Kubernetes Pods and Services

In Kubernetes, containers **within the same Pod share a network namespace**, allowing them to communicate over Pod loopback when configured properly. Containers in **another Pod** cannot use `127.0.0.1` to reach this Pod; they must use Pod IP or Service DNS/IP per network policy.

Suppose an API listens only on `127.0.0.1:8080` in a Pod:

- `curl localhost:8080` from a container in the same Pod can succeed.
- Connecting to **Pod IP:8080** from another Pod or via a Kubernetes Service to the Pod IP will fail.
- `containerPort: 8080` in the manifest is mainly metadata/declaration; **it does not create a listening socket** in the process.

Verify using the listener table inside the right Pod, Pod IP, `Service targetPort`, selected endpoints, readiness/liveness probes, and `NetworkPolicy` if present. An HTTP probe targeting Pod IP differs from an `exec` probe calling `localhost` inside the container, so they can yield different results on the same URL.

### 8.4. VMs, VPNs, and Multiple Network Namespaces

Physical hosts, VMs, containers, and network namespaces each have **their own loopback addresses and interfaces**. If a process listens in one namespace while the investigator runs `ss` in the host namespace, no listener may appear even though the process is running. In VMs, NAT/port forwarding adds another boundary.

For services binding a VPN IP, if the tunnel drops or the IP changes, the app may fail to rebind the right address; check IPs present at startup, bind logs, and connection state. Here you must investigate interface lifecycle and listener restart/init mechanics rather than assuming "a firewall blocked the port."

## 9. Using Packet Capture to Distinguish Bad Bind from Filtering or Routing

When client tests time out or get refused and listener/config evidence isn't conclusive, a capture **at the right probe point** answers whether packets reached the host.

Linux example, on a server with interface `ens160`:

~~~bash
# Watch TCP/8080; stop after the needed test window
sudo tcpdump -ni ens160 'tcp port 8080'

# Measure loopback separately if needed, in the server's namespace
sudo tcpdump -ni lo 'tcp port 8080'
~~~

Capture only on hosts/paths you are authorized to administer, limiting duration and filters. Packet captures can contain sensitive operational data. On Windows, use organization-approved capture tools such as Wireshark or Windows tracing mechanisms; confirm the exact interface and direction being recorded.

### 9.1. Reading the TCP Sequence

~~~text
Client                         Server
  | ------ SYN  -------------> |
  | <----- SYN,ACK ------------ |  (server has listener and accepts handshake)
  | ------ ACK  -------------> |
  | ------ HTTP request ------> |
  | <----- HTTP response ------ |
~~~

Common patterns:

| Capture Evidence on Server | Possibilities to Investigate | Limitations |
| --- | --- | --- |
| No SYN arrives on right NIC during client attempt | Packet never reached probe point, arrived on another interface, prior route/NAT/ACL/drop, wrong capture filter | Cannot immediately pinpoint which router dropped it |
| SYN reaches NIC IP, server sends **RST** | May be no socket listening on that IP/port or an explicit reject policy | Firewalls/middleboxes can also generate RST; cross-check listeners/logs |
| SYN seen, no SYN-ACK/RST observed | Host filtering/drop, policy, or overload | Check firewall counters, kernel/driver logs, and capture limits |
| SYN/SYN-ACK seen, client fails to finish handshake | Return path, NAT, ACL, or network conditions may fail | Check captures at both ends and asymmetric routing |
| Handshake completes, HTTP returns 4xx/5xx | A component accepted and processed HTTP | Need proxy/app logs; do not conclude bad bind from an HTTP error |
| TCP succeeds, TLS fails | Protocol/certificate/SNI/TLS endpoint | Do not modify bind before proving relevance |

**RST is not absolute proof of "service not listening."** A firewall configured with REJECT or an intermediate device can emit RST. Combine **listener table + destination address + logs + packet flow**.

### 9.2. When Host Captures Still Do Not Show Enough

In containers or on machines with offload, virtual switches, overlays, or NAT, packet captures on individual interfaces may show only part of the journey or transformed packet headers. To verify which target is the final endpoint, compare **client, host ingress, container namespace, and application** captures with synchronized timestamps. Never conclude from a single vantage point showing no traffic.

## 10. Illustrative Diagnostic Scenarios

### Scenario A — API Binds Only Localhost After Deployment

**Symptom:** service was moved to `192.0.2.10`. On that host, `curl http://localhost:8080/health` returns HTTP 200; staff calling the server IP from another PC get `Connection refused`.

**Hypothetical evidence:**

~~~text
ip -br -4 addr       -> ens160: 192.0.2.10/24
ss -ltnp             -> 127.0.0.1:8080 LISTEN, pid=2140
curl 127.0.0.1:8080  -> HTTP 200
curl 192.0.2.10:8080 -> Connection refused
~~~

**Inference:** the backend listens on loopback, with no listener matching the NIC IP on that port in the inspected namespace. Before modifying, confirm whether the architecture intends clients to call port 8080 directly or only via a reverse proxy.

**Controlled fix:** if design requires direct LAN access, configure binding to the **designated LAN IP** or appropriate wildcard and enforce access control via firewall/authentication. After planned restart, re-verify `ss`, access from a PC, and the actual HTTP endpoint—not only "started" logs.

### Scenario B — Service Binds Correct LAN IP, DNS Points to Old VPN IP

**Symptom:** server has IPs `192.0.2.10` and `198.51.100.10`; API binds `192.0.2.10:8443`. One group of clients resolving `api.example.test` gets `198.51.100.10`, another gets `192.0.2.10`.

**Evidence:** `ss` shows only `192.0.2.10:8443` listening; calling the first IP succeeds on LAN while the second fails; checking resolvers reveals different A records by network.

**Inference:** there is a **mismatch between client-selected IP and bound address**. Confirm split-DNS/load-balancing policy: are both IPs supposed to serve the same service?

**Next test:** record the exact `hostname → IP` each client connects to, inspect DNS/route config, and determine whether the service needs to listen on the additional IP or DNS should be corrected per design. Do not switch to wildcard just to mask an uninvestigated DNS mistake.

### Scenario C — Container Answers Localhost, Fails via Published Port

**Symptom:** inside the container `curl 127.0.0.1:5000` succeeds. Host publishes TCP/5000, yet clients outside the host time out.

**Evidence:** inside the container the listener is `127.0.0.1:5000`; `docker port` shows mapping to host port 5000. No listener exists on the container network IP.

**Inference:** the app accepts only loopback **inside the container**, whereas forwarded traffic arrives at the container's network IP. This is a very direct explanation; still verify publish/firewall and prove by testing in the right namespace.

**Post-verification remediation:** in authorized environments, configure the app to bind `0.0.0.0` **inside the container** if it must receive via container network IP; restrict host exposure with publish IP, firewall, and auth per security requirements. Re-test via container IP, host port, and then from client.

### Scenario D — Wildcard Listener, Yet Another Network Still Times Out

**Symptom:** API binds `0.0.0.0:8080`, calling LAN IP on server returns 200, machines in same VLAN connect, machines over VPN time out.

**Evidence:** wildcard listener confirmed; SYN from VPN client does not appear on server interface during test, or VPN-boundary firewall drop counters increment at the exact timestamp.

**Inference:** **loopback-only does not fit**; VPN path, ACLs, or NAT are higher-value directions. Do not name a specific blocking firewall without verifying logs/flows.

**Next step:** check routes and ACLs for exact source/destination/port, compare captures on both ends, test TCP from another VPN machine under equivalent policy; do not alter an app that is already listening properly.

### Scenario E — IPv6 and IPv4 Produce Opposite Results

**Symptom:** some machines running `curl api.example.test:8080` succeed, others fail. Host publishes both A and AAAA.

**Evidence:** server has only `0.0.0.0:8080` and no IPv6 listener; from client `curl -4` to hostname succeeds while `curl -6` fails.

**Inference:** the service likely does not accept IPv6 on the DNS-published address. Inspect IPv6 routes/firewalls and address selection so the symptom isn't blamed entirely on DNS or TCP.

**Remediation:** if the service is designed to serve IPv6, add an IPv6 listener and matching policies; if IPv4-only, review AAAA publication after assessing dependencies. Test each IP family separately after changes.

### Scenario F — Host Proxy Works, Backend in Pod Fails

**Symptom:** public HTTPS URL returns 502; inside backend container `127.0.0.1:9000` returns 200.

**Evidence:** reverse proxy/ingress connects to **Pod IP:9000**, app in Pod listens only on `127.0.0.1:9000`; an `exec` readiness probe calling localhost succeeds.

**Inference:** network namespace differences and probe type can make a backend look "healthy" internally while refusing connections to Pod IP. Verify Service `targetPort`/endpoints, network policies, and exact Pod/namespace.

**Next step:** test from another Pod to Pod IP:9000 as authorized, check listeners in Pod and ingress logs; reconfigure bind address per architecture and ensure readiness reflects the **actual serving path**.

## 11. Common Interpretation Traps

| Hasty Conclusion | Why Incorrect or Insufficient | How to Verify |
| --- | --- | --- |
| "Process is running so the port must be open." | App may not have called `listen()`, bind failed, different port, or socket in another namespace | Inspect TCP LISTEN with exact PID, address, and port |
| "`curl localhost` returns 200 so LAN can connect." | Localhost traverses loopback, bypassing NIC IP and LAN path | Test from server to NIC IP and from another host |
| "`0.0.0.0` is the server IP clients should call." | Wildcard bind is not a valid remote destination address | Use actual server IP or appropriate hostname |
| "Listening on `::` surely supports IPv4." | Depends on `IPV6_V6ONLY` and runtime/OS | Test IPv4 and IPv6 separately |
| "Docker published the port so the app is listening." | Docker publish and app bind are two separate layers | Check both `docker port` **and** `ss` inside container |
| "Proxy's `127.0.0.1` reaches backend in another container." | Each namespace/Pod has its own loopback | Identify namespace and upstream IP/service |
| "`Connection refused` is always a bad bind." | Firewall REJECT or middlebox can return RST | Correlate listener table and SYN/RST captures |
| "Remote timeout is definitely a firewall." | Routes, NAT, ACLs, server overload, or return path can all time out | Compare local IP test, routes, logs, and dual-end captures |
| "HTTP 502 means the server isn't listening." | Frontend may listen normally while upstream is unhealthy | Check proxy logs and upstream connectivity |
| "Bound to `0.0.0.0` means every network can access." | Still restricted by firewall, policy, ACL, VLAN, NAT, and auth | Verify exact path, source IP, and port |
| "Changing to `0.0.0.0` is always the right fix." | May expose a wider access surface than intended | Confirm architecture; use specific IP/proxy/firewall appropriately |
| "No LISTEN on host means container isn't running." | Sockets in other namespaces do not necessarily show on host | Inspect inside exact container/Pod and network namespace |

## 12. Hands-On Lab Exercises

### Exercise 1 — Reproducing a Loopback-Only Service

**Conditions:** authorized lab machine or VM; pick a test directory **with no sensitive files** because Python's HTTP server can serve files in the current directory. Never run on a production host or exposed public port. Pick an unused port such as 8080.

In terminal A:

~~~bash
# Start a test HTTP server listening only on IPv4 loopback
python3 -m http.server 8080 --bind 127.0.0.1
~~~

In terminal B **on the same lab machine**:

~~~bash
ss -ltnp | grep ':8080'
curl --noproxy '*' -v http://127.0.0.1:8080/
~~~

Next, test the NIC's real IPv4 address from the lab machine and from another machine on the same test network. **Expected:** localhost succeeds, reaching the NIC IP cannot enter a `127.0.0.1`-only socket. Record the exact outcome (refused/timeout) as firewall settings can change the error message.

Stop the server in terminal A with **Ctrl+C**. In an isolated lab network when permitted to open the port to the test machine, run again:

~~~bash
# Use only in an isolated lab network with no sensitive data
python3 -m http.server 8080 --bind 0.0.0.0
~~~

Re-measure from loopback, NIC IP, and the second machine; compare results. **Do not treat receiving HTTP from the second machine as proof it is safe to deploy wildcard in production**; this test server is not intended for public content delivery.

On Windows, you can run `python -m http.server` (if Python is installed) and inspect with `Get-NetTCPConnection` and `curl.exe` as shown earlier. Outcomes depend on the lab machine's firewall configuration and the exact IP tested.

### Exercise 2 — Classifying from a Listener Table

Given three hypothetical machines:

~~~text
A: TCP LISTEN 127.0.0.1:9000
B: TCP LISTEN 192.0.2.11:9000
C: TCP LISTEN [::1]:9000
~~~

Predict which connections **can** succeed considering bind scope alone:

| Test | A | B | C |
| --- | --- | --- | --- |
| From same machine to `127.0.0.1:9000` | Possible | No per given listener | No per given listener |
| From same machine to NIC IP `192.0.2.11:9000` | No per given listener | Possible | No per given listener |
| From same machine to `[::1]:9000` | No per given listener | No per given listener | Possible |
| From another machine to NIC IP `192.0.2.11:9000` | No per given listener | Possible, if route/firewall allow | No per given listener |

**Answer explanation:** "Possible" does not guarantee HTTP succeeds; it only means the destination address matches the described listener. Machine A lacks an IPv4 NIC listener; B only has a specific IP listener; C has only IPv6 loopback. Assumes no proxy/NAT and only the stated listeners exist.

### Exercise 3 — Distinguishing Bad Bind from Firewall

A server shows:

~~~text
ss: LISTEN 0.0.0.0:8080
On server, curl 192.0.2.10:8080/health: HTTP 200
Client VLAN 10 to 192.0.2.10:8080: HTTP 200
Client VLAN 20 to 192.0.2.10:8080: TCP timeout
Firewall log: deny src=VLAN20 dst=192.0.2.10 dport=8080
~~~

**Question:** will changing the API bind to `127.0.0.1` help? Which fault domain has the strongest evidence?

**Hint:** no. The listener already matches the IPv4 NIC and another client succeeds. The deny log matching the exact VLAN 20 flow points directly to firewall policy as the primary investigation path. Propose reviewing the rule per business requirements and re-testing after an authorized change, rather than narrowing the listener to loopback.

### Exercise 4 — IPv6 and DNS

DNS for `app.example.test` has A `192.0.2.10` and AAAA `2001:db8::10`; the TCP listener on the server is only `0.0.0.0:8443`. A client preferring IPv6 gets a TCP error, while an IPv4 client succeeds.

**Task:** provide two confirmation measurements and two architecture-dependent remediations.

**Hint:** check A/AAAA and which IP the client actually used; test `curl -4`/`curl -6` separately to the same hostname/port; check `ss` and IPv6 routes/firewalls. If designed to serve IPv6, add an IPv6 listener and policy; if the service is IPv4-only, adjust AAAA publication after evaluating dependencies. Never disable IPv6 system-wide from a single symptom.

### Exercise 5 — Distinguishing Reverse Proxy and Container Backend

A reverse proxy on host A exposes HTTPS/443. Backend B runs inside a container, listening only on `127.0.0.1:5000`. The proxy points to container IP B:5000 and returns HTTP 502.

**Task:** explain why `curl localhost:5000` inside B succeeds while the proxy cannot reach B; name three observation points.

**Hint:** B's loopback exists only in B's namespace, whereas the proxy connects to B's container IP. Inspect listeners in container B, upstream address/port on the proxy, proxy logs, and packet flow. The right fix depends on design: configure the backend to accept connections on the appropriate container IP or use a shared-namespace proxy mechanism; then verify from the proxy location and via the public URL.

## 13. Socket Bind Incident Record Template

~~~text
Incident ID:
Symptom/URL and user impact:
Test source (machine, network/VLAN/VPN) and timestamp (timezone):
Designed target (hostname, IP, port, TCP/UDP, IPv4/IPv6):
Actual IP addresses on server/container/Pod:
Network namespace, VM/container, proxy/NAT/forwarding layer involved:
DNS A/AAAA and IP the client actually picked:
Listener: local address, local port, family, protocol, state, PID/process:
Service startup/bind logs and timestamps:
Server -> 127.0.0.1 / ::1 (result, timestamp):
Server -> NIC IP (result, timestamp):
Other client -> NIC IP:port (result, timestamp):
TCP SYN/SYN-ACK/RST, firewall flows, and capture point (if any):
HTTP/TLS: status, request ID, phase timings (if TCP works):
Control comparison (other host/replica/address/proxy):
Verified observations:
Priority hypothesis and evidence:
Unproven aspects, alternative possible causes:
Next discriminating test:
Approved change and access-restriction controls:
Post-change readback/re-test and measurement scope:
~~~

To make incidents reproducible by others, do not write only "opened port 8080 and it still fails." Record **who** connected, **to which IP**, **which socket** was listening, and **which namespaces/proxies the traffic traversed**. For HTTPS traffic, include hostname/SNI, because testing with an IP literal can change certificate checks and proxy backend selection.

## 14. Takeaways

- **Loopback (`127.0.0.1`, `::1`)** serves only within its corresponding network namespace; **IPv4 wildcard (`0.0.0.0`)** accepts on eligible local IPv4s; **IPv6 wildcard (`::`)** requires separate verification of IPv4 support.
- A running process or `localhost` returning HTTP 200 **does not prove** other machines can reach the service. Inspect **LISTEN address + port + PID** and compare all three paths: loopback, NIC IP, and remote client.
- When the listener matches yet clients still time out or are refused, shift to firewalls, routes, NAT, VPNs, containers, policies, and packet captures; when TCP works but HTTP/TLS fails, investigate those layers accordingly.
- **A backend binding only loopback can be proper design** when a reverse proxy in the same namespace reaches it; fix the actual service exposure point rather than opening wildcard to every interface blindly.
- Tie every conclusion to **destination address, IP family, network namespace, timestamp, and measured evidence**. Only change bind settings or connection policies once a specific cause and intended access scope are confirmed.

Effective diagnostics mean proving **whether the address the client actually connects to matches the address the service listens on**, then using logs and packet flows to rule out downstream components. This finds the true cause instead of guessing at DNS, firewall, or application changes.
