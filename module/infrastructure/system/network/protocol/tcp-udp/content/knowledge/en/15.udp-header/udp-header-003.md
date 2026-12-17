# Length Includes Both Header and Data

UDP (User Datagram Protocol) is a connectionless datagram transport protocol. Each UDP datagram has a fixed 8-byte header followed by application data. The **Length** field in the UDP header records the total length of the entire UDP datagram, including both the 8-byte header and the data portion.

This rule is critical when reading packet captures, analyzing hex dumps, or troubleshooting encapsulation errors. If you count only data bytes and forget the UDP header, you will misinterpret the Length field and risk confusing UDP length with IP packet length or Ethernet frame length.

## Objectives

After this lesson, you will be able to:

- Identify the position and meaning of the Length field in the UDP header.
- Calculate UDP datagram length from application data length and vice versa.
- Explain why the minimum Length value is 8, even when the datagram carries no data.
- Distinguish UDP Length from IP packet length, Ethernet frame length, and actual captured bytes.
- Read the Length field in a hex dump and verify consistency using Wireshark or tcpdump.
- Recognize the special case of UDP jumbograms over IPv6.

## 1. UDP Header Structure

The UDP header has a fixed length of 8 bytes (64 bits), consisting of four 16-bit fields. The fields are transmitted in network byte order, meaning the most significant byte is sent first.

| Field | Length | Meaning |
|---|---:|---|
| Source Port | 16 bits (2 bytes) | Port of the sending process; may be 0 if no source port is used. |
| Destination Port | 16 bits (2 bytes) | Destination port for the operating system to forward the datagram to the appropriate socket. |
| Length | 16 bits (2 bytes) | Total byte count of the UDP header and UDP data. |
| Checksum | 16 bits (2 bytes) | Error-checking value covering the UDP header, data, and IP pseudo-header. |

Layout:

~~~text
  0               15 16              31
 +------------------+------------------+
 |    Source Port   | Destination Port |
 +------------------+------------------+
 |      Length      |     Checksum     |
 +------------------+------------------+
 |                                     |
 |          Application Data           |
 |                 ...                 |
 +-------------------------------------+

UDP header = 8 bytes
UDP datagram = UDP header + application data
~~~

The Length field is not the length of the payload alone. It includes Source Port, Destination Port, Length, and Checksum.

## 2. UDP Length Formula

Let:

- \(H\) be the UDP header length, always 8 bytes.
- \(D\) be the length of application data carried in the datagram, in bytes.
- \(L\) be the value of the Length field in the UDP header.

For ordinary UDP:

\[
L = H + D = 8 + D
\]

Therefore:

\[
D = L - 8
\]

Examples:

| Application data (D) | UDP header (H) | UDP Length (L) |
|---:|---:|---:|
| 0 bytes | 8 bytes | 8 bytes |
| 1 byte | 8 bytes | 9 bytes |
| 12 bytes | 8 bytes | 20 bytes |
| 100 bytes | 8 bytes | 108 bytes |
| 1,000 bytes | 8 bytes | 1,008 bytes |

A UDP datagram with an empty payload is still valid: its Length field equals 8. That means the datagram contains only the UDP header, with zero bytes of application data. Do not interpret Length equal to 8 as an invalid or malformed datagram.

The Length field is 16 bits wide and can therefore represent values from 0 to 65,535. For ordinary UDP, the smallest valid value is 8. Practical limits also depend on the IP version, IP header length, extension headers, and path MTU. Therefore, do not treat the field's maximum value as a payload size that can always be sent across any network.

### Length Calculation Example

An application sends the string `HELLO WORLD!`, which is 12 ASCII bytes:

\[
D = 12
\]

\[
L = 8 + 12 = 20 \text{ bytes}
\]

The Length field in the UDP header must have the decimal value 20, equivalent to hexadecimal **0x0014**. If this field only recorded 12, it would be missing the 8-byte header.

## 3. Reading the Length Field in a Hex Dump

Consider the first 8 bytes of a UDP datagram:

~~~text
00 35 C0 01 00 14 A1 B2
~~~

Split into four 16-bit fields:

| Bytes | Hex | Interpretation |
|---|---|---|
| 1–2 | 00 35 | Source Port = 0x0035 = 53 |
| 3–4 | C0 01 | Destination Port = 0xC001 = 49,153 |
| 5–6 | 00 14 | Length = 0x0014 = 20 bytes |
| 7–8 | A1 B2 | Checksum = 0xA1B2 |

Since UDP Length is 20 bytes and the header takes 8 bytes, the payload has length:

\[
D = 20 - 8 = 12 \text{ bytes}
\]

If the packet contains exactly 12 bytes of data after the header, the length is consistent. When reading a hex dump, remember that the two bytes `00 14` form a single 16-bit integer in network byte order. Do not read each byte separately as two independent length values.

## 4. How Does UDP Length Differ from IP and Ethernet Lengths?

A UDP packet is encapsulated inside an IP packet, and the IP packet may in turn sit inside an Ethernet frame. Each layer has its own length scope.

~~~text
Ethernet frame
+-----------------------------------------------------+
| Ethernet header | IP packet                         |
|                 +-----------------------------------+
|                 | IP header | UDP datagram          |
|                 |            +----------------------+
|                 |            | UDP header | Payload |
|                 |            |   8 bytes  |    D    |
+-----------------------------------------------------+

UDP Length = 8 + D
IPv4 Total Length = IPv4 header + UDP Length
IPv6 Payload Length = extension headers + upper-layer data
                     (in an example without extension headers:
                      IPv6 Payload Length = UDP Length)
~~~

The length fields have different meanings:

| Field | Scope counted |
|---|---|
| UDP Length | UDP header and UDP payload. |
| IPv4 Total Length | IPv4 header and entire IPv4 payload; this payload holds the UDP datagram if the packet carries UDP. |
| IPv6 Payload Length | Everything after the IPv6 base header, including extension headers and upper-layer data. |
| Ethernet frame length | Ethernet frame bytes according to capture method and tool display conventions; may include Ethernet header, payload, and padding depending on capture point. |
| Captured length | Number of bytes actually captured by the tool in the trace; may be smaller than the on-wire packet size if capture is truncated. |

For example, with IPv4 and no IP options, the IP header is 20 bytes. If UDP Length equals 20 bytes, then IPv4 Total Length is:

\[
20 + 20 = 40 \text{ bytes}
\]

This value of 40 does not include the Ethernet header. When Ethernet is used as the link layer, the frame also contains Ethernet fields and may include padding to meet the minimum frame size. Therefore, seeing a 60-byte frame in a packet capture does not mean UDP Length must equal 60.

For IPv6, the Payload Length field excludes the 40-byte IPv6 base header. With no extension headers, IPv6 Payload Length equals the UDP datagram length. If extension headers are present, that length covers both the extension headers and upper-layer data; hence you must inspect the IPv6 structure before comparing against UDP Length.

## 5. Length Limits and the IPv6 Jumbogram Case

The ordinary UDP Length field is 16 bits wide, so its representable limit is 65,535 bytes for both UDP header and payload. However, actual datagram limits are further constrained by IP:

- With IPv4 and no options, the maximum IPv4 Total Length is 65,535 bytes. Subtracting the minimum 20-byte IPv4 header, a UDP datagram can be at most 65,515 bytes; the corresponding maximum UDP payload is 65,507 bytes.
- With ordinary IPv6 and no extension headers, the IPv6 Payload Length field can represent at most 65,535 bytes. That portion holds the UDP header and payload; the corresponding maximum UDP payload is 65,527 bytes.
- If IP options or IPv6 extension headers are present, the remaining capacity for the UDP datagram is smaller.

These numbers are theoretical limits of packet length fields, not recommended datagram sizes for applications. Path MTU is usually much lower. A large datagram may require IP fragmentation; losing one fragment can prevent the entire datagram from being delivered to UDP. With IPv6, routers do not fragment packets in transit; fragmentation, if needed, is performed by the source.

### UDP Jumbograms over IPv6

IPv6 includes a jumbogram mechanism to carry payloads larger than 65,535 bytes, described in RFC 2675. When using the Jumbo Payload option in an IPv6 Hop-by-Hop Options header, the IPv6 Payload Length field is set to 0 and the Jumbo Payload option supplies a 32-bit length for the IPv6 payload.

In a UDP jumbogram, the UDP Length field is also set to 0 to indicate that the large UDP length is determined via the jumbogram mechanism. This is an IPv6 special case. Do not interpret a UDP Length of 0 in an ordinary UDP packet as a zero-length datagram or a substitute for 8.

Distinguish clearly:

- **UDP Length = 8**: ordinary UDP datagram, with an 8-byte header and an empty payload.
- **UDP Length = 0** in a valid IPv6 jumbogram context: large UDP length determined via the Jumbo Payload option.
- **UDP Length = 0** in ordinary UDP or IPv4: sign of an anomaly or invalid packet.

Jumbograms are uncommon in ordinary application networks. When analyzing, check IPv6 extension headers and the Jumbo Payload option before concluding a Length field of 0 is an error.

## 6. Relationship Between Length and Checksum

The Checksum field immediately follows the Length field. The two fields have different roles:

- Length gives the total byte count of the UDP header and payload.
- Checksum helps detect errors across the UDP header, payload, and IP pseudo-header.

The UDP checksum is computed over a pseudo-header containing source IP address, destination IP address, protocol number, and UDP length, together with the UDP header and data. If the payload has an odd number of bytes, checksum calculation appends a 0 padding byte at the end of the calculation; this padding byte is not transmitted as data and does not increase UDP Length.

In IPv4, the UDP checksum can be omitted by setting the Checksum field to 0. In IPv6, the UDP checksum is normally mandatory, though standards define narrow exceptions for specific cases. Therefore, do not confuse:

- UDP Length equal to 0 in an IPv6 jumbogram context.
- UDP Checksum equal to 0 in UDP/IPv4 indicating no checksum is used.

A packet with a valid Length can still have a bad Checksum. Conversely, a valid Checksum does not prove the application sent valid business content; it only helps detect certain data errors on the transmission path.

## 7. How Applications and the OS Handle Length

Normally, applications do not write the UDP header themselves. When calling `sendto()` or an equivalent API on a UDP socket, the application supplies the payload. The kernel builds the UDP header, chooses or uses the source port, sets the destination port, computes Length, and handles Checksum according to configuration and IP protocol.

Python example:

~~~python
import socket

payload = b"HELLO WORLD!"
udp_header_size = 8
expected_udp_length = udp_header_size + len(payload)

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.sendto(payload, ("192.0.2.10", 9000))

print("Payload bytes:", len(payload))
print("Expected UDP Length:", expected_udp_length)
sock.close()
~~~

Computed output:

~~~text
Payload bytes: 12
Expected UDP Length: 20
~~~

The value 20 is the UDP datagram length the kernel will construct for this payload, assuming ordinary UDP. The application sends 12 bytes; the remaining 8 bytes are generated by the kernel as the UDP header.

On the receiving side, APIs like `recvfrom()` return the payload data to the application along with the source address/port information. The UDP header has already been processed by the kernel at the network stack layer. Applications normally do not receive the 8-byte UDP header directly via an ordinary UDP socket.

A datagram with an empty payload can also be sent via a socket:

~~~python
sock.sendto(b"", ("192.0.2.10", 9000))
~~~

This is a datagram with UDP Length equal to 8. The receiver can receive a datagram with a payload length of 0; that is different from no datagram being sent at all.

## 8. Checking UDP Length with Packet Analysis Tools

### Capturing Packets with tcpdump

You can capture UDP traffic to a test port with:

~~~bash
sudo tcpdump -i eth0 -nn -s 0 -vvv 'udp port 9000'
~~~

Depending on version and formatting, `tcpdump` usually prints the UDP data length or UDP details in its packet summary. To inspect the exact Length field and header bytes, save the capture and open it in Wireshark or use hex-dump mode:

~~~bash
sudo tcpdump -i eth0 -nn -s 0 -XX 'udp port 9000'
~~~

`-s 0` requests capturing the entire packet up to the platform-supported limit. If the snap length is too short, the end of the packet may be missing from the capture, making captured bytes smaller than UDP Length.

### Analysis in Wireshark

Some useful display filters:

| Display filter | Purpose |
|---|---|
| `udp` | Show UDP packets. |
| `udp.port == 9000` | Filter packets with source or destination port 9000. |
| `udp.length == 20` | Find UDP datagrams with total UDP length of 20 bytes. |
| `udp.length < 8` | Find UDP Length values smaller than the minimum header length. |
| `udp.payload` | Find packets with UDP data decoded by Wireshark. |
| `ip.len` | View IPv4 Total Length. |
| `ipv6.plen` | View IPv6 Payload Length. |

Select a packet in Packet Details, expand **User Datagram Protocol**, and examine Source Port, Destination Port, Length, and Checksum. Compare Length against the number of payload bytes decoded by Wireshark:

\[
\text{UDP Length} = 8 + \text{UDP payload length}
\]

If the packet was fragmented at the IP layer, let Wireshark reassemble the fragments before comparing against the entire UDP datagram length. Fragments after the first fragment generally do not contain the UDP header, so you cannot read the UDP Length field directly from individual non-initial fragments.

### Diagnostic Workflow

1. Identify whether the packet is IPv4 or IPv6 and inspect the IP structure, including options or extension headers.
2. Check IP fragmentation. If fragmented, confirm all fragments have been reassembled.
3. Read the first 8 bytes of the UDP header and decode the four 16-bit fields in network byte order.
4. Take the Length value and subtract 8 to compute the payload length of an ordinary UDP datagram.
5. Compare against the decoded UDP payload byte count—do not compare directly with Ethernet frame length.
6. Check captured length and snap length to determine whether the trace was truncated.
7. Check Checksum and Wireshark warnings; consider NIC checksum offload when capturing directly on the sender.

## 9. Common Scenarios

| Observation | Interpretation or next check |
|---|---|
| Length = 8 | Valid datagram with an empty payload, assuming ordinary UDP. |
| Length = 20, payload is 12 bytes | Consistent length: 8 + 12 = 20. |
| Length smaller than 8 | Insufficient room for the UDP header; ordinary packet is invalid. |
| UDP Length larger than remaining UDP bytes in IP payload | Could be a malformed packet, truncated capture, missing fragment, or incomplete reassembly during decoding. Check IP length and fragmentation. |
| UDP Length smaller than available UDP space in IP payload | Could indicate trailing data or inconsistent structure; inspect IP payload, encapsulation, and decoding. |
| UDP Length = 0 | Check whether this is an IPv6 jumbogram with a Jumbo Payload option. |
| Wireshark reports bad checksum on sender | Checksum may not yet have been finalized by the NIC at capture time due to checksum offload; verify with a receiver-side capture before concluding the packet is actually corrupted. |

A trace containing only part of a packet is insufficient to conclude the Length field is wrong. For example, UDP Length stating 1,000 bytes while the capture only stores 200 bytes can result from snap-length truncation. Distinguish the length declared in the header from the data length actually present in the capture file.

## 10. Common Misconceptions

- **Length only counts the UDP payload.** Incorrect; this field counts both the 8-byte UDP header and the payload.
- **A datagram without payload must have Length equal to 0.** Incorrect; ordinary UDP still has a header, so Length is 8.
- **UDP Length and IPv4 Total Length are the same.** Incorrect; IPv4 Total Length also includes the IPv4 header.
- **UDP Length and Ethernet frame length must be equal.** Incorrect; they measure scopes at different layers.
- **An odd-length payload requires adding the padding byte to Length.** Incorrect; the padding byte is for the checksum calculation, not a byte transmitted in the UDP datagram.
- **Checksum equal to 0 and Length equal to 0 mean the same thing.** Incorrect; they are two independent fields, and Length equal to 0 only has special meaning in the context of IPv6 jumbograms.
- **A Length value larger than the bytes visible in a capture always proves a malformed packet.** Incorrect; the capture may be truncated or missing fragments.

## Conclusion

The UDP Length field records the total UDP datagram length, including the 8-byte header and the entire payload. For ordinary UDP, the formula to remember is \(L = 8 + D\), where \(D\) is the number of application data bytes. When analyzing packets, read Length alongside the IP structure, fragmentation, captured length, and Checksum. Properly distinguishing lengths at each layer helps spot malformed packets and avoids confusing UDP data with IP packet size or Ethernet frame size.
