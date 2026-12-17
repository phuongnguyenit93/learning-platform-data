# TCP Segment Structure and Header Length

TCP transmits data as a byte stream. Before the application data, each TCP segment has a **header** containing information that allows both endpoints of a connection to identify ports, track byte ordering, acknowledge data, perform flow control, and check for errors. Being able to read the header structure explains why Wireshark displays a segment with `SYN`, `ACK`, `Window`, `Options`, or `Checksum` the way it does.

The TCP header has a minimum length of **20 bytes** and a maximum length of **60 bytes**. The length changes when the segment carries TCP options. The `Data Offset` field indicates where the data begins, so the receiving device can accurately determine the boundary between the header and the payload.

## 1. Where Does a TCP Segment Sit in a Packet?

When sent over an Ethernet network, data is typically encapsulated across multiple layers. TCP creates a segment, IP places the segment into the payload of an IP packet, and then the link layer encapsulates the packet into a frame for transmission over the link.

```text
+----------------------+------------------------------------------+
| Ethernet frame       |                                          |
|  +-------------------+--------------------------------------+   |
|  | IP packet         |                                      |   |
|  |  +----------------+----------------------------------+  |   |
|  |  | TCP segment    |                                  |  |   |
|  |  |  +-------------+-------------------------------+  |  |   |
|  |  |  | TCP header  | TCP payload (may be empty)    |  |  |   |
|  |  |  +-------------+-------------------------------+  |  |   |
|  |  +--------------------------------------------------+  |   |
|  +--------------------------------------------------------+   |
+--------------------------------------------------------------+
```

In informal speech, people sometimes refer to the entire IP packet as a "TCP packet". For accurate analysis, it is necessary to distinguish the Ethernet header, IP header, TCP header, and TCP data. For example, IPv4's `Total Length` field or IPv6's `Payload Length` field belongs to the IP header; `Data Offset` belongs to the TCP header.

## 2. Fixed TCP Header Layout

Every TCP segment begins with a fixed 20-byte header. The fields have defined lengths and positions as follows:

| Byte offset in TCP header | Field | Length | Function |
|---:|---|---:|---|
| 0–1 | Source Port | 16 bits | Source port of the sending socket |
| 2–3 | Destination Port | 16 bits | Destination port of the receiving socket |
| 4–7 | Sequence Number | 32 bits | Sequence number of the first byte in the data section; in a SYN segment, this number is the ISN used to initialize the sequence number space |
| 8–11 | Acknowledgment Number | 32 bits | The next byte the ACK sender expects to receive, when the ACK flag is set |
| 12–13 | Data Offset, Reserved, and Flags | 16 bits | Indicates the header length and control flags |
| 14–15 | Window | 16 bits | Advertised receive window, before applying Window Scale if negotiated |
| 16–17 | Checksum | 16 bits | Error checking over the pseudo-header, TCP header, and TCP data |
| 18–19 | Urgent Pointer | 16 bits | Position information for urgent data when the URG flag is set |
| From byte 20 | Options and Padding | Variable | TCP extension options and alignment padding |
| After header | Data | Variable | Application data bytes |

Port numbers, sequence numbers, acknowledgment numbers, and other multi-byte fields are transmitted in *network byte order* (most significant byte first). When reading raw data, you must assemble the bytes in this order before converting them into numbers.

## 3. `Data Offset` Determines Header Length

`Data Offset` is a 4-bit field at the beginning of byte 12 of the TCP header (counting from byte 0). Its value represents the number of **32-bit words**, i.e., the number of 4-byte groups, from the start of the TCP header to the start of the payload.

\[
\text{TCP Header Length} = \text{Data Offset} \times 4\text{ bytes}
\]

Because the field is 4 bits wide, it can represent values from 0 to 15. A valid header must be at least 20 bytes long, so the minimum `Data Offset` is 5. The maximum value is 15, corresponding to 60 bytes. Thus, at most 40 bytes can be allocated for Options and Padding.

| Data Offset | Header length | Maximum length for Options and Padding |
|---:|---:|---:|
| 5 | 20 bytes | 0 bytes |
| 6 | 24 bytes | 4 bytes |
| 10 | 40 bytes | 20 bytes |
| 15 | 60 bytes | 40 bytes |

For example, if `Data Offset = 8`, the TCP header length is `8 × 4 = 32` bytes. Of that, 20 bytes are the fixed part and the remaining 12 bytes are Options and Padding. The payload starts at byte 32 from the beginning of the TCP header.

If a parser reads `Data Offset` as 5, it looks for the payload immediately after the first 20 bytes. If it reads 8, it must skip an additional 12 bytes of options. Misreading this field will cause every subsequent byte to be interpreted at the wrong offset.

## 4. TCP Control Flags

In the 16 bits at bytes 12–13, the first four bits are `Data Offset`, the next three bits are reserved, and the remaining nine bits are the modern control flags. Eight flags located in byte 13 are commonly seen in captures; the NS flag sits next to the reserved bits in byte 12.

| Flag | Meaning and usage |
|---|---|
| SYN | Synchronizes sequence numbers when establishing a connection. A SYN segment consumes one sequence number even if it carries no application data bytes. |
| ACK | Indicates that the Acknowledgment Number field is valid. After a connection is established, most segments normally have ACK set. |
| FIN | Signals that the sender has finished sending data in its direction; TCP can close the two directions independently. FIN consumes one sequence number. |
| RST | Resets the connection when a segment or connection state cannot be handled normally. |
| PSH | Hints to the receiving TCP stack to deliver data to the application promptly. PSH does not create message boundaries and does not guarantee one `send` corresponds to one `recv`. |
| URG | Indicates that the Urgent Pointer field is significant. The urgent data mechanism is rarely used by modern applications. |
| ECE | Participates in ECN (Explicit Congestion Notification) signaling according to the connection's ECN state and rules. |
| CWR | Signals that the sender has responded to an ECN congestion notification by reducing its congestion window. |
| NS | Historical ECN nonce bit; rarely seen in normal TCP traffic today. |

Some familiar flag combinations:

- `SYN`: requests to initiate a TCP connection.
- `SYN, ACK`: acknowledges the SYN request and sends the synchronization information of the other endpoint.
- `ACK`: acknowledges received data or state.
- `FIN, ACK`: signals completion of sending data in one direction and acknowledges received information.
- `RST, ACK` or `RST`: resets the connection in error situations or when it cannot continue.

Do not interpret a single flag in isolation while ignoring connection state, sequence numbers, and preceding segments. For example, a `SYN` normally appears when opening a connection; an `RST` may be a response to a port with no listening service or to an invalid TCP state.

## 5. Meaning of Other Important Fields

### Source Port and Destination Port

The two port fields are 16 bits long, allowing values from 0 to 65535. They help the operating system match a segment to the correct socket. Combined with the IP addresses in the IP header, the TCP protocol, and the source–destination address/port pairs, the operating system can distinguish multiple concurrent connections.

### Sequence Number and Acknowledgment Number

TCP numbers **bytes in the stream**, not individual segments. The `Sequence Number` of a segment carrying data is the sequence number of the first byte in the payload. In a SYN segment, this field carries the Initial Sequence Number (ISN); the SYN flag consumes one position in the sequence number space. FIN also consumes one position.

When `ACK = 1`, `Acknowledgment Number` normally indicates the next byte the receiver is expecting. For example, if bytes 1000 through 1499 are received contiguously, the receiver may send `ACK = 1500`. This is a cumulative ACK: it acknowledges that the contiguous data before 1500 has been received at the TCP layer.

These two fields wrap around modulo \(2^{32}\). Therefore, when inspecting long-lived traffic or analyzing relative sequence numbers, you need to understand how your tool displays sequence numbers and avoid comparing them as unbounded integers.

### Window

The `Window` field is 16 bits long and advertises the amount of additional data the receiver is willing to accept. It is used for flow control. If both endpoints negotiate the Window Scale option in the SYN segments, the window value advertised in non-SYN segments is left-shifted by the negotiated scale factor:

\[
\text{Advertised Window} = \text{Window Field} \times 2^{\text{Scale Factor}}
\]

The raw Window field in the header remains only 16 bits wide; the Window Scale option allows representing larger windows. This scale factor is not applied to the Window field in SYN segments. When reading Wireshark, distinguish the raw header value from the decoded window calculated after applying Window Scale.

### Checksum

The TCP checksum detects errors over the TCP header and payload, and also includes part of the IP information in the calculation via a **pseudo-header**. The pseudo-header is not a field inserted into the TCP segment; it is used during checksum calculation to verify whether the segment is associated with the right source address, destination address, and protocol.

The IPv4 pseudo-header consists of the source and destination IPv4 addresses, a zero field, the TCP protocol number, and the TCP length. For IPv6, the pseudo-header uses the source and destination IPv6 addresses, the upper-layer length, and the corresponding Next Header value. The checksum calculation uses a *one's-complement sum* over 16-bit words; the resulting checksum is placed in the TCP header's Checksum field.

Checksum detects data corruption but does not repair data. When a checksum is invalid, the segment is typically discarded; TCP can detect missing data via ACKs or timeouts and retransmit using its mechanisms.

### Urgent Pointer

Urgent Pointer is only meaningful when the URG flag is set. It specifies the end position of the urgent data region according to TCP rules, calculated relative to the Sequence Number. Many modern applications do not rely on the urgent data mechanism; when reading a capture, do not infer that the entire payload is urgent data just because URG is set.

## 6. Options and Padding

Options extend TCP's capabilities without changing the fixed header portion. Because each option has a different length, `Data Offset` indicates the total header length after accounting for both Options and Padding.

An option typically has a `Kind`, `Length`, and `Data` structure. Two special options do not require a Length field:

- **End of Option List (Kind 0):** marks the end of the option list.
- **No-Operation (Kind 1):** a one-byte filler, commonly used to align the next option.

Some common options:

| Option | Purpose | When it typically appears |
|---|---|---|
| MSS (Maximum Segment Size) | Indicates the maximum amount of TCP data the sender wants to receive in a single segment, excluding TCP/IP headers | In SYN |
| Window Scale | Negotiates the scaling factor for the Window field to support receive windows larger than 65535 bytes | In SYN and SYN-ACK when both sides negotiate |
| SACK Permitted | Negotiates the ability to use Selective Acknowledgment | In SYN and SYN-ACK |
| SACK | Reports blocks of bytes received out of sequence beyond the contiguous portion, helping the sender know more precisely which data is missing | In ACK when SACK has been negotiated |
| Timestamp | Carries a timestamp value and timestamp echo, supporting RTT measurement and certain sequence number protection functions | In segments once negotiated |

The total length of Options must be padded so that the TCP header ends on a 32-bit boundary. Thus, `Data Offset` always represents a number of 4-byte words. Padding is not application payload and does not increase the application data sent.

## 7. Header Length Calculation and Reading Example

Suppose a TCP segment has the following values in a packet analysis:

```text
Source Port:       51514
Destination Port:  443
Sequence Number:   100000
Acknowledgment:    200001
Flags:             ACK, PSH
Window:            64240
Data Offset:       8
Checksum:          0x7A31
```

From `Data Offset = 8`, we calculate:

```text
TCP header length = 8 × 4 = 32 bytes
Fixed header      = 20 bytes
Options + Padding = 32 - 20 = 12 bytes
```

If the IP packet carries a 120-byte TCP segment, the TCP payload is:

```text
TCP payload = 120 - 32 = 88 bytes
```

This value assumes 120 bytes is the length of the entire TCP segment, not the length of the entire IP packet or Ethernet frame. If the initial figure is the IP packet length, you must also subtract the IP header length before calculating the TCP payload.

## 8. Observing the TCP Header with Packet Analysis Tools

### Wireshark

When selecting a packet in Wireshark, expand the **Transmission Control Protocol** section to view the decoded fields. Items to check include:

- `Src Port` and `Dst Port`: identify the two ports of the segment.
- `Sequence Number` and `Acknowledgment Number`: check byte ordering and acknowledgment progress.
- `Header Length`: view the header byte count parsed from Data Offset.
- `Flags`: inspect SYN, ACK, FIN, RST, PSH, URG, ECE, and CWR.
- `Window`: compare the raw value and the window information after applying Window Scale.
- `Options`: inspect MSS, SACK, Window Scale, Timestamp, and other options.
- `Checksum`: view the value and checksum verification status if the capture contains sufficient data.

Some useful display filters:

```text
tcp.flags.syn == 1
tcp.flags.reset == 1
tcp.window_size_value == 0
tcp.options.mss_val
tcp.len > 0
```

`tcp.len` in Wireshark represents the decoded TCP data length, not the total TCP header length. Filters display packets matching the condition; they do not replace inspecting the surrounding packet flow to understand connection state.

### tcpdump

On Linux or systems with `tcpdump`, you can capture TCP headers for analysis:

```bash
# Display detailed TCP header and flags
sudo tcpdump -ni eth0 -vv 'tcp port 443'

# Write TCP traffic to a file to open with Wireshark
sudo tcpdump -ni eth0 -s 0 -w tcp-capture.pcap 'tcp port 443'
```

Replace `eth0` with the actual network interface. The capture must be taken at an appropriate point and have enough bytes to decode; if the snap length is too short, parts of the header or payload may be truncated.

### Note on Checksum Offload

When capturing directly on the sending host, Wireshark or tcpdump sometimes displays the TCP checksum as seemingly incorrect. A common cause is checksum offload: the operating system delegates checksum calculation to the network card after the capture software observes the packet. Therefore, packets in a local capture may not yet contain the final checksum. Consider the capture point, offload status, and a capture on the receiving host or an intermediate point before concluding that a segment is genuinely corrupted.

## 9. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| The TCP header is always 20 bytes long | 20 bytes is the minimum length; Options make the header longer, up to 60 bytes. |
| Data Offset is the number of bytes | It is the number of 32-bit words; multiply the value by 4 to get bytes. |
| Sequence Number counts segments | TCP numbers bytes in the stream; SYN and FIN also consume one sequence number. |
| ACK confirms the application has processed the data | ACK confirms reception progress at the TCP layer; it does not prove the application has read or saved the data. |
| PSH marks message boundaries | TCP remains a byte stream; PSH does not create message boundaries. |
| Window is the congestion window | Window in the header is the receive window advertised by the peer; `cwnd` is the congestion control state maintained by the sender. |
| TCP checksum only checks the payload | Checksum covers the pseudo-header, TCP header, and payload. |
| Options sit outside the header length | Options and Padding are inside the TCP header and are included in Data Offset. |

## 10. Self-Check

1. **A segment has `Data Offset = 5`.** The header is 20 bytes long and has no room for Options.
2. **A segment has `Data Offset = 12`.** The header is 48 bytes long; 28 bytes after the fixed part are allocated to Options and Padding.
3. **A SYN has Sequence Number 5000.** The first data byte after the SYN, if any, starts at sequence number 5001 because SYN consumes one position.
4. **An ACK has Acknowledgment Number 9001.** The ACK sender is expecting sequence number 9001 next; contiguous bytes prior to it have been acknowledged at the TCP layer.
5. **A packet has a Window Field of 1000 and a negotiated Window Scale of 3.** For a non-SYN segment, the window is interpreted as `1000 × 2³ = 8000` bytes.
6. **Wireshark flags an invalid checksum when capturing on the sending host.** Check checksum offload and the capture point before concluding that data on the network is corrupted.

When analyzing a TCP segment, read `Data Offset` first to determine the boundary between the header and the payload. Then inspect ports, sequence/acknowledgment numbers, flags, window, checksum, and options. Reading in this order helps you understand the segment structure accurately and avoid confusing TCP control fields with application data.