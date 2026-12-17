# SACK Permitted and SACK Blocks

TCP uses a cumulative **Acknowledgment Number (ACK)** to report the next byte the receiver is expecting. This works well when segments arrive in order. However, if a segment is lost or delayed, subsequent segments can still arrive at the receiver first. The receiver may buffer those out-of-order bytes, while the cumulative ACK remains at the first missing position. Looking only at cumulative ACKs, the sender can hardly tell which later regions of data have already been received.

**Selective Acknowledgment (SACK)** provides additional information about out-of-order byte ranges that have been received. Both TCP endpoints negotiate the capability to use SACK with the **SACK Permitted** option during the handshake. After successful negotiation, the receiver can include one or more **SACK blocks** in the TCP options of ACK segments to specify which sequence space ranges have arrived.

SACK helps the sender choose which data to retransmit more accurately, especially when multiple segments are lost within the same transmission window. However, SACK does not replace cumulative ACKs and does not change TCP's nature as an ordered byte stream. Data beyond a gap still cannot be delivered past the gap to the application.

## 1. The problem with cumulative ACKs

TCP numbers each byte in the stream using Sequence Numbers. The Acknowledgment Number typically indicates the sequence number of the next byte the receiver expects. Thus, an ACK continuously acknowledges all bytes preceding that value.

Suppose the sender transmits three data ranges:

| Segment | Sequence number range | Outcome |
|---|---|---|
| A | [1000, 1500) | Arrived at receiver |
| B | [1500, 2000) | Lost in transit |
| C | [2000, 2500) | Arrived at receiver |

The receiver has A and C, but not B. The cumulative ACK stays at 1500 because the first missing byte is at that position. The ACK cannot jump to 2500 just because C arrived.

~~~text
Sequence space:
1000          1500          2000          2500
 |---- A -----|---- B -----|---- C -----|
    received     missing      received

Cumulative ACK = 1500
~~~

If the sender receives only cumulative ACKs, it knows data from byte 1500 onward has not been contiguously acknowledged. It does not know for sure whether the receiver already has C. Duplicate ACKs indicate a gap exists, but they do not fully describe the byte ranges received beyond the gap.

SACK adds a map of received regions so the sender has better visibility during loss recovery.

## 2. SACK Permitted is a handshake negotiation option

Both TCP endpoints must negotiate SACK capability when establishing a connection. The **SACK Permitted** option is sent in SYN:

- The client can send SACK Permitted in the initial SYN.
- The server can send SACK Permitted in the SYN-ACK to signal the connection direction in which it can receive SACK.
- Only when both endpoints advertise this option in their respective SYNs is SACK used on the connection.

SACK Permitted has a two-byte structure:

| Field | Value | Meaning |
|---|---:|---|
| Kind | 4 | Identifies the SACK Permitted option |
| Length | 2 | Total option length is two bytes |

~~~text
SACK Permitted option:
+----------+----------+
| Kind = 4 | Len = 2  |
+----------+----------+
   1 byte     1 byte
~~~

SACK Permitted appears only in SYN or SYN-ACK. It contains no sequence numbers and reports no received data. It merely indicates that the sender of the option supports receiving and processing SACK blocks after the connection is established.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN + SACK Permitted
    S-->>C: SYN-ACK + SACK Permitted
    C->>S: ACK
    Note over C,S: Both endpoints negotiated SACK
    S-->>C: ACKs may carry SACK blocks
    C->>S: ACKs may carry SACK blocks
~~~

If one side does not send SACK Permitted in its SYN, the connection does not use SACK under this mechanism. SACK cannot be enabled mid-stream on an established connection by adding the option to an arbitrary ACK; a new connection must be established to renegotiate.

## 3. Which byte range does a SACK block describe?

Once SACK is negotiated, the receiver can send the SACK option in ACK segments. Each **SACK block** describes a contiguous range of sequence space that the receiver has received.

A block contains two 32-bit values:

- **Left Edge:** Sequence Number of the first byte in the received range.
- **Right Edge:** Sequence Number of the byte immediately following the last byte in the received range.

Thus, a block represents a half-open interval **[Left Edge, Right Edge)**. The length of the data range is the difference between Right Edge and Left Edge under TCP modular sequence number arithmetic.

~~~text
One SACK block:

Left Edge                         Right Edge
    |                                  |
    v                                  v
    [----------------------------------)
       contiguous bytes received
~~~

For example, SACK block [2000, 2500) indicates the receiver has received bytes 2000 through 2499. Byte 2500 lies outside the block and is the boundary immediately after the received data region.

A SACK block typically describes data that has arrived but cannot yet be cumulatively acknowledged because an earlier gap remains. A block is not a segment length, not a packet sequence number, and not an application message.

## 4. Structure of the SACK option

The SACK option has:

- Kind = 5.
- Length: total number of bytes in the option.
- One or more Left Edge/Right Edge pairs, each 8 bytes long.

The option length is calculated by:

\[
Length = 2 + 8n
\]

Where **n** is the number of SACK blocks included in the option. Each block consists of two 32-bit fields.

~~~text
SACK option with 2 blocks:

+----------+----------+------------------+------------------+
| Kind = 5 | Length   | SACK block 1     | SACK block 2     |
+----------+----------+------------------+------------------+
   1 byte    1 byte       8 bytes            8 bytes

Length = 2 + 8 * 2 = 18 bytes
~~~

Example of a SACK option containing two blocks:

~~~text
Kind   = 5
Length = 18

Block 1:
  Left Edge  = 2000
  Right Edge = 2500

Block 2:
  Left Edge  = 3000
  Right Edge = 3500
~~~

The SACK option can carry multiple blocks, but a TCP header has at most 40 bytes available for all TCP options combined. If no other options occupy space, at most four SACK blocks can fit in a single SACK option: 2 + 8 * 4 = 34 bytes. If TCP Timestamps or other options are also present, fewer blocks can be carried in a single segment. Padding and header alignment must also be accounted for.

Because of option space limits, a single ACK does not necessarily list every range the receiver is holding. The sender must combine SACK blocks across multiple ACKs and maintain recovery state information.

## 5. Example: receiver reporting multiple received ranges

Suppose the receiver is waiting for byte 1500. Meanwhile, segments containing the following ranges arrive:

- [2000, 2500)
- [3000, 3500)

The receiver can send:

~~~text
Cumulative ACK = 1500
SACK block 1   = [3000, 3500)
SACK block 2   = [2000, 2500)
~~~

The cumulative ACK stays at 1500 because [1500, 2000) is still missing. The added SACK blocks inform the sender that the two later regions have arrived and are buffered by the receiver.

According to the SACK specification recommendation, the block containing the segment that just triggered the ACK should be placed first in the option. The remaining blocks report ranges received earlier; the sender should not rely on the ordering of the remaining blocks to infer the original transmission order.

~~~mermaid
flowchart TD
    A["Receiver waiting for byte 1500"] --> B["Receives range 3000-3500"]
    B --> C["Receives range 2000-2500"]
    C --> D["Buffers out-of-order data"]
    D --> E["Sends cumulative ACK = 1500"]
    E --> F["Attaches SACK blocks for received ranges"]
    F --> G["Sender learns which gaps remain"]
~~~

SACK does not allow the receiver to deliver range 2000–2500 to the application before range 1500–2000. TCP must still deliver the byte stream in order. SACK only helps the sender see what has arrived so it can choose what data to retransmit.

## 6. How does the sender use SACK?

The sender maintains information about which bytes have been sent, acknowledged, and reported as received via SACK. A common representation is the **SACK scoreboard**: a structure tracking sequence space ranges that have been SACKed and ranges that are still missing.

General process:

1. The sender transmits multiple segments within the send window limit.
2. The receiver receives some segments out of order, buffers the data, and sends cumulative ACKs with SACK blocks.
3. The sender updates its scoreboard to mark the SACKed regions.
4. The sender identifies unacknowledged gaps and selects segments to retransmit.
5. When the receiver gets the missing data, the cumulative ACK advances across the contiguous regions now present.
6. The sender can remove data from the retransmission buffer only when it is cumulatively acknowledged according to TCP rules.

SACK-based loss recovery can estimate the amount of data still in flight using the **Pipe** variable. Pipe helps the sender decide how much additional data can be sent during recovery, rather than relying solely on the number of bytes not yet cumulatively ACKed.

Just because a region does not appear in a SACK block does not mean that region was certainly lost. The receiver may only have room to report a few blocks within the TCP options limit; older blocks may be omitted from newer ACKs. The sender needs to combine ACKs, earlier SACK blocks, transmission timing, and the recovery algorithm.

## 7. SACK helps handle multiple lost segments

With cumulative ACKs alone, losing multiple segments within the same window can be hard to recover from efficiently. SACK enables the receiver to report received regions even though the cumulative ACK cannot advance past the first gap.

For example, the sender sends five data regions:

| Region | Byte range | State at receiver |
|---|---|---|
| A | [1000, 1500) | Received |
| B | [1500, 2000) | Lost |
| C | [2000, 2500) | Received |
| D | [2500, 3000) | Lost |
| E | [3000, 3500) | Received |

The receiver can advertise:

~~~text
Cumulative ACK = 1500
SACK block      = [3000, 3500)
SACK block      = [2000, 2500)
~~~

The sender knows that B and D still need recovery, while C and E have arrived. It can prioritize retransmitting B and then D according to the recovery algorithm. When B arrives, the cumulative ACK can advance to 2500 while still stopping before D. When D arrives, the ACK can advance past E to 3500.

~~~text
Initially:
1000 [ A ] 1500 [ B missing ] 2000 [ C ] 2500 [ D missing ] 3000 [ E ] 3500

Receiver reports:
ACK = 1500
SACK = [2000,2500), [3000,3500)

After B is retransmitted:
ACK = 2500
SACK may continue reporting [3000,3500)

After D is retransmitted:
ACK = 3500
~~~

SACK prevents the sender from blindly retransmitting all data beyond the cumulative ACK. It reduces unnecessary retransmissions and supports recovering from multiple losses within the same flight.

## 8. SACK does not replace cumulative ACKs

This is the most important point when reading packet captures:

- Cumulative ACK acknowledges all contiguous bytes before the Acknowledgment Number.
- SACK blocks report byte ranges received beyond the cumulative ACK point.
- SACK blocks do not make the cumulative ACK jump over a gap.
- The sender must still keep the necessary data in the retransmission buffer until it is cumulatively ACKed.

For example, an ACK of 1500 together with SACK block [2000, 2500) does not mean all data up to byte 2500 has been acknowledged. It only means the receiver has region 2000–2499, while region 1500–1999 is still missing.

SACK also does not break TCP ordering. The application still reads the byte stream in exact sequence space order. If data beyond a gap has arrived, it must be buffered until the gap is filled.

## 9. SACK reneging and why the sender must keep data

In certain memory-shortage situations, the receiver may discard out-of-order data previously reported via SACK that has not yet been cumulatively ACKed. This behavior is called **SACK reneging**.

For example:

1. The receiver gets [2000, 2500) out of order and reports that range in a SACK block.
2. The sender marks this region as reported received by the receiver.
3. The receiver encounters memory pressure and discards data that cannot yet be delivered contiguously.
4. Later, the receiver still needs that data retransmitted to fill the gap.

Because a SACK block is not a cumulative ACK, the sender must not delete the corresponding copy of data from its retransmission buffer solely on the basis of SACK. Data can be safely removed from the retransmission queue only once it has been cumulatively acknowledged.

SACK reneging is not desired behavior under normal conditions, but the TCP specification requires senders to be able to handle it. That is why SACK is treated as advisory information about received data, not final confirmation equivalent to a cumulative ACK.

## 10. How do SACK and Duplicate ACK relate?

When the receiver receives an out-of-order segment, it usually sends an ACK with the same Acknowledgment Number as before. This constitutes a duplicate ACK if the corresponding identification conditions are met. That ACK can include a new SACK block providing additional information about the newly arrived data region.

Therefore:

- A Duplicate ACK signals that the next contiguous byte position has not changed.
- SACK blocks report which other byte ranges have been received.
- Multiple duplicate ACKs can trigger Fast Retransmit in classic algorithms.
- SACK lets the sender see which regions do not need retransmission, while identifying multiple missing gaps.

Not every duplicate ACK has the same SACK contents. As new segments arrive, the receiver can update blocks, merge adjacent ranges, or drop older blocks due to option space limits.

## 11. SACK and DSACK

**DSACK (Duplicate SACK)** is an extension of SACK described in RFC 2883. DSACK allows a receiver to use a SACK block to report that it received a duplicate segment or overlapping portion of sequence space.

DSACK information helps senders and diagnostic tools recognize when a segment was retransmitted even though the original had already arrived, or detect data duplicated by network reordering or premature sender retransmission.

DSACK does not alter cumulative ACK rules and is not a new data transport mechanism. It is a way to report additional information about duplicate data within TCP options.

When analyzing a capture, if you see a SACK block lying below or overlapping the cumulative ACK region according to DSACK rules, check whether the receiver is reporting a duplicate segment. Do not confuse DSACK with ordinary SACK blocks that report out-of-order data.

## 12. TCP options space limitation

A TCP header has a maximum length of 60 bytes. The base header takes at least 20 bytes, leaving at most 40 bytes for options and padding.

SACK blocks consume space quickly:

| Number of SACK blocks | SACK option length |
|---:|---:|
| 1 | 10 bytes |
| 2 | 18 bytes |
| 3 | 26 bytes |
| 4 | 34 bytes |

If TCP Timestamps consume 10 bytes, the total space remaining for SACK and other options decreases. With timestamps present, a SACK option can typically carry at most three blocks within the 40-byte limit, also depending on other options and padding.

The receiver must select which blocks are most useful to include in the current ACK. Thus, seeing only a couple of SACK blocks in a packet does not mean the receiver holds only that many out-of-order regions.

## 13. Reading SACK in Wireshark

When analyzing SACK, start from the handshake to confirm both endpoints negotiated SACK Permitted. Then follow the ACKs carrying SACK blocks.

Some useful display filters:

~~~text
tcp.options.sack_perm
tcp.options.sack
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
~~~

Filter field names may vary across Wireshark versions. You can select a packet and expand TCP Options to inspect directly:

1. In SYN and SYN-ACK, look for the SACK Permitted option.
2. In ACKs after the handshake, expand the SACK option and read the Left Edge/Right Edge of each block.
3. Compare the cumulative ACK against the SACK blocks to identify gaps.
4. Track which regions the sender retransmits after receiving SACK.
5. Verify whether the cumulative ACK advances after the missing region is filled.
6. If data is retransmitted despite a prior SACK block, consider the possibility of reneging or how the sender handles its scoreboard.

Illustrative capture example:

~~~text
SYN:
  SACK Permitted: Yes

SYN-ACK:
  SACK Permitted: Yes

ACK:
  Acknowledgment Number: 1500
  SACK block: [2000, 2500)
  SACK block: [3000, 3500)
~~~

In the example, both endpoints permitted SACK. The receiver is waiting for byte 1500 but has already received two later ranges. The sender can use this information to recover the missing gaps.

A packet capture on one endpoint might miss some segments due to capture placement, offloading, or packet loss right at the capture point. When conclusive evidence of packet loss is needed, compare captures from both endpoints alongside OS logs and TCP counters.

## 14. Observing and inspecting on Linux

You can inspect TCP socket info on Linux:

~~~bash
ss -ti
~~~

Depending on kernel and `iproute2` version, output may display RTT, retransmissions, congestion window, and certain recovery states. `ss` does not necessarily present the entire SACK scoreboard in an easily readable way; packet captures are usually more helpful for seeing specific SACK blocks.

Capturing TCP traffic:

~~~bash
sudo tcpdump -i eth0 -nn -s 0 -w /tmp/tcp-sack.pcap 'tcp'
~~~

Replace `eth0` with the appropriate interface. Open the PCAP file in Wireshark and filter for packets containing the SACK option. To evaluate recovery effectiveness, note:

- Whether SACK Permitted was negotiated in the handshake.
- Which sequence number the cumulative ACK sits at.
- Which SACK blocks the receiver advertises.
- Which byte ranges the sender retransmits.
- When the cumulative ACK advances after the gap is filled.
- The number of retransmissions and recovery duration.

## 15. Practical scenarios

### Downloading a file over a high-RTT WAN link

A client downloads a large file over a WAN path. A few segments are lost, while later segments still reach the receiver. The receiver sends a cumulative ACK at the first missing byte and attaches multiple SACK blocks for the received regions. The sender sees which regions do not need retransmission, focuses on sending the missing parts, and avoids resending an entire span of data that already arrived.

### Multiple segments lost within the same flight

A burst of data suffers two lost gaps. The cumulative ACK stops at the first gap, but SACK blocks report that later ranges arrived. SACK-based recovery uses the scoreboard to identify multiple missing regions and recover them during the same recovery phase, generally more efficiently than relying on cumulative ACKs alone.

### No SACK blocks seen despite duplicate ACKs in the capture

Either the connection did not negotiate SACK Permitted, or the capture started after the handshake and lacks full information. Alternatively, the current ACK may have no new blocks to report, or the receiver had to select a subset of blocks due to TCP option space limits. Check SYN/SYN-ACK and the entire ACK sequence before concluding SACK is unsupported.

### Sender retransmits a region already SACKed

A SACK block indicates the receiver received the data, but it is not a final cumulative acknowledgment. The receiver may renege under memory pressure; the sender must also follow the recovery algorithm and retain data until cumulatively ACKed. Cross-check the sequence of SACK blocks, ACKs, retransmissions, and receiver memory.

## 16. Common misconceptions

- **SACK Permitted acknowledges received data:** incorrect. It only negotiates the capability to use SACK in the connection.
- **Only one endpoint needs to send SACK Permitted:** incorrect. Both sides must advertise the option in their respective SYN segments.
- **SACK blocks replace cumulative ACKs:** incorrect. Cumulative ACKs still indicate the next contiguous byte expected.
- **One SACK block equals one TCP segment:** incorrect. A block describes a contiguous sequence space range; it may cover data from multiple segments.
- **Not seeing a block in a newer ACK means previous data was lost:** incorrect. TCP options space is limited, so the receiver may not repeat every block.
- **The sender can delete data from the retransmission buffer as soon as it is SACKed:** incorrect. The sender must retain data until it is cumulatively ACKed.
- **SACK guarantees the receiver will never drop reported data:** incorrect. SACK reneging can occur; the sender must be able to retransmit that data.
- **SACK causes the application to read out-of-order data:** incorrect. TCP still delivers the byte stream in order.
- **SACK Permitted can be enabled mid-connection:** incorrect. Negotiation takes place in SYN and SYN-ACK.

## 17. Key takeaways

- SACK Permitted is option Kind 4, Length 2, negotiated in SYN and SYN-ACK.
- Only when both endpoints advertise SACK Permitted can the connection use SACK blocks.
- The SACK option has Kind 5, Length, and one or more Left Edge/Right Edge pairs; each block is 8 bytes long.
- A SACK block represents a contiguous received byte range in the form [Left Edge, Right Edge).
- Cumulative ACK still reports the next expected byte; SACK supplements it with ranges received beyond that point.
- TCP options are capped at 40 bytes, so the number of SACK blocks in one ACK is limited and decreases further when Timestamps are used.
- The sender uses a SACK scoreboard to track received ranges and gaps needing retransmission; Pipe helps estimate data still in flight during recovery.
- SACK does not replace cumulative ACKs, and the sender must retain data until cumulatively ACKed.
- SACK reneging is the possibility that a receiver discards SACKed data not yet cumulatively ACKed; the sender must be able to retransmit it.
- DSACK extends SACK to report duplicate data, which is useful when analyzing retransmissions and packet reordering.

When reading a TCP capture with packet loss, inspect SACK Permitted in the handshake, the cumulative ACK, and SACK blocks in subsequent ACKs. Reading both forms of acknowledgment accurately reveals which bytes are missing, which have arrived, and why the sender can recover multiple losses without retransmitting all data past the gap.
