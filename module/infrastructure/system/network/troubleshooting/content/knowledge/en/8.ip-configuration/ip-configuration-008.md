# Checking IP Forwarding When a Host Acts as a Router or Gateway

A Linux or Windows machine with two network interfaces, each holding a valid IP, is **not guaranteed to forward IP packets between the two networks**. The machine itself may reach the Internet using its own address while workstations using it as their default gateway still cannot connect. In the **NETWORK_TROUBLESHOOTING** module, this scenario requires isolating each stage: client picks next hop, gateway receives packet, OS decides to forward, firewall allows it, packet exits outbound interface, and reply returns to the right place.

This lesson belongs to the **IP Configuration** chapter and guides checking *IP forwarding* through kernel state, routing tables, firewalls, NAT, and packet captures. The goal is to find where traffic stops based on facts rather than toggling features or editing routes by guesswork.

**Example conventions:** `10.24.8.0/24` is a hypothetical private network; `192.0.2.0/24`, `198.51.100.0/24`, and `2001:db8::/32` are reserved for documentation. The IPs and hostnames in this lesson **do not describe real active services**. Replace them with lab addresses or systems you are authorized to inspect.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain when a machine genuinely acts as an **L3 router** and why two active NICs do not prove IP forwarding is enabled.
2. Distinguish **forwarding**, **routing**, **firewall**, **NAT**, **bridging**, **proxying**, and DHCP services so one fault is not mistaken for another.
3. Check IPv4/IPv6 forwarding state on Linux and Windows, and inspect routes/rules applying to packets **arriving from clients**, not just packets originated on the gateway.
4. Correlate outbound and return paths, filtering policies, SNAT/DNAT, and connection states to explain why clients receive no replies.
5. Capture packets on both interfaces of a gateway, correlate the same flow pre- and post-NAT, and identify which segment needs further inspection.
6. Document evidence, inference boundaries, and re-measure the exact client→service flow after administrators apply a fix.

## 2. What IP Forwarding Is and What It Is Not

**IP forwarding** is the ability to receive an IP packet whose destination address **does not belong to the machine itself** on one interface, determine the next hop/egress interface via routing tables and policies, and forward the packet out another or appropriate interface. Routers normally decrement **IPv4 TTL** or **IPv6 Hop Limit** when forwarding. For IPv4, the router also updates the header checksum for the TTL change. It may generate ICMP errors in certain cases depending on policy configuration.

A single machine may act simultaneously as gateway, firewall, NAT device, or VPN endpoint, yet each function solves a different problem:

| Mechanism | What It Actually Does | Misconception to Avoid |
| --- | --- | --- |
| **IP forwarding (L3)** | Forwards packets from source network to target network per route/policy | Having two IPs does not mean forwarding is active |
| **Routing table / policy routing** | Decides next hop, interface, routing table by source/mark/policy | Having a default route on the gateway does not prove all sources are forwarded |
| **L3/L4 Firewall** | Permits/blocks or tracks stateful flows | Enabling forwarding does not automatically open all `FORWARD` rules |
| **SNAT/MASQUERADE** | Rewrites source address (and optionally port) so replies route back to NAT device | NAT does not replace the need for routes and forwarding policies |
| **DNAT/port forwarding** | Rewrites destination address/port per service rule | "Port forwarding" does not imply general IP forwarding works for all flows |
| **L2 Bridge** | Forwards frames across bridge ports by MAC, normally without IP routing | A bridge can forward frames even with host IPv4 forwarding disabled |
| **Application proxy** | Accepts one app connection and opens a separate connection on the client's behalf | A proxy can serve requests with kernel IP forwarding disabled |
| **DHCP/RA** | Supplies addresses, gateway, prefix, and/or network parameters | Issuing valid leases does not prove the router forwards packets |

When the gateway itself fetches a website with `curl`, traffic usually uses the locally originated **OUTPUT** path. Client packets traversing the router use the **FORWARD** path. These two paths can differ in source interface, firewall rules, policy routing, NAT, and permissions.

## 3. End-to-End Scenario Diagram

Suppose Linux host `GW` has two interfaces:

- `lan0`: `10.24.8.1/24`, connected to the user network.
- `wan0`: `192.0.2.2/30`, connected to upstream router `192.0.2.1`.
- Client `C`: `10.24.8.42/24`, default gateway `10.24.8.1`.
- Test server `S`: `198.51.100.20`, HTTPS on TCP/443.

```mermaid
flowchart LR
    C["Client C<br/>10.24.8.42/24<br/>GW 10.24.8.1"] --> L["GW: lan0<br/>10.24.8.1/24"]
    L --> F["GW: routing<br/>FORWARD + NAT if any"]
    F --> W["GW: wan0<br/>192.0.2.2/30"]
    W --> U["Upstream<br/>192.0.2.1"]
    U --> S["Server S<br/>198.51.100.20:443"]
```

Logical path of a new HTTPS packet:

1. C sees destination `198.51.100.20` is outside `10.24.8.0/24`, so it sends the frame to the MAC of default gateway `10.24.8.1` (normally after ARP resolution).
2. GW receives the IPv4 packet with **source IP `10.24.8.42`, destination IP `198.51.100.20`**, and looks up routes/policies in the context of a **packet arriving on `lan0`**.
3. If IP forwarding is enabled, the route is valid, and firewall permits it, GW forwards the packet out `wan0` to upstream `192.0.2.1`. If SNAT is configured, source IP on `wan0` may change to `192.0.2.2`; without SNAT, source IP stays `10.24.8.42`.
4. The server or an intermediate device replies. Replies must have a route back to GW and pass firewall/conntrack before GW forwards them back to C. A working outbound direction **does not guarantee a valid return path**.
5. After the TCP handshake come TLS and HTTP. Only when the application test receives the expected response can end-to-end operation for that flow be confirmed.

`192.0.2.0/24` and `198.51.100.0/24` must not be used for real Internet tests. This topology is for **simulated routing labs** where learners build paths to a test server.

### Forwarding Does Not Mean "Automatically Knowing the Return Route"

If upstream or downstream routers **lack a route back to `10.24.8.0/24`** and GW does not SNAT, outbound packets may be forwarded yet replies never return. In enterprise networks with full symmetric routing, NAT is often **unnecessary**. On private networks exiting to the public Internet, SNAT is commonly applied at the edge, though whether NAT sits on GW or another device depends on the architecture.

## 4. Start with Symptoms and Scope, Do Not Change Configuration Yet

A good investigation request states clearly: **which client**, **which gateway**, **which target IP/port**, **which timestamp**, **which path**, and **which error**. Avoid writing only "gateway has no Internet."

Hypothetical fault report example:

> "09:15 ICT, C (`10.24.8.42`) cannot connect TCP/443 to S (`198.51.100.20`) via `10.24.8.1`; GW connecting TCP/443 to S using GW's own WAN address succeeds. Machine C still reaches `10.24.8.1`; no evidence yet on return route or FORWARD rules."

`GW → S` succeeding proves only a flow **originating on GW**; it does not confirm the **C → GW → S** path. The next question is not "Should we turn on NAT?" but "How far did packets from C travel, and can replies return?"

Record meaningful control checks:

| Checkpoint | Test | Confirmed If Successful |
| --- | --- | --- |
| Client C | Check IP/prefix/default route, ARP to GW | Client has valid config and next hop |
| Client C | TCP/443 or HTTPS to S | Final outcome of the flow needing restoration |
| GW, LAN interface | Observe request arriving from C | Packet reached kernel/capture point on LAN side |
| GW, WAN interface | Observe request exiting outward | Packet passed part of forward path to WAN side per capture point |
| Upstream/server | Confirm request and reply | Separates forward-path fault from return-path or service fault |
| GW calling S itself | Connection from GW itself (secondary control) | Proves only GW's OUTPUT path for that source/route |

**Note:** ICMP ping may be blocked. The same URL can resolve DNS to different IPs; record the **actual peer IP** before comparing. With a proxy, the gateway might connect to the proxy instead of S.

## 5. Isolation Sequence from Client to Gateway

### 5.1. Confirm the Client Actually Sends Packets to GW

On Linux client:

```bash
# Replace interface per host, e.g. eth0
ip -4 addr
ip -4 route
ip -4 route get 198.51.100.20
ip neigh

# Subject to ICMP policy; ping failing does not prove GW is broken
ping -c 3 10.24.8.1
```

On Windows PowerShell client:

```powershell
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4 | Sort-Object RouteMetric
Test-NetConnection 10.24.8.1 -InformationLevel Detailed
Test-NetConnection 198.51.100.20 -Port 443
```

Inspect **prefix/mask, default route, selected interface, and source IP**. If the client picks a VPN interface or different default gateway, packets may **never reach the GW under investigation**. If ARP to the gateway is incomplete, the issue precedes IP forwarding: VLAN, physical link, gateway address, ARP/neighbor, or L2 policy.

A static IP with the wrong subnet mask can cause the client to ARP for the destination instead of sending to the gateway, or send via an unexpected route. In that case toggling `ip_forward` on GW will not help.

### 5.2. Verify Connectivity to GW with the Right Application Path

Pinging the gateway confirms ICMP Echo went out and was answered (if allowed by GW), **not that GW forwards packets**. Conversely, ping failing may be due to ICMP filtering while ARP and TCP still work.

Keep accurate records of interface, next hop, destination IP, port, and verbatim error messages from real service tests. Do not equate `Connection refused` with timeout: refusal can be a TCP RST from the host or an intermediate device, whereas timeout does not reveal which direction dropped packets.

## 6. Checking Linux: Is IP Forwarding Enabled in the Kernel?

First read state without changing anything:

```bash
# IPv4: global forwarding switch
sysctl net.ipv4.ip_forward

# Alternative read on Linux systems with procfs
cat /proc/sys/net/ipv4/ip_forward

# IPv6: global and per-interface forwarding status
sysctl net.ipv6.conf.all.forwarding
sysctl net.ipv6.conf.lan0.forwarding
sysctl net.ipv6.conf.wan0.forwarding
```

**IPv4:** on standard Linux, `net.ipv4.ip_forward = 0` means IPv4 forwarding in the inspected network namespace is disabled; `1` means enabled in the kernel. If containers/network namespaces are used, read inside the **exact namespace receiving packets**, because each namespace has its own routing tables, interfaces, firewalls, and network sysctls. A bridge or proxy may still pass traffic by another mechanism even when that namespace's IPv4 forwarding is 0.

**IPv6:** `net.ipv6.conf.all.forwarding` and per-interface forwarding control IPv6 router/host mode. Check the exact ingress/egress interfaces and RA/ND settings; never infer "all of IPv6 works" from a single `1`. Enabling forwarding on a host that previously acted as a host can alter how it accepts **Router Advertisements (RA)**; a router interface needing RA from upstream sometimes requires `accept_ra = 2` per design. Never enable forwarding before checking the IPv6 default route's origin.

**Limitation:** a kernel value of `1` is a **necessary condition** for normal L3 routing through Linux, not sufficient to guarantee:

- Client has a route to GW.
- GW has the right egress route for **packets arriving from client**.
- Firewall `FORWARD`/L3 policies permit the flow.
- NAT is present if required by architecture.
- Destination has a return path and replies aren't blocked.
- Physical NIC/VLAN/tunnel actually carries the traffic.

If forwarding is disabled, record it as an **evidenced blocker** for L3 routing in the inspected namespace. Temporary enabling or persistent config (e.g., via admin-managed `sysctl.d`) is a **network change** that requires weighing firewall rules, RA/IPv6 behavior, and security scope—never perform it as a casual guess.

### 6.1. GW Interfaces and Routing Table

```bash
# Check whether interfaces have the right addresses
ip -br addr
ip -4 addr show dev lan0
ip -4 addr show dev wan0

# Main routing table and policy-routing tables
ip -4 route show
ip -4 route show table all
ip -4 rule show

# Route when GW sends its own packet: control check only
ip -4 route get 198.51.100.20

# Simulate route decision for a packet arriving from client via lan0
ip -4 route get 198.51.100.20 from 10.24.8.42 iif lan0
```

For this lesson's topology, the routing table typically needs:

```text
10.24.8.0/24 dev lan0
192.0.2.0/30 dev wan0
default via 192.0.2.1 dev wan0
```

This is an **expected config illustration**, not live host output. `ip route get ... iif lan0` shows the route choice for a packet arriving on `lan0`; however it **does not pass real packets through firewalls or NAT** and does not prove connectivity works. If `ip rule` uses `fwmark`, source, ingress interface, VRF, or custom tables, results depend on matching inputs; missing inputs can make the simulation diverge from real traffic.

### 6.2. Do Not Confuse Default Route with the Route for the LAN

GW must know both the path **to the destination** and **back to `10.24.8.42`**. In this model, the LAN is directly attached, giving `10.24.8.0/24 dev lan0`. If the LAN prefix is wrong or exists in a different namespace/VRF, return packets might be sent out `wan0`.

Upstream, without NAT, a route to `10.24.8.0/24` via `192.0.2.2` is required (per lab topology), and farther routers must also know the path. With NAT, upstream normally sees source `192.0.2.2`, which still needs a path back to that IP and valid conntrack state.

### 6.3. Source-Based Routing, RP Filtering, and Asymmetric Networks

On Linux, **reverse path filtering** (`rp_filter`) can drop IPv4 packets when the kernel's expected return route disagrees with the ingress interface. Inspect **read-only status**:

```bash
sysctl net.ipv4.conf.all.rp_filter
sysctl net.ipv4.conf.lan0.rp_filter
sysctl net.ipv4.conf.wan0.rp_filter
```

Common values: `0` off, `1` strict, and `2` loose. Effective Linux behavior interacts between `all` and per-interface values, plus routing/policy rules. Do not see `rp_filter=1` and instantly declare it the root cause. Correlate source paths, return routes, pre/post captures, and drop logs if available. In multi-homed or asymmetric environments, strict RPF may be relevant, yet changing it must consider anti-spoofing policy.

## 7. Checking Windows When Acting as a Router or Gateway

A Windows machine with multiple NICs does not automatically become a full router. On versions with the NetTCPIP module, inspect IP interfaces, forwarding state, and routes via PowerShell:

```powershell
Get-NetIPConfiguration
Get-NetIPInterface -AddressFamily IPv4 |
    Format-Table InterfaceAlias, InterfaceIndex, ConnectionState, Forwarding, InterfaceMetric
Get-NetIPInterface -AddressFamily IPv6 |
    Format-Table InterfaceAlias, InterfaceIndex, ConnectionState, Forwarding, InterfaceMetric
Get-NetRoute -AddressFamily IPv4 |
    Sort-Object DestinationPrefix, RouteMetric
Get-NetRoute -AddressFamily IPv6 |
    Sort-Object DestinationPrefix, RouteMetric
```

The `Forwarding` field reflects per-interface OS forwarding state. On Windows Server, **Routing and Remote Access (RRAS)**, NAT/routing configuration, firewalls, and related services must also be checked if the host is designed as a gateway. Never assume `Forwarding: Enabled` on one interface means every VLAN, firewall profile, and flow passes.

Windows setups with Internet Connection Sharing, VPN, NAT, or proxies may handle traffic through separate mechanisms; confirm **what role the machine is deployed for** before comparing with a Linux router. Never edit the registry, enable RRAS, or toggle interface forwarding on a user workstation merely to test, as it alters network paths and security posture.

## 8. Firewall FORWARD: Kernel Allows Forwarding, Do Rules Allow Traffic?

On a Linux router using netfilter, traffic destined for an address **not owned by GW itself** usually traverses `FORWARD`; traffic **to GW itself** goes to `INPUT`, while traffic **originated by GW** goes to `OUTPUT`. This distinction explains why "the gateway reaches the Internet, yet clients cannot."

```mermaid
flowchart LR
    I[Frame arrives on lan0] --> P[PREROUTING: DNAT if any]
    P --> R{Route decision}
    R -->|Destined for GW| IN[INPUT: services on GW]
    R -->|Destined externally| FW[FORWARD: firewall/conntrack]
    FW --> N[POSTROUTING: SNAT if any]
    N --> O[Packet exits wan0]
    LOCAL[Process on GW] --> OUT[OUTPUT: local traffic]
    OUT --> O
```

This diagram shows the conceptual IPv4 path through netfilter. In reality, hook priorities, bridges, overlays, policy routing, containers, eBPF/XDP, or hardware offloads can be involved; never substitute the diagram for inspecting real flows.

### 8.1. Inspect Current Rules/Counters Without Modifying

```bash
# If system uses nftables
sudo nft list ruleset

# If using iptables or iptables compatibility layer
sudo iptables -L FORWARD -n -v
sudo iptables -t nat -S

# View interfaces and total counters (not isolated to this flow)
ip -s link show dev lan0
ip -s link show dev wan0
```

A host may use nftables, iptables-nft, iptables-legacy, or higher-level managers like firewalld or Docker/Kubernetes. Never assume two displayed tables are **independent rule sets** or that one empty table means "no firewall"; identify the environment's active backend. `nft list ruleset` may contain internal IPs and sensitive policies: redact before sharing.

Inspect the **forward hook**, default policy, and allow/drop rules by source/destination IP, interface, state, and port:

- A `drop` default policy does not mean all packets are blocked if a matching `accept` rule exists.
- An `accept` rule does not guarantee passage if another rule, hook, or chain elsewhere still filters it.
- Incrementing packet counters prove matching traffic passed during observation; if the rule covers many flows, it may not be the target packet.
- `ct state established,related accept` is typically needed for return traffic in stateful firewalls; it does not permit **new SYN packets** if a `NEW` rule is missing per design.
- Packet drops can come from upstream security policies, hypervisors, cloud networks, or physical appliances rather than the host.

**Separating TCP-layer failures:** if C sends SYN to S and GW receives it without emitting it on WAN, check forwarding status, routes, and `FORWARD` policy. If SYN left WAN yet no SYN-ACK returns, inspect upstream, return routes, or intermediate firewalls—there is no basis yet to blame Linux `FORWARD`.

### 8.2. Firewall Allows DNS but Blocks HTTPS

A client may resolve DNS (UDP/TCP 53 to an internal resolver) yet fail TCP/443 to an external service. That proves DNS works for that specific test, **not** that forwarding works for every protocol/destination. For IPv6, permit essential ICMPv6 messages for Neighbor Discovery/Path MTU Discovery per architecture; indiscriminately blocking all ICMPv6 breaks IPv6 in subtle ways.

## 9. NAT: When Is It Relevant and When Is It Not?

When packets from `10.24.8.42` are forwarded out `wan0` and upstream lacks a route back to `10.24.8.0/24`, two architectural patterns are common:

1. **Routed end-to-end, no NAT:** configure return routes to the LAN network on relevant routers, allow bidirectional policy, and ensure anti-spoofing filters don't block it.
2. **SNAT on the gateway per design:** translate the LAN source IP to an egress address such as `192.0.2.2`, maintaining state so replies to `192.0.2.2` reverse-translate to `10.24.8.42`. `MASQUERADE` is commonly used when the egress address can change.

### 9.1. Before and After SNAT

| Observation Point | Example Source IP:port | Example Destination IP:port |
| --- | --- | --- |
| `lan0` pre-NAT | `10.24.8.42:51000` | `198.51.100.20:443` |
| `wan0` post-SNAT (hypothetical) | `192.0.2.2:61000` | `198.51.100.20:443` |
| Reply on `wan0` | `198.51.100.20:443` | `192.0.2.2:61000` |
| Reply back on `lan0` post-reverse-NAT | `198.51.100.20:443` | `10.24.8.42:51000` |

Port `61000` is illustrative; NAT may preserve the original port or rewrite it depending on conditions. Flows in logs/captures must be matched by **pre/post-NAT tuple, timestamp, TCP sequence, and connection state**, not by expecting identical source IPs on both sides.

On Linux with `conntrack` installed and proper privileges, you can **read** state:

```bash
# May contain many flows; output and visibility depend on kernel/tool
sudo conntrack -L -p tcp
```

`conntrack -L` can list many internal IPs; extract only relevant entries and redact sensitive data when sharing. **No entry** does not prove no connection existed: traffic may bypass the inspected hook, use flow offload, have expired, sit in another namespace, or the tool may not read that state. Never flush conntrack casually on a production router, as it can break active sessions.

### 9.2. Cases Where Enabling NAT Will Not Help

- Client doesn't send packets to GW due to wrong default route.
- GW never receives frames because of ARP/VLAN/link failure.
- `ip_forward` is disabled so normal L3 routing never happens.
- Route on GW points to the wrong egress, gateway, or VRF.
- `FORWARD` firewall drops traffic.
- Upstream blocks source/destination by policy or the server isn't listening on the port.
- Replies return through a different NAT gateway lacking matching state.

NAT is not a universal "fix the Internet" button. When valid end-to-end private routing exists, adding NAT can even obscure source addresses needed for logs and ACLs.

## 10. Checking Both Outbound and Return Directions Simultaneously

Many people check only the request from C and declare "forwarding works" upon seeing SYN on WAN. To confirm bidirectional flow, trace it completely:

```mermaid
sequenceDiagram
    participant C as Client 10.24.8.42
    participant L as GW lan0
    participant W as GW wan0
    participant S as Server 198.51.100.20
    C->>L: TCP SYN to S:443
    L->>W: Route + FORWARD + SNAT if any
    W->>S: TCP SYN
    S-->>W: TCP SYN, ACK
    W-->>L: Reverse conntrack/NAT + route/FORWARD
    L-->>C: TCP SYN, ACK
    C->>S: ACK via GW, then TLS/HTTP
```

This is a conceptual diagram; real paths include upstream and multiple intermediate routers. NAT, proxies, or load balancers can rewrite addresses across hops.

| Observation at GW | What Is Known | Next Step |
| --- | --- | --- |
| No SYN from C on `lan0` | GW did not observe request at capture point | Check C's route, ARP, VLAN, switchport, capture point, and VPN |
| SYN on `lan0`, missing on `wan0` | Packet was not observed exiting WAN under filter | Check `ip_forward`, route, policy routing, firewall, NAT, alternate egress, and capture filter |
| SYN on WAN, no SYN-ACK returning | GW observed request leaving WAN interface | Check upstream, source policy, NAT/return route, and server |
| SYN-ACK arrives on WAN, missing on LAN | Reply reached GW but not client at LAN probe point | Check conntrack, reverse DNAT, route to LAN, FORWARD, RPF, and capture |
| SYN-ACK leaves LAN, client never sees it | GW sent reply onto LAN | Check switch/VLAN, neighbor, Wi-Fi, NIC, and client firewall |
| TCP completes, HTTPS fails | TCP forwarding currently works for tested flow | Check TLS/SNI/cert, HTTP, proxy, app, and logs |

**Remember:** `tcpdump` showing no packets can result from capturing the wrong interface, wrong filter, NAT rewriting tuples, packet offload, or capture drops under load. Before concluding a packet doesn't exist, confirm the **capture point and filter are correct**.

## 11. Capturing Packets on Both Interfaces to Pinpoint the Drop Point

On **Linux GW**, after identifying the exact `lan0` and `wan0`, take two short captures during an authorized reproduction window. Requires root or capture privileges:

```bash
# Terminal 1: LAN side, pre-SNAT
sudo tcpdump -i lan0 -nn -s 0 -w forward-lan.pcap \
  'host 10.24.8.42 and (host 198.51.100.20 or arp)'

# Terminal 2: WAN side; post-SNAT may no longer carry 10.24.8.42
sudo tcpdump -i wan0 -nn -s 0 -w forward-wan.pcap \
  'host 198.51.100.20 and (tcp port 443 or icmp)'
```

Run both commands **simultaneously in two terminals** during a single reproduction to correlate the same flow; stop with Ctrl+C once captured. The LAN filter above targets endpoint IPs; to capture **ARP for the gateway** when no request reaches S yet, run a separate capture:

```bash
sudo tcpdump -i lan0 -nn -s 0 -w forward-arp.pcap 'arp'
```

Reason: `host 10.24.8.42 and (host 198.51.100.20 or arp)` may miss ARP packets you need depending on how BPF evaluates ARP addresses and packet context. Capturing ARP separately avoids filtering out crucial clues.

If the gateway uses PPP, WireGuard, IPsec, container veths, VRFs, or cloud ENIs, identify the **true data-plane interface**. `-i any` can help locate a flow yet may capture duplicates across stacked interfaces; never treat packet counts on `any` as proof of packet loss or duplication without distinguishing capture points.

### 11.1. Wireshark Display Filters for Reading pcaps

```text
ip.addr == 10.24.8.42 && ip.addr == 198.51.100.20
ip.addr == 192.0.2.2 && ip.addr == 198.51.100.20
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
icmp
arp
```

These are **Wireshark display filters**, distinct from `tcpdump` BPF capture filters. Post-SNAT, filter on `192.0.2.2` on WAN rather than filtering `10.24.8.42` on both sides and claiming packets vanished. For IPv6, use `ipv6.addr`, `icmpv6`, and matching filters.

### 11.2. Typical Trace Pairs

Suppose client sends SYN from `10.24.8.42:51000` to `198.51.100.20:443`:

**Example 1:** `lan0` sees repeated SYNs while `wan0` sees none. Investigate kernel forwarding, routes/policies, GW firewall, alternate egress, and capture limits.

**Example 2:** `wan0` sees SNATed SYN from `192.0.2.2`, no SYN-ACK. Check upstream routes, ACLs, destination/port, and a capture near the server; do not claim GW lost the reply before verifying a reply was sent.

**Example 3:** `wan0` receives SYN-ACK to `192.0.2.2`, `lan0` sees no SYN-ACK to `10.24.8.42`. Focus on conntrack/NAT state, return FORWARD rules, LAN routes, RPF, or kernel/network namespaces.

**Example 4:** `lan0` sees both SYN and reverse-NATed SYN-ACK, yet the client never gets it. Check the link layer between GW and client (switch, VLAN, Wi-Fi, ARP/ND), NIC, or client firewall.

**Capture governance:** pcaps contain internal IPs, ports, and potentially unencrypted payloads. Capture only on authorized systems, bound filters and duration, store files per policy, and redact sensitive data when sharing.

## 12. IPv6 Forwarding: Also Check RA, ND, and Default Routes

For IPv6, apply the same logic: client address/prefix, default router, GW routes, forwarding status, firewall, and **return path**. However, **do not assume NAT66 is needed**. Many IPv6 networks use end-to-end routing with properly allocated/delegated prefixes.

Hypothetical topology:

- LAN: `2001:db8:24:8::/64`; GW LAN `2001:db8:24:8::1`; client `2001:db8:24:8::42`.
- Uplink: `2001:db8:ff::/64`; GW WAN `2001:db8:ff::2`, upstream `2001:db8:ff::1`.
- Server: `2001:db8:100::20`, routed inside the lab.

On Linux GW:

```bash
ip -6 addr show
ip -6 route show
ip -6 rule show
ip -6 route get 2001:db8:100::20 from 2001:db8:24:8::42 iif lan0

sysctl net.ipv6.conf.all.forwarding
sysctl net.ipv6.conf.lan0.forwarding
sysctl net.ipv6.conf.wan0.forwarding

# Check whether GW accepts RA from upstream per design
sysctl net.ipv6.conf.wan0.accept_ra

# Check ND cache
ip -6 neigh show
```

**Key reminders:**

1. Clients need a valid IPv6 default route; IPv6 default routes are typically learned via **Router Advertisement (RA)**, not a DHCPv6 default-gateway option.
2. GW must have an IPv6 default route or specific destination route and must advertise/route the LAN prefix per design.
3. On Linux, enabling forwarding can alter default RA acceptance. If the WAN router must accept upstream RAs, `accept_ra=2` allows RA acceptance while forwarding in certain setups. Never set this without understanding the network design and deployment mechanics.
4. IPv6 relies on **Neighbor Discovery**, and ICMPv6 messages like Packet Too Big for **Path MTU Discovery**; blocking ICMPv6 recklessly can stall TCP/TLS sessions even when addresses and routes look valid.
5. `2001:db8::/32` addresses are documentation-only; never send tests to the live Internet.

When a gateway is an IPv6 router yet clients only have `fe80::` (link-local), check RA/SLAAC, prefixes, DHCPv6 policy, or static config. `fe80::` cannot reach IPv6 off-link. If IPv4 works while IPv6 fails, inspect each family separately rather than declaring "IP forwarding is healthy" for both.

## 13. Routing Across VPN, VLANs, and Virtual Environments

Modern gateways often have more than two interfaces:

- `lan0` on a user VLAN and `wan0` to upstream.
- A WireGuard/IPsec tunnel (`wg0`, `tun0`, XFRM) with its own routes.
- Bridges/container networks (`br0`, `docker0`, `veth*`) processing frames with separate NAT/routing.
- VMs/instances in virtualized platforms subject to hypervisor anti-spoofing, security rules, or offload features.
- VRFs or policy routing choosing different next hops by source/mark/ingress.

### Example: VPN Should Be Egress, Yet Route Still Picks WAN

Suppose traffic from `10.24.8.0/24` should go over `wg0` to service network `10.50.0.0/16`. GW may have `ip_forward=1`, yet `ip rule`/`ip route` fails to steer LAN packets to `wg0`. When clients lose connectivity:

1. Check routes and policies in the exact network namespace/VRF of `lan0`.
2. Confirm VPN peer, allowed prefixes, tunnel status, and `FORWARD` firewall.
3. Capture on `lan0` and `wg0`, not just `wan0`.
4. Check the return path from `10.50.0.0/16`, any NAT, and VPN-side policies.

**Rule:** if a pcap misses packets on the "expected" interface, first verify **whether packets were routed out a different interface** before assuming the kernel dropped them.

## 14. Diagnostic Scenarios with Solutions

### Scenario A — Gateway Reaches the Internet, Client Cannot

**Hypothetical symptom:** GW runs `curl` to service S successfully; C's HTTPS to S times out. `ip route` on GW has a valid default route.

**Additional evidence:**

- C has `10.24.8.42/24` and next hop `10.24.8.1` properly set.
- `tcpdump -i lan0` on GW captures SYN from C to S.
- `sysctl net.ipv4.ip_forward` returns `0`.
- `tcpdump -i wan0` shows no SYN for this flow, whereas GW's own test generates SYN.

**Evidence-based conclusion:** at inspection time, **kernel IPv4 forwarding is disabled** in GW's network namespace; this directly aligns with GW reaching the network itself while failing to route C's requests. No need to guess DNS is broken. Once an administrator reviews design/permits forwarding and matching firewall rules, re-test **from C**, verifying SYN exits WAN, SYN-ACK returns, and HTTPS succeeds. Enabling forwarding does not replace verifying the return path.

### Scenario B — `ip_forward = 1`, Packets Enter LAN, Never Exit WAN

**Symptom:** C times out, `lan0` sees SYN, `wan0` sees nothing; simulated `route get` picks `wan0`.

**Additional evidence:** a firewall `FORWARD` drop rule counter increments at the exact timestamp matching tuple C→S; no matching accept rule exists.

**Conclusion:** strong suspicion of **filtering at GW**. Inspect actual rules/hooks, chain priorities, state, and policies before administrators edit them. Do not toggle `ip_forward` or enable SNAT; the block lies in forwarding policy.

### Scenario C — SYN Exits WAN, No Reply Returns

**Symptom:** `lan0` sees SYN from `10.24.8.42`; `wan0` sees SYN with the same private source, **no** SNAT. Upstream lacks a route to `10.24.8.0/24`.

**Conclusion:** the outbound path has evidence, yet the return path for the private source address **is not routed in this topology**. Administrators must choose the architecture: add complete return routes or apply SNAT at the designated edge; then verify both directions. Never conclude NAT is universally mandatory, since properly routed private networks operate fine without NAT.

### Scenario D — SYN-ACK Enters WAN, Never Exits LAN

**Symptom:** GW applied SNAT, WAN receives SYN-ACK to `192.0.2.2`, LAN sees no reply to C. Conntrack logs lack matching state.

**Hypotheses:** expired state/different namespace, asymmetric return path, policy drop, HA NAT desync, wrong LAN interface/route, or flawed capture. Never conclude "conntrack is broken" from a single `conntrack -L` showing no entry.

**Next step:** correlate pre/post-NAT 5-tuples and firewall logs, check flow offload, LAN routes, and HA peers. Capture simultaneously on WAN/LAN with NAT-aware filters to distinguish.

### Scenario E — IPv4 Works, IPv6 Fails After Enabling Router Mode

**Symptom:** before the change, GW learned an IPv6 default route via RA on WAN. After enabling IPv6 forwarding, `ip -6 route` loses the default route; LAN clients still have IPv6 addresses yet lose external connectivity.

**Appropriate hypothesis:** router mode altered WAN RA acceptance while upstream relies on RA to advertise the default route. Read `accept_ra` and RA logs, and verify whether design intends accepting RA while forwarding. Once administrators adjust config properly, verify bidirectional prefixes/routes, ND, ICMPv6, and real connectivity from clients.

## 15. Mistakes to Avoid

| Wrong Habit | Why Wrong | Evidence-Based Practice |
| --- | --- | --- |
| "Gateway can ping Internet so forwarding works" | Ping/`curl` originated on GW uses local OUTPUT | Test from client and capture both LAN/WAN |
| "Having two NICs makes it a router" | Host may have forwarding off or lack routes/policies | Check forwarding, routes, FORWARD, and return path |
| "Setting `ip_forward=1` is enough" | Firewall, NAT/return routes, neighbors, and links can still fail | Walk the evidence chain hop by hop |
| "Must add NAT to make network pass" | Networks with valid return routes work without NAT | Check upstream routes before adding NAT |
| "No C source IP on WAN means packet dropped" | SNAT rewrites source IP/port | Capture both sides and match NAT tuples/state |
| "Seeing SYN on WAN means end-to-end OK" | Doesn't prove SYN reached server or replies return | Capture SYN-ACK and check return path |
| "Ping failing proves wrong route" | ICMP may be filtered or rate-limited | Check next hop, ARP/ND, and exact TCP/UDP port |
| "Flush conntrack to fix it" | Disconnects live sessions and destroys evidence | Read state/logs and apply controlled changes |
| "All Linux containers share host forwarding/firewall" | Namespaces, CNI, bridges, overlays, NAT can differ | Verify exact namespace/VRF/interface |
| "IPv6 needs NAT like private IPv4" | IPv6 normally uses delegated prefixes and end-to-end routing | Check RA, forwarding, routes, ICMPv6, and return path |
| "`tcpdump` sees no packet so none exists" | Wrong interface, wrong filter, NAT, or offload | Verify capture point, tuples, and control captures |

## 16. Ordered Verification Table: Does IP Forwarding Really Work?

| Step | What Must Be Confirmed | Evidencing Data |
| --- | --- | --- |
| 1 | Client picks appropriate gateway for target IP | `ip route get` / `Get-NetRoute` and client IP/prefix |
| 2 | Frame reaches gateway, ARP/ND works | Neighbor table, LAN pcap |
| 3 | Forwarding enabled in exact namespace/router | `sysctl`/`Get-NetIPInterface` on exact host/netns |
| 4 | Router has route/policy to target for client source | `ip route get ... iif ...`, `ip rule`, routing tables |
| 5 | Firewall permits new packet to transit | nftables/iptables/Windows policy and counters/logs |
| 6 | Request exits right interface, right NAT if used | WAN pcap, conntrack, and pre/post-NAT source IP |
| 7 | Upstream/server sees packet and sends reply | Far-side pcap/logs, return route |
| 8 | GW receives and forwards reply back to client | WAN/LAN pcaps, policy/state, LAN route |
| 9 | Client completes service TCP/TLS/HTTP | `curl -v`, error code, server request ID/logs |
| 10 | Post-fix, re-test under identical conditions and record | Timestamps, probe points, commands, output, counters, logs |

### Incident Record Template

```text
Incident ID / ISO 8601 timestamp and timezone:
Client / source IP / subnet / interface / default gateway:
Target IP/port/protocol, hostname, and DNS resolution:
Gateway ID / namespace or VRF / LAN and WAN interfaces:
IPv4 ip_forward or IPv6 forwarding state:
Route/rule applied to packets from client:
Firewall hook/policy and matching counters/logs:
NAT present? Pre/post IP:port, related state:
LAN ingress pcap: SYN/request seen? timestamp/tuple:
WAN egress pcap: SYN/request seen? timestamp/tuple:
WAN ingress pcap: SYN-ACK/response seen? timestamp/tuple:
LAN egress pcap: response to client seen? timestamp/tuple:
Return route and verification point:
DNS/TCP/TLS/HTTP responses; verbatim errors:
Refuted / still-supported hypotheses:
Unproven aspects and authorized verifier:
Authorized action / timestamp / rollback:
Re-test result from the actual failing client:
```

## 17. Practice and Self-Assessment

Exercises use an **isolated lab environment** and do not require editing production routers. If IP forwarding, firewalls, or routes must be altered to induce faults, only authorized users should do so in a learning topology after saving baselines.

### Exercise 1 — Where Is the Fault When GW Reaches the Network Itself?

Client C (`10.24.8.42`) sends TCP SYN to S (`198.51.100.20:443`). GW reaches S with `curl`. GW's `lan0` sees SYN from C; `wan0` does not. `sysctl net.ipv4.ip_forward` is `0`.

**Question:** what can be concluded, what cannot be concluded, and how must you re-test?

**Guided answer:** IPv4 forwarding in the inspected namespace is disabled, matching the packet not being L3-forwarded. Whether firewall rules and return routes work once enabled is not yet known. An admin applies changes per design, then re-tests from C with dual-end pcaps, TCP/TLS/HTTP, and return-path verification.

### Exercise 2 — Finding the Drop Hop Across NAT

Suppose `lan0` pcap records `10.24.8.42:51000 → 198.51.100.20:443 SYN`. `wan0` records `192.0.2.2:61000 → 198.51.100.20:443 SYN`. S receives SYN and sends SYN-ACK to `192.0.2.2:61000`; GW's WAN pcap **has** SYN-ACK; LAN sees no reply to the client.

**Question:** does the changed WAN IP indicate an error? What is the next checkpoint?

**Answer:** source IP and port changing matches SNAT, so it is not an error. Because the reply enters WAN yet does not exit LAN, inspect conntrack/reverse NAT, return `FORWARD`, LAN routes, RPF, namespaces, and capture details. Do not blame the server since it was observed sending the reply.

### Exercise 3 — Distinguishing Route Error from Firewall Drop

On GW, `ip_forward=1`, `ip route get ... iif lan0` chooses `wan0`, yet SYN never appears on WAN. Checking the firewall shows a forward-hook drop rule counter incrementing simultaneously for the matching source/destination/port.

**Question:** what has strong evidence? What extra evidence makes the conclusion firmer?

**Answer:** high likelihood the flow is filtered at GW by that rule. Inspect rule/hook order, logs or traces showing the exact tuple, and verify no alternate egress exists; after controlled policy adjustment, re-test the client flow.

### Exercise 4 — Outbound Route Exists, Return Route Missing

GW does not SNAT and sends source `10.24.8.42` out WAN. Upstream `192.0.2.1` has no route to `10.24.8.0/24`. Machine C times out.

**Question:** name two architectural options and verification criteria?

**Answer:** (1) Add the private LAN return route toward GW on relevant routers alongside bidirectional policies; or (2) apply SNAT at the designated edge so replies target the routable egress IP. In both, dual-end pcaps, firewall/conntrack, return path, and tests from C must confirm success.

### Exercise 5 — Enabling IPv6 Forwarding Drops WAN Default Route

GW previously learned a default route via RA. After switching to IPv6 router mode, the default route vanished; LAN clients still hold global addresses yet lose access to other networks.

**Question:** why does this relate to IP forwarding, and what should be checked besides `all.forwarding`?

**Answer:** Linux router mode can change RA acceptance; check `wan0.accept_ra`, upstream RAs, `ip -6 route`, per-interface forwarding, ND, ICMPv6 firewall rules, and return routes/prefixes. Never slap NAT66 on to hide missing routes.

### Exercise 6 — Critiquing an Incomplete Conclusion

A colleague says: "I see `net.ipv4.ip_forward=1` and `curl` works on GW, so forwarding is completely fine."

**Answer:** insufficient. You must verify real client traffic with exact source/destination, routes/policies for LAN-arriving packets, `FORWARD` firewall, WAN egress, NAT if applicable, return replies, and TCP/TLS/HTTP results from the client.

## 18. Completion Criteria and Conclusion

An IP forwarding investigation is ready for handoff when it states:

- **Which flow needed forwarding:** source/destination IPs, ports, protocol, ingress interface, expected egress interface, timestamp, and blast radius.
- **Which stages passed:** client picks right gateway, GW sees ingress packet, kernel forwarding state, route/policy, firewall `FORWARD`, egress packet, return packet, application completion.
- **Whether NAT applies and why:** pre/post-NAT tuples observed; state required return routes or policies without assuming "missing NAT is wrong."
- **Evidence at the last observed boundary:** dual-end captures and timestamp-correlated logs/counters; capture limits, offload, namespaces, or missing data noted.
- **Post-remediation outcome:** authorized changer recorded; the exact same test from the **previously failing client** succeeds at TCP/TLS/HTTP and return path, not just `curl` from GW.

Recording "IPv4 forwarding is disabled on the packet-receiving gateway; SYN observed on LAN ingress but not leaving WAN; still need to verify firewall/return route after configuring" is far more accurate than claiming "turning on forwarding fixes everything." The mindset of **NETWORK_TROUBLESHOOTING** is turning each hop of a packet into a measurable, falsifiable hypothesis—locating root causes through DNS, IP, routing, TCP, TLS, HTTP, packet captures, and logs instead of changing configs by intuition.
