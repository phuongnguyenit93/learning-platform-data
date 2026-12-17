# Identifying Services Listening on Only One Address Family

An internal API named `api.lab.test` is published with both A and AAAA records. User A connects fine, while User B's connections stall and time out; a network engineer runs `ping` over IPv4, sees replies, and concludes "the network has no errors." Meanwhile on the server, seeing a line `LISTEN [::]:443` leads someone else to assert the application listens on **both address families**. Both conclusions can be wrong: **publishing a DNS record does not create a listening socket**, and an IPv6 socket bound to `::` may or may not accept IPv4 connections depending on socket options and the operating system.

This lesson belongs to the **IPv6 and Dual-Stack** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is to practice diagnosing from symptoms and impact scope through DNS, IP, routing, TCP, TLS, and HTTP using controlled comparison tests, socket inspection, packet captures, and logs—without altering bindings, DNS, or firewalls just because one command fails.

> **Example scope:** `api.lab.test`, `app.lab.test`, IPv4 `192.0.2.10`, `198.51.100.20`, and IPv6 `2001:db8:100::10` are documentation-reserved names/addresses. `127.0.0.1` and `::1` are real loopbacks for their respective families. All logs and test outputs in this lesson are **simulated**; when practicing, use authorized hosts and ports. Configuration commands or listener code snippets are for lab use only—never run them against production services without approval.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the difference between **IPv4-only**, **IPv6-only**, and **dual-stack** across every layer: host, DNS, route, socket, firewall, proxy, TLS, and application.
2. Recognize `AF_INET` and `AF_INET6` sockets and bind addresses `0.0.0.0`, `127.0.0.1`, `::`, `::1`, and interface-specific addresses.
3. Understand the exact role of `IPV6_V6ONLY` and **IPv4-mapped IPv6 addresses** (`::ffff:192.0.2.10`); know why `[::]:443 LISTEN` **is not enough** to conclude whether IPv4 is accepted.
4. Correlate **A/AAAA** records, addresses actually selected by the app, address-selection order, and **Happy Eyeballs** without confusing DNS with listening state.
5. Use `ss`, `netstat`, `lsof`, `Get-NetTCPConnection`, `Resolve-DnsName`, `curl -4/-6`, `Test-NetConnection`, `tcpdump`, and logs to verify each hypothesis.
6. Distinguish **missing listener** from **firewall DROP/REJECT**, missing IPv6 routes, wrong IPv6 scope, TLS SNI/certificate errors, or HTTP virtual-host mismatches.
7. Build a source × address-family × endpoint matrix, formulate bounded conclusions, and run regression checks after approved changes.

## 2. Dual-Stack Does Not Automatically Mean "Service Listens on Both IPv4 and IPv6"

A host can have IPv4, IPv6, default routes, and DNS resolvers for both families, while a **process** binds a socket to only one address family. Conversely, a service may open both listeners while the network/firewall allows traffic to reach only one family. Separate **each layer**:

| Layer | IPv4 Support Condition | IPv6 Support Condition | Where Single-Layer Inspection Goes Wrong |
|---|---|---|---|
| Interface/host | Has IPv4 address and route | Has matching IPv6 address and route | Host having IPv6 does not mean the app bound IPv6 |
| DNS | A record for FQDN | AAAA record for FQDN | DNS publishing does not check whether the service is listening |
| Process/socket | `AF_INET` listener or suitable dual-mode IPv6 | `AF_INET6` listener | `LISTEN` does not guarantee firewalls let connections reach it |
| OS routing/firewall | v4 TCP path and v4 policy | v6 TCP path, ND, and v6 policy | TCP timeouts can still occur even with an open listener |
| LB/reverse proxy | Public v4 VIP/listener | Public v6 VIP/listener | Proxy may be dual-stack while backend is v4-only |
| TLS/HTTP | Valid SNI, cert, Host/path | Valid SNI, cert, Host/path | Successful TCP connect can still fail TLS/HTTP |
| Client | Can pick A and use IPv4 | Can pick AAAA and use IPv6 | A client may silently fall back to the other family |

### 2.1. Diagram Separating the Hops

```text
                         api.lab.test
                           /       \
                    A 192.0.2.10   AAAA 2001:db8:100::10
                         |             |
Client A -- picks IPv4 ->+             |
Client B -- picks IPv6 ----------------+
                         |             |
                    Routing/firewall per family
                         |             |
              Server TCP/443:  [AF_INET?] [AF_INET6?]
                         \             /
                       TLS termination / HTTP app
```

**The symptom "A works, B fails" does not prove B used IPv6.** B may use a proxy, a different DNS view, a different source VLAN, a different TLS session, or a different destination address. Record the **actual remote IP, local/source IP, protocol, and timestamp** of the test.

### 2.2. "Dual-Stack Host," "Dual-Stack Listener," and "Dual-Stack Service"

- **Dual-stack host:** the host can use both IPv4 and IPv6 at the network level; says nothing about a specific process.
- **Dual-stack listener:** an endpoint can accept connections from both families, via **two separate sockets** or **one dual-mode IPv6 socket** where supported by the OS.
- **End-to-end dual-stack service:** clients on both families actually traverse the full path to the application (DNS, routing, policy, listener, TLS, HTTP, and dependencies) with expected outcomes.

When reporting, write "`TCP/443 from client C1 to IPv4 192.0.2.10 completed`" rather than "server dual-stack OK" if IPv6 has not been tested under matching conditions.

## 3. Bind Address: Which Interface and Which Family Is Listening?

### 3.1. Wildcard Addresses Differ from Specific Addresses

| Displayed Local Address | Family | Typical Bind Meaning | What You **Must Not** Conclude |
|---|---|---|---|
| `0.0.0.0:443` | IPv4 | IPv4 wildcard; listens on applicable local IPv4 addresses | That IPv6 is also open |
| `127.0.0.1:443` | IPv4 | IPv4 loopback on that host only | That other machines can reach it |
| `192.0.2.10:443` | IPv4 | One specific IPv4 address on host/namespace | That all IPv4 interfaces are served |
| `[::]:443` | IPv6 | IPv6 wildcard; **may** accept IPv4-mapped if dual-mode allowed | Definitely IPv6-only or definitely dual-stack |
| `[::1]:443` | IPv6 | IPv6 loopback only | That IPv4 `127.0.0.1` or external IPv6 can connect |
| `[2001:db8:100::10]:443` | IPv6 | Specific IPv6 address | That other IPv6 addresses on the host are accepted |
| `[fe80::...%iface]:443` | IPv6 link-local | Link/interface scope (zone index if needed) | That it is reachable across the Internet |

`0.0.0.0` and `::` are **wildcard addresses used for binding**, not destination addresses for external clients to dial. Any wildcard bind remains governed by **network namespace/container, bind options, firewall, interface, and routing**.

### 3.2. An IP Literal and an FQDN Are Not Equivalent Tests

```text
https://api.lab.test:443
https://192.0.2.10:443
https://[2001:db8:100::10]:443
```

The three URLs differ in **hostname validation, TLS SNI, and HTTP Host**, not just address family. For HTTPS, keep the FQDN intact and pin IPv4/IPv6 using tools supporting `--resolve` to compare IP paths accurately while still validating certificates for the service name.

If the app issues an HTTP redirect to another hostname, the first connection succeeding does not prove the final URL succeeds. Track destinations/hostnames at every hop, not just the first status code.

### 3.3. Binding Loopback vs. Binding All Addresses Are Different Issues

A server started with development defaults may bind `127.0.0.1` or `::1`. `curl http://localhost:18080` works locally while remote machines time out or get connection refused. This is not automatically an IPv6 dual-stack issue; it may simply be **local scope**. Identify the listener address before proposing a switch to wildcard, because exposing a service across all interfaces changes the **attack surface** and requires proper ACLs/firewalls.

## 4. `AF_INET6`, `IPV6_V6ONLY`, and IPv4-Mapped: The Most Important Exception

### 4.1. Two Strategies for Supporting Both IPv4 and IPv6

**Strategy A — two independent sockets:**

```text
Socket #1: AF_INET   bind 0.0.0.0:443   -> IPv4 clients
Socket #2: AF_INET6  bind [::]:443      -> IPv6 clients (IPV6_V6ONLY=1)
```

**Strategy B — one dual-mode IPv6 socket when supported by the OS:**

```text
Socket #1: AF_INET6 bind [::]:443
           IPV6_V6ONLY=0
           -> IPv6 clients, plus IPv4 represented as ::ffff:a.b.c.d
```

Not every platform, framework, container, or socket API shares the same default. Many applications set options **per socket**, regardless of OS-wide sysctl defaults; thus a `tcp6 LISTEN :::443` line in `netstat` does not by itself tell whether IPv4 is accepted.

### 4.2. IPv4-Mapped IPv6 Address Is a Representation, Not a New IPv6 Internet Route

Suppose a server accepts a TCP connection from IPv4 client `192.0.2.55` on a dual-mode IPv6 socket; an API may log the peer address as:

```text
::ffff:192.0.2.55
```

This is an **IPv4-mapped IPv6 address**: a way of representing an IPv4 address inside an IPv6/socket API structure. It does not mean IPv4 packets turned into IPv6 packets on the wire. When troubleshooting or writing ACLs, verify whether middleware normalizes `::ffff:192.0.2.55` and `192.0.2.55` consistently.

### 4.3. Practical Verification Rules

1. Inspect **sockets in LISTEN** and their local bind addresses.
2. Inspect the **socket's `IPV6_V6ONLY` value** if tools/APIs expose it; the OS may only show a system default rather than per-socket state.
3. Test **real IPv4 connections** and **real IPv6 connections** from a host/source with valid routing.
4. Correlate **server accept/logs** with client TCP handshakes and remote-address family.
5. Check firewalls/routing when one test fails rather than changing socket code prematurely.

A service can display a single `tcp6 LISTEN` line yet **still accept IPv4** via a dual-mode socket. Conversely, it can show `[::]:443` with `IPV6_V6ONLY=1`, in which case **it does not accept IPv4 on that socket**.

### 4.4. Limits That Must Not Be Overlooked

- `IPV6_V6ONLY=1` on an `AF_INET6` socket disables accepting IPv4-mapped connections on that socket; the app may simultaneously open a separate **`AF_INET` socket**.
- `IPV6_V6ONLY=0` only enables dual-mode where supported; it **does not** open IPv4 firewalls or create routes.
- Two independent sockets vs. one dual-mode socket can hit **port/bind conflicts** depending on address, bind order, and OS options; if startup fails with `Address already in use`, find which socket already holds the port before editing.
- An OS supporting dual-mode does not guarantee every framework creates dual-mode sockets by default; inspect the runtime, app config, and actual connections.
- On Linux, `net.ipv6.bindv6only` is only a **system-wide default when a socket does not set it explicitly**, not a measurement of each socket's state.

## 5. DNS A/AAAA and Client Address Selection

### 5.1. DNS Publishes Addresses, Not Socket State

```text
api.lab.test.   A     192.0.2.10
api.lab.test.   AAAA  2001:db8:100::10
```

Resolvers return both addresses without knowing whether `192.0.2.10:443` has an `AF_INET` socket or `2001:db8:100::10:443` has an `AF_INET6` socket. A/AAAA records and listener reachability must be checked **independently**.

| Client DNS Result | Valid Inference | Insufficient Inference |
|---|---|---|
| Only A | Queried view does not publish IPv6 | That the process lacks an IPv6 listener |
| Only AAAA | View publishes IPv6 | That every IPv6 network can reach it |
| Both A and AAAA | Client may pick either | That the server definitely accepts both |
| Two sources get different DNS answers | Possibly split DNS, CDN, resolver/cache/DoH | That the same FQDN always means the same IP |
| AAAA synthesized by DNS64 | Likely using NAT64 to an IPv4 backend | That the backend definitely binds `AF_INET6` |

### 5.2. Address Selection and Happy Eyeballs

Clients can rank addresses by policy (e.g., RFC 6724 principles) and browsers can stagger IPv4/IPv6 via **Happy Eyeballs**. Thus a successful HTTPS connection to an FQDN **does not prove IPv6 works**; the client may have fallen back to IPv4. Likewise, a slow connection is not necessarily caused by IPv6, as DNS, proxies, TLS, or backends also cause slowness.

**Required control test:** From the same host, force `-4` and `-6` against the same FQDN, keeping TLS verification and HTTP path constant. Then test the FQDN without forcing a family and log the actual remote IP. An SDK lacking fallback can fail while browsers work seamlessly.

### 5.3. `localhost` and DNS64/NAT64

`localhost` can resolve to both `127.0.0.1` and `::1`; running `curl http://localhost:18080` alone does not tell which family was chosen. On an IPv6-only network using DNS64/NAT64, a synthesized AAAA can route to an **IPv4-only backend** via a translation gateway: client IPv6 success does not prove the backend has an `AF_INET6` listener. Always record translators/proxies and actual backend IPs.

## 6. Diagnostic Procedure and Control Matrix

1. **Lock down symptoms:** source/VLAN/VPN, app, FQDN, A/AAAA, actual selected IP, TCP/UDP port, timestamp, connect/TLS/HTTP error.
2. **Choose equivalent tests:** same FQDN, SNI, HTTP path, cert policy, timestamp; force IPv4 and IPv6 to separate families.
3. **Inspect listeners on the exact endpoint:** local bind address, family, PID/process, network namespace, LB/proxy frontend, and `IPV6_V6ONLY` if visible.
4. **Verify reachability:** check IPv6 route/firewall, whether SYN arrives at the server, and whether RST or SYN-ACK returns. Timeouts alone do not prove a missing listener.
5. **Check TLS/HTTP:** if TCP connects yet cert fails or HTTP returns 404/503, traffic reached an endpoint; do not call it "not listening on IPv6."
6. **Conclude and post-check:** modify DNS/binding/firewall only per evidence and approval, re-testing both families before and after.

| Source \ Endpoint | IPv4 `192.0.2.10:443` | IPv6 `[2001:db8:100::10]:443` | Auto FQDN |
|---|---|---|---|
| C1 dual-stack VLAN10 | HTTP 200 | TCP RST | HTTP 200 via IPv4 |
| C2 dual-stack VLAN20 | HTTP 200 | TCP RST | HTTP 200 via IPv4 |
| C3 IPv6-only no NAT64 | N/A | TCP RST | Fails |

**Simulated table:** IPv4 OK / IPv6 RST across multiple sources suggests **missing IPv6 listener or active reject at destination**. If IPv6 sees TCP timeouts, check routing and firewalls first. If C1 uses a proxy, "FQDN OK" may reflect the proxy rather than a direct connection to the origin.

Record each cell in detail:

```text
Time:      2026-12-08T09:10:00+07:00
Source:    C1, VLAN10, direct (no proxy)
FQDN:      api.lab.test
Resolved:  A 192.0.2.10, AAAA 2001:db8:100::10
Test:      HTTPS GET /health, forced IPv6 TCP/443, SNI api.lab.test
Result:    3/3 connection refused
Capture:   SYN reaches server, server host sends RST (simulated)
Listener:  AF_INET 0.0.0.0:443, no AF_INET6 :443 in target namespace
Conclusion:  For this process/port, IPv6 listener absent
Limit:     Other LB nodes, UDP/443, HTTP routes not checked
```

## 7. Linux: Inspecting Sockets and Testing Each Family

### 7.1. Read Actual Sockets Instead of Guessing from Hostnames

```bash
# Inspect LISTEN sockets on the host/namespace running the service
sudo ss -lntp
sudo ss -lntp -4
sudo ss -lntp -6

# If lsof is available
sudo lsof -nP -iTCP -sTCP:LISTEN

# Addresses/routes and default IPV6_V6ONLY (read-only)
ip -br addr
ip -4 route
ip -6 route
sysctl -n net.ipv6.bindv6only
```

`ss` filters sockets by family and shows local address/PID; missing PIDs may indicate insufficient privileges. A `tcp6 [::]:443 LISTEN` line **does not prove** IPv4 is excluded or accepted, because the application may set `IPV6_V6ONLY` per socket. `net.ipv6.bindv6only` is only the **default** for sockets that do not override it.

`ip -6 route` reflects the observed host's routing, not the client's end-to-end path. A process may listen cleanly on `AF_INET6` while IPv6 firewalls or client return paths fail.

### 7.2. Test Local Loopbacks Separately

```bash
# On a lab machine running an HTTP listener on 18080
curl -v --connect-timeout 3 http://127.0.0.1:18080/
curl -g -v --connect-timeout 3 'http://[::1]:18080/'
```

`localhost` succeeding alone does not prove both `::1` and `127.0.0.1` work. Note that binding `::1`/`127.0.0.1` permits **loopback only**, not remote client access.

### 7.3. Keep Name and SNI When Pinning IPs; Keep TLS Verification On

```bash
# Same FQDN/path, different destination IP family
curl -4 -v --connect-timeout 5 --max-time 15 \
  --resolve api.lab.test:443:192.0.2.10 \
  https://api.lab.test/health

curl -6 -v --connect-timeout 5 --max-time 15 \
  --resolve 'api.lab.test:443:[2001:db8:100::10]' \
  https://api.lab.test/health

# Test FQDN with auto family selection to compare real fallback behavior
curl -v --connect-timeout 5 --max-time 15 \
  https://api.lab.test/health
```

If a forward proxy is present, `--resolve` on the client may not determine the origin IP; inspect `curl -v`, proxy configuration, and captures. `curl -6` failing due to **no IPv6 route on the client** is completely different from the server not listening. Never use `--insecure` to turn a TLS failure into a "success."

### 7.4. Distinguish Processes and Network Namespaces

The host may show a reverse proxy's `LISTEN` socket, while a container/Kubernetes backend binds only IPv4 on another port. Each namespace has its own socket and routing tables. Verify which server actually terminates the endpoint, port mappings, ingress services, and TLS termination; never judge whether a backend is IPv6-only or dual-stack solely from host-namespace sockets.

## 8. Windows: `Get-NetTCPConnection` and Per-Family `curl`

### 8.1. Inspecting Listeners/PIDs

```powershell
Get-NetTCPConnection -State Listen |
  Select-Object LocalAddress, LocalPort, OwningProcess, State |
  Sort-Object LocalPort, LocalAddress

# PID from output when privileged to inspect processes
Get-Process -Id 2101

netstat -ano -p tcp
netstat -ano -p tcpv6
```

`0.0.0.0:443` represents IPv4 wildcard; `[::]:443` represents IPv6 wildcard yet **does not reveal the socket's `IPV6_V6ONLY`/DualMode state**. With IIS/HTTP.sys, the TCP listener may belong to the kernel/system process rather than directly to the worker app; separate frontend from backend.

### 8.2. DNS, Addresses, and TCP Connectivity

```powershell
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv4
Get-NetIPAddress -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6

Resolve-DnsName -Name api.lab.test -Type A
Resolve-DnsName -Name api.lab.test -Type AAAA

# TCP connect only: does not test TLS/HTTP
Test-NetConnection -ComputerName 192.0.2.10 -Port 443 -InformationLevel Detailed
Test-NetConnection -ComputerName '2001:db8:100::10' -Port 443 -InformationLevel Detailed

# If current curl.exe build supports --resolve
curl.exe -4 -v --resolve "api.lab.test:443:192.0.2.10" https://api.lab.test/health
curl.exe -6 -v --resolve "api.lab.test:443:[2001:db8:100::10]" https://api.lab.test/health
```

`TcpTestSucceeded=True` proves only TCP connect to that IP/port succeeded, not app TLS/HTTP. `curl.exe` may use a different trust store and proxy configuration than browsers/.NET/Java. If one family fails because the client lacks a route, do not log "listener absent"; log the earliest failing stage.

Windows Sockets/.NET can enable **DualMode** on an IPv6 socket, allowing IPv4-mapped connections where supported. Never guess from OS version names instead of checking **actual sockets, app config, and direct tests**.

## 9. Packet Capture: SYN, SYN-ACK, RST, and ICMPv6

### 9.1. Network Indicators Before Concluding a Missing Listener

```text
IPv6 client [2001:db8:200::55]:53124    Server [2001:db8:100::10]:443
SYN  ----------------------------------------------------->
     <---------------------------------------------- SYN-ACK
ACK  ----------------------------------------------------->
TLS ClientHello ------------------------------------------>
```

If SYN reaches a host with an IPv6 address that has no listener on the destination port, the host may emit **TCP RST** in unfiltered environments. However, a firewall can actively `REJECT` with RST, or an LB/IPS may emit RST on the server's behalf. **Do not infer root cause from client-side RST alone**; correlate timestamps, IPs/MACs, server captures, and socket tables.

| Observed at Client | What Is Already Known | Additional Check Needed |
|---|---|---|
| `ECONNREFUSED`, TCP RST | Some device actively refused | Who emitted RST, listener, firewall REJECT |
| Repeated SYN, no reply | TCP timeout | Route, ACL DROP, ND, return path, captures |
| Complete SYN/SYN-ACK/ACK | TCP connected on tested family | TLS, HTTP, backend |
| ICMPv6 Destination Unreachable | Network error with specific type/code | Source, quoted flow, route/policy |
| TLS alert/cert error | Reached TLS endpoint | SNI, cert/SAN, trust, clock |
| HTTP 401/403/404/503 | Reached an HTTP responder | Identity, proxy, virtual host, upstream |

### 9.2. Packet Capture on Linux

```bash
# Capture on the actual interface; e.g., eth0 and lab port 443
sudo tcpdump -ni eth0 -tttt -vv -c 150 \
  '(ip and tcp port 443) or (ip6 and tcp port 443)'

# IPv6 TCP and ICMPv6 (ND, unreachable, Packet Too Big if relevant)
sudo tcpdump -ni eth0 -tttt -vv -c 150 \
  'ip6 and (tcp port 443 or icmp6)'
```

Capturing on `eth0` can miss traffic if the service runs in a container, VRF, veth, VPN, or behind an LB. Inspect source/dest IP, TCP ports/flags, timestamps, and capture point. The sender not seeing SYN-ACK **does not determine** whether the receiver saw SYN; measure on both sides.

```text
09:00:01.100 Client: SYN IPv6 -> [2001:db8:100::10]:443
09:00:01.104 Server ingress: same SYN arrives
09:00:01.105 Server egress: RST,ACK
09:00:01.107 Client ingress: receives RST
09:00:01.200 Server ss -4: 0.0.0.0:443 LISTEN
09:00:01.200 Server ss -6: no TCP/443 listener
```

This simulated dataset supports concluding **the host was not accepting IPv6 TCP on port 443 during the test window**, provided host firewall REJECT rules are ruled out. If captures drop packets due to mirroring/offload/wrong interface or clock skew, lower confidence accordingly.

### 9.3. When IPv6 Neighbor Discovery Fails

IPv6 Neighbor Solicitation/Advertisement (ICMPv6) resolves neighbors on the link. Blocking essential ICMPv6 can prevent packets from reaching the server **even when an IPv6 listener exists**. If SYN never arrives at the host, inspect IPv6 address/route, neighbor state, RA/ND, zone, and firewalls before changing bind configuration.

## 10. IPv6 Address Scope and Path to the Listener

| Address Type | Example | Meaning |
|---|---|---|
| Loopback | `::1` | Host-local only; cannot serve as a global endpoint |
| Link-local | `fe80::1%eth0` (illustrative) | Link-scoped; may require zone/index |
| Global unicast | `2001:db8:100::10` (doc range) | Needs real address, routing, and security policy |
| Unique local | `fd00:10::10` | Internal IPv6; not publicly routable by default |
| IPv4-mapped | `::ffff:192.0.2.10` | IPv4 representation in dual-mode APIs/sockets |

An app binding `::1` and serving local IPv6 fine does not mean remote clients can connect. An app binding `[::]:443` on a host with a global IPv6 still cannot serve remote clients if IPv6 default routes, firewalls, or return paths are wrong.

### 10.1. Separating Across Measurement Points

1. On the server: check valid IPv6 address, DAD/tentative state, local sockets, and bind addresses.
2. From a same-subnet client: test the server's IPv6, recording source IP and SYNs.
3. From an off-subnet client: test the same IP/port/SNI to separate route/ACL from listener.
4. Check the server's return IPv6 route; never cite IPv4 routes as proof for v6.
5. Verify essential ICMPv6 Neighbor Discovery/Packet Too Big as needed; never block all ICMPv6 "for security."

**RST vs. timeout:** an absent listener commonly generates RST, whereas a firewall `DROP` typically causes timeout; a firewall `REJECT` can simulate RST. Exceptions always exist, so confirm **which exact device emitted the reply**.

## 11. Reverse Proxies, Load Balancers, and Containers: Pinpoint Which Hop Listens

### 11.1. Dual-Stack Frontend, IPv4-Only Backend

```text
Public DNS:
  A    192.0.2.10
  AAAA 2001:db8:100::10
            |
       Load balancer
  Frontend: IPv4 + IPv6
            |
        IPv4 TCP/8080
            |
       Backend 10.20.0.20
       Listener: 0.0.0.0:8080
```

A public service can be **dual-stack** even when the backend process binds IPv4-only. If `curl -6` to the VIP receives HTTP 502/503, that is not proof the frontend lacks an IPv6 listener; inspect proxy→backend logs. Conversely, if the backend listens on both families while the LB publishes only A and an IPv4 listener, IPv6 clients still cannot connect directly.

### 11.2. Containers/Namespaces and Port Publishing

A containerized process may bind `0.0.0.0:8080` while the host publishes `[::]:443` via userland proxy/NAT; or the host publishes IPv4-only even though the container has `AF_INET6`. Docker, Kubernetes, service meshes, and cloud LBs maintain **multiple separate socket and NAT/forwarding tables**.

Per-hop diagnostic workflow:

1. Record which **host/VIP IP:port** the client connects to.
2. Inspect the listener/frontend on the exact host and namespace.
3. Check the mapping/policy from frontend to upstream IP:port.
4. Measure upstream connections and logs using the actual family used.
5. Compare IPv4/IPv6 end-to-end with identical TLS SNI and HTTP request/path.

Never switch a bind from loopback to wildcard or public port publishing just because a container works locally: opening a new listener can expose the service externally unintended.

### 11.3. TLS/HTTP Virtual Hosts Differ from Listeners

An LB may listen on both IPv4 and IPv6 while mapping each frontend to a different pool. If IPv4 gives HTTP 200 and IPv6 gives HTTP 503, inspect request IDs, VIP listeners, upstream pools, and deployments. If TCP succeeds on both yet IPv6 gets a certificate hostname mismatch, inspect cert/SNI/ALPN and the TLS terminator; **do not write "IPv6 port closed."**

## 12. Symptoms That Look Like a Single-Family Listener Fault But Are Not

| Symptom | Well-Founded Hypothesis | Next Check |
|---|---|---|
| AAAA exists, v6 connect times out, host `ss -6` shows LISTEN | v6 routing/firewall/ND/return path | Two-sided SYN, policy, route, ND |
| No AAAA, host has IPv6 listener | DNS not yet advertising IPv6 | DNS views and publication request |
| v6 SYN reaches server, host sends RST, no v6 LISTEN | App did not bind `AF_INET6` | Process/PID/bind options, host firewall |
| v6 SYN reaches server, firewall logs REJECT | Filter actively rejecting | IPv6 ACL/zone before changing app |
| IPv4 OK, v6 TCP OK yet TLS error | TLS policy/cert/SNI | Verify error, SAN, chain, clock |
| IPv4 OK, v6 TCP+TLS OK yet HTTP 404 | Virtual host/route | HTTP Host, path, app logs |
| Both families have sockets, FQDN is slow | Client selection/fallback/proxy | Actual remote IP and timeline |
| IPv6 `::1` OK, global IPv6 unreachable | Loopback bind or route/filter | Bind address and capture |
| Windows `Get-NetTCPConnection` `::` yet v4 fails | `IPV6_V6ONLY` or v4 firewall | v4 TCP test and socket config |
| IPv6 TCP/443 OK, UDP/443 no reply | Different UDP/QUIC service/policy | UDP listener and valid request |
| IPv6-only client reaches IPv4 backend via NAT64 | Translation/proxy, not v6 backend | DNS64 AAAA, NAT64 logs |
| Host IPv6 address is link-local only | Lacks global address/route | IPv6 scope, RA, ULA/global |

Tag results as **FAIL-DNS**, **FAIL-ROUTE**, **FAIL-TCP**, **FAIL-TLS**, **FAIL-HTTP**, or **UNKNOWN** according to the first failing step. An HTTP `403` is an application/policy response, not proof the socket is closed.

## 13. TCP and UDP Must Be Checked Independently

`ss -lntp` checks **TCP LISTEN**, while `ss -lnup` lists bound UDP sockets. UDP **has no TCP SYN/SYN-ACK**; an unanswered datagram may reflect a silent app, firewall drop, invalid protocol payload, or missing UDP socket.

```bash
sudo ss -lnup -4
sudo ss -lnup -6

# HTTP/3 support depends on curl build and destination service
curl -V

# When lab endpoint supports HTTP/2/TCP and HTTP/3/QUIC
curl --http2 -4 -v https://api.lab.test/health
curl --http3-only -6 -v https://api.lab.test/health
```

`--http3-only` does not fall back to TCP when supported by the build; if the endpoint lacks HTTP/3, the test does not apply. Never use Windows `Test-NetConnection -Port 443` to claim QUIC/UDP443 is listening. Use a real protocol client, read server logs, and verify IP family and UDP port.

Similarly, an `AF_INET6` UDP socket bound to `::` can involve IPv4-mapped behavior in some implementations; check `IPV6_V6ONLY`/dual-mode and real traffic rather than guessing from output labels.

## 14. Safe Lab: Proving `IPV6_V6ONLY` in a Small Server

**Goal:** Distinguish an IPv6-only socket from a dual-mode IPv6 socket without modifying sysctls or production firewalls. Run on an **isolated lab machine** with Python 3 and IPv6 enabled. Use an unused high port `18080`.

### 14.1. Illustrative Python Code (Not Executed Here)

```python
import socket

PORT = 18080
V6_ONLY = True  # True: IPv6 only; False: request dual-mode if OS supports it

with socket.socket(socket.AF_INET6, socket.SOCK_STREAM) as srv:
    srv.setsockopt(
        socket.IPPROTO_IPV6,
        socket.IPV6_V6ONLY,
        1 if V6_ONLY else 0,
    )
    srv.bind(("::", PORT))
    srv.listen(5)
    print("Listening on [::]:", PORT, "V6_ONLY=", V6_ONLY)
    while True:
        conn, addr = srv.accept()
        with conn:
            _ = conn.recv(4096)
            conn.sendall(
                b"HTTP/1.1 200 OK\r\n"
                b"Content-Length: 2\r\n"
                b"Connection: close\r\n\r\nOK"
            )
            print("Accepted from", addr)
```

This minimal code **is for lab demonstration only**, has no TLS/auth/rate limiting, and binds all local IPv6 addresses. Run only on an isolated lab network and stop with Ctrl+C; never expose the port to the Internet. If `setsockopt(IPV6_V6ONLY, 0)` is unsupported, that is an OS/config restriction, **not a network fault**.

### 14.2. Tests in Another Terminal on the Same Host

```bash
curl --noproxy '*' -4 -v http://127.0.0.1:18080/
curl --noproxy '*' -6 -g -v 'http://[::1]:18080/'
```

Expected on supporting stacks: when `V6_ONLY=True`, `::1` succeeds and `127.0.0.1` is refused unless another IPv4 listener exists. With `V6_ONLY=False` and binding `::`, both tests **can** succeed, and the IPv4 peer may appear in logs as `::ffff:127.0.0.1`. Check `ss -4/-6`, but trust **actual connect results** over the `tcp6` label.

`--noproxy '*'` keeps loopback tests direct if `curl` normally uses a proxy. This tests local socket behavior only and **does not** prove remote networks can connect, since routing and firewalls still apply.

### 14.3. Avoid Changing Multiple Variables

Between Run 1 and Run 2, change only `V6_ONLY`; keep port, host, client, and network namespace identical. If binding fails with `Address already in use`, check which socket owns the port and stop rather than killing non-lab processes. If Windows and Linux yield different results, record OS version, Python version, policies, and errors; **do not claim every dual-mode OS has the same default**.

## 15. Security: IPv4-Mapped Addresses, Wildcard Binds, and Access Control

### 15.1. Inconsistent Blocking/Allowing of the Same IPv4 Source via Two Representations

Middleware treating `192.0.2.55` and `::ffff:192.0.2.55` as two unrelated strings can **mis-evaluate ACLs or rate limits** if performing naive string comparison. On a dual-mode IPv6 socket, an IPv4 peer is reported in mapped form; apps should canonicalize using family-aware IP-address APIs and apply consistent policy before auth/logging.

**Do not** blindly strip `::ffff:` strings without distinguishing IPv4-mapped from other IPv6 forms and avoiding ambiguity. Logs should capture **real network family**, normalized peer IP, socket local address, proxy forwarded-header chain if any, and request ID.

### 15.2. Wildcard Binds Expand the Attack Surface

Changing `127.0.0.1` to `0.0.0.0` or `::1` to `::` can expose the service on unintended interfaces. Adding AAAA to public DNS can expose an IPv6 path lacking firewall/WAF coverage. Such changes require a request, owner sign-off, ACL/TLS/auth checks, testing, and rollback. Never aim for "listen on both families" when an app is permitted only inside one network segment.

### 15.3. Per-Family Firewalls Must Be Verified Independently

An IPv4 `allow TCP/443` rule does not implicitly allow IPv6 `TCP/443`; conversely, IPv6 may not use NAT like IPv4 yet still requires firewall policy. When enabling a dual-stack listener, test both **allowed and disallowed** sources across both families, not merely one passing `curl` from an admin workstation.

**Essential IPv6 ICMP** such as Neighbor Discovery and Packet Too Big must be handled per standards and policy; never disable all ICMPv6 out of fear of expanding the attack surface. Distinguish IP routing/liveness from application authorization.

## 16. Case Study A — DNS Has AAAA, Application Listens Only on IPv4

**Simulated context:** `api.lab.test` has A `192.0.2.10` and AAAA `2001:db8:100::10`. Dual-stack clients load the page via IPv4 fallback; IPv6-only clients cannot connect.

### 16.1. Three Sources of Evidence

```text
09:10:00Z client curl -4 api.lab.test:
  TCP to 192.0.2.10:443 -> TLS OK -> HTTP 200

09:10:10Z client curl -6 api.lab.test:
  SYN to [2001:db8:100::10]:443
  server receives SYN, sends RST (verified in server capture)

09:10:12Z server listener table (same host and namespace):
  tcp 0.0.0.0:443 LISTEN pid=2101
  no tcp6 :443 listener for service
```

If host firewalls emit no REJECT and captures confirm RST came from the TCP stack lacking a listener, we can conclude **the application is not serving TCP/443 over IPv6 on that endpoint**, even though the host has an IPv6 address and DNS has AAAA.

### 16.2. Controlled Remediation Options

Confirm whether the service **is required to support IPv6**:

- If yes: application owner deploys an `AF_INET6` or dual-mode listener intentionally; check firewalls, TLS, health checks, and permitted IPv6 sources.
- If not yet supported: DNS owner considers **not advertising AAAA to an inactive endpoint**, via change control, accounting for TTL/caches and active IPv6 clients.
- If AAAA points to a **different LB**: inspect the LB listener rather than changing the backend alone.

**Post-check:** `curl -4` and `curl -6` on the same FQDN/path with TLS verification enabled; real IPv6-only, dual-stack, and affected clients complete business flows. Never swap DNS to an unrouted IP and call the listener fault fixed.

## 17. Case Study B — `[::]:443 LISTEN` Yet IPv4 Is Refused

**Simulated context:** Server has a single `AF_INET6` socket bound to `::`, with the app setting `IPV6_V6ONLY=1`. DNS has both A and AAAA; IPv6 works, while IPv4 gets connection refused.

| Check | Simulated Result |
|---|---|
| `ss -6 -lntp` | `[::]:443 LISTEN`, API PID |
| `ss -4 -lntp` | No `AF_INET :443` |
| API socket option | `IPV6_V6ONLY=1` |
| `curl -6` matching IPv6 IP/SNI | TLS OK, HTTP 200 |
| `curl -4` matching IPv4 IP/SNI | SYN reaches host, RST |
| DNS A and AAAA | Both present |

This is **no contradiction**: an IPv6 wildcard accepts IPv6 only when v6only is enabled. IPv4-mapped connections are rejected on that socket; seeing `tcp6 LISTEN :::443` alone does not mean the app is dual-stack.

If policy requires IPv4/IPv6, the app team can open a **separate `AF_INET` socket** or evaluate a dual-mode socket if supported safely by platform/framework and security. Account for port conflicts, ACLs, IP normalization, and framework behavior. Never alter system-wide `net.ipv6.bindv6only` for a single app without understanding per-socket overrides and side effects on other services.

**Control verification:** After approved change, test both IPv4-only and IPv6-only clients, end-to-end TLS/HTTP, source logs, and disallowed IPs/interfaces.

## 18. Case Study C — One `tcp6` Socket Accepting Both IPv4 and IPv6

**Context:** `netstat` shows a single `tcp6 :::443 LISTEN` line and no `tcp 0.0.0.0:443`. An engineer proposes adding an IPv4 listener to "fix missing IPv4." Actual tests show:

```text
Socket AF_INET6 bind "::" port 443
IPV6_V6ONLY = 0 (per-socket, app config)

curl -4 --resolve api.lab.test:443:192.0.2.10 ...
  -> TCP established, TLS verified, HTTP 200

curl -6 --resolve api.lab.test:443:[2001:db8:100::10] ...
  -> TCP established, TLS verified, HTTP 200

Server peer log:
  IPv4 source 192.0.2.55 reported as ::ffff:192.0.2.55
  IPv6 source 2001:db8:200::55 reported as 2001:db8:200::55
```

Conclusion: the socket is **dual-mode on this platform**. `tcp6` simply reflects an `AF_INET6` socket, **not** IPv6-only. Blindly adding an `AF_INET` bind on the same wildcard port can trigger `Address already in use` or alter security policy.

**Further checks:** Confirm authorization/rate limiting handle IPv4-mapped addresses consistently, access logs record family/peer accurately, and both IPv4 and IPv6 firewalls permit the right sources. If the app intentionally disallows IPv4, investigate why v4 is accepted and align policy with security requirements.

## 19. Case Study D — `localhost` Works, External Network Cannot Reach

**Simulated context:** An admin service reports healthy startup, `curl http://localhost:18080` returns 200, yet connections from other hosts fail.

### 19.1. Reading the Bind Address Correctly

```text
Server:
  TCP 127.0.0.1:18080 LISTEN
  no 0.0.0.0:18080 / [::]:18080

Local:
  curl http://127.0.0.1:18080 -> HTTP 200
  curl http://[::1]:18080 -> connection refused

Remote:
  client to 192.0.2.10:18080 -> no app access
```

This is an **IPv4 loopback-only listener**, not solely an IPv6 issue. Separate missing IPv6 bind from **missing external IPv4 bind**. If remote TCP SYN reaches the host and gets a host RST, loopback-only bind explains it; if it times out, check firewalls/routing first.

### 19.2. Do Not Turn Loopback into a Public Listener Casually

Admin services are often bound to localhost intentionally for access via SSH tunnel, authenticating reverse proxy, or local agent. Opening `0.0.0.0`/`::` for convenience can expose admin endpoints. Have the service owner confirm the intended access model and deploy proxy/firewall/TLS/auth per design before changing binds.

Conclude "the process listens only on local IPv4 loopback," never "IPv6 networking is broken" just because remote IPv6 fails.

## 20. Case Study E — IPv6 Listener Exists, IPv6 Firewall Causes Timeout

**Simulated context:** Server has `AF_INET 0.0.0.0:443` and `AF_INET6 [::]:443` with v6only enabled. IPv4 gets HTTP 200; a client on VLAN20 using IPv6 times out.

```text
Server sockets:
  0.0.0.0:443 LISTEN
  [::]:443 LISTEN (IPV6_V6ONLY=1)
Client VLAN10:
  curl -6 ... -> HTTP 200
Client VLAN20:
  curl -6 ... -> TCP connect timeout
Edge firewall:
  src=2001:db8:200:20::55 dst=2001:db8:100::10 dport=443
  action=deny ip_family=6 policy=VLAN20-TO-APP
Server capture:
  No VLAN20 SYN in test interval
```

The IPv6 socket exists and VLAN10 clients prove the IPv6 path to the service works. The issue **is not an IPv4-only listener**; the IPv6 firewall is denying VLAN20's flow (once logs/captures match timestamp and tuple). Verify intended policy: the deny may be **by design** rather than a misconfiguration.

The owner verifies VLAN20 access permissions, route/zone, and applies an approved policy change if warranted. Afterward, test both permitted and prohibited sources, previously healthy IPv4, TLS/HTTP, and audit logs. Never change a listener to another wildcard to bypass ACLs.

## 21. Case Study F — IPv6 Frontend Works, Backend Is Still IPv4-Only

**Simulated context:** Public DNS has A and AAAA. Reverse proxy VIP listens on both families; TLS over IPv6 passes yet API requests return HTTP 502.

```text
Client IPv6 -> [2001:db8:100::10]:443
  TCP SYN/SYN-ACK/ACK OK
  TLS cert api.lab.test verified
  GET /orders -> HTTP 502 from proxy

Proxy upstream:
  target=10.20.0.20:8080/IPv4
  connect timeout or backend unavailable
Backend:
  0.0.0.0:8080 LISTEN (only IPv4)
```

There is no contradiction: a dual-stack frontend can forward over IPv4. Client traffic already traversed the **IPv6 listener**, so diagnosing "IPv6 API port isn't open" is wrong. Inspect proxy→backend: upstream DNS, routes, firewalls, app health, timeouts, and logs; if the proxy picks different upstreams for v4 vs. v6 frontends, compare both listener configs.

Whether the backend **should** support native IPv6 is a separate design decision. Do not force IPv6 onto the backend to fix an HTTP 502 when upstreams are designed to run on IPv4.

## 22. Case Study G — IPv6-Only Client Reaching an IPv4-Only Backend via NAT64

**Simulated context:** An IPv6-only access network uses DNS64/NAT64 to reach a legacy service with only an A record.

```text
Original service DNS:
  legacy.lab.test A 192.0.2.10
  no native AAAA

DNS64 resolver:
  synthesizes AAAA in configured NAT64 prefix

IPv6-only client:
  opens IPv6 TCP to synthesized AAAA

NAT64 gateway:
  translates to IPv4 TCP -> 192.0.2.10:443

Backend:
  0.0.0.0:443 LISTEN, no AF_INET6 listener
```

The client **connected over IPv6**, yet the real backend may **listen only on IPv4**. A successful `curl -6` on a DNS64/NAT64 network does not prove the server has an `AF_INET6` socket. Determine whether AAAA is native or synthesized, inspect the NAT64 gateway, original/translated tuples, and server listeners.

Clients without DNS64 will not see AAAA, which is not a server IPv6 port bug in a legacy architecture. Avoid pointing a new AAAA straight at a nonexistent IPv6 backend or altering NAT64 policy without confirming requirements.

## 23. Case Study H — Happy Eyeballs Masks an IPv6 Fault

**Simulated context:** Browser clients access `https://api.lab.test` normally. Operations declares dual-stack healthy, yet an IPv6-only test host cannot connect.

| Action | Simulated Result |
|---|---|
| Normal browser FQDN | HTTP 200 |
| Browser network log | Connected cleanly over IPv4 A |
| `curl -4`, same FQDN/SNI/IP | HTTP 200 |
| `curl -6`, same FQDN/SNI/IP | TCP timeout |
| Server IPv6 socket | `[::]:443 LISTEN` |
| Edge IPv6 firewall | Drops SYN from Internet to VIP |

Browsers can attempt IPv6, fail, and fall back to IPv4 via Happy Eyeballs. **The site loading does not prove IPv6 works**; meanwhile the v6 timeout in this example is a **firewall/path drop**, not a missing app listener.

### Determining Real Impact

IPv6-only users without NAT64 or apps lacking fallback can fail outright. Measure from at least one authorized IPv6-only vantage, affected VPNs/ISPs, and auto-selecting FQDN tests. Record attempt/racing order, destination IPs, and timings; **do not assume a fixed delay** for every Happy Eyeballs implementation.

Remediation targets DNS/publication and IPv6 firewalls or listeners based on evidence. Publishing AAAA when IPv6 is unready breaks a subset of clients; withdrawing AAAA is also an impactful change requiring approval and TTL/cache planning.

## 24. Case Study I — Process Binds One Specific IPv6 While AAAA Points to Another

**Context:** A lab server has two global IPv6 addresses. The API binds `2001:db8:100::11`, while DNS AAAA advertises `2001:db8:100::10`. IPv4 works on `192.0.2.10`.

```text
Server addresses:
  2001:db8:100::10
  2001:db8:100::11

Listener:
  [2001:db8:100::11]:443 LISTEN
  192.0.2.10:443 LISTEN
  no wildcard [::]:443

DNS:
  api.lab.test AAAA 2001:db8:100::10
  api.lab.test A    192.0.2.10
```

If SYN arrives at `::10` and the server sends RST, that does not mean **the service is completely IPv4-only**: it is listening for IPv6 on **`::11`**, a different address. Distinguish "no IPv6 listener" from "no listener on the **published IPv6 address**." This also happens after prefix changes, DAD failures, or misconfigured LB VIPs.

**Discriminating test:** Run IPv6 connections to both `::10` and `::11` with identical SNI/hostname, verify bind/route/listener on the host, and confirm exposure requirements. The owner updates either DNS or bind config after confirming the intended address, verifying firewalls/TLS, and regression-testing IPv4.

## 25. Decision Flow: Is the Service Truly Listening on Only One Family?

```mermaid
flowchart TD
    A["Users report a subset of sources cannot reach service"] --> B["Record FQDN, A/AAAA, real IP, port, proxy, timestamp"]
    B --> C["Test identical HTTPS/SNI/path over IPv4 and IPv6 separately"]
    C --> D{"Where does the failure happen?"}
    D -->|"DNS lacks A/AAAA"| E["Check DNS views, DNS64, record publication"]
    D -->|"TCP timeout/no route"| F["Check source route, firewall, ND, packet capture"]
    D -->|"RST/refused"| G["Identify RST sender, server sockets/host firewall"]
    D -->|"TCP OK, TLS/HTTP fails"| H["Check cert/SNI, proxy pool, HTTP app"]
    G --> I{"Listener exists for right family and IP:port?"}
    I -->|"No"| J["Verify AF_INET/AF_INET6, bind, IPV6_V6ONLY, container"]
    I -->|"Yes"| K["Check REJECT, namespace, policy, and process accept"]
    J --> L{"Does platform use dual-mode IPv6 sockets?"}
    L -->|"Unknown"| M["Test real IPv4, real IPv6, and inspect socket option"]
    L -->|"Confirmed"| N["Compare against v4/v6 requirements and app config"]
    M --> N
    E --> O["Preserve evidence and propose approved change"]
    F --> O
    H --> O
    K --> O
    N --> O
    O --> P["Post-verify IPv4, IPv6, FQDN fallback, TLS, and app"]
```

### 25.1. How to Use This Flow

Follow the path from the **serving network endpoint** to the right process: if DNS AAAA points to an LB while you inspect sockets on an IPv4-only backend, concluding "public IPv6 isn't listening" is invalid. If `ss -6` shows a listener yet clients time out, check routing/firewalls/captures before changing binds.

Whenever a step is `UNKNOWN`, specify where captures are needed, who has permission, and what time window. Never infer "port closed" from a TCP timeout; `ECONNREFUSED` can also stem from an active firewall REJECT.

### 25.2. Separating Three Decision Layers

| Question | Best Measurement | Insufficient Measurement |
|---|---|---|
| Does the process have an IPv6 socket? | Listeners on exact host/namespace, PID, and bind IP | Existence of DNS AAAA |
| Does `[::]` accept IPv4? | Socket option / actual per-family connections | `tcp6 LISTEN` line |
| Can external IPv6 clients reach the service? | IPv6 route/ACL/capture, TCP, TLS, HTTP from real source | `curl ::1` on the server |
| Is the public FQDN truly dual-stack? | A/AAAA, LB/proxy listeners, end-to-end client v4/v6 | Backend app having `AF_INET6` |
| Is the failure caused by not listening? | SYN hits host, listener absent, RST source, filter excluded | Browser merely showing timeout |

## 26. Twenty Pitfalls to Avoid

1. **Having AAAA means having an IPv6 listener.** DNS may be stale or point only to an LB/CDN.
2. **Having IPv6 on the NIC means the app is dual-stack.** Interface and socket are separate layers.
3. **`tcp6 LISTEN` means IPv6-only.** Dual-mode `AF_INET6` can accept IPv4-mapped connections.
4. **`[::]:443` definitely accepts IPv4.** `IPV6_V6ONLY=1` can block IPv4 on that socket.
5. **`net.ipv6.bindv6only=0` proves every app is dual-mode.** Apps can override per socket.
6. **`0.0.0.0:443` accepts IPv6 too.** That is an IPv4 wildcard; an IPv6/dual-mode socket is needed.
7. **`::1` works, so global IPv6 works.** Loopback bypasses routing and firewalls.
8. **`localhost` works, so both `127.0.0.1` and `::1` work.** Resolvers/clients may try only one.
9. **`curl -6` times out, so the process does not listen on IPv6.** Could be DNS/route/ND/ACL/return path.
10. **`curl -4` succeeded, so IPv6 was verified.** Zero IPv6 packets traversed that test.
11. **Browser opens the site, so both A and AAAA are healthy.** Happy Eyeballs may fall back to IPv4.
12. **RST always means no listener.** Firewalls, LBs, or IPS devices can actively inject RST.
13. **No SYN at server means app isn't listening.** Packets may never reach the host due to route/ACL/ND.
14. **TCP connect succeeds means HTTPS succeeds.** TLS certificates, SNI, and HTTP app remain.
15. **HTTPS with an IP literal equals an FQDN test.** TLS hostname/Host headers differ.
16. **IPv4-only backend means public service is IPv4-only.** Proxies can bridge IPv6→IPv4.
17. **IPv6-only client reaches legacy backend, so backend has `AF_INET6`.** May traverse DNS64/NAT64.
18. **Any global IPv6 address on the server satisfies AAAA.** The process might bind a different address.
19. **Enabling wildcard v6/v4 is always the fix.** Can expose admin apps outside security boundaries.
20. **Mapped vs. unmapped peer IP strings are distinct users.** Canonicalize addresses in ACLs/logs.

**Overarching mistake:** changing DNS, socket binds, or firewalls before knowing **which address was selected, whether TCP packets reach the right host, which family sockets listen on, and whether the true fault appears at TCP, TLS, or HTTP**. Keep controlled comparisons as your baseline to measure change impact.

## 27. Practice Questions and Answers

**Exercise 1.** Server shows `0.0.0.0:443 LISTEN`, DNS has A/AAAA, `curl -4` is OK, and `curl -6` is refused. Maximum valid conclusion from the listener alone?

*Answer:* An IPv4 listener exists. There is no evidence of an IPv6 listener yet; check `ss -6`/socket options, routes/captures, and which device emitted RST before concluding the cause.

**Exercise 2.** `ss -6` shows `[::]:443 LISTEN`, `ss -4` shows no port 443, yet IPv4 clients complete TLS/HTTP cleanly. Is there a contradiction?

*Answer:* No. The `AF_INET6` socket may have `IPV6_V6ONLY=0` and accept IPv4-mapped connections. Check per-socket mode and actual peer logs; adding an extra `AF_INET` socket is not required.

**Exercise 3.** What effect does `IPV6_V6ONLY=1` have on an `AF_INET6` socket bound to `::`?

*Answer:* That socket accepts IPv6 only and rejects IPv4-mapped connections; the application can still accept IPv4 via a **separate `AF_INET` socket**.

**Exercise 4.** A dual-stack client browser accesses the FQDN fine. Does that prove IPv6 TCP/443 works?

*Answer:* No. Happy Eyeballs may pick/fall back to IPv4. Test `curl -6` explicitly and log actual IP/5-tuple.

**Exercise 5.** A service listens on `127.0.0.1:18080`; `curl localhost` works, yet remote hosts cannot reach it. Is the IPv6 firewall broken?

*Answer:* Not established. The listener is IPv4 loopback-only; remote hosts cannot reach that address. Verify the approved access architecture before altering binds.

**Exercise 6.** Client v6 SYN reaches the server, the server host returns RST, and no IPv6 listener exists on port 443. Probable root cause?

*Answer:* The process is not listening on the IPv6 IP/port at test time, assuming host firewall active reject is excluded; inspect PID/binds and startup logs.

**Exercise 7.** IPv6 clients time out, yet host `ss -6` shows `[::]:443 LISTEN`. What should you check first?

*Answer:* IPv6 route/source, ND, IPv6 firewall, SYN captures at client/server, and return path; do not change binds when the listener may already be fine.

**Exercise 8.** DNS AAAA points to `2001:db8:100::10`, while the app binds only `2001:db8:100::11`. What do you conclude?

*Answer:* The app has an IPv6 listener, just not on the **published DNS address**. Confirm the intended VIP/address per design and update DNS or bind under approval.

**Exercise 9.** IPv6 frontend returns HTTP 502 while backend is IPv4-only. Is the public IPv6 listener missing?

*Answer:* No—an HTTP response arrived via the IPv6 frontend. Check the proxy→backend hop and upstream logs.

**Exercise 10.** An IPv6-only client reaches an IPv4 backend through DNS64/NAT64. Does the backend need `AF_INET6`?

*Answer:* Not necessarily; NAT64 translates between the IPv6 client and IPv4 backend. Separate the public IPv6 experience from the backend socket's address family.

**Exercise 11.** `Test-NetConnection -ComputerName '2001:db8:100::10' -Port 443` succeeds. Does that prove the IPv6 API works?

*Answer:* It proves only TCP connect to that endpoint in that test, not TLS/cert/HTTP or the right virtual host/app.

**Exercise 12.** A server receives IPv4 from `192.0.2.55` and API logs record `::ffff:192.0.2.55`. What does this show?

*Answer:* Likely an IPv4-mapped peer on a dual-mode IPv6 socket, not that Internet packets turned into native IPv6. ACLs/logs should normalize IPs properly.

**Exercise 13.** `ss -lnup -6` shows a UDP/443 socket, yet `Test-NetConnection -Port 443` fails. Does that prove UDP/443 is closed?

*Answer:* No. `Test-NetConnection -Port` tests TCP; use a valid UDP/QUIC protocol client and inspect UDP endpoint logs.

**Exercise 14.** IPv6 TCP SYN never reaches the server, while the app shows `[::]:443 LISTEN`. Why not change `IPV6_V6ONLY` immediately?

*Answer:* The socket may be completely valid; SYN is dropping before the host due to routing, Neighbor Discovery, or firewalls. Moreover, `IPV6_V6ONLY` governs IPv4-mapped connections, not missing IPv6 path reachability.

**Exercise 15.** After adding an IPv6 listener, `curl -6` returns HTTP 200 yet previously healthy IPv4 now gets connection refused. Is the change complete?

*Answer:* No. Port/bind contention or socket-mode changes likely broke IPv4; inspect `AF_INET`/`AF_INET6`, startup logs, and firewalls, restoring both families per requirements before closing the incident.

## 28. Report Template and Post-Change Verification Criteria

### 28.1. Investigation Report for a Non-Working Address Family

| Field | Simulated Example |
|---|---|
| Ticket/timestamp | INC-IPv6-007, 2026-12-08T09:10:00+07:00 |
| Impact | IPv6-only clients fail to reach API; dual-stack browsers fall back to IPv4 |
| FQDN and URL | `https://api.lab.test/health` |
| DNS view/resolver | Resolver C1; A `192.0.2.10`, AAAA `2001:db8:100::10` |
| Source IPv4/IPv6 | `192.0.2.55` / `2001:db8:200::55` |
| Proxy/VPN | No proxy/VPN in test |
| Endpoint | IPv4 `192.0.2.10:443`, IPv6 `[2001:db8:100::10]:443` |
| IPv4 result | TCP/TLS/HTTP 200, 5/5 |
| IPv6 result | TCP refused, 0/5 |
| Client capture | v6 SYN; received matching RST/ACK for flow |
| Server capture | Received v6 SYN; host returned RST (verified at NIC) |
| `AF_INET` listener | `0.0.0.0:443 LISTEN`, PID 2101 |
| `AF_INET6` listener | No port 443 in process namespace (at measurement time) |
| Socket options | N/A: app currently opens only `AF_INET` |
| Host firewall | No matching REJECT/DROP rule in logs/inspection |
| v6 TLS/HTTP | Not reached; failed at TCP connect |
| Hypothesis A | Process did not bind IPv6 |
| Hypothesis B | IPv6 edge policy REJECT (excluded per logs/captures) |
| Conclusion | Process currently listens only on IPv4 TCP/443 on the published endpoint |
| Limitations | Other LB nodes/sites unchecked; UDP/443 out of scope |
| Proposed change | Owner deploys IPv6 listener per policy or adjusts AAAA publication |
| Rollback plan | Restore approved config/routing if IPv4/TLS is impacted |
| Post-check | C1 IPv4/IPv6 and IPv6-only all HTTP 200; security policy not over-broadened |

**The table is an example, not a real environment measurement.** Never write "no socket exists" if you merely lacked privileges to view PIDs/namespaces or checked a different host than the endpoint. When firewall logs are incomplete, keep open hypotheses listed rather than claiming they are ruled out.

### 28.2. Conditional Conclusion Example

> Between 09:10–09:15, the same FQDN `api.lab.test` was tested against IPv4 `192.0.2.10` and IPv6 `2001:db8:100::10`. IPv4 completed TCP/TLS and returned HTTP 200, while IPv6 SYN reached the right host and the host returned RST. At measurement time, PID 2101 held only an `AF_INET` socket listening on port 443 with no matching `AF_INET6` listener in that namespace; no flow-matching firewall REJECT was found. Evidence supports concluding **the process is not serving TCP/443 on the DNS-published IPv6 endpoint**. Confirm IPv6 requirements before adding a socket or updating AAAA, then re-test both families and business flows.

If **SYN never reached the host**, write more accurately: "IPv6 connections to the endpoint timed out; there is no evidence yet that the process lacks a listener. Capture at gateway/server and inspect routes, ND, and IPv6 firewalls." Stating **what remains unknown** is a hallmark of high-quality troubleshooting.

### 28.3. Four-Corner Post-Change Verification

| Access Path | Target |
|---|---|
| IPv4-only client → FQDN | Does not break previously healthy v4 flows |
| IPv6-only client → FQDN | Reaches the designed native v6 VIP/listener or NAT64 |
| Dual-stack client → FQDN | No unwanted timeouts/slow fallback; log actual chosen IP |
| Disallowed network/source → service | Firewalls and auth still deny per design |

Across all permitted paths: test **TCP, TLS hostname/certificate, HTTP path, and real business logic**, not just ping or port connect. With reverse proxies/backends, check upstreams and request IDs separately. When changing DNS, check TTL/cache, DNS64/split DNS, both A/AAAA in relevant views, and rollback paths. When changing sockets, check startup errors/port conflicts, IPv4-mapped logging, and privilege limits.

### 28.4. Changes Never to Use as First Experiments

Do not disable host-wide firewalls, delete public DNS AAAA without impact analysis, bind admin ports to wildcard IPv6, flip system-wide `net.ipv6.bindv6only` for one failing process, disable TLS verification, or insert unapproved proxies. Each of those alters trust boundaries or system-wide behavior. Prioritize read-only checks/captures to pinpoint the **failing layer first**, then apply owned changes with a verification plan.

## 29. Diagnostic Checklist and Summary

- [ ] Recorded URL/FQDN, client, source IP/v4-v6, VLAN/VPN/proxy, port, timestamp, and app symptoms.
- [ ] Resolved **A and AAAA** on the right resolver/view, checking split DNS/DoH/DNS64 where relevant.
- [ ] Identified **the actual IP the client connected to**, not only DNS answers.
- [ ] Tested IPv4 and IPv6 separately with **identical FQDN/SNI, port, TLS policy, HTTP path**.
- [ ] Separated Happy Eyeballs fallback from genuine working IPv6.
- [ ] Inspected **`AF_INET` and `AF_INET6` sockets**, port, local bind address, PID/process, and namespace.
- [ ] For `[::]`, verified **`IPV6_V6ONLY`/dual-mode via real connections**, not just `tcp6`/sysctl defaults.
- [ ] Did not confuse `::1`/`127.0.0.1` with externally reachable addresses.
- [ ] Distinguished wildcard `0.0.0.0`, wildcard `::`, and specific IPv4/IPv6 interface binds.
- [ ] Checked IPv6 address scope, routes, essential ND/ICMPv6, ingress firewalls, and return routes.
- [ ] On TCP timeout, refrained from blaming the listener before knowing whether SYN reached the host.
- [ ] On TCP RST, determined **which device emitted RST** and whether host firewalls use REJECT.
- [ ] When TCP passed yet TLS/HTTP failed, moved to SNI/cert/virtual-host/upstream layers.
- [ ] Distinguished dual-stack frontends with IPv4-only backends and NAT64/DNS64 translation.
- [ ] Checked TCP/443 and UDP/443 separately when apps use QUIC/HTTP3.
- [ ] Evaluated IP-mapped normalization, logging, ACL/rate limits, and security exposure before changing binds.
- [ ] Kept load tests and config edits within authorized scope; avoided guessing DNS/firewall/sysctl edits.
- [ ] Post-approved-change, verified IPv4-only, IPv6-only, dual-stack, disallowed sources, and real business flows.
- [ ] Report clearly separates observations, hypotheses, proven root causes, and unchecked areas.

### Key Takeaways

**"The server has IPv6" does not mean "the application listens on IPv6"; "`tcp6 LISTEN`" also does not automatically mean "IPv6-only."** A service may open only `AF_INET`, open only `AF_INET6` with `IPV6_V6ONLY=1`, or use a dual-mode IPv6 socket accepting IPv4-mapped peers. Beyond sockets lie DNS A/AAAA, address selection, routing, ND, firewalls, proxies, and TLS/HTTP.

To prove a service **listens on only one address family**, combine **actual listeners in the exact endpoint/namespace** with **IPv4 and IPv6 connection tests**, **packet traces**, and **application logs** within the same window. Only after excluding routing, firewalls, proxies, DNS, and TLS validation should you conclude a binding error; fix the exact root cause, then test both address families to avoid breaking a healthy path while fixing the broken one.
