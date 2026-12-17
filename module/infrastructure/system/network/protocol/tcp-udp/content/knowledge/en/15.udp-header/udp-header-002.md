# Source Port and Destination Port in the UDP Header

UDP uses two port fields to deliver datagrams to the right applications at both ends: **source port** indicates the port of the sending application, while **destination port** indicates the application port on the receiving host to which the datagram should be delivered. These two fields sit right at the start of the UDP header and each is 16 bits long.

For example, a client sends a DNS query from ephemeral port 53000 to a DNS server at UDP port 53. The outgoing datagram has source port 53000 and destination port 53. The response usually swaps the two values: source port 53, destination port 53000. As a result, the operating system delivers the response back to the client's exact socket.

A port number is not a host address and not a physical port on a switch. A port only has meaning when combined with an IP address, transport protocol, and packet direction. TCP and UDP have separate port spaces, so TCP port 53 and UDP port 53 are two distinct endpoints.

In module NETWORK_PROTOCOL_TCP_UDP, this lesson explains how the UDP header uses source/destination ports to demultiplex datagrams, how sockets bind and receive data, how clients use ephemeral ports, and how NAT/firewalls affect UDP flows. After this lesson, you will be able to read both port fields in packet captures, trace request/response flows, and diagnose wrong-port sends or misbound addresses.

## 1. What Fields Are in the UDP Header?

The UDP header has a fixed size of 8 bytes, consisting of four 16-bit fields:

| Field | Length | Meaning |
|---|---:|---|
| Source Port | 16 bit | Port of the sending application; may be 0 if the source does not specify a port for replies |
| Destination Port | 16 bit | Destination application port the datagram is sent to |
| Length | 16 bit | Total length of the UDP header and UDP data, in bytes |
| Checksum | 16 bit | Error check for the UDP header and data, combined with the IP pseudo-header |

~~~text
  0               15 16              31
 +-----------------+-----------------+
 |   Source Port   | Destination Port|
 +-----------------+-----------------+
 |      Length     |    Checksum     |
 +-----------------+-----------------+
 |                                   |
 |          UDP application data     |
 |                                   |
 +-----------------------------------+
~~~

Each port field holds a value from 0 to 65535. The two bytes of each field are transmitted in network byte order (big-endian), meaning the most significant byte appears first on the wire.

The UDP header has no sequence number, acknowledgment number, SYN/FIN flags, or handshake mechanism. UDP uses ports to demultiplex datagrams to sockets; UDP itself does not establish a stateful connection like TCP.

## 2. How Do Source Port and Destination Port Differ?

**Source port** is the port recorded in the datagram on the sending side. For a client, the operating system typically chooses an ephemeral port automatically when the application creates a socket and sends a datagram.

**Destination port** is the port on the receiving side that the sending application wants to reach. For a server service, the destination port is usually a well-known or configured service port—for example, DNS commonly uses UDP port 53.

Example of a DNS query:

~~~text
Client                                    DNS Server
192.0.2.10                                198.51.100.53
UDP port 53000                            UDP port 53
     |                                         |
     | SrcPort=53000, DstPort=53               |
     |---------------------------------------->|
     |                                         |
     | SrcPort=53, DstPort=53000               |
     |<----------------------------------------|
     |                                         |
~~~

In the outgoing datagram:

- Source IP: 192.0.2.10
- Source port: 53000
- Destination IP: 198.51.100.53
- Destination port: 53

In the response, IP addresses and source/destination ports usually reverse direction. The server uses service port 53 as the response's source port; it uses client port 53000 as the destination port so the client's operating system locates the matching receive socket.

Source port does not have to be an ephemeral port. An application can bind a specific port before sending. UDP also allows source port 0 when the application does not specify a port for receiving replies; in that case, the peer has no ordinary source port to send responses back to.

## 3. How Are 16-Bit Port Numbers Categorized?

The port number space has 65536 values, from 0 to 65535. IANA divides port ranges into three commonly referenced groups:

| Port range | Name | General purpose |
|---|---|---|
| 0–1023 | System / Well-Known Ports | Common services; often require elevated privileges to bind on some operating systems |
| 1024–49151 | User / Registered Ports | Registered applications and services or configured custom usage |
| 49152–65535 | Dynamic / Private Ports | Range commonly used for ephemeral ports and private purposes |

This is a registration classification, not a strict rule that every operating system must choose ephemeral ports exclusively within 49152–65535. Actual ephemeral ranges can be configured differently depending on the OS and host policy.

Some common service ports:

| Service | Common port | Notes |
|---|---:|---|
| DNS | UDP 53 | Standard DNS queries; DNS can also use TCP 53 in appropriate scenarios |
| DHCP server | UDP 67 | DHCPv4 server port |
| DHCP client | UDP 68 | DHCPv4 client port |
| NTP | UDP 123 | Time synchronization |
| SNMP | UDP 161 | SNMP management queries/receives; traps typically use UDP 162 |
| TFTP | UDP 69 | Initial request receiving port; data transfer flow may use a different port |
| Syslog | UDP 514 | Common configured port for syslog over UDP |

Port numbers are common conventions; applications can be configured to use different ports. You cannot conclude a service is running just because you see a packet with the corresponding destination port.

## 4. Same Port Number, Yet TCP and UDP Are Distinct Endpoints

TCP and UDP have independent port spaces. A single host can run both a TCP port 53 service and a UDP port 53 service simultaneously if sockets bind appropriately. The operating system distinguishes them by transport protocol.

For example:

~~~text
TCP 198.51.100.53:53  -> service's TCP socket
UDP 198.51.100.53:53  -> service's UDP socket
~~~

These are not a shared socket. TCP has connection state, sequence numbers, and ACKs; UDP transfers independent datagrams without automatic acknowledgment or retransmission.

When configuring firewalls, NAT, or port-testing tools, always specify the protocol. A rule permitting TCP 53 does not automatically permit UDP 53. Likewise, a TCP test to port 123 does not verify an NTP service running over UDP.

## 5. How Does the Operating System Deliver Datagrams to Sockets?

When a UDP datagram arrives at a host, the IP stack validates the packet and passes the UDP payload up to the UDP layer. The UDP layer uses address and port information to look up a matching socket. Destination port is a key component in selecting the receiving application.

At a high level, a UDP socket is typically identified by local address and local port; a socket that has called `connect()` at the API level can also be bound to a remote peer. When multiple sockets bind the same port, delivery rules depend on socket options, OS behavior, bound addresses, and multicast mechanisms.

Common bind types:

- **Bind to a specific address:** the socket receives datagrams sent to that IP address and port.
- **Bind to IPv4 wildcard (`0.0.0.0`):** the socket can receive datagrams destined to matching local IPv4 addresses.
- **Bind to IPv6 wildcard (`::`):** the socket receives on local IPv6 addresses per configuration; receiving IPv4-mapped traffic depends on OS and socket options.
- **Bind to loopback:** the socket serves only local traffic via the corresponding loopback address.

If an application only binds to `127.0.0.1:5353`, datagrams sent to the machine's LAN IP on port 5353 may not be received by that socket. When diagnosing, examine the bound address as well, not just the port number.

### Does a UDP Socket Have `connect()`?

Some APIs allow calling `connect()` on a UDP socket. This operation does not send a TCP-style handshake and provides no delivery guarantees. It usually sets a default peer for subsequent send/receive calls, allowing `send()`/`recv()` instead of only `sendto()`/`recvfrom()`, and can restrict the socket to receiving datagrams only from the selected peer.

Therefore, the term "connected UDP socket" describes a configuration state in the API and OS network stack; it does not turn UDP into TCP.

## 6. Tracing a Request and Response by Source/Destination Port

Consider an application sending an NTP query:

~~~text
Client: 192.0.2.25:54012
Server: 198.51.100.123:123

Request:
192.0.2.25:54012  ->  198.51.100.123:123
UDP source port = 54012
UDP destination port = 123

Response:
198.51.100.123:123  ->  192.0.2.25:54012
UDP source port = 123
UDP destination port = 54012
~~~

When reading a packet capture, do not filter only for destination port 123. Check the source port, IP addresses, and traffic direction as well. The response has source port 123, while its destination port is the client's ephemeral port.

A UDP flow is typically identified by a 5-tuple:

1. Transport protocol (UDP).
2. Source IP address.
3. Source port.
4. Destination IP address.
5. Destination port.

The 5-tuple helps distinguish flows sharing the same service port that originate from different clients or sockets. In some multicast, broadcast, or wildcard socket cases, OS datagram delivery has additional rules; the 5-tuple remains a useful way to describe flows on the network.

## 7. NAT/PAT Can Change the Source Port

When a client sits behind NAT, the router may replace the private source IP address with a public IP address. With PAT (Port Address Translation), the device may also rewrite the source port to distinguish multiple UDP flows sharing one public IP address.

For example:

~~~text
Before NAT:
192.168.1.20:53000 -> 198.51.100.53:53

After NAT:
203.0.113.8:62001 -> 198.51.100.53:53
~~~

The DNS server sees source port 62001 and public address 203.0.113.8. When replying, it sends to `203.0.113.8:62001`. NAT looks up its mapping table and forwards the datagram back to `192.168.1.20:53000`.

NAT can change the source port, so never assume the port the client application binds locally matches the port seen by the external server. UDP mappings can also expire after an inactivity period; replies arriving after the mapping is removed may not be forwarded back to the client.

If an application sends UDP through NAT, verify:

- The mapping is created for the right address/port and UDP protocol.
- The mapping lifetime is long enough for the response wait time.
- The firewall permits replies belonging to that mapping.
- Whether the application sends keepalives or appropriate traffic if the protocol requires keeping the mapping alive.
- Whether the post-NAT source port is modified or experiences collisions.

## 8. Reading the Four UDP Header Fields by Example

Suppose Wireshark decodes a UDP header as follows:

~~~text
Source Port:      53
Destination Port: 50000
Length:           32
Checksum:         0x....
~~~

This can be interpreted as:

- The datagram originates from an application using UDP source port 53.
- The datagram is sent to a socket listening on UDP destination port 50000.
- The total length of the UDP header and data is 32 bytes.
- The UDP header is 8 bytes long, so the UDP payload is 24 bytes long.
- Checksum is used for error detection according to IPv4/IPv6 rules.

The Length field includes the 8-byte header. The smallest valid value is 8, corresponding to a datagram with no payload. If UDP Length exceeds the actual IP payload size, the packet is invalid or truncated; if it is smaller, the extra bytes do not belong to the UDP datagram indicated by the Length field.

### Byte Order

Suppose the source port is recorded as `0x0035`. In big-endian:

~~~text
0x00 0x35 = 53 decimal
~~~

Destination port `0xC350` corresponds to:

~~~text
0xC350 = 50000 decimal
~~~

Wireshark usually displays ports in decimal. When reading a hex dump, combine the two bytes in network byte order before converting to decimal.

## 9. How Does Checksum Relate to Ports?

Checksum is not used to select a socket, yet it resides in the same UDP header. It checks for errors across the UDP header and data, and also covers the IP pseudo-header containing the source address, destination address, protocol number, and UDP length. Consequently, the checksum also helps detect certain errors involving datagrams delivered to the wrong IP endpoint.

Rules differ between IP versions:

- For IPv4, the UDP checksum may be omitted; a checksum of 0 indicates no UDP checksum is used.
- For IPv6, an ordinary UDP checksum is mandatory. There is a narrow exception for certain tunnel types permitted by standards; do not treat checksum 0 as valid for all IPv6 traffic.
- If the checksum calculation produces 0, the on-wire representation uses the all-ones value per UDP rules to distinguish it from the IPv4 no-checksum case.

A bad checksum can cause a datagram to be dropped before the application receives it. Therefore, when packet captures show packets reaching the NIC without reaching the application, check checksum, fragmentation, firewall, and socket binding as well.

## 10. Using Tools to Inspect UDP Sockets

### Linux

~~~bash
# List bound UDP sockets along with processes if permitted
sudo ss -uapn

# Filter UDP sockets using local port 5353
sudo ss -uapn 'sport = :5353'

# Find the process owning UDP port 5353
sudo lsof -nP -iUDP:5353

# Capture UDP datagrams with port 53 at either end
sudo tcpdump -ni any 'udp port 53'
~~~

`ss` output confirms whether the application has a bound socket and on which local address. If no socket appears, verify whether the service started, bound to UDP properly, and bound to the intended address.

### Windows PowerShell

~~~powershell
# Find UDP endpoints bound to local port 5353
Get-NetUDPEndpoint -LocalPort 5353 |
  Select-Object LocalAddress, LocalPort, OwningProcess

# Look up process by returned PID
Get-Process -Id 1234

# View existing UDP endpoints
Get-NetUDPEndpoint |
  Select-Object LocalAddress, LocalPort, OwningProcess
~~~

On Windows, `pktmon` or Wireshark can be used to capture packets. The UDP endpoint table shows bound sockets, but does not prove whether datagrams from the network reach the socket or whether the application processed the payload.

## 11. Filtering Source and Destination Ports in Wireshark

The following display filters help locate datagrams by port:

~~~text
# UDP source port 53
udp.srcport == 53

# UDP destination port 53
udp.dstport == 53

# Source or destination port is 53
udp.port == 53

# Datagrams with UDP length greater than 1200 bytes
udp.length > 1200

# Select a UDP conversation/stream; replace N with stream number
udp.stream eq N
~~~

When analyzing a request/response:

1. Filter on the service's destination port to find incoming requests.
2. Record the client's source IP and source port.
3. Find replies whose source port is the service's port and whose destination port matches the client endpoint.
4. If the client is behind NAT, compare packets inside and outside NAT to determine the mapping.
5. If there is no response, determine whether the request left the client, reached the server, and whether the server emitted a response.
6. Check UDP checksum, IP fragmentation, and firewall rules if packets arrive but are not processed by the application.

The filter `udp.port == 53` matches both source and destination ports. It is useful when direction is unknown, but can display both queries and responses; inspect source/destination to tell them apart.

## 12. Common Errors Related to UDP Ports

### Sending to the Wrong Destination Port

The application sends datagrams to a port different from the one the server bound. The receiving host may return ICMP Port Unreachable, stay silent, or deliver to another application if a socket exists on that port. Because UDP has no handshake, the client does not necessarily receive an immediate error.

### Server Bound to the Wrong Address

The server binds to loopback while a remote client sends to the LAN IP. Packets may arrive at the server host yet fail to match any socket listening on that address.

### Confusing TCP and UDP

The application opens a TCP socket while the target service expects UDP, or the firewall allows only one protocol. Having the same port number does not mean the same endpoint.

### Blocked Source Port or Expired NAT Mapping

A firewall may filter by source port, or NAT may have purged the mapping before the reply returns. Packets must be inspected on both sides of the device.

### No Listener

If no UDP socket is bound to the destination port, the OS may send ICMP Port Unreachable, though firewall policies may block ICMP or silently drop datagrams. Because UDP is connectionless, a timeout result does not definitively prove whether a port is open or closed.

## 13. Security: Port Numbers Do Not Authenticate the Sender

A source port is merely a value inside the packet. It does not prove the sending application is a legitimate service or that the sender is an authorized user. IP addresses and source ports can be spoofed in certain scenarios; NAT can also alter ports in transit.

Never grant access solely because a packet comes from a familiar source port, such as UDP source port 53. Firewalls can use addresses, protocols, and ports as filtering criteria, but application authentication requires dedicated mechanisms such as cryptography, tokens, signatures, or properly secured protocols.

A public-facing UDP service should also consider:

- Limiting datagram size and request rate.
- Authenticating requests before performing resource-intensive actions.
- Avoiding large responses to small unauthenticated requests to reduce amplification risks.
- Handling duplicate, lost, or out-of-order datagrams if required by the application.
- Never trusting source port as proof of identity or access rights.

## 14. Workflow for Diagnosing an Unresponsive UDP Service

Suppose a client sends a query to UDP port 5353 and receives no response:

1. **Verify endpoint:** check destination IP, UDP destination port, and actual source port.
2. **Check server socket:** use `ss`/`lsof` on Linux or `Get-NetUDPEndpoint` on Windows to confirm the listener is bound to the right address and port.
3. **Capture on client:** verify the request actually leaves the network interface.
4. **Capture on server:** determine whether the request reaches the server host.
5. **Check response:** verify whether the server emits a reply datagram with the appropriate source port and the client's destination port.
6. **Check firewall/NAT:** confirm rules apply to UDP, the mapping is still active, and replies are permitted to return.
7. **Check checksum/fragmentation:** determine whether packets are dropped at the IP/UDP layer before reaching the application.
8. **Check application logs:** verify whether the request is parsed, authenticated, and processed.

Because UDP has no handshake, a test that merely sends a datagram without receiving a response is insufficient to claim a server is down. Use a valid application-protocol request or a check with an explicit response.

## 15. Common Misconceptions

- **Source port is not the target service port.** Clients typically use an ephemeral source port; servers receive on the service's destination port.
- **Replies typically swap source/destination ports.** The server sends from the service port to the client's ephemeral port.
- **A port number does not globally identify an application.** You must consider IP, protocol, and port; the same TCP and UDP port numbers are separate endpoints.
- **UDP has no handshake.** Sending a datagram does not prove the peer is listening or will reply.
- **Source port can be 0.** When no source port is specified, the peer has no standard port to send direct replies to.
- **NAT can change source ports.** The port seen by the server may differ from the port bound locally by the application.
- **Binding a port does not mean binding every address.** A socket bound to loopback does not automatically receive datagrams sent to a LAN IP.
- **Source port is not an authentication mechanism.** Never use a port number as proof of sender identity.

## Self-Check

1. A client sends a DNS query from UDP port 53000 to server port 53. What values do the two port fields in the response typically hold?
2. Why can TCP port 53 and UDP port 53 be used simultaneously on the same host?
3. UDP Length is 40 bytes. How many bytes long is the UDP payload?
4. A server only binds to `127.0.0.1:5353`. Why might datagrams sent to the server's LAN IP address on port 5353 fail to reach the socket?
5. The server sees source port 62001 while the client application bound port 53000. Which device may have changed the port and why?

**Answer Hints:** (1) Source port 53, destination port 53000. (2) TCP and UDP have independent socket/port spaces, so the same port number does not conflict when bound under each respective protocol. (3) 40 - 8 = 32 bytes. (4) The socket is only bound to loopback and thus does not receive datagrams addressed to the LAN IP. (5) NAT/PAT can translate the source port to create a unique mapping for the UDP flow.
