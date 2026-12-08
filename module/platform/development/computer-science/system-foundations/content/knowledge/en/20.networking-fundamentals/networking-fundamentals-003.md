# Protocol Layers, the TCP/IP Model, and the Reference Role of OSI

When a browser loads a web page, data passes through many components: the application creates an HTTP request, the transport protocol transfers data between two processes, IP moves packets across networks, Ethernet or Wi-Fi transfers frames over individual links, and network hardware turns bits into signals. Each layer solves a distinct set of problems and provides services to the layer above it.

The OSI model and the TCP/IP suite divide networking systems into layers with clear responsibilities. OSI is a seven-layer reference model; TCP/IP describes the widely deployed Internet protocol suite with a more compact layering. Understanding how the two models relate helps determine whether a fault belongs to the application, transport, routing, data link, or physical transmission medium.

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, this lesson connects networking with operating systems, processes, memory, and computer architecture. Learners will trace an application request through each layer, distinguish MAC addresses, IP addresses, and ports, and understand how encapsulation and decapsulation work as data travels from sender to receiver.

## 1. Why Divide Networks Into Layers?

Transferring data between two applications requires many different functions. Applications need a shared message format; two processes need a way to exchange data; networks need addressing and routing mechanisms; individual links need a way to access the transmission medium; and hardware needs signals to represent bits.

If a single protocol had to solve all of these problems in one monolithic block, changing a network technology would force changes in applications. Layering creates boundaries and contracts:

- Each layer provides services to the layer above it.
- Each layer uses services from the layer below it.
- Peer protocols at the same layer on both ends communicate according to shared rules.
- A technology at one layer can be replaced without redesigning the entire system, provided the required interface and behavior are preserved.

For example, a web application can use HTTP over TCP/IP across Ethernet, Wi-Fi, or a cellular connection. HTTP retains its request and response semantics; lower layers change how data is moved over each type of network.

## 2. The Seven-Layer OSI Reference Model

OSI (Open Systems Interconnection) describes network communication using seven layers, numbered from bottom to top:

| Layer | Name | Primary responsibility | Conceptual / protocol examples |
|---:|---|---|---|
| 7 | Application | Provides network services directly to user applications | HTTP, DNS, SMTP, SSH |
| 6 | Presentation | Data representation, character encoding, format conversion, compression, and cryptographic encoding in OSI layering | ASN.1, data formats, character encodings, encryption/compression functions |
| 5 | Session | Establishes, manages, and terminates sessions; coordinates dialogue and synchronization points | Session/dialogue management in systems requiring these functions |
| 4 | Transport | End-to-end data exchange between processes; segmentation, multiplexing, error and flow control depending on protocol | TCP, UDP, SCTP |
| 3 | Network | Logical addressing and packet forwarding across networks | IPv4, IPv6, ICMP, IP routing |
| 2 | Data Link | Frame transmission over a single link, local addressing, error detection, and medium access control | Ethernet, Wi-Fi MAC, VLAN, PPP |
| 1 | Physical | Bit transmission across a medium via electrical, optical, or radio signals | Copper cable, fiber-optic cable, radio waves, signal characteristics |

You can remember the order from application down to hardware: Application → Presentation → Session → Transport → Network → Data Link → Physical. When receiving data, layers process it in the reverse direction.

```mermaid
flowchart BT
    L1["1. Physical — Signals and bits"] --> L2["2. Data Link — Frames and MAC"]
    L2 --> L3["3. Network — Packets and IP"]
    L3 --> L4["4. Transport — Segments/Datagrams and ports"]
    L4 --> L5["5. Session — Session management"]
    L5 --> L6["6. Presentation — Data representation"]
    L6 --> L7["7. Application — Application protocols"]
```

OSI is a reference model for analysis and design. Not every real-world system has a separate software component corresponding strictly to each layer. Many Internet protocols combine functions of several OSI layers or place functions across different boundaries.

## 3. The TCP/IP Model and Its Relationship to OSI

TCP/IP is the name of the protocol suite underlying the Internet. A common presentation uses four layers:

1. **Application:** protocols and formats used by applications.
2. **Transport:** end-to-end communication between processes, such as TCP and UDP.
3. **Internet:** IP addressing and routing between networks.
4. **Link / Network Access:** frame transmission over a link and physical functions needed to send bits.

In some instructional texts, the Link layer is split into Data Link and Physical to form a five-layer model. This split is convenient when studying Ethernet, Wi-Fi, and transmission signals.

| Four-layer TCP/IP | Roughly corresponding OSI layers | Examples |
|---|---|---|
| Application | Application, Presentation, Session (7–5) | HTTP, DNS, SMTP, SSH, data formats, TLS in functional analysis |
| Transport | Transport (4) | TCP, UDP, SCTP |
| Internet | Network (3) | IPv4, IPv6, ICMP, routing |
| Link / Network Access | Data Link and Physical (2–1) | Ethernet, Wi-Fi, cables, radio waves |

This correspondence is conceptual, not a strict one-to-one mapping. For instance, TLS is typically positioned between the application and TCP in common deployments, yet its security functions can be explained via the Presentation layer in an OSI view. HTTP/3 runs over QUIC on top of UDP; QUIC provides both transport and security functions, so it cannot be assigned strictly to a single OSI layer without oversimplification.

## 4. Role of Each TCP/IP Layer

### Application: Exchange Semantics Between Applications

The application layer defines messages, methods, data fields, and exchange rules understood by programs. For example:

- HTTP defines web requests and responses.
- DNS defines how domain name information is queried and answered.
- SMTP defines how email is transferred between systems.
- SSH provides a protocol for secure remote access and control.
- DHCP helps clients obtain network configuration such as IP address, gateway, and DNS server.

Applications typically invoke socket APIs or networking libraries provided by the operating system. They do not need to construct Ethernet frames or directly drive radio signals.

### Transport: Communication Between Processes

The transport layer uses port numbers to deliver data to the right service or socket on the destination machine. TCP provides a reliable, ordered byte stream with flow control and congestion control. UDP provides datagrams with minimal mechanisms, without protocol-level guarantees for delivery, ordering, or deduplication.

A single machine can simultaneously run a web server, DNS resolver, SSH server, and many other applications. An IP address identifies the destination host or interface at the network layer; transport ports distinguish application endpoints.

### Internet: Addressing and Routing Between Networks

IP provides logical addressing and datagram forwarding across multiple networks. Routers inspect the destination IP address, consult the routing table, and select the next hop. IP is a best-effort protocol: IP itself does not guarantee that packets arrive, arrive in order, or arrive only once.

ICMP supports error reporting and diagnostics, such as Destination Unreachable or Time Exceeded. IPv4 and IPv6 have different address structures and some differing processing rules, yet both serve to move packets across networks.

### Link / Network Access: Transferring Data Over Adjacent Links

The data link layer encapsulates packets into frames for transmission over a specific link. Ethernet and Wi-Fi have their own frame formats, MAC addresses, and medium access rules. In switched Ethernet networks, switches learn MAC addresses and forward frames to the appropriate port within a LAN.

The physical layer transmits bit sequences via electrical, optical, or radio signals. Line rate, modulation scheme, connectors, frequency bands, and signal quality belong to the physical aspects.

## 5. Data Encapsulation and Decapsulation

As data moves from the application down to the network, each layer adds its own control information. This process is called **encapsulation**. Upon receipt, each layer reads and strips off its corresponding control information; that is **decapsulation**.

```mermaid
flowchart TD
    A["Application data"] --> B["TCP header + data"]
    B --> C["IP header + TCP segment"]
    C --> D["Link header + IP packet + trailer"]
    D --> E["Bits / signals on medium"]
    E --> F["Frame at receiver"]
    F --> G["IP packet"]
    G --> H["TCP segment"]
    H --> I["Application data"]
```

Protocol Data Units (PDUs) are commonly named as follows:

| Layer | Common PDU name | Typical information |
|---|---|---|
| Application | Data / Message | Content and structure of the application protocol |
| Transport | TCP segment or UDP datagram | Source/destination ports; TCP sequence/acknowledgment and flags |
| Internet / Network | IP packet or datagram | Source/destination IP, TTL or Hop Limit, protocol/next header |
| Data Link | Frame | Source/destination MAC, payload type, FCS or error-checking info |
| Physical | Bits / symbols | Signals representing data on the medium |

PDU naming is a common convention. Some sources refer to any transport-layer unit as a segment; for UDP, the term datagram is more accurate. At the application layer, a payload may be part of a message, a complete message, or multiple messages depending on the protocol.

### Headers and Trailers

A header contains control information placed before the payload, such as IP source/destination addresses or TCP ports. A trailer is placed after the payload in certain link protocols; Ethernet typically includes a Frame Check Sequence (FCS) to detect frame errors. Not every layer has a trailer.

When an application sends HTTP over TCP/IP/Ethernet, HTTP data becomes the payload of TCP; the TCP segment becomes the payload of the IP packet; and the IP packet becomes the payload of the Ethernet frame. The frame is converted into signals on a wire or radio waves.

## 6. How Do MAC Addresses, IP Addresses, and Ports Differ?

Three types of identifiers often appear in the same connection, solving different problems:

| Identifier | Layer | Scope and purpose | Example |
|---|---|---|---|
| MAC address | Data Link | Interface address on a link/LAN; used to deliver frames to the next hop on the current link | `00:1A:2B:3C:4D:5E` |
| IP address | Network | Logical address used to route packets across networks | `192.0.2.10`, `2001:db8::10` |
| Port number | Transport | Identifies a service/socket endpoint within a machine | TCP port `443`, UDP port `53` |

A MAC address does not replace an IP address. When a machine sends data to a machine on another network, the Ethernet frame typically carries the destination MAC of the default gateway (next hop), while the destination IP remains the address of the final machine. The router receives the frame, strips the old link encapsulation, processes the IP packet, and re-encapsulates the packet into a new frame on the next link.

With IPv4 on a LAN, ARP typically finds the MAC address corresponding to the next hop's IPv4 address. With IPv6, Neighbor Discovery (ND) uses ICMPv6 to perform neighbor discovery. This mechanism shows that link-layer addresses are resolved per link, whereas IP supports routing across multiple networks.

## 7. At Which Layers Do Network Devices Typically Operate?

| Device / function | Typically associated layer | Primary operation |
|---|---|---|
| Repeater, hub | Physical (1) | Regenerates or repeats signals/bits on the medium |
| Ethernet switch | Data Link (2) | Forwards frames based on MAC addresses; VLANs partition logical broadcast domains |
| Router | Network (3) | Forwards IP packets based on routing tables |
| Stateful firewall | Multiple layers, often L3/L4 and above | Enforces policies by address, protocol, port, and connection state |
| Load balancer | L4 or L7 depending on type | Distributes connections by IP/port or inspects application protocol content |
| HTTP proxy | Application (7) | Receives and processes HTTP requests; may authenticate, cache, or forward |

Device layering is simply a way to describe primary functionality. Modern devices can combine multiple functions—for example, a Layer 3 switch both switches frames and routes IP; firewalls can inspect application metadata as well.

## 8. End-to-End Example: Browser Opening an HTTPS Page

Suppose computer A opens `https://www.example.com`. The server's IP address is not yet in the DNS cache. The flow below outlines the general steps; exact details depend on DNS caching, proxies, TLS, HTTP version, and network configuration.

1. **Application:** the browser parses the URL, needs to resolve the hostname, and prepares an HTTP request.
2. **DNS:** the stub resolver sends a DNS query to the configured resolver. The result may be an A or AAAA record; the resolver may answer from cache or perform iterative queries.
3. **Transport:** for HTTPS over HTTP/1.1 or HTTP/2, the browser typically establishes TCP to port 443 and performs a TLS handshake. For HTTP/3, the browser uses QUIC over UDP; QUIC integrates security and transport functions.
4. **Internet:** the IP packet carries machine A's source address and the server's destination address (which may change due to NAT or proxies along the path). Routers forward the packet according to routing tables.
5. **Link:** on the LAN, machine A encapsulates the IP packet into an Ethernet or Wi-Fi frame. If the server is on an external network, the destination MAC of the first frame is typically the MAC of the default gateway.
6. **Physical:** the frame is represented as signals on a cable or radio waves.
7. **At the server:** layers process in reverse order. IP delivers the payload to TCP or UDP accordingly; transport delivers data to the socket; TLS and HTTP process the application content.
8. **Response:** the server sends data back in the reverse direction. The browser receives it, decrypts TLS if used, parses HTTP, and renders the content.

```mermaid
sequenceDiagram
    participant B as Browser
    participant OS as OS / TCP-IP stack
    participant GW as Router / Gateway
    participant S as Web server
    B->>OS: DNS lookup and connection request
    OS->>GW: Frame containing IP packet to server
    GW->>S: Forward across networks
    S-->>GW: Response packet
    GW-->>OS: Frame on machine A's LAN
    OS-->>B: Data via socket
```

Source/destination MAC addresses in frames change on each link. Source/destination IP addresses are usually preserved across routers, except where NAT, tunnels, or proxies alter address visibility. Routers decrement the IPv4 TTL or IPv6 Hop Limit when forwarding. TCP/UDP ports identify transport endpoints and can also be remapped by NAT.

## 9. TCP and UDP at the Transport Layer

Both TCP and UDP use ports to multiplex data to processes, yet they provide different services.

| Characteristic | TCP | UDP |
|---|---|---|
| Transfer model | Byte stream | Datagram |
| Connection setup | Has handshake before normal data exchange | No UDP handshake required |
| Reliability and ordering | Sequence numbers, ACKs, retransmission, and reordering | No delivery or ordering guarantees |
| Flow / congestion control | Built-in mechanisms in TCP | Applications or higher protocols must handle if needed |
| Message boundaries | TCP does not preserve application message boundaries | Each datagram preserves its own boundary |
| Usage examples | HTTP/1.1, HTTP/2, SSH, SMTP | DNS often uses UDP; real-time voice/video; QUIC runs over UDP |

TCP provides a reliable byte stream, not a sequence of bounded messages matching application sends. If an application calls `send()` twice, the receiver may read the data across one or more `recv()` calls with different sizes; the application must define its own message framing.

UDP preserves datagram boundaries but does not automatically retransmit lost packets. Applications using UDP must tolerate packet loss or implement recovery mechanisms if required. QUIC is an example of a protocol built over UDP to provide stream-based reliable delivery with integrated TLS.

## 10. Data Units, MTU, and Segmentation

Each layer has size limits and encapsulation rules. The **MTU (Maximum Transmission Unit)** of a link indicates the maximum payload size that the link can carry in a single frame as defined by that technology. On standard Ethernet, the common IP MTU is 1500 bytes; the Ethernet header/trailer are not counted toward this IP MTU value.

Transport can split application data into multiple segments or datagrams. In TCP, **MSS (Maximum Segment Size)** limits the maximum TCP payload in a segment, typically derived from the path MTU minus IP and TCP headers. If an IP packet exceeds the MTU of the next link, fragmentation issues or sending-size adjustments may arise.

IPv4 supports fragmentation according to protocol rules; routers may fragment packets when permitted and necessary. IPv6 routers do not fragment packets in transit; only the source host may create fragments using the Fragment extension header. Senders typically use Path MTU Discovery to choose an appropriate packet size. Operational practice generally prefers avoiding fragmentation by choosing suitable segment sizes.

Do not confuse:

- **Segmentation:** the transport layer splits data into smaller units suited to the protocol.
- **IP fragmentation:** the IP layer splits a packet into fragments to traverse a link with a smaller MTU (IPv4 supports router fragmentation; in IPv6 only the source fragments).
- **Framing:** the data link layer places a packet into a frame for a specific link.

## 11. Layer-by-Layer Fault Analysis

The layered model helps isolate failures. An application unable to connect may face issues at various layers:

| Symptom | Potentially involved layer | Suggested checks |
|---|---|---|
| Wi-Fi fails to connect or cable shows no link | Physical / Data Link | Check signal, cable, access point, NIC, and link status |
| Machine does not receive IP configuration | Link / Internet configuration | Check DHCP, VLAN, DHCP relay, and interface configuration |
| Has IP but cannot reach gateway | Data Link / Network | Check ARP/ND, subnet mask/prefix, VLAN, and gateway |
| Reaches gateway but not destination network | Network | Check routes, next hop, ACLs, firewall, and ICMP |
| Destination IP reachable but domain does not resolve | Application (DNS) | Check resolver, DNS records, cache, and UDP/TCP port 53 |
| TCP connection times out or resets | Transport or firewall | Check port, listener, handshake, packet filtering, and path |
| TCP connects but HTTPS reports certificate error | Application security / TLS | Check certificate, hostname, system clock, and trust chain |
| HTTP returns 404 or 500 | Application | Check URL, application routes, server logs, and backend |

A layer can depend on the state of lower layers. For example, a DNS timeout might stem from an unresponsive resolver, or from IP routing or firewall rules blocking access. Use multiple tests to distinguish root causes rather than attributing the error solely by protocol name.

## 12. Practical Observation by Layer on Linux

The following commands inspect network configuration and state. Some commands require administrative privileges or additional tool packages.

### Checking Interfaces, Addresses, and Routes

```bash
ip link
ip addr
ip route
ip neigh
```

- `ip link` shows interfaces and link status.
- `ip addr` shows IP addresses and prefixes bound to interfaces.
- `ip route` shows the routing table, including the default route if present.
- `ip neigh` shows the neighbor cache, such as IPv4/ARP or IPv6/ND mappings.

### Checking Connectivity and Name Resolution

```bash
ping -c 4 192.0.2.1
getent hosts www.example.com
dig www.example.com A
```

`ping` uses ICMP Echo to test IP-layer reachability; no response does not necessarily prove a host is down because firewalls may block ICMP. `getent hosts` tests name resolution through the system's Name Service Switch. `dig` sends a DNS query and prints the response.

### Checking Ports and Sockets

```bash
ss -lntup
ss -tn
curl -v https://www.example.com/
```

`ss -lntup` lists listening sockets; `ss -tn` shows TCP connections; `curl -v` reveals connection setup, TLS, and HTTP exchange steps in more detail.

### Observing Packets

```bash
sudo tcpdump -ni any 'host 192.0.2.10'
sudo tcpdump -ni eth0 'tcp port 443'
```

`tcpdump` captures frames/packets seen by interfaces. Interface names and filter syntax should be adjusted to the system. When capturing across host interfaces or path points, packets may appear with incomplete checksums due to checksum offload; this does not necessarily indicate corruption on the wire.

## 13. Windows Equivalents

Windows provides built-in tools to inspect multiple layers:

```powershell
ipconfig /all
route print
arp -a
ping 192.0.2.1
nslookup www.example.com
netstat -ano
Test-NetConnection www.example.com -Port 443
tracert www.example.com
```

`ipconfig /all` displays interface configuration; `route print` views the routing table; `arp -a` views the IPv4 ARP cache; `nslookup` queries DNS; `netstat -ano` lists sockets and PIDs; `Test-NetConnection` tests TCP connectivity to a port; and `tracert` uses TTL/hop limit and ICMP responses to estimate the path. Firewalls may prevent certain hops from responding, so traceroute output does not necessarily list every router.

## 14. Common Misunderstandings When Learning Layered Models

**OSI is a reference model; TCP/IP is the implemented protocol suite.** OSI helps analyze responsibilities; TCP/IP describes actual Internet protocols. Avoid forcing every protocol into a single OSI layer when its functionality spans multiple layers.

**MAC addresses do not travel across the Internet like IP addresses.** Frames are recreated at every routed link. Routers use IP to select the next hop and construct a new frame suited to the next link.

**IP does not guarantee delivery.** IP provides best-effort forwarding. TCP adds reliability and ordering for byte streams; UDP preserves datagrams without automatically guaranteeing delivery.

**Ports are not machine addresses.** IP identifies interfaces/destinations at the network layer; ports identify transport endpoints on a machine. A service may listen on the same port across multiple IP addresses or protocols.

**Encryption does not belong strictly to a single layer.** TLS can be described at the boundary between application and transport in TCP/IP; in the OSI model, some of its functions align closely with Presentation. This is a functional mapping, not a mandatory runtime placement.

**One application connection does not always correspond to one TCP connection.** HTTP/2 can multiplex multiple streams over a single TCP connection; HTTP/3 uses multiple streams inside a single QUIC connection over UDP. Proxies, load balancers, and connection pooling also alter connection counts between components.

## 15. Checklist for Tracing a Network Message

When analyzing a data exchange, answer in order:

- [ ] Which protocol and message format is the application using?
- [ ] Does data traverse TCP, UDP, or another transport protocol?
- [ ] What are the source and destination ports; which process owns the socket?
- [ ] What are the source and destination IPs; which route is chosen?
- [ ] Who is the next hop and what is the destination MAC of the frame on the current link?
- [ ] Is the link technology Ethernet, Wi-Fi, or something else?
- [ ] Does the MTU fit the packet/segment size?
- [ ] If an error occurs, at which layer does the evidence lie, and have lower layers been checked?

## 16. Connecting to Operating Systems and Distributed Systems

An application typically uses the socket API to send and receive data. The kernel manages sockets, buffers, TCP/UDP, IP, routes, and network interfaces; drivers communicate with the NIC; hardware transmits frames over the medium. When a packet arrives, the NIC and kernel process it via receive paths, identify protocols, deliver payload to the matching socket, and wake the process waiting for data.

Layering lets an application communicate across diverse network technologies while keeping its application protocol intact. It also provides clear diagnostic checkpoints: socket and port errors belong to the transport view; route errors to network; MAC/VLAN errors to link; signal errors to physical; and request format errors to application.

In distributed systems, each machine sees only part of the path and can encounter latency, packet loss, network partitions, or device failures. Layering does not eliminate those problems, but it structures responsibilities and provides tools for observation. By tracing the path from application to signal, we can explain how data is encapsulated, addressed, and moved across networks at every stage.
