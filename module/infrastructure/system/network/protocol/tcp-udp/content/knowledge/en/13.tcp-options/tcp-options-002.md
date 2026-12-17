# Window Scale and Scope After the Handshake

## Lesson Objectives

After this lesson, you will be able to:

- Explain the 16-bit limitation of the Window field in the TCP header and why Window Scale is needed.
- Identify the Window Scale option in SYN and SYN-ACK packets.
- Calculate the effective receive window from the Window value and the negotiated shift count.
- Determine the correct shift count applied to each direction of data transmission.
- Explain why the Window field in SYN segments is not scaled and why the option cannot be renegotiated mid-connection.
- Read Window Scale in Wireshark and evaluate its impact on flow control, BDP, and performance.

## 1. Limitation of the basic Window field

TCP uses a 16-bit **Window** field in its header to advertise the amount of data that the endpoint sending the segment is willing to receive from its peer. A 16-bit field can represent values from 0 to 65,535 bytes.

This limit can be too small for high-speed links or paths with large RTT. To utilize a link effectively, the sender generally needs enough data in flight (bytes in flight) around one Bandwidth-Delay Product (BDP):

`BDP = bandwidth × RTT`

For example, a 100 Mbit/s link with an RTT of 40 ms has a BDP of:

`100,000,000 bit/s × 0.040 s = 4,000,000 bits = 500,000 bytes`

If the receive window can advertise at most 65,535 bytes, the sender may become flow-control limited before filling the pipe. Even when the network still has capacity to carry more data, the sender must wait for the receiver to acknowledge bytes and open the window.

**Window Scale** is a TCP option that allows the Window field to be interpreted with a scaling multiplier, enabling advertisement of a receive window larger than 65,535 bytes. This option is negotiated during the TCP handshake and applies to segments after the handshake completes.

## 2. Structure of the Window Scale option

Window Scale has the following fields:

| Field | Value | Meaning |
|---|---:|---|
| Kind | 3 | Identifies the Window Scale option. |
| Length | 3 bytes | Total option length including Kind, Length, and shift count. |
| Shift count | 0–14 | Number of left-shift bits used to interpret the Window field in non-SYN segments sent by the endpoint. |

The option can be visualized as follows:

~~~text
  +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
  | Kind = 3      | Length = 3    |
  +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
  | Shift count   |
  +-+-+-+-+-+-+-+-+
~~~

If the shift count is `s`, the effective receive window is calculated as:

`Effective Receive Window = Window in header × 2^s`

For example, with a Window field of 8,000 and a shift count of 4:

`8,000 × 2^4 = 8,000 × 16 = 128,000 bytes`

The larger the shift count, the larger the window that the same 16-bit value can represent. The maximum shift count according to TCP Window Scale is 14; thus, the maximum value representable with a Window field of 65,535 is:

`65,535 × 2^14 = 1,073,725,440 bytes`

This is the representational limit of the mechanism and does not mean every operating system allocates or advertises a receive buffer that large. The actual size also depends on socket configuration, system memory, and the TCP implementation.

## 3. Negotiation during the three-way handshake

Window Scale is negotiated only in segments with the SYN flag set. Each endpoint sends its own shift count in the SYN it transmits:

- The client advertises the shift count that the server must use to interpret the Window field in segments sent by the client after the handshake.
- The server advertises the shift count that the client must use to interpret the Window field in segments sent by the server after the handshake.

The two directions may use different shift counts. Sending a Window Scale option from only one endpoint does not automatically enable scaling for the connection: **both endpoints must advertise Window Scale in their respective SYN segments**. If either endpoint omits this option, Window Scale is not used on that connection.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN + Window Scale (shift = 7)
    Note over C,S: Shift 7 is the multiplier for Window advertised by the client after the handshake
    S->>C: SYN-ACK + Window Scale (shift = 8)
    Note over C,S: Shift 8 is the multiplier for Window advertised by the server after the handshake
    C->>S: ACK
    Note over C,S: Both sides negotiated successfully
    S->>C: Post-handshake segment, Window interpreted with shift 8
    C->>S: Post-handshake segment, Window interpreted with shift 7
~~~

The key point to remember is that the shift count applies according to the **direction of the segment advertising the Window**. When reading a segment sent by the server, use the shift count that the server sent in the SYN-ACK. When reading a segment sent by the client, use the shift count that the client sent in the SYN.

## 4. The Window field in SYN is not scaled

An important rule of TCP Window Scale is that the Window field in any segment with SYN set is interpreted as its raw 16-bit value, without multiplying by the shift count. This applies to both the initial SYN and the SYN-ACK.

The shift count is used only to interpret the Window field in non-SYN segments, after negotiation has taken place. The final ACK of the handshake and subsequent data/ACK segments may carry a scaled Window.

For example, a server sends a SYN-ACK with:

- Window = 32,768
- Window Scale shift = 8

The receive window advertised in the SYN-ACK itself is 32,768 bytes, not 8,388,608 bytes. If the server later sends a regular ACK with Window = 32,768, that Window field can be interpreted as:

`32,768 × 2^8 = 8,388,608 bytes`

Not applying the shift count to SYN/SYN-ACK is necessary so both endpoints can negotiate before beginning to use scaled values.

## 5. Example of independent calculation per direction

Suppose the client and server negotiate as follows:

| Endpoint sending option | Shift count | Multiplier |
|---|---:|---:|
| Client | 7 | 128 |
| Server | 8 | 256 |

After the handshake:

- The client sends a regular ACK with Window = 12,000. The server uses shift 7 to calculate the window advertised by the client: `12,000 × 128 = 1,536,000 bytes`.
- The server sends a regular ACK with Window = 10,000. The client uses shift 8 to calculate the window advertised by the server: `10,000 × 256 = 2,560,000 bytes`.

| Segment sent from | Raw Window | Applied shift count | Effective Receive Window |
|---|---:|---:|---:|
| Client → Server | 12,000 | 7 (advertised by client) | 1,536,000 bytes |
| Server → Client | 10,000 | 8 (advertised by server) | 2,560,000 bytes |

Do not use the receiving endpoint's shift count to compute the Window in a segment. Identify who sent the segment, and then take the shift count that that same endpoint advertised in its SYN.

## 6. When Window Scale is not negotiated

Window Scale takes effect only when both endpoints send this option in SYN. Several situations prevent scaling from being enabled:

- The client sends Window Scale, but the server does not send it in SYN-ACK.
- The server sends Window Scale, but the client does not send it in SYN.
- The capture starts after the handshake, so the analyst cannot see the negotiated options; this does not mean the connection is not using scaling, only that the current capture lacks evidence to determine it.

If negotiation fails, the Window field in subsequent segments continues to be interpreted directly as a 16-bit value, with no shift. Consequently, a connection can be capped at a maximum receive window of 65,535 bytes even when the path has a much larger BDP.

### Example without Window Scale

The client sends a SYN without Window Scale. The server sends a SYN-ACK also without Window Scale. After the handshake, the server sends an ACK with Window = 60,000. The advertised window is 60,000 bytes; there is no multiplication by 2^s.

If the server sends Window = 0, that is a Zero Window. Window Scale never turns 0 into a nonzero window; `0 × 2^s` is still 0.

## 7. Window Scale cannot be renegotiated mid-connection

Window Scale is an option negotiated in SYN. Once the connection is established, neither endpoint can send a new Window Scale option in a data segment to change the shift count of an active connection.

If an application needs a larger or smaller receive buffer while a connection is running, the operating system can adjust how it advertises Window according to the buffer and internal policies, but it must continue using the shift count negotiated at the start. The application cannot ask TCP to change the shift count mid-session.

This also means a capture containing only mid-session traffic is insufficient to deduce the shift count with certainty, unless the tool already has the handshake context or corresponding connection metadata.

## 8. Relationship with flow control and congestion control

Window Scale expands only the representation of the **Receive Window (`rwnd`)**. It does not directly increase physical bandwidth, replace congestion control, or alter the congestion window (`cwnd`).

A TCP sender is constrained by both the receiver's capacity and network congestion. Conceptually:

`Unacknowledged data in flight ≤ min(rwnd, cwnd)`

- `rwnd` is advertised by the receiver to protect its receive buffer.
- `cwnd` is adjusted by the sender to avoid overloading the network.
- Pacing rate, RTT, MSS, ACKs, and the congestion control algorithm continue to influence the actual transmission rate.

If `rwnd` is smaller than `cwnd`, flow control can be the primary limit. Window Scale allows `rwnd` to exceed 65,535 bytes so that it does not become an artificial bottleneck on high-BDP paths. If `cwnd` is smaller than `rwnd`, congestion control can still limit the amount of data in flight even when the receiver advertises a large window.

## 9. BDP example: why a large window is useful

Suppose a link has:

- Bottleneck bandwidth: 1 Gbit/s.
- Baseline RTT: 50 ms = 0.05 s.

The BDP is:

`1,000,000,000 × 0.05 = 50,000,000 bits`

`50,000,000 / 8 = 6,250,000 bytes ≈ 6.25 MB`

To keep roughly 6.25 MB of data in flight, the receive window must be large enough; otherwise, the sender may become flow-control limited. An unscaled 16-bit Window field can represent at most 65,535 bytes, which is far smaller than the example BDP. With a shift count of 7, a Window value of 48,828 can represent approximately:

`48,828 × 128 = 6,249,984 bytes`

This figure is roughly equal to the 6.25 MB BDP. This illustrates representational capacity and does not mean setting the window equal to BDP is always optimal in every network. Buffers, congestion window, competing traffic, and path characteristics must also be considered.

## 10. Reading Window Scale in Wireshark

To determine the correct multiplier, inspect the TCP stream's handshake:

1. Filter for the initial SYN and expand **Transmission Control Protocol → Options**.
2. Record the Window Scale shift count sent by the client.
3. Open the SYN-ACK and record the shift count sent by the server.
4. Confirm that both segments contain the Window Scale option. If it is missing on one side, do not assume scaling was successfully negotiated.
5. For non-SYN segments, identify the sending endpoint and apply the shift count advertised by that same endpoint.
6. Compare the raw Window against Wireshark's calculated window size if the capture includes the full handshake.

Commonly useful display filters:

| Filter | Purpose |
|---|---|
| `tcp.options.wscale.shift` | Find packets containing the Window Scale shift count field. |
| `tcp.flags.syn == 1` | Show SYN and SYN-ACK packets to check negotiation. |
| `tcp.window_size_value` | View the raw Window value in the header. |
| `tcp.window_size` | View the window calculated by Wireshark when full scale context is available. |
| `tcp.window_size_value == 0` | Find segments advertising a raw Window of 0. |
| `tcp.stream == 0` | Restrict analysis to a specific connection. |

Field names and display formatting may vary across Wireshark versions. If a filter is not recognized, select a packet and inspect TCP Options, Window size value, and Calculated window size directly.

If the capture begins mid-connection, Wireshark may lack the shift counts from SYN/SYN-ACK. In that case, the raw Window value is still readable, but the effective window may not be computed accurately. Obtain a full capture from the handshake or inspect endpoint information if a definitive conclusion is needed.

## 11. Checking on the operating system and application

On Linux, you can inspect some TCP details and socket state with:

~~~bash
ss -tin
~~~

Detailed output varies by kernel and `iproute2` version; it may provide RTT, congestion control info, bytes in flight, and certain window details. To inspect system-wide default/maximum receive buffer settings, you can read:

~~~bash
sysctl net.core.rmem_default
sysctl net.core.rmem_max
~~~

These values are system buffer limits/configurations and do not directly tell you the Window Scale shift count of a specific connection. Actual buffers also depend on socket options and TCP autotuning policies.

On Windows, you can use `Get-NetTCPConnection` to inspect endpoints and connection states; to see TCP windows and negotiated options, a packet capture generally provides more appropriate detail. Specific operating system tools and versions may offer additional TCP statistics or diagnostics.

## 12. Common misconceptions

- **"Window Scale is the receiver's multiplier."** The shift count is advertised by the sending endpoint; the peer uses it to interpret Window in segments sent by that endpoint.
- **"Window in SYN-ACK is also scaled."** The Window field in every segment with SYN set is kept at its raw 16-bit value.
- **"Having only one side send Window Scale is enough."** Both endpoints must advertise the option in SYN for scaling to be enabled for the connection.
- **"Window Scale increases the congestion window."** It expands the representation of the receive window; `cwnd` is a separate quantity managed by the sender.
- **"The shift count can be changed after the connection is established."** The shift count is negotiated during the handshake and remains fixed for the entire connection.
- **"A raw Window of 10,000 always means the receiver only has 10,000 bytes left."** If Window Scale was negotiated, the effective value can be larger according to the sending endpoint's shift count.
- **"A mid-session capture without Window Scale means the connection isn't using it."** The capture may have missed SYN/SYN-ACK; full context is needed to conclude.

## Key takeaways

The TCP Window field is 16 bits wide, so it can represent at most 65,535 bytes without scaling. Window Scale uses option Kind 3, Length 3, and a shift count from 0 to 14 to multiply the Window value in non-SYN segments. Both endpoints must advertise the option in SYN; each endpoint sends its own shift count, which applies to the Window it advertises in post-handshake segments. Window in SYN and SYN-ACK is not scaled, and the shift count cannot be renegotiated mid-session. Window Scale expands the receive window (`rwnd`), without replacing the congestion window (`cwnd`) or congestion control. When analyzing captures, always inspect both SYN segments and use the shift count of the endpoint sending the segment under review.
