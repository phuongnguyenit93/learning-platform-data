# Checksum Requirements in IPv6 and Scope of Specialized Exceptions

## Lesson Objectives

After this lesson, you will be able to:

- Explain why the UDP checksum is mandatory in IPv6 under ordinary rules.
- Identify the components of the IPv6 pseudo-header included in the UDP checksum calculation.
- Describe how the checksum is calculated, how odd-length payloads are handled, and the meaning of a zero checksum value.
- Distinguish UDP checksum rules between IPv4 and IPv6.
- Explain the very narrow zero-checksum exception for certain specially designed and configured UDP tunnel protocols.
- Inspect checksums in Wireshark and avoid misdiagnoses caused by checksum offload or capture location.

## 1. Why Does IPv6 Require a UDP Checksum?

UDP has a short header and is connectionless. The UDP header consists of source port, destination port, length, and checksum. In IPv4, the UDP checksum may be set to 0 to indicate that the sender did not supply a checksum. With IPv6, the ordinary rule differs: **the UDP checksum must be computed and sent**, and the receiver must verify the checksum before delivering the datagram to the application.

IPv6 has no checksum in its base IP header. Therefore, the UDP checksum provides an end-to-end check for the UDP header and UDP data, while binding the datagram to the source IP address, destination IP address, and upper-layer protocol through the pseudo-header.

The checksum helps detect certain forms of data corruption or delivery errors, such as flipped bits, a datagram delivered to the wrong address, or mismatched protocol metadata. It does not repair errors, guarantee that the datagram arrives, or serve as an authentication or encryption mechanism.

| Component | Has its own checksum? | Related role |
|---|---|---|
| IPv6 base header | No | Lacks a header checksum like IPv4. |
| UDP header | Included in UDP checksum calculation | Protects UDP fields alongside the payload. |
| UDP payload | Included in UDP checksum calculation | Detects data modifications during transmission. |
| IPv6 pseudo-header | Included in UDP checksum calculation | Binds checksum to source/destination addresses, length, and Next Header. |

## 2. What Does the IPv6 Pseudo-Header Contain?

When computing the UDP checksum in IPv6, the sender does not compute over only the UDP header and payload. It also computes over a logical structure called the **pseudo-header**. The pseudo-header is not sent as a separate header in the packet; it is only used as input to the checksum calculation.

The IPv6 pseudo-header for UDP consists of:

1. Source IPv6 address: 128 bits.
2. Final destination IPv6 address: 128 bits.
3. Upper-Layer Packet Length: 32 bits, the length of the UDP header plus UDP payload.
4. Three zero bytes.
5. Next Header: 8 bits, carrying the value 17 to indicate UDP.

~~~text
  +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
  |                                                               |
  +                                                               +
  |                 IPv6 Source Address (128 bits)                |
  +                                                               +
  |                                                               |
  +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
  |                                                               |
  +                                                               +
  |              IPv6 Destination Address (128 bits)              |
  +                                                               +
  |                                                               |
  +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
  |             Upper-Layer Packet Length (32 bits)               |
  +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
  |                 Zero (24 bits)                | Next Header   |
  +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
~~~

For UDP, Next Header in the pseudo-header is 17. If IPv6 contains extension headers, the pseudo-header length remains the length of the UDP header plus UDP payload; do not add the length of extension headers preceding UDP. If a Routing Header is present, the calculation uses the final destination address per IPv6 rules, not necessarily the intermediate destination address appearing in the base header at a single hop.

The pseudo-header helps the receiver detect certain errors that a checksum covering only the UDP header and payload could not detect, such as a datagram delivered to the wrong destination address or wrong upper-layer protocol.

## 3. How the UDP Checksum Is Calculated

The UDP checksum uses a one's-complement sum over 16-bit words of:

- The IPv6 pseudo-header.
- The UDP header, with the Checksum field set to 0 during calculation.
- The UDP payload.

After summing the 16-bit words using one's-complement addition (carries from high bits are wrapped back into low bits), take the one's complement of the result. The resulting value is written into the Checksum field of the UDP header.

If the total data has an odd number of bytes, a 0 byte is appended at the end solely for checksum calculation. This padding byte is not transmitted as part of the UDP payload and does not alter UDP Length.

Illustrative procedure:

1. Build the pseudo-header from source/destination IPv6 addresses, UDP length, and Next Header = 17.
2. Set the Checksum field in the UDP header to 0.
3. Concatenate the pseudo-header, UDP header, and payload into the checksum input byte sequence.
4. Split the sequence into 16-bit words in network byte order; if the final byte is unpaired, append a 0 byte at the end.
5. Sum the words using one's-complement addition.
6. Take the one's complement of the sum and write it into the Checksum field.

The receiver performs the corresponding verification over the received pseudo-header, UDP header, and payload. If the result is invalid, the datagram is discarded; UDP does not request an ACK or retransmission of that datagram.

### When the Calculated Result Equals 0

If the computed checksum is 0, the sender transmits the value `0xFFFF` in the Checksum field. The value 0 in the IPv6 UDP checksum field is reserved to indicate no-checksum mode in permitted tunnel exceptions; therefore, a valid checksum that computes to 0 must be represented as all 1 bits.

## 4. UDP Checksum Rules: IPv4 vs. IPv6

| Rule | UDP over IPv4 | UDP over IPv6 |
|---|---|---|
| Checksum required | May use checksum or omit checksum | Mandatory under ordinary rules |
| Checksum field equal to 0 | Indicates sender does not use UDP checksum | Invalid in ordinary IPv6 UDP; allowed only under permitted specialized tunnel exceptions |
| Pseudo-header | Source/destination IPv4 addresses, protocol, and UDP length | Source/destination IPv6 addresses, upper-layer length, and Next Header |
| IPv6 base header checksum | Not applicable | IPv6 has no header checksum; UDP checksum still protects the datagram end-to-end |

Do not take UDP/IPv4 implementation habits and apply them blindly to IPv6. An ordinary UDP application running over IPv6 must compute a checksum. If a UDP/IPv6 packet has a Checksum field equal to 0 without belonging to a permitted tunnel mode, the receiver must treat it as an error and discard the datagram.

## 5. UDP Length and IPv6 Jumbograms

The UDP Length field is 16 bits long and normally holds the total byte count of the UDP header plus UDP payload. The minimum value is 8 bytes, corresponding to a UDP header with no payload.

IPv6 supports jumbograms via the Jumbo Payload option in the Hop-by-Hop Options header, allowing IPv6 payloads larger than 65,535 bytes. When UDP runs inside an IPv6 jumbogram, the UDP Length field is set to 0 by special rule; the actual length of the UDP datagram is obtained from the IPv6 Jumbo Payload context and used in the pseudo-header/checksum as specified.

This is a special case. For ordinary UDP datagrams, UDP Length is non-zero and equals UDP header plus payload length. Do not interpret UDP Length equal to 0 in IPv6 as a way to omit the checksum; it is a length-encoding rule for jumbograms, while the UDP checksum requirement still applies.

## 6. Zero-Checksum Exception for UDP Tunnels in IPv6

IPv6 has a narrow exception for certain **UDP tunnel** protocols designed to operate in zero-checksum mode. This exception is specified in RFC 6935 and its applicability framework in RFC 6936. It is not an arbitrary permission for any UDP application to drop checksums to save CPU overhead.

A tunnel encapsulation may carry an inner packet inside an outer UDP datagram. Certain specialized tunnel designs may have error-checking or integrity protection at another layer, or well-evaluated technical reasons not to use the outer UDP checksum. RFC 6935/6936 impose strict conditions on using this mode to limit the risk of undetected datagram corruption or misdelivery.

Principles to remember:

- Only tunnel protocols designed and implemented per the applicability requirements may use zero-checksum mode on IPv6.
- Both sender and receiver must be consistently configured/implemented to recognize the specific tunnel and permitted checksum mode.
- Receivers must not accept every UDP/IPv6 packet with checksum 0 as valid; the datagram must belong to a supported exception case.
- Using the exception requires evaluating bit-error risks, routing errors, address corruption, and error detection mechanisms at other layers.
- Ordinary UDP applications—DNS, games, telemetry, or request/response protocols—cannot arbitrarily set checksum to 0 merely to save a few instructions.

RFC 6935/6936 define the scope and conditions of the exception. When deploying a specific tunnel, follow the tunnel specification and OS/device documentation; do not assume merely using UDP encapsulation automatically permits omitting checksums.

## 7. Why Must the Exception Be Restricted?

The IPv6 UDP checksum protects both the addresses and data of the datagram. If the checksum is omitted without an adequate replacement mechanism, several errors can pass undetected at the UDP layer:

- Flipped bits in the payload still get delivered up to the tunnel/application.
- Corrupted headers or addresses cause packets to be processed improperly.
- A datagram is misdelivered to another endpoint or flow.
- Errors along the transmission path or in intermediate devices go undetected by the UDP checksum.

Link-layer FCS can detect errors on a single link, yet cannot fully replace an end-to-end checksum across multiple hops because frames are decapsulated and re-encapsulated at routers. Similarly, an inner packet's checksum does not necessarily fully protect the outer UDP/IP headers.

Nor does a checksum protect against active attacks. An attacker can modify the payload and recompute the checksum. When source authentication or tamper resistance is needed, use cryptographic mechanisms such as IPsec or TLS suited to your architecture; do not rely on a checksum.

## 8. Example of Reading Two UDP/IPv6 Packets

Suppose Wireshark displays the following two datagrams:

| Attribute | Packet A | Packet B |
|---|---|---|
| IP version | IPv6 | IPv6 |
| Next upper-layer protocol | UDP (17) | UDP (17) |
| UDP Length | 120 bytes | 120 bytes |
| UDP Checksum | `0xA73C` | `0x0000` |
| Traffic type | Ordinary application UDP | Declared as UDP tunnel zero-checksum mode |

Interpretation:

- Packet A has a non-zero checksum. The receiver recomputes the checksum using the IPv6 pseudo-header, UDP header, and payload to verify it.
- Packet B has checksum equal to 0. For ordinary UDP/IPv6, this packet is invalid. Only when the packet belongs to a tunnel explicitly implemented under the RFC 6935/6936 exception and the receiver permits that exact mode can the zero checksum be accepted.
- You cannot simply look at a port number or payload that resembles a tunnel and conclude Packet B is exempt from checksums. You need to know the configuration, tunnel protocol, and receiver policy.

## 9. Reading UDP Checksums in Wireshark

In Wireshark, select a packet and expand **Internet Protocol Version 6** and then **User Datagram Protocol**. Fields to inspect:

- IPv6 Source Address and Destination Address.
- Next Header / extension headers to confirm UDP is the upper-layer protocol.
- UDP Source Port and Destination Port.
- UDP Length.
- UDP Checksum and checksum verification status if Wireshark can verify it.

Useful display filters:

| Filter | Purpose |
|---|---|
| `ipv6 && udp` | Display UDP running over IPv6. |
| `udp.checksum == 0` | Find UDP packets with checksum field equal to 0. |
| `udp.checksum.status == 0` | Find packets flagged by Wireshark as invalid checksum in versions supporting this field. |
| `udp.length < 8` | Find UDP Length values smaller than minimum header size; note jumbograms have special rules. |
| `udp.port == 4789` | Example filter for the UDP port commonly used by VXLAN; matching the port does not itself prove zero-checksum mode is valid. |

Field names and checksum status values may vary by Wireshark version. If a filter is unrecognized, select the packet and inspect the Checksum field directly in the UDP tree.

### Watch Out for Checksum Offload

When capturing directly on the sending host, the NIC may not have computed the final checksum at the moment packet capture sees the packet. Wireshark may mark the checksum as bad even though the NIC completes the packet before transmitting it onto the wire. This is checksum offload.

To verify:

1. Compare a capture on the sending host against a capture on the receiving host or another observation point along the path.
2. Check the checksum offload settings of the NIC and driver.
3. Check whether Wireshark reports the checksum as unverified or explicitly invalid.
4. In a test environment, you can temporarily disable offload to compare, but do not alter production configurations without evaluating impact.

If the checksum field is genuinely 0 in an ordinary UDP/IPv6 packet, that is a different issue from uncompleted checksum offload: zero checksum has specific protocol semantics and is valid only under permitted exceptions.

## 10. Workflow for Diagnosing UDP/IPv6 Checksum Issues

When a UDP/IPv6 application fails to receive datagrams or the receiver reports checksum errors, check in order:

1. Confirm the packet is actually IPv6 and the upper-layer protocol is UDP.
2. Record source/destination addresses, source/destination ports, UDP Length, and Checksum.
3. If the checksum is 0, determine whether this is a zero-checksum-mode tunnel designed and configured per RFC 6935/6936. If not, the packet is invalid under ordinary rules.
4. If the checksum is non-zero yet flagged invalid, check checksum offload and capture location before concluding the packet was corrupted in transit.
5. Inspect IPv6 extension headers, Routing Header, or jumbograms to determine the exact pseudo-header length and addresses.
6. Compare packets at both ends to identify whether corruption occurs before or after the observation point.
7. If the tunnel validly uses zero checksum, verify the tunnel's integrity requirements and operating conditions; do not apply the exception to other UDP traffic on the same host.

## 11. Common Misconceptions

- **"IPv6 has no header checksum, so UDP checksum is unnecessary too."** IPv6 removed the checksum from the base header, yet the UDP checksum remains mandatory under ordinary rules.
- **"A UDP checksum of 0 means the same thing on IPv4 and IPv6."** On IPv4, 0 indicates the UDP checksum is not used; on IPv6, 0 is invalid for ordinary UDP and permitted only in specialized tunnel exceptions.
- **"The pseudo-header is transmitted as part of the packet."** The pseudo-header is only logical input data to the checksum calculation, not a separate header on the wire.
- **"The checksum authenticates the sender."** A checksum detects random errors; it does not prevent spoofing or intentional tampering.
- **"All UDP tunnels are allowed to omit checksums."** Only cases designed, implemented, and configured per the exception requirements may use zero-checksum mode.
- **"Wireshark reporting a bad checksum means the packet is definitely corrupted."** Checksum offload can cause sender-side captures to show an unfinalized checksum.
- **"UDP Length equal to 0 means checksum equal to 0."** In IPv6 jumbograms, UDP Length equal to 0 is a special length-representation rule; the checksum is still required.

## Key Takeaways

The UDP checksum is mandatory in IPv6 under ordinary rules. The calculation includes the IPv6 pseudo-header, UDP header, and payload; the pseudo-header binds the datagram to source/destination addresses, upper-layer length, and Next Header = 17. If the computed checksum equals 0, the sender writes `0xFFFF`; a checksum field of 0 in a UDP/IPv6 packet is accepted only under specialized tunnel exceptions per RFC 6935/6936. This exception does not apply to ordinary application UDP. When diagnosing, check the pseudo-header, extension headers, jumbograms, zero-checksum mode, and checksum offload before concluding.
