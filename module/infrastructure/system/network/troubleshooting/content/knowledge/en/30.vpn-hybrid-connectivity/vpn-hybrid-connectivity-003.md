# Identifying Overlapping Subnets Between Home, Corporate, and Cloud Networks

An engineer working from home connects to the VPN successfully: the client displays `Connected`, the IKE/IPsec or SSL VPN session is active, and the application at `10.40.10.20` is reachable. Yet the engineer cannot open a cloud admin service at `192.168.1.50`; on packet capture, the machine sends ARP asking “who has `192.168.1.50`?” on home Wi-Fi. At the same time, a colleague on cellular data accesses that service normally. This may not be a TLS, firewall, or cloud instance fault: **the home network and the destination network both use `192.168.1.0/24`**, causing the operating system to treat the target IP as a host **on the home LAN**, never sending packets into the VPN.

This lesson belongs to the **VPN and Hybrid Connectivity** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is developing systematic thinking to define symptoms, compare source/destination, and use route tables, DNS, VPN status, packet captures, gateway logs, and cloud route tables to **prove whether subnet overlap exists**. From there, select an appropriate design remediation rather than guessing route changes, disabling firewalls, clearing IPsec Security Associations, or altering IP ranges blindly.

> **Conventions:** Private IPs/CIDRs `192.168.1.0/24`, `10.40.0.0/16`, `10.40.20.0/24`, and `172.20.5.0/24` are examples. `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` are documentation-only ranges, not real public IPs to test against. Observational commands in this lesson apply **only to authorized devices, VPN profiles, cloud accounts, tenants, routers, and subnets**. For production, changing routes, NAT, BGP advertisements, VPN split-tunnel policies, or firewalls impacts many users; perform only with owner/approval and rollback.

## 1. Learning Objectives

After this lesson, you can:

1. Compute and compare two **IPv4/IPv6 CIDR** blocks, distinguishing exact duplicates, partial overlap, containment, disjointness, and **duplicate host addresses**.
2. Explain why a destination inside a home Wi-Fi “on-link” subnet triggers **local ARP/Neighbor Discovery** even when the VPN is up.
3. Read **longest-prefix match**, route metrics, interface metrics, policy routing/VRF, route tables, and VPN-pushed routes without confusing an existing route with a selected path.
4. Separate **DNS resolution**, **route selection**, **IPsec traffic selectors**, **Security Associations**, **BGP route advertisements**, **tunnel data plane**, and **TCP/TLS/HTTP** into independent checks.
5. Compare **remote-access VPN**, **site-to-site IPsec**, **route-based VPN**, **policy-based VPN**, SD-WAN/hybrid, and cloud peering/transit in overlap cases.
6. Collect read-only evidence across **Windows, Linux, macOS, VPN gateways, and cloud routing/firewalls** to confirm which interface packets leave.
7. Distinguish overlap from wrong DNS, unpushed split-tunnel routes, missing routes, wrong NAT, ACL/SG, tunnel down, MTU/MSS, and asymmetric return paths.
8. Read mechanisms for avoiding or handling overlap: **renumbering, address planning, deterministic source/destination NAT, proxy/bastion, private service access, network segmentation, and planned IPv6 adoption**.
9. Articulate evidence-backed root cause, risks of temporary “fixes”, and post-change verification for both **permitted and denied paths**.

## 2. Three-Address-Domain Model: Home, Enterprise, Cloud

### 2.1. Illustrative Topology

```text
 Home laptop
 Home Wi-Fi LAN: 192.168.1.0/24
 Laptop IP: 192.168.1.23/24
 Home gateway: 192.168.1.1
        |
        | Internet -> VPN encrypted transport
        v
   Corporate VPN gateway
   Corp network: 10.40.0.0/16
   App: 10.40.10.20
        |
   Site-to-site VPN / cloud transit
        v
 Cloud VPC/VNet:
   App subnet: 192.168.1.0/24
   Admin service: 192.168.1.50
```

`192.168.1.50` exists in **two separate network domains**: a potential host on the home LAN (present or not) and a service in the cloud. If the two domains lack distinct addresses/names or separate translation mechanisms, the host sees only the same destination IP; **an IP does not carry a label saying “at home” or “in the cloud”**.

### 2.2. Must Identify Routing Domains

| Domain | Illustrative prefix | Gateway/router | Purpose |
|---|---|---|---|
| Home LAN | `192.168.1.0/24` | `192.168.1.1` | Local Wi-Fi, printer, home devices |
| Enterprise | `10.40.0.0/16` | VPN hub/company routers | Internal apps and systems |
| Cloud app subnet | `192.168.1.0/24` | Cloud VPC/VNet router | Cloud-side workloads |
| VPN tunnel interface | IP/route managed by client/gateway | Tun/TAP/VTI/utun | Carries traffic to corporate network |
| Internet WAN | Public IP/ISP/CGNAT | Home router / ISP | Carries *outer* VPN packets, does not route private cloud subnets |

**Sharing an address range** does not mean both places share Layer 2. Two `192.168.1.0/24` subnets at home and in the cloud can be **two independent broadcast domains**; the problem arises when routing/addressing attempts to connect those domains without sufficient disambiguation.

## 3. CIDR Fundamentals: Identifying Overlap by Exact Comparison

### 3.1. Prefix/Mask and Address Sets

CIDR `A.B.C.D/n` represents fixed leading bits and an address set. For IPv4, mask `/24` corresponds to `255.255.255.0` (256 addresses), `/16` corresponds to `255.255.0.0` (65,536 addresses). The first address is the network address and the last is broadcast under standard IPv4 subnetting; **clouds typically reserve additional addresses**, so do not infer usable host counts solely from $2^{32-n}-2$ on every platform.

```text
192.168.1.0/24:
  Network:    192.168.1.0
  Mask:       255.255.255.0
  Range:      192.168.1.0 .. 192.168.1.255

192.168.0.0/16:
  Network:    192.168.0.0
  Mask:       255.255.0.0
  Range:      192.168.0.0 .. 192.168.255.255

10.40.20.0/24:
  Range:      10.40.20.0 .. 10.40.20.255
```

Two IPv4 prefixes **overlap when the intersection of their address sets is non-empty**. A general test: normalize each network address to its prefix, then check whether one network is contained within the other. For valid CIDR blocks, two networks intersect iff one is contained in the other.

### 3.2. Overlap Classification Table

| Network A | Network B | Relationship | Consequence if connectivity is needed |
|---|---|---|---|
| `192.168.1.0/24` | `192.168.1.0/24` | **Exact overlap** | Cannot distinguish destinations by IP alone in the same route table |
| `192.168.0.0/16` | `192.168.1.0/24` | **B contained in A** | `/24` route may beat `/16` for B, yet can “hijack” real local hosts |
| `10.40.0.0/16` | `10.40.20.0/24` | **B contained in A** | Must clarify whether `10.40.20.0/24` belongs to enterprise or cloud |
| `192.168.1.0/24` | `192.168.2.0/24` | **No overlap** | Still need valid routes/firewalls; non-overlap does not mean reachable |
| `10.40.0.0/16` | `10.41.0.0/16` | **No overlap** | Can be connected via VPN/transit if other conditions hold |
| `172.16.0.0/12` | `172.20.5.0/24` | **B contained in A** | Private range `172.16.0.0–172.31.255.255` is wider than many assume |

**IPv4 private address ranges (RFC 1918):** `10.0.0.0/8`, `172.16.0.0/12`, and `192.168.0.0/16`. Not all of `172.0.0.0/8` is private. `100.64.0.0/10` is Shared Address Space (RFC 6598) commonly seen in CGNAT/overlays, **not RFC 1918**, yet it can still collide with tunnel pools. `169.254.0.0/16` is link-local and not used as a normally routable enterprise subnet.

### 3.3. IPv6 Examples

Some organizations use **IPv6 ULAs** inside `fc00::/7` (in practice local prefixes typically start with `fd..` and are generated according to plan). Two sites **can still overlap** if they reuse the same ULA prefix; IPv6 does not automatically eliminate overlapping ranges. `2001:db8::/32` is for documentation only. With IPv6, client A/AAAA choice, IPv6 routes, Neighbor Discovery, VPN support, and firewalls must be analyzed separately; a passing IPv4 test does not prove IPv6 works over VPN.

### 3.4. “Two Hosts Sharing an IP” vs. “Two Networks Intersecting”

- **Network overlap**: a destination address can have two valid locations because two prefixes intersect.
- **Duplicate host IP**: two interfaces on the **same L2/broadcast domain** use the same IPv4 or IPv6 (ARP/ND/DAD conflict). Two independent sites sharing a host IP **do not cause ARP conflicts across the Internet** unless L2 is bridged; the issue lies in route/translation selection when connecting them.
- **NAT alias**: intentionally assigning a **non-overlapping** address on the user side to represent a remote server; requires consistent mapping, return path, and appropriate DNS.

## 4. Why Overlapping Addresses Keep Packets Out of the VPN

### 4.1. Home Wi-Fi Connected Route

Suppose the laptop gets `192.168.1.23/24` from DHCP. The OS automatically has routes like:

```text
Destination        Next hop/Interface
192.168.1.0/24     directly connected, Wi-Fi
0.0.0.0/0          192.168.1.1, Wi-Fi
10.40.0.0/16       VPN tunnel (pushed route)
```

If DNS for `admin.cloud.internal` returns `192.168.1.50`, the OS chooses the `192.168.1.0/24` route, treats the destination as **on-link**, and sends ARP on Wi-Fi (IPv4) or Neighbor Discovery on L2 (IPv6). The VPN being Connected does not put every packet into the tunnel.

### 4.2. Where to Look at Packets to Prove It

```text
Laptop app:
  connect 192.168.1.50:443
         |
Routing lookup:
  matching 192.168.1.0/24 via Wi-Fi
         |
ARP who-has 192.168.1.50 on home LAN
         |
If no home host at .50: ARP unanswered -> TCP never reaches cloud

Other app:
  connect 10.40.10.20:443
         |
Routing lookup:
  matching 10.40.0.0/16 via VPN
         |
Encrypted tunnel egress -> corporate route
```

If **the home LAN actually has a device at `192.168.1.50`**, the client may connect to that wrong host. This is a security risk, not just a timeout: sending credentials, HTTP Host/SNI, or sensitive data to the wrong local target. Tests must use safe endpoints, never real credentials to “see where it goes”.

### 4.3. Why a `0.0.0.0/0` Route via VPN May Still Not Save It

In a **full tunnel**, the VPN may install default route `0.0.0.0/0` to the tunnel or two routes `0.0.0.0/1` and `128.0.0.0/1`. The on-link route `192.168.1.0/24` is **more specific** than the default route, so it usually still wins for `192.168.1.50`, unless the VPN adds a more specific route, intervenes with policy routing, or endpoint security enforces another traffic steering mechanism. Do not conclude “full tunnel sends every IP into the tunnel” without checking actual routes.

## 5. Longest-Prefix Match, Metric, Source, and Policy Routing

### 5.1. Prefix Length Is Usually Evaluated Before Metric

A host has routes:

```text
192.168.0.0/16   via VPN
192.168.1.0/24   on-link Wi-Fi
0.0.0.0/0        via home router
```

For destination `192.168.1.50`, the `/24` route (Wi-Fi) is **more specific** than `/16` (VPN), even when the `/16` route has a lower metric. When multiple routes of **the same prefix length** match, metric/priority, source, policy table, and OS/network manager logic break ties; do not assert that metric is the whole algorithm.

### 5.2. Two Equal-Prefix Routes Still Do Not Solve Two Hosts with the Same IP

If the VPN adds `192.168.1.0/24 via tun0` and Wi-Fi already has `192.168.1.0/24 on-link`, one route may win by metric/policy. Yet choosing one sends **all traffic to `/24` toward one side**. If both a home printer `192.168.1.50` and a cloud server `192.168.1.50` exist, a single route table cannot make both concurrently reachable by destination prefix alone. You need **distinct addresses, NAT, an application-level proxy, VRF/namespaces with explicit policy**, or renumbering.

### 5.3. `/32` Host Route: A Test That Can Cause Interference

A `192.168.1.50/32 via VPN` route is more specific than `/24` and can force **one destination IP** through the tunnel if supported and permitted. However, it **steals that IP** from the home LAN and cannot make two different hosts at `.50` reachable together. It can break printers, create routing loops, break return paths, or bypass security configurations. **Do not run production route-add commands** to “confirm” without owner/rollback; prefer `route get`, `ip route get`, and passive observation captures.

### 5.4. Factors Beyond the Default Routing Table

- **Policy-based routing:** Linux `ip rule` and multiple route tables, fwmark, source-based rules; the VPN client or endpoint security may select another table.
- **VRF/network namespaces:** individual apps/containers have their own route tables; a host laptop test does not represent containers/VMs inside it.
- **Interface binding:** an app/proxy may bind a source address/interface or use socket options changing the lookup.
- **VPN TUN/TAP, WFP/filter driver, per-app VPN:** packets may be steered by policy outside standard route tables; verify the tool/implementation.
- **Local/on-link routes and neighbor cache:** an on-link lookup result must be corroborated with actual ARP/ND; proxy ARP or L2 bridging can change behavior.
- **Cloud route priority:** do not force AWS, Azure, and Google Cloud path selection rules into one OS metric rule; local routes, propagated routes, longest prefix, and cloud-specific precedence all require effective evaluation.

## 6. Windows: Verifying Wi-Fi, VPN Routes, and Source Interface

When the VPN shows Connected yet one range fails, determine **which interface Windows intends to send packets out of**. The commands below are read-only except `Test-NetConnection`, which opens a test connection and must be authorized for the target.

```powershell
Get-Date -Format o
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv4 |
  Select-Object InterfaceAlias, IPAddress, PrefixLength
Get-NetIPInterface -AddressFamily IPv4 |
  Sort-Object InterfaceMetric
Get-NetRoute -AddressFamily IPv4 |
  Format-Table DestinationPrefix, InterfaceAlias, NextHop, RouteMetric
Find-NetRoute -RemoteIPAddress 192.168.1.50
route print -4
Resolve-DnsName admin.cloud.internal
Test-NetConnection -ComputerName 192.168.1.50 -Port 443 -InformationLevel Detailed
```

`Find-NetRoute` requires the NetTCPIP module/supported OS version; if missing, read `route print -4` and compare prefixes. Example output:

```text
Wi-Fi adapter: 192.168.1.23/24, gateway 192.168.1.1
VPN adapter:  100.90.10.22
Remote 192.168.1.50 -> on-link route 192.168.1.0/24, Wi-Fi
Remote 10.40.10.20  -> 10.40.0.0/16, VPN
```

`Get-NetNeighbor -AddressFamily IPv4` helps inspect ARP/neighbor state. Seeing an ARP request for `192.168.1.50` on Wi-Fi while the VPN interface carries no target packets is strong evidence isolating an **on-link local route due to overlap**. Still, some VPNs use WFP/per-app filters not fully reflected in route tables; verify with captures/VPN client logs before asserting. Do not change interface metrics, delete routes, disable Wi-Fi, or disable endpoint security to “test”.

## 7. Linux: Route Lookup, Policy Tables, and Neighbor Discovery

```bash
date -Is
ip -brief address
ip -4 route show table main
ip -4 route show table all
ip -4 rule show

# Ask the kernel the path to both destinations from the same host
ip -4 route get 192.168.1.50
ip -4 route get 10.40.10.20

# DNS and neighbors, if the distro uses systemd-resolved
resolvectl status
resolvectl query admin.cloud.internal
ip -4 neigh show
```

Example route result:

```text
192.168.1.50 dev wlp2s0 src 192.168.1.23 uid 1000
10.40.10.20 dev tun0 src 100.90.10.22 uid 1000
```

This shows the overlapping cloud target exits via Wi-Fi while the corporate target enters the tunnel. Do not assume the VPN interface is named `tun0`: it could be `wg0`, VTI, an XFRM device, `tap0`, or another route-based IPsec interface.

If the app runs inside a container/VRF, uses a different source IP, or involves `ip rule`, fwmark, network namespaces, or policy routing, `ip route get` from the host shell **does not represent the app**. When authorized, the owner inspects routes inside the corresponding namespace, real source address, and policy table. ARP `INCOMPLETE`/`FAILED` toward Wi-Fi after an authorized connection attempt signals the destination is being searched **on-link**, not that the cloud server is down.

## 8. macOS: Scoped Routes and Network Extension VPN

```bash
ifconfig
netstat -rn -f inet
route -n get 192.168.1.50
route -n get 10.40.10.20
scutil --dns
dscacheutil -q host -a name admin.cloud.internal
networksetup -listallhardwareports
```

`route -n get` may print `interface: en0` (Wi-Fi) or `utun*` (VPN). Per-app VPN/Network Extension and scoped routing can send different processes over different paths; do not examine a single global route and conclude all apps match. Record command context, VPN profile, and DNS resolver. On all three OSes, ICMP ping/traceroute failure does not ensure TCP/HTTPS is blocked: ICMP may be blocked separately by policy.

## 9. Split DNS: Correctly Resolved Names Still Do Not Guarantee the Right Network

| DNS result | Route to IP | First issue |
|---|---|---|
| `NXDOMAIN`/timeout | Not yet tried | DNS suffix/resolver/policy |
| Returns **real cloud** `192.168.1.50` | Wi-Fi on-link `192.168.1.0/24` | **CIDR overlap/routing ambiguity** |
| Returns public IP from outside-VPN resolver | WAN instead of private route | Split-horizon DNS/resolver view |
| Returns NAT-designed alias `172.20.200.50` | VPN → alias → cloud `192.168.1.50` | Must verify NAT/return path |
| Both A and AAAA exist, `curl -6` picks AAAA | VPN supports IPv4 only | IP family/IPv6 route/ACL |

```bash
# Run on an authorized source, not only an admin workstation
getent ahostsv4 admin.cloud.internal
getent ahostsv6 admin.cloud.internal
resolvectl query admin.cloud.internal
# If dig is available, inspect the answer rather than measuring reachability:
dig +short admin.cloud.internal A
dig +short admin.cloud.internal AAAA
```

When toggling VPN on/off, the corporate resolver and public DNS may return **two different addresses** for the same name. Record the actual DNS server IP that answered, search domain, TTL, and timestamp; caches may hold old IPs after routes change. **Do not switch DNS to another resolver to bypass split DNS**, as doing so can move traffic from a private endpoint to a public one or leak internal names.

If DNS returns the right cloud IP yet that cloud IP overlaps Wi-Fi, the bug **does not necessarily lie in DNS**. A separate NAT-alias DNS name helps identify the target unambiguously; preserve TLS hostname/SNI/Host and verify certificates if the app uses HTTPS.

## 10. Split Tunnel, Full Tunnel, and Local LAN Exceptions

**Split tunnel:** VPN pushes only designated prefixes (e.g., `10.40.0.0/16`), while `0.0.0.0/0` and `192.168.1.0/24` go to Wi-Fi. If cloud `192.168.1.0/24` overlaps the LAN, two issues can coexist: VPN does not push the destination route **and** the connected local route creates ambiguity.

**Full tunnel:** VPN routes most traffic through the VPN (default route or `0.0.0.0/1` + `128.0.0.0/1`), yet connected `192.168.1.0/24` is more specific than default and can still win. The VPN also needs a route exception to the public VPN gateway to avoid outer-packet loops. Per-app/Zero Trust VPNs may enforce only certain apps, not the whole OS.

Some clients offer an **Allow local LAN access** toggle. Disabling it can block the home LAN yet **does not create a non-overlapping address** for the cloud server; it can turn “hitting the wrong local host” into “dropped”. Re-enabling LAN access may violate corporate security policy. Before touching config, understand the threat model, client implementation, and intended path.

**Tunnel Connected does not prove the data path:** status usually indicates only the control channel/IKE/SSL session; pushed routes, IPsec selectors/SAs for the target subnet, BGP advertisements, firewalls, NAT mappings, or return routes may still be missing. Use a **working destination** from the same source/time as a control rather than restarting tunnels and erasing evidence.

## 11. Remote-Access VPN and Site-to-Site VPN: Different Starting Points

### 11.1. Remote-Access: Laptop Must Put Inner Packets Into the Tunnel

```text
Laptop: 192.168.1.23/24 (home Wi-Fi)
       |
       | Outer encrypted session via ISP/router
       v
Corporate VPN concentrator
       |
       | Inner packet: VPN client pool -> cloud/private destination
       v
Enterprise routing / hybrid gateway -> cloud subnet
```

If `route get` picks Wi-Fi for `192.168.1.50` and capture shows ARP on Wi-Fi, the cloud never receives the packet regardless of VPN Connected. Do not edit cloud SGs before proving packets entered the tunnel.

If packets truly entered the VPN, shift to checking the concentrator: **route to cloud, VPN client pool source, NAT/translation if any, firewall, and return path**. `10.40.10.20` working in enterprise proves only one destination; it does not prove all cloud prefixes have paths.

### 11.2. Site-to-Site: Same Subnet at Both Sites

```text
Site A: 10.40.20.0/24          Site B cloud: 10.40.20.0/24
  host 10.40.20.50                host 10.40.20.50
        |                               |
    router A ======= IPsec ======= router B
```

IKE/IPsec between gateways can come Up because **public peer IPs** differ, yet inner destination `10.40.20.50` remains ambiguous. Two hosts sharing an IP in independent L2 domains do not collide via ARP automatically; the problem happens in **inter-domain routing**. Pure destination-IP routing cannot send packets to both sites having the same IP without extra namespaces, NAT/proxies, or renumbering.

## 12. IKE/Child SA, Selectors, and Data Plane

| Component | What it proves | Not yet proven |
|---|---|---|
| IKE SA established | Control-plane peers negotiated/authenticated | Inner packets reach the right cloud subnet |
| Child SA installed | An IPsec SA exists for negotiated selectors | Specific traffic matches selectors |
| Encrypt/decrypt counters rise | Measured packets traversed the SA | End-to-end Application/TCP/TLS works |
| Route-based VTI/XFRM interface | Tunnel routing endpoint exists | Kernel/cloud chooses it for the overlapping target |
| Policy-based crypto ACL/selectors | Which inner prefixes enter IPsec | Whether actual post-NAT source/destination matches |
| BGP session established | Route exchange can operate | Remote prefix was selected/installed as forwarding route |

IKE typically uses UDP/500 and NAT-T UDP/4500 in corresponding environments; ESP carries encrypted inner traffic (IP protocol 50 or encapsulated over UDP/4500). Outer packets to the VPN public peer **do not share a 5-tuple with inner TCP/443**; capturing encrypted tunnel traffic does not prove the private destination is right.

**Policy-based IPsec:** local/remote traffic selectors must include the desired flow; NAT and selector lookup order depends on vendor. **Route-based IPsec:** selectors may be broad, yet packets still need the right route/VRF/BGP. If the laptop chooses on-link Wi-Fi, Child SA counters may remain flat even while the SA is Up.

```text
IKE SA: ESTABLISHED
Child SA: INSTALLED
Crypto counter for intended flow: no increase
Effective route to 192.168.1.50: on-link Wi-Fi
Cloud server: 192.168.1.50
=> Must fix routing/overlap first, do not reset SA.
```

Collect read-only evidence: peer state, selectors (prefixes only, **never keys**), encrypt/decrypt counters, tunnel interface, route lookup, NAT mapping metadata, and timestamps. Do not clear SAs, rotate PSKs, or turn on full secret debugging in production to “test”.

## 13. BGP and Route Advertisements: Knowing a Route ≠ Using a Route

A BGP peer `ESTABLISHED` can receive a prefix that forwarding never uses due to import filters, policy, route preference, VRF, local routes, or blackholes. Six questions to answer:

1. Is the remote prefix **advertised**, and with the right CIDR?
2. Does the peer **receive** the prefix in its BGP table?
3. Is the route **selected as best/active** and imported into the proper RIB?
4. Is the route installed into the **FIB/effective route** of the source/attachment/subnet?
5. Is the real source IP accepted by the return route in the reverse direction?
6. Are packets steered away by NAT, cloud firewall, selectors, or transit hub policies?

For example, enterprise `10.40.0.0/16` and cloud `10.40.20.0/24`: advertising `/24` can beat `/16` by longest prefix yet also **blackhole/steal traffic meant for real enterprise hosts in `10.40.20.0/24`**. BGP “learning `/24`” does not solve both sites needing the same IP range.

```text
Enterprise ---- IPsec/BGP ---- Hybrid hub / Transit ---- Cloud VPC/VNet
                         route table X     route table Y
                  learn route 10.40.20.0/24
                         !=
                all attachments can use it
```

Hubs/transits often have **associations, propagations, import/export, and route filters** per attachment. The VPN gateway may know the prefix while the app subnet uses a different route table, or the cloud destination has a more specific local route. **Do not advertise `/32` host routes, shift BGP local preference, or delete local routes** to test; doing so can cause subnet-wide outages.

## 14. Cloud Specifics: AWS, Azure, Google Cloud

| Platform | Places to check | Common traps |
|---|---|---|
| AWS VPC / Transit Gateway / Site-to-Site VPN | VPC subnet route table, TGW route table association/propagation, VPN BGP, local/blackhole routes, SG/NACL | VPC peering has restrictions on overlapping CIDRs; a TGW learned route is not automatically a VPC effective route |
| Azure VNet / VPN Gateway / Virtual WAN | Effective routes on VM/NIC, VNet/peering address spaces, BGP, UDR/NVA, Azure Firewall | Standard VNet peering requires non-overlapping address spaces; Gateway learned routes differ from VM effective routes |
| Google Cloud VPC / Cloud Router / HA VPN | Cloud Router advertised/learned routes, VPC effective routes, peering address restrictions, hierarchical firewall, Cloud NAT | BGP Established does not prove local subnet collision is resolved |

**Do not apply one OS metric rule to route priorities across the three clouds.** Each provider has its own route precedence, local/propagated route behavior, and product-specific limits. VPC peering between overlapping ranges is generally restricted/unsupported; cloud VPN connections can still be built, yet **forwarding to overlapping address space** requires dedicated renumbering/translation/segmentation design.

### 14.1. The Cloud Return Path Must Also Be Unambiguous

A packet from enterprise VPN source `100.90.10.22` to cloud alias `172.20.200.50` may be NATed to real target `192.168.1.50`. The cloud backend will reply to **whichever source it observes**, not what the investigator assumes. Return routing/conntrack/firewall must carry responses back to the right client through the gateway; if routing loops back into the local VPC because of source overlap, the one-way request can look valid while the TCP handshake times out.

### 14.2. Security Plane Separate from Route Plane

Missing routes or selecting on-link differs from a **deny at SG/NSG/NACL/firewall**. When packets never reach the boundary, editing policy at the boundary fixes nothing. When packets reach the right boundary and logs show a matched deny, routing may be fine while access policy is intentionally/unintentionally blocking. Read logs and configs on the exact resource at the exact time; do not open `0.0.0.0/0` or `::/0` by guesswork.

## 15. Choosing Overlap Remediations: No Single Route Solves Everything

| Option | When to use | Pros | Trade-offs / risks |
|---|---|---|---|
| **Renumber subnet** | Control over home/corp/cloud addressing, long-term connectivity needed | Restores unique prefixes, simple routing | DHCP, static IPs, ACLs, DNS, certs, clients, downtime |
| **IPAM & new range planning** | Multi-site/partner/cloud organizations | Prevents new overlaps, reduces NAT and future conflicts | Requires governance, reservation, change control |
| **Destination NAT (DNAT) alias** | Cloud/partner cannot change real IP | Client uses a **non-overlapping** destination | Must translate return flow, DNS alias, harder troubleshooting |
| **Source NAT (SNAT)** | Source addresses overlap or remote lacks return route | Peer sees source in non-overlapping prefix | Reduces original client visibility, needs translation logs |
| **Bidirectional NAT / twice NAT** | Both source and destination overlap or neither side can renumber | Disambiguates both domains at both ends | Stateful map, asymmetry, port limits, policy visibility |
| **Application proxy / bastion** | Few services, full L3 reachability not needed | Exposes only permitted services, central TLS/auth | Does not support all protocols, adds hop/bottleneck |
| **Service publishing via private endpoint/gateway** | Supported by product/controller | Avoids connecting entire subnets | DNS, identity, backend routing, provider-specific limits |
| **VRF/namespace/segmented routing** | Need isolation across multiple duplicate-address networks | Separates independent routing domains | Still requires target disambiguation and domain crossing |
| **Planned IPv6** | Org and apps support dual-stack/IPv6 | Avoids reusing crowded RFC1918 space | Does not guarantee ULA non-overlap or VPN/LB IPv6 support |

### 15.1. Priority Order by Sustainability

For long-lived systems you control, **non-overlapping subnet planning** is usually simpler than operating translations forever. For a home network, changing DHCP subnet from `192.168.1.0/24` to a prefix **verified not to overlap any required route** can be a local fix, though users may not control the router (hotel/coworking/ISP gateway) or may have static devices, printers, smart-home gear, and VPN security policies. Do not tell people to reconfigure company/cafe routers.

For partners or clouds that cannot renumber, NAT alias/proxy is an acceptable design if **1:1 mappings, route and return-path ownership, auth/TLS, and log attribution** are clear. A `/32` route added by helpdesk for one user is only a limited workaround that shadows a LAN address and cannot handle two hosts sharing an IP.

## 16. NAT Alias: Turning an Ambiguous Address into a Routable Target

### 16.1. DNAT for Cloud Overlapping Wi-Fi Subnet

```text
Laptop Wi-Fi LAN:       192.168.1.0/24
Real cloud subnet:      192.168.1.0/24
Cloud server real IP:   192.168.1.50

Published alias via VPN: 172.20.200.50
DNS private for VPN:     admin-vpn.corp.internal -> 172.20.200.50

Client TCP:
  src=100.90.10.22:49152 dst=172.20.200.50:443
         |
   VPN -> corporate translation gateway
         |
DNAT destination:
  dst 172.20.200.50 -> 192.168.1.50
         |
   Cloud server sees packet addressed to real IP
         |
Reply:
  reverse translation -> client sees source=172.20.200.50
```

**Prerequisites:** alias `172.20.200.50` truly **does not overlap** Wi-Fi, VPN pools/corp routes/cloud prefixes in use. The VPN gateway must route the alias properly, translation/stateful firewalls must handle **both directions**, and the cloud must know how to reply to the real/translated source. Using VPN client pool `100.90.10.22` here is illustrative only; `100.64.0.0/10` is shared address space and can still collide with overlays/ISPs.

### 16.2. When SNAT Must Be Added

If the cloud has no route to `100.90.10.0/24` or the client source IP overlaps a cloud local route, the gateway can **SNAT client source** to an IP/alias in a domain the cloud knows how to return to, alongside destination DNAT. All translations must be logged at authorized points to correlate original 5-tuples with translated 5-tuples. Do not use SNAT to bypass identity controls: DB audits may see only the NAT gateway IP, breaking rate limits and IP-based authorization.

### 16.3. Twice NAT and Session Control

```text
Before:
  src=10.40.20.10   -> dst=10.40.20.50

Advertised aliases:
  src site A appears as 172.20.210.10
  dst site B appears as 172.20.220.50

Across translation boundary:
  172.20.210.10 -> 172.20.220.50

Actual backend after inbound translation:
  src=<mapped source as designed> -> dst=10.40.20.50
```

This diagram is **conceptual**, not literal CLI or packet flow for every device. NAT policies can match before/after routing/IPsec selectors depending on vendor; do not assume both ends translate in the exact order shown. For 1:1 subnet NAT, ensure non-overlapping mappings, state tracking for TCP/UDP/ICMP, no blackholes, and policies permitting only approved services.

### 16.4. Post-NAT Verification Matters More Than One TCP Connect

- Private DNS returns the right alias; TLS hostname/SNI/Host/certificate remain valid names, not forcing clients to call raw IPs when hostname is required.
- Packets from source route to the alias **via VPN**, without triggering ARP on Wi-Fi.
- Translation gateway sees original and translated tuples; packets reach the real backend IP.
- Backend replies return through the right gateway with valid reverse translation; TCP SYN/SYN-ACK/ACK complete.
- HTTP/SQL app login and identity/auth logs match design; source attribution/auditing is not unintentionally lost.
- Idle/long-lived sessions tolerate NAT timeouts; failover and multi-path do not lose conntrack.
- Unauthorized users or non-VPN sources **cannot** reach the alias/real backend against policy.

## 17. Address Planning: How to Prevent Repeated Overlap

### 17.1. Building a Per-Domain IPAM Inventory

A planning table should capture:

| Field | Example | Purpose |
|---|---|---|
| Site/owner | Branch A, partner B, Cloud Dev, Cloud Prod | Who owns subnet changes |
| Network CIDR | `10.40.0.0/16` or `192.168.1.0/24` | Run overlap checks |
| Route domain | VPC/VNet, VRF, SD-WAN segment, VPN pool | Know if two prefixes ever need to connect |
| Access mode | Remote VPN, site-to-site, peering, proxy only | Choose route boundaries |
| DNS zone | `corp.internal`, `cloud.internal` | Split DNS and alias policy |
| NAT alias range | `172.20.200.0/24` | Check overlap including aliases |
| Security zone | User LAN, Corp trusted, Partner restricted | Least privilege |
| Business criticality | Prod DB, dev sandbox | Prioritize renumbering and rollback |
| Change window | Yes/No | Manage DHCP, DNS TTL, ACLs, and app configs |

Overlap checks must include **all connected routes, VPN pools, cloud CIDRs, container/overlay networks, NAT aliases, and partner networks**, not just “company uses `10/8`, cloud uses `172/12`”. A prefix appearing free in IPAM may already be used by a VPN client virtual adapter or cloud service endpoint.

### 17.2. IPv6 Does Not Fix Routing Design by Itself

A fresh global or ULA IPv6 subnet can avoid reusing crowded RFC1918 space, yet still requires DNS AAAA, source address selection, IPv6 firewalls, VPN v6 routes, BGP, cloud IPv6 egress, and application listeners. Two sites generating the same ULA prefix or copying `fd00:1234:5678::/48` configs can still **overlap**. If the service is IPv4-only, IPv6 on the laptop does not automatically create a path to the v4 backend.

### 17.3. Avoid Workarounds That Subvert Security

Do not change a load balancer's private IP to public, assign a public IP to a DB, expose private services to the Internet, disable the VPN kill switch, or turn on split tunneling against policy just to work around overlap. These shortcuts can let **traffic bypass security controls** without owner approval. For sensitive apps, prefer gateways/proxies with authentication/TLS and network segmentation, with audit trails.

## 18. Packet Capture: Proving Packets Leave via Wi-Fi or VPN Tunnel

### 18.1. Observing Each Segment of the Same Flow

```text
Client app                     Laptop routing           Tunnel             Gateway/cloud
  connect 192.168.1.50:443
       |
       | route to Wi-Fi? -> ARP on home LAN
       |                    (cloud never sees SYN)
       |
       + route to VPN? --> inner packet -> encrypted outer packet
                                         |
                                  corporate VPN decrypt
                                         |
                                  transit/NAT -> cloud ingress
                                         |
                                  backend SYN-ACK -> reverse path
```

A single private address in cloud flow logs is insufficient to prove **which source laptop** sent that packet if multiple users/NAT share an IP pool. Attach **timestamps, pre/post-NAT tuples, tunnel session ID (if any), client ID per policy, and capture points**.

### 18.2. Authorized Linux Capture

```bash
# Only when authorized to capture on the exact host/interface.
# Illustrative Wi-Fi interface wlp2s0; verify actual name before use.
sudo tcpdump -ni wlp2s0 -tttt -c 80 \
  '(arp or (tcp and host 192.168.1.50 and port 443))'

# Illustrative VPN virtual interface tun0
sudo tcpdump -ni tun0 -tttt -c 80 \
  'tcp and host 192.168.1.50 and port 443'

# Read-only TCP sockets if needing to correlate connection attempts
ss -nto
```

**If Wi-Fi shows ARP for `192.168.1.50` while the VPN sees no inner TCP SYN**, evidence supports an on-link route selecting the wrong domain. However, missing packets on `tun0` are not conclusive if the VPN uses WFP, IPsec XFRM does not place inner flows on `tun0`, or the filter/interface is wrong; confirm implementation first.

### 18.3. Multi-Point Captures with IPsec

At a gateway, WAN capture typically shows **ESP or UDP/4500** to the VPN peer, hiding the inner TCP target due to encryption. To prove the inner route, inspect the tunnel/VTI interface or authorized dataplane counters/logs. Captures after SNAT have different source/dest tuples than before; consult translation logs rather than applying one BPF filter across every hop.

```text
Laptop Wi-Fi: ARP 192.168.1.50 -> no cloud packet
Laptop tunnel: TCP to 10.40.10.20 -> present
VPN gateway: encrypt counters for enterprise route -> rises
Cloud VPN SA to 192.168.1.0/24: no traffic seen

=> Insufficient grounds to blame cloud firewall; fix source path/overlap first.
```

Packet captures can expose endpoint IPs, TLS SNI, plaintext HTTP, and user metadata; keep within approved scope/frequency/retention. Offloading, duplicate captures on `any`, clock skew, and dropped capture frames can distort conclusions.

## 19. Distinguishing Overlap from Similar-Symptom Failures

| Symptom | Overlap hypothesis | Required control comparison |
|---|---|---|
| VPN Connected, only `192.168.1.x` fails | Home LAN is also `192.168.1.0/24` | Local prefix, route lookup, Wi-Fi ARP |
| VPN Connected, `10.41.20.x` fails, no overlapping subnet | Possibly missing pushed route | Effective route, VPN policy, gateway |
| `traceroute` stops early | Could be overlap or ICMP blocked | TCP packet captures / route lookups |
| Request reaches cloud ENI, response never returns | Return routing/source overlap, SG/NACL | Reverse route, firewall/NAT logs |
| SYN/SYN-ACK complete, TLS verification fails | Not a route fault at measured hop | SAN/SNI/trust chain, proxy |
| TCP connect OK, large response stalls | Possible MTU/PMTUD/MSS issue | Fragmentation needed/Packet Too Big, TCP retrans |
| Only IPv6 app fails | IPv6 route/ACL/VPN family | AAAA response and IPv6 FIB |
| Laptop IP matches cloud server IP | IP overlap causing on-link/duplicate semantics | Separate L2 vs. routing domain |
| Only VPN user A fails, user B OK | Different home CIDRs or per-user routes | Compare both sources, local LAN prefix, VPN policy |
| Cloud-to-corp request seen, corp-to-cloud reply wrong | Return path/bilateral overlap | Bidirectional FIB, NAT translation |

**Core focus:** overlap is a relationship between **address sets and routing paths used**. If there is no overlap and packets enter the right tunnel yet get denied by a firewall, that is a policy fault with different evidence. Do not reconfigure a home network simply because all VPN failures look identical in the UI.

### 19.1. MTU Black Hole Is Not Subnet Overlap

IPsec/overlays add overhead; small packets can pass through the tunnel while large packets drop if Path MTU Discovery fails or MSS is wrong. When **TCP handshake and small responses are OK yet large data transfers stall**, prioritize MTU/MSS/ICMP fragmentation-needed or IPv6 Packet Too Big on that flow. Overlap typically shows up immediately in **wrong interface/destination IP route selection**, not only by payload size. Do not lower production MTU without measuring; it affects the SLO of all traffic.

### 19.2. Asymmetric Return Path Is Not Always Caused by Overlap

One direction may use VPN A while replies return over another VPN B/NAT gateway, causing stateful firewalls to lose connection state. This can happen **even when prefixes do not overlap at all**. Compare forward/reverse routes, routing convergence/ECMP, and NAT state. If the source IP falls inside the cloud's local CIDR, overlap increases the likelihood of the return picking the wrong route; still, prove the FIB decision on that side.

## 20. Step-by-Step Controlled Investigation Workflow

1. **Lock down one flow:** source user/device/site, hostname, resolved destination IP, port/protocol, UTC time, VPN profile, and real app.
2. **Map topology:** home LAN, corporate prefixes, VPN pool, cloud VPC/VNet CIDRs, transit, NAT aliases, route domains, and security zones.
3. **Compare CIDR prefixes:** mark intersections among local on-link, pushed VPN routes, corp routes, cloud CIDRs, and NAT aliases.
4. **Read routing at source:** longest prefix, selected interface/next hop, source address, policy tables/per-app VPN; do not guess from VPN UI.
5. **Check DNS:** resolver/view, A/AAAA, private endpoint, split DNS, TTL, and actual destination IP at failure time.
6. **Test a working control path:** same user, same VPN, test non-overlapping enterprise destination `10.40.10.20`; compare with `192.168.1.50`.
7. **Gather interface evidence:** LAN ARP/ND, inner SYN in tunnel or route/no-route, with capture permissions and right filter.
8. **If packets enter VPN:** check client policies, concentrator routes, selectors/Child SA/counters, gateway NAT; do not reset the tunnel when only one prefix fails.
9. **If crossing hybrid gateway:** check effective corp/hub/cloud routes, BGP advertised/learned/installed, filters, VRFs/attachments, NAT mappings.
10. **Check return path:** what source does backend see, is there a route to source/alias, do SG/NSG/NACL/firewalls allow both directions?
11. **Move to TCP/TLS/HTTP:** if TCP handshake completes, check listener, TLS SNI/SAN, HTTP Host/status, app logs; stop blaming overlap if evidence diverges.
12. **State confidence level:** separate symptom, data-plane observation, effective policy, and unproven inference.
13. **Propose owner-led change:** renumber, NAT alias, proxy, route policy after security/impact review; include baseline and rollback.
14. **Verify post-change:** home LAN still works, corp/cloud paths are right, unauthorized clients stay denied, DNS/TLS/HTTP and return path work; test users on another home subnet too.

### 20.1. Multi-Point Evidence Table

| Point | Question | Proving signal |
|---|---|---|
| Client DNS | Which IP is called? | Resolver answer at exact time/source |
| Client routing | Goes to Wi-Fi or VPN? | Effective route + interface |
| Client capture | Local ARP or inner SYN? | Wi-Fi/tunnel PCAP at exact point |
| VPN concentrator | Receives/decrypts target traffic? | Session/SA counters/flow log |
| Corp/transit router | Where is prefix routed? | RIB/FIB, policy/VRF, interface counters |
| NAT boundary | What are original/translated tuples? | Translation map/log timestamp |
| Cloud subnet | Does packet reach right server? | Flow log + capture (where coverage suffices) |
| Server | Does SYN-ACK return to right source? | Reverse FIB/capture/firewall |
| App/TLS/HTTP | Does endpoint actually serve? | Listener, cert, request ID/logs |

### 20.2. Negative Testing to Avoid Opening the Wrong Path

Do not verify only that “the cloud server is now reachable” after a change. Also test: home LAN/printers that worked before are not “pulled into the VPN”, other corporate subnets still route cleanly, unauthorized sources cannot reach the alias/NAT map, and no DNS leak or TLS hostname mismatch was introduced. A `/32` host route making cloud work while breaking a same-IP home LAN printer is **a trade-off that must be documented**, not a universal fix.

## 21. Decision Flowchart When VPN Is Up Yet Cloud Network Is Unreachable

```mermaid
flowchart TD
    A["VPN connected yet app to target fails"] --> B["Lock source, DNS IP, target port, UTC, and VPN mode"]
    B --> C["List LAN/VPN pool/corp/cloud/NAT prefixes"]
    C --> D{"Destination CIDR overlaps local/other domain?"}
    D -->|"No"| E["Check pushed routes, selectors, BGP, firewall, return path"]
    D -->|"Yes"| F["Read effective source route / longest prefix"]
    F --> G{"Next hop picks Wi-Fi/local?"}
    G -->|"Yes"| H["Capture local ARP/ND, verify cloud SYN does not enter VPN"]
    G -->|"No"| I["Capture inner SYN/tunnel counters and VPN gateway policy"]
    H --> J["Ambiguous address: evaluate renumber, NAT alias, or proxy"]
    I --> K{"Gateway/hub/cloud picks right translated prefix?"}
    K -->|"No"| L["Check VRF/BGP/route tables/NAT selectors both directions"]
    K -->|"Yes"| M["Check cloud ingress ACL, reply route, and NAT state"]
    E --> M
    M --> N{"TCP completed handshake?"}
    N -->|"No"| O["SYN/SYN-ACK/RST, return path, firewall, MTU if applicable"]
    N -->|"Yes"| P["TLS SNI/SAN and HTTP/app logs"]
    J --> Q["Record observation + uncertainty + owner/change"]
    L --> Q
    O --> Q
    P --> Q
    Q --> R["Verify LAN + VPN + cloud + denied sources"]
```

**Taking the overlap branch** does not automatically mean the current bug is caused by overlap: a working NAT alias or VRF design may already handle it. Only when effective routing and packet paths enter the wrong domain or return routing is ambiguous do you have evidence to assign overlap as the cause. Conversely, **no overlap** can still suffer missing routes, selectors, SG, or application faults.

## 22. Case Study A — Home Wi-Fi and Cloud Overlap on `192.168.1.0/24`

**Simulated context:** Home: `192.168.1.0/24`; laptop `192.168.1.23`; cloud admin `192.168.1.50`; VPN Connected. Someone else on hotspot `192.168.43.0/24` accesses the same cloud app fine.

```text
Source laptop:
  192.168.1.23/24 on Wi-Fi
  10.40.0.0/16 route via VPN
  192.168.1.0/24 route on-link Wi-Fi

DNS:
  admin.cloud.internal -> 192.168.1.50

Selected route:
  192.168.1.50 dev Wi-Fi, src 192.168.1.23

Packet:
  ARP who-has 192.168.1.50 on Wi-Fi
  no matching inner SYN at VPN gateway

Hotspot source:
  local network 192.168.43.0/24
  policy VPN has route to cloud via expected path
  HTTP 200 after TLS verification
```

**Conclusion for measured flow:** the cloud destination overlaps the connected Wi-Fi subnet; the host picks the local route so packets never enter the VPN. **Do not** blame cloud firewalls or expired certs. The hotspot serves as a subnet control, though you must confirm equivalent VPN policy and DNS view for the hotspot user.

**Remediation:** owner evaluates renumbering the home LAN subnet to a non-overlapping range (if user-managed and safe), or providing a cloud **NAT alias/private app proxy** via VPN. Do not advise changing route metrics or exposing a cloud public IP as a quick fix.

**Post-verification:** cloud app has valid identity, no local ARP for the cloud alias, home LAN and printers keep working, unauthorized sources remain blocked.

## 23. Case Study B — Home LAN Device Shares Cloud IP, Connecting to Wrong Target

**Simulated context:** Cloud DB admin UI is `192.168.1.50:443`, while a home router/printer/NAS actually owns `192.168.1.50` and also listens on TCP/443.

```text
Client URL: https://admin.cloud.internal
DNS answer: 192.168.1.50 (cloud real IP)
Route: 192.168.1.0/24 on-link Wi-Fi
ARP: 192.168.1.50 -> MAC address of home NAS
TCP to :443: established with home NAS
TLS: cert hostname mismatch / unexpected response
```

**Risk:** this is not just a timeout; the client may send requests to an **unintended device**. Proper TLS hostname verification warns the user, yet a user clicking through cert warnings might inadvertently submit credentials to the wrong local service. Never instruct users to bypass verification “so the page opens”.

**Diagnosis:** correlate DNS result, route, local ARP MAC/device, TLS peer identity, and VPN tunnel capture. Conclude overlap **reached the wrong local host**. Remediate with non-overlapping alias/proxy/renumbering per owner, maintaining HTTPS/TLS validation and authentication.

## 24. Case Study C — Full Tunnel, Yet Cloud Destination Still Caught by Connected `/24`

**Context:** VPN client enables full tunnel with `0.0.0.0/1` and `128.0.0.0/1` via tunnel. Home Wi-Fi still has `192.168.1.0/24 on-link`; cloud target is `192.168.1.50`.

| Route | Interface | Prefix length |
|---|---|---:|
| `0.0.0.0/1` | VPN | 1 |
| `128.0.0.0/1` | VPN | 1 |
| `192.168.1.0/24` | Wi-Fi | 24 |

**Result:** on-link `/24` is more specific than `/1` and usually gets chosen. If the VPN client applies WFP/per-app policy or injects `/32` at runtime, verify with captures; do not assert all full-tunnel behavior is identical.

**What not to do:** disable Wi-Fi/adapter, make unapproved metric edits, or add production `/32` routes. Even if `/32` forces VPN routing, the same-IP LAN host is **shadowed**; that does not solve concurrent access to two targets with the same IP.

## 25. Case Study D — Corporate `10.40.0.0/16` Encompasses Cloud `10.40.20.0/24`

**Context:** Enterprise uses `10.40.0.0/16`, inside which Site A has a real VLAN `10.40.20.0/24`. A cloud VPC also uses `10.40.20.0/24`. Transit BGP receives advertisement `10.40.20.0/24` from cloud; the `/24` routes start beating the `/16` aggregate.

```text
Before:
  route 10.40.20.0/24 -> enterprise VLAN
  route 10.40.0.0/16  -> enterprise core

After a bad change:
  route 10.40.20.0/24 -> cloud VPN/tunnel
  enterprise hosts 10.40.20.x disappear from some sources
```

**Mechanism:** `/24` is more specific than `/16`, yet the cloud route “winning” for one target renders enterprise hosts with the same IP **unreachable**. This is an overlap design and prefix advertisement fault, not a “broken BGP protocol”. Needed data includes **before/after RIB/FIB, prefix advertised/import filters, per-VRF routes, impacted VLANs, and packet paths**.

**Remediation:** do not try to fix by increasing `/16` metric; owner must evaluate renumbering/NAT/VRF/service proxy and inspect impact across the entire route domain. Verify both the enterprise VLAN and the cloud app, not only one cloud host.

## 26. Case Study E — Cloud Return Path Selects Local CIDR Instead of VPN

**Context:** Enterprise Site A and cloud both use `10.40.20.0/24`. A gateway uses policy NAT/pinned routing to deliver **requests** to cloud `10.40.20.50`, yet the application source IP remains `10.40.20.10`. The cloud server sees the request and sends its reply to `10.40.20.10`.

```text
Request arrives in cloud:
  src=10.40.20.10:52000  dst=10.40.20.50:443
  TCP SYN visible on backend NIC

Cloud reverse route:
  destination 10.40.20.10 matches local cloud subnet 10.40.20.0/24
  reply delivered/ARP locally, NOT back through VPN

Client:
  SYN retransmissions, connect timeout
```

**Conclusion:** one-way requests reaching the backend **do not** mean the return path is valid. The cloud treats the original source as on its local subnet; analyze **SNAT/bidirectional translation/alias source** or renumbering to provide a non-overlapping source. Adding a cloud inbound firewall allow alone will not deliver SYN-ACK to the real source.

**Post-verification:** cloud return FIB picks the path to the translated source, NAT gateway reverse mapping holds state, client receives SYN-ACK, HTTPS app works; local cloud workloads do not have their routes hijacked.

## 27. Case Study F — VPN Tunnel Up, Selector Excludes Cloud Subnet

**Simulated context:** Two sites have disjoint ranges: enterprise `10.40.0.0/16` and cloud `172.20.5.0/24`. VPN IKE SA is Up yet cloud TCP times out. An engineer concludes “overlap because the company used `172.x` in the past”.

```text
Local subnet:  10.40.0.0/16
Remote subnet: 172.20.5.0/24 (no overlap)
Effective route at site gateway:
  172.20.5.0/24 -> policy-based IPsec
Negotiated Child SA selector:
  local 10.40.0.0/16, remote 172.20.1.0/24 only
Packets for 172.20.5.0/24:
  no matching Child SA; no encrypt counter increase
```

**Conclusion:** no evidence of CIDR overlap; the cause is **out-of-scope policy-based traffic selectors** or an unnegotiated SA. Compare selectors on both ends, NAT order, routing, and Child SA counters. Owner fixes the valid narrow selector config without rotating PSKs, changing cloud addresses, or blindly advertising `172.16.0.0/12`. Verify encrypted traffic for `/24` and TCP/TLS service, while unauthorized prefixes are not sent into the VPN.

## 28. Case Study G — VPN Pool and ISP Overlay Both Use Shared Address Space

**Context:** A remote-access client is assigned tunnel IP `100.90.10.22`, while the local ISP/CGNAT/overlay also uses routes inside `100.64.0.0/10`. The VPN helpdesk assumes `100.64.x` is RFC1918 private and always safe.

**Fact:** `100.64.0.0/10` is **Shared Address Space**, not one of the three RFC1918 blocks; it appears in CGNAT, overlay networks, vendor-managed virtual networks, and some VPN clients. You cannot arbitrarily choose `100.90.0.0/16` for a tunnel pool without checking all client networks and overlay dependencies.

**Evidence:** client route table has overlapping prefix entries/competing routes by metric/policy, abnormal source IP selection; gateway logs show some clients have no inner packets despite Connected sessions. **Do not** judge by “addresses starting with 100”; perform exact CIDR intersection and correlate routes/captures.

**Post-verification:** new pool/aliases are IPAM-approved, disjoint from LAN/ISP overlays/corp/cloud, have return routes, and preserve accurate source identity/audit logs.

## 29. Case Study H — Split DNS Returns Public IP Instead of Private Cloud Alias

**Context:** The cloud service is deployed with NAT alias `172.20.200.50` for VPN use. Internal DNS `admin-vpn.corp.internal` should return the alias; yet the laptop uses a public resolver and gets a public IP, going out another WAN path.

```text
Expected VPN DNS view:
  admin-vpn.corp.internal -> 172.20.200.50
  route 172.20.200.50 via VPN -> DNAT cloud 192.168.1.50

Actual client:
  DNS resolver outside VPN
  answer: unexpected public/external IP or NXDOMAIN
  route: WAN via 192.168.1.1
```

**Conclusion:** this case may be **split DNS/resolver selection** rather than an overlapping route; do not call the NAT alias broken before the client even calls the alias. Check `resolvectl`/`scutil --dns`/`Resolve-DnsName`, actual resolver, per-source DNS response, NRPT/split-tunnel DNS policy, and cache. If using TLS/HTTPS, do not force a direct IP if it breaks hostname/SNI/cert.

**Action:** Owner fixes VPN DNS policy/conditional forwarding/records in the proper zone; retain non-overlapping alias and client auth. Verify both VPN-on and VPN-off behavior per policy without leaking internal zones to public DNS.

## 30. Case Study I — NAT Alias Works One Way, Reply Lost Due to Asymmetric Route

**Context:** Client laptop `100.90.10.22` calls `172.20.200.50:443`; gateway DNATs to `192.168.1.50:443` in the cloud. TCP SYN reaches the server, yet the server replies via the cloud default path bypassing the translation gateway.

| Measurement point | Observation |
|---|---|
| Laptop effective route | `172.20.200.50` via VPN |
| VPN concentrator | Receives client inner SYN |
| DNAT gateway | Alias → real destination mapping right |
| Cloud server | Receives SYN to `192.168.1.50:443` |
| Cloud route to client | Next hop differs from NAT gateway |
| NAT gateway reverse counter | Sees no SYN-ACK to reverse-translate |
| Laptop | Retransmits SYN and times out |

**Conclusion:** the alias solved the **ambiguous destination**, yet the **return path remains wrong**; do not remove the alias or open firewalls broadly. Fix return routing back through the gateway/NAT state, appropriate SNAT, or symmetric routing with the cloud/network owner. Only a post-change TCP handshake and bidirectional translation logs count as PASS.

## 31. Case Study J — No Overlap, Real Fault Is MTU/PMTUD Over IPsec

**Context:** Home `192.168.55.0/24`, cloud `10.70.20.0/24`, disjoint from enterprise/VPN pools. Accessing `10.70.20.50` via VPN works for TCP SYN, small TLS handshake, and HTTP GET `/health`, yet large file downloads stall.

```text
Client route:
  10.70.20.0/24 via VPN
Packet trace:
  TCP handshake OK
  Small HTTP request OK
  Large TLS records experience retransmission/blackhole
Path:
  IPsec/overlay adds overhead; MTU/MSS or PMTUD issue suspected
```

**Insufficient** to conclude exact MTU from size correlation alone; check ICMPv4 fragmentation-needed/IPv6 Packet Too Big, path MTU, DF/packet size, and tunnel MSS clamping **on the exact flow**. This is a counter-example lesson: do not label every VPN bug CIDR overlap.

Do not lower network-wide MTU or disable ICMP to test. Verify multiple payload sizes/TLS, MSS/PMTU, and previously working paths after an approved change.

## 32. Case Study K — BGP Advertises Overlapping `/24`, Breaking Internal Apps

**Context:** Cloud was deployed with `10.40.20.0/24` overlapping an existing enterprise VLAN. BGP from the cloud hub advertises `/24`, while enterprise core has aggregate `10.40.0.0/16`; after the change, some corporate hosts can no longer reach internal host `10.40.20.10`.

```text
Route before:
  10.40.20.0/24 -> enterprise local VLAN

Route after:
  10.40.20.0/24 -> cloud tunnel
  10.40.0.0/16  -> enterprise aggregate

Test:
  Enterprise host .10 unreachable from affected router
  Cloud host .10 receives unintended traffic or no valid reply
```

**Key point:** `/24` beating `/16` does not make it “right”. If the enterprise has connected `/24` on some routers, results can **differ by source router/VRF**, creating seemingly random failures. Read RIB/FIB per node, route import/export, prefix filters, and route propagation; not just `show bgp summary`.

Owner must review planning/renumbering/NAT/segmentation and roll back the bad advertisement via coordinated change. Verify both internal site and cloud paths, avoiding fixing cloud ping while leaving the enterprise VLAN broken.

## 33. Case Study L — Cloud VPN Reaches Backend, Final Error Is TLS Hostname

**Context:** Client `10.90.2.10` calls HTTPS cloud proxy `172.20.200.50:443` via VPN; alias does not overlap, logs show DNAT to backend, and TCP handshake completes. Yet when the user calls the URL by alias IP, the TLS certificate has DNS SAN `admin.cloud.internal`, so the client reports hostname mismatch.

```text
Route: client -> VPN alias 172.20.200.50, OK
DNAT: alias -> 192.168.1.50, OK
TCP: SYN, SYN-ACK, ACK observed both sides
TLS:
  Client URL = https://172.20.200.50/
  Server cert DNS SAN = admin.cloud.internal
  Verify error = hostname mismatch
```

**Conclusion:** overlap/NAT/routing already passed for that flow; the current issue is **TLS hostname validation**, and cert verification must not be disabled. Use the designed URL/FQDN (`admin.cloud.internal`) returning the alias in VPN DNS, preserving SNI/Host and valid certificates. If it still fails with the right name, inspect trust chain, proxy TLS termination, and DNS view; do not edit IPsec selectors or public cloud firewalls.

## 34. Thirty Common Wrong Conclusions

1. **“VPN Connected means all corporate and cloud subnets are reachable.”** Tunnel/control channel does not prove data-plane routes/selectors/return path.
2. **“Two subnets are different because they are in two organizations.”** `192.168.1.0/24` still overlaps 100% even without shared L2.
3. **“Two hosts with the same IP always cause ARP conflicts across a VPN.”** ARP conflicts require a shared broadcast/L2 domain; site-to-site overlap is usually routing/NAT ambiguity.
4. **“Full tunnel forces every IP into the VPN.”** Connected/local routes more specific than default can still win.
5. **“A lower metric beats every other route.”** Longest prefix and policy/VRF decide first in many contexts.
6. **“Adding a `/32` route completely solves two hosts with the same IP.”** It selects one target; it does not create two distinct addresses.
7. **“Cloud `/24` beating corp `/16` is good.”** It can steal an existing corporate `/24`.
8. **“If DNS returns the cloud IP, traffic definitely goes to cloud.”** The IP may match the connected home LAN.
9. **“Different DNS names always distinguish two overlapping IPs.”** Different DNS names with the same A record still present the same IP to routing.
10. **“Switching DNS to a public resolver is the fix.”** Can leak internal names or send traffic out to the Internet.
11. **“Disabling local LAN access creates the right route.”** Can simply block LAN without creating an alias for the cloud.
12. **“On Linux, `ip route show main` is all you need.”** Policy rules, VRF/netns/marks can change forwarding.
13. **“VPNs always use `tun0`.”** There are VTI/XFRM/WireGuard/utun/WFP/agent policies.
14. **“One shell route lookup proves all apps use the same route.”** Per-app VPN, binding, and container namespaces can differ.
15. **“Ping failing means IPsec failed.”** ICMP may be disallowed while TCP works.
16. **“IKE established proves the cloud subnet is reachable.”** Still need Child SA/selectors, routes, firewalls, return path.
17. **“Child SA installed is definitely encrypting the right flow.”** Counters and selector match may be zero.
18. **“UDP/4500 packets mean app TCP reached the cloud.”** Outer encrypted transport differs from inner flow.
19. **“BGP Established means peer prefixes are installed in the FIB.”** Routes may be filtered/suppressed or not selected.
20. **“Advertising cloud `/24` fixes overlap.”** Can break internal site routes.
21. **“VPC peering is a quick way to join two identical CIDRs.”** Peering providers restrict overlaps; it is not a routing workaround.
22. **“Cloud SG inbound allow is enough for TCP handshake.”** Return route/stateful firewall/NACL/NAT can block SYN-ACK.
23. **“Packet reaching the server proves the client gets the reply.”** Reverse path may pick a local overlap.
24. **“DNAT only needs to change the destination.”** Reply path/state/SNAT/aliases may be wrong.
25. **“NAT alias doesn't need DNS/TLS.”** Name, SNI, cert SAN, and app Host still must be valid.
26. **“SNAT is safe because it just hides the source.”** Can break auditing, client IP policies, and rate limiting.
27. **“`100.64/10` is RFC1918 and usable anywhere.”** Shared Address Space may be used by ISPs/overlays/VPNs.
28. **“With IPv6, overlap is impossible.”** Copied ULA prefixes and IPv6 VPN routes can still overlap.
29. **“TCP handshake works yet large transfers stall is overlap.”** Check MTU/MSS/PMTUD when behavior depends on size.
30. **“Change routes/firewalls first, collect logs later.”** Destroys baseline, breaks security, and risks wide outages.

**Right methodology:** record **address/IP family → prefix intersection → effective route → interface capture → VPN selector/counter → cloud/hub FIB → NAT translation/return path → TCP/TLS/app**. Each step rules out or supports one hypothesis family; never let one test stand as the conclusion for all sources/destinations.

## 35. Twenty-Five Practice Exercises with Answers

**Exercise 1.** Home LAN is `192.168.1.0/24`, cloud is `192.168.1.0/24`. Is there overlap, and what kind?

*Answer:* Exact overlap. Same set of 256 IPv4 addresses; destination-IP-only routing cannot distinguish the two sites without NAT/segmentation/renumbering.

**Exercise 2.** Home is `192.168.0.0/16`, cloud `192.168.55.0/24`. CIDR relationship?

*Answer:* Cloud `/24` lies inside home `/16`; the two networks overlap by **containment**. The `/24` route is more specific than `/16` yet can still hijack local home hosts inside `/24`.

**Exercise 3.** Home is `192.168.1.0/24`, cloud `192.168.2.0/24`. Is there overlap?

*Answer:* No. Disjoint sets; still must check VPN routes, return path, policy, and application before declaring reachable.

**Exercise 4.** Corp `10.40.0.0/16`, cloud `10.40.20.0/24`. Which prefix is more specific?

*Answer:* `/24`; under standard single-table selection, `/24` is the longest-prefix match for `10.40.20.x`. That does not make the `/24` route business-correct if corp also hosts devices in `/24`.

**Exercise 5.** Laptop Wi-Fi `192.168.1.23/24`, VPN pushes `0.0.0.0/1` and `128.0.0.0/1`. Where does destination `192.168.1.50` usually go?

*Answer:* Connected on-link `192.168.1.0/24` is normally more specific than `/1`, so it goes to Wi-Fi unless another policy route/host route applies. Verify effective route/capture.

**Exercise 6.** Windows shows VPN Connected yet `Find-NetRoute` to cloud IP selects Wi-Fi. What should the next step be?

*Answer:* Compare Wi-Fi CIDR and cloud CIDR, inspect ARP/packet capture from the exact source and DNS answer; do not edit cloud SGs immediately.

**Exercise 7.** Linux `ip -4 route get 192.168.1.50` returns `dev wlp2s0 src 192.168.1.23`. What narrow conclusion is valid?

*Answer:* Kernel lookup from that shell/source chooses Wi-Fi, consistent with local/overlap if the cloud uses that IP. Insufficient for separate per-app routing or VPN interception drivers.

**Exercise 8.** Machine has `ip rule` selecting another table by fwmark. Is `ip route show main` enough to conclude all traffic exits via Wi-Fi?

*Answer:* No. Inspect policy rules, tables, source address/mark, VRF/netns, and captures from the real app when authorized.

**Exercise 9.** DNS returns `192.168.1.50`, which is the right cloud IP, while routing chooses Wi-Fi. Is the suspected root cause DNS or routing?

*Answer:* Routing/address overlap; DNS is right regarding logical identity. Separate DNS resolution from delivery.

**Exercise 10.** VPN is configured as split tunnel and does not push a route for non-overlapping cloud subnet `10.70.20.0/24`. Can this be called CIDR overlap?

*Answer:* No evidence of overlap. It is likely a **missing route/policy**; check VPN profile, allowed prefixes, and gateway routing.

**Exercise 11.** IKE SA is Established yet Child SA counters do not rise when accessing cloud. Could overlap cause this?

*Answer:* Possibly, if client/gateway routing selects local before the tunnel; could also be selector mismatch/missing route. Check route lookup and selectors/counters for the same flow.

**Exercise 12.** Child SA is Installed yet remote traffic selector is only `172.20.1.0/24`; cloud destination is `172.20.5.0/24`. What to check?

*Answer:* IPsec selectors/crypto ACLs and routes; do not assume wrong cert/PSK. Owner checks and updates selectors per design with rollback.

**Exercise 13.** BGP neighbor is ESTABLISHED and route `10.40.20.0/24` is learned, yet not active in FIB. Can the service be considered reachable over it?

*Answer:* Not proven. Check import filters, best path, VRF, effective route/next hop, policy, and return path; a BGP session is only control-plane.

**Exercise 14.** Two hosts `10.40.20.50` exist, one in corp and one in cloud. Pushing a `/32` route to cloud lets you call both using the same IP?

*Answer:* No. A `/32` selects one target per table/policy, rendering the other host with the same IP unreachable via that route. You need unique aliases/NAT, VRF/app proxy, or IP renumbering.

**Exercise 15.** Home network `192.168.1.0/24` and cloud share a prefix; a real home device at `192.168.1.50` runs HTTPS. App calling cloud `.50` sees cert mismatch. How to handle?

*Answer:* Confirm route/ARP/MAC; this is likely a connection to the **wrong local host**. Do not skip certificate validation; use an approved non-overlapping alias/renumbering/proxy preserving proper hostname/SNI.

**Exercise 16.** Cloud alias `172.20.200.50` DNATs to `192.168.1.50`. Laptop client calls alias via VPN, server receives SYN yet replies do not return. Which area to inspect?

*Answer:* Return route/source overlap, SNAT if needed, NAT state/reverse mapping, asymmetric routing, and firewalls. Working ingress DNAT alone is not end-to-end.

**Exercise 17.** Client source lies in `10.40.20.0/24`, also a local subnet in the cloud; cloud receives the packet then ARPs for the source IP on its local subnet. Where is the issue?

*Answer:* **Source-prefix overlap breaking the return path.** Design a translated source/NAT alias or renumber and route cloud back to the translated source, rather than just adding inbound SG permits.

**Exercise 18.** Site A and Site B both use `10.40.0.0/16`, VPN IKE Up. Can simply adjusting BGP metrics solve it?

*Answer:* No guarantee. Identical destination IPs do not distinguish two sites; metrics only prefer one path, potentially breaking reachability to the other side's hosts. Needs IPAM/NAT/segmentation/proxy.

**Exercise 19.** Corp uses `172.16.0.0/12`, cloud `172.31.250.0/24`. Is there overlap?

*Answer:* Yes. `172.16.0.0/12` spans `172.16.0.0` to `172.31.255.255`, encompassing the cloud prefix.

**Exercise 20.** Tunnel pool `100.90.0.0/16` and ISP/overlay uses `100.64.0.0/10`. Is this an RFC1918 overlap?

*Answer:* It is an **overlap** because `100.90.0.0/16` sits inside Shared Address Space `100.64.0.0/10` (RFC6598), **not RFC1918**. Inspect actual routes/pools/overlays; do not change the pool without an owner.

**Exercise 21.** A VPN client completes TCP SYN/SYN-ACK/ACK to a cloud IP, yet large requests stall. Enough to claim subnet overlap?

*Answer:* No. Check MTU/MSS, PMTUD/ICMP Packet Too Big, TCP retransmissions, and app; routing already worked for small packets on that flow at that time.

**Exercise 22.** Client receives DNS AAAA and IPv6 fails over VPN, while IPv4 works via NAT alias. What to check first?

*Answer:* Determine intended IPv6 support, IPv6 routes, VPN family, ULA/global prefix/overlap, IPv6 firewall, and DNS view; do not take IPv4 success as proof IPv6 works.

**Exercise 23.** A VPC flow log shows ACCEPT at the source ENI, yet gateway routing selects a local subnet overlapping the remote destination. Is traffic reaching cloud proven?

*Answer:* Not yet. ACCEPT at one point is not full-path certification; check forwarding/effective route, gateway counters, cloud ingress, and return.

**Exercise 24.** VPN DNS returns a non-overlapping NAT alias, TCP connects OK, yet HTTPS cert SAN differs from URL hostname. Should you use `curl -k` to “pass” the test?

*Answer:* No. Use the designed FQDN, preserve SNI/Host, and ensure valid SAN/trust; disabling verification only hides TLS faults and creates security risk.

**Exercise 25.** Confirmed laptop Wi-Fi `/24` overlaps cloud `/24`. User proposes reconfiguring their home Wi-Fi gateway/DHCP mid-workday; what is the professional handling?

*Answer:* First save route/DNS/ARP evidence, verify router ownership/privileges, and assess impact on static IPs, IoT devices, printers, and VPN policy. Propose an IPAM-validated non-overlapping subnet or an IT-managed NAT alias/proxy with owner/rollback and post-checks on both cloud and LAN; do not change blindly to prove a guess.

### 35.1. Synthesis Exercise: Three Sources, Same Cloud Target

```text
Cloud service real IP: 192.168.1.50/24

Client A:
  Home LAN 192.168.1.0/24
  Route lookup -> Wi-Fi, ARP .50
  HTTP timeout

Client B:
  Home LAN 192.168.43.0/24
  VPN route -> 192.168.1.0/24 via tunnel
  TCP/TLS OK

Client C:
  Home LAN 192.168.1.0/24
  DNS VPN alias 172.20.200.50
  VPN route for alias -> NAT gateway -> real .50
  TCP/TLS OK
```

**Question:** From the facts above, what is the priority root cause for Client A, and why does Client C not necessarily need to change its home subnet?

*Answer:* A selected an **on-link local route due to CIDR overlap**, evidenced by route lookup/ARP rather than packets entering the VPN. C uses a **non-overlapping alias address** as its logical destination and DNATs to the real cloud IP, so laptop routing is unambiguous; return NAT, TLS hostname, and access policy must still be verified. B acts as a different-local-subnet control, though equivalent VPN profile and DNS view must still be confirmed.

### 35.2. Synthesis Exercise: Outbound Path Fixed, Return Still Broken

A site-to-site VPN uses Source NAT to `172.20.210.10` and Destination NAT alias `172.20.220.50` to connect two sites both on `10.40.20.0/24`. Tunnel counters rise; backend receives SYN yet client times out.

*Answer hint:* Read **tuples at each stage** pre-NAT/in-tunnel/post-NAT, backend route back to the **translated source**, stateful translation and gateway symmetry, firewalls, and SYN/SYN-ACK PCAPs. Do not advertise extra BGP prefixes before knowing where replies go. Post-verify not only TCP but TLS/app and other sources.

## 36. Evidence-Complete Overlapping Subnet Incident Report Template

The template below is **simulated** to illustrate reporting format; it is not real output from any home, corporate, or cloud network. Record **evidence, limitations, and owners**. Never copy sensitive internal details, VPN tokens, private keys, or real public IPs/identities into unauthorized channels.

| Field | Simulated example |
|---|---|
| Incident | `INC-VPN-OVERLAP-003` |
| Impact | One remote user cannot open cloud admin HTTPS; other enterprise apps remain OK |
| Timestamp | `2026-12-08T10:15:00+07:00` = `2026-12-08T03:15:00Z` |
| Source | User A laptop, home Wi-Fi |
| LAN IP/prefix/gateway | `192.168.1.23/24`, gateway `192.168.1.1` |
| VPN status | Connected; remote-access profile X; source tunnel pool recorded separately |
| Working corp route | `10.40.0.0/16` via VPN, TCP check `10.40.10.20:443` succeeded |
| Cloud CIDR | `192.168.1.0/24`, real destination `192.168.1.50` |
| DNS | `admin.cloud.internal` returned `192.168.1.50` from corporate resolver |
| Prefix pair | Home `192.168.1.0/24` and cloud `192.168.1.0/24`, **exact overlap** |
| Client effective route | `192.168.1.50` → on-link Wi-Fi `192.168.1.0/24` |
| Source address selected | `192.168.1.23` (Wi-Fi) |
| Wi-Fi capture | ARP who-has `192.168.1.50` during authorized test window |
| VPN/tunnel capture | No inner SYN to cloud IP observed; coverage/interface verified |
| VPN gateway | No record of this inner flow; log window/filters checked |
| Cloud ingress | No SYN for this flow; coverage/logging confirmed |
| TLS/HTTP | Never reached cloud backend; no basis to inspect cloud cert |
| Control comparison | User B on `192.168.43.0/24` with same VPN policy uses cloud app fine |
| Confirmed observations | OS selected Wi-Fi instead of tunnel for cloud IP at measurement time |
| Supported hypothesis | Local connected route from duplicate CIDR kept traffic out of VPN |
| Proven cause | Address overlap and on-link selection at source for this flow |
| Limitations | Not all subnets, per-app VPN, or IPv6 tested; not asserting all remote users affected |
| Change owner | IT network/VPN + cloud networking + security |
| Proposed remediation | NAT alias `172.20.200.50` with split DNS and return route, or controlled renumbering |
| Change/rollback | Record ID, blast radius, baseline, revert to prior config on failure |
| Post-verification | Cloud app with FQDN/TLS OK, LAN printer OK, corp path healthy, unauthorized sources blocked |

### 36.1. One Well-Evidenced Concluding Statement

> During 03:15–03:20Z, VPN client A was Connected and reached service `10.40.10.20` via the corporate route. However, DNS for `admin.cloud.internal` returned `192.168.1.50`, in cloud `192.168.1.0/24`, **overlapping** the laptop's connected LAN `192.168.1.0/24`. Effective routing to `192.168.1.50` chose Wi-Fi, and packet capture recorded ARP on the home LAN; on the authorized test flow, no inner SYN reached the VPN gateway across verified measurement points. **The cause for this flow is destination-CIDR overlap leading to on-link selection in the wrong domain**, with no evidence that cloud firewalls/TLS are at fault. Recommend owners evaluate subnet renumbering or NAT alias/private proxy with post-verification of LAN, VPN, cloud, and security policy.

### 36.2. When Packet Evidence Is Still Insufficient

> User A reports HTTPS timeout to `admin.cloud.internal`, VPN status Connected. The source route table has `192.168.1.0/24 on-link` overlapping the cloud CIDR, yet we lack the DNS result at failure time, do not know whether the app uses per-app VPN, and have no packet capture. **Leading hypothesis:** CIDR overlap sends packets to local Wi-Fi. **Still needed:** actual resolved destination IP, effective route/selected source, VPN policy, Wi-Fi/tunnel captures, and return path if packets actually entered the VPN. Insufficient basis to change production routes.

**The difference in certainty wording between the two paragraphs is intentional.** Spotting two equal prefixes creates only an **overlap risk**; you must measure the actual flow before declaring the incident caused by overlap.

### 36.3. Neutral Collection Template for Owner Handoff

```text
INCIDENT_ID:            <id>
LOCAL_TIME / UTC:       <timestamp + timezone>
DEVICE / VPN_PROFILE:   <client, version, mode, allowed scope>
SOURCE:                 <source interface, IP/prefix, VRF/namespace>
SOURCE_LAN:             <CIDR, gateway, on-link routes>
SOURCE_VPN:             <tunnel IP/pool, pushed routes, DNS policy>
DEST_FQDN / IP:         <resolved address at failure time>
DEST_CLOUD_NETWORK:     <VPC/VNet/project, CIDR, route domain>
OVERLAP_TEST:           <exact prefixes, containment/exact/no overlap>
EFFECTIVE_SOURCE_ROUTE: <prefix, next hop, interface, selected source>
DNS_VIEW:               <resolver, A/AAAA, private alias, TTL>
CLIENT_PACKET:          <ARP/ND or inner SYN, interface and timestamp>
IPSEC_SELECTOR / COUNTER:<if relevant, metadata only>
BGP / RIB / FIB:         <advertised, learned, installed effective route>
NAT_TRANSLATION:        <original and translated tuples, reverse state>
CLOUD_INGRESS / REPLY:  <flow record, packet capture, return next hop>
APPLICATION:            <TCP/TLS/HTTP and request ID>
OBSERVED:               <facts from tools>
HYPOTHESES:             <supported, eliminated, unknown>
SECURITY_CONSTRAINT:    <allowed and denied sources, TLS requirements>
RECOMMENDED_CHANGE:     <owner, approval, rollback>
REGRESSION_MATRIX:      <LAN, corp, cloud, client A/B, source deny>
```

If sharing with partners, private IPs/internal names can be replaced with symbols while keeping **prefix relationships and flow mappings** so reasoning stays verifiable. Never store PSKs, private keys, credentials, or ticket/tunnel secrets.

### 36.4. Post-Change Verification Matrix

| Source/destination | Before | After per design |
|---|---|---|
| Laptop A → cloud alias via VPN | Timeout/wrong LAN | TCP, TLS, and business HTTP OK |
| Laptop A → home LAN printer/NAS | Working | Still works, not misrouted into VPN |
| Laptop A → enterprise `10.40.10.20` | OK | Still OK |
| Laptop B (different home CIDR) → cloud | OK | Still OK |
| Unauthorized VPN user → cloud service | Blocked | **Still blocked** |
| Cloud → client/NAT reverse flow | Missing/wrong | Takes right stateful return route |
| IPv4/IPv6 where supported | Per family | Does not break working family |
| DNS alias/FQDN → TLS certificate | Per baseline | SAN/SNI/Host and trust remain valid |
| Long-lived sessions/failover | Per baseline | No state loss when NAT/gateway switches nodes |
| Other BGP/route domains | Unaffected | No hijacked `/24` or new blackhole |

A TCP connect succeeding while breaking cloud-admin cert validation, breaking the home LAN, or exposing a private service to the Internet is a **verification failure**, not a completed fix.

## 37. End-of-Lesson Checklist and Summary

- [ ] Verified exact **user/source, VPN profile, enterprise/cloud destination, timestamp, and IP family**.
- [ ] Recorded source home LAN IP/prefix, connected on-link route, Wi-Fi gateway, and local network segment.
- [ ] Checked corp, cloud, partner, VPN pool, SD-WAN overlay, and NAT alias prefixes via CIDR intersection.
- [ ] Distinguished **exact overlap, prefix containment, disjointness**, and L2 duplicate host IP.
- [ ] Read **effective route/selected interface and source IP** to the exact target, not just the general route table.
- [ ] Accounted for **longest prefix, policy routing, VRF, netns, WFP/per-app VPN, and route metrics** for the OS.
- [ ] If target overlaps the Wi-Fi subnet, checked **local ARP/ND** and authorized tunnel inner packet capture.
- [ ] Checked DNS by resolver/view, A/AAAA, private/public endpoint, TTL, and alias record; did not confuse good DNS with reachability.
- [ ] Distinguished split tunnel, full tunnel, and local LAN exceptions; did not assume full-tunnel default beats all connected prefixes.
- [ ] Recorded VPN IKE/SSL session Up as **control-plane**, not proof of all private routes.
- [ ] Checked IPsec **Child SA selectors, tunnel encrypt/decrypt counters, NAT order** along the flow path.
- [ ] Checked BGP **advertised, received, best/installed, effective forwarding** instead of peer Established alone.
- [ ] Cross-checked hub/transit associations/propagations, cloud subnet effective routes, and routes back to source.
- [ ] Checked AWS/Azure/GCP routing per actual product, without assuming generic OS metrics.
- [ ] For NAT aliases, checked **original/translated tuple, policy route, reverse translation, state timeout, and audit identity**.
- [ ] For twice NAT, verified both source/destination translations and pre/post-NAT selectors per device.
- [ ] Checked firewall/SG/NSG/NACL policies only once packets reach the right boundary, without opening wide ranges by guesswork.
- [ ] If TCP handshake finished, moved to TLS SAN/SNI, HTTP/DB/app logs; stopped blaming overlap when evidence disagreed.
- [ ] If only large payloads fail, examined MTU/MSS/PMTUD instead of immediately changing addresses.
- [ ] If IPv6 fails, checked ULA/global prefix, AAAA, route, VPN support, ICMPv6, and firewall separately.
- [ ] Tested one **working destination** and one **failing destination** from the same source, and another source with a different home CIDR if available.
- [ ] Did not add `/32` routes, advertise `/24` BGP, change tunnel pools, clear SAs, remove NAT, disable firewalls, or modify someone else's home router.
- [ ] Did not expose a private DB to the Internet or disable TLS verification to mask routing errors.
- [ ] Report includes **packet/route/log evidence, timestamps, limitations, owner, change ID, and rollback**.
- [ ] Tested **home LAN, corporate network, cloud, return path, DNS, TLS/HTTP, permitted sources, and denied sources** post-change.
- [ ] Established an IPAM/renumbering or long-term alias/proxy plan to prevent recurrence rather than keeping an unmanageable workaround indefinitely.

### Key Takeaways

**Overlapping subnets are an addressing-identity problem across routing domains.** VPN Connected creates no extra metadata telling the OS whether `192.168.1.50` is a device at home or a server in the cloud when both belong to `192.168.1.0/24`. Longest-prefix match and connected routes can cause the host to **ARP on Wi-Fi** instead of sending packets into the VPN; `/32` routes or metrics can force one side but cannot make **two targets with the same IP** simultaneously reachable. On site-to-site, IKE/Child SA/BGP Up likewise does not prove prefixes are properly installed or responses can return.

Reliable troubleshooting follows **read CIDR and DNS → check effective route at source → capture at the right interface → compare selectors/tunnel counters and BGP/hub/cloud FIB → check NAT, firewalls, and return path → verify TCP/TLS/HTTP**. When true overlap exists, the durable fix is **renumbering or providing distinct address space/access points via NAT/proxy/segmentation**, approved and verified for both business traffic and security policy.
