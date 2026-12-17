# Analyzing Neighbor Discovery, Router Advertisement, and Gateway Selection

A workstation in an office VLAN receives an IPv6 address and can ping other hosts on the same network, yet fails to reach Internet services over IPv6. Another machine on the same VLAN works normally. On Linux, an operator sees the default route pointing to **fe80::1**, assumes the gateway is wrong because it is not a global IPv6 address, and considers replacing it with the router's public address. In another scenario, when two routers send **Router Advertisements**, some traffic flows through a gateway with a broken WAN link even though DNS and IPv6 addresses are all valid.

Diagnosing accurately requires understanding **Neighbor Discovery (ND)**, **Router Solicitation (RS)**, **Router Advertisement (RA)**, **Neighbor Solicitation (NS)**, **Neighbor Advertisement (NA)**, and how operating systems select a default router. This is the foundation of IPv6; reasoning strictly from ARP and DHCPv4 does not transfer unchanged.

This lesson belongs to the **IPv6 and Dual-Stack** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is to practice a structured workflow from defining symptoms and impact scope to inspecting DNS, IPv6 addresses/prefixes, routes, neighbor cache, TCP, TLS, and HTTP—using packet captures and logs to isolate causes rather than guessing configuration changes.

Hostnames like **api.example.test**, addresses in **2001:db8::/32** and **192.0.2.0/24**, MACs, and log data in this lesson are **documentation examples**, not real systems. Only capture or send test packets on authorized devices and networks.

## 1. Setting the Right Context: IPv6 Does Not Use ARP or Get Default Gateways from DHCPv6 Like IPv4

In IPv4, engineers typically see a DHCPv4 address, subnet mask, default gateway, and ARP table. In IPv6, a host can obtain addresses and routes from multiple sources:

| Component | Typical Appearance in IPv6 | What to Check |
| --- | --- | --- |
| **Link-local address** | IPv6 interface automatically has an address in `fe80::/10` per OS mechanism | Address belongs to the right interface, no DAD failure state |
| **Global/ULA address** | SLAAC from RA prefix, DHCPv6, or static config | Prefix length, valid/preferred lifetimes, source address selection |
| **On-link prefix/route** | PIO with L flag in RA, or static/other route policy | Which destinations the host considers on-link |
| **Default router** | Typically learned from **RA** with positive Router Lifetime, or static config | Router link-local address, interface, lifetime/preference |
| **DNS resolver** | RDNSS in RA, DHCPv6, or policy configuration | Which DNS the app actually uses; whether A/AAAA are correct |
| **Neighbor cache** | ND uses NS/NA to resolve L2 addresses and check reachability | Next-hop address → MAC, NUD state, interface |

**Standard DHCPv6 normally does not provision a default gateway via an option equivalent to the DHCPv4 Router option.** Hosts primarily learn default routers via RA or static configuration. Therefore, a host having a DHCPv6 address **does not prove** it has a default IPv6 route.

**Link-local `fe80::...` is a normal next hop.** A router on a link can advertise RAs from its interface's link-local address. The host uses that address as its next hop along with the **zone/interface** to know which port to transmit on. Never replace a link-local default gateway with a global address simply because it looks "not Internet-routable."

## 2. Map of Neighbor Discovery Messages

ND uses **ICMPv6**, not ARP. Relevant messages:

| Message | ICMPv6 Type | Typical Direction | Function |
| --- | ---: | --- | --- |
| Router Solicitation (RS) | **133** | Host → ff02::2 (all-routers) | Prompts routers to send an RA promptly |
| Router Advertisement (RA) | **134** | Router → ff02::1 (all-nodes) or unicast | Advertises default router, prefixes, and certain policies |
| Neighbor Solicitation (NS) | **135** | Host → solicited-node multicast or unicast | Queries link-layer address / tests reachability; also used for DAD |
| Neighbor Advertisement (NA) | **136** | Neighbor → host or multicast where appropriate | Replies to or updates neighbor info |
| Redirect | **137** | Router → host | May direct host to a better on-link next hop per policy |

~~~mermaid
sequenceDiagram
    participant H as Host H (eth0)
    participant R as Router R (fe80::1)
    participant N as On-link Router/Neighbor
    H->>R: RS ICMPv6 Type 133 (typically multicast ff02::2)
    R-->>H: RA ICMPv6 Type 134 (router lifetime, PIO, flags)
    Note over H: Creates SLAAC address, on-link prefix, and default route if valid
    H->>N: NS ICMPv6 Type 135 for next-hop fe80::1
    N-->>H: NA ICMPv6 Type 136, link-layer address
    H->>R: IPv6 packet to off-link destination via resolved next hop
~~~

RA **is not only a reply to RS**: routers can send periodic RAs at configured intervals. RS typically helps a newly connected host avoid waiting for the periodic broadcast cycle. NS/NA resolve **Layer 2 addresses** of neighbors and reachability, without provisioning default routes themselves.

### RA, RS, and NS/NA Are Link-Scoped

Valid ND messages on a local link enforce special checks:

- IPv6 packets carrying ND such as RA/NS/NA normally must have **IPv6 Hop Limit = 255** upon receipt. This prevents an ND packet sent from a distant router across multiple hops from impersonating a direct neighbor.
- Valid RAs from a router typically use a **link-local IPv6 source** addressed to all-nodes multicast `ff02::1` or an appropriate unicast target.
- NS for neighbor resolution typically goes to the **solicited-node multicast `ff02::1:ffXX:XXXX`** matching the target address, rather than an IPv4 ARP broadcast.
- Identical link-local text across two interfaces **does not imply the same neighbor**; always associate the interface/zone.

RA/NS/NA are normally not forwarded by L3 routers like application traffic. If a laptop fails to receive RAs on a VLAN, check **VLAN, bridge, Wi-Fi/AP isolation, switch multicast handling, RA Guard, and the interface itself** before assuming a distant router needs to send RAs to it.

## 3. Link-Local, Global IPv6 Addresses, and the Role of Prefixes

Suppose router R advertises prefix **2001:db8:20:1::/64** on VLAN 120:

~~~text
Router R, interface vlan120:
  Link-local: fe80::1/64 (illustrative)
  Global:     2001:db8:20:1::1/64

Host H, interface eth0:
  Link-local: fe80::abcd:10/64 (illustrative)
  SLAAC:      2001:db8:20:1:xxxx:xxxx:xxxx:xxxx/64

RA from fe80::1:
  Router Lifetime: 1800 seconds
  Prefix Information: 2001:db8:20:1::/64
  L=1 (on-link), A=1 (autonomous SLAAC)
~~~

A host can have **multiple IPv6 addresses on the same interface**: link-local, stable SLAAC, temporary/privacy address, DHCPv6 address, or ULA. Choosing the **source address** for a connection depends on OS policy, address scope, deprecated state, destination, and address selection rules (e.g., RFC 6724).

**Do not confuse the host's IP address with the default router**:

- PIO with A=1 lets the host autoconfigure an address via SLAAC when conditions match, typically with a /64 prefix on Ethernet.
- PIO with L=1 helps the host identify the **on-link** prefix to decide whether to query neighbors directly or send via the router.
- Positive Router Lifetime in an RA can place the **advertising router** into the default router list.
- Having a SLAAC/global IPv6 address does not guarantee a default route, and having a default route does not guarantee Internet reachability.

## 4. Reading Key Fields in a Router Advertisement

An RA contains router header info and options. Key fields to inspect:

| RA Field | Meaning | Pitfall |
| --- | --- | --- |
| **IPv6 source** | Usually the router's link-local on that link | Must match the VLAN/interface, not merely the text `fe80::1` |
| **Router Lifetime** | How long the router remains in the default router list | **0** means do not use this router as default from that RA, even if it still advertises prefixes |
| **Router Preference** | High/Medium/Low preference if supported | Not a guarantee every OS always picks a High router regardless of reachability/policy |
| **Cur Hop Limit** | Hop limit value the host can adopt for outbound packets | Distinct from **IPv6 Hop Limit=255 on the RA packet itself** for validity |
| **M flag** | Hints to use stateful DHCPv6 for addresses | Does not mean DHCPv6 provides the default gateway; host support varies |
| **O flag** | Hints to use DHCPv6 for other configuration info | Does not guarantee every client runs DHCPv6 |
| **Prefix Information Option (PIO)** | Prefix, L/A flags, valid and preferred lifetimes | On-link prefix, SLAAC address, and default router are three distinct outcomes |
| **Route Information Option (RIO)** | Specific prefix route, route lifetime, and preference | Can affect route selection beyond the default route; OS support varies |
| **RDNSS/DNSSL** | DNS resolvers and DNS search list via RA | Having DNS does not prove the gateway or Internet route works |
| **Source Link-Layer Address Option (SLLAO)** | Router's MAC in some RAs | Not every RA includes this option |
| **Reachable Time/Retrans Timer** | Hints for Neighbor Unreachability Detection parameters | A value of 0 may mean keep the current value unchanged |

### L and A in a PIO Are Not the Same Flag

| L | A | Common Interpretation |
| ---: | ---: | --- |
| 1 | 1 | Prefix is considered on-link and can be used to generate SLAAC addresses when valid |
| 1 | 0 | Prefix is considered on-link, but SLAAC addresses are not requested from it |
| 0 | 1 | SLAAC addresses may be generated, but **do not automatically infer** the prefix is on-link just from A=1 |
| 0 | 0 | Do not use this PIO to infer on-link status or SLAAC from these two flags |

Actual processing also depends on PIO validity, prefix length, lifetimes, and host policy. Never assume any PIO automatically produces a global address.

### Valid Lifetime and Preferred Lifetime

- **Preferred lifetime:** once expired, a SLAAC address becomes **deprecated**. It can remain while valid, but is normally not preferred for new connections.
- **Valid lifetime:** once expired, the address is no longer considered valid for use.
- **Router Lifetime:** specific to using the router as default; it is **not synonymous** with prefix lifetime.
- **RIO route lifetime:** specific to the advertised route information.

A network can retain its prefix/addresses yet **lose its default route** if Router Lifetime expires without a fresh RA. Conversely, an RA with Router Lifetime 0 can still carry a PIO with positive lifetimes, leaving hosts with addresses and on-link routes but no off-link path.

## 5. M, O Flags and DHCPv6: Three Independent Questions

**SLAAC** uses prefix information from RAs to form addresses autonomously. **DHCPv6** can assign stateful addresses or extra information like DNS; many networks use both. However:

1. M=1 generally signals the host may use **stateful DHCPv6** for addresses, though behavior varies by OS.
2. O=1 suggests fetching **other configuration** via DHCPv6; it does not mean every client will do so.
3. Having a DHCPv6 address **without RA/default route** can still restrict connectivity to on-link only.
4. **RDNSS/DNSSL** can deliver DNS directly inside RAs without needing DHCPv6 for DNS.
5. Some operating systems/devices do not implement DHCPv6 the same way as desktops/servers; measure **actual state** rather than inferring from M/O.

For example, a host gets a DHCPv6 address and DNS server and resolves AAAA fine, yet all RAs have Router Lifetime 0. The host still holds a global address but **has no RA-learned default router**. Same-prefix destinations work, while off-link targets fail with no-route errors.

## 6. How Does a Host Choose a Default Router When Receiving Multiple RAs?

Suppose on the same VLAN:

~~~text
Router R1:
  RA source fe80::1
  Router Lifetime 1800
  Router Preference High
  Working IPv6 WAN

Router R2:
  RA source fe80::2
  Router Lifetime 1800
  Router Preference Medium
  IPv6 WAN outage
~~~

The host may store both **R1 and R2 in its Default Router List**. Under the Neighbor Discovery model, reachability state and router preference affect selection; operating systems also factor in routing metrics, policy rules, source addresses, and more specific routes. **Router Preference High does not guarantee every attempt goes through R1** if another route takes precedence, the router is marked unreachable, or OS logic differs.

### Order of Reasoning When Checking Routes

1. **Is the destination on-link or off-link?** An on-link destination can use NS directly without needing a default router.
2. **Is there a more specific route?** A static IPv6 route, RA Route Information Option, VPN, or policy can beat the default route.
3. **Which default route is the host actually using?** Run a route lookup for the **specific destination**, rather than reading only the default route list.
4. **Is the next-hop neighbor reachable?** Having a default route when Neighbor Discovery fails still prevents frames from reaching the gateway.
5. **Which source IPv6 address was selected?** Source selection can alter paths/ACLs or be rejected upstream.
6. **Is the return path valid?** A router having a default route to the WAN does not guarantee the client prefix is routed back.

**Router selection is dynamic.** A router that stops sending RAs may remain listed until its lifetime expires; NUD may mark a neighbor unreachable; a new router or rogue RA can appear unexpectedly. Always record timestamps and the actual path of the failing request.

### A Default Route Via a Link-Local Address Is Normal

An **illustrative** Linux output:

~~~text
default via fe80::1 dev eth0 proto ra metric 1024 expires 1450sec pref high
2001:db8:20:1::/64 dev eth0 proto ra metric 256 expires 7000sec
~~~

What should be verified is **whether `fe80::1` belongs to the router on `eth0`, has a valid Neighbor Advertisement/MAC, remains reachable, and has WAN and return routing**. A router does not need a global address as the next hop to forward to the Internet.

## 7. Neighbor Solicitation, Neighbor Advertisement, and the Neighbor Cache

When a host wants to send packets to an **on-link next hop**, it must know the next hop's link-layer address (typically MAC on Ethernet). ND uses NS/NA instead of ARP.

~~~mermaid
sequenceDiagram
    participant H as Host H (eth0)
    participant R as Router fe80::1
    H->>R: NS: Who has fe80::1? (solicited-node multicast)
    R-->>H: NA: fe80::1 is at MAC 02:00:5e:00:53:01
    Note over H: Neighbor cache: fe80::1 → MAC, REACHABLE
    H->>R: Ethernet frame to router MAC; IPv6 dst is Internet target
~~~

If the destination is **on-link**, NS queries the target neighbor rather than always the router. If **off-link**, the host selects a next-hop router and sends NS to the router's link-local address.

### Neighbor Unreachability Detection (NUD) States

| State | Meaning | Definite Fault? |
| --- | --- | --- |
| **INCOMPLETE** | Resolving link-layer address via NS | Not yet; resolution may have just started |
| **REACHABLE** | Recent confirmation that neighbor is reachable | Good, though it does not guarantee upstream Internet routing |
| **STALE** | Cached MAC exists without recent confirmation | **No**; normal state prior to next verification |
| **DELAY** | Waiting before probing | Not itself a connection loss |
| **PROBE** | Sending NS reachability probes | Waiting for NA or other confirmation |
| **FAILED** | Failed to verify/resolve neighbor per active mechanism | Evidence warranting L2/VLAN/ND/filter inspection |
| **PERMANENT/NOARP** | Configured or specially handled entry | Dynamic NUD lifecycle does not apply identically |

**`STALE` is not synonymous with `FAILED`.** Linux transitions `STALE` to `DELAY`/`PROBE` when the entry is used; if an NA returns, it moves back to `REACHABLE`. Flushing the entire neighbor cache to "fix the network" erases evidence and triggers a burst of NS traffic.

### Duplicate Address Detection (DAD) Differs from NUD

When forming a new IPv6 address, **DAD** checks whether any neighbor already uses that address. DAD typically sends an NS with **IPv6 source `::` (unspecified address)** and target set to the tentative address; if a collision is detected, the address may be marked **`dadfailed`** or withheld from use.

Do not confuse:

- **DAD failure:** issue verifying uniqueness of **the host's own address**.
- **NUD FAILED:** host cannot confirm **a neighbor/next hop**.
- **Missing RA:** host may fail to learn default routers or SLAAC prefixes even though link-local and NS/NA work.

These three conditions need three distinct lines of investigation and cannot all be solved by changing IPv6 addresses.

## 8. Evidence Checklist Before Making Changes

In an incident, record:

| Field | What to Know |
| --- | --- |
| Symptom | DNS error, no route, TCP timeout, TLS error, or HTTP failure? |
| Source | Host, OS, VLAN/SSID, interface, VPN, container/namespace |
| Destination | FQDN, A/AAAA, actual selected IPv4/IPv6, TCP/UDP port |
| IPv6 addresses | Link-local, global/ULA, prefix length, preferred/valid lifetimes, DAD |
| Router | RA source `fe80::`, Router Lifetime, Router Preference, default routes |
| Prefix | PIO L/A, advertised prefix, lifetimes, RIO if present |
| DNS | RDNSS/DNSSL, DHCPv6 DNS, actual resolver |
| Neighbor cache | Gateway `fe80::` → MAC, NUD state, NS/NA |
| Policy/security | RA Guard, ND inspection, ICMPv6 ACL, VPN, first-hop security |
| Time | Timestamp with timezone, route expiration, config changes, log source |
| Control | A healthy host in the same VLAN, an on-link address, an off-link target |

Never equate **"IPv6 ping to a neighbor in the same VLAN works"** with **"IPv6 Internet is routable."** That is only a local-link test.

## 9. Linux: Inspecting Addresses, Default Routes, and Route Lookups

The following commands are **read-only** on an authorized Linux host:

~~~bash
date -Is
ip -br link
ip -6 addr show
ip -6 route show
ip -6 route show default
ip -6 rule show
ip -6 neigh show
~~~

To look up a global IPv6 destination:

~~~bash
ip -6 route get 2001:db8:100::80
~~~

Hypothetical output:

~~~text
2001:db8:100::80 via fe80::1 dev eth0
  src 2001:db8:20:1:abcd:1234:5678:90ab metric 1024
~~~

Here **via fe80::1 dev eth0** is a normal next hop. **src** is the address the kernel selected for this lookup. If an application binds a different source, or uses its own network namespace, VRF, or fwmark policy, the actual route may differ; repeat the check in the **exact context of the failing process**.

### Observing Addresses and Lifetimes

~~~bash
ip -6 -d addr show dev eth0
ip -6 addr show dev eth0 scope link
ip -6 addr show dev eth0 scope global
~~~

Output may show **valid_lft**, **preferred_lft**, temporary, deprecated, tentative, or dadfailed depending on kernel/iproute2. A global address whose `preferred_lft` has expired is not necessarily invalid yet; it may be `deprecated` and source selection may prefer another address.

### Is the Default Router Expiring?

~~~bash
ip -6 route show default
ip -6 route show proto ra
~~~

Many Linux distributions show **expires** and **pref high/medium/low** on RA-learned routes. Not every version formats output identically; save verbatim output, measurement time, and tool version when needed.

If no default route is present, check **whether the router emits RAs, whether Router Lifetime is positive, whether the host accepts RAs, and whether RAs are blocked on the switch/VLAN**. Do not add static default routes immediately without knowing the network policy.

## 10. Linux: Verifying Whether the Host Accepts RAs

The following `sysctl` commands are **read-only** when invoked without assignment flags:

~~~bash
sysctl net.ipv6.conf.all.forwarding
sysctl net.ipv6.conf.eth0.forwarding
sysctl net.ipv6.conf.eth0.accept_ra
sysctl net.ipv6.conf.eth0.accept_ra_defrtr
sysctl net.ipv6.conf.eth0.autoconf
sysctl net.ipv6.conf.eth0.accept_ra_pinfo
~~~

Replace `eth0` with the actual interface. Typical Linux semantics:

| `accept_ra` Value | Common Meaning |
| --- | --- |
| **0** | Do not accept RAs via kernel mechanism |
| **1** | Accept RAs when forwarding is disabled (host role) |
| **2** | Accept RAs even when forwarding is enabled |

A Linux host with **IPv6 forwarding=1** can stop accepting RAs by default if `accept_ra` is only 1. This is common on routers, container hosts, or machines where IP forwarding was recently enabled, and can explain **losing an RA-learned default route**. However, setting `accept_ra=2` on a router or hypervisor may cause it to trust RAs from untrusted networks; **adjust only when approved by design and network administration**.

**accept_ra_defrtr** controls learning default routers from RAs per kernel policy; **accept_ra_pinfo** and **autoconf** affect prefix/SLAAC processing. They are not the same as enabling/disabling IPv6 on the interface. NetworkManager, systemd-networkd, cloud-init, and management configs may apply additional policies; inspect the **current effective state**, while staying within authorized diagnostic scope.

When using separate network namespaces, parameters in the default namespace do not necessarily apply inside containers. Likewise, changing host sysctl values is not recommended before establishing root cause.

## 11. Linux: Reading Neighbor Cache and Testing the Link-Local Gateway

~~~bash
ip -6 neigh show dev eth0
ip -6 neigh show to fe80::1 dev eth0
ping -6 -n -c 3 -I eth0 fe80::1
~~~

**`ping` is an active test**; run only when authorized. For link-local addresses, specify the interface/zone because the same address string can exist on multiple links:

~~~bash
ping -6 -n -c 3 'fe80::1%eth0'
~~~

Some `ping` builds accept the `%interface` suffix, while others support `-I`; if syntax differs, check the tool version. A successful link-local gateway ping confirms part of local-link/ICMP Echo reachability, **not that the router has an IPv6 Internet route**. Conversely, ping failure can happen because the router blocks Echo; check NS/NA, NUD state, and relevant logs.

Cache example:

~~~text
fe80::1 dev eth0 lladdr 02:00:5e:00:53:01 router REACHABLE
fe80::2 dev eth0 lladdr 02:00:5e:00:53:02 router STALE
~~~

Do not assume R2 is broken simply because it is `STALE`. If the cache transitions to `FAILED` after NS with no NA, check VLAN, MAC filtering, router interface, multicast handling, and first-hop security.

### Distinguishing Local Neighbor Issues from Default Route Issues

A host may:

- Have a default route via `fe80::1` yet **fail to resolve the MAC** of `fe80::1`.
- Have a `REACHABLE` neighbor entry for `fe80::1` yet **lack a default route** if router lifetime is 0.
- Have both a default route and the right neighbor MAC yet **lack an upstream IPv6 route on the router**.
- Have a valid default route yet **have its source prefix blocked upstream or lack a return route**.

Each case produces different symptoms. Correlate route, NUD, and TCP/TLS results within the same failure window.

## 12. Windows: IPv6 Addresses, Routers, Neighbors, and Reachability

In PowerShell, read-only commands:

~~~powershell
Get-Date -Format o
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv6
Get-NetIPInterface -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv6 |
  Sort-Object DestinationPrefix, RouteMetric
Get-NetNeighbor -AddressFamily IPv6
~~~

To view default IPv6 routes:

~~~powershell
Get-NetRoute -AddressFamily IPv6 -DestinationPrefix '::/0'
~~~

In some environments, `netsh` can be useful:

~~~powershell
netsh interface ipv6 show interfaces
netsh interface ipv6 show addresses
netsh interface ipv6 show routes
netsh interface ipv6 show neighbors
~~~

When testing:

~~~powershell
ping -6 2001:db8:100::80
tracert -6 2001:db8:100::80
Test-NetConnection -ComputerName api.example.test -Port 443 -InformationLevel Detailed
~~~

**`Test-NetConnection` with a hostname may choose IPv4 or IPv6 depending on DNS/source selection**; read the actual target address in the output. `ping`/`tracert` are supplementary tests and do not guarantee TCP 443 or TLS works. Default gateways on Windows appear as link-local IPv6 addresses paired with an **InterfaceIndex**, which is completely normal.

If a machine has a global address but no `::/0` route, compare RA reception/flags, local policy, VPN virtual adapters, and route metrics against a healthy control host.

## 13. Observing RS/RA/NS/NA with Packet Capture

On Linux with capture permissions, limit the packet count:

~~~bash
sudo tcpdump -i eth0 -nn -vv -s 0 -c 100 'icmp6'
~~~

To filter specifically for ND:

~~~bash
sudo tcpdump -i eth0 -nn -vv -s 0 -c 100 \
  'icmp6 and (ip6[40] == 133 or ip6[40] == 134 or ip6[40] == 135 or ip6[40] == 136)'
~~~

**Limitation of the second filter:** indexing `ip6[40]` assumes the ICMPv6 header sits immediately after the IPv6 base header, meaning **no intervening extension headers**. For high-reliability captures, prefer Wireshark display filters or parser-aware ICMPv6 filters. The broader first filter is often helpful to catch PTB and ND together.

Common Wireshark display filters:

~~~text
icmpv6.type == 133
icmpv6.type == 134
icmpv6.type == 135
icmpv6.type == 136
icmpv6.type == 2
ipv6.hlim == 255
~~~

When reading an RA, note **source `fe80::`, source MAC, interface/VLAN, IPv6 Hop Limit, Router Lifetime, preference, M/O flags, PIO prefix L/A, valid/preferred lifetimes, RIO, and RDNSS** if present. When reading NS/NA, note **target address, source/destination, link-layer option, and neighbor state**.

### Correlating Multi-Point Captures

~~~text
Router R (sending RA)
      |
      | C1: capture at router/VLAN interface
      v
Switch / Wi-Fi bridge / RA Guard
      |
      | C2: SPAN/TAP at client port, if available
      v
Client H (C3: eth0 capture + route + neighbor table)
~~~

If C1 sees an RA with Router Lifetime 1800 while C3 does not, suspect an L2/RA Guard boundary, multicast filtering, VLAN/AP isolation, or capture miss. If C3 sees the valid RA yet **`ip -6 route show default`** is empty, inspect `accept_ra`, forwarding, default-router acceptance, route policy, and lifetime. If the previous RA expired without a replacement, inspect router timers/config or drop points.

**Note:** Not seeing an RA in a 5-second capture does not prove it is not sent; periodic RAs have intervals and RS may have happened earlier. Capture over a long enough window per configuration, check router logs, or use an approved RS probe. Do not flood RS or NS to "wake up the router."

## 14. RA Guard, Rogue RAs, and Layer 2 Security Risks

A misplugged host or device on a VLAN can emit unintended RAs with a positive Router Lifetime and High preference. If hosts trust it, **default routes can point to a device that cannot route**, causing intermittent outages or traffic redirection risks.

**RA Guard** on switches blocks RAs from unauthorized ports and allows RAs only from trusted routers. However, misconfiguration can also block **legitimate RAs**, preventing hosts from learning their gateway. When suspected:

1. Verify the source MAC/`fe80::` and physical port of **every RA** appearing in the VLAN.
2. Check the trusted router list, RA Guard/first-hop security policy, and switch counters.
3. Inspect **Router Lifetime, preference, and PIO** from both real and unintended routers.
4. Compare default routes and neighbor MACs on a failing host vs. a healthy host.
5. Modify policies only via change approval; never disable RA Guard globally on production just for a quick test.

**RA Guard does not replace comprehensive ND security.** Apply proper first-hop anti-spoofing design, L2 segmentation, port access controls, rogue-RA monitoring, and controls on essential ICMPv6 traffic. Unusual header/extension combinations have historically affected how devices filter packets; consult vendor documentation and security policy rather than testing evasion techniques on unauthorized networks.

## 15. Dual-Stack: Why Does IPv4 Work When IPv6 Fails?

When a hostname has both A and AAAA records, applications may try IPv6, IPv4, or run **Happy Eyeballs** (a strategy coordinating/racing address families to cut delay when one family connects poorly). Thus a browser can succeed via IPv4 fallback while IPv6 actually lacks a default route.

~~~text
api.example.test
  A:    192.0.2.80
  AAAA: 2001:db8:100::80

Host:
  IPv4 default: 192.0.2.1, working
  IPv6 global: 2001:db8:20:1::abcd/64
  IPv6 default: missing or pointing to faulty router

Browser: may fall back to IPv4 and users assume everything works
Tool forcing IPv6: timeout / no route
~~~

To distinguish, inspect the **actual protocol/destination address** used by the app. `curl` commands (where supported):

~~~bash
curl -4 -v --connect-timeout 5 --max-time 15 \
  'https://api.example.test/health'
curl -6 -v --connect-timeout 5 --max-time 15 \
  'https://api.example.test/health'
~~~

These are active tests—use only against authorized endpoints. They remain affected by proxy/VPN/DNS and differing policies; read IP, SNI, TLS, and HTTP in output. **Do not conclude "DNS is broken" just because `-6` fails** if AAAA resolves accurately while default route/ND fails.

### Having a Default IPv6 Route Can Still Mean No Internet

Even when a host has `::/0 via fe80::1` and a `REACHABLE` neighbor, the upstream router might:

- Lack an IPv6 default route to the WAN.
- Lack a return route for the client's prefix.
- Block outbound or return IPv6 via firewall/ACL/policy.
- Advertise a prefix not routed upstream.
- Have MTU/ICMPv6 Packet Too Big issues causing large transfers to fail.
- Route AAAA to a different service/proxy/TLS virtual host.

Therefore, ND/RA is **one part of the diagnostic chain**, not the sole explanation for every IPv6 failure.

## 16. Scenario A — Global Address Present, Default Router Missing

**Hypothetical context:** Host H gets `2001:db8:20:1::abcd/64`, pings same-VLAN peers fine, yet cannot connect to `2001:db8:100::80`.

~~~text
ip -6 addr: valid global address
ip -6 route: has on-link route 2001:db8:20:1::/64
ip -6 route show default: no ::/0 route
RA capture: Router Lifetime = 0
DHCPv6: address and DNS server obtained
~~~

**Immediate mechanism:** The host did not learn a default router from the RA because Router Lifetime was 0; DHCPv6/SLAAC addresses and DNS do not create a default route on their own. **Root cause to verify:** whether the router was intentionally configured not to be default, or an RA template/rollout error occurred. Review intended topology and change history before modifying.

**Action after verification:** Restore RA Router Lifetime on the appropriate router/interface if it is meant to serve as default, or apply the designed static routing policy. Do not add static default routes on individual hosts to mask an uninvestigated widespread RA misconfiguration.

## 17. Scenario B — Valid RA Blocked by RA Guard on One VLAN Branch

**Hypothetical context:** Router R emits RAs from source `fe80::1` with Router Lifetime 1800. Hosts on switch S1 work; hosts on switch S2 do not learn a default IPv6 route.

| Measurement Point | Illustrative Result |
| --- | --- |
| Router R | Sends RA Type 134 with positive lifetime |
| Switch S1 / healthy client | Receives RA, `default via fe80::1` |
| Switch S2 uplink | Receives RA frame from R |
| Switch S2 client port | No RA seen; RA Guard drop counter increments |
| Failing client | Has link-local, no default IPv6 route |

**Immediate mechanism:** RAs do not reach the host due to blocking policy on S2. **Candidate root cause:** wrong trust port/VLAN RA Guard setting after a topology change. Verify policy/counters and L2 topology before deciding on a fix. Never disable RA Guard globally; trust only authorized router ports/VLANs per design.

## 18. Scenario C — Host Enables Forwarding and Stops Accepting RAs

**Hypothetical context:** A Linux host was recently configured as a router/container host. Previously it received RAs over its uplink; after enabling IPv6 forwarding, the RA-learned default route vanished upon lifetime expiration.

~~~text
net.ipv6.conf.eth0.forwarding = 1
net.ipv6.conf.eth0.accept_ra = 1
Upstream router still emits RAs
Capture on eth0 shows valid RAs arriving
ip -6 route show default lacks the RA-learned route
~~~

**Candidate immediate mechanism:** Under standard Linux semantics, `accept_ra=1` ignores RAs when forwarding is enabled, so the RA route is not renewed. **Root cause** is the host's network role change or configuration not reflecting design.

If design requires a host to both forward and learn upstream RAs, **`accept_ra=2` on that specific interface** may be an admin-approved choice. However, this causes the host to trust RAs on that link; evaluate first-hop security and routing policy rather than enabling it globally on all interfaces.

## 19. Scenario D — Two Routers, One Advertising Wrong Preference

**Hypothetical context:** R1 has a healthy WAN and RA preference Medium; R2 lost WAN connectivity yet continues sending RAs with preference High, lifetime 1800.

~~~text
R1 fe80::1: pref medium, reachable, WAN OK
R2 fe80::2: pref high, L2 reachable, WAN fail
Failing host: ip -6 route get 2001:db8:100::80 -> via fe80::2
Healthy host: same destination yet chose via fe80::1 at test time
~~~

**Immediate mechanism:** Some traffic from the failing host routes via R2 because default router preference/route policy and local L2 reachability remain valid despite R2's WAN failure. **You cannot conclude** every host always selects High; host OS, route metrics, RIOs, and state all influence choice.

**Verification:** Capture both RAs with preferences/lifetimes, run route lookups for the **exact destination**, check neighbor MACs, router WAN routes, return paths, and failover config. Where approved, stop R2 from acting as default when its upstream fails or tune preference/lifetime per design, then re-test across multiple hosts.

## 20. Scenario E — Default Route Present, Gateway NUD FAILED

**Hypothetical context:** Host H has `default ::/0 via fe80::1 dev eth0`. NUD shows `FAILED` after multiple NS attempts with no NA received.

~~~text
ip -6 route show default: via fe80::1 dev eth0
ip -6 neigh show to fe80::1 dev eth0: FAILED
Client capture: multicast NS targeting fe80::1 sent repeatedly
Router capture: NS not received or NA cannot be returned
~~~

**Assessment:** The bottleneck is currently in **local neighbor resolution/reachability**, not DNS AAAA or TLS. Check VLAN, MAC learning, port security, switch multicast, router interface, ND inspection, and capture fidelity. If the router sent NA yet the host never received it, prioritize L2 return path/filters rather than arbitrarily replacing the gateway with a global IPv6 address.

**Root cause must be proved** with captures on both L2 sides and policy/config change review; a `FAILED` state alone does not identify which switch dropped the packet.

## 21. Scenario F — Rogue RA Selects Unintended Gateway

**Hypothetical context:** A lab device plugged into the wrong production VLAN emits RAs from `fe80::bad` with positive Router Lifetime, High preference, and an unintended prefix.

**Symptom:** A group of hosts gets a default route via `fe80::bad`, off-link traffic fails or takes an unexpected path, while IPv4 continues working. Captures reveal **two RA sources** from different MACs/switch ports.

**Immediate mechanism:** Hosts may learn an unintended router from an unauthorized device's RA. **Action:** Locate the device/port via inventory, isolate or remediate via network admins, and apply RA Guard/first-hop security per design. Do not rely on one-way pings or router preference alone to prove traffic redirection; inspect `route get` and flow logs.

Handle evidence safely and never run RA/ND spoofing tests on production networks to "prove" it. Perform first-hop security testing only in authorized labs.

## 22. Scenario G — Prefix Remains, Address Deprecated

**Hypothetical context:** Network renumbers from `2001:db8:20:1::/64` to `2001:db8:20:2::/64`. New RAs set the old prefix's preferred lifetime to 0 while its valid lifetime has not yet expired.

**Observation:** Hosts hold both old and new addresses; the old address is marked **`deprecated`**; the new source address gets chosen for new connections. An upstream firewall or service has not yet permitted the new prefix, so only new connections fail.

**Distinction:** This may be a **source address selection / prefix rollout** issue rather than a bad default router. Compare RA PIO lifetimes, actual source IP in captures, router return routes, ACLs, and change history. Do not delete all IPv6 addresses or force static source bindings just to test, as existing connections may break.

## 23. Scenario H — Local IPv6 Works, Off-Link Hangs Due to Upstream or PMTU

**Hypothetical context:** A host has a valid global address, `default via fe80::1`, and `REACHABLE` neighbor. Global IPv6 ping to a peer in the same prefix works, yet large HTTPS downloads from the Internet hang.

**Hypotheses to separate:** R1 lacks an upstream route, the prefix lacks a return path, an IPv6 firewall blocks it, or **ICMPv6 Packet Too Big Type 2** is blocked, creating a PMTU black hole during large transfers. Multiple factors can also coexist.

**Next evidence:** Router routes and traffic counters, bidirectional TCP/ICMPv6 captures, HTTP/TLS logs, and approved small-vs-large packet tests. **Do not call it an ND failure** when NS/NA/default gateway are all verified and packets drop on the WAN.

## 24. Ordered Diagnostic Workflow

~~~mermaid
flowchart TD
    A["IPv6 behaves differently from IPv4 or fails off-link"] --> B["Identify client/VLAN/URL/AAAA/actual destination IPv6"]
    B --> C{"Host has valid link-local/global IPv6 and DAD?"}
    C -->|No| D["Check interface, SLAAC/DHCPv6, PIO, and DAD"]
    C -->|Yes| E{"Suitable route to destination exists?"}
    E -->|No| F["Check RA, Router Lifetime, RIO, accept_ra, and policy routes"]
    E -->|Yes| G{"Next-hop fe80:: neighbor reachable?"}
    G -->|No| H["Check NS/NA, VLAN, L2/RA Guard/ND filters"]
    G -->|Yes| I["Check upstream route, return path, TCP/TLS/HTTP, and ICMPv6 PTB"]
    D --> J["Compare against healthy host and logs/captures with matching timestamps"]
    F --> J
    H --> J
    I --> J
    J --> K["Conclude mechanism; apply minimal approved fix with rollback"]
~~~

Operational steps:

1. **Record symptom and scope:** single host/VLAN/SSID/VPN, IPv6-only or both IPv4/IPv6, URL/protocol/port, start time.
2. **Record app-accurate DNS:** A/AAAA, resolver, actual IPv6 destination, and chosen source address.
3. **Check local addresses:** link-local, global/ULA, prefix length, valid/preferred lifetimes, DAD.
4. **Check route lookup:** on-link/off-link target, default `::/0`, RIO/policy-specific routes, source IP, and metric.
5. **Capture RA:** source link-local/MAC, Router Lifetime, preference, PIO L/A, M/O, RDNSS, route options, timestamp.
6. **Verify RA reception:** captures at router and host, switch/VLAN/RA Guard, Linux host `accept_ra`/forwarding.
7. **Inspect neighbor:** NS/NA, link-layer MAC, `REACHABLE`/`STALE`/`FAILED`, exact interface/zone.
8. **Measure end-to-end traffic:** IPv6 TCP connect, TLS/HTTP/gRPC, router WAN/return route, firewall ICMPv6 PTB.
9. **Compare with healthy group:** same destination, VLAN, time window, OS policy, router preference, route, and neighbor MAC.
10. **Apply only approved fixes:** RA/lifetime, L2 filter, `accept_ra`, router preference, prefix/route, or ND policy in the right place; record rollback and re-measure.

## 25. Common Misconceptions

| Premature Claim | What Must Be Checked |
| --- | --- |
| "`fe80::1` cannot be a default gateway." | It is a normal link-local next hop and must include an interface |
| "DHCPv6 assigned an IP, so a gateway must exist." | Default routers are usually learned via RA or static config |
| "Having a global IPv6 address means Internet access works." | Default route, neighbor, upstream route, and return path |
| "PIO having a prefix means the router acts as default." | Router Lifetime and the default router list are separate |
| "M=1 forces every client to use DHCPv6." | Depends on OS/policy support; not guaranteed |
| "`STALE` in the neighbor cache means dead." | `STALE` is a normal NUD state |
| "Receiving an RA means the host definitely uses it." | `accept_ra`, forwarding, policy, and lifetime can prevent it |
| "Router Preference High always beats every route." | Reachability, route specificity/metrics, and implementation |
| "No RA seen in 3 seconds means the router is not sending." | RAs are periodic; need an adequate window or approved RS |
| "IPv4 works, so IPv6 must also work." | IPv6 routes, DNS, firewalls, ICMPv6, and tunnels differ |
| "Gateway ping succeeded, proving IPv6 Internet is healthy." | Local-link ping does not test WAN or return routes |
| "Rogue RA only breaks addressing." | It can alter default routers and traffic paths |
| "Blocking all ICMPv6 improves security." | Breaks ND, RA, and PMTUD; use selective policy |
| "IPv6 HTTPS failure must be caused by RA." | Separate DNS, TCP, TLS, HTTP, and PMTU |

## 26. Safe Changes and Verification

| Change Group | Conditions to Review | Risk of Unverified Changes |
| --- | --- | --- |
| Router Lifetime / RA frequency | Host lacks default due to invalid or expired RA | Mass gateway switching or loss of proper default |
| Router Preference / RIO | Multiple routers, route selection deviates from design | Impacts many subnets, failover, and asymmetric paths |
| PIO L/A, valid/preferred lifetime | Proven SLAAC/on-link or renumbering error | Duplicate/deprecated addresses, dropping active sessions |
| Linux `accept_ra`/forwarding | Host changed role and stopped learning RA per design | Trusts rogue RAs or breaks router behavior |
| RA Guard / ND filtering | Legitimate RA/NA wrongly blocked, or rogue router present | Exposes network to spoofed RAs or drops IPv6 across entire VLAN |
| DHCPv6/RDNSS | Missing DNS or address provisioning | Fixes DNS without fixing default gateway |
| Upstream IPv6 route/ACL/PTB | Local ND works but Internet fails | Can alter security posture, routing, and PMTU |

Verification **must not stop at seeing `::/0`**. Confirm:

- Appropriate IPv6 addresses and prefix/lifetimes with no DAD failures.
- Correct RA source/router preference/lifetime and no rogue RAs.
- Route lookup to the **actual destination** picks the designed next hop and source IP.
- NS/NA resolves the gateway with matching neighbor state and MAC.
- Router has forward and return paths for the client prefix; IPv4/IPv6 meet support targets.
- Actual TCP connect, TLS handshake, and HTTP/gRPC requests from the **previously failing source** succeed.
- With multiple routers/VLANs/OSes, validate affected branches and failover per procedure.

Never use disabling IPv6 on clients as a long-term workaround when the service requirement is dual-stack. Doing so hides RA/routing faults and pushes all traffic onto IPv4.

## 27. IPv6/RA/ND Incident Report Template

~~~text
Incident ID, ISO 8601 timestamp + timezone:
Symptom, affected host/VLAN/SSID/VPN scope, and application:
Client OS/interface/index, MAC, and network namespace:
Hostname, A/AAAA, actual IPv6 destination, TCP/UDP port:
Link-local address, global/ULA addresses, DAD status:
SLAAC/DHCPv6 provisioning; preferred/valid lifetimes:
RA source fe80::, source MAC, VLAN/interface, IPv6 Hop Limit:
Router Lifetime, Router Preference, M/O flags:
PIO prefixes, L/A flags, lifetimes; RIO if present:
RDNSS/DNSSL or DHCPv6 DNS, actual resolver:
Default router list and ::/0 route, metrics, expires:
Route lookup to destination, selected source address:
Neighbor cache fe80:: → MAC, NUD state, and NS/NA:
Host accept_ra/forwarding, local policy, and config owner:
RA Guard/ND inspection counters, switch ports, multicast:
Captures at router, switch, and client; clock/capture drops:
Upstream IPv6 route, return path, firewall/ICMPv6 PTB:
ping -6 / TCP -6 / TLS / HTTP/gRPC results:
Comparison with IPv4 and healthy control clients:
Hypotheses, direct evidence, and elimination tests:
Verified root cause / change history if confirmed:
Approved change, rollback, blast radius:
Post-fix results and alert monitoring plan:
~~~

### Two Illustrative Conclusion Styles

**Insufficient evidence:**

> "Host H has a global IPv6 address but cannot reach the Internet over IPv6. RA Router Lifetime, route lookup, and neighbor state are not yet collected. Capture RA/route/NS-NA before concluding the gateway is misconfigured."

**Evidence-backed immediate mechanism:**

> "Router R on VLAN 120 emits RAs with Router Lifetime 1800; capture at R confirms source `fe80::1`. Switch S2 shows incrementing RA Guard drop counters, and host H capture shows no RAs; H retains link-local and the old prefix but lost its default route after route lifetime expired. The immediate mechanism is legitimate RAs being blocked on S2. The root cause of the RA Guard configuration requires checking change history."

## 28. Self-Practice Exercises and Suggested Answers

### Exercise 1 — Gateway `fe80::1`

Linux has a default route via `fe80::1 dev eth0`. A colleague says it must be changed to a global IPv6 gateway. Is that right?

**Hint:** No. A link-local IPv6 next hop on the right interface is normal; verify the real router, neighbor MAC, NUD, and upstream routing.

### Exercise 2 — RS, RA, NS, NA

Match ICMPv6 Types 133, 134, 135, 136 to their respective functions.

**Hint:** 133 Router Solicitation; 134 Router Advertisement; 135 Neighbor Solicitation; 136 Neighbor Advertisement.

### Exercise 3 — DHCPv6 Present, No `::/0` Route

A host gets an IPv6 address and DNS via DHCPv6 yet shows no default route. Is that enough to say the DHCPv6 server is broken?

**Hint:** Not yet. DHCPv6 does not provision a default router the way DHCPv4 does. Check RA Router Lifetime, host RA acceptance, and static route configuration per design.

### Exercise 4 — PIO L=1, A=0

A router advertises a `/64` prefix with L=1, A=0. What should the host infer?

**Hint:** The prefix is treated as on-link per L; A=0 does not request creating a SLAAC address from this PIO. The default router still depends separately on Router Lifetime.

### Exercise 5 — RA Router Lifetime Equals 0

A host still holds a global IPv6 address, yet its default route disappears when the router's RA has Lifetime=0. Is this a contradiction?

**Hint:** No. Prefix/address lifetimes are separate from Router Lifetime; an RA with lifetime 0 does not place the router in the default router list.

### Exercise 6 — `STALE` or `FAILED`?

`ip -6 neigh` shows `fe80::1 STALE`, yet TCP/IPv6 keeps running. Do you need to clear the neighbor cache immediately?

**Hint:** No. `STALE` is a normal NUD state. Inspect NS/NA and check for `FAILED` only if actual failures occur; clearing the cache can destroy clues.

### Exercise 7 — Router Preference High

R1 has pref Medium and R2 has pref High. Can we conclude every host definitely uses R2 for every destination?

**Hint:** No. More specific routes, OS metrics/policy, and reachability affect route selection; run a route lookup for the actual destination.

### Exercise 8 — RA Guard

Router R sends valid RAs, yet a client on one switch port does not receive them; the RA Guard counter increments. What must be verified?

**Hint:** R's source MAC/`fe80::`, trusted port/VLAN/RA Guard policy, captures on both sides of the switch, and config history. Fix the right trusted port under approval instead of disabling RA Guard globally.

### Exercise 9 — Linux `forwarding=1`

A Linux machine has `forwarding=1` and `accept_ra=1`, then stops renewing RA-learned routes. Explain the mechanism and the risk of changing it.

**Hint:** Standard Linux semantics stop accepting RAs when forwarding is enabled if `accept_ra=1`; `accept_ra=2` can allow it per design, but makes the machine trust upstream RAs, requiring first-hop security review.

### Exercise 10 — NUD `FAILED`

A host has `default via fe80::1`, yet neighbor `fe80::1` is `FAILED`; captures show outbound NS with no NA. Which layer should be checked first?

**Hint:** Local L2/VLAN, MAC/bridge, ND filtering, router interface, and capture fidelity; no need to touch DNS or TLS yet.

### Exercise 11 — IPv4 Works, IPv6 Fails

A browser opens the API, yet `curl -6` cannot connect; DNS AAAA is accurate and the host lacks a default IPv6 route. Why can the browser still work?

**Hint:** The browser can fall back to IPv4 in dual-stack/Happy Eyeballs. Record the actual IP per test; IPv4 success does not prove IPv6 works.

### Exercise 12 — New Prefix, New Source

After renumbering, the old address is `deprecated`, the host picks the new source, yet an upstream firewall has not permitted the new prefix. Is this a default router fault?

**Hint:** Not necessarily. Check source address selection, PIO lifetimes, ACLs, and return routes for the new prefix; the default route/neighbor may still be completely fine.

### Exercise 13 — Valid Route and Neighbor, Large HTTPS Hangs

A host has a valid `::/0` route and `REACHABLE` gateway; only large HTTPS downloads over IPv6 time out. What should you observe next?

**Hint:** TCP seq/ACK, retransmissions, ICMPv6 Packet Too Big Type 2, PMTU, return routes, TLS/HTTP logs, and backend performance. Do not blame ND just because large transfers hang.

### Exercise 14 — Distinguishing Immediate Cause from Root Cause

Captures show the router emits valid RAs, switch S2 drops them, and the host lacks `::/0`. Which statement is the immediate cause, and what is needed to prove the root cause?

**Hint:** The immediate cause is RAs being filtered at S2 so the route is never learned/renewed. The root cause may be a trust-port policy or topology change; check intended design, config diffs, and change history.

## Key Takeaways

**Neighbor Discovery resolves neighbors and reachability on the local link; Router Advertisements deliver router/prefix information so hosts form addresses and select IPv6 routes.** RS/RA are ICMPv6 **133/134** and NS/NA are **135/136**. **An IPv6 default gateway via a `fe80::...` link-local address with an interface is normal**; having a DHCPv6 address, SLAAC prefix, or DNS does not automatically guarantee a `::/0` route. When multiple routers exist, check Router Lifetime, Preference, route lookups, and NUD state; when RAs are missing, check RA Guard, host `accept_ra`, and VLANs. Correlate DNS A/AAAA, address/source, route, NS/NA, packet captures, upstream/return paths, and TCP/TLS/HTTP outcomes for the exact source and destination before making approved configuration changes with rollback.
