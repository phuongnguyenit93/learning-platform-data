# Checking ICMPv6, PMTUD, and Address-Family-Specific Firewall Policies

An API has both `A` and `AAAA` DNS records. From the same client machine, `curl -4` returns HTTP 200, while `curl -6` completes TCP/443 and then stalls during the TLS exchange or while downloading a large response. Seeing IPv4 healthy, an operator prepares to add an "allow TCP/443" rule for IPv6 and ignore ICMPv6. That alone may **fail to resolve** the incident: in IPv6, **ICMPv6 Packet Too Big** is vital for Path MTU Discovery (PMTUD), while **Neighbor Discovery, Router Advertisements, and control messages** are required for hosts to form addresses and routes. Meanwhile, the fault could lie on just one IPv6 path, VPN, firewall policy, destination node, DNS, or application layer—never treat "IPv6 error" as a reason to disable IPv6.

This lesson belongs to the **IPv6 and Dual-Stack** chapter of the `NETWORK_TROUBLESHOOTING` module. The focus is **testing IPv4 and IPv6 separately along the exact source–destination–path**, observing ICMPv6/PMTUD, and distinguishing firewall policies per address family. The goal is evidence-driven troubleshooting along **DNS → address/neighbor → route → TCP/UDP → TLS → HTTP**, without guessing rule edits.

## 1. Learning Objectives

After completing this lesson, you will be able to:

- Explain why **IPv4 working does not prove IPv6 works**, even when both families target the same hostname and TCP/443.
- Recognize the functions and types/codes of ICMPv6 related to **Packet Too Big, Destination Unreachable, Time Exceeded, Neighbor Discovery, Router Advertisement, Echo**, and other control messages.
- Compare **interface MTU, forward PMTU, IPv6 packet length, TCP MSS**, VPN/overlay overhead, and probe sizes; never equate MSS with MTU.
- Distinguish **PMTUD black holes**, **incomplete Neighbor Discovery**, **bad RA/default routes**, **firewalls blocking ICMPv6**, **TLS/HTTP errors**, and ordinary packet loss.
- Use `ip`, `ping -6`, `tracepath`, `tcpdump`, `nft`, `curl -4/-6`, and Windows tools to collect evidence **without mutating state**.
- Build a test matrix / incident report covering **IPv4 vs. IPv6, both traffic directions, multiple target IPs, real clients, and firewall layers**.

## 2. Dual-Stack Is Two Potentially Independent Paths, Not One Path with "Two Names"

**Dual-stack** means a device or service can use both IPv4 and IPv6. A single hostname can resolve to `A` (IPv4) and `AAAA` (IPv6) records, yet the two connections can diverge across many components:

| Attribute | IPv4 Branch | IPv6 Branch |
| --- | --- | --- |
| DNS | `A` record | `AAAA` record |
| Source address | Private/public IPv4; possibly SNAT | Global/ULA/link-local IPv6, separate source-selection policy |
| Path | IPv4 routing/NAT/firewall | Independent IPv6 routing/neighbor/firewall |
| Neighbor learning | ARP on IPv4 Ethernet | ICMPv6 Neighbor Discovery (NS/NA) |
| Host default router learning | DHCPv4/manual/other | Normally from ICMPv6 Router Advertisement (RA), per setup |
| Oversized packet reporting | ICMPv4 Fragmentation Needed when DF forbids fragmentation | **ICMPv6 Packet Too Big** sent by router |
| In-transit fragmentation | IPv4 routers may fragment if DF permits | **IPv6 routers never fragment** packets |
| Firewall inspection | IPv4 family rules and corresponding state/rules | IPv6 family rules, ICMPv6/ND/PTB, and corresponding state |
| Application termination | IPv4 VIP/node/proxy | IPv6 VIP/node/proxy (may differ) |

Thus a single passing `curl https://api.example.test` proves only **whichever branch happened to be chosen on that run**. Clients may use **Happy Eyeballs** to race IPv6 and IPv4 closely and pick the faster responder; users keep seeing a working API even though the IPv6 branch is degraded. To test each branch, run **family-pinned** measurements and save remote IPs and logs.

### 2.1. IPv6 Address Types and Usage Scopes

- **Link-local `fe80::/10`:** used on a single link; requires an interface/zone index in many operations, e.g., `fe80::1%eth0` on Linux. Routers never route link-local onto the Internet.
- **Unique Local Addresses (ULA) `fc00::/7`:** internal IPv6 addresses; `fd00::/8` is typically used with locally generated prefixes. Do not assume a ULA has Internet reachability.
- **Global Unicast:** globally routable addresses where networks and policies allow. `2001:db8::/32` is **for documentation only**, not real Internet endpoints to test.
- **Multicast `ff00::/8`:** used across discovery/management mechanisms, distinct from IPv4 broadcast. IPv6 **has no broadcast**.
- **Unspecified `::`:** may appear as source in Neighbor Solicitation during Duplicate Address Detection (DAD); not the IPv6 address of an active peer.

Source address selection depends on **prefix policy, source-selection rules, rotating temporary/privacy addresses, interfaces, and routing**. Do not compare a failing flow from a temporary IPv6 address against firewall logs for a static IP without matching the 5-tuple and timestamp.

### 2.2. Illustrative Path Diagram

~~~mermaid
flowchart LR
    C["Dual-stack client<br/>10.20.1.15 / 2001:db8:10::15"] --> F["Firewall/VPN<br/>separate IPv4 & IPv6 rules"]
    F --> R["Router/tunnel<br/>per-family MTU/routes"]
    R --> V["Dual-stack VIP/API<br/>198.51.100.20 / 2001:db8:100::20"]
    C -. "A and AAAA may take different paths" .-> V
~~~

`198.51.100.0/24` and `2001:db8::/32` are **documentation-reserved ranges**—never assume they are real test servers. Substitute authorized hostnames, IPs, and interfaces.

## 3. ICMPv6 Is Not Just for Ping

In IPv4, operators mostly encounter ICMP Echo Request/Reply (`ping`). In IPv6, **ICMPv6 is integral to IP's own control mechanisms**, including path error reporting, Neighbor Discovery, and link management. Blindly blocking all ICMPv6 can leave a host "having an IPv6 address" yet unable to transfer data reliably.

### 3.1. ICMPv6 Types to Recognize

| ICMPv6 Type | Name | Diagnostic Role | Key Notes |
| ---: | --- | --- | --- |
| **1** | Destination Unreachable | Unreachable target, no route, policy block, port unreachable… | Read the **specific code**; do not lump all into firewall drop |
| **2** | **Packet Too Big** | Router reports packet exceeded next-hop MTU; sender adjusts PMTU | **Code 0**; essential for IPv6 PMTUD |
| **3** | Time Exceeded | Hop Limit reached 0 or fragment reassembly timeout | Used in path analysis; traceroute does not reflect the only TCP path |
| **4** | Parameter Problem | IPv6 header/next-header/option problem per code | Can involve extension headers, middleboxes/policy |
| **128** | Echo Request | `ping -6` probe | Ping failure alone does not prove IPv6 TCP failure |
| **129** | Echo Reply | Response to Echo Request | Replies may be ICMP rate-limited or filtered |
| **133** | Router Solicitation (RS) | Host asks routers to send RAs | Part of Neighbor Discovery, **on-link scope** |
| **134** | Router Advertisement (RA) | Advertises default router, prefixes, and link info | Relates to SLAAC/routing/MTU; control RA sources |
| **135** | Neighbor Solicitation (NS) | Resolves IPv6→link-layer, checks reachability/DAD | Never treat as "pinging the Internet" |
| **136** | Neighbor Advertisement (NA) | Replies/registers neighbor and related state | Essential for on-link operation |
| **137** | Redirect | Router suggests better next hop where appropriate | Accept only when security/host policy permits |

Beyond this table lie **MLD (Multicast Listener Discovery)** and other multicast/link control types. No single policy like "allow only the types in this table" fits every network; account for **host/router roles, multicast needs, link mechanics, IPv6 extensions, NDP security, and device policy**.

### 3.2. Selected Destination Unreachable Codes

ICMPv6 Type 1 carries useful codes in pcaps/logs:

| Type:Code | Example Meaning | Appropriate Interpretation |
| --- | --- | --- |
| `1:0` | No route to destination | Route/next hop, reporting device, and packet location |
| `1:1` | Communication administratively prohibited | Likely policy block; verify which firewall/router sent it |
| `1:3` | Address unreachable | Target address/neighbor/path issue depending on context |
| `1:4` | Port unreachable | For UDP, target may lack a listener; not "TCP refused" |

An ICMPv6 error emitted by an **intermediate router** carries the router's source IP; the ICMP source IP **does not match the destination server**. Inspect the **quoted/embedded original packet** inside the ICMP error to identify the affected flow rather than grepping only the outer IP header for the server IP.

### 3.3. ICMPv4 and ICMPv6 Are Two Protocols Requiring Separate Rules

| Function | IPv4 | IPv6 |
| --- | --- | --- |
| Echo Request | ICMPv4 Type 8 | ICMPv6 Type 128 |
| Echo Reply | ICMPv4 Type 0 | ICMPv6 Type 129 |
| Oversized packet in path | ICMPv4 Destination Unreachable **Type 3, Code 4** when DF forbids fragmentation | **ICMPv6 Type 2, Code 0** (Packet Too Big) |
| Resolving next-hop MAC on Ethernet | ARP (not ICMP) | ICMPv6 NS/NA (ND) |
| Common router discovery | DHCP/ICMP Router Discovery or static config | ICMPv6 RS/RA |
| Intermediate router fragmentation | Conditional in IPv4 | **Never** in IPv6 |

Allowing ICMPv4 Type 3 Code 4 **does not open** ICMPv6 Type 2. Likewise, an IPv4 ACL for TCP/443 **does not represent** IPv6 TCP/443 unless the platform explicitly documents dual-family policy semantics.

## 4. Neighbor Discovery: Failing Before TCP, Lost on the Link

On an IPv6 Ethernet/VLAN, before sending a packet to an on-link next hop, a host needs the **link-layer** address corresponding to that IPv6 next hop. **Neighbor Discovery (ND)** uses ICMPv6 to handle:

- **NS/NA:** resolving or confirming neighbors, Neighbor Unreachability Detection (NUD).
- **RS/RA:** learning routers/prefixes/autoconfiguration parameters.
- **DAD:** checking candidate addresses for collisions; NS may use source `::`.
- **Redirect:** used in some topologies; requires proper security policy.

~~~mermaid
sequenceDiagram
    participant H as IPv6 Host
    participant F as Link firewall / switch / ACL
    participant R as Default router fe80::1
    H->>F: Router Solicitation (RS Type 133)
    F->>R: RS
    R-->>F: Router Advertisement (RA Type 134)
    F-->>H: RA (prefix/router info)
    H->>F: Neighbor Solicitation (NS Type 135)
    F->>R: NS for next-hop
    R-->>F: Neighbor Advertisement (NA Type 136)
    F-->>H: NA
    Note over H: Ready to forward IPv6 packets to router
~~~

**Important characteristics:**

1. Valid ND/RA operate **on-link** and typically require **IPv6 Hop Limit = 255** upon receipt to reduce remote-network spoofing risks. Do not apply data-traffic Hop Limit assumptions to ND.
2. RAs supply default router, prefixes, and optionally link MTU. **A broken or blocked RA** leaves the host without an IPv6 default route even when it has a link-local IPv6 address.
3. **DHCPv6 is not a universal default-gateway mechanism like DHCPv4**; on typical IPv6 hosts, default routers come from RAs. Network designs may combine RA and DHCPv6.
4. **Never allow arbitrary RAs on every port just to fix an issue.** Rogue RAs hijack routes/traffic; keep RA Guard/ND inspection active and permit trusted router ports within proper scope.
5. **Blocked NS/NA prevents TCP/UDP packets from reaching the next hop**, even if higher-layer firewalls allow TCP/443. Never dismiss ICMPv6 rules with "ICMPv6 is just ping."

### 4.1. Neighbor/RA Symptoms to Watch

| Observation | Appropriate Hypothesis | Next Check |
| --- | --- | --- |
| Host has `fe80::` yet no IPv6 default route | RAs missing/rejected, missing router config | Read `ip -6 route`, on-link RAs, policy, and host role |
| Default router neighbor is `INCOMPLETE`/`FAILED` | Unable to resolve neighbor MAC or NUD failed | Is NS leaving? Is NA returning? VLAN/ACL/RA Guard/ND inspection? |
| Can ping same-link host, cannot leave subnet | Default route, router forwarding, upstream route, or policy | Check RA/default next hop and family-pinned traceroute |
| IPv4 ping to router works; IPv6 NS gets no reply | IPv4 ARP and IPv6 ND are **two different mechanisms** | Capture same-link ICMPv6 NS/NA |
| IPv6 address stuck `tentative`/DAD failed | Address unusable; collision or ND interference | Check `ip -6 addr` and DAD events before forcing routes |

**Security note:** If suspecting RA spoofing or ND poisoning, gather logs/captures only per authorized procedures; never inject spoofed RA/NA packets on production networks to "test."

## 5. IPv6 PMTUD: Why Is ICMPv6 Packet Too Big Essential?

**Path MTU (PMTU)** is the largest IP packet size a path from a given source to a given destination can carry under real conditions, **in one direction**. In IPv6, intermediate routers **never fragment packets** exceeding the next hop's MTU. When unable to forward an oversized packet, the router sends **ICMPv6 Packet Too Big, Type 2 Code 0**, stating the usable MTU so the sender can shrink its packets.

~~~mermaid
sequenceDiagram
    participant C as IPv6 Client
    participant F as Source-side Firewall
    participant R as Router / tunnel with MTU 1450
    participant S as Server
    C->>F: IPv6 packet total length 1500
    F->>R: IPv6 packet total length 1500
    Note over R: 1500 > next-hop MTU 1450
    R-->>F: ICMPv6 Packet Too Big Type 2 Code 0 MTU=1450
    F-->>C: PTB permitted per policy
    Note over C: Updates PMTU, reduces packet size
    C->>F: IPv6 packet fitting PMTU
    F->>R: IPv6 packet fitting PMTU
    R->>S: Forwards cleanly if routes/policies allow
~~~

### 5.1. PMTU Black Hole

If a firewall drops the **returning PTB**, the sender remains unaware of the bottleneck. Observed behavior varies by transport and implementation:

1. **Small** packets like SYN/SYN-ACK/ACK or short requests/responses get through.
2. Sender transmits TCP data or UDP datagrams **larger than the next hop's PMTU**.
3. Router cannot forward; router sends PTB (or fails to emit for another reason).
4. PTB never reaches the sender due to rules/filters/asymmetric routes.
5. Sender retransmits or stalls; apps suffer timeouts, hanging TLS handshakes, stalled large HTTP responses, or dropped QUIC/UDP packets.

**You cannot prove a PMTUD fault solely because a large `ping -6` times out.** ICMP Echo may be rate-limited, follow different policy than data flows, take a different ECMP path, miss capture filters, or be ignored by the server. Stronger evidence is **an IP packet of known size hitting the bottleneck → PTB generated → PTB missing at sender → sender keeps retransmitting oversized packets**.

### 5.2. IPv6 Minimum MTU and Encapsulation

IPv6 mandates a **minimum link MTU of 1280 bytes** in protocol standards. If a tunnel runs over an underlay with tighter MTU or stacked encapsulation, tunnel design must accommodate standard IPv6 packets properly; **do not arbitrarily drop an IPv6 interface MTU to 1100 and treat it as a general solution**.

PMTU is also constrained by **inner/outer encapsulation**. For example, a VPN carrying inner IPv6 over outer IPv4: WAN routers see only **outer IPv4** and send **ICMPv4 Fragmentation Needed** to the **tunnel ingress**. The tunnel ingress itself must track outer-path limits and signal the **inner IPv6 sender** properly (potentially generating ICMPv6 PTB or via tunnel MTU management). Never assume an outer IPv4 router sends ICMPv6 PTB directly to an inner client.

### 5.3. Forward PMTU Differs from Return PMTU

Client→server traffic may follow IPv6 path A while server→client follows path B, especially with **ECMP, BGP, VPNs, cloud peering, or proxies/LBs**. `PMTU(client→server)` does not necessarily equal `PMTU(server→client)`.

Example:

~~~text
Client → Server: inner IPv6 via tunnel A, PMTU = 1450
Server → Client: inner IPv6 via tunnel B, PMTU = 1280

Client sends small POST  → works
Server sends large response:
  Server must respect PMTU 1280 of the server→client direction.
  If PTB fails to reach the server, large responses hang.

Client-to-server ping does not prove return downloads are safe.
~~~

**Note:** ICMP Echo Reply also travels the return path, yet its path, size, ECMP hash, and host handling differ from TCP/QUIC; examine actual data flows to conclude.

## 6. Calculating IPv4/IPv6 Sizes, TCP MSS, and ICMP Echo

### 6.1. IPv6 Packet Size Is Not TCP MSS

With a **40-byte IPv6 base header, minimum 20-byte TCP header, and no extension headers or TCP options**:

\[
\mathrm{Max\ TCP\ data} \approx \mathrm{PMTU}_{IPv6}-40-20.
\]

| IPv6 Packet PMTU | IPv6 Base Header | Basic TCP Header | Simple Max TCP Data |
| ---: | ---: | ---: | ---: |
| 1500 | 40 | 20 | **1440 B** |
| 1450 | 40 | 20 | **1390 B** |
| 1400 | 40 | 20 | **1340 B** |
| 1280 | 40 | 20 | **1220 B** |

**Check the arithmetic carefully:** at PMTU 1280, max TCP data with 40+20 headers is **1220 bytes**, not 1240. **1240** is `1280−40`, the remaining IPv6 payload **before subtracting the TCP header**. With TCP timestamps, extension headers, or other options, max TCP payload per packet shrinks further.

IPv4 at MTU 1500 yields `1500−20(IPv4)−20(TCP)=1460` bytes of TCP data without options. Thus **MSS 1460 on IPv4 and MSS 1440 on IPv6** are standard baselines for a 1500-byte link MTU, yet advertised TCP SYN MSS **is not an end-to-end PMTU measurement**.

### 6.2. ICMP Echo Data Differs from Total IP Packet Length

| Case (no IP options/extension headers) | IP Header | ICMP Header | Echo Data for Total IP Packet = MTU |
| --- | ---: | ---: | ---: |
| IPv4 MTU 1500 | 20 B | 8 B | **1472 B** |
| IPv4 MTU 1450 | 20 B | 8 B | **1422 B** |
| IPv6 MTU 1500 | 40 B | 8 B | **1452 B** |
| IPv6 MTU 1450 | 40 B | 8 B | **1402 B** |
| IPv6 MTU 1280 | 40 B | 8 B | **1232 B** |

In many Linux iputils `ping -s N` and Windows `ping -l N` implementations, `N` sets **Echo data size**, not total IP packet size. Thus `ping -6 -s 1232` normally produces a 1280-byte IPv6 Echo Request when no extension headers are added. However, operating systems handle source fragmentation/probing differently; if you must ensure packets are not fragmented by the sender, verify tool behavior and **inspect actual captures** rather than trusting `-s` alone.

### 6.3. Tunnel Layers and Overhead

Suppose VXLAN runs over **outer IPv4** with path MTU 1500 and no IP options, VLAN tags, or extensions:

~~~text
Outer IPv4 header       20 B
Outer UDP header         8 B
VXLAN header             8 B
Inner Ethernet header   14 B
--------------------------------
Outer IP packet overhead = 50 B
Outer IPv4 PMTU = 1500 B
Theoretical inner IPv6 IP packet MTU = 1500 - 50 = 1450 B
Basic inner IPv6 TCP data = 1450 - 40 - 20 = 1390 B
~~~

This is **one specific model**, not a universal VXLAN/tunnel figure. Outer IPv6, IPsec, Geneve options, PPPoE, GRE, WireGuard, hardware VLAN offloading, or multi-layer encapsulation alter overhead and limits. Measure the **actual path**, target layer, and headroom before setting a new MTU/MSS.

## 7. Firewall Policy: Must Inspect **Each Address Family** and Each ICMPv6 Function

A UI policy named "Allow HTTPS" might apply only to IPv4 or one security zone. In Linux `nftables`, `ip`-family tables handle IPv4 only; `ip6` handles IPv6 only; `inet` can handle both, yet **actual match expressions and rules still decide which family passes**. Cloud platforms often split IPv4 and IPv6 rules even on identical ports.

### 7.1. Minimum Review Checklist

| Item | IPv4 | IPv6 | Must Confirm |
| --- | --- | --- | --- |
| DNS resolution | `A` | `AAAA` | Correct records, not pointing to wrong VIP/node? |
| TCP/443 NEW | IPv4 source/destination | IPv6 source/destination | Does each family allow the forward leg? |
| Flow reply | IPv4 stateful/ACL | IPv6 stateful/ACL | Valid state or return ACL, both directions in same session domain? |
| Packet too big | ICMPv4 **Type 3 Code 4** | ICMPv6 **Type 2 Code 0** | Permitted back to the exact sender/hop? |
| Neighbor resolution | L2 ARP policy | On-link ICMPv6 **NS/NA** | Do switches/local firewalls block ND? |
| Router discovery | Varies by IPv4 setup | On-link ICMPv6 **RS/RA** | Correct default route/prefix and RA security policy? |
| Other ICMP errors | Per ICMPv4 type/code | Types 1, 3, 4 per role | Are essential errors blocked blindly? |
| Multicast/ND | Separate IPv4 mechanisms | MLD/multicast scope | Blocked by ACLs/switch snooping? |
| Logging/counters | Rule ID, zone, NAT tuple | Rule ID, zone, v6 src/dst, ICMPv6 type | Can packets and timestamps be correlated? |

**Never cite a `ct state established,related accept` rule as proof every needed ICMPv6 type is allowed.** Some ICMPv6 errors match `RELATED` if their quoted packet matches tracked state, yet ND/RA/MLD cannot be replaced by `ESTABLISHED,RELATED` on every device. Separate **host input**, **forward**, and **link-local control**:

- **PTB toward internal endpoints:** may be **forwarded** traffic across a firewall or input to the source host, depending on placement.
- **On-link router/host NS/NA:** normally **link-local control**, not packets forwarded across routers.
- **RS/RA:** check receiving interface/zone, authorized router sources, RA Guard policy, or host acceptance.
- **ICMPv6 Echo:** permitted or rate-limited per observability policy; Echo failure **does not imply** ICMPv6 PTB fails.

### 7.2. Policy Model for Analysis Only, Not Ready-to-Deploy Rules

~~~text
IPv4 client → server TCP/443 flow:
  - Allow IPv4 NEW per specific src/dst zones and port.
  - Allow state-matched replies or bidirectional ACL per policy.
  - Allow required ICMPv4 Fragmentation Needed (Type 3 Code 4)
    returning to sender, validated and logged appropriately.

IPv6 client → server TCP/443 flow:
  - Allow IPv6 NEW per IPv6 src/dst prefixes, zone, and port.
  - Allow state-matched replies or matching return ACL.
  - Allow valid ICMPv6 Packet Too Big (Type 2 Code 0)
    returning to sender for PMTUD.
  - Allow essential ND/RA/MLD on the exact link/interface,
    with source validation and anti-spoofing policy.

Default: Least-privilege deny per design.
~~~

**This is academic pseudocode**, not a complete firewall config. Never replace proper validation of path, quoted packets, zones, protocol validity, and device roles with a blanket "allow all ICMPv6 from any source." While ICMPv6 PTB can be spoofed, hosts/devices should **validate packet sanity** and apply reasonable rate limits per policy rather than dropping all PTB and breaking PMTUD.

### 7.3. Do Stateless and Stateful Differ on ICMPv6?

- **Stateless ACL:** inspects ICMPv6 packets in isolation; rules must explicitly match family, type/code, interface/direction, and IP scope—it cannot automatically recognize them as "permitted replies" to a prior TCP flow.
- **Stateful firewall:** can match an ICMPv6 error's quoted packet against an active flow (e.g., `RELATED`), yet if conntrack state vanished, paths are asymmetric, the ICMP quote lacks needed bytes, or policy blocks it, PTB is still dropped.
- **NAT64/tunnels/proxies:** translate address families or terminate connections; identify where ICMPv4/ICMPv6 must be translated/handled rather than looking only at the client TCP port.

**Both security and availability must pass acceptance testing.** After fixing PMTUD rules, verify legitimate large traffic works **and** unauthorized traffic stays blocked.

## 8. Identifying Exact IPv6 Source, Next Hop, and Neighbor on Linux

Commands below are **read-only** for Linux hosts/routers with iproute2. Run on the **actual source or application's network namespace**, not by guessing from an admin host:

~~~bash
# Current IPv4/IPv6 addresses and interface MTUs
ip -br address
ip -br link
ip -d link show

# IPv6 addresses (including scope, tentative, temporary where shown by kernel)
ip -6 address show

# Default and specific IPv6 routes
ip -6 route show
ip -6 route get 2001:db8:100::20
ip -6 rule show

# IPv6 neighbor cache; filter by exact interface if known
ip -6 neigh show
ip -6 neigh show dev eth0

# Link counters
ip -s link show dev eth0
~~~

`2001:db8:100::20` and `eth0` are **illustrative only**—substitute real IPs and interfaces. `ip -6 route get` reports the kernel's **expected** source/interface/next hop for a lookup in the current context; it **does not prove packets reach the target**, does not measure PMTU across hops, and reveals nothing about the return route.

### 8.1. Reading `ip -6 neigh`

| Common Neighbor State | General Meaning | What to Check |
| --- | --- | --- |
| `REACHABLE` | Neighbor recently confirmed reachable | Does not mean distant Internet endpoints are healthy |
| `STALE` | Entry cached, needs re-verification when reused | Do not treat as an error by itself |
| `DELAY`/`PROBE` | NUD preparing or actively probing | Are NS/NA crossing the local link and returning? |
| `INCOMPLETE` | Link-layer address unresolved yet | Is NS sent? Where are ACL/L2/NA failing? |
| `FAILED` | Resolution/NUD failed | Inspect router, VLAN, NS/NA policy, actual neighbor |

**No entry** is not always an error: the host may not have sent traffic needing that neighbor yet, the entry expired, or flows leave via another interface. On Linux, output and transition timings depend on kernel version; collect alongside captures in the same time window.

### 8.2. Checking Default Route and RAs

If `ip -6 route` lacks a default route while `ip -6 addr` has a global IPv6 address:

1. Check whether routes are designed to come from RA, static config, or a network manager.
2. Capture ICMPv6 RAs on the exact link or inspect router RA telemetry and host acceptance policy.
3. Verify **approved** RA sources, Router Lifetime, prefix/MTU options, and recent changes.
4. Never set "accept all RAs" on routers/firewalls/prod hosts just to test quickly; it can hijack routing and introduce network risks.

RAs not reaching a host also **do not prove** a firewall is blocking: the router may not emit them, the host may ignore them on that interface, the app may sit in another namespace, RA Guard/switch policy may block, or static routing may be intentional.

## 9. Checking DNS A/AAAA and Testing Each Address Family Explicitly

### 9.1. Name Resolution

~~~bash
# Check A/AAAA in test environment; apps with private caches may differ
dig +time=2 +tries=1 api.internal.example.test A
dig +time=2 +tries=1 api.internal.example.test AAAA

# Linux system resolver (may invoke NSS behavior differing from dig)
getent ahosts api.internal.example.test

# If resolvectl is present and systemd-resolved is active
resolvectl query api.internal.example.test
~~~

Do not record only the **hostname**: record the **actual remote IP** chosen for each request. If only A exists with no AAAA, `curl -6` will report unable to resolve an IPv6 address rather than proving an IPv6 firewall drop.

### 9.2. Separating IPv4 and IPv6 with `curl`

~~~bash
# Never use -k/--insecure: keep TLS hostname/CA verification active
curl -4 -v --connect-timeout 5 --max-time 20 \
  https://api.internal.example.test/health

curl -6 -v --connect-timeout 5 --max-time 20 \
  https://api.internal.example.test/health

# Measure cumulative timestamps, remote IP, and HTTP code per family
curl -6 -sS -o /dev/null --connect-timeout 5 --max-time 20 \
  -w 'remote=%{remote_ip} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s first=%{time_starttransfer}s total=%{time_total}s http=%{http_code}\n' \
  https://api.internal.example.test/health
~~~

`curl -4/-6` constrains connection establishment to the respective family; proxies, DNS caching, resolver/backend TLS, and load balancing can still shape the real path. Record `curl -V`, proxy environment variables, and remote IP where needed. If a proxy forwards on the client's behalf, `curl -6` may reflect only **the family used to connect to the proxy**, not the family the proxy uses to the API.

### 9.3. Testing Each VIP While Preserving Hostname and SNI

When multiple AAAA records exist or you need to target a specific node, use `--resolve` if your curl version supports bracketed IPv6 syntax:

~~~bash
# Example syntax: keeps URL hostname, TLS SNI/Host; pins IPv6 node IP
curl -6 -v \
  --resolve 'api.internal.example.test:443:[2001:db8:100::20]' \
  https://api.internal.example.test/health
~~~

The pinned address is a **documentation address**—replace with an authorized node's real IPv6. `--resolve` alters IP selection **for that curl invocation only**, without changing real DNS. An HTTP 200 from node A does not prove node B or another IPv4/IPv6 path is healthy.

## 10. Probing ICMPv6 and PMTU on Linux: Useful Yet Bounded

### 10.1. Small Ping for Baseline Reachability

~~~bash
# Small IPv6 probe, 3 packets; substitute an authorized real IP
ping -6 -c 3 -W 2 2001:db8:100::20

# If testing link-local: exact scope/interface required
ping -6 -c 3 -W 2 fe80::1%eth0
~~~

Successful IPv6 ping shows Echo Request/Reply traversed both ways under test conditions. It **does not** prove TCP/443, TLS, or HTTP are allowed; nor does it prove **PTB Type 2** is allowed, since Echo uses ICMPv6 Types 128/129.

### 10.2. Controlled Packet-Size Probes

~~~bash
# IPv6 header 40 + ICMPv6 Echo 8 + data 1452 = 1500 bytes total
ping -6 -c 3 -W 2 -s 1452 2001:db8:100::20

# IPv6 header 40 + ICMPv6 Echo 8 + data 1402 = 1450 bytes total
ping -6 -c 3 -W 2 -s 1402 2001:db8:100::20

# IPv6 header 40 + ICMPv6 Echo 8 + data 1232 = 1280 bytes total
ping -6 -c 3 -W 2 -s 1232 2001:db8:100::20

# If tracepath/iputils is installed and probing is authorized
tracepath -6 -n 2001:db8:100::20
~~~

**Probe limitations:**

- IPv6 **has no DF bit like IPv4** and routers do not fragment. `ping -6 -s` may still undergo **source-side** packetization/fragmentation depending on OS. Never assert `-s 1452` went out unfragmented without checking a capture.
- Timeouts can stem from **ICMP Echo filtering or rate limiting**, not solely size limits.
- `tracepath`'s UDP probes may follow a different ECMP/policy path than TCP/443 or QUIC/UDP/443; an unresponsive hop does not prove application packets are dropped.
- Results reflect only **the tested conditions and path**, not both application directions if families, proxies, routes, or next hops differ.

### 10.3. Comparing Against IPv4 DF to Spot Differences

~~~bash
# Linux IPv4 DF, 1500-byte total IPv4 packet without IP options:
# IPv4 header 20 + ICMP Echo 8 + data 1472
ping -4 -c 3 -W 2 -M do -s 1472 198.51.100.20

# Scaled down for 1450-byte IPv4 packet
ping -4 -c 3 -W 2 -M do -s 1422 198.51.100.20
~~~

In IPv4, `-M do` forbids source fragmentation and normally sets DF under iputils. **Do not mechanically copy `-M do` from IPv4 to IPv6 and treat it as a DF equivalent**, since the IPv6 header has no DF flag.

## 11. Capturing ICMPv6 on the Right Side of Firewalls/Tunnels

### 11.1. Capturing Both ICMPv6 and IPv6 TCP

~~~bash
# ICMPv6 capture must catch packets from intermediate routers, not just server IP
sudo tcpdump -i eth0 -nn -tttt -vvv -c 120 'icmp6'

# IPv6 TCP/443 to server to inspect SYN/SYN-ACK and data/retransmissions
sudo tcpdump -i eth0 -nn -tttt -vvv -c 200 \
  'ip6 and tcp and host 2001:db8:100::20 and port 443'

# Over a short window, combine target TCP traffic with ICMPv6 from all sources
sudo tcpdump -i eth0 -nn -tttt -vvv -c 250 \
  '(icmp6 or (ip6 and tcp and host 2001:db8:100::20 and port 443))'
~~~

`eth0` is a placeholder interface; on VPNs/overlays locate the exact **inner/outer interface** and network namespace. A plain `host server` filter **misses PTBs from intermediate routers** because the ICMPv6 source IP is the router's, not the server's. Inside an ICMPv6 PTB, inspect **reported MTU**, **router source address**, **ICMPv6 destination**, and **quoted original packet** to tie it to the affected TCP/UDP flow.

### 11.2. Example Pcap Showing PTB

~~~text
# Simulated summary; not verbatim output of a specific tcpdump version
10:40:00.010 CLIENT 2001:db8:10::15 -> SERVER 2001:db8:100::20
             IPv6 packet total 1500 bytes, TCP data in flight
10:40:00.012 ROUTER tunnel-ingress: packet exceeds next-hop MTU 1450
10:40:00.013 ROUTER 2001:db8:ff::1 -> CLIENT 2001:db8:10::15
             ICMPv6 Packet Too Big (Type 2, Code 0), MTU=1450
             Quoted packet: CLIENT -> SERVER, TCP src port 52346, dst 443
10:40:00.014 FIREWALL ingress: sees ICMPv6 PTB
10:40:00.015 FIREWALL client-side egress: PTB not seen
10:40:01.020 CLIENT: retransmits large TCP packet
~~~

**Conditional interpretation:** The 1500-byte packet hit a 1450 MTU bottleneck; the router attempted to send PTB; PTB arrived at the firewall yet was not observed past the firewall. The hypothesis **firewall is dropping ICMPv6** merits inspection. Confirming strongly requires ruling out wrong capture interface/filters, verifying incrementing rule/drop counters/logs, and confirming the sender never received PTB; never conclude solely from a single "not seen" line.

### 11.3. Inspecting Neighbor Discovery in Pcaps

~~~text
# Simulated trace on an IPv6 link
Host -> ff02::2                   Router Solicitation (Type 133)
Router -> ff02::1                 Router Advertisement (Type 134)
Host -> solicited-node multicast  Neighbor Solicitation (Type 135)
Router -> Host                    Neighbor Advertisement (Type 136)
~~~

Exact multicast targets and options depend on the ND exchange. On Linux, run `tcpdump ... 'icmp6'` on the relevant interface and read type/source/hop-limit. **Do not confuse link-local ND with PTBs from distant endpoints**: they traverse different processing paths and firewall chains.

### 11.4. Offload, Encapsulation, and "Oversized" Packets in Captures

Captures on a Linux host before NIC segmentation can display 9 KiB TCP/IP packets despite a 1500-byte link MTU due to **GSO/TSO**. On receive, merged packets appear due to **GRO**. Therefore:

- Determine capture position **before vs. after segmentation**, inner vs. outer tunnel.
- Compare with captures at authorized routers/TAPs/NIC egress and interface MTU/counters.
- Use `ethtool -k eth0` (read-only) where available to see offload state.
- Never disable TSO/GSO/GRO in production just to "clean up capture numbers."
- TCP MSS in SYN does not guarantee wire packet sizes shown in pre-offload host captures.

## 12. Reading Firewall Rules and Logs: Do Not Turn Observation into Modification

### Linux/nftables

~~~bash
# Read-only ruleset dump; may contain sensitive data
sudo nft list ruleset

# If environment uses legacy or compatibility iptables/ip6tables:
sudo iptables -S
sudo ip6tables -S
sudo ip6tables -nvL

# Read-only conntrack inspection if nf_conntrack is used
sudo conntrack -C
sudo conntrack -S

# Kernel logs in bounded window; example in gateway local time
sudo journalctl -k --since '2026-12-08 10:30:00' \
  --until '2026-12-08 10:50:00' --no-pager
~~~

When reading `nftables`:

| Family/Concept | Meaning | Pitfall |
| --- | --- | --- |
| `table ip` | IPv4 only | TCP/443 rules here do not cover IPv6 |
| `table ip6` | IPv6 only | Does not cover IPv4 |
| `table inet` | Can process both IPv4 and IPv6 | Individual rules may match only `ip saddr`/`ip6 saddr` or one family |
| `meta l4proto icmpv6`/`icmpv6 type` (if present in rules) | Matches ICMPv6 and specific types per chain/syntax | Must check exact hook, interface, priority, and counters |
| `ct state established,related` | Uses conntrack to match flows and related errors | Does not replace all ND/RA/MLD and does not prove full path works |
| `counter drop`/`reject` | Matched packets counted/blocked by rule | Check the **delta** during the failure window, not only cumulative totals |

**Syntax above is solely for reading existing rulesets.** Never add "accept all icmpv6" rules, flush conntrack, zero counters, alter `nft`/`ip6tables`, or disable firewalls during triage. Any change needs approval, minimal scope, and rollback.

### Stateful Firewalls Can Still Drop PTB

Suppose an IPv6 TCP/443 flow is `ESTABLISHED` on the client, yet the firewall fails to classify PTB as `RELATED` because:

- PTB returns via a **different firewall** lacking state.
- The conntrack entry expired or sits in another zone/VRF/namespace.
- The quoted packet lacks/mismatches required bytes and fails validation policy.
- The `ESTABLISHED,RELATED` rule is absent on the hook/chain traversed, or another policy layer drops it.
- The firewall tracks sessions yet classifies ICMPv6 errors differently by platform logic.

That is why you must **capture ingress/egress ICMPv6** and **inspect rule counters/logs on the exact device** rather than trusting `ss ESTAB` or an abstract accept rule.

## 13. Windows Dual-Stack: Verifying the Exact Address Family

On Windows, these commands are read-only or send small probes to authorized endpoints:

~~~powershell
# IPv4/IPv6 interfaces and addresses
Get-NetIPConfiguration
Get-NetIPInterface -AddressFamily IPv6 |
    Select-Object InterfaceAlias, NlMtu, ConnectionState

# IPv6 routing/neighbors
Get-NetRoute -AddressFamily IPv6 |
    Select-Object DestinationPrefix, NextHop, InterfaceAlias, RouteMetric
Get-NetNeighbor -AddressFamily IPv6 |
    Select-Object IPAddress, LinkLayerAddress, State, InterfaceAlias

# IPv6 DNS
Resolve-DnsName -Name api.internal.example.test -Type AAAA

# Hostname TCP test: record remote address/route picked by Windows
Test-NetConnection -ComputerName api.internal.example.test -Port 443 -InformationLevel Detailed

# IPv6 Echo test; -l sets Echo data bytes
ping -6 -n 3 -l 1232 2001:db8:100::20

# IPv6 traceroute; does not replace TCP/443 tracing
tracert -6 2001:db8:100::20

# Windows cURL if present; test HTTP/TLS with verification on
curl.exe -6 -v https://api.internal.example.test/health
~~~

Windows `ping -6 -l` **is not "IPv4 DF"** because the IPv6 header has no equivalent DF flag; "Request timed out" also does not pinpoint a PMTU bottleneck immediately. Windows `curl.exe` builds may use different TLS backends; record `curl.exe -V` and logs if certificate validation differs from Linux.

If suspecting the host firewall, inspect `Get-NetFirewallProfile`, `Get-NetFirewallRule -PolicyStore ActiveStore`, and corresponding filter rules to determine effective policy; never assume Windows local IPv4 rules apply to IPv6 or cloud/edge firewalls. For Windows pcaps, tool choice depends on OS version; use Wireshark or `pktmon` per procedure and permissions, recording interface/time window and protecting captured data.

## 14. Dual-Stack Fault-Layer Isolation Matrix

| IPv4 | IPv6 | Additional Signal | Priority Investigation Direction |
| --- | --- | --- | --- |
| PASS | No AAAA | `curl -6` cannot pick an address | IPv6 DNS/endpoint design; no evidence of firewall drop |
| PASS | No global IPv6/default route | `ip -6 addr/route` missing entries | RA/RS, host config, IPv6 policy, or upstream route |
| PASS | No next-hop neighbor | `ip -6 neigh` INCOMPLETE/FAILED, NS with no NA | Link/VLAN/router ND/ACL; do not alter TCP/443 yet |
| PASS | TCP/443 times out at SYN | SYN blocked by firewall or SYN-ACK lost on return | IPv6 NEW/reply rules, routes, ACLs, security zones |
| PASS | TCP established, large data times out | PTB Type 2 generated yet never reaches source | PMTUD/ICMPv6 policy, overlay MTU, return path |
| PASS | TCP/TLS PASS yet HTTP 503/504 | Upstream backend/route differs on IPv6 | L7 proxy/backend, data-phase loss; do not assume PTB |
| PASS | TLS cert hostname mismatch | IPv6 edge cert differs from IPv4 or wrong SNI | TLS termination/SAN/chain/CA; do not change MTU |
| FAIL | PASS | IPv4 route/NAT/ACL issue | Troubleshoot IPv4 separately; do not disable healthy IPv6 |
| Both FAIL | Same window/same app | Shared DNS, shared proxy, server/resources | Do not blame ICMPv6 alone when IPv4 fails too |
| Both PASS lightly | IPv6 fails only under heavy payloads | Retransmissions/ICMPv6 PTB/PMTU differences | Collect packet sizes, flows, both directions, load baseline |

**There is no row "IPv4 PASS → IPv6 firewall definitely broken."** Both branches can also differ in endpoints, DNS, routing, neighbors, address policy, TLS termination, certificates, and upstream backends; trace how far packets actually travel.

## 15. Six Real-World Diagnostic Scenarios

### Scenario A — Valid AAAA, Host Lacks an IPv6 Default Route

**Symptom:** `dig AAAA` returns the API's IPv6 address; client has `fe80::`, `curl -4` passes, and `curl -6` reports network unreachable. No IPv6 TCP SYN leaves the client.

**Evidence:** `ip -6 route` lacks the needed default route; link captures show no RAs accepted by the host; default router/neighbor is unestablished.

**Provisional conclusion:** Issue likely resides in **RA/default route and host/network configuration**, before PMTUD or TCP/443 firewalls. **Test:** Check whether the real router sends RAs, local RA Guard/host acceptance, static routes, and network namespace; never enable unsolicited RA broadcasts or alter production default routes hastily.

### Scenario B — IPv6 TCP/443 Handshakes, TLS Certificate Flight Stalls

**Symptom:** IPv4 HTTPS works normally; IPv6 TCP connects cleanly, small requests occasionally succeed, yet TLS handshakes or large responses time out.

**Evidence:** 1500-byte IPv6 data packets hit a router with next-hop MTU 1450; router emits ICMPv6 PTB Type 2 MTU=1450, which the firewall receives yet fails to forward back to the client. TCP retransmits oversized packets.

**Provisional conclusion:** Strong match for **IPv6 PMTUD blocked on the ICMPv6 path**, distinct from TLS SAN/issuer faults. **Test:** Correlate quoted tuples, routes/sources, firewall counters, and client captures; verify post-fix that the sender shrinks packet sizes and TLS verification passes.

### Scenario C — Only IPv6 Neighbor Resolution Fails on One VLAN

**Symptom:** Host has global IPv6 and route pointing to `fe80::1`, yet `ip -6 neigh` periodically shows `FAILED` for the default router; IPv4 gateway ping still works.

**Evidence:** Type 135 NS leaves the host yet Type 136 NA never returns, or switch/ACLs filter ND under the wrong scope. No IPv6 packets reach the router.

**Provisional conclusion:** **On-link ND/L2** issue. **Test:** Capture at host/switch/router, inspect VLAN, ND inspection/port ACLs/neighbors, hop limit, and ND sources; do not try fixing by opening TCP/443 on the edge.

### Scenario D — IPv6 ICMPv6 PTB Valid Yet Masked by Outer IPv4 Tunnel

**Symptom:** Inner IPv6 over VPN stalls on large packets; internal IP routes/ACLs look clean.

**Evidence:** Outer IPv4 tunnel packets exceed underlay MTU; outer routers send **ICMPv4 Type 3 Code 4** to the tunnel ingress. The tunnel endpoint fails to update inner PMTU or signal the inner source properly.

**Provisional conclusion:** Bottleneck is in **outer path/tunnel adaptation**, not necessarily WAN routers filtering ICMPv6. **Test:** Capture inner/outer traffic and ICMPv4 at tunnel ingress; inspect tunnel overhead, outer DF/PMTU, and inner IPv6 PTB/MTU policy.

### Scenario E — IPv6 Firewall Permits TCP Yet Blocks ICMPv6 Errors

**Symptom:** Cloud/security policy allows IPv6 TCP/443; SYN/SYN-ACK succeed, yet large responses hang. A "deny all ICMPv6" rule was added around the onset of the outage.

**Evidence:** ICMPv6 PTB Type 2 arrives on the ingress interface yet hits the deny counter before reaching the endpoint; oversized data packets keep retransmitting. IPv4's ICMPv4 Type 3 Code 4 rule is permitted, keeping IPv4 healthy.

**Conclusion:** Strong evidence of **missing ICMPv6 PTB policy**, not a missing TCP/443 rule. **Action:** Propose permitting valid PTB in the right direction/scope while keeping ND/RA protections; validate both large payloads and negative tests post-change.

### Scenario F — Happy Eyeballs Masks IPv6 Degradation

**Symptom:** Browsers call the API fast with zero errors, yet an IPv6-only service experiences slowness/timeouts; aggregate observability reports healthy TCP connects.

**Evidence:** Dual-stack browsers/clients fall back to IPv4; `curl -4` passes and `curl -6` fails. IPv6 errors cluster around one AAAA node/region.

**Provisional conclusion:** IPv4 success is **masking an IPv6 branch fault**. **Test:** Pin each family/IP node with matching hostname/SNI, collect `remote_ip`, connect/TLS/HTTP timings, and pcaps, then isolate IPv6 DNS/route/firewall/PTB per exact symptoms.

## 16. Paper Lab: Interpreting Multi-Source Logs

Suppose a lab has:

~~~text
Client IPv4:       10.20.1.15
Client IPv6:       2001:db8:10::15
API IPv4 (A):      198.51.100.20
API IPv6 (AAAA):   2001:db8:100::20
TCP destination:   443
Firewall F:        Stateful IPv4/IPv6 policy plus separate ICMP rules
Tunnel inner IPv6 PMTU: 1450 B

Collected (synchronized UTC timestamps in lab):
09:00:00 curl -4: TCP OK, TLS verified, HTTP 200
09:00:05 curl -6: TCP SYN/SYN-ACK/ACK completed
09:00:06 client sends IPv6 TCP packet total length=1500
09:00:07 tunnel router emits ICMPv6 Type 2 Code 0, MTU 1450
09:00:07 F ingress: receives PTB, quoted flow client:52346 → API:443
09:00:07 F deny counter icmpv6 type 2: increments by 1
09:00:07 F egress to client: no PTB seen
09:00:08 client retransmits large TCP data packet
09:00:15 curl -6: timeout
~~~

### Questions and Answers

**Question 1.** Does `curl -4` HTTP 200 prove the IPv6 firewall allows TCP/443?

*Answer:* No. IPv4 and IPv6 have distinct routes/addresses/policies. However, in the lab logs, IPv6 SYN/SYN-ACK/ACK completed, so **the TCP/443 handshake for that flow** did traverse F in this test.

**Question 2.** What does an IPv6 total length of 1500 vs. inner PMTU 1450 indicate?

*Answer:* The packet exceeds expected PMTU by **50 bytes**. This gives a clear reason for the router to emit Packet Too Big; confirm measurements reflect the right inner/outer layer and are not skewed by offload.

**Question 3.** Which ICMPv6 message is directly involved?

*Answer:* **Packet Too Big, Type 2 Code 0**, distinct from IPv4 ICMP Destination Unreachable Type 3 Code 4.

**Question 4.** Which signals locate the offending policy?

*Answer:* PTB arriving at **F ingress**, deny counter for ICMPv6 Type 2 **incrementing**, and no PTB observed at **F egress** in the same flow/time window. Confirm exact counter/rule match and capture fidelity before finalizing root cause.

**Question 5.** Would increasing TCP MSS fix the issue?

*Answer:* No. Raising MSS makes packets even larger. If MSS clamping is used in the appropriate direction, values must account for PMTU and headers/overhead, yet the priority is inspecting and restoring **PMTUD and proper tunnel MTU**. MSS also does not apply to QUIC/UDP.

**Question 6.** At IPv6 PMTU 1450, what is the maximum TCP data assuming a 40-byte IPv6 header and 20-byte TCP header with no options?

*Answer:* `1450−40−20 = 1390 bytes`. With extension headers or TCP options, per-packet data shrinks accordingly.

**Question 7.** If probing with ICMPv6 Echo data `1402`, how long is the total IPv6 packet without extension headers?

*Answer:* `40 + 8 + 1402 = 1450 bytes`.

**Question 8.** An IPv6 client lacks a default route, yet `ping -6 fe80::1%eth0` succeeds. Will HTTPS to a global IPv6 address work?

*Answer:* Unlikely; the link-local router is reachable while off-subnet IPv6 routing is absent. Check RA/default route, next hop, and upstream policy.

**Question 9.** `nft list ruleset` shows `table inet` with rule `ip saddr 10.0.0.0/8 tcp dport 443 accept`. Does that guarantee IPv6 TCP/443 is permitted?

*Answer:* No. That rule matches an **IPv4 source address** expression; inspect matching IPv6 rules and chain/hook/priority/policy. `table inet` does not make every rule inside apply to both families.

**Question 10.** Why can't we just allow `ct state established,related` and block all ND/RA?

*Answer:* ND/RA are on-link control messages required for neighbor/router discovery and route configuration; they are not covered by reply-flow classification of established TCP sessions.

**Question 11.** An outer tunnel uses IPv4 and WAN routers emit ICMPv4 Frag Needed. Why might the IPv6 client still fail to adjust PMTU?

*Answer:* ICMPv4 is sent to the **outer tunnel endpoint**; the endpoint must handle outer PMTU and notify/adjust for the inner IPv6 sender via appropriate mechanisms. Without that step, the IPv6 client keeps emitting oversized inner packets.

**Question 12.** `ping -6 -s 1452` times out while large TCP downloads work fine. Is the PMTUD firewall definitely broken?

*Answer:* Insufficient evidence. Echo may be filtered/rate-limited or take a different path; compare actual TCP packet lengths, PTB, retransmissions, and rule counters.

## 17. Reusable Diagnostic Workflow

~~~mermaid
flowchart TD
    A["Dual-stack app is slow or times out"] --> B["Force IPv4 & IPv6 tests; record remote IP, URL/SNI, source"]
    B --> C{"At which stage does IPv6 fail?"}
    C -->|"No AAAA/source/route"| D["DNS AAAA, IPv6 addresses, RA/default route"]
    C -->|"Cannot reach next hop"| E["ND NS/NA, neighbor cache, VLAN/link ACL"]
    C -->|"TCP SYN / reply fails"| F["IPv6 ACL, state, bidirectional routing, server listener"]
    C -->|"TCP OK, large data fails"| G["IP packet length, PMTU, ICMPv6 PTB, tunnel"]
    C -->|"Specific TLS/HTTP error"| H["Cert/SNI/trust, proxy/backend, packet loss"]
    D --> I["Collect captures/logs on right interface and window"]
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J{"Where was last packet seen and first lost?"}
    J -->|"Matching fault/counter found"| K["Propose narrow policy fix with rollback"]
    J -->|"Uncertain"| L["Test both directions / real client / other IPs; keep competing hypotheses"]
    K --> M["Acceptance test IPv4 + IPv6 + disallowed flows"]
    L --> M
~~~

### 10-Step Checklist

1. **Pin down flow and time:** source host/pod, namespace, v4/v6 source IPs, hostname, A/AAAA, remote IP, port, SNI, proxy/VPN, UTC timestamp, and request ID.
2. **Test both families separately:** `curl -4` and `curl -6` with matching endpoint/timeout; save exit code, connect/TLS/HTTP phase, and remote IP.
3. **Inspect IPv6 source/routing:** `ip -6 addr`, `ip -6 route get`, prefix/RA, default router, policy routes, return route.
4. **Inspect on-link neighbors:** `ip -6 neigh`, NS/NA on exact VLAN/interface, RA/RS, and ND security policy.
5. **Audit ACLs per family:** IPv4 `ip` vs. IPv6 `ip6` vs. `inet`, rule ordering, zones/hooks, host input vs. forward, stateful/return ACLs.
6. **Separate ICMPv6 types/codes:** Echo 128/129, PTB 2/0, errors 1/3/4, ND 133–137, and MLD by role; never lump under generic "ICMPv6 allow."
7. **Measure size at the right layer:** IPv6 packet length, physical/tunnel MTU, outer/inner overhead, bidirectional TCP MSS, or UDP datagram length.
8. **Isolate ICMP PTB:** Did the router emit PTB? Did it hit firewall ingress? Did it reach the source? Did the source shrink packets? Does the quoted packet match the flow?
9. **Keep competing hypotheses alive:** ECMP, NAT64/DNS64, proxy, socket/TCP retransmissions, TLS cert, HTTP/backend, rate limits/offload/bad capture.
10. **Edit only with evidence:** approved fix, narrow scope, rollback; re-verify IPv4 and IPv6, small/large packets in both directions, TCP/TLS/HTTP, and UDP/QUIC if used.

## 18. Safe Policy Fixes and Post-Remediation Testing

| Proven Hypothesis | Action to Consider | Mandatory Verification |
| --- | --- | --- |
| Missing or wrong-zone IPv6 TCP/443 rule | Add/fix IPv6 NEW/reply rule for exact prefixes/interface with least privilege | TCP handshake completes, negative tests pass, not opened to entire Internet |
| ICMPv6 PTB dropped | Permit valid PTB back to exact source/flow; verify stateful `RELATED` or platform-specific rule | PTB received, sender updates PMTU, large transfers work |
| On-link NS/NA blocked | Fix ND/ACL/RA Guard per design and trusted sources | Neighbor `REACHABLE`, IPv6 routes/traffic work, anti-spoofing preserved |
| RAs not received | Check router RA emission, host policy, and exact link scope | Default route/MTU/prefix learned properly; rogue RAs stay blocked |
| Wrong inner tunnel MTU | Adjust tunnel/underlay MTU or encapsulation within capacity | No PMTUD black hole, IPv6 min MTU satisfied, bidirectional TCP/UDP pass |
| Asymmetric routing or divergent stateful firewalls | Adjust routing or platform-supported state sync | Replies stay within session domain and failover still works |
| Only one AAAA node failing | Fix that exact IPv6 node/LB/route/policy | Test every node with matching hostname/SNI; do not disable IPv6 service-wide |
| Standalone TLS/HTTP fault | Fix cert/CA/SNI/upstream per logs | TLS verify on, business HTTP passes; skip unneeded network rule changes |

**Do not perform without authorization:** disabling IPv6 in production, flushing firewalls/conntrack, allowing all ICMPv6 unconditionally, changing interface MTUs en masse, disabling TLS validation, or spoofing RA/NA to test. If generating test traffic, bound rate, target, payload, and duration per organizational policy.

### Acceptance Testing Must Include Positive and Negative Tests

- **Positive:** authorized clients succeed on IPv4/IPv6 TCP/443, TLS verification passes, HTTP responses match; large IPv6 packets no longer blackhole; UDP/QUIC tested separately if used.
- **Negative:** unauthorized traffic stays blocked by firewall; spoofed RA/NA or out-of-scope ICMPv6 remains rejected per network security policy.
- **Under load and over time:** one passing `curl -6` is not enough; compare matching workloads, packet sizes, IPv4/IPv6, nodes/regions, and synchronized clocks; monitor ICMPv6 drop counters, TCP retransmissions, QUIC loss, and app telemetry over an appropriate operational window.

## 19. IPv6/PMTUD Investigation Report Template

~~~text
Incident ID / UTC timestamps / timezone and clock offset:
Symptom: DNS / no route / TCP timeout / TLS / HTTP / QUIC:
Source host/pod/namespace and actual IPv4/IPv6 addresses:
Hostname and A/AAAA records; chosen remote IPv4/IPv6:
Port/protocol, SNI, proxy, VPN, NAT64/DNS64 (if any):
IPv4 route / IPv6 route, next hop, VRF, forward/return paths:
IPv6 address scope, Router Advertisement/default route/prefix:
Neighbor cache and on-link NS/NA: where seen and where lost:
IPv4, IPv6, inet rules, interface, direction, zone, state:
Observed ICMPv6 types/codes, before/after rule counters:
ICMPv4 Type 3 Code 4 if outer tunnel is IPv4:
Interface/tunnel MTU; inner/outer encapsulation overhead:
Actual IPv6 packet length, bidirectional TCP MSS, UDP size:
ICMPv6 PTB Type 2: advertised MTU, source router, quoted tuple:
PTB seen at router / FW ingress / FW egress / sender host?:
Packet retransmissions, sender PMTU adjustment, capture offload context:
curl -4/-6 results: exit, remote IP, TLS verify, HTTP code:
Real app outcome, request ID, server/backend logs:
Competing hypotheses / supporting and refuting evidence:
Approved remediation, blast radius/rollback:
Post-change positive & negative tests, bidirectional IPv4/IPv6:
Conclusion, confidence level, monitoring, and sign-off owner:
~~~

### Example Bounded Conclusion

> **Symptom:** At Site A, IPv4 HTTPS to the API works, while IPv6 completes TCP/443 and then times out on large payloads. AAAA records and the IPv6 default route exist; default-router neighbor state is normal.
>
> **Evidence:** Tunnel ingress observes 1500-byte IPv6 packets on a path with 1450 inner PMTU. The router emits ICMPv6 PTB Type 2 Code 0 advertising MTU 1450 with quoted flow matching TCP/443; firewall ingress sees the PTB, the ICMPv6 deny counter increments, and client-side captures show no PTB. The client continues retransmitting large data. Passing `curl -4` tests are not treated as substitute evidence for IPv6.
>
> **Provisional conclusion:** Data strongly aligns with **IPv6 PMTUD blocked by return-path ICMPv6 policy on the measured firewall**. Confirm capture/time window and exact rule ID before locking root cause for the flow.
>
> **Plan:** Propose adjusting policy so valid PTB reaches the source, reviewing tunnel/encapsulation MTU and stateful return paths, while keeping unnecessary ICMPv6 types/sources restricted. After approval, verify large IPv6 transfers, TLS/HTTP/QUIC if applicable, plus negative tests and recurrence monitoring.

## 20. Key Takeaways

**ICMPv6 is not just ping.** For dual-stack, check **IPv4 and IPv6 separately**, especially IPv6's essential functions: **NS/NA for neighbors, RS/RA for routers/prefixes, and Packet Too Big Type 2 Code 0 for PMTUD**. IPv4 ICMP Fragmentation Needed and IPv4 TCP/443 policies **do not substitute** for ICMPv6/IPv6 rules. IPv6 routers **do not fragment packets**; whenever PMTU is smaller than packets in flight, ICMPv6 PTB must return to the sender or proper packetization/probing must be in place.

Core workflow: **lock down real source/endpoint → run family-pinned `curl -4/-6` and save remote IP → inspect IPv6 address/RA/neighbor/route → read per-family policies → capture ICMPv6 and data on both sides of firewalls/tunnels → compare packet sizes/PMTU and PTB quoted tuples → rule out offload, asymmetric routing, TLS/HTTP, and other fault sources → edit only on evidence, then verify both permitted and blocked traffic**.
