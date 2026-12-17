# Deduplicating Data and Handling Overlapping Segments

TCP transmits data as an ordered byte stream. In transit, a segment may be retransmitted, arrive out of order, or partially overlap with data the receiver has already seen. TCP must use sequence numbers to determine which bytes are new, which have already been received, and which are still missing. Consequently, the application receives a contiguous byte stream without having to handle individual segment copies itself.

Deduplicating data does not mean every duplicate segment is an error. A segment retransmitted after an ACK is lost can arrive even though the original also arrived. Overlapping segments can also occur when a retransmission has different segment boundaries than the earlier transmission. TCP identifies data by byte position in sequence space, not by whether two segments share the same boundaries.

After this lesson, you will be able to:

- Calculate the byte sequence number range carried by a TCP segment.
- Distinguish completely duplicate segments, partially overlapping segments, and out-of-order segments.
- Explain how TCP discards duplicate bytes and reassembles data into a contiguous stream.
- Read cumulative ACKs and SACK to identify missing data regions.
- Recognize why differing overlapping data can be a sign of an anomaly or cause analysis discrepancies between network devices.
- Use Wireshark and tcpdump to investigate retransmissions, duplicate ACKs, out-of-order delivery, and overlaps.

## 1. TCP Numbers Bytes, Not Segments

Each direction of a TCP connection has its own 32-bit sequence number space. The sequence number in a data-bearing segment indicates the position of the first data byte in the payload. If the payload is N bytes long, the segment occupies the sequence number range from `SEQ` to `SEQ + N - 1`.

For example, a segment with `SEQ = 1000` and a 500-byte payload carries bytes from 1000 to 1499. The next byte is 1500.

```text
Sequence space:
1000                                      1499 1500
 |------------------------------------------|   |
       500-byte payload                          next byte
```

SYN and FIN each consume one position in sequence space, even though they are not payload bytes. Therefore, when calculating the data position after SYN, you must add one; similarly, FIN increments the next sequence number by one unit.

TCP does not require every segment to have a fixed size. One transmission might use a 1000-byte segment, while a retransmission might split into smaller segments. What matters is that the bytes still carry their proper positions in sequence space.

## 2. Cumulative ACK Indicates the Next Expected Byte

Standard TCP ACK is cumulative acknowledgment. If an ACK carries the value `N`, the receiver is waiting for the byte with sequence number `N` next. This means all bytes prior to `N` in the stream have been contiguously received.

Suppose the receiver already has bytes 1000 to 1499. It sends `ACK = 1500`. If the next segment carrying bytes 1500 to 1999 is lost, the receiver continues ACKing 1500 when receiving later bytes without yet having the missing piece.

```text
Byte range:  1000-1499 | 1500-1999 | 2000-2499
Status:      received  | missing   | arrived early
ACK:         1500 (still waiting for first byte of missing interval)
```

TCP does not deliver data behind a gap to the application as a contiguous stream. It can store early-arriving bytes in an out-of-order receive queue. When the missing piece arrives, TCP merges the contiguous byte ranges and passes the seamless data up to the application.

## 3. Discarding Completely Duplicate Segments

A completely duplicate segment occurs when the receiver already has all bytes in a sequence number interval and then receives another copy of that exact interval. This commonly happens when an ACK is lost or delayed: the sender assumes the data was not acknowledged and retransmits, while the original actually arrived.

For example:

1. The sender transmits payload `SEQ=1000`, 500 bytes long.
2. The receiver receives bytes 1000–1499 intact and sends `ACK=1500`.
3. The ACK is lost on the return path.
4. The sender's retransmission timer expires and it resends the payload for the same byte range 1000–1499.
5. The receiver recognizes the entire interval has already been received, discards the duplicate, and continues acknowledging current progress.

TCP does not deliver the same bytes twice to the application just because a segment was retransmitted. The application reads the byte stream and sees each byte once in order. The retransmission may still appear in the capture, but that does not mean application data was duplicated.

```mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S->>R: SEQ 1000, 500 bytes
    R->>S: ACK 1500 (lost)
    Note over S: Retransmission timeout expires
    S->>R: Retransmit SEQ 1000, 500 bytes
    Note over R: Recognizes bytes 1000-1499 already present; discards duplicate
    R->>S: ACK 1500
```

Duplicate elimination is based on sequence numbers and the connection's receive state. TCP does not need to compare content to decide whether two bytes at the same position came from the same send; by protocol, the sender must keep byte contents stable for the same sequence range within a stream.

## 4. Partially Overlapping Segments

An overlapping segment occurs when a new segment contains some bytes the receiver already has and some new bytes. This commonly happens when a retransmission has different segment boundaries than the first transmission, or when part of the data was already received out of order.

For example, the receiver already has bytes 1000–1499. It then receives a new segment with `SEQ=1400`, payload 400 bytes, corresponding to bytes 1400–1799:

```text
Already present: 1000 ---------------- 1499
New segment:                      1400 ---------------- 1799
                                 |<-- dup -->|<-- new -->|
```

The 1400–1499 portion is duplicate data; the 1500–1799 portion is new data. TCP discards the duplicate portion and retains the new portion in its proper position. If the 1500–1799 byte range connects contiguously to already-received data, the cumulative ACK can advance to 1800.

Another example is out-of-order data:

| Arriving Segment | Bytes Carried | Receiver State |
|---|---|---|
| A | 1000–1499 | Received contiguously; ACK 1500 |
| C | 2000–2499 | Buffered out of order; still waiting for 1500 |
| B | 1500–1999 | Fills gap; merges B and C; ACK can advance to 2500 |

Segment arrival order is not necessarily the order the application sees. TCP uses sequence numbers to reassemble data into an ordered stream before delivering it to the application.

## 5. Overlapping Segments With Different Payloads

In a valid TCP connection, the sender must keep the content of a byte position stable. If the same sequence range is resent, the corresponding payload must be consistent. Therefore, two segments with overlapping sequence number ranges containing different bytes is an abnormal situation.

Possible causes include:

- Captures merged improperly from multiple points or multiple connections.
- An intermediate device modifying or injecting data.
- A bug in the TCP stack, offloading, or packet inspection software.
- Traffic intentionally crafted to exploit differences in how endpoints handle overlap.

The TCP checksum helps detect many random transmission errors, but it is not a cryptographic authentication mechanism. A deliberately crafted packet can still carry a valid checksum. When overlapping payloads differ, do not assume all operating systems will choose the same version. Handling behavior can depend on the stack, the state of already-received data, and the overlap position.

Differences in how endpoints and monitoring devices reassemble bytes can create **evasion**: an IDS/IPS system analyzes a stream different from the stream the destination host actually receives. Thus, monitoring tools must reassemble TCP consistently with the behavior of the protected endpoint while also logging anomalous overlaps.

When you see an overlap with differing data:

1. Verify the segments belong to the same TCP stream and the same direction.
2. Check sequence range, payload length, and checksum.
3. Compare captures near the source, near the destination, and after intermediate devices if available.
4. Check retransmissions, TCP offloading, and Wireshark expert warnings.
5. Cross-check the data the destination application actually received against the capture record.

## 6. Duplicate ACK and SACK Help Identify Missing Intervals

When the receiver gets a segment sitting after a missing byte interval, the cumulative ACK normally does not advance. It may resend an ACK for the first byte still awaited. Repeated ACKs with the same ACK number are commonly called duplicate ACKs.

For example, the receiver has bytes through 1499 and is waiting for 1500. It receives segments 2000–2499, 2500–2999, and 3000–3499 but does not yet have 1500–1999. The receiver may continue sending `ACK=1500`. Duplicate ACKs inform the sender that later data arrived while a preceding gap remains.

In traditional TCP, a number of consecutive duplicate ACKs typically triggers fast retransmit. The classic rule is that after three duplicate ACKs, the sender retransmits the segment presumed lost without waiting for the retransmission timeout. Modern algorithms may additionally use SACK, RACK, or timing information to detect loss; do not treat three duplicate ACKs as the sole rule across every stack.

### 6.1. Selective Acknowledgment

SACK is a TCP option allowing the receiver to report additional blocks of received data beyond the contiguous portion covered by the cumulative ACK. Both sides negotiate SACK Permitted in SYN. Afterward, ACKs can contain SACK blocks describing sequence number ranges that have arrived.

For example, if the receiver has bytes 1000–1499 and 2000–2999 while missing 1500–1999, the cumulative ACK stays 1500. SACK can report that block 2000–2999 is present. The sender thus knows which ranges need retransmitting, avoiding resending segments that already arrived.

```text
ACK = 1500
SACK block = [2000, 3000)

Contiguously received: 1000-1499
Received out of order: 2000-2999
Still missing: 1500-1999
```

SACK handles multiple segment losses more efficiently than cumulative ACK alone. It does not change TCP's nature as an ordered byte stream; data is still only delivered contiguously to the application once the necessary gaps have been filled.

## 7. Sequence Number Wrap-Around

TCP sequence numbers are 32 bits wide and wrap back to 0 after the maximum value. Comparing sequence numbers must use modulo 2^32 arithmetic, not ordinary unsigned integer comparison across the entire domain.

For example, if a segment starts near `0xFFFFFFFF` and the payload crosses the boundary, subsequent bytes can have smaller sequence numbers due to wrap-around. That does not mean data went backward or is an old segment. TCP relies on the receive window and sequence number comparison rules to determine relative position.

In practice, TCP windows are bounded so sequence number comparison within a connection remains unambiguous. When analyzing captures, Wireshark may display relative sequence numbers for readability; keep this display option in mind when comparing against absolute numbers from logs or other tools.

## 8. Duplicate Data in TCP vs. Application Messages

TCP eliminates duplicate bytes within the transport stream, but it does not guarantee a business operation is executed only once. These are two distinct problems.

For example, a client sends an order creation request. The server receives all bytes, processes the request, and sends a response, but the response is lost before reaching the client. The client times out and opens a new connection to resend the request. The TCP stack of the new connection has no knowledge that this is a business duplicate; the server may process it a second time if the application lacks anti-duplication mechanisms.

Therefore:

- Retransmissions within the same TCP connection do not cause the application to receive the same bytes twice.
- Resending a request over a new connection is a new data transmission, even if the content is identical.
- Applications need a request ID or idempotency key if an operation may be retried and must not execute repeatedly.

Do not confuse duplicate segments in a capture with duplicate transactions in a business system.

## 9. Analyzing Retransmissions and Overlaps in Wireshark

Open the capture and identify the exact TCP stream before evaluating. Useful display filters:

```text
tcp.stream == 0
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
tcp.analysis.lost_segment
tcp.segment.overlap
```

Field names related to overlap and certain expert classifications may vary by Wireshark version. You can select alerts directly in Expert Information or open TCP Details to inspect sequence numbers, payload lengths, and reassembled segments.

When inspecting a suspicious segment:

1. Record source/destination, ports, `SEQ`, `ACK`, flags, and payload length.
2. Compute the byte range covered by the payload: `[SEQ, SEQ + payload_length)`; handle SYN/FIN separately because each flag consumes one sequence number.
3. Locate earlier segments with intersecting sequence ranges.
4. Compare payload bytes in the intersecting region.
5. Determine whether it is an identical retransmission, a partial overlap with new data, or an overlap containing differing bytes.
6. Check subsequent ACKs/SACKs to understand how far the receiver has progressed.

Wireshark applies retransmission or out-of-order labels based on the available capture. If the capture started mid-session, missed packets, or was affected by offloading, analysis labels may not fully reflect actual events. Check both directions and the capture point.

## 10. Capturing Packets with tcpdump

On Linux, save all segments of a connection for later analysis:

```bash
# Capture TCP traffic to an example server on port 443
sudo tcpdump -nn -i any 'host 198.51.100.10 and tcp port 443' -s 0 -w tcp-overlap.pcap

# Quickly view sequence, ACK, flags, and segment lengths
sudo tcpdump -nn -S -vvv 'host 198.51.100.10 and tcp port 443'
```

The `-S` option requests displaying absolute sequence numbers instead of relative numbers. Use the pcap file in Wireshark to examine payload bytes and overlaps in greater detail. Only capture traffic you are authorized to monitor; captures may contain sensitive application data.

## 11. Example Reading a Segment Sequence

Suppose a capture shows:

| Observation Order | SEQ | Payload length | Byte range | Notes |
|---|---:|---:|---|---|
| 1 | 1000 | 500 | 1000–1499 | First segment |
| 2 | 2000 | 500 | 2000–2499 | Arrives before 1500–1999 |
| 3 | 1000 | 500 | 1000–1499 | Completely duplicate retransmission |
| 4 | 1400 | 400 | 1400–1799 | Partial overlap with first chunk |
| 5 | 1500 | 500 | 1500–1999 | Fills remaining gap |

Interpretation:

- After segment 1, cumulative ACK can be 1500.
- Segment 2 is out of order because bytes 1500–1999 are still missing; the receiver holds this data in its buffer.
- Segment 3 is a duplicate of data already present; the receiver discards the duplicate portion.
- Segment 4 repeats bytes 1400–1499 while adding bytes 1500–1799. The new portion helps fill part of the gap.
- Segment 5 fills the rest of the gap. Once ranges are contiguous, the receiver can merge the data and the ACK advances to 2500.

If segment 4 contains bytes different from segment 1 in the 1400–1499 region, that is an inconsistent overlap requiring investigation. You should not infer with certainty which bytes the application received solely from a retransmission label; examine how the endpoint handles it and captures on the receiving side.

## 12. Incident Isolation Workflow

When seeing retransmissions, duplicate ACKs, or overlaps in a capture:

1. **Identify the TCP stream and transmission direction:** do not mix connections sharing the same ports with different four-tuples.
2. **Calculate sequence ranges:** use `SEQ` and payload length to see which bytes each segment covers.
3. **Classify:** completely duplicate retransmission, partial overlap, out-of-order data, or overlap with differing bytes.
4. **Read ACK and SACK:** find the next expected byte and ranges received out of order.
5. **Find the cause of retransmission:** check timeouts, duplicate ACKs, packet loss, reordering, and capture drops.
6. **Compare both ends:** captures near the sender and receiver help pinpoint where segments were lost, duplicated, or altered.
7. **Cross-check the application:** verify the received byte stream, framing, and request IDs; do not treat retransmission as proof a business request ran twice.

| Symptom | Possibility | Investigation Direction |
|---|---|---|
| Same SEQ and same payload appear multiple times | Retransmission due to lost/delayed ACK or lost data | Check ACKs, RTT, timers, and captures on both sides |
| New segment arrives ahead of a lower sequence range | Reordering or earlier packet loss | Check duplicate ACKs, SACK, and chronological order |
| Overlapping segment with identical intersecting bytes | Retransmission or re-segmentation | Confirm received byte range and subsequent ACK |
| Overlapping segment with differing bytes | Anomaly, injection/modification, or reassembly mismatch | Compare endpoints, intermediate devices, and application data |
| Continuous duplicate ACKs without clear retransmission | Capture missing segments or different retransmission algorithm | Check SACK, RACK, sender-side capture, and stack state |

## 13. Common Misconceptions

- **"One TCP segment corresponds to one application read."** TCP provides a byte stream; segment boundaries are not read boundaries.
- **"Retransmissions make the application receive data twice."** TCP uses sequence numbers to discard duplicate bytes within the same connection.
- **"Every overlap is an attack."** Identical overlaps can arise naturally from retransmissions or re-segmentation.
- **"Duplicate ACKs always prove packet loss."** Reordering, capture drops, or other situations can also produce repeated ACKs.
- **"Cumulative ACK means all earlier segments arrived in proper order."** It indicates the next contiguous byte awaited; out-of-order data may already be buffered separately.
- **"TCP checksum protects against spoofing."** Checksum detects random errors, not cryptographic authentication.
- **"TCP deduplicates data so APIs do not need idempotency."** A retry on a new connection is new data to TCP; applications still need protection against duplicate business processing.

## 14. Key Takeaways

TCP numbers bytes in a stream. The receiver uses sequence numbers and cumulative ACKs to know the next expected byte, buffers out-of-order data, and discards duplicate bytes during retransmissions or overlapping segments. SACK supplements information about ranges received out of order, helping the sender choose what data needs retransmitting.

Overlaps containing identical bytes can be normal behavior; overlaps containing differing bytes are abnormal and can cause discrepancies between endpoints and monitoring devices. When analyzing, compute sequence ranges, compare payloads in intersecting regions, read ACK/SACK, and cross-check captures at both ends. Finally, distinguish TCP-layer retransmissions from application-layer business retries.
