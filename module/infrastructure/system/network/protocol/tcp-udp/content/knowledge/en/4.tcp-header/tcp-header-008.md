# TCP Checksum and the IP Pseudo-Header

Each TCP segment has a 16-bit **Checksum** field. This field helps the receiving endpoint detect certain forms of data corruption during transmission. A distinctive feature of TCP checksum calculation is that it does not cover only the TCP header and application data: it also includes an additional structure called the **pseudo-header**, which pulls certain information from the IP header.

The pseudo-header is not transmitted as a separate section in the packet. It participates only in the calculation at both TCP endpoints. By including the source IP address, destination IP address, and protocol information in the calculation, the checksum can detect certain cases where a segment was misdelivered or no longer matches its surrounding IP information.

## 1. Which Parts Does the TCP Checksum Protect?

The TCP checksum calculation covers three parts in order:

1. **IP pseudo-header:** source IP address, destination IP address, and fields identifying TCP along with the segment length.
2. **TCP header:** the entire TCP header, including ports, sequence number, acknowledgment number, flags, window, options, and padding. When computing the checksum for transmission, the Checksum field is temporarily set to 0.
3. **TCP data:** all data bytes carried in the segment.

```text
               Data included in TCP checksum calculation

    +----------------------------------------------+
    | IPv4 or IPv6 pseudo-header                   |
    | Source/destination addresses, protocol, len  |
    +----------------------------------------------+
    | TCP header                                   |
    | Checksum set to 0 during calculation         |
    +----------------------------------------------+
    | TCP data                                     |
    +----------------------------------------------+
                         |
                         v
              16-bit one's-complement sum
                         |
                         v
                 Bitwise complement
                         |
                         v
            Write 16 bits into TCP Checksum
```

Because the pseudo-header is derived from the IP header, modifying the source or destination IP address can invalidate the TCP checksum if the device altering the packet does not update the checksum accordingly. This is why NAT must adjust the TCP checksum when translating IP addresses; if NAT also translates TCP ports, the checksum must reflect the new port values as well.

## 2. The IPv4 Pseudo-Header

For TCP running over IPv4, the pseudo-header is 12 bytes long:

| Field | Length | Contents |
|---|---:|---|
| Source Address | 4 bytes | Source IPv4 address |
| Destination Address | 4 bytes | Destination IPv4 address |
| Zero | 1 byte | Value 0, reserved |
| Protocol | 1 byte | Upper-layer protocol number; TCP has value 6 |
| TCP Length | 2 bytes | Combined length of the TCP header and TCP data, in bytes |

IPv4 pseudo-header diagram:

```text
  0                   1                   2                   3
  0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
 +-------------------------------+-------------------------------+
 |                        Source Address                         |
 +-------------------------------+-------------------------------+
 |                     Destination Address                       |
 +---------------+---------------+-------------------------------+
 |      Zero     |    Protocol   |          TCP Length           |
 +---------------+---------------+-------------------------------+
```

For example, a connection has source address `192.0.2.10`, destination address `198.51.100.20`, and protocol TCP. The pseudo-header contains those two addresses, a Zero byte of 0, Protocol equal to 6, and the TCP segment length. TCP Length **does not** include the IPv4 header or the Ethernet header.

The TCP segment length is calculated as:

\[
\text{TCP Length} = \text{TCP Header Length} + \text{TCP Data Length}
\]

If an IPv4 packet is unfragmented, the TCP segment length can be determined from IPv4 Total Length minus the IPv4 header length (`IHL × 4`). If the packet is fragmented, the IP datagram must be reassembled before processing the full TCP segment; an individual fragment may not contain the entire TCP header and data.

## 3. The IPv6 Pseudo-Header

For TCP running over IPv6, the pseudo-header is 40 bytes long and uses larger fields to accommodate IPv6 addresses:

| Field | Length | Contents |
|---|---:|---|
| Source Address | 16 bytes | Source IPv6 address |
| Destination Address | 16 bytes | Destination IPv6 address used for pseudo-header calculation |
| Upper-Layer Packet Length | 4 bytes | Length of TCP header and TCP data, excluding IPv6 extension headers |
| Zero | 3 bytes | Three bytes of 0, reserved |
| Next Header | 1 byte | Value identifying the upper-layer protocol; TCP has value 6 |

```text
  +---------------------------------------------------------------+
  |                    IPv6 Source Address                        |
  |                         16 bytes                              |
  +---------------------------------------------------------------+
  |                    IPv6 Destination Address                   |
  |                         16 bytes                              |
  +---------------------------------------------------------------+
  | Upper-Layer Packet Length (4 bytes)                           |
  +-------------------------------+-------------------------------+
  |        Zero (3 bytes)         |       Next Header (1 byte)    |
  +-------------------------------+-------------------------------+
```

The Next Header value in the pseudo-header must identify TCP (6). If an IPv6 packet contains extension headers, any extension headers between the base IPv6 header and the TCP header are not counted in Upper-Layer Packet Length. This length includes only the TCP header and TCP data. Like IPv4, the IPv6 pseudo-header is not inserted into the transmitted TCP segment.

The TCP checksum is used for both IPv4 and IPv6. For IPv6, the TCP checksum is mandatory; there is no standard protocol option to disable the TCP checksum.

## 4. Checksum Calculation Algorithm

TCP uses a *one's-complement sum* over 16-bit words. The general procedure is:

1. Concatenate the pseudo-header, TCP header, and TCP data into the byte sequence used for calculation.
2. Set the Checksum field in the TCP header to 0.
3. Divide the byte sequence into 16-bit words in network byte order (most significant byte first).
4. Sum the 16-bit words using one's-complement addition. If addition produces a carry beyond 16 bits, wrap that carry around and add it to the lower 16 bits (*end-around carry*).
5. Invert all bits of the 16-bit sum after folding carries to obtain the checksum.
6. Write the 16-bit result into the TCP header's Checksum field.

If the total number of bytes in the calculation is odd, append a single zero byte at the end **strictly for checksum calculation**. This padding byte is not transmitted as TCP data and does not increase TCP Length.

### Small Example of One's-Complement Addition

Suppose part of the data in a calculation produces these illustrative 16-bit words:

```text
0x1234
0x5678
0x9ABC
0xDEF0
```

We add the words, fold carries back into the lower 16 bits, and invert the bits of the sum. This only illustrates the addition mechanics; the actual checksum of a segment must be computed across the **entire** pseudo-header, TCP header, and TCP data, not just a few selected words.

On the receiving side, verification can sum the pseudo-header, TCP header, data, and the received Checksum field together. After folding carries, a valid sum produces `0xFFFF`. If the result does not match, the segment is considered corrupted and is typically discarded.

## 5. Why Include the Pseudo-Header in the Calculation?

If the checksum covered only the TCP header and data, a segment could still pass checksum verification after certain IP-layer modifications without being detected by the TCP checksum. The pseudo-header adds context that binds the segment to its corresponding source address, destination address, protocol, and length.

The pseudo-header helps detect errors such as:

- Source or destination IP address altered without updating the TCP checksum.
- A segment delivered under an mismatched address or protocol context.
- The segment length used in the calculation not matching the actual TCP data.

The pseudo-header is **not** a routing mechanism, is not transmitted as an extra header, and does not replace IP address checking. It simply incorporates certain IP fields into the TCP checksum calculation.

## 6. Distinguishing TCP Checksum from IP Checksum

The TCP checksum and the IPv4 header checksum have different protection scopes:

| Characteristic | TCP checksum | IPv4 header checksum |
|---|---|---|
| Field length | 16 bits | 16 bits |
| Covered portion | Pseudo-header, entire TCP header, and TCP data | IPv4 header only |
| Checks TCP application data? | Yes | No |
| Uses IP addresses? | Yes, via pseudo-header | Yes, directly in the IPv4 header |
| Must intermediate devices update when changing IP addresses? | Yes, if the change alters the pseudo-header | Yes, when the IPv4 header changes |

The IPv4 header checksum protects only the IPv4 header. When a router decrements TTL, the router must update the IPv4 header checksum, but decrementing TTL does not change the TCP checksum because TTL is not in the TCP pseudo-header. If a NAT device changes an IP address or TCP port, it must update the TCP checksum because values participating in its calculation have changed.

IPv6 has no checksum for the base IPv6 header. Related layers and protocols use their own error-checking mechanisms; TCP still computes a checksum with the IPv6 pseudo-header as described.

## 7. Checksum Detects Errors but Does Not Authenticate Data

A checksum is a lightweight transmission error-detection mechanism. It is not a cryptographic hash function and does not provide sender authentication. Two different datasets can produce the same 16-bit checksum value; therefore, the TCP checksum cannot be used to prove data has not been intentionally tampered with.

For applications requiring protection against eavesdropping or deliberate modification, use a security protocol such as TLS. TLS provides authentication and integrity protection at the application layer; the TCP checksum continues serving its role of detecting transmission errors at the TCP layer.

The TCP checksum also does not guarantee detection of every possible error. Being a 16-bit value, it detects many forms of corruption, though there remains a probability that certain changes go undetected. Other layers such as Ethernet or link-level checks provide additional error detection.

## 8. Impact of NAT and Intermediate Devices

Because IP addresses are part of the pseudo-header, any device modifying the source or destination address must update the TCP checksum. If the device also changes Source Port or Destination Port, it must update the checksum as well since the port fields reside in the TCP header.

For example, internal host `192.168.1.20:51000` opens a connection to `203.0.113.80:443`. A NAT router may translate the source address to `198.51.100.5` and the source port to `62000`. At that point both the TCP header and pseudo-header have changed; the router must recompute or incrementally update the TCP checksum so the segment remains valid upon reaching the receiver.

Conversely, fields such as IPv4 TTL or IPv6 Hop Limit are not in the TCP pseudo-header. Routers decrementing these fields do not need to update the TCP checksum. This distinguishes changes affecting only the IP header from changes directly affecting the TCP checksum calculation.

## 9. Diagnosing Checksums with Wireshark and tcpdump

### In Wireshark

Select a TCP packet, expand the **Transmission Control Protocol** section, and inspect the `Checksum` field. Wireshark can display the checksum value, verification status, and warnings if a checksum is invalid. During investigation, also inspect source/destination IP addresses, ports, segment length, and capture location.

Some useful filter expressions:

```text
tcp
tcp.checksum
tcp.checksum.status == 0
tcp.checksum.status == 1
ip.src == 192.0.2.10 && tcp
ipv6 && tcp
```

Filter field names and status values may vary depending on the Wireshark version. You can use the Filter Expression bar to look up available fields in your running version. Filtering by checksum only helps locate packets to inspect; check the underlying packet and surrounding layers to identify the cause.

### In tcpdump

You can capture TCP traffic for deeper analysis with Wireshark:

```bash
# Capture TCP on port 443 and save full packets
sudo tcpdump -ni eth0 -s 0 -w tcp-checksum.pcap 'tcp port 443'

# Display headers and detailed info when reading the file
tcpdump -nn -vv -r tcp-checksum.pcap
```

Replace `eth0` with the network interface to observe. `-s 0` requests capturing the entire packet as supported by your tcpdump/libpcap version, avoiding truncated data that leaves the analyzer without enough bytes to verify the checksum.

### Watch Out for Checksum Offload

A packet captured directly on the sending host is sometimes flagged by Wireshark as having an invalid TCP checksum, even though the packet transmitted onto the wire is actually valid. A common reason is **TCP checksum offload**: the operating system offloads checksum calculation to the NIC after the capture software observes the packet. Captures on the sending host may therefore contain an unfinalized checksum.

When you see bad checksum warnings, check in order:

1. Was the capture taken on the sender, receiver, or an intermediate device?
2. Was the packet truncated due to snap length or capture placement?
3. Does the NIC have checksum offload enabled?
4. Does the warning appear on all segments or only a few packets?
5. Can you compare against a capture from the receiver or an intermediate point?

Do not conclude that data is being corrupted on the wire based solely on checksum warnings in a local capture on the sending host.

## 10. Self-Check

1. **TCP running over IPv4.** The pseudo-header has a 4-byte source address, 4-byte destination address, 1-byte Zero, 1-byte Protocol, and 2-byte TCP Length; 12 bytes in total.
2. **TCP running over IPv6.** The pseudo-header uses two 16-byte addresses, a 4-byte Upper-Layer Packet Length, three Zero bytes, and a 1-byte Next Header; 40 bytes in total.
3. **A segment has a 32-byte TCP header and 500 bytes of data.** TCP Length in the IPv4 pseudo-header is 532 bytes; do not add the IPv4 header or Ethernet header.
4. **TCP payload has an odd number of bytes.** When calculating the checksum, append one zero byte at the end to complete a 16-bit word; this padding byte is not transmitted.
5. **A router only decrements IPv4 TTL.** The router updates the IPv4 header checksum; there is no need to change the TCP checksum solely because TTL changed.
6. **NAT changes the source address and source port.** NAT must update the TCP checksum because the IP address participates in the pseudo-header and the port participates in the TCP header.
7. **Wireshark reports bad checksums in a capture on the sending host.** Check checksum offload and the capture point before concluding packets are actually invalid on the network.

When analyzing TCP checksums, first identify the IP version to construct the matching pseudo-header. Then calculate the TCP segment length, inspect the full TCP header and data, and check how your capture tool handles checksum offload. This workflow helps distinguish real data corruption from artifacts of how packets are observed.