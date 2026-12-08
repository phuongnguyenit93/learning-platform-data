# Protocol Layering, Encapsulation, and the TCP/IP Model

When a learner opens `https://learn.example.org/courses/cs`, the browser may need to look up the server's address, establish a connection, protect exchanged data, send an HTTP request, and receive a response. Meanwhile, the computer may transmit bits over Wi-Fi, through a home router, across multiple service-provider networks, and finally to a server system. **How can an application written in a high-level language communicate across different physical technologies without directly controlling individual electrical signals or radio waves?**

The key answer is **protocol layering**. Each layer solves a specific group of problems, provides a service to the layer above it, and uses the mechanisms of the layer below it to exchange data. When sending, layers typically **encapsulate** data with their own control information; the receiving side performs checks and **decapsulation**.

The **TCP/IP** model explains these core roles and is an appropriate way to understand the Internet. Yet the model is not an exact blueprint of every device: HTTPS may use HTTP/1.1 or HTTP/2 over TCP with TLS, whereas HTTP/3 runs over QUIC on top of UDP. VPNs can nest packets inside packets; Wi-Fi and Ethernet have different frame structures. It is therefore important to distinguish **pedagogical models, protocol standards, and actual implementations**.

In the **Networks and Internet** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** module, this material connects **bit-level data representation, algorithms, data structures, and complexity** with how programs run across **operating systems, networks, and databases**. The running example is a learning application sending requests to a server. Domain names like `example.org` and IP addresses in documentation ranges are used **for illustration**, not to point to a real learning service.

After this lesson, you will be able to:

1. Present the **four-layer** TCP/IP model and the **five-layer** variant; carefully compare them with the seven-layer OSI model.
2. Distinguish **application data, transport segment/datagram, IP packet, and link-layer frame**.
3. Trace **encapsulation at the sender** and **decapsulation at the receiver**, including traversal through routers.
4. Explain the roles of **MAC, IP, port, DNS, ARP/Neighbor Discovery, TCP, UDP, TLS, and HTTP**.
5. Analyze **MTU, MSS, routing, retransmission, timeout, RTT, bandwidth, and reliability limits**.
6. Recognize where **authentication, encryption, transactions, and idempotency** are required even after the network has delivered data successfully.
7. Identify **which layer to inspect first** when a network request fails.

## 1. Why Do Computer Networks Need Multiple Layers?

Without layering, a programmer writing a feature to load lessons might simultaneously have to worry about:

- Which signal transmits a single bit?
- How does a device know whether a data frame is meant for it?
- How do we find a route across different networks?
- How do we deliver data to the right application on the same machine?
- How do we know data arrived, in order, and intact?
- How do we authenticate the server and protect login credentials?
- How do we express "fetch the list of lessons"?

These questions differ in **scope of responsibility**. Layering organizes them into services with relatively stable interfaces.

### 1.1. An Analogy with Shipping a Parcel

Imagine sending a document:

1. The writer creates the **content**.
2. A shipping clerk packs it into a **parcel** with sender/recipient details.
3. The transit network selects a **route** to the destination region.
4. A local courier handles the **final hop**.

The writer does not need to decide which street each truck takes; the final-hop courier does not need to read the document content. This is only an **analogy**: the Internet involves multi-layer addressing, packet drops, fragmentation, and diverse protocols, not a single postal system.

### 1.2. Layering Creates Service Contracts

A layer provides a **service** to the layer above, for example:

- The link layer helps move a frame across a single link or corresponding link scope.
- The Internet layer provides the ability to forward IP packets across multiple networks.
- The transport layer enables application endpoints to exchange data via TCP/UDP with distinct semantics.
- The application layer defines the content and meaning of the exchange.

One service **does not automatically include all guarantees**. IP's *best effort* transport does not mean a packet is guaranteed to arrive. TCP provides a reliable byte stream while a connection remains healthy, yet does not confirm a database record committed.

### 1.3. Advantages and Trade-Offs

| Advantages of layering | Trade-offs to recognize |
| --- | --- |
| Reduces direct coupling to physical technology | Adds headers, processing, and state |
| Easy to swap Ethernet for Wi-Fi on one hop | Some optimizations require cross-layer awareness |
| Easy to standardize interfaces and testing | Theoretical boundaries do not always match implementations |
| Enables multiple applications to share the network | Checking/retransmission functions may be duplicated |
| Supports scoping faults by layer | Must inspect multiple layers for complete diagnosis |

**Principle:** layering is a design and reasoning tool, not an absolute prohibition against a real component inspecting information from another layer.

## 2. The Four-Layer TCP/IP Model and Five-Layer Variant

A common way to present the Internet protocol suite divides it into **four layers**:

~~~text
      Four-layer TCP/IP model
  +----------------------------------+
  | Application                      |
  | HTTP, DNS, SMTP, SSH, ...        |
  +----------------------------------+
  | Transport                        |
  | TCP, UDP, ...                    |
  +----------------------------------+
  | Internet                         |
  | IPv4, IPv6, ICMP, and IP mechanisms |
  +----------------------------------+
  | Link / Network access            |
  | Ethernet, Wi-Fi, ...             |
  +----------------------------------+
~~~

In introductory texts, the **Link/Network access** layer is sometimes split into **Data link** and **Physical** to form a **five-layer model**:

~~~text
Application
Transport
Network / Internet
Data link
Physical
~~~

Both are **divisions for learning**; there is no global authority forcing every new protocol into exactly one rigid box.

### 2.1. Application Layer

Applications communicate using rules such as:

- `HTTP`: request/response and web resource semantics.
- `DNS`: querying names and domain-related records.
- `SMTP`: transferring email under its protocol model.
- `SSH`: remote login/administration and secured channel under the SSH protocol.

This layer cares about **message meaning**: "fetch lessons," "update status," "return authentication error." It does not decide which radio waveform Wi-Fi emits.

### 2.2. Transport Layer

Typical protocols:

- **TCP:** provides an ordered byte stream, retransmission, flow control, and congestion control.
- **UDP:** provides datagrams with less state; does not promise delivery, ordering, or retransmission.

QUIC is a modern transport protocol **running over UDP** that provides connection management, reliability, and security itself; placing QUIC in a simple TCP/IP table therefore requires explaining context.

### 2.3. Internet Layer

IPv4/IPv6 use IP addresses and routing mechanisms to move **IP packets** across multiple networks. Routers determine the **next forwarding hop** based on routing tables and policies.

IP **does not guarantee** packets reach the destination, does not prevent duplicates, does not preserve order, and does not turn HTTP requests into transactions.

### 2.4. Link Layer

The link layer organizes data transfer within a specific link or local network segment, such as **Ethernet** or **Wi-Fi**. It may use **frames**, link-layer addresses, frame error detection, and medium access rules.

An IP packet crossing multiple hops can be placed inside **different frames** on different hops.

### 2.5. Physical Layer in the Five-Layer Model

The physical layer converts symbols/bits into electrical, optical, or radio signals and back. It handles signal encoding, timing, transmission rates, cables/antennas, and transmission media.

**There is no claim** that each bit in application memory corresponds to one isolated electrical pulse: line coding and modulation schemes are far more complex.

## 3. The Seven-Layer OSI Model vs. TCP/IP

The **OSI** model traditionally divides networking into seven layers: Physical, Data link, Network, Transport, Session, Presentation, Application.

| OSI | Conceptual function | Approximate relation in TCP/IP |
| --- | --- | --- |
| 7. Application | Application protocols | Application |
| 6. Presentation | Data representation, encryption/conversion | Typically handled in application/libraries |
| 5. Session | Dialog sessions, exchange state | Typically handled in application, security protocols, or other layers |
| 4. Transport | End-to-end transport | Transport |
| 3. Network | Addressing/routing across networks | Internet |
| 2. Data link | Frames and local link | Link |
| 1. Physical | Signals/media | Link or Physical in five-layer model |

### 3.1. Do Not Force a One-to-One Mapping

For example:

- **TLS** provides channel security for many applications. It is commonly placed **between application and TCP** in HTTPS stacks with HTTP/1.1 or HTTP/2, yet it is not "an independent OSI Layer 6 required by every system."
- **DNS** is an application protocol even though it can run over **UDP, TCP, or HTTPS** depending on method.
- **HTTP/3** uses **QUIC over UDP**, so not all HTTPS can be drawn solely as `HTTP → TLS → TCP → IP`.

OSI helps classify problems, whereas TCP/IP reflects the protocol suites widely deployed on the Internet. **The goal is to understand responsibilities, not memorize a rigid mapping table.**

### 3.2. A Layered Model Is Not an Implementation Diagram

A product may integrate multiple layers inside the kernel, hardware offloads, or libraries. A firewall or proxy may inspect IP addresses, ports, and HTTP information depending on its privileges and decryption capability.

Classifying a function as "application-layer" in a textbook does not require all of its code to live inside a single standalone application process.

## 4. Protocol, Service, Interface, and Peer

Four useful concepts when reading networking documentation:

- **Protocol:** rules governing format and sequence of exchanges between entities.
- **Service:** capability a layer provides to the layer above, such as byte-stream delivery.
- **Interface:** how a consumer invokes the service, such as the socket API.
- **Peer:** corresponding components at both ends communicating via the same protocol rules.

~~~text
Host A                                 Host B
Application A <==== HTTP semantics ===> Application B
     |                                     |
Transport A  <==== TCP semantics =====> Transport B
     |                                     |
Internet A   <==== IP forwarding ====> Internet B
     |                                     |
Link A ---- physical hops/frames ---- Link B
~~~

Horizontal arrows here represent **logical peer relationships**, not bytes "jumping horizontally" directly from Application A to Application B while bypassing lower layers.

### 4.1. A Protocol Specifies More Than Format

A protocol may specify:

- Which fields a message contains.
- When messages may be sent.
- How to respond, time out, retry, or close connections.
- Handshake ordering.
- Meaning of errors.
- How to detect incompatible versions.

Knowing only "there is a 20-byte header" is not enough to understand a protocol.

### 4.2. A Socket Is an Interface, Not a Packet

A Python application can use sockets to send/receive data. The **Socket API** is the interface allowing a program to use the OS/runtime's networking capabilities. A socket object **is not an Ethernet frame**, nor does it guarantee one `send` corresponds to one `recv`.

### 4.3. Service Points at Different Layers Have Different Identifiers

When sending a request, we may need:

- Domain name/HTTP resource to identify the application target.
- Destination IP to route across the Internet.
- Destination port to select the transport service/endpoint.
- MAC address of the **next hop** to transmit the frame across the current Ethernet link.

These identifiers **answer different questions**.

## 5. Data Units: Payload, Header, Trailer, and PDU

When a layer receives data from the layer above, it typically treats that data as **payload** and prepends/appends control information.

~~~text
              +--------------------------+
Application:  |  HTTP Data               |
              +--------------------------+

Transport:    +---------+--------------------------+
              | TCP Hdr |  Upper-layer data        |
              +---------+--------------------------+

Internet:     +--------+---------+--------------------------+
              | IP Hdr | TCP Hdr |  Upper-layer data        |
              +--------+---------+--------------------------+

Link:         +----------+--------+---------+----------+-------+
              | Link Hdr | IP Hdr | TCP Hdr | Payload  | FCS*  |
              +----------+--------+---------+----------+-------+

*Example Ethernet frame has FCS; not every link format
 has a trailer or identical fields.
~~~

### 5.1. What Does PDU Mean?

A **Protocol Data Unit (PDU)** is the unit of data exchanged by a protocol at a given layer. Common names:

| Scope | Common name | Example |
| --- | --- | --- |
| Application | Message/request/response | HTTP request |
| TCP | Segment | TCP segment containing part of a byte stream |
| UDP | Datagram | UDP datagram |
| IP | Packet/datagram | IPv4 packet or IPv6 packet |
| Data link | Frame | Ethernet frame |
| Physical | Bit/symbol/signal | Transmitted signals |

Naming is **not completely uniform** across all literature; "packet" is sometimes used loosely for multiple layers. In analysis, specify **IP packet, UDP datagram, or Ethernet frame**.

### 5.2. What Information Do Headers Contain?

Depending on the layer, a header may contain:

- Source/destination addresses.
- Source/destination ports.
- Payload length or type.
- Sequence/acknowledgment numbers.
- Control flags.
- Error-detection fields.

Not every header contains all of these; for instance, a **TCP header has a sequence number**, whereas an **IPv4 header has TTL**.

### 5.3. Not Every Layer Has a Trailer

Ethernet frames typically end with a **Frame Check Sequence (FCS)** to detect frame errors. A TCP segment has no separate Ethernet-style FCS; TCP has a checksum field by design. Do not memorize a false rule that "every layer adds both a header and a trailer."

### 5.4. Encapsulation Overhead

If application data is \(P\) bytes long and headers/trailers total \(H\) bytes, the bytes transmitted in the scope under consideration are:

\[
L=P+H.
\]

Payload ratio:

\[
\eta=\frac{P}{P+H}.
\]

With \(P=100\) bytes and \(H=54\) bytes, payload accounts for only about \(100/154\approx64.9\%\). The number 54 here is an **illustrative assumption**, not counting all physical overhead on a specific link.

## 6. Sender-Side Encapsulation: From HTTP to Frame

Let us trace an HTTP/1.1 request over TLS and TCP on IPv4/Ethernet. This is **one typical path**, not a description of HTTP/3.

### 6.1. Application Builds the HTTP Request

~~~http
GET /courses/cs HTTP/1.1
Host: learn.example.org
Accept: application/json
~~~

In real HTTP messages, lines end with CRLF per protocol; the block above simply shows the fields. With HTTPS, the application message travels inside a **TLS-protected channel**.

### 6.2. TLS Protects Application Data

TLS is set up via a handshake before transmitting protected HTTP data. Once established, HTTP content is typically packaged into **TLS records** using the session's encryption and authentication mechanisms.

~~~text
HTTP data
    |
    v
TLS record / protected bytes
~~~

TLS has its own headers and overhead, and one should not assume one HTTP request maps to exactly **one TLS record**.

### 6.3. TCP Carries a Byte Stream

TCP takes bytes passed down by the application/TLS, attaches transport fields such as **source/destination ports, sequence number, acknowledgment, flags, and window**, and sends appropriate segments.

One HTTP request can span **multiple TCP segments**, or multiple small application writes can be combined into one segment. TCP **does not preserve application `send`/`recv` boundaries**.

### 6.4. IPv4 Carries the TCP Segment

The IP layer adds a header containing source/destination IP addresses and an upper-layer protocol field:

~~~text
[IPv4 header: src=IP_A, dst=IP_B, protocol=TCP]
[TCP header: source_port, destination_port, ...]
[TLS-protected data]
~~~

The destination IP tells routers **which host the packet should advance toward** at the IP layer. IP does not need to understand the URL `/courses/cs`.

### 6.5. Link Places the IP Packet into a Frame

On an Ethernet hop:

~~~text
Ethernet:
  destination MAC = MAC of the next hop on this link
  source MAC      = MAC of the sending interface on this hop
  EtherType       = IPv4
Payload:
  IPv4 packet containing TCP segment and protected data
FCS:
  Ethernet frame error check
~~~

**The destination MAC is not necessarily the web server's MAC.** If the server is on another network, the host typically addresses the frame to the **MAC address of the local link's router/default gateway**.

### 6.6. Which Component Sees Which Information?

| Component | Typically needs to see | Does not need to know |
| --- | --- | --- |
| Ethernet switch | MAC and frame/VLAN info | JSON/HTTP contents |
| IP router | IP header, route, TTL/hop limit | Application URL |
| TCP endpoint | Ports, sequence, ACK, byte stream | Business meaning of `/courses/cs` |
| TLS endpoint | Security session, authentication, protected data | Each router's path |
| HTTP server | Method, path, headers, body | Wi-Fi RF signals |

In practice, firewalls, proxies, and network appliances may inspect more layers; the table shows the **basic responsibility of each function**.

## 7. Receiver-Side Decapsulation

The server receives signals via its network interface; corresponding layers inspect and process them:

~~~text
Signal / frame arrives at network interface
                 |
                 v
Link: receive frame, verify format/FCS
                 |
                 v
IP: check IP packet, destination, protocol field
                 |
                 v
TCP: check segment, place bytes into the right connection stream
                 |
                 v
TLS: authenticate and decrypt protected data
                 |
                 v
HTTP: parse request, route to handler
                 |
                 v
Application logic: fetch data / query DB
~~~

### 7.1. "Decapsulation" Is Not Just Stripping Headers

Each layer may:

- Check lengths and checksums.
- Reject invalid packets.
- Reassemble data arriving across multiple segments.
- Detect duplicate or out-of-order packets within protocol scope.
- Manage connection state.
- Enforce permission policies.

Thus a frame "reaching the NIC" **does not mean** a valid HTTP request will reach the handler.

### 7.2. Some Packets Are Processed Mid-Path

Routers normally read the IP header to forward a packet, **without decrypting all the way to HTTP** and rebuilding an HTTP request. Some intermediaries perform NAT, tunneling, firewalling, or proxying by role; a simple model does not cover everything.

### 7.3. Which Layer Handles Corrupted or Lost Packets?

If an Ethernet frame fails error detection, the device may **drop the frame**; some wireless links also have **link-layer retransmissions**. If an IP packet is lost on another hop, TCP (when used) detects missing bytes and retransmits. The application can also time out/retry if the overall operation fails.

**Multiple layers handle loss** at different scopes. Never conclude "because Ethernet has retransmission, TCP is unnecessary," or "because TCP succeeded, the business API definitely committed."

## 8. Link Layer: Ethernet, Wi-Fi, and MAC

A link-layer frame carries data across a **local link scope** according to a specific link protocol.

### 8.1. Conceptual Ethernet Frame

~~~text
  +----------+----------+-----------+---------+--------+
  | Dest MAC | Src MAC  | Type/Len  | Payload | FCS    |
  +----------+----------+-----------+---------+--------+
      6 B        6 B        2 B       variable   4 B
~~~

This is a common Ethernet example **without a VLAN tag**, omitting wire-level parts such as the preamble and inter-frame gap. VLAN tagging or extensions alter the real structure.

### 8.2. What Is the Scope of a MAC Address?

A typical Ethernet MAC address is **48 bits** and identifies an interface/link-layer address in its usage context. There are unicast, multicast, and broadcast addresses; devices can also use **randomized or reconfigured MACs**.

Therefore, a MAC is **not** a permanent global identifier of a user, computer, or device in every case.

### 8.3. Switches Forward Frames

An Ethernet switch typically learns the association between a **source MAC address** and a port/VLAN, then uses that info to forward frames. For unknown unicast or broadcast destinations, it may flood within the **broadcast domain/VLAN scope** according to rules.

Ethernet switches operate primarily on link-layer information; routers make forwarding decisions based on **IP addresses**. Devices can combine multiple functions, so a hardware label like "switch" or "router" does not suffice to prove it does only one job.

### 8.4. Wi-Fi Frames Are Not Identical to Ethernet Frames

Wi-Fi (IEEE 802.11) has its own framing, medium control, acknowledgments/retransmissions, and address fields. A computer's Wi-Fi interface may present data to upper layers similarly to Ethernet, yet the **frames over the air** are not identical to 802.3 Ethernet frames.

In the TCP/IP model, HTTP applications still work over Wi-Fi or Ethernet because IP/transport abstract away local link differences.

### 8.5. FCS Does Not Replace TLS

Ethernet CRC/FCS helps **detect accidental transmission errors** in a frame by design. It is **not a cryptographic signature**, does not authenticate the sender's identity, and does not protect HTTP content along the entire path. TLS addresses a different set of security requirements.

## 9. IP: Logical Addressing and Internetwork Routing

**Internet Protocol (IP)** defines a common addressing scheme and packet format to move data across networks with different link technologies.

### 9.1. IPv4 and IPv6

- **IPv4** uses **32-bit** addresses, usually written as four dot-separated decimal numbers, e.g., `192.0.2.10`.
- **IPv6** uses **128-bit** addresses, usually written in hexadecimal groups, e.g., `2001:db8::10`.

The example addresses above belong to **documentation ranges**. They are for explanation, not real endpoints to connect to.

### 9.2. IP Addresses Bind to Interfaces and Routing Scopes

Do not think "every machine always has one IP." One host can have:

- Multiple network interfaces.
- Both IPv4 and IPv6.
- Multiple addresses on one interface.
- Private/internal addresses and a public address seen externally via NAT.

IP identifies a destination at the **routing level**, not an application process or user.

### 9.3. What Does an IP Packet Carry?

An IPv4 header includes fields like **source address, destination address, TTL, protocol**, and length. An IPv6 base header has **source/destination, hop limit, next header**, and its own fields.

IPv4's **Protocol** field or IPv6's **Next Header** chain helps the receiver identify what follows, such as TCP, UDP, or appropriate extension headers.

### 9.4. Best Effort

IP delivers packets on a **best-effort** basis. A packet may:

- Be lost.
- Be duplicated.
- Arrive out of order.
- Be rejected due to policy, routing, or resource limits.

A valid address and existing route are **not a delivery guarantee**. If an application needs reliability, it must rely on transport/application protocols providing the needed guarantees.

### 9.5. TTL and Hop Limit

IPv4 has **Time To Live (TTL)**; IPv6 has **Hop Limit**. In normal routing, routers decrement this value per rules to prevent packets from looping forever. When TTL/Hop Limit is exhausted, the router drops the packet and may send an appropriate ICMP notification depending on conditions and policy.

IP's TTL is not **DNS cache record time-to-live**; they share the acronym TTL yet have **different meanings**.

## 10. CIDR, Subnets, and Next-Hop Selection

A host needs to know whether a destination lies on an appropriate directly connected link or must be sent through a **router/gateway**.

### 10.1. CIDR Prefixes

Example:

~~~text
Host A:       192.0.2.10/24
Target B:     192.0.2.20
Gateway G:    192.0.2.1
Target C:     198.51.100.7
~~~

With example prefix `192.0.2.0/24`, A and B fall within the same IPv4 prefix. C lies outside that prefix. However, actual forwarding decisions depend on the **routing table and interface configuration**, not just comparing a single prefix.

These addresses illustrate the calculation, not a real router configuration.

### 10.2. Route Selection via Routing Table

An abstract routing table:

~~~text
Destination prefix     Next hop             Interface
192.0.2.0/24           directly connected   eth0
198.51.100.0/24        192.0.2.254          eth0
0.0.0.0/0              192.0.2.1            eth0
~~~

If a packet targets `198.51.100.7`, the second route matches more specifically than the default. Many systems use **longest-prefix match** to select the route with the longest matching prefix, alongside additional policies/rules.

### 10.3. Default Route

`0.0.0.0/0` in IPv4 is the **default route** used when no more specific route matches under the selection rules. In IPv6, the default route is typically written `::/0`.

Without an appropriate default route or needed routing policy, a host may **not know where to send packets** even if DNS resolved the name.

### 10.4. Routing Is Not Just Solving Shortest Path

In practice, routing depends on prefixes, metrics, policies, route-advertisement protocols, reachability, and many constraints. Graph algorithms like **shortest path** are a useful foundation, yet an Internet router does not simply always choose the fewest-hop path for every packet.

### 10.5. Destination IP Usually Does Not Change at Each Hop

Along a normal path **without NAT/tunneling**, a packet's source/destination IP addresses are usually preserved across routers, while the **link-layer frame is replaced** at each hop. Some IP fields like TTL/Hop Limit change.

If **NAT** or a tunnel is present, addresses/formats can be transformed by the intermediary. Always state your assumptions before claiming "IP addresses never change."

## 11. ARP and Neighbor Discovery: Finding the Next Hop's Address

Once a host knows the destination IP and outgoing interface, when using Ethernet it still needs the appropriate **link-layer address** for the frame on the current hop.

### 11.1. ARP for IPv4 over Ethernet

**Address Resolution Protocol (ARP)** maps an **on-link neighbor's IPv4 address** to its corresponding MAC address in ARP-enabled environments:

~~~text
Host A: "Who has IPv4 192.0.2.1?"
                 |
                 v
         ARP request on LAN
                 |
                 v
Gateway: "192.0.2.1 is at MAC-G"
                 |
                 v
Host A stores mapping in ARP/neighbor cache
                 |
                 v
Sends Ethernet frame addressed to MAC-G
~~~

This is a simplified diagram of ARP request/reply. Security policies and cache behaviors can vary.

### 11.2. When the Server Is Outside the Subnet

If A needs to reach a remote web server's IP, A typically **does not ARP for the web server's MAC**. It resolves the MAC of the **next-hop router** on the current link and places the IP packet carrying the **final destination** inside a frame addressed to that router.

~~~text
IP destination:       IP_SERVER
Ethernet destination: MAC_GATEWAY
~~~

The two destinations differ because **IP handles internetwork delivery**, while MAC in the frame serves the **local hop**.

### 11.3. IPv6 Uses Neighbor Discovery

IPv6 typically uses **Neighbor Discovery (ND/NDP)** over ICMPv6 with messages such as Neighbor Solicitation and Neighbor Advertisement. It performs neighbor resolution, router discovery, and other functions per standard.

Never say **"IPv6 uses ARP identically to IPv4."** IPv6 has its own mechanism, and Neighbor Discovery messages have their own protection and scoping rules.

### 11.4. Address Resolution Is a Different Problem from DNS

- **DNS:** queries data associated with a name like `learn.example.org`, typically to obtain destination IPs.
- **ARP/NDP:** handles communicating with a **neighbor** on the local link using link-layer information.

DNS does not directly return "the MAC of a server on another continent" for a host to use across multiple routers.

### 11.5. Caches Both Accelerate Lookups and Have Lifetimes

A host can cache neighbor mappings to avoid repeating discovery steps. Caches have **expiration and verification mechanisms** per OS. A stale entry or spoofed response can cause connectivity failures or attacks on unprotected networks.

Do not confuse **ARP cache** with **DNS cache** or **CPU cache**: they store entirely different kinds of information.

## 12. Crossing Two Routers: How Do Packets and Frames Change?

Consider three hypothetical links:

~~~text
Host A ---- Ethernet LAN 1 ---- Router R1
                                  |
                              Link WAN 2
                                  |
                               Router R2
                                  |
                             Ethernet LAN 3
                                  |
                               Server B
~~~

Assume **no NAT, tunneling, fragmentation, or proxying**. A sends an IPv4 packet to B.

### 12.1. Hop A → R1

~~~text
Ethernet frame (LAN 1)
  src MAC = MAC_A
  dst MAC = MAC_R1_on_LAN1
  payload = IPv4 packet

IPv4 packet
  src IP = IP_A
  dst IP = IP_B
  TTL = 64 (illustrative value)
~~~

Router R1 receives the frame addressed to its interface, processes the IP packet, and selects the next hop.

### 12.2. Hop R1 → R2

R1 **does not carry LAN 1's Ethernet header** onto WAN 2. It creates encapsulation according to **WAN 2's link protocol** after IP routing lookup:

~~~text
Link-2 frame/encapsulation
  src/dst link address or WAN 2 equivalent fields
  payload = forwarded IPv4 packet

IPv4:
  src IP = IP_A
  dst IP = IP_B
  TTL = 63
~~~

In IPv4, the router must update affected header fields, such as the **header checksum** when TTL changes. In IPv6, there is no equivalent header checksum in the base header.

### 12.3. Hop R2 → B

Upon reaching LAN 3, R2 encapsulates the IP packet inside a **new Ethernet frame**:

~~~text
Ethernet frame (LAN 3)
  src MAC = MAC_R2_on_LAN3
  dst MAC = MAC_B
  payload = IPv4 packet

IPv4:
  src IP = IP_A
  dst IP = IP_B
  TTL = 62
~~~

### 12.4. Comparison Table

| Attribute | A→R1 | R1→R2 | R2→B |
| --- | --- | --- | --- |
| Source IP | IP_A | IP_A | IP_A |
| Destination IP | IP_B | IP_B | IP_B |
| Illustrative IPv4 TTL | 64 | 63 | 62 |
| Frame header | Ethernet LAN 1 | Per WAN 2 | Ethernet LAN 3 |
| Link destination | MAC_R1 | Next hop on link 2 | MAC_B |

If **NAT** is present, IP addresses/ports may change. If **VPN/tunneling** is present, one packet may be wrapped inside another, requiring clarification of whether "source/destination IP" refers to the **inner or outer header**.

### 12.5. Routers Typically Do Not Need to Know the HTTP Path

R1 and R2 in the diagram forward packets based on routing/policies. They do not need to read `GET /courses/cs` to find a route. An **HTTP reverse proxy** is different: it may terminate TLS, understand URLs, and forward requests to backends. Routers and proxies are both intermediaries, yet **their roles are not the same**.

### 12.6. Connection to Graph Algorithms

Routing can be modeled using:

- Vertices as routers/networks.
- Edges as links.
- Weights as corresponding metrics/policies.

Algorithms such as Dijkstra or Bellman–Ford play roles in specific routing protocols/concepts. However, one must not claim the entire Internet runs **a single global shortest-path algorithm**, because inter-domain routing also involves policies and other protocols.

## 13. TCP: Reliable, Ordered Byte Stream

**Transmission Control Protocol (TCP)** provides applications with a **bidirectional byte stream**, featuring connection setup, sequence numbers, acknowledgments, retransmission, flow control, and congestion control.

### 13.1. TCP Connects Two Endpoints

A TCP endpoint is typically identified by an **IP address and port** within its network context:

~~~text
Client
  IP_A:ephemeral_port
         |
       TCP connection
         |
Server
  IP_B:443
~~~

Port `443` is commonly used for HTTPS, though a service may be configured on another port. Port 443 being open **does not prove TLS is valid or the server is trustworthy**.

### 13.2. Three-Way Handshake

A typical TCP connection is established with a **three-way handshake**:

~~~text
Client                         Server
   |                              |
   | --------- SYN -------------> |
   | <------ SYN + ACK ---------- |
   | --------- ACK -------------> |
   |                              |
   |       Byte stream exchange   |
~~~

The diagram shows only the main sequence; real TCP uses sequence numbers, options, and more complex states. There is no guarantee the network always succeeds in three packets: handshake packets can be lost and require retransmission/timeouts.

### 13.3. Sequence Numbers and ACK

TCP numbers **byte positions in the stream**, enabling detection of unacknowledged or out-of-order bytes. A standard ACK **acknowledges contiguous receipt up to a position in sequence-number space**, not a business confirmation that an HTTP handler wrote to a database.

~~~text
Sender:   bytes [0..999] ---->
Receiver: receives all bytes
Receiver: ACKs next expected position 1000
~~~

This is an illustrative model; real sequence numbers use a finite number space with wraparound rules and various options.

### 13.4. Retransmission

If a segment is lost, TCP can **retransmit unacknowledged data** using timers/ACKs and loss-recovery mechanisms. This lets the application observe a **complete, ordered byte stream** while the connection remains healthy.

Yet TCP **does not guarantee a connection lives forever**. After extended network failures or timeouts, a connection can fail; the application must decide how to recover and whether to resend the business request.

### 13.5. Flow Control and Congestion Control

Two distinct goals:

- **Flow control:** avoid sending faster than the receiver's buffer/capacity, typically via an advertised receive window.
- **Congestion control:** avoid pushing too much data into the network and causing congestion, using feedback and specific algorithms.

An application may stall not because CPU is weak, but because of **receive window, congestion window, RTT, or packet loss**.

### 13.6. TCP Has No Message Boundaries

If a program sends:

~~~text
send("HELLO")
send("WORLD")
~~~

the receiver might read:

~~~text
"HELLOWORLD"
~~~

or across multiple `recv` calls:

~~~text
"HE"
"LLOW"
"ORLD"
~~~

In both cases, **byte order is preserved**. Applications must implement **message framing** themselves, such as a length field or properly escaped delimiter.

### 13.7. What Does a Successful `send` Mean?

A `send` call may report that the OS buffer accepted some bytes per API, **without proving the peer processed them**, nor guaranteeing the entire buffer was sent in one call. A TCP API may send **fewer bytes than requested**; Python's `sendall` attempts to send all or raise an error, yet even success **does not mean the server transaction committed**.

### 13.8. Connection Termination

TCP has connection-closing mechanisms such as FIN and RST; one side can **close its send direction** while the receive direction remains active per TCP rules. Closing a socket does not undo requests already sent over the connection.

**Key takeaway:** TCP ensures correctness of the **byte stream between TCP endpoints**, not application business invariants.

## 14. UDP and QUIC: When Datagrams Differ from Streams

**User Datagram Protocol (UDP)** provides datagrams with source/destination ports and a checksum per protocol rules. UDP is simpler than TCP in that it **does not set up a reliable ordered byte-stream connection, does not automatically retransmit, and does not perform TCP-style congestion control**.

### 14.1. One UDP Send Creates a Logical Datagram

~~~text
Application: send datagram D1
             |
             v
UDP header + D1 payload
             |
             v
IP packet(s) per size/network rules
~~~

UDP preserves **datagram boundaries** at the receiving interface when delivered; if the receive buffer is too small, the API may truncate and report according to platform rules. A datagram **may be lost or arrive out of order** relative to other datagrams.

### 14.2. Why Use UDP?

UDP fits when an upper-layer protocol wants to **control reliability, timeouts, or ordering itself**, or when data is real-time, such as certain audio/video apps and short queries.

Do not conclude "UDP is always faster than TCP": performance depends on workload, upper-layer protocol, packet loss, congestion control, MTU, and system design.

### 14.3. QUIC Runs Over UDP

QUIC uses UDP as its carrier and provides capabilities such as:

- Connection setup and security integrated with TLS 1.3.
- Stream management.
- Reliability for applicable streams.
- Congestion control and loss recovery.
- Connection/path migration per protocol rules.

Hence **"UDP is unreliable" does not imply "HTTP/3 is unreliable."** HTTP/3 uses QUIC to supply the needed semantics.

### 14.4. TCP and QUIC Are Not Drop-In Swaps in Every API

QUIC is not "a TCP header placed inside UDP." It has its own wire format, connection identifiers, and stream/handshake handling. Applications using HTTP/3 may still receive familiar HTTP requests/responses, yet the underlying transport layer differs substantially.

### 14.5. DNS and UDP

Many traditional DNS queries use **UDP port 53**, yet DNS also supports **TCP**, and mechanisms like DNS over TLS/HTTPS use different transports. Never say "DNS always uses UDP" or "UDP is only for video."

## 15. Ports, Sockets, and Delivering Data to the Right Process

An IP address brings data to the **destination host/interface** via routing. Yet the same host may simultaneously run a web server, mail server, and other services. **Ports** help the transport layer distinguish endpoints.

### 15.1. How Many Bits Is a Port?

TCP and UDP use a **16-bit port** field, so values range from 0 to 65535, though **meaning and usability** are governed by protocols and the OS; not every value is permitted in every context.

Common examples:

| Protocol/service | Typical port | Notes |
| --- | ---: | --- |
| HTTP over TCP | 80 | Can be configured differently |
| HTTPS over TCP | 443 | HTTP/1.1 or HTTP/2 with TLS, per negotiation |
| HTTPS HTTP/3 over QUIC/UDP | 443 | UDP port, mechanisms/config depend on deployment |
| Traditional DNS | 53 | Both UDP and TCP are used |
| SSH | 22 | Per deployment configuration |

**The same port number on TCP and UDP is not the same transport endpoint.**

### 15.2. Clients Use Ephemeral Ports

When opening an outbound TCP connection to server `203.0.113.10:443`, the OS usually picks a **temporary source port** per configuration:

~~~text
Client: 192.0.2.20:52840   --TCP-->   Server: 203.0.113.10:443
~~~

`52840` is merely an example; port allocation ranges and reuse policies vary by OS.

### 15.3. The 5-Tuple

A TCP/IP communication flow is often identified by:

~~~text
(source IP,
 source port,
 destination IP,
 destination port,
 transport protocol)
~~~

This is helpful when describing connection tracking and distinguishing connections. In reality, **network namespaces, interfaces, IPv6 scopes, NAT, socket options**, and more also apply; the 5-tuple is a foundational model, not a complete key for every OS structure.

### 15.4. Server Listening on a Port

A server can **bind/listen** on a port and accept multiple TCP connections from different clients. On the same server port, connections are distinguished by client IP/port and context.

It is false that "one port serves only one request at a time."

### 15.5. A Port Does Not Prove the Expected Application Is Running

Traffic arriving at port 443 does not prove the peer is a valid HTTPS web server. The client must **negotiate the protocol, verify TLS identity when applicable, and validate responses at the application layer**.

### 15.6. NAT/PAT

A NAT device can rewrite **IP addresses**, and with PAT/NAPT also rewrite **ports** along the path so multiple internal hosts share a public address:

~~~text
Inside A 10.0.0.10:50001 --+
                            +-- NAT --> 198.51.100.2:61001
Inside B 10.0.0.11:50001 --+           198.51.100.2:61002
~~~

Addresses in the diagram are illustrative. NAT typically maintains **mapping state** so return traffic reaches the right internal endpoint. Different NAT types have different rules and lifetimes.

**NAT does not equal a security firewall**. It translates addresses/ports and can affect direct reachability; filtering policies must be evaluated separately.

## 16. DNS: From Domain Name to Address Data

Users usually know **domain names**, while IP routers process **IP addresses**. DNS provides a distributed naming and record-lookup system.

### 16.1. An Address Lookup

~~~text
Application needs learn.example.org
          |
          v
Local resolver / cache
          |
     if no sufficiently fresh record
          v
DNS recursive resolver
          |
   interacts with DNS hierarchy
          |
          v
Result: A or AAAA ... (if any)
          |
          v
Application selects address/connection path
~~~

The diagram does not imply the resolver sends new network queries **every time**: data may be cached, multiple addresses may exist, and IPv4/IPv6 selection depends on policy.

### 16.2. Some Record Types

| Record | Represents | Notes |
| --- | --- | --- |
| `A` | IPv4 address | Multiple records may exist |
| `AAAA` | IPv6 address | May coexist with A |
| `CNAME` | Alias pointing to another name per DNS rules | Does not specify MAC |
| `MX` | Mail-receiving servers for domain | Used in email delivery |
| `TXT` | Application-defined text data | Many use cases |
| `NS` | Authoritative name servers for zone/name per rules | Related to DNS delegation |

### 16.3. DNS Cache TTL

DNS records have a TTL for DNS **caching policy**. It differs from IPv4 TTL/IPv6 Hop Limit decremented across routers.

~~~text
DNS TTL = allowed cache duration for a record under DNS rules
IP TTL  = packet forwarding hop limit
~~~

If a server's IP changes, resolvers/clients may still use **cached data** for the remaining lifetime. Updating DNS does not make every client switch to the new IP at the exact same second.

### 16.4. DNS Does Not Prove a Server Is Trustworthy

Receiving an IP from DNS **does not prove** the endpoint is the authoritative server for sensitive data. HTTPS requires **verifying the TLS certificate and hostname** under a trust model alongside application security controls.

DNSSEC protects **authenticity/integrity of DNS data within deployment scope and assumptions**, yet does not replace TLS for encrypting HTTP content; DNS over HTTPS/TLS protects the **channel to the resolver** per protocol, without automatically guaranteeing every returned record meets DNSSEC policy.

### 16.5. DNS over UDP, TCP, and HTTPS

Variants can include:

- Traditional DNS over UDP/TCP.
- DNS over TLS (DoT).
- DNS over HTTPS (DoH).

With DoH, the DNS lookup itself can **become an HTTPS request** to the chosen resolver. Therefore, do not assume "DNS always runs before any TLS/HTTP anywhere in the system": actual relationships involve bootstrapping/caching and configuration.

## 17. TLS: Protecting the Channel, Not Replacing Routing

**Transport Layer Security (TLS)** is a family of security protocols protecting communication between endpoints under contracts such as **confidentiality, integrity, and peer authentication**.

### 17.1. Where Does TLS Typically Sit?

For HTTPS using HTTP/1.1 or HTTP/2 over TCP:

~~~text
HTTP message
    |
    v
TLS handshake / protected application data
    |
    v
TCP byte stream
    |
    v
IP packets
    |
    v
Link frames
~~~

With HTTP/3, security is **integrated into QUIC** based on TLS 1.3 rather than using the exact same TCP/TLS stack above.

### 17.2. What Does a TLS Handshake Do?

Depending on version/configuration, a handshake enables parties to:

- Negotiate supported parameters.
- Authenticate the server using certificates against a trust chain and target name.
- Establish secrets to protect data.
- Provide cryptographic integrity checks so outsiders cannot silently alter protected data undetected.

**TLS version, handshake mode, and session resumption** affect latency and guarantees; never claim every TLS handshake takes a fixed number of RTTs.

### 17.3. Certificate and Hostname Verification

When connecting to `learn.example.org`, the client must verify the certificate and identity against its configured trust policy. "Having a certificate" is **not enough** if it does not match the hostname or is not accepted by the trust chain.

Disabling certificate verification to "fix a connection error" exposes the application to server impersonation.

### 17.4. What Does TLS Protect?

TLS can protect **application content between two TLS endpoints**, yet lower-layer metadata needed for routing—such as IPs, ports, sizes, and timing—can still be observed depending on network conditions. TLS does not erase all metadata.

If a reverse proxy terminates TLS, data is decrypted **at the proxy**; from proxy to backend is **another trust hop** needing its own protection policy.

### 17.5. TLS Does Not Enforce Business Logic

A properly encrypted and authenticated request can still:

- Lack permission to access a lesson.
- Contain invalid input.
- Submit a duplicate enrollment.
- Be processed twice due to retries.
- Fail a database transaction.

**Channel security** and **application correctness** are two distinct layers of responsibility.

## 18. HTTP/1.1, HTTP/2, and HTTP/3 Over Underlying Layers

HTTP is an application-layer protocol family for exchanging **requests/responses** and resource metadata. Modern versions differ in wire representation and transport.

### 18.1. A Conceptual Request/Response

~~~http
GET /courses/cs HTTP/1.1
Host: learn.example.org
Accept: application/json
~~~

Illustrative response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"course":"cs","lessons":12}
~~~

This presentation is simplified to show **semantics**; a real HTTP/1.1 message on the wire must follow framing, CRLF, and header/body rules. HTTP/2 and HTTP/3 use **binary framing** and different header compression; they do not transmit literal `GET ... HTTP/1.1` text lines on the wire.

### 18.2. HTTP/1.1 over TCP

HTTP/1.1 typically uses TCP. Connections can be kept open to serve multiple requests per rules; concurrent request handling and pipelining have practical limitations.

With HTTPS, TLS protects the data carried over TCP.

### 18.3. HTTP/2

HTTP/2 enables **multiplexing multiple logical streams** over one connection, typically over TCP with TLS for Internet HTTPS. HTTP/2 also features binary framing and header compression.

Because HTTP/2 streams share **one TCP byte stream** in the common model, losing a TCP segment can stall delivery of data to other streams on that same connection at the TCP layer (*transport head-of-line blocking*).

### 18.4. HTTP/3 and QUIC

HTTP/3 uses QUIC over UDP. QUIC provides multiple streams with independent loss recovery, avoiding certain forms of **inter-stream** transport head-of-line blocking that HTTP/2/TCP can encounter.

Do not interpret this as "HTTP/3 is never slowed by packet loss": congestion control, packet loss, handshakes, and server load still affect performance.

### 18.5. Why Can the Same URL Use Multiple Stacks?

~~~text
HTTPS + HTTP/1.1:
  HTTP/1.1 -> TLS -> TCP -> IP -> Link

HTTPS + HTTP/2:
  HTTP/2   -> TLS -> TCP -> IP -> Link

HTTPS + HTTP/3:
  HTTP/3   -> QUIC/TLS -> UDP -> IP -> Link
~~~

Client selection depends on **support, advertised capabilities, policies, network conditions, and protocol negotiation**. Looking at an `https://...` URL does not guarantee TCP is used on every visit.

### 18.6. HTTP Status Differs from TCP State

- TCP connection succeeds: the transport layer established a connection.
- TLS verification succeeds: a secure session was established per policy.
- HTTP `200 OK`: the server returned an HTTP-layer status.
- Durable business enrollment success: depends on the **API and database contract**.

A successful HTTP response **does not automatically prove** downstream side effects completed unless the API specifies and implements that guarantee.

## 19. Tracing a Complete HTTPS Visit

Imagine a learner visits:

~~~text
https://learn.example.org/courses/cs
~~~

Suppose the browser chooses **HTTP/2 over TLS and TCP over IPv4**, the server is on a different network, there is no HTTP proxy, and no cache holds a fresh copy. A conceptual path:

~~~text
1. Browser parses URL and connection policies.
                |
                v
2. Look up IP: cache/hosts/resolver/DNS per config.
                |
                v
3. Select route and local network next hop.
                |
                v
4. Resolve next hop MAC address via ARP if needed.
                |
                v
5. Establish TCP to IP_SERVER:443.
                |
                v
6. TLS handshake; verify server identity.
                |
                v
7. HTTP/2 sends request over protected channel.
                |
                v
8. TCP segments bytes; IP builds packets;
   each link sends an appropriate frame across hops.
                |
                v
9. Server receives, decapsulates, parses HTTP.
                |
                v
10. Handler authenticates/authorizes and reads data.
                |
                v
11. Server returns HTTP response; return flow is
    encapsulated and routed back.
                |
                v
12. Browser verifies/decrypts, parses, renders UI.
~~~

### 19.1. This Is Not a Rigid Twelve-Step Sequence for Every Load

Common exceptions:

- Browser already cached DNS.
- Existing TCP/TLS connection is **reused**, skipping new handshakes.
- Connection uses IPv6.
- HTTP/3 uses QUIC/UDP.
- A CDN or reverse proxy serves the response.
- Browser cache or Service Worker satisfies the request without a network round trip of the same type.
- The server runs multiple DB queries or calls external services.

A good model states **the assumptions under consideration**, rather than treating an example as mandatory order.

### 19.2. Same Visit, Multiple "Addresses"

| Layer/stage | Target info | Role |
| --- | --- | --- |
| Application | `https://learn.example.org/courses/cs` | Resource, scheme, hostname, and path |
| DNS | `learn.example.org` | Obtain records needed to locate endpoints |
| Internet | `IP_SERVER` | Route packet toward destination IP |
| Transport | `IP_SERVER:443/TCP` | Correct transport service in this example |
| First link | `MAC_GATEWAY` | Deliver frame to LAN router |
| HTTP server | Path `/courses/cs` | Select application handler/resource |

Each identifier exists for **a different question**. Do not ask "what is the IP of a URL?" while ignoring that one name can have multiple IPs, one IP can serve many hostnames, or a proxy/CDN may serve the request.

### 19.3. Both Directions Are Encapsulated

Not just requests: responses are also generated at the server application, **encapsulated down the layers**, and **decapsulated up the layers** at the client.

~~~text
Client request:  Application ↓ Transport ↓ IP ↓ Link
Server receive:  Link ↑ IP ↑ Transport ↑ Application

Server response: Application ↓ Transport ↓ IP ↓ Link
Client receive:  Link ↑ IP ↑ Transport ↑ Application
~~~

Arrows indicate **logical data flow**, not that a packet traverses every function once inside every intermediate box.

### 19.4. Routers Typically Swap Link Headers, Not Rebuild HTTP

On a path without proxies/tunnels, routers receive frames, process IP info, and transmit the packet inside a new frame for the **next hop**. Domain names and HTTP contents do not need to be decrypted by routers.

### 19.5. Connecting to an IP Does Not Authenticate a Domain Name

If DNS returns an address and TCP handshakes successfully, the client must still verify **peer identity via TLS** to protect HTTPS. A machine can accept connections on IP:port without being authorized to represent the requested hostname.

## 20. MTU, MSS, and Why Data Must Be Split

You cannot assume any arbitrary amount of application bytes becomes **a single packet**. Each link technology has frame/payload limits, and a path has an effective limit.

### 20.1. MTU

**Maximum Transmission Unit (MTU)** is the size limit of an upper-layer unit a link/interface can carry as defined.

On common Ethernet, an **IP MTU of 1500 bytes** means the **Ethernet payload carrying an IP packet** is at most 1500 bytes in that configuration. It does not mean the entire Ethernet frame including header/FCS/preamble is 1500 bytes.

### 20.2. A Typical Ethernet Frame

For Ethernet without a VLAN tag:

~~~text
Ethernet header:  14 bytes
IP packet:      1500 bytes (maximum in example)
Ethernet FCS:      4 bytes
-------------------------
Frame:          1518 bytes
~~~

1518 excludes **preamble/SFD, inter-frame gap**, and other physical elements. Ethernet frames also have **minimum size** rules and may include **padding** when payload is short.

### 20.3. TCP MSS

**Maximum Segment Size (MSS)** denotes the maximum **TCP payload** size in a segment per negotiation and applicable limits. It **excludes TCP/IP headers**.

In simplified conditions:

\[
MSS=MTU-H_{IP}-H_{TCP}.
\]

With:

- Ethernet IP MTU 1500 bytes.
- Base IPv4 header 20 bytes, no IP options.
- Base TCP header 20 bytes, no TCP options.

we get:

\[
MSS=1500-20-20=1460\ \text{bytes}.
\]

With a 40-byte IPv6 base header and 20-byte TCP header, still assuming 1500 MTU and no extensions/options altering limits:

\[
MSS=1500-40-20=1440\ \text{bytes}.
\]

These are **illustrative payload capacity calculations**, not mandatory MSS values for every connection. Depending on options, tunnels, and path configuration, effective limits can be lower.

### 20.4. TLS Shrinks Application Payload Space

When HTTP data is encrypted into TLS records, part of the TCP bytes carries **TLS overhead** rather than raw HTTP content. Never conclude from "TCP MSS = 1460" that every TCP segment carries **exactly 1460 bytes of JSON**.

### 20.5. Size Comparison Table

| Illustrative component | Bytes |
| --- | ---: |
| Max IP packet for example MTU | 1500 |
| IPv4 base header | 20 |
| TCP base header | 20 |
| Largest TCP payload in simplified calculation | 1460 |
| Ethernet header | 14 |
| Ethernet FCS | 4 |
| Max Ethernet frame in this diagram | 1518 |

Layer limits are measured over **different byte scopes**, so never compare figures without specifying whether counting **frame, packet, segment, or payload**.

## 21. IP Fragmentation and Path MTU Discovery

If an IP packet exceeds a path's MTU, an appropriate strategy is needed: **reduce size, split at the endpoint, or handle fragments per protocol rules**.

### 21.1. IPv4 and Fragmentation

In IPv4, packets may be fragmented according to MTU, the DF flag, and router/host rules. When fragmented, the **destination** reassembles the packet per IPv4 mechanisms.

Fragmentation adds overhead, and if **one fragment is lost**, the original packet cannot normally be recovered intact. Many networks/configurations try to avoid mid-path fragmentation.

### 21.2. IPv6 and Fragmentation

IPv6 routers **do not fragment packets in transit** as in traditional IPv4. If a packet is too large, the router drops it and sends an **ICMPv6 Packet Too Big** message as appropriate. Only the **source**, if needed, uses IPv6's fragmentation extension header.

Thus the claim "routers in every network automatically slice oversized packets" is false, especially for IPv6.

### 21.3. Path MTU

**Path MTU (PMTU)** is the maximum packet size a path can carry without unauthorized fragmentation, per protocol definition and path state.

A path from host to server traverses:

~~~text
Link 1 MTU 1500
Link 2 MTU 1400
Link 3 MTU 1500
~~~

In a simplified case with no tunnels or other factors, PMTU is constrained by the **smallest hop: 1400 bytes**.

### 21.4. PMTUD

**Path MTU Discovery (PMTUD)** uses protocol feedback/mechanisms to find a suitable packet size. If required messages like ICMP Packet Too Big are improperly blocked, applications can exhibit **small packets working while large transfers stall**, sometimes called a PMTU black hole.

Never "fix" issues by blindly disabling all ICMP: many network functions depend on appropriate control messages.

### 21.5. Large UDP Datagrams

A UDP application sending large datagrams has no guarantee they will traverse every link. Protocols over UDP like QUIC adjust packet/path sizes per standard. When designing custom UDP protocols, control **message sizes, MTU, loss, and fragmentation**, rather than checking only whether `sendto` succeeded.

## 22. TCP Byte Streams and Application Message Boundaries

TCP provides an **ordered byte stream**, not "one JSON record per `recv`."

### 22.1. Counterexample

Sender executes two sends:

~~~text
send(b"HELLO")
send(b"WORLD")
~~~

Receiver might read:

~~~text
recv -> b"HELLOWORLD"
~~~

or:

~~~text
recv -> b"HE"
recv -> b"LLOWO"
recv -> b"RLD"
~~~

An incorrect server program might write:

~~~python
# Anti-pattern if expecting exactly one message.
data = sock.recv(1024)
process_one_message(data)
~~~

A `recv(1024)` call requests **at most 1024 bytes per socket contract**; it can return fewer, or `b""` when the peer closes appropriately. It does not know how long a logical message is.

### 22.2. Creating Boundaries: Length Prefix

A simple design:

~~~text
4-byte big-endian length | N-byte payload
-------------------------+-------------------------
        length=N         |  application content
~~~

Points to specify:

- Length is **byte count**, not Unicode character count.
- Endianness.
- Upper bound on N to prevent unbounded allocation.
- Payload encoding.
- How half-closed/mid-frame disconnects are handled.
- Format and authorization validation.

### 22.3. Function to Read an Exact Byte Count

~~~python
import struct


MAX_MESSAGE_BYTES = 1024 * 1024  # 1 MiB, example limit


def read_exact(sock, size: int) -> bytes:
    if size < 0:
        raise ValueError("Negative size")
    chunks: list[bytes] = []
    remaining = size

    while remaining:
        part = sock.recv(remaining)
        if not part:
            raise EOFError("Connection closed before enough bytes received")
        chunks.append(part)
        remaining -= len(part)

    return b"".join(chunks)


def read_message(sock) -> bytes:
    header = read_exact(sock, 4)
    (length,) = struct.unpack("!I", header)

    if length > MAX_MESSAGE_BYTES:
        raise ValueError("Message exceeds limit")

    return read_exact(sock, length)
~~~

`!I` denotes a 32-bit unsigned integer in **network byte order** (big-endian) in the `struct` API. This illustrates framing for a **blocking TCP socket**; production code also needs **deadlines/timeouts, client limits, error handling, and lifecycle management**.

### 22.4. Message Encoding Function

~~~python
import struct


def encode_message(payload: bytes) -> bytes:
    if len(payload) > MAX_MESSAGE_BYTES:
        raise ValueError("Message exceeds limit")
    return struct.pack("!I", len(payload)) + payload


packet = encode_message("Xin chào".encode("utf-8"))
assert struct.unpack("!I", packet[:4])[0] == len(packet) - 4
~~~

The variable name `packet` in the example is an **application-layer frame**, not necessarily one **IP packet**. In real code, naming it `message_bytes` helps avoid layer confusion.

### 22.5. HTTP/2 and HTTP/3 Do Not Need Manual Framing Like This

HTTP/2 and HTTP/3 have **protocol-native framing**. Developers using HTTP libraries usually do not prepend 4-byte lengths to HTTP bodies. The length-prefix example applies to **custom application protocols** built directly over a TCP byte stream.

## 23. Latency, Bandwidth, RTT, and Throughput

A slow request does not necessarily mean a slow server algorithm. Components include:

- Name resolution.
- Connection setup and security handshake.
- Transmission time.
- Waiting for replies across **round-trip times (RTT)**.
- Packet loss/retransmissions.
- Congestion and flow control.
- Queueing at devices and servers.
- Application/DB processing time.

### 23.1. Latency and Bandwidth

- **Latency:** delay for an event/signal/data to reach a target state, per measurement definition.
- **Bandwidth:** data transmission capacity of a link or path per unit time.
- **Throughput:** actual rate of data/work completed.
- **Goodput:** rate of **useful** data at the measured scope, excluding corresponding retransmissions/overhead.

A high-speed link can still have **large RTT**; sending a small request to a distant server can still feel slow even with a payload of only a few hundred bytes.

### 23.2. Transmission Delay

Suppose \(B\) bits are sent over a link with rate \(R\) bits/second; ideal time just to push bits onto the link:

\[
T_{\text{transmission}}=\frac{B}{R}.
\]

For example, sending \(8{,}000{,}000\) bits over a 10 Mb/s link (SI units):

\[
T=\frac{8{,}000{,}000}{10{,}000{,}000}=0.8\ \text{seconds}.
\]

This **excludes** propagation delay, queueing, handshakes, retransmissions, and overhead.

### 23.3. RTT

**Round-trip time** is the duration of a round-trip exchange per measurement method. A connection's RTT is not constant at all times, and ICMP ping **does not necessarily** accurately represent HTTP application latency (paths, processing priorities, and protocols differ).

An application operation waiting through multiple **sequential round trips** can incur many RTTs even if every message is tiny.

### 23.4. Bandwidth-Delay Product

The amount of "in-flight" data needed to keep a continuous transmission path full is illustrated by:

\[
BDP=R\cdot RTT,
\]

with \(R\) in bytes/second if the result is desired in bytes.

Example \(R=10\) Mb/s and \(RTT=0.06\) seconds:

\[
BDP=\frac{10{,}000{,}000\cdot0.06}{8}
=75{,}000\ \text{bytes}.
\]

If the effective send window is too small relative to BDP and no other constraint binds, throughput can be limited by allowed "in-flight" bytes. Yet BDP **does not guarantee** achieving the nominal rate: packet loss, congestion control, server limits, network conditions, and overhead still apply.

### 23.5. Impact of Sequential Requests

Suppose an application makes 20 **sequential** API calls, each waiting one network round trip with significant latency. Even if CPU takes only a few milliseconds, total latency can be huge.

Options to consider:

- Batch valid operations into one API call.
- Reuse connections.
- Issue **independent** requests in parallel.
- Cache appropriately under correct conditions.
- Place resources closer to users via CDNs when suitable.

**Never parallelize arbitrarily** operations that have dependencies or required sequential business side effects.

### 23.6. Limits of Big-O Comparison Alone

In algorithms, processing \(n\) lessons in a loop may be \(O(n)\). If each iteration triggers an HTTP request to a remote server, **network RTT/queueing** costs can dominate. Another \(O(n)\) implementation that batches data can run far faster.

System performance analysis must therefore combine **computational complexity and communication cost models**.

## 24. Layer-by-Layer Reliability and the End-to-End Principle

An important question is: **which layer can confirm a result is complete?**

### 24.1. Different Scopes of Guarantees

| Layer/event | What can be known | What cannot be inferred automatically |
| --- | --- | --- |
| Link interface sends frame | Frame handed to hop transmission function | Frame reached the final application |
| Router forwards IP packet | Next hop chosen/sent | Server received/parsed HTTP |
| TCP ACK | Bytes acknowledged by TCP endpoint per rules | Handler committed DB |
| TLS record authenticated | Data matches security session | User is authorized for business action |
| HTTP response | Server sent application status | All downstream services synced, unless contract guarantees it |
| DB transaction commit | Changes durable per DBMS and config | Client received response or email was sent |

This is the principle of **not attributing to a lower layer guarantees that only an upper layer can define and verify**.

### 24.2. TCP ACK Is Not a Business ACK

If the server's TCP stack ACKed some bytes, that is not proof the **server graded the submission**, because the bytes may still sit in an OS buffer or await application handling.

Applications need a response message or status lookup under the **API contract** to know business status.

### 24.3. Timeout Means Unknown State

Client sends:

~~~http
POST /submissions HTTP/1.1
Host: learn.example.org
Content-Type: application/json

{"attempt_id":"A-123","answers":["A","C"]}
~~~

If the client times out, possible situations include:

1. Request never reached the server.
2. Server received it but has not finished processing.
3. Server committed the result, yet the response was lost.
4. Server returned an error, yet the client did not receive it.

Therefore **timeout does not mean "not written."**

### 24.4. Retries Can Cause Duplicate Side Effects

If a client resends a `POST` without duplicate protection, the server may create **two submissions** or **charge twice**. TCP retransmission within a connection differs from an **application actively resending a request**; the application layer must control duplicate side effects.

### 24.5. Idempotency Key

An API can attach a stable ID:

~~~http
POST /submissions HTTP/1.1
Host: learn.example.org
Idempotency-Key: A-123
Content-Type: application/json

{"attempt_id":"A-123","answers":["A","C"]}
~~~

`Idempotency-Key` here is an **API design example**, not a feature every HTTP server automatically understands or enforces. The server must store/lookup results by key and enforce **transactions, authorization, retention limits, and payload validation**.

### 24.6. Delivery Is Not Equivalent to Exactly-Once Execution

Even when transport delivers data, an application can crash after commit before sending a response. An **at-least-once delivery** system may have to handle duplicate messages; achieving once-only business side effects generally requires **IDs, deduplication, and transactions** at the authoritative source.

## 25. Multi-Layer Security: Error Detection Differs from Cryptographic Authentication

Networks have multiple "correctness checks" with different meanings.

### 25.1. Ethernet FCS/CRC

FCS helps detect many accidental transmission errors on a frame. It **does not cryptographically authenticate the sender** or prove the payload came from a trusted server.

### 25.2. TCP/UDP Checksums

Transport checksums are designed to **detect certain accidental data corruption**. They do not replace cryptographically authenticated integrity mechanisms.

Even with a valid checksum, a payload can still be an unauthorized request or malicious input.

### 25.3. TLS

TLS protects application data within the scope of **TLS endpoints** and properly configured identity verification. However, it does not authenticate users to the application if the application lacks proper login/authorization mechanisms.

~~~text
Link checksum -> detects frame errors per link
TCP checksum  -> detects transport-level errors
TLS           -> protects data/channel with cryptographic authentication
Application   -> authenticates users and enforces business authorization
~~~

These functions complement one another and must not be treated as a single feature.

### 25.4. HTTPS Does Not Hide All Metadata

In an HTTPS connection, routers still need **IP addresses** and can observe other network characteristics. How much hostname, handshake, and metadata is hidden depends on TLS/QUIC and technologies like ECH where supported.

Do not claim "HTTPS makes everything on the wire invisible" or "HTTPS hides the destination IP address."

### 25.5. Proxies and Trust Boundaries

If an organization uses a TLS-terminating proxy to inspect content, client→proxy and proxy→server/backend may be **two separate security scopes**.

The application must know:

- Where is the final TLS endpoint?
- Who is permitted to read decrypted content?
- Which proxy headers are trusted vs. client-spoofable?
- Is mTLS or service-to-service authentication applied when needed?

### 25.6. Do Not Mix Server Authentication with User Authentication

TLS server authentication answers "am I talking to an endpoint whose identity is accepted by policy?" Application tokens/sessions answer "who is making the request and what permissions do they have?"

An HTTPS client connecting to the right server **can still send unauthorized requests**. Authorization must be enforced on the **server using authoritative data**.

## 26. Operating System and Socket API: What Does the Application See?

Applications rarely build Ethernet frames directly. They call **OS/runtime networking APIs**, and the system handles lower layers.

### 26.1. Abstract TCP Client Lifecycle

~~~text
resolve hostname / obtain addresses
             |
             v
create socket
             |
             v
connect to IP:port
             |
             v
write/read byte stream
             |
             v
close / shutdown per contract
~~~

Modern applications typically use an **HTTP library** instead of reimplementing DNS, TLS, HTTP framing, and connection pooling.

### 26.2. Python Loopback TCP Client Example

~~~python
import socket


def request_line_on_loopback(port: int) -> bytes:
    # Only an example communicating with a test server
    # listening on the local machine; does not start a server itself.
    with socket.create_connection(
        ("127.0.0.1", port),
        timeout=3.0,
    ) as conn:
        conn.settimeout(3.0)
        conn.sendall(b"PING\n")

        # Not HTTP; simply reads up to 64 response bytes
        # per a test agreement.
        return conn.recv(64)
~~~

This example only works if a **service built to understand `PING\n`** is listening on that port. `recv(64)` can return fewer than 64 bytes and does not read a complete message unless the protocol defines it.

**Do not run this snippet on a public network against arbitrary ports.** It illustrates socket boundaries, not a production client.

### 26.3. Blocking, Nonblocking, and Async

A blocking socket can make a thread wait until data arrives, connection fails, or an API timeout expires. Nonblocking sockets and event loops allow one thread to coordinate many connections based on readiness notifications.

This connects to the **Operating Systems** chapter: processes and threads transition between **Ready, Running, and Waiting** depending on I/O.

### 26.4. One `sendall` Does Not Equal One `recv`

Because TCP is a byte stream:

- `sendall` attempts to send the full buffer across multiple operations if needed.
- `recv(n)` may return a partial chunk of available bytes.
- Applications need framing or a standard protocol to know when a full request/response has arrived.

Do not treat `recv(4096)` as "read one complete JSON object."

### 26.5. Close, Half-Close, and Failed Connections

TCP supports rules for closing send/receive directions and resetting connections. A program must close sockets properly over their lifetime, handle exceptions/timeouts, and never assume closing a connection **undoes side effects already executed on the server**.

### 26.6. High-Level Libraries Maintain Extra State

HTTP clients typically manage:

- DNS cache.
- Connection pool and keep-alive.
- TLS sessions.
- Cookies.
- Redirects.
- Proxies.
- Per-phase timeouts.
- Policy-based retries.

These capabilities **do not automatically exist with the same semantics** when creating a raw TCP socket. Understanding layering helps choose the right API and explains why one high-level call can generate many packets.

## 27. Debugging Networks by Layer: Where to Check First?

When a learner reports "cannot load the lesson," saying **"the Internet is broken"** is too vague. A good method is identifying the **first layer with evidence of failure**.

### 27.1. Diagnostic Question Tree

~~~text
Cannot open https://learn.example.org
             |
             v
Does the device have an active network link?
  | No --> check Wi-Fi/cable/adapter/switch/AP
  | Yes
  v
Does it have an IP, prefix, and appropriate route?
  | No --> addressing, DHCP, gateway, VPN, routing
  | Yes
  v
Does the domain name resolve as expected?
  | No --> DNS resolver/cache/records
  | Yes
  v
Is there a path to the endpoint and port?
  | No --> route/firewall/NAT/service listening
  | Yes
  v
Are TLS handshake and certificate valid?
  | No --> hostname/trust chain/clock/TLS config
  | Yes
  v
What status/headers/body does HTTP return?
  | Error --> auth, API, proxy, backend
  | Succeeded yet UI wrong
  v
Inspect JavaScript, data, caches, and business logic
~~~

The diagram **does not force** checking every layer strictly one by one every time: many tools test multiple layers, and not every connection uses TCP/TLS. Still, it prevents fixing the wrong layer.

### 27.2. Common Observations

| Symptom | Causes to inspect | Do not jump to conclusion |
| --- | --- | --- |
| Wi-Fi disconnected | Link, AP, radio configuration | DNS must be broken |
| Host has no route | IP/gateway config, VPN | HTTP server must be down |
| DNS returns NXDOMAIN | Name/record/zone or resolver in context | TCP port 443 must be closed |
| TCP connect timeout | Path, filtering, server, congestion | Server definitely refused connection |
| TCP connection refused | Endpoint actively refused or related condition | DNS definitely isn't working |
| TLS certificate error | Trust chain, hostname, expiration, config | Disabling verification is a safe fix |
| HTTP 401/403 | Authentication/authorization per API | Packets were lost |
| HTTP 404 | Application route/resource not found | DNS failed to resolve |
| HTTP 500/503 | Server/dependency error or unavailability | Client CPU is too slow |
| Response timeout | Possible I/O, DB, network, proxy bottleneck... | Transaction definitely did not commit |
| Large upload/download fails | MTU/PMTUD, timeout, body limit, backend | Just upgrade CPU speed |

HTTP status codes only have meaning **once a valid HTTP response is received**; DNS/TCP/TLS failures can result in no HTTP status at all.

### 27.3. Inspecting Addresses and Routes

In suitable environments, tools like:

~~~text
ip addr
ip route
ping <IP>
traceroute <destination>
~~~

can help inspect addresses, routes, and paths. These are **reference command names for Unix-like environments**, not instructions executed during writing.

On Windows, equivalent or similar tools include `ipconfig`, `route print`, `ping`, and `tracert`. Exact syntax, permissions, and output depend on the OS.

**Ping failing does not prove TCP/HTTPS cannot connect**, since ICMP may be filtered or deprioritized.

### 27.4. Inspecting DNS

~~~text
nslookup learn.example.org
dig learn.example.org A
dig learn.example.org AAAA
~~~

These tools check DNS records/replies from the resolver used. However:

- DNS responses may come from cache.
- Applications may use their own resolver/DoH.
- Servers may have multiple IPs by location, time, or load balancing.
- Successful DNS lookup does not prove the HTTPS server is valid.

### 27.5. Inspecting HTTP/TLS

~~~text
curl -I https://learn.example.org/
curl -v https://learn.example.org/
~~~

These are **tool syntax examples**, not live connections made here. `-I` requests HTTP HEAD per curl behavior, which servers may handle differently than GET. `-v` displays exchange and TLS details, though **logs containing sensitive tokens/cookies should never be published**.

### 27.6. Packet Capture

Wireshark or packet capture tools can observe:

- Ethernet/Wi-Fi/IP/TCP/UDP headers within capture scope.
- TCP SYN/SYN-ACK/ACK.
- Retransmissions or signs of packet loss.
- Unencrypted DNS queries/responses where applicable.
- Unencrypted TLS handshake metadata per version/config.

**HTTPS payloads are normally encrypted** and do not show readable plaintext JSON. Only capture traffic **on systems or networks you administer/have permission to analyze**, avoiding unnecessary capture of private data.

### 27.7. Fields to Look at in Packet Captures

| Question | Field or evidence |
| --- | --- |
| Reached the right host? | Destination IP, routing path |
| Reached the right service? | TCP/UDP destination port |
| Which hop did the packet take? | Link-layer next hop, MAC when applicable |
| Did TCP handshake succeed? | SYN, SYN-ACK, ACK |
| Is data lost/stalled? | Sequence/ACK, retransmissions, RTT |
| Is there an MTU error? | ICMP Packet Too Big/fragmentation in context |
| Is there a TLS error? | Handshake/alerts and certificate check results |
| What did HTTP return? | Status/body at endpoint or authorized app logs |

### 27.8. Traceroute Does Not Always Give a Complete Map

Traceroute relies on control responses and specific network policies. A router not replying **does not mean data packets cannot traverse it**. Hidden hops, load balancing, and asymmetric paths can make output non-obvious.

### 27.9. Do Not Disable Security to Hide Lower-Layer Errors

Dangerous "quick fixes":

- Disabling TLS certificate verification.
- Opening all firewall ports without knowing requirements.
- Disabling all ICMP.
- Enabling shell commands with unsanitized user input.
- Blindly retrying write requests on timeout without idempotency.

Good diagnosis clarifies **root causes and responsibility boundaries**, without trading correctness or security for a temporary hack.

## 28. Tunnels, VPNs, Proxies, and Nested Stacks

The "Application→TCP→IP→Ethernet" model is a starting point, yet some systems add **nested encapsulation layers**.

### 28.1. IP-in-IP and Tunnels

A tunnel can place an **inner IP packet inside** another packet:

~~~text
Outer IP header
    |
    +-- Tunnel-specific header (if any)
          |
          +-- Inner IP packet
                |
                +-- TCP/UDP + application data
~~~

The outer header routes to the **tunnel endpoint**; the inner header serves the logical network inside. When referring to `destination IP`, specify whether you mean the **inner or outer packet destination**.

### 28.2. VPN Encompasses Many Designs

A VPN can provide a secured channel or logical network across the Internet using diverse protocols and encapsulations.

**Not every VPN operates at the same layer, security level, or routing model.** A VPN can alter the default route, affect DNS resolvers, and reduce effective MTU. When debugging, identify which traffic enters the tunnel and which goes directly.

### 28.3. HTTP/TLS Proxies

A **forward proxy** can sit between clients and the Internet per policy. A **reverse proxy** can sit in front of backends, performing TLS termination, load balancing, or request inspection.

~~~text
Client --HTTPS--> Reverse proxy --HTTP/HTTPS--> Backend
~~~

If the proxy terminates TLS, **the two connections are two separate security/transport sessions**. HTTP responses from backends may be modified or aggregated by the proxy per contract.

### 28.4. NAT Modifies Headers, Yet Is Not an Application Proxy

NAT usually translates IP/transport address and port fields. An HTTP proxy understands HTTP methods, paths, and headers. The two roles differ even when co-located on one appliance.

### 28.5. Load Balancers

Load balancers can operate at various levels:

- Selecting backends using connection/IP/port info.
- Reading HTTP info and routing by hostname/path.
- Terminating TLS or passing TLS through depending on configuration.

Do not assume "a load balancer always sees the HTTPS body" or "every load balancer only forwards IP packets."

### 28.6. Impact on MTU

When a tunnel adds an outer header, the **space available for the inner payload** shrinks. A system that previously sent 1500-byte IP packets cleanly may need **PMTU/MSS** adjustments after enabling a VPN.

This shows why layering helps predict bugs, while also requiring awareness of **repeated encapsulation**.

## 29. Case Study: A Learner Submits an Assignment Over HTTPS

Let us build an end-to-end scenario: a learner opens a course page, answers questions, and clicks **Submit**. The business goal is that each `attempt_id` records exactly one result per the rules.

### 29.1. Components

~~~text
Browser
   |
   | HTTPS request
   v
Wi-Fi / Ethernet
   |
   v
Default gateway / ISP / routers
   |
   v
Edge proxy / load balancer (if any)
   |
   v
Application server
   |
   +----> Database
   |
   +----> Grading queue (if processed asynchronously)
   |
   v
HTTP response
~~~

This diagram is an illustrative design; a real system may use CDNs, WAFs, multiple datacenters, IPv6, and HTTP/3.

### 29.2. Role of Each Layer

| Component | Main job in this scenario |
| --- | --- |
| Browser/HTTP | Builds request with attempt ID and answers per API |
| DNS | Helps find endpoint by hostname when needed |
| TLS | Protects exchange within TLS endpoint scope |
| TCP or QUIC | Transports data with corresponding connection/stream semantics |
| IP | Routes packets across multiple networks |
| Link | Moves frames across each Ethernet/Wi-Fi/... hop |
| OS socket/runtime | Provides I/O interface to the application |
| Application | Authenticates, authorizes, validates content |
| Database | Stores result under appropriate transactions/constraints |
| Queue/worker | Coordinates asynchronous grading if designed that way |

### 29.3. Application Payload

~~~json
{
  "attempt_id": "attempt-482",
  "course_id": "CS-101",
  "answers": [
    {"question_id": "Q1", "choice": "A"},
    {"question_id": "Q2", "choice": "C"}
  ]
}
~~~

JSON represents **application data** and does not directly contain an Ethernet MAC header. The sender encodes JSON into UTF-8 bytes; TLS and transport process those bytes per protocol.

### 29.4. Never Let the Client Decide Official Scores

A client can send arbitrary payloads, including `score: 100` or `is_admin: true`. The server must look up **correct answers, permissions, and grading rules** from authoritative sources rather than trusting client-supplied fields.

Proper network encryption **does not make input payloads trustworthy at the business level**.

### 29.5. Client Encapsulation

If the connection uses HTTP/2/TLS/TCP:

~~~text
JSON data / HTTP request semantics
         |
         v
HTTP/2 binary frames
         |
         v
TLS-protected bytes
         |
         v
TCP stream / segments
         |
         v
IPv4/IPv6 packets
         |
         v
Link frames, bits/signals
~~~

One JSON body may span multiple HTTP/2 frames, TLS records, TCP segments, and IP packets. There is no rule that one JSON = one segment = one frame.

### 29.6. Path Across Routers

Each router normally selects the next hop using the **IP header and policies**, sending the packet in a **new frame** on the next link. Answer contents inside TLS are not needed by routers to find a path.

If a load balancer or reverse proxy terminates TLS, the request may be forwarded over **a new HTTP connection** to the backend; trust boundaries and logging must be clearly designed.

### 29.7. Connection Completion vs. Business Completion

At the server:

1. TCP/QUIC/TLS receives data per protocol.
2. HTTP framework parses the request.
3. Handler authenticates and validates schema.
4. Service grades or enqueues a grading job.
5. Transaction commits state to the DB.
6. API builds the response at the committed business milestone.

TCP **ACKing bytes** in step 1 does not tell the client step 5 finished.

### 29.8. Concurrent Duplicate Submissions

Two requests may arrive over **two connections, two backends, two processes**. With the same `attempt_id`, a business-ID constraint is required:

~~~sql
CREATE TABLE submissions (
    attempt_id VARCHAR(100) PRIMARY KEY,
    learner_id VARCHAR(100) NOT NULL,
    course_id VARCHAR(100) NOT NULL,
    submission_state VARCHAR(40) NOT NULL
);
~~~

This schema only illustrates preventing **two rows with the same attempt ID**. A real system needs transactions, permissions, valid states, answer snapshots, and update policies.

### 29.9. Timeout After Commit

~~~text
Client sends submission
        |
        v
Server writes and commits
        |
        X network response lost
        |
Client sees timeout
~~~

If the client retries, the server must not **automatically create a second submission** for the same attempt. The API can provide:

~~~text
POST /submissions  (with attempt_id/idempotency key)
GET  /submissions/{attempt_id}
~~~

so the learner can reconcile the result. Paths are API design examples, not a live website.

### 29.10. Asynchronous Grading

The API may record the attempt and enqueue a job. When a worker processes it:

- It may receive duplicate jobs due to redelivery.
- It may crash after commit before ack.
- It may receive jobs out of submission order.

Hence distinguish:

~~~text
RECEIVED → QUEUED → GRADING → COMPLETED / FAILED
~~~

That is an **application state machine**, not TCP states. An API may return **received but not yet graded** if designed that way.

### 29.11. Observability by Request ID

Logs might include:

~~~json
{
  "request_id": "req-812",
  "attempt_id": "attempt-482",
  "phase": "database_commit_completed",
  "transport": "https",
  "worker": "grading-2"
}
~~~

Fields are examples. Never log **passwords, tokens, session cookies, full private submissions**, or sensitive data just for debugging convenience.

### 29.12. End-to-End Trace When Successful

~~~text
[DNS/route] Obtained IP and next hop
[Transport] Connected per protocol
[TLS] Server verified, data protected
[HTTP] Server received well-formed request
[Auth] Learner authorized to submit
[Validation] Attempt and answers valid
[DB] Transaction committed state per contract
[HTTP] Response sent
[Client] Result displayed or queried
~~~

A single line saying **"request failed"** does not tell which phase completed. Layering plus a **correlation ID** helps pinpoint where failure occurred.

### 29.13. Business Invariant

For the set of results \(R\) by attempt ID, we may require:

\[
\forall a:\ |\{r\in R:r.attempt\_id=a\}|\le1
\]

under a model of **at most one final result per attempt**.

If re-grading or multiple result versions are supported, the design must replace that invariant with explicit **version and history** rules rather than silently inserting duplicate rows.

### 29.14. Fixing at the Right Layer

| Problem | Layer/area to focus on |
| --- | --- |
| Cannot connect to Wi-Fi | Link/physical, AP config |
| Cannot resolve hostname | DNS/configuration |
| Cannot reach IP/port | Routing, firewall, transport |
| Invalid certificate | TLS/trust policy |
| HTTP rejected for lack of permission | Application/auth |
| Score saved twice | Application/DB transaction/idempotency |
| Large payload stalls over VPN | MTU/PMTUD/tunnel |
| Worker timeout after commit | Application/queue/DB reconciliation |

**Case study conclusion:** encapsulation lets payloads cross network layers, yet **once-only submission, authorization, score persistence, and retry handling** are guarantees that must be designed at the business and data layers.

## 30. Common Misconceptions About TCP/IP and Layering

| Misconception | Issue | Accurate understanding |
| --- | --- | --- |
| "The Internet always has exactly seven layers." | Seven-layer OSI is a model; TCP/IP uses 4 or 5 layers. | State which model is being used. |
| "TCP/IP means every app must use TCP." | UDP, QUIC, and other protocols exist. | TCP/IP is the general name of a protocol suite/architecture. |
| "Every layer adds both header and trailer." | Trailers depend on the protocol. | Specify actual PDU structure. |
| "One HTTP request always equals one TCP segment." | TCP is a byte stream; segmentation differs from message boundaries. | Use application framing. |
| "One TCP `send` equals one `recv`." | Byte counts per call do not preserve boundaries. | Read exact length/per protocol. |
| "IP packet and Ethernet frame are the same object." | An IP packet is wrapped inside a link frame. | Distinguish each layer's PDU. |
| "Destination MAC is the remote web server's MAC." | Frames usually go to the next-hop MAC. | IP destination and link destination differ. |
| "Routers keep the Ethernet header unchanged across hops." | Link headers change per next hop. | Routers forward IP packets in new frames. |
| "Routers always pick the fewest-hop path." | Routes, metrics, and policies apply. | Understand longest-prefix match and routing policy. |
| "IP TTL is DNS cache duration." | Both TTLs have different meanings. | IP hop limit vs. DNS cache TTL. |
| "IPv6 uses ARP just like IPv4." | IPv6 uses Neighbor Discovery. | Distinguish mechanisms and scopes. |
| "An IPv4 address identifies an application." | IP identifies a routing endpoint; ports/APIs add layers. | Distinguish IP, port, hostname, and URL. |
| "NAT is a complete access-control firewall." | Address translation differs from filtering policy. | Evaluate NAT and firewalling separately. |
| "TCP guarantees the server wrote to the DB." | TCP protects the byte stream, unaware of transactions. | Use business acks/status queries. |
| "TCP always delivers packets once." | Retransmissions occur; IP can duplicate. | TCP hides loss/duplication at the byte-stream level while connected. |
| "UDP is unreliable so HTTP/3 is unreliable." | QUIC provides many guarantees atop UDP. | Look at the protocol above UDP. |
| "DNS only uses UDP port 53." | DNS has TCP, DoT, DoH. | Separate DNS semantics from transport. |
| "DNS returning an IP proves the real server." | DNS does not replace TLS server authentication. | Verify certificate/hostname. |
| "HTTPS always runs over TCP." | HTTP/3 runs over QUIC/UDP. | Specify version and stack. |
| "HTTPS hides all metadata, including IP." | Routing still requires IPs and metadata. | Understand encryption scope. |
| "CRC/FCS authenticates the sender." | It has no cryptographic key. | Use TLS/appropriate security mechanisms. |
| "Ethernet MTU 1500 means frame length is 1500." | 1500 is IP payload size in that example config. | Distinguish frame size from packet size. |
| "IPv6 routers fragment oversized packets." | IPv6 routers do not do that. | PMTUD, source fragmentation per standard. |
| "If ping fails, HTTPS definitely fails." | ICMP may be filtered differently. | Test the actual protocol/port. |
| "If TCP connects, HTTPS must work." | TLS and HTTP can still fail. | Check each subsequent layer. |
| "HTTP 200 means all side effects are durable." | Guarantees depend on API/DB contracts. | Identify commit milestones. |
| "Timeout means the request never arrived." | Server may have committed then lost response. | Idempotency/reconciliation. |
| "VPN does not affect packet size." | Tunnels add overhead, lowering effective MTU. | Check PMTU/MSS. |
| "A socket is a packet." | Sockets are an API; TCP uses streams/segments. | Distinguish API from PDU. |
| "Increasing bandwidth solves all latency." | RTT, handshakes, queues, and server work still matter. | Measure latency and throughput properly. |

### 30.1. How to Question a Packet Capture Record

If you see "destination 443" or "1500 bytes of data," first ask:

1. **Which layer's data is this?** Frame, IP packet, or TCP segment?
2. **Which address?** Next-hop MAC, final IP, port, or URL?
3. **Which connection?** TCP, UDP/QUIC, or tunnel?
4. **Where is the guarantee boundary?** Byte ACK, valid TLS, HTTP response, or DB commit?
5. **Does the observation cover the whole path?** A capture at the client differs from one at a router or proxy.

Answering these five questions accurately prevents confusing layers before proposing fixes.

## 31. Guided Practice Exercises

### Exercise 1 — Four TCP/IP Layers

**Prompt:** Name the four TCP/IP layers from top to bottom and one common protocol/technology at each layer.

**Solution:** Application — HTTP/DNS; Transport — TCP/UDP; Internet — IPv4/IPv6; Link — Ethernet/Wi-Fi. A five-layer model may separate Physical from Link.

### Exercise 2 — Why Layer?

**Prompt:** When switching a laptop from Ethernet to Wi-Fi, why does an HTTP application normally not require rewriting all HTTP logic?

**Solution:** Layers provide abstract interfaces/services: the application handles HTTP, while lower layers handle IP and frame delivery for the link technology. Changing links may affect performance/MTU without altering HTTP message formats.

### Exercise 3 — OSI and TCP/IP

**Prompt:** Do OSI Presentation and Session correspond to two independent TCP/IP layers mandatory on every host?

**Solution:** No. In TCP/IP, presentation/session functions may be handled by applications, libraries, or other protocols. Do not force-map seven OSI layers onto seven separate program components.

### Exercise 4 — PDU at the Right Layer

**Prompt:** Match `Ethernet frame`, `IPv4 packet`, `TCP segment`, `HTTP response` to Link, Internet, Transport, Application.

**Solution:** Link→Ethernet frame; Internet→IPv4 packet; Transport→TCP segment; Application→HTTP response.

### Exercise 5 — Outermost Header

**Prompt:** For HTTP/1.1 over TLS/TCP/IPv4/Ethernet, where is the MAC address information in data transmitted across the LAN?

**Solution:** In the **Ethernet frame header** of the current hop—not inside the HTTP body or TCP header.

### Exercise 6 — Encapsulation Order

**Prompt:** Order from application data to frame: `IP header`, `HTTP data`, `TCP header`, `Ethernet header`.

**Solution:** Conceptually: `Ethernet header | IP header | TCP header | HTTP/TLS-protected payload`. For HTTPS over TCP, consider **TLS records** between HTTP and TCP. One HTTP message is not guaranteed to fit inside a single segment.

### Exercise 7 — Decapsulation

**Prompt:** A server receives a valid Ethernet frame containing an IP packet/TCP segment. Why is the application not guaranteed to receive a valid HTTP request?

**Solution:** IP/TCP may reject data, TCP may still wait for missing bytes, TLS authentication may fail, or the HTTP parser may reject malformed syntax. A frame arriving at the link is only one milestone.

### Exercise 8 — Next-Hop MAC

**Prompt:** A client on a LAN wants to reach a server on another network. In the first Ethernet frame, is the destination MAC normally the server's or the gateway's?

**Solution:** Normally the **MAC of the router/next hop on the LAN**. The packet's destination IP remains the server's IP when there is no NAT/tunneling.

### Exercise 9 — Fields Changing Across Routers

**Prompt:** An IPv4 packet reaches router R1 with TTL 64, traverses R1 and R2, and reaches a server without NAT/tunnels. What can TTL be when leaving R2?

**Solution:** 62 under the model where each router decrements by 1. Link MAC headers are rebuilt per hop, while source/destination IPs are normally preserved under the assumptions.

### Exercise 10 — IP and MAC Addresses

**Prompt:** Do `192.0.2.10` and `00:11:22:33:44:55` serve the same function?

**Solution:** No. The first is an IPv4 **Internet-layer** address; the second is a 48-bit **link-layer** MAC address. Their roles and routing scopes differ.

### Exercise 11 — ARP or DNS?

**Prompt:** Which protocol finds the IP of `learn.example.org`? Which mechanism finds the MAC of an IPv4 gateway on Ethernet?

**Solution:** Normally **DNS** resolves address records for a hostname (if needed); **ARP** finds the neighbor MAC of an IPv4 gateway. IPv6 uses Neighbor Discovery.

### Exercise 12 — IPv6 Neighbor Discovery

**Prompt:** Does IPv6 use ARP identically to IPv4?

**Solution:** No. IPv6 uses **Neighbor Discovery** over ICMPv6 for appropriate neighbor/router functions.

### Exercise 13 — Longest-Prefix Match

**Prompt:** A routing table has `0.0.0.0/0` and `198.51.100.0/24`. Which route does `198.51.100.7` take if no other constraints apply?

**Solution:** `198.51.100.0/24`, because it is the longer, more specific matching prefix. This is the longest-prefix match principle in common IP routing models.

### Exercise 14 — TCP Handshake

**Prompt:** Fill in the missing step: `SYN → SYN+ACK → ?`.

**Solution:** `ACK` from the client to complete a standard TCP three-way handshake. Note that packet loss/timeouts can still cause connection setup to fail.

### Exercise 15 — TCP Byte Stream

**Prompt:** Sender calls `sendall(b"AB")` then `sendall(b"CD")`. Is the receiver guaranteed that `recv(2)` returns `b"AB"` then `b"CD"`?

**Solution:** No. TCP **preserves byte order**, not send-call boundaries. The receiver may get different partial chunks and needs a framing protocol to separate messages.

### Exercise 16 — TCP and Reliability

**Prompt:** Does a TCP ACK of the byte stream indicate the server committed a learner's grade to the database?

**Solution:** No. An ACK confirms **data at TCP scope**, not transactions or business logic. Application responses or status lookups per contract are required.

### Exercise 17 — UDP and QUIC

**Prompt:** Why is it wrong to claim "HTTP/3 has no loss recovery because it uses UDP"?

**Solution:** QUIC **runs on UDP** and provides streams, retransmission/loss recovery, and congestion control itself. Raw UDP does not provide those features, yet upper protocols can implement them.

### Exercise 18 — 5-Tuple

**Prompt:** A TCP connection runs from `192.0.2.20:52000` to `203.0.113.10:443`. Write the conceptual 5-tuple.

**Solution:** `(192.0.2.20, 52000, 203.0.113.10, 443, TCP)`. Do not confuse the ephemeral source port with the service's destination port.

### Exercise 19 — TCP and UDP Using the Same Port

**Prompt:** Are TCP port 443 and UDP port 443 the same endpoint?

**Solution:** No. The transport protocol is part of what distinguishes endpoints. HTTPS can use TCP/TLS for HTTP/1.1/HTTP/2 or QUIC over UDP for HTTP/3.

### Exercise 20 — DNS TTL

**Prompt:** Do DNS TTL 300 and IPv4 TTL 64 both indicate "how many seconds it may be stored at most"?

**Solution:** No. DNS TTL governs **record caching**; IPv4 TTL decrements per **router forwarding hop**, despite its historical name Time To Live.

### Exercise 21 — TLS and DNS

**Prompt:** A client gets a valid IP from DNS and connects to port 443. Why must it still verify the certificate and hostname?

**Solution:** DNS resolution and TCP connect **do not verify HTTPS server identity**. TLS server authentication protects against connecting to an endpoint not authorized to represent the desired hostname.

### Exercise 22 — HTTP/2 vs. HTTP/3

**Prompt:** Which layers does HTTP/2 HTTPS typically run over? Which protocols does HTTP/3 run over?

**Solution:** HTTP/2 HTTPS is typically `HTTP/2 → TLS → TCP → IP`. HTTP/3 is `HTTP/3 → QUIC/TLS → UDP → IP`, then over the appropriate link.

### Exercise 23 — IPv4 MSS

**Prompt:** Given MTU 1500, IPv4 header 20 bytes, TCP header 20 bytes, and no options/tunnels, calculate TCP MSS.

**Solution:** \(1500-20-20=1460\) bytes.

### Exercise 24 — IPv6 MSS

**Prompt:** Same MTU 1500, but IPv6 base header 40 bytes, TCP header 20 bytes, no extensions/options. What is the maximum TCP payload by simple subtraction?

**Solution:** \(1500-40-20=1440\) bytes. Actual MSS also depends on negotiation and PMTU.

### Exercise 25 — Ethernet Frame Size

**Prompt:** Ethernet header 14 bytes, payload 1500 bytes, FCS 4 bytes. How long is the frame before counting preamble/IFG?

**Solution:** \(14+1500+4=1518\) bytes for a non-VLAN-tagged frame in the diagram.

### Exercise 26 — Path MTU

**Prompt:** A path has three links with MTUs 1500, 1400, and 1500. What is the simple PMTU assuming no tunnels or other constraints?

**Solution:** Limited by the smallest link, 1400 bytes. Larger IP packets may need resizing/PMTUD.

### Exercise 27 — IPv6 Fragmentation

**Prompt:** An IPv6 router receives a packet too large for its outgoing link. Will it always fragment the packet like some IPv4 cases?

**Solution:** No. IPv6 routers do not perform transit fragmentation; they may drop the packet and send **ICMPv6 Packet Too Big** so the sender adjusts.

### Exercise 28 — Transmission Cost

**Prompt:** Transmitting 8 million bits over an ideal 10 Mb/s link takes at least how long considering serialization alone?

**Solution:** \(8{,}000{,}000/10{,}000{,}000=0.8\) seconds, excluding propagation, queueing, protocol overhead, and retransmissions.

### Exercise 29 — BDP

**Prompt:** A 10 Mb/s link with 60 ms RTT has approximately what BDP in bytes?

**Solution:** \((10{,}000{,}000\cdot0.06)/8=75{,}000\) bytes. This is an ideal model, not a guaranteed throughput.

### Exercise 30 — Checksum and Security

**Prompt:** An Ethernet frame has a valid FCS. Does that prove the content came from the real server and nobody eavesdropped?

**Solution:** No. FCS detects link-level transmission errors; it provides no **cryptographic authentication or encryption**. TLS and other security policies address those requirements.

### Exercise 31 — Timeout After Commit

**Prompt:** The server committed a submission, yet the HTTP response was lost. The client times out. Should it blindly resend `POST` creating a new attempt?

**Solution:** No, if it could cause duplicate side effects. Use an **attempt ID/idempotency key**, status lookup, and safe retry logic.

### Exercise 32 — Classifying Errors by Layer

**Prompt:** A browser shows "certificate hostname mismatch" during the TLS handshake. Should you start at DNS/link or TLS? Should you disable certificate verification?

**Solution:** Prioritize checking **TLS, hostname, certificate, and endpoint config**; DNS/proxies might relate to reaching the wrong endpoint, yet certificate verification must not be disabled.

### Exercise 33 — Proxy and Two Connections

**Prompt:** A reverse proxy terminates TLS, then uses HTTP to call a backend. How many connection/protection scopes need inspection?

**Solution:** At least **client→proxy** and **proxy→backend** are two hops with distinct transport/protection policies. TLS on the first hop does not protect the second hop unless the second hop has its own protection.

### Exercise 34 — VPN and MTU

**Prompt:** After enabling a VPN, small requests succeed while large uploads stall. Give two hypothesis groups to investigate.

**Solution:** Check **MTU/PMTUD/MSS** since tunneling adds overhead, and check **timeouts, firewall policies, proxies, or backend limits**. Do not conclude a single root cause without evidence.

### Exercise 35 — Identifiers at Four Scopes

**Prompt:** Match each question to the data: "which page?", "which host?", "which service?", "which next hop on Ethernet?".

**Solution:** Which page→URL/HTTP path; which host→destination IP; which service→transport port + protocol; which next hop→link-layer MAC on the LAN.

### Exercise 36 — API Idempotency and Duplicate Data

**Prompt:** Two requests with the same `attempt_id` hit two different backends, both believing it is new. Is a mutex inside backend A sufficient?

**Solution:** No. Backend B does not share that mutex; **unique constraints/transactions and idempotency rules at the DB or authoritative store** are required.

## 32. Checklist for Applying the TCP/IP Model

~~~text
[ ] I distinguish the four-layer TCP/IP model and five-layer variant.
[ ] I do not force-map every function into seven OSI layers.
[ ] I correctly state the responsibilities of Application, Transport, Internet, and Link.
[ ] I know payloads are wrapped in PDUs at each layer.
[ ] I distinguish HTTP message, TCP segment, IP packet, and link frame.
[ ] I do not assume one message equals one packet.
[ ] I understand sender encapsulation and receiver decapsulation.
[ ] I know routers normally swap link-layer frames at each hop.
[ ] I distinguish next-hop MAC from final destination IP.
[ ] I know switches normally forward frames using MAC/VLAN.
[ ] I do not assume Wi-Fi frames have the exact structure of Ethernet frames.
[ ] I know ARP is used in IPv4 neighbor contexts and NDP in IPv6.
[ ] I distinguish DNS from link-layer address resolution.
[ ] I understand 32-bit IPv4 and 128-bit IPv6 addresses.
[ ] I know routes, default gateways, and longest-prefix match.
[ ] I distinguish IP TTL/hop limit from DNS cache TTL.
[ ] I remember IP provides only best-effort delivery.
[ ] I know TCP handshake, sequence numbers, and acknowledgments.
[ ] I distinguish TCP byte streams from application framing.
[ ] I understand flow control differs from congestion control.
[ ] I know UDP datagrams do not automatically retransmit or reorder.
[ ] I understand HTTP/3 uses QUIC over UDP.
[ ] I distinguish IP, port, socket, and URL.
[ ] I know NAT can rewrite IP/port without replacing a firewall.
[ ] I do not trust a DNS response alone to prove HTTPS server identity.
[ ] I verify certificates/hostnames when using TLS.
[ ] I do not confuse CRC/checksums with cryptographic authentication.
[ ] I distinguish HTTP/1.1, HTTP/2, and HTTP/3 at the transport layer.
[ ] I understand MTU as a link/IP-packet scope limit.
[ ] I can calculate MSS given header-size assumptions.
[ ] I know IPv6 routers do not fragment packets while forwarding.
[ ] I understand tunnels/VPNs can reduce effective MTU.
[ ] I distinguish RTT, throughput, bandwidth, and goodput.
[ ] I do not treat TCP ACK as confirmation a transaction committed.
[ ] I do not treat timeout as proof a request was never processed.
[ ] I use IDs and idempotency mechanisms when retrying side effects.
[ ] I debug layer by layer using appropriate evidence.
[ ] I use packet captures/logs only with valid access permissions.
[ ] I do not bypass TLS verification to hide connection errors.
[ ] I test both success paths and network/DB/worker failure paths.
~~~

**Conclusion:** The **TCP/IP** model breaks a large communication problem into bounded responsibilities: **application** defines exchange content and semantics, **transport** serves endpoints with appropriate TCP/UDP/QUIC semantics, **Internet/IP** routes packets across multiple networks, and **link/physical** carries frames and signals hop by hop. **Encapsulation** wraps payloads inside multiple headers; **decapsulation** lets the receiver verify and hand data to the proper layer.

More important than memorizing layer names is knowing **where guarantees live**. Next-hop MAC is not server IP; an IP packet is not an Ethernet frame; a TCP ACK is not an HTTP response; a valid HTTPS certificate is not learner authorization; and an HTTP request reaching a server is not a committed transaction. When troubleshooting, identify the **data unit, address, layer, state, and completion milestone** before changing anything. That mindset bridges bits, algorithms, data structures, and operating systems to building **networked applications that are testable, observable, and reliably recoverable**.
