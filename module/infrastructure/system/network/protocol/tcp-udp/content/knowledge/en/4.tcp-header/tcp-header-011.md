# Reading a TCP Segment from a Traffic Capture

## Lesson Objectives

After this lesson, you will be able to:

- Identify the main fields in a TCP header and understand the size of each field.
- Read source port, destination port, sequence number, acknowledgment number, flags, and receive window.
- Calculate TCP header length, payload length, and recognize common TCP options.
- Interpret a TCP segment within the context of its connection rather than looking at individual packets in isolation.
- Use Wireshark to filter, inspect, and correlate segments when diagnosing issues.

## 1. What Parts Make Up a TCP Segment?

TCP takes data from an application, attaches a TCP header, and hands the segment to IP. A segment consists of two parts: the **TCP header** and the **TCP payload**. The header carries control information so both endpoints can identify the flow, manage data, and regulate transmission rate; the payload is the application data.

The basic TCP header is 20 bytes long. When options are present, the header can be longer, up to a maximum of 60 bytes. The Data Offset field indicates the header length in 4-byte units, enabling the receiver to pinpoint where the payload starts.

~~~mermaid
flowchart TD
    A[Application creates data] --> B[TCP adds header]
    B --> C[IP encapsulates TCP segment]
    C --> D[Link transmits frame]
    D --> E[Receiver reads IP then TCP]
    E --> F[Inspect header and place bytes into stream]
~~~

When reading a packet capture, start from the link-layer packet, identify the IP header, and then read TCP. IP addresses identify the two communicating hosts; TCP ports identify the associated application or socket. The remaining fields explain the state of data transmission.

## 2. TCP Header Layout

The TCP header has the following structure. Each row in the diagram represents 32 bits (4 bytes):

~~~text
  0                   1                   2                   3
  0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
 |          Source Port          |       Destination Port        |
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
 |                        Sequence Number                        |
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
 |                    Acknowledgment Number                      |
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
 | Data | Res |N| C | E | U | A | P | R | S | F |          Window         |
 |Offset|     |S| W | C | R | C | S | S | Y | I |                          |
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
 |            Checksum           |         Urgent Pointer          |
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
 |                    Options (if present)                        |
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
 |                    Padding (if required)                       |
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
 |                    Application Data ...                        |
 +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
~~~

Main fields:

| Field | Size | How to read |
|---|---:|---|
| Source Port | 16 bits | Port of the sending process for the segment direction under inspection. |
| Destination Port | 16 bits | Destination port the segment is directed to. |
| Sequence Number | 32 bits | First position the segment occupies in the sequence number space; for normal data segments, this is the sequence number of the first payload byte. SYN/FIN also consume a sequence number. |
| Acknowledgment Number | 32 bits | The next byte the segment sender is expecting from the peer, when ACK is set. |
| Data Offset | 4 bits | TCP header length counted in 32-bit words. |
| Reserved and NS | 4 bits | Reserved bits and the NS bit; interpretation depends on TCP extensions in use. |
| Flags | 8 bits | Control flags such as CWR, ECE, URG, ACK, PSH, RST, SYN, and FIN. |
| Window | 16 bits | Advertised receive window in this sending direction. |
| Checksum | 16 bits | Error checking for the IP pseudo-header, TCP header, and TCP payload. |
| Urgent Pointer | 16 bits | Meaningful when URG is set; points to the end of the urgent data region per TCP convention. |
| Options and Padding | Variable | Additional negotiation or control options; padding aligns the header to a 4-byte multiple. |

For normal data segments without SYN, Sequence Number is the sequence number of the first byte in the payload. If SYN and payload appear together (such as with TCP Fast Open), SYN consumes one sequence number so the first payload byte begins at `Seq + 1`.

Multi-byte numeric fields are transmitted in network byte order (big-endian): the most significant byte appears first. Thus, the two bytes `01 BB` represent decimal 443, not 0xBB01.

## 3. Header Length and Payload Position

Data Offset is a 4-bit field indicating the number of 32-bit words in the TCP header. The minimum valid value is 5, corresponding to 20 bytes; the maximum value is 15, corresponding to 60 bytes.

`TCP header length = Data Offset × 4 bytes`

Examples:

| Data Offset | Header length |
|---:|---:|
| 5 | 20 bytes |
| 6 | 24 bytes |
| 8 | 32 bytes |
| 10 | 40 bytes |
| 15 | 60 bytes |

Everything after the header is the TCP payload. When reading an unfragmented IPv4 packet, you can calculate:

`TCP payload length = IPv4 Total Length − IPv4 Header Length − TCP Header Length`

For example, an IPv4 packet has Total Length 80 bytes, IHL is 20 bytes, and TCP Data Offset is 5. The TCP segment length is `80 − 20 = 60` bytes; the TCP header is 20 bytes; the TCP payload is `60 − 20 = 40` bytes.

For IPv6, you must subtract the base IPv6 header length and any extension headers preceding TCP from IPv6 Payload Length to determine the TCP segment length. If an IP packet is fragmented, only the first fragment contains the beginning of the TCP header; subsequent fragments do not necessarily have enough information to decode ports and TCP fields.

## 4. Reading TCP Flags

Flags indicate what control action the segment is performing. A segment can have multiple flags set simultaneously, such as SYN-ACK or PSH-ACK.

| Flag | Common meaning | Indicator in the connection |
|---|---|---|
| SYN | Synchronize sequence numbers and open a connection | The first SYN typically starts the TCP handshake; SYN-ACK is the receiver's reply. |
| ACK | Acknowledgment Number field is valid | Almost all segments after the handshake have ACK set. |
| FIN | End the sending direction of the byte stream | The sender has no more new data in that direction; the reverse direction may continue. |
| RST | Reset the connection | Can appear when a port has no listening service or a connection is refused/aborted. |
| PSH | Request delivering received data to the application promptly per TCP semantics | Can appear on data-carrying segments; does not mark application message boundaries. |
| URG | Urgent Pointer is valid | Used by TCP's urgent data mechanism; rare in many modern applications. |
| ECE | ECN-Echo | Used in ECN negotiation and ECN congestion signaling. |
| CWR | Congestion Window Reduced | Sender signals it has responded to an ECN congestion signal. |
| NS | ECN-nonce sum (historical extension bit) | Rare; usually does not require interpretation in basic analysis. |

Some quick readings:

- `SYN = 1, ACK = 0`: usually an initial connection-opening request.
- `SYN = 1, ACK = 1`: usually a SYN-ACK reply.
- `ACK = 1` with `PSH = 1`: the segment carries data and has PSH set; this does not mean the payload contains exactly one application message.
- `FIN = 1, ACK = 1`: usually a step in an orderly connection teardown.
- `RST = 1`: connection reset; inspect the sending direction, timing, and socket state to understand the cause.

Do not infer the entire connection state from a single isolated flag. Look at the segments before and after it within the same TCP stream.

## 5. Window, Checksum, and Urgent Pointer

### Window

The 16-bit Window field advertises how much additional data the segment sender is ready to receive, in bytes. This is the **flow control** mechanism: the receiver announces remaining intake capacity so the peer can adjust how much data it sends.

The header's Window value can be scaled by the Window Scale option negotiated in SYN. After negotiation, for non-SYN segments, the effective window is calculated as:

`Effective Receive Window = Window in header × 2^(Window Scale shift)`

For example, if Window is 16,384 and the negotiated shift is 7, the effective window is 2,097,152 bytes. Do not apply this shift to the Window field in SYN segments themselves. If Window Scale was not negotiated, the Window field represents only the advertised 16-bit value.

A Window of 0 usually means the receiver temporarily has no room left to accept new data. TCP has a zero-window probe mechanism to check when the window reopens; the application may still be alive while transfer pauses due to flow control.

### Checksum

Checksum helps detect data corruption during transmission. It is calculated over the **IP pseudo-header**, TCP header, and TCP payload. The pseudo-header contains IP information such as source address, destination address, protocol/Next Header, and TCP segment length, helping detect cases where a segment was misdelivered to another endpoint or protocol.

Checksum is not an encryption or security authentication mechanism. A valid checksum does not prove data is trustworthy at the application level; it only shows the checksum check found no errors in the covered portion.

When capturing directly on the sending host, Wireshark sometimes marks the TCP checksum as invalid because the NIC has not yet computed the final checksum when the OS hands the packet to the capture tool. This may be an effect of checksum offload. Cross-check with a capture at the receiving host or disable offload in a test environment before concluding packets are genuinely corrupted.

### Urgent Pointer

Urgent Pointer is meaningful only when the URG flag is set. It is interpreted relative to Sequence Number to identify the end of the urgent data region in the sequence number space. The urgent data mechanism has special semantics and is rarely used in many modern application protocols; do not mistake it for a general network prioritization mechanism.

## 6. Common TCP Options

Options extend TCP capabilities without changing the structure of the basic header. Each option has its own Kind, Length, and data; options are aligned with padding so the entire header length is a multiple of 4 bytes.

| Option | Kind | Role |
|---|---:|---|
| End of Option List (EOL) | 0 | Marks the end of the options list. |
| No-Operation (NOP) | 1 | A one-byte filler to align the next option. |
| Maximum Segment Size (MSS) | 2 | Advertises the maximum TCP payload size the sender is willing to receive; commonly appears in SYN. |
| Window Scale | 3 | Negotiates the receive window scaling factor; exchanged in SYN. |
| SACK Permitted | 4 | Indicates the sender supports Selective Acknowledgment; negotiated in SYN. |
| SACK | 5 | Reports blocks of data received beyond the cumulative ACK range. |
| Timestamps | 8 | Carries TSval/TSecr, supporting RTT measurement and sequence number protection in certain scenarios. |

A SYN may carry MSS, Window Scale, SACK Permitted, and Timestamps. Negotiated options affect how both endpoints handle data throughout the connection. When reading a capture, inspect the TCP Options section rather than looking only at the first 20 bytes of fields.

If Data Offset is greater than 5, the difference beyond 20 bytes is the region containing options and padding. For example, Data Offset equal to 8 indicates a 32-byte header, leaving up to 12 bytes for options and padding.

## 7. Example Decoding a TCP Segment

Suppose the TCP header portion in a capture is represented by the following hex bytes. This is illustrative data for practicing field reading; the checksum value is an example placeholder and is not meant for verifying checksum validity.

~~~text
CF 16 01 BB  00 00 03 E9  00 00 07 D1
50 18 40 00  12 34 00 00
~~~

Reading left to right:

| Bytes | Field | Decoded value |
|---|---|---|
| `CF 16` | Source Port | `0xCF16` = 53014 |
| `01 BB` | Destination Port | `0x01BB` = 443 |
| `00 00 03 E9` | Sequence Number | `0x000003E9` = 1001 |
| `00 00 07 D1` | Acknowledgment Number | `0x000007D1` = 2001 |
| `50` | Data Offset and initial control bits | Data Offset = 5, header length 20 bytes; Reserved/NS bits in this example are 0 |
| `18` | Flags | `0x18` = ACK (`0x10`) + PSH (`0x08`) |
| `40 00` | Window | `0x4000` = 16,384 bytes before applying Window Scale if negotiated |
| `12 34` | Checksum | Illustrative value `0x1234` |
| `00 00` | Urgent Pointer | 0; no special meaning when URG is not set |

From the fields above, the segment can be described as:

- The segment travels from port 53014 to port 443, typically a client sending to an HTTPS service over TCP.
- Sequence Number 1001 indicates the first data byte in the segment has sequence number 1001.
- Acknowledgment Number 2001 indicates the sender is expecting byte 2001 from the reverse direction.
- ACK and PSH are set; the segment is acknowledging reverse-direction data and may carry a payload.
- Data Offset equals 5, so there are no TCP options in this illustrative header.
- The advertised Window is 16,384 bytes before considering any negotiated Window Scale.

Suppose the IP header indicates the TCP segment is 60 bytes long. Since the TCP header is 20 bytes long, the TCP payload is 40 bytes. If the receiver gets all 40 bytes intact and all prior bytes were contiguous, the ACK sent back will be `1001 + 40 = 1041`.

When reading a real capture, correlate these values with IP addresses, packet direction, the TCP stream, and adjacent segments. A single isolated segment is not enough to conclude that the application exchanged data successfully.

## 8. Workflow for Reading a Segment in Wireshark

In Wireshark, select a packet and expand the **Transmission Control Protocol** tree. You can read in this order:

1. **Identify endpoints:** read source/destination IPs in the IP header and source/destination ports in the TCP header. Record the direction of the packet you are viewing.
2. **Check flags:** determine whether this is SYN, SYN-ACK, data-carrying ACK, FIN, or RST.
3. **Read sequence and acknowledgment:** enable Relative Sequence Numbers if you want to track relative values; compare ACK against the reverse transmission direction.
4. **Check header length:** inspect Header Length/Data Offset to see where the payload starts and whether options exist.
5. **Read Window:** inspect receive window and negotiated Window Scale to evaluate flow control.
6. **Read Checksum:** check checksum status, keeping checksum offload in mind if capturing on the sending host.
7. **Inspect payload:** check TCP segment Len and the application protocol recognized by Wireshark. If data is TLS-encrypted, application content cannot be read without decryption keys.
8. **Correlate the full stream:** use Follow TCP Stream or filter by `tcp.stream` to inspect the handshake, data, ACKs, and connection teardown.

Useful display filters:

| Filter | Purpose |
|---|---|
| `tcp.port == 443` | Show TCP with source or destination port 443. |
| `tcp.flags.syn == 1` | Find segments with SYN. |
| `tcp.flags.reset == 1` | Find segments with RST. |
| `tcp.len > 0` | Show only segments carrying a TCP payload. |
| `tcp.analysis.retransmission` | Find retransmissions identified by Wireshark. |
| `tcp.analysis.duplicate_ack` | Find duplicate ACKs identified by Wireshark. |
| `tcp.window_size_value == 0` | Find segments advertising a receive window of 0. |

Names and presentation of certain fields may vary slightly across Wireshark versions. These are display filters, not capture filters; they filter packets already present in the capture.

## 9. Things to Watch Out for When Reading Captures

- **One packet does not always correspond to one application send.** TCP may coalesce data or split a byte stream across multiple segments; `send()` call boundaries are not preserved.
- **PSH is not a message-end marker.** Applications must define message boundaries themselves using framing, lengths, or protocol rules.
- **Sequence Number may be a relative number.** Wireshark often displays relative numbers for readability; do not mistake them for on-the-wire ISN values.
- **Bad checksums on the sender may be due to offload.** Check a capture on the receiving endpoint or NIC settings before concluding data is corrupted.
- **IP-fragmented packets may lack TCP headers in trailing fragments.** Only the first fragment begins with the TCP header; check IP reassembly before analyzing TCP.
- **A retransmission label is an analytical indicator, not absolute proof.** Packet loss during capture itself or capturing at an unsuitable vantage point can cause Wireshark to misinfer retransmissions.
- **Encrypted payloads cannot be read as plain text.** With TLS, TCP headers remain observable, but application contents are encrypted.

## Key Takeaways

Read a TCP segment by identifying the endpoints, then analyzing the header fields in order. Data Offset indicates payload position; flags describe control state; Sequence Number and Acknowledgment Number track bytes in both directions; Window reflects intake capacity; Checksum checks for errors; Options add MSS, Window Scale, SACK, and timestamps. Always correlate a segment against the full TCP stream, transmission direction, and IP context to avoid drawing wrong conclusions from a single packet.