# Meaning of Zero Checksum in IPv4

In UDP running over IPv4, the 16-bit **Checksum** field has a special convention: if the entire field equals `0x0000`, the sender is indicating that **it is not using a UDP checksum** for that datagram. This is a special case of UDP over IPv4; it does not mean a checksum was computed and happened to yield a valid result of 0.

If the UDP checksum calculation actually produces a 16-bit result of 0, the sender must transmit the value `0xFFFF` in the Checksum field to distinguish it from the no-checksum state. The distinction between these two values is critical when reading packet captures, diagnosing data errors, and evaluating corruption detection capability.

## 1. Where Is the UDP Checksum Field Located?

The basic UDP header is 8 bytes long, consisting of four fields:

| Field | Size | Meaning |
|---|---:|---|
| Source Port | 16 bit | Source port; may be 0 if no source port is used |
| Destination Port | 16 bit | Destination port |
| Length | 16 bit | Total length of UDP header and UDP data, in bytes |
| Checksum | 16 bit | Error-checking value or special value 0 in UDP/IPv4 |

UDP header diagram:

~~~text
  0                   1                   2                   3
  0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
 +-------------------------------+-------------------------------+
 |          Source Port          |       Destination Port        |
 +-------------------------------+-------------------------------+
 |             Length            |            Checksum           |
 +-------------------------------+-------------------------------+
 |                         UDP data ...                          |
 +---------------------------------------------------------------+
~~~

The Checksum field does not check only the UDP header and data. When UDP runs over IPv4, the calculation also includes an **IPv4 pseudo-header** containing the source IP address, destination IP address, protocol number, and UDP length. The pseudo-header only participates in the calculation; it is not inserted as a separate part of the UDP datagram.

## 2. What Does `0x0000` Mean in UDP/IPv4?

By UDP-over-IPv4 convention, a Checksum value of `0x0000` means the sender did not generate a checksum for the datagram. This is an option permitted by the protocol in IPv4.

That means:

- The sender does not provide a UDP checksum value for the receiver to verify.
- The receiver cannot use the UDP checksum to detect errors in the UDP header, UDP data, or pseudo-header fields of that datagram.
- The datagram can still be forwarded and delivered to the application if other checks and protocol conditions succeed.
- A value of 0 is not proof that the datagram is definitely corrupted; it simply indicates the UDP checksum was omitted.

Distinguish these two situations clearly:

| Value on the wire | Meaning |
|---|---|
| `0x0000` | The sender is not using a UDP checksum in IPv4 |
| `0xFFFF` | Transmitted checksum value; when the one's-complement calculation yields 0, the value 0 is encoded as all 1 bits |

Consequently, when Wireshark displays a UDP checksum of 0 in an IPv4 packet, you should not interpret it as "checksum correctly equals 0" or "valid checksum". The accurate interpretation is **checksum not used**.

## 3. Why Is a Computed Checksum of 0 Transmitted as `0xFFFF`?

UDP uses a 16-bit one's-complement sum (*one's-complement sum*) to compute the checksum. In this calculation, the final result is bitwise inverted. A special case arises when the resulting value is all zero bits (`0x0000`).

If the sender wrote `0x0000` directly, the receiver would misinterpret it as the sender choosing to omit the checksum. Therefore, UDP/IPv4 specifies encoding a computed result of 0 as `0xFFFF` before writing it into the Checksum field.

This rule creates an unambiguous distinction:

- `0x0000`: checksum absent.
- `0xFFFF`: checksum present, which may in fact be the encoding of a calculated result equal to 0.

`0xFFFF` is not an error indicator. It is a valid checksum value on the wire.

## 4. Which Parts Is the UDP Checksum Computed Over?

When a checksum is used, the calculation covers three parts in order:

1. The IPv4 pseudo-header.
2. The UDP header, with the Checksum field temporarily set to 0 during calculation.
3. All UDP data.

The IPv4 pseudo-header is 12 bytes long:

| Pseudo-header field | Size | Content |
|---|---:|---|
| Source Address | 4 bytes | Source IPv4 address |
| Destination Address | 4 bytes | Destination IPv4 address |
| Zero | 1 byte | Reserved byte, set to 0 |
| Protocol | 1 byte | Value 17 for UDP |
| UDP Length | 2 bytes | Length of UDP header plus UDP data |

~~~text
  +-------------------------------+
  |       IPv4 Source Address     | 4 bytes
  +-------------------------------+
  |     IPv4 Destination Address  | 4 bytes
  +---------------+---------------+
  |     Zero      |   Protocol    | 1 + 1 bytes
  +-------------------------------+
  |           UDP Length          | 2 bytes
  +-------------------------------+
~~~

The pseudo-header helps bind the UDP datagram to the corresponding source address, destination address, protocol, and length. It helps detect errors such as a datagram being delivered to an inappropriate address context or a length-related field being modified without updating the checksum.

The pseudo-header is not an additional header sent over the network. Upon receiving a packet, UDP retrieves the necessary values from the IPv4 header to reconstruct the pseudo-header for verification.

## 5. UDP Checksum Calculation Algorithm

The steps for computing the checksum when the sender chooses to use it:

1. Construct the IPv4 pseudo-header from source address, destination address, Protocol, and UDP Length.
2. Build the UDP header; temporarily set the Checksum field to 0.
3. Append the UDP header and UDP data after the pseudo-header.
4. If the total byte count is odd, append one 0 byte at the end solely for checksum calculation.
5. Split the byte sequence into 16-bit words in network byte order.
6. Sum the words using 16-bit one's-complement addition; carry bits exceeding 16 bits are wrapped back into the low part.
7. Bitwise invert the final sum to obtain the checksum.
8. If the result is `0x0000`, write `0xFFFF` into the Checksum field; all other results are written as-is.

General formula:

\[
Checksum = \sim \operatorname{One'sComplementSum}_{16}
(PseudoHeader + UDPHeader + Data)
\]

The symbol `~` denotes bitwise inversion. During calculation, the Checksum field in the UDP header must be 0. Any padding byte if needed is not transmitted as part of the datagram and does not increase UDP Length.

At the receiving end, if the Checksum field is non-zero, UDP recomputes over the pseudo-header, UDP header, data, and received checksum. The one's-complement sum after carry wrapping must be `0xFFFF` for the datagram to pass verification. If the Checksum field is 0 in IPv4, the receiver understands no checksum was provided and skips UDP checksum verification.

## 6. Example of Reading an IPv4 UDP Datagram

Suppose a host sends a UDP datagram:

~~~text
IPv4 source:      192.0.2.10
IPv4 destination: 198.51.100.20
Protocol:         17 (UDP)
UDP source port:  53000
UDP dest port:    9000
UDP Length:       28 bytes
UDP Checksum:     0x0000
UDP data:         20 bytes
~~~

UDP Length 28 bytes consists of an 8-byte header and 20 bytes of data. Checksum equal to `0x0000` indicates the sender omitted UDP checksum checking under the IPv4 mechanism.

From this packet we can conclude:

- The datagram has an 8-byte UDP header and a 20-byte payload.
- The outer IP protocol is UDP (Protocol 17).
- No UDP checksum is provided.
- We cannot rely on the UDP checksum to verify the integrity of the UDP header, payload, and pseudo-header.

We cannot conclude that the payload is definitely error-free. Other mechanisms such as Ethernet link checking, IPv4 header checksum, or application-layer checks may still exist, but they have different protection scopes.

## 7. Distinguishing UDP Checksum from IPv4 Header Checksum

IPv4 has its own Header Checksum field, which only checks the IPv4 header. The UDP checksum checks the pseudo-header, UDP header, and UDP data. The two checksum fields have different scopes:

| Characteristic | IPv4 Header Checksum | UDP Checksum |
|---|---|---|
| Location | IPv4 header | UDP header |
| Length | 16 bit | 16 bit |
| Scope | IPv4 header only | Pseudo-header + UDP header + UDP data |
| Checks application payload | No | Yes, if checksum is used |
| Can be 0 to mean skipping checksum? | No under UDP/IPv4 convention | Yes, `0x0000` indicates no checksum used |
| Updated by router when TTL changes? | Yes, because TTL belongs to the IPv4 header | No, because TTL is not in the UDP pseudo-header |

A router decrementing the TTL of an IPv4 packet must update the IPv4 Header Checksum. Decrementing TTL does not alter the UDP checksum because TTL does not participate in the pseudo-header. Conversely, if NAT modifies the source/destination IP address or UDP port, an active UDP checksum needs to be updated because those values participate in the calculation.

## 8. How Does NAT Handle a Zero UDP Checksum?

NAT typically changes IP addresses and may also change UDP ports. These fields are relevant to the UDP checksum:

- Source and destination IP addresses belong to the pseudo-header.
- Source Port and Destination Port belong to the UDP header.
- UDP Length belongs to the UDP header and pseudo-header.

If a UDP/IPv4 datagram has a non-zero checksum, NAT must update the checksum to reflect the new fields. The device can recompute the checksum or apply an appropriate incremental update.

If the UDP Checksum field is 0, the datagram is using IPv4's no-checksum mode. NAT may keep the value 0 when translating addresses/ports; it does not need to generate a new checksum merely because it modified those fields. Specific rules and behaviors must still adhere to the protocol and NAT device in use.

This is an important distinction when analyzing packets on both sides of NAT: IP addresses and ports may differ, while the UDP Checksum remains 0 on both sides.

## 9. Why Does IPv4 Allow Omitting the UDP Checksum?

UDP was designed as a simple transport protocol that preserves datagram boundaries and has no built-in ACK or retransmission mechanism. In some IPv4 environments, an application or system may choose to omit the UDP checksum to reduce computation cost. This is a situational choice, not a default recommendation for every application.

When omitting the checksum, understand the trade-offs:

- The receiver will not detect many forms of data corruption that the UDP checksum could catch.
- A packet may be delivered to the application even if the payload was altered by a transmission error undetected by other layers.
- The application must have its own integrity check if the content needs protection.
- Omitting the checksum also does not make UDP reliable; UDP inherently does not guarantee retransmission or ordering.

For applications transferring important data, using the UDP checksum is usually the safer choice. If protection against intentional tampering is required, a 16-bit checksum is insufficient; cryptographic authentication mechanisms such as TLS, DTLS, or an appropriate security protocol are needed.

## 10. Comparing UDP/IPv4 and UDP/IPv6

Checksum rules differ sharply between the two IP versions:

| Aspect | UDP over IPv4 | UDP over IPv6 |
|---|---|---|
| UDP checksum | Can be omitted via `0x0000` field | Mandatory in ordinary cases |
| Pseudo-header | Source/destination IPv4 addresses, Zero, Protocol, UDP Length | Source/destination IPv6 addresses, Upper-Layer Packet Length, and Next Header |
| Checksum field equal to 0 | Indicates checksum is not used | Invalid in ordinary UDP/IPv6 operation |
| Zero-checksum exception | Standard convention of UDP/IPv4 | Only certain specialized tunnel modes permitted by standards under strict conditions |

IPv6 requires the UDP checksum to protect the integrity of the datagram and pseudo-header. Standardized exceptions exist for certain specialized UDP/IPv6 tunnels, but they must satisfy specific conditions regarding encapsulation and error checking at another layer. Tunnel exceptions must not be generalized into a rule for ordinary UDP/IPv6 applications.

Therefore, if Wireshark shows a UDP checksum of 0, first check whether the packet uses IPv4 or IPv6. With UDP/IPv4, 0 indicates the checksum was omitted. With ordinary UDP/IPv6, a zero checksum is an anomaly to investigate, unless a standardized tunnel exception is in use.

## 11. Does a Zero UDP Checksum Mean the Packet Is Unprotected?

Such an absolute conclusion cannot be drawn. It only tells you that **the UDP checksum does not protect that datagram**. The packet may still be checked by other mechanisms:

- Ethernet FCS can detect some errors over a single Ethernet link hop.
- IPv4 Header Checksum protects the IPv4 header, not the UDP payload.
- The application may use its own checksum, hash, or authentication code for the content.
- TLS/DTLS or another security protocol may protect integrity and authentication at a higher layer.

However, these mechanisms do not substitute for one another. Ethernet FCS is typically checked and stripped at each link hop; it provides no end-to-end guarantee for application content. IPv4 Header Checksum covers only the IP header. An unkeyed hash can detect changes without authenticating the data source. TLS/DTLS provide cryptographic protection according to their security models.

## 12. Inspecting UDP Checksums in Wireshark

Select a UDP packet in Wireshark, expand **User Datagram Protocol**, and look at the `Checksum` field. You may encounter statuses such as:

- `0x0000`: checksum is not used in UDP/IPv4.
- `Good`: Wireshark verified the checksum as valid based on the captured data.
- `Bad`: checksum does not match the calculation performed by Wireshark.
- `Unverified` or similar status: the tool lacks enough data or did not perform verification.

Status names and display behavior depend on the Wireshark version and capture point.

Some useful display filters:

~~~text
# UDP traffic
udp

# UDP checksum field
udp.checksum

# UDP checksum equal to 0
udp.checksum == 0

# UDP datagrams larger than the base header
udp.length > 8

# UDP over IPv4 only
ip && udp

# UDP over IPv6
ipv6 && udp
~~~

When seeing checksum equal to 0, check the IP version first. If IPv4, 0 indicates the checksum was omitted. If ordinary IPv6, inspect tunnel exceptions, capture method, and whether the packet was actually constructed properly.

### Watch Out for Checksum Offload

On the sending host, the NIC may be delegated checksum computation after the OS or capture tool observes the packet. Hence, Wireshark sometimes displays an unfinalized checksum or flags a bad checksum in local captures. This is the checksum offload phenomenon.

If `Bad` appears in a sender-side capture:

1. Check whether the packet was captured before the NIC computed the checksum.
2. Compare against a capture on the receiving host or an intermediate device.
3. Check whether UDP checksum offload is enabled on the NIC.
4. Verify the actual packet on the wire before concluding data is corrupted.

A checksum equal to 0 by UDP/IPv4 convention is completely different from a bad checksum caused by offload or data corruption.

## 13. Capturing Packets with tcpdump

You can use `tcpdump` to capture and inspect UDP datagrams:

~~~bash
# Capture UDP on the target interface
sudo tcpdump -ni eth0 -s 0 -w udp-checksum.pcap 'udp'

# Display packets with detailed info
tcpdump -nn -vv -r udp-checksum.pcap
~~~

Replace `eth0` with your actual interface. To accurately inspect the checksum field, open the pcap file in Wireshark and examine the UDP header. `tcpdump` may not present all fields as visually as Wireshark.

## 14. Diagnostic Checklist When Seeing a Zero Checksum

When inspecting a packet with a UDP checksum of 0, proceed in order:

1. **Identify IP version:** check whether the packet is IPv4 or IPv6.
2. **Read the right UDP field:** confirm the value is in UDP Checksum, not IPv4 Header Checksum.
3. **Check UDP Length:** length must be at least 8 bytes and match the UDP datagram carried in the IP packet.
4. **Determine capture location:** was the packet captured at the sender, receiver, router, or after NAT?
5. **Check NAT:** if addresses/ports changed, verify whether the original checksum was 0 or is being updated.
6. **Check the application:** verify whether the application or stack intentionally disabled UDP checksums on IPv4.
7. **Evaluate integrity requirements:** if the payload is important, verify whether the application has its own checking or security mechanism.
8. **Cross-check IPv6:** if the packet is ordinary UDP/IPv6, investigate because zero checksum is disallowed under general rules.

Do not conclude a packet is corrupted merely because its UDP checksum is 0 in IPv4. Nor should you assume a datagram is fully protected simply because the IPv4 Header Checksum is valid.

## 15. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| A UDP checksum of 0 means the calculation yielded a valid checksum of 0 | In UDP/IPv4, `0x0000` indicates the sender omitted the checksum. |
| `0xFFFF` always reports a checksum error | This is a present checksum value and also how a calculated result of 0 is encoded. |
| IPv4 Header Checksum protects the UDP payload | It protects only the IPv4 header. |
| UDP/IPv6 is also allowed to omit checksums like IPv4 | UDP/IPv6 requires checksums in ordinary operation, except for certain specialized tunnels. |
| NAT must generate a new checksum when the original field is 0 | For UDP/IPv4 with checksum omitted, NAT may keep the field at 0 when translating addresses/ports. |
| A zero checksum means the datagram cannot be corrupted | It merely removes the UDP check mechanism; other errors can still occur. |
| Ethernet FCS replaces end-to-end UDP checksum | FCS protects one link hop and provides no end-to-end guarantee for the UDP payload. |
| Checksum is an anti-spoofing authentication mechanism | The UDP checksum is not a cryptographic authentication code. |

## 16. Self-Check

1. **UDP/IPv4 has Checksum = `0x0000`.** The sender does not use a UDP checksum; the receiver does not verify the datagram using this field.
2. **UDP checksum calculation yields `0x0000`.** The sender transmits `0xFFFF` to indicate a checksum is present with that special result.
3. **UDP/IPv4 has Checksum = `0xFFFF`.** This must not be treated as a no-checksum state; the receiver performs verification as a provided checksum.
4. **NAT changes the source address of a datagram with a non-zero UDP checksum.** NAT must update the checksum because the source address resides in the pseudo-header.
5. **NAT translates the address of a UDP/IPv4 datagram whose checksum is 0.** The checksum field may remain 0 under no-checksum mode.
6. **Ordinary UDP/IPv6 has Checksum = 0.** This is an anomaly; verify specialized tunnel exceptions and packet validity.
7. **Wireshark reports a bad checksum in a sender capture.** Check checksum offload and compare with a receiver capture before concluding the packet is actually bad.
8. **IPv4 Header Checksum is valid, yet UDP checksum is 0.** You can only conclude the IPv4 header passed checksum verification; the UDP payload is not protected by the UDP checksum.

The key takeaway is distinguishing an **absent checksum** from a **computed checksum equal to 0**. In UDP/IPv4, `0x0000` carries the special meaning that no checksum is used, whereas a calculated result of 0 is encoded as `0xFFFF`. When analyzing packets, identify the IP version, read the correct UDP Checksum field, verify the pseudo-header, and check the capture point before drawing conclusions about datagram integrity.
