# UDP Checksum and the IP Pseudo-Header

UDP has a short 8-byte header and does not establish connections, acknowledge delivery, or retransmit data at the transport layer. Even so, UDP includes a **Checksum** field to detect errors in the header and payload. The checksum calculation also uses an additional data block called a **pseudo-header** derived from the IP header. The pseudo-header is not transmitted as a separate part of the packet; it only participates in the calculation at both ends.

The pseudo-header binds the UDP datagram to its source IP address, destination IP address, and intended transport protocol. As a result, errors involving certain routing or packet delivery fields can be detected when a datagram arrives at the wrong destination or wrong protocol. The calculation differs between IPv4 and IPv6; in particular, the UDP checksum can be omitted in IPv4 under specific rules, whereas in IPv6 it is mandatory in almost all cases.

After this lesson, you will be able to:

- Explain which data parts the UDP checksum protects and its limitations.
- Describe the pseudo-header and why it includes IP addresses in the checksum calculation.
- Distinguish the IPv4 pseudo-header structure from IPv6.
- Compute the checksum using a one's-complement sum over 16-bit words.
- Handle odd-length payloads and understand why the padding byte is not transmitted.
- Distinguish a checksum field equal to 0 from a computed checksum equal to 0.
- Explain UDP checksum rules in IPv4, IPv6, and the IPv6 jumbogram case.
- Use Wireshark and Python examples to inspect checksums, while recognizing the effect of checksum offload.

## 1. The Checksum Field in the UDP Header

The UDP header has four fields, each 16 bits long:

| Field | Size | Role |
|---|---:|---|
| Source Port | 16 bit | Source port; may be 0 if no reply port needs to be specified |
| Destination Port | 16 bit | Destination port for the OS to deliver the datagram to the appropriate socket |
| Length | 16 bit | Total length of the UDP header and payload, in bytes |
| Checksum | 16 bit | Checksum value used to detect errors across the pseudo-header, UDP header, and payload |

The UDP header is at least 8 bytes long. The Length field must therefore be at least 8 for ordinary UDP datagrams. If the payload is 12 bytes long, UDP Length equals 20 bytes: 8-byte header plus 12-byte payload.

The Checksum field occupies the last 16 bits of the header. When computing the checksum to construct a datagram, this field is set to 0 before feeding the header into the calculation. The result is then written into the Checksum field.

```text
+------------------+------------------+
| Source Port      | Destination Port |
| 16 bit           | 16 bit           |
+------------------+------------------+
| Length           | Checksum         |
| 16 bit           | 16 bit           |
+------------------+------------------+
| Application payload                 |
| 0 bytes or more                     |
+-------------------------------------+
```

## 2. What Does the UDP Checksum Protect?

The UDP checksum is computed over three consecutive parts:

1. **IP pseudo-header:** necessary IP fields to bind the datagram to its source address, destination address, and UDP protocol.
2. **UDP header:** all 8 bytes of the header, with the Checksum field set to 0 during calculation.
3. **UDP payload:** data sent by the application.

Thus, the checksum is not computed on the payload alone. It also covers the source port, destination port, UDP length, and fields in the pseudo-header. If the source/destination IP address or protocol is altered in transit without updating the checksum, verification at the receiving side may fail.

The pseudo-header is not added to the packet as a new header. The packet on the network still has only the IP header, UDP header, and payload. The pseudo-header is merely temporary data constructed at both ends from IP and UDP metadata so they compute the same checksum.

### Why Include IP Addresses in the Checksum?

UDP uses ports to dispatch datagrams to sockets, whereas IP addresses identify endpoints at the network layer. If only the UDP header and payload were summed, the checksum would not bind the datagram to its intended source/destination addresses. The pseudo-header helps detect some cases where a packet is delivered to the wrong address or wrong protocol.

The pseudo-header does not turn UDP into a connection-oriented protocol and does not authenticate peer identity. Nor does it protect data against intentional tampering. If an application requires authentication or tamper resistance, it must use an appropriate cryptographic mechanism such as DTLS, IPsec, or an application-layer security protocol.

## 3. The IPv4 Pseudo-Header

For UDP running over IPv4, the pseudo-header consists of the following fields:

| Field | Size | Meaning |
|---|---:|---|
| Source Address | 32 bit | Source IPv4 address |
| Destination Address | 32 bit | Destination IPv4 address |
| Zero | 8 bit | Reserved byte, set to 0 |
| Protocol | 8 bit | IP protocol number; UDP has value 17 (`0x11`) |
| UDP Length | 16 bit | Length of UDP header plus payload |

The IPv4 pseudo-header totals 12 bytes.

```text
+------------------------------------+
| IPv4 Source Address       32 bit   |
+------------------------------------+
| IPv4 Destination Address  32 bit   |
+------------------+-----------------+
| Zero: 8 bit      | Protocol: 8 bit |
+------------------+-----------------+
| UDP Length: 16 bit                 |
+------------------------------------+
```

Protocol 17 indicates that the protected data is UDP. The Zero byte must be 0 and only serves pseudo-header formatting. UDP Length in the pseudo-header must match the length of the UDP datagram whose checksum is being computed.

For example, with IPv4 source `192.0.2.10`, destination `198.51.100.20`, and UDP Length 20 bytes, the pseudo-header can be represented as bytes:

```text
C0 00 02 0A   # Source Address:      192.0.2.10
C6 33 64 14   # Destination Address: 198.51.100.20
00 11 00 14   # Zero, Protocol=17, UDP Length=20
```

The addresses in this example belong to documentation ranges. These bytes are fed into the checksum calculation alongside the UDP header and payload; they are not inserted into the UDP packet.

## 4. The IPv6 Pseudo-Header

For UDP running over IPv6, the pseudo-header has a different size and fields than IPv4:

| Field | Size | Meaning |
|---|---:|---|
| Source Address | 128 bit | Source IPv6 address |
| Destination Address | 128 bit | Destination IPv6 address per pseudo-header semantics |
| Upper-Layer Packet Length | 32 bit | Length of upper-layer data; for ordinary UDP, the UDP datagram length |
| Zero | 24 bit | Three reserved bytes, set to 0 |
| Next Header | 8 bit | Upper-layer protocol code; UDP has value 17 |

The IPv6 pseudo-header totals 40 bytes. It uses 128-bit addresses and a 32-bit length field to fit IPv6.

```text
+------------------------------------+
| IPv6 Source Address       128 bit  |
+------------------------------------+
| IPv6 Destination Address  128 bit  |
+------------------------------------+
| Upper-Layer Packet Length 32 bit   |
+----------------------------+-------+
| Zero: 24 bit               | Next  |
|                            | Header|
|                            | 8 bit |
+----------------------------+-------+
```

Next Header in the pseudo-header identifies the upper-layer protocol being checksummed, namely UDP (17). If the IPv6 packet contains extension headers before UDP, do not take the code of the last extension header in place of UDP in the pseudo-header. The parser must locate the actual UDP header and the protected UDP length.

### Key Differences Between IPv4 and IPv6

- IPv4 addresses in the pseudo-header are 32 bits; IPv6 addresses are 128 bits.
- The IPv4 pseudo-header has an 8-bit Zero byte, 8-bit Protocol, and 16-bit UDP Length.
- The IPv6 pseudo-header has a 32-bit Upper-Layer Packet Length, three Zero bytes, and an 8-bit Next Header.
- The UDP checksum is optional in IPv4, but mandatory in IPv6 under ordinary rules.

## 5. One's-Complement Checksum Algorithm

UDP uses a *one's-complement sum* over 16-bit words in network byte order (big-endian). Calculation steps:

1. Concatenate the pseudo-header, the UDP header with Checksum set to 0, and the payload into a byte sequence.
2. If the total byte count is odd, append one 0 byte at the end solely for checksum calculation.
3. Divide the byte sequence into 16-bit words, reading the first byte as the high part and the second byte as the low part.
4. Add the words using one's-complement addition; any carry exceeding 16 bits is wrapped back into the low 16 bits.
5. Take the bitwise complement (one's complement) of the 16-bit sum after carry folding. The result is the checksum.
6. Write the checksum into the UDP Checksum field.

### Carry Wrapping

If addition exceeds `0xFFFF`, the carry is added back into the low 16 bits. Example:

```text
    0x1234
  + 0xF000
  --------
    0x10234       sum with carry exceeding 16 bits

    0x0234        low 16 bits
  + 0x0001        wrapped carry
  --------
    0x0235

Checksum = one's complement(0x0235) = 0xFDCA
```

When verifying at the receiver, sum all 16-bit words including the checksum field itself. If no error is detected, the final one's-complement sum must equal `0xFFFF` (equivalently, the bitwise-complemented verification result equals 0).

### Odd-Length Payloads

Addition requires 16-bit words. If the payload has an odd number of bytes, append one 0 byte at the end during checksum calculation to form the final 16-bit word. This 0 byte is **not transmitted** and does not increase UDP Length.

Example of a three-byte payload:

```text
Actual bytes:       41 42 43
During checksum:    41 42 43 00
                    ----- -----
                    0x4142 0x4300
```

The padding byte merely gives the calculation an even byte count. UDP Length remains 8-byte header plus 3-byte payload, i.e., 11 bytes.

## 6. Complete Structural Checksum Example

Suppose an application sends an IPv4 datagram with:

- Source IP: `192.0.2.10`.
- Destination IP: `198.51.100.20`.
- Source Port: `40000`.
- Destination Port: `9000`.
- Payload: three ASCII bytes `ABC` (`41 42 43`).

UDP Length equals 11 bytes. When computing the checksum, the UDP header is constructed as follows:

```text
Source Port       40000  -> 9C 40
Destination Port   9000  -> 23 28
UDP Length           11  -> 00 0B
Checksum               0 -> 00 00 (zeroed during calculation)
Payload                   41 42 43
Calculation padding       00 (not transmitted)
```

The 16-bit words summed come from the IPv4 pseudo-header, the UDP header, and the padded payload. The pseudo-header supplies the source/destination addresses, zero byte, protocol 17, and UDP Length 11. After carry wrapping and bit inversion, the result is written into the Checksum field.

Do not compute the checksum solely from the four UDP header fields and payload. Omitting the pseudo-header produces a different value from the standard UDP checksum. Also, do not include the padding byte in UDP Length or transmit that padding byte as payload.

## 7. Checksum Field Equal to 0: IPv4 and IPv6 Differ

This is a common point of confusion when reading packet captures.

### IPv4: Checksum Equal to 0 Means UDP Checksum Is Not Used

In UDP over IPv4, the sender may set the Checksum field to 0 to indicate that no UDP checksum was computed. The receiver must interpret 0 according to this rule rather than treating it as a valid computed checksum.

If a checksum is computed and the final arithmetic result equals 0, the sender encodes the transmitted value as `0xFFFF` to distinguish a computed zero checksum from disabled checksum (field equal to `0x0000`).

### IPv6: Checksum Mandatory in Ordinary Cases

UDP over IPv6 must have a non-zero checksum in the Checksum field. If the calculation result is 0, the sender writes `0xFFFF` as the representation of a computed zero checksum. A checksum field of 0 is generally treated as invalid in IPv6.

There is a narrow standardized exception for certain IPv6 tunnel encapsulations, subject to specific conditions on how the tunnel handles errors and guarantees integrity. This exception must not be applied to ordinary UDP/IPv6 or used to arbitrarily disable checksums on IPv6 sockets.

| Case | Checksum field value | Meaning |
|---|---|---|
| UDP/IPv4 checksum unused | `0x0000` | Checksum omitted per IPv4 rules |
| Computed checksum equals 0 | `0xFFFF` | Computed checksum encoded as all ones |
| Ordinary UDP/IPv6 | Must not be `0x0000` | Checksum mandatory |

## 8. IPv6 Jumbograms and UDP Length Equal to 0

The UDP Length field is only 16 bits long. For ordinary UDP datagrams, it represents total header and payload length, up to 65,535 bytes. IPv6 has a jumbogram mechanism for payloads larger than the normal limit, signaled by the Jumbo Payload option in the IPv6 Hop-by-Hop Options header.

In the case of a UDP/IPv6 jumbogram, the UDP Length field is set to 0 by special rule. The actual length of upper-layer data is obtained from the Jumbo Payload option and used in the IPv6 pseudo-header as the 32-bit Upper-Layer Packet Length. Do not interpret UDP Length equal to 0 in a jumbogram as an empty UDP datagram.

Jumbograms are a special case and are uncommon in ordinary network applications. For ordinary UDP datagrams, UDP Length is at least 8 bytes and must include the header.

## 9. Checksum Detects Errors, Not Cryptographic Authentication

The UDP checksum helps detect many kinds of random bit errors during packet transmission or processing. However, it has limitations:

- A 16-bit checksum is not a Message Authentication Code (MAC) and does not defend against an active attacker who modifies data and recomputes the checksum.
- Certain error patterns can cancel out in a one's-complement sum and go undetected.
- The checksum does not confirm the datagram reached the application, confirm the application processed it, or provide a retransmission mechanism.
- The checksum does not encrypt the payload and does not protect confidentiality.

Therefore, the UDP checksum is a transport-layer transmission error detection mechanism. If an application requires sender authentication or protection against intentional tampering, it needs an appropriately designed cryptographic security mechanism.

## 10. NAT, Address Changes, and Checksum Updates

The pseudo-header contains the source and destination IP addresses. When a NAT device modifies IP addresses in a packet, the UDP checksum must be updated to reflect the new pseudo-header. If NAT changes the UDP port, the UDP header also changes and the checksum must be adjusted accordingly.

In IPv4, if the original UDP checksum is 0 indicating that checksum is not used, the NAT device may keep the value 0 per that rule. For ordinary UDP/IPv6, checksums are mandatory, so intermediate devices must maintain a valid checksum when making permitted modifications.

A wrong checksum after passing through NAT can cause the receiver to drop the datagram. When diagnosing, compare packets before and after the NAT device if possible, checking translated addresses/ports and the corresponding checksum.

## 11. Computing Checksum in Python

The following code illustrates one's-complement checksum calculation and generates a UDP checksum for IPv4. It uses IP addresses, a UDP header with Checksum set to 0, and a payload. This is an educational example; in production applications, use standard socket APIs or battle-tested networking libraries rather than crafting raw packets unnecessarily.

```python
import socket
import struct


def internet_checksum(data: bytes) -> int:
    """Return the 16-bit one's-complement checksum."""
    if len(data) % 2:
        data += b"\x00"

    total = 0
    for offset in range(0, len(data), 2):
        word = (data[offset] << 8) | data[offset + 1]
        total += word

        # Fold carry back into the low 16 bits.
        total = (total & 0xFFFF) + (total >> 16)

    # Fold any remaining carry, then complement.
    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)

    return (~total) & 0xFFFF


def udp_checksum_ipv4(src_ip: str, dst_ip: str,
                      src_port: int, dst_port: int,
                      payload: bytes) -> int:
    udp_length = 8 + len(payload)
    if udp_length > 0xFFFF:
        raise ValueError("UDP/IPv4 datagram exceeds the 16-bit length field")

    udp_header = struct.pack(
        "!HHHH", src_port, dst_port, udp_length, 0
    )
    udp_segment = udp_header + payload

    pseudo_header = (
        socket.inet_aton(src_ip)
        + socket.inet_aton(dst_ip)
        + struct.pack("!BBH", 0, socket.IPPROTO_UDP, udp_length)
    )

    checksum = internet_checksum(pseudo_header + udp_segment)

    # A computed zero is transmitted as all ones.
    return checksum if checksum != 0 else 0xFFFF


value = udp_checksum_ipv4(
    "192.0.2.10", "198.51.100.20", 40000, 9000, b"ABC"
)
print(f"UDP checksum: 0x{value:04X}")
```

`internet_checksum()` appends a 0 byte if the length is odd, sums 16-bit words in big-endian, folds carries, and complements bits. `udp_checksum_ipv4()` builds the IPv4 pseudo-header, builds the UDP header with checksum 0, and computes over the combined data.

### Variant for IPv6

For IPv6, the pseudo-header has 128-bit addresses, 32-bit Upper-Layer Packet Length, three 0 bytes, and Next Header 17:

```python
def udp_checksum_ipv6(src_ip: str, dst_ip: str,
                      src_port: int, dst_port: int,
                      payload: bytes) -> int:
    udp_length = 8 + len(payload)
    if udp_length > 0xFFFF:
        raise ValueError("Example handles ordinary UDP datagrams only")

    udp_header = struct.pack(
        "!HHHH", src_port, dst_port, udp_length, 0
    )
    udp_segment = udp_header + payload

    src = socket.inet_pton(socket.AF_INET6, src_ip)
    dst = socket.inet_pton(socket.AF_INET6, dst_ip)
    pseudo_header = (
        src + dst
        + struct.pack("!I3xB", udp_length, socket.IPPROTO_UDP)
    )

    checksum = internet_checksum(pseudo_header + udp_segment)
    return checksum if checksum != 0 else 0xFFFF
```

This IPv6 snippet only handles ordinary datagrams whose UDP Length fits in the 16-bit field; it does not construct jumbograms. To support jumbograms, you must handle the Jumbo Payload option, set UDP Length to 0, and use the actual 32-bit upper-layer length in the pseudo-header.

## 12. Inspecting UDP Checksums in Wireshark

In Wireshark, open a UDP packet and examine these fields:

- Source Port and Destination Port.
- UDP Length.
- UDP Checksum.
- Checksum status if Wireshark has verified it and has sufficient data.
- IP source/destination to cross-check the pseudo-header.

Commonly useful display filters:

| Filter | Purpose |
|---|---|
| `udp` | Show UDP packets |
| `udp.checksum` | Filter or inspect the UDP checksum field |
| `udp.checksum_bad` | Find packets flagged by Wireshark as having a bad checksum, if this field exists in your version |
| `udp.checksum_good` | Find packets flagged by Wireshark as having a valid checksum, if this field exists in your version |
| `udp.length < 8` | Find UDP Length values smaller than the minimum header, if the packet is decoded sufficiently |
| `udp.port == 53` | Example filter for UDP datagrams with source or destination port 53 |

When seeing a bad checksum, check the following causes before concluding the packet was corrupted on the network:

1. **Checksum offload:** on the sending host, the capture may occur before the NIC computes the actual checksum. Wireshark may report an invalid checksum even though the packet on the wire will be finalized by the NIC.
2. **Capture truncation:** the capture does not contain enough bytes of the UDP datagram or IP packet, preventing complete verification.
3. **Fragmentation:** if the IP packet is fragmented, all fragments must be present and the IP datagram reassembled before checking the UDP checksum.
4. **NAT or intermediate devices:** addresses/ports may have been translated; the checksum must be updated accordingly.
5. **Truly corrupted packet:** if a receiver-side capture still shows a bad checksum after ruling out offload and truncated captures, the datagram may have been corrupted or constructed incorrectly.

To verify, capture at the receiver or at an independent network point such as a switch mirror/TAP. If a bad checksum appears only in the sender capture yet is valid at the receiver, checksum offload is a likely cause to check.

## 13. Workflow for Diagnosing UDP Checksum Issues

When a UDP application fails to receive datagrams or Wireshark displays an invalid checksum, follow this order:

1. **Identify the IP version:** does the packet use IPv4 or IPv6? Zero-checksum rules differ.
2. **Check UDP Length:** for ordinary datagrams, length must be at least 8 bytes and not exceed the actual UDP bytes available after IP reassembly.
3. **Check source/destination addresses:** the pseudo-header must use the packet's exact addresses at the point being inspected.
4. **Check ports and protocol:** confirm the packet is actually UDP (protocol/next header 17) and the ports match expectations.
5. **Check the checksum field:** if the IPv4 field is 0, UDP checksum is skipped; for ordinary IPv6, a field of 0 is invalid.
6. **Check capture point and offload:** compare captures at sender, receiver, and intermediate points if available.
7. **Check fragmentation/truncation:** ensure all fragments and bytes are present to reassemble the datagram.
8. **Cross-check NAT:** if address/port translation occurred, verify the device updated the checksum properly.
9. **Check the application:** if the checksum is valid and the datagram reaches the host without reaching the application, check socket binding, local firewall, receive buffer, and application logic.

A valid checksum only indicates the error check passed; it does not prove the datagram was successfully processed by the application or that the content is trustworthy from a security standpoint.

## 14. Common Misconceptions

- **"The UDP checksum only covers the payload."** Incorrect. It covers the pseudo-header, UDP header, and payload.
- **"The pseudo-header is transmitted as an additional IP header."** Incorrect. It is only constructed to compute the checksum and never appears separately on the wire.
- **"IPv4 and IPv6 use identical pseudo-headers."** Incorrect. Address sizes and length/protocol fields differ.
- **"A checksum field of 0 always means a valid checksum equal to 0."** Incorrect. In UDP/IPv4, zero means the checksum is not used; a computed result of 0 is transmitted as `0xFFFF`.
- **"UDP/IPv6 can arbitrarily disable checksums."** Incorrect in ordinary cases; checksums are mandatory, except in very narrow standardized tunnel cases.
- **"The odd-payload padding byte is sent over the network."** Incorrect. The 0 byte is only added during calculation, not counted in UDP Length and not transmitted.
- **"A valid checksum proves data was not intentionally tampered with."** Incorrect. A checksum is neither a MAC nor a cryptographic signature.
- **"Wireshark reporting a bad checksum on the sender proves the packet is corrupted."** Not necessarily. Checksum offload can cause a sender-side capture to see a value not yet finalized by the NIC.
- **"UDP Length equal to 0 always means an empty datagram."** Incorrect for IPv6 jumbograms, where 0 has special meaning when using the Jumbo Payload option.

## 15. Practice Exercises

1. **Read an IPv4 pseudo-header:** use source address `192.0.2.10`, destination `198.51.100.20`, Protocol 17, and UDP Length 20. Write out the pseudo-header bytes in order and verify the total length of 12 bytes.
2. **Compare IPv6 pseudo-header:** write out the structure consisting of two 128-bit addresses, Upper-Layer Packet Length, three zero bytes, and Next Header 17. Compare with the IPv4 structure.
3. **Compute one's-complement checksum:** use the 16-bit words `0x1234` and `0xF000`, wrap the carry, and take the one's complement. Confirm the result is `0xFDCA`.
4. **Test an odd-length payload:** use payload `ABC`. Confirm that calculation appends `00` at the end while UDP Length remains 11 bytes.
5. **Run Python code:** compute the UDP/IPv4 checksum for the example in the lesson. Create additional even-length and odd-length payloads and compare results.
6. **Observe IPv4/IPv6:** capture UDP packets in a lab and inspect UDP Checksum, IP addresses, and UDP Length. If possible, compare a packet with checksum offload on the sender against a capture on the receiver.
7. **Inspect zero checksum:** use sample packet captures or a lab packet generator to distinguish an IPv4 UDP checksum field of 0 from a computed checksum of 0 encoded as `0xFFFF`. Do not disable checksums on ordinary IPv6 traffic.

Only craft test packets and capture traffic on hosts or networks you are authorized to control. When recording results, note the IP version, addresses, UDP Length, checksum field, and capture point.

## 16. Mastery Check

Before moving on to the next UDP header section, test yourself:

- [ ] Which parts are included in the UDP checksum?
- [ ] Why does the pseudo-header need source address, destination address, and protocol code?
- [ ] How many bytes is the IPv4 pseudo-header and which fields does it contain?
- [ ] In which fields does the IPv6 pseudo-header differ from IPv4?
- [ ] Why does the calculation use 16-bit words and wrap carries around?
- [ ] How are odd-length payloads handled and is the padding byte transmitted?
- [ ] Why can UDP/IPv4 use a checksum field equal to 0?
- [ ] Why must ordinary UDP/IPv6 not set the checksum field to 0?
- [ ] If the checksum calculates to 0, what value is written into the field?
- [ ] What does UDP Length equal to 0 mean in an IPv6 jumbogram?
- [ ] Why does a checksum not replace cryptographic authentication?
- [ ] How do you distinguish a genuine checksum error from checksum offload in Wireshark?

You have mastered this topic when you can construct the right pseudo-header per IP version, compute the one's-complement checksum over all protected data, explain the zero-checksum rules, and investigate checksum warnings in packet captures.

## Key Terms to Remember

| Term | Meaning |
|---|---|
| UDP checksum | 16-bit value detecting errors across the pseudo-header, UDP header, and payload |
| Pseudo-header | IP fields temporarily constructed to include in the UDP checksum calculation |
| One's-complement sum | One's-complement addition with carries wrapped back into the low 16 bits |
| Checksum offload | Mechanism where the NIC computes or verifies checksums instead of the CPU |
| UDP Length | Total byte count of UDP header and payload; minimum 8 for ordinary datagrams |
| Protocol / Next Header | Pseudo-header field identifying the upper-layer protocol; UDP is number 17 |
| Zero checksum (IPv4) | Field value of 0 indicating the UDP checksum is not used |
| CE / ECN | Not a checksum; an IP congestion signaling mechanism |
| IPv6 jumbogram | IPv6 packet with payload exceeding the ordinary limit, using the Jumbo Payload option |
| Data integrity | Data integrity; checksum detects random errors but does not provide cryptographic authentication |
