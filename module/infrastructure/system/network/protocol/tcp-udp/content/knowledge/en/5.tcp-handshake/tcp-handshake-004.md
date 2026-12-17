# Negotiating MSS, Window Scale, SACK, and Timestamp

The TCP three-way handshake does more than establish connection state and synchronize initial sequence numbers. Both ends also use TCP options in `SYN` and `SYN-ACK` packets to advertise the capabilities they support, thereby improving data transfer efficiency. Four common options are **MSS**, **Window Scale**, **SACK Permitted**, and **Timestamp**.

These options solve different problems. MSS limits the amount of TCP data an endpoint is willing to receive in a single segment; Window Scale expands how the receive window is represented; SACK helps report received data regions outside the contiguous range; Timestamp assists with RTT measurement and detecting stale segments. Understanding the advertisement direction and negotiation conditions of each option helps read packet captures and diagnose TCP performance accurately.

## 1. When Are TCP Options Exchanged?

The base TCP header is 20 bytes long. The `Data Offset` field specifies the TCP header length in 4-byte units. With options, the header can be up to 60 bytes long, meaning at most 40 bytes are available for options and padding.

Options follow a structure consisting of Kind, Length, and kind-specific data. Some options have fixed lengths; some options like SACK have variable length. `NOP` (No-Operation) is commonly used to align options on 32-bit boundaries; `EOL` (End of Option List) marks the end of the option list.

Capability-negotiation options typically appear in `SYN` and `SYN-ACK`, since this is when both ends exchange information before normal data transfer. Not every option is resent in every segment:

| TCP option | Kind | Typical Length | Role |
|---|---:|---:|---|
| MSS | 2 | 4 bytes | Advertises the maximum TCP data size the option sender is willing to receive in one segment |
| Window Scale | 3 | 3 bytes | Advertises the scaling factor for the Window field in the option sender's receive direction |
| SACK Permitted | 4 | 2 bytes | Indicates the sender supports receiving Selective Acknowledgment information |
| SACK | 5 | Variable | Reports received data blocks outside the contiguous range confirmed by cumulative ACK |
| Timestamp | 8 | 10 bytes | Exchanges timestamps to support RTT measurement and PAWS |

MSS, Window Scale, and SACK Permitted are advertised only in segments with the `SYN` flag set. Timestamp is negotiated during the handshake and, if enabled for the connection, typically appears in subsequent TCP segments (except RST). SACK blocks are sent in ACK segments when needed to report non-contiguous received data regions.

## 2. Option Exchange During the Three-Way Handshake

Suppose both client and server support all four features. The example below uses illustrative values to show that each end advertises its own receiving capabilities:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN: MSS=1460, WS=7, SACK-Permitted, TSval=100000
    S->>C: SYN-ACK: MSS=1440, WS=8, SACK-Permitted, TSval=700000, TSecr=100000
    C->>S: ACK: TSval=100001, TSecr=700000
    C->>S: TCP data (negotiated options are used)
    S-->>C: ACK / TCP data
```

Each MSS or Window Scale value in SYN describes the capability of the option sender. The client sending MSS 1460 means it advertises the ability to receive a maximum TCP payload of 1460 bytes in one segment according to its MSS limit; the server uses that information when sending data back to the client. Similarly, MSS 1440 in SYN-ACK is the limit the server advertises for the data direction from the client to the server.

Window Scale is also directional. The client sends shift 7 so the server knows how to interpret the Window field advertised by the client after the handshake. The server sends shift 8 so the client can interpret the Window field advertised by the server. SACK Permitted and Timestamp are used according to their agreed mechanisms only when both ends advertise compatible support.

If an option is absent or not supported by both ends as required, TCP can still establish the connection using basic mechanisms. The connection can operate but may be more constrained, such as being unable to scale the receive window or recovering from packet loss less efficiently.

## 3. MSS: Advertising Receivable Segment Size

**MSS (Maximum Segment Size)** is the maximum amount of TCP data an endpoint is willing to receive in a single segment, excluding the TCP header and IP header. The MSS option is sent in SYN. Each end advertises its own MSS; this value governs the data size the peer should send toward the advertising side.

For example, the client advertises MSS 1460 and the server advertises MSS 1360:

- When the server sends data to the client, the server must respect the MSS 1460 advertised by the client.
- When the client sends data to the server, the client must respect the MSS 1360 advertised by the server.

The two sides do not negotiate a single shared MSS number. Each direction has its own receive limit. When choosing the actual segment size, the sender must also consider Path MTU, IP/TCP option headers, receive window, congestion window, and the amount of data available to send.

### How Does MSS Relate to MTU?

With a 1500-byte MTU, no IP options, and a 20-byte base TCP header, typical MSS values are:

| IP version | Calculation | Illustrative MSS |
|---|---|---:|
| IPv4 | 1500 − 20-byte IPv4 header − 20-byte TCP header | 1460 bytes |
| IPv6 | 1500 − 40-byte IPv6 header − 20-byte TCP header | 1440 bytes |

MSS is not MTU. MTU limits the entire IP packet on a link; MSS limits the TCP data in a segment. TCP options such as Timestamp make the TCP header longer than the base header, so the sender needs to account for this overhead when building packets to avoid exceeding the Path MTU. VPN tunnels or encapsulation can also make the Path MTU smaller than the local interface's MTU.

The MSS option does not automatically discover the smallest MTU along the entire path. Path MTU Discovery (PMTUD) and MSS clamping techniques on intermediary devices can be used to handle paths with smaller MTUs. If the advertised MSS is too large or required ICMP messages are blocked, a connection may exhibit the symptom where small data transfers succeed while large packets fail.

## 4. Window Scale: Expanding the Receive Window

TCP uses the 16-bit `Window` field to advertise the **receive window (rwnd)**, which is the amount of unacknowledged data the receiver can still accept. Without Window Scale, the maximum value of this field is 65,535 bytes. On paths with high bandwidth and large RTT, 65 KB can be too small to keep enough data in flight and utilize the available bandwidth.

The **Window Scale option** allows the Window field after the handshake to be interpreted using a power-of-2 multiplier. The option has a shift value from 0 to 14; the multiplier is `2^shift`. If an end advertises shift 7, the Window field sent by that end after the handshake is multiplied by 128 to compute the actual receive window.

Example:

```text
Window field in segment = 20,000
Window Scale advertised by segment sender = 7
Advertised receive window = 20,000 x 2^7
                          = 2,560,000 bytes
```

The key point is that each side advertises the scaling factor for its own receive window. Client and server may use different shift values. Both sides must send the Window Scale option in their respective SYNs for scaling to be used on the connection. The Window value inside SYN and SYN-ACK themselves is not scaled; applying the factor begins after the handshake completes.

Window Scale expands the **receive window**, not the congestion window. `rwnd` protects the receiver's buffer; `cwnd` is managed by the sender to control how much data is injected into the network under congestion control algorithms. The amount of unacknowledged data the sender can keep in flight is typically limited by the smaller of `rwnd` and `cwnd`.

If Window Scale is not negotiated, TCP still works, but the Window field can represent at most 65,535 bytes. On high-RTT connections, this can cap throughput even when bandwidth remains available on the path.

## 5. SACK Permitted and Selective Acknowledgment

A regular cumulative ACK confirms the next byte the receiver is expecting. This indicates the contiguous data received, but does not fully describe data regions beyond a lost gap.

For example, the receiver gets bytes `[1000, 2000)`, misses `[2000, 3000)`, yet still receives `[3000, 4000)` and `[4000, 5000)`. The cumulative ACK remains `2000`, because byte 2000 is the first missing byte. If SACK was negotiated, the receiver can additionally report the block `[3000, 5000)` to let the sender know that data beyond the gap has arrived.

**SACK Permitted** is option Kind 4, Length 2, sent in SYN to announce that the sender is willing to receive the SACK option from the peer. When one end advertises SACK Permitted, the peer can send the **SACK option** (Kind 5) in ACKs sent to that end to list one or more byte blocks received outside the contiguous region confirmed by the cumulative ACK. For SACK to be used in both directions, both ends must advertise SACK Permitted in their SYNs.

SACK helps the sender identify missing regions more accurately and retransmit only necessary data, instead of having to guess from duplicate ACKs. It is especially useful when multiple segments are lost within the same transmission window. However:

- Cumulative ACKs continue to be used; SACK supplements information about received regions.
- SACK does not mean the application has read or processed the data.
- SACK blocks are constrained by the remaining TCP option space in the ACK segment.
- If SACK Permitted is not negotiated by both ends, the connection can still use cumulative ACKs and other TCP recovery mechanisms.

SACK does not replace retransmission. It provides additional information so the sender can decide which data needs to be retransmitted, thereby improving packet-loss recovery efficiency.

## 6. Timestamp: RTT Measurement and Sequence Protection

The **Timestamp option** (Kind 8, Length 10) carries two 32-bit values:

- `TSval` (Timestamp Value): a timestamp value generated by the sender, typically incrementing according to TCP's internal timestamp clock.
- `TSecr` (Timestamp Echo Reply): echoes back the most recent TSval received by the sender from the peer.

During the handshake, the client sends TSval in SYN. The server puts its own TSval into SYN-ACK and sets TSecr to the value received from the client. The client responds with an ACK whose TSecr echoes the server's timestamp. If Timestamp is negotiated, this option typically continues appearing in subsequent TCP segments.

Timestamp serves two main purposes:

1. **RTT measurement:** when the sender receives an echoed timestamp reply, it can compute a round-trip time sample without relying solely on matching ACKs to sent segments. TCP still uses its own RTT and RTO estimation algorithms.
2. **PAWS (Protection Against Wrapped Sequences):** on high-speed connections, the 32-bit sequence number space can wrap around in a relatively short time. Timestamp helps the receiver recognize an old segment with an outdated TSval and avoid confusing it with new data after sequence numbers have wrapped.

TSval is not wall-clock time or a UTC timestamp. It is a TCP timestamp counter; its unit and tick frequency depend on the implementation. TSval should not be used to infer absolute real-world time between two machines.

Timestamp is used only when both ends negotiate support during the handshake. If the option is stripped or not accepted by both ends, TCP can still operate, though it loses the benefits associated with timestamps and PAWS.

## 7. Comparing the Four Options and Negotiation Conditions

| Option | When Sent? | Requires Both Ends to Support? | Main Benefit |
|---|---|---|---|
| MSS | SYN and SYN-ACK | Each end advertises its own receive MSS | Limits TCP payload size according to receive capability |
| Window Scale | SYN and SYN-ACK | Yes; both SYNs must include the option | Allows receive window larger than 65,535 bytes |
| SACK Permitted | SYN and SYN-ACK | Yes; both ends must permit SACK | Enables reporting of received data blocks |
| Timestamp | SYN and SYN-ACK, then on segments as agreed | Yes; bidirectional timestamp exchange | Supports RTT measurement and PAWS |

Options can appear in different orders within the TCP header. One should not rely on fixed positions for MSS, Window Scale, or Timestamp when reading raw bytes; use Wireshark's parser or inspect Kind/Length fields to identify them accurately.

Total TCP option length is limited by the 60-byte maximum header size. Since the base header occupies 20 bytes, at most 40 bytes remain for options and padding. Timestamp, MSS, Window Scale, and SACK Permitted can appear together, while SACK block options in subsequent ACKs must share that limited space with other options.

## 8. Observing Options in Wireshark and tcpdump

When checking option negotiation, capture packets from the beginning of the connection to see both SYN and SYN-ACK. Starting only after the connection is established may miss options that appear solely during the handshake, such as MSS, Window Scale, and SACK Permitted.

In Wireshark, use the following display filters to find relevant packets and fields:

| Display filter | Description |
|---|---|
| `tcp.flags.syn == 1` | Find SYN and SYN-ACK |
| `tcp.flags.syn == 1 && tcp.flags.ack == 0` | Find initial SYNs only |
| `tcp.options.mss_val` | Segments with the MSS option |
| `tcp.options.wscale.shift` | Segments with the Window Scale option |
| `tcp.options.sack_perm` | Segments with SACK Permitted |
| `tcp.options.timestamp.tsval` | Segments with the Timestamp option |
| `tcp.options.sack_le` | Segments with SACK blocks |

In packet details, expand `Transmission Control Protocol` → `Options` to inspect each option's Kind, Length, and value. Compare SYN with SYN-ACK to determine what capabilities each side advertised. For Window Scale, note each side's individual shift and apply it to the Window field sent by that exact side after the handshake.

On Linux, tcpdump can be instructed to decode TCP options in detail on SYN segments:

```bash
sudo tcpdump -nn -vvv -i any 'tcp[tcpflags] & tcp-syn != 0'
```

The `-vvv` option requests more verbose decoding; syntax and displayed fields depend on the tcpdump version. Wireshark is generally more convenient when comparing options and tracking SACK blocks across an entire stream.

### Signs to Watch For

- **Different MSS between SYN and SYN-ACK:** this is normal because each side advertises its own receive limit. Check MSS for the appropriate data direction.
- **No Window Scale in one SYN:** scaling may not be negotiated for the connection. Check both SYNs; if one side does not send the option, scaling is not used.
- **SACK Permitted appears on only one side:** only the direction sending SACK to the side that advertised the option is permitted; full bidirectional SACK capability is not available.
- **SYN has Timestamp but SYN-ACK does not:** Timestamp may not have been negotiated or the option was altered in transit. Compare captures at both ends to spot an intervening device modifying options.
- **Duplicate ACKs without SACK blocks:** either SACK was not negotiated, or non-contiguous reception conditions have not triggered SACK blocks.
- **Small Window field even with Window Scale enabled:** check the raw value, the shift of the correct sender, and the receive buffer. Do not confuse receive window with congestion window.

## 9. Common Misconceptions

**“MSS in SYN specifies the segment size the SYN sender itself will send.”** Incorrect. MSS is the TCP payload limit that the SYN sender advertises it is willing to receive. The peer uses that value when sending data back.

**“Both ends pick a single shared MSS using the smaller value.”** Inaccurate. Each end advertises its own receive MSS; the sending limit in each direction is determined from the MSS advertised by the receiver, and is also constrained by PMTU and other sending conditions.

**“Window Scale multiplies every Window field, including in SYN.”** Incorrect. The Window field in SYN and SYN-ACK is not scaled. The factor applies only to the Window field in segments after the handshake completes and only when both ends sent the Window Scale option.

**“SACK replaces cumulative ACKs.”** Incorrect. Cumulative ACKs still confirm the contiguous byte portion; SACK supplements received regions beyond a gap.

**“Timestamp is the sender's real-world time.”** Incorrect. TSval is a TCP timestamp counter, not wall-clock time. It serves transport mechanisms such as RTT measurement and PAWS.

**“Missing a TCP option means the connection will definitely fail.”** Incorrect. These options enhance efficiency or extend capabilities. TCP can still establish a connection with its basic feature set if some options are unsupported or not negotiated.

## 10. How to Analyze a Real Handshake

When reading a packet capture, find the initial SYN and record MSS, Window Scale, SACK Permitted, Timestamp, and the Window field. Next, inspect SYN-ACK to see what values the server advertised. Finally, examine the handshake-completing ACK and the first data segments to verify whether Timestamp, Window scaling, and SACK are being used properly.

Do not interpret an option merely from its name. MSS describes receive capability in the reverse direction; Window Scale describes how to interpret the receive window sent by the advertiser; SACK Permitted enables reporting data blocks; Timestamp assists RTT measurement and detects stale segments. Placing each value into the right transmission direction helps pinpoint why a connection suffers low throughput, poor packet-loss recovery, or differing behavior across hosts.
