# Packet Journey Between Two Processes Across Multiple Network Devices

When an application sends data to an application running on another machine, the data must pass through multiple operating system layers and multiple network devices. The sending process works only with sockets and application data; it does not directly choose every cable or MAC address along the entire route. The operating system encapsulates data according to protocols, the network card transmits signals onto the medium, switches forward frames inside the local network, and routers forward IP packets between networks. At the other end, the operating system receives the data, strips off the encapsulation layers, and delivers the contents to the destination process's socket.

This lesson traces a connection from the moment a sending process calls a socket API until the receiving process reads the data. Along that journey, we distinguish the roles of processes, ports, IP addresses, MAC addresses, switches, routers, DNS, TCP, and UDP, and understand why MAC addresses change hop by hop while IP addresses typically remain unchanged end-to-end.

## 1. Context: Two Processes on Different Networks

Suppose a client machine runs a browser process and a server machine runs a process providing an HTTPS service. For clarity, we use documentation-reserved address ranges:

- Client: IP `192.0.2.10/24`, ephemeral TCP port `51514`.
- Client network default gateway: `192.0.2.1`.
- Server: IP `198.51.100.20/24`, TCP service port `443`.
- Switches and routers sit between the two networks; the example draws a simplified intermediate router.

These addresses are illustrative only and are not reachable servers on the Internet. The IP address identifies the network interface at the Internet layer; the TCP port identifies the transport endpoint used by the operating system to deliver data to the socket. A TCP connection is typically identified by the 4-tuple (source IP address, source port, destination IP address, destination port) plus transport protocol.

```mermaid
flowchart LR
  subgraph LAN_A["Client network"]
    P1["Sending process"] --> OS1["Socket and TCP/IP"]
    OS1 --> NIC1["Client NIC"]
    NIC1 --> SW1["Switch"]
  end
  SW1 --> R1["Router / default gateway"]
  R1 --> R2["Intermediate network router"]
  R2 --> SW2["Server network switch"]
  subgraph LAN_B["Server network"]
    NIC2["Server NIC"] --> OS2["IP / TCP and socket"]
    OS2 --> P2["Receiving process"]
  end
  SW2 --> NIC2
```

A real-world Internet route may pass through many routers, provider networks, load balancers, firewalls, or NAT systems. The path from client to server may also differ from the return path.

## 2. The Process Starts Sending Data via a Socket

Applications typically use the socket API to communicate over a network. With TCP, the server creates a socket, binds it to an appropriate address/port, and calls `listen()` to wait for connections. The client creates a socket and calls `connect()` to the IP address and service port. When resolving a domain name, the application or system library may query DNS to find the IP address before connecting.

A typical sequence of operations:

1. The server creates a TCP socket and listens on port 443.
2. The client determines the server's IP address, directly or via DNS.
3. The client calls `connect()`; the OS selects a source address and an appropriate ephemeral port.
4. TCP performs the three-way handshake to establish the connection.
5. The application sends data via `send()` or `write()`; the receiver reads data via `recv()` or `read()`.

The application interacts with a TCP byte stream. One `write()` call does not necessarily correspond to one TCP segment or one IP packet. The OS may coalesce multiple writes, split data into multiple segments, or coordinate with NIC offload features. TCP preserves byte order, yet does not preserve application-defined message boundaries.

With UDP, the application sends individual datagrams using `sendto()` or an equivalent API. UDP requires no prior connection setup and does not automatically guarantee delivery, ordering, or retransmission. Applications using UDP must implement those requirements themselves if needed.

## 3. DNS Resolves the IP Address Before Sending

Users typically enter a name like `service.example` rather than memorizing IP addresses. DNS is the system that resolves names into address records and other information. An application may retrieve results from a cache, the OS resolver, or by querying a configured DNS resolver.

DNS is a lookup step to locate the destination, not a device forwarding application data. Once the IP address is obtained, IP packets are routed based on that address. DNS responses may contain multiple IPv4/IPv6 addresses; applications and operating systems may try or choose addresses according to their own policies.

If DNS fails, the application cannot find the address to initiate a connection even if the IP path to the server is healthy. Conversely, successful DNS resolution does not prove the server is listening or that the network path is unblocked.

## 4. The TCP Handshake Establishes the End-to-End Connection

Before exchanging application data over TCP, both endpoints typically perform a three-way handshake:

```mermaid
sequenceDiagram
  participant C as Client
  participant S as Server
  C->>S: SYN (seq = x)
  S->>C: SYN-ACK (seq = y, ack = x+1)
  C->>S: ACK (ack = y+1)
  Note over C,S: TCP connection established
  C->>S: Application data
  S-->>C: ACK confirming received bytes
```

- **SYN:** the client proposes opening a connection and sends its initial sequence number.
- **SYN-ACK:** the server acknowledges the request and sends its own initial sequence number.
- **ACK:** the client acknowledges the server's response.

The handshake also negotiates or exchanges parameters such as MSS and receive window. Once established, TCP numbers bytes, acknowledges received data, and retransmits when loss is detected. Flow control prevents the sender from overflowing the receiver's buffer; congestion control adjusts sending rate according to network conditions.

TCP is an end-to-end protocol between two sockets. Ordinary routers forward IP packets without participating in acknowledging individual TCP bytes.

## 5. Encapsulating Data Through the Layers

When the sending process writes data to a socket, the OS passes the data down the protocol stack. Each layer adds its own control information; at the receiver, corresponding layers strip that information off.

| Component | Carried data | Role |
|---|---|---|
| Application data | HTTP request, payload, or application message | Meaning exchanged by applications |
| TCP segment or UDP datagram | Transport header and application data | Source/destination ports; TCP also includes sequence numbers, ACK, window, and control flags |
| IP packet (datagram) | IP header and transport data | Source/destination IP addresses, TTL or Hop Limit, fragmentation info, and next protocol |
| Link-layer frame | Link header/trailer and IP packet | Link-layer addresses for the current hop, payload type, and frame error checking depending on technology |
| Signals on the medium | Bits encoded as electrical, optical, or radio signals | Transmits data across copper cable, optical fiber, or radio waves |

```text
+---------------------------+
| Ethernet frame            |
|  +----------------------+ |
|  | IP packet            | |
|  |  +-----------------+ | |
|  |  | TCP segment     | | |
|  |  |  +------------+ | | |
|  |  |  | App data   | | | |
|  |  |  +------------+ | | |
|  |  +-----------------+ | |
|  +----------------------+ |
+---------------------------+
```

The term "packet" is sometimes used loosely in conversation. When precision matters, specify whether you mean a link-layer frame, IP packet, TCP segment, or UDP datagram. These units nest inside one another during encapsulation, yet do not necessarily have a strict one-to-one mapping on every send.

## 6. The Sender Finds the Next Hop

The client knows the destination IP is `198.51.100.20`, but before sending a frame it must determine which outgoing interface the IP packet should use and who the next device on the link is. The OS looks up its routing table to choose the matching route by destination address, prefix length, metric, and other routing rules.

In our example, the client has address `192.0.2.10/24`. The server's address is not in `192.0.2.0/24`, so the client sends the packet to default gateway `192.0.2.1`. The default gateway is the router enabling the client to reach networks outside the local network.

The client must know the link-layer address of the router on the LAN. On IPv4 Ethernet, it uses ARP to ask for the MAC address corresponding to IP `192.0.2.1`. If an entry already exists in the neighbor cache, it can be used immediately without re-querying. On IPv6, Neighbor Discovery (NDP) over ICMPv6 replaces ARP.

Key takeaway: the client needs the MAC of the **next hop** on the local link, not the MAC of the remote server. MAC addresses are not routed across the Internet like IP addresses.

## 7. The Switch Forwards Frames Within the Local Network

Once it has the default gateway's MAC, the client builds an Ethernet frame. In our example:

- Source MAC: MAC of the client NIC.
- Destination MAC: MAC of the router interface connected to the client LAN.
- Payload: IP packet with source IP `192.0.2.10` and destination IP `198.51.100.20`.

A Layer 2 switch reads the source MAC to learn which port that MAC resides on, then checks its MAC/CAM table to find the outgoing port for the destination MAC. If the outgoing port is known, the switch forwards the frame to that port. If the destination MAC is unknown, the switch may flood the frame within the VLAN, excluding the ingress port, to locate the destination device. The switch also handles broadcasts within the corresponding broadcast domain.

An ordinary switch does not alter source or destination IP addresses. It moves frames within the same link-layer domain. VLANs can divide one physical switch infrastructure into multiple logical broadcast domains; moving from one VLAN to another requires Layer 3 routing.

If sender and receiver are on the same subnet, the switch can forward frames directly to the receiver's MAC. When the two machines are on different IP networks as in this example, the first frame is sent to the router's MAC.

## 8. Routers Forward IP Packets Hop by Hop

When the frame arrives at the router, the router checks the frame and extracts the inner IP packet. The router does not forward the incoming Ethernet frame unchanged onto the next network. Instead, it processes the IP packet:

1. Checks the IP header and forwarding conditions.
2. Decrements IPv4 TTL or IPv6 Hop Limit.
3. Consults the routing table to determine the next hop and outgoing interface.
4. Resolves the link-layer address of the next hop on the next network if needed.
5. Encapsulates the IP packet into a new frame suited to the outgoing link and transmits it.

Because routers build a new frame on each hop, source and destination MAC addresses typically change after crossing each router. Source and destination IP addresses generally stay intact from sender to receiver, unless NAT, tunnels, or other address translation mechanisms intervene.

```mermaid
flowchart LR
  A["Client"] -->|"Frame A: Client MAC → Router 1 MAC"| R1["Router 1"]
  R1 -->|"Frame B: Router 1 MAC → Router 2 MAC"| R2["Router 2"]
  R2 -->|"Frame C: Router 2 MAC → Server MAC"| B["Server"]
  A -.->|"Packet source/dest IPs usually remain unchanged"| B
```

Each router makes independent forwarding decisions based on its routing table. The return route may differ from the outbound route due to routing policies, load balancing, or network topology. If TTL/Hop Limit reaches 0, the router drops the packet; with IPv4, the device can typically send ICMP Time Exceeded back to the source.

Routers generally operate at the network layer, while ordinary Ethernet switches operate at the data link layer. Multi-function devices can perform both roles, so distinguish them by the function being performed rather than solely by device name.

## 9. NAT and Firewalls Can Affect the Journey

In many home and enterprise networks, an edge router performs NAT (Network Address Translation). For instance, multiple machines with private IP addresses may share one public IPv4 address. With port-translating NAT (NAPT/PAT), the edge device may rewrite both source IP and source port while updating related checksums.

Illustration:

| Location | Source IP:port | Destination IP:port |
|---|---|---|
| Before NAT | `192.0.2.10:51514` | `198.51.100.20:443` |
| Example after NAT | `203.0.113.5:62001` | `198.51.100.20:443` |

`203.0.113.5` also belongs to a documentation-reserved range. The example simply illustrates NAT rewriting source address and port. NAT devices maintain mapping state to translate returning response packets back to the right internal machine.

Firewalls may filter by address, port, protocol, connection state, or application rules. A packet with a valid route can still be dropped by a firewall. Load balancers or proxies may terminate a TCP connection at one point and initiate a new connection to backend servers; in that case there are two separate transport connections rather than a single continuous end-to-end TCP connection.

## 10. The Server Receives the Frame and Delivers Data to the Right Process

When a frame reaches the server's NIC, the card validates the frame and transfers data into memory via DMA set up by the driver. The OS processes received data, typically combining interrupts and polling mechanisms such as NAPI on Linux for efficient handling under high traffic.

High-level receive flow:

1. The NIC receives the frame and notifies the OS via hardware/driver mechanisms.
2. The OS inspects and strips the link-layer header.
3. IP processes the packet, verifies the destination address, and passes payload up to the transport protocol.
4. TCP validates the segment, processes sequence numbers, ACKs, and retransmissions if needed, and places bytes into the socket's receive buffer.
5. The OS locates the matching socket using protocol, IP addresses, and ports; for TCP, connection state is also matched.
6. The waiting process reads bytes via `recv()` or `read()`.

On a TCP server, a listening socket accepts incoming connection requests. After a successful handshake, `accept()` returns a dedicated connected socket for exchanging data with that client. Many connections can share service port 443 because each connection has its own 4-tuple of source/destination addresses and ports.

If data is protected by TLS, the TLS layer inside the process or application library handles encryption/decryption after TCP delivers the data. IP and routers do not need to understand HTTP contents inside TLS; they primarily handle network and transport info required for forwarding.

## 11. TCP and UDP Share the Network Path Yet Provide Different Services

IP provides best-effort delivery: the network tries to move packets to their destination, yet IP itself does not guarantee that packets arrive, arrive in order, or arrive only once. TCP and UDP layer two different transport services over IP.

| Characteristic | TCP | UDP |
|---|---|---|
| Pre-send setup | Connection handshake | No handshake needed |
| Data unit | Byte stream | Datagram |
| Reliability | ACKs, retransmission, and ordered byte delivery | No built-in delivery or ordering guarantees |
| Flow / congestion control | Built-in mechanisms | Application or upper protocol handles if needed |
| Use cases | HTTPS, SSH, file transfer, many application protocols | DNS commonly uses UDP, real-time voice/video, newer transport protocols |

UDP does not mean data is always faster than TCP. Applications using UDP may need to build acknowledgments, retransmissions, rate control, or packet-loss handling themselves. TCP can also achieve high throughput when properly configured and used.

## 12. MTU, Fragmentation, and Data Sizing

Every link has a maximum frame or network-layer payload size it can carry. **MTU (Maximum Transmission Unit)** generally refers to the maximum size of an IP packet that can traverse a link without special handling. Standard Ethernet typically has a 1500-byte IP MTU, though actual configuration can vary due to jumbo frames, tunnels, or link technologies.

TCP typically chooses MSS (Maximum Segment Size) so TCP data fits within the path MTU after subtracting IP and TCP headers. If a path has a smaller MTU than expected, oversized packets may be dropped or handled via fragmentation or Path MTU Discovery depending on IP version and configuration.

- IPv4 supports IP fragmentation, though many networks set the DF flag and use Path MTU Discovery to avoid router fragmentation.
- IPv6 routers do not fragment packets along the path; senders adjust size after receiving ICMPv6 Packet Too Big notifications.
- Tunnels and VPNs add headers, shrinking the remaining data space within the effective MTU.

MTU problems can manifest subtly: a TCP handshake succeeds and small payloads pass, yet large file transfers or responses stall. Thus, testing connectivity with a single small packet is not enough to conclude all data sizes work.

## 13. Observing the Journey With Tools

When troubleshooting, inspect layer by layer from sender to receiver rather than immediately concluding "the network is broken."

| Tool | What can be observed |
|---|---|
| `ip addr` | IP addresses and interface states |
| `ip route` or `ip route get <IP>` | Routing table and selected route to a destination |
| `ip neigh` | Neighbor cache, e.g., next-hop IP-to-MAC mappings |
| `ss -tn` or `ss -lun` | TCP/UDP sockets and connection states |
| `ping` | ICMP Echo reachability if not blocked |
| `traceroute` or `tracepath` | Partial view of routers along the path, depending on ICMP/UDP responses |
| `tcpdump` or Wireshark | Frames/packets, addresses, ports, TCP flags, timestamps, and retransmissions |
| `ethtool` | NIC link state, speed, and statistics |

Linux examples:

```bash
# View addresses and selected route
ip addr
ip route get 198.51.100.20

# View neighbor mappings on the local network
ip neigh

# View active TCP sockets
ss -tn

# Capture packets on an interface (requires appropriate privileges)
sudo tcpdump -ni eth0 'host 198.51.100.20 and tcp port 443'
```

A failed `ping` does not necessarily prove a server is unreachable: ICMP may be filtered while TCP 443 is allowed. Similarly, `traceroute` missing hops may simply mean routers do not send TTL-exceeded replies. Combine multiple observations and inspect both ends.

When reading captures, remember that NIC offloads such as TSO/GSO/GRO can make packets captured on the sender or receiver look larger than the units actually transmitted on the wire. Checksums may also appear incomplete in host captures before the NIC computes them. This does not necessarily indicate transmission corruption.

## 14. Common Points of Confusion

- **IP and MAC addresses have different scopes:** IP identifies interfaces at the network layer and is used by routers for routing; MAC moves frames across the local link.
- **Destination MAC is not always the server's MAC:** if the server is on another network, the first frame targets the default gateway's MAC.
- **Switches and routers do not do the same job:** Layer 2 switches forward frames by MAC within a link domain; routers forward packets by IP across networks.
- **A port is not a physical port:** a TCP/UDP port is a logical number in the transport header used by the OS to dispatch data to sockets.
- **One write is not one packet:** TCP is a byte stream; segmentation and coalescing are decided by the network stack and NIC.
- **Paths are not necessarily symmetric:** routers may choose a different return route than the outbound route.
- **Reaching a destination IP does not mean a service exists:** the server must have a process listening on the right address/port, and firewalls must permit the connection.
- **Moving packets across the network does not mean the application understands the data:** application protocols, TLS, formatting, and session state must still align.

## 15. Tracing a Connection Exercise

A client `192.0.2.10` opens a TCP connection to `198.51.100.20:443`. The selected ephemeral port is `51514`. Client and server sit on two different networks.

Trace the journey:

1. The client process calls `connect()`; TCP handshakes with the server.
2. The process writes data; TCP encapsulates bytes into segments and IP creates a packet with source `192.0.2.10`, destination `198.51.100.20`.
3. The routing table indicates the destination is on another network, so the client selects gateway `192.0.2.1`.
4. ARP resolves the gateway's MAC; the NIC transmits an Ethernet frame whose destination MAC is the gateway and whose payload is the IP packet bound for the server.
5. The switch forwards the frame to the router. The router strips the old frame, decrements TTL, looks up the route, and builds a new frame on the next link.
6. If an edge router performs NAT, source address/port may be translated. Subsequent routers continue forwarding the packet by IP.
7. The router near the server's network resolves the server's MAC via ARP or NDP, wraps the packet in the final frame, and sends it through the switch to the server's NIC.
8. The server OS strips header layers, TCP places bytes into the connected socket's receive buffer, and the process reads the data.

**Reasoning question:** if a capture on the client shows the gateway's MAC as the destination MAC, while a capture on the server network shows the server's MAC as the destination MAC, is that contradictory? No. Each frame carries link-layer addresses only for its current hop. The packet's destination IP continues pointing toward the server along a normal route, unless address translation or additional encapsulation occurs.

## 16. Key Takeaways

A message traveling from one process to another passes through many processing layers. Sockets connect applications to TCP or UDP; transport protocols use ports to deliver data; IP moves packets across networks; Ethernet or another link technology moves frames to the next hop. Switches forward frames inside the local network, while routers select paths and re-encapsulate packets on every link. At the receiver, the OS strips encapsulation layers and delivers data to the right socket.

When analyzing a connection, ask in sequence: did the process send the right data, are the socket and port right, did DNS resolve, which next hop did IP routing choose, did neighbor resolution succeed, did switches/routers/firewalls forward it, and did the receiving process read the data? Thinking hop by hop and layer by layer isolates faults accurately.

## Self-Check Questions

1. Why does a client on a different network need the MAC of the gateway instead of the MAC of the destination server?
2. When a packet passes through a router, which fields of the link-layer frame are recreated?
3. Why do IP addresses generally stay the same across multiple routers while MAC addresses change on every hop?
4. Which fields can NAT modify in an IPv4 connection using TCP?
5. Which mechanisms does TCP provide that IP does not guarantee?
6. Why does one `write()` call not necessarily create a single separate TCP segment?
7. If a connection works for small data yet stalls when transferring large data, how might MTU be involved?
