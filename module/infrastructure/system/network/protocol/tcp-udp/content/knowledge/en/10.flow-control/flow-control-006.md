# Zero Window, Window Update, and Zero Window Probe

TCP uses **flow control** to protect the receiver from having the sender push data faster than it can accept. The receiver advertises available buffer space through the **Window** field in the TCP header. When the receive buffer fills up, the receiver can advertise a **Zero Window** to ask the sender to pause sending new data. When the application reads some data and frees space, the receiver sends a **Window Update** to announce that the window has reopened. If that update notification is delayed or lost, the sender uses a **Zero Window Probe** to query the current window state.

These three concepts are closely related yet serve distinct roles: Zero Window reflects the receive buffer state, Window Update announces newly available receive capacity, and Zero Window Probe prevents the connection from stalling when the sender does not yet know whether the window has opened.

After this lesson, you will be able to:

- Explain the receive window and how the receiver advertises it using the TCP header.
- Distinguish Zero Window from the congestion window and packet loss.
- Describe the process of a window closing and then reopening via a Window Update.
- Explain the persist timer and the purpose of a Zero Window Probe.
- Read sequence numbers, ACKs, and window values in a Zero Window example.
- Use Wireshark, `tcpdump`, and OS tools to diagnose a slow-reading receiver.

## 1. Receive Window and Flow Control

### 1.1. The receiver announces how much more data it can accept

TCP is a byte-stream protocol. The receiver maintains a buffer to hold arrived data before the application reads it via `recv()` or an equivalent API. The receiver advertises a **receive window (rwnd)** to tell the sender how many more bytes it can accept.

In the TCP header, the Window field is 16 bits wide. Without Window Scale, this value indicates how many additional bytes the receiver is ready to accept starting from the current acknowledgment number. The sender uses that information to cap the amount of unacknowledged data it injects into the stream.

For example, if the receiver sends:

```text
ACK=5000, Window=4000
```

then the receiver has contiguously received up through byte 4999 and is advertising that it can accept up to roughly 4,000 more bytes in the next sequence space. The advertised right edge of the window in this simplified example is `5000 + 4000 = 9000`.

Window indicates receive capacity at the receiving host. It is neither network speed nor a guarantee of bytes that the application will process immediately.

### 1.2. Why can the receive window shrink?

The receive window depends on the amount of buffer memory the TCP stack can dedicate to the connection's data. If the application reads data slower than the network delivers it, data accumulates in the receive buffer. As remaining free space shrinks, the receiver advertises a smaller window.

Common causes:

- The receiving application reads slowly or pauses reading from the socket.
- The process is CPU-bound, hung, or waiting on another task.
- The application processes data sequentially while the sender transmits rapidly.
- The receive buffer is small relative to the connection's rate and latency.
- The receiving host is under memory pressure or has many connections competing for buffers.

When the receive buffer fills up, the receiver can advertise Window equal to 0. This is a mechanism to protect the receiver, not necessarily a link error.

### 1.3. Flow control differs from congestion control

TCP has two key limits on in-flight data:

- **Receive window (rwnd):** a limit advertised by the receiver to protect the receive buffer.
- **Congestion window (cwnd):** a limit adjusted by the sender to avoid congesting the network.

The sender is typically constrained by the smaller of these two limits, along with other protocol conditions:

\[
FlightSize \leq \min(rwnd, cwnd)
\]

Where `FlightSize` is the amount of data sent but not yet acknowledged. This formula is a conceptual model; how a TCP stack schedules transmissions also depends on pacing, loss recovery, and other rules.

| Criterion | Flow control | Congestion control |
|---|---|---|
| Who does it protect? | Receiver | Network along the path |
| Primary limit | Receive window (rwnd) | Congestion window (cwnd) |
| Signal | Window advertised in TCP header | ACKs, loss, ECN, and congestion control algorithms |
| Example issue | Receiving app cannot read fast enough | Router or link is overloaded |

Zero Window is a flow control state. You should not conclude the network is congested simply because the receiver advertises Window equal to 0.

## 2. How to Read the Window Field and Window Scale

### 2.1. The 16-bit Window field

The TCP header allocates 16 bits for the Window field. Using raw values alone, the maximum directly representable window is 65,535 bytes. On high-bandwidth or high-RTT connections, this limit can be too small to keep enough data in flight on the path.

TCP Window Scale lets both endpoints negotiate a scaling factor during SYN. After successful negotiation, the effective window value is calculated as:

\[
rwnd = WindowField \times 2^{shift}
\]

For example, if the Window field is 20,000 and the shift count is 4, the effective window is `20,000 × 16 = 320,000 bytes`.

Window Scale is exchanged independently for each direction. The factor advertised by an endpoint applies to the Window field sent by that endpoint itself. The Window field in SYN and SYN-ACK is not scaled; scaled interpretation begins after the handshake per TCP rules.

### 2.2. Window equal to 0 remains 0 after scaling

If WindowField equals 0, the effective receive window is still 0 even if the connection negotiated Window Scale. Multiplying by the scale factor does not reopen the window.

Examples:

| WindowField | Shift | Effective receive window |
|---:|---:|---:|
| 10,000 | 3 | 80,000 bytes |
| 4,000 | 5 | 128,000 bytes |
| 0 | 7 | 0 bytes |

When reading Wireshark, distinguish **Window size value** (the raw value in the header) from **Calculated window size** (the value with Window Scale applied, if present). Displayed field names may vary across Wireshark versions.

## 3. Zero Window: Receiver Temporarily Cannot Accept More

### 3.1. What happens when the window equals 0?

When the receive buffer has no suitable free space left, the receiver may send an ACK with Window equal to 0. The ACK still acknowledges contiguously received data; the Window field simply informs the sender that the receiver currently cannot accept new data beyond the left edge of the window.

Example:

```text
Receiver -> Sender
ACK=9000, Window=0
```

This means the receiver is expecting byte 9000 per cumulative ACK and currently advertises no available receive window. The sender must stop transmitting new data beyond the advertised window.

### 3.2. In-flight data may still arrive

Zero Window cannot recall segments that the sender already transmitted before receiving the window-closing ACK. Some in-flight data may still reach the receiver after a zero window was advertised. The receiver can process bytes falling within the previously permitted window; data beyond the limit may be rejected and result in duplicate ACKs or handling per TCP rules.

Therefore, after seeing Zero Window, you may still observe a few data segments arriving at the receiver. That does not necessarily prove the sender ignored flow control; those segments may have been sent before the Window=0 notice reached the sender.

### 3.3. Zero Window does not close the connection

Zero Window is not a FIN, RST, or TCP CLOSED state. The connection can remain alive and continue exchanging data in the reverse direction. For example, a server may temporarily stop accepting new requests from a client while still sending response data in the server → client direction if that direction's window remains open.

The two directions of TCP have independent receive windows. A window of 0 in the A → B direction does not automatically make the B → A direction 0.

### 3.4. An example cause

Suppose a server sends a large data stream to a client. The client application reads the socket slowly because it is writing data to disk. The client's TCP receive buffer gradually fills. The client advertises a shrinking window, then sends an ACK with Window=0.

The server pauses sending new data. Once the client application finishes writing and reads more from the socket, space opens in the receive buffer. The client can send a Window Update so the server resumes transmission.

The issue lies in the application's data consumption rate relative to the rate TCP receives data. Increasing network bandwidth or changing congestion control does not directly fix a slow-reading application.

## 4. Window Update: Announcing the Window Has Reopened

### 4.1. The receiver advertises new free space

When the application reads data from the receive buffer, the TCP stack can advertise a larger receive window. A segment carrying an ACK and the new Window value is sent back to the sender; this notification is commonly called a **Window Update**.

A Window Update is not a separate TCP flag. It is a TCP segment (often carrying an ACK) whose Window value shows that the right edge of the window has advanced compared to the prior advertisement.

Example:

```text
Receiver -> Sender
ACK=9000, Window=0       (buffer full)
ACK=9000, Window=8000    (application read some data)
```

ACK remains 9000 because no new bytes were received from the sender in this example; what changed is that the receive window opened by 8,000 bytes.

### 4.2. The right edge of the window

You can think of the receive window in terms of two markers:

- **Left edge:** the next byte the receiver expects, typically tied to the acknowledgment number.
- **Right edge:** the boundary of the region the receiver has permitted to receive.

If ACK is 9000 and Window is 8000, the right edge in the simplified model is 17,000. If Window equals 0, the right edge coincides with the left edge. When the receiver reads data and opens 8,000 bytes, the right edge advances to 17,000.

Expanding the window does not necessarily increment ACK. ACK advances when more contiguous data is received; Window can increase when the application frees buffer space. These are two independent pieces of information in the same TCP header.

### 4.3. The receiver might not advertise every tiny change

If a receiver sent a Window Update for every single freed byte, the number of ACKs could surge and cause high overhead. TCP implements policies to avoid **Silly Window Syndrome (SWS)**, in which the receiver may delay window updates until sufficient free space meets an appropriate threshold.

Therefore, the application reading a small amount of data does not mean the sender will immediately receive a Window Update. The receiver may wait until the free region is large enough or until a suitable ACK opportunity arrives.

### 4.4. A Window Update can be lost or delayed

If a Window Update is lost on the return path, the sender still believes the window is 0 or smaller than it actually is. The receiver has space available, yet the sender does not know it. Without a probing mechanism, the connection risks waiting indefinitely.

TCP uses a persist timer and Zero Window Probes to prevent this situation. The sender periodically probes the peer to retrieve the current window information.

## 5. Zero Window Probe and Persist Timer

### 5.1. Why is a probe needed?

Suppose the receiver advertises Window=0. Later the application reads data and the receive buffer gains space, but the Window Update is lost. The sender receives no notification that the window opened, so it continues holding back new data.

If the sender simply waits for another Window Update while the receiver sends none because it assumes the previous update was delivered, both sides can get stuck. The **persist timer** enables the sender to periodically send a probe to ask the receiver about the current window.

### 5.2. A probe has a different purpose from retransmission due to data loss

A **Zero Window Probe (ZWP)** is a probing segment sent when the peer has advertised a receive window of 0 and the sender needs to know whether the window has changed. A probe usually carries a tiny amount of data or probes near the window boundary; exact packet formatting depends on the TCP stack.

A probe does not mean TCP has determined that previous data was lost. Its main purpose is to prompt the receiver to reply with an ACK carrying the current Window value.

When the receiver receives the probe, it replies with an ACK. If the window is still 0, the sender keeps waiting and probing per the persist timer. If the window has opened, the ACK/Window Update indicates the newly available receive space and the sender can resume transmitting data within flow control and congestion control limits.

### 5.3. The persist timer prevents the connection from stalling

The persist timer is managed by the sender's TCP stack. When the peer's window is 0, the sender cannot continue normal transmission of new data, yet must retain the ability to detect when the window reopens.

Probes are typically spaced by a timer and may use backoff to avoid generating excessive load. Exact intervals, probe byte selection, and retry policies depend on the OS/TCP stack. Applications may set their own timeouts to decide when to abandon a connection, though an application timeout is distinct from TCP's persist timer.

### 5.4. A probe is not keepalive

Zero Window Probes and TCP keepalive can both generate small packets on an idle-looking connection, but their goals differ:

| Mechanism | Purpose | Typical condition |
|---|---|---|
| Zero Window Probe | Check whether the receive window has reopened | Peer advertised Window=0 and sender is waiting |
| TCP keepalive | Check whether peer/path still responds when connection is idle long | Little or no data for a long period, if keepalive is enabled |
| Retransmission | Resend unacknowledged data | Loss signal or retransmission timer expiration |

Do not mistake a probe packet in Wireshark for keepalive or normal retransmission. Inspect the preceding window, sequence number, payload length, ACK, and stream state.

## 6. Lifecycle of a Zero Window

### 6.1. Basic timeline

Suppose a client sends data to a server. The server's receive buffer gradually fills because the server application reads slowly.

```text
Client (sender)                              Server (receiver)
      |                                             |
      |------ Data -------------------------------->| receive buffer filling up
      |<----- ACK, Window=4000 ---------------------| 4 KB remaining
      |------ Data -------------------------------->| continues receiving
      |<----- ACK, Window=0 ------------------------| buffer full
      |                                             |
      |  stop sending new data                      | app reads some data
      |                                             |
      |------ Zero Window Probe ------------------>| query current window
      |<----- ACK, Window=0 ------------------------| still no space
      |                                             |
      |  persist timer waits then probes again      | app reads more
      |                                             |
      |------ Zero Window Probe ------------------>| receiver responds
      |<----- ACK, Window=8000 ---------------------| window reopens
      |                                             |
      |------ Data resumes ------------------------>| receives new data
```

This diagram is a conceptual example. In real captures, ACKs may be piggybacked with reverse-direction data, probes may appear with different encodings, and the number of probes depends on timers.

### 6.2. What the sender knows and does not know

Upon receiving Window=0, the sender knows the peer is currently advertising no new receive space. The sender does not know exactly what the peer application is doing, how long until it reads data, or why the receive buffer is full.

When sending a Zero Window Probe, the sender is only asking the peer to report its current status. A probe does not reveal why the application is slow; to find the root cause, inspect the process, receive buffer, CPU, and socket read rate on the receiving host.

### 6.3. The reverse direction can still work

Full-duplex TCP has independent receive windows in each direction. If the server advertises Window=0 for client → server data, the server can still send data to the client if the client → server window remains open. An application may be blocked writing in one direction while still receiving data in the opposite direction.

This is helpful when analyzing request/response applications: do not assume one Zero Window halts the entire connection.

## 7. Common Causes and Remedies

### 7.1. Receiving application does not read fast enough

This is a common cause. A process might:

- Read the socket in large chunks with long waits between reads.
- Wait to write data to disk or call an external service before reading again.
- Perform synchronous processing that blocks the receiving thread.
- Use an event loop whose handler takes too long, failing to yield control back to read the socket.

Remedies focus on improving data consumption speed: use a dedicated reader thread or asynchronous I/O, limit synchronous work inside event loops, process via pipelines, and monitor disk-write or downstream-service latency.

### 7.2. Receive buffer is too small or misconfigured

A small receive buffer can fill quickly when receive rates are high or RTT is large. However, merely increasing the buffer does not always solve the issue if the application consistently reads slowly.

Measure the application's consumption rate, queued data volume, and memory usage before changing socket buffers. Increasing buffers across many connections can raise server memory consumption.

### 7.3. Receiving host lacks resources

Overloaded CPU, memory pressure, prolonged garbage collection, or slow I/O can all prevent an application from reading sockets fast enough. In such cases, TCP flow control accurately reflects that the receiver lacks intake capacity.

Check CPU, memory pressure, threads/event loops, disk latency, and dependent tasks on the receiving host. Looking at packet captures alone cannot definitively identify which process is slowing down reads.

### 7.4. Do not confuse Zero Window with network errors

| Observation | Investigation direction |
|---|---|
| Receiver repeatedly advertises Window=0 | Check socket reading app, receive buffer, and receiver resources. |
| Window=0 then reopens after an interval | Check processing cycles or tasks causing the app to read in batches. |
| Sender transmits multiple Zero Window Probes | Check whether Window Updates are lost/delayed and whether receiver buffer stays full. |
| Window reopens yet throughput stays low | Check cwnd, RTT, loss, pacing, CPU, and application limits. |
| Only one direction hits Zero Window | Identify the receiver of that direction; the reverse direction has its own receive window. |
| Retransmissions occur alongside Zero Window | Analyze loss recovery and flow control separately; both phenomena can occur simultaneously. |

## 8. Diagnosing with Wireshark and tcpdump

### 8.1. Wireshark: identifying Zero Window

Wireshark provides useful TCP analysis labels:

```text
tcp.analysis.zero_window
tcp.analysis.window_update
tcp.analysis.zero_window_probe
```

These filters help locate packets classified by Wireshark as Zero Window, Window Update, or Zero Window Probe. Labels are analysis results derived from the capture and can be affected if the capture dropped packets, began mid-stream, or involved offloads.

In Packet Details, inspect:

- Acknowledgment Number: the next byte the receiver expects.
- Window size value: the raw value in the TCP header.
- Calculated window size: the value after applying Window Scale if negotiated.
- TCP payload length and sequence number: what data is sent while the window is closed.
- Timing between Zero Window Probes: helps identify persist probing.

### 8.2. Reading a packet sequence

Example stream display:

```text
Server -> Client: ACK=12000, Window=0
Client -> Server: Zero Window Probe
Server -> Client: ACK=12000, Window=0
Client -> Server: Zero Window Probe
Server -> Client: ACK=12000, Window=8000
Client -> Server: Data, Seq=12000, Len=4000
```

Interpretation:

1. The server announces no receive window currently remains.
2. The client pauses new data and sends probes per its persist timer.
3. The server still reports Window=0 on the first response.
4. Once space opens up, the server advertises Window=8000.
5. The client resumes sending new data within the newly opened window and congestion window limits.

Exact sequence/ACK values in a capture depend on stream state; this example merely illustrates how to read them.

### 8.3. Capturing packets with tcpdump

On Linux, you can capture traffic for a specific peer:

```bash
sudo tcpdump -ni eth0 -s 0 -w zero-window.pcap 'tcp and host 192.0.2.25'
```

Replace the interface and address with your test environment. Open the file in Wireshark, filter by TCP stream, and look for Zero Window, Window Update, and Zero Window Probes.

If possible, capture simultaneously at both sender and receiver. A capture at the receiver shows whether data arrived and whether ACKs/Window Updates were emitted; a capture at the sender shows whether ACKs/Window Updates arrived and when probes were sent.

### 8.4. Inspecting sockets on the OS

Linux:

```bash
ss -tin
```

`ss -i` can show internal TCP information such as RTT, retransmissions, send windows, or receive space depending on kernel and iproute2. Not every version directly displays every advertised receive window value or persist state. Use results alongside packet captures and application metrics.

Windows:

```powershell
Get-NetTCPConnection
netstat -ano -p tcp
```

These commands help identify connections and owning PIDs, though they do not necessarily display full receive buffer or persist timer state. Combine process/performance monitoring tools with packet captures.

## 9. Zero Window Investigation Workflow

When a connection stalls and Wireshark reports Zero Window, follow these steps in order:

1. Identify the TCP stream and which direction advertises Window=0. The receiver for that direction is the host to investigate.
2. Record the ACK number, Window size value, and Calculated window size; verify whether Window Scale was negotiated.
3. Note when the window first hits 0, how long it stays closed, and how many Window Updates occur.
4. Check whether the sender stops new data and emits Zero Window Probes over time.
5. If the receiver sent a Window Update, verify whether the update reached the sender by comparing captures from both sides.
6. On the receiver, check whether the application reads the socket regularly, is blocked, or processes slowly.
7. Check CPU, memory pressure, receive buffers, disk I/O, and dependent tasks.
8. Once the window reopens, measure throughput and check whether cwnd, RTT, loss, or the application still limits it.
9. If changing socket buffers or application logic, re-measure under representative load and monitor memory consumption.

Do not simply increase the send buffer at the sender to deal with Zero Window. The bottleneck usually lies in the peer's receive/read capacity; a larger send buffer may just cause data to wait longer on the sending side.

## 10. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| Zero Window means the TCP connection is closed | The connection can stay open; the receiver is simply advertising no space for new data temporarily. |
| Zero Window means congestion window equals 0 | It is the receive window (rwnd), part of flow control; cwnd is a congestion control limit. |
| Window Update is a separate TCP flag | It is a TCP segment, typically carrying an ACK, bearing a new Window value. |
| ACK must increase when the Window reopens | ACK and Window are independent; ACK can stay constant while Window increases. |
| Sender must close the connection upon receiving Window=0 | The sender pauses new data and keeps probing per the persist timer. |
| Zero Window Probe is a retransmission due to data loss | A probe mainly queries window state; it does not by itself prove data loss. |
| Probe and keepalive are the same | Probes check the receive window; keepalive checks the peer on a long-idle connection. |
| Window Scale turns 0 into a positive value | `0 × 2^shift` is still 0. |
| Seeing a segment after Zero Window means the sender violated flow control | The segment may have been sent before the sender received the window-closing notice. |
| Increasing buffers always solves Zero Window | If the application still reads slowly, larger buffers only delay when the window closes and increase memory usage. |

## 11. Self-Check

**Scenario 1:** Receiver sends `ACK=5000, Window=0`. What does this tell you about data and further intake capacity?

**Hint:** The receiver has contiguously received up through byte 4999, is expecting byte 5000, and currently advertises no available receive window for new data.

**Scenario 2:** Later the receiver sends `ACK=5000, Window=6000`. Why did ACK stay unchanged while the sender can resume sending?

**Hint:** ACK still indicates the next expected byte; the increased Window shows the receiver has freed space. The sender can transmit within the new window if cwnd and other conditions allow.

**Scenario 3:** The sender sends Zero Window Probes repeatedly, yet the receiver keeps replying Window=0. What should be checked?

**Hint:** Check whether the receiving application is reading the socket, whether the receive buffer is being drained, whether the process is blocked or resource-starved, and whether the persist timer is active.

**Scenario 4:** The receiver opened the window, yet the sender remains stalled. What other causes could exist?

**Hint:** The Window Update may have been lost or not yet arrived at the sender; the sender may also be limited by cwnd, RTO, pacing, unacknowledged data, or the application not supplying new data.

**Scenario 5:** One direction of TCP has Zero Window. Must the other direction stop sending?

**Hint:** No. Each direction has its own receive window. The opposite direction can still transmit if the peer's receive window in that direction remains open.

## Conclusion

The receive window tells the sender how many more bytes the receiver can accept. When the receive buffer fills, the receiver advertises Zero Window to pause new data. When the application reads some data, the receiver sends a Window Update to expand the window's right edge. If the update is lost or the sender does not yet know the window opened, the persist timer triggers Zero Window Probes to re-query status. Zero Window belongs to flow control and differs from congestion control, retransmissions, or connection closure. To diagnose accurately, identify which direction advertises a zero window, trace ACK/window values, inspect probes/updates at both ends, and measure the receiving application's data consumption capacity.
