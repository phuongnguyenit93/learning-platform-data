# SACK Describes Received Data Blocks

## Lesson Objectives

After this lesson, you will be able to:

- Explain the limitation of cumulative ACK when TCP segments arrive out of order.
- Distinguish the SACK Permitted option during the handshake from the SACK option in data segments.
- Read the left/right edges of a SACK block and convert them into the received byte range.
- Use sequence number examples to identify missing data ranges and ranges that arrived out of order.
- Explain how the sender uses the SACK scoreboard to choose data for retransmission.
- Analyze SACK in Wireshark and recognize the limitations when interpreting captures.

## 1. Why Does TCP Need SACK?

TCP uses **cumulative acknowledgment (ACK)** to report the next byte the receiver expects. If an ACK has the value `2501`, it means the receiver has contiguously received every byte before `2501` and is waiting for byte `2501`.

Cumulative ACK works well when data arrives in order. However, if a segment is lost and subsequent segments still arrive, the ACK cannot fully describe which data regions are already present. The receiver keeps sending the same ACK for the first missing byte, even though it has stored data at higher positions.

**Selective Acknowledgment (SACK)** supplements information about byte blocks received beyond the contiguous region acknowledged by the cumulative ACK. Thus, the sender can know which regions arrived and focus on retransmitting the missing interval.

For example, the receiver is waiting for byte `1001`. A segment containing bytes `1501–2000` arrives, and then a segment containing bytes `2001–2500` also arrives. The cumulative ACK stays at `1001`, while SACK can report that the contiguous range from `1501` up to before `2501` has been received.

~~~mermaid
flowchart TD
    A[Receiver is waiting for byte 1001] --> B[Segment 1001-1500 is missing]
    B --> C[Received range 1501-2000]
    C --> D[Received range 2001-2500]
    D --> E[Cumulative ACK stays at 1001]
    D --> F[SACK reports range 1501 up to before 2501]
~~~

SACK does not replace cumulative ACK. The Acknowledgment Number field still reports the first byte not yet contiguously received; SACK only adds intervals received beyond the missing point.

## 2. Negotiating SACK Capability

Both TCP endpoints must negotiate SACK capability during the handshake. Each endpoint can send the **SACK Permitted** option in SYN:

- Kind = 4.
- Length = 2 bytes.
- No additional data.

If both endpoints advertise SACK Permitted in their respective SYN segments, SACK can be used in the connection. If one endpoint does not advertise this option, the other side must not send the SACK option as part of that connection.

Distinguish between the two options:

| Option | When it appears | Role |
|---|---|---|
| SACK Permitted | Only in SYN/SYN-ACK during handshake | Negotiates that both endpoints support SACK. |
| SACK | In segments after capability is negotiated | Reports one or more received data blocks. |

SACK is a TCP option, not an independent TCP flag. Because it resides in header options, the TCP header can be longer than 20 bytes when carrying SACK.

## 3. SACK Option Structure and How to Read Blocks

The SACK option has the general structure:

~~~text
  +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
  | Kind = 5      | Length        | Left Edge of Block 1          |
  +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
  | Right Edge of Block 1         | Left Edge of Block 2          |
  +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
  | Right Edge of Block 2         | ...                           |
  +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
~~~

Each block occupies 8 bytes and consists of two 32-bit values:

- **Left Edge:** sequence number of the first byte in the received block.
- **Right Edge:** sequence number immediately following the last byte in the received block.

Therefore, a block represents a half-open interval `[Left Edge, Right Edge)`. For example, block `[1501, 2501)` confirms the receiver holds bytes `1501` through `2500`.

The Length field includes two Kind/Length bytes and 8 bytes per block. For example:

| Block count | SACK option length |
|---:|---:|
| 1 | 10 bytes |
| 2 | 18 bytes |
| 3 | 26 bytes |
| 4 | 34 bytes |

The TCP header has at most 40 bytes available for all options. Thus, the number of blocks that can fit into one SACK option is limited; timestamps and other options also consume header space. A single segment typically cannot list every received region if there are many disjoint intervals.

Per TCP SACK recommendations, the block containing the most recently arrived data is normally placed first in the list so the sender sees the latest progress. The remaining blocks provide additional information about previously received regions. Block ordering does not change the meaning of the two edges within each block.

## 4. Example: One Missing Data Interval

Suppose the sender transmits three segments with the following byte ranges:

| Segment | Sequence Number | Payload | Outcome at receiver |
|---|---:|---|---|
| A | 1001 | 1001–1500 | Lost in transit |
| B | 1501 | 1501–2000 | Arrives |
| C | 2001 | 2001–2500 | Arrives |

The receiver is waiting for `1001`, so the cumulative ACK remains `1001`. After B and C arrive, the receiver can send an ACK with SACK block `[1501, 2501)`:

~~~text
ACK = 1001
SACK block 1:
  Left Edge  = 1501
  Right Edge = 2501
~~~

Interpretation:

- Bytes before `1001` have been received contiguously.
- Range `1001–1500` is missing.
- Range `1501–2500` has been received and is being held out of order.
- The sender does not need to retransmit range `1501–2500` merely because the cumulative ACK has not advanced; this range was reported via SACK.
- The sender should prioritize retransmitting the missing data starting at `1001`.

~~~mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S-xR: Segment Seq 1001, Len 500 (lost)
    S->>R: Segment Seq 1501, Len 500
    R-->>S: ACK 1001, SACK [1501, 2001)
    S->>R: Segment Seq 2001, Len 500
    R-->>S: ACK 1001, SACK [1501, 2501)
    Note over S: Sender knows range 1001-1500 is missing
    S->>R: Retransmission Seq 1001, Len 500
    R-->>S: ACK 2501
~~~

When the missing range arrives, the receiver can stitch the buffered byte ranges into a contiguous stream and the cumulative ACK jumps from `1001` to `2501`. The ACK advances not because SACK changed the ACK value, but because the gap was filled.

## 5. Example With Multiple Disjoint Received Ranges

Suppose the receiver is waiting for byte `1001`, while the following segments arrive in varying order:

| Byte range | Status |
|---|---|
| 1001–1500 | Not yet received |
| 1501–2000 | Received |
| 2001–2500 | Not yet received |
| 2501–3000 | Received |
| 3001–3500 | Received |

The cumulative ACK remains `1001`. SACK can describe two disjoint blocks:

| Block | Left Edge | Right Edge | Bytes received |
|---|---:|---:|---|
| 1 | 2501 | 3501 | 2501–3500 |
| 2 | 1501 | 2001 | 1501–2000 |

The receiver can merge the two adjacent ranges `2501–3000` and `3001–3500` into a single block `[2501, 3501)`. Range `2001–2500` is still missing, so the two blocks remain separate.

When the sender receives this information, it knows two intervals are present at the receiver and two intervals are missing. SACK helps reduce retransmissions of already-received data, especially when multiple segments are lost or arrive out of order within one transmission window.

## 6. SACK Scoreboard and Retransmission Selection

The sender can maintain a structure called the **SACK scoreboard**. The scoreboard records the sequence number ranges that the receiver has reported via SACK. Combining the scoreboard with cumulative ACK, the sender can estimate:

- Which ranges have been contiguously acknowledged by ACK.
- Which ranges have arrived but sit behind a gap, reported via SACK.
- Which ranges have no evidence of arrival and may need retransmission.

Example with ACK `1001`, SACK `[1501, 2501)`:

| Byte range | Information sender has | Action to consider |
|---|---|---|
| Before 1001 | Confirmed by cumulative ACK | Can be freed from the retransmission queue per TCP rules. |
| 1001–1500 | Neither ACKed nor SACKed | Treat as missing interval and prioritize retransmitting when loss recovery allows. |
| 1501–2500 | Reported received by SACK | Avoid unnecessary retransmission while SACK info remains valid. |
| From 2501 onward | No information in example | Continue evaluating based on ACK, SACK, and sent data. |

SACK does not decide retransmission timing by itself. TCP still uses loss detection mechanisms such as duplicate ACKs, retransmission timers, and loss recovery algorithms. SACK provides richer information so the algorithm can select which ranges to resend.

In SACK-based loss recovery, the sender can retransmit multiple missing segments while continuing to leverage information about regions that arrived. This is more helpful than relying solely on cumulative ACK when multiple segments are lost within a single data window.

## 7. Limitations and Caveats When Using SACK

### SACK Does Not Replace Cumulative ACK

The Acknowledgment Number field remains the cumulative ACK signal. A SACK block does not mean all data prior to Right Edge was received contiguously. If a gap exists, the cumulative ACK cannot advance past the first missing byte.

### SACK May Not List Every Block

TCP options space is limited to a maximum of 40 bytes. When there are many disjoint ranges, the receiver can only send a few blocks in a single SACK segment. Subsequent ACK/SACK segments can update or add blocks.

### The Receiver Can Perform Reneging

According to the SACK specification, the receiver can discard data previously reported via SACK from its buffer before that range is cumulatively acknowledged. This phenomenon is called **SACK reneging**. Therefore, the sender must not treat a SACK block as final confirmation to free non-cumulatively-ACKed data from the retransmission buffer. Only when the cumulative ACK advances past that range is the data contiguously confirmed.

### SACK Does Not Guarantee the Application Processed Data

SACK describes data received and stored by the receiving TCP by sequence space at the time of reporting. It does not prove the application has read or processed those bytes. TCP only delivers the byte stream up to the application in order.

### SACK Is Not a Security Mechanism

SACK is transport control information. It does not encrypt data and does not authenticate the peer. When content protection or authentication is needed, the application still requires TLS or an appropriate security mechanism.

## 8. Observing SACK in Wireshark

In Wireshark, select a TCP segment and expand **Transmission Control Protocol → Options**. If SACK was negotiated and the receiver reported blocks, the options section displays SACK along with Left Edge/Right Edge pairs.

Analysis workflow:

1. Locate SYN and SYN-ACK at the start of the stream; verify both sides advertised SACK Permitted.
2. Track cumulative ACK in the reverse direction to determine the first missing byte.
3. Expand TCP Options on ACKs to read each SACK block.
4. Convert each edge pair into interval `[Left Edge, Right Edge)`; do not arbitrarily subtract or add one to Right Edge.
5. Cross-check SACK blocks against observed data segments to locate gaps.
6. Look for retransmissions and verify whether the resent data fills the exact missing interval.
7. When cumulative ACK advances, update the contiguously acknowledged range and check whether remaining SACK blocks are still needed.

Some useful display filters:

| Filter | Purpose |
|---|---|
| `tcp.options.sack_le` | Find packets with the Left Edge field of a SACK block. |
| `tcp.options.sack_re` | Find packets with the Right Edge field of a SACK block. |
| `tcp.analysis.duplicate_ack` | Find duplicate ACKs that typically appear when a data gap exists. |
| `tcp.analysis.retransmission` | Find segments identified by Wireshark as retransmissions. |
| `tcp.stream == 0` | Limit analysis to a single TCP stream. |

Displayed field names may vary by Wireshark version. If a filter is not recognized, expand the packet's TCP Options tree and look for the SACK option directly. A packet capture on one side may miss segments; therefore, do not conclude data was lost just because the corresponding segment is absent in a single capture.

## 9. Example Reading an ACK/SACK Sequence

Suppose the receiver is waiting for byte `5001`. Segments arrive as follows:

| Arrival order | Sequence Number | Payload Length | Byte range |
|---:|---:|---:|---|
| 1 | 6001 | 500 | 6001–6500 |
| 2 | 7001 | 500 | 7001–7500 |
| 3 | 5001 | 500 | 5001–5500 |

Before the third segment arrives:

- Cumulative ACK is `5001`.
- Received blocks are `[6001, 6501)` and `[7001, 7501)`.
- Ranges `5001–6000` and `6501–7000` are missing.

After the segment starting at `5001` arrives:

- The receiver has contiguous range `5001–5500`, so the cumulative ACK advances to `5501`.
- Ranges `6001–6500` and `7001–7500` still sit behind gaps `5501–6000` and `6501–7000`.
- SACK can continue reporting the two blocks `[6001, 6501)` and `[7001, 7501)`.

This example illustrates that cumulative ACK can advance partially when the first gap is filled, while SACK blocks remain necessary to describe the disjoint ranges behind it.

## 10. Common Misconceptions

- **"SACK is another ACK that replaces Acknowledgment Number."** SACK only adds received blocks; cumulative ACK still indicates the next missing byte.
- **"SACK block `[1501, 2501)` includes byte 2501."** Right Edge is the byte immediately after the block, so this range ends at byte 2500.
- **"SACK Permitted and SACK are the same option."** SACK Permitted negotiates in SYN; SACK carries data blocks in segments after negotiation.
- **"The sender can immediately delete SACKed data from the retransmission buffer."** SACK blocks can be reneged; data not yet cumulatively ACKed must still be retained per TCP rules.
- **"SACK automatically retransmits all missing data."** SACK provides information; TCP's recovery algorithm decides when and how to retransmit.
- **"SACK proves the application processed the data."** It only describes data reception state at the receiving TCP, not application business confirmation.

## Key Takeaways

Cumulative ACK reports the next byte not yet contiguously received. When data arrives out of order, SACK adds `[Left Edge, Right Edge)` blocks received behind the gap. Both endpoints must negotiate SACK Permitted during the handshake; the SACK option can subsequently carry multiple blocks but is constrained by TCP options space. The sender uses this information to maintain a scoreboard and select ranges for retransmission. SACK does not replace cumulative ACK, does not guarantee the application processed the data, and does not allow freeing non-cumulatively-ACKed data from the retransmission buffer.
