# Learning Roadmap and Prerequisite IP Knowledge

TCP and UDP are two protocols at the transport layer. They enable programs on different computers to exchange data, yet both rely on IP to move packets across networks to the right destination address. Therefore, before exploring handshakes, ACKs, retransmission, or sockets, you need to understand how IP addresses hosts and forwards packets.

This lesson builds that foundation and lays out a step-by-step roadmap for learning TCP/UDP. You do not need to become a routing specialist before starting; the goal is to understand enough of a packet's path to explain what belongs to IP, what belongs to TCP or UDP, and where to look when a connection fails.

After this lesson, you will be able to:

- Describe the positions of IP, TCP, and UDP in the network stack.
- Read a basic IPv4 address with a CIDR prefix, recognize the default gateway, and understand the role of a router.
- Distinguish IP addresses, transport ports, and sockets.
- Explain why IP does not guarantee packet delivery, ordering, or single delivery.
- Choose a logical learning sequence for approaching TCP, UDP, sockets, and packet analysis.
- Use several common tools to gather initial evidence during network troubleshooting.

## 1. The Big Picture: Data Traversing Layers

An application does not normally create a physical transmission path directly to an application on the remote machine. Data passes through multiple layers, with each layer adding its own control information. This wrapping process is called *encapsulation*.

| Layer (TCP/IP Model) | Role | Example Data or Protocols |
|---|---|---|
| Application | Defines content and exchange rules understood by programs | HTTP, DNS, SSH |
| Transport | Transfers data between processes; identifies ports and delivery behavior | TCP segment, UDP datagram |
| Internet | Addresses hosts and forwards packets across networks | IPv4, IPv6, ICMP |
| Network Access | Transmits frames over a local link such as Ethernet or Wi-Fi | Ethernet frame, Wi-Fi frame |

The sending flow can be visualized as follows:

```text
Application
   │ application data
   ▼
TCP or UDP
   │ TCP segment or UDP datagram
   ▼
IP
   │ IP packet
   ▼
Ethernet or Wi-Fi
   │ frame on the current link
   ▼
Physical / wireless medium
```

At the receiving host, the layers strip away their corresponding control info to pass data up to the application. Common names are *segment* for TCP data, *datagram* for UDP data, *packet* for IP, and *frame* for the link layer. In everyday conversation, all data units are sometimes loosely called "packets," but distinguishing their names makes reading documentation and Wireshark more accurate.

For example, when a browser opens an HTTPS page, application data is passed to TCP (for an HTTPS connection over TCP); TCP breaks the byte stream into segments and attaches source/destination ports; IP attaches source/destination IP addresses; and the link layer creates a frame to send to the next hop on the local network. Routers process the IP part to forward the packet; the old link's frame is replaced with a frame suitable for the next link. The destination host unwraps the layers in reverse order.

Key point to remember: **IP handles moving packets between network addresses; TCP and UDP handle how data is exchanged between processes at the two ends.**

## 2. Prerequisite IP Knowledge

### 2.1. IP Addresses and Network Prefixes

An IP address identifies a network interface so devices can send packets to it. A host can have multiple interfaces and multiple addresses, such as Ethernet, Wi-Fi, VPN, and loopback. Hence, do not assume a host has only one IP address.

The two main address versions are:

- **IPv4:** a 32-bit address, usually written as four decimal numbers separated by dots, e.g., `192.0.2.34`.
- **IPv6:** a 128-bit address, usually written as hexadecimal groups separated by colons, e.g., `2001:db8::34`.

Addresses are often accompanied by a network prefix in CIDR notation. For instance, `192.0.2.34/24` means the first 24 bits identify the network portion; the remaining 8 bits belong to the host portion within that network. In this example, the network address is `192.0.2.0/24`. An address like `192.0.2.80/24` is in the same network, whereas `192.0.3.10/24` is in a different network.

The ranges `192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` are reserved for documentation and examples. They are useful for illustrating configurations without colliding with real public server addresses.

You do not need to perform complex subnet math right away. Practice answering three questions: what is the host's address, what is its network prefix, and is the destination address on the same network or not?

### 2.2. Default Gateway and Routing

When a host sends data to an address on the same local network, it can resolve the destination's link-layer address on that link. When the destination is on another network, the host typically sends the packet to its **default gateway**—the router configured as the default next hop.

The router checks the destination IP address against its routing table to pick the next hop or outgoing interface. On the Internet, a packet may traverse many routers. Each router only needs to decide the next hop based on routing information; it does not need to know whether the application is sending HTTP, DNS, or another program's data.

A simplified path looks like this:

```text
Host A                Network A Router       Network B Router         Host B
192.0.2.34  ───────►  Gateway  ────────────►  Next hop  ─────────────►  203.0.113.20
       IP packet with source and destination addresses forwarded across hops
```

MAC addresses and Ethernet/Wi-Fi frames serve to move data across a single link. IP addresses serve to move packets across networks. As a packet traverses routers, source and destination IP addresses usually stay intact under standard routing, while frame information is recreated on each link. NAT is a special case that can rewrite IP addresses and often ports; you will encounter this concept when inspecting home or enterprise networks.

### 2.3. IP Provides a Best-Effort Service

IP is designed on a *best-effort* model: the network tries to deliver packets, but IP itself does not promise packets are guaranteed to arrive, arrive in order, avoid duplication, or be delivered to the application exactly once. Packets can be dropped due to congestion, link faults, filtering policies, or intermediate devices; different packets can also take different routes.

This is why the transport layer matters. TCP adds mechanisms to deliver a reliable, ordered byte stream to the application. UDP provides a simpler datagram delivery model and lets the application decide whether acknowledgments, retries, or data ordering are needed.

IP also does not create a "dedicated wire" between two applications. TCP maintains connection state at both ends, but that state is maintained in software via information exchanged over a packet-switched network.

### 2.4. TTL, Hop Limit, and MTU

IPv4 has a **TTL (Time To Live)** field; IPv6 has **Hop Limit**. Routers decrement this value when forwarding a packet. When the value hits 0, the packet is discarded. This mechanism prevents packets from circulating endlessly if a routing loop exists. Tools like `traceroute` or `tracert` leverage this behavior to discover hops along the path, though some routers may not respond to probe packets.

**MTU (Maximum Transmission Unit)** is the maximum packet size that can be transmitted over a link without requiring IP-layer fragmentation. If a packet exceeds the path's capability, it may require fragmentation or be dropped with an ICMP notice so the sender adjusts size. IPv4 supports router fragmentation under certain conditions; IPv6 routers do not fragment packets—IPv6 fragmentation is performed by the source node. Path MTU Discovery helps senders determine an appropriate size for the path.

You only need to grasp the concept of MTU at this stage: payload sizes cannot always be increased arbitrarily; MTU issues can cause connections to succeed with small payloads while failing with large ones.

### 2.5. IP Identifies the Upper-Layer Protocol

The IP header indicates which protocol the inner payload belongs to. In IPv4, this field is named `Protocol`; in IPv6, the corresponding field is `Next Header` (which may point to extension headers before reaching TCP or UDP). Common values include:

| Protocol | IP Protocol Number |
|---|---:|
| ICMP | 1 in IPv4 |
| TCP | 6 |
| UDP | 17 |

The IP protocol number is **different from a port number**. The value `6` indicates the IP payload is TCP; it does not mean TCP port 6. Ports only appear at the transport layer.

ICMP supports error reporting and network diagnostics. The standard `ping` command uses ICMP Echo Request/Echo Reply; it does not open a TCP connection or send UDP to a web service. Therefore, a successful ping only shows one form of IP/ICMP exchange works; a failed ping is also insufficient to conclude a server or TCP/UDP service is down because ICMP may be blocked.

## 3. From IP Addresses to Ports and Sockets

An IP address delivers a packet to a host's network interface. Yet one host can run many applications at once. The transport layer uses **ports** to distribute data to the right process socket.

A port is a 16-bit number with values from 0 to 65535. Certain ports are registered or commonly used for services, such as TCP 443 for HTTPS and UDP 53 commonly used for DNS queries. Client-side applications typically receive an *ephemeral port* assigned by the OS when initiating communication.

For example, a client might send data like this:

```text
TCP: 192.0.2.34:53000  ─────►  198.51.100.20:443
     Client IP:ephemeral port   Server IP:HTTPS port
```

A **socket** is the communication endpoint that programs manipulate through an OS API. For TCP, a connection is distinguished by the addresses and ports at both ends plus the protocol. A common way to represent a flow during analysis is the *5-tuple*: protocol, source IP, source port, destination IP, and destination port. This tuple distinguishes multiple flows passing through a host or network device.

Conceptually:

- IP answers "which host/network interface is the destination?"
- Port answers "which service or socket on that host does the data belong to?"
- The Socket API allows programs to bind, listen, accept, connect, send, or receive according to the protocol model.

TCP and UDP share the concept of ports but communicate differently. TCP creates a connection and provides a byte stream; UDP sends independent datagrams without setting up a connection at the UDP layer. Details on the socket lifecycle are covered in advanced sections.

## 4. TCP and UDP Learning Roadmap

Studying in the order below ensures each new concept builds on prior foundations. You can split each stage into one theory session and one hands-on observation session.

| Stage | Topics to Learn | Questions to Answer Yourself |
|---|---|---|
| 1. Packet path | IP address, CIDR, gateway, route, TTL/Hop Limit, MTU | Where does a host send packets bound for another network? What do routers base forwarding decisions on? |
| 2. Ports and sockets | Source/destination ports, ephemeral ports, bind/listen/connect, 5-tuple | How does the OS deliver data to the right application? |
| 3. TCP basics | Connections, three-way handshake, sequence numbers, ACKs, retransmission, closing connections | How does TCP establish state and recover lost data? |
| 4. TCP control | Byte stream, receive window, flow control, congestion control, timeouts | How does TCP protect the receiver's buffer and react to congestion? |
| 5. UDP basics | Datagrams, message boundaries, checksum, multicast/broadcast in appropriate scopes | How does an application know where a UDP message ends and handle packet loss itself? |
| 6. Applications and tools | DNS, DHCP from a network view, HTTP, QUIC, Wireshark, tcpdump | What observations show whether an issue is in name resolution, IP, TCP, or the application? |

### Stage 1: Grasp the IP Packet Path

Start by viewing your host's IP address, finding the default gateway, and checking the routing table. Next, use `ping` to understand ICMP replies and `tracert`/`traceroute` to inspect hops. When reading results, remember intermediate devices may filter or drop probe packets; the displayed path is not always complete.

### Stage 2: Understand Ports and Sockets

Observe a service listening on a host. Distinguish local address from remote address, local port from remote port, and listening state from connected state. Then learn common socket operations: `bind` attaches a socket to a local address/port, `listen` waits for TCP connections, `accept` receives a new connection, `connect` initiates an outbound connection, and `send`/`recv` exchange data.

### Stage 3: Learn TCP as a Reliable Byte Stream

TCP begins with a three-way handshake: SYN, SYN-ACK, and ACK. Once established, both ends use sequence numbers and ACKs to track data; unacknowledged data can be retransmitted. TCP delivers ordered data to the application as a **byte stream**, without preserving boundaries of individual program `send` calls.

Study these two frequently confused mechanisms separately:

- **Flow control** regulates the sender's data volume based on the receiver's acceptance capacity and buffer space.
- **Congestion control** regulates sending speed in response to network congestion conditions.

ACKs and retransmission contribute to reliability; they do not mean TCP can guarantee the destination application has processed or durably stored the data. Applications still need business-level acknowledgment rules if they must confirm an operation completed.

### Stage 4: Learn UDP as a Lightweight Datagram Protocol

UDP sends individual datagrams and preserves message boundaries at the receiver. UDP does not natively perform a handshake, guarantee delivery, ordering, or retransmission, and has no built-in flow control or congestion control equivalent to TCP. Applications can add these mechanisms if the problem demands them.

UDP often fits when an application needs independent datagrams, tolerates partial data loss, or controls recovery itself, such as certain voice streams, online games, DNS queries, and real-time protocols. However, using UDP does not automatically make an application faster: the application may still need handshakes, encryption, acknowledgments, and retransmissions at a higher layer.

QUIC is an important example: it runs over UDP yet provides many transport functions itself, such as connection setup, encryption, reliable delivery, and congestion control. Hence, seeing UDP in a packet capture does not mean the application uses an "unreliable" protocol across the entire stack.

### Stage 5: Connect Knowledge with Packet Analysis

Once you understand IP headers, ports, and TCP/UDP behavior, open a capture in Wireshark. Start by filtering packets by protocol, then narrow down by address, port, and TCP flags. Do not try to read every field at first; ask one concrete question per observation, such as "did the client send SYN?" or "was a UDP datagram sent to the DNS port?"

## 5. Foundational Tools for Self-Observation

The following commands help inspect configuration and gather initial evidence. Command names may differ across Windows, Linux, and macOS.

| Goal | Windows | Linux/macOS or Common Tools |
|---|---|---|
| View IP configuration | `ipconfig /all` | `ip addr` (Linux), Network Settings, or `ifconfig` depending on system |
| View routing table | `route print` | `ip route` (Linux), `netstat -rn` |
| Test ICMP response | `ping <address>` | `ping <address>` |
| View network hops | `tracert <domain>` | `traceroute <domain>` |
| Query DNS | `nslookup <domain>` | `dig <domain>` or `nslookup` |
| View sockets/connections | `netstat -ano` | `ss -lntup` or `netstat -an` |
| Test a TCP port | `Test-NetConnection <host> -Port 443` in PowerShell | `nc -vz <host> 443` if netcat is available |
| Capture and analyze packets | Wireshark | Wireshark or `tcpdump -ni any 'tcp or udp'` on Linux |

Wireshark provides useful display filters when starting out:

| Filter | Meaning |
|---|---|
| `ip` or `ipv6` | View only IPv4 or IPv6 packets |
| `tcp` | View only TCP segments |
| `udp` | View only UDP datagrams |
| `tcp.port == 443` | TCP with source or destination port equal to 443 |
| `udp.port == 53` | UDP with source or destination port equal to 53 |
| `tcp.flags.syn == 1` | TCP segments with the SYN flag set |
| `icmp` or `icmpv6` | View corresponding ICMP messages |

A few limitations to keep in mind when reading output:

- `ping` tests ICMP, not a TCP or UDP port directly.
- `Test-NetConnection -Port` and `nc -vz` as used above test TCP connectivity; they do not prove a UDP service is running.
- `netstat` or `ss` shows sockets on the observed host; they do not show the full state on the remote host.
- Captures only see packets passing through the capture interface and point. NAT, firewalls, VPNs, NIC offloading, and encryption can complicate interpretation.

## 6. Suggested Hands-On Exercises

You can run the following exercises on your own machine or in an authorized lab environment.

1. **Explore IP configuration:** run `ipconfig /all` or `ip addr`, note the address, network prefix, DNS, and default gateway. Identify which address belongs to loopback and which belongs to an active network interface.
2. **Observe the path:** ping the gateway, then ping an off-network address and run `tracert`/`traceroute`. Explain why ping output is insufficient to conclude a web service is running.
3. **Find a TCP connection:** open an HTTPS page and view the connection in `netstat`/`ss` or Wireshark. Identify source/destination IP, ephemeral/service port, and the SYN, SYN-ACK, ACK steps if capture started early enough.
4. **Compare TCP and UDP:** in Wireshark, filter `tcp` and `udp` in turn. Observe headers, ports, and how each datagram/segment appears. For UDP, use an application or local UDP echo lab to observe each send creating a separate datagram.
5. **Formulate hypotheses on errors:** if a domain does not resolve, check DNS; if no suitable route exists, check IP/gateway config; if TCP cannot complete the handshake, check address, port, and filtering policies; if the connection establishes but the application fails, inspect logs and the application-layer protocol.

During practice, record the question, command or filter used, observed output, and conclusions you can draw. Clearly distinguish what has been proven from what remains a hypothesis.

## 7. Common Misconceptions

- **"IP guarantees packets reach the destination."** False. IP is a best-effort service; TCP or application logic can add recovery mechanisms.
- **"Port 6 is TCP."** False. `6` is TCP's protocol number in the IPv4 header; ports are separate fields in TCP/UDP headers.
- **"TCP sends each message just as the application calls send."** False. TCP provides a byte stream; one write can be read across multiple reads and multiple writes can be read combined together.
- **"UDP is always faster than TCP."** That cannot be concluded. UDP has fewer built-in features, but actual performance depends on the application, network, and mechanisms the application must add itself.
- **"If ping works, the service port must be open."** False. ICMP and TCP/UDP are different protocols; you must check the service's actual protocol and port.
- **"Not seeing packets in a capture means no packets were sent."** Not necessarily. You might be capturing on the wrong interface, starting too late, using the wrong filter, or packets may not traverse that capture point.

## 8. Readiness Check

Before moving on to in-depth lessons on TCP and UDP, check whether you can:

- [ ] Explain how application data is encapsulated through the transport layer, IP, and the link layer.
- [ ] Read an IPv4 address with a `/24` prefix and determine whether two addresses are in the same network.
- [ ] State the role of the default gateway and routers when the destination is outside the local network.
- [ ] Explain why IP does not guarantee packet delivery or ordering.
- [ ] Distinguish an IP address, port, socket, and the 5-tuple of a network flow.
- [ ] Explain that `ping` tests ICMP and why it does not replace TCP/UDP checks.
- [ ] Locate a TCP connection or UDP datagram in Wireshark using an appropriate filter.

If you are unsure about any item, revisit the corresponding section and complete the hands-on exercise before diving into TCP internals. Once IP and port fundamentals are clear, handshakes, ACKs, retransmission, flow control, congestion control, and sockets will connect naturally into a unified picture.

## Key Terms to Remember

| Term | Brief Meaning |
|---|---|
| IP address | Address of a network interface at the Internet layer |
| CIDR prefix | Number of bits defining the network portion of an address |
| Default gateway | Default router receiving packets bound for other networks |
| Route | Rule selecting the next hop or interface for forwarding packets |
| TTL / Hop Limit | Limit on how many hops a packet can traverse |
| MTU | Maximum packet size on a link per that link's rules |
| Port | Number identifying a transport endpoint on a host |
| Socket | Communication endpoint used by an application via the OS |
| Segment | Data unit of TCP |
| Datagram | Independent data unit of UDP |
| 5-tuple | Protocol, source IP, source port, destination IP, and destination port |
