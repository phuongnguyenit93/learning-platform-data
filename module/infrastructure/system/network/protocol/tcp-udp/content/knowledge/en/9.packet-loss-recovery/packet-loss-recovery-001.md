# Distinguishing Data Segment Loss from ACK Loss

TCP transmits data as a byte stream and uses ACKs to acknowledge bytes that have been received contiguously. On the wire, both **data-carrying TCP segments** and **ACK segments** can be lost. These two situations may look similar at first glance because the sender may have to retransmit, but their underlying mechanisms and observable symptoms differ.

When a data segment is lost, the receiver does not yet have a required byte range, so the cumulative ACK typically stalls at the first missing sequence number. When an ACK is lost, the data may have already arrived completely at the receiver; the sender simply has not received the acknowledgment. If the sender retransmits, the receiver recognizes that it already has that byte range, discards the duplicate portion, and resends the ACK. Distinguishing between these two cases helps you read packet captures accurately and avoid misdiagnosing the root cause from a single retransmission.

After this lesson, you will be able to:

- Distinguish a lost data segment from a lost ACK based on sequence numbers and acknowledgment numbers.
- Describe how the receiver reacts when receiving missing data, out-of-order data, or duplicate data.
- Explain cumulative ACK, duplicate ACK, retransmission timeout, and fast retransmit in both scenarios.
- Understand why losing an ACK does not necessarily lead to data retransmission.
- Use Wireshark or `tcpdump` to correlate both directions of a TCP stream.
- Recognize the limitations of packet captures when observing only a single point along the path.

## 1. Two Types of Segments That Can Be Lost

### 1.1. Lost Data Segment

A TCP data segment carries a byte range of the stream. The sequence number identifies the first byte, while the payload length determines how many bytes the segment occupies. If the segment is lost before reaching the receiver, the receiver cannot deliver that byte range into the contiguous data stream.

For example, the sender transmits three segments:

```text
Seq=1000, Len=500   bytes 1000-1499
Seq=1500, Len=500   bytes 1500-1999
Seq=2000, Len=500   bytes 2000-2499
```

If the second segment is lost while the third segment arrives, the receiver has bytes 1000–1499 and 2000–2499, but is still missing 1500–1999. The cumulative ACK remains `1500`, which is the next expected byte.

### 1.2. Lost ACK

An ACK is control information indicating how far the receiver has received data contiguously. An ACK can be sent standalone or piggybacked on data flowing in the reverse direction. If an ACK is lost, that does not mean the data was lost.

For example, the sender transmits `Seq=1000, Len=500`. The receiver receives it completely and generates `ACK 1500`, but the ACK never reaches the sender. The receiver already has the data; only the acknowledgment information was lost on the return path.

If the sender does not receive a subsequent covering ACK, its RTO may expire and it may retransmit the same byte range `1000–1499`. The receiver recognizes this as duplicate data, does not deliver the bytes a second time to the application, and resends `ACK 1500`.

### 1.3. High-Level Comparison

| Aspect | Lost Data Segment | Lost ACK |
|---|---|---|
| What is lost on the path? | A byte range never reaches the receiver | Acknowledgment information does not reach the sender |
| Does the receiver already have the corresponding data? | Missing the lost range; may already have subsequent ranges | Usually has already received the full byte range acknowledged by the ACK |
| Cumulative ACK | Stalls at the first missing byte | The receiver already sent an advancing ACK, but the sender has not seen it |
| Can the sender retransmit? | Yes, after loss signals or RTO | Possibly, if no replacement ACK arrives before RTO |
| Receiver handling when retransmission arrives | Accepts the missing byte range and continues reassembling the stream | Detects duplicate data, discards the duplicate portion, and re-ACKs |

The key distinction lies in the data state at the receiver, not merely whether the sender retransmits.

## 2. When a Data Segment Is Lost

### 2.1. Example of Losing a Segment Mid-Stream

Suppose the sender transmits data in the following order:

```text
Sender -> Receiver
  Seq=1000, Len=500   (bytes 1000-1499)
  Seq=1500, Len=500   (bytes 1500-1999)  <-- lost
  Seq=2000, Len=500   (bytes 2000-2499)
```

The receiver receives the first segment and sends `ACK=1500`. The second segment does not arrive. When the third segment arrives, the receiver can buffer the out-of-order data, but cannot advance the contiguous stream past the gap. The cumulative ACK continues to be `1500`.

```text
Sender                                      Receiver
  |                                             |
  |---- Seq=1000, Len=500 --------------------->|
  |<--- ACK=1500 -------------------------------|
  |                                             |
  |---- Seq=1500, Len=500 ----X  (lost)         |
  |                                             |
  |---- Seq=2000, Len=500 --------------------->| buffered out-of-order
  |<--- ACK=1500 -------------------------------| still missing byte 1500
  |                                             |
```

### 2.2. Duplicate ACKs Signaling a Gap

When the receiver receives a segment with a sequence number higher than the next expected byte, it can resend an ACK with the same value. These repeated ACKs are **duplicate ACKs**.

The sender can use duplicate ACKs as a signal that an intermediate data range has been lost. In the classic fast retransmit algorithm, after receiving a sufficient number of consecutive duplicate ACKs (typically three), the sender can retransmit the suspected lost range without waiting for RTO.

A single duplicate ACK should not be treated as conclusive proof of data loss. Segments may simply arrive out of order, or a packet capture may have failed to record some segments. Modern recovery algorithms may also use SACK, RACK, arrival timing, and other signals.

### 2.3. Sender Retransmits the Missing Byte Range

Upon detecting data loss via fast retransmit or RTO, the sender resends the missing byte range with its corresponding sequence number. For example:

```text
Sender -> Receiver: Seq=1500, Len=500  (retransmission)
```

If the receiver already buffered bytes 2000–2499 out of order, after receiving bytes 1500–1999, it can merge the ranges into a contiguous stream and send an ACK advancing to `2500`.

If SACK has been negotiated, the receiver can report in advance that the 2000–2499 range has arrived even while the cumulative ACK remains 1500. This helps the sender focus on retransmitting only the missing range.

### 2.4. Receiver Does Not Deliver Out-of-Order Data to the Application

TCP guarantees that the byte stream is delivered to the application in order. Data arriving after a gap can be held in the receive buffer, but is not delivered past the missing byte. Once the gap is filled, TCP can push the entire contiguous range up to the receive stream.

Therefore, the application usually does not observe that "the third segment arrived before the second segment." It only sees an in-order byte stream, or waits until the missing range is recovered.

## 3. When an ACK Is Lost

### 3.1. Data Arrived, ACK Did Not

Suppose the sender transmits a segment:

```text
Sender -> Receiver: Seq=1000, Len=500
Receiver -> Sender: ACK=1500   (ACK lost on return path)
```

The receiver has received bytes 1000–1499 and can deliver them to the application in order. The sender has not received `ACK=1500`, so the acknowledgment state at the sender has not advanced.

If the sender continues sending more data and the receiver receives it, the next cumulative ACK can acknowledge the earlier range as well. In that case, the sender may not need to retransmit the original segment.

### 3.2. A Subsequent ACK Can Cover the Lost ACK

TCP ACKs are normally cumulative. Suppose `ACK 1500` is lost, but the sender sends the next byte range 1500–1999 and the receiver receives it. The receiver can send `ACK=2000`. When the sender receives `ACK=2000`, this ACK contiguously acknowledges all bytes 1000–1999; the sender no longer needs a separate ACK for the 1000–1499 range.

```text
Sender                                      Receiver
  |                                             |
  |---- Seq=1000, Len=500 --------------------->|
  |<--- ACK=1500 -----------X (ACK lost)        |
  |                                             |
  |---- Seq=1500, Len=500 --------------------->|
  |<--- ACK=2000 -------------------------------|
  |                                             |
  |  ACK=2000 acknowledges bytes 1000-1999      |
```

This is why losing a single ACK does not necessarily reduce throughput or trigger a retransmission. If another advancing ACK reaches the sender in time, the lost acknowledgment information is superseded.

### 3.3. If No Covering ACK Arrives

If the sender sends no further data and the sole ACK is lost, the sender may not receive any advancing ACK for the outstanding data range. When the retransmission timer expires, the sender may resend the unacknowledged byte range.

Because the receiver already has that byte range, it recognizes this as duplicate data. TCP does not deliver duplicate bytes to the application again; the receiver typically sends its current ACK to re-inform the sender that the data range has been received.

```text
Sender                                      Receiver
  |                                             |
  |---- Seq=1000, Len=500 --------------------->| receives bytes 1000-1499
  |<--- ACK=1500 -----------X (ACK lost)        |
  |                                             |
  |       ... waits for RTO ...                 |
  |                                             |
  |---- Seq=1000, Len=500 --------------------->| duplicate data
  |<--- ACK=1500 -------------------------------| re-ACKs
  |                                             |
```

The sender receives `ACK 1500` and marks that byte range as acknowledged. Retransmission in this case is redundant from the application data perspective, but it recovers acknowledgment state when the initial ACK was lost.

### 3.4. ACKs Are Not ACKed Like Normal Data

A pure ACK carrying no payload, SYN, or FIN typically consumes no sequence numbers. TCP does not send another ACK solely to acknowledge a pure ACK. If an ACK is lost, the sender either receives a newer cumulative ACK from subsequent data or retransmits unacknowledged data when RTO expires.

If an ACK is piggybacked on a segment carrying reverse-direction data, that segment still has its own sequence number and payload. Losing a piggybacked segment can simultaneously lose both that direction's data and the carried ACK information. When analyzing, inspect both directions and payload lengths rather than assuming every ACK is a standalone ACK packet.

## 4. Comparing Both Scenarios Using Sequence and ACK Numbers

### 4.1. The Same Retransmission Can Have Two Different Causes

Suppose a capture at the sender shows:

```text
Seq=1000, Len=500
... wait for some period ...
Seq=1000, Len=500   (retransmission)
```

From these two packets alone, you cannot yet be certain whether the first segment was lost or the return ACK was lost. There are at least two scenarios:

- **Scenario A:** the first segment never reached the receiver; the receiver could not ACK that byte range. The sender retransmits, and this time the segment arrives.
- **Scenario B:** the first segment reached the receiver; the ACK was lost; the sender retransmits due to RTO expiration. The receiver discards the duplicate data and re-ACKs.

To distinguish them, you need visibility at the receiving side or captures in both directions at appropriate vantage points.

### 4.2. Indicators If Both Directions Are Captured at the Receiver

| Observation at the Receiver Side | High Likelihood |
|---|---|
| First transmission not seen; later see retransmission and advancing ACK | The initial data segment was likely lost before the capture point/receiver. |
| First transmission seen and ACK sent; later see the same byte range arrive again and re-ACKed | The first ACK was likely lost on the return path to the sender. |
| First and subsequent segments seen, but cumulative ACK stalls at a sequence number; trailing SACK blocks present | There is a data gap, pointing toward segment loss or out-of-order delivery. |
| Advancing ACK seen, yet sender still retransmits the already-ACKed range | Could be a spurious retransmission, unsynchronized capture, ACK arriving too late at the sender, or incomplete observation state. |

"Not seeing" a packet in a capture does not automatically prove the packet was dropped on the network. A packet may be absent from a capture due to wrong interface selection, capture filters, capture drops, NIC offloading, or taking a different path.

### 4.3. Signals at the Sender Side

The sender usually only knows which bytes have been acknowledged. If no ACK arrives, the sender cannot directly tell whether the receiver has received the data or not. The sender can infer data loss from duplicate ACKs, SACK, or timeouts, but both ACK loss and data loss can prevent the sender from seeing an advancing ACK.

This is an important property of the protocol: the sender cannot perfectly distinguish every case solely from the absence of an ACK. TCP prioritizes reliable recovery; in some cases, it accepts redundant retransmissions to ensure the data is eventually acknowledged.

## 5. RTO, Fast Retransmit, and Delayed ACK

### 5.1. Retransmission Timeout (RTO)

RTO is the timer for unacknowledged data. TCP estimates RTT and RTT variance to compute an appropriate wait duration. If no advancing ACK arrives before RTO expires, the sender can retransmit the unacknowledged data.

RTO does not prove that a data segment was lost. An RTO can occur because:

- The data segment was lost.
- The ACK was lost.
- Either the ACK or the data experienced heavy delay due to queueing, routing, or network load.
- The receiver or sender was slow to process packets.
- The packet capture missed part of the stream, causing the analyst not to see the arriving ACK.

TCP typically increases the wait duration after consecutive timeouts (exponential backoff) to avoid continuing to add load to a troubled path. The exact RTO calculation depends on the implemented TCP algorithm and standard.

### 5.2. Fast Retransmit

Classic fast retransmit uses a series of duplicate ACKs as a signal that the receiver has received subsequent data while still missing an earlier byte range. Upon reaching the commonly used threshold of three duplicate ACKs, the sender can retransmit the suspected lost segment before RTO expires.

A single lost ACK typically does not generate a duplicate ACK stream at the sender because duplicate ACKs are sent from the receiver to the sender when the receiver receives additional out-of-order data. However, if multiple ACKs or data segments are lost or reordered, the entire stream should be read rather than applying a simplistic rule.

Newer loss recovery algorithms can use SACK, RACK, or timing information to detect data loss. Thus, "three duplicate ACKs" is a useful classic model to learn, not the sole rule used by every modern TCP stack.

### 5.3. Delayed ACK and Delayed Arrival of ACKs

A receiver may briefly delay an ACK to coalesce acknowledgments for multiple segments or piggyback the ACK onto reverse-direction data. Delayed ACK does not mean the ACK was lost.

If an analyst observes only a brief quiet period after data arrives, that is not sufficient to conclude the ACK was lost. You must consider actual elapsed time, the operating system's delayed ACK behavior, reverse-direction data, and the sender's RTO.

## 6. Impact on Applications and Performance

### 6.1. Data Segment Loss

When a data segment is lost, the receiver cannot deliver a contiguous byte stream past the gap. An application reading the TCP stream may have to wait until the missing range is retransmitted. If many subsequent segments have already arrived, they can occupy the out-of-order receive buffer.

Data loss can also trigger congestion control mechanisms. TCP typically reduces its sending rate when inferring network congestion, because retransmitting adds load that could worsen congestion.

### 6.2. ACK Loss

ACK loss does not cause the receiver to lose data it has already received. The receiving application may have already read those bytes; the sender simply does not yet know delivery completed. If a later ACK advances past the range, the connection continues normally. If no covering ACK arrives, the sender may perform a redundant retransmission after RTO.

Redundant retransmissions consume bandwidth and may cause the sender to temporarily reduce its sending rate depending on the loss detection algorithm. However, the receiver discards duplicate bytes, so the application does not receive the same data twice over a normal TCP stream.

### 6.3. ACK Loss Can Reduce ACK Clocking Efficiency

ACKs let the sender know data has left the unacknowledged state and pace subsequent transmissions. If ACKs are lost or delayed, the sender may receive fewer signals to continue sending, reducing the effectiveness of the ACK clock. The impact depends on how many ACKs are lost, the amount of in-flight data, the send window, and the congestion control algorithm.

ACK loss should not be equated with data loss from the receiver's perspective, though both can reduce observed sender throughput in certain situations.

## 7. Diagnostics with Wireshark and tcpdump

### 7.1. Where to Capture?

To distinguish data loss from ACK loss, capture placement is critical. Ideally, capture simultaneously at both sender and receiver, or on both sides of the suspected network segment. Time synchronization between hosts helps compare timestamps, though clock skew and asymmetric paths still require attention.

If you capture only at the sender, you can see segments sent and retransmitted, but cannot tell whether the receiver received the first transmission. If you capture only at the receiver, you can see duplicate data and generated ACKs, but cannot tell whether the ACKs reached the sender.

### 7.2. Fields to Monitor

- **Sequence Number:** identifies the byte range occupied by a data segment.
- **TCP Segment Len:** the number of TCP payload bytes in the segment.
- **Acknowledgment Number:** the next byte the ACK sender expects from the peer.
- **SACK blocks:** out-of-order byte ranges already received, if SACK was negotiated.
- **Time delta:** elapsed time between initial transmission, ACK, and retransmission.
- **TCP analysis flags:** labels such as retransmission, fast retransmission, duplicate ACK, or out-of-order inferred by Wireshark.

### 7.3. Useful Display Filters

```text
tcp.stream eq 0
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.ack_lost_segment
tcp.analysis.out_of_order
tcp.flags.ack == 1
```

Replace `0` with the actual stream number. Filter names and analysis labels may vary across Wireshark versions. `tcp.analysis.ack_lost_segment` is an analysis heuristic, not absolute proof that an ACK was lost on the network.

### 7.4. Workflow for Inspecting a Retransmission

1. Select the right TCP stream and identify the sender → receiver direction.
2. Record the sequence number and payload length of the retransmitted segment.
3. Locate the initial transmission covering the same sequence range in the capture.
4. Check whether the receiver received the initial transmission, if a receiver-side capture is available.
5. Observe ACKs from the receiver: does the ACK stall at the first missing byte, or has it already advanced past the data range?
6. If the initial ACK was transmitted, check the sender-side capture to see whether the ACK arrived.
7. Measure the time delta between the initial transmission and the retransmission to determine whether RTO or fast retransmit is more likely.
8. Check for duplicate ACKs, SACK, out-of-order packets, capture drops, and NIC offloading.
9. Only conclude data loss or ACK loss when there is sufficient evidence across the relevant directions.

### 7.5. Example Symptom Interpretation

| Capture Symptom | Interpretation to Consider |
|---|---|
| Receiver receives `Seq=1000`, then sends `ACK 1500`; sender does not see the ACK and retransmits `Seq=1000` after RTO | The ACK may have been lost on the return path. Verify using captures near both receiver and sender. |
| Receiver does not see `Seq=1500`; sees `Seq=2000`, sends multiple `ACK 1500`; later receives retransmitted `Seq=1500` | Data segment `1500–1999` was likely lost or delayed. |
| Sender receives an ACK advancing to `2000` yet still retransmits `Seq=1000` afterward | Possible spurious retransmission, incomplete capture, or the ACK arrived after the timer/retransmit action had already fired. |
| Only a delayed ACK is seen with no retransmission | Could be delayed ACK, piggybacked ACK, or return-path latency; insufficient to conclude ACK loss. |

## 8. Hands-On Examples with Two Scenarios

### 8.1. Scenario A: Data Segment Loss

Suppose the sender transmits:

```text
Seq=4000, Len=400   (4000-4399)
Seq=4400, Len=400   (4400-4799)  <-- lost
Seq=4800, Len=400   (4800-5199)
```

The receiver receives the first segment and sends `ACK=4400`. When the third segment arrives, the receiver still sends `ACK=4400` because the 4400–4799 range is missing. The sender receives duplicate ACKs or hits RTO and retransmits `Seq=4400, Len=400`. Once the missing range arrives, the receiver can send `ACK 5200`.

Key takeaway: the ACK stalls at 4400 because the receiver does not yet have byte 4400, not because it failed to receive packet number 2.

### 8.2. Scenario B: ACK Loss

The sender transmits `Seq=4000, Len=400`. The receiver receives bytes 4000–4399 completely and sends `ACK=4400`, but the ACK is lost. With no subsequent data to generate a new cumulative ACK, the sender may hit RTO and retransmit `Seq=4000, Len=400`.

The receiver sees it already has bytes 4000–4399 and does not deliver the data to the application again. It resends `ACK=4400`. The sender receives this ACK and marks the data range as acknowledged.

Key takeaway: the receiver had already received the bytes before the retransmission arrived. The retransmission only helps the sender obtain acknowledgment, without adding new bytes to the application stream.

## 9. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| A retransmission means the initial data segment was definitely lost | The ACK may have been lost or delayed; the sender can retransmit even when the receiver already has the data. |
| An ACK not arriving means the receiver did not receive the data | The receiver may have already received and processed the bytes; only the return-path ACK was lost. |
| Duplicate ACKs always prove segment loss | Data may arrive out of order; inspect SACK, sequence ranges, and multi-point captures. |
| Every lost ACK causes a retransmission | A subsequent cumulative ACK can acknowledge the earlier bytes as well. |
| The receiver delivers duplicate data to the application twice | TCP deduplicates bytes in the stream and preserves byte uniqueness and ordering for the application. |
| A pure ACK is acknowledged by another ACK | Pure ACKs typically consume no sequence numbers and are not separately ACKed. |
| An RTO proves the network dropped a packet | An RTO can also result from high latency, ACK loss, or slow processing at the sender/receiver. |
| A capture not showing a segment means the segment was lost on the network | Could be capture drops, wrong interface, offloading, or an unobserved path. |

## 10. Self-Check

**Scenario 1:** The sender transmits `Seq=1000, Len=500`. The receiver receives the data and sends `ACK=1500`, but the ACK is lost. The sender retransmits the same byte range. What should the receiver do?

**Hint:** The receiver identifies the 1000–1499 range as duplicate data, does not deliver it again to the application, and resends its current `ACK 1500`.

**Scenario 2:** The sender transmits three consecutive segments; the second segment is lost while the third segment reaches the receiver. What value will the cumulative ACK typically have if the first segment was received?

**Hint:** The ACK stalls at the first sequence number of the missing range, which is the starting sequence number of the second segment.

**Scenario 3:** One ACK is lost, but the sender transmits more data and receives `ACK=3000`. Why might the sender not need to retransmit the earlier segment?

**Hint:** Cumulative `ACK 3000` acknowledges all contiguous bytes prior to 3000, including the range acknowledged by the lost ACK.

**Scenario 4:** A capture at the sender shows a retransmission after RTO. Can you conclude the first segment was lost?

**Hint:** Not yet. The ACK could have been lost or delayed. You need a capture at the receiver to determine whether the initial transmission arrived and whether the ACK was generated/transmitted back.

**Scenario 5:** The receiver sends multiple duplicate ACKs with the same value. What possibilities must be considered?

**Hint:** Either a data range was lost, or segments arrived out of order. Check SACK blocks, sequence numbers, timing, and captures at both ends before concluding.

## Conclusion

Data segment loss creates a byte gap at the receiver; the cumulative ACK stalls at the first missing byte, and the sender must recover that range. ACK loss occurs after the data may have already arrived completely; unaware of this, the sender may retransmit if no covering ACK arrives before RTO. The receiver discards duplicate data and re-ACKs, keeping the application stream strictly in order. To accurately distinguish these two scenarios, correlate sequence numbers, ACKs, SACKs, retransmission timing, and captures from both directions rather than inferring from a single retransmitted packet.
