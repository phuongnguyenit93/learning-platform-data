# NOP, End of Option List, and Option Space Limits

In the `NETWORK_PROTOCOL_TCP_UDP` module, we learn that TCP transmits a connection-oriented byte stream, whereas UDP sends independent datagrams. TCP uses handshakes, ACKs, and retransmissions to support reliability; options in the TCP header allow both endpoints to negotiate or announce capabilities such as MSS, Window Scale, SACK, and Timestamps. However, the space reserved for options is limited and must be encoded so the receiver can parse every byte accurately.

Two special options that frequently appear when reading packets are **NOP (No-Operation)** and **EOL (End of Option List)**. They occupy only one byte, carry no configuration value like MSS or Window Scale, yet play a key role in controlling how the option list is parsed and aligned. This lesson explains the structure of the TCP Options area, header length limits, how NOP and EOL work, and how to identify them in captures.

## 1. Where do TCP Options reside in the TCP header?

The TCP header has a minimum length of 20 bytes. When options need to be carried, TCP places them after the base header fields and before the application data. The **Data Offset** field in the TCP header specifies the total length of the TCP header in 32-bit words (each word is 4 bytes).

- Data Offset is 4 bits wide.
- The minimum value is `5`, corresponding to a `5 × 4 = 20`-byte header, meaning no options area.
- The maximum value is `15`, corresponding to a `15 × 4 = 60`-byte header.
- Since the base header occupies 20 bytes, the maximum TCP Options area is `60 - 20 = 40` bytes.

Overview diagram:

```text
+----------------------- TCP segment -----------------------+
| Base TCP header   | TCP Options and padding | TCP data    |
|     20 bytes      |      0 to 40 bytes      |             |
+-----------------------------------------------------------+
                    ^                         ^
                    |                         |
             Data Offset determines total TCP header length
```

If Data Offset is `5`, TCP data starts immediately after the 20-byte base header. If Data Offset is `8`, the TCP header is 32 bytes long, containing 12 bytes for options and padding. If Data Offset is `15`, the header reaches its maximum limit of 60 bytes.

Data Offset is critical when parsing packets: it tells the parser how many bytes to read before treating the remainder as TCP data. You cannot assume TCP data always begins immediately after byte 20.

## 2. General structure of a TCP option

Most TCP options share a three-part structure:

| Field | Size | Meaning |
|---|---:|---|
| Kind | 1 byte | Identifier code for the option type. |
| Length | 1 byte | Total length of the option, including Kind and Length. |
| Data | Variable | Value or payload of the option. |

For example, the MSS option has Kind `2`, Length `4`, and two bytes holding the MSS value. The Window Scale option has Kind `3`, Length `3`, and one data byte representing the window shift count.

NOP and EOL are two special cases: they have **only a single Kind byte**, with no Length field and no Data. Therefore, when reading an option list, the parser must recognize them before attempting to read the next byte as a Length field.

Common TCP options:

| Kind | Name | Typical length | Purpose |
|---:|---|---:|---|
| `0` | End of Option List (EOL) | 1 byte | Marks the end of the option list. |
| `1` | No-Operation (NOP) | 1 byte | Skips one byte, typically used for alignment or padding. |
| `2` | Maximum Segment Size (MSS) | 4 bytes | Advertises the maximum TCP data accepted by the receiver in one segment. |
| `3` | Window Scale | 3 bytes | Negotiates the scaling shift factor for the receive window field. |
| `4` | SACK Permitted | 2 bytes | Indicates support for Selective Acknowledgment. |
| `8` | Timestamps | 10 bytes | Carries timestamp and echoed timestamp values. |

## 3. How does NOP (No-Operation) work?

NOP has Kind `1` (`0x01`) and occupies exactly one byte. When a parser encounters NOP, it skips that byte and continues parsing the option immediately following it. NOP does not terminate the list, carries no data, and does not alter TCP connection state.

NOP is commonly used to:

- **Align options:** position the next option at a suitable offset, typically a 4-byte boundary.
- **Pad the options area:** insert a single byte when needed to bring the layout of options or remaining fields to a desired length.
- **Space options apart:** place variable-length options at convenient offsets for reading.

For example, suppose an option list contains a 4-byte MSS, a 2-byte SACK Permitted, and then a 10-byte Timestamps option. After MSS and SACK Permitted, the cumulative length is 6 bytes. Adding two NOPs (one byte each) moves the start of Timestamps to offset 8, which is a 4-byte boundary:

```text
Offset in options area
0..3   MSS                 4 bytes
4..5   SACK Permitted      2 bytes
6      NOP                 1 byte
7      NOP                 1 byte
8..17  Timestamps         10 bytes
```

In this example, the two NOPs carry no negotiation information. They merely occupy space so that the Timestamps option begins at offset 8. Options can be arranged in different orders depending on rules and implementations; when reading a capture, rely on each option's Kind and Length rather than assuming a fixed order.

NOP is also not synonymous with trailing end-of-list padding. If a parser sees NOP, it must continue reading the next option. Only EOL signals that no further options remain to be parsed.

## 4. How does EOL (End of Option List) work?

EOL has Kind `0` (`0x00`) and is exactly one byte long. When the parser encounters EOL, it treats the option list as ended. Any remaining bytes in the options area, if present, are ignored as padding so that the TCP header remains a multiple of 4 bytes.

EOL is typically placed after the last option when the total length of options does not fill the entire options area. Because Data Offset specifies the total header length, the parser still knows where TCP data begins even though the option list terminated early.

Example of a 12-byte options area:

```text
02 04 05 b4   03 03 07   00 00 00 00
|--- MSS ---| |-- WS --| | EOL + padding |
```

Interpretation:

- `02 04 05 b4`: MSS, Kind `2`, Length `4`, value `0x05b4` = 1460.
- `03 03 07`: Window Scale, Kind `3`, Length `3`, shift value `7`.
- First `00` byte: EOL, terminates the option list.
- Remaining three `00` bytes: padding; the parser stops interpreting them as new options once EOL is encountered.

In a capture, you may see multiple consecutive `00` bytes at the end of the options area. Do not treat each byte after EOL as an independent EOL option. The parser already stopped at the first EOL and ignores the remaining padding.

## 5. Why does TCP need NOP, EOL, and padding?

Data Offset represents TCP header length only in 4-byte units. Consequently, the total length of the TCP Options area must also be a multiple of 4 bytes. Yet options have varying lengths: MSS is 4 bytes, Window Scale is 3 bytes, SACK Permitted is 2 bytes, and Timestamps is 10 bytes. Combining these options can produce a total length not divisible by 4.

NOP and EOL handle that layout:

- NOP can be placed between options to align the next option or add a single padding byte.
- EOL marks the stopping point of the option list.
- Bytes after EOL can serve as padding through the end of the options area.
- The entire TCP header, including base header, options, and padding, must match the Data Offset value.

For example, if options total 11 bytes, one byte must be added to make the options area 12 bytes. You can use NOP if you want the parser to keep reading past that byte, or EOL if no options remain and the rest is merely padding. Which one is chosen depends on whether any further options remain to be parsed.

## 6. How does the 40-byte limit affect TCP?

The 40-byte maximum for TCP Options is a hard limit imposed by the width of the Data Offset field. Options such as MSS, Window Scale, SACK Permitted, and Timestamps share this finite space. If a SYN already consumes most of the 40 bytes for options, little room remains for additional options.

Example lengths of common options:

| Option | Bytes |
|---|---:|
| MSS | 4 |
| Window Scale | 3 |
| SACK Permitted | 2 |
| Timestamps | 10 |
| SACK block (per block) | 8 |

SACK Permitted and SACK blocks are two distinct items. SACK Permitted is typically negotiated in SYN and is 2 bytes long. SACK blocks can appear in later ACKs to describe out-of-order received data ranges; each block takes 8 bytes, so the number of blocks carried in one ACK is bounded by the remaining option space.

This limit also means a TCP segment carrying many options has a longer header. For the same MTU, a longer TCP header leaves fewer bytes for TCP data within that IP packet. TCP must account for the options present on a segment when sizing data to avoid exceeding PMTU.

This relates to MSS without turning MSS into MTU. MSS is the TCP data limit advertised by the receiver; MTU/PMTU limits the IP packet size along the path. A TCP header with options alters the actual maximum payload that can fit in one IP packet.

## 7. How a parser reads the TCP Options area

A TCP parser must use Data Offset to locate the end of the header, thereby computing the exact number of bytes in the options area. It then reads sequentially from the start of the options area:

1. If Kind equals `0`, EOL is reached and option parsing stops; ignore remaining bytes as padding.
2. If Kind equals `1`, NOP is reached; skip exactly one byte and continue.
3. For Kind other than `0` and `1`, read the next Length byte.
4. Validate Length: at least `2` bytes and not exceeding the remaining bytes in the options area.
5. Read Data of length `Length - 2`, then advance to the next option.

Illustrated with pseudocode:

```text
position = start_of_options
end = start_of_tcp_header   # derived from Data Offset

while position < end:
    kind = byte_at(position)

    if kind == 0:            # EOL
        break

    if kind == 1:            # NOP
        position += 1
        continue

    if position + 1 >= end:
        report_malformed_options()
        break

    length = byte_at(position + 1)
    if length < 2 or position + length > end:
        report_malformed_options()
        break

    parse_option(kind, bytes[position : position + length])
    position += length
```

Bounds checking is essential. The parser must never read past the header boundary defined by Data Offset, nor accept a Length of `0` or `1` for Kind-Length-Data options. Accepting an invalid length can cause the parser to misread application data as options, leading to parsing errors or packet-handling vulnerabilities.

## 8. Observing NOP, EOL, and header length in Wireshark

To inspect TCP Options, capture a new connection, focusing on SYN and SYN-ACK packets. In Wireshark:

```text
tcp.flags.syn == 1
```

Select a packet, expand **Transmission Control Protocol**, and inspect:

- **Header Length:** TCP header length, corresponding to Data Offset multiplied by 4.
- **Options:** list of options decoded by Wireshark, including MSS, NOP, Window Scale, SACK Permitted, Timestamps, or EOL if present.
- **Padding:** remaining padding bytes after EOL or used to complete the options area length.

You can filter for packets with a TCP header longer than the minimum:

```text
tcp.hdr_len > 20
```

On Linux, `tcpdump` can display TCP options in verbose mode:

```bash
sudo tcpdump -ni eth0 -vvv 'tcp[tcpflags] & tcp-syn != 0'
```

Replace `eth0` with the actual interface name. Depending on the tool version, output may describe options by name such as `mss`, `nop`, `wscale`, `sackOK`, or `TS val`. To inspect raw bytes, save the capture and open it in Wireshark to verify Kind, Length, and byte offsets.

When reading a capture, verify three things:

1. Data Offset indicates how many bytes long the TCP header is.
2. NOP consumes only one byte and the parser continues afterward; EOL stops option list parsing.
3. Total length of options and padding fits within 40 bytes and matches Data Offset.

## 9. Example: parsing an options area

Suppose Wireshark shows the following options area in a SYN packet:

```text
02 04 05 b4  04 02  01 01  08 0a 00 00 00 01 00 00 00 00  00 00
```

We parse sequentially:

| Bytes | Interpretation | Length |
|---|---|---:|
| `02 04 05 b4` | MSS, value 1460 | 4 |
| `04 02` | SACK Permitted | 2 |
| `01` | NOP | 1 |
| `01` | NOP | 1 |
| `08 0a 00 00 00 01 00 00 00 00` | Timestamps, TSval = 1, TSecr = 0 | 10 |
| `00` | EOL | 1 |
| `00` | Padding after EOL | 1 |

In total, the options area is 20 bytes long. The TCP header is therefore `20 + 20 = 40` bytes, corresponding to a Data Offset of `40 / 4 = 10`. When the parser encounters the two NOPs, it keeps reading; after reading Timestamps, it hits EOL and ignores the final padding byte.

This example demonstrates that NOP and EOL are not feature-negotiation options. They tell the parser how to step forward and where to stop within a bounded byte region.

## 10. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| NOP and EOL are both just padding bytes. | NOP skips one byte and continues parsing; EOL terminates the option list. |
| NOP has a Length field like MSS. | NOP is only one byte long, with no Length or Data. |
| EOL terminates the entire TCP segment. | EOL terminates only TCP Options parsing; the TCP header still continues up to the position specified by Data Offset. |
| Every `00` byte after EOL is a new EOL option. | The parser stops at the first EOL; remaining bytes are padding and ignored. |
| TCP Options can be arbitrarily long. | The options area is at most 40 bytes because Data Offset is 4 bits and counts in 4-byte units. |
| Data Offset counts only the 20-byte base header. | Data Offset counts the entire TCP header, including options and padding. |
| Seeing NOP means TCP is enabling a feature. | NOP negotiates no feature; it only controls read positioning and alignment. |

## 11. Key takeaways

- The TCP header is 20 to 60 bytes long; Data Offset measures its length in 4-byte units.
- The TCP Options area is at most 40 bytes and holds options such as MSS, Window Scale, SACK, and Timestamps.
- NOP has Kind `1`, is one byte long, and the parser skips it and continues.
- EOL has Kind `0`, is one byte long, and the parser stops reading the option list there.
- Bytes after EOL, if any, are padding; the parser does not interpret them as subsequent options.
- NOP can align the next option; EOL marks the end of the list when no more options need reading.
- Parsers must validate Length and options area bounds against Data Offset to prevent reading past the header.
- Options lengthen the TCP header; for the same MTU, the room left for TCP data in the packet can shrink.

When analyzing a TCP segment, read Data Offset first, then decode each option by Kind and Length. Recognizing NOP and EOL correctly pinpoints where the option list continues or ends and prevents mistaking padding for option data.
