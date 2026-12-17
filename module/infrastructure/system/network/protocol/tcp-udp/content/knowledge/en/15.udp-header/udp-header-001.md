# UDP Datagram Structure and the 8-Byte Header

UDP (User Datagram Protocol) is a connectionless transport protocol that sends data as independent **datagrams**. Each UDP datagram has a fixed **8-byte** header, followed by application data. The header consists of four 16-bit fields: **Source Port**, **Destination Port**, **Length**, and **Checksum**.

These fields enable the operating system to deliver the datagram to the correct socket, determine the datagram size, and check data for errors. UDP has no sequence number, acknowledgment number, receive window, or built-in retransmission mechanism like TCP. Therefore, understanding the 8-byte structure helps read packet captures, distinguish checksum errors from packet loss, and determine accurate datagram size limits.

## 1. Position and Size of the UDP Header

The UDP header is exactly 8 bytes long, divided into four consecutive fields. Each field is 16 bits (2 bytes) long. Numeric values are transmitted in **network byte order** (big-endian), meaning the most significant byte comes first.

```text
  0               15 16              31
 +------------------+------------------+
 |    Source Port   | Destination Port |
 |     (16 bit)     |     (16 bit)     |
 +------------------+------------------+
 |       Length     |     Checksum     |
 |     (16 bit)     |     (16 bit)     |
 +------------------+------------------+
 |                                     |
 |          Application Data           |
 |             (variable)              |
 +-------------------------------------+

       UDP header = 8 bytes
       UDP datagram = header + application data
```

| Field | Length | Function |
|---|---:|---|
| Source Port | 16 bit | Source port of the sending application; may be 0 if unused |
| Destination Port | 16 bit | Destination port for the operating system to deliver the datagram to the matching socket |
| Length | 16 bit | Total length of the UDP header and UDP payload, in bytes |
| Checksum | 16 bit | Detects errors across the pseudo-header, UDP header, and data |

The UDP header does not contain IP addresses. Source and destination addresses reside in the outer IP header encapsulating UDP. When analyzing a datagram, you need to combine the IP header with the UDP header to know both communication endpoints in full.

## 2. Source Port and Destination Port

The two port fields identify the sending and receiving points at the transport layer:

- **Source Port** is the port on the datagram sender's side. Applications usually use this port so the receiver knows where to send responses. The field may be 0 if the application does not use a source port.
- **Destination Port** is the port on the receiver's side. The operating system uses it together with the IP address and the UDP protocol to look up the matching socket.

Each field is 16 bits wide and therefore represents values from 0 to 65535. A port does not identify a service network-wide on its own; its meaning depends on the IP address, transport protocol, and service configuration. UDP/53 and TCP/53 are two different transport endpoints even though both use port number 53.

For example, a client sends a DNS query to a DNS server:

```text
Source IP:         192.0.2.25
UDP Source Port:   53014
Destination IP:    198.51.100.53
UDP Destination:   53
```

The server can send a response in the reverse direction, with UDP Source Port 53 and UDP Destination Port 53014. The client's source port is usually an ephemeral port assigned by the operating system; destination port 53 is the common DNS service port.

A UDP socket can be bound to a port to receive datagrams. On POSIX-like systems, an application typically creates a `SOCK_DGRAM` socket, calls `bind()` if it needs to receive at a specific port, and then uses `sendto()` and `recvfrom()` to send/receive datagrams along with the peer address. UDP does not require `listen()` or a three-way handshake like TCP.

## 3. Length: Total UDP Datagram Length

The **Length** field is a 16-bit integer indicating the total number of bytes of the UDP header plus the UDP payload. It includes the 8-byte header itself, not just the application data portion.

```text
UDP Length = 8 + UDP payload length
```

Some examples:

| Application data | UDP header | UDP Length |
|---:|---:|---:|
| 0 bytes | 8 bytes | 8 bytes |
| 12 bytes | 8 bytes | 20 bytes |
| 512 bytes | 8 bytes | 520 bytes |
| 1400 bytes | 8 bytes | 1408 bytes |

UDP allows datagrams with an empty payload; in that case Length is still 8. A Length value smaller than 8 is invalid because it is not large enough to hold the UDP header. The receiver uses Length to know the boundary of the UDP datagram inside the IP payload and identify the data portion belonging to UDP.

Because the Length field is 16 bits long, the ordinary representable value is at most 65535 bytes. This is the limit of the UDP Length field; it does not mean every datagram of that size can traverse a real network path. Link MTU, IP packet size, fragmentation, and socket/API limits all affect the datagram size that can be transmitted.

In IPv6 jumbograms, a UDP Length of 0 is used under the special rules of the Jumbo Payload option; the actual length is obtained from the extended IPv6 payload information. This is a special case, not how an ordinary empty UDP datagram is represented. For ordinary IPv6 datagrams, UDP Length must describe the header and data length as usual.

## 4. Checksum: Error Detection, Not Error Correction

The **Checksum** field is a 16-bit value used to check the integrity of the UDP datagram. The checksum is computed over three parts:

1. **IP pseudo-header:** certain fields from the IP header such as source address, destination address, protocol/Next Header, and UDP length. The pseudo-header is not transmitted as part of the UDP header; it only participates in the checksum calculation.
2. **UDP header:** the four UDP fields, with the Checksum field set to 0 during calculation.
3. **UDP payload:** all application data. If the byte count is odd, the checksum calculation appends a padding zero byte at the end to form complete 16-bit pairs; this padding byte is not counted in UDP Length and is not delivered to the application.

The checksum uses a one's-complement sum over 16-bit words, then takes the one's complement of the result. The receiver recomputes the checksum over the received data and compares it with the value in the header. If verification fails, the datagram is considered corrupted and is typically discarded; UDP does not ask the sender to retransmit.

### Why Does the Checksum Use a Pseudo-Header?

If only the UDP header and payload were checked, certain errors involving the IP addresses or outer protocol might go undetected. The pseudo-header includes the source/destination IP addresses and protocol information in the calculation, binding the datagram to the correct IP and UDP endpoints.

For IPv4, the pseudo-header contains the source IPv4 address, destination IPv4 address, one zero byte, the Protocol field (value 17 for UDP), and UDP Length. For IPv6, the pseudo-header contains the source/destination IPv6 addresses, the upper-layer packet length, and Next Header (value 17 for UDP). The detailed structure of the pseudo-header differs between the two IP versions.

### Checksum Differences Between IPv4 and IPv6

| Case | UDP checksum rule |
|---|---|
| IPv4 | Value 0 may be used to indicate no checksum calculation; however, using a checksum is generally recommended for error detection |
| Ordinary IPv6 | UDP checksum is mandatory; value 0 must not be used to indicate skipping the checksum |
| IPv6 jumbogram | Still uses checksum per IPv6 rules; UDP Length equal to 0 is a special length representation, not disabling the checksum |

In IPv4, if the actual computed checksum turns out to be 0, it is represented on the wire as all 1 bits (`0xFFFF`) so it is not confused with the signal for an omitted checksum. IPv6 has certain narrow exceptions defined for specific tunneling mechanisms; those exceptions should not be generalized into permission to omit checksums for ordinary IPv6 UDP.

The checksum only detects certain classes of errors; it does not repair corrupted bytes, confirm that the datagram reached the application, or guarantee that datagrams are not lost, duplicated, or reordered. Those functions must be handled by the application or a higher-layer protocol if required by the problem.

## 5. UDP Datagrams Preserve Message Boundaries

UDP is a message-oriented protocol. Each send operation creates a separate datagram. The receiver receives each datagram with its boundaries intact, unlike TCP which provides a continuous byte stream.

For example, an application sends three messages:

```text
sendto("HELLO")
sendto("WORLD")
sendto("!")
```

If the datagrams arrive and the receive buffer is large enough, the application receives three reads corresponding to the three datagrams, rather than a boundaryless byte stream `"HELLOWORLD!"`. UDP does not merge datagrams into a continuous stream like TCP.

Datagram boundaries have an important consequence: if the application's receive buffer is smaller than the datagram, the remaining data may be truncated depending on the API; UDP does not provide a mechanism to read the remainder of the same datagram in a subsequent call. The application needs to allocate an appropriate buffer or design reasonable message sizes.

UDP also does not inherently guarantee ordering. If an application sends datagram A then B, the receiver may receive B before A, receive duplicates, or not receive one of them. UDP has no built-in sequence numbers and ACKs to reorder or recover. If ordering and reliability matter, the application must add sequence numbers, acknowledgments, timeouts, and retransmissions, or use a higher-layer protocol.

## 6. A Small UDP Header Does Not Mean Datagrams Are Always Small

The UDP header is only 8 bytes long, yet the application payload can be large. However, datagram size must account for the IP header and is constrained by the MTU along the transmission path.

For example, on Ethernet with an IP MTU of 1500 bytes, assuming no IP options or extension headers:

| Case | Calculation | Common maximum UDP payload to avoid IP fragmentation |
|---|---|---:|
| IPv4 | 1500 − 20-byte IPv4 header − 8-byte UDP header | 1472 bytes |
| IPv6 | 1500 − 40-byte IPv6 header − 8-byte UDP header | 1452 bytes |

This is an example based on a 1500 MTU and basic headers. IP options, IPv6 extension headers, tunnels/VPNs, encapsulation, or a smaller Path MTU will reduce usable payload space. If an application needs to avoid fragmentation, it should determine the Path MTU and keep UDP datagrams suited to the path.

### IP Fragmentation Is Not UDP Fragmentation

UDP does not split a datagram into multiple parts at the transport layer. If a UDP datagram produces an IP packet larger than the MTU:

- IPv4 may fragment the packet at the source or at a router if the packet allows fragmentation. The destination IP layer reassembles the fragments before delivering the UDP datagram up to the transport layer.
- IPv6 routers do not fragment packets in transit. The source must adjust the packet size or generate fragments itself using a Fragment Extension Header when appropriate; routers may send ICMPv6 Packet Too Big.

If a single fragment is lost, IP cannot reassemble the original datagram; the entire UDP datagram fails to be delivered completely to the application. UDP does not automatically request retransmission of fragments or datagrams. Therefore, large datagrams can increase the risk of losing the entire message when one part goes missing.

## 7. Example of Reading a UDP Header

Suppose Wireshark decodes a datagram as follows:

```text
Source Port:      53014
Destination Port: 53
Length:           20
Checksum:         0xA1B2
Data:             12 bytes
```

This can be interpreted as:

1. The application is sending from UDP port 53014 to UDP port 53.
2. The total UDP datagram length is 20 bytes.
3. The header takes 8 bytes, so the payload is 12 bytes.
4. The displayed checksum is the value used to verify the pseudo-header, UDP header, and payload; you need to know the IP version and checksum offload status before concluding whether it is valid.

If Length is 8, the datagram has no application payload. If Length is less than 8, the packet is structurally invalid for UDP. If Wireshark reports a bad checksum on the sending host, the packet on the wire is not necessarily corrupted: checksum offload can cause a host-side capture to see a checksum not yet computed by the NIC. Verification is needed at an independent capture point or on the receiving side.

## 8. Reading UDP Datagrams in Wireshark and tcpdump

In Wireshark, expand the User Datagram Protocol section in Packet Details to inspect Source Port, Destination Port, Length, and Checksum. Useful display filters:

| Display filter | Purpose |
|---|---|
| `udp` | Display UDP traffic |
| `udp.srcport == 53014` | Filter datagrams with source port 53014 |
| `udp.dstport == 53` | Filter datagrams with destination port 53 |
| `udp.port == 53` | Filter datagrams with source or destination port 53 |
| `udp.length == 20` | Find UDP datagrams with total Length equal to 20 bytes |
| `udp.checksum_bad` | Find packets identified by Wireshark as having an invalid UDP checksum |
| `ip.flags.mf == 1 \|\| ip.frag_offset > 0` | Find IPv4 fragments |
| `ipv6` | Filter IPv6, then inspect the extension header chain in Packet Details to find a Fragment Header |

Field names or filtering capabilities may vary by Wireshark version. You can use the suggested filters and Packet Details to confirm which fields exist in your installation.

On Linux, use `tcpdump` to capture datagrams:

```bash
sudo tcpdump -nn -i any 'udp and host 198.51.100.53 and port 53'
```

To save a packet capture for Wireshark:

```bash
sudo tcpdump -nn -i any -s 0 -w udp-dns.pcap 'udp port 53'
```

The `-nn` option keeps addresses and ports numeric; `-s 0` requests capturing the entire packet; `-w` writes the capture to a file. When investigating checksum or fragmentation issues, you need to know whether the capture was taken on the sender, receiver, or an intermediate device.

## 9. How Applications Use UDP Sockets

On POSIX-like systems, an application typically creates a UDP socket as follows:

```c
int fd = socket(AF_INET, SOCK_DGRAM, 0);
```

A server can bind the socket to a receiving address and port:

```c
bind(fd, (struct sockaddr *)&local_addr, sizeof(local_addr));
```

The application sends datagrams along with a destination address using `sendto()` and receives datagrams along with a source address using `recvfrom()`. Each `sendto()` creates a separate datagram message; one receive call normally retrieves one datagram, which may be truncated if the buffer is too small.

A UDP socket can also call `connect()` to associate a default peer at the operating system API level. For UDP, this operation does not perform a three-way handshake and does not prove the peer is active. It usually lets the application use `send()`/`recv()` without passing the destination/source address on every call, while the operating system can filter datagrams by the connected peer.

## 10. What the UDP Header Does Not Provide

Compared to the TCP header, the UDP header is short and simple. It lacks the following fields:

| Mechanism absent from UDP header | Consequence |
|---|---|
| Sequence Number | UDP does not order datagrams according to send order |
| Acknowledgment Number | UDP does not acknowledge datagram arrival |
| Receive Window | UDP has no built-in flow control to protect the receiver buffer |
| Congestion Window | UDP has no built-in congestion control |
| SYN/FIN/RST flags | UDP has no TCP handshake or connection teardown sequence |
| Retransmission state | UDP does not automatically retransmit lost datagrams |

This does not mean UDP applications cannot build reliability or rate control. An application can add sequence numbers, ACKs, retransmissions, rate control, congestion control, encryption, and authentication at a higher layer. Protocols such as QUIC run over UDP while implementing many transport functions themselves. Therefore, pure UDP should not be conflated with every protocol that uses UDP as its substrate.

## 11. Misconceptions to Avoid

**"The UDP header is only 8 bytes, so the entire UDP packet is always 8 bytes long."** Incorrect. 8 bytes is only the header; the application payload has variable length.

**"Length only counts application data."** Incorrect. UDP Length includes both the 8-byte header and the payload.

**"The UDP checksum can repair corrupted data."** Incorrect. The checksum only detects errors; corrupted datagrams are typically discarded and UDP does not automatically retransmit.

**"A checksum of 0 always means the packet is corrupted."** Incorrect. For IPv4, a checksum value of 0 can indicate the sender did not compute a checksum. For ordinary IPv6, the checksum is mandatory.

**"A large UDP datagram will automatically be split by UDP."** Incorrect. If fragmentation is needed, that is an IP function; UDP does not split datagrams into independent parts at the transport layer.

**"Calling connect() on UDP creates a connection like TCP."** Incorrect. This operation binds a default peer to the socket in the OS API; there is no UDP handshake.

## 12. Workflow for Analyzing a UDP Datagram

When inspecting UDP traffic, proceed in order:

1. Identify the source/destination IP addresses and the outer IP version wrapping UDP.
2. Read Source Port and Destination Port to identify the two transport-layer endpoints.
3. Check UDP Length; subtract 8 bytes to compute the payload length and compare against the IP payload length.
4. Check Checksum according to IPv4 or IPv6 rules, and determine whether the capture point is affected by checksum offload.
5. If the packet is large, check MTU, IPv4 fragments or IPv6 Fragment Header, and reassembly capability at the destination host.
6. Cross-check the receiving socket, application logs, and application-layer responses; UDP has no built-in ACK to prove a datagram was processed.
7. If reliability or ordering is required, verify whether the application protocol has its own sequence numbers, ACKs, timeouts, and recovery mechanism.

A UDP datagram has a simple structure: two ports to route to a socket, Length to determine boundaries, and Checksum to detect errors. The 8-byte header provides no reliability, ordering, or flow control. When reading a packet capture, combine these four fields with the IP header, MTU, and application behavior to determine where the datagram was sent, how long it is, and how it can be handled at the receiving end.
