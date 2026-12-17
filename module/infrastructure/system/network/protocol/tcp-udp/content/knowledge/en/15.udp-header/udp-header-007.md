# Checksum Detects Errors, Not Authentication

UDP includes a 16-bit checksum field to detect unintended data modification during transmission. The checksum value is computed over the UDP header, the payload, and a portion of IP metadata called the **pseudo-header**. The pseudo-header ties the check to the source address, destination address, protocol, and datagram length, thereby catching additional routing or misdelivery errors.

A checksum is an error-detection mechanism, not a cryptographic signature. Someone can intentionally alter the payload and recompute a valid checksum. Therefore, the UDP checksum does not verify sender identity, prove data came from a trusted source, or stop an attacker from tampering with the content.

After this lesson, you will be able to:

- Locate the checksum field in the UDP header and describe the data fed into the calculation.
- Explain the role of the pseudo-header and 16-bit one's-complement addition.
- Distinguish UDP checksum rules between IPv4 and IPv6.
- Explain the zero-checksum case in UDP/IPv4 and a computed checksum equal to 0.
- Distinguish the UDP checksum from the IPv4 header checksum and cryptographic authentication mechanisms.
- Recognize that checksum offload can cause sender-side captures to show an unfinalized checksum.
- Analyze checksums in Wireshark and tcpdump, and isolate data corruption errors.

## 1. What Does the UDP Checksum Protect?

UDP is a simple datagram protocol. The UDP header is 8 bytes long, comprising source port, destination port, length, and checksum. The 16-bit checksum field provides error-detection-level integrity checking of the UDP header and payload, combined with the IP pseudo-header.

The checksum can detect many random errors such as flipped bits or data corruption in transit. If verification fails at the receiving end, the datagram is typically dropped. UDP does not send ACKs or retransmissions to recover from errors; if an application needs redelivery, it must implement its own mechanism or use a higher-layer protocol.

The checksum does not guarantee detecting every change. Some error patterns can produce the same checksum because the checksum is only 16 bits wide and uses one's-complement addition. More importantly, the checksum has no secret key: anyone modifying the packet can recompute the checksum to match the altered payload.

## 2. The UDP Header and Checksum Field

The UDP header has a fixed 8-byte structure:

```text
  0                   15 16                  31
 +----------------------+----------------------+
 | Source Port          | Destination Port     |
 +----------------------+----------------------+
 | Length               | Checksum             |
 +----------------------+----------------------+
 | Payload ...                                 |
 +---------------------------------------------+
```

| Field | Size | Meaning |
|---|---:|---|
| Source Port | 16 bit | Source port; may be 0 if no source port is used |
| Destination Port | 16 bit | Destination port of the receiving application |
| Length | 16 bit | Length of UDP header plus payload, in bytes |
| Checksum | 16 bit | Verification value for the UDP header, payload, and pseudo-header |

The minimum Length is 8 bytes because the UDP header is always 8 bytes. For ordinary datagrams, payload length equals `UDP Length - 8`. The UDP checksum uses this length in both the header and pseudo-header.

## 3. What Is the Pseudo-Header?

In addition to the UDP header and payload, the checksum covers a logical structure called the pseudo-header. The pseudo-header is not transmitted as a separate header on the wire. It is constructed from selected IP header fields to participate in the checksum calculation.

For IPv4, the pseudo-header contains:

- Source IPv4 address.
- Destination IPv4 address.
- One zero byte.
- Protocol field with value 17, indicating UDP.
- 16-bit UDP Length.

```text
IPv4 pseudo-header (12 bytes)
+-------------------------------+
| Source IPv4 Address (32 bit)  |
+-------------------------------+
| Destination IPv4 (32 bit)     |
+--------+----------+-----------+
| Zero   | Protocol | UDP Length|
| 8 bit  | 8 bit    | 16 bit    |
+--------+----------+-----------+
```

For IPv6, the pseudo-header uses IPv6 source and destination addresses, a 32-bit UDP length, three zero bytes, and the Next Header field with value 17. Because addresses are longer, the IPv6 pseudo-header is longer than the IPv4 pseudo-header.

The pseudo-header binds the checksum to part of the IP context. For example, if the destination address is altered while the UDP header and payload remain unchanged, the calculation at the receiving end will no longer match. It also incorporates protocol and length metadata into the check.

The pseudo-header participates only in the calculation. Routers do not append the pseudo-header to the packet, and applications do not see it as part of the UDP payload.

## 4. Which Bytes Are Included in the Checksum?

The UDP checksum calculation uses the following parts in logical order:

1. The IPv4 or IPv6 pseudo-header.
2. The UDP header, with the Checksum field set to 0 when computing a new value.
3. All UDP payload.

Bytes are grouped into 16-bit words in network byte order (big-endian). If the total byte count is odd, a zero byte is appended at the end solely to perform the calculation. This padding byte is not transmitted as payload and does not increase UDP Length.

For example, if the payload has 5 bytes:

```text
Actual payload:     A1 B2 C3 D4 E5
During checksum:    A1 B2 | C3 D4 | E5 00
                                      ^
                              zero byte for padding only
```

After summing the 16-bit words using one's-complement addition, the checksum is the bitwise complement of the carry-folded sum. The receiver performs the corresponding verification over the received data.

## 5. 16-Bit One's-Complement Addition

The UDP checksum uses 16-bit one's-complement addition. General calculation steps:

1. Split the data into 16-bit words in big-endian order.
2. Add the words using end-around carry addition.
3. If a carry bit exceeds 16 bits, add that carry back into the low 16 bits.
4. Repeat until no carry remains.
5. Invert all bits of the 16-bit sum to produce the checksum.

Illustrative example using just three 16-bit words:

```text
0x1234 + 0x5678 + 0x9ABC = 0x10368

Fold carry:
0x0368 + 0x0001 = 0x0369

Invert bits:
~0x0369 = 0xFC96
```

In an actual datagram, the sum also includes the pseudo-header and UDP header, not just the payload. The example above only demonstrates carry folding and complementing.

At the receiving end, an equivalent check is to sum all words including the checksum field itself. If the final one's-complement sum equals `0xFFFF`, the checksum is valid under this check. Any other value indicates data mismatch or an incomplete capture/interpretation.

## 6. UDP Checksum on IPv4

In UDP over IPv4, the checksum is optional per the UDP specification. If the sender does not use a checksum, the Checksum field is set to `0x0000`. The receiver recognizes this value as checksum disabled and performs no UDP checksum check for that datagram.

If the sender computes a checksum and the calculation yields `0x0000`, the value transmitted on the wire must be represented as `0xFFFF` to distinguish it from the no-checksum case. The two cases therefore differ:

| Value on wire | Meaning in UDP/IPv4 |
|---|---|
| `0x0000` | Sender did not provide a UDP checksum |
| `0xFFFF` | Checksum present; also how a computed result of 0 is represented |
| Other values | Checksum computed and transmitted normally |

Disabling IPv4 checksums may be used in specialized environments that already have error protection at another layer, but it reduces error-detection capability at the UDP layer. Do not disable checksums merely to save a few CPU operations without evaluating the network path, hardware, and data integrity requirements.

## 7. UDP Checksum on IPv6

For UDP over IPv6, the checksum is mandatory in ordinary cases. The sender must compute the checksum and the receiver checks it. UDP/IPv6 datagrams with a checksum field of 0 are normally discarded.

This rule matters because IPv6 has no IP-layer header checksum like IPv4. The UDP checksum also includes the IPv6 pseudo-header, protecting source/destination address context and UDP length in the check.

IPv6 has standardized exceptions for specific tunnel types that have their own protection mechanisms. Those are specialized modes requiring explicit configuration and compliance with relevant RFCs; do not extrapolate them to mean ordinary UDP/IPv6 can omit checksums.

## 8. Distinguishing UDP Checksum from IP Header Checksum

IPv4 has its own header checksum protecting only the IPv4 header. Routers may update IPv4 header fields such as TTL and therefore must update the IPv4 header checksum at each hop.

The UDP checksum has a different scope: UDP header, payload, and pseudo-header. It is computed at the sender and verified at the receiver; ordinary routers do not alter the UDP payload or recompute the UDP checksum when forwarding.

IPv6 has no IP-layer header checksum. Even so, ordinary UDP/IPv6 still requires a UDP checksum.

| Mechanism | Protection scope | Present in IPv4? | Present in IPv6? |
|---|---|---|---|
| IP header checksum | IPv4 header | Yes | No |
| UDP checksum | UDP header, payload, and IP pseudo-header | Yes, though may be 0 to omit | Mandatory in ordinary cases |
| TCP checksum | TCP header, payload, and IP pseudo-header | Yes | Yes |

Do not see a valid IPv4 header checksum and assume the UDP payload is valid too. The two checks have independent scopes.

## 9. Checksum Detects Errors, Yet Does Not Authenticate

The UDP checksum uses no secret key. Any device or person capable of crafting packets can recompute the checksum after modifying the payload. Therefore, a checksum does not prove:

- The packet was sent by the exact person or server the application expects.
- The payload was not intentionally modified.
- The content came from an authenticated communication session.
- The data was not replayed by another party.

For example, a UDP packet carries the command `SET MODE=A`. If an attacker can modify the payload to `SET MODE=B`, they can also compute a new checksum matching the modified payload. A receiver checking only the checksum will still accept the packet because the arithmetic passes.

A 16-bit checksum can also suffer collisions: two different data patterns can produce the same checksum value. This is a natural limitation of a short error-detection code, not an isolated implementation bug.

If authentication and protection against intentional tampering are needed, the application requires cryptographic mechanisms such as a MAC (Message Authentication Code), digital signature, or an appropriate security protocol. For instance, HMAC uses a shared secret key; DTLS protects UDP datagrams using TLS security tailored for datagrams; IPsec can protect traffic at the IP layer. The choice depends on the trust model and system architecture.

## 10. UDP Checksum and IP Fragmentation

A UDP datagram may be split into multiple IP fragments if its size exceeds the path limit and fragmentation is used. The UDP checksum is computed over the entire logical UDP datagram, not as a separate checksum for each IP fragment.

At the receiving side, IP must reassemble the fragments back into the datagram before UDP can inspect the UDP header and checksum. If a fragment is missing or reassembly fails, the entire datagram cannot be delivered up to UDP as a complete datagram.

This means:

- A single IP fragment alone is insufficient to verify the UDP checksum of the entire datagram.
- Losing one fragment can cause the entire UDP datagram to be discarded, even if all other fragments arrive.
- The UDP checksum does not replace mechanisms for detecting missing fragments or IP reassembly.
- Avoiding fragmentation by keeping datagrams within the MTU usually reduces the risk of losing the whole datagram due to a single missing fragment.

With IPv6, intermediate routers do not fragment packets on behalf of the sender; if fragmentation is needed, the sender uses the Fragment extension header per IPv6 rules. The UDP checksum still applies to the UDP datagram after IP reassembly.

## 11. Checksum Offload and "Incorrect" Results in Captures

Modern NICs may support checksum offload. With transmit checksum offload, the OS prepares the packet and lets the NIC compute the final checksum right before putting it on the wire.

If a capture is taken on the sending host before the NIC finishes the calculation, Wireshark may see an unpopulated or partial checksum field and mark it `incorrect` or `unverified`. The actual packet on the wire may still carry a valid checksum.

Common scenarios:

- A capture on the sender reports a bad UDP checksum, while a capture on the receiver shows a valid checksum.
- Results differ across captures taken at the host, a switch mirror port, and the receiving device.
- Offload or packet batching makes captured packet shapes differ from datagrams observed on the wire.

When encountering checksum warnings:

1. Determine whether the capture point is before or after the NIC.
2. Check the checksum offload status of the interface.
3. Compare captures at both sender and receiver if possible.
4. Check whether the packet is fragmented and whether the capture includes all fragments.
5. Only conclude there is a checksum error on the wire when supported by evidence from an appropriate observation point.

Do not disable offload on production machines merely to make captures look "clean." If testing is required, run it in a controlled environment and document the initial configuration.

## 12. Example of Inspecting Checksums in Wireshark

Open a UDP packet and expand the User Datagram Protocol section in Packet Details. You can observe:

- Source Port and Destination Port.
- UDP Length.
- UDP Checksum.
- Checksum verification status analyzed by Wireshark, if sufficient data is present.

Useful display filters:

```text
udp
udp.checksum == 0
udp.checksum_bad
udp.length < 8
ip.checksum_bad
```

Field names for bad checksums can vary by Wireshark version. If a filter is unrecognized, select the checksum field or expert warning directly in Packet Details to build a display filter.

When inspecting `udp.checksum == 0`, check whether the packet is IPv4 or IPv6. Zero can indicate an unused checksum in UDP/IPv4; for ordinary UDP/IPv6, a zero checksum is invalid. Also check the capture point and offload before concluding a packet is corrupted.

## 13. Capturing Packets with tcpdump

On Linux, you can save UDP traffic for analysis:

```bash
# Capture UDP to an example destination host on port 5353
sudo tcpdump -nn -i any 'host 198.51.100.90 and udp port 5353' -s 0 -w udp-checksum.pcap

# Display packets and detailed protocol info
sudo tcpdump -nn -vvv 'host 198.51.100.90 and udp port 5353'
```

To verify checksums, open the pcap in Wireshark and inspect UDP Checksum along with the IP pseudo-header context. If capturing on the sender, account for checksum offload. If data corruption in transit is suspected, capturing at both ends helps determine whether payload and checksum changed between the two points.

## 14. Example of Computing a UDP/IPv4 Checksum in Python

The following code illustrates how to compute the UDP checksum for an IPv4 datagram. It constructs the pseudo-header, the UDP header with initial checksum 0, appends the payload, pads a zero byte if the total length is odd, and then performs one's-complement addition.

```python
import socket
import struct


def internet_checksum(data: bytes) -> int:
    if len(data) % 2:
        data += b"\x00"

    total = 0
    for offset in range(0, len(data), 2):
        word = (data[offset] << 8) | data[offset + 1]
        total += word
        total = (total & 0xFFFF) + (total >> 16)

    while total >> 16:
        total = (total & 0xFFFF) + (total >> 16)

    return (~total) & 0xFFFF


def udp_ipv4_checksum(src_ip: str, dst_ip: str, src_port: int, dst_port: int, payload: bytes):
    udp_length = 8 + len(payload)
    pseudo_header = struct.pack(
        "!4s4sBBH",
        socket.inet_aton(src_ip),
        socket.inet_aton(dst_ip),
        0,
        socket.IPPROTO_UDP,
        udp_length,
    )
    udp_header = struct.pack(
        "!HHHH", src_port, dst_port, udp_length, 0
    )

    value = internet_checksum(pseudo_header + udp_header + payload)
    return value if value != 0 else 0xFFFF
```

Usage example:

```python
checksum = udp_ipv4_checksum(
    "192.0.2.10", "198.51.100.90", 53000, 5353, b"hello"
)
print(f"UDP checksum: 0x{checksum:04x}")
```

The IP addresses used in the example belong to documentation ranges. The code merely demonstrates the checksum calculation; it creates no sockets, sends no packets, and does not replace battle-tested networking libraries. For UDP/IPv6, the pseudo-header has a different structure and must use 128-bit addresses and UDP length per IPv6 rules.

## 15. Workflow for Isolating Checksum Errors

When the receiver reports a bad UDP checksum or packets are discarded:

1. **Identify IP version:** check whether the packet uses IPv4 or IPv6 to apply the right checksum rules.
2. **Check UDP Length:** confirm length is at least 8 bytes and matches the reassembled datagram size.
3. **Check checksum field:** if IPv4 and the field is 0, checksum may be disabled; for ordinary IPv6, zero is invalid.
4. **Check pseudo-header:** verify source/destination addresses, protocol/next header, and UDP length.
5. **Check payload:** compare bytes at sender and receiver, paying attention to odd-length payloads and calculation-only padding bytes.
6. **Identify capture point:** check checksum offload and whether capture occurs before or after the NIC.
7. **Check fragmentation:** if the packet is fragmented, ensure the capture has all fragments and IP reassembly succeeds.
8. **Cross-check intermediate devices:** check whether NAT, tunnels, firewalls, or packet-modifying software updated the checksum properly.
9. **Distinguish random errors from tampering:** a valid checksum does not prove the payload was not intentionally altered; cryptographic authentication is needed if your threat model requires it.

| Symptom | Possibility | Next check |
|---|---|---|
| Bad checksum only in sender-side capture | TX checksum offload or capture point before NIC | Compare receiver capture and offload status |
| Bad checksum at receiver and payload differs from sender | Data corrupted or packet modified in transit | Capture both ends, check NIC, tunnels, and intermediate devices |
| UDP/IPv4 checksum equal to 0 | Sender does not use checksum | Confirm configuration and data integrity requirements |
| UDP/IPv6 checksum equal to 0 | Invalid datagram in ordinary cases | Check sender, and whether a tunnel exception is properly configured |
| Missing fragment or reassembly failure | Incomplete UDP datagram | Check IP fragmentation, MTU, and packet loss |
| Valid checksum yet content intentionally altered | Checksum is not an authentication mechanism | Use MAC, signatures, or a security protocol |

## 16. Common Misconceptions

- **"A valid checksum proves the sender is trustworthy."** Checksums have no secret key and do not authenticate the sender.
- **"The UDP checksum is only computed on the payload."** The calculation includes the UDP header, payload, and IP pseudo-header.
- **"The IPv4 header checksum also protects the UDP payload."** The IPv4 header checksum protects only the IPv4 header; UDP checksum has its own scope.
- **"A UDP/IPv4 checksum of 0 is always an error."** Zero means no checksum is used in UDP/IPv4.
- **"UDP/IPv6 can also omit checksums arbitrarily."** Ordinary UDP/IPv6 requires checksums; zero can appear only in standardized tunnel exceptions.
- **"The odd-payload padding byte is sent on the network."** The zero byte is used only during checksum calculation and is not in the datagram.
- **"If Wireshark reports a bad checksum, the packet on the wire is definitely bad."** Sender-side captures can occur before the NIC completes checksum offload.
- **"The checksum guarantees detecting every error."** A 16-bit checksum can have collisions and does not defend against intentional modification.
- **"The UDP checksum retransmits corrupted datagrams."** UDP does not automatically retransmit; the application or upper protocol must decide how to handle it.

## 17. Key Takeaways

The UDP checksum detects many random errors using a 16-bit one's-complement sum over the pseudo-header, UDP header, and payload. The pseudo-header feeds source/destination IP addresses, protocol, and length into the check. UDP/IPv4 may omit the checksum by setting the field to zero; ordinary UDP/IPv6 requires the checksum.

A checksum is not cryptographic authentication. Anyone altering a packet can recompute the checksum, and 16-bit checksums can collide. When protection against spoofing or intentional tampering is required, use a MAC, signature, or an appropriate security protocol. When diagnosing a bad checksum, check IP version, pseudo-header, payload, fragmentation, capture point, and checksum offload before concluding data was actually corrupted on the wire.
