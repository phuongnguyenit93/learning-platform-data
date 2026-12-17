# DSACK and Recognizing Duplicate Data Receipt

TCP can receive the same byte range more than once. This commonly happens when the sender retransmits data because it has not received an ACK, while the initial transmission had actually arrived at the receiver. It can also happen when packets are reordered or duplicated by the network. TCP discards duplicate bytes before delivering the data stream to the application, yet the sender needs to know what occurred to evaluate whether the retransmission was truly necessary.

**Duplicate Selective Acknowledgment (DSACK)** extends TCP SACK usage so the receiver can report that it received a sequence number range duplicating data already received previously. DSACK helps the sender identify unnecessary retransmissions (spurious retransmissions), distinguish certain ACK-loss cases from data-loss cases, and improve how TCP reacts to packet reordering.

## 1. What Problem Do SACK and DSACK Solve?

Standard TCP ACKs are cumulative ACKs: they acknowledge all contiguously received bytes and indicate the next expected byte. If the receiver receives out-of-order data, a cumulative ACK cannot fully describe segments that arrived after a gap.

**Selective Acknowledgment (SACK)** allows the receiver to report blocks of data received out of order. The SACK option contains blocks, each describing a received sequence number range. The two boundaries of a block represent a half-open interval `[left edge, right edge)`: the byte at `left edge` was received, while `right edge` is the position immediately following the last byte in the block.

**DSACK** uses the same TCP SACK option, but reserves the first block to indicate a byte range received in duplicate. This lets the sender know the receiver already saw a copy of those bytes.

| Mechanism | Information Reported | Purpose |
| --- | --- | --- |
| Cumulative ACK | Next expected byte | Acknowledges contiguously received data |
| SACK | Byte blocks received out of order | Tells the sender which parts arrived so only missing parts are retransmitted |
| DSACK | Byte range received in duplicate | Tells the sender the receiver saw a duplicate copy of data |

DSACK is not a separate TCP flag and does not use a new TCP option kind. It is encoded inside the SACK option (Kind 5), following the rules of RFC 2883. The receiver can use SACK/DSACK only when both endpoints negotiated SACK-permitted during the TCP handshake.

## 2. How Is DSACK Placed in the SACK Option?

A SACK option can contain one or more blocks. With DSACK, the **first block** in the SACK option carries a special meaning: it describes the sequence number range received in duplicate. The layout of any subsequent block helps distinguish the duplicate data's position relative to the cumulative ACK and other received blocks.

Two high-level cases:

1. **The duplicate range lies completely below the cumulative ACK:** the first DSACK block describes the exact range received in duplicate. Because these bytes already fall within the cumulatively ACKed region, placing the block below the ACK signals that this is a duplicate report.
2. **The duplicate range lies above the cumulative ACK:** the first block describes the range received in duplicate. If a second block is present, it describes the contiguous received block containing that duplicate range; the pair of blocks shows the data lies outside the cumulative ACK region yet the receiver had already received it earlier.

Example of writing a block:

```text
DSACK block: [1001, 1501)

First byte in block: 1001
Last byte in block: 1500
Right edge: 1501 (position immediately after last byte)
```

Do not assume every SACK option is DSACK at a glance. Inspect the first block, the cumulative ACK in the same segment, and remaining blocks to determine whether it describes duplicate data or ordinary out-of-order data.

## 3. Example: Lost ACK Causes Unnecessary Sender Retransmission

Suppose the client sends 500 bytes from sequence number `1001` through `1500`. The server receives the data completely and sends `ACK=1501`, but the ACK is lost on the return path. Unaware that the server received the data, when the retransmission timer expires, the client resends the same byte range.

The server receives the retransmission and recognizes that range `[1001,1501)` was already received earlier. The server does not deliver these 500 bytes a second time to the application. It sends its current ACK accompanied by DSACK reporting that the range was received in duplicate.

```mermaid
sequenceDiagram
    participant C as TCP sender
    participant S as TCP receiver
    C->>S: DATA Seq=1001 Len=500
    S-->>C: ACK=1501 (lost)
    Note over C: RTO expires; sender does not know data arrived
    C->>S: Retransmission Seq=1001 Len=500
    Note over S: Recognizes byte range already received
    S->>C: ACK=1501 + DSACK [1001,1501)
    Note over C: Learns receiver received a duplicate copy
```

Because the cumulative ACK has already reached `1501`, DSACK block `[1001,1501)` lies completely below the ACK. The sender can infer that the retransmission was unnecessary because the receiver already had the byte range before the retransmission arrived.

This does not by itself prove where the first packet or ACK was lost. DSACK shows that the receiver received a duplicate sequence range; combining timestamps, dual-end captures, and retransmission state is what helps identify the most likely cause.

## 4. Example: Packet Reordering Leads to Spurious Retransmission

Not all unnecessary retransmissions stem from lost ACKs. Packets can arrive out of order. Suppose the sender transmits two consecutive segments:

- Segment A: `[1001,1501)`.
- Segment B: `[1501,2001)`.

If B arrives before A, the receiver cannot yet advance the cumulative ACK past the gap starting at `1001`. The receiver can send duplicate `ACK=1001` with SACK for block B. Upon receiving enough duplicate ACKs, the sender may fast retransmit A. Yet if the original A was merely delayed and arrives right afterward, the retransmitted A becomes duplicate data.

```text
Sender send order:      A [1001,1501)  ->  B [1501,2001)
Receiver arrival order: B              ->  Original A    ->  Retransmitted A

ACK with only B:        ACK=1001, SACK=[1501,2001)
After receiving A:      ACK=2001
When retransmitted A arrives: DSACK reports [1001,1501)
```

DSACK helps the sender recognize that retransmission A may have been **spurious**: the original packet was not lost, just late. A TCP stack implementing DSACK-based loss recovery can use this information to undo misapplied congestion control reactions and adjust its reordering estimate. Exact undoing behavior depends on the algorithm and TCP stack.

## 5. What Does DSACK Tell the Sender?

DSACK provides receiver-side evidence that a sequence range was received more than once. The sender can combine this information with send state to evaluate the cause:

- **ACK lost or delayed:** the receiver received the first transmission, yet the sender retransmitted because it saw no ACK.
- **Packet reordered:** the original packet arrived late after the sender had already retransmitted.
- **Packet duplicated in transit:** the receiver received multiple copies of the same sequence range.
- **Unnecessary timeout or fast retransmit:** the sender can learn that data had already been received before the retransmission arrived.

DSACK does not uniquely pinpoint the cause on its own. For example, a capture might miss an ACK because the capture point dropped packets, whereas DSACK only proves the receiver received duplicate data. Packets must be correlated by timestamp and direction.

## 6. DSACK Does Not Cause Applications to Receive Data Twice

TCP uses sequence numbers to reassemble the byte stream and identify bytes already present. If a duplicate segment arrives, TCP strips the duplicate bytes from the stream delivered to the application. DSACK merely reports the duplicate event at the TCP layer; it is not an application message and does not pass a second copy to `recv()`.

Two kinds of duplication must be distinguished:

| Duplication Type | Example | Handling Mechanism |
| --- | --- | --- |
| Duplicate sequence range in TCP | Sender retransmits same byte range or network duplicates a segment | TCP detects via sequence number, discards duplicate bytes, and may report DSACK |
| Duplicate request at application layer | Client resends a payment request after timeout over a new connection | Application requires request IDs, idempotency keys, or deduplication logic |

TCP guarantees the byte stream is not delivered twice due to retransmissions within the same connection, but does not guarantee a business operation executes only once across multiple connections or application retries.

## 7. Conditions for DSACK to Appear

Several conditions and limitations to keep in mind:

- Both endpoints must negotiate SACK-permitted in SYN/SYN-ACK to use SACK options.
- The receiver must detect that a sequence range was already received before having duplicate information to report.
- DSACK is carried in the SACK option of an ACK; there is no separate DSACK flag in the TCP header.
- TCP options have length limits. How many SACK blocks fit in one ACK segment is constrained by remaining option space.
- If a capture misses ACKs carrying DSACK or a middlebox strips TCP options, an analyst may not see DSACK evidence even if the receiver received duplicates.
- Whether DSACK adjusts congestion control depends on support in the TCP stack and active algorithm.

DSACK is feedback from the receiver. If you only observe packets at the sender and see no ACK containing DSACK, you cannot conclude the receiver saw no duplicates; the capture may have missed packets or SACK may not have been negotiated.

## 8. Analyzing DSACK in Wireshark

In Wireshark, select an ACK suspected of carrying DSACK, expand **Packet Details → Transmission Control Protocol → Options → SACK**, and inspect the listed blocks. Compare the first block with the cumulative ACK and any remaining blocks.

Reading workflow:

1. Select the right TCP stream and identify send/receive directions.
2. Verify the handshake has SACK Permitted on both sides.
3. Locate the retransmitted segment and note its sequence range, payload length, and timestamp.
4. Locate the subsequent ACK from the receiver; expand its SACK option and check whether the first block describes the duplicated sequence range.
5. Compare the cumulative ACK with the DSACK block to determine whether the duplicate range lies below or above the ACK.
6. Correlate packet ordering to see whether the likely cause is ACK loss, packet reordering, or network duplication.

Useful display filters for narrowing down:

```text
# Select TCP stream (replace 0 with actual stream)
tcp.stream eq 0

# Packets with SACK blocks (left edge field)
tcp.options.sack_le

# Retransmissions identified by Wireshark
tcp.analysis.retransmission

# Duplicate ACKs
tcp.analysis.duplicate_ack
```

Field names and SACK formatting may vary across Wireshark versions. If SACK filters are unsupported in your version, filter by stream and expand TCP Options in Packet Details to inspect directly.

## 9. Diagnosing Spurious Retransmissions with Dual-End Captures

To know whether a retransmission was genuinely needed, compare packet timings across both endpoints:

| Observation | Possible Interpretation |
| --- | --- |
| Sender retransmits; receiver received original earlier; DSACK appears | Retransmission may be due to lost/delayed ACK or an overly aggressive timer relative to actual latency |
| Sender fast retransmits; receiver receives original later; DSACK appears | Packet reordering was likely misinterpreted as loss |
| Receiver receives two copies with same sequence range and sends DSACK | Receiver observed duplicate data; check sender retransmissions and packet duplication |
| Sender capture misses ACK while receiver capture shows ACK | ACK may have been lost on return path or sender capture dropped packets |
| DSACK appears without a matching retransmission in capture | Capture may miss packets, network duplication occurred, or retransmission happened outside the observation point |

On Linux, captures and socket state can be collected as follows:

```bash
# Record traffic for a connection or port under investigation
sudo tcpdump -nn -i any 'tcp port 443' -w dsack-check.pcap

# View TCP state and timers
ss -tino
```

Capture at both sender and receiver whenever possible. A single capture shows what traversed that specific vantage point, not necessarily everything the peer received.

## 10. Key Takeaways

- DSACK is Duplicate Selective Acknowledgment, using the SACK option to report a sequence range received in duplicate by the receiver.
- The first block in the SACK option carries DSACK information; its position relative to the cumulative ACK and any second block clarifies the duplicate case.
- DSACK helps identify unnecessary retransmissions caused by lost/delayed ACKs, packet reordering, or packet duplication.
- The receiver discards duplicate bytes before delivering data to the application; DSACK does not create duplicate application data.
- DSACK requires SACK-permitted negotiation and ACKs carrying TCP SACK options reaching the capture point.
- The sender can use DSACK to evaluate spurious retransmissions and adjust certain congestion control reactions if supported by the stack.
- When analyzing, combine SACK blocks, cumulative ACKs, sequence ranges, timestamps, retransmissions, and captures from both ends.
