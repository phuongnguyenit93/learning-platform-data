# Zero-Length Datagrams and Length Limits

In module `NETWORK_PROTOCOL_TCP_UDP`, we learn that TCP transfers a connection-oriented byte stream, whereas UDP transfers independent datagrams. TCP numbers bytes, acknowledges them with ACKs, and retransmits data when needed; UDP keeps transport lightweight without establishing connections or guaranteeing delivery and order. Because UDP preserves datagram boundaries, each send operation creates a distinct data unit at the UDP layer. That unit still exists even when the application sends **zero payload bytes**.

An empty UDP datagram is a valid datagram having an 8-byte UDP header and a 0-byte data section. The Length field in the header still holds the value `8`; a value of `0` does not mean an empty datagram in ordinary UDP usage. This lesson explains the Length field structure, empty datagrams, size limits under UDP and IP, MTU/PMTU impact, and how to observe these cases using packet analysis tools.

## 1. UDP Header Structure and the Length Field

The UDP header has a fixed length of 8 bytes, consisting of four 16-bit fields:

| Field | Size | Meaning |
|---|---:|---|
| Source Port | 2 bytes | Source port of the sending socket; in some cases may be 0 to indicate no source port provided. |
| Destination Port | 2 bytes | Destination port for the OS to deliver the datagram to the matching socket. |
| Length | 2 bytes | Total length of the UDP header and UDP data, in bytes. |
| Checksum | 2 bytes | Error-checking value covering the IP pseudo-header, UDP header, and UDP data. |

Illustration:

```text
  0               15 16              31
 +-----------------+-----------------+
 |    Source Port  | Destination Port|
 +-----------------+-----------------+
 |      Length     |     Checksum    |
 +-----------------+-----------------+
 |            UDP data ...           |
 +-----------------------------------+
```

The **Length** field includes both the 8-byte UDP header and the data portion. Therefore:

```text
UDP Length = 8 + UDP payload length
UDP payload length = UDP Length - 8
```

Examples:

| UDP payload | UDP Length in header |
|---:|---:|
| 0 bytes | 8 bytes |
| 1 byte | 9 bytes |
| 12 bytes | 20 bytes |
| 100 bytes | 108 bytes |

The smallest valid value of UDP Length is `8`, because a datagram must always contain a complete UDP header. A Length value smaller than 8 cannot describe a complete UDP header and is considered invalid. This field is transmitted in network byte order (big-endian).

## 2. What Is an Empty UDP Datagram?

An empty UDP datagram (zero-length UDP datagram) is a datagram with a UDP header but no payload. It is not "sending no packet." The application still invokes a send operation, the OS builds the UDP header, fills in ports and Length, computes the checksum according to applicable rules, and passes the datagram down to IP.

For an empty datagram:

```text
UDP header: 8 bytes
UDP payload: 0 bytes
UDP Length: 8
```

For example, an application may use an empty datagram as a control signal or simple notification per its own protocol. Its meaning is defined by the application; UDP itself does not assign "keepalive," "ping," or "finished" semantics to an empty datagram.

### Distinguishing Three Cases

| Case | What happens at the UDP/socket layer |
|---|---|
| No datagram arrives | The application has not received a datagram; it may be waiting, timed out, or there is no traffic. |
| Empty datagram arrives | The application receives a datagram with a 0-byte payload; the datagram boundary is real. |
| Data-bearing datagram arrives | The application receives a datagram with a payload longer than 0 bytes. |

This distinction matters in programming. With stream-based TCP sockets, `recv()` returning 0 bytes usually indicates the peer performed an orderly stream close (EOF). With UDP sockets, receiving an empty payload is a valid datagram; it does not mean the peer closed a connection. UDP has no stream-closing state equivalent to TCP FIN.

## 3. Sending and Receiving Empty Datagrams in Python

The following example creates UDP sockets, sends a zero-payload datagram, and receives that datagram:

```python
import socket

server = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
server.bind(("127.0.0.1", 9000))

client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

# Send a UDP datagram with a 0-byte payload.
sent = client.sendto(b"", ("127.0.0.1", 9000))
print("Bytes of payload sent:", sent)  # 0

payload, peer = server.recvfrom(2048)
print("Received payload:", payload)   # b''
print("Payload length:", len(payload))  # 0
print("Sender:", peer)

client.close()
server.close()
```

`sendto(b"", ...)` still sends a datagram. The return value `0` indicates that 0 payload bytes were sent; it does not mean the send operation failed to create a datagram. On the receiving side, `recvfrom()` returns payload `b''` along with the sender's address. The application can use the address information and its own protocol state to decide how to handle that datagram.

Do not write UDP receive logic like "if payload is empty then the peer closed the connection." That condition fits TCP stream EOF semantics, yet is wrong for UDP. If an application does not want to accept empty datagrams, reject them according to application-protocol rules after receiving the datagram.

## 4. Checksum Still Applies When Payload Is Empty

The UDP checksum protects the IP pseudo-header, UDP header, and UDP data. The pseudo-header contains source address, destination address, protocol, and UDP length, helping detect errors such as a datagram misdelivered to a different destination or protocol. When payload length is 0 bytes, the checksum is still computed over the pseudo-header and UDP header; there is simply no application data to add.

Checksum rules differ between IPv4 and IPv6:

- **IPv4:** the UDP checksum can be omitted. If the checksum field is `0`, it indicates the sender did not supply a UDP checksum. If a computed checksum yields an arithmetic result of 0, the on-wire value is represented as `0xffff` to distinguish it from an omitted checksum.
- **IPv6:** the UDP checksum is mandatory in ordinary usage. The value `0` must not be used to indicate skipping the checksum as in IPv4. Narrow standardized exceptions exist for specialized tunnels, though not as a default for ordinary UDP applications.

Thus, an empty datagram can still carry a non-zero checksum. Do not conclude a datagram is invalid merely because it has no payload. When analyzing checksums, examine the IP version, checksum value, NIC offload status, and capture location; captures on the sending host sometimes show a checksum not yet populated by hardware.

## 5. Length Limits of the UDP Length Field

The Length field is 16 bits wide and thus normally represents values from `0` to `65535`. For ordinary UDP, the minimum length is 8 bytes and the maximum representable value is 65535 bytes for the entire UDP datagram, including the header.

Considering only the UDP header limit:

```text
Maximum UDP datagram = 65535 bytes
UDP header           =     8 bytes
Maximum UDP payload  = 65527 bytes
```

This is a theoretical limit imposed by the UDP Length field. The IP packet wrapping the UDP datagram has its own header, so practical datagram limits also depend on IP version and maximum IP packet size.

### 5.1. IPv4 Limit

The IPv4 Total Length field is 16 bits wide and counts the entire IPv4 packet, including IP header and IP payload. The UDP datagram sits inside the IP payload. With a standard 20-byte IPv4 header and no IP options:

```text
Maximum IPv4 Total Length = 65535 bytes
IPv4 header               =    20 bytes
Maximum UDP datagram      = 65515 bytes
UDP header                =     8 bytes
Maximum UDP payload       = 65507 bytes
```

If the IPv4 header has options, the space left for the UDP datagram shrinks. This is a maximum limit per IPv4 packet length, not a recommendation to transmit such large datagrams on a real network.

### 5.2. IPv6 Limit

In ordinary IPv6 without jumbograms, the IPv6 Payload Length field is 16 bits wide and counts everything after the 40-byte IPv6 base header. This portion may contain extension headers and the UDP datagram. With no extension headers:

```text
Maximum IPv6 Payload Length = 65535 bytes
UDP header                  =     8 bytes
Maximum UDP payload         = 65527 bytes
```

Extension headers consume part of IPv6 Payload Length and reduce the remaining room for UDP. IPv6 has a jumbogram mechanism for payloads larger than 65535 bytes; in that special case, UDP Length is set to `0` and the length is determined via the IPv6 Jumbo Payload option. Do not interpret UDP Length equal to 0 as an empty datagram in an IPv6 jumbogram. For ordinary UDP datagrams, Length must be at least 8 bytes.

## 6. MTU and PMTU Usually Limit UDP Payload Much Further

Although the UDP Length field permits huge datagrams, a network link typically transmits IP packets limited by MTU. Along a path traversing multiple routers, tunnels, or VPNs, **Path MTU (PMTU)** is the smallest limit along the path. UDP does not split payloads into small segments and retransmit individual pieces like TCP; applications must mind datagram sizes to avoid fragmentation or packet loss.

Assume a path MTU of 1500 bytes and no IP options or IPv6 extension headers:

| Case | IP header | UDP header | Max UDP payload in a 1500-byte IP packet |
|---|---:|---:|---:|
| Basic IPv4 | 20 bytes | 8 bytes | 1472 bytes |
| Basic IPv6 | 40 bytes | 8 bytes | 1452 bytes |

Formula:

```text
Max UDP payload = PMTU - IP header - UDP header
```

Example for IPv4:

```text
1500 - 20 - 8 = 1472 bytes UDP payload
```

If an application sends a 2000-byte UDP payload over a path with PMTU 1500, the IP packet cannot cross that link as a single packet. Depending on IP version and configuration, the packet may be fragmented, dropped, or fail if fragmentation is needed yet disallowed by policy.

### IPv4 and IPv6 Fragmentation

- **IPv4:** the source or intermediate routers may fragment IPv4 packets unless the DF flag prevents it. The destination must gather all IP fragments before UDP processes the datagram. If one fragment goes missing, the entire datagram cannot be reassembled and may be discarded.
- **IPv6:** intermediate routers do not fragment packets. If a packet is too large, the router sends ICMPv6 Packet Too Big; the source can reduce size or generate fragments using a Fragment extension header where appropriate.

Fragmentation is an IP-layer mechanism, not UDP splitting a datagram into multiple messages. UDP still sees one complete datagram after IP reassembly succeeds. Losing a single fragment can cause the loss of the entire UDP datagram, even if all other fragments arrive.

Therefore, real-time applications typically choose datagrams small enough to avoid fragmentation along the path. Protocols needing to transfer large amounts of data over UDP can split data into smaller application units themselves, add sequence numbers, detect missing pieces, and reassemble at the application layer; that is logic designed by the application protocol, not a built-in UDP service.

## 7. Distinguishing Length Fields in Packets

When reading captures, distinguish UDP Length from IP length and Ethernet frame length. These fields measure different byte scopes:

| Field | What does it measure? |
|---|---|
| UDP Length | UDP header + UDP payload. |
| IPv4 Total Length | IPv4 header + IP payload (in this case the IP payload contains the UDP datagram). |
| IPv6 Payload Length | Everything after the IPv6 base header, including extension headers if present and the UDP datagram. |
| Frame length | Link-layer frame size seen by the capture tool; depending on capture point and tool, may include link headers, VLAN tags, padding, or exclude FCS. |

IPv4 example without options, with a 12-byte UDP payload:

```text
UDP Length         = 8 + 12  = 20 bytes
IPv4 Total Length  = 20 + 20 = 40 bytes
```

Seeing an Ethernet frame longer than 40 bytes does not mean UDP Length is wrong. The frame also contains the Ethernet header and possibly padding or other link-layer fields. Conversely, never take frame length and treat it as the UDP payload byte count.

## 8. Observing Empty Datagrams and Lengths in Wireshark

In Wireshark, the following display filters help locate UDP datagrams by length:

```text
udp.length == 8
```

Filters datagrams that have a UDP header with no payload. To find datagrams carrying payload:

```text
udp.length > 8
```

To view UDP traffic to or from a specific port:

```text
udp.port == 9000
```

Select a packet and expand **User Datagram Protocol**. Inspect Source Port, Destination Port, Length, and Checksum. For an empty datagram, Length equals `8` and there are no UDP payload bytes after the header.

On Linux, you can use `tcpdump` to observe UDP datagrams:

```bash
sudo tcpdump -ni any -vvv 'udp port 9000'
```

To view packet bytes in hex and ASCII:

```bash
sudo tcpdump -ni any -s 0 -XX 'udp port 9000'
```

For an empty datagram, output can still show the UDP header and UDP length equal to 8, with no payload to decode. When verifying checksums, consider IPv4 vs. IPv6 and capture location before concluding an error.

## 9. Diagnostic Workflow When Empty or Large Datagrams Are Mishandled

Suppose a UDP application receives unexpected empty payloads or only receives small datagrams while large ones are lost. Check in sequence:

1. **Confirm whether datagrams arrive:** use Wireshark or `tcpdump` on the receiving host. Distinguish no UDP packets from UDP packets with Length equal to 8.
2. **Check the Length field:** confirm UDP Length is at least 8, matches the UDP datagram size carried by IP, and payload length equals `Length - 8`.
3. **Check the sending application:** verify whether the transmit buffer is actually empty, whether length is counted in bytes or characters, and whether each send creates an individual datagram.
4. **Check the receiving application:** confirm code distinguishes an empty datagram from a timeout or error; inspect receive buffer size to prevent truncating large datagrams.
5. **Check MTU/PMTU:** compare IP packet size against interface MTU and PMTU. Check tunnels/VPNs and relevant ICMP messages.
6. **Check fragmentation:** for IPv4, look for fragments sharing the same IP Identification and check for missing fragments; for IPv6, check the Fragment header and ICMPv6 Packet Too Big.
7. **Check checksum:** determine whether checksum is enabled per IP version; rule out checksum offload effects when capturing on the sender.

Note: if the UDP receive buffer is smaller than the datagram, the API may return only the data that fits in the buffer and discard the rest of the datagram. The truncated portion is not returned on the next `recvfrom()` call as in a TCP stream. Applications need a sufficiently large buffer or appropriate API/flags to detect truncated datagrams.

## 10. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| An empty datagram means no UDP packet exists. | An empty datagram still has an 8-byte UDP header and UDP Length equal to 8. |
| UDP Length equal to 0 is how an empty payload is represented. | For ordinary UDP, minimum Length is 8; value 0 only has special meaning in IPv6 jumbograms. |
| UDP Length only counts payload. | UDP Length counts both the 8-byte header and the payload. |
| A UDP payload can always be 65527 bytes long on any network. | That is only a theoretical limit from the UDP header; IP packet length and PMTU usually impose much lower limits. |
| UDP automatically splits large datagrams into multiple segments like TCP. | UDP provides no TCP-style segmentation/reassembly; fragmentation may occur at IP or the application must split data itself. |
| `recvfrom()` returning an empty payload means the peer closed the connection. | For UDP, that can be a valid empty datagram; UDP has no EOF/FIN like a TCP stream. |
| Checksum does not need to be computed when payload is empty. | Checksum still covers the pseudo-header and UDP header; enable/disable rules depend on IPv4 vs. IPv6. |

## 11. Key Takeaways

- The UDP header is always 8 bytes long, comprising Source Port, Destination Port, Length, and Checksum.
- UDP Length counts both header and payload; an empty datagram has Length equal to `8`.
- An empty datagram is still a valid send/receive unit, distinct from no datagram arriving.
- Ordinary UDP Length can reach up to 65535 bytes, corresponding to a theoretical max payload of 65527 bytes before considering IP limits.
- With a basic IPv4 header, the max payload under the 65535-byte IP packet limit is 65507 bytes; with ordinary IPv6 without extension headers, the theoretical value is 65527 bytes.
- MTU/PMTU typically limits practical UDP payloads much further; at MTU 1500, basic max payload is 1472 bytes for IPv4 and 1452 bytes for IPv6.
- Fragmentation occurs at IP; losing one fragment can cause the loss of the entire UDP datagram.
- TCP `recv()` returning 0 usually signals EOF; UDP receiving an empty payload is a datagram, not a connection-close signal.
- Wireshark filter `udp.length == 8` helps find datagrams without payload.

When troubleshooting UDP, read the Length field alongside IP version and MTU/PMTU. Clearly distinguish empty datagrams, datagrams truncated by the receive buffer, and datagrams lost in transit to pinpoint the root cause in the application or network path.
