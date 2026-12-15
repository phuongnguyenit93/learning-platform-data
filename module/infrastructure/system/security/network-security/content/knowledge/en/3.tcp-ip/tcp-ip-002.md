# IPv4 and IPv6

## Learning Objectives

In the **TCP IP** chapter, this lesson helps you understand IP addresses, packet structure, and how devices communicate over IPv4/IPv6 networks. After studying, you will be able to:

1. Explain the roles of IPv4 and IPv6 in the TCP/IP protocol suite and distinguish IP addresses from MAC addresses, TCP/UDP ports, and domain names.
2. Read IPv4/IPv6 addresses and determine network prefixes, address scopes, subnets, and default routes.
3. Compare headers, fragmentation, neighbor discovery, autoconfiguration, multicast, and control messages of both versions.
4. Describe how a connection traverses a LAN, router, firewall, VPN, or cloud infrastructure, including dual-stack environments.
5. Identify risks of address spoofing, router misconfiguration, overlooking IPv6, excessive ICMP filtering, and abuse of internal traffic; choose appropriate protection and monitoring measures.

> **Key Idea:** Both IPv4 and IPv6 provide addressing and packet forwarding at the network layer. The fact that a system uses private addresses, IPv6, or a VPN **does not automatically** prove identity, data confidentiality, or access authorization.

## 1. Where Does IP Fit in Data Transmission?

The Internet Protocol (IP) is the Internet-layer protocol in the TCP/IP model, roughly corresponding to the Network layer (Layer 3) in the OSI model. IP is responsible for attaching source/destination addresses and enabling routers to forward packets from one network to another according to routing tables.

In an HTTPS request, the layers cooperate as follows:

~~~text
Application    HTTP: GET /orders/42
Transport      TCP: ephemeral source port -> destination port 443
Network        IP: client address -> server address
Link           Ethernet/Wi-Fi: source MAC -> destination MAC of current hop
Physical       Signals over copper/fiber/radio
~~~

- **Domain names** such as `api.example.com` are resolved to IP addresses via DNS.
- **IP addresses** identify endpoints at the network layer; routers use address prefixes to choose the next hop.
- **TCP/UDP ports** help identify the service or transport endpoint on a host.
- **MAC addresses** serve frame delivery on a single local link and are not preserved across all routers.
- **TLS** protects application/transport connections in protocols that use it; standard IP does not encrypt payloads by default.

IP is a **best-effort** packet delivery service: it does not itself guarantee packets arrive, arrive in order, or arrive only once. TCP adds appropriate transmission controls; UDP does not provide equivalent reliability mechanisms at the transport layer itself. For security, IP must be combined with firewalls, authentication, encryption, and monitoring.

## 2. IPv4: 32-Bit, Dotted-Decimal Format

IPv4 uses **32-bit** (4-byte) addresses, typically written as four decimal numbers from 0 to 255 separated by dots:

~~~text
192.0.2.130

192        0          2          130
11000000 . 00000000 . 00000010 . 10000010
   8 bit      8 bit      8 bit      8 bit
~~~

The total number of IPv4 address combinations is \(2^{32}\), roughly 4.29 billion; not all can be used as global unicast addresses because many ranges are reserved for different purposes. IPv4 exhaustion was a major driver leading to IPv6.

### 2.1. Prefix/CIDR and Subnets

**CIDR** (Classless Inter-Domain Routing) notation uses a slash followed by the number of leading bits dedicated to the network prefix: `192.0.2.128/27`.

- `/27`: 27 bits are the network portion; the remaining 5 bits are the address portion within the subnet.
- Corresponding subnet mask: `255.255.255.224`.
- Block size: \(2^{32-27}=32\) addresses.
- For this traditional IPv4 subnet, the network address is `192.0.2.128`, the subnet directed broadcast address is `192.0.2.159`, and typical host addresses are `192.0.2.129` through `192.0.2.158`.

For example, `192.0.2.130/27` and `192.0.2.150/27` belong to the same subnet; `192.0.2.170/27` belongs to the next subnet (`192.0.2.160/27`). On typical Ethernet, two hosts in the same subnet can send directly over the local link unless blocked by policy; reaching another network typically requires a gateway/router.

| IPv4 Prefix | Total Addresses in Block | Usable Hosts in Common Subnet Type |
| --- | ---: | ---: |
| `/24` | 256 | 254 |
| `/25` | 128 | 126 |
| `/26` | 64 | 62 |
| `/27` | 32 | 30 |
| `/30` | 4 | 2 |

The host count \(2^{(32-p)}-2\) applies to traditional IPv4 subnets with one network address and one broadcast address. **Do not apply this formula mechanically** to special cases such as `/31` on point-to-point links or `/32` identifying a single address/host route.

### 2.2. IPv4 Ranges to Recognize

| Address/Range | Meaning | Security Considerations |
| --- | --- | --- |
| `10.0.0.0/8` | Private IPv4 | Commonly used in internal networks; does not itself prove a device is trusted |
| `172.16.0.0/12` | Private IPv4 | Not the entire `172.0.0.0/8` range is private |
| `192.168.0.0/16` | Private IPv4 | Addresses may overlap between sites/VPNs |
| `127.0.0.0/8` | Loopback | Reserved for host-local communication; commonly `127.0.0.1` |
| `169.254.0.0/16` | IPv4 link-local | Used on the local link; not routed over the Internet |
| `224.0.0.0/4` | IPv4 multicast | Serves receiver groups; requires protocol-aware controls |
| `0.0.0.0` | Unspecified address in many contexts | Not synonymous with a specific server address |
| `255.255.255.255` | Limited broadcast | Serves only the appropriate local link scope |
| `192.0.2.0/24` | Documentation range (TEST-NET-1) | Used for examples; not used as an operational public IP |

**Private** addresses (RFC 1918) are not normally routed publicly on the Internet, but can traverse VPNs, internal routes, site-to-site links, or be accidentally exposed via misconfiguration. They are an address management tool, **not an authentication mechanism**.

### 2.3. IPv4, ARP, and Gateway

When host A needs to send a packet to an IP on the same subnet over Ethernet, it uses **ARP (Address Resolution Protocol)** to find the corresponding MAC address, then sends the frame. If the destination lies outside the subnet, host A typically resolves the MAC of the **next-hop/default gateway**, then sends the IP packet (the destination IP remains the final destination unless NAT is applied).

ARP lacks strong authentication by traditional design, so on an Ethernet segment ARP spoofing attacks can occur, causing eavesdropping or disruption. Controls such as segmentation, Dynamic ARP Inspection where supported, port access control, and traffic encryption help reduce this risk.

## 3. IPv6: 128-Bit, Colon-Hexadecimal Format

IPv6 uses **128-bit** addresses, typically displayed as eight 16-bit groups (four hexadecimal digits each):

~~~text
2001:0db8:1234:0001:0000:0000:0000:0042
     \_/
      16-bit group (hextet)

Shortened: 2001:db8:1234:1::42
~~~

Compression rules:

1. Leading zeros in each group can be omitted: `0db8` becomes `db8`.
2. A sequence of **one or more consecutive `0000` groups** can be replaced with `::`, but `::` may appear **only once in an address**.
3. When normalizing notation, compress the longest run of zero groups; if multiple runs have equal length, prefer the first one, and normally do not use `::` to compress a single zero group.

Because `::` can represent multiple zero groups, `2001:db8::1` and `2001:0db8:0:0:0:0:0:1` are the same address. The theoretical total address space is \(2^{128}\); an IPv6 address is not equivalent to an application port or a user identifier.

### 3.1. IPv6 Prefixes

IPv6 also uses CIDR: `2001:db8:1234:1::42/64`. In this example, the first 64 bits identify prefix `2001:db8:1234:1::/64`; the remaining 64 bits form the rest of the interface address under the common split.

`/64` is a very common subnet size for IPv6 LANs using SLAAC, though not all IPv6 routes, links, or addresses must be `/64`. For instance, a host route can be `/128`, a point-to-point link can be designed as `/127`, and an organization may receive an aggregate `/48` or `/56` block to divide into multiple subnets.

For example, from `2001:db8:abcd:1200::/56`, one can create \(2^{64-56}=256\) `/64` subnets with prefixes from `2001:db8:abcd:1200::/64` to `2001:db8:abcd:12ff::/64`. This is **prefix division**, not allocating 256 host addresses.

IPv6 addresses do not have a per-subnet IPv4-style broadcast address; IPv6 uses **multicast** for appropriate functions. Therefore, do not apply IPv4's "subtract two network/broadcast addresses" rule when counting IPv6 hosts.

### 3.2. IPv6 Types and Scopes

| Address/Range | Role | Key Characteristics |
| --- | --- | --- |
| `2000::/3` | Currently common global unicast address range | Used for global routing when properly allocated and announced |
| `fc00::/7` | Unique Local Address (ULA) | Commonly used internally; in practice `fdxx:...` with an appropriately generated prefix is common |
| `fe80::/10` | Link-local | Communication on a single link; not forwarded by routers beyond the link |
| `ff00::/8` | Multicast | Sent to a receiver group according to defined scope |
| `::1/128` | Loopback | Analogous in purpose to `127.0.0.1` |
| `::/128` | Unspecified | Source address not yet specified in appropriate contexts |
| `2001:db8::/32` | Documentation prefix | Used for teaching/examples; not a real Internet network |

**Link-local** is especially important in IPv6. Many processes such as Neighbor Discovery and default router learning use link-local source addresses. A `fe80::...` address may appear on independent links; the operating system may need to specify the interface/zone, such as `fe80::1%eth0` on supporting systems or an OS-specific interface index.

**ULA is not equivalent to a firewall:** although not intended to be routed on the public Internet, ULA can still traverse organizational networks or VPN links. Access rights must be enforced by explicit policy.

**IPv6 addresses do not necessarily expose MAC addresses:** many modern devices use stable addresses generated via non-MAC mechanisms and/or temporary addresses for outbound connections. Do not infer device identity solely from the last 64 bits of an IPv6 address.

### 3.3. Unicast, Multicast, and Anycast

- **Unicast:** sent to a single interface/destination via standard routing.
- **Multicast:** sent to a group of interfaces that have joined the corresponding group. IPv6 uses multicast for functions such as Neighbor Discovery instead of broadcast.
- **Anycast:** multiple serving nodes share the same address; routing delivers packets to one node based on network topology. Both IPv4 and IPv6 can use anycast, for example in DNS infrastructure or distributed services.

Anycast does not by itself guarantee application-aware load balancing or seamless session failover. Routing policies, session state, and failure handling must be considered.

## 4. Comparing IPv4 and IPv6 Headers

| Component | IPv4 | IPv6 | Operational/Security Significance |
| --- | --- | --- | --- |
| Address length | 32 bits | 128 bits | ACLs, logs, rulesets, and observability systems must understand both |
| Base header | Typically 20 bytes, can be longer with options | Fixed 40 bytes | IPv6 uses extension headers when needed |
| Hop limit field | TTL | Hop Limit | Routers decrement the value to prevent infinite loops |
| Next protocol identification | Protocol | Next Header | Identifies TCP, UDP, ICMP, or the next extension header |
| Header error check | Has IPv4 header checksum | No separate IPv6 header checksum | Does not mean IPv6 lacks error detection at other layers |
| Fragmentation | Source and, where permitted, intermediate routers can fragment | Routers do not fragment; source may use Fragment extension header | Security devices must handle fragmentation/extension headers properly |
| Neighbor resolution on Ethernet | ARP | Neighbor Discovery via ICMPv6 | Requires version-specific anti-spoofing controls |
| Broadcast | Yes | No IPv4-style broadcast | IPv6 uses multicast for many local tasks |
| Common autoconfiguration | DHCPv4 or static config | SLAAC, DHCPv6, or static config per design | Sources of configuration info must be controlled |

The fixed IPv6 header makes locating basic fields easier for devices, but **does not automatically make packet filtering simpler**. IPv6 packets can contain multiple extension headers; some middleboxes or monitoring tools handle them incompletely.

### 4.1. Packet Path Diagram

~~~mermaid
flowchart LR
    H["Client<br/>IPv4 or IPv6"] -->|IP packet| L["LAN / Wi-Fi"]
    L --> R["Gateway / Router"]
    R --> F["Firewall / VPN / WAN"]
    F --> S["Service network"]
    S --> A["API or server"]
    R -. "Prefix-based routing" .-> F
~~~

At each hop, routers select a route and decrement TTL/Hop Limit. **Source/destination IP addresses are normally preserved across routing hops**; link-layer (MAC) addresses change at every hop. NAT or address translation mechanisms can modify IP fields when deployed.

A firewall can make decisions based on address family, source/destination addresses, protocol, port, connection state, zone, and application signals when supported. Do not assume an IPv4 rule `0.0.0.0/0` covers IPv6 `::/0`.

### 4.2. MTU, Fragmentation, and Path MTU Discovery

**MTU (Maximum Transmission Unit)** limits the packet size that can traverse a link at the corresponding layer. For example, Ethernet commonly has a 1500-byte IP MTU in typical configurations; VPNs/tunnels can reduce the effective MTU.

- With **IPv4**, routers may fragment oversized packets if permitted; when the **DF (Don't Fragment)** flag is set and forwarding is not possible, the router may send an ICMP message indicating fragmentation is needed with the appropriate MTU. Many applications rely on Path MTU Discovery to avoid fragmentation.
- With **IPv6**, routers **do not** fragment packets; when a packet exceeds the next-hop MTU, the router drops it and sends ICMPv6 **Packet Too Big** back to the source. The source must adjust packet size or use appropriate source-side handling. IPv6 requires every link to support transporting IPv6 packets of at least 1280 bytes, potentially via lower-layer adaptation mechanisms.
- Fragmented packets complicate session tracking, ACL filtering, and IDS/IPS if those components cannot properly reassemble or interpret the contents.

**Dangerous mistake:** blocking all ICMP under the assumption that it is only ping. ICMPv4/ICMPv6 carry essential error and control messages, and ICMPv6 is also the foundation of Neighbor Discovery. Indiscriminate blocking can cause connections to establish but hang on large data transfers, or prevent IPv6 autoconfiguration.

## 5. How Do Devices Find Paths and Neighbors?

### 5.1. Two Independent Steps: Choosing Next-Hop and Finding Link Address

Suppose host A has:

~~~text
IPv4: 192.0.2.130/27
IPv4 gateway: 192.0.2.129

IPv6: 2001:db8:10:20::130/64
IPv6 gateway: fe80::1  (on the specific interface)
~~~

If host A sends to `192.0.2.140`, it sees the destination is in its IPv4 subnet and uses ARP to find the destination's MAC address. If it sends to `198.51.100.10`, it needs the MAC of gateway `192.0.2.129`.

With IPv6, A uses Neighbor Discovery to determine the link-layer address of an on-link destination or its default router. The default IPv6 router is commonly represented by its **link-local address**; this is valid even when the final destination is a global unicast address.

~~~text
Routing table lookup by destination prefix
        |
        +-- On-link destination -> find MAC of destination (ARP / NDP)
        |
        +-- Off-link destination -> select next-hop -> find MAC of next-hop
        |
        +-- No matching route -> cannot forward packet
~~~

**Longest Prefix Match**: when multiple routes match an address, the router selects the route with the most specific prefix among applicable routes, after evaluating relevant routing rules. For example, `2001:db8:10:20::/64` is more specific than `2001:db8::/32`; the default route `::/0` matches any IPv6 address when no more specific route applies.

### 5.2. ARP and Neighbor Discovery Are Not the Same

IPv4 uses ARP on Ethernet to map IPv4 to MAC. IPv6 uses **Neighbor Discovery Protocol (NDP)** built on ICMPv6, with these common messages:

| ICMPv6 Message | Purpose |
| --- | --- |
| Router Solicitation (RS) | Host requests router information |
| Router Advertisement (RA) | Router announces prefixes, lifetimes, configuration hints, and default routing |
| Neighbor Solicitation (NS) | Finds a neighbor's link-layer address; also used in Duplicate Address Detection |
| Neighbor Advertisement (NA) | Replies to NS or announces neighbor information |
| Redirect | Router informs a host of a better next-hop path in appropriate cases |

NDP uses IPv6 multicast groups per protocol mechanics rather than ARP broadcast. **NDP is not cryptographically authenticated by default**, so a device on the same link can attempt to spoof RA or NA if the network layer lacks proper controls.

## 6. Address Assignment and Host Configuration

### 6.1. IPv4: Commonly via DHCPv4

An IPv4 host typically receives its address, prefix/mask, gateway, DNS resolvers, and lease duration via DHCPv4, or these parameters are configured statically. In a shared Ethernet environment, clients should not blindly trust every DHCP reply. DHCP snooping on supporting switches can restrict unauthorized DHCP servers.

### 6.2. IPv6: SLAAC, RA, and DHCPv6

IPv6 supports multiple configuration models that do not necessarily mirror IPv4:

1. The host obtains a link-local address for local link communication and NDP participation.
2. The host receives **Router Advertisements** from a router containing prefix information and configuration flags/guidance.
3. If the prefix permits autoconfiguration, the host can use **SLAAC (Stateless Address Autoconfiguration)** to generate an interface address while running Duplicate Address Detection.
4. The host may obtain additional configuration via RA (e.g., DNS resolvers via RDNSS when supported by the OS) or DHCPv6, depending on the network and device.
5. DHCPv6 can assign addresses or configuration options; **the default gateway in common IPv6 designs is learned via RA, not via a DHCPv4-style router option**.

A single device can simultaneously hold multiple IPv6 addresses on the same interface: link-local, stable global/ULA addresses, and temporary addresses to reduce tracking on outbound connections. This affects logs, ACLs, and device identification methods.

~~~mermaid
sequenceDiagram
    participant H as IPv6 Host
    participant R as LAN Router
    participant N as Neighbor
    H->>H: Obtain link-local address, perform DAD
    H->>R: Router Solicitation (if needed)
    R-->>H: Router Advertisement (prefix, routing info)
    H->>H: SLAAC or configure per network policy
    H->>N: Neighbor Solicitation (when sending on-link)
    N-->>H: Neighbor Advertisement
~~~

To protect internal infrastructure, restrict which switch ports may send RA and DHCPv6 where supported (RA Guard, DHCPv6 Guard), manage authorized routers, and monitor default route changes. These Layer 2 mechanisms must be verified for real-world deployment support and do not replace application authentication/authorization.

## 7. How Do IPv4 and IPv6 Coexist?

IPv4 and IPv6 are **two separate network-layer protocols**. An IPv4-only host cannot directly exchange IPv6 packets with an IPv6-only host without an appropriate intermediary mechanism.

### 7.1. Dual-Stack

In **dual-stack**, hosts, operating systems, networks, and services support both address families. DNS can provide:

~~~dns
; Illustrative example, not live service addresses
api.example.com. IN A     192.0.2.50
api.example.com. IN AAAA  2001:db8:20::50
~~~

The client selects an IPv4 or IPv6 connection according to address selection policies and actual reachability; many applications implement mechanisms that race connection paths to avoid waiting on a failing path. Do not assume that having an AAAA record guarantees all traffic uses IPv6, or vice versa.

**Common risks:** a firewall restricts TCP/443 for IPv4 while IPv6 is left more permissive; an application gets a global IPv6 address and is exposed to the Internet even though administrators only thought about IPv4 NAT. Dual-stack requires **two corresponding sets of controls** for access, logging, monitoring, and attack surface review.

### 7.2. Tunneling and Protocol Translation

| Approach | Purpose | Limitations / Controls Needed |
| --- | --- | --- |
| Dual-stack | Run IPv4 and IPv6 in parallel | Consistently manage two sets of routes, firewalls, DNS, and logs |
| IPv6-over-IPv4 or IPv4-over-IPv6 tunnel | Carry packets of one family over infrastructure of the other | Control endpoints, MTU, encapsulation, routes, and security policies |
| NAT64 + DNS64 | Allow IPv6-only clients to reach certain IPv4 services via address/protocol translation | Applications using IP literals or specialized protocols may face issues; monitor translation point |
| 464XLAT | Support IPv4 applications on an IPv6-only access network with appropriate translation | Increases operational complexity; depends on deployment infrastructure |

**NAT44** is common in IPv4 to translate private addresses to addresses used on another network. **NAT is not a firewall**: translating addresses or ports does not replace allow/deny rules, identity checks, or encryption. IPv6 does not require NAT for communication between networks using global unicast; firewalls and ingress/egress policies are still required.

**VPNs must also be checked for both address families.** For example, a VPN may push only IPv4 routes into the tunnel while the OS retains a direct IPv6 path; IPv6 traffic might bypass the VPN policy. Design should explicitly define which networks use the tunnel, DNS resolution paths, IPv4/IPv6 routing, and mechanisms to prevent unintended out-of-tunnel access.

## 8. Security Perspective: Practical Risks

### 8.1. Source Address Spoofing and Network Controls

Because a source IP address does not itself prove the sender's identity, a system that grants access merely because "the IP is on the internal network" can be abused. Some direct spoofing attempts are constrained by return-path reachability or session state, but the sound principle remains: **never use source IP as the sole authentication factor**.

Countermeasures:

- **Ingress/egress filtering** and network-topology source validation to block packets whose source address does not belong to the permitted zone; uRPF can help under suitable conditions, though asymmetric routing must be considered.
- **802.1X/NAC** to control which devices join the network and which zone they are placed in.
- **ARP inspection/DHCP snooping** for IPv4 and **RA Guard/DHCPv6 Guard**, plus NDP controls for IPv6 where infrastructure supports them.
- **Service-level authentication and authorization**: TLS/mTLS where appropriate, tokens, and role/resource-based permissions rather than trusting subnet location.

### 8.2. Rogue Router Advertisements on IPv6

A host on the same LAN sending forged RAs with attractive router parameters can cause some hosts to learn an incorrect default route, DNS, or prefix, depending on the device and RA acceptance policy. Consequences can include loss of connectivity, traffic redirection through an attacker, or redirection to unintended DNS servers.

Layered defenses include: allowing only managed routers to send RAs on appropriate ports; enabling RA Guard per switch capability; access port controls; monitoring for new routers/prefixes; and using TLS with certificate validation to limit the impact of traffic redirection. Real-world testing is essential because not every RA Guard implementation covers all packet types or extension headers on all hardware.

### 8.3. IPv6 Becoming a Bypass Around IPv4 Policies

Operations teams may focus on `iptables`/IPv4 rules, NAT44, and IPv4 logs while overlooking active IPv6 on hosts. An attacker or a misconfigured service can reach an open IPv6 path. The right check is to **inventory both IPv4 and IPv6**, including service listening addresses, routes, firewalls, DNS, and virtual networks.

Example:

~~~text
Security requirement: Only the gateway may call the admin API over TCP/8443

IPv4 Rule: ALLOW gateway-v4 -> admin-api-v4 TCP/8443
           DENY  any-v4     -> admin-api-v4 TCP/8443

IPv6 Rule: ALLOW gateway-v6 -> admin-api-v6 TCP/8443
           DENY  any-v6     -> admin-api-v6 TCP/8443

API: verify identity and admin permissions on both paths.
~~~

This is an **illustrative policy**, not vendor-specific firewall syntax. In real environments, also account for IPv6 link-local, essential ICMPv6, management paths, container networks, and gateways with multiple addresses.

### 8.4. Fragmentation, Extension Headers, and IDS/IPS

Packet processing paths become complex when IPv4 packets are fragmented or IPv6 packets use Fragment/extension headers. Differences in how firewalls, IDS, and endpoints handle packets can reduce visibility or create inspection bypasses on poorly configured devices.

The solution is to use devices supporting current standards with explicit policies for extension headers, fragmentation, tiny/anomalous fragments, and invalid packet sources; keep firmware/software updated and test so legitimate traffic is not disrupted. **Do not arbitrarily block all extension headers or ICMPv6** without assessing impact.

### 8.5. A Large IPv6 Space Does Not Mean Hosts Cannot Be Found

Sequentially scanning an entire IPv6 `/64` subnet is usually impractical, but attackers can discover addresses via DNS AAAA records, leaked logs, predictable service names, manually assigned addresses, local network data, or application leaks. Defense must rely on segmentation and policy, **not on the expectation that IPv6 addresses are hard to guess**.

### 8.6. DNS, Encryption, and Identity

DNS **A** records map domain names to IPv4; **AAAA** records map to IPv6. Both must be tracked in inventory and change reviews. Plain DNS does not itself guarantee a connection to a domain is secure; DNSSEC can verify the integrity/origin of signed DNS data within a trust chain, but does not replace HTTPS/TLS.

TLS protects connections at the appropriate application/transport layer for both IPv4 and IPv6. **IPv6 does not automatically encrypt every packet with IPsec**; IPsec is a suite of mechanisms that can be used when deployed with explicit policies and key management.

## 9. Applying This to Secure Network Architecture

Suppose an enterprise has four zones: Users, Application, Data, and Guest. The team needs to deploy both IPv4 and IPv6:

~~~mermaid
flowchart TB
    U["Employee VLAN<br/>IPv4 + IPv6"] --> FW["Zone Segmentation Firewall<br/>IPv4 and IPv6 ACLs"]
    G["Guest Wi-Fi<br/>IPv4 + IPv6"] --> GF["Guest Policy<br/>Permitted resources only"]
    GF --> NET["Internet"]
    FW --> API["API / Gateway<br/>TLS, auth, authorization"]
    API --> DB["DB Zone<br/>Only authorized apps connect"]
    FW --> LOG["NetFlow / IPFIX / Logs"]
    API --> LOG
    DB --> LOG
~~~

A policy flow table should document **both address families**, even when networks are considered private:

| Source | Destination | IPv4/IPv6 Rule | Additional Controls |
| --- | --- | --- | --- |
| Guest Wi-Fi | Admin and DB subnets | Deny for both IPv4 and IPv6 | Layer 2 isolation, guest-zone DNS/RA controls |
| Employees | API gateway | Only required service ports per address family | MFA where appropriate; API authorization |
| Employees | DB | Direct deny on both families | Monitor denied connection attempts |
| API | Required DB | Allow exact destination and port per family | TLS, app service account, least-privilege DB rights |
| Applications | Managed DNS resolver | Allow appropriate resolution service | DNS policy, logging, and anomaly detection |
| Admin hosts | Management channel | Only via authorized access points | Strong auth, audit trails, and session limits |

### 9.1. Minimum Requirements for a Good Design

1. **Inventory:** document subnets/prefixes, VLANs/VRFs/VPCs, IPv4/IPv6 addresses, routes, gateways, DNS, VPN endpoints, public addresses, and owning accounts.
2. **Segmentation:** identify truly required east–west flows; configure deny-by-default at appropriate boundaries and document approved exceptions.
3. **Layer 2 controls:** protect DHCP, ARP, RA, and NDP according to devices and environment; isolate guest Wi-Fi and lower-trust devices.
4. **Layer 3/4 controls:** prevent source address spoofing, enforce consistent IPv4 and IPv6 rules, and restrict ports/protocols and VPN flows.
5. **Application controls:** TLS, authentication, resource-level authorization, and least privilege; never treat private IPs as sufficient proof of business authorization.
6. **Monitoring and response:** collect routing, firewall, DNS, VPN, DHCP/RA logs where appropriate, and endpoint telemetry; alert on config changes and anomalous traffic.

**Cloud infrastructure note:** VPCs/VNets and security groups/NSGs support IPv4/IPv6 according to each platform's capabilities; rules, default routes, and public addresses may behave differently. Do not assume that enabling an IPv4 rule also protects IPv6. Verify the provider's actual configuration.

## 10. Diagnosing and Verifying Connectivity

The following commands are used to **observe configuration and test endpoints you are authorized to access**. Interface names and command availability may vary by OS, version, and user privileges.

### Linux

~~~bash
# View configured addresses and prefixes on interfaces
ip -4 address show
ip -6 address show

# View IPv4/IPv6 routes and default router
ip -4 route show
ip -6 route show

# View neighbor cache (ARP/NDP) for both families
ip -4 neigh show
ip -6 neigh show

# Test connectivity to documentation addresses if using an isolated lab
ping -4 -c 2 192.0.2.1
ping -6 -c 2 2001:db8::1

# Check DNS records when dig is available
dig A example.com
dig AAAA example.com
~~~

Addresses `192.0.2.1` and `2001:db8::1` are **example addresses** and will not respond on the public Internet; replace them with destinations assigned in your lab. `ping` sends ICMP Echo; failure does not by itself prove TCP/UDP services are down because ICMP Echo may be blocked.

### Windows (PowerShell)

~~~powershell
# View assigned addresses and adapter details
Get-NetIPAddress
Get-NetIPConfiguration

# View routing tables by address family
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6

# View neighbor cache
Get-NetNeighbor

# Check whether a domain has IPv4 and IPv6 records
Resolve-DnsName example.com -Type A
Resolve-DnsName example.com -Type AAAA

# Ping over each address family to an authorized target
ping -4 example.com
ping -6 example.com
~~~

### Reading Results by Causal Chain

If a host has IPv6 but cannot reach a service, ask in order:

1. Does the interface have an IPv6 address with the right scope, prefix, and state?
2. Is there an appropriate route or default route `::/0`? Did the RA come from the legitimate router?
3. Did Neighbor Discovery resolve the next-hop on the right interface?
4. Do firewalls on the host, intermediate network, and service allow the relevant packets?
5. Is essential ICMPv6 (especially Packet Too Big and on-link Neighbor Discovery) being wrongly blocked?
6. Does DNS AAAA point to the intended destination, and is the service listening on the IPv6 address?
7. If traffic traverses a VPN/tunnel, are there route/MTU issues or dual-family policy discrepancies?
8. If TCP connects but the application returns errors, it may be a TLS, authentication, authorization, or application issue rather than an IP allocation problem.

Correlating routing tables, neighbor caches, DNS, firewall logs, and application logs along the same timeline separates failures across **addressing → path → transport → authorization**.

## 11. Practice Scenario: Migrating an API from IPv4 to Dual-Stack

**Context:** An internal API initially listens only on IPv4, e.g., `192.0.2.50:443`. The deployment team adds IPv6 `2001:db8:20::50`, creates an AAAA record, and permits access from the application VLAN.

**Goal:** The API continues serving legitimate clients, while all access must pass through the gateway and be authorized.

### Threat Analysis

| Question | Possible Finding | Defense to Verify |
| --- | --- | --- |
| Who knows the new IPv6 address? | DNS AAAA can reveal the endpoint | Do not rely on unpredictability as the primary defense |
| Is there an entry path different from IPv4? | Default IPv6 rules are broader than IPv4 rules | Align gateway/firewall policies functionally |
| Who controls the router/prefix on the LAN? | Rogue RA can create wrong paths | Only trusted routers send RA; monitor changes |
| Are tokens bypassed over IPv6? | IPv6 endpoint takes a different application path | Test authentication/authorization uniformly |
| Are incidents visible? | IDS receives only IPv4 mirror traffic | Enable observability/logs for IPv6 flows and correlate identities |
| Do large transfers fail? | PMTUD blocked at tunnel/firewall | Allow necessary ICMPv6 Packet Too Big; test MTU |

### Acceptance Criteria

- Legitimate clients connect over HTTPS via A and AAAA accordingly, with proper TLS/certificate verification.
- Unauthorized clients are denied on both IPv4 and IPv6 paths, even if network connectivity can be established.
- Hosts in the user VLAN cannot connect directly to management/DB ports on either address family.
- Firewall/IDS logs capture IPv6 traffic to the API; application logs map requests to caller identities.
- Testing large packet flows over VPN/tunnel shows no MTU/ICMPv6 failures from misconfigured block rules.
- Access revocation applies uniformly even if a client switches from IPv4 to IPv6 or vice versa.

This illustrates how to connect **traffic analysis**, **threat modeling**, **intrusion monitoring**, and **secure network architecture** when introducing IPv6 into a running system.

## 12. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "IPv6 just replaces IPv4 by making addresses longer; everything else is identical." | IPv6 differs in headers, Neighbor Discovery, SLAAC, ICMPv6, and fragmentation handling. |
| "Having a private or ULA address makes it secure." | Addresses only indicate scope/routing paths; authentication, authorization, and segmentation are still needed. |
| "IPv6 is always encrypted." | IPv6 does not encrypt application traffic by default; TLS/IPsec must be deployed when required. |
| "Block all ICMPv6 to increase security." | Can break Neighbor Discovery and Path MTU Discovery, causing dropped or stalled connections. |
| "NAT can replace a firewall." | Address translation is not access control or traffic filtering. |
| "An IPv6 /64 subnet has two unusable addresses just like IPv4." | IPv6 does not have network/broadcast addresses matching traditional IPv4 host counting. |
| "Once IPv4 is protected, IPv6 is protected too." | Rules, routes, services, VPNs, and logs must be explicitly verified for IPv6. |
| "IPv6 addresses are long so nobody can find the server." | Hosts can be discovered via DNS, exposed configs, predictable addressing, and other leaks. |

## 13. Self-Check Questions

1. Which subnet does `192.0.2.130/27` belong to, what is its broadcast address, and how many usable hosts exist in a typical IPv4 subnet?
2. Compress `2001:0db8:0000:0000:abcd:0000:0000:0001` without using `::` twice. Which zero run do you compress under canonical formatting?
3. Why is an IPv6 gateway typically a link-local address even when the destination host is on another network?
4. State the differences between IPv4 ARP and IPv6 NDP. When a host receives a rogue RA, how can its outbound route change?
5. What can happen if a firewall blocks all ICMPv6, especially when a host connects over a tunnel with a smaller MTU?
6. An API has both A and AAAA records, but ACLs only restrict IPv4. Which components should you check before moving the API to production?
7. Distinguish NAT44, dual-stack, and NAT64/DNS64 in terms of purpose and limitations.
8. Is a source address belonging to the internal network sufficient for an application to allow reading customer data? Why?
9. Given IPv6 prefix `2001:db8:abcd:1200::/56`, how many `/64` subnets can be carved from it?
10. In an intermittent IPv6 connectivity incident, order the checks for addressing, routing, NDP, DNS, ICMPv6/MTU, firewall, and application permissions.

### Short Suggested Answers

1. Subnet `192.0.2.128/27`, broadcast `192.0.2.159`, with 30 typical usable host addresses.
2. `2001:db8::abcd:0:0:1`: there are two equal-length runs of two `0000` groups, so the first run is compressed.
3. Routers and hosts on the same link can use `fe80::/10` addresses to run NDP; link-local addresses are not routed beyond the link.
4. ARP maps IPv4–MAC on-link; NDP uses ICMPv6 for neighbor/router discovery and other functions. A rogue RA can cause hosts to learn a wrong router/prefix depending on policy.
5. Can break Neighbor Discovery or cause black holes when oversized packets cannot return Packet Too Big to the source.
6. Check listening addresses, DNS, routes, IPv4/IPv6 firewalls, gateway, TLS, authentication/authorization, and logs.
7. NAT44 translates IPv4 addresses; dual-stack runs both protocols in parallel; NAT64/DNS64 supports certain connections from IPv6-only clients to IPv4 services.
8. No; IP alone does not authenticate the principal or authorize access to resources.
9. \(2^8=256\) `/64` subnets.
10. Start from interface/prefix, route/next-hop, neighbor, DNS and reachability, then check ICMPv6/MTU, firewall, and authentication/authorization; the order can be adjusted based on failure symptoms.

## Conclusion

Both IPv4 and IPv6 solve IP addressing and packet forwarding, yet differ in address size, header format, neighbor discovery, host configuration, and fragmentation. Understanding these differences makes deploying routing, DNS, VPNs, firewalls, IDS/IPS, and cloud infrastructure much more effective. To achieve a **secure network**, protect and monitor both address families, restrict flows to real operational needs, preserve essential control messages, and always authenticate and authorize at the service layer.
