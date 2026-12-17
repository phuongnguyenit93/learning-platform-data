# Gathering Actual Path Evidence Before Adjusting Configurations

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **the route the operating system intends to use**, **the path observed by probe packets**, and **the actual path of an application flow**.
- Identify minimum flow metadata: source, destination, IPv4/IPv6, protocol/port, timestamps, interfaces, VPN/VRF/namespaces, and NAT or proxy points.
- Use `ip route get`, `ip rule`, `traceroute`, `mtr`, `tcpdump`, `ss` on Linux; `Find-NetRoute`, `Test-NetConnection`, `tracert`, `pathping` on Windows for their intended purposes.
- Understand traceroute/MTR limitations when encountering ECMP, tunnels, return-path asymmetry, ICMP rate limiting, and firewalls.
- Correlate evidence from client, gateway, router/firewall, load balancer, and server before proposing route or policy edits.
- Plan safe changes with a baseline, success criteria, accountable owner, and rollback; never change configurations on guesswork.

This lesson belongs to the **Routing** chapter of the **NETWORK_TROUBLESHOOTING** module. The module trains a diagnostic workflow from symptoms and impact scope through DNS, IP, routing, TCP, TLS, and HTTP, using measurement tools, packets, and logs to isolate root causes. Here, the focus is **gathering actual path evidence before modifying routes, default gateways, firewalls, or VPNs**.

> **Core principle:** an `ip route get` output shows the *expected route lookup decision* in the queried context; `traceroute` shows *replies to probe packets*; multi-point captures and logs confirm *where the failing flow actually went*. Never treat those three data sources as equivalent.

## 1. Three Layers of Evidence to Distinguish

Consider an application opening HTTPS to `https://api.example.com/health`, where DNS at test time picks IP `203.0.113.20`, TCP/443:

```text
Client                   Gateway / Firewall           LB / Server
10.20.8.17:51842  -----> 10.20.8.1  ------------->   203.0.113.20:443
      |                         |                         |
  Route lookup           NAT + policy + FIB         Listener + app
  Socket / capture       Flow logs / capture       Capture / logs
      |                         |                         |
      +------------ same timestamp and flow -------------+
```

Address `203.0.113.0/24` is a documentation-reserved range; the example does not depict a real system. Three evidence layers:

| Layer | Question It Can Answer | Cannot Assert Yet |
| --- | --- | --- |
| **Route lookup/RIB/FIB** | From the host or router under inspection, which rule/table, interface, and next hop are expected? | Whether real packets traversed the interface, passed ACLs/NAT, or reached the destination. |
| **Path probing** (`traceroute`, `tracepath`, MTR) | Which hops sent ICMP replies to probes with varying TTL/hop limit? What latency did those probes observe? | That all app packets hit the exact same hops; that a non-replying hop drops traffic. |
| **Actual flow** (sockets, captures, flow logs, server logs) | Within a specific time window, which observation points did SYN/UDP/replies enter and exit, with which IPs/ports? | End-to-end fault location or root cause from a single observation point alone. |

The **expected route** can differ from the **actual path** due to application source/interface binding, mark/UID rules, VRFs, containers, VPNs, ECMP, proxies, or NAT. Even a client-side capture does not confirm packets exited the gateway; observe suspect downstream hops as well.

### 1.1. Why Must You Identify the Exact Destination IP?

An FQDN can return multiple A/AAAA records, and an application may connect to a different IP than a later DNS check returns. When verifying an incident, pull the **remote IP of the failing attempt** from logs/sockets/captures, while also recording the FQDN to verify TLS SNI and HTTP Host.

If the client uses an HTTP(S) proxy, the client's TCP socket connects to the **proxy's IP:port**, not directly to the web server's IP. A route lookup to the server IP may be irrelevant. If connecting over a VPN, also separate the path **inside the tunnel** to the service from the path **outside the tunnel** to the VPN gateway.

## 2. Preparing Context Before Running Commands

Proper route diagnosis requires establishing at least these fields:

| Data Point | Example | Why Needed |
| --- | --- | --- |
| Originating source | `app-client-07`, interface `enp2s0`, IP `10.20.8.17` | Other hosts have different routes/policies. |
| Network context | Linux host, `default` namespace, no VRF; VPN/proxy yes/no | Host routes may not equal pod/container/process routes. |
| Failing session dest | `api.example.com → 203.0.113.20` | Routing decides by **destination IP**, not hostname alone. |
| Protocol and ports | IPv4, TCP, source `51842`, dest `443` | Firewalls/NAT, ECMP, and logs often process by 5-tuple. |
| Time window | `2026-12-08T09:42:17+07:00`–`09:42:25+07:00` | Correlate logs across points; intermittent faults shift routes. |
| Symptom | TCP connect timeout, SYN retransmits, no HTTP status | Distinguish routing errors from TLS/HTTP. |
| Impact scope | Only VPN A, or whole site, subnet, other devices | Isolate source branch/target path and urgency. |
| Expected probe points | Client, gateway egress, transit router, server/LB | Single-point capture cannot prove the whole path. |
| Recent changes | Route/ACL/VRF/VPN/BGP/OSPF/deploys and times | Forms testable hypotheses; not causal proof yet. |

**Watch timestamps:** host logs may be in UTC or local time. Record ISO 8601 timestamps with offsets and clock-sync status; `2026-12-08T09:42:17+07:00` equals `2026-12-08T02:42:17Z`. Avoid ordering events inaccurately across hosts with clock drift.

### 2.1. Do Not Lump IPv4 and IPv6 Together

A domain name may return A and AAAA records. Record the **exact IP family of the failing session**—for example, IPv6 `[2001:db8:100::20]:443` differs from IPv4 `203.0.113.20:443`. The same application can pick different families across attempts due to Happy Eyeballs, OS policies, and reachability. Healthy IPv4 routing does not rule out broken IPv6 routing.

## 3. Gathering Evidence on a Linux Source Host

### Step 1 — Record Addresses, Interfaces, and Routes

```bash
date --iso-8601=seconds
ip -br link
ip -br -4 addr
ip -br -6 addr
ip -4 route show table main
ip -6 route show table main
ip rule show
```

These commands are read-only. Add `ip route show table all` if policy routing exists; a route in `main` is not guaranteed to be used when rules select another table.

If starting from an FQDN:

```bash
getent ahosts api.example.com
```

`getent` reflects the OS name-resolution mechanism (NSS/hosts/DNS/cache); apps with custom DNS clients or proxies may see different real IPs. Get the address from the **failing connection session**, not solely from a post-incident name query.

### Step 2 — Query the Route for the Exact Destination IP

```bash
ip -4 route get 203.0.113.20
```

Abbreviated example:

```text
203.0.113.20 via 10.20.8.254 dev enp2s0 src 10.20.8.17
    cache
```

Interpretation:

- `via 10.20.8.254`: next hop chosen at lookup time;
- `dev enp2s0`: expected outgoing interface;
- `src 10.20.8.17`: source address proposed by the kernel in the lookup context;
- `cache`: display tag that may appear depending on kernel/`iproute2`; do not use it to claim a legacy global route cache exists.

If the application **binds a source address** or source-based policies apply, also run:

```bash
ip -4 route get 203.0.113.20 from 10.20.8.17
ip -4 route show table all
ip rule show
```

Some `iproute2` versions support binding protocol/ports in route lookups, but never assume identical syntax across environments. If policies rely on `fwmark`, UID, interface, or namespace, simulate that exact context or observe the **actual flow**; a lookup omitting those conditions may pick a different path than the app.

For IPv6:

```bash
ip -6 route get 2001:db8:100::20
ip -6 route show table all
```

For containers/netns/VRFs, run lookups in the exact context where the application runs. For example, *only if that namespace exists*:

```bash
ip netns exec ns-app ip -4 route get 203.0.113.20
```

Never run `ip route get` on the host and assume it represents a Kubernetes pod or container in another namespace. CNI, overlays, VRFs, and SNAT can skew results.

### Step 3 — Record Specific Routes, Metrics, and Rules

Save every entry relevant to the destination along with the table containing it:

```bash
ip -4 route show table main
ip -4 route show table all
ip rule show
```

To explain results, note:

1. **Longest-prefix match**: route `203.0.113.0/24` is more specific than default route `0.0.0.0/0` within the same table lookup.
2. **Route metric**: typically compares equivalent choices per platform rules; a low default metric does not beat a more specific prefix.
3. **Policy routing**: rules can route flows to other tables by source, mark, incoming interface, or process context.
4. **Route type**: `blackhole`, `unreachable`, `prohibit` are not normal forwarding routes.
5. **ECMP**: one route can have multiple next hops; selection depends on flow hash/config, not necessarily one fixed hop for every connection.

**RIB and FIB are not the same:** RIB is routing info maintained by the control plane; FIB is the live forwarding state used to forward packets. On routers/firewalls, verify routes were programmed into the FIB/data plane; reading control-plane routes alone is insufficient when hardware programming, adjacency, or next-hop resolution fails.

### Step 4 — Observe Application Sockets and Packets

Run a small, reproducible test with identical FQDN/port and timeouts:

```bash
date --iso-8601=seconds
curl --http1.1 -sS -o /dev/null \
  --connect-timeout 3 --max-time 10 \
  -w 'local=%{local_ip} remote=%{remote_ip} http=%{http_code} tcp_s=%{time_connect} tls_total_s=%{time_appconnect} total_s=%{time_total}\n' \
  https://api.example.com/health
```

Record both **exit code** and error message. `http=000` when TCP/TLS failed to complete is not an HTTP status from the server. `time_appconnect` is cumulative time until TLS connect finishes, not TLS duration alone. If `curl` uses a proxy, `remote_ip` may be the proxy address; note proxy settings before inferring the path to origin.

Check TCP sockets (if still open):

```bash
ss -ntp
```

This command may miss timed-out or fast-closing connections; socket output is an instantaneous snapshot. If the app uses QUIC/HTTP/3 (UDP/443), TCP/443 captures will not show that flow.

Run a bounded capture on the predicted interface:

```bash
date --iso-8601=seconds
sudo tcpdump -i enp2s0 -nn -tttt -e -c 40 \
  'host 203.0.113.20 and tcp port 443'
```

Depending on OS and link type, `-e` shows frame source/destination MACs, helping confirm the next hop **on that Ethernet segment**. You cannot read L3 next-hop MACs when capturing on tunnel or pseudo-interfaces lacking corresponding Ethernet headers. Record the exact interface, filter, timezone, timestamp, and capture permissions.

**Observations to distinguish:**

| Client Capture | Preliminary Meaning | Still Must Check |
| --- | --- | --- |
| No SYN from test | Flow may use another interface, IPv6, proxy, another namespace, app didn't call, or wrong filter. | App logs, socket source/route, interface, and timestamp. |
| SYN out, SYN-ACK back, ACK done | TCP handshake succeeded for that attempt. | TLS/HTTP or post-handshake failures. |
| Repeated SYN, no SYN-ACK | TCP incomplete at observation point; packet loss may be outbound or return. | Captures at gateway, firewall, and server; rules/NAT/return routes. |
| RST appears | Connection reset somewhere on path; could be server or middlebox. | Origin of RST, TTL, logs, and multi-point captures. |
| ICMP unreachable from specific source | Device sent ICMP reporting an unreachable condition. | Type/code, policy, route/FIB on sending device, concurrent events. |

Never post raw PCAPs containing payloads, cookies, tokens, or user data in public channels. Capture only enough packets to answer the question and store them in access-controlled locations.

## 4. Using Traceroute and MTR Within Their Limits

### 4.1. Hop Observation Mechanism

`traceroute` sends probes with increasing IPv4 TTL or IPv6 Hop Limit. Routers where TTL expires may reply with ICMP Time Exceeded. When probes reach the destination, results depend on probe protocol (ICMP, UDP, or TCP), firewalls, and destination response behavior.

A `*` line only means **no probe reply arrived within the timeout**. Routers can ignore or rate-limit self-generated ICMP while continuing to forward app packets normally. Therefore:

- A hop printing `*` while later hops or the target reply **does not prove** packet loss at that hop.
- High RTT on an intermediate hop with low, stable RTT at later hops usually reflects how the router prioritizes probe replies, not a data-plane fault.
- Traceroute can be affected by ECMP, MPLS, tunnels, or routing policy shifts; one probe does not accurately describe every traffic flow's path.
- Outbound results **do not prove** the return path uses the same route; asymmetric routing is common.

### 4.2. Linux: ICMP, UDP, and TCP Probes

```bash
# Default probe (many traceroute builds use UDP) to verified dest IP
traceroute -n 203.0.113.20

# If real app uses TCP/443, try a TCP probe to that port
traceroute -n -T -p 443 203.0.113.20

# Equivalent tool if available
tracepath -n 203.0.113.20
```

Depending on distro, `traceroute`, `tracepath`, or probe privileges may be unavailable; note tool/version and privilege state. A TCP/443 probe resembles the **destination protocol/port** more closely than UDP/ICMP, yet still may differ in source port, TCP flags, IP options, pacing, or handling from the **app flow**. Never interpret two differing paths as definite proof of a broken router.

Example trace:

```text
1   10.20.8.1       1.1 ms
2   10.90.0.1       3.5 ms
3   * * *
4   198.51.100.9   9.0 ms
5   203.0.113.20  10.4 ms
```

Here probes reached the destination and **got replies**, even though hop 3 did not answer. Concluding "the network breaks at hop 3" from this output is invalid.

### 4.3. Using MTR Without Misreading It

Example, in an authorized environment with the tool present:

```bash
mtr -n -r -c 10 -T -P 443 203.0.113.20
```

`mtr` aggregates multiple probes across hops. Loss percentages at intermediate hops reflect replies **from that hop**; routers may rate-limit ICMP. If an intermediate hop shows 50% loss while the destination replies to 100% of matching probes, do not claim 50% end-to-end packet loss.

Record test window, probe count, protocol, destination port, source/interface if bound, and **destination loss/RTT**. During production load or incidents, do not run high-rate continuous MTR without authorization.

### 4.4. Windows: Routing and Hop Probes

PowerShell:

```powershell
Get-Date -Format o
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Find-NetRoute -RemoteIPAddress 203.0.113.20
Test-NetConnection 203.0.113.20 -DiagnoseRouting -InformationLevel Detailed
Test-NetConnection 203.0.113.20 -Port 443 -InformationLevel Detailed
```

Command Prompt or PowerShell:

```powershell
tracert -d 203.0.113.20
pathping -n 203.0.113.20
```

Classic Windows `tracert` uses ICMP Echo probes and does not necessarily follow the same policy as TCP/443. `pathping` sends many ICMP probes; loss percentages on intermediate routers may also reflect control-plane reply limits. `Test-NetConnection -Port 443` tests TCP connectivity, not TLS or HTTP.

For IPv6, inspect the IPv6 routing table and query the exact IPv6 destination. If the application uses a proxy/VPN, direct probe tools may not follow the application's path.

## 5. Reconstructing the Exact Flow Path Across Multiple Points

When client evidence shows SYN receives no SYN-ACK, the next step is not to edit routes immediately, but to **verify where packets appear and where they stop**.

### 5.1. Match the Same Flow, Not Just the Same IP

The TCP identifier at an observation point is usually the 5-tuple:

```text
(source IP, source port, destination IP, destination port, protocol)
(10.20.8.17, 51842, 203.0.113.20, 443, TCP)
```

With NAT, pre- and post-NAT tuples can **differ in both IP and source port**. Do not search verbatim for `10.20.8.17:51842` in an Internet server log if egress performed SNAT. You need NAT/connection-tracking mappings with timestamps and session states.

You can also match using TCP sequence numbers/SYN options, trace IDs, or firewall logs depending on available data and permissions. Behind load balancers/proxies, a single application request can appear as **two separate TCP connections**; match via request ID, upstream ID, timestamps, and proxy logs rather than assuming one 5-tuple runs end-to-end.

### 5.2. Correlating Each Point in the Same Time Window

| Observation Point | Data to Collect | Decisive Question |
| --- | --- | --- |
| Client NIC or pod netns | `route get`, socket source, SYN, reply, interface | Were packets generated and transmitted at the right origin? |
| Ingress gateway/egress | Packet capture or flow logs for pre-NAT tuple | Did the gateway receive the exact packets? |
| Egress gateway/firewall | Route/FIB, next hop, ACL decision, NAT translation, packet capture | Were packets allowed and forwarded out the downstream interface? |
| Relevant transit router | RIB/FIB, adjacency/ARP/ND, ECMP next hop, policy, interface errors/drops | Which next hop did the data plane pick; any per-flow drops/blackholes? |
| Target LB/proxy | VIP listener, connection logs, upstream target, request/trace ID | Once traffic hit the VIP, where was it sent? |
| Target server/endpoint | Capture, socket listener, host firewall, TLS/HTTP logs | Did SYN reach the server, and did the server send a reply? |
| Return direction | Route/FIB, NAT state, capture of SYN-ACK or UDP reply | Where did the reply go, and did it reach the source? |

Some steps may require other teams with access. Bring in the **owner of the next observation point** with clear flow/timestamps rather than tossing tickets over on a hunch of "network bug."

### 5.3. Distinguishing Outbound Loss from Return Loss

Suppose at the client SYN repeats with no SYN-ACK. Two different scenarios:

```text
A. SYN never reaches server
Client --SYN--> Gateway --?--> Transit --X--> Server

B. SYN reaches server, SYN-ACK never returns to client
Client --SYN--> Gateway -------> Server
Client <--X--- Gateway <--?-- SYN-ACK
```

Client-side capture alone cannot distinguish A from B. Correlate on the gateway and destination (or near the destination), inspecting return routes/NAT state, ACLs, and ECMP details. If the server receives SYN and sends SYN-ACK yet the client never gets it, check the **return path** before blaming DNS, TLS, or the app.

### 5.4. RIB, FIB, and Routing Protocol Changes

On routers, distinguish:

- **RIB/control plane:** routes selected by static/OSPF/BGP or policies; can change when neighbors flap or updates arrive.
- **FIB/data plane:** actual routes programmed into hardware/forwarding engine; can hit programming, adjacency, or ECMP issues.
- **Neighbor/adjacency:** next-hop ARP/ND, interface state, VLAN/LAG, tunnel, and policy states.
- **Time-series telemetry:** route changes/withdrawals, BGP/OSPF neighbor events, FIB install failures, interface drops, and counter deltas during the failure.

Exact commands vary by vendor (Cisco/Juniper/Arista/HPE/Linux router); do not extrapolate commands from another platform. Read output only on authorized devices; never restart BGP, clear routes, edit ACLs, or bounce links just to test before having a baseline and approval.

## 6. Investigation Example: A Specific Route Leads to a Non-Forwarding Next Hop

### 6.1. Hypothetical Context

Client `10.20.8.17` on VPN A calls `203.0.113.20:443/TCP` at `2026-12-08T09:42:17+07:00` and times out. An office-network client reaches the API at the same time. The on-call team suspects VPN A's egress but lacks evidence pinpointing the drop.

On the client, routes show:

```text
default via 10.20.8.1 dev enp2s0 metric 100
203.0.113.0/24 via 10.20.8.254 dev enp2s0 metric 50
```

`203.0.113.0/24` is more specific than default, so packets to `203.0.113.20` are expected to traverse `10.20.8.254`. Do not call `.254` broken yet: prove where packets actually go and how they are handled.

### 6.2. Evidence Chain Collected

| Step | Illustrative Result | Proven / Not Yet Proven |
| --- | --- | --- |
| 1. `ip route get` on client | `via 10.20.8.254 dev enp2s0 src 10.20.8.17` | Route lookup predicts `.254`; does not prove packets reached gateway. |
| 2. Socket/capture on client | SYN `10.20.8.17:51842 → 203.0.113.20:443` retransmits, no SYN-ACK at client. | TCP connect incomplete at this point; unknown which direction failed. |
| 3. Capture at `.254` ingress | Exact SYN observed in the same window. | Gateway `.254` received packets; rules out packet loss before gateway. |
| 4. FIB/policy & egress capture on `.254` | Forwarding branch for dest prefix is invalid and no packet exits expected egress. | Strongly supports forwarding issue at/immediately past gateway; must verify all possible egress paths and drop counters. |
| 5. Policy/route log check on `.254` | Records a route change near incident start. | Temporal correlation; must verify FIB/policy configs before confirming cause. |

**Valid conclusion at this stage:** evidence shows the specific route sends SYN to next hop `.254` and lacks evidence of onward forwarding along the expected path; the `.254` branch needs FIB/policy/drop investigation. Do not conclude "switching the default route to `.1` will definitely fix everything" or "server `203.0.113.20` is down."

If a later capture reveals packets actually exited another interface due to ECMP/policy, revise the hypothesis. If `.254` forwarded fine yet the server saw no SYN, keep searching downstream. If the server saw SYN and sent SYN-ACK, investigate the return path.

### 6.3. Proposing Changes Only After Verification

A sound route-change decision should rest on evidence:

1. Current routing rules, next hops, and policies are clearly documented and verified to exist at failure time.
2. Captures/flow logs on both sides of the gateway show where packets stop or where FIB/routes are invalid, and major competing hypotheses are evaluated.
3. The alternate path `.1` is verified valid **for the exact source, destination, port, and return path**; do not rely solely on another network using `.1`.
4. Approval, impact scope, change window, owner, rollback plan, and before/after same-flow measurements are in place.

**Before reaching this stage, do not edit the routing table.** The goal of this lesson is not encouraging add/delete route commands, but gathering enough evidence to know *whether a change is needed* and *what change fixes the real cause*.

## 7. Avoiding False Inferences from Traceroute and Isolated Tests

| Observation | Wrong Inference | Proper Interpretation & Follow-Up Measurement |
| --- | --- | --- |
| Traceroute stops at hop 4; later hops `*`. | "Hop 4 is blocking the app." | Routers/dest may not answer probes; test real TCP/443, other probe protocols, captures, or flow logs. |
| MTR shows 70% loss at mid-hop, 0% at dest. | "70% of packets drop along the path." | Router may rate-limit its own ICMP replies; no matching end-to-end loss seen. |
| `ip route get` returns `dev eth0`. | "Packets definitely passed the firewall." | Lookup shows expected route only; check socket interface/source, captures, and firewall flow logs. |
| TCP traceroute differs from UDP traceroute. | "Routes are flapping chaotically." | ECMP or policy may classify by protocol/port/flow; measure the exact 5-tuple or matching telemetry. |
| Client capture shows SYN with no SYN-ACK. | "Outbound firewall blocks it." | Loss could be outbound or return; inspect gateway and server. |
| Server log shows a different IP than client IP. | "Client is spoofing IPs." | Valid NAT or proxy can change IP/port; check NAT mappings and proxy logs. |
| Host route is good, Kubernetes pod still fails. | "Not a routing issue." | Pods have separate namespaces/CNI/NAT/routes; query the real source and egress point. |
| Gateway ping succeeds, HTTPS times out. | "Internet route is healthy." | Ping tests ICMP at one hop/moment; does not confirm TCP/443, TLS, HTTP, or far path. |
| Same FQDN worked on IPv4 earlier, fails on IPv6 now. | "Error isn't routing-related." | IPv4/IPv6 have separate routing tables and policies; log remote IP and family per session. |
| Route changed right when error occurred. | "Route change definitely caused the error." | Temporal correlation is a clue; verify FIB, packet path, and control checks. |

### Factors to Record in Complex Environments

- **ECMP:** next hops can be picked by flow hash; changing traceroute source ports can pick different paths. Keep verified flows constant when comparing.
- **Asymmetry:** return paths can differ from outbound; tracing client-to-server does not show SYN-ACK's path.
- **NAT and proxies:** pre-/post-device flows have different tuples, or two separate TCP connections.
- **VRFs and network namespaces:** routing tables depend on execution environment; inspecting the wrong namespace misleads conclusions.
- **Tunnels/MPLS/overlays:** physical hops inside tunnels may not show clearly in traceroutes.
- **Control-plane policing:** routers may suppress ICMP replies while forwarding works normally.
- **Dynamic destination IPs:** DNS, CDNs, load balancers, and IP families can send each attempt down a different path.
- **Counter resets / clock skew:** unaligned logs and counters distort timelines; record uptime, timezone, and deltas rather than raw totals alone.

## 8. Change Gate Before Editing Routes, ACLs, or VPNs

Before opening a change, establish a **change gate**:

| Question | Required Evidence |
| --- | --- |
| **What is the symptom and who is impacted?** | Timestamps, scope, error rate, service, and urgency. |
| **Which exact flow is failing?** | Source/destination, pre-/post-NAT 5-tuple if applicable, IP family, namespace, and request ID if any. |
| **What is the current route?** | Source route lookup; actual FIB/ACL/NAT on relevant routers/firewalls. |
| **Where do packets stop, or what remains unknown?** | Captures/logs at two or more relevant points, or explicitly noted observation limits. |
| **What is the change hypothesis?** | Measurable prediction: changing one parameter shifts which flow to which path and improves which metric? |
| **Are other hypotheses ruled out?** | DNS, IP family, TCP listener, return firewall, proxy, TLS, and HTTP. |
| **Who has authority and accountability?** | Owner/approval, VLAN/VRF/table scope, blast radius on other services. |
| **How to roll back and verify?** | Saved original state/config, recovery steps, monitoring window, and abort criteria. |

If severity is high, engage incident coordination per procedure without **waiting** for a complete root cause; however, urgency does not excuse skipping minimum evidence and clear ownership for risky changes.

### 8.1. Post-Change Verification

Once a change is approved:

1. Record baselines of the **exact flow** and related flows before changing.
2. Change only one variable within approved scope; log timestamp, operator, and resulting FIB/route state.
3. Repeat tests with the exact source/destination/protocol/port and tools; verify source, next hop, packet capture, NAT mapping, and application.
4. Confirm the **return path** and flows not intended to change; do not just check that `ip route get` changed.
5. Monitor errors, latency, and side effects over an appropriate window; if abort criteria trigger, roll back per the approved plan.
6. Update the ticket with before/after evidence, remaining uncertainties, and follow-up tasks.

A successful `curl` from an operator's laptop does not replace recovery proof from the **originally affected user group/flows**. If routes are fixed yet HTTP still returns 503, investigate gateway/backend rather than endlessly tweaking network settings.

## 9. Routing Evidence Report Template

The YAML example is **hypothetical data** showing how to structure records, not a real field report:

```yaml
incident_id: NET-20261208-061
title: "TCP timeout to API from VPN A"
status: "investigating"
impact: "Subset of VPN A clients; office sources connect normally"
observed_window:
  start: "2026-12-08T09:42:17+07:00"
  end: "2026-12-08T09:42:25+07:00"
  clock_sync: "verifying"
flow_before_nat:
  source_host: "app-client-07"
  namespace: "host"
  source_ip: "10.20.8.17"
  source_port: 51842
  destination_fqdn: "api.example.com"
  destination_ip: "203.0.113.20"
  destination_port: 443
  protocol: "TCP"
  ip_family: "IPv4"
route_lookup:
  command: "ip -4 route get 203.0.113.20"
  output_interface: "enp2s0"
  selected_source_ip: "10.20.8.17"
  next_hop: "10.20.8.254"
  matching_prefix: "203.0.113.0/24"
  policy_rules_checked: "outputs saved in ticket"
capture_client:
  point: "enp2s0"
  observation: "SYN retransmits; no SYN-ACK seen at client"
capture_gateway:
  ingress: "SYN seen with matching tuple and timestamp"
  egress: "Have not verified all egress branches"
  nat_mapping: "unverified"
routing_device:
  device: "gateway-254"
  fib_status: "correlating with routes and ACLs"
  route_change_history: "recent change noted; causality not yet proven"
probe_evidence:
  tool: "traceroute TCP/443"
  scope: "probe path; not treated as real path of all flows"
what_is_proven:
  - "Client route lookup picks 10.20.8.254 via enp2s0"
  - "SYN from client to dest IP reached gateway ingress interface"
what_is_unproven:
  - "Exact drop location or return path not yet determined"
  - "Alternate egress branches, NAT, and ACLs not yet ruled out"
proposed_next_observation: >-
  Correlate RIB/FIB, ACLs, NAT, and captures across candidate egress ports
  on the gateway within the same window; check whether server gets SYN and replies.
changes_made: "None"
decision_to_change: "Insufficient evidence to alter routes"
owner: "routing/egress team collaborating with application team"
```

For handoff, attach **verbatim** command outputs, device names, interfaces, timestamps, capture points, authorized logs, and request IDs, distinguishing "observed" from "hypothesis." If the receiving team needs NAT details, specify pre-NAT tuple, time window, and lookup point. Never post raw PCAPs or sensitive logs in broad channels.

## 10. Applied Exercises and Guided Answers

### Exercise A — Traceroute Shows Asterisks, Yet App Works

**Prompt:** `traceroute` from client to `203.0.113.20` shows `* * *` at hop 3, while hop 4 and the destination reply. Simultaneously, 20/20 HTTPS `curl` calls succeed with no unusual TCP retransmissions.

**Guided answer:** There is no basis to conclude the path breaks at hop 3. That router may not answer ICMP/TTL-expired or may rate-limit replies. No reason to touch routes; archive the output and monitor only if other symptoms arise.

### Exercise B — TCP Timeout from Only One Network

**Prompt:** VPN A client hits TCP connect timeout; office client succeeds. On VPN A, `ip route get` picks gateway `.254`; client capture shows only repeated SYNs.

**Task:** List at least four follow-up pieces of evidence before editing routes.

**Guided answer:** Correlate the flow by 5-tuple and timestamp on `.254`'s ingress/egress interfaces; inspect FIB/adjacency, ACL/NAT, and interface counters; confirm whether SYN reaches the LB/server and whether SYN-ACK returns; compare destination IPs, families, routes, and proxies/VPNs across both sources; inspect route/ACL changes near failure time. Single-sided captures do not distinguish outbound from return loss.

### Exercise C — MTR Reports Mid-Path Packet Loss

**Prompt:** TCP/443 MTR reports 60% loss at hop 4, yet the destination replies to 100% of probes and the application has zero errors.

**Guided answer:** Do not interpret 60% as application packet loss at hop 4. The device may rate-limit ICMP or deprioritize probe replies. Only when destination loss/captures/app metrics align should you investigate data-plane issues on intermediate devices.

### Exercise D — Host Route Differs from Pod App Path

**Prompt:** `ip route get` on a Kubernetes node chooses `eth0`, yet pod traffic traverses an overlay and SNAT egress. The on-call engineer plans to edit the node's default route.

**Guided answer:** Insufficient basis. Gather routes inside the pod/network namespace, CNI rules, policies, tunnel/overlay details, pre-/post-SNAT IPs, and egress captures. Editing the node's default route impacts many workloads without necessarily fixing that flow.

### Exercise E — Server Sees SYN, Client Never Receives SYN-ACK

**Prompt:** Server capture shows SYN from an egress NAT IP and the server emitted SYN-ACK. Client capture shows only SYN retransmissions. What does this prove, and what needs checking?

**Guided answer:** SYN reached the server and the server generated a reply at the capture point; the issue may lie on the return path, NAT state, ACLs, asymmetric ECMP, or the return segment to the client. Match pre-/post-NAT tuples and check return captures/flow logs at firewalls/gateways rather than guessing outbound route edits.

## Checklist Before Concluding a Routing Fault

1. Identified **source, actual destination IP, protocol/port, IP family, and timestamp of the failing session**?
2. Ran route lookups from the right host/netns/VRF with accurate source conditions?
3. Inspected prefixes, metrics, policy rules, next hops, and FIB rather than just the default route?
4. Did `traceroute`/MTR probes use an appropriate protocol/target, and were ECMP/ICMP limits noted?
5. Captured or logged flow logs for the exact 5-tuple at **at least two relevant points** when pinpointing packet loss?
6. Verified the return path, NAT mappings, proxy/VPN, and IPv4/IPv6 selection?
7. Ruled out competing hypotheses at TCP listener, TLS, HTTP, DNS, or backend?
8. Included timestamps, capture points, access scope, and clear "unverified" items in evidence?
9. If edits are needed, secured owner, approval, scope, rollback, and before/after measurements?
10. After verification, confirmed affected users recovered rather than merely seeing a route table change?

## Remember

**Never edit routing tables simply because traceroute prints asterisks or one host hits a TCP timeout.** First, identify the real flow, look up routes in the exact context, separate RIB/FIB from probes, and then correlate packets and logs across time-aligned measurement points to decide what to check next. Return paths, NAT, proxies, VPNs, ECMP, and IPv4/IPv6 can all make paths diverge from expectations. Network changes should only happen when **evidence supports the hypothesis, blast radius is controlled, and verification/rollback plans exist**.
