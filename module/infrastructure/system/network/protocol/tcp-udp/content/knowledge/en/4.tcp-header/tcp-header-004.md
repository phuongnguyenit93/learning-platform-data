# Data Offset, Reserved Bits, and Determining the Payload

A TCP segment consists of a header followed by data. The TCP header has a variable length: the fixed portion is 20 bytes long, while TCP options can make the header longer. When reading packet captures or parsing raw data, a program needs to know precisely where the header ends so it does not mistake options for payload. The **Data Offset** field in the TCP header provides that length.

The header also contains reserved bits to preserve protocol extensibility. They must normally be sent as 0. These reserved bits must be distinguished from the NS flag bit and other TCP control flags. By combining Data Offset with the segment length provided by the IP layer, you can determine the number of TCP payload bytes.

After this lesson, you will be able to:

- Identify the position and meaning of the Data Offset field in the TCP header.
- Convert the Data Offset value into header length in bytes.
- Explain the role of the reserved bits, the NS bit, and adjacent control flags.
- Describe how TCP options and padding change the header length.
- Calculate TCP payload length from TCP segment length or IP length information.
- Recognize invalid headers, truncated packets, and common errors when analyzing captures.

## 1. A TCP Segment Consists of Header and Payload

TCP provides applications with an ordered byte stream. At the network layer, the byte stream is transported in TCP segments. Each segment has a header containing information such as ports, sequence numbers, ACKs, receive window, checksum, and control flags. If the segment carries application data, that data follows the header.

```text
+-----------------------------+------------------------------+
| TCP header                  | TCP payload                  |
| 20 to 60 bytes              | 0 bytes or more              |
+-----------------------------+------------------------------+
                      A TCP segment
```

The TCP header has a 20-byte fixed portion. The Options field can appear after the fixed portion and make the header longer. Therefore, you cannot always assume the payload starts immediately after byte 20. Data Offset indicates the total length of the header, including the fixed portion, options, and padding.

The payload can have a length of 0. For example, a segment used solely to initiate a connection or acknowledge data may carry no application data bytes. Conversely, a segment with a payload containing application bytes can still carry control flags such as ACK or PSH.

## 2. The Data Offset Field

**Data Offset** is a 4-bit field in the TCP header, also referred to as *Header Length* in some tools and documentation. Its value is not counted directly in bytes, but in 32-bit units—that is, the number of 4-byte words.

Calculation rule:

\[
\text{TCP header length (bytes)} = \text{Data Offset} \times 4
\]

Since the fixed header portion is already 20 bytes, the minimum valid Data Offset value is 5. A 4-bit field can represent at most 15, so the TCP header can be at most 60 bytes long.

| Data Offset | Header length | Common meaning |
|---:|---:|---|
| 5 | 20 bytes | Fixed header only, no options |
| 6 | 24 bytes | 4 bytes allocated for options and/or padding |
| 7 | 28 bytes | 8 bytes allocated for options and/or padding |
| 10 | 40 bytes | 20 bytes allocated for options and/or padding |
| 15 | 60 bytes | Maximum header length; 40 bytes for options and padding |

Values less than 5 cannot describe the full fixed TCP header and are considered invalid. Values greater than 15 cannot be represented in a 4-bit field. When a parser encounters an invalid Data Offset or one larger than the actual bytes available in the capture, it should report an invalid packet or truncated data rather than reading payload at a guessed offset.

### Example Converting Data Offset to Bytes

Suppose a packet capture shows Data Offset equal to 8. The header length is:

\[
8 \times 4 = 32\text{ bytes}
\]

Thus, the first 20 bytes are the fixed header, the next 12 bytes belong to the options/padding region, and the TCP payload starts after a total of 32 bytes from the start of the TCP header.

If Data Offset equals 5, the payload starts immediately after the 20-byte fixed header. If Data Offset equals 10, the payload starts after 40 bytes, even though the fixed portion is still only 20 bytes.

## 3. Position of Data Offset and Reserved Bits

Data Offset is located in byte 12 of the TCP header when counting from 0. This byte consists of 4 Data Offset bits in the upper nibble and 4 control bits in the lower nibble. In the modern TCP layout, the lower 4 bits consist of 3 Reserved bits and 1 NS (Nonce Sum) bit. The next byte contains the eight standard control flags.

```text
Byte 12                         Byte 13
+-------------------------------+--------------------------------+
| Data Offset | Reserved | NS   | CWR | ECE | URG | ACK | PSH | RST | SYN | FIN |
|   4 bits    |  3 bits  | 1 bit|             8 bits             |
+-------------------------------+--------------------------------+
```

The diagram shows the logical positions of the fields across two consecutive bytes; when reading raw bits, remember that bit order is represented from most significant bit to least significant bit.

### 3.1. Three Reserved Bits

The Reserved bits are set aside for future TCP extensibility. According to standard TCP format, the sender sets them to 0. A parser should not assign application meaning to these bits without an extension specification defining their use.

If a capture shows one or more Reserved bits set to non-zero, it is a sign to investigate: the packet may be malformed, a special extension mechanism may be in use, or the tool may be misinterpreting bit positions. Do not confuse these bits with the NS flag or the CWR/ECE flags in the following byte.

### 3.2. The NS Bit and Control Flags

The NS bit sits next to the three Reserved bits in byte 12. It is defined as a separate control bit related to the ECN nonce mechanism once proposed for TCP. In most routine TCP analysis, you rarely need to rely on this bit, though it should still be distinguished from the three Reserved bits.

Byte 13 contains eight flags:

| Flag | Name | General meaning |
|---|---|---|
| CWR | Congestion Window Reduced | Signals that the sender has responded to an ECN congestion indication |
| ECE | ECN-Echo | Used in exchanging ECN information according to TCP state |
| URG | Urgent | Indicates that the Urgent Pointer field is meaningful |
| ACK | Acknowledgment | The Acknowledgment Number field is valid |
| PSH | Push | Requests passing received data up to the application with push semantics; does not create message boundaries |
| RST | Reset | Requests resetting or rejecting the TCP connection state |
| SYN | Synchronize | Establishes and synchronizes sequence numbers when opening a connection |
| FIN | Finish | Signals that the sender has no more data to send in that direction |

These flags are part of the TCP header and do not alter how Data Offset is calculated. When analyzing a packet, read Data Offset to locate the payload, then read the flags to understand the control purpose of the segment.

## 4. TCP Options and Padding Lengthen the Header

TCP options sit after the 20-byte fixed header. They allow both endpoints to negotiate or exchange additional information without changing the fixed portion size. Some common options include:

| Option | Purpose |
|---|---|
| MSS (Maximum Segment Size) | Announces the maximum TCP payload size the sender is willing to receive in one segment |
| Window Scale | Extends how the Receive Window is represented to support windows larger than 65,535 bytes |
| SACK Permitted | Indicates that the sender supports Selective Acknowledgment |
| SACK | Indicates data blocks received beyond the normally acknowledged contiguous range |
| Timestamps | Exchanges timestamps, supporting functions such as RTT measurement and sequence number protection in certain scenarios |

Options have their own format. Most options have a Kind and Length field, followed by option data. Two common special cases are:

- **EOL (End of Option List):** marks the end of the options list; remaining bytes may be padding.
- **NOP (No Operation):** a one-byte filler that can be used to align the next option.

The total length of options and padding must make the TCP header end on a 32-bit boundary. Therefore, the portion after the fixed 20 bytes always has a length that is a multiple of 4 bytes. Data Offset includes padding, not just the bytes containing meaningful options.

For example, if a TCP header has 10 bytes of actual options, 2 bytes of padding must be added to make the extension area 12 bytes long. The total header is then 20 + 12 = 32 bytes and Data Offset equals 8. If padding is ignored, a parser will calculate the payload start position incorrectly.

### Illustration of Header Structure with Options

```text
+---------------------------------------+
| Fixed TCP header                      | 20 bytes
+---------------------------------------+
| TCP options                           | variable
+---------------------------------------+
| Padding (if needed)                   | 0-3 bytes
+---------------------------------------+
| TCP payload                           | remainder of the TCP segment
+---------------------------------------+
```

Since the maximum header is 60 bytes, the options plus padding region cannot exceed 40 bytes. If a packet declares Data Offset as 15, the payload begins after byte 60 of the TCP segment.

## 5. Determining TCP Payload Length

To determine the payload, you need two pieces of information: the total TCP segment length and the TCP header length. Data Offset provides the second piece.

\[
\text{TCP payload length} = \text{TCP segment length} - \text{TCP header length}
\]

Substituting the Data Offset formula:

\[
\text{TCP payload length} = \text{TCP segment length} - (\text{Data Offset} \times 4)
\]

If you only have information from the IP packet, you must first accurately determine the IP data portion containing the TCP segment. For IPv4, the Total Length field includes the IPv4 header and IP payload; the IHL field indicates the IPv4 header length in 4-byte units. For an unfragmented IPv4 packet with TCP immediately following the IPv4 header:

\[
\text{TCP payload length} = \text{IPv4 Total Length} - (\text{IHL} \times 4) - (\text{Data Offset} \times 4)
\]

For IPv6, the Payload Length field excludes the IPv6 base header but may include extension headers before TCP. When extension headers are present, their lengths must be subtracted before determining the TCP segment length. If an IP packet is fragmented, the full IP packet must be reassembled before analyzing the TCP header and payload.

### Example Calculation from IPv4 Total Length

Suppose Wireshark shows:

- IPv4 Total Length = 1500 bytes.
- IPv4 IHL = 5, corresponding to an IP header length of 5 × 4 = 20 bytes.
- TCP Data Offset = 8, corresponding to a TCP header length of 8 × 4 = 32 bytes.

The TCP payload length is:

\[
1500 - 20 - 32 = 1448\text{ bytes}
\]

You can double-check by adding the parts:

```text
IPv4 header       20 bytes
TCP header        32 bytes
TCP payload     1448 bytes
                ----------
IPv4 Total      1500 bytes
```

If Data Offset in the same packet were 5, the TCP header would be only 20 bytes and the payload would be 1460 bytes, assuming other IP details stay the same. When Data Offset increases, the header region grows and the payload region shrinks accordingly when total segment length is unchanged.

### Segments Without Payload

Not every TCP segment contains application data. For example, a SYN segment typically carries TCP options but may carry no payload. Pure ACKs also normally carry no payload. In these cases, the total TCP segment length equals the TCP header length and the calculation returns 0.

Do not assume a payload exists simply because a segment is larger than 20 bytes: the extra size may be TCP options. Conversely, do not assume the payload is empty just because a segment has the ACK flag set; ACK can accompany data in the same segment.

## 6. Reading Data Offset in Packet Captures

In Wireshark, open a TCP packet and expand the **Transmission Control Protocol** section. The displayed name may be `Header Length` or `Data Offset`, depending on the version and presentation. Inspect these fields:

1. **Header Length:** TCP header length in bytes.
2. **Options:** list of TCP options if present.
3. **Flags:** the control flags of the segment.
4. **TCP Segment Len:** TCP data length, if displayed by the tool.

Some useful display filters:

| Wireshark display filter | Purpose |
|---|---|
| `tcp` | Display TCP packets |
| `tcp.hdr_len > 20` | Find TCP headers longer than the fixed portion, usually with options |
| `tcp.hdr_len == 20` | Find TCP headers without an extension region |
| `tcp.len > 0` | Find segments with a TCP payload |
| `tcp.len == 0` | Find segments carrying no TCP payload |
| `tcp.flags.syn == 1` | Find segments with the SYN flag |

Compare a SYN segment with a data-carrying ACK. SYN usually has a Data Offset greater than 5 because it carries MSS, SACK Permitted, Window Scale, or Timestamp. A pure ACK may have a Data Offset of 5. Specific values depend on the operating system, configuration, and options supported by both endpoints.

### When a Packet Capture Is Incomplete

If a capture starts mid-connection, you can still read Data Offset and header fields in captured segments, but you will not necessarily know the options negotiated during the handshake. If a capture truncates packets, the bytes needed to read the full TCP header or options may be unavailable.

Some network cards and operating systems use offloading mechanisms to handle segmentation or checksums. Captures taken directly on the sending host sometimes show segments larger than the actual transmitted size or checksums that appear invalid because hardware computes them after the capture point. When results look unusual, consider the capture location and compare with a capture at the receiving endpoint or an intermediate network point.

## 7. Reading Data Offset from Raw Bytes

If you already have the starting bytes of a TCP segment after the IP layer has processed headers and reassembled fragments, you can extract Data Offset from the upper 4 bits of byte 12. The following Python example simply illustrates how to determine the header length and payload portion; `tcp_segment` must begin at the exact first byte of the TCP header.

```python
def split_tcp_header_and_payload(tcp_segment: bytes):
    # Minimum fixed TCP header is 20 bytes.
    if len(tcp_segment) < 20:
        raise ValueError("TCP segment is too short to contain the fixed header")

    # Upper 4 bits of byte 12 are Data Offset, counted in 4-byte units.
    data_offset_words = tcp_segment[12] >> 4
    tcp_header_length = data_offset_words * 4

    if data_offset_words < 5:
        raise ValueError("Data Offset is less than 5: invalid TCP header")
    if tcp_header_length > len(tcp_segment):
        raise ValueError("Capture does not contain enough bytes for the TCP header")

    header = tcp_segment[:tcp_header_length]
    payload = tcp_segment[tcp_header_length:]
    return header, payload
```

The right shift `>> 4` drops the lower 4 bits of byte 12 and keeps the 4 Data Offset bits. Multiply the result by 4 to convert from 32-bit units to bytes. Then use this length as the starting point for the payload.

This code snippet does not replace a full TCP/IP parser. In production systems, you must check the IP version, handle IPv4 options or IPv6 extension headers, reassemble IP fragments, verify packet lengths, and handle truncated capture data before calling this function.

## 8. Common Parsing Mistakes

- **Treating Data Offset as byte count:** Data Offset counts 32-bit words. You must multiply by 4 to get bytes.
- **Always assuming the TCP header is 20 bytes:** the header can be up to 60 bytes long when containing options and padding.
- **Ignoring padding:** options are aligned to a 32-bit boundary; Data Offset includes padding.
- **Confusing Reserved with NS:** in the modern layout, there are three Reserved bits and one separate NS bit in byte 12.
- **Reading payload immediately after byte 20:** if Data Offset is greater than 5, that offset still belongs to options or padding.
- **Subtracting IP lengths incorrectly:** IPv4 Total Length includes the IPv4 header; IPv6 Payload Length excludes the IPv6 base header but may include extension headers.
- **Assuming segments with ACK carry no data:** ACK can accompany payload; you must rely on actual lengths.
- **Assuming all bytes after the TCP header form one application message:** TCP is a byte stream; segment boundaries do not necessarily match write boundaries or application messages.
- **Ignoring IP fragmentation and capture truncation:** you cannot accurately calculate TCP payload without having enough of the TCP segment or reassembling the required IP packet.

## 9. Lab Exercises

1. **Find Data Offset in SYN:** start a new TCP connection in a lab environment and filter `tcp.flags.syn == 1`. Expand the TCP header, record Data Offset, Header Length, and each decoded option.
2. **Compare headers with and without options:** find a segment with `tcp.hdr_len == 20` and a segment with `tcp.hdr_len > 20`. Calculate options plus padding length as Header Length minus 20.
3. **Calculate payload manually:** pick an unfragmented IPv4 packet, record Total Length, IHL, and Data Offset, and calculate the TCP payload using the formula. Compare your result with `tcp.len` in Wireshark.
4. **Observe segments without payload:** filter `tcp.len == 0`, inspect the SYN/ACK/FIN flags, and check whether the header has options. Explain why a header can be longer than 20 bytes while the payload remains 0.
5. **Test the parser:** pass a TCP segment stripped of its IP header to the Python function. Test cases where Data Offset is 5, 8, less than 5, and larger than the available bytes. Identify which cases are accepted and which should raise errors.

Only capture packets on devices and networks you are authorized to observe. When recording results, clearly state the capture point, whether packets were fragmented or truncated, and the assumptions used in calculations.

## 10. Mastery Check

Before moving on to the next TCP topic, answer these questions for yourself:

- [ ] Where is Data Offset located in the TCP header and how many bits wide is it?
- [ ] Why is Data Offset counted in 4-byte units?
- [ ] How many bytes do the minimum and maximum Data Offset values correspond to?
- [ ] Does Data Offset include TCP options and padding?
- [ ] How many Reserved bits are in the modern layout, and how do they differ from the NS bit?
- [ ] How do you calculate TCP payload length from TCP segment length?
- [ ] When using IPv4 Total Length, which components must be subtracted?
- [ ] Why must IPv6 extension headers and IP fragmentation be handled before calculating payload?
- [ ] Why can a SYN segment have a TCP header longer than 20 bytes while having no payload?
- [ ] How do you recognize when a packet capture is missing the bytes required to read the full header?

You have mastered this topic when you can look at Data Offset, compute the header length, locate the exact start of the payload, and explain the impact of options, padding, and capture data limitations.

## Key Terminology

| Term | Meaning |
|---|---|
| Data Offset | 4-bit field indicating TCP header length in 4-byte units |
| TCP header length | Total length of the TCP header portion, including fixed part, options, and padding |
| Reserved bits | Placeholder bits for extensibility; normally must be sent as 0 |
| NS | Separate control bit sitting next to the Reserved bits |
| TCP options | Extension fields such as MSS, Window Scale, SACK, and Timestamp |
| Padding | Filler bytes ensuring the TCP header length is a multiple of 4 bytes |
| TCP payload | Data portion following the TCP header in a segment |
| IHL | IPv4 field indicating IPv4 header length in 4-byte units |
| Total Length | IPv4 field indicating total IPv4 packet length, including header and payload |
| Capture truncation | Condition where packet data stored in a capture is missing part of the original bytes |