# Send Window and Unacknowledged Data

TCP allows a sender to transmit many bytes before having to wait for an ACK for each byte. However, the amount of data permitted in flight on the network is bounded. The **Send Window** describes the sequence number range the sender can use according to the receive window information advertised by the peer. At the same time, TCP tracks bytes that have been sent but not yet acknowledged to know how much room remains in the window.

The variables `SND.UNA`, `SND.NXT`, and `SND.WND` help describe the send state. `SND.UNA` is the first unacknowledged byte; `SND.NXT` is the next sequence number the sender intends to use; `SND.WND` is the current send window size based on the receiver's advertisement. The difference between `SND.NXT` and `SND.UNA` gives the amount of data awaiting acknowledgment (*FlightSize*) in a normal data stream.

After this lesson, you will be able to:

- Explain the Send Window and the variables `SND.UNA`, `SND.NXT`, and `SND.WND`.
- Calculate the amount of data awaiting ACK and the remaining usable portion of the window.
- Describe how ACKs slide the window and free room for new data.
- Distinguish between the receive window (`rwnd`) and congestion window (`cwnd`).
- Calculate the effective sending limit from `rwnd`, `cwnd`, and FlightSize.
- Explain zero window, window updates, and the persist probe mechanism.
- Observe send/receive windows and unacknowledged data in Wireshark and OS tools.

## 1. Why Does TCP Need a Send Window?

TCP provides an ordered byte stream. If a sender had to wait for an ACK after every segment before sending the next one, throughput would be very low on high-latency paths. TCP allows sending a certain amount of data without waiting for immediate ACKs, via the *sliding window* mechanism.

The Send Window limits the sequence number region the sender is allowed to use. The receiver advertises how much buffer space it can allocate for new data. When the receiver reads data from the receive buffer, buffer space is freed and it can advertise a larger window. ACKs also tell the sender which data has been acknowledged so the left edge of the window can advance.

The primary goal of the receive window is **flow control**: preventing the sender from pushing data faster than the peer can receive. TCP also has congestion control to protect the network from congestion; the two mechanisms both relate to send limits but solve different problems.

## 2. Three Key State Variables on the Sender Side

TCP describes transmission state using several variables. Three variables to grasp first:

| Variable | Meaning | How to understand it |
|---|---|---|
| `SND.UNA` | Send Unacknowledged | First sequence number not yet acknowledged; left edge of the un-ACKed data region |
| `SND.NXT` | Send Next | Next sequence number the sender plans to use for data or subsequent sequence space |
| `SND.WND` | Send Window | Current send window size based on the receive window advertised by the peer |

In an established data stream, temporarily ignoring SYN/FIN and considering only payload bytes, the amount of data sent but not yet acknowledged is:

\[
\text{FlightSize} = \text{SND.NXT} - \text{SND.UNA}
\]

Sequence numbers are 32-bit integers, so subtraction must be understood modulo `2^32`. When the active window is smaller than half the sequence number space, the modular difference accurately represents the range of bytes awaiting acknowledgment.

### Send state example

Suppose:

- `SND.UNA = 1000`.
- `SND.NXT = 1600`.
- `SND.WND = 1000` bytes.

Then:

\[
\text{FlightSize} = 1600 - 1000 = 600\text{ bytes}
\]

The right edge of the Send Window is:

\[
\text{SND.UNA} + \text{SND.WND} = 2000
\]

The current window spans from 1000 up to before 2000. The sender has already used the first 600 bytes in that range, leaving 400 bytes of space according to the receive window. If the congestion window allows and the application has data, the sender can transmit up to 400 more bytes in this example.

```text
Sequence #:  1000                    1600              2000
             |-----------------------|-----------------|
             sent, un-ACKed           remaining space   right edge
             FlightSize = 600         in Send Window    UNA + WND

SND.UNA = 1000
SND.NXT = 1600
SND.WND = 1000
```

## 3. Left Edge, Right Edge, and the Sliding Window

The Send Window is commonly described as a sequence number interval:

\[
[\text{SND.UNA},\; \text{SND.UNA} + \text{SND.WND})
\]

This is a half-open interval: the left edge is included in the window, while the right edge is excluded. Within this range:

- Bytes before `SND.UNA` have already been acknowledged.
- Bytes from `SND.UNA` through `SND.NXT - 1` have been sent but not yet acknowledged.
- Bytes from `SND.NXT` up to before the right edge represent the usable portion of the window, if other send limits allow.
- Bytes at or beyond the right edge are not yet permitted to be sent under the current window.

When the sender receives a new ACK confirming additional data, `SND.UNA` advances. The left edge shifts right, freeing room for new data. That is why it is called a sliding window.

### Example of window sliding after an ACK

Continuing the previous example. Initially:

- `SND.UNA = 1000`.
- `SND.NXT = 1600`.
- `SND.WND = 1000`.
- FlightSize = 600 bytes; 400 bytes of space remaining.

Suppose the sender receives `ACK=1400`, acknowledging 400 more bytes. If the advertised window remains 1000 bytes, the state updates to:

- `SND.UNA = 1400`.
- `SND.NXT = 1600`.
- `SND.WND = 1000`.
- FlightSize = 200 bytes.
- New right edge = 2400.

Now 800 bytes of space remain before the right edge. The window slid forward by 400 bytes because the ACK confirmed older data while maintaining a 1000-byte size.

| Moment | `SND.UNA` | `SND.NXT` | `SND.WND` | FlightSize | Window Space Remaining |
|---|---:|---:|---:|---:|---:|
| Before ACK | 1000 | 1600 | 1000 | 600 | 400 |
| After `ACK=1400` | 1400 | 1600 | 1000 | 200 | 800 |

Remaining space increased by 400 bytes because the ACK confirmed 400 more bytes. The sender can use that space to send new data, provided `cwnd`, application data, and other TCP conditions permit.

## 4. FlightSize: Amount of Data Awaiting Acknowledgment

**FlightSize** is the amount of data sent but not yet confirmed by a cumulative ACK. It is a key metric for knowing how much data is on the wire or awaiting acknowledgment.

FlightSize changes on two main events:

- When the sender transmits more data, `SND.NXT` advances and FlightSize increases.
- When a new advancing ACK arrives, `SND.UNA` advances and FlightSize decreases.

Duplicate ACKs with the same ACK number do not advance `SND.UNA`, so duplicate ACKs themselves do not reduce FlightSize. SACK may indicate that certain out-of-order blocks arrived, but does not advance the cumulative ACK across a gap; therefore, you should not simply treat every SACKed byte as cumulatively acknowledged.

### Example tracking FlightSize

Suppose `SND.UNA=5000`, `SND.NXT=9000`, so the sender has transmitted 4,000 unacknowledged bytes:

| Event | `SND.UNA` | `SND.NXT` | FlightSize |
|---|---:|---:|---:|
| Initial | 5000 | 9000 | 4000 bytes |
| Send 1000 more bytes | 5000 | 10000 | 5000 bytes |
| Receive `ACK=7000` | 7000 | 10000 | 3000 bytes |
| Receive duplicate `ACK=7000` | 7000 | 10000 | 3000 bytes |
| Receive `ACK=10000` | 10000 | 10000 | 0 bytes |

When the ACK advances, the acknowledged data range is removed from FlightSize. If the ACK stays still, unacknowledged data remains in flight, even though the receiver may already be holding some out-of-order segments.

## 5. Receive Window (`rwnd`) and Congestion Window (`cwnd`)

Two limits typically determine together how much unacknowledged data a sender may have:

- **Receive Window (`rwnd`):** advertised by the receiver, reflecting the receive buffer space it is willing to dedicate to new data. It protects the receiving host from being overflowed by the sender.
- **Congestion Window (`cwnd`):** adjusted by the sender via congestion control algorithms based on path conditions. It protects the network from excessive data causing congestion.

The effective unacknowledged data limit is usually constrained by the smaller of `rwnd` and `cwnd`:

\[
\text{Send Limit} = \min(\text{rwnd},\;\text{cwnd})
\]

The amount of additional new data that can be sent, in a simplified model, is:

\[
\text{New Data Allowed} = \max(0,\;\min(\text{rwnd},\text{cwnd}) - \text{FlightSize})
\]

This formula helps teach how flow control and congestion control combine. A real TCP stack also considers updated send windows, sequence space, MSS, whether the application has data, pacing, loss-recovery state, and other implementation constraints.

### Example: receiver is the primary limit

Suppose:

- `rwnd = 12000` bytes.
- `cwnd = 20000` bytes.
- FlightSize = 9000 bytes.

The effective limit is 12,000 bytes because the receive window is smaller than the congestion window. The sender can transmit up to 3,000 more bytes under the simplified model. The network could handle more, but the receiver only advertises 12,000 bytes.

### Example: network is the primary limit

Suppose:

- `rwnd = 30000` bytes.
- `cwnd = 10000` bytes.
- FlightSize = 7000 bytes.

The effective limit is 10,000 bytes because the congestion window is smaller. The sender can transmit up to 3,000 more bytes. The receive buffer has plenty of room, but congestion control does not yet allow increasing data in flight beyond the network's limit.

| Case | `rwnd` | `cwnd` | FlightSize | Effective Limit | Can Send More |
|---|---:|---:|---:|---:|---:|
| Receiver-limited | 12,000 | 20,000 | 9,000 | 12,000 | 3,000 |
| Network-limited | 30,000 | 10,000 | 7,000 | 10,000 | 3,000 |

This is a byte-level view for understanding both mechanisms. Do not use `rwnd` and `cwnd` as two names for the same window: one comes from the peer, while the other is managed by sender congestion control.

## 6. How Does the Receiver Advertise the Window?

The TCP header has a 16-bit **Window** field. In connections without Window Scale, the advertised value directly represents the number of receive window bytes the receiver is ready to accept starting from the ACK number. For example, `ACK=5000` with window 4000 can represent a receive range from byte 5000 up to before byte 9000.

Because the Window field is 16 bits, the maximum unscaled value is 65,535 bytes. To support larger windows, both endpoints can negotiate TCP Window Scale during the handshake. After negotiation, the window value in normal segments is left-shifted by the shift count advertised by the sender in SYN:

\[
\text{Advertised Window} = \text{Window Field} \times 2^{\text{Scale}}
\]

For example, if the Window field is 10,000 and the scale factor is 4, the effective window is 160,000 bytes. Window Scale is negotiated independently for each direction; the scale advertised by an endpoint applies to the Window field sent by that endpoint itself. The Window field in SYN is not scaled.

When reading a capture, distinguish the raw 16-bit value in the header from the scaled value displayed by Wireshark. If you ignore Window Scale, you can misjudge the advertised receive buffer capacity.

## 7. Zero Window and Window Update

If the receiver's receive buffer is full or nearly full, it may advertise a window of 0. This is a **zero window**. The sender must stop sending new data in that direction until the receiver signals that more space is available. Previously sent data can still be ACKed or processed; zero window does not automatically discard in-flight data.

When the receiving application reads data from the buffer, space is freed. TCP can send an ACK or Window-updating segment to advertise a value greater than 0. Such a segment is commonly called a **window update**.

```text
Sender                                       Receiver
   |                                            |
   |  data                                      |
   |------------------------------------------->|
   |                                            | receive buffer full
   |  ACK, Window = 0                           |
   |<-------------------------------------------|
   |                                            |
   |  pause sending new data                    |
   |                                            | app reads buffer
   |                                            | free space available
   |  ACK/window update, Window > 0             |
   |<-------------------------------------------|
   |                                            |
   |  resume sending per new limit              |
   |------------------------------------------->|
```

### Persist timer and zero-window probe

If a window update is lost, the sender might continue thinking the window is still 0, while the receiver thinks it has advertised a new window. Without a checking mechanism, both sides could get stuck.

TCP uses a **persist timer** to avoid this situation. When the window is advertised as 0, the sender periodically sends a small probe to check whether the window has reopened. The peer responds with an ACK carrying the current Window value. When the window is greater than 0, the sender can resume transmitting data under the new limit.

A zero-window probe is a mechanism to maintain flow-control progress, not Fast Retransmit, and it does not mean the application is sending a new business message. The probe interval is managed by the TCP stack and can vary by operating system.

## 8. Send Window and Wrap-Around

TCP sequence numbers are 32 bits long and wrap around modulo `2^32`. The Send Window can therefore cross the `0xFFFFFFFF` boundary.

Example:

- `SND.UNA = 0xFFFFFF00`.
- `SND.WND = 512` bytes.

The right edge modulo `2^32` is `0x00000100`. The window spans positions from `0xFFFFFF00` to `0xFFFFFFFF`, then continues from `0x00000000` to `0x000000FF`.

Do not compare window boundaries using ordinary integer comparison and conclude `0x00000100` lies before `0xFFFFFF00`. You must use modular arithmetic and the half-space rule. TCP keeps the window size smaller than half the sequence space so that determining position within the window is unambiguous.

## 9. Observing Send Window and FlightSize

### Wireshark

In Packet Details, expand the TCP section to view:

- **Window size value:** the 16-bit value in the TCP header.
- **Window size scaling factor:** the scale factor if Window Scale was negotiated.
- **Calculated window size:** the effective window after scaling, if displayed by the tool.
- **Sequence Number / Acknowledgment Number:** identifies sent and acknowledged byte ranges.
- **TCP Segment Len:** number of TCP payload bytes in the segment.

Useful display filters:

| Filter | Purpose |
|---|---|
| `tcp` | Display TCP segments |
| `tcp.window_size_value` | Filter by the raw Window field in the TCP header |
| `tcp.window_size == 0` | Find packets advertising an effective window of 0, depending on decoded fields in the Wireshark version |
| `tcp.analysis.zero_window` | Find zero-window indicators on the receiving side |
| `tcp.analysis.window_update` | Find packets identified as window updates |
| `tcp.analysis.window_full` | Find indicators that the sender has filled the advertised window |
| `tcp.analysis.zero_window_probe` | Find zero-window probes identified by Wireshark |
| `tcp.len > 0` | Show only segments carrying payload |

To estimate FlightSize in a stream, track the sending direction and the difference between the next sequence number transmitted and the latest cumulative ACK. Calculate properly modulo `2^32`, accounting for payload length and SYN/FIN flags if within connection setup/teardown. With SACK or out-of-order data, the cumulative ACK remains the left edge of the contiguously unacknowledged region.

### Linux: `ss`

The following command shows more detailed TCP information:

```bash
ss -tin
```

Depending on kernel and iproute2 version, output may include RTT, congestion window, bytes sent/ACKed, and receive-window or congestion-window limiting states. Use these fields to distinguish an application limited by the receiving peer from one limited by congestion control.

### Windows

Commands such as `Get-NetTCPConnection` and `netstat -ano` are useful for identifying endpoints, states, and the PID owning a connection. They do not always display full `cwnd`, `rwnd`, or FlightSize details. When you need to inspect specific window fields, scales, and ACKs, packet capture with Wireshark usually provides more direct information.

## 10. Diagnostic Examples

### Case A: sender stops transmitting despite having application data

The capture shows the receiver advertising a small Window and un-ACKed data already near that window. The sender stops transmitting new segments.

Analysis steps:

1. Record the receiver's ACK number and scaled Window.
2. Compute the right edge of the Send Window.
3. Compute FlightSize from `SND.NXT` and `SND.UNA`.
4. Check remaining space in the window.
5. If the receive window is the smallest limit, investigate the application read rate on the receiving side and the receive buffer.

### Case B: receive window is large but speed remains low

The receiver advertises a large window, yet the sender keeps only a small amount of data in flight. The congestion window may be small due to RTT, connection startup, packet loss, or congestion control response.

Analysis steps:

- Compare `rwnd` against estimated `cwnd` and FlightSize.
- Check for retransmissions, duplicate ACKs, and RTO.
- Inspect RTT and the rate at which ACKs return.
- Do not conclude the receive buffer is the bottleneck just because send speed is low.

### Case C: prolonged zero window

The receiver advertises Window equal to 0 for an extended period. The sender sends no new data, occasionally sending zero-window probes.

Analysis steps:

- Check whether the receiving application is reading the socket.
- Inspect the receive buffer and the process's processing state.
- Verify whether window updates are being transmitted and reaching the sender.
- Check persist probes/responses to see whether both sides can still communicate.
- If the application cannot process data fast enough, adjust the read rate or apply application-layer backpressure.

## 11. Hands-On Practice

1. **Calculate FlightSize:** given `SND.UNA=1000`, `SND.NXT=1600`, `SND.WND=1000`. Compute FlightSize, the right edge, and remaining free bytes.
2. **Track sliding window:** receive `ACK=1400` in the example above, assuming Window is unchanged. Recalculate `SND.UNA`, FlightSize, the right edge, and remaining window space.
3. **Compare `rwnd` and `cwnd`:** use `rwnd=12000`, `cwnd=20000`, FlightSize=9000; then change to `rwnd=30000`, `cwnd=10000`, FlightSize=7000. Determine the effective limit and how much more can be sent.
4. **Observe Window Scale:** start a new connection and locate the Window Scale option in SYN/SYN-ACK. Compare the raw Window field with the scaled effective value.
5. **Create zero window in a lab:** run a slow-reading receiver or pause socket reading, send data from the sender, and watch the window drop to 0. Resume reading on the receiver to observe the window update.
6. **Cross-check tools:** use `ss -tin` on Linux and Wireshark to compare window info, ACK, RTT, and send-limit indicators.

Test only on machines and networks you control. When recording results, clearly state transmission direction, ACK number, raw/scaled Window, FlightSize, and which limit is governing.

## 12. Common Misconceptions

- **"Send Window equals remaining free bytes."** Inaccurate. The Send Window is the entire permitted sequence number region; remaining space must subtract data awaiting acknowledgment.
- **"FlightSize is the amount of data in the receive buffer."** No. FlightSize is data sent but not yet confirmed by a cumulative ACK.
- **"Duplicate ACKs decrease FlightSize."** No. Duplicate ACKs do not advance `SND.UNA`; only new ACKs confirming additional data decrease FlightSize.
- **"`rwnd` and `cwnd` are the same window."** No. `rwnd` reflects the peer's receive capacity; `cwnd` reflects the congestion control limit at the sender.
- **"A large window guarantees high speed."** No. RTT, congestion window, packet loss, application behavior, pacing, and other limits also affect throughput.
- **"The 16-bit Window field is always the actual byte count."** Not if Window Scale was negotiated; the scale factor must be applied for post-handshake segments.
- **"Zero window means the connection is closed."** No. The peer can keep the connection open and reopen the window after the application reads the buffer.
- **"A zero-window probe is a retransmission of lost data."** No. A probe checks whether the window has reopened; its purpose differs from retransmitting a lost segment.
- **"Just checking `netstat` gives full FlightSize and congestion window details."** No. That tool mainly shows endpoints/state; deeper analysis requires TCP diagnostic tools or packet captures.

## 13. Mastery Check

Before moving on to the next flow control topic, answer for yourself:

- [ ] What do `SND.UNA`, `SND.NXT`, and `SND.WND` represent?
- [ ] How is FlightSize calculated from the send state?
- [ ] How is the right edge of the Send Window calculated?
- [ ] Why does an advancing ACK slide the window and free send space?
- [ ] Why do duplicate ACKs not reduce FlightSize?
- [ ] Which component does `rwnd` protect, and which component does `cwnd` protect?
- [ ] How is the amount of new sendable data calculated from `rwnd`, `cwnd`, and FlightSize?
- [ ] How does Window Scale change the interpretation of the 16-bit Window field?
- [ ] What do zero window and window update mean?
- [ ] What situation does the persist timer solve?
- [ ] How do you use Wireshark and `ss -tin` to identify the sending bottleneck?

You have mastered the topic when you can accurately calculate the un-ACKed data region, determine remaining usable window space, explain window sliding after an ACK, and distinguish a receiver-side limit from a congestion control limit.

## Key Terms

| Term | Meaning |
|---|---|
| Send Window | Sequence number region the sender is permitted to use under the current receive window |
| `SND.UNA` | First sequence number not yet acknowledged |
| `SND.NXT` | Next sequence number the sender intends to use |
| `SND.WND` | Send window size based on the peer's advertised receive window |
| FlightSize | Amount of data sent but not yet confirmed by a cumulative ACK |
| `rwnd` | Receive window advertised by the receiver for flow control |
| `cwnd` | Congestion window managed by sender congestion control |
| Sliding window | Mechanism that shifts the window when ACKs advance or the window updates |
| Window Scale | TCP option extending receive window representation beyond 65,535 bytes |
| Zero window | Receive window advertised as 0, temporarily blocking new data |
| Window update | Segment advertising a change in the receive window value |
| Persist timer | Timer used to probe whether the window has reopened after a zero window |
