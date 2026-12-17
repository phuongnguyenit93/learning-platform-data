# Checking the Default Route, Next Hop, and Gateway Reachability

A workstation with a valid IP address and DNS can still reach hosts on the same VLAN while failing to connect to applications on another network. Similarly, a server may respond to requests from its local subnet while failing for users at a branch office. In such cases, you need to check the **selected route**, the **next hop to which packets are actually sent**, and **forwarding reachability through the gateway**, rather than rushing to change DNS, firewall rules, or reboot the router.

This lesson belongs to the **Routing** chapter of the **NETWORK_TROUBLESHOOTING** module. You will build a workflow to define symptoms and impact scope, read IPv4/IPv6 routing tables, distinguish a default route from a more specific route, verify connectivity to the next hop at Layer 2 and Layer 3, inspect logs/captures to locate the failure point, and then correlate TCP, TLS, and HTTP to verify the outcome. The goal is to isolate the root cause from measurable evidence and avoid guesswork configuration changes.

## 1. Four Concepts to Distinguish

| Term | Diagnostic Meaning | Example |
| --- | --- | --- |
| **Route** | A rule for selecting the path for IP packets destined to a prefix | `192.0.2.0/24` directly on `eth0` |
| **Default route** | The fallback path when no more specific matching route exists; `0.0.0.0/0` for IPv4, `::/0` for IPv6 | `default via 192.0.2.1 dev eth0` |
| **Next hop** | The next device to which a packet is forwarded along the path to the destination; may be a neighboring router | `192.0.2.1` on the local Ethernet |
| **Gateway reachability** | The ability to deliver frames/packets to the gateway and the gateway's ability to process/forward the request properly | ARP learns the MAC of `192.0.2.1`, gateway has an onward route to the destination |

**Having a default route** does not guarantee the destination is reachable: the next hop may be wrong, Layer 2 connectivity may be broken, the gateway may lack an onward route, ACLs/NAT may drop traffic, or the return path may be missing a route. **A successful gateway ping** only proves one type of traffic to the gateway's own address at that moment; it does not prove the gateway will forward TCP 443 to the server. Conversely, a gateway not replying to ICMP Echo may be due to control-plane protection policies while forwarding still works.

A common point of confusion: a workstation on Ethernet typically needs the next hop to belong to an **on-link** network where it can resolve the hardware address via ARP (IPv4) or Neighbor Discovery (IPv6). In specialized topologies, recursive routes, tunnels, point-to-point links, or **onlink** configurations, next-hop resolution may behave differently. Therefore, inspect the operating system's actual routes rather than making absolute assumptions solely from the IP and subnet mask.

## 2. How Does the Operating System Actually Choose a Path?

Suppose a Linux host has the following **illustrative** configuration:

~~~text
Interface eth0: 192.0.2.10/24
Gateway:       192.0.2.1
Host on same LAN: 192.0.2.20
Remote destination: 203.0.113.80

Routing table:
192.0.2.0/24 dev eth0 proto kernel scope link src 192.0.2.10
default via 192.0.2.1 dev eth0
~~~

The ranges `192.0.2.0/24` and `203.0.113.0/24` are **documentation-reserved addresses**, not real Internet systems for live testing. In a lab, replace them with assigned IP ranges and authorized test targets.

When sending to `192.0.2.20`, the host uses the **`192.0.2.0/24`** route and resolves the MAC of `192.0.2.20` on the LAN. When sending to `203.0.113.80`, the host has no specific route to the destination, so it selects the **default route** and resolves the MAC of **`192.0.2.1`**; the Ethernet frame carries the gateway's destination MAC while the IP packet inside still has **destination IP `203.0.113.80`**. The router receives the frame and makes the next routing decision.

~~~mermaid
flowchart TD
    A["Application sends to destination IP"] --> B{"Look up route by rules/policy"}
    B --> C{"Matching route found?"}
    C -->|No| X["No route: Network unreachable error"]
    C -->|Yes| D{"Is route connected/on-link?"}
    D -->|Yes| E["ARP/ND for destination IP if needed"]
    D -->|No| F["Determine next hop and outgoing interface"]
    F --> G["ARP/ND next hop if on-link Ethernet"]
    E --> H["Send frame/packet out interface"]
    G --> H
    H --> I["Next device checks route, policy, NAT..."]
    I --> J["Destination processes and replies via return path"]
~~~

### Longest Prefix Match Is the Foundational Rule

When multiple routes can match, the system prefers the route with the **longest prefix** within the selected table/policy scope. For example:

~~~text
192.0.2.0/24    dev eth0
203.0.113.0/24  via 192.0.2.254 dev eth0
0.0.0.0/0       via 192.0.2.1   dev eth0
~~~

Destination `203.0.113.80` goes via **`192.0.2.254`** because `/24` is more specific than `/0`, even if the default gateway **`192.0.2.1`** is working. If `.254` no longer exists, changing the default route will **not fix** traffic to `203.0.113.80`; you must find where the `/24` route was installed from.

When routes have the **same prefix**, the operating system or router may select based on administrative distance/route preference, metric, policy, or ECMP; exact behavior depends on the OS and protocol. On hosts with multiple NICs/VPNs, there may also be separate **routing tables and policy rules**. Do not just read the `default` line and assume all traffic follows it.

## 3. Preparing the Incident Record and Control Checks

Before taking action, record:

1. **Source:** hostname, IP/prefix, interface, VLAN/SSID/VPN, OS, routes, and selected source address.
2. **Destination:** IP or hostname, protocol/port; if using a hostname, save the DNS result and which IP the application actually connected to.
3. **Scope:** a single host, a subnet, a VLAN, an entire branch, or only one destination; do other hosts on the same network succeed?
4. **Timing:** last known working time, first failure time, and any recent changes to DHCP, VPN, gateway HA, firewall, or dynamic routing.
5. **Reproducible symptoms:** "Network unreachable" error, timeout, "No route to host", TCP RST, 502/504, or just ping with no reply?
6. **Control checks:** same source to a destination on the LAN, same source to another off-LAN IP, another source to the same destination, and access by IP versus hostname.

Example of a useful description:

> "Since 14:20 (UTC+7), host A `192.0.2.10/24` has failed to reach server `203.0.113.80:443`; same-VLAN host `192.0.2.20` succeeds. Route lookup on A selects `192.0.2.254` for `203.0.113.80`; ARP for next hop `.254` does not complete. The default route is still `192.0.2.1`. Have not yet verified the source creating the `/24` route."

This description establishes measurable boundaries without prematurely blaming the router or firewall.

## 4. Reading the Default Route, Prefix, and Next Hop on Linux

The commands below are **read-only** on a Linux host with the `iproute2` toolset. Substitute the actual interface for `eth0`.

~~~bash
date -Is
ip -br link
ip -4 address show
ip -4 route show table main
ip -4 rule show
ip -4 route show table all
~~~

**What to check:**

- Is the correct IPv4 address/prefix configured on the outgoing interface?
- Is there a default route **`0.0.0.0/0`** in the table that traffic is using?
- Which **via IP**, **dev**, **metric**, and **src** does the default route use?
- Is there a more specific destination route (e.g., `/24`) or an `unreachable`/`blackhole`/`prohibit` route?
- Is there policy routing via **`ip rule`**, VRF, namespace, or VPN causing lookups to bypass the `main` table?

Most importantly, ask the OS **which route it selected for the failing destination**:

~~~bash
ip -4 route get 203.0.113.80
ip -4 route get 192.0.2.20
~~~

Illustrative example output for a valid route:

~~~text
203.0.113.80 via 192.0.2.1 dev eth0 src 192.0.2.10 uid 1000
    cache
~~~

Meaning: packets from this host to `203.0.113.80` are expected to go via next hop `192.0.2.1` on `eth0`, with source `192.0.2.10`. The word **"via"** only indicates the selected next hop; it **does not prove** packets reach the router or that the router forwards them. Some versions may omit the `cache` line or show additional fields.

If you need to compare using a specific source address on a multi-interface host:

~~~bash
ip -4 route get 203.0.113.80 from 192.0.2.10
~~~

The command only tests the route decision for the provided parameters; the real application might bind an interface, source, network namespace, `fwmark`, or use a different VPN/policy. When application behavior and the route lookup differ, investigate those factors.

## 5. Reading the Routing Table on Windows

In PowerShell with appropriate permissions, read-only checks include:

~~~powershell
Get-Date -Format o
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv4
Get-NetIPInterface -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv4
route print -4
Find-NetRoute -RemoteIPAddress 203.0.113.80
~~~

Check:

- **DestinationPrefix:** `0.0.0.0/0` for the IPv4 default route; specific routes can beat the default.
- **NextHop, InterfaceIndex, InterfaceAlias:** the actual next hop and NIC.
- **RouteMetric, InterfaceMetric:** priority indicators during selection among matching routes; prefix must be evaluated first along with Windows rules.
- **IPv4Address and prefix:** whether they match the assigned subnet; VPN/Wi-Fi can insert a new default route.

Illustrative example:

~~~text
DestinationPrefix  NextHop       InterfaceAlias  RouteMetric
0.0.0.0/0          192.0.2.1     Ethernet         0
203.0.113.0/24     192.0.2.254   Ethernet         10
~~~

If `203.0.113.80` fails while other destinations work, the **`203.0.113.0/24`** route should be checked first because it is more specific than default. On Windows, metrics shown in different tools may combine or separate the route metric and interface metric; use **`Find-NetRoute`** output to see the actual selection rather than manually comparing a single number.

## 6. Checking Next-Hop Reachability on Ethernet

Once you know the next hop, ask: **can the source host deliver frames to the gateway on the same link?** On IPv4 Ethernet, the OS typically uses ARP to find the next hop's MAC; on IPv6 it uses Neighbor Discovery (ND).

### IPv4: ARP/Neighbor and Layer 2

Linux:

~~~bash
ip -4 neigh show
ip -4 neigh show to 192.0.2.1 dev eth0
ping -n -c 3 -I eth0 192.0.2.1
~~~

Windows:

~~~powershell
Get-NetNeighbor -AddressFamily IPv4
arp -a
ping 192.0.2.1
~~~

Common Linux neighbor states:

| State | Interpretation |
| --- | --- |
| `REACHABLE` | Recent evidence that the neighbor responded; does not guarantee the gateway forwards all traffic properly |
| `STALE` | A MAC mapping exists but needs re-verification when used; **not an error by itself** |
| `DELAY` / `PROBE` | Neighbor discovery is actively checking reachability |
| `INCOMPLETE` | Hardware address resolution in progress; no usable mapping yet |
| `FAILED` | Recent neighbor validation/resolution attempt failed; check link and observe packets |

**Pinging the gateway is neither a sufficient nor a necessary condition** for forwarding. A gateway may rate-limit or block ICMP; conversely, a router's management interface may reply to ping while routes/ACLs/NAT to the destination remain broken.

If next-hop ARP is repeatedly `INCOMPLETE`/`FAILED`, verify:

- Is the link/NIC actually **up**, and are the source IP and prefix correct?
- Is the switchport assigned to the right VLAN; are trunk allowed VLANs, native VLAN, port security, STP, and Layer 2 policies appropriate?
- Is the next-hop address in the on-link domain as designed? Could it be confused with an old router/gateway?
- Has the gateway enabled the right interface/SVI and does it own that IP? Is there ARP inspection/DAI, ARP suppression, or an HA gateway?
- Does a capture show the **ARP request** from the source and the **ARP reply** from the gateway? If the gateway sends a reply but the client does not receive it, check the return path and switch.

A bounded ARP capture on Linux, with authorized permissions:

~~~bash
sudo tcpdump -i eth0 -nn -e -c 100 \
  'arp or (icmp and host 192.0.2.1)'
~~~

If you see repeated "Who has `192.0.2.1`?" requests with no reply at the source host, the accurate conclusion is **the client did not receive an ARP reply within the capture window**. That is not enough to blame a firewall or a dead gateway. Capture on the gateway port and correlate the MAC table and switch or network device logs.

### On-Link Gateways and Out-of-Prefix Addresses

For a host with `192.0.2.10/24`, `default via 192.0.2.1` is a next hop in the same subnet. If someone configures `default via 198.51.100.1` on `eth0` without a routing mechanism to reach that next hop, the OS may refuse to install the route or fail to resolve the next hop. However, in point-to-point, tunnel, or special `onlink`/recursive routing setups, an out-of-prefix next hop can be supported. Check whether the route was **accepted** by the system and how it resolves, rather than declaring it wrong solely from the IP numbers.

## 7. Gateway Is Reachable, Yet the Destination Is Still Unreachable

When ARP/ND and initial checks to the gateway succeed, troubleshooting is **not over**. The router still needs an onward route; intermediate devices may apply ACLs, NAT, firewall state, policy routing, or traffic shaping; and the destination also needs a return route.

To separate network and service layers, test from the actual source host:

**Linux:**

~~~bash
ip -4 route get 203.0.113.80
traceroute -n 203.0.113.80
curl -v --connect-timeout 5 --max-time 12 \
  https://example.invalid/
~~~

The `curl` command to `example.invalid` is only a **syntax example**, not a real Internet target for live testing; replace it with an authorized, DNS-verified name/URL. **`traceroute`** may not be installed on every machine. When testing a specific IP/port directly, use the real hostname combined with `--resolve` where appropriate to preserve hostname/SNI; avoid disabling TLS verification as a "workaround."

**Windows:**

~~~powershell
tracert -d 203.0.113.80
Test-NetConnection -ComputerName 203.0.113.80 -Port 443 -InformationLevel Detailed
~~~

### Interpreting Traceroute Within Its Limits

Traceroute relies on TTL/Hop Limit to elicit replies from intermediate nodes. A hop printing asterisks **does not mean** that hop drops application packets: routers can block or rate-limit ICMP Time Exceeded, or have ECMP, NAT, or different policies for probe packets. A destination replying to ping or traceroute does not guarantee TCP 443 passes. To locate a drop point, combine source/destination captures, counters, flow logs, and routing decisions **on intermediate devices** at the same timestamp.

### Distinguishing the Forward Path from the Return Path

Suppose client A sends SYN to server B via router R1, and B receives SYN, but A never sees SYN-ACK. This could be due to a firewall on the return path, a wrong return route, mismatched NAT state, or the server not sending a reply. Capturing only at A is not enough to prove R1 blocked it:

1. Capture at A: is SYN sent out? Is any RST, ICMP error, or reply returning?
2. Capture at B or the load balancer: does SYN arrive? Does B send SYN-ACK?
3. Compare routing tables, ACLs, and NAT session/flow logs on devices between A and B for **both directions**.
4. Keep the same 5-tuple, interface, and timestamp for correlation; note that stateful firewalls and NAT may change addresses/ports between observation points.

A correct default route on **host A** does not ensure a route on **host B** back to A's source network exists. The immediate cause may be a missing return path at B or B's router, even though the outbound direction succeeded.

## 8. IPv6: Default Route and Link-Local Gateways

The IPv6 default route is **`::/0`**. On a LAN, routers commonly advertise the default route via **Router Advertisement (RA)**; the next hop is often a **link-local address `fe80::/10`** bound to an interface. Do not treat a link-local gateway as an error: it is only meaningful on the corresponding link and must specify the interface when needed.

Linux:

~~~bash
ip -6 address show dev eth0
ip -6 route show
ip -6 route get 2001:db8:20::10
ip -6 neigh show dev eth0
ping -6 -c 3 -I eth0 fe80::1
~~~

Illustrative example output:

~~~text
default via fe80::1 dev eth0 proto ra metric 1024
2001:db8:10::/64 dev eth0 proto ra metric 256
~~~

**`2001:db8::/32`** is the IPv6 prefix reserved for documentation. When IPv6 behaves abnormally, check which interface is permitted to accept RAs, RA management policy, Neighbor Solicitation/Advertisement, assigned prefixes, the default route, and source-specific routes if any. **DHCPv6 does not automatically replace all RA functions**: IPv6 hosts still commonly learn their default router via RA. Do not equate a working IPv4 gateway with a working IPv6 gateway; a dual-stack application may try IPv6 first and fail due to IPv6 routes or filters.

On Windows, you can inspect:

~~~powershell
Get-NetIPAddress -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv6
Get-NetNeighbor -AddressFamily IPv6
route print -6
~~~

If IPv6 is not used in your organization, document that condition clearly; do not disable IPv6 on a host just because of undiagnosed symptoms.

## 9. Illustrative Diagnostic Scenarios

### Scenario A — Missing Default Route After Static IP Assignment

**Context:** Application server A is assigned static IPv4 `192.0.2.10/24`; it can reach server B `192.0.2.20` on the same VLAN, but cannot reach `203.0.113.80:443`.

~~~text
A$ ip -4 route show
192.0.2.0/24 dev eth0 proto kernel scope link src 192.0.2.10

A$ ip -4 route get 203.0.113.80
RTNETLINK answers: Network is unreachable
~~~

**Symptom:** A can only communicate with the local subnet; off-subnet destinations fail.

**Immediate cause:** There is no matching route to `203.0.113.80` in A's routing context, so the kernel cannot select a next hop. This conclusion comes from route lookup, not DNS/TLS errors.

**Root cause to verify:** The static IP provisioning form or host template omitted the default gateway configuration step; correlate the request, deployment history, and configuration management state. If A is intentionally restricted to internal network access only, **do not add a default route on your own**, as the security boundary may have been designed that way.

**Remediation and verification:** After confirming the approved gateway (e.g., `192.0.2.1`) and preparing a rollback plan, an authorized operator updates the route via configuration management; then re-verify the route lookup, next-hop ARP, and TCP/TLS/HTTP to the destination. Do not treat "ping to the Internet" as the sole criterion.

### Scenario B — Default Route Exists, Yet One Destination Fails

**Context:** Host A `192.0.2.10/24` has default via `192.0.2.1`. After enabling a VPN, application traffic to `203.0.113.80` fails while other destinations still work.

~~~text
A$ ip -4 route show
192.0.2.0/24 dev eth0 scope link src 192.0.2.10
203.0.113.0/24 via 192.0.2.254 dev eth0
default via 192.0.2.1 dev eth0

A$ ip -4 route get 203.0.113.80
203.0.113.80 via 192.0.2.254 dev eth0 src 192.0.2.10

A$ ip -4 neigh show to 192.0.2.254 dev eth0
192.0.2.254 dev eth0 FAILED
~~~

**Symptom:** One destination range is unreachable.

**Immediate cause:** The system selects next hop `192.0.2.254` from the specific `/24` route, but cannot resolve the neighbor for that next hop under the test conditions; default `192.0.2.1` is not selected for that destination.

**Candidate root causes:** The VPN software or a route configuration script installed an incorrect `/24` route, or gateway `.254` left the VLAN while the configuration remained. Check VPN connection logs, rules/routing tables, and when the route was created; **do not** delete the route just because it differs from default if it is a required corporate path.

**Control checks:** Test a destination in another range to confirm default still works; verify whether `.254` is an authorized next hop, inspect ARP/captures on both ends, and record route behavior before/after VPN connection. Only apply the exact configuration fix after proving the cause.

### Scenario C — Gateway Replies, Yet TCP Still Times Out

**Context:** Client A and gateway `192.0.2.1` can ARP/ping each other, and route lookup to `203.0.113.80` picks the right gateway. However, TCP 443 times out.

| Illustrative Evidence | Interpretation |
| --- | --- |
| ARP for `192.0.2.1` is `REACHABLE` | Host A has a mapping to the gateway during measurement |
| A sends SYN to `203.0.113.80:443`, receives no SYN-ACK | TCP handshake incomplete from A's perspective |
| Capture at server B sees SYN arrive and SYN-ACK sent | Forward path reached B; check the return path |
| Return-path firewall flow log records drop due to missing route/state | Specific evidence of the mechanism dropping the reply |

**Symptom:** TCP connections from A to the server time out. **Immediate cause:** SYN-ACK is dropped on the return path according to correlated flow logs/captures, not because A lacks a default route. **Root cause** could be a deleted return static route, a NAT/firewall policy change, or path asymmetry after an upgrade; check history and configs before finalizing.

**Remediation:** Following change procedures, fix the exact route/policy on the relevant device; verify TCP 443, then TLS and HTTP from the exact affected source. A successful gateway ping does not represent the entire application flow.

### Scenario D — VLAN Change Makes Default Gateway No Longer On-Link

**Context:** Host C moves to a VLAN with new subnet `198.51.100.0/24` and receives IP `198.51.100.10/24`, but a script still configures the old gateway `192.0.2.1`.

**Evidence to verify:** IP/mask configuration matches the new VLAN, the route to the old gateway is not installed or is considered unreachable, the DHCP/router option on the new VLAN is `198.51.100.1`, and the switchport is in the right VLAN. If the new `.1` gateway is on a different interface, verify the actual routes and corresponding ND/ARP.

**Conclusion:** Do not simply label this "wrong subnet" from the IP numbering. Point out that **the next hop has no valid on-link path** or that **the actual routing table picks the wrong entry**; then confirm an un-updated template/DHCP option during the VLAN migration as the root cause if supported by evidence.

## 10. Common Pitfalls When Reading Routes and Checking Gateways

| Hasty Conclusion | More Reliable Verification |
| --- | --- |
| "There is a default gateway, so routing must be right." | Check route lookup by destination IP, source, interface, policy, and more specific routes. |
| "Gateway ping succeeds, so the network has no errors." | Check forwarding through the gateway, onward routes, ACLs/NAT, TCP/HTTP, and the return path. |
| "Gateway does not reply to ping, so it is dead." | Check ARP/ND, logs/counters, test allowed flows; ICMP may be restricted. |
| "Asterisks in traceroute are where packets are dropped." | Routers may not reply to probes; use captures, counters, and logs on the real data path. |
| "Flushing all routes and adding a new default will fix it." | Back up state, identify the offending route, its origin, and a rollback plan before editing. |
| "Host can ping the IP, so DNS/TLS/HTTP are fine too." | Test each layer and each application endpoint. |
| "The `main` table governs every process." | Check policy rules, VRF, namespace, VPN, source address, and the table actually used. |
| "The problem is only in the client -> server direction." | Correlate captures and routes in the server -> client direction; many failures are on the return path. |

### Limitations to Document in Reports

- Measurements must include **timestamp, source, interface, destination, port, routing table, and VPN state**.
- **`ARP REACHABLE`** and **`ping OK`** mean different things; neither proves the gateway has routes for all destinations.
- Route state can change rapidly during DHCP renewals, VPN connect/disconnect, dynamic protocol convergence, or gateway HA failover.
- In environments with ECMP or policy routing, two different flows can take different paths even to the same destination IP; record the full 5-tuple and routing conditions.
- Changing the default route on a remotely accessed host can **drop your management session**; before making changes, ensure console/out-of-band access or a rollback plan and appropriate authorization.

## 11. Investigation Template and Self-Practice Exercises

### Practical Recording Template

~~~text
Incident ID / timestamp and timezone:
Source (hostname, IPv4/IPv6, prefix, interface, VLAN/VRF/VPN):
Destination (IP or hostname, protocol/port, DNS result if applicable):
Symptom, start time, and impact scope:
Routing table(s), policy rules, and default route:
Route lookup result for exact destination/source:
Next hop/gateway IP, selected interface, metric:
ARP/ND neighbor state, MAC, brief packet capture:
ICMP/TCP/TLS/HTTP checks with timestamps:
Traceroute and limitations of the probe:
Routes/ACLs/NAT/flow logs at intermediate points and return path:
Competing hypotheses and disproving evidence:
Confirmed immediate cause:
Root cause / related change / confidence level:
Recovery action, rollback, and owner:
Before-after comparison and user verification:
Preventive actions, alerts, and owner:
~~~

### Exercise 1 — Which Route Wins?

A host has:

~~~text
default via 192.0.2.1 dev eth0
203.0.113.0/24 via 192.0.2.254 dev eth0
203.0.113.128/25 via 192.0.2.253 dev eth0
~~~

**Question:** Which next hop does a packet to `203.0.113.180` select? Which next hop does a packet to `203.0.113.80` select?

**Suggested answer:** `.180` belongs to `203.0.113.128/25`, so it selects `192.0.2.253`; `.80` only matches `203.0.113.0/24`, so it selects `192.0.2.254`. Both ignore default because more specific routes exist. This result applies when all three routes are active in the same table/policy and not overridden by another routing policy.

### Exercise 2 — Missing Default Route

Host `192.0.2.10/24` can reach `192.0.2.20` but gets "Network is unreachable" when sending to `203.0.113.80`. The routing table only has `192.0.2.0/24 dev eth0`.

**Suggested answer:** The symptom is off-subnet destinations being unreachable; the immediate mechanism is no matching route to the destination. Check the network plan to confirm whether the host is supposed to reach off-subnet destinations, then trace why the IP provisioning template or DHCP/router option did not create a gateway. After an approved fix, verify lookup, ARP, and TCP to the destination.

### Exercise 3 — Gateway Ping Fails

Host A selects default via `192.0.2.1`, ARP shows the gateway's MAC, and TCP to a server through the gateway **still succeeds**, yet pinging the gateway always times out. Can you conclude the gateway is unreachable?

**Suggested answer:** No. The gateway may restrict ICMP destined to itself while forwarding still works. Distinguish reachability to the gateway's control address from its forwarding function. Check ICMP/CPU guard policies and real traffic metrics; avoid changing the default route just because ping fails.

### Exercise 4 — Forward Path Works, Return Path Fails

Capture on the client only shows repeated SYNs. Capture on the server shows SYN arriving and SYN-ACK being sent, but the server-side router has no route back to the client subnet. Classify the three levels of cause.

**Suggested answer:** The symptom is TCP timeout; the immediate cause is SYN-ACK not returning to the client due to a missing return route confirmed at the router; the root cause may be a configuration change or routing redistribution omitting the source network. Verify change history and intended routes before asserting the root cause.

### Exercise 5 — IPv6 and Link-Local Next Hop

An IPv6 host receives prefix `2001:db8:10::/64` and default route `via fe80::1 dev eth0`. An engineer concludes the gateway is wrong because `fe80::1` is not a global address. Is this assessment correct?

**Suggested answer:** No. IPv6 routers commonly use link-local addresses as next hops, and the host identifies the link via the interface. Inspect RA, Neighbor Discovery, the default route, and IPv6 connectivity through the gateway; do not require the gateway to use a global unicast address to be valid.

## Remember

The **default route** is the fallback when no more specific route exists; the **next hop** is the next device selected, and **gateway reachability** does not mean "every destination behind the gateway works." A reliable workflow is: record the symptom → inspect IPs/prefixes and policies → look up the route for the **exact destination and source** → check ARP/ND to the next hop → correlate forwarding and the return path with logs/captures → test application TCP/TLS/HTTP → re-measure after remediation. When concluding, state clearly what was observed, the evidence-backed immediate mechanism, and the root cause only once the history or configuration that caused it has been verified.
