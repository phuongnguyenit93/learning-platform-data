# Local Area Networks, Routing, and Multi-Network Paths

When you open a web page, your device might send data over Wi-Fi to a home router, pass through an Internet Service Provider's network, traverse multiple routers belonging to different networks, and finally reach a server in another country. Data packets do not always follow the same path, and intermediate devices do not need to know the contents of the web page. How, then, do they know **where to forward a packet next**?

The answer starts with three concepts: a **local area network (LAN)** connects devices within a link scope; **IP addresses and routing** determine how packets move between networks; and a **multi-hop path** combines the local decisions of each router into an end-to-end journey.

Consider an initial model:

~~~text
Laptop on LAN             Home router               Internet Service Provider     Server
192.168.10.20             LAN: 192.168.10.1         Intermediate routers          203.0.113.80
     │                         │                           │                          │
     └── Wi-Fi / Ethernet ────>│── WAN ──> ISP Router ────>│── multiple networks ────>│
               L2 hop              Successive IP routing                  Final hop
~~~

The addresses `203.0.113.0/24`, `198.51.100.0/24`, and `192.0.2.0/24` used in this lesson are **ranges reserved for documentation**, not real Internet servers to connect to. The `192.168.10.0/24` range is a private IPv4 network. We intentionally simplify the devices and links in this initial diagram, then add Wi-Fi, switches, gateways, subnets, ARP/NDP, NAT, firewalls, DNS, TCP, IPv6, BGP, and path troubleshooting.

The lesson **"Local Area Networks, Routing, and Multi-Network Paths"** belongs to the **Networks and the Internet** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** course. It connects computational thinking and data representation with how operating systems construct packets, how network devices forward data, how routing-table lookup algorithms work, and how real applications communicate over the Internet.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **LAN, WAN, and the Internet** from **physical links, broadcast domains, and IP subnets**, avoiding conflating these terms.
2. Describe the roles of **NICs, Ethernet/Wi-Fi, switches, access points, routers, gateways, modems/ONTs, and firewalls**.
3. Distinguish **MAC addresses, IPv4/IPv6 addresses, domain names, and TCP/UDP ports**, along with the scope where each is used.
4. Read CIDR IPv4 notation such as `192.168.10.20/24`, compute network/prefix values, and determine whether a destination is **on-link** or requires a router via the routing table.
5. Explain **ARP** for IPv4 and **Neighbor Discovery (NDP)** for IPv6, along with the concept of *next-hop*.
6. Describe routing tables, the **longest-prefix match** rule, connected routes, gateway routes, and default routes.
7. Trace a packet's **MAC addresses and IP addresses** across multiple routers, including TTL/hop limit decrements and NAT address/port rewriting.
8. Explain why **switches do not replace routers**, **DNS does not replace routing**, and **NAT is not a prerequisite for routing**.
9. Understand the roles of subnets, VLANs, default gateways, DHCP, DNS, private IPv4, and IPv6 addressing.
10. Distinguish **interior routing and inter-domain administrative routing**, with foundational introductions to OSPF and BGP.
11. Interpret basic output from `ping`, `traceroute`/`tracert`, `ip route`, and `arp`/`ip neigh`, and recognize the limits of each tool.
12. Explain common failure modes: wrong prefix, unreachable gateway, missing return route, DNS failure, firewall blocking, MTU/PMTUD failure, NAT timeout, and asymmetric paths.
13. Reason about **latency, throughput, packet loss, queues, and TTL**, rather than relying solely on hop count.
14. Sketch the journey from a host in a local network to an Internet service and assign responsibilities to each layer.

## 2. Layered Model: One Request Carries Multiple Address Types

When accessing an HTTPS page, multiple layers of information coexist:

~~~text
Application   HTTPS: URL, hostname, HTTP request/response
Transport     TCP/UDP: source port and destination port, application payload
Internet      IPv4/IPv6: source IP, destination IP, TTL/hop limit
Link          Ethernet/Wi-Fi: frame, source/destination MAC or applicable link address
Physical      Electrical signals, light pulses, or radio waves
~~~

This is an intuitive teaching model; not every protocol or implementation fits neatly into a single box. For instance, QUIC runs on UDP with TLS integrated into the protocol, and Wi-Fi frames carry varying MAC address fields depending on transmission mode. The key principle is that **different layers address different scopes**.

### 2.1. MAC Address: Link-Level Delivery

A MAC address often looks like `02:00:00:00:10:20`. In standard Ethernet, MAC addresses deliver **frames** within a link domain (for example, across switches). They are not "Internet-wide addresses" kept unchanged by every router end to end.

When a router forwards a packet onto the next link, it constructs a **new frame** with the appropriate link addresses for that hop. Consequently, the source/destination MAC pair your laptop sees over Wi-Fi/Ethernet is not the MAC pair on the final hop to the remote server.

### 2.2. IP Address: Interface/Endpoint Identifier on Routed Networks

IPv4 has 32 bits, e.g., `192.168.10.20`; IPv6 has 128 bits, e.g., `2001:db8:10::20` (the `2001:db8::/32` prefix is reserved for documentation). IP addresses are used by hosts and routers to decide **which network path a packet should follow**.

One interface can hold multiple IP addresses, and one host can have multiple interfaces. IP addresses can also change whenever a device switches networks. Never treat an IP address as the permanent serial number of a physical device.

### 2.3. Port: Service Endpoint Inside a Host

TCP and UDP use **source/destination ports** to distinguish communication endpoints on a host. For instance, a TCP connection might look like:

~~~text
Source IP:      192.168.10.20, port 53000
Destination IP: 203.0.113.80, port 443
Protocol:       TCP
~~~

Port `443` is commonly used for HTTPS; source port `53000` here is an example value chosen when creating the socket. **Routers forward primarily based on IP**, whereas NAT devices and firewalls may also inspect ports and protocols to handle sessions.

### 2.4. Domain Name: Application-Level Identifier

A name like `www.example.com` is a **domain name**, not a MAC or an IP. DNS can return one or multiple IP addresses for a service depending on records, caching, and policy. A DNS result does not open a network route by itself; after learning an IP, the host still needs **routing** and valid connectivity.

### 2.5. These Identifiers Can Change Independently

- Switching from Wi-Fi to cellular: the interface MAC and assigned IP can both differ.
- Server changes IP while keeping its hostname: clients can still connect via updated DNS subject to cache refresh.
- One server listening on many ports on the same IP: different services/endpoints remain separate.
- One public IP can represent multiple hosts behind NAT/load balancers, or one service can span multiple IPs.

Always state **which layer and which hop** an identifier belongs to.

## 3. What Is a LAN? Physical Proximity Is Not the Only Criterion

A **LAN (*Local Area Network*)** typically connects devices within a home, office, campus, or administrative site. Ethernet and Wi-Fi are the most common LAN link technologies.

~~~text
                Home / Office Network
                 ┌────────────────────┐
 Laptop ─ Wi-Fi ─┤ Access Point       │
                 └────────┬───────────┘
                          │ Ethernet
 Desktop ────────────── Switch ───────── Printer
                          │
                          v
                    Router / Gateway ── WAN/Internet
~~~

This topology can be implemented by **one integrated appliance** combining a Wi-Fi access point, multi-port switch, router, NAT, firewall, and sometimes a modem. Those components still have **distinct logical roles** even when housed inside a single plastic enclosure.

### 3.1. LANs and Broadcast Domains

In IPv4 Ethernet, a link-layer broadcast frame can reach all devices in the same broadcast domain depending on switch/VLAN settings. Ordinary routers **do not forward Ethernet broadcasts** into another IP network.

A **VLAN** typically defines a separate logical link domain over shared switching hardware; different VLANs usually require routing or an L3 mechanism to exchange IP packets. Still, do not assume "every LAN has only one subnet" or "every subnet maps 1-to-1 to one physical LAN": overlays, proxy ARP, multi-subnet L2 designs, and other topologies create richer relationships.

### 3.2. Wi-Fi Is an Access Link, Not "Another Internet"

A Wi-Fi device first associates with an access point to exchange frames over radio waves; the AP can **bridge** traffic onto wired Ethernet/LAN. VLAN policies, client isolation, and SSID configurations determine whether wireless clients can talk directly to one another.

Seeing a Wi-Fi signal icon on a phone **does not prove the Internet is working**: the AP may operate locally while the router lacks WAN connectivity, DNS is broken, or a firewall blocks access.

### 3.3. What Does a Switch Do?

A typical **Ethernet switch** learns source MAC addresses seen on each port and uses its MAC table to forward frames out the appropriate port:

~~~text
Switch MAC table (example)
02:00:00:00:10:20  → port 1 (laptop)
02:00:00:00:10:30  → port 2 (desktop)
02:00:00:00:10:40  → port 3 (printer)
~~~

If the destination belongs to the same VLAN and its port is known, the switch sends the frame solely out that port. For broadcast or unknown-unicast frames, the switch floods them within the VLAN domain per policy. Learned MAC entries age out over time.

A Layer 2 switch **does not inspect destination IP addresses to forward standard Ethernet frames**; an L3 switch may also integrate routing, which is an additional layer-3 role.

### 3.4. What Does a Router Do?

A **router** connects IP networks/routing domains and decides which outgoing interface and next hop to send **IP packets** to according to its routing table and policies. A router might have:

~~~text
LAN interface: 192.168.10.1/24
WAN interface: 198.51.100.25/24   (documentation address)
Default route: via 198.51.100.1   (illustrative ISP next-hop)
~~~

A router does not "forward the laptop's original Ethernet frame across the Internet"; it processes the IP packet, looks up a route, updates fields such as TTL, and encapsulates it for the outgoing link. If NAT or firewalling is configured, it also performs those transformations/checks.

### 3.5. Modem/ONT, Router, and Access Point Are Not the Same Concept

- **Modem/ONT**: interfaces the customer premises with the ISP's physical/access transmission medium (coax, fiber, DSL, etc.) at the appropriate layers.
- **Router**: forwards IP packets between networks.
- **Access point**: provides wireless Wi-Fi access, usually bridged into a wired network.
- **Switch**: forwards frames within a link domain.
- **Firewall**: enforces allow/deny policies based on network headers or connection context.
- **Gateway**: context-dependent term; in host configuration, usually refers to the **default gateway** for traffic leaving directly connected networks.

A retail "Wi-Fi router" often combines several of these roles; always distinguish the **function** rather than assuming one physical box has only one role.

## 4. IPv4, Subnet Masks, and CIDR: How Hosts Tell Near from Far

A 32-bit IPv4 address is commonly written as four decimal numbers from 0 to 255. The **prefix length** states how many leading bits form the network prefix in routing.

Example:

~~~text
Host IP:        192.168.10.20
CIDR:           192.168.10.20/24
Subnet mask:    255.255.255.0
Network:        192.168.10.0/24
IPv4 broadcast: 192.168.10.255   (for a conventional /24 IPv4 subnet)
~~~

With `/24`, the first 24 bits are the network portion, leaving 8 host bits. The prefix `192.168.10.0/24` spans 256 addresses from `192.168.10.0` to `192.168.10.255`. In a conventional `/24` subnet, the network address and directed broadcast are normally reserved rather than assigned to unicast hosts, leaving `192.168.10.1` through `192.168.10.254` usable per policy; this **is not a universal rule for every prefix** (notably `/31` point-to-point links and `/32` host routes).

### 4.1. Why Are Subnet Masks Needed?

A standalone IP does not tell a host which addresses are **on-link**. A host configured with `192.168.10.20/24` treats `192.168.10.50` as part of its connected prefix, whereas `192.168.11.50` lies outside it.

In a simple model:

~~~text
Host: 192.168.10.20/24
Target A: 192.168.10.50 → same connected prefix → send directly to neighbor
Target B: 192.168.11.50 → different prefix → consult other routes / default gateway
~~~

However, hosts **do not rely solely on a naive prefix comparison in every situation**: routing tables can contain host routes, special routes, multiple interfaces, policy routing, virtual networks, or point-to-point links. The exact mechanism is a **routing table lookup**, which usually includes connected routes derived from interface configuration.

### 4.2. Bitwise AND to Find the Network Address

In IPv4:

\[
\text{network address}=\text{IPv4 address}\;\mathrm{AND}\;\text{subnet mask}.
\]

Last-byte example:

~~~text
IPv4:       192.168.10.20   = ... 00010100
Mask /24:   255.255.255.0   = ... 00000000
AND:        192.168.10.0    = ... 00000000
~~~

With `/26`, the mask is `255.255.255.192`, dividing the final octet into blocks of 64 addresses: `.0–.63`, `.64–.127`, `.128–.191`, `.192–.255`.

Thus `192.168.10.70/26` belongs to `192.168.10.64/26`, not `192.168.10.0/26`.

### 4.3. Checking IPv4 Networks with Python

~~~python
from ipaddress import ip_address, ip_network

net = ip_network("192.168.10.20/24", strict=False)
assert str(net) == "192.168.10.0/24"
assert str(net.netmask) == "255.255.255.0"

assert ip_address("192.168.10.50") in net
assert ip_address("192.168.11.50") not in net

smaller = ip_network("192.168.10.70/26", strict=False)
assert str(smaller) == "192.168.10.64/26"
assert ip_address("192.168.10.100") in smaller
assert ip_address("192.168.10.30") not in smaller
~~~

This snippet demonstrates **address set membership**, without configuring any NIC, sending packets, inspecting kernel routes, or checking whether a host is online.

### 4.4. Longer Prefix Means Smaller Block

In IPv4, `/25` contains fewer addresses than `/24`, and `/26` fewer than `/25`. This describes **address block size**, not link speed or guaranteed device count.

| IPv4 Prefix | Addresses in Block | Example Network |
|---|---:|---|
| /24 | 256 | `192.168.10.0/24` |
| /25 | 128 | `192.168.10.0/25` |
| /26 | 64 | `192.168.10.64/26` |
| /30 | 4 | `192.168.10.0/30` |
| /31 | 2 | `192.168.10.0/31`, used for point-to-point links under applicable rules |
| /32 | 1 | `192.168.10.20/32`, single host address |

The block size for IPv4 prefix `/p` is \(2^{32-p}\). Never apply "subtract 2 hosts" blindly to `/31` or `/32`; usable addresses depend on link type and policy.

## 5. Private Addresses, Global Addresses, and the Default Gateway

### 5.1. Private IPv4 Ranges

Three classic RFC 1918 private ranges:

| Range | Address Span |
|---|---|
| `10.0.0.0/8` | 10.0.0.0 to 10.255.255.255 |
| `172.16.0.0/12` | 172.16.0.0 to 172.31.255.255 |
| `192.168.0.0/16` | 192.168.0.0 to 192.168.255.255 |

These addresses serve internal networks; ordinary public Internet carriers do not globally route private prefixes as publicly reachable destinations. Separate private networks **can reuse `192.168.1.10`**, because their routing scopes are isolated; if two overlapping private networks must connect, renumbering or translation is required.

Private addresses **are not automatically encrypted or safe**. "Private" refers to routing/allocation scope, not confidentiality against attackers on the same network.

### 5.2. What Is a Default Gateway?

A host may have specific routes to internal networks plus a **default route** for destinations matching no more specific route. In IPv4, the default prefix is `0.0.0.0/0`.

~~~text
Host 192.168.10.20/24
- 192.168.10.0/24  → on-link via Wi-Fi
- 0.0.0.0/0        → next-hop 192.168.10.1 via Wi-Fi
~~~

When sending to `203.0.113.80`, the host picks the default route and uses the link layer to hand the packet to **router `192.168.10.1`**. The final destination IP **remains `203.0.113.80`**; the LAN destination MAC is the gateway's MAC (or appropriate link address).

### 5.3. The Gateway Must Be Reachable on the Next Hop

If a host with `192.168.10.20/24` has its default gateway set to `192.168.99.1` without an on-link route to `192.168.99.1`, it cannot normally use that address as a valid LAN next hop. The OS may reject the route or require special interface routing.

Transmission requires a **resolvable/reachable next hop on the appropriate link**, not merely typing any number into a "Gateway" box.

### 5.4. Local Communication Works Without a Default Gateway

If two machines in the same subnet/L2 segment have direct routes and policy permits, they can exchange IP traffic **without a router handling each packet**. Missing a default gateway primarily breaks communication beyond local routes. Exceptions include LAN client isolation, separate VLANs, host firewalls, or special L3 topologies.

### 5.5. Default Gateway Does Not Mean NAT

A default gateway determines a packet's **next hop**; NAT rewrites address/port fields per policy. A router can route **without NAT**, and a NAT device typically routes packets too, yet they are **two separate functions**.

Because home IPv4 routers perform both, learners sometimes mistakenly assume "every router rewrites source IP"—which is false.

## 6. Delivering to Link Neighbors: ARP and Neighbor Discovery

After a route lookup, the host knows the **outgoing interface** and **next-hop IP address**. On IPv4 Ethernet, it also needs the **destination MAC address** to build a link frame. That is ARP's job.

### 6.1. Which Question Does ARP Answer?

Suppose:

~~~text
Laptop H:
  IPv4: 192.168.10.20/24
  MAC:  02:00:00:00:10:20

Gateway R1 on the same LAN:
  IPv4: 192.168.10.1/24
  MAC:  02:00:00:00:10:01
~~~

Laptop H wants to send an IP packet to `203.0.113.80`. Using its default route, H forwards via `192.168.10.1`. It needs the **MAC of `192.168.10.1`**, not the MAC of the distant Internet server.

**ARP (*Address Resolution Protocol*)** works conceptually as follows:

1. H checks its neighbor/ARP cache for a valid `192.168.10.1 -> MAC` mapping.
2. If absent, H broadcasts an **ARP Request** on the link: "Who has IPv4 `192.168.10.1`? Tell `192.168.10.20`."
3. Router R1 owns that IP on the link and returns an **ARP Reply** with its interface MAC.
4. H caches the mapping temporarily and sends the Ethernet frame with **destination MAC = R1's MAC** while **packet destination IP remains `203.0.113.80`**.

~~~text
ARP Request:
 Ethernet dst = ff:ff:ff:ff:ff:ff   (broadcast)
 Sender IPv4  = 192.168.10.20
 Target IPv4  = 192.168.10.1

ARP Reply:
 Sender IPv4  = 192.168.10.1
 Sender MAC   = 02:00:00:00:10:01

Resolved first-hop packet:
 Ethernet src = 02:00:00:00:10:20
 Ethernet dst = 02:00:00:00:10:01
 IPv4 src     = 192.168.10.20
 IPv4 dst     = 203.0.113.80
~~~

Here, H **never broadcasts an ARP request asking for the MAC of `203.0.113.80`**, because that destination lies outside its connected prefix and the route points to the gateway. Each downstream router resolves the MAC for its *own next hop*.

### 6.2. ARP Operates Within a Single Link Domain

Ethernet broadcast ARP requests are not forwarded across the Internet by normal routers. If a target device is not on the local link domain, H cannot "ARP across multiple routers." Routing must pick a reachable next hop on the link.

Not every IP link is Ethernet; on point-to-point links or tunnels, link addressing may not use Ethernet ARP at all.

### 6.3. ARP Cache and MAC Changes

IP-to-MAC mappings are cached to avoid resolving on every packet. Entries have lifetimes, neighbor states, and refresh mechanisms. If a gateway is swapped, a machine moves switch ports, or a MAC changes, caches update according to OS policy.

Never treat "an entry exists in the ARP cache" as proof the target host is currently healthy or online. Entries can be stale, and CLI output has scope limits.

### 6.4. ARP Spoofing and LAN Security

On unprotected LANs, a malicious node can emit forged ARP replies to hijack frames toward itself (*ARP spoofing/poisoning*). This illustrates that **sharing a LAN does not guarantee authenticity** of IP-MAC bindings. Managed networks employ source validation, switch protections, segmentation, and upper-layer protocols like TLS to mitigate risk.

TLS protects application confidentiality and server identity per contract, yet it cannot replace LAN access policies or prevent all denial-of-service attacks.

### 6.5. IPv6 Does Not Use ARP

In IPv6, neighbor resolution and router discovery use the **Neighbor Discovery Protocol (NDP)** built over **ICMPv6**.

Key messages include:

- **Neighbor Solicitation (NS)**: resolves a neighbor's link-layer address or probes reachability.
- **Neighbor Advertisement (NA)**: replies with or announces neighbor information.
- **Router Solicitation (RS)** and **Router Advertisement (RA)**: help hosts discover routers and prefix/configuration parameters.
- **Duplicate Address Detection (DAD)**: checks for address collisions on a link before using an address per NDP rules.

NDP typically uses **IPv6 multicast** rather than IPv4 ARP broadcast. It still carries spoofing/rogue-RA risks on unguarded LANs, requiring switch protections and appropriate policies.

### 6.6. IP-Layer Neighbors Need Not Be Physically Adjacent

"Neighbor" in ARP/NDP means **reachable across the configured on-link/L2 domain**, not sitting two meters apart. An Ethernet LAN can span multiple switches and fiber links; a VLAN can span complex infrastructure. What matters is the **L2 boundary and routing table**, not physical distance alone.

## 7. How Do Routers Forward Packets?

Routers typically operate at the **IP layer**, forwarding packets based on destination IP, forwarding tables, and configured policies. The walk-through below describes **typical IPv4 unicast forwarding**, omitting multicast, tunneling, policy routing, MPLS, and hardware offloads.

### 7.1. A Basic Forwarding Step

When R1 receives an Ethernet frame from H:

1. **Receive frame and check link validity:** is the frame addressed to the router interface per link rules, and is its checksum valid?
2. **Extract IP packet:** inspect destination IP, TTL, and required header fields.
3. **Policy/forwarding checks:** is forwarding permitted, or blocked by ACL/firewall rules?
4. **Forwarding-table lookup:** find the best matching route to the destination IP; identify outgoing interface and next hop.
5. **IP forwarding updates:** decrement IPv4 TTL; if expired, drop and optionally send ICMP Time Exceeded.
6. **Configured processing:** apply NAT, QoS, fragmentation/path MTU checks, tunneling, or policy rules.
7. **Resolve outbound neighbor:** determine the link address/MAC of the next hop on the outgoing interface.
8. **Encapsulate in a new frame:** source MAC = router's outgoing interface, destination MAC = next hop's MAC; transmit onto the wire.

Exact ordering of NAT, firewalls, and forwarding hooks varies by OS/router platform. This sequence is a **conceptual model**, not a guarantee of hook order across all implementations.

### 7.2. MAC Changes per Hop, IP Usually Travels End to End

Without NAT, tunneling, or special rewriting, unicast IP packets traversing routers preserve **source IP and destination IP**; TTL/hop limit decrements at each forwarding router, and IPv4 header checksums update accordingly.

On the next Ethernet hop, **source and destination MAC belong to the two interfaces on that link**. Routers never carry the laptop's MAC unchanged across every network.

~~~text
Link H → R1:
 Frame MAC: H → R1-LAN
 Packet IP: H-IP → Server-IP

Link R1 → R2:
 Frame MAC: R1-WAN → R2
 Packet IP: H-IP → Server-IP     (if no NAT)

Link R2 → R3:
 Frame MAC: R2 → R3
 Packet IP: H-IP → Server-IP     (if no NAT)
~~~

If NAT runs on R1, source IP/port may change at R1, but **subsequent intermediate routers do not automatically rewrite source IP on every hop**.

### 7.3. TTL/Hop Limit Prevents Infinite Forwarding Loops

IPv4 uses **Time To Live (TTL)**; IPv6 uses **Hop Limit**. During normal forwarding, each L3 router decrements this counter; if it reaches zero before forwarding, the packet is dropped and an ICMP notice may be sent back.

Example starting with TTL = 64:

~~~text
Host H sends      TTL 64
R1 forwards       TTL 63
R2 forwards       TTL 62
R3 forwards       TTL 61
Server receives   TTL 61   (assuming exactly 3 routers forwarded it)
~~~

A pure **Layer 2 switch** forwarding ordinary Ethernet frames **does not decrement IPv4 TTL** because it does not cross IP routing boundaries. An L3 switch acting as a router does decrement TTL when routing.

In modern forwarding semantics, TTL/Hop Limit counts router hops, not geographic distance or elapsed wall-clock seconds.

### 7.4. Routers Do Not Guarantee Delivery

Routes can break, interfaces can drop, queues can overflow, firewalls can block, TTL can expire, MTUs can mismatch, or next hops can fail. IP best-effort forwarding **never promises guaranteed, ordered, or single-copy delivery**.

Transport protocols like TCP layer reliability atop IP under their own contracts without magically turning the underlying network into a lossless wire.

### 7.5. Sending to a Router Does Not Make the Router the Destination IP

In a packet bound for a distant server:

~~~text
Ethernet destination: gateway R1's MAC
IP destination:       remote server's IP
~~~

Router R1 is only the **next hop on the current link**, not the HTTPS application endpoint. Confusing the two is a classic beginner pitfall.

### 7.6. When No Route Exists

If no valid route matches, a host or router cannot forward the packet. It drops the packet and may emit ICMP Destination Unreachable if permitted; firewalls or rate-limiting policies may suppress those replies.

"No ICMP error received" **never proves the path works**. Filters can silence ICMP notices.

## 8. Routing Tables and Longest-Prefix Match

### 8.1. An Illustrative Routing Table

On router R2, suppose we have:

| Destination Prefix | Next-Hop | Meaning |
|---|---|---|
| `192.0.2.0/30` | On-link interface 2 | Direct transit link |
| `198.51.100.0/24` | On-link interface 1 | WAN link connecting R1 |
| `203.0.113.0/24` | `192.0.2.2` | Server subnet via R3 |
| `0.0.0.0/0` | Another upstream router | Default route for remaining destinations |

These are **sample documentation prefixes**. For each packet, the router inspects destination IP, matches routes, and picks the corresponding next hop/interface.

### 8.2. Longest-Prefix Match

If multiple routes contain the destination IP, standard IP forwarding picks the **longest matching prefix** (most specific route) before other tie-breakers or policies.

Example:

~~~text
10.0.0.0/8      → gateway A
10.42.0.0/16    → gateway B
10.42.7.0/24    → gateway C
0.0.0.0/0       → gateway D

Dest 10.42.7.99 → /24 (gateway C)
Dest 10.42.9.10 → /16 (gateway B)
Dest 10.1.2.3   → /8  (gateway A)
Dest 8.8.8.8    → /0  (gateway D)
~~~

Notice this is **not "pick lowest metric across all matching routes."** Prefix specificity comes first in normal forwarding; route preference, metrics, and policies resolve route installation or equal-prefix ties.

### 8.3. Python Simulation of Longest-Prefix Match

~~~python
from ipaddress import ip_address, ip_network

routes = [
    ("0.0.0.0/0", "gateway D"),
    ("10.0.0.0/8", "gateway A"),
    ("10.42.0.0/16", "gateway B"),
    ("10.42.7.0/24", "gateway C"),
]

def lookup(destination: str) -> str | None:
    dest = ip_address(destination)
    matches = [
        (ip_network(prefix), gateway)
        for prefix, gateway in routes
        if dest in ip_network(prefix)
    ]
    if not matches:
        return None
    network, gateway = max(matches, key=lambda item: item[0].prefixlen)
    return gateway

assert lookup("10.42.7.99") == "gateway C"
assert lookup("10.42.9.10") == "gateway B"
assert lookup("10.1.2.3") == "gateway A"
assert lookup("8.8.8.8") == "gateway D"
~~~

This snippet intentionally illustrates **tie-free IPv4 longest-prefix match**. It does not model route preferences, equal-cost multipath (ECMP), policy routing, interface link state, recursive next-hop resolution, or IPv6. Real routers use specialized trie/FIB data structures rather than scanning a Python list per packet.

### 8.4. Connected, Static, and Dynamic Routes

- **Connected route:** derived automatically from an active interface's configured on-link prefix per OS behavior.
- **Static route:** manually configured destination, next-hop/interface, and attributes.
- **Dynamic route:** learned via routing protocols exchanged between routers to populate routing tables.
- **Default route:** a `/0` route used only when no more specific route matches.

Typical end hosts hold connected routes and a default route learned from DHCP/Router Advertisement or static config. ISP routers carry vast numbers of prefixes and complex policies.

### 8.5. Forward Route and Return Route

Useful end-to-end communication generally requires **both directions**:

~~~text
H → R1 → R2 → Server       (request)
H ← R1 ← R2 ← Server       (response)
~~~

Forward and return paths do not have to cross the exact same physical routers; the Internet frequently routes **asymmetrically (*asymmetric routing*)**. Yet if the server or intermediate routers **lack a valid route back to the source IP** (or NAT state mismatches), clients receive no reply even though requests arrived.

Specifically, adding a static route on one side **never creates the reverse route automatically**. Always check return paths and policies when debugging.

### 8.6. Metrics and Policy-Based Routing

Real routers also consider:

- Administrative distance / route preference and protocol metrics.
- Interface up/down and neighbor reachability state.
- ECMP or flow hashing across multiple equal-cost next hops.
- Policy routing by source address, protocol, separate tables, or VRF.
- ACLs, firewalls, tunnels/VPNs, and traffic engineering.

Hence, "fewest router hops" **is not guaranteed to be the chosen path**. A longer path satisfying policy or cost constraints may be preferred.

## 9. Tracing a Complete Packet Across Multiple Networks

Consider a **purely hypothetical diagram** using documentation prefixes rather than live Internet hosts:

~~~text
                      Home Network: 192.168.10.0/24
 H (Laptop)
 IP 192.168.10.20
 MAC H: 02:00:00:00:10:20
      │
      │ Ethernet/Wi-Fi via AP/switch (L2)
      v
 R1 (Home router, NAT)
 LAN: 192.168.10.1   MAC R1-L: 02:00:00:00:10:01
 WAN: 198.51.100.25  MAC R1-W: 02:00:00:00:20:25
      │
      │ 198.51.100.0/24 (illustrative WAN link)
      v
 R2 (ISP)
 A: 198.51.100.1     MAC R2-A: 02:00:00:00:20:01
 B: 192.0.2.1        MAC R2-B: 02:00:00:00:30:01
      │
      │ 192.0.2.0/30 (point-to-point transit)
      v
 R3 (Router to destination network)
 A: 192.0.2.2        MAC R3-A: 02:00:00:00:30:02
 B: 203.0.113.1      MAC R3-B: 02:00:00:00:40:01
      │
      │ 203.0.113.0/24
      v
 S (Web server)
 IP 203.0.113.80     MAC S: 02:00:00:00:40:80
 TCP port 443
~~~

**Assumed configuration:** H uses gateway R1; R1 has a default route via R2; R2 has a route for `203.0.113.0/24` via R3; R3 has a connected route to the server subnet. R1 performs **source NAT/PAT** on outbound traffic and tracks state for return packets to H. R2 and R3 do not NAT this flow. Firewalls and the server allow the connection.

### 9.1. Step 1 — Application Knows Destination IP

Suppose via DNS or config, the application connects to `203.0.113.80:443`. H's socket picks source IP `192.168.10.20` and hypothetical ephemeral source port `53000`.

~~~text
L4: TCP 192.168.10.20:53000 → 203.0.113.80:443
L3: IPv4 src 192.168.10.20, dst 203.0.113.80, TTL 64
~~~

No Ethernet frame exists on the wire yet before resolving the next hop and link address.

### 9.2. Step 2 — H Looks Up Route and ARPs for R1

Seeing the target is outside connected `192.168.10.0/24`, H chooses default gateway `192.168.10.1`. If not cached, H ARPs for R1 and learns MAC `02:00:00:00:10:01`.

~~~text
Hop H → R1:
 Ethernet src = 02:00:00:00:10:20
 Ethernet dst = 02:00:00:00:10:01
 IPv4 src     = 192.168.10.20
 IPv4 dst     = 203.0.113.80
 TCP          = 53000 → 443
 TTL          = 64 before R1 forwards
~~~

The AP/switch forwards the frame across L2 ports without choosing Internet routes or decrementing TTL.

### 9.3. Step 3 — R1 Forwards and Performs NAT

R1 receives the packet, applies policy, selects its default route via R2, and creates a PAT mapping:

~~~text
Inside (before NAT): 192.168.10.20:53000
Outside (after NAT): 198.51.100.25:40001
Destination:         203.0.113.80:443
Protocol:            TCP
~~~

R1 decrements TTL while forwarding and builds a new WAN frame:

~~~text
Hop R1 → R2:
 Ethernet src = 02:00:00:00:20:25
 Ethernet dst = 02:00:00:00:20:01
 IPv4 src     = 198.51.100.25    (SNAT applied)
 IPv4 dst     = 203.0.113.80
 TCP          = 40001 → 443
 TTL          = 63
~~~

**Key point:** R1 rewrote source IP/port because **NAT is configured there**, not because routing changes source IPs at every router.

### 9.4. Step 4 — R2 Routes Toward the Server Network

R2 receives the packet for `203.0.113.80`, matches route `203.0.113.0/24` via `192.0.2.2` on its transit link, decrements TTL, and builds a new frame:

~~~text
Hop R2 → R3:
 Ethernet src = 02:00:00:00:30:01
 Ethernet dst = 02:00:00:00:30:02
 IPv4 src     = 198.51.100.25
 IPv4 dst     = 203.0.113.80
 TCP          = 40001 → 443
 TTL          = 62
~~~

R2 **knows nothing about laptop H's MAC** back in the home LAN. It only needs the next-hop MAC on link R2->R3.

### 9.5. Step 5 — R3 Delivers Into the Server Subnet

R3 has connected route `203.0.113.0/24`, resolves server S's MAC, and sends the final frame:

~~~text
Hop R3 → S:
 Ethernet src = 02:00:00:00:40:01
 Ethernet dst = 02:00:00:00:40:80
 IPv4 src     = 198.51.100.25
 IPv4 dst     = 203.0.113.80
 TCP          = 40001 → 443
 TTL          = 61
~~~

S receives the packet addressed to its own IP, and its TCP stack delivers it to the port 443 listener/connection. S observes source IP **`198.51.100.25`**, not H's `192.168.10.20`, because R1 performed source NAT.

### 9.6. Step 6 — Return Traffic

S replies to:

~~~text
IPv4 src = 203.0.113.80
IPv4 dst = 198.51.100.25
TCP      = 443 → 40001
~~~

The reply routes through R3 and R2 back to R1 along return routes/policies. R1 looks up its **NAT connection state**, recognizes external port 40001 belongs to H's flow, translates the destination back to `192.168.10.20:53000`, and forwards it onto the LAN.

**Without valid NAT state** or if a firewall blocks return traffic, the client times out. Conversely, having valid NAT state does not prevent drops elsewhere on the path.

### 9.7. Per-Hop Changes Summary Table

| Hop | Source MAC → Dest MAC | Source IP → Dest IP | Source TCP → Dest TCP | Example TTL |
|---|---|---|---|---:|
| H → R1 | H → R1-L | 192.168.10.20 → 203.0.113.80 | 53000 → 443 | 64 |
| R1 → R2 | R1-W → R2-A | **198.51.100.25** → 203.0.113.80 | **40001** → 443 | 63 |
| R2 → R3 | R2-B → R3-A | 198.51.100.25 → 203.0.113.80 | 40001 → 443 | 62 |
| R3 → S | R3-B → S | 198.51.100.25 → 203.0.113.80 | 40001 → 443 | 61 |

This table proves three facts: **MAC addresses change per hop**, **destination IP stays intact here without destination NAT**, and **source IP/port change only at the configured NAT gateway**. TTL decrements across the three L3 routers, never at L2 switches/APs.

### 9.8. Changing Assumptions to Test Understanding

If R1 **did not perform NAT** and H's network had a globally routable prefix within the environment, the source IP could remain unchanged across every router. If R1 used a VPN tunnel, outer and inner headers would differ. If the server sat behind a load balancer performing destination NAT or proxying, the destination IP seen by the backend app could differ. Always state your **assumptions** before claiming which fields stay invariant.

## 10. NAT and PAT: Why Many Machines Share One Public IPv4

In residential IPv4 networks, many hosts hold private addresses like `192.168.10.20` and `192.168.10.30` while reaching the Internet through **one or a few WAN addresses**. The standard mechanism is **NAT (*Network Address Translation*)**, specifically **PAT/NAPT** (translating addresses *and ports*).

### 10.1. Source NAT and Port Mapping

~~~text
Host H1: 192.168.10.20:53000 ─┐
                              ├─ R1 WAN 198.51.100.25 ──> Server:443
Host H2: 192.168.10.30:53000 ─┘

NAT state at R1:
TCP 192.168.10.20:53000 ↔ 198.51.100.25:40001
TCP 192.168.10.30:53000 ↔ 198.51.100.25:40002
~~~

Even when both hosts use source port 53000, the router picks distinct external ports to disambiguate flows. Exact mapping rules also depend on destination, protocol, NAT variant, timers, and policy. When replies return to `198.51.100.25:40001`, R1 delivers to H1; `40002` delivers to H2 via connection state.

### 10.2. NAT Is Not a Firewall

NAT **rewrites addresses/ports**; a firewall **decides whether packets/flows are permitted**. They often live in the same router, yet they are not the same thing:

- NAT neither encrypts payloads nor authenticates sources.
- Firewalls can filter traffic that **does not use NAT**.
- Overly permissive NAT rules can still expose services unintentionally.
- Private IP addresses create zero access control between devices on the same LAN.
- Many home routers rely on a stateful firewall alongside NAT to allow replies matching outbound sessions.

### 10.3. Port Forwarding and CGNAT

To allow external clients to reach an internal service, a hypothetical forwarding rule:

~~~text
WAN 198.51.100.25:8443 ──DNAT──> 192.168.10.40:443
~~~

Also requires firewall rules, valid return routing, a listening server, and proper security configuration. If the ISP operates **carrier-grade NAT (CGNAT)**, the home router receives a non-public WAN address shared behind upstream ISP NAT; configuring port forwarding on the home router alone **will not allow arbitrary external Internet inbound connections**. Check actual WAN addressing/ISP policies or use authorized connectivity alternatives.

### 10.4. NAT State and Timeouts

NAT/PAT maintains state entries with finite lifetimes. Timeouts, router reboots, WAN IP changes, or path shifts can invalidate existing mappings. Applications need proper timeouts, reconnects, and retries; packets arriving for expired ports/states are dropped.

### 10.5. Routing Works Without NAT

IP routing **does not require every router to run NAT**. Networks with properly routed addresses forward packets across routers without altering source or destination IPs. NAT became ubiquitous in IPv4 out of address scarcity and operational patterns, not as an intrinsic law of IP.

IPv6 provides a vastly larger address space enabling globally routable addresses across many hosts without shared-IPv4-style NAT. **No NAT does not mean no firewall needed.**

## 11. From Domain Name to Connection: DNS, TCP, TLS, and HTTP

Routing answers "where does a packet to this IP go next?", whereas applications usually begin with a **URL/hostname**.

### 11.1. Typical Stages of an HTTPS Request

~~~text
Enter https://www.example.com/
       ↓
Resolver/cache/DNS → A and/or AAAA
       ↓
Host picks IP, looks up route to that IP
       ↓
ARP/NDP resolves next hop on current link
       ↓
Transport connection (e.g., TCP port 443)
       ↓
TLS handshake, certificate/hostname verification
       ↓
HTTP request → HTTP response
~~~

This outlines HTTPS over **TCP** (HTTP/1.1, HTTP/2). **HTTP/3 uses QUIC over UDP** with its own connection/security handshake. DNS answers may be cached, so not every page load issues a fresh DNS query.

### 11.2. DNS Does Not Route IP Packets

DNS primarily **resolves names** per records and resolver policy. Intermediate unicast IP routers **do not inspect website hostnames** to pick routes for destination IPs. A host may ping an IP fine while hostname access fails due to DNS; conversely, DNS returning the right IP can still fail due to routes, firewalls, or server outages.

One hostname can yield multiple A/AAAA records; CDNs and load balancers may return different endpoints dynamically. Never assume a hostname always maps to one fixed physical server.

### 11.3. TCP and Ports

TCP tracks connections by endpoint tuples (IP addresses, ports, protocol). It handles connection setup, acknowledgments, sequence numbers, retransmissions, flow control, and congestion control—all operating **over an IP network that can drop, delay, and reorder packets**.

UDP sends port-addressed datagrams without built-in TCP reliability or ordering. Protocols layered atop UDP such as QUIC implement their own reliability and congestion control. Whether TCP or UDP is used, IP packets still require **routing to reach the destination**.

### 11.4. TLS Protects Content Without Replacing Routing

TLS provides confidentiality, integrity, and certificate/hostname server authentication under configured trust policies. It does not erase the IP metadata routers need to forward packets. When a proxy, CDN, or load balancer terminates TLS and opens a backend link to the origin, the **TLS termination endpoint** differs from the final origin server—never assume a domain name guarantees a direct TCP/TLS session to the origin process.

### 11.5. Diagnostic Sequence When a Browser Fails

1. Did the domain resolve properly, and are caches/records accurate?
2. Was IPv4 or IPv6 selected?
3. Does the host have valid routes and neighbor reachability?
4. Did TCP/QUIC connect, and is the target port listening?
5. Did the TLS handshake, certificate chain, and SNI/hostname check succeed?
6. What HTTP response or status code came back?

**"Ping works" never proves HTTPS works**, because ICMP, TCP/UDP, and applications follow separate policies and processes.

## 12. DHCP, VLANs, and LAN Segmentation

### 12.1. DHCP Provisions Host Network Configuration

In IPv4, **DHCP** commonly supplies an IP address, subnet mask/prefix, default gateway, DNS resolvers, and additional options. The classic DHCPv4 exchange follows DORA:

~~~text
Client                            DHCP server
  │ Discover                         │
  ├──────────────────────────────────>│
  │<──────────────────────────────────┤ Offer
  │ Request                          │
  ├──────────────────────────────────>│
  │<──────────────────────────────────┤ ACK
~~~

Initial DHCPv4 broadcasts typically require a **DHCP relay** if the server sits on another subnet; renewals follow unicast paths. DHCP **is not a router or DNS server**, even though it tells hosts which gateway and DNS addresses to use.

### 12.2. Conflicting Prefix Configurations

~~~text
H1: 192.168.10.20/24
H2: 192.168.11.30/24
~~~

Even when plugged into the same switch/VLAN, these two hosts sit in different IP subnets as configured; they normally need **L3 routing** rather than L2 switching alone to communicate. If one host is misconfigured with `/16`, it may treat the other as on-link and ARP directly while the peer considers the return IP off-subnet. Asymmetric prefix masks cause confusing one-way or broken connectivity.

### 12.3. VLANs Are L2 Segmentation

**VLANs** on switches create isolated logical broadcast domains:

~~~text
VLAN 10: Staff          192.168.10.0/24
VLAN 20: Guest          192.168.20.0/24
VLAN 30: Printers       192.168.30.0/24
~~~

Matching VLAN IDs to the third IP octet is merely an administrative convention, not a requirement. VLANs operate at L2; IP subnets operate at L3. Multiple subnets can share a VLAN, or overlays can create more complex mappings.

For a client in VLAN 10 to reach a printer in VLAN 30 in a typical setup, **inter-VLAN routing** via a router or L3 switch—along with appropriate firewalls/ACLs—is required.

### 12.4. Access Ports, Trunks, and Inter-VLAN Gateways

- **Access port** typically attaches an endpoint device to a single VLAN.
- **Trunk port** carries multiple VLANs over one link using 802.1Q tagging and VLAN policies.
- **Router-on-a-stick** routes across multiple VLANs using subinterfaces on a trunk.
- **L3 switch** uses Switched Virtual Interfaces (SVIs) as gateways for each VLAN subnet.

A network can have `192.168.10.1` as VLAN 10's gateway and `192.168.20.1` as VLAN 20's gateway, even when both logical gateways live on the **same physical box**.

### 12.5. Segmentation Does Not Automatically Create a Firewall

VLANs separate broadcast domains; traffic **routed between VLANs** must still be restricted by ACLs or firewall rules if isolation is desired. Guest Wi-Fi and corporate networks can share APs and switches while relying on VLAN/subnet isolation plus ACLs. Never assume VLAN separation alone blocks traffic if an inter-VLAN router permits forwarding between them.

## 13. IPv6: Larger Addresses, Different Neighbor Discovery, Still Routing

### 13.1. IPv6 Addressing

IPv6 uses **128-bit** addresses. Example:

~~~text
2001:db8:10:1::20/64
~~~

The `2001:db8::/32` block is reserved for documentation. IPv6 is written in hexadecimal groups and supports zero compression with `::` per standard rules.

| Type | Prefix / Example | General Scope |
|---|---|---|
| Global unicast | Various prefixes within `2000::/3` | Allocated for global Internet routing per policy |
| Link-local | `fe80::/10` | Single-link communication, NDP, router next hops |
| Unique local | `fc00::/7`, commonly `fdxx:...` | Internal/local addressing by design |
| Loopback | `::1/128` | Host self-address |
| Unspecified | `::/128` | Represents an unassigned/unspecified address |

Not **every address inside `2000::/3` is globally routed on the public Internet**; actual allocations, documentation ranges, and filtering determine reachability.

### 13.2. IPv6 Does Not Use ARP or IPv6 Broadcast

IPv6 uses **ICMPv6 Neighbor Discovery** for neighbor address resolution, router discovery, and link-local coordination. NDP uses targeted multicast rather than IPv4 broadcast ARP. Rogue RA/NDP spoofing risks still exist if LAN protections are missing.

### 13.3. SLAAC and DHCPv6

With **SLAAC**, a host derives addresses from Router Advertisement prefixes and interface IDs. DHCPv6 can provide additional configuration or stateful addresses; the two can coexist. Notably, an IPv6 default router is normally learned from RAs, **not via a DHCPv6 default-gateway option** as in DHCPv4.

### 13.4. IPv6 Gateways Can Be Link-Local

~~~text
Host:             2001:db8:10:1::20/64
Next-hop router:  fe80::1%eth0     (link-local address with interface/zone)
Default prefix:   ::/0
~~~

A host with a global IPv6 address commonly uses the router's **link-local address** as its default next hop; the router does not strictly require a global IP on the LAN just for hosts to route through it. The host still uses NDP to resolve the next hop's link-layer MAC.

### 13.5. IPv6 Routers Still Use Longest-Prefix Match

IPv6 routers match routes by prefix/policy, decrement **Hop Limit**, forward toward the next hop, and run NDP on Ethernet links. Routers do not rewrite IPv6 source/destination addresses simply by forwarding. IPv6 normally **does not need NAT** to put many hosts on global addresses, yet routing, firewalls, return paths, and access controls remain necessary.

### 13.6. Dual-Stack and Single-Family Failures

A host can run IPv4 and IPv6 side by side (**dual-stack**). DNS can return both A and AAAA records; the client picks and attempts endpoints per policy. If a site works over IPv4 but fails over IPv6, debug **IPv6 routes, neighbor discovery, IPv6 firewalls, AAAA records, and IPv6 PMTUD** separately rather than assuming both address families fail identically.

### 13.7. Do Not Apply IPv4 Host Math to IPv6

IPv6 LANs commonly use `/64` prefixes for SLAAC, though not every IPv6 prefix must be `/64`. IPv6 has no traditional IPv4 `/24` network/broadcast host reservation rule; never apply "block size minus 2" blindly to IPv6.

## 14. WAN and the Internet: Many Organizations' Networks Together

The Internet is a **network of networks**. Hosts and home routers only know nearby routes; traversing ISPs and external organizations relies on each router's routing table/policy and route-exchange protocols.

### 14.1. WAN and ISPs

A **WAN (*Wide Area Network*)** connects distant sites or networks. Traffic from a LAN to an external service might traverse:

~~~text
LAN → Home router → ISP access → ISP backbone
    → peering/transit → target network → data center → server
~~~

This is an **illustrative path**, not a mandatory chain. CDNs serve content near users; VPNs encapsulate traffic through tunnels; ISPs peer directly without intermediate transit ASes.

### 14.2. Autonomous Systems

An **Autonomous System (AS)** is a collection of IP prefixes/networks under a unified routing policy and administration, identified by an AS number in inter-domain routing. ISPs, cloud providers, and large enterprises operate their own ASes.

An AS does not necessarily own every physical fiber cable packets cross; an AS primarily expresses **routing policy and administrative control**.

### 14.3. IGPs and BGP

Within one administrative domain, Interior Gateway Protocols (IGPs) such as **OSPF** or IS-IS share topology and metric-based routes alongside static routes.

Between ASes across the Internet, **BGP** exchanges prefix reachability and path attributes:

- AS path and administrative policies shape route selection.
- Route choice is not simply counting router hops.
- Peering/transit relationships, local preference, filtering, and traffic engineering matter heavily.
- Routers forward based on local tables, **without querying a central Internet server per packet**.
- Forward and return paths can traverse different ASes and routes.

Do not equate BGP with a simple "shortest path" algorithm; actual selection depends on policy, origin, and multiple BGP attributes.

### 14.4. Paths Can Change Over Time

Link/neighbor failures, dynamic route updates, ISP peering changes, CDN steering, ECMP load sharing, VPNs, and traffic engineering all shift packet paths. **One traceroute output is never a permanent map for all future packets.**

### 14.5. Default Routes vs. Core Routers

End hosts usually have connected routes plus a default route. Core ISP routers hold huge prefix tables and policies rather than relying on a single default route. Forwarding is a **chain of hop-by-hop local decisions**, not a fixed list of physical hops stamped inside ordinary IP headers.

## 15. MTU, Packet Loss, Latency, and Multi-Hop Throughput

Having a valid route does not mean any arbitrary packet size gets through. Every link imposes size limits, paths build queues, and devices drop packets.

### 15.1. MTU

**MTU (*Maximum Transmission Unit*)** is the largest protocol data unit size a link/interface can transmit at the applicable layer. Standard Ethernet uses an IP MTU of 1500 bytes; PPPoE, VPNs/tunnels, and overlay networks reduce the effective MTU.

Simple example: minimum 20-byte IPv4 header + minimum 20-byte TCP header on a 1500-byte IP MTU:

\[
\text{minimum-header MSS}=1500-20-20=1460\ \text{bytes.}
\]

**1460 is not a universal constant for all TCP**: IP/TCP options, IPv6 headers, tunnels, and smaller path MTUs alter effective MSS.

### 15.2. Path MTU

~~~text
H ── MTU 1500 ── R1 ── MTU 1400 ── R2 ── MTU 1500 ── S
~~~

In a simple path, Path MTU is constrained by the smallest link MTU along the route. If a packet exceeds an outgoing link's MTU, size adjustment or fragmentation must occur per protocol rules.

### 15.3. IPv4 Fragmentation and the DF Flag

IPv4 routers **may** fragment packets when permitted. If the **Don't Fragment (DF)** flag is set and the packet exceeds the next hop's MTU, the router must not fragment it; it drops the packet and may return an ICMP Fragmentation Needed message. Fragmentation adds overhead and amplifies loss impact, so modern stacks avoid it via PMTUD and MSS clamping.

### 15.4. IPv6 Packet Too Big

IPv6 routers **never fragment packets in transit**; if a packet exceeds the outgoing MTU, the router drops it and sends **ICMPv6 Packet Too Big** when allowed. The source host lowers its packet size, and any IPv6 fragmentation happens strictly at the source.

Blindly dropping all ICMPv6 traffic breaks both NDP and IPv6 PMTUD. Filter selectively by message type rather than assuming all ICMP is unwanted.

### 15.5. PMTUD Black Holes

When a path has a smaller MTU somewhere downstream and intermediate firewalls drop the ICMP MTU errors, small handshakes or tiny payloads succeed while large transfers stall or time out (**PMTUD black hole**). Check tunnel overhead, link MTUs, ICMP filters, TCP MSS settings, and middleboxes rather than blaming DNS immediately.

### 15.6. Components of Latency

In a simple link model:

\[
d=d_{\mathrm{processing}}+d_{\mathrm{queue}}+
d_{\mathrm{transmission}}+d_{\mathrm{propagation}}.
\]

- Processing: router/host inspection of headers and policies.
- Queueing: packets waiting while an outbound link is busy.
- Transmission: clocking \(L\) bits onto a link of rate \(R\), roughly \(L/R\).
- Propagation: signal travel over distance \(D\) at speed \(v\), roughly \(D/v\).

Never estimate latency from **hop count alone**: a lightly loaded 4-hop path can be much faster than a congested 2-hop path with large queues. Increasing bandwidth never reduces cross-ocean propagation delay.

### 15.7. Bottleneck Throughput

~~~text
H ─ 1 Gbit/s ─ R1 ─ 100 Mbit/s ─ R2 ─ 1 Gbit/s ─ S
~~~

Under ideal single-flow conditions, the 100 Mbit/s link caps end-to-end throughput. Actual application throughput depends further on protocol overhead, congestion control, RTT, packet loss, server speed, and competing flows.

### 15.8. Congestion and Bufferbloat

When packets arrive faster than an outgoing link can drain them over sustained intervals, queues fill, latency spikes, and eventually tail drops occur. Excessive queue buffers cause **bufferbloat**: severe latency spikes without throughput gains. TCP responds via congestion control; other transports apply their own policies. **Adding buffer memory or opening more parallel connections does not increase physical link capacity.**

## 16. Diagnosing Routes and Connectivity Layer by Layer

Use diagnostic tools only in authorized environments, remembering that **each measurement tests only part of a hypothesis**.

### 16.1. Checking Local Network Configuration

On Linux:

~~~bash
ip address
ip link
ip route
ip -6 route
~~~

On Windows use `ipconfig` and `route print`; on macOS use `ifconfig` and system routing utilities. Inspect IP/prefix, interface state, default gateway, and more specific routes.

### 16.2. Host Route Lookup to an IP

Illustrative output:

~~~text
192.168.10.0/24 dev wlan0 scope link
default via 192.168.10.1 dev wlan0
~~~

Linux command checking the route decision toward a documentation destination:

~~~bash
ip route get 203.0.113.80
~~~

With policy routing, VPNs, multiple interfaces, or network namespaces, run checks in the **exact context used by the application**, not from another machine or namespace.

### 16.3. Neighbor Cache

~~~bash
ip neigh show
~~~

Displays kernel ARP/NDP neighbor entries. An empty cache is not proof of failure, since entries may not have been triggered yet or may have expired. Cached MACs represent neighbors on **current local links**, never distant Internet servers.

### 16.4. Ping

~~~bash
ping 192.168.10.1
~~~

ICMP Echo Replies verify basic ICMP reachability to that gateway at that moment—they **do not prove** DNS, HTTPS, databases, or WAN routing work. Ping timeouts can result from firewalls, rate-limiting, or silent hosts rather than missing routes.

### 16.5. Traceroute and TTL

`traceroute`/`tracert` sends probes with incrementing TTL/Hop Limit:

~~~text
TTL=1 → first router may return ICMP Time Exceeded
TTL=2 → second router ...
TTL=3 → third router ...
...
Destination replies depending on UDP, ICMP, or TCP probe type
~~~

`* * *` at an intermediate hop does not prove application traffic is dropped there: routers often skip or rate-limit ICMP error generation. ECMP load balancing, tunnels, asymmetric routing, and route churn also mean traceroute paths **may not match every application packet**.

### 16.6. Checking DNS and Application Layers Separately

~~~bash
nslookup www.example.com
~~~

Having DNS records does not mean TCP/UDP ports, TLS, or HTTP work. After resolving a name, verify routing, transport connect, TLS certificates, and application logic. Even TCP connect success does not prove the backend is healthy.

### 16.7. Hypothesis Troubleshooting Table

| Symptom | What to Inspect |
|---|---|
| No valid IP | DHCP/RA, NIC state, Wi-Fi association, static config |
| Cannot reach LAN gateway | Prefix/subnet mask, VLAN, ARP/NDP, AP isolation, firewall |
| Reaches gateway, no Internet | ISP/WAN link, routing, NAT, firewall, remote endpoint |
| IP works, hostname fails | DNS resolver/cache/records, IPv4 vs. IPv6 preference |
| Ping works, HTTPS fails | TCP port, TLS handshake/cert, proxy, web application |
| Small payloads work, large stall | MTU/PMTUD, packet loss, app buffering |
| Outbound works, inbound fails | CGNAT, DNAT/port forwarding, firewall, listener bind |
| Traffic arrives, no reply returns | Return routing, NAT state, asymmetric stateful firewall |
| Traceroute shows `*`, web works | Intermediate router ignores/rate-limits ICMP probes |

### 16.8. Never Infer the Whole Network from Client Captures Alone

A packet capture on host H observes only H's local link—it cannot reveal MACs across downstream L3 hops, ISP BGP policies, return paths, or upstream firewalls. Gather **evidence from authorized vantage points on both sides** before blaming a specific hop.

## 17. Virtual Networks, VPNs, and Cloud: IP Boundaries Still Apply

For workloads inside containers, VMs, or cloud environments, "on the same network" often means a **logical network**, not two machines plugged into the same physical switch. Always distinguish the **overlay** (virtual connectivity seen by workloads) from the **underlay** (underlying physical/virtual transport network).

### 17.1. VPNs and Tunnels

A VPN or tunnel encapsulates one packet inside another:

~~~text
Inner IP packet:  10.8.0.2 → 10.9.0.5            (logical overlay)
Outer IP packet:  198.51.100.25 → 203.0.113.50   (tunnel endpoints)
~~~

Intermediate Internet routers forward using the **outer destination IP** toward the tunnel endpoint. At the endpoint, the outer header is stripped and the inner packet routes per policy. The external addresses above are documentation values.

A VPN may encrypt traffic depending on configuration, yet the word "tunnel" **does not automatically guarantee encryption**. Encapsulation headers also shrink available MTU, making PMTUD and MSS adjustment critical.

### 17.2. Two Necessary Route Sets

- **Underlay route:** how do outer packets reach the tunnel endpoint IP?
- **Overlay route:** which internal prefixes should enter the tunnel?

If the route to the tunnel endpoint itself gets pointed **back into the tunnel**, traffic loops or breaks immediately. Full-tunnel VPNs require specific route exceptions/policies to keep the tunnel peer reachable over the underlay.

### 17.3. Cloud VPCs/VNets Are Not Traditional Physical Ethernet LANs

Cloud providers supply IP subnets, route tables, virtual NICs, security groups, NAT gateways, and peering. A cloud subnet is commonly implemented via SDN across physical hosts and may not support **arbitrary L2 Ethernet broadcasts or standard ARP flooding** like a physical switch. Check the provider's networking specification rather than assuming "`/24` means 256 hosts can broadcast directly."

### 17.4. Overlay Over Underlay

~~~text
Workload A ─── logical overlay/tunnel ─── Workload B
    │                                        │
  Host 1 ───── underlay IP routers ─────── Host 2
~~~

If the underlay suffers packet loss, bad routes, or low MTU, the overlay breaks too. Two workloads sharing one logical prefix does not mean packets avoid traversing multiple physical routers underneath.

### 17.5. Stacked Firewall, NAT, and Proxy Layers

A request from a container inside a cloud VM may traverse container namespaces, CNI plugins, guest OS firewalls, cloud security groups, NAT gateways, proxies, partner firewalls, and finally the target server. **Allowing traffic at one layer never proves all other layers allow it.**

When debugging, track **pre- and post-NAT IPs/ports**, routes, and interfaces across each boundary. HTTP proxies and application load balancers terminate and open **new TCP/TLS connections**, unlike pure IP routers.

## 18. Multi-Subnet LAN Design: A School Campus Example

Suppose a school segments staff, guests, and servers across VLANs using managed switches and an L3 switch/router:

| Scope | VLAN | IPv4 Prefix | Gateway |
|---|---:|---|---|
| Staff | 10 | `10.10.10.0/24` | `10.10.10.1` |
| Guests | 20 | `10.10.20.0/24` | `10.10.20.1` |
| Servers | 30 | `10.10.30.0/24` | `10.10.30.1` |

### 18.1. Path from Staff Laptop to Server

~~~text
Staff laptop 10.10.10.20/24
       │ VLAN 10
       v
Managed switch
       │ trunk VLAN 10/20/30
       v
Router / L3 switch
  VLAN10: 10.10.10.1
  VLAN20: 10.10.20.1
  VLAN30: 10.10.30.1
       │ VLAN 30
       v
Server 10.10.30.50/24
~~~

The laptop sees `10.10.30.50` is outside connected `10.10.10.0/24`. It sends the frame to the **MAC of VLAN 10's gateway**, never ARPing directly for the server's MAC. The L3 device routes across SVIs/subinterfaces, applies ACLs, and builds a new frame onto VLAN 30 toward the server.

### 18.2. Guest Segmentation Requires L3 Policies

If guests should access only the Internet, routers/firewalls must **block traffic from VLAN 20 to server and staff subnets** except explicitly allowed services. VLANs separate L2 broadcast domains, yet an unrestricted inter-VLAN gateway will happily route packets between them.

Guest networks still need DHCP, DNS, and WAN egress. Application security also still requires user authentication and authorization beyond subnet ACLs.

### 18.3. Changing Prefixes Changes Next-Hop Decisions

A host configured as `10.10.10.20/25` treats `10.10.10.150` as outside its `/25` subnet even when plugged into the same switch. Prefixes, gateways, routes, and ACLs must align consistently. Changing a subnet requires updating DHCP scopes, DNS, firewall rules, static routes, and fixed-IP services.

### 18.4. Forward Path and Return Path

The server must hold a route back to the source IP it actually sees. If the server's default gateway is misconfigured or a return firewall blocks responses, inbound requests arrive while clients time out. **Both directions require valid routing and policy**, even if they do not traverse identical physical links.

## 19. Security and Operations Across Multiple Networks

### 19.1. LANs Are Not Secure by Default

ARP spoofing, rogue DHCPv4 servers, and rogue IPv6 Router Advertisements can hijack next-hop selection or host network settings on unguarded links. Defenses combine segmentation, switch security features, access authentication, monitoring, DHCP/RA guard, and upper-layer encryption/authentication.

### 19.2. Routing Is Not Authorization

Having an IP route to a host **never grants permission to read its data**. Firewalls/ACLs filter network flows, while applications authenticate and authorize users, tenants, and resources. Likewise, private IPs do not encrypt payloads—TLS or equivalent transport security remains essential for sensitive traffic.

### 19.3. Multiple Providers Handle Transit Packets

Packets cross infrastructure operated by multiple organizations. Properly configured TLS protects application payloads and authenticates servers, yet routers still observe IP headers and timing metadata required for forwarding. Never assume HTTPS hides all routing or timing information.

### 19.4. Stateful Firewalls and Asymmetric Paths

A stateful firewall permits return packets matching established outbound connection state. If outbound requests traverse firewall A while replies return through firewall B **which lacks that session state**, replies get dropped despite valid IP routes. Always account for symmetric state or state sharing alongside routing design.

### 19.5. Protecting the Control Plane

Routers and switches require firmware updates, strict administrative access controls, configuration backups, and monitoring. At the Internet scale, route leaks or BGP hijacks can misdirect prefixes; protections such as **RPKI / Route Origin Validation** help where deployed, though they complement rather than replace full BGP operational hygiene.

### 19.6. Never Disable Security Blindly to Fix Timeouts

Timeouts can stem from DNS, routing, TLS, databases, MTU, crashed apps, or firewalls. Turning off firewalls or disabling TLS verification without evidence is irresponsible debugging. Isolate the failing layer systematically using authorized telemetry.

## 20. Diagnostic Workflow for Investigating Connectivity

### 20.1. Define the Target Flow Clearly

First document:

- Source and destination **IPs** (IPv4 or IPv6)?
- Relevant hostname and DNS answer?
- TCP/UDP port and application protocol?
- Any NAT, proxy, VPN, load balancer, or tunnel in between?
- How is success defined: ICMP Reply, TCP connect, TLS handshake, or HTTP response?

### 20.2. Check the Source Host

1. Is the interface up with the right IP/prefix?
2. Does route lookup pick on-link or a gateway?
3. Is the next hop reachable on the link via valid ARP/NDP?
4. Is a host firewall/ACL dropping outbound or return packets?
5. If VPNs or multiple NICs exist, are source IP and policy routing correct?

### 20.3. Check Routers Under Your Administration

1. Did the packet arrive on the ingress interface?
2. What are destination IP/port before and after NAT?
3. Is there a route to the destination prefix, and is its next hop reachable?
4. Do ACLs, firewall policies, or connection state permit the flow?
5. Are TTL/Hop Limit and MTU sufficient?
6. Are drops, queues, or congestion occurring?

Never assume you have administrative visibility into ISP core routers; where access stops, coordinate with upstream operators or measure from authorized endpoints on both sides.

### 20.4. Check the Server and Return Path

- Is the server bound to the right IP and listening port?
- Did firewalls or load balancers pass traffic through?
- Does the server have a return route to the **source IP it actually observes**?
- Is NAT state intact, and do TCP/TLS handshakes complete?
- Did the application encounter internal errors or return unexpected HTTP statuses?

### 20.5. Evidence-Based Diagnosis Example

Suppose diagnostics on H confirm its default route points to R1 and ARP to R1 succeeds; packet capture on R2 confirms packets arrive at R2; yet R2's routing table lacks a route to the server prefix. From that evidence, we conclude **R2 lacks the appropriate next-hop route**, so we fix R2's routing/policy and check return routing rather than blindly changing DNS.

That conclusion applies to this **hypothetical scenario**; on production networks, always gather direct measurements before pinpointing the culprit.

## 21. Guided Practice Exercises

These exercises start from a LAN and expand to multi-router networks, NAT, IPv6, and the Internet. Remember that addresses like `203.0.113.80` are **documentation ranges**, requiring zero external probing to solve.

### Exercise 1 — Distinguish MAC, IP, Port, and Hostname

Someone visits `https://www.example.com/`. The machine sends requests to IPv4 `203.0.113.80` port `443`; the LAN frame targets gateway MAC `02:00:00:00:10:01`.

**Task:** Which scope does each value belong to? Is the gateway MAC the web server's MAC?

**Solution:** Hostname is an application identifier resolved via DNS; IP is the internet-layer destination address; 443 is the transport/service port; gateway MAC is the **first-hop L2 destination**. That MAC is **not the web server's MAC** behind remote routers.

### Exercise 2 — Two Hosts Sharing a `/24` Prefix

~~~text
A: 192.168.10.20/24
B: 192.168.10.50/24
C: 192.168.11.50/24
~~~

**Task:** Assuming suitable L2 connectivity and policy, does A treat B or C as on-link?

**Solution:** B falls in `192.168.10.0/24` matching A's connected prefix; A can send IP directly to B after ARP. C lies in another subnet; A normally uses a more specific route or its default gateway. Always check actual routing tables in case special routes alter behavior.

### Exercise 3 — Calculating a `/26` Subnet

Host `192.168.10.70/26`.

**Task:** What is its network prefix? Is `192.168.10.100` in the same prefix? What about `192.168.10.30`?

**Solution:** Mask is `255.255.255.192`; last-octet blocks are `0–63`, `64–127`, etc. The network is `192.168.10.64/26`. `.100` is in that block; `.30` belongs to `.0/26`.

### Exercise 4 — Address Count in CIDR Blocks

**Task:** How many addresses are in `/25`, `/30`, and `/32` IPv4 prefixes? Can you always subtract 2 for usable hosts?

**Solution:** By \(2^{32-p}\): `/25` has 128; `/30` has 4; `/32` has 1. Never subtract 2 unconditionally, especially for `/31` point-to-point links and `/32` host routes. Usable assignments depend on link type and policy.

### Exercise 5 — Machine Without a Default Gateway

H and P both have addresses in `192.168.10.0/24` on the same VLAN and are permitted to talk. H has no default route.

**Task:** Can H send IP packets to P? Can H send to `203.0.113.80` on its own?

**Solution:** H can still reach P via its connected route and ARP. For external IPs without a matching route, H cannot select a next hop—it needs a default or specific route. Gateways are not required to reach on-link neighbors.

### Exercise 6 — Who Does ARP Query?

H = `192.168.10.20/24`, gateway `192.168.10.1`, server `203.0.113.80`.

**Task:** When sending to the server, which IPv4 address does H ARP for?

**Solution:** H ARPs for the MAC of **next-hop gateway `192.168.10.1`**, not the remote server's MAC. The server sits behind routers, and ARP requests do not cross L3 hops.

### Exercise 7 — What Switches vs. Routers Change

Packet H->S passes through one L2 switch, then R1, R2, and R3.

**Task:** Which devices decrement IPv4 TTL in the standard model? Does the switch rewrite destination IP?

**Solution:** The three routers decrement TTL when forwarding IP packets; the L2 switch forwards frames without decrementing TTL or altering destination IP. Routers rebuild L2 frames on each hop while preserving destination IP unless configured to rewrite it.

### Exercise 8 — Longest-Prefix Match

Routing table:

~~~text
0.0.0.0/0       → D
10.0.0.0/8      → A
10.42.0.0/16    → B
10.42.7.0/24    → C
~~~

**Task:** Which next hop is selected for `10.42.7.99`, `10.42.9.10`, and `9.9.9.9`?

**Solution:** Respectively **C (/24)**, **B (/16)**, and **D (/0)**. When multiple routes match, the longest prefix wins in normal forwarding; route preference and metrics still govern route selection per protocol rules.

### Exercise 9 — More Specific Prefix Despite a "Farther" Path

A host has a default route via gateway X and `203.0.113.0/24` via gateway Y. It sends to `203.0.113.80`.

**Task:** Why doesn't it use X?

**Solution:** `/24` matches the destination more specifically than `/0`, so Y is chosen by longest-prefix match as long as the route is valid. Perceived distance or hop count does not override prefix length.

### Exercise 10 — Crossing Three Routers

A host sends an IPv4 packet with TTL 64 across three L3 routers (R1, R2, R3) to a server.

**Task:** What is the TTL upon arrival at the server assuming normal forwarding?

**Solution:** **61**, decremented once per forwarding router. An L2 Ethernet switch placed between two routers adds zero TTL decrements.

### Exercise 11 — What Happens If TTL Is Too Low?

H sends a packet with TTL = 1 toward S three routers away.

**Task:** Will the packet reach S? What can the first router do?

**Solution:** The first router cannot forward it further once TTL expires; it drops the packet and **may** return ICMP Time Exceeded per policy—the core mechanism behind `traceroute`. Absence of ICMP does not prove the router isn't there.

### Exercise 12 — MAC Table Changes, IP Stays Unchanged

With no NAT or tunnels, H (`10.0.0.2`) sends to S (`10.3.0.9`) across three Ethernet routers.

**Task:** What are the IP pair and MAC pair on each link?

**Solution:** Under normal forwarding, source/destination IPs stay `10.0.0.2 -> 10.3.0.9` across every router. Each link uses **the sending interface's MAC and the next-hop neighbor's MAC on that link**; the first link's MAC never traverses the entire journey.

### Exercise 13 — Source NAT at the Gateway

H sends TCP `192.168.10.20:53000 -> 203.0.113.80:443`. R1 translates source onto WAN `198.51.100.25:40001`.

**Task:** What source IP/port does S observe? What destination IP does R2 forward toward?

**Solution:** S sees source `198.51.100.25:40001`. Destination IP remains `203.0.113.80` at R2 absent destination NAT. Source rewriting happened at R1 due to NAT, not as a rule for every router.

### Exercise 14 — Return Traffic Through NAT

Server replies TCP `203.0.113.80:443 -> 198.51.100.25:40001`.

**Task:** What does R1 do while connection state remains valid?

**Solution:** R1 matches external port 40001 in its state table to internal host `192.168.10.20:53000`, rewrites destination IP/port back, and forwards onto the LAN. If state expires or a firewall drops it, H never gets the reply.

### Exercise 15 — Are NAT and Firewall the Same?

A network runs without NAT; all hosts hold routable addresses. The admin still wants to block inbound TCP/22 from untrusted sources.

**Task:** Is that possible?

**Solution:** Yes—firewalls/ACLs operate independently of NAT. NAT rewrites addresses/ports; firewalls enforce policy. NAT is neither required for security filtering nor a substitute for application authentication.

### Exercise 16 — CGNAT

A home router receives a WAN IP outside dedicated public space because the ISP performs upstream NAT. The user adds port forwarding on the home router, yet outside access still fails.

**Task:** Why might this happen?

**Solution:** Inbound traffic must also cross the **ISP's NAT (CGNAT)**, so home-router rules alone are insufficient. Check ISP addressing/port capability or use authorized connectivity alternatives.

### Exercise 17 — DNS Succeeds, Connection Fails

DNS for `www.example.com` returns an IPv4 address. The browser still times out opening HTTPS.

**Task:** Is DNS definitely broken?

**Solution:** No. Successful DNS does not guarantee routes, firewall passage, listening ports, TLS, or healthy servers. Check selected address, routes/neighbors, TCP 443 reachability, and the app.

### Exercise 18 — Ping Works, HTTPS Fails

A host receives ICMP Echo Replies from a server, yet HTTPS TCP/443 fails.

**Task:** Can we conclude IP routing is completely broken?

**Solution:** No. ICMP may succeed while TCP 443 is blocked by a firewall or nothing listens on 443. Check transport and application layers. ICMP only proves **one narrow form of reachability** at test time.

### Exercise 19 — VLAN 10 and VLAN 30

Laptop `10.10.10.20/24` sits in VLAN 10; server `10.10.30.50/24` sits in VLAN 30.

**Task:** Is a router / L3 function needed for standard IP communication?

**Solution:** Yes. The two VLANs/subnets are L2-separated; the laptop forwards to VLAN 10's gateway, and the L3 device routes to VLAN 30 per routes and ACLs. Pure L2 switches do not route IP between VLANs.

### Exercise 20 — Same VLAN, Different Subnets

Host A (`192.168.10.20/24`) and B (`192.168.11.30/24`) connect to the same switch VLAN.

**Task:** Do they automatically communicate via IP just because they share a VLAN?

**Solution:** Not in standard routing models: their addresses belong to separate connected prefixes and require proper routing/host configuration on both sides. Sharing an L2 broadcast domain does not place them in the same on-link subnet.

### Exercise 21 — Misconfigured Gateway

Host `192.168.10.20/24` is configured with default gateway `192.168.99.1` with no on-link route to that gateway IP.

**Task:** What is wrong?

**Solution:** Next hop is unreachable under ordinary interface/route rules. Some OSes reject it or require special interface routes. Assign a gateway inside the appropriate on-link subnet or configure valid routes per design.

### Exercise 22 — Asterisks in Traceroute

Traceroute prints:

~~~text
1  192.168.10.1
2  * * *
3  192.0.2.1
4  ...
~~~

**Task:** Did hop 2 definitely drop application traffic?

**Solution:** No. Hop 2 may simply ignore or rate-limit probe replies while higher-TTL packets proceed cleanly through hop 3. Evaluate probe type, policy, and actual service reachability.

### Exercise 23 — Different Forward and Return Paths

Requests A->B cross R1, R2; replies B->A return via R3, R4.

**Task:** Is this invalid routing? Why could a firewall break it?

**Solution:** Asymmetric routing **can be completely valid**. However, if a stateful firewall on the forward path does not see the return flow (or does not share state with the return firewall), replies get dropped despite valid routes.

### Exercise 24 — Does IPv6 Need ARP?

An IPv6 host needs to send to its link-local next-hop router.

**Task:** Which protocol resolves the neighbor? Does an IPv6 router perform NAT by default?

**Solution:** IPv6 uses **ICMPv6 Neighbor Discovery**, not ARP. IPv6 routers do not require NAT to route packets; they use prefixes, routes, Hop Limit, and policy.

### Exercise 25 — Link-Local IPv6 Gateway

A host holds `2001:db8:10:1::20/64` and receives a Router Advertisement specifying default router `fe80::1` on `eth0`.

**Task:** Must the router also have a global IPv6 address just to act as next hop?

**Solution:** No. A link-local router address scoped by interface works cleanly as next hop via NDP, while the host keeps its global address for global destinations.

### Exercise 26 — MTU Mismatch

Path H->R1 has MTU 1500, and R1->R2 has MTU 1400. A 1500-byte IPv4 packet with the DF flag set must cross R1->R2.

**Task:** Can R1 fragment that packet?

**Solution:** Not when DF is set. R1 must drop it per protocol rules and optionally send ICMP indicating the MTU limit. The sender should adjust packet sizes via Path MTU Discovery or MSS settings.

### Exercise 27 — Calculating Transmission Time

A 10 Mbit/s link transmits 10,000 bits, ignoring overhead.

**Task:** What is the ideal transmission delay?

**Solution:**

\[
d_{\mathrm{tx}}=\frac{10\,000}{10\,000\,000}
=0{,}001\text{ s}=1\text{ ms.}
\]

This is **not total RTT**; propagation, queueing, processing, replies, and remaining hops add further delay.

### Exercise 28 — Bottleneck Throughput

Path H->S has links of 1 Gbit/s, 100 Mbit/s, and 500 Mbit/s, ignoring overhead and competing flows.

**Task:** Where is ideal end-to-end throughput capped?

**Solution:** Under serial link transmission, the 100 Mbit/s hop caps throughput. Real application throughput may be lower due to RTT, TCP dynamics, packet loss, host limits, and overhead.

### Exercise 29 — Cloud Subnets Are Not Physical Ethernet

A team creates cloud subnet `10.42.0.0/24` and assumes every VM in it can send Ethernet broadcasts across a single physical switch.

**Task:** Is that assumption safe?

**Solution:** No. Cloud subnets are commonly built over SDN, virtual routers, and policies that may restrict or emulate arbitrary L2 broadcast/ARP behavior. Check the cloud provider's network model.

### Exercise 30 — VPN Underlay vs. Overlay Routes

A host reaches prefix `10.9.0.0/16` via a VPN whose outer tunnel endpoint is `203.0.113.50`.

**Task:** Why must there be an underlay route to the tunnel endpoint?

**Solution:** Outer packets must travel over the normal network to `203.0.113.50`. If all packets—including traffic destined for the tunnel endpoint itself—are routed back into the tunnel, the connection loops or drops. Routes and policies must keep inner/outer paths distinct.

### Exercise 31 — Integrated Per-Hop Exercise

H (`192.168.10.20/24`) sends TCP from port 53000 to S (`203.0.113.80:443`) across R1, R2, R3. R1 NATs source to `198.51.100.25:40001`. Initial TTL is 64.

**Task:** State source IP, destination IP, source port, and TTL immediately upon leaving R2; explain source/destination MACs.

**Solution:** After R1 and R2, the packet leaving R2 has **source IP `198.51.100.25`, destination IP `203.0.113.80`, TCP source port `40001`, destination port `443`, TTL `62`**. Source MAC is R2's outgoing interface MAC; destination MAC is next-hop R3's MAC on link R2–R3—never the laptop's MAC.

### Exercise 32 — Return Path Design

Router R2 learns a route to `10.20.0.0/16`, yet hosts inside that prefix have no route back to `10.10.0.0/16`. Policy allows traffic in one direction.

**Task:** Why might pings or applications fail even though outbound packets reach the target?

**Solution:** Replies lack a return route or get blocked by policy on the way back. Inspect bidirectional routes, policies, and translated source IPs if NAT exists. A one-way static route **never builds the return path automatically**.

### Exercise 33 — Evaluating Security Posture

A team deploys an internal service on a private IP without TLS or authorization checks, claiming "routers don't route private IPs on the Internet."

**Task:** What is missing?

**Solution:** Users or processes already inside the LAN, VPN, or internal cloud network can still access or sniff traffic depending on topology. Authentication, authorization, segmentation, logging, and encryption remain essential per threat model. Private addressing **never grants secrecy by itself**.

### Exercise 34 — Drawing a Real-World Diagram

A laptop on Wi-Fi accesses a web app running in a container inside a cloud VM behind a public load balancer, and the container queries a database on a private subnet.

**Task:** List the boundaries to document before asserting how packets flow.

**Solution:** Include: laptop and AP/LAN gateway; ISP/WAN; DNS pointing to the load balancer; cloud edge routing; LB connection/TLS termination; VM/guest kernel; container namespace/overlay network; app process; routing/firewalls to the DB subnet and return path. Note every NAT/proxy point, source IP observed by app/DB, ports, security boundaries, and storage—never assume one end-to-end TCP connection spans past a proxying LB.

### Exercise 35 — Choosing Diagnostic Order

A laptop gets an IP, pings its gateway, receives both IPv6 and IPv4 DNS records, yet the website times out only over IPv6 while IPv4 succeeds.

**Task:** List three grounded checks.

**Solution:** Inspect IPv6 address/prefix/default route and NDP/RA; check IPv6 firewalls, routes, and TCP reachability to the AAAA address; inspect Path MTU / ICMPv6 Packet Too Big if failures correlate with payload size. Never assume AAAA records in DNS prove end-to-end IPv6 connectivity.

## 22. Summary and Checklists: Tracing Packets from LAN to Internet

### 22.1. Component and Scope Comparison Table

| Component | Primary Information Used | Main Scope / Responsibility | Do Not Confuse With |
|---|---|---|---|
| **NIC** | Frames/signals, MAC, interface config | Link communication on host | Full IP routing |
| **Wi-Fi access point** | Frames/SSID/association and L2 policy | Connects wireless stations to network | Mandatory router |
| **Ethernet L2 switch** | MAC/VLAN and port tables | Forwards frames within L2 domain | Inter-subnet IP router |
| **Router / L3 switch** | Destination IP, routing table, next hop | Forwards packets across IP networks | DNS resolver |
| **Default gateway** | Host route entry | Next hop when default route matches | Final destination IP |
| **DHCP server** | Address pools/leases | Assigns IP/prefix/gateway/DNS options | Packet-by-packet router |
| **DNS resolver** | Hostname and DNS records | Resolves names per cache/policy | MAC or next-hop chooser |
| **NAT/PAT** | Addresses/ports, protocol, mapping state | Rewrites packet fields per policy | Full security or routing |
| **Firewall/ACL** | Policy, headers, flow state, context | Allows/denies across boundaries | App user authentication |
| **ISP/AS routers** | Prefixes, next hops, policy/routes | Forwards across WAN and networks | One fixed Internet path |
| **Proxy/LB** | Endpoints/app or transport protocols | Brokers/distributes services | Pure IP packet router |
| **VPN/tunnel endpoint** | Outer/inner headers, keys/policies | Carries traffic across logical links | Zero-overhead physical wire |

In real systems, a single physical box or software stack can perform **multiple roles**. This table separates **behaviors**, not hardware boxes.

### 22.2. LAN Configuration Checklist

- [ ] Does the host have an active interface with a valid **IP/prefix** and no unintended collisions?
- [ ] Does the prefix match the intended on-link address range?
- [ ] Are switch/AP VLANs, trunk ports, and client isolation configured properly?
- [ ] Does DHCP supply the right subnet mask, default gateway, and DNS resolvers?
- [ ] Is the default gateway reachable via link/neighbor resolution?
- [ ] Does the outgoing LAN frame carry the **next-hop neighbor's MAC**, not the distant server's?
- [ ] On IPv4, does ARP work within the L2 domain?
- [ ] On IPv6, are RA/NDP and link-local next hops valid?
- [ ] For cross-VLAN/subnet communication, are L3 routing and policies present?

### 22.3. Multi-Network Routing Checklist

- [ ] Do hosts/routers look up **routes by destination IP** applying longest-prefix match?
- [ ] Are connected, static, dynamic, and default routes clearly distinguished?
- [ ] Is every next hop reachable out the selected egress interface?
- [ ] Remember frame source/destination MACs **change at every hop**?
- [ ] Remember source/destination IPs stay unchanged across routers **unless NAT/tunnel/proxy applies**?
- [ ] Are TTL/Hop Limit values sufficient and free of routing loops?
- [ ] With NAT/PAT, are address/port mappings and connection states valid?
- [ ] Do firewalls/ACLs permit traffic in both forward and return directions?
- [ ] Does the server have a **return route** back to the source IP it observes?
- [ ] Have asymmetric paths, ECMP, tunnels, and dynamic route changes been considered?
- [ ] Across ISPs/ASes, avoided assuming BGP merely picks fewest router hops?

### 22.4. DNS, Application, and Performance Checklist

- [ ] Does the hostname resolve to expected IP records (A vs. AAAA)?
- [ ] Distinguished DNS resolution success from TCP/UDP reachability and HTTPS success?
- [ ] Verified exact ports, source/destination tuples, and TLS/proxy termination points?
- [ ] Is the target port listening and permitted through firewalls?
- [ ] Do link/tunnel MTUs align, and do PMTUD / required ICMP messages work?
- [ ] Checked packet loss, queues, and RTT rather than counting hops alone?
- [ ] Distinguished raw link bandwidth from actual application throughput?
- [ ] Measured CDN/proxy/database latency before blaming routers?
- [ ] Tested under representative load while remembering routes shift over time?

### 22.5. Access Control and Security Checklist

- [ ] Never trust private IPs or shared LANs to protect confidential data?
- [ ] Applied VLAN/ACL segmentation and firewall rules per device group/tenant?
- [ ] Protected ARP/DHCP/RA and network management planes appropriately?
- [ ] Authenticated and encrypted sensitive application secrets and payloads?
- [ ] Restricted port forwarding/DNAT and accounted for CGNAT on inbound flows?
- [ ] Audited security groups, proxies, and layered policies in cloud/VPN environments?
- [ ] Avoided disabling firewalls or TLS verification permanently to "fix" timeouts?
- [ ] Used network diagnostic tools strictly against **authorized targets**?
- [ ] Kept configuration backups and rollback plans before editing routes or firewalls?

### 22.6. One Final End-to-End Flow Diagram

~~~text
Domain name in application
       │
       v
DNS / cache: name → destination IP
       │
       v
Host IP stack: route lookup (longest-prefix / policy)
       │
       v
On-link next-hop? ─ Yes ──> ARP/NDP for destination neighbor
       │ No
       v
Gateway/router next-hop ──> ARP/NDP for gateway
       │
       v
L2 frame to next hop on LAN
       │
       v
Router: ACL/policy → route lookup → decrement TTL/Hop Limit
       │
       ├── If NAT configured: translate address/port, store state
       ├── If tunneled: handle outer/inner headers per policy
       └── If different next hop: build new frame/link PDU
       │
       v
ISPs / routers / intermediate networks
       │
       v
Destination network → host/server (or proxy/load balancer)
       │
       v
TCP/UDP/QUIC + TLS/HTTP or application protocol
       │
       v
Response: return routing, NAT state/firewall if applicable
~~~

**How to read this diagram:** Only the steps relevant to a given deployment occur. Hosts on the same subnet skip gateways; IPv6 uses NDP rather than ARP; routers without NAT leave IPs untouched; HTTP/3 avoids TCP; proxies open separate connections. Link layers vary beyond Ethernet, yet every IP router hop still requires link-layer framing onto the next link.

### 22.7. Eight Key Takeaways

1. **A LAN is a local network scope**, while IP subnets and VLAN/broadcast domains are distinct logical boundaries.
2. **MAC addresses handle single link hops**, whereas destination IPs guide packet routing across multiple networks.
3. **Switches forward frames; routers look up routes and forward IP packets.** One appliance may integrate both functions.
4. **A default gateway is a next hop**, not the final destination IP; ARP/NDP resolves whichever neighbor the routing table selects.
5. **Longest-prefix match** picks the most specific route in standard forwarding, alongside dynamic route and policy updates.
6. **Frames/MACs change at each hop; source/destination IPs stay intact** absent intentional NAT, tunneling, or rewriting; TTL/Hop Limit decrements on L3 forwarding.
7. **Outbound paths require valid return paths and policies**. DNS resolving names, NAT translating addresses, and firewalls filtering traffic are three separate jobs.
8. **No single metric proves the entire network works**: verify every layer, MTU, congestion, application behavior, and evidence from both sides.

**Conclusion:** Traveling across the Internet is never a single jump from laptop to server. A host looks up routes and uses ARP/NDP to reach a LAN neighbor; each router matches prefixes, selects next hops, and frames packets onto the next link; multiple ISPs and ASes enforce policies linking independent networks into a global internetwork. Understanding **address layers, link scopes, routing tables, NAT, DNS, return paths, and performance bounds** lets you explain why requests succeed, fail, or slow down—and design far more reliable networks and software.
