# Options and Padding Regions

TCP has a fixed header portion with a minimum length of 20 bytes and a variable-length extension area called **Options**. This region allows both endpoints of a connection to exchange capabilities such as Maximum Segment Size (MSS), receive window scaling (Window Scale), Selective Acknowledgment (SACK), and timestamps. Because options vary in length, TCP also requires **Padding** so the header is always a multiple of 4 bytes.

Options and Padding affect how the TCP header is read, the maximum data size in a single packet, compatibility with intermediate devices, and connection diagnostics. For example, a connection may complete its handshake successfully yet suffer poor performance if an important option is stripped; or a packet capture may show a 40-byte TCP header instead of 20 bytes because multiple options are present.

After this lesson, you will be able to:

- Identify the position and size limits of the TCP Options region.
- Explain the Data Offset field and the role of Padding.
- Read the Kind-Length-Value structure of common options.
- Understand how MSS, Window Scale, SACK, and Timestamp are used in a TCP connection.
- Analyze TCP Options in Wireshark or `tcpdump` and recognize anomalous signs.

## 1. Position of Options in the TCP Header

### 1.1. Fixed Header and Extension Region

The TCP header has a 20-byte fixed portion. When Options are present, this region sits immediately after the fixed portion and before application data. Padding, if needed, also resides inside the header and counts toward header length.

```text
  0                   1                   2                   3
  0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
 +-------------------------------+-------------------------------+
 |          Source Port          |       Destination Port        |
 +-------------------------------+-------------------------------+
 |                        Sequence Number                        |
 +---------------------------------------------------------------+
 |                    Acknowledgment Number                      |
 +----+------+-------------------+-------------------------------+
 |Data|Reserved|      Flags      |          Window Size          |
 |Offset|      |                 |                               |
 +-------------------------------+-------------------------------+
 |           Checksum            |         Urgent Pointer        |
 +-------------------------------+-------------------------------+
 |                  Options (0-40 bytes)                         |
 +---------------------------------------------------------------+
 |                  Padding (if required)                        |
 +---------------------------------------------------------------+
 |                        Application Data                       |
 +---------------------------------------------------------------+
```

The diagram focuses on the relative position of Options. In an actual header, Data Offset, Reserved/NS bits, and TCP flags are packed into the bits of the same bytes according to the TCP format.

### 1.2. Data Offset Indicates Header Length

The **Data Offset** field (also called Header Length) is 4 bits long and expresses the total TCP header length in 32-bit units, i.e., each unit equals 4 bytes. This field accounts for the fixed header, Options, and Padding.

- Minimum value is `5`: `5 × 4 = 20 bytes`, with no Options.
- Maximum value is `15`: `15 × 4 = 60 bytes`.
- Consequently, the Options plus Padding area can occupy at most 40 bytes.

For example, if Data Offset equals `10`, the TCP header length is `10 × 4 = 40 bytes`. Everything beyond the 20 fixed bytes consists of Options and Padding.

Data Offset does not report the length of Options separately. When reading a packet, you must parse the individual options and the end-of-options point to distinguish actual option bytes from padding bytes.

### 1.3. Why Align to 4 Bytes?

The TCP header is expressed in 32-bit units. Therefore, the total header length must be divisible by 4. However, individual options can be 2, 3, 4, 10, or variable bytes long. Padding fills the remaining gap so the total length reaches a multiple of 4.

For example, if options occupy 19 bytes, 1 byte must be added so the extension region is 20 bytes long. The total header is `20 + 20 = 40 bytes`, corresponding to Data Offset equal to `10`.

Padding carries no application data and does not alter the meaning of options. Nevertheless, these bytes reside within the TCP header and are included in the TCP checksum.

## 2. Structure of a TCP Option

### 2.1. Kind-Length-Value Format

Most TCP options use a general structure:

| Field | Size | Meaning |
|---|---:|---|
| Kind | 1 byte | Code identifying the option type. |
| Length | 1 byte | Total option length, including Kind, Length, and Value. |
| Value | Variable | Option data, if any. |

Two special options are only 1 byte long and have no Length field:

- **EOL (End of Option List), Kind 0:** marks the end of the option list. Any remaining bytes in the extension region are padding.
- **NOP (No-Operation), Kind 1:** carries no value; commonly used to align the position of the next option.

For options with a Length field, the length must include both the Kind and Length bytes. For example, the MSS option has Kind `2`, Length `4`, and a 2-byte Value. A parser must not treat the Length number as the number of Value bytes.

### 2.2. Example Reading the MSS Option

Suppose the first bytes of an option are:

```text
02 04 05 B4
```

Read sequentially:

1. `02`: Kind 2, meaning MSS.
2. `04`: total option length is 4 bytes.
3. `05 B4`: 16-bit value in big-endian form.

`0x05B4` equals `1460` in decimal. The sender is advertising an MSS of 1460 bytes for the corresponding TCP connection.

### 2.3. Size Limits

The Options region has at most 40 bytes because Data Offset can represent a header of at most 60 bytes. When a SYN needs to carry multiple options, they must share this limit. Some options have fixed lengths, while others have variable lengths—for example, SACK can carry multiple acknowledgment blocks.

Not all options appear in every packet. Many options are sent in SYN to exchange capabilities; certain options then appear in ACKs or other segments once both endpoints have agreed on their use.

## 3. Common TCP Options

### 3.1. MSS — Maximum Segment Size

MSS has Kind `2`, Length `4`, and a 2-byte Value. It advertises the maximum amount of TCP data the receiver is willing to accept in a single segment, excluding the IP header and TCP header.

MSS is normally sent in SYN. Each TCP endpoint can advertise its own MSS, so the values in the two directions do not have to match. The sender uses the MSS advertised by the peer together with PMTU and actual header sizes to choose how much data to place in a segment.

For example, with a 1500-byte MTU and basic IPv4/TCP headers, a common MSS is 1460 bytes. If a connection traverses a tunnel that lowers the effective MTU to 1400, a safe MSS for IPv4 with basic headers would be approximately 1360 bytes. Distinguish the advertised MSS from the actual segment payload size: the sender must still consider PMTU and active headers.

### 3.2. Window Scale — Expanding the Receive Window

Window Scale has Kind `3`, Length `3`, and a 1-byte Value. It allows TCP to represent receive windows larger than the 16-bit limit of the Window field in the basic header.

The basic Window field is 16 bits, so its maximum direct value is 65,535 bytes. On links with high bandwidth and large RTT, this window can be too small to keep enough data in flight. Window Scale provides a bit-shift factor to interpret the Window field as a larger window.

Key points to remember:

- Window Scale is exchanged in SYN; each direction has its own shift factor advertised by the receiving endpoint.
- Valid shift counts are bounded by the TCP Window Scale specification; typical values lie between 0 and 14.
- After successful negotiation, the Window field in subsequent segments is interpreted using the corresponding factor.
- If the option is not negotiated during the handshake, endpoints cannot unilaterally apply Window Scale to that connection.

The window value is interpreted according to the formula `receive window = Window field × 2^shift`. For example, if the Window field is 30,000 and the shift count is 7, the advertised window is `30,000 × 128 = 3,840,000 bytes`.

Window Scale expands the ability to advertise a receive window. It does not by itself speed up a connection if the application, congestion window, RTT, packet loss, or machine resources remain the bottleneck.

### 3.3. SACK Permitted and SACK

**Selective Acknowledgment (SACK)** allows the receiver to report the exact sequence number ranges it has received, even when a piece of data in the middle is missing. As a result, the sender can retransmit the missing portions instead of inferring that all data after the loss point never arrived.

Two related options:

- **SACK Permitted**, Kind `4`, Length `2`: sent in SYN to indicate the sender supports SACK.
- **SACK**, Kind `5`, variable length: appears in ACKs once SACK is permitted; carries one or more received sequence blocks.

Each SACK block takes 8 bytes to represent two sequence number boundaries; the option length is `2 + 8 × number_of_blocks`. Because the Options space is at most 40 bytes, the number of blocks that can fit in a single ACK is limited, especially when the packet also needs other options.

For example, the receiver gets bytes in sequence ranges 1000–1999 and 3000–3999 while missing 2000–2999. The cumulative ACK may still only acknowledge up to byte 1999, whereas SACK additionally reports that block 3000–3999 has arrived. The sender can focus retransmission on the missing range.

SACK improves recovery efficiency when multiple segments are lost or data arrives non-contiguously. SACK does not replace cumulative ACKs and does not mean the receiver has received every byte before the highest SACK block.

### 3.4. Timestamp

TCP Timestamp has Kind `8`, Length `10`, consisting of two 32-bit fields:

- **TSval:** timestamp value inserted into the segment by the sender.
- **TSecr:** timestamp echoed back from a previously received segment.

Timestamps serve two important purposes:

1. Supporting RTT measurement by comparing sent and echoed timestamps.
2. Supporting PAWS (Protection Against Wrapped Sequences), helping identify old segments when sequence numbers can wrap around in high-speed or long-lived connections.

Timestamps are typically exchanged in SYN and can appear in subsequent segments once both endpoints use the feature. Timestamp values are not necessarily wall-clock time or Unix time; they are typically based on a monotonically increasing counter in the TCP stack.

### 3.5. Other Options

| Option | Kind | General purpose |
|---|---:|---|
| End of Option List | 0 | Marks the end of the option list. |
| No-Operation | 1 | Aligns the next option or creates padding space. |
| MSS | 2 | Advertises maximum TCP data size accepted in one segment. |
| Window Scale | 3 | Expands receive window representation. |
| SACK Permitted | 4 | Negotiates capability to use SACK. |
| SACK | 5 | Reports selectively received data blocks. |
| Timestamp | 8 | Carries TSval/TSecr to support RTT and PAWS. |
| TCP Fast Open | 34 | Supports early data during connection opening when implemented and enabled. |

TCP Fast Open is an optional feature with cookie, deployment, and security considerations. Not every operating system or service enables it. The table only lists general purposes; when decoding packets, use the exact Kind, Length, and Value format defined by each option's specification.

## 4. Options and the TCP Connection Establishment Process

### 4.1. SYN Carries Capabilities

During the three-way handshake, SYN and SYN-ACK normally carry options used to agree on connection capabilities. A SYN may advertise MSS, Window Scale, SACK Permitted, and Timestamp.

Not every option is an identical two-way negotiation. For example, each endpoint advertises the MSS it can receive; Window Scale advertises the receive window scaling factor for that endpoint's direction; SACK Permitted indicates support; Timestamp is enabled when both endpoints exchange and use that option.

If an option does not appear in SYN/SYN-ACK, the application should not assume that feature is active for the connection. An intermediate device may filter or alter options, so packet captures at both ends can show different sets of options.

### 4.2. Options After the Handshake

Once the connection is established, some options continue to appear:

- Timestamps can be carried in segments to measure RTT and support PAWS.
- SACK can appear in ACKs when SACK was negotiated and the receiver needs to report received blocks.
- MSS and Window Scale are exchanged in SYN; they are not repeated as normal control options on every segment.
- NOP and EOL serve structural alignment and option list termination.

Options do not alter TCP's nature as a connection-oriented byte-stream protocol. They supply additional information so TCP can use the network more efficiently and reliably.

## 5. Padding and Alignment

### 5.1. NOP Used for Alignment

NOP is a one-byte option. It is often placed between options to position the next option at a desired offset or to bring the total options length to a multiple of 4 bytes.

For example, an Options region might contain a 4-byte MSS, 2-byte SACK Permitted, 1-byte NOP, 3-byte Window Scale, and 10-byte Timestamp. The total is 20 bytes, already divisible by 4, so no extra padding is needed.

NOP is a TCP option with Kind 1, but it carries no Value and has no Length field. Do not confuse NOP with an application data byte.

### 5.2. EOL Terminates the Option List

EOL has Kind 0 and is 1 byte long. When a parser encounters EOL, the option list ends; any remaining bytes in the Options region are padding, typically set to 0. EOL is not an "empty option" that can be placed arbitrarily between two options and then followed by more parsed options.

For example, if options total 19 bytes, adding one EOL byte brings the extension region to 20 bytes. If there are 18 bytes of options, EOL plus one padding byte can be added to reach 20 bytes. The exact arrangement depends on the option list and termination position; Data Offset must still represent the total header as a multiple of 4 bytes.

### 5.3. Example of an Encoded Option Region

The following byte sequence illustrates a set of options with a total length of 20 bytes:

```text
02 04 05 B4   04 02   01   03 03 07   08 0A 00 00 03 E8 00 00 00 00
|--------|   |----|   |   |--------|   |--------------------------|
    MSS       SACK    NOP  Window Scale          Timestamp
             Permitted
```

Decoding:

| Bytes | Meaning |
|---|---|
| `02 04 05 B4` | MSS, Kind 2, Length 4, value 1460. |
| `04 02` | SACK Permitted, Kind 4, Length 2. |
| `01` | NOP, one alignment byte. |
| `03 03 07` | Window Scale, Kind 3, Length 3, shift count 7. |
| `08 0A 00 00 03 E8 00 00 00 00` | Timestamp, Kind 8, Length 10, TSval 1000 and TSecr 0. |

The total length of the Options region is 20 bytes. The TCP header has 20 fixed bytes plus 20 Options bytes, totaling 40 bytes. Data Offset is therefore `40 / 4 = 10`. This example illustrates counting; the actual option order may vary by TCP stack.

## 6. Impact of Options on Packet Size and Performance

### 6.1. Longer Headers Leave Smaller Payloads per Packet

MTU limits the total size of an IP packet. When a TCP header contains Options, the space left for TCP data decreases accordingly if MTU remains unchanged.

Example with IPv4 MTU 1500:

- Basic IPv4 header: 20 bytes.
- Basic TCP header: 20 bytes.
- TCP Options: 12 bytes.
- Maximum TCP data by simple subtraction: `1500 - 20 - 20 - 12 = 1448 bytes`.

In practice, the TCP stack must account for negotiated MSS, PMTU, and the headers present in each segment. MSS is typically calculated from basic IP/TCP headers, while options appearing in a segment reduce remaining space in the packet so the total size does not exceed MTU.

Timestamps typically add 12 bytes to the TCP header in common layouts that include NOPs for alignment. Therefore, do not assume a segment always carries exactly MSS bytes of data just because MSS was advertised.

### 6.2. The 40-Byte Limit and Feature Selection

SYN has at most 40 bytes for Options and Padding. When multiple features are enabled simultaneously, they must share this space. A variable-length option such as SACK may need more bytes when reporting multiple blocks; if room runs out, the number of blocks may be capped.

Choosing options is a balance between TCP capabilities and overhead. Options such as Window Scale, SACK, and Timestamp generally bring substantial benefits to modern connections, yet each option consumes header space and requires proper support at both ends.

### 6.3. Impact of Middleboxes

Firewalls, NATs, load balancers, or packet inspection devices can parse TCP Options. Some older devices may mishandle unfamiliar options, strip options, rewrite MSS, or drop necessary fields. When that happens, the two endpoints may not see the same set of options.

If a feature does not work as expected, inspect captures near both the client and server to pinpoint where the option was lost. Do not conclude that a TCP stack lacks support based on a single capture alone.

## 7. Analyzing Options and Padding with Tools

### 7.1. Wireshark

In Wireshark, select a TCP packet and expand the **Transmission Control Protocol** section. Expand **Options** to inspect option names, Kind, Length, and decoded Values.

Useful fields during analysis:

- Header Length: total TCP header length, including Options and Padding.
- Maximum Segment Size: MSS advertised in SYN.
- Window Scale: advertised shift factor.
- SACK Permitted and SACK blocks: capability and selective acknowledgment blocks.
- Timestamps: TSval and TSecr.
- Malformed or invalid option: signs of invalid option structure according to the parser.

Some useful display filters:

```text
tcp.hdr_len > 20
tcp.options.mss_val
tcp.options.wscale.shift
tcp.options.sack_perm
tcp.options.timestamp.tsval
```

Filter field names may vary across Wireshark versions. You can use the filter search bar and autocomplete to confirm available fields.

### 7.2. tcpdump

On Linux, `tcpdump` in verbose mode can display several TCP options in SYN and related packets:

```bash
sudo tcpdump -ni eth0 -vvv 'tcp port 443'
```

Output can typically show MSS, SACK permitted, timestamps, and window scale when those options appear. For deeper analysis, save the capture to a file and open it in Wireshark:

```bash
sudo tcpdump -ni eth0 -s 0 -w tcp-options.pcap 'tcp port 443'
```

Captures should only be performed on systems and traffic you are authorized to inspect. Files may contain IP addresses, connection metadata, and unencrypted application data.

### 7.3. Diagnostic Checklist

When you need to verify whether a TCP connection uses expected options:

1. Start capturing before the connection is established so you do not miss SYN and SYN-ACK.
2. Check Data Offset to determine total header length.
3. Read each option by Kind and Length; identify EOL/NOP and padding.
4. Compare MSS, Window Scale, SACK Permitted, and Timestamp between both directions.
5. Check whether options remain intact after traversing firewalls, NATs, or load balancers.
6. Correlate with observed behavior: small windows, retransmissions, RTT, or low throughput.
7. Cross-check packet captures with OS configuration and socket statistics.

A header longer than 20 bytes signals an extension region, but is not enough to conclude which options are active. You must decode the Options region content.

## 8. Common Errors and Misconceptions

| Misconception or symptom | Explanation |
|---|---|
| Data Offset of 5 means there are 5 options | False. Data Offset counts 32-bit words of the entire TCP header; a value of 5 means 20 bytes and no Options region. |
| MSS is the size of the entire IP packet | MSS counts TCP data only, excluding the IP header and TCP header. |
| Padding is application data | Padding resides inside the TCP header, is used for alignment, and is included in the checksum. |
| NOP and EOL are the same | NOP is a one-byte option that does not end the list; EOL marks the end of the option list. |
| Every TCP packet carries MSS, SACK, Window Scale, and Timestamp | No. Presence depends on packet type, SYN negotiation, and support at both endpoints. |
| SACK confirms all data before the highest block | SACK only reports received blocks; cumulative ACK still represents the next expected in-order byte. |
| If a header has Options, advertised MSS changes automatically | MSS is advertised in SYN; the sender still accounts for actual headers and PMTU when building each segment. |
| Wireshark not showing an option means the TCP stack lacks support | The option may not have been negotiated, may have been stripped by an intermediate device, or the capture may have started after the handshake. |

## 9. Self-Check

**Scenario 1:** A packet has Data Offset equal to 8. What is the total TCP header length in bytes? How many bytes do Options and Padding occupy?

**Hint:** The header is `8 × 4 = 32 bytes` long. The fixed part is 20 bytes, so Options plus Padding is 12 bytes long.

**Scenario 2:** A SYN advertises MSS 1460, SACK Permitted, and Window Scale. What does that indicate?

**Hint:** The peer advertises its ability to receive segments with an MSS of 1460 bytes, supports SACK, and proposes a Window Scale factor. Options must be read per direction and applied according to corresponding negotiation rules.

**Scenario 3:** A TCP header has 19 bytes of options. Why must Data Offset still represent a header length divisible by 4?

**Hint:** TCP must add Padding so the total header (20 fixed bytes plus Options and Padding) is a multiple of 4. EOL can be used to terminate the list along with padding bytes per the specified format.

**Scenario 4:** Wireshark shows the client's SYN carries Timestamp and SACK Permitted, but SYN-ACK lacks those options. What should you conclude?

**Hint:** You cannot conclude from a single packet alone. Inspect captures on both sides, TCP stack settings, and intermediate devices. An option that is not accepted or echoed back may not be used as the application expects.

## Conclusion

TCP Options extend the fixed header to exchange capabilities such as MSS, Window Scale, SACK, and Timestamp. Data Offset expresses total header length in 4-byte units, while Padding ensures the header stays properly aligned. NOP assists with option alignment; EOL marks the end of the list. The Options region is capped at 40 bytes, so features must share this finite space. When troubleshooting, read Data Offset, Kind, Length, Value, and compare SYN/SYN-ACK on both sides to see which options TCP negotiated and used.