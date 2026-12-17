# Delayed ACK Timer

TCP uses ACKs to inform the sender which bytes have been received contiguously. Sending a separate ACK for every single segment can significantly increase control packet overhead, especially for applications transmitting many small segments. **Delayed ACK** allows the receiver to wait a short period before sending an ACK, hoping to acknowledge additional data or piggyback the ACK onto a data segment sent in the reverse direction.

This waiting period is managed by the **Delayed ACK Timer**. If the next segment arrives before the timer expires, the receiver can acknowledge multiple bytes in a single ACK. If no suitable data arrives in time, the timer expires and TCP sends the ACK so the sender does not wait indefinitely. Delayed ACK is a TCP optimization; it does not change the meaning of cumulative ACKs and is not a retransmission timeout.

After this lesson, you can:

- Explain the goal of delayed ACK and why TCP does not necessarily ACK every segment.
- Describe when the receiver sends an ACK immediately, when it may wait, and what happens when the timer expires.
- Understand the rule of ACKing at least every two full-sized data segments and the delay limit in TCP specifications.
- Distinguish delayed ACK from RTO, persist timer, and keepalive timer.
- Explain ACK piggybacking, the ACK clock, and the interaction between delayed ACK and Nagle's algorithm.
- Read segment/ACK sequences in Wireshark to determine whether latency is related to delayed ACK.

## 1. How does an ACK acknowledge data?

TCP numbers bytes in the stream. The Acknowledgment Number field indicates the next sequence number that the ACK sender is expecting from its peer. For example, `ACK=5001` normally confirms that the receiver has contiguously received all bytes before 5001 and is waiting for byte 5001.

ACKs are normally **cumulative ACKs**. If the receiver receives two consecutive segments, it can acknowledge both with a single ACK. There is no requirement that every data segment must always have its own separate ACK.

Example:

```text
Sender                                      Receiver
  |                                            |
  |  Segment A: SEQ=1000, 1000 bytes           |
  |------------------------------------------->|
  |  Segment B: SEQ=2000, 1000 bytes           |
  |------------------------------------------->|
  |                                            |
  |  ACK=3000                                  |
  |<-------------------------------------------|
  |                                            |
```

A single ACK of 3000 acknowledges the contiguous byte range from 1000 to 2999. The receiver does not need to send `ACK=2000` and then `ACK=3000` separately if it can acknowledge both segments with one ACK.

An ACK does not confirm that the application has read or processed the data. It confirms reception state at the TCP layer. Reducing ACK count saves bandwidth and processing effort, provided the sender still receives acknowledgments promptly enough to sustain data transfer and loss recovery.

## 2. What is Delayed ACK?

When TCP receives in-order data, it may choose not to send an ACK immediately. Instead, the receiver starts or maintains a short delay to wait for more data. If the next segment arrives within that window, the receiver can send one ACK covering multiple segments at once.

Key benefits:

- **Fewer ACKs:** one ACK can acknowledge multiple consecutive segments.
- **Fewer control packets:** fewer ACK-only segments reduce overhead on the link and at endpoints.
- **Piggybacking:** if the receiver has data to send in the reverse direction, the ACK can be placed in the header of that data segment.
- **Processing efficiency:** reduces per-packet processing in suitable data flows.

In trade-off, the sender may wait slightly longer for an ACK. Therefore, TCP must cap the delay time and has cases where the receiver sends an ACK immediately without waiting for the timer.

Delayed ACK is receiver-side behavior. It does not mean the sender is intentionally holding back unsent data, nor does it mean the receiver is congested or failing to read from the socket.

## 3. When does the receiver send an ACK immediately?

Delayed ACK applies only in suitable situations. TCP generally needs to respond promptly when there are signs of non-contiguous data or when an ACK is important for transmission progress.

Cases that commonly trigger an immediate or early ACK include:

- **Out-of-order segment arrives:** the receiver encounters a sequence number gap and normally sends a duplicate ACK to report the first missing byte.
- **Segment fills a gap:** new data advances the contiguous byte region after prior out-of-order data; a new ACK may be sent immediately to report progress.
- **Second consecutive segment arrives before the timer expires:** the receiver may ACK both segments rather than waiting further.
- **Timer expires:** the receiver sends the pending ACK so the sender receives acknowledgment.
- **Control situations requiring prompt feedback:** exact behavior depends on TCP state, ACK algorithm, and OS implementation.

Some implementations also feature a *quick ACK* mode or adapt ACK strategy based on connection state. Therefore, when analyzing packet captures, do not assume every operating system uses the exact same fixed delay.

### Example: two segments arriving in order

Suppose the receiver is expecting `SEQ=1000`. The first segment carrying 1000 bytes arrives:

```text
T0: Segment A arrives, SEQ=1000, LEN=1000
    Receiver has received up to byte 1999.
    ACK may be delayed for a short interval.

T1: Segment B arrives, SEQ=2000, LEN=1000 (before timer expires)
    Receiver has contiguously received up to byte 2999.
    Receiver sends ACK=3000.
```

One ACK acknowledges two segments. If B does not arrive before the deadline, the receiver sends ACK=2000 when the timer expires instead of waiting forever.

### Example: segment arriving out of order

Suppose the receiver is expecting byte 1000, but a segment starting at 2000 arrives first. The receiver cannot advance its contiguous acknowledgment past the gap. It typically sends a duplicate ACK with `ACK=1000` to report that byte 1000 is still expected.

In this situation, the receiver should not delay the ACK as if data had arrived normally in order. Duplicate ACKs signal the gap to the sender; multiple duplicate ACKs can trigger Fast Retransmit.

## 4. ACK delay rules in TCP

TCP specifications require the receiver not to delay ACKs for too long. The traditional rule in RFC 1122 and subsequent TCP specifications states:

- The receiver should send an ACK for at least every two consecutive full-sized data segments received.
- An ACK should not be delayed more than 500 ms.

This is a specification bound, not a claim that every TCP stack sets its timer to exactly 500 ms. Many implementations use significantly shorter intervals and may adapt them based on RTT, load, traffic pattern, or ACK algorithm.

The "every two full-sized segments" rule prevents the sender from waiting too long for ACKs while transmitting a stream of segments. If the receiver gets two consecutive full-sized segments, it can send one ACK for both. For a single segment, the receiver can wait briefly to see if a following segment or reverse-direction data arrives to piggyback the ACK.

Do not interpret this rule as "an ACK is always sent after exactly two segments" or "the timer is always 500 ms." Stacks may ACK sooner, vary the ACK ratio, or apply custom algorithms as long as protocol requirements are met.

## 5. How the Delayed ACK Timer operates over a timeline

The Delayed ACK Timer is typically started when the receiver decides to delay an ACK for received data. If a qualifying event occurs before expiration, the receiver can send the ACK and cancel the timer. Otherwise, the timer expires and the receiver transmits the pending ACK.

```text
First segment arrives
       |
       v
Receiver updates RCV.NXT
       |
       v
Start / maintain delayed ACK timer
       |
       +------------------------------+
       |                              |
       v                              v
Next segment arrives              Timer expires with
before deadline                   no qualifying event
       |                              |
       v                              v
ACK acknowledges new              Send pending ACK
contiguous byte range             and end wait
       |                              |
       +---------------+--------------+
                       v
                 ACK is sent
```

Details such as whether the timer is restarted, whether the ACK is piggybacked on reverse-direction data, or whether an ACK is sent early due to another condition depend on the TCP stack. The diagram illustrates the general principle: never hold ACKs indefinitely and do not require per-segment ACKs in all cases.

### Timeline example with a single segment

Suppose an application sends one 1000-byte segment and then temporarily pauses sending:

| Time | Event | Receiver behavior |
|---|---|---|
| `t0` | Segment arrives in order | Updates receive state and may delay ACK |
| `t0 + a few ms` | No next segment yet | Continues waiting within timer bound |
| Before deadline | No suitable data to piggyback | Does not need to send ACK just because a tiny time elapsed |
| Deadline | Delayed ACK Timer expires | Sends ACK for next expected byte |

"A few ms" is merely an illustration of time; it is not a standard timer value. Actual values must be measured on the running operating system and version.

## 6. ACK piggybacking and ACK-only segments

TCP is full-duplex. While the receiver is waiting to send an ACK for data from A to B, B may also have data to send to A. When appropriate, B can place the Acknowledgment Number in the header of the reverse-direction data segment. This is called **ACK piggybacking**.

```text
Host A                                     Host B
  |                                          |
  |  DATA, SEQ=1000                          |
  |----------------------------------------->|
  |                                          |
  |  DATA + ACK, SEQ=5000, ACK=2000          |
  |<-----------------------------------------|
  |                                          |
```

The segment from B carries both B → A data and acknowledges A → B data. If no suitable reverse-direction data is available before the timer expires, B must send an ACK-only segment.

An ACK-only segment does not need to be ACKed back by the peer just because it carries an ACK; if an ACK-only segment forced another ACK-only segment, the two ends would create a pointless ACK loop. ACKs are typically piggybacked when data is available, or sent separately when needed.

Piggybacking does not mean an ACK can be delayed indefinitely waiting for reverse-direction data. The delayed ACK timer sets a limit on waiting.

## 7. Delayed ACK and the ACK clock

A TCP sender uses incoming ACKs as part of its data-transmission pacing, often called the **ACK clock**. When an ACK confirms data has left the network and the receive/congestion windows allow, the sender can transmit additional data.

Delayed ACK reduces the number of returning ACKs. This usually causes no issue when the sender is transmitting many consecutive segments, because ACKs still arrive frequently enough to update windows and sustain sending pace. However, in small or interactive flows, waiting for an ACK can increase the completion time of an operation.

ACK clocking does not mean the sender must transmit one segment strictly after every ACK. Congestion control, pacing, receive window, the application, and loss-recovery algorithms jointly determine send timing. Delayed ACK is only one factor affecting ACK feedback from the receiver.

## 8. Interaction between Delayed ACK and Nagle's Algorithm

A common cause of interactive latency is the combination of **Nagle's algorithm** on the sending side and delayed ACK on the receiving side.

Nagle's algorithm restricts sending multiple very small TCP segments while previously sent data remains unacknowledged. Instead of emitting every byte or tiny write immediately, the sender may buffer subsequent small writes until an ACK returns or enough data accumulates to form a larger segment under the algorithm's condition.

Meanwhile, delayed ACK at the receiver can wait a short interval before ACKing a single segment. When both mechanisms interact, the following sequence can occur:

1. Sender application writes a small amount of data; TCP sends the first small segment.
2. Application writes another small amount while the first segment is still unacknowledged.
3. Nagle holds the subsequent small data at the sender.
4. Receiver receives the first segment and delays the ACK briefly.
5. Sender has not received the ACK, so it does not send the buffered small data; receiver has no new data arriving to trigger an early ACK.
6. When the delayed ACK timer expires, the ACK is sent; the sender receives the ACK and can transmit the waiting data.

The result can be a noticeable stall in interactive applications, even with zero packet loss. Actual latency depends on timers, RTT, how the application writes data, and the TCP stack; do not assume it is always 200 ms or 500 ms.

### Ways to reduce application latency

- **Coalesce writes at the application layer:** build messages of reasonable size and send them in a single write when possible.
- **Design clear framing:** avoid many tiny writes if the application protocol can batch data.
- **Consider `TCP_NODELAY`:** this option disables Nagle on the socket, allowing small data to be sent without waiting for an ACK under Nagle's rules. It does not disable delayed ACK on the peer and can increase the number of small segments.
- **Measure before changing:** confirm the latency actually comes from Nagle/delayed ACK interaction rather than RTT, application logic, scheduling, or congestion.

Do not enable `TCP_NODELAY` on every socket by default. For bulk transfers or applications that already batch writes properly, Nagle can reduce overhead without noticeable issues.

## 9. Distinguishing Delayed ACK Timer from other TCP timers

TCP has multiple timers serving different goals. They are not interchangeable.

| Timer | Role | Side/condition typically involved |
|---|---|---|
| Delayed ACK Timer | Caps how long the receiver delays an ACK for received data | Receiver has just received data and did not ACK immediately |
| Retransmission Timer (RTO) | Detects unacknowledged data or control segments within a wait interval | Sender has outstanding data/segments needing acknowledgment |
| Persist Timer | Prevents deadlock when peer advertises a zero window and a window update might be lost | Sender is blocked by a zero receive window |
| Keepalive Timer | Checks whether peer is still responsive after idle time, if enabled | Socket has keepalive enabled and no traffic for configured period |
| TIME-WAIT Timer | Retains state after closing a connection to handle old segments and final FIN retransmissions | Endpoint enters TIME-WAIT after TCP closure |

The Delayed ACK timer runs on the receiving side to decide when to send an ACK. RTO runs on the sending side to decide when to retransmit if an ACK does not arrive. Confusing the two timers can cause you to misdiagnose a delayed ACK as packet loss or vice versa.

## 10. Observing Delayed ACK in Wireshark

Wireshark does not always display a dedicated field named "Delayed ACK Timer," because the timer is internal TCP stack state. You can infer delayed ACK behavior by comparing segment arrival times with ACK send times.

Useful display filters:

| Filter | Purpose |
|---|---|
| `tcp` | Display TCP segments |
| `tcp.len > 0` | Display only segments with TCP payload |
| `tcp.flags.ack == 1 && tcp.len == 0` | Find ACK-only segments |
| `tcp.analysis.duplicate_ack` | Find duplicate ACKs, often tied to out-of-order data or gaps |
| `tcp.analysis.retransmission` | Find retransmissions identified by Wireshark |
| `tcp.stream == 0` | Restrict to a single TCP stream; replace `0` with the stream to inspect |

Analysis workflow:

1. Capture at the receiver or a network point close to the receiver to see when segments arrive and ACKs leave.
2. Select a data direction with in-order segments.
3. Record timestamps, Sequence Numbers, payload lengths, and ACK numbers of consecutive segments.
4. Check whether the receiver sends one ACK after two segments.
5. For a single segment, measure the time from receipt to ACK emission.
6. Check whether the ACK is piggybacked onto a reverse-direction data segment.
7. Repeat the measurement multiple times and under varying load conditions.

A late ACK in a capture is not enough to prove the delayed ACK timer caused it. The capture might have been taken at the sender, where timestamps reflect when packets arrive at the sender; the ACK could have been delayed on the return path. To measure how long the receiver delayed the ACK, capture near the receiver or synchronize clocks across capture points.

### Example: reading a capture

Suppose the receiver receives two consecutive segments:

| Relative timestamp | Direction | SEQ | Payload | ACK |
|---:|---|---:|---:|---:|
| 0.000 s | A → B | 1000 | 1000 bytes | — |
| 0.002 s | A → B | 2000 | 1000 bytes | — |
| 0.003 s | B → A | — | 0 bytes | 3000 |

ACK=3000 appears after the receiver gets both segments, consistent with one ACK acknowledging two segments. However, from these three lines alone one cannot assert the timer expired; the receiver may have applied another ACK strategy or sent the ACK upon the second event.

Another capture with a single segment and an ACK appearing after a delay interval can match the delayed ACK timer. Return-path transit time and scheduler delay should be ruled out before concluding.

## 11. Diagnosing ACK-related latency

When a TCP application experiences brief pauses, inspect both sides rather than looking only at application `send()` and `recv()` timestamps.

1. **Identify data direction:** know which endpoint is sending segments and which is generating ACKs.
2. **Check sequence/ACK:** determine whether ACKs acknowledge contiguous data or repeat due to missing segments.
3. **Measure time at the receiver:** measure from segment arrival to ACK transmission if a suitable capture is available.
4. **Look for piggybacking:** check whether the ACK is carried inside a reverse-direction data segment.
5. **Check Nagle:** see if the sender is holding small writes while bytes remain unacknowledged; check whether the application uses `TCP_NODELAY`.
6. **Rule out loss/reordering:** look for duplicate ACKs, retransmissions, RTO, and out-of-order segments.
7. **Check the application:** measure time between socket writes, processing time, and socket reads; the scheduler or application logic can also introduce pauses.

If you observe the sender transmitting a small segment, the receiver waiting and then ACKing, and only then the sender transmitting buffered small data, Nagle/delayed ACK interaction may be present. To confirm, compare captures and application timings before and after a controlled change to write batching or `TCP_NODELAY`.

## 12. Hands-on exercises

1. **Observe ACKs for two segments:** generate a TCP stream sending multiple consecutive segments in a lab. Use Wireshark to record the number of data segments per ACK and check whether the receiver coalesces acknowledgments.
2. **Measure ACK for a single segment:** send a small amount of data and then pause sending. Capture near the receiver and measure the time from segment arrival to ACK departure. Repeat multiple times and note the variance.
3. **Observe piggybacking:** build a bidirectional application where both sides send data. Find segments carrying both payload and ACK, verifying the ACK was combined with reverse-direction data.
4. **Compare Nagle:** write a client performing many small writes. Run once with default settings and once with `TCP_NODELAY` in a lab environment. Compare segment counts, ACK timing, and application latency.
5. **Distinguish from retransmission:** use a capture containing packet loss or retransmissions. Identify how a delayed ACK during contiguous data differs from duplicate ACKs caused by sequence number gaps.
6. **Cross-check two capture points:** if possible, capture at both sender and receiver. Compare when a packet arrives at the receiver, when the ACK leaves the receiver, and when the ACK reaches the sender.

Only generate traffic and capture packets on hosts or networks you are authorized to control. When recording results, note the capture location, timestamps, RTT, sequence numbers, ACK numbers, and socket configuration.

## 13. Common misconceptions

- **"TCP always sends an ACK for every segment."** False. The receiver can use delayed ACK to acknowledge multiple segments with a single ACK.
- **"Delayed ACK means the ACK was lost."** False. The ACK is intentionally delayed briefly; if no qualifying data arrives, timer expiration sends the ACK.
- **"Delayed ACK Timer and RTO are the same."** False. The delayed ACK timer runs at the receiver to send ACKs; RTO runs at the sender to detect unacknowledged data.
- **"The delayed ACK timer is always 500 ms."** False. 500 ms is the delay limit in traditional specification rules; many implementations use shorter durations that vary by situation.
- **"One ACK acknowledges exactly one segment."** False. Cumulative ACKs can acknowledge multiple consecutive segments.
- **"The receiver can hold an ACK indefinitely to piggyback."** False. Delayed ACK is time-bounded; if no suitable reverse-direction data is available, a standalone ACK is sent.
- **"Every late ACK is caused by delayed ACK."** False. ACKs can be delayed in transit, by the scheduler, at the capture point, or by application processing.
- **"Delayed ACK always makes TCP slow."** False. It reduces overhead in many flows; only certain small interactive patterns are significantly affected.
- **"TCP_NODELAY disables delayed ACK on the peer."** False. It disables Nagle on the local socket; the peer's ACK policy remains independent.
- **"An ACK-only segment needs an ACK back."** Normally false. ACK-only segments do not trigger pointless ACK loops.

## 14. Mastery checklist

Before moving on to the next TCP timer, answer for yourself:

- [ ] What does a cumulative ACK tell you about which byte is expected next?
- [ ] Why can TCP acknowledge two segments with one ACK?
- [ ] Which side of a connection uses the Delayed ACK Timer?
- [ ] When may the receiver send an ACK immediately instead of waiting for the timer?
- [ ] How do traditional rules bound delayed ACK duration and ACK frequency?
- [ ] How does piggybacking reduce control packet overhead?
- [ ] How does the ACK clock relate to the sender's transmission rate?
- [ ] How can Nagle and delayed ACK create interactive stalls?
- [ ] Which behavior does `TCP_NODELAY` change and which does it not change?
- [ ] How do you distinguish delayed ACK from RTO, network path delay, and duplicate ACKs?
- [ ] Why do you need to know the capture point when measuring ACK timing?

You have mastered this topic when you can read a sequence of segments and ACKs, explain why ACKs are coalesced or delayed, determine when the timer expires, and distinguish normal ACK delay from packet loss or application issues.

## Key terms

| Term | Meaning |
|---|---|
| Delayed ACK | Receiver strategy of briefly delaying an ACK to acknowledge multiple segments or piggyback the ACK |
| Delayed ACK Timer | Timer bounding how long the receiver waits before transmitting a pending ACK |
| Cumulative ACK | An ACK confirming a contiguous byte range and indicating the next expected byte |
| ACK piggybacking | Placing an ACK inside a data segment sent in the reverse direction |
| ACK-only segment | A segment carrying only ACK information with no TCP payload |
| ACK clock | Data transmission pacing supported by ACKs returning from the receiver |
| Nagle's algorithm | Sender mechanism that buffers small writes while unacknowledged data is in flight to reduce small segments |
| `TCP_NODELAY` | Socket option that disables Nagle's algorithm |
| RTO | Sender-side retransmission timeout for detecting unacknowledged data |
| Duplicate ACK | An ACK repeating the same acknowledgment point, usually due to out-of-order data or a gap |
