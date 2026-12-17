# Relative Sequence Numbers in Packet Capture Tools

When you open a TCP capture in Wireshark, you typically see the columns `No.`, `Seq`, and `Ack`. These three numbers describe three different things: the order in which packets were recorded in the capture, the byte position in the TCP stream in the sending direction, and the next byte the receiving side expects. If you confuse them with one another, you can misread retransmissions, repeated ACKs, or out-of-order data.

To make tracking easier, analysis tools commonly display **relative sequence numbers**. Instead of displaying the large 32-bit sequence number chosen when establishing the connection, the tool subtracts an initial baseline for each transmission direction. As a result, SYN typically has `Seq=0`, the first data typically starts at `Seq=1`, and the ACK intuitively expresses the next expected byte.

## 1. Distinguishing Three Commonly Seen Numbers

| Value | What does it count? | What does it mean during analysis? |
| --- | --- | --- |
| Frame number / Packet No. | Order in which packets were recorded by the tool into the capture file | Identifies a packet record in the capture; not a TCP byte position |
| TCP sequence number (`Seq`) | Byte position in the TCP stream of the sending direction | Determines where data starts and detects missing, duplicate, or retransmitted bytes |
| TCP acknowledgment number (`Ack`) | Next sequence number the ACK sender expects from the opposite direction | Acknowledges contiguous bytes received from the peer |

For example, packet number `25` in Wireshark can have `Seq=1` and `Ack=501`. There is no contradiction: `25` is the record sequence number in the capture; `Seq=1` is the relative byte position of the direction the packet is sending; `Ack=501` is the next expected relative byte position in the opposite direction.

Frame numbers generally increment in the order packets are recorded. If you apply a display filter to hide certain packets, the original frame numbers remain unchanged and are not renumbered to match the displayed list. In addition, a capture can miss packets on the wire due to the capture point, host load, or buffer limits; the frame number only counts packets that were recorded.

## 2. TCP Sequence Numbers Number Bytes, Not Packets

TCP provides a continuous byte stream for each transmission direction. The sequence number identifies a position in that stream. A TCP segment with an `N`-byte payload occupies `N` sequence number positions.

Two control flags also occupy sequence space:

- `SYN` consumes one sequence number position to synchronize the connection.
- `FIN` consumes one sequence number position to mark the end of the sending direction.
- `ACK` by itself does not consume a sequence number.
- A segment carrying only ACK with no payload, SYN, or FIN typically does not increment the sequence number.

For example, after sending SYN with absolute sequence number `3000000000`, the first data byte in that direction starts at `3000000001`. If a segment contains 120 bytes of data starting from that position, the next byte has sequence number `3000000121`.

TCP sequence numbers are 32-bit integers and wrap around modulo `2^32`. Therefore, when a stream is long enough, the absolute value can wrap from the end of the number space back to the beginning. Analysis tools understand sequence space per TCP rules; readers should not compare raw values using ordinary integer comparison when crossing the wraparound point.

## 3. How Are Relative Sequence Numbers Calculated?

When the handshake is captured from the beginning, the tool can use each endpoint's Initial Sequence Number (ISN) as a baseline. Conceptually:

\[
\text{Relative Seq} = (\text{Absolute Seq} - \text{ISN of sending direction}) \bmod 2^{32}
\]

Each direction has its own ISN. Therefore, both client and server can start with `Seq=0` in relative display, even though their absolute ISNs are completely different.

ACK always acknowledges data in the **opposite direction**. Hence, in relative display, the ACK value is normalized against the ISN of the peer the packet is acknowledging, not against the ISN of the ACK sender itself.

For example:

- The client has absolute ISN `3000000000`.
- The server has absolute ISN `1700000000`.
- The client's SYN is displayed relatively as `Seq=0`.
- The server's SYN is displayed relatively as `Seq=0`, while ACK `1` acknowledges the client's SYN.

Point to remember: `Seq` uses the baseline of the current sending direction; `Ack` uses the baseline of the direction received from the peer.

## 4. Example Reading Handshake and Data Using Relative Numbers

Suppose the client and server have the ISNs above. The client sends 120 bytes after the handshake. The following table places absolute and relative numbers side by side to show how normalization works:

| Frame | Direction | Flags | Absolute Seq | Absolute Ack | Relative Seq | Relative Ack |
| ---: | --- | --- | ---: | ---: | ---: | ---: |
| 1 | Client → Server | SYN | 3000000000 | — | 0 | — |
| 2 | Server → Client | SYN, ACK | 1700000000 | 3000000001 | 0 | 1 |
| 3 | Client → Server | ACK | 3000000001 | 1700000001 | 1 | 1 |
| 4 | Client → Server | PSH, ACK, 120 bytes | 3000000001 | 1700000001 | 1 | 1 |
| 5 | Server → Client | ACK | 1700000001 | 3000000121 | 1 | 121 |

Interpretation:

1. Frame 1 begins the connection. SYN uses absolute sequence number `3000000000`; the tool displays `Seq=0` because it is the starting baseline of the client direction.
2. Frame 2 is SYN-ACK. The server has its own ISN, so `Seq=0`. Absolute ACK `3000000001` corresponds to relative ACK `1`, acknowledging the client's SYN.
3. Frame 3 completes the handshake. The client begins its data sequence space at `1`, while ACK `1` acknowledges the server's SYN.
4. Frame 4 carries 120 bytes, starting at `Seq=1`. The next byte after the payload is `121`.
5. Frame 5 acknowledges `Ack=121`, meaning the server has contiguously received data from the client up through relative byte `120`.

```mermaid
sequenceDiagram
    participant C as Client (ISN 3000000000)
    participant S as Server (ISN 1700000000)
    C->>S: SYN Seq=0
    S->>C: SYN-ACK Seq=0 Ack=1
    C->>S: ACK Seq=1 Ack=1
    C->>S: DATA Seq=1 Len=120
    S->>C: ACK Seq=1 Ack=121
```

The `Frame` number in the table is the packet order in the capture. Relative `Seq` and `Ack` numbers describe byte positions in the two TCP directions. They are not three ways of writing the same counter.

## 5. How Wireshark Displays Relative and Raw Numbers

Wireshark typically enables relative sequence numbers by default. When opening a packet, in the TCP section of Packet Details you can see `Sequence Number` and `Acknowledgment Number` displayed relatively. The raw fields retain the 32-bit header values.

Useful fields in display filters or when configuring columns:

| Field | Content |
| --- | --- |
| `frame.number` | Frame sequence number in the capture |
| `tcp.stream` | TCP stream index assigned by Wireshark in the capture |
| `tcp.seq` | Sequence number in relative display |
| `tcp.seq_raw` | Raw sequence number in the TCP header |
| `tcp.ack` | Acknowledgment number in relative display |
| `tcp.ack_raw` | Raw acknowledgment number in the TCP header |
| `tcp.len` | TCP payload length in the segment |

You can toggle the display in **Edit → Preferences → Protocols → TCP → Relative sequence numbers**. When this option is disabled, Wireshark displays raw sequence and acknowledgment numbers. Menu names may vary slightly by operating system or version.

Sample display filters:

```text
# Find a specific TCP stream
tcp.stream eq 0

# Find segments with relative sequence number equal to 1
tcp.seq == 1

# Find relative ACK equal to 121
tcp.ack == 121

# View packets with TCP payload
tcp.len > 0

# Find retransmissions identified by Wireshark
tcp.analysis.retransmission
```

`tcp.stream eq 0` is only an example; the stream number depends on the capture. When cross-referencing against logs or captures from another device, specify whether you are using relative or raw values to avoid comparing two different frames of reference.

## 6. Relative Sequence Numbers Help Read Retransmissions and Repeated ACKs

Suppose the client sends a segment with `Seq=121`, `Len=200`. If the server receives the data contiguously, the next ACK can be `321`. If the segment is lost, the server cannot acknowledge past the missing byte range yet.

For example, the server has received bytes through `120`, but the segment starting at `121` is lost. When later bytes arrive, the server can continue sending duplicate ACKs with `Ack=121`, reporting that the next byte still missing is `121`. If the client resends the segment starting at `121`, the server can resume advancing the ACK to the new position once the data is received contiguously.

| Observation | Common Meaning |
| --- | --- |
| Same `Seq` and same length reappear | May be a retransmission or duplicate packet capture; check timestamps and ACKs |
| Repeated ACK with the same value | Receiver is still waiting for the byte starting at that value; there may be data loss or out-of-order segments |
| ACK increases | Receiver has received an additional contiguous range of bytes |
| `Seq` increases by `tcp.len` | Sender is advancing toward the next byte position in the stream |
| `Seq` does not increase on ACK-only segments | Normal if the segment carries no payload, SYN, or FIN |

Relative numbering lets us quickly spot small byte intervals like `121–320` instead of very large raw numbers. However, the tool merely re-presents the sequence space; it does not on its own prove packet loss. There could be out-of-order packets, dropped packets in the capture, or an actual retransmission. You must examine both directions and the accompanying TCP analyses.

## 7. When a Capture Starts Mid-Session

A packet capture does not always start from SYN. A capture may be started after the connection is already `ESTABLISHED`, capture only part of the path, or drop the initial packets.

When the handshake is not observed, the tool may not have the initial ISN to use as a baseline. Relative display may be inferred from the first packet seen in the stream or may no longer be easy to correlate with a capture taken from the start. Therefore:

- Do not conclude that `Seq=1` means the connection just started if the capture has no SYN.
- Check whether SYN/SYN-ACK are present in the capture.
- Use `tcp.seq_raw` and `tcp.ack_raw` when correlating with logs, devices, or another capture.
- Document the capture start point and scope when sharing analyses.

If two captures are created at two different points, frame numbers will almost certainly differ because each file has its own recording order. Relative numbers may also differ if each capture has a different starting baseline or observed packets. Raw values are generally more useful for matching the exact same segment, combined with addresses, ports, flags, payload, and timestamps.

## 8. Sequence Number Wraparound and Limitations of Relative Display

TCP uses a 32-bit sequence number space. When the byte stream passes the end of the number space, the raw sequence number wraps back to the start. Relative display makes the beginning of the stream easier to read, but it does not eliminate wraparound rules.

When analyzing long or high-throughput streams:

- Do not use ordinary integer comparison between two sequence numbers if the distance can cross the wraparound point.
- Use Wireshark's TCP analysis and check segment length, ACKs, timestamps, and stream state.
- When exporting metrics to custom scripts, preserve modulo `2^32` arithmetic rules and distinguish raw from relative.

Relative numbering is a convenient presentation aid; it does not alter TCP header contents and does not replace sequence space knowledge.

## 9. tcpdump and Relative/Absolute Number Options

`tcpdump` can also display TCP sequence numbers in two ways. By default, it usually uses relative numbers for readability. The `-S` option requests displaying absolute (raw) numbers instead of relative numbers.

```bash
# Display TCP sequence numbers in default relative form
sudo tcpdump -nn -i any 'tcp port 443'

# Display absolute TCP sequence numbers
sudo tcpdump -nn -S -i any 'tcp port 443'
```

When comparing tcpdump output with Wireshark, verify whether both are displaying relative or raw values. The same segment may show `seq 1:121` in relative mode and a large number range in absolute mode. This is a difference in display format, not a change in the packet.

## 10. Workflow for Reading a TCP Stream in a Packet Capture

When analyzing a TCP stream, you can follow this sequence:

1. **Select the right stream.** Filter by `tcp.stream`, IP pair, and ports so packets from other connections are not mixed in.
2. **Check frame numbers.** Use `frame.number` to locate the packet's position in the capture file and recording order.
3. **Identify the reference frame.** Check whether Wireshark has relative sequence numbers enabled or is displaying raw values.
4. **Read SYN.** If the handshake is present, note the ISN of each direction and determine the relative baseline.
5. **Read Seq and Len.** Sequence numbers belong to the sending direction; `tcp.len` tells how many payload bytes the segment carries.
6. **Read ACK.** ACK acknowledges the opposite direction and indicates the next byte expected.
7. **Look for signs of missing or duplicate data.** Check duplicate ACKs, retransmissions, out-of-order segments, and SACK.
8. **Cross-check raw when needed.** Use `tcp.seq_raw`/`tcp.ack_raw` or `tcpdump -S` to correlate with other captures, logs, and devices.

## 11. Key Takeaways

- Frame number is the order packets were recorded in the capture; TCP sequence number is the byte position in one direction of the stream.
- TCP sequence numbers number bytes, not packets or `send()` calls.
- SYN and FIN each consume one sequence number position; ACK does not consume a sequence number.
- Relative sequence numbers are normalized against each direction's own baseline; ACK is normalized against the direction it acknowledges.
- Wireshark typically enables relative sequence numbers; `tcp.seq_raw` and `tcp.ack_raw` hold the raw header values.
- `tcpdump` defaults to relative display; `-S` displays absolute sequence numbers.
- If a capture lacks the handshake, the relative baseline may not represent the session start; cross-check raw numbers and capture scope.
- When analyzing retransmissions, duplicate ACKs, or out-of-order segments, read Seq, Ack, payload length, transmission direction, and timing together.
