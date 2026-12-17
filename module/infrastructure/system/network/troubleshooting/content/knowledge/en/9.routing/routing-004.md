# Detecting Missing Routes, Wrong Routes, Routing Loops, and Overlapping Subnets

## Lesson Objectives

This lesson belongs to the **Routing** chapter of the **NETWORK_TROUBLESHOOTING** module. Its focus is determining **which path packets are actually routed along** and detecting missing routes, routes selecting the wrong next hop/interface, routing loops, and overlapping prefixes. You will use routing tables, measurements from both ends, traceroute, packet captures, and logs to narrow down the cause **before modifying any configuration**.

Upon completion, you will be able to:

- Explain what a network route is and its fields—destination prefix, next hop, interface, metric, source, and routing table—and understand the **longest prefix match** principle.
- Distinguish **missing routes**, **wrong routes**, **routing loops**, **overlapping networks/prefixes**, and **asymmetric return paths** based on evidence.
- Verify the selected route for a **specific destination from a specific source**, even when a host has multiple NICs, VPNs, VLANs, network namespaces, or VRFs.
- Use Linux, Windows, macOS tools, and read-only router commands to test hypotheses; interpret TTL/hop limit, ICMP, TCP timeout, and ARP/neighbor signals within their limits.
- Write an incident report containing scope, expected route, measured route, evidence from observation points, and post-fix verification checks.

> **Core mindset:** "Cannot reach the destination host" does not mean "missing route." The client's route may be right while an intermediate router lacks a route, the return route is wrong, a firewall is blocking, DNS resolves to a different IP, TCP/TLS is failing, or the application is not ready. Diagnosis is a process of elimination through measurement.

## 1. What Does the Routing Table Decide?

A routing table records the rules for a system to forward an IP packet toward a **destination IP**. On a host, a route typically specifies a matching destination, an outgoing interface, and, if needed, a **next hop**. On a router, the same process determines the forwarding path across interfaces and downstream devices.

Example of a Linux host with IP `192.0.2.10/24`, gateway `192.0.2.1`, and VPN `tun0`:

```text
Destination           Next hop         Interface     Notes
192.0.2.0/24          on-link          eth0          Direct LAN
10.50.0.0/16          10.40.0.1        tun0          Internal range via VPN
0.0.0.0/0             192.0.2.1        eth0          Default route

Client 192.0.2.10
   | eth0 -> 192.0.2.1 -> Internet
   |
   + tun0 -> 10.40.0.1 -> 10.50.0.0/16
```

The addresses `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` in this article are documentation ranges; the `10.x.x.x` ranges are illustrative private networks. Substitute addresses authorized for testing in your environment.

### 1.1. Fields to Read

| Field | Function | Verification Question |
|---|---|---|
| **Destination prefix** | Destination IP range to which the route applies, e.g., `10.50.0.0/16` | Does the destination IP match this route? Is there a more specific route? |
| **Next hop / gateway** | Router or next node receiving the packet when not an on-link route | Is the next hop reachable on the corresponding interface? |
| **Outgoing interface** | Interface chosen for forwarding | Is this the NIC/VLAN/VPN that traffic is supposed to traverse? |
| **Metric / preference** | One of the selection factors among matching routes per OS/router mechanism | Which route is preferred if multiple candidates exist? |
| **Route source / protocol** | Connected, static, DHCP, VPN, OSPF, BGP, etc., depending on platform | Where was the route learned, and when could it be withdrawn or overridden? |
| **Source IP / preferred source** | Source address the host typically selects when originating packets via this route | Does the destination's policy allow this source IP? |
| **Routing table / VRF** | Domain of routes evaluated per rule/VRF/namespace | Are you reading the right table for the connection session? |

**On-link** means the route indicates the destination lies on the directly attached link according to OS routing; on IPv4 Ethernet, hosts typically ARP for that next hop/destination IP. Routes with `via <gateway>` usually ARP for the **gateway**, not the server IP on a remote network.

### 1.2. Longest Prefix Match: The Most Specific Route Wins

When multiple routes match a destination address, a fundamental rule is to pick the route with the **longest prefix** among eligible candidates in the active table/policy. For example:

```text
10.50.0.0/16       via 10.40.0.1   dev tun0   metric 50
10.50.8.0/24       via 192.0.2.1  dev eth0   metric 200
0.0.0.0/0          via 192.0.2.1  dev eth0   metric 100
```

Destination `10.50.8.25` matches all three, but **`10.50.8.0/24`** is more specific than `/16` and `/0`, so traffic normally goes out `eth0` via the `/24` route even though its metric is higher. Metric only matters within the system's selection mechanism after factors like table/policy and prefix are evaluated.

However, **do not assume from a single routing table printout that packets definitely go that way**. Linux policy routing can select another table via `ip rule`, routers have separate VRFs, ECMP load-balancing routes exist, and applications can bind source IPs/interfaces. Querying the **effective route to the exact destination** is more reliable than reading a default line.

### 1.3. An Existing Route Does Not Guarantee a Usable Path

A route may exist in the control plane while actual forwarding fails due to unresolved neighbors, a down link, ACL/firewall rules, a dead next hop, a disconnected tunnel, NAT, or downstream devices lacking a return path. Distinguish:

- **RIB / learned or configured routes:** routing information held by the system/router.
- **FIB / forwarding decision:** installed forwarding data and behavior used to process packets.
- **Actual measured path:** packet outcome from source to destination, including the return path and intermediate policies.

Not all platforms display RIB/FIB identically; when a router reports having learned a route yet traffic still fails, check forwarding, neighbors, and policies on that same device.

## 2. Four Issue Categories to Distinguish

| Category | Practical Definition | Initial Signs | Checks Needed to Conclude |
|---|---|---|---|
| **Missing route** | No valid route exists to deliver packets to a required network/next hop at some point along the path | Host reports network unreachable; router sends ICMP unreachable; a network cannot be reached | Effective route at each hop and on the return path; whether default route covers it |
| **Wrong route** | A route exists, but chooses a next hop/interface/source that violates design or cannot operate | Traffic goes over Ethernet instead of VPN; route to next hop missing; one IP/port group fails | `route get`, policy/metric, interface, ARP/NDP, packet capture, and logs |
| **Routing loop** | Forwarding routers/devices send packets around a cycle instead of advancing toward the destination | TTL/Hop Limit reaches 0; ICMP Time Exceeded; traceroute repeats hops (conditionally) | Routes on involved routers, captures of the same flow and destination; rule out traceroute/ECMP artifacts |
| **Overlapping networks** | Two or more prefixes/IPs have intersecting ranges across connected paths or administrative domains | An IP is treated as LAN instead of VPN; two VPN sides use the same range; a specific route shadows a summary | IP ranges on each side, routes/policies, VRF/NAT, segmentation design, and control checks |

**Important caveat:** Overlapping prefixes are **not automatically an error**. Having `10.0.0.0/8` coexist with `10.20.0.0/16` is normal when hierarchical routing is intended; the problem occurs when **address ranges in use or advertised overlap such that the selected path does not serve the intended destination**. Two isolated VRFs or NAT designs can also intentionally reuse the same ranges without conflict.

## 3. Missing Routes: Finding Which Hop Lacks Information

### 3.1. Missing Route on the Source Host

For example, host A only has address `192.0.2.10/24` and a directly connected route:

```text
192.0.2.0/24 dev eth0 scope link src 192.0.2.10
```

There is no default route `0.0.0.0/0` and no dedicated route to `203.0.113.50`. When sending IP packets to `203.0.113.50`, Linux typically finds no matching route and returns an error like **Network is unreachable**. However, if the host has a valid default route, it **does not necessarily** need a specific route for `203.0.113.0/24`: the default route is already a candidate.

Targeted test:

```bash
ip -4 address show dev eth0
ip -4 route show
ip -4 route get 203.0.113.50
```

If `ip route get` reports no route, that is evidence of a missing route in **this host's lookup context**. If it returns `via 192.0.2.1 dev eth0`, the host has an outbound route; continue checking the next hop and intermediate devices before concluding.

### 3.2. Missing Route on an Intermediate Router

Diagram:

```text
Client A           Router R1             Router R2             Server B
192.0.2.10/24 --> 192.0.2.1 ---------> (transit network) ----> 203.0.113.50
                   ^ route to B?         ^ route to B?
```

A host having a default route to R1 does not prove R1 or R2 has a route to network B. If R1 does not know a path to `203.0.113.0/24`, R1 may drop packets or send ICMP Destination Unreachable depending on the system and policy. If the router has a default route toward another hop, packets may continue and fail farther away.

Read the routing table on the **forwarding device**, not just on a laptop. On a Linux/FRRouting router, reference examples:

```bash
# Linux commands at an authorized forwarding point:
ip -4 route get 203.0.113.50
ip -4 route show

# If the device runs FRRouting with vtysh CLI:
# show ip route 203.0.113.50
```

Syntax, route selection display, and FIB details vary by vendor. Choose the **read-only** commands appropriate for the device being operated; do not assume `ip route` on a different Linux router represents R1.

### 3.3. The Return Direction Also Needs a Route

Suppose SYN reaches B from A, but B has no route back to `192.0.2.0/24`, or the return path is blocked by policy. At A you may only observe repeated SYNs, mimicking a firewall/drop symptom. Therefore, check:

1. A's route **to B**.
2. B's route **to the source address that B actually sees** (post-NAT if applicable).
3. Routers, firewalls, and VPN/VRF in both directions, especially when stateful firewalls are present.

Do not call this a "missing route at A" if A already sent packets to the right next hop while the **return path** is wrong or missing.

## 4. Wrong Routes: Route Exists, but Sends Packets Down the Wrong Path

A wrong route can be:

- Gateway/next hop is an old address after a network change, site move, or failover.
- Interface `eth0` is used for a network that should traverse `tun0` or another VLAN.
- A more specific route added by DHCP, VPN, or a script unintentionally "shadows" the right route.
- Multiple default routes and metrics/priorities push traffic out an unintended interface.
- A policy route selects a different table by source, mark, UID/VRF, or a route recently pushed by a controller.
- Next hop is on a segment where ARP/NDP cannot resolve; or a tunnel has a route, yet the tunnel itself is broken.
- A stale static route lingers after a topology change; a dynamic route was withdrawn leaving an improper fallback static route.

Example:

```text
Goal: 10.50.8.25 must be reached via VPN

10.50.0.0/16 via 10.40.0.1 dev tun0  metric 50
10.50.8.0/24 via 192.0.2.1 dev eth0 metric 200
default      via 192.0.2.1 dev eth0
```

Even though the VPN has a route, packets to `10.50.8.25` can still go out `eth0`. The key evidence is the **route lookup to the exact IP** at the time of failure; reading only the default route misses the issue.

### 4.1. Distinguishing a Wrong Route from an Unresponsive Next Hop

Suppose `ip route get 203.0.113.50` outputs:

```text
203.0.113.50 via 192.0.2.1 dev eth0 src 192.0.2.10
```

Yet `ip neigh show 192.0.2.1 dev eth0` shows `FAILED`:

- **Route lookup selected a next hop:** a route exists in the table.
- **Neighbor failed to resolve:** the host has no evidence it can deliver Ethernet frames to the gateway during the check.
- **Not yet enough basis to pinpoint the fault:** gateway offline, wrong VLAN, link down, Layer 2 ACL, wrong gateway IP, ARP suppression, or stale cache/measurement point.

Capture ARP Request/Reply on the selected interface and compare with a control host on the same VLAN; do not alter routes solely because of `FAILED`. If ARP works but TCP 443 times out, move on to check firewall, NAT, return path, server, and transport layer.

### 4.2. Right Route, Wrong Source IP

A host has two NICs, each with its own IP. The route may pick the right interface while an application binds a different source IP, or NAT makes the destination see an unpermitted IP. In internal networks with source-based authorization, this can cause only one group of applications to fail.

Required evidence: `src` from route lookup, source IP in packet captures or firewall logs, destination policy, and NAT/proxy rules. Do not equate the **expected source IP from route lookup** with the **final source IP received by the server**.

## 5. Routing Loops: Packets Bounce Between Routers Without Reaching Destination

A routing loop occurs when forwarding decisions across devices form a cycle. For example, R1 and R2 both point to each other as the next hop for `203.0.113.0/24`:

```text
                 route on R1 to 203.0.113.0/24 -> R2
                +---------------------------------------+
                |                                       |
Client --> R1 --+--------> R2 --------------------------+
           ^               |
           |               |
           +---------------+
          route on R2 to 203.0.113.0/24 -> R1

Packet: R1 -> R2 -> R1 -> R2 -> ...
```

In IP, routers decrement **TTL** (IPv4) or **Hop Limit** (IPv6) when forwarding. Looping packets do not loop forever: when the counter reaches zero, the router drops the packet and may send ICMP **Time Exceeded** back to the source (subject to policy and rate limiting). Users may see timeouts, while traceroute may display repeating hop addresses.

### 5.1. Indicative Signs and Limitations

| Observation | Suggests | Not Yet Proven |
|---|---|---|
| Traceroute prints `R1, R2, R1, R2` multiple times | Possible forwarding loop | Has not ruled out ICMP replies from multiple interfaces, NAT/overlay, ECMP, or traceroute artifacts |
| Many ICMP Time Exceeded messages | Packets expired TTL/Hop Limit along a path | Does not immediately identify which device has the wrong route |
| Packets of the same flow reappear at R1/R2 captures with decreasing TTL | Strong evidence of packets returning to a previous hop | Must match flow, timestamp, packet ID, and tunnel policy |
| Route to destination on R1 points to R2, and on R2 points to R1 | Configuration capable of forming a loop | Must verify those routes are active in the right table/VRF and handling the same traffic |

A traceroute showing `*` at a hop is **not** proof of a loop or a broken hop; the device may not answer ICMP probes or may rate-limit replies.

### 5.2. Measurements When Suspecting a Loop

```bash
# Linux: traceroute by IP, avoiding reverse DNS lookups.
traceroute -n 203.0.113.50

# Try TCP mode if the traceroute version supports it.
# Useful for comparing the path to a specific service port.
traceroute -n -T -p 443 203.0.113.50

# Watch ICMP Time Exceeded on the relevant interface (requires capture permission).
sudo tcpdump -ni eth0 'icmp'
```

Traceroute sends probes with increasing TTL and observes routers replying when TTL expires. Because ICMP replies, ACLs, ECMP load balancing, or NAT can vary per probe, test the **same destination, same protocol/port multiple times**, then compare routing tables on suspect hops. In per-flow ECMP networks, probes can take different branches if the 5-tuple changes; if the tool supports it and you have permission, use a flow-stable probe option.

Evidence from captures:

- Record **source/destination IP, protocol, flow, IP ID when useful, TTL, timestamp**, and capture interface.
- If capturing on R1 and R2, match packets of the same flow and observe TTL decrementing across hops.
- If suspecting a loop behind NAT/tunnels, correlate IP/port translations or outer/inner headers per system architecture.

To fix a loop, correct the configuration or route source creating the cycle (e.g., wrong static route, missing more-specific route, unstable routing convergence). Never "fix" it by increasing TTL, which merely allows packets to circulate longer before being dropped.

## 6. Overlapping Networks: When One IP Has Two Meanings

**Overlapping networks** commonly occur when two independently designed parties both use RFC 1918 private addresses—for example, an office and a partner both using `10.20.30.0/24`. When connecting via VPN or inter-domain routing, the same IP can represent **two different devices**.

Example:

```text
Office:
  Direct LAN:    10.20.30.0/24 on eth0
  Laptop:        10.20.30.40/24

Partner network via VPN:
  Larger range:  10.20.0.0/16 via tun0
  Target host:   10.20.30.90

Routes on laptop:
  10.20.30.0/24 dev eth0
  10.20.0.0/16  dev tun0
```

Destination `10.20.30.90` matches both, but `/24` is more specific than `/16`; the host will typically try to ARP on the **office LAN**, even though the user wants `10.20.30.90` at the partner site. If a LAN device happens to hold that same IP, the connection may even reach the **wrong device**, which is more dangerous than a simple timeout.

### 6.1. Overlap Signs to Investigate

- VPN shows connected; some partner subnets work, yet **one prefix** times out or goes to the LAN.
- `ip route get` / `Find-NetRoute` chooses an unexpected interface because a more specific on-link route exists.
- Two sites advertise overlapping `10.x.x.x` ranges or overlapping NAT/overlay ranges, especially after mergers/partnerships.
- A received route advertisement and a connected prefix both match a destination.
- BGP/OSPF advertises a broad aggregate while a specific subnet exists internally via another path.
- Some IPs overlap across separate VRFs/tunnels and only break after route-leaking or NAT changes.

### 6.2. Overlapping Prefixes Can Be Completely Valid

For example, a router advertising `10.0.0.0/8` to the core while learning detailed `10.20.0.0/16` and `10.20.30.0/24` prefixes is **normal routing hierarchy**. An issue arises when the selected route does not serve the intended destination, or two address domains **reuse the same IPs** without isolation.

Architectural solutions vary by system and include re-addressing, controlled bidirectional NAT, separate VRFs, address translation over VPN, proxies/L7 gateways, or engineered policy routing. These are system-level changes requiring coordination across network, security, and application owners; diagnosis requires **verifying first**, rather than immediately proposing to delete routes or re-IP hosts.

### 6.3. Check Both Directions and Post-NAT

A client may send packets to the right NAT gateway while the backend receives translated source/destination addresses. During diagnosis, record:

1. Destination IP **requested by the application** and the resolved hostname.
2. Source/destination IP **pre-NAT** at the client/VPN.
3. Source/destination IP **post-NAT** seen by the firewall/server.
4. Routes for each address in every routing domain/VRF.
5. Local and remote subnets permitted to be advertised, avoiding inference from a single routing table.

If source and destination IPs are translated, the return route must match the **post-translation address seen by the endpoint or gateway**; checking only the reverse route to the original IP can lead to the wrong conclusion.

## 7. Checking Effective Routes on Linux

Run checks on the **host and network namespace of the failing application**. Replace example IPs/interfaces with real data. The commands below are read-only (unless your environment uses custom wrappers/tools).

### 7.1. Gathering Interfaces, IPs, Routes, and Rules

```bash
# Interface addresses and states; include VLAN/VPN/bridge if present.
ip -br link
ip -br -4 address

# Common main table and default route.
ip -4 route show table main
ip -4 route show default

# Policy rules selecting routing tables.
ip -4 rule show

# List routes across all readable tables.
ip -4 route show table all

# Inspect IPv6 if the service has AAAA records.
ip -6 route show
ip -6 rule show
```

Do not just look at `ip route show` and ignore `ip rule`: the application may hit a **different table** due to source, mark, VRF, or policy. Multiple interfaces can have default routes; do not assume the lowest metric is always used for every destination.

### 7.2. Asking the Kernel Which Route It Uses for the Exact Destination

```bash
# Look up the route to the exact destination IP at test time.
ip -4 route get 203.0.113.50

# To check the case where packets have a specific source IP:
ip -4 route get 203.0.113.50 from 192.0.2.10

# IPv6 example.
ip -6 route get 2001:db8:30::50

# Neighbor/ARP when traversing IPv4 Ethernet.
ip -4 neigh show

# Watch route changes if suspecting VPN/DHCP/controller recently added or withdrew routes.
ip monitor route
```

Illustrative hypothetical output:

```text
$ ip -4 route get 203.0.113.50
203.0.113.50 via 192.0.2.1 dev eth0 src 192.0.2.10
```

This is the **kernel's expected decision** in the lookup context. It shows gateway `192.0.2.1`, interface `eth0`, and expected source IP `192.0.2.10`; it **does not prove** packets reached B. A flow using a socket bound to a specific source/interface, a policy mark, or another namespace can pick a path different from the default lookup result.

If the command reports no route, record the exact error, timestamp, and destination IP. If it returns a valid gateway yet connections still fail, proceed to check ARP/NDP, packet captures, firewalls, and the next hop.

### 7.3. Checking from the Correct Namespace or VRF

Docker/containers/Kubernetes have their own routes and source IPs. When an application runs inside a container, test with tools available in the **actual container/namespace**, combined with the host/node and network devices. Never treat the host's `ip route get` output as representative of a pod.

In a VRF environment, use the platform tools for the VRF actually carrying the traffic. Reading only the main routing table can be completely misleading. When you lack permission to read routing tables on intermediate components, clearly report **where evidence is missing**, then hand off that check to the device owner.

## 8. Windows and macOS: Collecting Equivalent Data

### 8.1. Windows PowerShell

```powershell
# Interfaces, IPs, and gateways.
Get-NetIPConfiguration

# All IPv4 routes; inspect DestinationPrefix, NextHop, RouteMetric.
Get-NetRoute -AddressFamily IPv4

# Default routes may appear on multiple interfaces.
Get-NetRoute -AddressFamily IPv4 -DestinationPrefix '0.0.0.0/0'

# Interface metric, combined with route metric during preference analysis.
Get-NetIPInterface -AddressFamily IPv4 |
  Format-Table InterfaceAlias, InterfaceIndex, InterfaceMetric -AutoSize

# Windows best-route lookup to the destination.
Find-NetRoute -RemoteIPAddress 203.0.113.50

# View routing table via traditional utility.
route print -4

# Diagnose routing and service port connectivity.
tracert -d 203.0.113.50
Test-NetConnection 203.0.113.50 -Port 443 -InformationLevel Detailed
```

`Find-NetRoute` helps see the selected route/source for a destination in the appropriate context. Windows may hold routes across VPNs, Hyper-V, and multiple adapters; record **InterfaceIndex, InterfaceAlias, NextHop, and metrics**. A successful `Test-NetConnection` on TCP 443 only proves TCP connectivity at test time and does not verify TLS/HTTP.

### 8.2. macOS

```bash
# View interfaces and IPv4.
ifconfig

# IPv4 routing table.
netstat -rn -f inet

# Effective route to destination IP.
route -n get 203.0.113.50

# Traceroute and IPv4 ARP/neighbors where appropriate.
traceroute -n 203.0.113.50
arp -an
```

On macOS, names like `en0`, `en1`, and `utunX` commonly appear; VPNs can change routes per session. Route syntax and field names differ across versions, so save raw output with timestamps. If applications use proxies, note that `curl` and browsers may take different paths even on the same machine.

## 9. Choosing Measurement Tools and Interpreting Limits

| Tool / Source | Helps Answer | Cannot Conclude Yet |
|---|---|---|
| `ip route get`, `Find-NetRoute`, `route -n get` | Which route/next hop/interface does the host expect to choose? | Can intermediate routers forward it, or did the server receive packets? |
| Routing table on router/VRF | How has the device learned/installed routes? | Do packets pass ACLs, neighbors, FIB, and the return path? |
| `ip neigh`, `Get-NetNeighbor` | What neighbor entry state exists for the IPv4/IPv6 next hop? | Are TCP/TLS/HTTP to the endpoint healthy? |
| `ping` | Are there ICMP Echo Replies, RTT, and what response rate? | If no reply, is the route definitely wrong, or is HTTPS definitely broken? |
| `traceroute`/`tracert` | Which hops answered TTL/Hop Limit probes along the observed path? | Is a `*` hop broken; do probe results match every TCP flow? |
| `mtr` | Probe statistics per hop over a period of time | Is intermediate-hop loss actual transit loss; router may rate-limit ICMP |
| `tcpdump`/Wireshark/`tshark` | On which interface did packets actually appear, TTL/ports, ICMP errors? | A single capture alone cannot pinpoint an unobserved drop hop |
| Firewall/VPN/route-controller logs | What are accept/deny, NAT, route updates, tunnel/peer states? | The entire path if logs from the other side are missing |
| `curl -v`, app/backend logs | What is the DNS/TCP/TLS/HTTP outcome and latency? | That every HTTP 5xx is a routing error |

### 9.1. Testing with the Proper Protocol

```bash
# Linux: test TCP to expected IP/port.
nc -vz -w 3 203.0.113.50 443

# Test HTTPS by hostname, with connection and TLS/HTTP details.
curl -v --connect-timeout 3 --max-time 10 https://api.example.com/

# Pin destination IP while preserving HTTP Host and TLS SNI for control tests.
curl -v --resolve api.example.com:443:203.0.113.50 \
  https://api.example.com/
```

If HTTPS goes through a proxy, `curl` may connect to the **proxy** instead of the origin IP; inspect proxy environment variables, app settings, and logs before interpreting routes to the origin. If DNS returns multiple A/AAAA records, each attempt may pick a different IP; when comparing routes, pin the IP in a controlled manner.

### 9.2. Capturing at Both Ends When Suspecting Wrong Routes or Missing Return Paths

```bash
# Run before reproducing the issue, on the actually relevant interface.
sudo tcpdump -ni eth0 -tttt \
  '(host 203.0.113.50 and tcp port 443) or icmp'

# To save a PCAP for detailed reading in Wireshark/tshark:
sudo tcpdump -ni eth0 -s 0 -w route-issue.pcap \
  '(host 203.0.113.50 and tcp port 443) or icmp'
```

The `icmp` clause is intentionally broad to catch **Time Exceeded/Unreachable messages from intermediate routers**, which carry source IPs different from the server's IP. Capture briefly and filter further when reading the file; for IPv6 checks, use `icmp6`/ICMPv6 accordingly. If NAT or tunnels are present, filters on the far side may need the **translated IP/port or outer tunnel** addresses. Avoid concluding "packets were blocked" simply because a badly filtered capture saw nothing.

If A sees SYN leave and B sees SYN arrive and sends SYN-ACK, yet A does not see SYN-ACK, prioritize investigating the **return path** and intermediate devices. If B does not see SYN, prove that B's capture used the right interface, time window, policy, and post-NAT address before pinpointing the suspect segment.

**Data safety:** PCAPs can contain internal IPs, tokens, or unencrypted app data; restrict capture duration, filters, and storage permissions. Do not share raw captures broadly without sanitizing sensitive information.

## 10. Step-by-Step Investigation Workflow

### Step 1 — Define Symptom, Scope, and Measurement Points

Record who is failing (one host, subnet, VLAN, site, VPN), which IP/hostname, port/protocol, timestamps, frequency, and controls. A good description:

> From host A in VLAN 20, TCP to `203.0.113.50:443` timed out 8/10 times at 09:00–09:10; from host B in VLAN 30 to the same destination/port it succeeded. DNS on both hosts returned the same IP. VPN on A was active.

This is still only the symptom; do not claim a router fault yet.

### Step 2 — Separate DNS from Actual Destination IP

Confirm the resolved IP and the IP actually selected by the client. The same hostname can return multiple addresses depending on time, location, IPv4/IPv6, caching, or load balancing. When comparing routes, use the **exact same destination IP** and note protocol/port.

### Step 3 — Look Up the Route on the Source Host

Record the effective route, source IP, next hop, interface, and routing table/VRF. If a route is missing, check the default route or relevant rules. If the wrong path is selected, compare matching prefixes, dynamic/static routes, and policies. If the route looks right, check neighbors and packets leaving the interface.

### Step 4 — Trace Hop by Hop and Check the Return Path

Use traceroute with awareness of its limits; correlate router routes/FIBs at each hop, firewall/NAT/VPN logs, and captures at two or more points if needed. Check the route from the server back to the **post-NAT** source address. If repeating hops appear, compare both routers and TTL/Hop Limit to verify a loop.

### Step 5 — Check Prefix Overlap and Differences Between Sources

Compare local subnets, remote subnets, more specific routes, VRFs, policies, and NAT. A failure occurring only when VPN is enabled can indicate address overlap or route changes. Do not treat all overlapping prefixes as errors if the design uses valid route hierarchy.

### Step 6 — Record Hypotheses with Confidence Levels

For example: "Route `10.50.8.0/24` causes A to choose Ethernet, differing from the intended VPN path. This is route lookup evidence; have not yet verified whether host B and intermediate routers have the same result." Each hypothesis needs a test to **confirm or refute** it.

### Step 7 — Apply Controlled Remediation and Re-Measure

Once the system owner confirms the intended route/mechanism, fix only the verified target. Record before/after configurations and a rollback path, assessing impact on other sources/destinations. Re-test **the same source, same destination IP, protocol/port, and a sufficient duration**. Verify route lookups, TCP/TLS/HTTP, and logs to confirm the issue is truly gone.

## 11. Five Practical Scenarios

### Scenario A — Missing Default Route on Client

**Symptom:** Linux host A has `192.0.2.10/24`. It can ping hosts in the same subnet, but cannot connect to `203.0.113.50:443`.

**Hypothetical data:**

```text
$ ip -4 route show
192.0.2.0/24 dev eth0 proto kernel scope link src 192.0.2.10

$ ip -4 route get 203.0.113.50
RTNETLINK answers: Network is unreachable
```

**Evidence-based conclusion:** Within the table/context examined, the host lacks a route to `203.0.113.50`; intra-subnet connectivity can still work. Compare gateway design, DHCP leases, policy routing, and route provisioning sources. **Do not conclude** the website or server-side firewall is broken.

**Post-fix:** Confirm the route to the destination appears, the next hop is reachable, TCP to 443 completes, and the service returns expected responses. Do not add an unapproved default gateway solely based on this test.

### Scenario B — More Specific Route Pushes Traffic Off VPN

**Symptom:** VPN is connected; `10.50.8.25` is unreachable while `10.50.9.25` works.

**Hypothetical routing table:**

```text
10.50.0.0/16  via 10.40.0.1 dev tun0  metric 50
10.50.8.0/24  via 192.0.2.1 dev eth0 metric 200
default       via 192.0.2.1 dev eth0 metric 100
```

**Analysis:** `10.50.8.25` matches the `/24` route and goes via Ethernet; `10.50.9.25` does not match `/24` and goes via VPN through `/16`. Check when the `/24` route was installed (DHCP, VPN client, admin action, script) and whether it matches the design.

**Confirmation checks:** `ip -4 route get` for both IPs, interface states, packet captures on `eth0`/`tun0`, and TCP results. Conclude "wrong route" only if that Ethernet path violates the intended route for subnet `10.50.8.0/24`.

### Scenario C — Routing Loop Between Two Routers

**Symptom:** A new network `203.0.113.0/24` is unreachable; traceroute to that destination repeats two hops when ICMP replies occur.

**Hypothetical config data:**

```text
R1: 203.0.113.0/24 -> next hop R2
R2: 203.0.113.0/24 -> next hop R1
No more-specific route or active connected route exists to the destination.
```

**Analysis:** Both devices may be forming a loop where packets return to the previous router and TTL drops. To conclude, inspect R1/R2 in the **right VRF/routing table**, verify installed forwarding routes, and correlate packet captures/ICMP Time Exceeded and traceroutes over time. Missing hops or a single repeated address in traceroute alone does not guarantee a loop.

**Post-fix:** Configuration/route source is fixed per design, traceroute no longer loops, end-to-end TCP/TLS/HTTP work; monitor convergence if dynamic routing is used.

### Scenario D — LAN and VPN Have Overlapping Subnets

**Symptom:** Host A on LAN `10.20.30.0/24` wants to access partner server `10.20.30.90` over VPN. The VPN advertises `10.20.0.0/16`.

**Data:**

```text
10.20.30.0/24 dev eth0
10.20.0.0/16  dev tun0
```

**Conclusion:** Destination `10.20.30.90` matches the more specific local `/24`, so route lookup shows the host attempting to send packets onto the LAN and broadcast ARP for that IP, **not over the VPN**. This is evidence of address-space collision in a two-domain connectivity problem.

**Engineering direction:** Document whether both sides use the exact same IPs on devices or only share an overlapping prefix; work with network owners to design appropriate NAT, routes/VRFs, or re-addressing. Do not delete the on-link route or force one overlapping IP onto the VPN, as that can break LAN resource access.

### Scenario E — Outbound Arrives, Return Path Is Wrong or Blocked

**Symptom:** A sends TCP SYN to B; packet capture on B sees SYN arrive, yet A times out.

**Targeted checks:**

1. Capture on A and B during the same interval, recording pre- and post-NAT IPs/ports.
2. On B, check whether SYN-ACK or RST is generated.
3. Look up the route on B to the **source address B actually sees**; check gateway, firewall/ACL, VRF, and return NAT.
4. If B sends SYN-ACK yet A does not receive it, divide the path into measurable segments and check logs on firewalls or gateways.
5. If B does not generate SYN-ACK, check B's listener, kernel/firewall, and application before blaming routing.

**Proper conclusion:** There is evidence the connection fails to complete and the return path requires inspection. **Do not claim a missing route** without seeing the corresponding route lookup or drop log.

## 12. Common Analytical Traps

### 12.1. Over-Relying on Ping and Traceroute

ICMP Echo may be blocked or rate-limited. Traceroute often uses UDP/ICMP/TCP probes that can differ from app packets in port, policy, and ECMP. A `*` hop does not automatically prove a dead hop; low ICMP reply rates from an intermediate router do not mean transit traffic **passing through** it is dropping at the same rate.

When troubleshooting HTTPS apps, measure TCP 443, TLS, and HTTP against the exact hostname/IP; some services use HTTP/3/QUIC over UDP 443, requiring UDP path checks when applicable.

### 12.2. Ignoring the Return Path, NAT, and Stateful Firewalls

A route from A to B may be right while SYN-ACK traverses a different firewall, lacks matching NAT, or is dropped by a stateful firewall. Check both directions, conntrack/session logs, and the source/destination seen by each device. Do not label every TCP timeout a missing route or loop.

### 12.3. Confusing "Displayed Route" with "Route in Use"

A route in the `main` table can be overridden by policy routing, VRFs, application binding, or container networking. A route learned by BGP/OSPF may not be installed in forwarding as expected; ECMP can distribute flows by hash. Look up the exact source/destination and port/protocol when higher-layer policies apply.

### 12.4. Seeing Overlapping Prefixes and Deleting Valid Routes

In networks with route summarization, simultaneously having `10.0.0.0/8`, `10.20.0.0/16`, and `10.20.30.0/24` can be completely normal. The issue is **the path chosen for the target IP**, not overlap on paper.

### 12.5. Overlooking IPv6

A host can have a valid IPv4 default route while its IPv6 default route is wrong or missing, causing hostnames with AAAA records to fail. IPv6 uses **Hop Limit** instead of TTL and Neighbor Discovery instead of ARP; use `ip -6 route get`, `ip -6 neigh`, and `traceroute -6` if supported, and compare IPv4 vs. IPv6 tests.

### 12.6. Omitting Time Context

VPN reconnects, DHCP renewals, dynamic routing convergence, link failovers, and controller route updates can make failures intermittent. A routing table snapshot taken after the failure disappears does not prove the route **at the time of failure**. Record timestamps/timezones and, when needed, monitor route updates/logs to capture evidence as the issue happens.

## 13. Reproducible Routing Report Template

Hypothetical example to hand off to the network team:

```text
Incident       : Host A cannot reach 10.50.8.25:443 when VPN is active
Time           : 2026-12-08 09:00–09:10 ICT (UTC+07:00) [example]
Scope          : Only hosts/groups with specific 10.50.8.0/24 route
Test source    : 192.0.2.10, Linux host, app running on host
Destination    : 10.50.8.25:443 (IP confirmed from DNS result)
Expected route : 10.50.0.0/16 via tun0, next hop 10.40.0.1
Observed route : 10.50.8.0/24 via eth0, next hop 192.0.2.1
Evidence       : ip route get picks eth0; TCP 443 times out; timestamps recorded
Control check  : 10.50.9.25 via tun0 works; host B with different routes works
Hypothesis     : More specific route sends traffic to 10.50.8.25 down wrong path
Unconfirmed    : What/who created the /24 route; whether return path has other issues
Next step      : Check origin of /24 route and VPN split-tunnel design
Post-fix check : Re-measure route, TCP/TLS/HTTP from A; correlate VPN/target logs
```

Clearly state the **measurement points and confidence level**. If you lack access to router R2 or firewall logs, report that missing evidence rather than filling it in with guesswork. Logs and PCAPs may contain internal addresses or sensitive information, so store them in controlled systems and share them only within the necessary scope.

## 14. Self-Check Exercises

### Exercise 1 — Which Route Takes Precedence?

Given the routing table (with no other policies/VRFs):

```text
10.60.0.0/16   via 10.40.0.1 dev tun0  metric 20
10.60.8.0/24   via 192.0.2.1 dev eth0 metric 100
0.0.0.0/0      via 192.0.2.1 dev eth0 metric 10
```

Question: Which routes will `10.60.8.22`, `10.60.9.22`, and `203.0.113.22` use?

**Answer:** `10.60.8.22` uses `/24` via `eth0`; `10.60.9.22` uses `/16` via `tun0`; `203.0.113.22` uses the default route via `eth0`. Metric does not make `/0` beat a more specific route under this assumption.

### Exercise 2 — Where Is the Route Missing?

Host A has a default route to R1, and R1 knows the route to network B, but the next router R2 has no route to network B. A's TCP connection to B times out. What data do you need to collect to distinguish a missing route on R2 from a firewall block at R2?

**Hint:** Route/FIB on R2 for the right VRF/destination, next hop state, policy drop/ICMP logs, and packet captures before/after R2; also check the return path and whether packets actually reached R2.

### Exercise 3 — Is It Definitely a Loop?

Traceroute to an IP shows the same address at hop 4 and hop 6, while other hops show `*`. List at least three checks to perform before declaring a routing loop.

**Hint:** Re-run with flow-stable probes, compare ICMP/TCP probes, look up routes on the suspect hops in the right VRF, capture packets/TTL at multiple points, and check ECMP/NAT/tunnels; a single repeated IP once is not sufficient proof.

### Exercise 4 — LAN and VPN Overlap

Host A has route `10.20.30.0/24 dev eth0`, and the VPN advertises `10.20.0.0/16 dev tun0`. You need to reach partner server `10.20.30.90`. Explain why traffic may not traverse the VPN and name two types of information to verify before proposing a solution.

**Answer:** The on-link `/24` route is more specific than `/16`, so the host prefers `eth0`. Verify the actual address ranges on both sides, routes/policies/VRFs, NAT, and connection design; resolving it may require re-addressing/NAT/VRF changes decided by the system owners.

### Exercise 5 — Outbound Works Yet TCP Still Times Out

Packet capture on server B sees SYN arrive from A, and B sends SYN-ACK, which A does not receive. The route from A to B is correct. Choose the priority investigation steps.

**Hint:** Route on B to the source address B sees, stateful firewall/NAT on the return path, asymmetric routing, captures near both gateways, and ACL policies; do not assume DNS or A's route is the cause.

### Exercise 6 — Comparing IPv4 and IPv6

A hostname has both A and AAAA records; the application succeeds intermittently and fails intermittently. Which measurements should you record to determine whether the cause is IPv6 routing, DNS, TCP/TLS, or load balancing?

**Hint:** The IP chosen by the client on each attempt, route lookups for both A and AAAA, source IP, protocol and port, `curl -4`/`curl -6` results (if supported), DNS answers, timestamps, and server logs. Keep test conditions consistent for comparison.

---

**Key takeaway:** To detect missing routes, wrong routes, routing loops, and overlapping networks, always answer: **"Where do packets leave from, to which exact IP, in which table/VRF, via which next hop and interface, and can they reach intermediate hops and return?"** The routing table is the starting point, while decisive evidence comes from context-accurate route lookups, packet observations, logs, and bidirectional checks. Once routing errors are separated from DNS, TCP, TLS, and HTTP errors, remediation is well-founded and verifiable.

