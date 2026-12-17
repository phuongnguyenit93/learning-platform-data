# Fast Retransmit Based on Duplicate ACKs

TCP provides a reliable byte stream by numbering data and acknowledging received bytes. When a segment is lost, the receiver typically continues sending ACKs with the same value to report that it is still waiting for the first missing byte. These repeated ACKs are called **duplicate ACKs**. The sender can use them as an early loss-detection signal to retransmit data before the retransmission timer expires. This mechanism is called **Fast Retransmit**.

In classic TCP Reno, when the sender receives three consecutive duplicate ACKs for the same acknowledgment point, it retransmits the first unacknowledged segment. This generally reduces wait time compared to waiting for a retransmission timeout (RTO). However, duplicate ACKs are only an inferred loss signal: out-of-order delivery or duplicated ACKs can produce similar symptoms.

After this lesson, you will be able to:

- Explain cumulative ACKs and why the ACK number stays unchanged when the receiver encounters a data gap.
- Recognize duplicate ACKs and distinguish them from new ACKs that acknowledge additional data.
- Describe how TCP Reno uses three duplicate ACKs to trigger Fast Retransmit.
- Trace segment loss examples using sequence numbers, ACK numbers, and out-of-order data.
- Distinguish Fast Retransmit, Fast Recovery, and timeout-based retransmission.
- Explain the limitations of duplicate ACKs, the role of SACK, and how to observe them in Wireshark.

## 1. Cumulative ACKs Indicate the Next Expected Byte

TCP numbers every byte in the stream. The Acknowledgment Number field in a segment with the ACK flag set indicates the next sequence number the ACK sender expects from its peer. This is the **cumulative acknowledgment** mechanism: an ACK acknowledges a contiguous byte range received from the prior position up to the byte immediately preceding the ACK number.

For example, if the receiver has contiguously received bytes 1000 through 1999, it sends `ACK=2000`. This means byte 2000 is the next byte expected; the ACK does not mean byte 2000 has already been received.

```text
Byte sequence:  1000 ........ 1999 | 2000 ........
                <--- received --->   <-- waiting -->

ACK = 2000
```

When data arrives in order, the ACK number normally advances as additional contiguous data is received. If a chunk of data is missing, the ACK number cannot advance past that gap, even if later bytes arrive.

### Example of a Gap in the Stream

Suppose the receiver is expecting byte 2000. It receives a segment containing bytes 3000–3999 before receiving bytes 2000–2999. The receiver can hold the out-of-order data in its buffer, but the contiguous byte range still ends at 1999. Consequently, the ACK remains `ACK=2000`.

If the next segment containing bytes 4000–4999 also arrives, the receiver still cannot deliver a contiguous byte stream past the 2000–2999 gap. The ACK stays at 2000. Repeated ACKs for the same expected position signal to the sender that an earlier segment may have been lost.

## 2. What Is a Duplicate ACK?

A **duplicate ACK** is an ACK repeating the same Acknowledgment Number that the receiver has already sent previously, typically because it received data beyond a gap in the stream. The ACK number does not increase because the next expected byte still has not arrived.

In the standardized TCP algorithm definition in RFC 5681, an ACK counts as a duplicate ACK when it meets these key conditions:

1. The ACK receiver has unacknowledged data (*outstanding data*).
2. The incoming segment carrying the ACK contains no data.
3. The SYN and FIN flags are not set.
4. The Acknowledgment Number equals the highest ACK value previously received by the sender.
5. The advertised receive window value has not changed compared to the previous ACK.

These conditions prevent miscounting another valid ACK as a duplicate ACK. In practice, TCP stacks may have implementation variations or modern recovery algorithms that incorporate additional signals; when learning classic Fast Retransmit, use the definition and threshold stated above.

### Why Does the Receiver Send Duplicate ACKs?

When receiving a segment that does not start at the expected byte, TCP recognizes the data arrived out of order. Unable to advance the cumulative ACK past the gap, it resends an ACK for the first missing byte. That ACK reminds the sender that the receiver is still waiting for the same position.

Example:

| Event | Incoming Data | Next Byte Needed by Receiver | Returned ACK |
|---|---|---:|---:|
| Initial | Received up to byte 1999 | 2000 | `ACK=2000` |
| Next segment | Bytes 3000–3999 | 2000 | `ACK=2000` |
| Next segment | Bytes 4000–4999 | 2000 | `ACK=2000` |
| Next segment | Bytes 5000–5999 | 2000 | `ACK=2000` |

Three repeated ACKs following the initial ACK show that the receiver keeps seeing data arrive beyond position 2000 while the gap remains unfilled. This is the standard signal used to trigger Fast Retransmit.

## 3. How Does Fast Retransmit Work?

Fast Retransmit allows the sender to retransmit suspected lost data upon receiving enough duplicate ACKs, rather than waiting solely for RTO to expire. In classic TCP Reno, the standard threshold is **three duplicate ACKs** for the same ACK number.

High-level workflow:

1. The sender transmits multiple consecutive segments.
2. An intermediate segment is lost on the path.
3. Subsequent segments still reach the receiver, falling beyond a sequence number gap.
4. The receiver sends duplicate ACKs with the same ACK number, indicating the first missing byte.
5. When the sender receives the third duplicate ACK, it infers that the first unacknowledged segment was lost.
6. The sender immediately retransmits that segment without waiting for RTO.
7. Once the receiver has contiguous data, the cumulative ACK advances to acknowledge the filled range.

```text
Sender                                      Receiver
   |                                            |
   |  Segment A: SEQ=1000, 1000 bytes           |
   |------------------------------------------->|
   |                                            | receives A
   |  Segment B: SEQ=2000, 1000 bytes           |
   |------------------- X (lost)                |
   |                                            |
   |  Segment C: SEQ=3000, 1000 bytes           |
   |------------------------------------------->|
   |  <-----------------------------------------| ACK=2000 (dup 1)
   |                                            |
   |  Segment D: SEQ=4000, 1000 bytes           |
   |------------------------------------------->|
   |  <-----------------------------------------| ACK=2000 (dup 2)
   |                                            |
   |  Segment E: SEQ=5000, 1000 bytes           |
   |------------------------------------------->|
   |  <-----------------------------------------| ACK=2000 (dup 3)
   |                                            |
   |  Fast Retransmit: SEQ=2000                 |
   |------------------------------------------->|
   |                                            | receives B; data C-E
   |                                            | already buffered in order
   |  <-----------------------------------------| ACK=6000
   |                                            |
```

In this example, each segment carries 1,000 bytes. Segment B containing bytes 2000–2999 is lost. Because the receiver received A, it expects byte 2000. When C, D, and E arrive, it sends three duplicate ACKs equal to 2000. After B is retransmitted and successfully received, the receiver can assemble the contiguous byte range from 1000 to 5999 and send `ACK=6000`.

Segment counts, segment sizes, and ACK counts in an actual capture may differ from this example. Delayed ACKs, ACK aggregation, additional packet loss, or out-of-order arrivals can make observed sequences more complex.

## 4. Why Is the Threshold Typically Three Duplicate ACKs?

A single duplicate ACK is not enough to conclude a segment was lost. It can appear due to out-of-order packets or a duplicated ACK. Two duplicate ACKs can also result from a brief reordering event.

Three duplicate ACKs indicate the receiver has continued receiving multiple segments past the gap while still not receiving the first expected byte. This provides stronger evidence that the segment is missing in transit, so classic TCP Reno uses a threshold of three to trigger Fast Retransmit.

The threshold of three is a traditional TCP Reno algorithmic rule, not a universal law for every protocol or TCP stack. Modern recovery algorithms can combine SACK, arrival timing, RTT estimates, and other signals to detect loss.

### When There Are Not Enough Duplicate ACKs

If the lost segment is the last segment currently in flight, there may be no trailing segments arriving at the receiver. Without data arriving after the gap, the receiver has no reason to generate multiple duplicate ACKs. The sender may have to wait for a retransmission timeout to detect the data loss.

This is why Fast Retransmit works well when data follows the lost segment, but cannot replace RTO. TCP still needs a timer to recover when insufficient duplicate ACKs are generated or when return ACKs are lost.

## 5. Fast Retransmit and Fast Recovery

These two concepts often appear together, yet they serve distinct roles:

- **Fast Retransmit** decides to retransmit the suspected lost segment immediately upon reaching the duplicate ACK threshold.
- **Fast Recovery** adjusts how TCP continues sending and manages the congestion window after detecting packet loss, avoiding falling all the way back to slow start as happens after a timeout in classic Reno.

In classic TCP Reno, upon receiving the third duplicate ACK, the sender:

1. Computes `ssthresh` based on the amount of in-flight data (*FlightSize*), typically taking roughly half but no lower than a minimum bound based on MSS.
2. Retransmits the first unacknowledged segment.
3. Sets the congestion window (`cwnd`) into the fast recovery region, typically `ssthresh + 3 × MSS` to account for the three segments that the duplicate ACKs indicate have left the network and reached the receiver.
4. For each additional duplicate ACK during fast recovery, classic Reno can increase `cwnd` by one MSS and transmit additional data if allowed.
5. Upon receiving a new ACK that acknowledges the lost data and advances, TCP exits fast recovery and sets `cwnd` to `ssthresh` per the Reno algorithm.

Exact details depend on the TCP variant and active congestion control algorithm. NewReno handles partial ACKs during fast recovery differently from classic Reno; SACK-based recovery uses received block information to manage multiple lost segments more efficiently. The goal here is to separate the roles: Fast Retransmit resends data, while Fast Recovery regulates subsequent transmission after loss detection.

## 6. Distinguishing Fast Retransmit from Retransmission Timeout

TCP can detect data loss in multiple ways. Two foundational mechanisms are duplicate ACKs and RTO:

| Characteristic | Fast Retransmit | Retransmission Timeout (RTO) |
|---|---|---|
| Trigger signal | Typically three consecutive duplicate ACKs in classic Reno | ACK wait timer expires |
| Timing | Can occur before RTO expires | Occurs when no timely ACK is received |
| Requires trailing segments? | Usually requires segments after the gap to arrive and generate duplicate ACKs | Does not require trailing segments to arrive |
| Retransmitted data | Usually the first unacknowledged segment | Unacknowledged segment or range per TCP state |
| Congestion reaction | Enters fast recovery per the active algorithm | Usually reacts more conservatively, such as reducing `cwnd` and restarting per congestion control rules |

Fast Retransmit typically reduces recovery latency because it avoids waiting for RTO. However, if duplicate ACKs were caused by reordering, the sender may retransmit data that was not actually lost. When duplicate ACKs do not appear, RTO remains an essential fallback mechanism.

## 7. Duplicate ACKs Are Not Absolute Proof of Packet Loss

Duplicate ACKs usually suggest a data gap, but several other causes can produce the same observed pattern:

- **Packet reordering:** segments arrive out of order due to paths with different latencies, load balancing, or route changes. A segment is not lost, just arrives after newer segments.
- **ACK duplication:** an ACK is duplicated in the network or by an intermediate device. The sender may receive multiple ACKs with the same value without multiple new segments reaching the receiver.
- **Packet duplication:** a segment is duplicated; the receiver may respond with ACKs for the expected byte without receiving new data.
- **Incomplete capture:** the capture point missed a segment or ACK, causing the visible packet sequence not to reflect accurately what the TCP stack received.

If Fast Retransmit occurs while the original segment was merely delayed, the retransmission is called a **spurious retransmission**. TCP can handle duplicates using sequence numbers and receive state, but unnecessary retransmissions still waste bandwidth and can cause congestion control to react more aggressively than needed.

Therefore, when diagnosing, combine duplicate ACKs with packet timing, sequence ranges, SACK blocks if present, retransmissions, and captures at both ends. Never conclude with certainty that packet loss occurred just by seeing repeated ACKs.

## 8. The Role of SACK in Loss Recovery

With cumulative ACKs alone, the receiver only tells the sender the first missing byte. When data arrives out of order, the receiver can hold byte blocks beyond the gap, yet the ACK number remains stuck at the missing point.

**Selective Acknowledgment (SACK)** allows the receiver to additionally report data blocks already received outside the contiguous range acknowledged by the cumulative ACK. SACK helps the sender know which segments arrived and which ranges remain missing, especially when multiple segments are lost within the same transmission window.

For example, the receiver is expecting byte 2000, but has received ranges 3000–3999 and 5000–5999. The cumulative ACK may still be 2000. If SACK is negotiated, the ACK can include blocks describing the received ranges, helping the sender avoid unnecessary retransmissions and focus on the gaps.

SACK does not replace cumulative ACKs and does not change the meaning of sequence numbers. It supplements information about received blocks; the cumulative ACK still indicates the next byte of the contiguously acknowledged range.

## 9. Observing Fast Retransmit with Wireshark

Wireshark can help identify sequences of duplicate ACKs and retransmissions. Start the capture before establishing the connection or transmitting data in a lab environment to capture full context.

Useful display filters:

| Filter | Purpose |
|---|---|
| `tcp.analysis.duplicate_ack` | Shows ACKs Wireshark identifies as duplicate ACKs |
| `tcp.analysis.fast_retransmission` | Finds segments Wireshark identifies as Fast Retransmission |
| `tcp.analysis.retransmission` | Finds identified retransmissions |
| `tcp.analysis.out_of_order` | Finds segments Wireshark identifies as arriving out of order |
| `tcp.analysis.lost_segment` | Finds signs of a missing segment in the observed stream |
| `tcp.stream == 0` | Restricts view to a specific TCP stream; replace `0` with the stream number to inspect |
| `tcp.len > 0` | Shows only segments with TCP payload |

Analysis workflow:

1. Select a TCP stream and identify the data direction suspected of loss.
2. Record the sequence number and payload length of the segment preceding the gap.
3. Locate repeated ACKs with the same Acknowledgment Number in the reverse direction.
4. Count the duplicate ACKs chronologically; verify they share the same ACK number and are not advancing ACKs.
5. Locate the retransmitted segment whose sequence range matches the missing byte range.
6. Check whether the ACK after the retransmission advances past the gap.
7. If SACK is present, inspect the blocks to identify ranges already received outside the cumulative ACK.

Wireshark infers analysis labels from the packet capture and can misclassify events if the capture drops packets, is placed poorly, or involves offloading. A segment labeled `Fast Retransmission` is a clue for investigation, not standalone proof of the root cause.

## 10. Example of Analyzing a Duplicate ACK Sequence

Suppose the sender transmits segments, each carrying 1,000 bytes:

| Segment | Sequence Number | Byte Range | Outcome at Receiver |
|---|---:|---|---|
| A | 10000 | 10000–10999 | Arrived |
| B | 11000 | 11000–11999 | Lost |
| C | 12000 | 12000–12999 | Arrived, out of order |
| D | 13000 | 13000–13999 | Arrived, out of order |
| E | 14000 | 14000–14999 | Arrived, out of order |

After A, the receiver has contiguously received up to 10999 and sends `ACK=11000`. When C, D, and E arrive while B is still missing, the receiver continues sending `ACK=11000`.

| ACK | ACK Value | Meaning |
|---|---:|---|
| Initial ACK | 11000 | Expecting byte 11000 |
| Duplicate ACK 1 | 11000 | C arrived, but gap remains unfilled |
| Duplicate ACK 2 | 11000 | D arrived, but byte 11000 is still missing |
| Duplicate ACK 3 | 11000 | E arrived; sender has enough signals to meet Fast Retransmit threshold |

In classic Reno, after the third duplicate ACK, the sender retransmits the segment starting at sequence number 11000. When B arrives, the receiver already has C, D, and E buffered, so it can contiguously acknowledge up to byte 14999 with `ACK=15000`.

If B was not lost but merely delayed, C, D, and E could still generate duplicate ACKs. When the sender retransmits B before the original arrives, this can result in a spurious retransmission caused by reordering.

## 11. Practice Exercises

1. **Reading cumulative ACKs:** use a capture containing out-of-order segments. Record the ACK number before and after the gap is filled. Explain why the ACK remains stationary while subsequent segments continue arriving.
2. **Identifying three duplicate ACKs:** filter `tcp.analysis.duplicate_ack`, select a sequence sharing the same ACK number, and identify which data segment was likely missing.
3. **Finding Fast Retransmit:** filter `tcp.analysis.fast_retransmission`, and record the sequence number and payload length of the retransmitted segment. Correlate with the byte range awaited by the duplicate ACKs.
4. **Comparing with timeout:** find a capture with a retransmission after a long wait, or create a controlled lab to drop the last segment in flight. Observe the case where there are not enough trailing segments to generate three duplicate ACKs.
5. **Observing SACK:** in a connection with SACK negotiated, locate the SACK option in ACKs and note the blocks received outside the cumulative ACK.
6. **Investigating reordering:** use a capture or lab with out-of-order packets. Compare out-of-order, duplicate ACK, and retransmission labels; explain why duplicate ACKs do not always prove packet loss.

Only induce packet loss or capture traffic on machines and networks you are authorized to control. When recording your findings, clearly note the TCP stream, data direction, sequence range, and ACK number.

## 12. Common Misconceptions

- **"Every repeated ACK proves a packet was lost."** Incorrect. Reordering, packet duplication, or incomplete captures can also produce duplicate ACKs.
- **"ACK=2000 acknowledges that byte 2000 arrived."** Incorrect. ACK=2000 indicates byte 2000 is the next byte expected.
- **"Fast Retransmit waits for RTO to expire."** Incorrect. It uses duplicate ACKs as a signal to retransmit early; RTO is a different recovery mechanism.
- **"Just one duplicate ACK triggers retransmission."** Not in classic Reno. The Fast Retransmit threshold is typically three consecutive duplicate ACKs.
- **"Fast Retransmit and Fast Recovery are the same thing."** No. Fast Retransmit resends data; Fast Recovery adjusts the congestion window and subsequent transmission behavior.
- **"Fast Retransmit always detects every packet loss."** No. If no trailing segments arrive to generate duplicate ACKs, TCP may have to rely on RTO.
- **"SACK replaces cumulative ACK."** No. SACK adds received blocks; cumulative ACK still indicates the next byte of the contiguous range.
- **"Wireshark labeling Fast Retransmission is enough to know the cause."** No. You must inspect the original packet, capture point, reordering, offloading, and ACKs in both directions.

## 13. Mastery Check

Before moving to the next packet-loss recovery topic, verify you can answer:

- [ ] Which expected byte does a cumulative ACK represent?
- [ ] Why does the ACK number not increase when segments arrive after a gap?
- [ ] What is a duplicate ACK, and what conditions distinguish it from a new ACK?
- [ ] In classic TCP Reno, how many duplicate ACKs typically trigger Fast Retransmit?
- [ ] After three duplicate ACKs, which byte range does the sender retransmit?
- [ ] Why can out-of-order segments generate duplicate ACKs even without packet loss?
- [ ] How does Fast Retransmit differ from retransmission timeout in trigger signal and timing?
- [ ] Which part of recovery does Fast Recovery handle after loss is detected?
- [ ] What information does SACK add beyond cumulative ACKs?
- [ ] How do you use Wireshark to correlate a duplicate ACK sequence with a retransmitted segment?

You have mastered this topic when you can trace a sequence number gap, explain the duplicate ACKs, determine when Fast Retransmit triggers, and evaluate whether a retransmission resulted from packet loss or out-of-order delivery.

## Key Terms to Remember

| Term | Meaning |
|---|---|
| Cumulative ACK | An ACK acknowledging a contiguous byte range and indicating the next expected byte |
| Duplicate ACK | An ACK repeating the same acknowledgment point, typically because the receiver is still missing the first byte of a gap |
| Fast Retransmit | A mechanism to retransmit a suspected lost segment early based on duplicate ACKs |
| Fast Recovery | A mechanism to adjust the congestion window and continue transmitting after detecting packet loss |
| RTO | Retransmission timeout; a timer triggering retransmission when an ACK does not arrive in time |
| SACK | Selective Acknowledgment; reports received data blocks outside the cumulative ACK range |
| Reordering | Segments arriving in a different order than transmitted |
| Spurious retransmission | An unnecessary retransmission because the original data was merely delayed or had already arrived |
| FlightSize | The amount of data transmitted but not yet acknowledged |
| MSS | Maximum Segment Size; the maximum TCP payload size used in a segment as negotiated |
