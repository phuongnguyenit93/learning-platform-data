# Persist Timer and Avoiding Deadlock When Window Updates Are Lost

TCP uses **flow control** to protect the receive buffer. The receiver advertises a receive window (`rwnd`) in the TCP header to tell the sender how much more data it can accept. When the receive buffer fills up, the receiver can advertise a window of 0 (**zero window**). The sender pauses sending new data until the window reopens.

A problem can arise when the receiver has read data and sent a notification opening the window, yet that update packet is lost. The receiver thinks the sender knows the window is open; the sender still thinks the window is 0 and sends no new data. Without a checking mechanism, both endpoints could wait on each other indefinitely. TCP uses the **Persist Timer** and **zero-window probes** to break this deadlock: the sender periodically sends a small probe to force the receiver to reply with an ACK and its current window value.

## 1. Receive Window and Why Receivers Advertise Zero Window

TCP provides a continuous byte stream. The receiver needs a buffer to hold received data before the application reads it via the socket. The `Window` field in the TCP header advertises how much additional data the receiver is willing to accept, starting from the next expected byte (`RCV.NXT`). This is the **receive window (`rwnd`)**.

When an application reads data slowly, pauses reading, or stops consuming data, the receive buffer can fill up. The receiver then advertises a window of 0 so the sender stops injecting new data. This prevents overwriting data or overflowing the receive buffer.

Example of a server receiving data from a client:

1. Client sends TCP data.
2. Server receives and ACKs the data; data sits in the receive buffer waiting for the application to read.
3. The server application processes slowly, so the buffer gradually fills.
4. Server sends an ACK with receive window equal to 0.
5. Client receives the notice and stops sending new data on that stream.

```mermaid
sequenceDiagram
    participant C as Client / Sender
    participant S as Server / Receiver
    C->>S: TCP data
    S-->>C: ACK, Window = 4096
    Note over S: App reads slowly, receive buffer full
    S-->>C: ACK, Window = 0
    Note over C: Stop sending new data; wait for window to open
```

Zero window is a flow-control signal. It does not by itself say the network is congested. The receiver might be busy, the application might not be reading the socket, the buffer might be configured small, or the host might be short on resources. The sender must still honor this advertisement even if the congestion window (`cwnd`) remains large.

## 2. Receive Window vs. Congestion Window

TCP regulates the amount of data in flight on the network using two primary limits:

- **Receive window (`rwnd`)** advertised by the receiver, protecting the receiver's buffer.
- **Congestion window (`cwnd`)** managed by the sender, limiting data injected into the network to avoid causing congestion.

The amount of un-ACKed data a sender can keep outstanding is typically bounded by the smaller of `rwnd` and `cwnd`, minus bytes already in flight. You can picture it as:

```text
sendable window = min(rwnd, cwnd) - bytes_in_flight
```

If `rwnd = 0`, the sender must not send new application data simply because `cwnd` has room. Conversely, if `cwnd` is small due to network congestion while `rwnd` is large, the send limit comes from congestion control.

The Persist Timer handles the situation where the receive window is 0 and a window update might be lost. It does not replace congestion control algorithms and does not increase `cwnd`.

## 3. Window Updates and the Risk of Deadlock

When the receiving application reads data from the socket, space in the receive buffer is freed. The receiver can advertise a new window greater than 0 in a TCP segment carrying an ACK. This notice is commonly called a **window update**.

A window update may be a pure ACK carrying no payload. If this packet is lost, the two endpoints end up with different views:

- The receiver has freed buffer space and believes the sender will resume sending.
- The sender never received the new notification, so it still remembers the window as 0 and sends no new data.

When the sender sends no data, the receiver may have no packets to ACK. When the receiver sends no further window updates, the sender does not know the buffer has space. This is a **zero-window deadlock**.

```mermaid
sequenceDiagram
    participant C as Sender
    participant R as Receiver
    C->>R: Data
    R-->>C: ACK, Window = 0
    Note over R: App reads data; buffer has free space
    R-xC: Window update, Window = 8192 (lost)
    Note over C: Still thinks Window = 0, sends no new data
    Note over R: Waiting for next data
    Note over C,R: Both sides may wait forever without persist probing
```

This is not necessarily an application bug or routing failure. Even a single lost window-update ACK can leave sender and receiver holding mismatched states. TCP needs an independent mechanism to verify whether the window has reopened.

## 4. Persist Timer and Zero-Window Probes

When the sender receives a zero-window advertisement while still having data to send, TCP can start the **Persist Timer**. If the window has not been updated before the timer expires, the sender transmits a **zero-window probe** to prompt the receiver to reply.

A probe is typically a very small TCP segment, often carrying one byte of data or probing at the sequence-number boundary. Exact packet encoding and byte selection can differ across TCP stacks. This is a special probing mechanism to elicit feedback on ACK and receive window; it is not a normal burst of application data.

The receiver responds to the probe with an ACK advertising the ACK number and current window:

- If the buffer is still full, the receiver continues advertising `Window = 0`. The sender stays in persist state and will probe again on its implementation schedule.
- If the application has read data and the buffer has space, the receiver advertises a window greater than 0. The sender updates `rwnd` and resumes transmitting data when other limits permit.

```mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S->>R: ACK received Window = 0
    Note over S: Start Persist Timer
    Note over R: App reads data, window opens but update lost
    S->>R: Zero-window probe (small segment)
    R-->>S: ACK, Window = 8192
    Note over S: Update rwnd; resume sending when cwnd permits
    S->>R: Subsequent data
```

If the initial window update was not lost, the sender receives it and can resume immediately without waiting for a probe. If the probe or the ACK replying to the probe is also lost, the sender can probe again. The Persist Timer is therefore a recovery mechanism for resynchronizing window state after an update is lost.

## 5. A Probe Is Not Ordinary New Data

When the receiver advertises zero window, the sender must not continue sending large amounts of new data beyond the receive window. A zero-window probe is a tiny exception used to confirm window state. It gives the receiver an opportunity to send a fresh ACK even when the sender cannot continue the normal data stream.

A probe may be constructed from already sent bytes or data at the send boundary depending on algorithm and implementation. Consequently, when reading a capture, do not assume every probe is an unsent new application byte. Inspect sequence numbers, payload length, ACK responses, and window state before/after the probe.

If the receiver still reports zero window, the sender must keep honoring that limit. A probe does not permit the sender to bypass flow control. When the receiver advertises a positive window, the sender may only continue within the combined bounds allowed by `rwnd`, `cwnd`, and un-ACKed data.

## 6. Persist Timer vs. RTO, Keepalive, and Tail Loss Probe

These mechanisms can all transmit packets after a wait, yet they solve different problems:

| Mechanism | Trigger Condition | Purpose |
|---|---|---|
| Persist Timer / zero-window probe | Receiver advertises `rwnd = 0`, sender still has data to send | Check whether the window has reopened and prevent deadlock from lost window updates |
| Retransmission Timeout (RTO) | Data was sent but not ACKed within estimated time | Retransmit unacknowledged data |
| TCP keepalive | Connection has been idle long enough per keepalive settings | Check whether the peer still responds and detect dead connections |
| Tail Loss Probe (TLP) | Un-ACKed data sits at the end of a burst, lacking trailing packets to trigger Dup ACKs | Elicit early feedback to detect tail loss |

RTO handles data already sent but not yet acknowledged. Persist handles the state of being unable to send more because the receiver advertised a window of 0, especially if a window update might be lost. Depending on connection state, these timers can coexist for different purposes; do not treat a persist probe as an ordinary retransmission timeout.

Keepalive checks an idle connection even when no application data is waiting to be sent. Persist is only needed when data is waiting to be sent but the sender is blocked by a zero window. TLP handles tail loss in a transmission burst; it is not meant to reopen a receive window.

## 7. Window Scale and How to Read Window Values

The TCP header has a 16-bit Window field. During the handshake, both endpoints can negotiate **Window Scale** to represent receive windows larger than 65,535 bytes. After negotiation, the effective window value is calculated from the Window field and the scale factor advertised by that sender itself.

Window Scale does not change the meaning of zero window. When the Window field has value 0, the advertised window remains 0 after scaling. When the window reopens, the receiver advertises a positive value; the sender interprets that value using the negotiated factor.

Example:

```text
Receiver's Window Scale = 7
Window field in ACK = 64
Effective receive window = 64 × 2^7 = 8192 bytes
```

If an ACK carries a Window field of 0, the sender must not interpret it as permitting 0 × 128 or some small amount of data; the receive window remains closed. When inspecting packet captures, distinguish the raw header value from the scaled value displayed by the tool.

## 8. Avoiding Silly Window Syndrome and Overly Small Updates

If the receiver repeatedly advertises tiny free spaces and the sender transmits corresponding tiny segments, network efficiency can suffer due to high header-to-payload overhead. This phenomenon is associated with **Silly Window Syndrome (SWS)**.

TCP includes recommendations and algorithms to curb sending or advertising overly small windows. The sender may delay sending a tiny amount of data until a suitable size accumulates or delay conditions expire. The receiver may delay a window update until substantial free space is available. Details depend on the algorithm and configuration.

Persist probing is still necessary when the window is 0 and an update might be lost. That does not mean the receiver must immediately advertise every freed byte. A valid window update can open a positive window large enough under SWS avoidance policies.

## 9. Diagnosing Zero-Window Deadlock

When a TCP connection stalls despite no obvious packet loss, check whether the receiver advertised a zero window. A practical workflow:

1. **Identify transmission direction:** note IP addresses, source/destination ports, and determine which host is sending data and which is receiving.
2. **Check ACKs advertising Window = 0:** look at both raw Window and scaled values. Determine when the receiver first closed the window.
3. **Look for window updates:** check whether the receiver sent an ACK with Window greater than 0 after the application read data.
4. **Check for lost packets:** if the receiver shows an update was sent but the sender never saw it, compare captures at both ends and inspect firewalls/NAT/path.
5. **Look for zero-window probes:** check whether the sender emits probe segments after a wait and whether the receiver replies with an ACK carrying the current window.
6. **Correlate with the application:** check whether the receiver is reading the socket, hitting processing bottlenecks, deadlocked in threads, or limited by buffers.
7. **Distinguish from RTO:** check whether the sender is waiting for the window to open or has already-sent un-ACKed data. The two situations have different signatures and timer behaviors.

### Wireshark display filters

| Filter | Purpose |
|---|---|
| `tcp.analysis.zero_window` | Find segments Wireshark identifies as advertising zero window |
| `tcp.analysis.zero_window_probe` | Find probes Wireshark identifies as related to zero window |
| `tcp.analysis.window_update` | Find window updates identified by Wireshark |
| `tcp.window_size_value == 0` | Find segments with raw Window field equal to 0 |
| `tcp.stream eq 0` | Scope analysis to a specific TCP stream |

The `tcp.analysis.*` labels are Wireshark analysis results, not dedicated flags in the TCP header. Field names may vary across versions; use Wireshark's filter suggestions to confirm. Always cross-check ACK number, Window field, sequence number, and inter-packet timing.

### Packet capture with tcpdump

On Linux, you can capture the entire TCP stream to inspect window updates and probes:

```bash
sudo tcpdump -nn -i any -s 0 -w zero-window.pcap 'host 198.51.100.20 and tcp port 443'
```

Replace the example address and port with actual endpoints. Capture both directions and start before the connection stalls. A capture at the sender shows that a probe left the host but does not prove it reached the receiver; a capture at the receiver confirms whether the packet arrived and whether the reply ACK was sent.

### Inspecting sockets and applications

On Linux, `ss -tin` displays internal TCP information for sockets, potentially including RTT, retransmissions, congestion window, and memory details depending on kernel. Use `ss -tinp` with appropriate privileges to associate sockets with processes. On Windows, `Get-NetTCPConnection` helps inspect endpoints and connection state; packet captures typically require Wireshark/Npcap or suitable diagnostic tools to read advertised windows.

On the receiving side, check whether the application reads the socket regularly, whether worker threads are blocked, whether receive buffers are sized appropriately, and whether the host lacks CPU/memory. A prolonged zero window can reflect an application consuming data slower than the network delivers it.

## 10. Incident Analysis Example

A client sends a large dataset to a server. After a while, the server advertises `Window = 0`. The client stops sending new data. The server application finishes processing part of the buffer and sends a window update `Window = 8192`, but the update packet is lost on the way back to the client.

| Time | Observation | Interpretation |
|---|---|---|
| T0 | Server ACKs with Window = 0 | Client stops sending new data |
| T1 | Server reads buffer and sends update Window = 8192 | Receiver now has free space |
| T2 | Update never reaches client | Client still believes window is 0 |
| T3 | Persist Timer expires | Client sends zero-window probe |
| T4 | Server receives probe and replies ACK Window = 8192 | Client learns window is open |
| T5 | Client resumes sending within `rwnd` and `cwnd` limits | Data flow resumes |

If T4 still advertises Window = 0, the client continues persist probing on the TCP stack's schedule. Once the server actually frees buffer space, a subsequent probe will receive an ACK carrying a positive window. If no reply ACK arrives, verify whether probes reach the server, whether the return path is filtered, and whether the connection has other errors.

## 11. Misconceptions to Avoid

**"Zero window means the network is congested."** Incorrect. Zero window is advertised by the receiver to protect its receive buffer. Network congestion is handled by congestion control and `cwnd`.

**"The sender can just keep sending new data when the window is 0."** Incorrect. The sender must obey flow control. A zero-window probe is a small exception to test the window, not permission to keep sending arbitrary data.

**"Persist Timer and RTO are the same."** Incorrect. Persist checks whether the receive window has reopened; RTO handles already-sent data that has not been ACKed.

**"Keepalive can replace persist probing."** Incorrect. Keepalive checks the peer on an idle connection; persist probing handles waiting data blocked by a zero window.

**"A lost window update will automatically be retransmitted immediately."** Not necessarily. A window update can be a pure ACK with no data to retransmit in the ordinary sense. A persist probe gives the receiver an opportunity to send a new ACK with the current window value.

**"A probe means the receiver has opened the window."** Incorrect. The receiver can still respond with Window = 0 if the buffer remains full. The sender only resumes sending new data upon receiving a positive window and having sufficient remaining send allowance.

## 12. Handling and Prevention Principles

When building TCP applications, receivers should read data promptly, avoid holding sockets while processing threads block, and choose buffer sizes suited to consumption rates. Senders should respect the receive window, handle zero-window states cleanly, and avoid generating out-of-bounds traffic trying to "wake up" the peer.

In operations, record window updates, zero-window probes, ACK responses, and intervals between events. If a window update is lost, the Persist Timer helps the connection resynchronize automatically. If the receiver continuously advertises zero window, fix the underlying cause in the application or receive buffer; persist probing only prevents deadlocks from lost updates and cannot create extra buffer capacity or make an application read faster.

The Persist Timer is a safety mechanism for TCP flow control: when a sender is blocked by a zero window and the reopening notice might be lost, small probes prompt the receiver to re-advertise its current state. Distinguishing this mechanism from RTO, keepalive, and TLP helps pinpoint why a TCP connection has stalled and choose the right remediation.
