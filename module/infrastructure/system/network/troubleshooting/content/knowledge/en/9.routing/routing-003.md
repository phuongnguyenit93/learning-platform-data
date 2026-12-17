# Determining the Selected Interface and Source Address for a Specific Destination

## Learning Objectives

After this lesson, you will be able to:

- Predict the egress path of traffic to **a specific destination IP** from a host with multiple NICs, gateways, VLANs, or VPNs.
- Distinguish **outgoing interface**, **next hop**, **source IP selected by the operating system**, and **the source IP observed by the destination host after NAT or a proxy**.
- Use `ip route get`, `ip rule`, `ip route` on Linux; `Find-NetRoute`, `Get-NetRoute`, `Get-NetIPInterface`, and `Test-NetConnection` on Windows to gather evidence.
- Properly read the effects of **longest-prefix match**, metrics, policy routing, IPv4/IPv6, VRFs, network namespaces, ECMP, and tunnels.
- Verify the actual path through sockets, packet captures, and logs, and distinguish routing errors from DNS, TCP, TLS, HTTP, or security policy issues.

This lesson belongs to the **Routing** chapter of the **NETWORK_TROUBLESHOOTING** module. The module trains a diagnostic workflow from identifying symptoms and impact scope through DNS, IP, routing, TCP, TLS, and HTTP. When an application "cannot connect," do not change the default gateway or firewall by guesswork: first determine **which IP the OS intends to send packets to, via which interface, with which source address, and at what timestamp**.

## 1. One Routing Question Has Four Different Answers

Suppose a laptop has two network cards:

```text
                         +-- enp2s0: 10.20.8.17/24
                         |           gateway 10.20.8.1
Laptop / application ----+
                         |-- wlan0: 10.30.6.17/24
                                     gateway 10.30.6.1

App destination: https://api.example.com/health
DNS at test time: api.example.com -> 203.0.113.20
Transport: TCP/443
```

When investigating a connection attempt, record separately:

| Concept | Example | Meaning |
| --- | --- | --- |
| **Destination IP** | `203.0.113.20` | Address evaluated by route lookup; must match the IPv4/IPv6 family of the real connection. |
| **Egress interface (output interface)** | `wlan0` | Interface the routing table expects to send traffic out of. |
| **Next hop** | `10.30.6.1` | Next router on the directly attached network, if the path requires a gateway. |
| **Source IP (selected source)** | `10.30.6.17` | Local IP suggested by the kernel as the source for connections from this host. |
| **Source IP observed remotely** | May be another NAT/proxy IP | Depends on intermediate devices and the actual flow. |

**Interface, gateway, and source IP are three distinct fields.** Packets exiting `wlan0` are not necessarily sent directly to the destination host's MAC: for off-subnet networks, frames usually target the MAC of next hop `10.30.6.1`. After SNAT, the server may not see `10.30.6.17`.

Notably, route lookup returns the **expected decision in a given state and context**; it does not prove SYN went onto the wire, passed the firewall, or reached the destination. Actual measurements are needed in the next step.

> The IPs `203.0.113.0/24`, `192.0.2.0/24`, `198.51.100.0/24`, and `2001:db8::/32` in this lesson are for illustration only. In practice, substitute real IPs in an environment authorized for testing.

## 2. How Does the Operating System Choose a Route?

For IP traffic originating on a host, the outcome depends on multiple factors: destination, bound source if any, routing tables, policy rules, interface addresses, link state, route metrics, VRF/namespace, and sometimes flow hash.

### 2.1. Longest-Prefix Match Before Comparing Metrics

Suppose Linux has the following IPv4 routes:

```text
default via 10.20.8.1 dev enp2s0 metric 100
default via 10.30.6.1 dev wlan0 metric 600
203.0.113.0/24 via 10.30.6.1 dev wlan0 metric 50
```

Looking up destination `203.0.113.20`:

1. Route `203.0.113.0/24` covers the destination address and is more specific than `0.0.0.0/0` (default).
2. Within the same valid table lookup, **the more specific prefix takes priority**, even though the default route over Ethernet has metric 100, which is lower than Wi-Fi default metric 600.
3. The expected result is `wlan0`, next hop `10.30.6.1`, and suitable source IP `10.30.6.17`.

**Metric is not used to beat a route with a longer prefix** in a standard table lookup. Metric typically breaks ties among paths of equal specificity under OS and routing protocol rules. However, on hosts with **policy routing**, table selection happens prior to or alongside route lookup logic; do not view only the `main` table and assume all traffic uses it.

For example, destination `198.51.100.20` does not match the dedicated `203.0.113.0/24` route and thus uses the appropriate default route. This is why two "Internet" servers can exit via two different NICs.

### 2.2. Connected Routes and Default Routes

With `10.20.8.17/24` on `enp2s0`, the system typically has a connected route like:

```text
10.20.8.0/24 dev enp2s0 proto kernel scope link src 10.20.8.17
```

If the destination is `10.20.8.40`, the host can send directly out `enp2s0` and use ARP to find the destination MAC without needing a default gateway. When the destination is off-subnet and no specific route exists, the host uses the default route if present, resolves the next hop's MAC, and forwards packets to the gateway.

If the table has no valid route or a rule forbids it, the application may receive an error such as `Network is unreachable` or `No route to host`, depending on cause and platform. A TCP timeout error does not automatically mean "no route"; it could also be blocking or packet loss at downstream hops.

### 2.3. Source Address Selection Does Not Mean the First Interface Address

An interface can carry multiple IPv4 or IPv6 addresses. When an application does not fix a source IP, the OS picks an appropriate address based on route, preferred source configuration, scope, address family, and address selection rules.

On Linux, `src` shown in `ip route get` is the **expected source address** for that specific lookup. A route configured with `src` can set a preferred source, but **does not change the destination** and **does not perform NAT**.

An application can `bind()` a specific source IP or interface; source-based policy routing can redirect the lookup to another table. With IPv6, source address selection rules consider scope, preferred/temporary/deprecated addresses, and OS policy; never pick an arbitrary IPv6 address on the NIC as your prediction.

### 2.4. Policy Routing and Custom Tables

Linux commonly has rules in the Routing Policy Database (RPDB):

```text
0:      from all lookup local
32766:  from all lookup main
32767:  from all lookup default
```

Multi-homed/VPN environments may add rules based on source address, `fwmark`, incoming interface, UID, VRF, or other criteria. Rules with a **lower priority number are evaluated first**, and can point to separate routing tables.

Hypothetical example:

```text
100:    from 10.66.0.0/16 lookup 100
32766:  from all lookup main
```

When an application binds IP `10.66.1.23`, rule 100 can yield a different result than a lookup with no source specified. Read table 100 and tunnel status as well to see where packets are sent. **Do not assume "the lowest metric system-wide" overrides all policy rules.**

## 3. Linux Workflow: Looking Up the Exact Route for a Destination IP

### Step 1 — Ask a Very Specific Question

Record: which host/pod is the source, whether the destination is an FQDN or IP, which TCP/UDP port the app uses, whether testing IPv4 or IPv6, timestamp, and whether VPN/proxy is present. If the app uses a domain name, identify the **IP actually used during the failure**, since A/AAAA records and CDN/load balancers can vary across attempts.

On Linux:

```bash
date --iso-8601=seconds
ip -br link
ip -br -4 addr
ip -br -6 addr
getent ahosts api.example.com
```

`getent` uses the OS's name resolution configuration (potentially hosts/NSS/cache); an application with its own DNS client or proxy may yield different results. Do not assume every request goes to the first IP printed. When investigating TLS/HTTP, record the FQDN, actual socket IP, Host/SNI where present, and TCP/QUIC protocol.

### Step 2 — Check Which Route the Kernel Expects to Use

For a specific IPv4 address:

```bash
ip -4 route get 203.0.113.20
```

Illustrative example output:

```text
203.0.113.20 via 10.30.6.1 dev wlan0 src 10.30.6.17 uid 1000
    cache
```

Interpretation:

- `203.0.113.20`: destination IP being queried.
- `via 10.30.6.1`: expected next hop (if routed via gateway); on-link routes may omit `via`.
- `dev wlan0`: egress interface.
- `src 10.30.6.17`: expected preferred source IP in this lookup.
- `uid 1000`: UID info in the calling context if provided by the system/tool; UID-based policies can influence route choice.
- `cache`: a display format of `ip route get` on some systems; it **does not necessarily imply a legacy global IPv4 route cache exists**.

Before pasting into a ticket, preserve the verbatim output and timestamp; fields depend on kernel/`iproute2` version and may differ from this example.

**Command template when the application's actual source IP is known:**

```bash
ip -4 route get 203.0.113.20 from 10.20.8.17
```

Querying with `from` checks the impact of source-based policy. It **does not prove** the application socket actually bound that IP. If the specified source address is invalid or does not exist in the namespace, the lookup may not apply to the real session; compare with socket/captures.

**For IPv6:**

```bash
ip -6 route get 2001:db8:100::20
ip -6 route show
```

When IPv6 has multiple addresses on an interface, inspect `src` in the lookup and `ip -6 addr show`. IPv4 and IPv6 paths can use different NICs. If DNS returns both A and AAAA, determine which family the application selected during the failure; an IPv4 lookup cannot explain an IPv6 timeout.

### Step 3 — Inspect the Routes and Rules Driving the Decision

```bash
ip -4 route show table main
ip -6 route show table main
ip rule show
ip route show table all
```

If the lookup unexpectedly routes via VPN, there may be dedicated routes/policies in another table. Read the relevant table with `ip route show table <ID>` (substituting the real table number) and inspect source prefixes, rule priorities, route types, metrics, tunnels, and interfaces.

Distinguish:

| Finding | What It Can Explain |
| --- | --- |
| Destination matches a specific `/32` or `/24` route | A route more specific than default was chosen. |
| Destination matches no dedicated route; two default routes exist | Interface/metrics and policies govern which default is chosen. |
| `ip rule` looks up a separate table for a source | Result for an application binding that source can differ from default lookup. |
| A tunnel interface has a route to the destination subnet | Traffic may enter the VPN and then be encapsulated onto another physical path. |
| Destination belongs to an on-link network | No `via` on the route; check ARP/ND neighbor for the destination. |
| `blackhole`, `unreachable`, `prohibit` route or denying rule | Do not treat as a successful forwarding route; check route type and OS error. |

With VRFs or network namespaces, run lookups **inside the application's exact network context**:

```bash
# Examples only when the system actually has that namespace or VRF
ip netns exec ns-app ip -4 route get 203.0.113.20
ip -4 route get 203.0.113.20 vrf blue
```

VRF syntax and execution permissions depend on tool version/configuration; these two commands are examples, not instructions to create namespaces/VRFs. On Kubernetes, running `ip route get` on the node is usually **not equivalent** to a lookup inside the pod's network namespace: routing policies, CNI, source IPs, and NAT/overlay can differ.

### Step 4 — Compare with Actual Traffic

A route lookup does not confirm packets were actually sent. When authorized to test from the right host/client:

```bash
date --iso-8601=seconds
curl -sS -o /dev/null --connect-timeout 5 --max-time 15 \
  -w 'remote=%{remote_ip} local=%{local_ip} local_port=%{local_port} http=%{http_code} connect_s=%{time_connect} tls_s=%{time_appconnect} total_s=%{time_total}\n' \
  https://api.example.com/health
```

Save the **exit code**, error message, and timestamp alongside the output. `local_ip` is the local socket IP `curl` used when connecting; `remote_ip` is the connection peer `curl` saw, which may be a **proxy** if an HTTP(S) proxy is in use. If the connection fails, some fields remain empty or meaningless; do not assume every attempt reached the server.

**Correlating sockets on Linux:**

```bash
ss -ntp state established
```

This command captures only TCP sockets currently **established** at execution time; timed-out, closed, or short-lived connections may not appear. For UDP/QUIC, use appropriate tools rather than treating TCP sockets as comprehensive. Never take one session's source port and assume it applies to another, as source ports are usually dynamically allocated.

**Small filtered packet capture:**

```bash
sudo tcpdump -i wlan0 -nn -tttt -c 30 'host 203.0.113.20 and tcp port 443'
```

Record the interface, filter, timestamp, and timezone of the capture host. If `route get` predicts `wlan0` yet **no packets appear** on that interface, verify whether the application actually called that IP, or check proxies/VPNs, address family, socket rules, network namespaces, or whether the capture point was wrong. If SYN leaves without SYN-ACK, do not declare a firewall block yet: return routes, NAT, ACLs, and the server/listener at other hops remain candidates.

Do not export PCAPs containing tokens, personal data, or unnecessary payloads into tickets; store evidence according to access controls.

## 4. Windows Workflow: Routes and Selected Source Address

Windows maintains routing tables and source IPs per interface. When multiple adapters are active, **route prefixes, interface metrics, route metrics, and network policies** influence decisions; properties such as weak/strong host behavior, bindings, and VPNs can also create differences. The following commands are read-only.

### Step 1 — View Interfaces, Addresses, and Routes

Open PowerShell with sufficient permissions to read network info:

```powershell
Get-Date -Format o
Get-NetAdapter | Format-Table Name, Status, LinkSpeed, InterfaceDescription -AutoSize
Get-NetIPConfiguration
Get-NetIPInterface -AddressFamily IPv4
Get-NetIPAddress -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv4
route print -4
```

`Get-NetIPInterface` includes fields like `InterfaceMetric`; `Get-NetRoute` includes `DestinationPrefix`, `NextHop`, `InterfaceIndex`, and `RouteMetric`. Read the **prefix matching the destination IP**, the actual interface, and adapter status. Never pick the route with the lowest metric regardless of prefix.

### Step 2 — Look Up the Expected Path to a Specific Destination IP

```powershell
Find-NetRoute -RemoteIPAddress 203.0.113.20
Test-NetConnection -ComputerName 203.0.113.20 -DiagnoseRouting -InformationLevel Detailed
```

`Find-NetRoute` shows the route and suitable source address chosen by Windows for the destination. `Test-NetConnection -DiagnoseRouting` provides additional route-selection diagnostic details; displayed properties depend on Windows/PowerShell version. A route selection result does not mean TCP/TLS/HTTP passed.

For IPv6, inspect:

```powershell
Get-NetIPAddress -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv6
route print -6
```

Distinguish IPv6 link-local, global, and temporary addresses. If the application uses IPv6, check the IPv6 route family; checking IPv4 alone may look healthy while being irrelevant to the failing attempt.

### Step 3 — Test TCP and Record Endpoints

```powershell
Get-Date -Format o
Test-NetConnection api.example.com -Port 443 -InformationLevel Detailed
```

`TcpTestSucceeded : True` only states that a **TCP connect** test succeeded in that context; it does not validate TLS certificates, HTTP, or the UDP/443 path for HTTP/3. Save `RemoteAddress`, `SourceAddress`, and interface when supported by the output, and compare with the expected path.

If a proxy is used, `Test-NetConnection` may not follow the same path or proxy mechanism as a browser/application. Results from two tools are only comparable when sharing the same destination and network context. To verify the application, proceed to collect client logs, proxy logs, and HTTP status.

## 5. Situations That Make Route Lookups Confusing

### 5.1. Multi-Homed Hosts: Two Default Gateways

A host with both Ethernet and Wi-Fi enabled typically has two default routes. You must:

1. Confirm whether traffic actually uses IPv4 or IPv6.
2. Check **specific routes** to the destination IP before looking at default routes.
3. Compare interface/route metrics in the relevant table and rules, verifying the selected source.
4. Test from the right interface or inspect sockets/captures only; avoid disabling a NIC during a remote management session.
5. Record both successful and failing attempts taken close in time.

If Wi-Fi has a lower metric than Ethernet yet the application still uses Ethernet, there may be a specific route, policy, VPN, bound source, or address family difference. Do not adjust metrics before explaining the current decision.

### 5.2. VPN Split Tunnel and Full Tunnel

In a **split tunnel**, only certain prefixes traverse the tunnel; other prefixes use the default connection. In a **full tunnel**, most Internet-bound flows also go through the VPN by default, though this still depends on routes/policies and exceptions managed by the VPN client.

Two components must be separated:

```text
Application -> service destination IP -> routes into VPN interface
VPN tunnel  -> remote VPN gateway     -> routes out physical NIC
```

`ip route get <service-IP>` may report the tunnel interface, while the encrypted VPN UDP/TCP packets travel over Wi-Fi or Ethernet to the VPN gateway. The **inner tunnel packet path** and the **tunnel transport path** are two separate lookups. Record the inner tunnel interface, inner VPN source IP, tunnel peer, and physical egress if needed.

Check in the right namespace and against rules installed by the VPN; do not delete VPN routes for a "quick test" in a live environment.

### 5.3. Policy Routing by Source, Mark, or Application

Two processes on the same machine can take different paths even when calling the **exact same destination IP** because:

- One process binds source `10.20.8.17` while another binds VPN address `10.66.1.23`.
- A rule by `fwmark` or UID selects a different table.
- An application runs inside another container/VRF or network namespace.
- VPN/endpoint security applies per-process policies.

In such cases, `ip route get 203.0.113.20` run from a regular shell is **insufficient** to represent the application. Verify the socket's source, rules, and process context; when a simple lookup command cannot simulate the rules, use captures/logs at appropriate points.

### 5.4. ECMP (Multiple Equal-Cost Next Hops)

A route can contain multiple next hops for load balancing. The kernel/router may select a branch using a flow hash or platform rules, considering IP addresses, protocol, ports, policies, and next-hop state. Consequently:

- Two TCP connections to the same IP with different source ports can take two different next hops.
- A single `ip route get` does not necessarily predict the path of every flow when ECMP and per-flow policies exist.
- Egress captures, router telemetry, and the 5-tuple of the **exact failing session** carry more weight than inferring paths from a generic lookup.

If traceroute paths change between probes, consider ECMP and probes having different protocols/ports; do not automatically conclude the route is "flapping."

### 5.5. Source NAT, Proxies, and Load Balancers

Example:

```text
Client                   NAT gateway                    Server
10.30.6.17:52640   ->   198.51.100.8:61042    ->     203.0.113.20:443
  wlan0                 SNATed source                  dest sees NAT IP
```

`ip route get` on the client may show `src 10.30.6.17`; that is accurate at the **pre-NAT lookup point**. Do not treat `198.51.100.8` as the source IP selected by the client kernel. To correlate firewall/server logs, obtain the NAT mapping with timestamp, protocol, and source/destination IPs and ports; the source port after NAT may also change.

With an HTTP proxy, the socket connects to **`proxy IP:port`**, not directly to `api.example.com:443`; a route lookup for the server IP may be completely irrelevant to the path actually used. Before looking up routes, check whether the application uses a proxy and, if so, use the proxy's IP/port as the target for tracing client egress. TLS to the service may then occur via HTTP CONNECT or another mechanism depending on configuration.

### 5.6. Multi-Address DNS, Dual Stack, and Happy Eyeballs

An FQDN can return multiple A/AAAA records. The OS and application choose addresses based on policy, DNS cache, and connection racing algorithms—for instance, Happy Eyeballs may try IPv6 and IPv4 in staggered sequence.

Record the **actual IP of the failing attempt**, not just an IP pulled from `dig` after the incident. If two attempts used different IPs or address families, they do not form a single-path control comparison. When a hostname is the TLS/HTTP target, preserve hostname/SNI when testing a specific IP (e.g., `curl --resolve`) and note that the test intentionally pins an IP.

## 6. Step-by-Step Analysis Example: Specific Route Sends API Over Wi-Fi

### 6.1. Symptoms and Facts

A laptop has both Ethernet and Wi-Fi enabled. The user calls `https://api.example.com/health` and intermittently hits TCP timeouts. The destination IP during the failure is `203.0.113.20`. At `2026-12-08T14:22:10+07:00`, the system reports:

```text
enp2s0: 10.20.8.17/24
wlan0 : 10.30.6.17/24

default via 10.20.8.1 dev enp2s0 metric 100
default via 10.30.6.1 dev wlan0 metric 600
203.0.113.0/24 via 10.30.6.1 dev wlan0 metric 50
```

Many people will see only the Ethernet default metric 100 and conclude requests must use `enp2s0`. However, `203.0.113.0/24` is a more specific route.

### 6.2. Measurements

```bash
date --iso-8601=seconds
ip -4 route get 203.0.113.20
ip rule show
ip -4 route show table main
```

Example `route get`:

```text
203.0.113.20 via 10.30.6.1 dev wlan0 src 10.30.6.17
    cache
```

Next, re-run the application via a standard `curl` with timeouts, saving exit code and `local_ip/remote_ip` as shown in Section 3. If authorized, take bounded captures for `tcp port 443` on `wlan0` and `enp2s0` in the same window. If SYN from `10.30.6.17` exits Wi-Fi, kernel and wire evidence agree: the specific route determines the egress branch.

**Do not conclude:** "DNS is broken" or "Wi-Fi is dropping packets" simply because the interface is Wi-Fi. Inspect SYN/SYN-ACK, Wi-Fi signal, gateway, firewall/NAT, and server logs from the same time window. A route can be configured accurately yet fail somewhere else along the path.

### 6.3. Low-Impact Follow-Up Verification

Still without altering routes, compare:

- IP `203.0.113.20` versus a control destination outside `203.0.113.0/24`: does `route get` switch interfaces?
- Same destination, TCP test from Wi-Fi versus an authorized control source: does divergence happen at TCP, TLS, or HTTP?
- What post-NAT source IP/port does the egress firewall log? Is SYN leaving and SYN-ACK returning?
- Are policy rules, proxies, or socket binds causing the real connection to diverge from the lookup result?

If only one path is faulty and configuration changes are needed, schedule a controlled change with rollback and owner approval rather than guessing route edits in production.

## 7. Interpreting Mismatched Signals Systematically

| Observation | Valid Conclusion | Next Measurement Step |
| --- | --- | --- |
| `ip route get` chooses `tun0`, yet Wi-Fi shows heavy traffic. | App traffic may be **inside the VPN**, with tunnel packets traversing Wi-Fi. | Check tunnel endpoint and underlay route; correlate flows. |
| `route get` selects source A; server logs show source B. | May traverse NAT/proxy or belong to a different context. | Verify 5-tuple and NAT mapping at the exact timestamp. |
| Default route exists; `curl` reports `Network is unreachable`. | Default may not apply to that family/table/namespace/source. | Check `ip rule`, IPv4/IPv6 routes, VRF, interfaces, and kernel error. |
| Can `ping` gateway; TCP/443 times out. | IP/ICMP reachability to gateway worked at test time; does not prove TCP to destination works. | Capture SYN/SYN-ACK, return route, ACLs/NAT, port listener. |
| Route lookup is right yet NIC capture shows no packets. | Expected path and observed traffic do not match. | Verify real destination IP, proxy, network namespace, interface, filter, and timestamp. |
| Linux sees Ethernet route; container connects via overlay. | Host and container may differ in namespace/route/NAT. | Look up routes in the exact netns/pod, following CNI and egress point. |
| DNS returns IPv6 and IPv4; checked only IPv4 route. | Unknown whether the failing attempt used IPv4 or IPv6. | Extract actual socket/IP and check each family separately. |
| Both TCP and TLS succeed, yet HTTP 503. | Routing and handshakes succeeded in that attempt; inspect gateway/backend. | Save request ID, HTTP status, upstream logs, and timestamp. |

### Common Interpretation Mistakes

**Reading `ip route` without querying the specific destination.** A host can have multiple default routes and dedicated prefixes. Always feed the destination IP into a lookup.

**Treating the selected interface as the packet drop location.** The kernel may send out the right NIC; packets can still drop later due to NAT, ACLs, bidirectional routing, the server, or intermediate policies. Capture at multiple points.

**Assuming the host's source IP is always what the server sees.** SNAT and proxies can change IP/port; always record the observation point.

**Comparing DNS hostnames instead of actual session addresses.** Hostnames can have multiple A/AAAA records and CDNs; identify the IP used, family, timestamp, and Host/SNI where relevant.

**Testing from the host and concluding for a pod/container.** Network namespaces, VRFs, and CNI can change routes. Measure at the actual origin.

**Changing the default gateway for a "quick test" on a remote machine.** You may lose your management session or impact other services. Use read-only lookups, sockets, and captures first; intervene only via controlled procedures with rollback.

## 8. Route and Source IP Lookup Report Template

The YAML below is **hypothetical data** illustrating how to document evidence, not real environment measurements:

```yaml
incident_id: NET-20261208-053
topic: "Determining egress interface and source IP for a destination"
reported_symptom: "Intermittent TCP connect timeout to API"
impact: "One laptop with Ethernet and Wi-Fi; broader scope unverified"
observation_time: "2026-12-08T14:22:10+07:00"
source_context:
  host: "laptop-net-07"
  namespace: "host"
  application: "direct curl, no proxy used in test"
  ip_family: "IPv4"
  adapter_addresses:
    enp2s0: "10.20.8.17/24"
    wlan0: "10.30.6.17/24"
destination:
  fqdn: "api.example.com"
  selected_remote_ip: "203.0.113.20"
  transport: "TCP"
  port: 443
observed_routing:
  command: "ip -4 route get 203.0.113.20"
  output_interface: "wlan0"
  next_hop: "10.30.6.1"
  selected_source_ip: "10.30.6.17"
  matched_route: "203.0.113.0/24 via 10.30.6.1 dev wlan0"
  main_default: "default via 10.20.8.1 dev enp2s0 metric 100"
  policy_rules_checked: "inspected; no relevant custom rules seen in test"
observed_flow:
  client_socket_local_ip: "10.30.6.17"
  local_port: "unverified"
  remote_ip: "203.0.113.20"
  packet_capture: "SYN appeared on wlan0 during test"
  nat_egress_ip: "unverified"
  server_observed_source: "unverified"
hypothesis: "Specific route sends flow via Wi-Fi; need to check Wi-Fi branch and return path"
proven:
  - "Linux route lookup expects wlan0 and src 10.30.6.17"
  - "Client-side capture shows SYN on wlan0"
not_proven:
  - "Exact packet drop location"
  - "Whether ACL/NAT affects the path"
  - "Whether the server receives SYN"
changes_made: "No route/firewall/DNS changes"
next_action: >-
  Correlate 5-tuple and timestamps at egress gateway, firewall/NAT,
  and destination; verify SYN/SYN-ACK in both directions.
owner: "endpoint team collaborating with routing/egress team"
```

If the application uses a proxy, adjust `destination` to the **socket toward the proxy** and record the logical HTTP destination separately; do not leave the template as if the socket went directly. Only share sanitized logs/captures—never attach tokens, cookies, or user payloads to tickets.

## 9. Practice Exercises and Guided Answers

### Exercise A — Route More Specific Than Default

**Prompt:** A Linux host has:

```text
default via 10.1.1.1 dev eth0 metric 10
default via 10.2.2.1 dev wlan0 metric 200
198.51.100.0/24 via 10.2.2.1 dev wlan0 metric 100
```

An application connects to `198.51.100.40`. Someone says, "`eth0` metric 10 is lower, so it definitely uses `eth0`."

**Answer:** In a standard routing table, prefix `198.51.100.0/24` is more specific than default `0.0.0.0/0`, so it is expected to use `wlan0` via `10.2.2.1`. Run `ip -4 route get 198.51.100.40` from the right context to verify interface and source IP, then inspect sockets/captures if needed. Policy routing can still affect this, so never infer solely from a partial table.

### Exercise B — Different Source IP When Application Binds

**Prompt:** A normal shell running `ip -4 route get 203.0.113.20` shows `src 10.1.1.50`, but a daemon binds `10.66.1.23` and traffic uses the VPN.

**Answer:** Read `ip rule show`, custom routing tables, and `ip -4 route get 203.0.113.20 from 10.66.1.23` inside the right namespace. Compare socket source and actual routes; do not assume a shell lookup represents the daemon. If policy marks/UIDs are used, a simple `route get` may still be insufficient and flow observation is needed.

### Exercise C — Different Source Address Seen by the Server

**Prompt:** `ip route get` yields `src 10.30.6.17`; server logs show `198.51.100.8` with a different source port.

**Answer:** This may be SNAT at egress, or the flow may pass through a proxy. Collect the NAT mapping matching protocol, timestamp, and 5-tuple at both points; distinguish the client-selected source IP from the IP observed by the server. Never alter the client's source IP to force server logs to match.

### Exercise D — Good Route Lookup, Yet Application Returns HTTP Error

**Prompt:** `route get` picks Ethernet as expected, capture shows TCP 3-way handshake and TLS complete, and then the server returns `HTTP 503`. Should you change the gateway?

**Answer:** There is no evidence of a routing error in that session. Correlate HTTP request IDs, proxy/gateway, health checks, and backend logs. HTTP 503 is not automatically a routing fault; only investigate routing further if upstream connect timeouts, abnormal routes, or forward/return path failures appear.

### Exercise E — IPv6 and IPv4 Take Different Paths

**Prompt:** An FQDN has both A and AAAA records. IPv4 routes over Ethernet fine; the application times out when trying IPv6 over VPN.

**Answer:** Extract the actual IP from client logs/sockets; run `ip -6 route get <actual-IPv6>` and inspect IPv6 source, policies, tunnel, and IPv6 firewall. A healthy IPv4 route does not rule out IPv6 faults. You can test each family separately against the same service, documenting clearly that these are two tests under different conditions.

## 10. Checklist for Real Incident Handling

1. Identify the **exact host/container, destination IP, and protocol/family of the failing session**, rather than relying only on a domain name.
2. Record date/time and source network context: NIC, IP, subnet, VPN/proxy, namespace/VRF, and remote management path.
3. Use `ip route get <IP>` or `Find-NetRoute -RemoteIPAddress <IP>` to obtain the expected **egress/next hop/selected source**.
4. Inspect specific routes, defaults, metrics, policy rules, and relevant tables; do not compare metrics across tables under different conditions.
5. Correlate with application sockets and captures on the right interface in the same window.
6. If traversing VPN, NAT, or proxy, separate **pre-/post-transformation source addresses** and observation points.
7. If SYN leaves with no reply, inspect forward/return paths at intermediate points; do not blame a firewall from a single-sided capture.
8. If TCP/TLS/HTTP completed some steps, continue isolating at the corresponding layer.
9. Document verified evidence, hypotheses, unknowns, and next measurements before escalating to another team.
10. Only apply controlled routing/NAT/firewall changes when evidence warrants them, with an owner and rollback plan.

## Remember

To know where traffic to **a specific destination IP** will go, look up the routing decision in the **exact source and application context**. Distinguish `dev`, `via`, `src`, and the source IP seen by the server. Longest prefix, policy rules, bound sources, VRF/namespace, VPN, and IPv4/IPv6 can all change the outcome. Route lookup is a verifiable starting point; sockets, packet captures, and path logs tell you what actually happened. That is how you isolate network incidents from evidence instead of guessing configuration changes.
