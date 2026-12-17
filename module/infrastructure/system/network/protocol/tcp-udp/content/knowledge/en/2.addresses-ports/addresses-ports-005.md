# Address Tuples Identifying Flows and Connections

## Lesson Objectives

After this lesson, you will be able to:

- Distinguish the roles of IP addresses, port numbers, and link-layer addresses.
- Read an endpoint and analyze the five components (5-tuple) of a network flow.
- Explain how TCP distinguishes multiple connections arriving at the same service port.
- Distinguish listening sockets, connected sockets, and how UDP is identified when there is no connection at the transport layer.
- Recognize the impact of ephemeral ports, wildcard addresses, NAT, and firewalls when troubleshooting.

## 1. Why Are Multiple Address Types Needed?

A packet traverses multiple network layers. Each layer uses its own identifying information to bring data to the right place:

~~~mermaid
flowchart TD
    A[Application: data and services]
    T[Transport layer: source and destination ports]
    I[Internet layer: source and destination IP addresses]
    L[Link layer: MAC addresses per hop]
    A --> T --> I --> L
~~~

- **IP addresses** identify a network interface at the Internet layer to route packets between networks. IPv4 uses 32-bit addresses; IPv6 uses 128-bit addresses.
- **Port numbers** identify the communication point of an application or service within a transport-layer protocol on the receiving host.
- **MAC addresses** are used to forward frames over a local network link. The destination MAC address usually changes at each hop as an IP packet passes through routers.

Therefore, the IP brings the packet to the right network interface, while the port helps the operating system deliver the data to the right socket. Knowing only the destination IP is not enough to distinguish a web server, a DNS server, and other applications running on the same machine.

An IP address is also not necessarily a permanent identifier of a physical machine. One machine can have multiple interfaces and multiple addresses; an address can be dynamically assigned, be a private address in an internal network, or be mapped via NAT when going out to the Internet.

## 2. Port Numbers and Endpoints

A TCP or UDP port number is 16 bits long, so it has values from 0 to 65535. A port is evaluated within the scope of a protocol: `TCP/53` and `UDP/53` are two different communication points, even though both carry the number 53. Port 0 is reserved for special purposes and is not a normal service port.

Port ranges are commonly classified by IANA as follows:

| Range | Name | Common Usage |
|---|---|---|
| 0–1023 | System / well-known ports | Common services such as HTTP `TCP/80`, HTTPS `TCP/443`, and DNS `UDP` or `TCP/53`. |
| 1024–49151 | User / registered ports | Applications and services registered or configured for use. |
| 49152–65535 | Dynamic / private ports | Commonly used as ephemeral ports for the connection initiator. |

The operating system usually chooses an **ephemeral port** for a client application when the application opens an outbound connection. The actual ephemeral port range can be configured by the operating system and network policy; do not assume every host always picks only from a single fixed range.

A transport-layer **endpoint** can be described by the triple:

`(IP address, port number, protocol)`

For example:

- `192.0.2.10:443/TCP` is an IPv4 endpoint using TCP on port 443.
- `192.0.2.10:53/UDP` is an endpoint on the same IP address but using UDP and port 53.
- `[2001:db8::10]:443/TCP` is how an IPv6 endpoint is written; the square brackets separate the IPv6 address containing colons from the port part.

The addresses `127.0.0.1` (IPv4) and `::1` (IPv6) are loopback addresses, used for a process to communicate with a service on the same host. They do not represent an address routable to another machine on the network.

## 3. The Five-Tuple Identifying a Flow

When analyzing packets or network logs, a **5-tuple** is commonly used to describe a communication flow:

1. Source IP address
2. Source port
3. Destination IP address
4. Destination port
5. Transport-layer protocol (TCP or UDP)

Example of a client opening an HTTPS connection:

| Component | Example Value |
|---|---|
| Source IP | `192.0.2.25` |
| Source port | `53014` |
| Destination IP | `198.51.100.20` |
| Destination port | `443` |
| Protocol | `TCP` |

The outbound direction can be written concisely as:

`TCP 192.0.2.25:53014 → 198.51.100.20:443`

The server replies in the reverse direction:

`TCP 198.51.100.20:443 → 192.0.2.25:53014`

The reverse direction has the same two endpoints, with source and destination positions swapped. When analyzing traffic, clearly identify which packet direction you are observing. A monitoring system may store the two directions as two separate flows or normalize them into one bidirectional session.

The 5-tuple is useful because a single server IP address and a single service port can serve multiple simultaneous flows. For example, two clients both access `198.51.100.20:443` while using source ports `53014` and `53015`, respectively; the two connections have different 5-tuples, and the operating system can deliver data to the corresponding socket.

**No single port number uniquely identifies a connection across the entire network.** To distinguish flows, you must examine the addresses on both ends, the ports on both ends, and the protocol.

## 4. TCP Uses Socket Pairs to Distinguish Connections

With TCP, a connection is identified by the pair of sockets at both ends: the local socket and the remote socket. Each socket endpoint consists of an IP address and a port; the TCP protocol defines the connection space under consideration. Thus, in practice, the 5-tuple of a packet's direction is a convenient way to identify a specific TCP flow.

A server usually binds a socket to the service port and transitions the socket into a listening state. For example, an HTTPS server can listen on `TCP/443`. When clients connect, the operating system creates a dedicated connected socket for each accepted connection. The listening socket continues receiving new connection requests.

~~~mermaid
flowchart TD
    C1[Client A<br/>192.0.2.25:53014]
    C2[Client B<br/>192.0.2.26:53015]
    L[Listening socket<br/>198.51.100.20:443/TCP]
    S1[Connected socket A<br/>192.0.2.25:53014 ↔ 198.51.100.20:443]
    S2[Connected socket B<br/>192.0.2.26:53015 ↔ 198.51.100.20:443]
    C1 --> S1
    C2 --> S2
    L --> S1
    L --> S2
~~~

The two connections above share the same server-side IP and port, while the client-side endpoints differ. Therefore, a server does not need to allocate a new service port for each client. One server process can manage many connected sockets simultaneously.

Distinguish these three concepts:

- **Listening socket:** waits for incoming connection requests on a local address/port.
- **Connected socket:** represents a specific TCP connection with local and remote endpoints.
- **Service port:** the port number that the server application publishes or configures for clients to connect to.

## 5. Wildcard Addresses and Bind Addresses

When a server application binds a socket, it can choose a specific IP address or a wildcard address:

| Bind Address | Common Meaning |
|---|---|
| `127.0.0.1:8080` | Accepts only IPv4 connections via loopback on the same host. |
| `192.0.2.10:8080` | Accepts connections via the interface with this specific IPv4 address. |
| `0.0.0.0:8080` | Binds on all matching local IPv4 interfaces. |
| `[::1]:8080` | Accepts only IPv6 connections via loopback. |
| `[::]:8080` | Wildcard bind on IPv6 interfaces; whether it also accepts IPv4 depends on the OS and socket dual-stack configuration. |

`0.0.0.0` and `::` are wildcard addresses used when binding, not destination addresses that ordinary clients use to reach a server. If a service only binds to loopback, other hosts on the network will not be able to connect directly to that service through the server's LAN address.

The choice of bind address directly affects reachability. When a service reports it is running but clients cannot connect, check whether it is listening on loopback, a specific interface, or a wildcard.

## 6. UDP and the Concept of a Flow

UDP does not establish a connection at the transport layer. Each datagram carries source and destination port information; the outer IP header supplies the source and destination addresses. Monitoring tools can still group datagrams sharing the same 5-tuple into a UDP flow for statistics or analysis.

That does not mean UDP has a reliable connection like TCP. UDP does not maintain a handshake, sequence numbers, ACKs, or built-in retransmission state. An application can put a UDP socket into "connected" mode to set a default peer or filter datagrams from that peer; this API operation does not perform a TCP handshake and does not turn UDP into a protocol with delivery guarantees.

For example, a DNS client can send a query from `192.0.2.25:53014` to server `198.51.100.53:53` using UDP. The reply typically travels in the reverse direction. The source port can change between queries or sockets; the server uses the datagram's source address and port to send the reply back to the right endpoint.

## 7. NAT Changes Observed Address Tuples

In home or enterprise networks, many machines use private IP addresses and share one public IP address via NAT/PAT. The router can modify both the source IP address and the source port to distinguish outbound flows.

Example before NAT:

`TCP 10.0.0.8:51522 → 203.0.113.40:443`

After NAT translation:

`TCP 198.51.100.7:62001 → 203.0.113.40:443`

The NAT device stores the mapping to route reply packets from `203.0.113.40:443` back to the right internal host `10.0.0.8:51522`. When NAT modifies addresses or ports in the header, it also updates the related checksums so the packet remains valid.

Therefore, the same connection can appear with different 5-tuples on the two sides of a NAT device. When correlating firewall logs, server logs, and client packet captures, identify the capture location and account for NAT mappings. If port forwarding is configured, NAT can also change the destination endpoint to route traffic from a public port to an internal server.

## 8. Using Addresses and Ports for Diagnosis

When a connection fails, record all five components and the traffic direction before drawing conclusions. The following tools help inspect sockets and packets:

| Tool | Example | Purpose |
|---|---|---|
| `ss` on Linux | `ss -lntp` | View listening TCP sockets and associated processes. |
| `ss` on Linux | `ss -lunp` | View bound UDP endpoints. |
| PowerShell | `Get-NetTCPConnection -LocalPort 443` | Check TCP connections with local port 443. |
| PowerShell | `Get-NetUDPEndpoint -LocalPort 53` | Check UDP endpoints bound to local port 53. |
| Wireshark | `tcp.port == 443` | Filter TCP packets with source or destination port 443. |
| Wireshark | `udp.port == 53` | Filter UDP packets with source or destination port 53. |

A practical workflow:

1. Record the protocol, source IP, source port, destination IP, and destination port that the application actually uses.
2. Check whether the destination IP matches the expected server; with IPv6, verify whether the application is using an IPv6 address while the service only listens on IPv4.
3. On the server, check whether the service is bound to the right port and right network interface. A service bound only to `127.0.0.1` will not receive incoming connections from other hosts.
4. Check firewalls for the exact protocol and traffic direction. A rule for `TCP/443` does not automatically permit `UDP/443`.
5. If NAT or a load balancer is present, compare the 5-tuples on both sides of the device to determine how addresses/ports were mapped.
6. With TCP, cross-reference the tuples of `SYN`, `SYN-ACK`, and `ACK` to verify whether both sides are talking about the same connection. With UDP, check datagrams and replies against the corresponding tuple.

Do not simply search for a port number in logs and conclude you have found the right connection. Multiple applications can use the same port number on different addresses; TCP and UDP also have separate port spaces. Cross-reference the full protocol, addresses, and ports at both ends.

## 9. Common Misconceptions

- **"Port 443 is always HTTPS."** 443 is commonly used for HTTPS, but a port number does not prove application content. Other services can bind this port if the OS and configuration permit.
- **"One server port can serve only one client."** One listening socket can accept many TCP connections; each connection is distinguished by endpoints on both ends.
- **"UDP has connected sockets, so UDP has a handshake."** A connected UDP socket is an OS API choice; UDP still has no handshake or delivery guarantees like TCP.
- **"A wildcard address is a server address to connect to."** Wildcards only have local bind meaning. Clients need a specific routable address, or a loopback address if running on the same host.
- **"The 5-tuple is always identical at every capture point."** NAT, proxies, or load balancers can alter one or more components along the path.

## Key Takeaways

IP addresses locate network interfaces, port numbers distinguish an application's communication endpoint within a protocol, and link-layer addresses handle frame forwarding per hop. A 5-tuple consists of source IP, source port, destination IP, destination port, and protocol; it identifies a network flow in one direction. TCP uses endpoint pairs to distinguish multiple connections sharing a single service port. UDP is connectionless at the transport layer, yet datagrams can still be grouped by 5-tuple. When troubleshooting, account for wildcard binds, ephemeral ports, NAT, and traffic direction to interpret observed address tuples accurately.
