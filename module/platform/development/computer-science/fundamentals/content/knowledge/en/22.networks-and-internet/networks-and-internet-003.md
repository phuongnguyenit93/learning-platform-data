# MAC Addresses, IP Addresses, Ports, and Domain Names

> **Chapter:** Networks and the Internet  
> **Focus:** Distinguish the four types of identifiers commonly involved when programs exchange data: **MAC addresses**, **IP addresses**, **transport ports**, and **domain names**. Understand which layer each is used at, who manages it, how it changes, which protocol maps it, and how they work together so a program can access a service over the Internet.

When you type `https://www.example.com/books` into a browser, what enables data to travel from your machine to the web service, and the response to come back to the right program?

You may hear statements like:

- "The server name is `www.example.com`."
- "The server's IP address is an IPv4 or IPv6 address."
- "Web servers usually listen on port 443 when using HTTPS."
- "The laptop has a MAC address on its Wi-Fi card, and the router has a MAC on its local network interface."

These statements refer to **different kinds of identifiers**, not four ways of writing the same address. A single service access can use **all four**, with each answering a distinct question.

## 1. Learning Objectives

After studying this lesson, you will be able to:

1. Explain what **MAC addresses, IP addresses, ports, and domain names** each identify and the scope in which they are used.
2. Distinguish **local link addresses** from **addresses routed across multiple networks**.
3. Read examples of **32-bit IPv4** addresses, **128-bit IPv6** addresses, **48-bit MAC** addresses, and **16-bit port** numbers.
4. Understand **subnets/prefixes**, default gateways, and why a packet heading to the Internet usually needs the local router's MAC rather than the remote server's MAC.
5. Explain the role of **ARP for IPv4** and **Neighbor Discovery for IPv6**.
6. Describe how **DNS** maps domain names to data records such as A, AAAA, and CNAME; understand caching, TTL, resolvers, and authoritative nameservers.
7. Understand why **one name can have multiple IPs**, **multiple names can share one IP**, and a single machine can have multiple interfaces/addresses.
8. Describe how **TCP/UDP ports** and socket endpoints distinguish communication flows/services.
9. Trace a packet being **re-framed on each hop** while keeping its IP-layer routing destination, unless address translation or tunneling occurs.
10. Explain how NAT, DNS, DHCP, firewalls, HTTPS, and reverse proxies relate to one another without conflating them.
11. Diagnose errors such as "DNS fails to resolve," "IP is reachable via route but TCP port is closed," and "domain name is right but TLS certificate is invalid."
12. Complete exercises in modeling, prefix calculation, path-diagram analysis, and real-world scenario explanation.

## 2. The Big Picture: Four Questions, Four Answers

| Concept | Question It Typically Answers | Example | Primary Scope/Mechanism |
| --- | --- | --- | --- |
| **MAC address** | On the applicable local link, which interface should this frame go to? | `02:11:22:33:44:55` | Ethernet/Wi-Fi and corresponding link-layer mechanisms. |
| **IP address** | Which interface/network destination address should the packet be routed to? | `192.0.2.20`, `2001:db8::20` | IPv4/IPv6, routing across networks. |
| **Transport port** | On that host and transport protocol, which service/endpoint is the data for? | TCP `443`, UDP `53` | TCP/UDP and protocols that use the port concept. |
| **Domain name** | By what manageable name is the service named and looked up? | `www.example.com` | DNS, service configuration, and application protocols. |

A quick mnemonic:

```text
www.example.com      -> service/host name (depending on context)
192.0.2.20           -> destination IP address in the example
TCP port 443         -> TCP transport destination endpoint on the host
02:11:22:33:44:55    -> MAC address of an interface on the current link
```

> **Important:** `192.0.2.20` and `2001:db8::20` belong to ranges **reserved for documentation/examples** and must not be treated as real public Internet service addresses to connect to during practice. The MAC addresses here are also illustrative values only.

### 2.1. Why Not Use Just One Kind of Address?

A global network must solve multiple problems:

- Transmitting data over **a specific link**: link-layer protocols must know the receiving end of a frame.
- Forwarding data **across multiple networks/routers**: requires a logical addressing model and routing.
- Selecting **the right program/service** on a machine: requires a transport-layer endpoint.
- Letting humans and applications use **stable, manageable names**: requires a naming and lookup system.

These responsibilities change at different scopes. When moving a server to a new IP, we can update DNS rather than asking everyone to memorize a new IP; when a packet crosses a router, the MAC on the next link changes, while the destination IP address can remain unchanged.

### 2.2. Data Units Differ as Well

In a simplified model:

- **Frame** belongs to a link protocol such as Ethernet.
- **IP packet/datagram** contains an IP header and upper-layer data.
- **TCP segment** or **UDP datagram** represents the unit of the corresponding transport protocol.
- **HTTP request/response** is an application-layer message.

One HTTP message may span multiple segments and multiple packets; **do not assume "one frame = one HTTP request."**

## 3. Protocol Layers and Encapsulation

A familiar teaching model groups the link layer, internet layer, transport layer, and application layer of the TCP/IP suite.

```mermaid
flowchart TB
    A["Application: DNS, HTTP, HTTPS"] --> B["Transport: TCP, UDP (and other modern protocols)"]
    B --> C["Internet: IPv4 / IPv6"]
    C --> D["Link: Ethernet / Wi-Fi"]
    D --> E["Transmission medium: cable, radio waves, fiber optics..."]
```

### 3.1. Example: A TCP Packet Inside an Ethernet Frame

```text
+---------------------------------------------------------------------+
| Ethernet header                                                     |
|  Source MAC | Destination MAC | EtherType / data type               |
+---------------------------------------------------------------------+
| IP header                                                           |
|  Source IP  | Destination IP  | IP control information              |
+---------------------------------------------------------------------+
| TCP header                                                          |
|  TCP source port | TCP destination port | seq/ack/flags...          |
+---------------------------------------------------------------------+
| Application data (e.g., part of an HTTPS protocol payload)          |
+---------------------------------------------------------------------+
| Ethernet trailer/FCS during transmission, per frame format          |
+---------------------------------------------------------------------+
```

This diagram is **illustrative only**: header sizes, VLAN tags, fragmentation/segmentation, TLS, tunnels, and how real hardware outputs/inputs frames can alter the exact structure.

### 3.2. One Field Does Not Replace Another

An Ethernet frame carries **source/destination MAC addresses**, inside which it can carry an IP packet with **source/destination IP addresses**, inside which the IP packet can carry a TCP segment with **source/destination ports**.

Therefore:

\[
\text{MAC destination}
\ne \text{IP destination}
\ne \text{TCP destination port}.
\]

These are **values of different types with different meanings**; even when seen together in the same packet capture, they must never be used interchangeably.

### 3.3. "Layers" Are a Division of Responsibilities, Not an Identical Blueprint for Every System

The 7-layer OSI model and TCP/IP model are commonly used for explanation. In practice:

- Wi-Fi and Ethernet have framing and addressing details that are not completely identical.
- HTTP/3 uses QUIC running over UDP, whereas HTTP/1.1 and HTTP/2 typically run over TCP when using HTTPS.
- VPNs and tunnels can encapsulate one IP packet inside another IP packet.
- An application may use high-level APIs or libraries that abstract away several layers.

Even so, distinguishing **local link -> IP routing -> transport endpoint -> application naming** remains a very useful analytical framework.

## 4. MAC Addresses: Link-Layer Identifiers

**MAC** stands for *Media Access Control*. In Ethernet and many Wi-Fi contexts, a typical MAC address is a **48-bit** value, commonly written as six hexadecimal octets:

```text
02:11:22:33:44:55
|  |  |  |  |  |
6 octets × 8 bits = 48 bits
```

Separators can be colons, hyphens, or hexadecimal groups depending on the tool. Beyond the common 48-bit format, other link identifier formats exist depending on the technology.

### 4.1. MACs Belong to Interfaces and Can Change

Saying "a MAC is a fixed, unchangeable serial number of a device" is **inaccurate**:

- A laptop can have **multiple interfaces** (Wi-Fi, Ethernet, virtual interfaces), each using a different address.
- An address may be manufacturer-assigned, but it can also be **software-configured** or **randomized** for privacy protection.
- Virtual environments and containers can have MAC addresses assigned by policy.
- Network devices can have multiple MACs across multiple interfaces/VLANs/functions.

A MAC is not a person or account identifier and cannot be relied upon alone to authenticate a user.

### 4.2. Unicast, Multicast, and Broadcast

In Ethernet, there are several destination forms:

| Form | General Meaning | Example |
| --- | --- | --- |
| **Unicast** | Targets a single receiving interface on the appropriate link. | `02:11:22:33:44:55`. |
| **Multicast** | Targets a group of interfaces subscribed/interested in the corresponding group. | Certain Ethernet multicast addresses. |
| **Broadcast** | Transmitted to components within the relevant broadcast domain. | `ff:ff:ff:ff:ff:ff`. |

Broadcast does not mean the entire Internet receives the frame. **Standard routers do not forward Ethernet broadcasts across the entire Internet.**

### 4.3. The First Two Bits of a 48-bit MAC

In an EUI-48 style MAC address, the least significant bit of the **first octet** indicates individual vs. group addressing; the adjacent bit relates to universal vs. local administration under that address convention.

For example, `02:11:22:33:44:55` has first octet `02` (binary `00000010`), so it is a **unicast, locally administered address** under standard interpretation.

This does not prove the address is "globally unique"; locally administered addresses can collide if misconfigured without coordination.

### 4.4. How Switches Learn MAC Addresses

A typical Ethernet switch inspects the **source MAC** of incoming frames to learn "which port that MAC currently sits behind" within the scope of the appropriate forwarding table/VLAN. When forwarding to a destination MAC:

- If the outgoing port is known, the switch forwards the frame to the appropriate port.
- If the unicast destination is unknown, the switch may flood within the corresponding VLAN domain.
- Broadcasts are handled according to the broadcast domain.

A switch's MAC table has an **aging timer** and updates when topology changes. Do not assume this table is a global database of all MACs on the Internet.

### 4.5. Wi-Fi Does Not Always Have Exactly Two MAC Fields Like a Simple Ethernet Diagram

802.11 frames can carry more than two address fields depending on mode and direction through an access point. When Wi-Fi is bridged to Ethernet, link-format translation steps occur.

Thus, the "source MAC, destination MAC" example is a logical model for understanding frame forwarding, **not an exact description of every header field in every Wi-Fi frame type**.

## 5. IP Addresses: Logical Identifiers for Routing

The **Internet Protocol (IP)** uses logical addresses inside packets so devices can forward data across multiple consecutive networks.

Two common versions:

| Version | Length | Documentation Example | Representation |
| --- | ---: | --- | --- |
| **IPv4** | 32 bits | `192.0.2.20` | Four decimal octets, each from 0 to 255. |
| **IPv6** | 128 bits | `2001:db8::20` | Hexadecimal groups, compressible under IPv6 rules. |

`192.0.2.0/24` and `2001:db8::/32` are ranges reserved for **examples/documentation**, not real public endpoints to test against on the live Internet.

### 5.1. IPs Are Typically Configured on Interfaces/Endpoints, Not "One Machine = One IP"

A machine can:

- Have both IPv4 and IPv6 simultaneously (*dual stack*).
- Have multiple addresses on the same interface.
- Have separate addresses for loopback, internal networks, VPNs, or container networks.
- Be assigned a different address when switching networks.
- Have interfaces enabled/disabled, or change addresses via DHCP or manual administration.

Therefore, "a machine's IP" is usually shorthand; when analyzing packets, ask **which interface's IP, in which network context, and at what point in time**.

### 5.2. Source IP and Destination IP

In a typical routing model:

```text
IP source:      192.0.2.10
IP destination: 198.51.100.20
```

Routers rely on the **destination IP address** along with routing tables/policies to select the next hop. Source IP is also important for replies, policy checks, and higher-layer protocols.

On a path without NAT, tunneling, or address-rewriting mechanisms, a packet's source/destination IPs typically stay unchanged across routers; certain header fields such as **TTL/Hop Limit** change as the packet traverses routers.

### 5.3. IP Is Not a Guarantee of Reliable Delivery

IP provides **best-effort** packet delivery: a packet may be dropped, take a different path, or arrive out of order relative to another packet. IP alone does not guarantee:

- Zero packet loss.
- In-order delivery.
- Exactly-once delivery.
- Encrypted payload confidentiality.
- That only "trusted" machines can send packets to you.

Reliability, security, and business-logic guarantees must be handled at the appropriate layers/protocols.

### 5.4. IP and Subnets: Network Prefix Is Not a Port

In IPv4, CIDR notation `192.168.1.20/24` means the **first 24 bits are the network prefix** as configured—it does not mean "port 24."

In a typical IPv4 subnet model:

```text
Address:       192.168.1.20
Prefix:        /24
Subnet mask:   255.255.255.0
Network:       192.168.1.0/24
```

The prefix helps the host decide whether a destination IP lies in an **on-link** range per configuration/routes or must be sent via a next hop.

Do not assume from a few matching octets that two machines always communicate directly; **routing tables**, actual prefixes, VLANs, and policies determine the path.

### 5.5. Default Gateway

A **default gateway** is typically a next-hop router configured to handle destination IPs that do not match a more specific route.

Suppose the source host has:

```text
Source IP:       192.168.1.20/24
Default gateway: 192.168.1.1
Remote server IP:203.0.113.10
```

The source host sees that `203.0.113.10` is not within the on-link subnet configured on that interface. It needs to send the packet **to router `192.168.1.1` on the local link**, rather than trying to discover the actual MAC address of `203.0.113.10` across the Internet.

### 5.6. IP Addressing Modes: Unicast, Multicast, Broadcast, or Anycast

- **Unicast:** sent to a single standard IP destination.
- **Multicast:** sent to a group managed according to the protocol.
- **Broadcast:** an IPv4 feature in applicable situations; **IPv6 does not use broadcast**, relying instead on mechanisms such as multicast.
- **Anycast:** multiple locations can share the same IP address, and routing infrastructure directs requests to a suitable location based on topology/policy.

Do not assume a global IP always identifies **a single physical machine**: NAT, load balancers, anycast, virtual IPs, and multihoming all create different sharing/mapping models.

## 6. IPv4: Structure, Subnets, and Address Ranges to Know

IPv4 has **32 bits**. Writing `192.168.1.20` represents four octets, equivalent to:

```text
192          168          1            20
11000000 .   10101000 .   00000001 .   00010100
  8 bits       8 bits       8 bits       8 bits
```

In this lesson, `/p` notation indicates a prefix of \(p\) bits. When modeling **an IPv4 subnet**:

\[
\text{number of addresses in a }/p\text{ block} = 2^{32-p}.
\]

### 6.1. Calculating a `/24` Network

For `192.168.1.20/24`, the first 24 bits form the prefix:

```text
Network address:       192.168.1.0
Subnet mask:           255.255.255.0
Traditional broadcast: 192.168.1.255
Block size:            2^(32-24) = 256 addresses
```

In traditional IPv4 subnet layouts where network and directed broadcast addresses are reserved, **254 usable host addresses** are commonly counted. However, never treat "subtract 2" as an absolute rule for all prefixes: `/31` is used for certain point-to-point links under specific rules, `/32` represents a single address, and some designs do not use the traditional broadcast model.

### 6.2. A `/26` Example

`192.168.1.70/26` has:

\[
2^{32-26}=64\text{ addresses.}
\]

Each `/26` block spans 64 values of the last octet within the corresponding `/24` range:

```text
192.168.1.0   - 192.168.1.63
192.168.1.64  - 192.168.1.127     <- contains 192.168.1.70
192.168.1.128 - 192.168.1.191
192.168.1.192 - 192.168.1.255
```

Thus, the network containing `192.168.1.70/26` is `192.168.1.64/26`; in a traditional IPv4 subnet, the broadcast address is `192.168.1.127`.

### 6.3. Private IPv4 Addresses

RFC 1918 ranges commonly used in internal networks:

| Range | Example Address in Range | Notes |
| --- | --- | --- |
| `10.0.0.0/8` | `10.20.30.40` | Private; not publicly routed like ordinary global Internet addresses. |
| `172.16.0.0/12` | `172.20.1.10` | Private; **not all of `172.0.0.0/8`**. |
| `192.168.0.0/16` | `192.168.1.20` | Private; common in home LANs. |

**Private** does not mean "automatically secure," "unreachable from elsewhere," or "usable on only one LAN." VPNs, internal routing, proxies, tunnels, and misconfigurations still affect reachability and security.

### 6.4. Loopback, Link-Local, and Reserved Addresses

| IPv4 Range/Address | Typical Meaning |
| --- | --- |
| `127.0.0.0/8` | Loopback; `127.0.0.1` is typically the host's self-access address. |
| `169.254.0.0/16` | IPv4 link-local per the corresponding configuration mechanism; not routed across Internet routers like global addresses. |
| `0.0.0.0` | Special value; in bind APIs, commonly represents a wildcard for all applicable local IPv4 addresses. |
| `255.255.255.255` | IPv4 limited broadcast in the applicable link context. |
| `192.0.2.0/24` | Reserved for documentation (TEST-NET-1). |
| `198.51.100.0/24` | Reserved for documentation (TEST-NET-2). |
| `203.0.113.0/24` | Reserved for documentation (TEST-NET-3). |

Do not attempt to ping or use TEST-NET addresses as if they were real public service IPs. Their purpose is to **provide examples without colliding with real systems**.

### 6.5. Public IPv4 vs. Reachability from the Internet

An address allocated for global routing **does not guarantee** that the host at that address can accept inbound connections: firewalls, ACLs, ISPs, routers, non-listening services, or routing policies can reject them.

Conversely, a host using a private IP can still call Internet services through **NAT, a proxy, or an appropriate network path**.

## 7. IPv6: Not Just IPv4 with More Digits

IPv6 has **128 bits**. An address is typically written as eight 16-bit hexadecimal groups:

```text
2001:0db8:0000:0000:0000:0000:0000:0020
  |   |    |    |    |    |    |    |
  8 groups × 16 bits = 128 bits
```

Under IPv6 compression rules, you can:

- Omit leading zeros in each group (`0db8` -> `db8`).
- Collapse **one consecutive sequence of `0000` groups** with `::`, using `::` **at most once** in an address.

Hence, the example above can be written as `2001:db8::20`.

### 7.1. Common IPv6 Addresses

| Address/Prefix | Typical Role |
| --- | --- |
| `::1/128` | IPv6 loopback. |
| `::/128` | Unspecified address; not a normal unicast destination. |
| `fe80::/10` | IPv6 link-local; communicates within the corresponding link scope. |
| `fc00::/7` | Unique Local Address (ULA); in practice commonly starts with `fd...` generated per specification. |
| `2001:db8::/32` | Prefix reserved for documentation/examples. |
| `ff00::/8` | IPv6 multicast address block. |

### 7.2. IPv6 Does Not Use Broadcast

Instead of IPv4 broadcast, IPv6 uses **multicast** for tasks such as neighbor discovery or router advertisements. This does not mean every multicast packet is sent across the entire Internet; multicast scope depends on the address and network configuration.

### 7.3. Link-Local Addresses Require an Interface Scope

A `fe80::...` address can exist on multiple separate links. Therefore, when a host has multiple interfaces, writing only `fe80::1` may not uniquely identify the target interface.

Many tools/APIs use a **zone identifier** such as `%eth0` or `%3` to specify interface scope. Exact syntax depends on the OS/tool; in URIs, specific escaping rules apply when representing the `%` character.

### 7.4. SLAAC, DHCPv6, and Router Advertisement

In an IPv6 network, a host can receive network information and configure addresses through mechanisms such as:

- **Router Advertisement (RA)** in Neighbor Discovery.
- **Stateless Address Autoconfiguration (SLAAC)** depending on network conditions.
- **DHCPv6** for corresponding information/allocation modes.
- Static administrator configuration.

Not every IPv6 network requires DHCPv6; never state that "IPv6 always discovers DNS automatically with zero configuration" or "an IPv6 address is always derived from the MAC."

### 7.5. Privacy Addresses and Temporary Addresses

A system can generate temporary IPv6 addresses or interface identifiers not directly derived from the MAC address to reduce tracking. Therefore, do not inspect the trailing bits of an IPv6 address expecting to deduce the device's physical MAC in every case.

### 7.6. IPv6 Prefixes

In `2001:db8:1234:5678::20/64`, the first 64 bits are the network prefix in CIDR notation. A `/64` prefix contains:

\[
2^{128-64}=2^{64}\text{ representable address values.}
\]

This huge number does **not** mean a router can handle that many hosts on a single real link; operational capacity is still constrained by design, neighbor tables, security, and resources.

## 8. Path Across Two Networks: MAC Changes per Hop, IP Travels with the Packet

This is the most important difference between MAC and IP when accessing the Internet.

Suppose:

- Client: `192.168.1.20/24`, MAC `02:11:22:33:44:55`.
- Gateway on the client LAN: `192.168.1.1`, MAC `02:aa:bb:cc:dd:01`.
- Server on another network: `203.0.113.10`, in a logical example **without NAT**.

```mermaid
flowchart LR
    C["Client IP 192.168.1.20"] -->|LAN Frame: dest MAC = gateway MAC| R1["Router: gateway 192.168.1.1"]
    R1 -->|Frame on next link| R2["Next-network router"]
    R2 -->|Destination-network frame| S["Server IP 203.0.113.10"]
```

### 8.1. The Client Chooses the Next Hop via Routes

The client compares the destination IP against available routes; because `203.0.113.10` lies outside the on-link network in this example configuration, it selects default gateway `192.168.1.1` as the next hop.

**The packet's destination IP remains `203.0.113.10`.** **The frame's destination MAC on the source LAN is the gateway's MAC**, not the server's MAC.

### 8.2. Routers Receive Frames, Process IP, and Build New Frames

In a typical forwarding path:

1. The router receives a frame matching its interface.
2. It strips the link framing and inspects the **IP header**.
3. It selects a route/next hop for the destination IP address.
4. It updates fields such as TTL/Hop Limit according to IP rules.
5. It encapsulates the packet into a **new frame appropriate for the outgoing link**.

Therefore, the source/destination MAC of a **frame on link A** should not be expected to match the source/destination MAC of a **frame on link B**.

### 8.3. MACs Do Not "Cross the Internet" as Global Routing Destinations

Normally, routers route IP across links; they do not advertise the MAC of a remote server to every Internet client. That is why someone in Hanoi or Ho Chi Minh City accessing the same website does not need to know the NIC MAC address of the server hosting the service.

However, in VPNs, Layer 2 bridges, or special tunnels, **Ethernet frames can be encapsulated to traverse an IP network**. In that case, distinguish the **MAC addresses of the inner tunneled frame** from the **outer IP/frame addresses used to transport the tunnel**. The general rule is not broken; there is simply an extra encapsulation layer.

### 8.4. With NAT, IPs Can Also Change

In home networks, routers typically perform IPv4 source address translation when private clients go out to the Internet. Then the **source IP in packets on the outside** differs from the source IP on the LAN. We will analyze NAT in its own section.

### 8.5. Distinguishing Routing and Switching

| Device/Function | Information Typically Used | Goal |
| --- | --- | --- |
| Layer 2 Ethernet switch | Destination MAC, VLAN, and forwarding table. | Deliver frames to the appropriate local link port. |
| Layer 3 IP router | Destination IP, routing table, and policy. | Forward packets across networks. |
| Firewall | Multiple fields: IP, protocol, port, state, application policy. | Allow/block traffic according to policy. |
| Load balancer/reverse proxy | Can use IP/port or hostname/HTTP/TLS. | Distribute/serve requests across backends. |

Modern physical or virtual appliances can combine these functions. This classification explains **forwarding rules**, without requiring four separate physical boxes.

## 9. ARP: Finding the Next Hop's Link Address in IPv4

Suppose the client knows the gateway's IP is `192.168.1.1` but does not yet know the MAC of the gateway interface on the LAN. On traditional IPv4 Ethernet, it can use **Address Resolution Protocol (ARP)**.

```text
Client: "Who has IPv4 192.168.1.1? Tell 192.168.1.20."
             |
             v
       ARP request on LAN
             |
             v
Gateway: "192.168.1.1 is at MAC 02:aa:bb:cc:dd:01."
             |
             v
         ARP reply
             |
             v
Client stores mapping in ARP/neighbor cache per OS policy
```

### 9.1. Which Address Does ARP Ask For?

A source machine sending a packet to a remote server does not normally ARP for the **server's IP**. It typically ARPs for the **next-hop IP on the current link** (e.g., the gateway), because the link address is needed for the **first-hop frame**.

If the destination IP actually lies in an on-link subnet, the machine may need to resolve the MAC of the destination IP directly on the link.

### 9.2. ARP Is Not DNS

| ARP | DNS |
| --- | --- |
| Maps **next-hop/on-link IPv4 -> link address** in applicable environments. | Looks up **domain name -> DNS records** (which may contain IPv4/IPv6). |
| Operates within local link scope. | Has a hierarchy, resolvers, and authoritative servers; queries can span multiple networks. |
| Does not look up website names. | Does not provide the LAN router's MAC for sending frames. |

A machine can **resolve DNS successfully** and still fail to send packets due to ARP/neighbor, routing, firewall, or physical link issues.

### 9.3. ARP Cache

The operating system caches neighbor mappings for a period rather than asking on every packet. Mappings can expire, be re-validated, or change when devices swap interfaces or topology shifts.

Caching improves performance but can hold **stale/incorrect entries**. During network troubleshooting, seeing the right gateway IP is not enough: verify the neighbor entry on the right interface if link-layer issues are suspected.

### 9.4. ARP Was Not Designed as Strong Authentication

On an unprotected LAN, an attacker can send forged ARP information to trick other hosts into sending frames through them (*ARP spoofing/poisoning*).

Defenses rely on network design, switch policies, device access controls, and application-layer protections; **HTTPS/TLS** remains essential for authenticating servers and protecting end-to-end content under the trust model.

## 10. Neighbor Discovery (ND): The Equivalent Function in IPv6

IPv6 **does not use ARP** to discover neighbors. Instead, it uses **ICMPv6 Neighbor Discovery** messages, serving roles such as:

- **Neighbor Solicitation (NS):** discover/probe a neighbor.
- **Neighbor Advertisement (NA):** reply or announce neighbor information.
- **Router Solicitation (RS)** and **Router Advertisement (RA):** help hosts discover routers and network configuration information.
- Mechanisms for Duplicate Address Detection and neighbor unreachability detection per specification.

### 10.1. ND Uses Multicast Rather Than Traditional Ethernet ARP Broadcast

In IPv6 over Ethernet, many ND messages are sent to appropriate **multicast addresses**, limiting distribution to unrelated nodes per protocol rules.

However, ND still operates within **link scope** and has its own security considerations; do not assume using multicast automatically makes ND immune to spoofing.

### 10.2. IPv6 Depends on ICMPv6 for Critical Functions

Indiscriminately blocking all ICMPv6 traffic can break Neighbor Discovery or other essential mechanisms. IPv6 firewalls should **distinguish message types and required contexts**, rather than blindly applying a rule that "all ICMP is unnecessary."

### 10.3. ARP/ND Does Not Turn a MAC into Application Identity

After resolving the next hop's MAC, a system still needs correct IP routing, ports, application protocols, and authentication checks. ARP/ND only handles **discovering/maintaining local neighbor and link information**, not verifying user identity or website certificates.

## 11. Domain Names: Logical Names in the DNS System

Humans remember `www.example.com` much more easily than a long IP address. The **Domain Name System (DNS)** is a hierarchical naming and distributed record-lookup system.

### 11.1. Right-to-Left Hierarchy

Consider `www.example.com`:

```text
                  .               root (DNS root)
                  |
                 com              top-level domain (TLD)
                  |
               example            second-level domain under .com
                  |
                 www              subdomain label
```

The full name can be written with a trailing dot `www.example.com.` to represent a **fully qualified domain name (FQDN)** in DNS syntax. Many user interfaces omit the trailing dot for convenience.

Parts separated by dots are called **labels**. Label length and total domain name length are bounded by DNS rules; arbitrary infinite strings are not valid.

### 11.2. A Domain Name Does Not Have to Mean "One Machine"

A name can refer to:

- A specific server endpoint.
- A service load-balanced across multiple IPs.
- A proxy/CDN layer served by many machines.
- An alias requiring further lookup via CNAME.
- An entity used for email routing, service discovery records, or domain ownership verification.

Therefore, **domain name** is not synonymous with **physical hostname** or a single machine with one NIC.

### 11.3. Domain Names and URLs Are Different

```text
https://www.example.com:8443/books?q=network
|-----| |-------------| |--| |----| |-------|
scheme     host       port  path    query
```

Breakdown:

- `https` is the **scheme**.
- `www.example.com` is the **named host**.
- `8443` is the **explicit port**.
- `/books` is the path.
- `q=network` is the URL query string.

**A domain name does not include path, port, or scheme.** A URL can also use an **IP literal instead of a domain name**, though HTTPS verification and virtual host selection can be affected.

### 11.4. `localhost` Is Not an Internet Name Requiring Global DNS

`localhost` is typically specially configured by the system to resolve to loopback (`127.0.0.1` or `::1`) according to resolver policy. Names in a `hosts` file or internal DNS can be resolved without querying public Internet authoritative servers.

Thus, **host name resolution** in applications may combine local host files, caches, mDNS, traditional DNS, or other OS-dependent mechanisms.

## 12. How Does DNS Work?

An application needing the address of `www.example.com` usually asks a **resolver** to look up DNS records.

### 12.1. Core Components

- **Stub resolver:** component close to the application, typically invoked via OS/library APIs.
- **Recursive resolver:** service that performs/orchestrates lookups and may store cached responses.
- **Authoritative nameserver:** source providing authoritative DNS data for a zone in the hierarchy.
- **Root and TLD delegations:** referral points used to locate the appropriate authoritative server.

```mermaid
flowchart LR
    A["Browser / Application"] --> B["OS / stub resolver"]
    B --> C["Recursive resolver"]
    C -->|When uncached: query/delegation| D["DNS root / TLD / authoritative"]
    D --> C
    C --> B
    B --> A
```

This diagram shows the **logical flow of responsibilities**. In practice, resolvers use caches, may already hold delegations, query multiple authoritative nameservers, or use encrypted transport on the leg to the resolver.

### 12.2. Conceptual Full Lookup Sequence

1. The application requests records associated with `www.example.com`, typically A and/or AAAA.
2. The stub resolver checks local mechanisms or queries the configured recursive resolver.
3. If the recursive resolver has a valid cached entry, it can return the result from cache.
4. Otherwise, the resolver locates the authoritative source for the target name following DNS delegation, obtaining the record or referrals.
5. The resolver returns the appropriate result to the application.
6. The application uses those addresses and its own connection policies to attempt communication.

**DNS success only completes the name lookup step.** It does not prove that TCP connect, TLS handshake, or HTTP requests will succeed.

### 12.3. Root Servers Do Not Store "Every Website"

Root DNS primarily provides **delegation** information at the top level. Resolvers follow referrals to TLD and authoritative zones. There is no single "central DNS server storing every domain name in the world."

### 12.4. Recursive Resolvers and Authoritative Nameservers Have Different Jobs

A recursive resolver serves client queries and may fetch answers from upstream sources; an authoritative server answers with **authoritative data for the zones it hosts**.

An organization can run both recursive and authoritative services on separate systems, yet the **protocol roles** remain distinct.

### 12.5. DNS Can Use UDP, TCP, and Other Transports

Traditional DNS commonly uses UDP port 53, while TCP port 53 is also used in appropriate situations. Modern deployments also support **DNS over TLS (DoT)** or **DNS over HTTPS (DoH)**, using transports/ports suited to each deployment.

Do not state that "DNS only uses UDP 53," "DNS must fit in a single packet," or "domains only resolve if UDP port 53 is open to every server."

## 13. DNS Records Related to Addresses and Services

DNS stores **many record types**, not just domain-to-IPv4 mappings.

| Record | General Function | Illustrative Example |
| --- | --- | --- |
| **A** | Name -> IPv4 address. | `www.example.com. A 192.0.2.20` |
| **AAAA** | Name -> IPv6 address. | `www.example.com. AAAA 2001:db8::20` |
| **CNAME** | Alias name pointing to another canonical name. | `app.example.com. CNAME web.example.com.` |
| **MX** | Mail exchanger receiving email for a domain, with priority. | `example.com. MX 10 mail.example.com.` |
| **NS** | Nameserver information for a zone/delegation. | `example.com. NS ns1.example.com.` |
| **TXT** | Application/policy text data. | Verification record or email policy. |
| **SOA** | Zone administrative info and parameters. | Primary, contact, serial, and timers. |
| **PTR** | Record used in reverse lookups in corresponding namespaces. | Reverse DNS for an IP address. |
| **SRV** | Specifies service location details in protocols that use it. | Service name, port, target host per SRV format. |
| **CAA** | Policy restricting which CAs may issue certificates under CAA rules. | Relevant issue/issuewild rules. |

The addresses in the table are **examples only**; they do not imply any live website is running there.

### 13.1. One Name with Multiple A/AAAA Records

```text
www.example.com. A     192.0.2.20
www.example.com. A     192.0.2.21
www.example.com. AAAA  2001:db8::20
```

Clients can receive **multiple addresses** and choose connection order per network/runtime policy. Having two A records does not prove traffic will split exactly 50/50 across two servers: caching, resolvers, DNS policy, client address selection, and reachability determine the real distribution.

### 13.2. Multiple Names Sharing One IP

```text
www.example.com.  A 192.0.2.20
docs.example.com. A 192.0.2.20
```

This is completely valid: a single IP can host **multiple websites or services**. After connecting, HTTP `Host` or `:authority` and TLS information help select the proper configuration.

### 13.3. CNAME Is Not an IP Address

```text
shop.example.com. CNAME web.example.com.
web.example.com.  A     192.0.2.20
```

`shop.example.com` points to **another name**, after which the resolver looks up the address data for the target name. CNAME has restrictions against coexisting with other DNS record types at the same owner name under standard DNS rules; you cannot freely place arbitrary records alongside a standard CNAME.

### 13.4. MX Does Not Have to Share an IP with the Website

The domain `example.com` can have one server cluster for HTTP and a completely separate cluster for email. **MX** does not identify a domain's web server.

### 13.5. PTR Does Not Authenticate Sender Identity

Reverse DNS can map an IP address back to a name via PTR records under `in-addr.arpa` or `ip6.arpa`. However, having a "clean-looking" PTR record does not guarantee the traffic is trustworthy or that the named domain owns the machine in a strict security sense.

### 13.6. DNS Records Do Not Describe Service Health

An A record can remain cached even when the target server is down, blocked by a firewall, or no longer listening on the desired port. DNS provides **naming data**, not end-to-end health checks.

## 14. TTL, DNS Caching, and Why "I Changed the IP" Doesn't Take Effect Everywhere Immediately

Many DNS records carry a **TTL (Time To Live)**, allowing resolvers/caches to retain the record for the specified duration subject to applicable policies.

### 14.1. An Example

```text
www.example.com. 300 IN A 192.0.2.20
```

Here `300` is a TTL of **300 seconds** in illustrative zone file syntax. A cache that just received the record can serve it while valid without re-querying the authoritative server immediately.

### 14.2. TTL Does Not Mean "Wait Exactly 300 Seconds and the Whole Internet Updates Together"

In reality:

- Different resolvers cached the record at different times.
- Operating systems, browsers, or applications may maintain their own caches.
- Resolvers may enforce minimum/maximum TTL caps or serve stale data depending on configuration.
- **Negative caching** can apply to non-existent names (`NXDOMAIN`) or missing record types (`NODATA`) per DNS rules.
- Updating a record on the authoritative server does not flush existing caches worldwide.

Therefore, migrating a service IP requires a **change and observation plan**, not simply editing the record and assuming every client sees it right away.

### 14.3. TTL Is Different from TCP Connection Lifetime

An expired DNS TTL **does not cause an already-open TCP connection to switch automatically to the new IP**. A client already connected to an endpoint may continue using that connection per protocol, pool, and network state.

If an application holds long-lived connection pools, DNS returning a new IP will not necessarily migrate existing connections immediately.

### 14.4. DNS Can Return Different Answers in Different Locations

A service using CDN/GeoDNS, traffic steering, round-robin, or split-horizon DNS may return different records depending on resolver, network region, or policy. Seeing different IPs on machine A and machine B does not prove one machine has broken DNS.

To debug, record the **query name, query type, resolver used, timestamp, and response**.

## 15. TCP/UDP Ports: Selecting the Transport Endpoint

A single host can run many services on the same IP. The transport layer uses **port numbers** to distinguish endpoints/services per protocol.

Both TCP and UDP have **16-bit** source/destination port fields:

\[
0\le \text{port}\le 65535.
\]

### 15.1. TCP 443 Is Not "IP 443"

```text
IP:       192.0.2.20
Protocol: TCP
Port:     443
```

Breakdown:

- IP delivers the packet to the appropriate host/destination IP.
- TCP provides a reliable, ordered byte stream under TCP's contract.
- The destination port helps the OS demultiplex/deliver transport data to the matching socket endpoint.

Port numbers **do not route packets across the Internet in place of IPs**; ordinary routers decide primarily on destination IP, though firewalls, NAT, and policy routing may **also inspect ports**.

### 15.2. A Few Familiar Ports

| Common Service/Protocol | Common Port | Transport | Notes |
| --- | ---: | --- | --- |
| Traditional HTTP | 80 | TCP | Services can be configured on other ports. |
| Common HTTPS | 443 | TCP | HTTP/1.1, HTTP/2 over TLS typically on TCP. |
| HTTP/3 / QUIC | 443 | UDP | QUIC uses UDP, not TCP. |
| Traditional DNS | 53 | UDP/TCP | Not the sole transport mechanism for DNS. |
| SSH | 22 | TCP | Can be configured on another port. |
| Server-to-server SMTP | 25 | TCP | Does not mean all mail submission uses 25. |
| NTP | 123 | UDP | Per standard service mechanism. |

These are **common defaults/conventions**, not guarantees of which protocol is actually running on a port. A program can serve HTTP on 8080, HTTPS on 8443, or custom services on any permitted valid port.

### 15.3. Commonly Described Port Ranges

Familiar port registry ranges:

- **System/Well-Known Ports:** 0–1023.
- **User/Registered Ports:** 1024–49151.
- **Dynamic/Private Ports:** 49152–65535.

This is a **registry classification**, not the sole rule an OS must follow when selecting client ephemeral ports. Actual ephemeral port ranges vary by OS configuration and can lie outside 49152–65535.

### 15.4. Source Port and Destination Port

When a client makes an HTTPS call:

```text
Client: 192.168.1.20 : 54001  ---TCP--->  Server: 203.0.113.10 : 443
        source IP    source port             dest IP       dest port
```

`54001` is just an example of an **ephemeral source port** the OS may choose. A client does not need "port 443" locally in order to use HTTPS; it connects **from an allocated local port** to **port 443 on the server**.

### 15.5. What Does "Open Port" Mean?

Depending on context, people say "port is open" when a process **binds/listens** on an endpoint, when a firewall allows traffic, or when probing from a given network shows a service responding.

These three conditions are distinct:

- A process listening locally.
- Firewall/NAT permitting a path to the endpoint.
- A client from the vantage point in question having a route, connecting, and being accepted by the application.

Saying "open port" without specifying **which host, interface IP, TCP vs. UDP, direction, and test vantage point** invites confusion.

## 16. A Single Port Is Not Enough to Uniquely Identify a Connection

For a TCP connection, consider the tuple:

```text
(source IP, source port, destination IP, destination port, protocol)
```

Example:

```text
Connection 1:
  192.168.1.20:54001 --TCP--> 203.0.113.10:443

Connection 2:
  192.168.1.20:54002 --TCP--> 203.0.113.10:443
```

Both share the same **destination IP and destination port**, yet have **different source ports**, so the OS distinguishes them as two separate TCP connections.

### 16.1. Why Can Thousands of Clients Connect to Port 443 Simultaneously?

An HTTPS server can listen with one socket on its local endpoint, while the OS creates/manages separate **connected sockets** for accepted connections.

The server serves many clients hitting the same destination IP/port because each connection is distinguished by its endpoint/protocol tuple. Never claim "port 443 can only serve one user at a time."

### 16.2. TCP Port 53 and UDP Port 53 Are Distinct

TCP and UDP have **separate port spaces per transport protocol**. A service can use both TCP 53 and UDP 53 for corresponding exchanges; the number 53 alone does not specify the socket type.

When debugging, specify **TCP/53** or **UDP/53** rather than saying "port 53 is open" after checking only one transport.

### 16.3. TCP, UDP, and Port Characteristics

| Property | TCP | UDP |
| --- | --- | --- |
| Exchange model | Connection-oriented byte stream. | Datagrams; no TCP-style connection setup required. |
| Data ordering | Delivers an ordered byte stream within a connection to the application. | Does not guarantee ordering between datagrams. |
| Retransmission | Built-in reliability/retransmission per TCP. | UDP itself provides no reliable retransmission. |
| Ports | 16-bit source/destination ports. | 16-bit source/destination ports. |
| Example uses | HTTPS over TCP, SSH. | Many DNS queries, QUIC/HTTP/3. |

Do not assume UDP is always faster than TCP for every workload. QUIC implements reliability and congestion control on top of UDP; performance depends on the entire protocol stack, network, and application.

### 16.4. "UDP Connect" Does Not Turn UDP into TCP

Many socket APIs allow calling `connect` on a UDP socket to set a default peer and filter/simplify send and receive operations. Doing so **does not perform a TCP three-way handshake**, nor does it add TCP ordering or retransmission guarantees.

### 16.5. Port 0 and Bind

In many socket APIs, binding to port `0` asks the operating system to **select an available local port** rather than running a standard application endpoint literally on "port 0."

Allocation details and privileges depend on the OS. This explains why test programs often bind port 0 and then query the actual port assigned by the system.

## 17. Sockets: Where IP and Port Meet in Code

A **socket** is an OS/runtime abstraction for network communication. A socket is typically associated with:

- **Address family:** e.g., IPv4 or IPv6.
- **Socket type/protocol:** e.g., stream/TCP or datagram/UDP.
- **Local address** and optionally a peer address.
- **Lifecycle state:** unbound, listening, connected, closed, etc., per the API.

### 17.1. TCP Server: bind -> listen -> accept

```python
import socket


def example_tcp_server() -> None:
    # API illustration only; DO NOT execute this function while reading.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(("127.0.0.1", 8080))
        server.listen()

        client, address = server.accept()
        with client:
            data = client.recv(4096)
            client.sendall(b"OK:" + data)
```

Explanation:

- `AF_INET` selects IPv4; `SOCK_STREAM` typically selects TCP in this setup.
- `bind(("127.0.0.1", 8080))` listens **on local IPv4 loopback**, without exposing the service to the Internet.
- `listen` prepares the socket to queue incoming connections per OS semantics.
- `accept` returns the **accepted connection socket** and peer address info.
- `recv` reads a chunk from the stream; it **does not guarantee receiving a complete application request**.

A production server must handle multiple clients, timeouts, errors, message framing, resource limits, and graceful shutdown. This simple example is neither an HTTP server nor TLS-encrypted.

### 17.2. TCP Client: Needs Destination Address and Port

```python
import socket


def example_tcp_client() -> bytes:
    # Not executed in this lesson; illustrates a loopback connection only.
    with socket.create_connection(("127.0.0.1", 8080), timeout=2) as sock:
        sock.sendall(b"HELLO")
        return sock.recv(4096)
```

The application needs the target endpoint. If a user supplies a **hostname** instead of an IP, the library/OS may resolve the name before selecting an address and attempting to connect.

### 17.3. Listening on Localhost vs. Listening on All Interfaces

```text
127.0.0.1:8080     -> IPv4 loopback, local host
0.0.0.0:8080       -> IPv4 wildcard bind per API/OS
[::1]:8080         -> IPv6 loopback
[::]:8080          -> IPv6 wildcard bind per API/OS
```

A wildcard-bound service **does not automatically become reachable by everyone on the Internet**: firewalls, NAT, network policies, routes, and IPv6 dual-stack behavior all matter.

Do not assume binding `[::]` always accepts IPv4 connections on every OS; dual-stack socket behavior can depend on socket options and system settings.

### 17.4. Sockets and File Descriptors

On many operating systems, sockets use handles/file descriptors and must be closed or released cleanly when no longer needed. IP/port are **communication metadata**, whereas the socket object/descriptor is a **program resource**.

Garbage collection may clean up wrapper objects eventually, but you should not rely on GC timing to close sockets promptly. Use `with`/`try/finally` or proper resource management idioms.

### 17.5. Connecting to an IP Does Not Prove Server Identity

If an attacker tampers with DNS or routing, an application may connect to an unintended endpoint. **TLS with certificate and hostname verification** authenticates the server under the configured trust model; TCP connection success alone does not prove you are talking to the intended website.

## 18. NAT: When Addresses/Ports Change at Network Boundaries

Many home networks have hosts using **private IPv4** behind a router/gateway assigned an external address by the ISP under an applicable deployment model.

**Network Address Translation (NAT)** rewrites IP address fields (and often ports) on packets passing through a device according to translation state/rules.

### 18.1. An Example of Source Address and Port Translation

```text
Inside LAN:
Client: 192.168.1.20:54001  -> Server: 198.51.100.20:443 TCP

After NAT/PAT on gateway (illustrative):
Gateway: 203.0.113.5:62010 -> Server: 198.51.100.20:443 TCP
```

The outside server sees the **translated source IP/port** along the packet's path. The gateway maintains state mappings so reply packets can be translated back and delivered to the internal client.

The external IPs above belong to TEST-NET and are illustrative only, not live reachable public IPs.

### 18.2. PAT/NAPT and Multiple Clients Sharing One External IPv4

When multiple connections from a LAN share one external address, the device typically uses **port translation** and connection fields to distinguish sessions.

```text
192.168.1.20:54001 --\
                      +--> NAT public IP 203.0.113.5 with distinct external ports
192.168.1.21:51002 --/
```

This does not mean all traffic from both clients merges into a single TCP connection. The device tracks individual mappings/flows per policy.

### 18.3. NAT Does Not Replace Firewalls or Application Security

NAT is **address/port translation**. NAT devices often combine stateful firewall/filtering policies, yet the two concepts are distinct.

Never claim "a machine behind NAT cannot be attacked" or "IPv6 without NAT is inherently insecure." Firewalls, patching, authentication, authorization, and service hardening remain separate defense layers.

### 18.4. Port Forwarding

To let an internal service receive inbound traffic through a NAT gateway, a port forwarding rule can be configured:

```text
203.0.113.5:8443 TCP ---> 192.168.1.20:443 TCP
```

This is an **example rule**. Actual public reachability, router/policy support, and an active listener are required; ISPs using CGNAT or nested NAT layers can make a single rule on a home router **insufficient**.

Port forwarding **exposes a path to a service**, so authentication, TLS, firewalling, access control, and attack surface must be evaluated carefully.

### 18.5. NAT and Available Ports

When translating many outbound flows onto a single external IP, NAT consumes state entries and a finite pool of ports per policy. Rapid short-lived connections, mapping timeouts, and NAT limits can affect connectivity and performance.

Thus, having "plenty of CPU headroom" does not guarantee a gateway can sustain unlimited concurrent translated connections.

### 18.6. IPv6 Does Not Need NAT44 for Address Exhaustion Like IPv4

IPv6 has a vast address space capable of assigning globally routable unicast addresses to many hosts. Still, reachability depends on **routing, firewalls, and policy**.

There is no absolute rule that "IPv6 always connects directly with zero NAT/proxies/tunnels." Translation/transition mechanisms between IPv4 and IPv6 and other network architectures are used when needed.

## 19. DHCP and Address Configuration: Who Gives a Machine Its IP, Gateway, and DNS?

When a laptop joins Wi-Fi, it may receive settings such as:

- IPv4 address and subnet mask/prefix.
- Default gateway/router.
- Suggested DNS resolver addresses.
- Lease duration and additional options.

In many IPv4 networks, **DHCP** delivers this configuration automatically. In IPv6, mechanisms such as RA/SLAAC and DHCPv6 are used depending on network design.

### 19.1. DHCP Is Not DNS

| DHCP | DNS |
| --- | --- |
| Provisions network configuration to a host per protocol and policy. | Resolves domain names and associated DNS records. |
| Can tell the host **which DNS resolver to query**. | The resolver returns data for **a queried name**. |
| Can provide IP, prefix, gateway, and lease. | Does not normally assign your laptop's IPv4 address when joining Wi-Fi. |

### 19.2. A High-Level IP Configuration Flow

```text
Laptop joins Wi-Fi
    |
    v
Applicable link established
    |
    v
Receive/configure IP + prefix + route/gateway + DNS resolver
    |
    v
Can resolve domains and attempt connections via routes
```

Being "connected to Wi-Fi" **does not prove** that DHCP succeeded, a route to the Internet works, DNS responds, or an HTTPS service will reply.

### 19.3. Changing IP Does Not Force Changing MAC

When a host moves from network A to network B, its IP may change according to the new network's prefix and assignment policy. An interface's MAC may stay the same or change if MAC randomization is enabled or a different interface is used.

There is no mathematical formula such that "knowing a MAC lets you derive the assigned IPv4." Only lease/neighbor tables or a specific static configuration policy tie those values together at a given time.

### 19.4. VPNs and Virtual Interfaces

When enabling a VPN, a host can gain a virtual interface/tunnel with its own IP and routes. Traffic to a website may go through the VPN or directly per routing policy; DNS queries may also route to a different resolver.

Consequently, DNS answers and routing paths to an IP can differ **before and after connecting a VPN**, even though the domain name stays the same.

## 20. Firewalls and Load Balancers: Multiple Layers Can Allow, Deny, or Route Traffic

Resolving a hostname to a destination IP does not guarantee connectivity, because devices along the path enforce policies:

```mermaid
flowchart LR
    A["Client"] --> B["LAN gateway / firewall"]
    B --> C["Internet / routing"]
    C --> D["Firewall / load balancer"]
    D --> E["Reverse proxy"]
    E --> F["Backend application"]
```

### 20.1. Firewalls Can Inspect Multiple Criteria

A policy can check:

- Source/destination IP and subnet.
- TCP/UDP protocol and source/destination ports.
- Connection/flow state.
- Interface, security zone, identity-based, or time-based rules.
- Application-layer protocol data on appliances capable of deep inspection.

"TCP port 443" does not mean every packet to that port is allowed; firewalls can enforce additional conditions.

### 20.2. Load Balancers Distribute One Endpoint Across Multiple Backends

A public IP can be a load balancer's frontend, while requests are forwarded to backends with separate internal IPs. Backends may be chosen based on health, route, hostname, cookies, or policy.

Hence, the IP seen by the client is **not necessarily the IP of the final application process** handling the request.

### 20.3. Reverse Proxies Route by Domain Name

A reverse proxy commonly accepts requests on a shared IP/port and then routes to different backends based on hostname, path, or other rules:

```text
www.example.com  ──┐
                   ├--> 192.0.2.20:443 (proxy) --> matching backend
docs.example.com ──┘
```

Therefore, **"multiple domains on one IP" is not a bug**. At the application layer, the requested hostname still determines which site serves the response.

### 20.4. Hostname Alone Is Not Security

If a server trusts a request solely based on the `Host` header, a client can send a forged header value. Servers should validate allowed hostnames per configuration and still enforce proper **authentication/authorization** for sensitive resources.

## 21. End-to-End Example: Accessing an HTTPS Website from a Home Network

Suppose:

- Laptop has IPv4 `192.168.1.20/24` and MAC `02:11:22:33:44:55`.
- LAN gateway is `192.168.1.1`, MAC `02:aa:bb:cc:dd:01`.
- Gateway uses NAT with illustrative external IPv4 `203.0.113.5`.
- User enters `https://www.example.com/books`.
- The example DNS system returns A record `198.51.100.20` for `www.example.com`.
- HTTPS uses **TCP 443** in this scenario (excluding HTTP/3/QUIC to keep the diagram simple).

All external IPs and MACs above are **hypothetical test values**, not the real configuration of `example.com`.

### 21.1. Step 1 — Parse the URL

The browser sees:

```text
scheme: HTTPS
host:   www.example.com
port:   443 (HTTPS default in this scenario)
path:   /books
```

This is not yet "finding the website's MAC." The browser needs an **appropriate IP address for the host** and a connection path.

### 21.2. Step 2 — DNS Lookup

The application asks the resolver for A/AAAA records per configuration and policy. In this example:

```text
DNS query:  www.example.com. IN A
DNS answer: www.example.com. IN A 198.51.100.20
```

DNS answers may come from cache; not every visit triggers queries all the way to root/TLD/authoritative servers.

### 21.3. Step 3 — Determine Route and Next Hop

Because `198.51.100.20` is outside subnet `192.168.1.0/24`, the laptop chooses gateway `192.168.1.1` as the next hop from its routing table.

At this step, there are two distinct addresses:

```text
Packet destination IP  = 198.51.100.20
Next-hop IPv4 on LAN   = 192.168.1.1
```

### 21.4. Step 4 — Resolve Next-Hop MAC

If no valid neighbor entry is cached, the laptop uses ARP to resolve the MAC of `192.168.1.1`:

```text
192.168.1.1 --> 02:aa:bb:cc:dd:01
```

The laptop **does not need** the MAC of the remote server on the Internet. On the first local frame:

```text
Ethernet source MAC = 02:11:22:33:44:55 (laptop)
Ethernet dest MAC   = 02:aa:bb:cc:dd:01 (gateway)
IP source           = 192.168.1.20
IP destination      = 198.51.100.20
TCP source port     = 54001 (example)
TCP dest port       = 443
```

### 21.5. Step 5 — Gateway Routing and NAT

The gateway receives the frame, inspects the IP packet, checks routes, and performs NAT per the illustrative configuration:

```text
Before NAT:
192.168.1.20:54001 -> 198.51.100.20:443 TCP

After NAT:
203.0.113.5:62010 -> 198.51.100.20:443 TCP
```

The gateway forwards the packet on its outbound link with the **link-layer header of that hop**. Downstream routers generally do not see the laptop's original MAC inside ordinary IP packets; they use link addresses/identifiers for **the link they are currently handling**.

### 21.6. Step 6 — Establish TCP and TLS

In the HTTPS-over-TCP scenario:

1. TCP establishes a logical connection to the server's TCP 443 endpoint.
2. Client and server perform the **TLS handshake** per negotiated version/settings.
3. The client verifies the certificate and hostname against its trust policy.
4. Both sides exchange HTTP messages over the protected connection.

Do not conclude from "TCP connect succeeded" that TLS is valid or the website is ready to serve HTTP cleanly.

### 21.7. Step 7 — Server Handles Request by Hostname/Path

`www.example.com` may share an IP with `docs.example.com`. The web server/reverse proxy uses the hostname in TLS/HTTP and the path `/books` to pick the appropriate backend handler.

The server may return HTML, JSON, an authorization error, or an internal server error; this belongs to **application logic**, not MAC addressing.

### 21.8. Step 8 — Response Returns

On the return path, the gateway uses its NAT mapping to translate the response back to `192.168.1.20:54001`. The OS delivers the payload to the matching TCP connection socket; the browser decrypts TLS and processes the HTTP response.

### 21.9. Summary Sequence Diagram

```mermaid
sequenceDiagram
    participant U as Browser
    participant DNS as DNS resolver
    participant L as Laptop network stack
    participant G as Gateway/NAT
    participant S as HTTPS endpoint
    U->>DNS: Query A/AAAA for www.example.com
    DNS-->>U: Example IP address
    U->>L: Connect to destination IP, TCP 443
    L->>G: LAN frame to gateway MAC
    G->>S: Forward/NAT, route across networks
    S-->>G: Return traffic for mapping
    G-->>L: Reverse-translate, forward to laptop
    L-->>U: Socket data to browser
```

This diagram omits multi-packet TCP, TLS, and HTTP details; the goal is to highlight how **each layer has its own job**.

### 21.10. What If IPv6 or HTTP/3 Is Used?

- With globally routed IPv6 without corresponding NAT translation, source/destination IPs can stay unchanged across routers in a standard path, while MAC addresses still **change per link**.
- With HTTP/3, application transport uses **QUIC over UDP**, typically UDP port 443, rather than the TCP handshake in this example.
- A resolver may return both A and AAAA records; the client selects connection order/strategy per policy rather than strictly "always trying A first."

**The core separation stays identical:** domains support naming, IPs support routing, ports/transports select endpoints, and link-layer frames carry per-hop link identifiers.

## 22. TLS, HTTPS, and Hostnames: Why the Right IP Doesn't Guarantee the Right Website

IP and port let an application **locate and open a communication path** to an endpoint. For HTTPS access, however, the application must also verify the **intended service identity**.

### 22.1. TLS Verifies Server Identity by Hostname

A browser visiting `https://www.example.com` typically verifies that the presented TLS certificate matches the URL's hostname, chains to a trusted CA under policy, and satisfies other security requirements.

Connecting to `198.51.100.20:443` only identifies an IP/port in the example. It does not prove that endpoint **is authorized to represent `www.example.com`**.

### 22.2. Server Name Indication (SNI)

When multiple websites share one TLS IP/port, the client can send the requested server name via **SNI** so the server selects the matching configuration/certificate. Whether SNI is encrypted/hidden depends on TLS extensions and deployment support; do not treat **traditional DNS lookups or standard TLS** as keeping visited domains completely secret on the wire.

### 22.3. HTTP `Host` and `:authority`

Once a secure connection is established:

- HTTP/1.1 typically uses the `Host` header.
- HTTP/2 and HTTP/3 use the `:authority` pseudo-header per protocol semantics.

These fields inform the application/reverse proxy of the **requested host** when multiple sites share an endpoint. They do not replace **permission checks and user authentication**.

### 22.4. Visiting an IP Literal Can Trigger Certificate Errors

If you type `https://198.51.100.20`, the browser validates TLS identity against the **requested IP literal**, not the original domain name. If the certificate is valid only for `www.example.com`, verification against the IP literal can fail even though the IP hosts that site.

That is why "works by IP" and "works by domain" are not always equivalent tests for HTTPS.

### 22.5. DNSSEC, DoH, and HTTPS Protect Different Things

| Technology | Primary Goal | What It Does Not Do by Itself |
| --- | --- | --- |
| **DNSSEC** | Enables cryptographic verification of authenticity/integrity for signed DNS data along a trust chain. | Does not encrypt DNS queries for confidentiality; does not prove the HTTPS server is up. |
| **DNS over HTTPS (DoH)** | Encrypts the DNS query transport between client and DoH resolver over HTTPS under its trust model. | Does not replace TLS/authorization for the destination website itself. |
| **DNS over TLS (DoT)** | Protects DNS exchanges over TLS with a supporting resolver. | Does not verify HTTP content from target websites. |
| **HTTPS/TLS** | Secures and authenticates application communication per certificate/hostname policy. | Does not guarantee business data accuracy, bug-free server logic, or unchanging IP routes. |

A well-engineered system layers these protections properly rather than treating one mechanism as a substitute for all others.

## 23. Using Python to Inspect Addresses Offline

Python's standard `ipaddress` module validates syntax and performs prefix math. The examples below **compute purely on values**, sending zero packets onto the network.

### 23.1. Analyzing IPv4 and Subnets

```python
import ipaddress


interface = ipaddress.ip_interface("192.168.1.70/26")
network = interface.network

assert str(interface.ip) == "192.168.1.70"
assert str(network) == "192.168.1.64/26"
assert str(network.netmask) == "255.255.255.192"
assert network.num_addresses == 64

assert ipaddress.ip_address("192.168.1.100") in network
assert ipaddress.ip_address("192.168.1.130") not in network
```

Note that `ip_interface` holds **both an interface IP and its prefix**, whereas `ip_network` represents the network block itself. Mixing the two types can cause bugs in membership tests or network comparisons.

### 23.2. IPv6 and `/64` Networks

```python
import ipaddress


interface6 = ipaddress.ip_interface("2001:db8:1234:5678::20/64")
network6 = interface6.network

assert str(network6) == "2001:db8:1234:5678::/64"
assert network6.num_addresses == 2 ** 64
assert ipaddress.ip_address("2001:db8:1234:5678::99") in network6
assert ipaddress.ip_address("2001:db8:1234:5679::1") not in network6
```

These checks operate on **address/prefix structure**; they do not verify routing or whether an interface is active.

### 23.3. Distinguishing IP Literals from Domain Names

```python
import ipaddress


def parse_ip_literal(text: str):
    try:
        return ipaddress.ip_address(text)
    except ValueError:
        return None


assert str(parse_ip_literal("192.0.2.20")) == "192.0.2.20"
assert str(parse_ip_literal("2001:db8::20")) == "2001:db8::20"
assert parse_ip_literal("www.example.com") is None
```

This helper only recognizes IP syntax supported by `ipaddress`. A string that fails IP parsing is **not necessarily** a valid domain name; domain validation requires rules matching DNS/IDNA and application constraints.

### 23.4. Parsing URLs, Hostnames, and Ports

```python
from urllib.parse import urlsplit


url = urlsplit("https://www.example.com:8443/books?q=network")

assert url.scheme == "https"
assert url.hostname == "www.example.com"
assert url.port == 8443
assert url.path == "/books"
assert url.query == "q=network"
```

`urlsplit` merely **parses URL syntax**—it performs no DNS lookups, opens no sockets, and does not prove the hostname is safe. For user-supplied URLs, applications must enforce scheme, host/IP, redirect, port, and SSRF policies.

### 23.5. IPv6 Literals in URLs Require Square Brackets

```python
from urllib.parse import urlsplit


parsed = urlsplit("https://[2001:db8::20]:8443/books")

assert parsed.hostname == "2001:db8::20"
assert parsed.port == 8443
```

The brackets `[ ]` separate colons **inside the IPv6 address** from the colon introducing the **port in the URL authority**.

### 23.6. Validating Port Numbers Numerically

```python
def is_port_number(value: object) -> bool:
    return type(value) is int and 0 <= value <= 65535


assert is_port_number(443)
assert is_port_number(0)
assert not is_port_number(65536)
assert not is_port_number(-1)
assert not is_port_number("443")
assert not is_port_number(True)
```

Being **numerically valid** does not mean port 0 can be used as a normal service destination port, that binding is permitted, or that a process is listening. Those require OS/API-level checks.

## 24. Observation Tools: Asking the Right Question at the Right Layer

When a website fails to open, inspect **layer by layer**, rather than only checking "does ping work."

### 24.1. Inspecting Address Configuration and Routes

Example commands **for learners to run on authorized machines if they wish to practice**, not commands executed within this lesson:

```text
Windows:
  ipconfig /all
  route print

Linux:
  ip addr
  ip route

macOS:
  ifconfig
  netstat -rn
```

Exact commands/syntax vary by OS/distribution. Questions to answer:

- Which interface currently has an IP?
- What are the prefix and default gateway?
- Is there a more specific route than the default route for the destination?
- Do VPN or container routes affect forwarding?

### 24.2. Checking DNS

```text
nslookup www.example.com

# On systems with dig:
dig A www.example.com
dig AAAA www.example.com
```

Answers can vary by time, resolver, and network location. When comparing results, note the **record type**; a name having an A record but no AAAA record does not mean the name does not exist at all.

### 24.3. Checking Neighbors

```text
Windows:
  arp -a

Linux:
  ip neigh
```

For IPv6, inspect neighbor entries per corresponding interface. Do not expect `arp -a` to show the MAC of a remote Internet server; it relates primarily to local-link neighbors per protocol.

### 24.4. Checking Local Listening Ports

```text
Windows:
  netstat -ano

Linux:
  ss -lnt
  ss -lnu
```

`ss -lnt` focuses on listening TCP sockets per options; `ss -lnu` inspects UDP sockets. A port missing from your local listening list **does not prove** that port is closed on a remote server.

### 24.5. Testing Application Connectivity

```text
curl -I https://www.example.com/
curl -v https://www.example.com/
```

`curl -v` can display DNS, TCP connection, TLS, and HTTP steps depending on version/settings. Behavior is affected by proxies, DNS, and certificates. For deeper inspection, authorized network traces/packet captures may be used while protecting sensitive data.

### 24.6. Ping and Traceroute

`ping` typically uses ICMP echo depending on the environment; `traceroute` or `tracert` observes hop paths using probe packets and TTL/Hop Limit expiration.

Failing to receive ping replies is **insufficient** to conclude a web server is down: firewalls may drop ICMP or limit replies. Conversely, a successful ping **does not** prove TCP 443/TLS/HTTP works.

### 24.7. Do Not Scan or Probe Unauthorized External Systems

When practicing connectivity or port commands, stick to **localhost, lab machines, or systems you administer/have permission to test**. This lesson teaches concepts and never asks for port-scanning third-party systems.

## 25. Layer-by-Layer Diagnosis: Where Did It Break?

A practical workflow uses a **decision tree** before changing configuration.

```mermaid
flowchart TD
    A["Cannot access website"] --> B{"Valid IP config and route present?"}
    B -->|No| B1["Check interface, prefix, gateway, VPN"]
    B -->|Yes| C{"Does hostname resolve the needed record type?"}
    C -->|No| C1["Check resolver, DNS cache, zone/records"]
    C -->|Yes| D{"Is there a path to IP and transport endpoint?"}
    D -->|No| D1["Check route, neighbor, NAT, firewall, port, server listener"]
    D -->|Yes| E{"Are TLS and hostname valid?"}
    E -->|No| E1["Check certificate, system clock, SNI/hostname, chain"]
    E -->|Yes| F{"Do HTTP and application logic respond properly?"}
    F -->|No| F1["Check proxy, application logs, permissions, backend, DB"]
    F -->|Yes| G["Working per verified criteria"]
```

This diagram is intentionally simplified: a system can have **multiple simultaneous failures**. No single check definitively validates every layer.

### 25.1. "Connected to Wi-Fi" but Websites Do Not Open

**Possibilities to separate:**

- Wi-Fi association succeeded, but the host never received a valid IP/prefix.
- Gateway/route is missing or unusable.
- The DNS resolver is unreachable or unresponsive.
- A captive portal or network policy restricts traffic.
- The target service or its HTTPS configuration has an error.

**How to reason:** inspect IP/interface, routes, test name resolution, test an authorized endpoint, and inspect TLS/HTTP specifically. Do not immediately change DNS settings before confirming DNS is actually failing.

### 25.2. "IP Works, Domain Name Fails"

Possible causes:

- DNS query failed, returned a different address, or hit stale cache.
- Multiple virtual hosts share that IP and require a hostname.
- HTTPS certificate/name validation differs when connecting via IP literal.
- Proxies or policies treat domain names differently from raw IPs.

**Takeaway:** this difference **points toward** DNS/hostname or application-layer issues, though it does not prove DNS alone is broken.

### 25.3. "DNS Returns an IP, but TCP Connect Times Out"

DNS finished resolving, yet TCP packets may not reach the server or replies may not return due to routing, firewalls, NAT, an unresponsive server, or network loss.

**Timeout vs. Connection Refused:** on many systems, **refused** corresponds to an active rejection such as a TCP RST or equivalent condition; **timeout** means no decisive response arrived before the wait limit. Behavior still varies with firewalls, proxies, and OS; always read the exact error.

### 25.4. "TCP 443 Connects, but HTTPS Reports an Error"

The server may not actually speak TLS on that port, the certificate may be invalid, the hostname may mismatch, protocol/ciphers may be incompatible, or an intercepting proxy/protocol mismatch may occur.

**TCP success ≠ TLS success ≠ HTTP success.** Identify which exact step failed rather than lumping everything under "port failed to open."

### 25.5. "Works on Localhost, Other Machines Cannot Connect"

Check:

- Did the app bind only to `127.0.0.1`/`::1` rather than an externally reachable interface?
- Is a host firewall blocking inbound traffic?
- Do the two machines have a route between them?
- If behind NAT, is appropriate policy/port forwarding in place?
- Does the app enforce allowed hostnames?

Remember: **a process "listening"** does not imply **reachable from every network**.

### 25.6. "One Domain Has Two Different IPs"

This can come from load balancing, CDNs, dual-stack A/AAAA, regional DNS policies, differing cache timestamps, or one resolver serving stale/wrong data.

To conclude anything, compare:

```text
Timestamp | Resolver | Query name | Query type | Answer | TTL
```

Do not declare a machine "hacked" simply because DNS returned a different IP, nor ignore spoofing risks if concrete anomalies appear.

### 25.7. "Router MAC Differs from Server MAC"

This is typically **normal behavior**. Ethernet frames on each link carry MACs for that hop; routers do not carry the laptop's Ethernet MAC unchanged across the Internet.

### 25.8. Quick Symptom Table

| Symptom | Layer/Possibility to Check First | What Cannot Be Assumed Immediately |
| --- | --- | --- |
| No IP or default route. | Interface config, DHCP/RA, network policy. | "DNS server is broken." |
| ARP/ND for gateway fails to resolve. | Local link, VLAN, neighbor, gateway. | "Remote web server uses the wrong port." |
| DNS `NXDOMAIN`. | Name non-existent on resolver path, or split-DNS/config issue. | "Web server is definitely turned off." |
| DNS `SERVFAIL`. | Resolver/authoritative/delegation/DNSSEC depending on context. | "Domain name does not exist." |
| TCP connect refused. | Endpoint, server listener, firewall/proxy active reject. | "DNS is definitely wrong." |
| TCP connect timeout. | Routing, packet filtering, NAT, server/return path. | "No listener on port" with 100% certainty. |
| TLS hostname mismatch. | Hostname and TLS certificate/policy. | "IP packets couldn't reach the server." |
| HTTP 404. | Application/proxy/path/routing. | "Ethernet network has no frames." |
| HTTP 503. | Availability/policy of proxy/backend. | "Client source port was wrong." |
| Only IPv6 fails. | AAAA, v6 routing, neighbor/ICMPv6, v6 firewall. | "DNS is completely down." |

Standard HTTP and DNS status codes follow protocol semantics; they do not automatically pinpoint the **root cause** when intermediate devices can generate responses.

## 26. Security and Privacy Across the Four Identifiers

Each layer carries distinct risks. Never treat an address, port, or domain name as **proof of identity**.

### 26.1. MAC Spoofing and Randomization

MAC addresses can be changed or forged in certain environments. Using a MAC as a "password" to authenticate users is risky. Modern devices also **randomize MACs** when scanning or joining Wi-Fi to curb long-term tracking.

A network policy may use MACs as an **operational signal**, while critical access control requires stronger authentication and authorization.

### 26.2. ARP/ND Spoofing

With suitable network positioning, an attacker may inject forged neighbor announcements so hosts send traffic to an unintended next hop. Switch protections, network access authentication, and monitoring reduce risk depending on infrastructure.

**End-to-end TLS** limits reading/tampering of application contents when TLS verification is properly enforced, though it cannot replace LAN availability and local link security.

### 26.3. IP Spoofing and Client Identification

Source IPs in packets can be spoofed in certain technical contexts; NAT and proxies also mean the IP seen by a server **may not match the end user's device IP**.

Applications must not treat IP addresses as user authentication proof. With proxies, forwarded headers such as `X-Forwarded-For` should be trusted **only when coming from managed, properly configured proxies**; clients can spoof headers if unfiltered.

### 26.4. Open Ports and Attack Surface

A service listening on a public interface can be reached by anyone permitted by network policy. Best practices include:

- Bind only necessary addresses.
- Restrict inbound traffic via firewalls/network policies.
- Require application-level authentication/authorization.
- Keep software patched, enforce resource limits, and maintain appropriate logs.
- Use TLS when transport confidentiality/integrity is needed.

Moving a service from port 443 to an arbitrary port **is not a primary security control**; observers or scanners can still discover the endpoint.

### 26.5. DNS Spoofing and Cache Poisoning

Compromised resolvers or DNS paths can return falsified records. DNSSEC enables verification of signed records along a trust chain; DoT/DoH protect the transport leg to the resolver; TLS with hostname verification protects application communication independently.

These mechanisms serve **different goals** and must not be conflated.

### 26.6. Domain Names and User Metadata

A domain name alone does not reveal which individual user is connecting. Still, DNS queries, SNI/network metadata, and server logs can reveal browsing behavior under certain threat models.

Services should minimize retention, control log access, and avoid logging URL query strings containing tokens or sensitive data.

### 26.7. Server-Side Request Forgery (SSRF)

If an application accepts a user-supplied URL and fetches it server-side, a domain could resolve to an **internal address, loopback, or metadata service** reachable by that server. This is an SSRF risk.

Defenses must validate **scheme, host, resolved IP addresses, redirects, ports, and egress policy**, while mitigating time-of-check to time-of-use gaps across DNS resolution. A naive regex like "URL ends in `.com`" is wholly insufficient.

### 26.8. Domain Control Does Not Equal Content Safety or Ownership

Someone able to edit DNS records does not automatically hold rights to view all data on a server, and a web server with a valid certificate can still serve malicious or wrong content due to application bugs or account compromise.

**Server authentication, user authorization, and data integrity** remain separate layers.

## 27. Four Questions When Designing a Network API

When designing clients and servers, separate:

1. **Naming and identity:** does the client locate the service by domain or static endpoint? Is hostname verification required?
2. **Path and addressing:** which IP versions (IPv4/IPv6), routes/next hops, and NAT/proxies affect the path?
3. **Transport:** TCP, UDP/QUIC, or another transport? What are the ports, timeouts, retries, framing, and congestion behaviors?
4. **Application logic:** which API is called, who is authorized, what inputs are valid, and what defines success?

### 27.1. Example Design: A Book Lookup API

Business request:

```text
GET https://catalog.example.com/books/BK-127
```

Under an illustrative design:

- `catalog.example.com` is the human/service hostname.
- DNS resolves one or more IP endpoints.
- HTTPS typically uses TCP 443 or QUIC/UDP 443 depending on negotiated protocol.
- Each hop carrying packets uses the link-layer address appropriate for that link.
- The server authenticates the request if required, looks up the book, and returns JSON.

Changing backend IPs or adding a load balancer **does not have to change the public URL** when naming and reverse proxying are designed cleanly.

### 27.2. An Endpoint Needs Clear Operational Contracts

Example specification:

```text
Service name: catalog.example.com
Scheme:       HTTPS
Protocol:     HTTP/1.1 or HTTP/2 over TLS/TCP (per deployment)
Port:         443
Path:         /books/{book_id}
Auth:         Per application policy
Timeout:      Bounded on client and server
Response:     HTTP status + JSON per contract
```

This is an **example specification**, not a live endpoint. Adding IPv6, CDNs, caching, and retries must preserve API semantics even though connection mechanics change.

### 27.3. Do Not Confuse Location with Identity

IP/port describes a **network location/connection endpoint**, whereas a domain describes a **logical name** and identity must be verified appropriately.

An IP can move to another machine; a domain can point to new addresses; a port can be reused by a different service over time. Never use IP, port, or MAC as durable business primary keys (like user IDs or order IDs).

## 28. Integrated Scenario: Reachable on LAN, Unreachable Over the Internet

A development team runs a web app on a laptop and reports:

> "On the host machine `http://localhost:8080` works, but a colleague on another network cannot open `http://catalog.example.com:8080`."

Use the four identifier concepts to analyze this systematically, **without jumping straight to "DNS is broken."**

### 28.1. Step 1 — Bind Address

If the server binds only `127.0.0.1:8080`, it accepts connections solely on local IPv4 loopback. Pointing DNS for `catalog.example.com` to an external IP **does not magically turn a loopback listener into an Internet listener**.

### 28.2. Step 2 — IP and Routing

Suppose the laptop has private IP `192.168.1.20`. A colleague on another network **cannot directly route across the public Internet** to that private IP by default.

Determine the actual path infrastructure: VPN/private routing, public IP, NAT gateway, reverse proxy, or deployment platform.

### 28.3. Step 3 — DNS

`catalog.example.com` needs a record pointing to an endpoint reachable from the test location. If DNS points to an old or incorrect IP, connection attempts fail even while the internal server runs fine.

Yet **correct DNS is only one prerequisite**—it does not replace routing, NAT, or firewall rules.

### 28.4. Step 4 — Port

The `:8080` in the URL targets **TCP port 8080** for HTTP over TCP in this example. You need:

- An active listener at the final destination.
- Port forwarding/mapping if NAT or a proxy sits in front.
- Firewalls permitting authorized sources.
- The backend actually handling requests.

If only TCP 443 is open on the gateway while the URL asks for 8080, you need an **explicitly configured proxy/port mapping**; ports do not alias automatically.

### 28.5. Step 5 — Authentication and Security

Exposing a test app over plain public HTTP risks leaking payloads and credentials. Real deployments should plan HTTPS/TLS, authentication, access restrictions, patching, and logging.

### 28.6. Diagram of Possible Failure Points

```mermaid
flowchart TD
    A["catalog.example.com"] --> B["DNS: returned IP address"]
    B --> C["Public route / VPN / valid path"]
    C --> D["Firewall / NAT / reverse proxy"]
    D --> E["Listener IP:port"]
    E --> F["HTTP handler"]
    F --> G["Application and data"]
```

If step E only has `127.0.0.1:8080`, earlier steps **cannot compensate** for a loopback-only listener. If step B is wrong, fixing the listener still leaves clients dialing the wrong IP.

### 28.7. Narrowing Without Exposing Unsafe Services

In an authorized lab setting:

1. Verify the local listener via `localhost`.
2. Verify the listener on the LAN interface IP from another machine **on the same authorized network**.
3. Verify DNS queries and record types from the client side.
4. Verify routing, firewalls, and proxies across intervening networks.
5. Only when required and approved by policy, expose an external endpoint behind proper security infrastructure.

This is a **layer-by-layer isolation workflow**, not instructions to publish an unprotected dev server onto the public Internet.

## 29. Practice Exercises and Solutions

The following exercises use **example addresses and hypothetical networks**, except where loopback or private ranges are specified. Do not probe or scan any external Internet systems to solve them.

### Exercise 1 — Match the Four Identifier Types

Given four values:

```text
A. 02:11:22:33:44:55
B. 192.168.1.20
C. 443
D. www.example.com
```

Match them to MAC, IP, transport port, and domain.

**Answer:** A is an illustrative MAC; B is a private IPv4 address; C is a port number (needs TCP/UDP specified to define an endpoint); D is a domain name.

### Exercise 2 — Using a MAC to Send Across the Internet?

A laptop and server sit on two different networks separated by multiple IP routers. Does the laptop need the **remote server's MAC** to send the first packet?

**Answer:** Normally **no**. The laptop selects a next hop via its routing table and resolves the local link address of that next hop (e.g., the default gateway's MAC). Routers build new frames for subsequent hops.

### Exercise 3 — How Long Is a MAC Address?

How many octets and bits are in the EUI-48 MAC `02:11:22:33:44:55`?

**Answer:** 6 octets, 8 bits each, totaling \(6\times 8=48\) bits. This is the common Ethernet/Wi-Fi format, though not every link technology mandates 48-bit addresses.

### Exercise 4 — What Does a Router Change?

In ordinary IP-over-Ethernet forwarding with no NAT or tunneling, consider three fields:

1. Destination Ethernet MAC.
2. Destination IP.
3. IPv4 TTL or IPv6 Hop Limit.

Which ones typically change as the packet passes through a router?

**Answer:** The link header is rebuilt so destination MAC matches the next hop; TTL/Hop Limit decrements per routing rules; destination IP stays unchanged without NAT/tunneling/address-rewriting mechanisms.

### Exercise 5 — Which Field Does a Switch Inspect?

A Layer 2 Ethernet switch forwards frames within a VLAN using its forwarding table. Which addresses does it typically learn and look up?

**Answer:** It learns the **source MAC** from incoming frames and looks up the **destination MAC** when forwarding, within the matching forwarding table/VLAN. Switches do not query DNS domain tables to forward standard Ethernet frames.

### Exercise 6 — Bit Lengths of IPv4/IPv6

How many bits are in an IPv4 address? How many in IPv6?

**Answer:** IPv4 has 32 bits; IPv6 has 128 bits. Text character length is not the address bit length.

### Exercise 7 — A `/24` Network

A host has `192.168.1.20/24`. Identify the network address, subnet mask, and number of addresses in the `/24` block.

**Answer:** Network `192.168.1.0/24`, mask `255.255.255.0`, total addresses \(2^8=256\). Under traditional IPv4 host/broadcast conventions, 254 host addresses remain assignable, though "subtract 2" does not apply to every prefix type.

### Exercise 8 — A `/26` Network

Which network contains `192.168.1.70/26`?

**Answer:** `192.168.1.64/26`, because `/26` uses blocks of 64 addresses and last octet 70 falls in 64–127. Mask is `255.255.255.192`; traditional broadcast address is `192.168.1.127`.

### Exercise 9 — Comparing Two Subnets

Are `192.168.1.70/26` and `192.168.1.130/26` in the same subnet under the given prefix?

**Answer:** No. The first host is in `192.168.1.64/26`; the second is in `192.168.1.128/26`. Standard IP communication between them requires a path via a router or supporting topology/policy.

### Exercise 10 — Private IPv4

Among `10.1.2.3`, `172.20.1.9`, `172.40.1.9`, and `192.168.10.5`, which belong to RFC 1918?

**Answer:** `10.1.2.3` is in `10/8`, `172.20.1.9` is in `172.16/12`, `192.168.10.5` is in `192.168/16`. `172.40.1.9` is **not** within RFC 1918's `172.16.0.0–172.31.255.255` block.

### Exercise 11 — Loopback

A server binds `127.0.0.1:8080`. Can another machine on the LAN reach that listener by sending TCP packets to the laptop's LAN IP by default?

**Answer:** No. `127.0.0.1` is loopback on the **host running the listener**, not bound on the LAN interface. A suitable interface binding plus allowed routes/policies would be needed.

### Exercise 12 — Compressing an IPv6 Address

Compress `2001:0db8:0000:0000:0000:0000:0000:0020`.

**Answer:** `2001:db8::20`. Use `::` at most once in an IPv6 address so the omitted zero count remains unambiguous.

### Exercise 13 — IPv6 Link-Local Range

Can `fe80::1234` serve as a globally routed server address across Internet routers in the ordinary way?

**Answer:** No. `fe80::/10` is **IPv6 link-local** and requires a link/interface scope. It serves local-link communication, not global unicast routing.

### Exercise 14 — Does IPv6 Have Broadcast?

Does IPv6 send broadcast packets like `255.255.255.255` to discover neighbors the way IPv4 ARP does?

**Answer:** No. IPv6 has no broadcast like IPv4; Neighbor Discovery uses ICMPv6 and appropriate multicast addresses.

### Exercise 15 — Who Does ARP Ask For?

Client `192.168.1.20/24` wants to connect to `198.51.100.20` via gateway `192.168.1.1`. On a traditional IPv4 Ethernet LAN, which IPv4 address will the initial ARP request typically ask for?

**Answer:** Usually **`192.168.1.1`**, the next-hop gateway, to obtain the MAC needed for the first-hop LAN frame. There is no reason to ARP directly for `198.51.100.20` if it is not on-link.

### Exercise 16 — ARP vs. DNS

Two questions:

- "Which MAC corresponds to the IPv4 gateway `192.168.1.1` on the LAN?"
- "What is the A record for `www.example.com`?"

Which protocol/mechanism applies to each?

**Answer:** The first uses **ARP** in IPv4 Ethernet; the second uses **DNS**. ARP does not look up websites, and DNS does not provide your LAN gateway's MAC.

### Exercise 17 — How Does IPv6 Find Neighbors?

On IPv6, do you use ARP or Neighbor Discovery to discover neighbor link info?

**Answer:** **Neighbor Discovery over ICMPv6** per specification, not ARP.

### Exercise 18 — Where Is the Domain in a URL?

Split `https://www.example.com:8443/books?q=network` into scheme, host, port, path, and query.

**Answer:** scheme `https`, host `www.example.com`, port `8443`, path `/books`, query `q=network`. Never refer to the entire URL as a domain name.

### Exercise 19 — A or AAAA Record?

To look up an **IPv4 address** in DNS, which record type do you query? What about **IPv6**?

**Answer:** A for IPv4; AAAA for IPv6. A domain may have both, one, or neither depending on configuration.

### Exercise 20 — DNS Aliasing

`catalog.example.com` has a CNAME pointing to `web.example.com`. Is a CNAME itself an IPv4 address?

**Answer:** No. A CNAME points to **another domain name**; the resolver then needs the A/AAAA records of the target name to obtain IP addresses.

### Exercise 21 — DNS TTL

A resolver just cached an A record with a 300-second TTL. The admin immediately updates the record on the authoritative server. Can we assert that every client worldwide will see the new IP at the exact same instant 300 seconds later?

**Answer:** No. Caches started their timers at different moments; resolver policies, browser/OS caches, and serve-stale behavior also vary. TTL is a cache lifetime rule, not a globally synchronized timer.

### Exercise 22 — TTL and Active TCP Connections

A client opened a TCP connection to IP A from DNS. Later, the A record changes to IP B and the old TTL expires. Does the existing TCP connection automatically migrate to IP B?

**Answer:** No. An established connection stays bound to its existing endpoints; a fresh DNS lookup only affects **new** connections, not open ones.

### Exercise 23 — One Domain, Multiple IPs

DNS returns two A records and one AAAA record. Can we assume every request balances evenly across three physical machines?

**Answer:** No. Client address selection, resolver behavior, caching, load balancers, and anycast all influence traffic. Multiple IPs also do not prove there are literally three physical machines.

### Exercise 24 — Multiple Domains, One IP

`www.example.com` and `docs.example.com` both have A record `192.0.2.20`. Is that necessarily a DNS error?

**Answer:** No. Reverse proxies and virtual hosting commonly serve multiple hostnames on one IP/port, selecting the backend using HTTP/TLS hostname metadata.

### Exercise 25 — Source and Destination Ports

Given:

```text
192.168.1.20:54001  --TCP-->  198.51.100.20:443
```

Identify source port, destination port, and transport.

**Answer:** source port 54001, destination port 443, transport TCP. The source and destination addresses are the two respective IPv4 values.

### Exercise 26 — Why Multiple Clients Can Share TCP 443

Two clients with different source ports connect simultaneously to `198.51.100.20:443`. Must the server open a new port 444 for the second client?

**Answer:** No. The OS distinguishes connections by the full endpoint/protocol tuple. One listening destination port can serve many concurrent connections.

### Exercise 27 — TCP/53 vs. UDP/53

A firewall permits UDP destination port 53 while blocking TCP destination port 53. Can we say "all traditional DNS over port 53 is allowed"?

**Answer:** No. TCP and UDP are separate transports; certain DNS exchanges require TCP 53 or alternative transports. Policies must specify both transport and direction.

### Exercise 28 — Port Bounds

Is `65535` valid in a 16-bit port field? Is `65536`?

**Answer:** 65535 is the maximum unsigned 16-bit integer value; 65536 is out of range. Some numerically valid ports also carry special meaning or privilege rules in APIs/OSes.

### Exercise 29 — Ephemeral Source Ports

Why does a client calling HTTPS on TCP 443 typically use a source port like 54001 rather than binding port 443 locally?

**Answer:** The OS allocates an **ephemeral source port** for outbound connections; the destination port specifies the service the client wants to reach. Many clients can use distinct source ports to talk to the same destination port.

### Exercise 30 — What Does NAT Change?

For the packet:

```text
LAN: 192.168.1.20:54001 -> 198.51.100.20:443
WAN: 203.0.113.5:62010 -> 198.51.100.20:443
```

Which fields changed in this example?

**Answer:** Source IP and source port were translated; destination IP/port stayed unchanged in the illustrative rule. This is **NAT/PAT**; DNAT or proxy configurations may rewrite other fields.

### Exercise 31 — NAT and User Identification

Can two people on the same home network appear to a server with the **same public source IPv4**?

**Answer:** Yes, if they share an external address via NAT. Public IP is **not a user identity key** and does not prove a single device or single account.

### Exercise 32 — Port Forwarding

An internal server listens on `192.168.1.20:443`. The gateway exposes `203.0.113.5:8443` with rule TCP 8443 -> 192.168.1.20:443. Assuming no other proxy/redirect, which port must external clients target?

**Answer:** Connect to destination **TCP 8443 at the public endpoint**, which the gateway forwards to internal TCP 443. Proper routing, public reachability, firewall rules, and listening service are required; the IPs are examples only.

### Exercise 33 — Private IP and the Internet

Can host `192.168.1.20` access HTTPS services on the Internet using NAT or a proxy?

**Answer:** Yes, if network connectivity and policy allow. Private IPv4 is not globally routed directly like public addresses, yet hosts can reach the outside through appropriate translation or proxying infrastructure.

### Exercise 34 — DHCP vs. DNS

A laptop needs IP `192.168.1.20/24`, gateway `192.168.1.1`, and resolver `192.168.1.1`. Which protocol typically assigns this IPv4 configuration automatically? Which protocol does the resolver use when looking up `www.example.com`?

**Answer:** DHCPv4 can provision those configuration settings per policy; DNS handles name lookups. DHCP is not the website's A record.

### Exercise 35 — HTTPS and Certificates

DNS returns the right IP and TCP connects to `:443`, yet the certificate does not match the requested hostname. Should we treat HTTPS as successful and ignore the name mismatch just because the IP matches?

**Answer:** No. Certificate/hostname validation is integral to TLS authentication under the trust model. Reaching an IP/port does not prove service identity.

### Exercise 36 — HTTP/3 and UDP 443

Someone states "HTTPS can only run over TCP 443." Why is this statement too narrow?

**Answer:** HTTPS with HTTP/1.1 or HTTP/2 typically runs over TLS/TCP, whereas HTTP/3 runs QUIC over **UDP**, commonly UDP 443. Services can also be configured on non-default ports per URL.

### Exercise 37 — Checking IPv6 URLs

How do you properly write IPv6 literal `2001:db8::20` with port 8443 in an HTTPS URL authority?

**Answer:** `https://[2001:db8::20]:8443/`. Square brackets separate the colons inside the IPv6 address from the port separator.

### Exercise 38 — Ping Works, Website Fails

A client can ping a server's IP, yet `https://server:443` fails. Why is ping insufficient?

**Answer:** Network-layer ICMP echo replies do not prove TCP/UDP port 443 is open, TLS handshakes succeed, certificates are valid, or the web app responds properly. Higher layers must be checked separately.

### Exercise 39 — DNS Works, "Connection Refused"

The app resolves the hostname to the expected IP but gets a TCP connection refused error. Name at least three possibilities to check.

**Solution:** No listener on that IP/port/transport; server bound only to loopback; firewall/proxy actively rejecting connections; service not started; wrong port configured. Inspect listeners and policies from the appropriate vantage point.

### Exercise 40 — Bound to `0.0.0.0`, Guaranteed Public Access?

A server succeeds with `bind(("0.0.0.0", 8080))` on a LAN machine. Can we conclude everyone on the Internet can reach the service?

**Answer:** No. An IPv4 wildcard bind listens across applicable local interfaces per OS, yet public routing, NAT, firewalls, ISP restrictions, and app policy still determine reachability.

### Exercise 41 — Do Root DNS Servers Store Every Website?

Someone thinks a recursive resolver just sends a query to a root server and directly receives the IPv4 of any website. What is wrong with this?

**Answer:** DNS is hierarchical; root servers generally return **delegations** for TLDs/zones. The resolver queries authoritative sources as needed and relies on caching to skip redundant lookups.

### Exercise 42 — Domain Ownership and Changing IPs

A website owner migrates a service from IP A to IP B. What needs to be managed so users can keep using the same URL?

**Solution:** Appropriate DNS records/traffic steering, caches/TTL planning, routing/policies, active listeners on the new endpoint, valid TLS certificates/hostnames, rollout/rollback planning, and error monitoring. The domain can stay constant while the endpoint IP changes.

### Exercise 43 — Does MAC Authenticate Devices?

A network admin argues "MACs cannot change, so passwords aren't necessary." Should this assumption serve as a primary authentication mechanism?

**Answer:** No. MAC addresses can be spoofed or changed, and devices commonly randomize them; serious access control requires proper authentication and policy management.

### Exercise 44 — Can Client IP Headers Be Spoofed?

A web service trusts `client_ip` alone to authorize access to private data. Why is this inadequate?

**Solution:** IPs can be shared via NAT/proxies and change across networks; forwarding headers can be spoofed unless sanitized by trusted proxies; user authorization must rely on real authentication/authorization mechanisms, not IP alone.

### Exercise 45 — Diagnosing Across All Four Identifiers

A colleague says: "`catalog.example.com` resolved in DNS, so MAC, IP, and port must all be fine." Refute this layer by layer.

**Solution:** DNS only supplies naming/IP data; local routes, neighbor entries, and gateway MACs can still fail; firewalls/NAT can drop packets; the target TCP port may lack a listener; TLS/HTTP can still fail. Successful name lookup validates just one step, not the whole path.

### Exercise 46 — Don't Confuse DNS with Application Data

A web server returns HTTP 404 for `https://www.example.com/books/unknown`. Can we conclude the domain's DNS is broken?

**Answer:** No. HTTP 404 indicates the application/proxy returned "not found" per HTTP semantics. DNS likely worked normally; inspect the path, resource, and application routing instead.

### Exercise 47 — Checking Address Provenance

A host in an example has `10.0.0.15` and `2001:db8::15`. Can we conclude it has real global IPv6 Internet connectivity just because `2001:db8::15` looks like global unicast?

**Answer:** No. `2001:db8::/32` is a **documentation** prefix, not a real public endpoint. Even with a legitimately allocated global prefix, routing, firewalls, and services must still be verified separately.

### Exercise 48 — What Defines a TCP Endpoint Connection?

Given two connections to one server:

```text
A: 192.168.1.20:54001 -> 198.51.100.20:443, TCP
B: 192.168.1.21:54001 -> 198.51.100.20:443, TCP
```

Are they necessarily the same connection just because source port 54001 and destination port 443 match?

**Answer:** No. The source IPs differ; the complete tuple (source IP, source port, destination IP, destination port, protocol) identifies them as two distinct TCP connections.

## 30. Checklist Before Designing or Debugging Connectivity

| Question | What to Verify |
| --- | --- |
| Is the input a URL, domain, IP, or MAC? | Parse the **right identifier type**; never put a domain where a MAC goes or a port where an IP goes. |
| On which link is this MAC used? | Identify the interface/next hop and matching L2/VLAN domain. |
| Does the interface have a valid IP and prefix? | Don't stop at "connected to Wi-Fi"; inspect actual network config. |
| Is the IP IPv4 or IPv6? | Track address family, A vs. AAAA records, and family-specific routes. |
| Is the address private, link-local, or loopback? | Do not mistake scoped ranges for globally routable endpoints. |
| Is the prefix calculation accurate? | Compute subnets using bits/prefix, not guessing from matching octets. |
| Is there a route to the destination IP? | Check routing tables, default gateway, VPNs, and policy. |
| Who is the next hop on the current link? | Use ARP for IPv4 or ND for IPv6 as applicable. |
| Does crossing a router change the MAC? | Distinguish per-hop link frames from end-to-end IP packets. |
| Are NAT or proxies present? | Identify translated addresses/ports, public reachability, and mappings. |
| Which resolver resolved the domain? | Record query name, query type, resolver, and timestamp. |
| Which A/AAAA/CNAME records exist? | Never assume a domain has exactly one IP. |
| Do DNS caching or TTLs affect visibility? | Distinguish authoritative records from cached answers. |
| Does the URL specify an explicit port? | If omitted, apply the default port for the scheme/protocol. |
| TCP or UDP? | A port number alone does not identify the transport protocol. |
| Which source port is the client using? | Read socket endpoints accurately; don't confuse source and destination. |
| Which IP/interface did the service bind? | Loopback, specific interface, or wildcard? |
| Are listener and inbound policies aligned? | Check firewalls, NAT forwarding, and service health. |
| Does HTTPS verify hostname properly? | Inspect TLS certificate, SNI/authority, and trust chain per policy. |
| What does the HTTP/application layer return? | Distinguish 404/403/5xx from DNS or transport failures. |
| Is there a reverse proxy or load balancer? | Identify the frontend endpoint vs. actual backend. |
| Are timeouts, retries, and limits configured? | Never assume packets or connections are guaranteed to succeed. |
| Are there multiple clients or requests? | Track connections by full tuples and never use IP as user ID. |
| Could logs expose sensitive data? | Avoid retaining tokens, raw query parameters, and excess metadata. |
| Are server-fetched URLs validated safely? | Guard against SSRF, redirects, DNS re-resolution, and unrestricted egress. |
| Are tests scoped responsibly? | Only probe localhost, labs, or authorized systems—never scan third parties. |

## 31. Summary

**MAC addresses, IP addresses, ports, and domain names** work together for computer communication without replacing one another:

1. **MAC address** is a link-layer interface identifier in networks like Ethernet/Wi-Fi under applicable rules. It forwards **frames on a local link**, not global destination names across all Internet packets.
2. **IP address** is a logical address for **routing packets across networks**. IPv4 is 32 bits; IPv6 is 128 bits. A host can hold multiple IPs, and an address can sit behind NAT, anycast, proxies, or load balancers.
3. **Transport port** (such as TCP 443 or UDP 53) selects a transport service/endpoint. A 16-bit port ranges from 0 to 65535; source and destination ports have distinct roles. A TCP connection cannot be identified by one port alone.
4. **Domain name** is a logical name in DNS. DNS can return A/AAAA or other records, relies on caching/TTL and authoritative nameservers, and a single name need not map to one IP or one physical host.

When sending a request to a website:

```text
Domain name
    | DNS lookup (if needed; may come from cache)
    v
Destination IP address
    | Route lookup
    v
Next hop on current link
    | ARP (IPv4) / ND (IPv6) as needed
    v
Link/MAC address for this hop's frame
    |
    v
Packet crosses routers; frames rebuilt at each hop
    |
    v
Arrives at destination IP + transport port endpoint
    |
    v
TLS/HTTP or application protocol verifies identity and handles request
```

Common misconceptions to remember:

- **MACs do not traverse the Internet as global routing destinations**; when contacting a remote server, a host typically uses its LAN gateway's MAC.
- **ARP is not DNS**, and IPv6 uses **Neighbor Discovery**, not ARP.
- **Right IP does not prove open port**; open port does not prove valid TLS; valid TLS does not prove access permissions or valid business logic.
- **DNS success is not connection success**; cached DNS records expire on a different timeline than existing open connections.
- **NAT translates addresses/ports**—it is not another name for firewalling, TLS, or DNS.
- **Addresses are not user identity**: MACs can change, IPs can be shared, and domains can front many servers; use proper authentication/authorization.
- **A URL has distinct parts**: scheme, host, port, path, and query have separate responsibilities.

Before any connectivity error, always ask **four questions in logical order**:

**"Which service name am I calling? Which IPs did it resolve to and how does routing reach them? Which protocol/port/endpoint does the connection target? Once connected, do TLS and the application layer authenticate the right service and handle the request properly?"**

Answering each question separately takes you from address bit layout, routing logic, and OS socket mechanics up to building and operating web services, networks, and databases systematically.
