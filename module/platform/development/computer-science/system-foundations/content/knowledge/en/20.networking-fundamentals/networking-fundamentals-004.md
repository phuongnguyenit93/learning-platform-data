# Encapsulation, Decapsulation, and Protocol Data Units at Each Layer

When an application sends data over a network, the data does not travel unchanged from one program to another in a single format. Each network layer adds its own control information so the peer layer at the receiving end can process the data. Adding control information layer by layer is called **encapsulation**; reading and stripping the corresponding control information at the receiver is called **decapsulation**.

This lesson belongs to the **Networking Fundamentals** chapter of the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module. It connects how applications, the operating system, IP, Ethernet, network cards, and routing devices coordinate during data transmission. Understanding the data unit at each layer helps with reading packet captures, analyzing MTU, diagnosing protocol errors, and explaining why the same application content appears in different structures on the wire.

After this lesson, you will be able to:

- Explain encapsulation and decapsulation in the TCP/IP and OSI models.
- Distinguish application data, segments, datagrams, packets, frames, and bits.
- Identify headers, payloads, and trailers in common protocols.
- Trace the encapsulation of HTTP over TCP, IP, and Ethernet.
- Explain the roles of MAC addresses, IP addresses, ports, and error-checking fields.
- Distinguish which data units switches, routers, and hosts process.
- Describe MTU, fragmentation, segmentation, and the impact of tunnels.
- Read packet captures layer by layer without confusing PDU boundaries.

## 1. Why Is Data Encapsulation Needed?

An application sending a request to a server requires multiple kinds of information so the data arrives at the right place and is handled properly:

- The application needs to know the request contents and how to distinguish fields.
- TCP or UDP needs to know ports to deliver data to the right socket.
- IP needs source/destination addresses to move packets across networks.
- Ethernet or Wi-Fi needs link information to move frames across the local network hop.
- The physical layer needs to represent frames as signals or bits for transmission over the medium.

Each layer solves part of the problem and uses its protocol header (or trailer) to carry control information. The payload of one layer is typically the PDU of the layer above it.

### 1.1. The Idea of Encapsulation

Suppose an application creates an HTTP message. As data travels down the stack:

```text
HTTP message
    |
    v
TCP segment = TCP header + HTTP bytes
    |
    v
IP packet = IP header + TCP segment
    |
    v
Ethernet frame = Ethernet header + IP packet + FCS
    |
    v
Bits / signals on the transmission medium
```

This is a high-level model for Ethernet II without VLAN tags and excluding physical preamble fields. Other protocols have different header/trailer structures; Wi-Fi, PPP, tunnels, and other link technologies do not use this exact Ethernet layout.

### 1.2. The Idea of Decapsulation

At the receiver, layers process data in the reverse direction:

1. The physical layer receives signals and recovers bits.
2. The link layer inspects the frame, MAC addresses, and error-checking info; the payload is passed upward.
3. IP inspects its header and IP addresses; the payload is passed to TCP or UDP accordingly.
4. TCP/UDP uses ports to deliver data to the socket.
5. The application reads the payload and parses the message according to the application protocol.

Each layer handles only the control information belonging to its protocol and passes the remaining data upward. In practice, some steps may be handled by NIC hardware, the kernel, offload engines, or libraries; the layered model describes logical responsibilities rather than requiring each layer to be a separate program.

## 2. What Is a PDU?

A **PDU (Protocol Data Unit)** is the unit of data processed by a protocol at a given layer. PDU names vary by layer and by source material:

| Layer in the TCP/IP model | Protocol examples | Common PDU name |
| --- | --- | --- |
| Application | HTTP, DNS, SSH | Message, data, or application data |
| Transport | TCP | TCP segment |
| Transport | UDP | UDP datagram |
| Internet / Network | IPv4, IPv6 | IP packet or IP datagram |
| Link / Network access | Ethernet, Wi-Fi | Frame |
| Physical | Ethernet PHY, Wi-Fi PHY | Bits or symbols/signals |

Some textbooks use the term segment more broadly for transport PDUs, or refer to IP data as datagrams. Always read naming in the context of the specific protocol. The key is distinguishing the data unit of each layer.

### 2.1. A Lower Layer's Payload Is an Upper Layer's PDU

For TCP/IP over Ethernet:

- An HTTP message is the data transported by TCP.
- A TCP segment is the payload of an IP packet.
- An IP packet is the payload of an Ethernet frame.
- An Ethernet frame is represented as a sequence of bits/signals on the physical medium.

When a lower layer adds a header, it does not need to understand the business meaning of the payload. Ethernet does not need to know whether the payload is HTTP or DNS; IP does not need to understand HTTP commands; TCP does not need to know JSON fields inside a message.

### 2.2. Not Every Layer Has a Separately Visible PDU

A PDU is a logical concept. In real systems, boundaries can be altered by segmentation, aggregation, offload, tunneling, or how packet capture is performed. A single API call does not necessarily correspond to a single PDU; likewise, one PDU does not necessarily correspond to a single read call at the upper layer.

## 3. Header, Payload, and Trailer

A PDU typically consists of:

- **Header:** control information at the beginning of the PDU, such as addresses, ports, length, sequence number, or protocol type.
- **Payload:** the data the protocol is transporting.
- **Trailer:** control information at the end of the PDU, typically used for error checking or marking the end.

Example Ethernet II structure:

```text
+----------------------+--------------------+------------------+
| Ethernet header      | Payload            | FCS (trailer)    |
+----------------------+--------------------+------------------+
| Dest MAC, Src MAC,   | Usually IP packet  | CRC-32           |
| EtherType, VLAN if   |                    |                  |
| present              |                    |                  |
+----------------------+--------------------+------------------+
```

Headers and trailers are not always present in every protocol. IP has a header but no trailer checking the entire payload in the way Ethernet FCS does. TCP has a header without a separate trailer; TCP's checksum covers the TCP header, payload, and IP pseudo-header.

### 3.1. Why Does Each Layer Need Its Own Header?

Each layer's information serves a distinct scope:

| Information | Layer | Question solved |
| --- | --- | --- |
| HTTP method, path, content type | Application | What operation does the application want to perform and in what format? |
| TCP source/destination port | Transport | Which connection/socket does the data belong to? |
| TCP sequence/ACK number | Transport | Which bytes have been sent, received, or are missing? |
| IP source/destination address | Internet | From which host to which host should the packet travel? |
| IP TTL / Hop Limit | Internet | How many more hops is the packet allowed to traverse? |
| MAC source/destination | Link | Which device on the current link should receive the frame? |
| Ethernet FCS | Link | Did the frame suffer bit errors during transmission on this link? |

Do not substitute one type of address for another. MAC addresses handle frame delivery on a single link; IP addresses handle routing between networks; ports identify service endpoints at the transport layer.

## 4. Encapsulation in the OSI and TCP/IP Models

Two models commonly used to study networking:

| OSI | General role | Typical TCP/IP mapping |
| --- | --- | --- |
| 7. Application | Application communication and data formatting | Application |
| 6. Presentation | Data representation, encryption, compression | Often combined into Application |
| 5. Session | Communication session management | Often combined into Application or libraries |
| 4. Transport | End-to-end communication, ports, reliability, flow control | Transport |
| 3. Network | Logical addressing and routing | Internet |
| 2. Data Link | Frames and transmission over a link | Link / Network access |
| 1. Physical | Bits, signals, and transmission medium | Link / Network access (often described together) |

The OSI model divides functions into seven layers for analysis. The TCP/IP model is commonly presented as four or five layers depending on the source. Avoid forcing every real-world protocol into a single OSI layer: TLS, DNS, ARP, VLANs, and tunnels can sit at boundaries or serve multiple roles depending on how they are modeled.

### 4.1. Encapsulation in the Five-Layer Model

```mermaid
flowchart TB
    A["Application data / message"] --> B["Transport PDU<br/>TCP segment or UDP datagram"]
    B --> C["Internet PDU<br/>IP packet"]
    C --> D["Link PDU<br/>Frame"]
    D --> E["Physical<br/>Bits / symbols / signals"]
```

Each downward step adds appropriate control information. On the receiving side, data moves upward and each protocol's header/trailer is processed at its respective layer.

## 5. Example: Encapsulating an HTTP Request

Suppose a browser sends an HTTP request to a web server. For illustration, assume the connection uses TCP and packets travel over Ethernet in a LAN:

```http
GET /products HTTP/1.1
Host: example.test
Accept: application/json

```

The application creates the HTTP request bytes. If HTTPS is used, HTTP application data is usually encrypted by TLS into TLS records before entering TCP; TCP then carries TLS bytes rather than plaintext HTTP. In the example below, TLS is omitted to focus on basic encapsulation.

### 5.1. Application Layer

The application constructs a message consisting of a request line, headers, and a body (if present). Message content and boundaries are defined by HTTP. HTTP/1.1 has its own framing rules for bodies such as Content-Length or Transfer-Encoding; HTTP/2 uses frames at the HTTP/2 layer. TCP does not understand these rules on its own.

### 5.2. Transport Layer: TCP

TCP receives bytes from the application and builds segments. A TCP header contains fields such as:

- Source port and destination port.
- Sequence number and acknowledgment number.
- Data offset, flags, and receive window.
- Checksum and TCP options if present.

The destination port is typically the server's service port; the source port is usually an ephemeral port chosen by the client. A TCP segment may carry a portion or multiple portions of an application message's bytes.

### 5.3. Internet Layer: IP

IP places the TCP segment into the payload of an IP packet. The IPv4/IPv6 header contains source and destination IP addresses, a field identifying the next payload protocol, and other control fields.

Here, the destination IP address is the address of the destination host (or the destination address after network mechanisms like NAT). If the destination host lies outside the local network, the first Ethernet frame is usually sent to the MAC address of the default gateway, not the MAC address of the remote server.

### 5.4. Link Layer: Ethernet

The host places the IP packet into the payload of an Ethernet frame. A standard Ethernet II header contains:

- Destination MAC: the MAC of the next hop on the current link.
- Source MAC: the MAC of the sending interface on the link.
- EtherType: indicates payload type, such as IPv4 or IPv6.

An Ethernet frame typically ends with an FCS to detect transmission errors on the link. An 802.1Q VLAN tag may be inserted into the frame when using VLAN trunks or corresponding configurations.

### 5.5. Physical Layer

The NIC and PHY convert the frame into bits/symbols/signals suitable for the Ethernet PHY and transmission medium (copper cable, fiber, or corresponding medium). The receiver recovers the bits and passes the frame up to link logic.

### 5.6. Summary Diagram

```text
HTTP request bytes
  + TCP header (port, sequence, ACK, flags, ...)
  = TCP segment

TCP segment
  + IP header (source IP, destination IP, TTL/Hop Limit, ...)
  = IP packet

IP packet
  + Ethernet header (source MAC, destination MAC, EtherType)
  + Ethernet FCS
  = Ethernet frame

Ethernet frame
  -> bits / symbols / signals on the medium
```

The diagram does not show every field of each header. Its purpose is to illustrate that the PDU of an upper layer becomes the payload of a lower layer.

## 6. Decapsulation at the Receiver

When a frame reaches the server's NIC, data is processed in the reverse direction. The NIC may verify the FCS in hardware and pass valid frames to the driver/kernel. Next:

1. **Ethernet:** checks the frame and EtherType, identifying the payload as IPv4, IPv6, or another protocol.
2. **IP:** checks the header, destination address, TTL/Hop Limit, and next-protocol field; delivers the payload to TCP or UDP.
3. **TCP/UDP:** identifies the matching socket using ports and endpoint info; TCP orders bytes, checks the checksum, and handles ACKs/retransmissions.
4. **Socket/application:** data is delivered to the receiving process; the application parses the message according to its protocol.

Each layer only removes or processes the header/trailer it is responsible for. An HTTP parser does not strip Ethernet headers; Ethernet does not interpret HTTP content.

### 6.1. Decapsulation Is Not Necessarily Deleting Bytes Physically

In software, decapsulation typically describes a lower layer passing a memory region or buffer along with metadata to an upper layer. The kernel may adjust a pointer to the payload, use scatter-gather buffers, or track separate metadata rather than copying and deleting header bytes from memory.

Thus, encapsulation/decapsulation is a logical protocol model. Actual memory implementation depends on the operating system, drivers, and hardware.

## 7. What Changes When a Packet Crosses Switches and Routers?

A key point: **link-layer frames usually terminate at each hop**, whereas IP packets can continue across many routers.

### 7.1. Layer 2 Switches

An Ethernet switch learns source MAC addresses on ports and uses its MAC table to forward frames to the appropriate port within the same VLAN. During normal forwarding, the switch inspects the Ethernet header and does not need to unwrap TCP/UDP to choose an output port.

If the destination MAC is not yet in the table, the switch may flood the frame to appropriate ports in the VLAN (excluding the ingress port), depending on frame type and table state. Switches may also apply VLANs, spanning tree, ACLs, or other features.

### 7.2. Layer 3 Routers

A router receives a frame on an interface, processes the link header to extract the IP packet, inspects the IP header, and looks up the routing table. If forwarding is needed, the router encapsulates the IP packet into a new frame suited to the outgoing link.

```text
Host A             Router                    Host B
  |                   |                         |
  | Ethernet frame 1  |                         |
  |------------------>|                         |
  |                   | strip old Ethernet hdr  |
  |                   | process IP packet       |
  |                   | build new Ethernet frame|
  |                   |------------------------>|
  |                   |     Ethernet frame 2    |
```

At each Ethernet hop:

- Source/destination MAC addresses change according to the two interfaces on that link.
- Source/destination IP addresses generally remain unchanged in normal end-to-end routing, unless NAT, proxies, or address translation mechanisms are present.
- IPv4 TTL is decremented by one at each router; IPv6 Hop Limit is also decremented by one. The router updates the IPv4 header checksum when TTL changes; IPv6 has no header checksum.
- The TCP segment generally remains unchanged when a router simply forwards the IP packet, though mechanisms like NAT can rewrite ports/addresses and update related checksums.

### 7.3. Default Gateway and Next-Hop MAC

If host A wants to send a packet to an IP on another network, host A compares the destination address against its subnet. When the destination is outside the local subnet, the host sends the frame to the MAC of its default gateway. The host must know the gateway's MAC (typically via ARP for IPv4 or Neighbor Discovery for IPv6).

The router then selects the next hop and uses its outgoing interface's link address to build a new frame. Host A does not need to know the MAC of a server on a remote network; MAC addresses have meaning only on their respective local links.

## 8. Addresses and Control Fields at Each Layer

| Component | Example | Usage scope |
| --- | --- | --- |
| Application identifier | HTTP path `/products`, DNS query name | Identifies an application resource or operation |
| TCP/UDP port | TCP 443, UDP 53 | Delivers to a service/socket on a host |
| IP address | IPv4/IPv6 source and destination | Identifies an interface/endpoint within a routed system |
| MAC address | Ethernet source/destination | Transfers frames over a Layer 2 link |
| Physical signal | Modulated voltage, light, or radio waves | Transmits bits over a medium |

Addresses across layers work together:

- IP identifies the destination host/interface across the internetwork.
- Port identifies the receiving application or socket on the host.
- MAC identifies the next hop on the current link.
- The application protocol identifies messages and logical resources.

A machine may have multiple interfaces, multiple IPs, multiple virtual MAC addresses, or multiple sockets. Therefore, a MAC or IP address should not be treated as an authenticated user identity or service identity.

## 9. MTU, Segmentation, and Fragmentation

Layers have PDU size limits. The **MTU (Maximum Transmission Unit)** of a link is typically the maximum Layer 3 payload size that the link can carry in one frame, excluding Layer 2 headers/trailers. On standard Ethernet, the common IP MTU is 1500 bytes, though configurations and technologies vary.

### 9.1. Segmentation in TCP

TCP splits the byte stream into segments suited to the **MSS (Maximum Segment Size)** and transmission conditions. MSS is the TCP payload limit advertised by an endpoint in SYN. With a 1500-byte Ethernet MTU, the IPv4 TCP MSS is commonly 1460 bytes when no IP/TCP options alter the accounted header sizes.

Typical example:

```text
Ethernet MTU (IP packet):       1500 bytes
IPv4 header without options:      20 bytes
TCP header without options:       20 bytes
-------------------------------------------
Common max TCP payload:         1460 bytes
```

If TCP options are present, header size increases and payload per segment may be smaller. Offload mechanisms can also cause packet captures on a host to show buffers larger than a single segment actually sent on the wire.

### 9.2. IPv4 Fragmentation

If an IPv4 packet is larger than the next link's MTU and cannot be sent intact, a router may fragment the packet if the DF (Don't Fragment) flag is not set and IPv4 rules permit. Fragments carry their own IP headers and are reassembled at the destination host; reassembly does not occur at every intermediary router.

Fragmentation increases complexity and the risk of losing the entire datagram if a single fragment is dropped. In practice, Path MTU Discovery is commonly used so senders adjust packet size rather than relying on router fragmentation.

### 9.3. IPv6 and Fragmentation

IPv6 routers do not fragment packets during forwarding. If a packet exceeds the next hop's MTU, the router drops the packet and may send an ICMPv6 Packet Too Big message so the sender adjusts. Only the source host can create fragments using a Fragment extension header when needed.

Therefore, IPv4 and IPv6 fragmentation should not be described as the exact same mechanism. This difference affects firewall configuration and Path MTU troubleshooting.

### 9.4. Tunnels and Overhead

A tunnel adds an outer header to carry an original packet across another network. For example, an IP packet may be wrapped inside UDP/IP or IP-in-IP; the transport network's Layer 2 frame then wraps that outer packet.

Each additional header increases overhead and reduces the remaining data capacity within the path MTU. Failing to account for tunnel overhead can cause packets to exceed MTU and trigger fragmentation, ICMP Packet Too Big messages, or MTU black-holes if those messages are blocked.

### 9.5. Distinguishing Segmentation, Fragmentation, and Framing

| Term | Typically involved layer | Meaning |
| --- | --- | --- |
| Application framing | Application | Splitting a byte stream into messages per application protocol |
| TCP segmentation | Transport | Splitting a byte stream into TCP segments |
| IP fragmentation | Internet / Network | Splitting an IPv4 datagram into fragments when needed |
| Ethernet framing | Link | Encapsulating an IP packet into an Ethernet frame |

These operations are not interchangeable. For example, an HTTP message can be split across multiple TCP segments; each segment is placed in an IP packet; and each IP packet is placed in a frame for each link.

## 10. Error Checking at Each Layer

Several layers have error-checking mechanisms, each with a different protection scope:

| Mechanism | Checking scope | Limitations |
| --- | --- | --- |
| Ethernet FCS (CRC-32) | Frame on an Ethernet link | Does not protect end-to-end across multiple routers; frames are usually dropped on the faulty link |
| IPv4 header checksum | IPv4 header only | Does not check IP payload; IPv6 has no header checksum |
| TCP checksum | TCP header, payload, and IP pseudo-header | Detects transmission errors; not cryptographic authentication |
| UDP checksum | UDP header, payload, and IP pseudo-header (per IPv4/IPv6 rules) | IPv4 allows checksum 0 in certain cases; IPv6 requires it in most cases |
| TLS authentication/integrity | TLS records between two TLS endpoints | Depends on configuration, version, and peer authentication |
| Application checksum/hash | Data per application rules | Meaningful only as computed and verified by the application |

CRC/FCS primarily detects random errors on a single link. TCP/UDP checksums extend coverage between transport endpoints, yet do not prevent intentional tampering like cryptographic MACs or digital signatures. TLS adds authentication and integrity protection at a higher layer when configured properly.

## 11. Reading Packet Captures Layer by Layer

When using Wireshark or tcpdump, a packet capture typically displays nested protocols. Read from the outside in:

1. **Frame:** interface/link type, source/destination MAC, VLAN tag, EtherType.
2. **IP:** version, source/destination IP, TTL/Hop Limit, protocol/next header, length, and fragment fields.
3. **TCP/UDP:** source/destination ports, flags, sequence/ACK, or length/checksum.
4. **Application:** HTTP, DNS, or other protocols if the parser recognizes them and the data is unencrypted.

Example packet:

```text
Ethernet II
  Destination: gateway MAC
  Source:      client host MAC
  Type:        IPv4

Internet Protocol Version 4
  Source:      192.0.2.10
  Destination: 198.51.100.20
  Protocol:    TCP

Transmission Control Protocol
  Source Port:      51514
  Destination Port: 443
  Flags:            SYN
```

This illustrates the start of a TCP connection; there is no HTTP payload because SYN is used to establish the connection. The addresses belong to documentation ranges used for illustration and do not represent a live service.

### 11.1. Host Captures Can Differ From Frames on the Wire

A packet capture on a sending host may occur before the NIC completes checksum or segmentation offload. As a result, tools may report invalid checksums or display a buffer larger than a single segment actually transmitted. On a receiving host, GRO/LRO can coalesce multiple segments before the packet capture sees them.

When exact on-the-wire frames must be verified, understand the capture point, driver, and NIC offload behavior, and consider capturing at a switch mirror port or an independent tap device. Do not conclude there is a network fault solely from a checksum warning in a host-side capture.

### 11.2. Analysis Checklist

- Determine whether the capture is on the sending host, receiving host, or an intermediary device.
- Identify the actual link protocol: Ethernet, Wi-Fi, loopback, tunnel, etc.
- Read the EtherType or equivalent field to identify the upper-layer payload.
- Read the IP addresses and protocol/next-header field.
- Identify ports and TCP/UDP state.
- Check for fragmentation, retransmissions, out-of-order packets, or MTU issues.
- Determine whether the payload is TLS-encrypted before looking for plaintext HTTP/DNS.

## 12. Comprehensive Example: A Packet Crossing Two Networks

Suppose client A on `192.0.2.0/24` sends a packet to server B on `198.51.100.0/24`, passing through router R. Addresses are illustrative only:

| Device / interface | IP | MAC |
| --- | --- | --- |
| Client A | 192.0.2.10 | AA-AA-AA-AA-AA-AA |
| Router R (A side) | 192.0.2.1 | R1-R1-R1-R1-R1-R1 |
| Router R (B side) | 198.51.100.1 | R2-R2-R2-R2-R2-R2 |
| Server B | 198.51.100.20 | BB-BB-BB-BB-BB-BB |

Client A determines that server B is outside its local subnet and sends the first Ethernet frame to router R:

```text
Frame on network A:
  Ethernet source MAC      = AA-AA-AA-AA-AA-AA
  Ethernet destination MAC = R1-R1-R1-R1-R1-R1
  IP source                = 192.0.2.10
  IP destination           = 198.51.100.20
```

Router R receives the frame, processes the Ethernet header, looks up the route for the destination IP, and builds a new frame on network B:

```text
Frame on network B:
  Ethernet source MAC      = R2-R2-R2-R2-R2-R2
  Ethernet destination MAC = BB-BB-BB-BB-BB-BB
  IP source                = 192.0.2.10
  IP destination           = 198.51.100.20
```

In this example without NAT:

- Source/destination MAC addresses change on each link.
- Source/destination IP addresses remain unchanged.
- TTL decrements by one when the router forwards the packet.
- The IPv4 header checksum is updated after TTL changes.
- TCP ports and sequence numbers do not change merely from normal router forwarding.

If NAT, stateful firewalls, tunnels, or proxies are present, other fields may be modified or additionally encapsulated. Thus, real-world analysis requires knowing the path and intermediary devices.

## 13. Common Misconceptions

| Common misconception | Accurate understanding |
| --- | --- |
| "One send creates one TCP segment and one receive reads that exact segment." | TCP is a byte stream; send/read call boundaries are not preserved. |
| "An IP packet and an Ethernet frame are the same thing." | An IP packet is the payload of a link-layer frame on one hop; routers re-encapsulate it into new frames. |
| "Destination MAC is always the server's MAC." | When the server is on another network, the destination MAC on the first frame is typically the default gateway's MAC. |
| "Routers forward the same Ethernet frame across all networks." | Routers process incoming frames, extract the IP packet, and build a new frame on the outgoing interface. |
| "A port is a machine address." | A port identifies a transport service/socket endpoint on a host; IP handles network addressing. |
| "Ethernet FCS protects data end-to-end." | FCS checks frames on the current Ethernet link; frames are rebuilt at every hop. |
| "MSS is the application message size." | MSS limits the TCP payload in a single segment; an application message may be larger and span multiple segments. |
| "IPv4 and IPv6 fragmentation work identically." | IPv4 routers can fragment when conditions allow; IPv6 routers do not fragment packets during forwarding. |
| "If packet capture reports a bad checksum, the network corrupted the packet." | Host-side capture may happen before checksum/segmentation offload completes. |
| "Decapsulation always deletes headers from memory." | It is a logical model; implementations can use buffers and metadata without copying or deleting bytes. |

## 14. Self-Check Questions

**Question 1.** When an HTTP message is sent over TCP/IP/Ethernet, which PDU becomes the payload of the Ethernet frame?

**Answer:** The IP packet. The IP packet contains the TCP segment; the TCP segment carries the HTTP message bytes (or TLS records if HTTPS is used).

**Question 2.** Distinguish a TCP segment, an IP packet, and an Ethernet frame.

**Answer:** A TCP segment is the transport-layer PDU; an IP packet is the Internet-layer PDU carrying the segment; an Ethernet frame is the link-layer PDU carrying the IP packet over an Ethernet hop.

**Question 3.** A client sends a packet to a server on another network. Whose MAC address is typically the destination MAC of the first frame?

**Answer:** The MAC address of the default gateway / next hop on the local link, not the MAC address of the remote server.

**Question 4.** A router forwards a packet from one Ethernet interface to another. Which fields typically change and which typically stay the same if no NAT is present?

**Answer:** The Ethernet header is rebuilt so source/destination MAC addresses change; source/destination IP addresses typically remain unchanged. TTL/Hop Limit decrements by one and the IPv4 header checksum is updated.

**Question 5.** Ethernet MTU is 1500 bytes, IPv4 header is 20 bytes, and TCP header is 20 bytes, with no options. What is the common maximum TCP payload?

**Answer:** 1500 - 20 - 20 = 1460 bytes.

**Question 6.** How many TCP segments might a 5,000-byte application message be sent across?

**Answer:** Potentially multiple segments; the exact count depends on MSS, options, transmission conditions, and how the stack segments data. TCP does not preserve message boundaries.

**Question 7.** Can Ethernet FCS detect errors across an entire path spanning multiple routers?

**Answer:** No. FCS checks the frame of the current Ethernet link; each hop builds a new frame with its own FCS.

**Question 8.** Why do IPv6 routers not fragment packets during forwarding?

**Answer:** By IPv6 design, the source adjusts packet size based on Path MTU Discovery; routers send ICMPv6 Packet Too Big when a packet exceeds the next hop's MTU. Only the source host may create fragments when needed.

## Key Takeaways

**Encapsulation** is the process by which each layer adds headers or trailers to carry control information; **decapsulation** is the process by which the corresponding layer handles that control information at the receiver. PDUs are commonly called application messages/data, TCP segments or UDP datagrams, IP packets, and link-layer frames; at the physical layer, data is represented as bits/symbols/signals.

Remember that a lower layer's payload is typically an upper layer's PDU. MAC addresses move frames over the current link, IP addresses route packets across networks, ports deliver data to sockets, and application protocols define messages. Routers re-encapsulate IP packets into new frames at each hop; MTU, segmentation, and fragmentation determine how data is split. When reading packet captures, work inward from frame to IP, TCP/UDP, and then application, while always accounting for capture point and offload mechanisms.
