# Analyzing the Sequence of Handshake, Data Transfer, and Connection Teardown

A user reports "API connections work intermittently." DNS returns the right IP, a `ping` succeeds, and the operations team sees `TCP Retransmission` in Wireshark. Immediately concluding "the network is dropping packets" or adjusting timeouts by guesswork can miss the real truth: **did TCP SYN never receive SYN-ACK, did the backend actively send RST, did the application wait too long for data, or did the connection close normally via FIN?** Each case requires a completely different fix.

Wireshark helps reconstruct the **sequence of events along a flow's path**, rather than just spotting one red-highlighted row. By identifying client/server direction, reading TCP flags, `Sequence Number`, `Acknowledgment Number`, payload length, window advertisements, and timestamps, we can provide evidence for the **three-way handshake, data transfer, retransmissions, flow control, and connection termination**. However, capturing at a single vantage point **does not prove every packet reached the other end**; accurate analysis always documents capture location, clock synchronization, and observation limits.

This lesson belongs to the **Wireshark Analysis** chapter in the **NETWORK_TROUBLESHOOTING** module. The overarching goal is to diagnose incidents from symptoms and scope, verify DNS/IP/routing/TCP/TLS/HTTP via packets and logs, and isolate root causes before proposing configuration changes.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify a TCP flow via its **5-tuple** (source/destination IP and port, protocol) and `tcp.stream`, distinguishing client→server from server→client directions.
2. Recognize **SYN, SYN-ACK, ACK**, and TCP options during the three-way handshake, and read relative/absolute sequence/ACK numbers accurately.
3. Track **TCP data segments, cumulative ACKs, SACK, sliding receive window**, retransmissions, and the difference between application messages and TCP segments.
4. Read **FIN, ACK, RST**, half-close, normal vs. abnormal teardown, and explain the limits of observing `TIME_WAIT` in packet captures.
5. Use **capture filters and display filters** with proper syntax; isolate a stream in Wireshark and inspect Packet Details, Follow TCP Stream, Expert Information, Conversations, and I/O/RTT/sequence graphs.
6. Distinguish **Wireshark heuristics** (`TCP Retransmission`, `Out-of-Order`, `Dup ACK`) from verified packet loss, accounting for asymmetric captures and NIC offload.
7. Separate TCP from **TLS handshakes, HTTP/1.1, HTTP/2/gRPC, and QUIC/HTTP/3**; never assume a working TCP connection guarantees application health.
8. Construct an evidence-backed timeline across client/server/proxy, state uncertainties, complete an investigation report, and propose safe verification tests.

The ranges `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` are documentation addresses; hosts `198.51.100.10` and `203.0.113.20` below are illustrative endpoints only. Practice solely on systems, network interfaces, and data you are authorized to inspect; never capture third-party traffic or decrypt sensitive data without authorization.

## 2. Before Opening Wireshark: Define the Question and Vantage Point

### 2.1. From Symptom to Specific Flow

A far more useful description than "API is slow" is:

~~~text
Symptom: HTTPS GET /api/items intermittently times out after 8 s
Timestamp: 2026-12-08 09:42:11 UTC
Client: 198.51.100.10, TCP source port 53214
Destination from DNS: api.example.com -> 203.0.113.20:443
TCP outcome: unknown; TLS/HTTP outcome: client timeout
Capture source A: client NIC, interface eth0
Capture source B: backend/proxy NIC, interface ens160
Request ID if available: req-2459
Initial hypothesis: TCP SYN is dropped or server is unresponsive
~~~

The example addresses are not live Internet routes. One hostname may resolve to multiple A/AAAA records, and proxies or NAT may alter IPs/ports between two capture points. Before filtering, verify **which destination IP the client actually connected to**, rather than relying on DNS records seen from a different machine.

### 2.2. 5-Tuple and Observation Point

A TCP flow is identified by the tuple:

\[
(\text{source IP},\ \text{source port},\ \text{destination IP},\ \text{destination port},\ \text{TCP})
\]

For example:

~~~text
Client side:
198.51.100.10:53214  ->  203.0.113.20:443/TCP

After SNAT at gateway (hypothetical):
192.0.2.55:42001     ->  203.0.113.20:443/TCP
~~~

Two packet captures can describe **one logical session** yet have different 5-tuples due to NAT. Use NAT translation logs or flow IDs to correlate them rather than mechanically applying a pre-NAT source IP filter to a post-NAT capture.

~~~mermaid
flowchart LR
    C["Client application"] --> A["Capture A: client NIC"]
    A --> N["Router / firewall / NAT"]
    N --> B["Capture B: server NIC"]
    B --> S["Application server"]
~~~

Capturing at A proves packets were observed at A, not that B received them. Concurrent captures at B and A help isolate forward vs. return paths, though you must also check for wrong interfaces, capture-tool drops, clock skew, and NAT/proxy modifications.

### 2.3. Capture Filters vs. Display Filters

A **capture filter** applies during recording, usually in libpcap/BPF syntax. It reduces recorded volume but can discard crucial evidence if overly narrow.

~~~text
tcp and host 203.0.113.20 and port 443
tcp and src host 198.51.100.10
ip6 and tcp port 443
~~~

A **display filter** operates in Wireshark after frames are loaded; its syntax uses field names and operators:

~~~wireshark
tcp
tcp.port == 443
ip.addr == 203.0.113.20
tcp.stream == 7
tcp.flags.syn == 1
~~~

Do not paste `tcp.stream == 7` into a capture filter: it is a display field created only after Wireshark dissects streams. Conversely, `tcp and host 203.0.113.20` is a capture filter expression, not standard display filter syntax.

### 2.4. Capturing at the Right Hop and Privacy

- Pick the real interface: Wi-Fi, Ethernet, tunnel/VPN, pod veth, bridge, or cloud mirror depending on the target hop.
- Use an appropriate snapshot length (`snaplen`): truncating too aggressively can strip TCP options or needed application headers.
- Record UTC timestamps, timezones, time sources, and host clock synchronization; without sync, **never interpret timestamp differences across two PCAPs as exact one-way delay**.
- Enforce time/size caps, sensible filters, and inspect capture-engine dropped packet counters.
- Even with TLS, PCAPs reveal hostnames, IPs, message lengths, and sensitive metadata despite encrypted payloads; manage access, retention, and storage carefully.
- Never upload production PCAPs or TLS key logs to public services outside approved workflows.
- Host-based captures can reflect GRO/LRO/TSO/checksum offload, producing "virtual" super-packets larger than wire packets or causing Wireshark to flag invalid checksums. Account for capture vantage and offload before claiming network corruption.

## 3. Lifecycle Overview of a TCP Connection

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN, seq=x
    S-->>C: SYN+ACK, seq=y, ack=x+1
    C->>S: ACK, seq=x+1, ack=y+1
    Note over C,S: ESTABLISHED (ready to exchange bytes)
    C->>S: PSH/ACK or ACK + data, len=n
    S-->>C: ACK, ack=x+1+n
    S-->>C: ACK + response data, len=m
    C->>S: ACK, ack=y+1+m
    C->>S: FIN+ACK, seq=x+1+n
    S-->>C: ACK, ack=x+2+n
    S-->>C: FIN+ACK, seq=y+1+m
    C->>S: ACK, ack=y+2+m
~~~

This is an idealized diagram: data may span many segments, involve TCP options, piggybacked ACKs, delayed ACKs, ACK-only packets, SACK, retransmissions, FIN paired with data, or the server closing before the client. Do not expect sequence lines in a real log to stay this simple when extra data flows.

**Key rules for reading captures:**

- **SYN** initiates sequence synchronization and option exchange; **SYN consumes one sequence number**.
- **ACK** confirms contiguous bytes received up to `ACK - 1`; **ACK-only consumes zero sequence space**.
- **Data** consumes sequence space equal to **TCP payload byte count**, not packet count.
- **FIN** signals no more data in one direction and **consumes one sequence number**.
- **RST** signals connection reset/abort, not a graceful close like FIN.

## 4. TCP Three-Way Handshake: Reading SYN, SYN-ACK, ACK Correctly

### 4.1. Sample Trace with Absolute Sequence Numbers

Suppose the client picks initial sequence number (ISN) `1000` and the server picks ISN `7000`:

| # | Direction | Flags | Absolute Seq | Absolute Ack | TCP Payload | Interpretation |
| --- | --- | --- | ---: | ---: | ---: | --- |
| 1 | C→S | SYN | 1000 | — | 0 B | Client starts, proposes options |
| 2 | S→C | SYN, ACK | 7000 | 1001 | 0 B | Server acknowledges SYN and sends ISN |
| 3 | C→S | ACK | 1001 | 7001 | 0 B | Client acknowledges server SYN |
| 4 | C→S | ACK + data | 1001 | 7001 | 120 B | Client sends bytes 1001–1120 |
| 5 | S→C | ACK | 7001 | 1121 | 0 B | Server received contiguously through byte 1120 |

These ISNs are illustrative for arithmetic; in real connections they are randomized/unpredictable by the OS stack. If Wireshark enables **Relative sequence numbers**, it shows client SYN Seq=0, server SYN Seq=0, and initial ACKs as 1. Never confuse UI "Seq=0" with a real ISN of 0.

### 4.2. SYN Consumes One Sequence Number Even Without Application Data

General formula for sequence progression:

\[
\text{NextSeq} = \text{Seq} + \text{TCP payload bytes} + \mathbf{1}_{SYN} + \mathbf{1}_{FIN}.
\]

Here, `1` represents one sequence unit for SYN or FIN when the flag is set. For example:

- Client SYN Seq=1000, Len=0 → next expected = 1001.
- Client sends 120 B from Seq=1001 → next expected = 1121.
- Client FIN Seq=1121, Len=0 → next expected = 1122.

A packet with ACK set and no payload, SYN, or FIN **does not advance Seq**.

### 4.3. Reading ACK as "Next Expected Byte"

`Ack=1121` means the ACK sender has **contiguously received every byte prior to 1121** in the peer's sequence space (modulo 2³²)—not necessarily that the application finished processing those 120 B.

ACK is not a "count of packets received." With delayed or piggybacked ACKs, one ACK can confirm several TCP segments. If a gap occurs, the cumulative ACK stalls even as later segments arrive; **SACK blocks** report non-contiguous byte ranges received beyond the gap.

### 4.4. What Do SYN and SYN-ACK Prove?

Seeing:

~~~text
C -> S: SYN
S -> C: SYN,ACK
C -> S: ACK
~~~

provides evidence that the TCP three-way handshake occurred along the observed path. **It does not prove the TLS handshake or HTTP request succeeded.** A client may close right after the ACK, a gateway may reset, or the backend may fail before exchanging data.

Seeing only client SYNs with no reply may indicate a timeout from routing/ACL/firewall/listener/drop, or a one-way capture. **Never assume the server did not receive the SYN** without server-side captures or logs.

## 5. Calculating Data Lengths and TCP Segment Boundaries

### 5.1. TCP Is a Byte Stream and Does Not Preserve Message Boundaries

An application sending a 600 B HTTP request may see TCP split it across 2 segments or merge it with adjacent writes depending on the stack. Conversely, one TCP segment can carry part of a TLS record or multiple records. The `PSH` flag **is not a reliable HTTP message delimiter** and does not guarantee the application executed exactly one `read()`.

Example:

~~~text
Client app calls write() totaling 600 B
  TCP segment 1: Seq=1001, Len=400
  TCP segment 2: Seq=1401, Len=200
Server ACK: Ack=1601
~~~

Ack=1601 proves **600 contiguous bytes** arrived in TCP sequence space; it says nothing about whether the HTTP server parsed or committed the transaction.

### 5.2. ACKs Can Piggyback on Data

A server packet can carry response data while acknowledging the request:

~~~text
S -> C: Flags=ACK, Seq=7001, Ack=1601, TCP Len=200
C -> S: Flags=ACK, Seq=1601, Ack=7201, TCP Len=0
~~~

The server confirmed the 600 B request and returned 200 B of response simultaneously. Client `Ack=7201` confirms the 200 B response. Do not expect a separate ACK-only packet for every data segment.

### 5.3. TCP Sequence Number Wraparound and Reassembly

Sequence numbers are 32-bit and can wrap; Wireshark applies analysis/reassembly logic to follow the byte stream. In long-lived or high-volume connections, naive raw integer `Ack - Seq` math can fail around wraparound. Prefer relative sequence numbers/graphs and TCP segment lengths per direction.

TCP reassembly requires all intervening segments to reconstruct TLS/HTTP; if a capture drops mid-stream packets, Wireshark may fail to decode the application protocol even though end-to-end TCP worked normally.

## 6. TCP Options and Handshake Parameters

TCP options negotiated in SYN/SYN-ACK affect how performance is interpreted:

| Option | Typically Observed | Meaning and Limitations |
| --- | --- | --- |
| **MSS** | `Maximum segment size` in SYN | Max TCP payload size the option sender wishes to receive (based on IP header assumptions); not full-path MTU |
| **Window Scale** | SYN/SYN-ACK, shift count | Multiplier used to interpret the 16-bit advertised receive window on eligible connections |
| **SACK Permitted** | SYN/SYN-ACK | Both peers advertise support for Selective Acknowledgment on the connection |
| **Timestamps** | TSval/TSecr when enabled | Aids RTT estimation/PAWS; not UTC wall-clock time by default |
| **ECN** | Flags/options where negotiated | Detects explicit congestion signaling when supported and negotiated |
| **TCP Fast Open** | Only in supporting setups | Can carry data inside SYN conditionally; do not assume SYN is always 0-payload across all extensions |

### 6.1. MSS Differs from Path MTU

On standard IPv4/Ethernet with 1500 B L3 MTU and optionless TCP/IPv4 headers, MSS is around 1460 B. With a 40 B IPv6 base header + 20 B TCP header, MSS is typically around 1440 B for a 1500 MTU, before extension headers/options.

These are idealized values. Actual path MTU can be lower due to tunnels/VPN/PPPoE/overlays; TCP options and IPv6 extension headers also impact segment sizing. Never tune MSS clamping by guesswork from a single SYN; inspect actual packet sizes, ICMP/ICMPv6 Packet Too Big messages, retransmissions, and PMTU on the exact path.

### 6.2. Window Scale Is Negotiated Only During the Handshake

A raw advertised window `Win=65535` is not necessarily an effective 65,535 B window if window scaling was negotiated. When SYN is absent from a capture, Wireshark cannot learn the window scale and may misread window sizes or zero-window conditions. Do not conclude a server is advertising "too small a window" from a mid-stream packet captured without the handshake.

### 6.3. SACK Reveals Missing Gaps

When a receiver gets byte ranges beyond a missing gap, cumulative TCP ACK stays pinned at the first missing byte, while SACK blocks advertise subsequent received ranges. SACK enables selective retransmission without resending everything. Enable Wireshark's SACK view and ensure bidirectional capture; **not every DUP ACK carries SACK**, and implementations vary.

## 7. Wireshark Workflow to Read One Conversation Accurately

### 7.1. Selecting the Stream

Procedure:

1. Open the PCAP/PCAPNG from the verified source, noting interface, capture window, and active filters.
2. Locate SYNs with display filter `tcp.flags.syn == 1 && tcp.flags.ack == 0` if the handshake was captured.
3. Pick a packet of the target session, right-click → **Conversation Filter → TCP** or **Follow → TCP Stream** depending on UI version.
4. Record the session's `tcp.stream` value, e.g., `7`.
5. Filter `tcp.stream == 7`; verify the 5-tuple and connection direction before drawing conclusions.
6. Set time display columns appropriately (absolute UTC and relative/delta) to compare delays.
7. Expand **Packet Details → Transmission Control Protocol** to examine flags, Seq, Ack, Len, window, options, and Wireshark analysis.
8. Check **Statistics → Conversations** and **Expert Information** for overview, then verify individual frames and context before concluding.

`tcp.stream` is a **local index assigned by Wireshark per file after dissection**, not a wire-level TCP connection ID; another capture may assign a different index to the same logical connection.

### 7.2. Relative vs. Absolute Sequence Numbers

Wireshark has a preference to show relative sequence numbers (often enabled by default depending on version/profile). Always state which mode is used in lessons or reports:

~~~text
Wireshark relative:
  C -> S SYN       Seq=0
  S -> C SYN,ACK   Seq=0, Ack=1
  C -> S ACK       Seq=1, Ack=1

With hypothetical absolute ISNs:
  C ISN=1000, S ISN=7000
  C -> S SYN       Seq=1000
  S -> C SYN,ACK   Seq=7000, Ack=1001
  C -> S ACK       Seq=1001, Ack=7001
~~~

Never compare relative Seq numbers across two independent PCAPs as if they were identical absolute values: a mid-stream capture chooses a different base. When correlating across captures, use raw TCP sequence values, tuples, and timestamps.

### 7.3. Follow TCP Stream and Privacy

**Follow TCP Stream** reconstructs the bidirectional application byte stream seen by Wireshark. Plain HTTP reveals headers/bodies; HTTPS without TLS secrets reveals only encrypted bytes and TLS structure. Never run "Follow TCP Stream" and mistake ciphertext for missing HTTP.

Follow Stream can expose credentials/cookies/tokens if traffic is unencrypted or lawfully decrypted. Access and store only in authorized environments, and redact before pasting into tickets.

## 8. Frequently Used Display Filters

| Purpose | Display Filter | Interpretation |
| --- | --- | --- |
| Single TCP conversation | `tcp.stream == 7` | Based on stream index in the current capture |
| Initial SYN only (no ACK) | `tcp.flags.syn == 1 && tcp.flags.ack == 0` | Finds new open attempts, including SYN retransmissions |
| SYN-ACK | `tcp.flags.syn == 1 && tcp.flags.ack == 1` | Finds handshake replies |
| RST | `tcp.flags.reset == 1` | Finds resets; verify origin and reason |
| FIN | `tcp.flags.fin == 1` | Finds send-direction closures |
| ACK flag | `tcp.flags.ack == 1` | Does not mean ACK-only; data packets usually carry ACK too |
| TCP payload | `tcp.len > 0` | Segments carrying TCP payload |
| TCP retransmission heuristic | `tcp.analysis.retransmission` | Indicates segments flagged as retransmitted by Wireshark |
| Fast retransmission heuristic | `tcp.analysis.fast_retransmission` | Often linked to duplicate ACK/SACK patterns |
| Out-of-order heuristic | `tcp.analysis.out_of_order` | Does not by itself prove drop/loss |
| Duplicate ACK heuristic | `tcp.analysis.duplicate_ack` | Cross-check ACK numbers and timing |
| Zero window | `tcp.analysis.zero_window` | Receiver advertises zero remaining receive window |
| Window update | `tcp.analysis.window_update` | Receiver announces increased window |
| TCP for one IP | `ip.addr == 203.0.113.20 && tcp` | IPv4 only; use `ipv6.addr` for IPv6 |
| TCP with IPv6 endpoint | `ipv6.addr == 2001:db8::20 && tcp` | Requires actual IPv6 address in the capture |

Names of `tcp.analysis.*` fields reflect Wireshark's inference under capture/config conditions, **not wire-level TCP flags**. Field names and menus vary by version; use display filter autocomplete and Wireshark docs for your version.

Classification filters do not replace inspecting the entire stream. Filtering solely `tcp.analysis.retransmission` hides the SYN, ACK, FIN, and preceding request; start with `tcp.stream == N`, then use analysis flags to ask targeted questions.

## 9. Reading Timestamps and RTT Rather Than Frame Colors

### 9.1. Three Different Clocks

Wireshark can display:

- **Absolute time**: capture timestamp per frame, for correlating with system logs.
- **Relative time**: elapsed time since capture start or a marked reference packet.
- **Delta time**: interval between consecutive captured or displayed frames, not automatically network latency.
- **TCP ACK RTT (analysis)**: estimated from a segment and its matching ACK at the **same capture point**, not total HTTP response time.

Example:

~~~text
09:42:11.000 C -> S SYN
09:42:11.040 S -> C SYN,ACK
09:42:11.041 C -> S ACK
09:42:11.050 C -> S TLS ClientHello
09:42:11.160 S -> C TLS ServerHello + ...
~~~

40 ms from SYN→SYN-ACK at the client approximates handshake RTT (including server stack time and capture effects), **not proof that one-way transit is 20 ms**. The ClientHello→ServerHello gap includes RTT, TLS server processing, queuing, and capture delays; isolate components with evidence.

### 9.2. Filtered Views Skew Measurements

If a display filter shows only `tcp.len > 0`, ACK-only packets disappear. Measuring the gap between two data packets and calling it RTT produces wrong conclusions. Clear restrictive filters, inspect the full stream, use TCP Stream Graphs/RTT Graph where supported, and state algorithm limitations.

When two host PCAPs have 120 ms clock skew, never subtract timestamps directly to assert path delay. Use NTP/PTP/clock offset evidence and matching sequence/ACK anchors for controlled estimation.

### 9.3. I/O Graphs Do Not Pinpoint Bottlenecks by Themselves

**Statistics → I/O Graphs**, Conversations, and TCP Stream Graphs (Sequence Number, Time-Sequence/Stevens, Throughput, RTT depending on version) expose throughput and pauses. A flat gap on a graph might reflect **the app having nothing to send**, a small receive window, packet loss, capture drops, or idle time. Cross-check ACKs/windows/flows and app logs before blaming the path.

## 10. Retransmissions: Seeing the Label Does Not Prove Wire Loss

### 10.1. What Is a Retransmission?

A TCP sender retransmits a byte sequence range when it infers a segment or ACK failed to arrive in time, such as after a retransmission timeout (RTO) or ACK/SACK gap signals. Wireshark tags `[TCP Retransmission]` based on **observable state among captured packets**, not hidden sender kernel intent.

Illustrative client trace:

~~~text
t=0.000  C -> S SYN Seq=1000
t=1.003  C -> S SYN Seq=1000  [SYN retransmission, if observed]
t=3.010  C -> S SYN Seq=1000  [SYN retransmission, if observed]
t=...    Client connect timeout
~~~

Retry intervals here are illustrative; actual spacing depends on OS, RTO backoff, SYN retry limits, app timeouts, and network state.

### 10.2. Four Possibilities When Seeing Retransmitted Data

| Observation | Possible Interpretation | What Else Is Needed |
| --- | --- | --- |
| Sender resends same seq range, ACK stagnant | Original segment or ACK was lost; timeout/fast recovery | Receiver capture, ACK/SACK timeline |
| Sender sees duplicate ACKs flagging missing bytes | Receiver got later segments but lacks an earlier gap | SACK blocks, packet ordering on both ends |
| Wireshark flags retransmit in a PCAP with capture drops | Capture engine may have dropped the original/ACK | Capture interface drop stats, second capture |
| Two vantage points or mirror/SPAN show "duplicates" | Capture setup duplicated the same packet | NIC direction, timestamps/TTL/TCP options, tap topology |

Not every retransmission stems from a bad physical link; causes include **congestion, queue drops, path asymmetry, MTU/PMTU issues, firewall drops, receiver stalls, or ACK loss**. Verify which packets reached the opposite side.

### 10.3. TCP Retransmission Does Not Equal HTTP Retry

When TCP resends the same sequence bytes, upper-layer applications normally do **not** generate a **new HTTP request** because TCP provides a reliable byte stream. Conversely, an HTTP client may retry an entire request over a **new connection** with a new request ID and a completely new TCP sequence space. Never conflate HTTP retries with TCP retransmissions; check app/proxy logs and HTTP idempotency to assess side effects.

### 10.4. SYN Retransmission Differs from Data Retransmission

**SYN retransmissions** before handshake completion point to connectivity issues, not app payload issues. **Data retransmissions** occur post-establishment and point to congestion, loss, or receive-window behavior. A TCP reset after retransmissions could stem from idle timeout, app termination, proxy/firewall, or client abort; inspect the full sequence.

## 11. Duplicate ACK, SACK, Out-of-Order, and Loss Recovery

### 11.1. Cumulative ACK Stalls at a Gap

Suppose the client sends three segments:

~~~text
Segment A: Seq=1001, TCP Len=100 -> bytes 1001..1100
Segment B: Seq=1101, TCP Len=100 -> bytes 1101..1200 [lost in transit]
Segment C: Seq=1201, TCP Len=100 -> bytes 1201..1300 [received]

Receiver:
  ACK=1101 after A
  ACK=1101 again upon receiving C while missing B
  (May attach SACK block for bytes 1201..1300)
Sender:
  Retransmits Seq=1101, Len=100 once recovery triggers
Receiver:
  ACK=1301 once gap is filled
~~~

`ACK=1101` indicates the next expected byte, not an ACK for packet C. SACK blocks specify received ranges using left/right edges—read their semantics carefully and never treat SACK as a cumulative ACK for all data.

### 11.2. "Duplicate ACK" Is Not a Corrupted Duplicate Packet

Wireshark `[TCP Dup ACK]` flags an ACK pattern where cumulative ACK stops advancing per heuristic rules. It can arise from a dropped segment, **out-of-order arrival**, ECMP reordering, receiver window updates, missing capture frames, or TCP/ACK policy variations. Never blame a bad cable purely on duplicate ACK counts.

**SACK Permitted** negotiated during the handshake aids SACK interpretation. In a mid-stream capture lacking handshake options, missing SACK in one ACK does not prove SACK was disabled.

### 11.3. Out-of-Order Does Not Prove Packet Loss

Two TCP segments can reach the capture point out of sequence order due to load balancing, multipath reordering, parallel queues, offload, or capture timestamping. If the final receiver gets everything and ACKs advance cleanly, no data is lost and the user may see zero errors.

A server trace showing packet C before B while the client trace shows B before C proves **reordering along the path or capture pipeline**, though isolating the exact hop needs intermediate vantage points.

### 11.4. Distinguishing Fast Retransmit from Timeout

Fast retransmit/recovery typically triggers from ACK/SACK gap feedback without waiting for RTO; timer retransmissions fire when acknowledgment evidence never arrives. Modern TCP congestion/loss recovery algorithms vary (e.g., SACK/RACK/TLP and other stacks), so Wireshark's heuristic label does not always identify the sender's exact internal algorithm.

In reports, stating **"Sender resent Seq=1101 following repeated ACK=1101/SACK signals"** is far better than claiming "the kernel definitely used Reno fast retransmit" without kernel telemetry.

## 12. Receive Window, Zero Window, and Flow Control

### 12.1. Receive Window Differs from Congestion Window

- **Advertised receive window**: tells the sender how many additional bytes the receiver can buffer, subject to receive window scaling.
- **Congestion window (cwnd)**: sender-side limit managed by congestion control; **never transmitted as a TCP window header field**.
- **Sender flight size**: unacknowledged bytes in flight, generally bounded by `min(cwnd, receive window)` and stack state.

When Wireshark displays `Window size value` or `Calculated window size`, confirm whether window scaling was negotiated and which peer is advertising. Never treat raw 16-bit window values as effective limits when scaling is active.

### 12.2. Zero Window Can Mean a Slow-Reading Receiver

~~~text
S -> C: ACK Ack=1501 Win=0   (S temporarily cannot accept more data)
C -> S: Zero Window Probe    (checks whether window reopened)
S -> C: Window Update Win>0
C -> S: Resumes sending data
~~~

This is a logical illustration; TCP zero-window probes vary by implementation (often 1-byte/specific-sequence segments) and Wireshark may label them differently. Prolonged Window=0 often reflects an application failing to drain its socket, paused process, CPU/storage/DB saturation, or buffer policies—not a bad network cable.

### 12.3. Zero Window vs. ZeroWindowProbe and Window Full

- `tcp.analysis.zero_window` indicates the receiver advertised a window of 0.
- `tcp.analysis.zero_window_probe` indicates the sender is probing whether the closed window reopened.
- `tcp.analysis.window_full` indicates the sender filled the known advertised window per Wireshark's heuristic, not necessarily packet loss.
- `tcp.analysis.window_update` indicates the receiver expanded its window, typically without payload.

**Next steps:** inspect receiver CPU/memory, socket receive queues, application read patterns, and backend logs. If the window reopens quickly and throughput recovers, it may be normal flow control. A brief sample does not prove the app is "permanently hung."

## 13. Closing with FIN: Per-Direction Closure, Not Always Four Packets

### 13.1. TCP Supports Half-Close

One side can send FIN to announce **it will send no more bytes** while continuing to receive bytes from the peer. Therefore:

- Client sending FIN does not force the server to tear down the entire connection instantly.
- The server can ACK the FIN, finish processing remaining data, and return a response before sending its own FIN.
- Each direction's FIN consumes **one sequence number**, and the matching ACK confirms it via `seq+1`.
- FIN may piggyback with ACK or data; near-simultaneous closes can take fewer or different numbers of packets than four.

### 13.2. Seq/Ack Arithmetic During Close

Continuing the trace above where the client sent 120 B (`Seq=1001 Len=120`) and the server sends 220 B from `Seq=7001`:

| # | Direction | Flags | Seq | Ack | Len | Explanation |
| --- | --- | --- | ---: | ---: | ---: | --- |
| 6 | S→C | ACK + data | 7001 | 1121 | 220 | Server sends response bytes 7001–7220 |
| 7 | C→S | ACK | 1121 | 7221 | 0 | Client received all 220 B |
| 8 | C→S | FIN, ACK | 1121 | 7221 | 0 | Client closes send direction |
| 9 | S→C | ACK | 7221 | 1122 | 0 | Server ACKs client FIN |
| 10 | S→C | FIN, ACK | 7221 | 1122 | 0 | Server closes send direction |
| 11 | C→S | ACK | 1122 | 7222 | 0 | Client ACKs server FIN |

In this ideal trace, `Ack=1122` confirms both the 120 data bytes and client FIN; `Ack=7222` confirms the 220 response bytes and server FIN. If data flows between the two FINs, numbers shift accordingly. Piggybacked ACKs can also vary packet counts.

### 13.3. `TIME_WAIT` Is Not a Wire-Level TCP Flag

During graceful close, the **active closer** normally enters `TIME_WAIT` to absorb delayed segments and guard tuple reuse; duration and state details depend on OS/conditions. `TIME_WAIT` is a **local TCP socket state**, not a packet "TIME_WAIT flag."

Wireshark sees the final FIN/ACK yet cannot prove how long the kernel kept `TIME_WAIT`. Check OS socket state via `ss -tan state time-wait` (Linux) or equivalent tools, matching 5-tuple and timestamp. Do not tweak kernel `TIME_WAIT` timeouts by guesswork just because many sockets are closing.

### 13.4. FIN Means Controlled Close, Not Business Success

A TCP stream with full FINs can still contain HTTP 500, an application-truncated response, or an improperly omitted TLS `close_notify`. Evaluate both **TCP closure and L7 outcome**. "Saw FIN" only shows a process closed its send stream, not that a transaction committed or returned valid JSON.

## 14. RST: Abrupt Termination and Reset Origin

### 14.1. RST During Connection Setup

If a client sends SYN to an unlistened port, the receiving host typically replies:

~~~text
C -> S SYN, Seq=1000
S -> C RST,ACK, Ack=1001
~~~

This usually surfaces as "connection refused," though a firewall/middlebox can also emit TCP RST to reject; verify the **true packet origin**, TTL/hop hints, dual captures, and firewall logs. Never claim "the server application sent RST" purely because the packet's source IP matches the server: intermediate devices can spoof/masquerade resets per policy.

### 14.2. Mid-Stream RST

~~~text
TCP established
C -> S HTTP request / TLS application data
S -> C RST, Seq=...
Client: connection reset by peer
~~~

Causes include application crash/abortive close, kernel resource limits, proxy timeout, firewall session policy, TLS/protocol mismatch, or load-balancer draining. An RST does not automatically mean "server bug" when NAT/proxies sit in the path; inspect timestamps, selected upstream, app/backend logs, OS socket state, and 5-tuple.

### 14.3. RST Is Not FIN

| FIN | RST |
| --- | --- |
| Signals no more data in one send direction | Signals connection abort/reset |
| Peer can still send bytes after receiving FIN (half-close) | Usually terminates peer socket immediately with an error |
| FIN consumes 1 sequence number | RST does not consume data sequence space like FIN |
| Uses FIN/ACK handshaking and close states | No graceful bidirectional FIN handshake |
| Normal orderly shutdown | App crash, firewall reject, protocol/timeout, or deliberate abort |

Inspect the full context. An application can close TCP cleanly with FIN even after returning an HTTP error; conversely, a client can send RST because it canceled the request itself, not because the backend reset it.

## 15. Keep-Alive, Idle Timeouts, and Long-Lived Connections

### 15.1. Three Distinct Things Often Called "Keep-Alive"

- **TCP keepalive**: transport probes to detect dead peers/paths on idle connections; enabled and tuned per OS/application.
- **HTTP/1.1 persistent connection**: reusing a TCP connection across sequential HTTP requests, distinct from TCP keepalive probes.
- **HTTP/2/gRPC keepalive/PING**: protocol-level frames/strategies checking liveness or keeping connections alive; distinct from TCP keepalive.

A gateway with a 60 s idle timeout may close a connection when no qualifying traffic crosses, while a client keeps its pool open for 5 minutes. Exact behavior depends on **provider, protocol layer, proxy settings, and which packets reset idle timers**. Do not assume 60 s is universal.

### 15.2. Stale Connection Failure Timeline

~~~text
t=0 s   Client and proxy have ESTABLISHED TCP; request 1 -> 200.
t=65 s  Firewall/proxy idle timeout; state cleared or FIN/RST sent.
t=70 s  Client tries reusing old connection for request 2.
        May receive RST, timeout, broken pipe, or retry on new connection.
t=71 s  New TCP connection -> request 2 may succeed.
~~~

This is an illustrative model. Check the packet capture for explicit FIN/RST vs. silent state eviction, idle timeout logs, TCP retransmissions, HTTP connection reuse, and client retry policy. Across a terminating proxy, idle expiration can happen on **client→proxy** or **proxy→backend**—two completely separate legs.

### 15.3. NAT/Firewall State Cannot Be Inferred from One-Sided PCAPs

If a client sends data after idle and gets no ACK, NAT mappings may have expired, a firewall may have dropped it, the backend may have stopped listening, or routing may have failed. Inspect enforcement-point logs, post-NAT 5-tuples, and server captures. Do not blindly raise all network timeouts across the system because one 70 s idle stream failed; check the exact rule/session state and load.

## 16. Separating TCP Handshake from TLS, HTTP, and gRPC

A typical HTTPS request involves **TCP SYN/SYN-ACK/ACK**, then TLS ClientHello/ServerHello and handshake messages, and only then encrypted HTTP data. TCP success does not prove TLS certificate validity, and TLS success does not prove the endpoint returned valid content.

~~~mermaid
sequenceDiagram
    participant C as HTTPS client
    participant S as TLS/HTTP edge
    C->>S: SYN
    S-->>C: SYN+ACK
    C->>S: ACK
    C->>S: TCP data containing TLS ClientHello
    S-->>C: TLS handshake response
    Note over C,S: TLS establishes encrypted channel
    C->>S: Encrypted HTTP request
    S-->>C: Encrypted HTTP response
    C->>S: FIN or keep-alive reuse
~~~

Simplified diagram: TLS 1.3 uses handshake flights, resumption, and coalesced writes. A TCP ACK confirming **TLS ClientHello bytes** means only that the peer TCP stack received those contiguous bytes; it does not prove the TLS process handled them.

**If ClientHello gets no reply**, check whether the bytes were ACKed, whether SYN/TCP establishment actually succeeded, whether a TLS alert/RST occurred, and whether server/proxy captures saw those bytes. Causes include firewall/TLS inspection, TLS server overload, SNI, certificates, ALPN, return-path routing, or missing segments in the PCAP.

**TLS `close_notify` differs from TCP FIN.** FIN closes TCP sending; it does not prove orderly TLS shutdown. Without authorized decryption, Wireshark cannot necessarily display encrypted TLS 1.3 `close_notify`.

**HTTP/2/gRPC:** many logical HTTP/2 streams run over **one TCP connection**. HTTP/2 `RST_STREAM` is not a TCP RST. gRPC reports `grpc-status` in trailers, so HTTP/2 `:status 200` does not guarantee RPC success. A long-lived HTTP/2 stream may span many segments/retransmissions within the same TCP stream.

**HTTP/3/QUIC:** runs over UDP with no TCP SYN/SYN-ACK/FIN for the HTTP/3 session itself. If the browser uses HTTP/3, filtering `tcp.stream` may show only fallback attempts and miss main traffic. Verify the active protocol via browser/network logs and QUIC captures.

## 17. Capture Limitations That Alter Conclusions

### 17.1. Missing SYN in PCAP Does Not Mean Missing Handshake

Captures started after TCP establishment lack SYN, ISN/options, and deprive Wireshark of window scaling and relative Seq context. `Previous segment not captured` can result from **missing frames in the PCAP**, not genuine network drops.

### 17.2. NIC Offload and Checksums

TSO/GSO, GRO/LRO, and checksum offload can make host PCAPs record TCP "segments" larger than wire MTU or incomplete checksums flagged by Wireshark as bad checksums. Before blaming packet corruption, check interface, capture direction, and offload state; if necessary, run an approved test or capture outside the host. Never disable offload across production just to silence Wireshark warnings.

### 17.3. SPAN/TAP/Mirror and Clocks

Mirroring can oversubscribe, drop packets, or duplicate packets across both directions. NTP/clock skew between client and server invalidates raw absolute timestamp subtraction. Report exact one-way delay only with verified clock sync; otherwise rely on same-point RTT and Seq/Ack ordering.

### 17.4. TCP Proxies Terminate and Create Two Connections

An L7 reverse proxy creates a **client→proxy** TCP connection and a **proxy→backend** TCP connection, each with independent source ports, ISNs, windows, and Seq/Ack numbers. Never compare client Seq=1001 directly with backend Seq=1001 as one flow. Correlate via request ID, proxy upstream logs, timestamps, and NAT/proxy info.

## 18. Complete Trace for Seq/Ack Arithmetic

### 18.1. Simulated Scenario

~~~text
Client C = 198.51.100.10:53214
Server S = 203.0.113.20:8080
Client ISN=1000, Server ISN=7000
Client sends 120 B, Server returns 220 B.
No retransmissions; SYN/FIN carry no data.
~~~

| # | Time | Direction | Flags | Seq | Ack | TCP Len | Outcome |
| --- | ---: | --- | --- | ---: | ---: | ---: | --- |
| 1 | 0.000s | C→S | SYN | 1000 | — | 0 | Open |
| 2 | 0.025s | S→C | SYN, ACK | 7000 | 1001 | 0 | Reply |
| 3 | 0.026s | C→S | ACK | 1001 | 7001 | 0 | Established |
| 4 | 0.031s | C→S | ACK, data | 1001 | 7001 | 120 | Request bytes |
| 5 | 0.056s | S→C | ACK | 7001 | 1121 | 0 | Request bytes received |
| 6 | 0.071s | S→C | ACK, data | 7001 | 1121 | 220 | Response bytes |
| 7 | 0.096s | C→S | ACK | 1121 | 7221 | 0 | Response bytes received |
| 8 | 0.100s | C→S | FIN, ACK | 1121 | 7221 | 0 | Client half-close |
| 9 | 0.125s | S→C | ACK | 7221 | 1122 | 0 | ACK client FIN |
| 10 | 0.130s | S→C | FIN, ACK | 7221 | 1122 | 0 | Server half-close |
| 11 | 0.155s | C→S | ACK | 1122 | 7222 | 0 | ACK server FIN |

Arithmetic:

- Client SYN at 1000 consumes 1 → first client data Seq=1001.
- 120 bytes sent from 1001 → server ACK=1121.
- Server SYN at 7000 consumes 1 → first server data Seq=7001.
- 220 bytes sent from 7001 → client ACK=7221.
- Client FIN Seq=1121 consumes 1 → S ACK=1122.
- Server FIN Seq=7221 consumes 1 → C ACK=7222.

This is an **idealized trace**, not a live PCAP. With Wireshark relative sequence numbers enabled, SYN appears as Seq=0, SYN-ACK as Seq=0, and ACK=1. Always record which display mode is used when reporting or comparing two captures.

**Key question:** Does server ACK=1121 mean the request finished processing? **No.** It confirms only contiguous TCP byte delivery, not application transaction completion. Does client FIN at #8 prevent the server from sending more? **No**; TCP supports half-close.

## 19. Three-Phase Analysis Workflow and Application Outcome

1. **Identify symptom/vantage:** which client, UTC time, DNS IP, hostname, port, NAT/proxy, timeout, request ID, capture interface, and reproduction rate.
2. **Pick the right stream:** filter by 5-tuple and `tcp.stream`; do not mix two HTTP retries on different source ports.
3. **Handshake phase:** SYN→SYN-ACK→ACK, timestamps, options, SYN retransmissions/RST; if a leg is missing, gather peer captures/logs.
4. **Data phase:** per-direction TCP Len/Seq/Ack; gaps, duplicate ACK/SACK, retransmissions, windows, and application stalls.
5. **TLS/L7 phase:** ClientHello, ServerHello/alerts, SNI/ALPN/certificate, HTTP status/body, or gRPC trailers within authorized access.
6. **Close phase:** who sent FIN/RST first, Seq/Ack confirming FIN, elapsed time since last payload, idle timeouts, or client cancellations.
7. **Correlate multiple vantages:** trace packets across client/router/firewall/server while keeping NAT translations and clock offsets explicit.
8. **Propose a narrow change:** fix only the proven hop with baseline, canary, and rollback, verifying both same-flow TCP and application outcome.

Never treat "Wireshark flagged retransmission" as a complete diagnosis. A strong report documents **packet #, timestamp, src/dst, Seq/Ack/Len, flags, and peer response**, plus limitations.

## 20. Dual-Sided PCAP Correlation: Checking Forward and Return Paths

### 20.1. SYN Leaves Client, Never Reaches Server

~~~text
Client: SYN at 09:42:11.000, retransmits 09:42:12.0 and 09:42:14.0.
Server: no matching SYN seen in same window after accounting for NAT.
~~~

Points to a drop before the server or an incomplete capture; inspect firewall/router rule/flow logs and an intermediate capture point to narrow the location. Never blame firewall F without a matching deny log.

### 20.2. SYN Reaches Server, SYN-ACK Never Returns to Client

~~~text
Server: sees SYN, emits SYN-ACK.
Client: sees SYN leave source, never sees SYN-ACK return.
~~~

Investigate **return path, NAT mappings, asymmetric routing, ingress ACLs, and stateful firewalls**. Never "temporarily open all ports" as a test when the policy layer has not even been identified.

### 20.3. TCP Proxy ACKs Before Backend Receives Request

If the client capture shows bytes ACKed yet the backend app has no log, a reverse proxy may have ACKed the client-side TCP stream without yet forwarding/completing the request on the backend TCP stream. Compare **both distinct TCP streams** and proxy selected-upstream logs rather than projecting a client-side ACK onto the backend.

### 20.4. Clock Skew Distorts Delay Measurements

Client timestamp 09:42:11.000 and server timestamp 09:42:11.070 do not prove 70 ms one-way delay if clocks are unsynchronized. Use NTP/PTP offset evidence or report intervals measured at **a single** capture point.

## 21. Statistics and Expert Information Are Hints, Not Verdicts

**Statistics → Conversations/Endpoints** locates TCP flows by packet count, byte count, and duration. **Analyze → Expert Information** surfaces dissector warnings/anomalies. **TCP Stream Graphs** (Time-Sequence, Throughput, RTT depending on version) spotlight stalls, retransmissions, and window behavior.

However:

- A flat sequence plateau may occur simply because the **application has no bytes to send**, not packet loss.
- RTT graphs estimate from ACKs at a single vantage, not exact one-way transit.
- Wireshark can mislabel `Retransmission`/`Out-of-Order` when a PCAP misses one direction or uses NIC offload.
- High packet counts do not prove high HTTP request counts, especially with HTTP/2/gRPC.

After inspecting Expert Info, open the **full stream**, check adjacent packets, compute Seq/Ack, and correlate app/server logs.

## 22. Investigation Display Filters by Phase

~~~wireshark
# Handshake (Wireshark display filters; omit # comment labels if pasting).
tcp.stream == 7 && tcp.flags.syn == 1
tcp.stream == 7 && tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.stream == 7 && tcp.flags.syn == 1 && tcp.flags.ack == 1

# Data and TCP analysis heuristics
tcp.stream == 7 && tcp.len > 0
tcp.stream == 7 && tcp.analysis.retransmission
tcp.stream == 7 && tcp.analysis.duplicate_ack
tcp.stream == 7 && tcp.analysis.out_of_order
tcp.stream == 7 && tcp.analysis.zero_window

# Teardown
tcp.stream == 7 && tcp.flags.fin == 1
tcp.stream == 7 && tcp.flags.reset == 1
tcp.stream == 7 && (tcp.flags.fin == 1 || tcp.flags.reset == 1)
~~~

**Syntax note:** Lines beginning with `#` are documentation comments—**do not paste them into the Display Filter bar**. Not every filter applies to every capture; `tcp.analysis.*` fields are Wireshark inferences that can be absent if context is missing. Focus on one stream first; whenever you spot an interesting marker, clear narrow sub-filters to inspect surrounding context.

For follow-up captures, use BPF syntax such as `tcp and host 203.0.113.20 and port 443` or `ip6 and tcp port 443`—**never** `tcp.stream` inside a capture filter. Avoid over-filtering out DNS, ICMP/ICMPv6 PMTU, or proxy-leg traffic.

## 23. Diagnostic Matrix by Observed Sequence

| Observed Trace | Candidate Conclusion | Supplementary Check |
| --- | --- | --- |
| SYN retransmits, no SYN-ACK | Client not receiving handshake reply | Server capture, NAT, route, firewall |
| SYN reaches server, SYN-ACK misses client | Possible return-path failure | Return route/NAT/stateful ACL |
| SYN→immediate RST,ACK | Endpoint or middlebox actively rejects TCP | Listener, RST origin, firewall REJECT |
| Repeated SYN-ACKs, missing final ACK | Server never receives client ACK | Client capture and ACK path |
| Handshake completes, no data | App sent nothing or incomplete capture | App logs, socket writes |
| TLS ClientHello ACKed, no TLS reply | TCP received bytes, TLS did not respond | TLS listener/server logs/policy |
| Retransmissions, ACK stagnant | Segment/ACK loss or path/capture issue | SACK/sequence, receiver PCAP |
| Dup ACK + SACK gap | Receiver got out-of-order data | Gap bounds, fast recovery |
| Prolonged zero window | Receiver backpressure | Receive queues and app read rate |
| Full request ACKed, server silent | Possible app/dependency delay | Thread pools, DB, logs |
| Bidirectional FINs, full ACKs | Graceful TCP close | L7 outcome, TLS close, `TIME_WAIT` |
| RST after idle/data | Abort/cancel/timeout/middlebox | RST source and connection logs |
| No FIN/RST in PCAP | Teardown not captured | Capture duration/socket state |
| HTTP 200 yet grpc-status error | TCP/HTTP insufficient for success | gRPC trailers/method |
| Browser uses HTTP/3 | Main session absent from TCP trace | QUIC/UDP capture, browser protocol |

## 24. Scenario A — SYN Retransmissions Without SYN-ACK

**Hypothetical context:** Client `198.51.100.10:53214` to API `203.0.113.20:443` reports connect timeout. DNS A resolved to the right destination IP, yet TCP handshake completion is unknown.

**Client trace:**

~~~text
0.000  C -> S  SYN      Seq=1000, Win=64240, MSS=1460
1.012  C -> S  SYN      Seq=1000, [SYN retransmission]
3.046  C -> S  SYN      Seq=1000, [SYN retransmission]
8.000  App timeout
~~~

**Observations:** Client sent at least three SYNs with the same sequence; **no SYN-ACK observed** in client PCAP. No evidence TLS or HTTP started. Do not claim "bad cable" from the `Retransmission` tag.

**Hypotheses to test:** Missing route/ACL for flow, firewall DROP, no listener with DROP policy, bad NAT mapping, lost return SYN-ACK, or client PCAP missed the return direction.

**Verification:** Align time windows, capture at server side, and check firewall verdicts. If server **never sees SYN** after confirming interface/tuple, isolate the forward path. If server sees SYN and emits SYN-ACK, investigate the **return path**.

**What not to do:** Open every firewall port or multiply `connect timeout` by 10 without knowing where SYN stopped.

## 25. Scenario B — SYN-ACK Blocked on the Return Path

**Hypothetical context:** Client in Zone A calls backend in Zone B. Two firewalls sit across asymmetric routing.

**Observed traces:**

~~~text
Client pcap:
  C -> S SYN       t=0.000
  C -> S SYN again t=1.000
  No SYN-ACK seen

Server pcap:
  SYN arrives      t=0.0 (different server clock)
  S -> C SYN,ACK   after receiving SYN

Firewall F2 logs:
  state=INVALID/out_of_state, action=DROP, post-NAT tuple
~~~

**Assessment:** Server TCP stack received SYN and emitted SYN-ACK; reply never reached the client in observations. Firewall F2 logging a matching DROP on the tuple strongly points to **stateful inspection/asymmetric return path**. Never treat unsynchronized PCAP timestamps as RTT.

**Checks:** Forward/return routes, SNAT/DNAT, ECMP, F1/F2 session state sync, and stateless ACL placement. Stateful security groups and stateless NACLs behave differently; never open all inbound ephemeral ports.

**Verification:** Re-test from the same client source, confirm all three handshake steps appear in client/server traces, TLS/HTTP succeed, and out-of-scope policies remain tight.

## 26. Scenario C — Immediate RST and "Connection Refused"

**Hypothetical context:** Client connects to `203.0.113.20:8443` and receives rapid "connection refused," unlike a long timeout.

~~~text
0.000 C -> S SYN      Seq=34560
0.013 S -> C RST,ACK  Ack=34561
~~~

**Explanation:** Something actively rejected the TCP attempt. Port 8443 might lack a listener, a host firewall might REJECT, a load balancer might have no healthy endpoint, or a middlebox might generate RST.

**Do not infer from source IP alone:** The RST on the wire carries S's IP, yet a firewall/proxy can spoof it—check RST TTL/hop clues, server packet captures, `ss -lntp` listeners, and matching firewall rules.

**Cross-check:** TCP/443 might work while 8443 fails; confirm which port the service actually listens on and verify VIP/routing before changing firewalls. If the app server emitted RST because the port was closed, fix the listener/port mapping rather than raising connect timeout.

## 27. Scenario D — TCP Handshake Succeeds, TLS ClientHello Stalls

**Hypothetical context:** An edge just deployed a new HTTPS certificate. Client reports TLS handshake timeout, while `nc -vz <ip> 443` shows TCP connect succeeds.

**Sample trace:**

~~~text
0.000 C -> S SYN
0.028 S -> C SYN,ACK
0.029 C -> S ACK
0.035 C -> S TCP data (TLS ClientHello) Seq=1001 Len=420
0.064 S -> C ACK Ack=1421
... no TLS ServerHello or TLS Alert in client PCAP ...
8.000 Client timeout
~~~

**Evidence:** TCP handshake finished and server/edge TCP ACKed the 420 bytes of ClientHello, yet the client saw no TLS response within the window. **ACK does not prove the TLS application processed ClientHello.**

**Next steps:** Check TLS SNI, certificate/trust, ALPN, gateway TLS inspection, accept queue, app TLS logs, server CPU, and TLS error counters. If the edge terminates TLS, the origin never receives ClientHello directly—a backend capture lacking ClientHello is completely normal.

**Verification:** TLS handshake and hostname verification succeed, and HTTP/gRPC returns valid responses. Stop tweaking DNS/TCP firewalls once the fault is isolated to TLS termination/policy.

## 28. Scenario E — Data Retransmission, Duplicate ACK, and SACK Gap

**Hypothetical context:** TCP is established; application uploads data over a long-lived connection and throughput drops. Capture shows seq and ACK:

~~~text
C -> S Seq=1001 Len=100  [A]
S -> C Ack=1101
C -> S Seq=1101 Len=100  [B]
C -> S Seq=1201 Len=100  [C]
S -> C Ack=1101, SACK: [1201..1301]  (if supported)
C -> S Seq=1101 Len=100  [retransmit B]
S -> C Ack=1301
~~~

**Analysis:** When the receiver gets C while missing B, cumulative ACK stays at 1101 while SACK reports C arrived. Sender retransmits B and ACK jumps to 1301. This **supports a byte gap at B**. However, a sender-only capture cannot tell whether B was lost in transit or missed by the receiver/capture.

**Verification:** Capture at the server to see if B arrived earlier; inspect NIC/switch drops, congestion queues, policing, MTU, and ACK/SACK timings. Never treat every duplicate ACK as proof of a bad cable or misconfigured TCP buffer.

**Post-fix check:** Once the right hop is fixed, retransmission rate drops, throughput/latency return to expectations under equivalent load, and HTTP upload responses succeed.

## 29. Scenario F — Zero Window Due to Slow-Reading Receiver

**Hypothetical context:** Client uploads a large file to the server. Multiple `Zero Window` and `Zero Window Probe` frames appear with no clear packet loss. Server is busy writing to storage/DB and the app drains its socket slowly.

~~~text
C -> S  Data Len=1200
S -> C  ACK, advertised receive window=0
C -> S  Zero Window Probe (implementation-dependent)
S -> C  ACK, window=0
... several seconds ...
S -> C  Window Update, window>0
C -> S  Data resumes
~~~

**Explanation:** Receive flow control prevents the sender from overflowing the server's buffer. It can reflect valid backpressure or an overloaded application. Never blame "packet loss" simply because throughput stalls. Check SYN window scaling to avoid misreading raw windows.

**Investigation:** `ss -tin`/socket receive queue on the server (if authorized), app threads/event loop, disk/DB latency, CPU/memory, and how long the window stays closed. Separate **zero receive window** from congestion window: `cwnd` cannot be read directly from the advertised TCP Window header field.

**Verification:** Server drains sockets faster, Zero Window durations drop under matching workload, and requests succeed; do not raise global OS buffer limits by guesswork.

## 30. Scenario G — FIN Half-Close Followed by Response

**Hypothetical context:** A client finishes sending its request and closes its write side via `shutdown(SHUT_WR)`; the server still returns a response before closing its own side. Someone reading the capture sees client FIN before the response and assumes "the client canceled the request."

~~~text
C -> S Data Len=120, ACK
C -> S FIN,ACK Seq=1121
S -> C ACK Ack=1122
S -> C Data Len=220, ACK
C -> S ACK Ack=7221
S -> C FIN,ACK Seq=7221
C -> S ACK Ack=7222
~~~

**Analysis:** Client FIN only declares "I will send no more bytes"; it does not stop the server from sending data. This is a **valid half-close** for apps/protocols supporting that contract. If the server sends the response in sequence and closes gracefully, do not confuse client FIN with RST.

**Caution:** HTTP/1.1 keep-alive and many frameworks do not follow this half-close pattern; test in labs matching the protocol contract rather than assuming every early HTTPS client FIN is normal.

**Verification:** Compare TCP close semantics against app protocol, response length/schema, and logs; if the app errors out, the root cause may be lack of half-close support rather than packet loss.

## 31. Scenario H — Idle Connection Reset After Interval

**Hypothetical context:** API gateway idle timeout is shorter than the client keep-alive pool. An initial request succeeds; after sitting idle for a few minutes, the next request on the reused socket gets RST/timeout, while retrying on a new connection succeeds.

**Sample trace:**

~~~text
t=0 s   C <-> G TCP established, GET -> HTTP 200
t=65 s  Gateway/proxy/firewall may expire state or emit FIN/RST
t=70 s  C -> G encrypted request on old connection
        C receives RST or unACKed data retransmissions
t=71 s  New TCP handshake -> GET -> HTTP 200
~~~

**Interpretation:** TCP idle, HTTP keep-alive, and gRPC/HTTP2 PING are separate mechanisms. A firewall may silently drop expired state without sending RST, causing packets to vanish rather than show a clear RST. Behind a reverse proxy, expiration can occur on either client→proxy or proxy→backend—**two independent TCP connections**.

**Evidence:** Packet/flow logs at the enforcement point, FIN/RST origin, socket timestamps, keepalive settings, and requests per connection. Do not claim "idle timeout is exactly 60 s" from one 70 s example.

**Controlled fix:** Align timeouts/keepalives/reconnects with app behavior and network policy, verify idempotency on retries, and never inflate every timeout indiscriminately to mask errors.

## 32. Self-Assessment Exercises and Answers

### Exercise 1 — What Does SYN Confirm?

Client sends `SYN Seq=5000 Len=0`. What ACK value must the server send in SYN-ACK?

**Answer:** `Ack=5001` because SYN consumes one TCP sequence number even with zero application payload. The server simultaneously sends its own SYN with its own ISN.

### Exercise 2 — ACK Completing the Three-Way Handshake

Server sends `SYN,ACK Seq=9000 Ack=5001`. What Seq/Ack must the client's final ACK carry if sending no data yet?

**Answer:** Client `Seq=5001 Ack=9001` (with ACK flag set). This uses absolute Seq math; Wireshark relative display normally shows ACK=1.

### Exercise 3 — Data Length and Next ACK

After SYN, the client sends `Seq=5001 TCP Len=300`. Server receives all bytes contiguously. What is the next ACK?

**Answer:** `Ack=5301`, confirming bytes 5001..5300. Not `Ack=5002`, and independent of how many physical TCP segments carried the 300 B.

### Exercise 4 — ACK Does Not Confirm Application Processing

Server returns ACK=5301 for 300 bytes, yet sends no HTTP response for 10 seconds. Does this prove the server application processed the request?

**Answer:** No. TCP ACK confirms only transport receive continuity. Inspect app logs, TLS decode/handshake, request ID, worker queues, and dependency latency.

### Exercise 5 — Relative Sequence Numbers

Why does Wireshark show SYN Seq=0 when the raw trace has ISN=5000?

**Answer:** With relative sequence display enabled, Wireshark subtracts the base sequence for readability. It does not mean the wire ISN was 0. Document display mode when comparing captures.

### Exercise 6 — Capture Filter or Display Filter?

Which type of filter is `tcp.stream == 7`? Can you set it before capturing to record only a future stream?

**Answer:** It is a **display filter** referencing a Wireshark post-dissection stream index. Capture filters use BPF like `tcp and host 203.0.113.20 and port 443`; there is no TCP stream index on the wire.

### Exercise 7 — SYN Retransmission

Client PCAP shows three SYNs with the same Seq and no SYN-ACK. Is that enough to conclude the server-side firewall blocked it?

**Answer:** No. Causes include routing, NAT, an intermediate firewall, no server listener, or missing return path/capture. Check server captures and flow verdict logs.

### Exercise 8 — Asymmetric Return Path

Server capture shows SYN arriving and SYN-ACK leaving the server; client never sees SYN-ACK. Priority investigation area?

**Answer:** Return routing, NAT translation, asymmetric paths, ingress ACLs/client firewalls, and return-path stateful inspection. Do not tune the server app first.

### Exercise 9 — RST After SYN

Client sends SYN and receives an immediate RST,ACK. Did the server process definitely crash?

**Answer:** No. An unlistened port, host firewall REJECT, proxy/load balancer, or middlebox can generate RST. Verify origin via captures, listeners, and logs.

### Exercise 10 — FIN and Sequence Arithmetic

Client sends 200 bytes at `Seq=1001`, followed by a data-less FIN. What is the FIN Seq, and what ACK confirms the FIN?

**Answer:** 200 bytes occupy Seq 1001..1200, so FIN `Seq=1201`; FIN consumes 1, so peer ACK=1202.

### Exercise 11 — FIN Before Response

Client sends FIN before the server sends 100 more bytes. Did the client necessarily abort the whole TCP connection?

**Answer:** No. FIN closes only the client's send direction; TCP permits half-close. The server can still send data per app contract before sending its own FIN. Do not confuse FIN with RST.

### Exercise 12 — `TIME_WAIT`

Can you search a packet for a TCP flag named `TIME_WAIT`?

**Answer:** No. `TIME_WAIT` is a local socket state after certain connection closes, not a wire TCP flag. Correlate OS socket states with packet FIN/ACK timelines.

### Exercise 13 — Zero Window

Server advertises receive window = 0 for several seconds, then sends Window Update and upload resumes. Is this definitely packet loss?

**Answer:** No. It shows receiver flow control/backpressure; check application reads, receive queues, disk/DB/CPU, and window scaling. A stall does not automatically equal loss.

### Exercise 14 — Congestion Window vs. Advertised Window

The TCP header shows `Window=4096`. Can you conclude the sender's congestion window is `cwnd=4096`?

**Answer:** No. The header Window is the packet sender's **advertised receive window**; `cwnd` is sender-side congestion-control state typically measured via kernel telemetry. Factor in window scale to compute the effective receive window.

### Exercise 15 — Duplicate ACK and SACK

Receiver keeps sending `Ack=1101` with SACK bytes 1201..1300. What does this suggest?

**Answer:** Later bytes arrived while a gap starting at 1101 remains missing; the sender can retransmit the gap. Do not assert packet B was corrupted on the cable without a counterpart capture.

### Exercise 16 — Wireshark Retransmission Heuristic

Wireshark marks `TCP Retransmission` in a PCAP that suffered mirror-overload packet drops. Can you confidently report "network packet loss"?

**Answer:** No. Missing packets/ACKs or mirror duplication skew heuristics. Audit capture drop stats and compare dual-sided captures, sequences, and application impact.

### Exercise 17 — TLS ClientHello

TCP handshake finishes and server ACKs ClientHello bytes, yet no ServerHello arrives. Did TLS succeed?

**Answer:** No. TCP only received bytes; there is no proof TLS completed. Inspect TLS logs/alerts/SNI/ALPN, server load, and return paths.

### Exercise 18 — HTTP/2 and TCP RST

gRPC emits HTTP/2 `RST_STREAM` while the TCP connection stays ESTABLISHED. Did TCP reset the entire connection?

**Answer:** No. `RST_STREAM` applies to an HTTP/2 stream, not TCP RST. Check frame-level errors, `grpc-status`/deadlines, and TCP state separately.

### Exercise 19 — HTTP/3

Browser uses HTTP/3 over QUIC; Wireshark filtering `tcp.port == 443` shows no requests. Does that mean the browser sent no requests?

**Answer:** No. HTTP/3 uses QUIC/UDP; capture/filter UDP/QUIC on the active port and protocol. A separate TCP fallback connection may or may not exist.

### Exercise 20 — Two-Legged TCP Proxy

Client TCP Seq=1001 goes to proxy; proxy→backend uses TCP Seq=40001. Can you map the two sequences directly?

**Answer:** No. A proxy terminates TCP and creates a new connection with an independent ISN/5-tuple; correlate via request ID, upstream logs, and timestamps. Seq/Ack across the two legs are independent.

### Exercise 21 — Idle Timeout

Client reuses a connection after 70 s, receives RST, and succeeds on retry. Should you increase all firewall TCP timeouts?

**Answer:** Not yet. Verify RST origin, whether timeout occurred on client→proxy or proxy→backend, TCP/HTTP/gRPC keepalives, and idle session logs; adjust only the exact layer with canary/rollback and safe retry semantics.

### Exercise 22 — Checksum Offload

A host Wireshark capture flags outbound TCP packets as "bad checksum," yet wire/server captures receive them cleanly. Is the NIC broken?

**Answer:** No. Checksum offload causes PCAPs to copy packets before the NIC fills in checksums. Compare external/server captures and offload settings; never disable production offload without evidence.

### Exercise 23 — Does ACK-Only Increment Seq?

Client sends `ACK Len=0` with no SYN/FIN. Does Seq increment by 1?

**Answer:** No. Pure ACKs consume zero sequence space. Only TCP payload bytes, SYN, and FIN advance next sequence per TCP rules; RST behaves differently from FIN.

### Exercise 24 — Frame Flagged "Previous segment not captured"

Seeing `TCP Previous segment not captured` proves the link dropped a packet, right?

**Answer:** No. The capture may have started mid-stream, used the wrong interface, suffered snaplen/capture-engine drops, or experienced real path loss. Compare Seq/ACK and peer captures before assigning fault.

### Exercise 25 — Clock-Skewed PCAPs

Client logs SYN at 09:00:00.000; server logs SYN arrival at 09:00:00.100. Can you claim 100 ms one-way latency?

**Answer:** Not yet. Clocks may be skewed. Require NTP/PTP/clock offset evidence or measure from a single capture point; document timestamp/clock uncertainty in reports.

### Exercise 26 — Selecting Remediation

Server TCP ACKs the full request, then sends zero bytes for 8 seconds; server app logs show an 8-second DB query. Should you prioritize changing TCP MSS or optimizing the DB query?

**Answer:** Based on the evidence, prioritize investigating DB/application processing and request deadlines. Do not touch MSS/MTU without retransmissions, PMTU, or path evidence; TCP ACK does not prove app completion, and the DB log pinpoints the wait.

## 33. Wireshark Investigation Report Template

~~~text
INCIDENT:
Ticket / owner / UTC timestamp and capture window:
Verbatim symptom, reproduction rate, timeout/SLO:
Hostname, DNS A/AAAA, client OS/app, actual protocol:
HTTP/gRPC request ID, method/path, and final outcome (if any):

CAPTURE SETUP:
Capture source and interface/namespace:
Vantage A (client/proxy/firewall) and vantage B (server):
Capture filter, display filter, snaplen, and dropped packets:
UTC timestamps, clock synchronization/offset:
Did NIC offload, SPAN/TAP/cloud mirror affect observations?
Data privacy policy and PCAP retention:

FLOW ID:
Client source IP:port and server destination IP:port:
TCP/IPv4/IPv6, NAT/SNAT/DNAT mapping if applicable:
Wireshark tcp.stream index (within this specific file):
If proxied, identify each TCP leg and request ID:
Were relative or absolute sequence numbers used?

TCP HANDSHAKE:
SYN frame/time/Seq/options:
SYN-ACK frame/time/Seq/Ack/options:
Final ACK frame/time/Seq/Ack:
Any SYN retransmissions/RST/connect timeout?
MSS, Window Scale, SACK Permitted, Timestamp:
Evidence that both peers received the handshake?

DATA EXCHANGE:
Frames/times per direction; TCP Seq/Ack/Len:
ACKed byte ranges; gaps, SACK blocks, duplicate ACKs:
Retransmission heuristics vs. receiver receipt evidence:
Receive window/zero window, throughput, stalls:
TLS ClientHello/ServerHello/alerts; SNI/cert/ALPN:
HTTP/gRPC request/response/status/trace (if authorized):
App/backend/dependency durations from logs:
Any network path/capture uncertainty?

CONNECTION CLOSE:
First FIN: which peer, Seq/Ack/time:
ACK of FIN, peer FIN, final ACK:
Any half-close/data after FIN?
At what phase did RST appear, source/TTL/flow logs:
Connection idle/keepalive/proxy policy:
Observed TIME_WAIT/socket state (if available):
Did TCP close align with application-level outcome?

CONCLUSION:
First failure point backed by evidence:
Supporting packets/frames and reasons not to over-infer:
Data gaps and open hypotheses:
Mitigation vs. root fix, owner, and scoped change:
Post-change checks (same client/load/route, regression):
TCP handshake success, retrans/zero-window/latency:
Actual TLS/HTTP/gRPC outcomes and observation duration:
~~~

**Example properly scoped statement:** "Client PCAP recorded SYN Seq=1000 to 203.0.113.20:443 at 09:42:11.000 UTC followed by two retransmissions, with no SYN-ACK in the 8 s window. Backend PCAP did not observe the matching SYN, though backend capture drop counters are unclear. Cannot yet conclude a specific firewall blocked it; need firewall rule verdicts, NAT mappings, and capture completeness verification. No TCP handshake or TLS request succeeded on this flow."

**Example after gathering corroborating evidence:** "Firewall F2 flow logs show an out-of-state DROP on the SYN-ACK from the backend matching the post-NAT tuple, timestamps, and 5-tuple across both PCAPs. The packet reached the backend and SYN-ACK left the backend, yet never reached the client. Remediation is fixing return routing/stateful inspection between F1/F2 through change management—not opening all ingress ports."

## 34. Acceptance Checklist

- [ ] Recorded symptom, URL/DNS/IP, client/source, and UTC timestamps; never relied on one packet for a full timeline.
- [ ] Identified exact capture interface/namespace, capture filter, time span, snaplen, and dropped frames.
- [ ] Distinguished BPF capture filters from Wireshark display filters and treated `tcp.stream` as a local index.
- [ ] Confirmed 5-tuple and NAT/proxy mappings; avoided mixing HTTP requests/retries across separate connections.
- [ ] Read SYN, SYN-ACK, ACK by direction and computed Seq/Ack accurately, accounting for SYN consuming 1 sequence number.
- [ ] Recorded MSS, Window Scale, SACK Permitted, and Timestamp options when the handshake was present.
- [ ] Noted window scaling/relative sequence and conclusion limits whenever SYN or one direction was missing.
- [ ] Distinguished TCP payload bytes from HTTP/gRPC application messages; `PSH` is not a message delimiter.
- [ ] Computed ACKed byte ranges for data, inspecting delayed ACKs, SACK gaps, and retransmissions.
- [ ] Avoided treating `Retransmission`, `Dup ACK`, or `Out-of-Order` labels as standalone proof of network loss.
- [ ] Checked zero-window/flow control and receiver app/resources before blaming congestion.
- [ ] Checked direction and sequence of FIN, FIN ACKs, post-FIN data, RST, and connection idle timing.
- [ ] Avoided calling `TIME_WAIT` a TCP flag; inferred local TCP states only with corresponding OS telemetry.
- [ ] Avoided assuming a graceful FIN guarantees HTTP/gRPC business success.
- [ ] Separated TCP handshakes from TLS certificates/SNI/ALPN and HTTP/gRPC statuses; distinguished HTTP/2 `RST_STREAM` from TCP RST.
- [ ] Verified UDP/QUIC protocol paths when clients use HTTP/3 rather than filtering only TCP.
- [ ] Correlated at least two vantage points or flow logs when localizing where packets vanished.
- [ ] Verified clock synchronization before computing one-way delay from two PCAPs' timestamps.
- [ ] Accounted for NIC offload, packet mirroring, capture drops, and TLS encryption before claiming packet corruption/errors.
- [ ] Documented packet/frame IDs, 5-tuples, Seq/Ack/Len, flags, timings, and unproven hypotheses.
- [ ] Proposed minimal scoped changes with canary/rollback grounded in evidence, avoiding blanket firewall openings or TCP tuning guesswork.
- [ ] Post-change verified against the same client, load, TCP handshake/retransmission/latency, and **actual TLS/HTTP/gRPC outcomes**.
- [ ] Protected PCAPs, credentials, and sensitive data; stored and shared strictly within authorized scope.

**Core principle:** **Wireshark shows what packets were observed at a single vantage point; proving incident root cause requires correlating the right stream, Seq/Ack/Len ordering, packet direction, timestamps, TCP state, and application behavior.** The three phases **SYN/SYN-ACK/ACK → data/ACK/window/retransmission → FIN or RST** answer sequentially whether the connection established, how far the byte stream progressed, and who terminated it. Combine dual-ended captures, firewall/proxy logs, and TLS/HTTP/gRPC telemetry to turn a Wireshark label into a verifiable conclusion rather than tuning configuration by guesswork.
