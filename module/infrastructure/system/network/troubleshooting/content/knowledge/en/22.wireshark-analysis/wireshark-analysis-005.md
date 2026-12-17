# Reading Retransmission, Out-of-Order, Duplicate ACK, and TCP Warnings

A user reports "the application is slow and page loads occasionally stall." An engineer opens the `.pcapng` file in Wireshark and sees many `[TCP Retransmission]`, `[TCP Dup ACK]`, and `[TCP Out-Of-Order]` rows. An unreliable approach is counting colored labels and immediately concluding "the network is dropping packets" or "the router is failing." **Wireshark's TCP Analysis labels are inferences based on the packets the tool observed, the order they appeared in the capture, and its heuristic algorithms; they are not absolute proof of wire-level faults.**

This lesson belongs to the **Wireshark Analysis** chapter of the **NETWORK_TROUBLESHOOTING** module: practicing the diagnostic workflow from symptom and blast radius through DNS, IP, routing, TCP, TLS, and HTTP. The focus is accurately reading retransmissions, out-of-order segments, duplicate ACKs, and TCP warnings, then cross-checking socket metrics, multi-point packet captures, device counters, and application logs to **isolate the root cause instead of changing configuration by guesswork**.

> **Simulated data:** FQDN `app.lab.test`, IPv4 addresses `192.0.2.10` and `198.51.100.20`, and all timelines/packets in this lesson are illustrative only. Do not probe or capture packets on unauthorized networks. PCAP files may contain IPs, hostnames, session tokens, payloads, private data, or internal information. Capture only the target flow and time window per data-protection policy; never export raw PCAPs externally without permission.

## 1. Learning Outcomes

After completing this lesson, you will be able to:

1. Read **TCP sequence numbers, ACK numbers, TCP payload lengths, windows, and timestamps** within a stream, distinguishing client→server from server→client directions.
2. Explain when a packet is labeled **Retransmission**, **Fast Retransmission**, **Spurious Retransmission**, **Out-Of-Order**, or **Dup ACK**, and why these labels can be wrong in incomplete captures.
3. Understand the differences between **data segment loss**, **ACK loss**, **packet reordering**, **duplicate packet recording**, **delayed ACK**, and **receiver flow control**.
4. Read TCP Analysis Flags such as **Previous segment not captured**, **ACKed unseen segment**, **ZeroWindow**, **Window Full**, **Window Update**, and **ZeroWindowProbe** in context rather than lumping them all into "packet loss."
5. Use display filters, Follow TCP Stream, Conversations, TCP Stream Graphs, and `tshark` to isolate flows, timelines, and relevant sequence ranges.
6. Design **sender–intermediate device–receiver** capture comparisons, ruling out **SPAN/TAP traps, capture drops, TCP offload, NAT, ECMP, checksum offload, and mid-session captures**.
7. Write evidence-backed conclusions, state observation limits, and verify the service after an approved change.

## 2. Principles Before Reading Any TCP Label

A capture is not a "recording of the entire network." It is **what one interface and tool observed** during a time window. Distinguish three statements:

| Statement | Example | Confidence from a Single Capture |
|---|---|---|
| **Observation** | At point C, frame 400 has SEQ=3001, LEN=1000; frame 407 again has SEQ=3001, LEN=1000 | Confirms two records with matching sequence ranges appeared in the capture at C |
| **Protocol inference** | The packet with a previously seen sequence was resent because the sender had not received a suitable ACK | Reasonable if the capture is bidirectional, complete, and free of duplication/offload |
| **Root cause** | Switch X dropped the first packet, forcing TCP to retransmit | Insufficient: requires ingress/egress comparison, counters/logs, timing, and ruling out alternatives |

**Wireshark cannot read the TCP sender's mind directly.** It does not know for sure whether the sender retransmitted due to RTO, RACK/TLP, fast recovery, device-level packet duplication, or missing capture frames without additional context. The same sequence/ACK pattern can have multiple explanations.

Whenever inspecting any `tcp.analysis.*` label, ask first:

1. **Right flow?** IP, source/dest ports, TCP stream, NAT/translated tuple, time, and capture point.
2. **Right direction?** Who is sending data, and who is emitting ACKs?
3. **Were initial packets captured?** Mid-session traces, capture drops, or missing return directions skew inference.
4. **Any offload/capture traps?** Packets recorded larger than MTU, host checksum errors, SPAN duplication, or retransmission frames never sent on the wire.
5. **At which step did the app actually fail?** DNS/TCP connect, TLS handshake, HTTP response, or downstream logic? Some retransmissions are normal and cause no visible error.

## 3. TCP Sequence, ACK, and Payload: Read in Bytes, Not "Packet Counts"

### 3.1. Each TCP Direction Has Its Own Sequence Space

TCP carries an **ordered byte stream**, with each direction owning an independent sequence numbering space. A segment's SEQ is the byte offset of the first payload byte, and `tcp.len` is its TCP payload byte count. In a simple example:

```text
Client -> Server:
  SEQ=1001, LEN=500   (bytes 1001..1500)
  SEQ=1501, LEN=500   (bytes 1501..2000)

Server -> Client:
  ACK=2001            (contiguously received bytes < 2001 from client)
```

ACK=2001 **does not mean "received frame #2001"**; it is the **next expected byte** from the peer. TCP ACKs are normally **cumulative**: ACK=2001 indicates the receiver contiguously received every byte before 2001 in that stream, without implying it received all bytes above 2001.

### 3.2. SYN and FIN Also Consume One Sequence Number

Example TCP handshake with **relative sequence numbers**:

```text
Client -> Server: SYN, SEQ=0, LEN=0
Server -> Client: SYN,ACK, SEQ=0, ACK=1, LEN=0
Client -> Server: ACK, SEQ=1, ACK=1, LEN=0
Client -> Server: PSH,ACK, SEQ=1, LEN=100
Server -> Client: ACK, ACK=101, LEN=0
```

SYN and FIN consume one sequence position even when `tcp.len=0`. Pure ACKs carry no data and do not advance sequence numbers. When calculating ranges to spot retransmissions, account for SYN/FIN rather than looking solely at `tcp.len`.

### 3.3. Relative vs. Raw Sequence Numbers

Wireshark usually enables **Relative sequence numbers** to show small numbers starting near 0 or 1. These are convenient to read, yet differ from raw 32-bit wire ISNs; when comparing captures across machines or kernel logs, compare **the same format** on the exact TCP connection and direction.

| Field/UI | Purpose | Note |
|---|---|---|
| `tcp.seq` | Usually displays relative SEQ when enabled | Does not automatically match raw seq in other tools |
| `tcp.ack` | Decoded ACK number | Interpret within stream and direction context |
| `tcp.seq_raw` | Raw SEQ when supported by Wireshark version | Useful for cross-referencing across vantage points |
| `tcp.len` | TCP payload length | Excludes TCP/IP headers |
| `tcp.nxtseq` | Estimated next sequence from segment | May include SYN/FIN consumption |
| `tcp.stream` | Stream index assigned by Wireshark per file | Not a fixed ID across different PCAP files |
| `frame.time_relative` | Elapsed time since capture start | Multi-capture correlation requires clock sync and timezone |

**Stream 5 in PCAP A does not mean the same flow as stream 5 in PCAP B.** Correlate using source/destination tuples, sequence ranges, TCP timestamps (if present), and real timestamps.

### 3.4. Example with a Sequence Gap

```text
Sender S -> Receiver R
t0: SEQ=1001 LEN=1000  -> bytes 1001..2000
t1: SEQ=3001 LEN=1000  -> bytes 3001..4000
t2: SEQ=4001 LEN=1000  -> bytes 4001..5000

Receiver R -> Sender S
ACK=2001               -> still waiting for bytes 2001..3000
ACK=2001               -> still waiting for bytes 2001..3000
```

The receiver sees a **byte gap** from 2001 to 3000 and sends repeated ACKs. From a capture at R alone, however, you cannot tell whether packet SEQ=2001 was lost in transit, dropped by the capture tool, delayed by reordering, or had not yet been sent by the sender. Proving "loss at router X" requires evidence at X and supporting checks.

## 4. Packet/Warning Types: Overview Table

| Wireshark Label | Typical Meaning | Caveat When Interpreting |
|---|---|---|
| `[TCP Retransmission]` | A previously seen data/SYN/FIN sequence range reappeared per heuristic | Does not tell which hop lost the original; capture duplication skews it |
| `[TCP Fast Retransmission]` | Wireshark observed resending matching fast recovery timing/ACK patterns | Heuristic label; sender may be using RACK/TLP or another algorithm |
| `[TCP Spurious Retransmission]` | Segment appears resent even though data was already ACKed at analysis time | Verify ACK visibility, capture ordering, DSACK, and timestamps |
| `[TCP Out-Of-Order]` | Segment has an older sequence than already seen within a reordering timing window | Does not equal packet loss; trace capture order may differ |
| `[TCP Dup ACK]` | Repeated ACK for the same cumulative ACK point per heuristic | Not every identical ACK number is an error; inspect SACK/segment arrivals |
| `[TCP Previous segment not captured]` | Sequence gap relative to what Wireshark expected | Could be capture drop or genuinely unreceived |
| `[TCP ACKed unseen segment]` | ACK confirms data not observed in the peer's captured stream | Asymmetric capture, mid-session start, or capture loss |
| `[TCP ZeroWindow]` | Receiver advertises a receive window of 0 | Receiver/app not draining fast enough or buffer full; does not prove network loss |
| `[TCP Window Full]` | In-flight data hits the advertised receive window per heuristic | Flow control, not network congestion window |
| `[TCP Window Update]` | Receiver updates its advertised window as detected by Wireshark | Often normal as the application drains buffers |
| `[TCP ZeroWindowProbe]` | Sender probes whether a 0 window has reopened | Cross-check with ZeroWindow and ACK/window updates |

**Important:** Display names, triggers, and label precedence **can vary by Wireshark version, TCP preferences, and trace completeness**. A single packet may meet multiple criteria while the Info column shows only specific heuristic tags. Always open **Transmission Control Protocol → SEQ/ACK, flags, window, TCP Analysis** and inspect both directions; never rely solely on red/black row coloring.

## 5. What Is a Retransmission Really?

### 5.1. Resending a Byte Range Does Not Mean "The App Sent the Request Twice"

TCP tracks sequence numbers to ensure transmitted bytes are acknowledged. If the sender has reason to believe a segment or ACK did not arrive in time, TCP resends that byte range:

```text
t=0.000  S -> R  SEQ=2001, LEN=1000    # bytes 2001..3000
t=0.025  R -> S  ACK=2001             # still missing byte 2001...
t=0.027  R -> S  ACK=2001
t=0.029  R -> S  ACK=2001
t=0.031  S -> R  SEQ=2001, LEN=1000    # resend byte range
t=0.040  R -> S  ACK=5001             # later bytes may already be present
```

Once the receiver later ACKs 5001, we know the **contiguous data boundary** reached 5000. It does not say the receiver/application processed the HTTP request once or twice: **TCP retransmission does not create a duplicate HTTP request** in the application stream when the TCP stack reassembles properly. By contrast, an SDK/app-level retry can emit a **new HTTP request** on the same or a new connection; inspect request IDs/logs to tell them apart.

### 5.2. One-Sided Capture Perspective

A capture at **sender egress** sees both the original and retransmitted packets. If the original leaves the sender without reaching **receiver ingress**, while the retransmission arrives, there is evidence the original **was lost between those two points**—still needing hop-by-hop narrowing. A receiver-only capture seeing the retransmission without the original may tag `Out-Of-Order`/`Previous segment not captured` depending on context, and cannot prove what the sender emitted earlier.

### 5.3. Why Are Packets Retransmitted?

- **Retransmission timeout (RTO):** no matching ACK arrived before the stack's computed timeout; intervals grow via algorithm and backoff rather than always being "exactly 1 second."
- **Fast recovery/fast retransmit:** duplicate ACK/SACK feedback signals a gap; sender resends before RTO expires.
- **Modern mechanisms:** RACK, TLP, and time/ACK-based loss recovery can trigger resends that do not match the classic "3 dup ACKs then fast retransmit" textbook pattern.
- **Spurious retransmission:** sender resends even though the original was still in flight, its ACK was delayed/dropped, or reordering gave a false signal.

**Never assert "Wireshark proved an RTO" simply because Info says Retransmission.** Distinguishing exact sender-side recovery algorithms requires sender TCP stack state/logs, timings, and full ACK/SACK visibility.

## 6. Fast Retransmit and RTO: Read Timing Without Guessing Root Cause

### 6.1. Fast Retransmission Is a Suggestive Label

In an active TCP flow, if the receiver sees out-of-order segments and repeats ACKs for the missing byte, the sender uses that feedback for rapid recovery. Wireshark may tag a resent segment as **Fast Retransmission** when sequence/timing/ACK meet the current version's heuristic rules.

Do not treat **"exactly 3 Dup ACKs"** as a universal rule. SACK, delayed ACKs, ACK thinning, RACK/TLP, reordering, and implementation differences alter counts and timings. The Fast Retransmission marker can also **be absent** even when the TCP stack recovered loss without waiting for RTO.

### 6.2. RTO: Time-Related Indicators

```text
Sender captures:
 t=0.000 SEQ=1001 LEN=1000
 t=0.310 SEQ=1001 LEN=1000  [Retransmission]
 t=0.930 SEQ=1001 LEN=1000  [Retransmission]
Receiver ACK path not fully captured
```

Large, growing intervals fit **timeout/backoff**, yet cannot confirm exact RTO by themselves. The TCP stack uses timers, SACK/RACK, smoothed RTT, and delayed/reordered ACKs; capture timestamps can also skew due to buffering. Inspect **ACK progression** and sender kernel counters if authorized.

### 6.3. Many Retransmissions Do Not Automatically Equal a Major Network Issue

One retransmission in a 2 GB transfer may have negligible effect; one retransmission on a high-latency link during a TLS handshake or before the first response byte can inflate TTFB noticeably. Evaluate **incident timing**, request latency, throughput, stream count, delivered bytes, and app error metrics rather than equating raw retransmission frame counts with packet loss rate.

**"Retransmission rate" does not equal "packet loss rate" directly.** A single byte range may be retransmitted multiple times, captures may drop segments, or SPAN may duplicate frames; define counts over unique sequence ranges/packets alongside capture completeness.

## 7. Out-of-Order: Segments Arriving Out of Sequence Order

### 7.1. Reordering Is Not Data Loss

IP packets can traverse different paths or queues and reach the receiver out of sequence order. TCP buffers early segments and delivers data to the application in **byte order**. Example:

```text
Sender emits:
  S1: SEQ=1001 LEN=1000
  S2: SEQ=2001 LEN=1000
  S3: SEQ=3001 LEN=1000

Receiver observes:
  S1: 1001..2000   -> ACK 2001
  S3: 3001..4000   -> ACK 2001; possibly SACK block 3001..4001
  S2: 2001..3000   -> ACK 4001
```

At the receiver, S3 **arrived early**, yet zero packets were lost; S2 simply arrived late. Wireshark at one vantage may tag S2 as `Out-Of-Order` because its sequence is lower than an earlier observed segment within a timing threshold. Still, **seeing the same sequence range again** could also be a retransmission or capture duplicate; check timestamps from both sender and receiver.

### 7.2. Criteria Separating Reordering from True Loss

| Multi-Point Observation | Stronger Interpretation | Still Needs Verification |
|---|---|---|
| Sender emits S1,S2,S3; receiver gets S1,S3,S2, each range once | **In-transit reordering** between the two points (if captures are complete) | Capture timestamps, mirror/queues/buffers |
| Sender emits S1,S2,S3; receiver gets S1,S3, then sender resends S2 and receiver gets it | Consistent with **loss of S2 in transit** | Exact drop hop, intermediate captures |
| Receiver sees S3 before S2; sender capture also shows S3,S2 | Possible **sender/NIC/capture ordering**, not necessarily network reordering | TSO/GSO, multi-queue, capture hook |
| Receiver sees S2 twice; sender emitted twice | Likely genuine retransmission | Why sender resent, ACK path |
| Receiver sees S2 twice; sender emitted only once | Possible path packet duplication or capture duplication | Capture TAP/bridge/SPAN at multiple hops |

**Never equate "Wireshark Out-Of-Order" with "the TCP application processed out-of-order data."** TCP reassembles by sequence; standard applications receive an ordered byte stream even when IP packets are reordered.

### 7.3. ECMP, LAG, and Multipath Can Skew Arrival Order

ECMP normally hashes per flow to limit reordering, yet policy routing, failover, per-packet/flowlet load balancing, link congestion, NIC RSS/multi-queue, tunnels, or path changes can deliver packets out of sequence. If only certain streams reorder, compare **5-tuple, next-hop, actual path**, and timestamps; do not blame "ECMP" merely because not all flows fail.

Packets duplicated/reinjected by middleboxes can share old sequence numbers, which Wireshark cannot immediately distinguish from sender retransmissions. Use **timestamps at both sender and receiver** and packet evidence before/after the middlebox to tell them apart.

## 8. Duplicate ACK: Repeated ACKs Do Not Prove Packet Loss on Their Own

### 8.1. Cumulative ACK Holds Steady While a Gap Persists

When a receiver gets segments beyond a missing byte offset, it emits ACKs holding the next-expected-byte value:

```text
R receives bytes 1001..2000 -> R sends ACK=2001
R receives bytes 3001..4000 -> R sends ACK=2001 (dup ACK, possibly SACK)
R receives bytes 4001..5000 -> R sends ACK=2001 (dup ACK, possibly SACK)
R receives bytes 2001..3000 -> R sends ACK=5001
```

Repeated ACKs with the same number mean **the contiguous receive edge has not advanced**, not directly that a packet was destroyed. Packets might be reordered, earlier ACKs might have been lost, or the receiver got later data and awaits the gap.

### 8.2. ACK-Only vs. ACKs Carrying Payload

A TCP segment with the ACK flag set can carry data; that is normal in full-duplex traffic. Wireshark's `Dup ACK` relies on **multiple field conditions and stream state**, not merely matching `tcp.ack`. Pure ACK `LEN=0` packets repeated for window updates, keepalives, persist probes, delayed ACKs, or reordering are not necessarily analyzed as recovery-triggering duplicate ACKs.

When reading a row:

- Check the **direction** of the ACK: client ACKs confirm **server-sent data**, and vice versa.
- Check current `tcp.ack` against immediately preceding ACKs—did it advance?
- Check `tcp.len`, TCP flags, receiver window, and SACK options.
- Check inter-packet spacing and the sequence range of data already received.
- Check whether retransmissions follow in the **data direction** after those ACKs.

### 8.3. Do Not Infer Lost Packet Type Purely from Multiple Dup ACKs

```text
ACK=5001
ACK=5001
ACK=5001
ACK=5001
```

Four identical lines **are insufficient** to conclude "packet 5001 was dropped on the switch." They may result from capture duplication, out-of-order sender delivery, ACK duplication, ACK loss, or path reordering. SACK blocks plus packet records at both sender and receiver pinpoint gaps much more reliably.

When counting "Dup ACKs," never divide raw `tcp.analysis.duplicate_ack` matches by total packets and call it a loss rate: a single gap can trigger many ACKs, and different receivers/clients emit ACKs at different cadences.

## 9. SACK, DSACK, and Understanding ACKs Beyond a Gap

### 9.1. Selective ACK Advertises Received Data Blocks

If both peers negotiate **SACK Permitted** during the handshake, the receiver can use the TCP SACK option to report **non-contiguous byte ranges received past the cumulative ACK**:

```text
Sender transmitted:
  [1001..2000] [2001..3000] [3001..4000] [4001..5000]

Receiver holds:
  1001..2000, 3001..5000
Receiver sends:
  Cumulative ACK=2001
  SACK block [3001,5001)
```

Bracket notation `[start,end)` means bytes from `start` through `end−1`. SACK does not advance the cumulative ACK across a missing gap; it tells the sender which later ranges arrived so only the gap need be resent.

`SACK Permitted` in SYN/SYN-ACK **is only a capability**, not proof every ACK will carry SACK. In mid-stream captures lacking the handshake, absence of SACK in an ACK does not prove SACK is unsupported.

### 9.2. Duplicate SACK (DSACK) and Unnecessary Retransmissions

DSACK uses the SACK option to tell the sender the receiver received a **duplicate copy of data it already held**, depending on scenario/implementation. It helps identify **spurious retransmissions**, packet duplication, or reordering, though without a sender capture it cannot tell whether the sender or a network device duplicated the packet.

When a segment is labeled `Spurious Retransmission`, check:
- Did an earlier cumulative ACK actually cover the range?
- Did that ACK reach **the sender** before the sender decided to retransmit, or only reach the capture point?
- Do DSACK or TCP timestamps provide corroborating evidence?
- Were frames missing or misordered when merging multi-source traces?

Never alter TCP congestion control or SACK settings over a single DSACK; first verify actual impact and trace quality.

### 9.3. TCP Timestamps Are Not PCAP Timestamps

The TCP Timestamp option (TSval/TSecr) lives inside the TCP header; `frame.time` is when the capture tool recorded the frame. TSval helps match sender-emitted data across captures within a flow, not serve as a synchronized UTC clock across hosts. RTT derived from timestamps can be skewed by capture point, pacing, delayed ACKs, and path asymmetry.

## 10. Distinguishing Three Commonly Confused Labels: Retransmission, Out-of-Order, Spurious

| Scenario | Wireshark May Show | Independent Verification |
|---|---|---|
| Sender genuinely resends a segment because data wasn't ACKed | Retransmission/Fast Retransmission | Sender capture shows two sends; receiver/ACK align |
| Original segment arrives late, after higher-sequence segments | Out-Of-Order, sometimes mislabeled retransmission | Sender emitted only once; receiver order differs |
| Sender resends data already ACKed by receiver; ACK didn't reach sender in time | Spurious Retransmission/DSACK | Two-sided ACK timing, TCP options, state |
| SPAN mirror records the exact same frame twice | Retransmission/Out-Of-Order/duplicate frames depending on version | Check frame timestamps, TTL/IP ID, multi-interface captures |
| Initial capture starts mid-connection | Previous segment not captured, Acked unseen | Re-capture from SYN with both directions |
| ECMP flow changes path or fails over mid-transfer | Out-Of-Order and Dup ACKs may spike | Route telemetry, per-flow path, synced captures |

Wireshark uses a **classification heuristic** driven by state built from observed packets. When one frame exhibits multiple anomalies, the tool tags it by **analyzer priority rules**, not every possible root cause. Never force a frame into one cause before inspecting logs and full traces.

## 11. Previous Segment Not Captured and ACKed Unseen Segment

### 11.1. "Previous segment not captured" Speaks About the Capture

Suppose a client-side capture shows:

```text
Frame 101  S->C  SEQ=1001, LEN=1000
Frame 105  S->C  SEQ=3001, LEN=1000 [TCP Previous segment not captured]
```

Between these frames, Wireshark did not observe bytes 2001..3000 **in its capture**. That segment might have:
- been sent and **actually lost** in transit before the capture point;
- arrived yet been **missed by the capture** due to dropped packets, SPAN oversubscription, or filters;
- traversed a different interface/path bypassing the capture point;
- not yet been emitted when frame 105 was observed due to sender/middlebox reordering;
- suffered sequence/connection-reuse misattribution in a trace missing the handshake.

**The label literally says "not captured," not "packet lost at router."** Proving true loss requires confirming the packet left the sender and never reached the receiver within a reliable window/vantage.

### 11.2. "ACKed unseen segment" Does Not Prove a Bogus ACK

```text
Sender data capture at this point: only SEQ=1001 LEN=1000
Receiver ACK observed: ACK=4001
Wireshark: ACKed unseen segment
```

The receiver is acknowledging bytes Wireshark never observed in the preceding data stream. On asymmetric routes or single-interface mirrors, this is normal because **the capture missed a direction/branch**. If a capture at the sender has both directions and zero drops yet still shows ACKs for unsent bytes, check reordering, timestamps, and sequence context.

### 11.3. Verifying Trace Quality

- Start captures from **SYN/SYN-ACK/ACK** whenever possible rather than mid-stream.
- Capture both directions of the exact 5-tuple or translated session; avoid `tcp dst port 443` alone, which drops replies.
- Inspect capture interface/tool drop stats, mirror capacity, file truncation, and ring-buffer rotation.
- Record exact timestamps/timezone, interface, capture point, capture filter, NIC offload, and Wireshark/tshark version.
- With multiple capture sources, normalize clocks and tag each vantage before merging; post-merge frame order can diverge from reality.

## 12. ZeroWindow, Window Full, and TCP Flow Control

**Flow control** limits TCP data in flight using the receiver-advertised **receive window (rwnd)**, distinct from the sender's **congestion window (cwnd)** managed by congestion control. Wireshark cannot extract true `cwnd` solely from TCP headers. `ZeroWindow` and `Window Full` normally pertain to **rwnd**, not proof of a congested WAN link.

### 12.1. Reading ZeroWindow in the Data Receiver's Direction

```text
t=0.000 Server -> Client: TCP data
t=0.100 Client -> Server: ACK=50001 WIN=8192
t=0.200 Server -> Client: TCP data
t=0.250 Client -> Server: ACK=58193 WIN=0     [TCP ZeroWindow]
t=1.250 Server -> Client: ZeroWindowProbe
t=1.260 Client -> Server: ACK=58193 WIN=0
t=2.000 Client -> Server: ACK=58193 WIN=16384 [Window Update]
t=2.010 Server -> Client: data resumes
```

WIN values are illustrative. TCP window scaling is negotiated in SYN/SYN-ACK; in mid-stream traces, Wireshark may lack the scale factor, making calculated windows inaccurate. A receiver advertising window=0 for long periods commonly reflects an **application not draining its socket fast enough**, backpressure, CPU/disk/queue pressure, or app bugs—not router packet loss.

| Label | Conditional Interpretation | Additional Test |
|---|---|---|
| `[TCP ZeroWindow]` | Receiver signals its receive buffer is temporarily full | Is the receiving app/socket still reading? |
| `[TCP Window Full]` | In-flight data reaches the known advertised receive window per heuristic | Were ACKs and window updates dropped from the capture? |
| `[TCP Window Update]` | Receiver modifies its advertised receive window | Does the sender resume sending data? |
| `[TCP ZeroWindowProbe]` | Sender checks if a 0 window has reopened | Persist timer spacing and window response |
| `Window Scaling option` | Negotiation needed to compute scaled rwnd | Were SYN/SYN-ACK captured? |

If an HTTP download stalls while the client advertises ZeroWindow, focus on the **client/receiving application** rather than tuning MSS or upgrading link bandwidth. If both retransmissions and ZeroWindow occur, build separate timelines and avoid forcing both into a single cause.

## 13. Other TCP Warnings and Confidence Levels

| Field/Label | What It Inspects | What It Does Not Prove |
|---|---|---|
| `tcp.analysis.ack_rtt` | Estimates RTT from observed data/ACK | One-way delay or full application RTT |
| `tcp.analysis.bytes_in_flight` | Estimated unACKed bytes in the trace | Sender's actual congestion window |
| `tcp.analysis.keep_alive` | TCP keepalive probe per heuristic | Application heartbeat failure |
| `tcp.analysis.keep_alive_ack` | ACK reply to keepalive | TCP data loss |
| `tcp.analysis.zero_window_probe` | Sender probing a 0 receive window | Congestion/RTO |
| `tcp.analysis.lost_segment` | "Previous segment not captured" | Packet definitely dropped on the wire |
| `tcp.analysis.ack_lost_segment` | "ACKed unseen segment" | Receiver ACKing erroneously |
| `tcp.flags.reset == 1` | Observed TCP RST | Reason or who triggered the reset |

Field names and heuristics vary by Wireshark version; **Expert Information** groups items by severity/category to prioritize review, not as a root-cause verdict. TCP RST can come from a host/app, proxy, NAT timeout, or a firewall actively sending REJECT; FIN relates to controlled one-way TCP close. Seeing RST after retransmissions requires checking **RST origin**, sequence/ACK, and logs rather than assuming retransmissions caused the RST.

## 14. Wireshark Workflow: From PCAP to One Stream

### 14.1. Check Capture Context First

Document the source file, **host/interface/zone**, timestamps and timezone, capture filter, snaplen, capture-tool dropped packets (if reported), SPAN/TAP devices, NIC offload, and NAT/VRF. A sender-only PCAP cannot tell you what the receiver observed.

### 14.2. Identify the Conversation and Read Both Directions

1. Open **Statistics → Conversations → TCP** and select source/destination/port/time matching the ticket.
2. Account for translated tuples across NAT; port 443 may host hundreds of TCP streams.
3. Choose **Follow → TCP Stream** to find the stream index **in this specific file**.
4. Filter `tcp.stream == N`; never carry index `N` across to a different PCAP as a fixed identity.
5. Expand **Transmission Control Protocol → seq, ack, len, flags, receive window, TCP options, TCP Analysis**.
6. Inspect both data and ACK directions, starting before the warned frame until ACKs advance or the connection closes.

One TCP stream can carry many HTTP/2 requests; one HTTP request can retry on a new stream. Encrypted TLS payloads still allow full TCP byte-range analysis, though URIs/request IDs require correlating application logs.

### 14.3. Use Columns and Graphs Instead of Only Info

Add `tcp.stream`, `tcp.seq`, `tcp.ack`, `tcp.len`, `frame.time_relative`, and `tcp.window_size` as columns where supported. Use consistent raw or relative sequence numbers when comparing two ends. Read the **data direction first**, then ACKs in the opposite direction: duplicate ACKs emitted by the client indicate a gap in **server→client data**, not client→server loss.

In HTTPS, never interpret "Wireshark shows no HTTP" as "no HTTP happened": TLS encrypts HTTP, requiring decryption keys for content while TCP analysis needs none.

## 15. Useful Display Filters to Find Exact TCP Warnings

**Display filters** only hide/show frames already in the capture. Paste the expressions below **one line at a time** into Wireshark without comment lines:

```text
tcp.stream == 7
tcp.analysis.flags
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.spurious_retransmission
tcp.analysis.out_of_order
tcp.analysis.duplicate_ack
tcp.analysis.lost_segment
tcp.analysis.ack_lost_segment
tcp.analysis.zero_window
tcp.analysis.window_full
tcp.analysis.window_update
tcp.analysis.zero_window_probe
tcp.analysis.keep_alive
tcp.analysis.keep_alive_ack
tcp.flags.reset == 1

tcp.stream == 7 && tcp.analysis.retransmission
tcp.stream == 7 && (tcp.analysis.out_of_order || tcp.analysis.duplicate_ack)
tcp.stream == 7 && (tcp.analysis.retransmission || tcp.analysis.fast_retransmission || tcp.analysis.spurious_retransmission)
```

When filtering by address, account for NAT, IPv4/IPv6, and direction:

```text
ip.src == 192.0.2.10 && ip.dst == 198.51.100.20 && tcp.port == 443
ipv6.src == 2001:db8:100::10 && tcp.port == 443
tcp.stream == 7 && tcp.len > 0
tcp.stream == 7 && tcp.len == 0 && tcp.flags.ack == 1
```

`tcp.stream == 7` is illustrative, not universal across PCAPs. `tcp.analysis.flags` is good for **finding candidates**, not treating every hit as a retransmission. If a field is missing in your Wireshark install, inspect **Display Filter Expression**, version, and packet details instead of guessing.

### 15.1. One-Way Filtering Creates Misleading Context

```text
tcp.stream == 7 && ip.src == 192.0.2.10
```

This filter hides the peer's ACKs from view; **analysis in the full file** still accounts for hidden packets. However, if you **export displayed packets** to a new PCAP, the ACKs are physically stripped—opening that subset PCAP triggers false "ACKed unseen segment" and gap warnings. Always retain the **full bidirectional original capture** for investigation and note clearly if exporting a presentation subset.

### 15.2. Display Filters Are Not Capture Filters

```bash
# This is a tcpdump/libpcap BPF capture filter: captures both directions of TCP/443
# Run only on authorized endpoints and interfaces
sudo tcpdump -ni eth0 -tttt -c 150 -s 0 \
  'tcp and host 198.51.100.20 and port 443'
```

Wireshark display filters use `tcp.port == 443`, not BPF `tcp port 443`. A faulty or one-way capture filter makes TCP analysis unreliable. Across NAT/VPN, gateways rewrite tuples; capturing on an interface with only pre-NAT IPs misses post-translation packets.

`-s 0` saves full payloads in the PCAP, potentially including sensitive data. Follow shorter snaplen policies if mandated, and note explicitly when payload bytes or TCP options were truncated; never capture more broadly than authorized merely for convenience.

## 16. TCP Stream Graphs and Expert Information

Use **Statistics/Graphs → TCP Stream Graphs** (menu path varies by version) after isolating a stream. Useful views include:

| Graph | What to Inspect | Limitations |
|---|---|---|
| **Time-Sequence (Stevens)** | Data sequence progress over time, flat stalls, and repeats | Does not pinpoint which hop dropped packets |
| **Time-Sequence (tcptrace)** | Data and ACK/SACK progression along the timeline | Missing ACKs in capture skew inference |
| **Round Trip Time** | RTT estimates derived from observed data/ACKs | Affected by delayed ACKs, capture timing, RTT asymmetry |
| **Throughput** | Bytes/time of the flow | Not identical to business/SLO throughput |
| **Window scaling/window graph** | Advertised window and limits where supported | Mid-stream capture may lack scale option |

If data sequence goes "flat" for a second, inspect that window: did the receiver advertise ZeroWindow? Was the sender awaiting ACKs? Were there SACK gaps or loss recovery? If HTTP TTFB rises concurrently, you have grounds to link the transport stall to app experience—after verifying **the stream matches the exact failing request**, not a random stream with warnings.

**Expert Information** aggregates dissector errors and notices; a Warning is not an objective verdict that "router X dropped packets." When reporting counts, state **flagged frames out of total observed frames/streams**, highlighting capture completeness and the distinction between warnings and unique lost packets.

## 17. TShark for Reproducible Timeline Extraction

Once you have an **authorized PCAP**, TShark provides repeatable CLI inspection without launching the GUI. Commands below **only read files**, sending no traffic and changing no system state:

```bash
# List frames carrying TCP analysis flags in an existing capture
tshark -r case.pcapng -Y 'tcp.analysis.flags' \
  -T fields -e frame.number -e frame.time_relative \
  -e tcp.stream -e tcp.seq -e tcp.ack -e tcp.len -e _ws.col.Info

# Isolate one stream; read both data and ACKs in exact PCAP order
tshark -r case.pcapng -Y 'tcp.stream == 7' \
  -T fields -e frame.number -e frame.time_epoch \
  -e ip.src -e ipv6.src -e tcp.srcport \
  -e ip.dst -e ipv6.dst -e tcp.dstport \
  -e tcp.seq -e tcp.ack -e tcp.len -e _ws.col.Info

# Cross-check marker types on the same stream
tshark -r case.pcapng \
  -Y 'tcp.stream == 7 && (tcp.analysis.retransmission || tcp.analysis.fast_retransmission || tcp.analysis.out_of_order || tcp.analysis.duplicate_ack)' \
  -T fields -e frame.number -e frame.time_relative -e tcp.seq \
  -e tcp.ack -e tcp.len -e _ws.col.Info
```

`case.pcapng` is a placeholder filename; use only authorized captures. `_ws.col.Info` is a UI/analyzer summary string, **not a replacement for raw TCP fields**. Field names and decoders vary across versions; run `tshark -v`, check your version's Field Reference, and record the version in reports.

**Never count "Retransmission" hits in TShark and report that count as dropped packets.** One sequence range can resend multiple times, segment coalescing varies, the original capture might have missed ACKs, or flows may follow different paths. If computing a ratio, explicitly define numerator, denominator, stream scope, and time window, and label it **retransmission observations in capture**, not root cause.

## 18. Audit PCAP Quality Before Blaming Infrastructure

### 18.1. Capture Packet Loss Differs from Network Packet Loss

A PCAP can miss frames due to capture CPU saturation, full libpcap buffers, slow disk I/O, short snaplen, SPAN oversubscription, overly narrow filters, or asymmetric routing bypassing the observed interface. This triggers `Previous segment not captured`, `ACKed unseen segment`, or inaccurate retransmission/out-of-order flags.

| Capture Issue | Typical Symptom | Cross-Check |
|---|---|---|
| **Undersized SPAN/TAP** | Sequence gaps, jumping ACKs, frames dropped during bursts | Port counters, host/TAP capture of the same flow |
| **Bidirectional mirror duplication** | Identical frames appearing twice milliseconds/microseconds apart | Timestamps, L2 metadata, mirror directions, sender capture |
| **One-way visibility** | Dense ACKed unseen / analysis gaps | Full-duplex bidirectional capture, asymmetric routing |
| **Mid-connection start** | Missing SYN/MSS/SACK/window scale | Re-capture starting at handshake if reproducible |
| **Short snaplen** | Truncated frames; stripped headers/options/payloads | Capture metadata; adjust snaplen per policy |
| **NAT/overlay** | Tuples change across capture points | NAT/conntrack tables and topology |
| **Clock skew on merge** | Phantom Out-of-Order, negative/skewed RTT, "arrived before sent" | Sync clocks and compare per-vantage timelines |

If the capture tool reports "0 dropped packets," that is helpful yet **does not guarantee upstream SPAN/mirroring dropped zero frames**. Packets lost before the capture hook never reach the capture host's drop counter.

### 18.2. Offloading Creates "Unusual" Packets in PCAPs

**TSO/GSO** lets the kernel/NIC pass oversized TCP payloads to be split onto the wire; sender captures **before segmentation** show TCP/IP "packets" exceeding MTU. **GRO/LRO** coalesces inbound packets on receive. Checksum offload defers final checksum calculation to the NIC, causing host captures to flag `incorrect TCP checksum` even when wire frames are valid.

When seeing `tcp.len` far above expected MSS:
- check whether the capture was taken **before or after NIC segmentation/aggregation**;
- inspect handshake TCP options/MSS, interface MTU, tunnel overhead, and wire packets at a TAP/SPAN;
- never treat a 64 KiB host-capture frame as proof that an Ethernet switch forwarded a 64 KiB IP packet across a 1500 MTU link.

Never disable production offload just for "cleaner PCAPs"; it raises CPU load and alters timing. If testing offload behavior in a lab, document settings and approval scope.

### 18.3. Detecting Duplicate Packets That Are Not TCP Retransmits

For instance, on a SPAN, frame A appears twice with **identical source/dest MAC, TTL, IPv4 ID, TCP sequence, length, and nearly identical timestamps**, while the sender capture shows only one frame. That points to mirror duplication. Conversely, if the sender capture shows two sends of that sequence range spaced 200 ms apart and the receiver receives two copies, that fits a genuine retransmission. Still, **matching IP ID/TCP timestamps are not absolute proof** given offload, traffic shaping, or real middlebox duplication.

If traces are truncated, payload-equality checks fail; compare headers across multiple vantage points and state limitations.

## 19. Multi-Point Workflow: Which Hop Actually Dropped Data or ACKs?

### 19.1. Map the Path Along the Data Direction

```text
Client C --- GW-C --- Firewall F --- Router R --- LB --- Server S
  |          |             |            |       |       |
  CAP-C    CAP-GW       CAP-F-in/out   CAP-R   CAP-LB  CAP-S
```

A flow may undergo NAT at F, TLS termination at LB, and 5-tuple ECMP. Correlate sequences **within the same TCP connection** across NAT (TCP SEQ/ACK usually stay intact unless a TCP proxy/sequence rewriter sits inline; a proxy creates **two separate connections**). Never equate `tcp.stream == 1` across two PCAPs as a network-wide ID.

### 19.2. Pinpointing Drop Location Requires Paired Observations

For S→C data `SEQ=2001 LEN=1000`:

1. CAP-S confirms S emitted the original packet; CAP-R ingress sees it.
2. CAP-R egress **lacks the packet** within a reliable window, corroborated by matching R drop/error counters or logs.
3. CAP-C lacks the original packet, receives later bytes, and emits duplicate ACK/SACK.
4. S eventually retransmits 2001..3000; CAP-C receives it and ACKs forward.

With all four conditions satisfied, there is solid evidence the packet dropped at **R or immediately at R's egress**, depending on tap placement. If only CAP-C lacks it, you cannot blame R.

### 19.3. Separating Data Loss from ACK Loss

| Data Capture | ACK Capture | Likely Explanation |
|---|---|---|
| Original sent, never reaches receiver | Receiver emits dup ACKs / SACK gap | Data-path loss/reordering on S→C |
| Receiver gets all data and sends new ACK | Sender never sees ACK and retransmits | ACK-path loss on C→S or sender missed ACK |
| Sender resends while receiver already got original | Receiver sees duplicate data / DSACK | Spurious retransmission, delayed/lost ACK, or reordering |
| Both data and ACKs appear cleanly at both ends | App still times out | Different connection, TLS/HTTP/backend stall, or request ID mismatch |

Sometimes data reached the receiver yet the receiver **held off sending an ACK** briefly due to delayed ACK rules; never call that ACK loss without sender/receiver corroboration.

### 19.4. Correlating Timestamps Properly

Prefer NTP/PTP synchronization when tight precision is required; record offsets and error bounds. A packet passing two vantages can be **timestamped before vs. after a queue**, so never assert an exact 1 ms transit delay across two clocks skewed by 5 ms. Without sync, track event order **per capture point** and match via TCP SEQ/ACK/TSval/5-tuple while stating bounds.

## 20. Case Study A — Out-of-Order Without Byte Loss

**Simulated symptom:** File download completes cleanly, yet receiver Wireshark shows many `Out-Of-Order`/`Dup ACK` tags, prompting ops to propose replacing a router.

| Receiver Time | Packet/Event | Impact |
|---|---|---|
| 0.000 s | `SEQ=1001 LEN=1000` | ACK advances to 2001 |
| 0.010 s | `SEQ=3001 LEN=1000` | Awaits 2001..3000; ACK 2001 + SACK |
| 0.013 s | `SEQ=2001 LEN=1000` | Fills gap; ACK advances to 4001 |
| 0.050 s | HTTP download proceeds | Zero retries/timeouts |

**Sender evidence:** S emitted 2001 before 3001, **each range once**; receiver saw them reversed; S never retransmitted 2001. Dual-sided captures support **in-path packet reordering**, not packet loss. Inspect routing/ECMP/LAG/queues if latency impact becomes significant, rather than tweaking link aggregation while business SLOs are met.

**Caveat:** If sender capture has TSO and the NIC transmitted segments in a different order than host capture timestamps, verify on-wire or via NIC telemetry before blaming the network rather than host NIC queues.

## 21. Case Study B — Segment Loss, Dup ACK/SACK, and Recovery

**Simulated symptom:** Large HTTP response from server S to client C pauses briefly then resumes. Source/destination are verified via VIP, port, and timestamp.

```text
S emits:
 t=0.000  SEQ=1001  LEN=1000
 t=0.002  SEQ=2001  LEN=1000    <-- packet P
 t=0.004  SEQ=3001  LEN=1000
 t=0.006  SEQ=4001  LEN=1000

C receives:
 SEQ=1001 -> ACK=2001
 (P=2001 absent)
 SEQ=3001 -> ACK=2001; SACK [3001,4001)
 SEQ=4001 -> ACK=2001; SACK [3001,5001)

S then sends:
 t=0.015 SEQ=2001 LEN=1000   [retransmission]
C receives -> ACK=5001
```

**Correct perspective:** C repeats ACK 2001 because of a gap in **S→C**, not lost C→S data. S capture shows P left; captures right before/after firewall F show P entered F without leaving F; firewall logs/counters show a drop matching 5-tuple and timestamp. C receives the retransmission and ACK jumps to 5001. This provides solid grounds to attribute the initial packet drop to the hop involving F on the measured flow.

**Do not infer:** Wireshark's `Fast Retransmission` tag does not prove RACK vs. three duplicate ACKs at the sender. Proving exact recovery timer/implementation requires sender TCP stack state/telemetry.

**Post-change check:** After an authorized policy fix, re-measure ACK progression/unique sequence gaps, app downloads, counterpart captures, and F's counters. Never open `any-any` rules just to silence a Wireshark label.

## 22. Case Study C — ACK Loss Causing Spurious Retransmission

**Simulated context:** From a sender-only capture, Wireshark flags `[TCP Retransmission]` on server-sent data, while users report no missing content yet higher RTT.

```text
S -> C: SEQ=1001 LEN=1000      # first transmission
C receives 1001..2000, emits ACK=2001
ACK is lost/delayed on C -> S before S observes it

S, lacking timely ACK, retransmits:
S -> C: SEQ=1001 LEN=1000      # retransmission

C already holds data, receives duplicate, may emit DSACK
S eventually receives ACK=2001/DSACK
```

Capture at **C ingress** shows original data arrived; **C egress** shows ACK=2001 left C; at hop F, ACK entered F without exiting per policy/counters; sender missed the ACK until after retransmitting. Hence `Retransmission` at S stems from **C→S ACK loss**, not S→C data loss.

Some analyzers tag `Spurious Retransmission` if they saw an ACK covering the range prior to seeing the resend. However, that only proves **the ACK reached the capture**, not that the sender processed it before triggering retransmission. Match sender/receiver/device traces to pinpoint why.

**Post-change check:** Fix the ACK-path hop per policy, compare flow ACK progression, retransmissions, and app latency; do not tune server congestion control when the fault sits on the feedback path.

## 23. Case Study D — ZeroWindow from a Slow-Reading Application

**Simulated context:** User downloads large data from server. PCAP exhibits throughput gaps and `ZeroWindowProbe` events while switch packet-loss counters remain flat.

| Time | Sender of Packet | Event |
|---|---|---|
| 11:20:00 | Client | `ACK=80001 WIN=4096` |
| 11:20:01 | Client | `ACK=84097 WIN=0 [ZeroWindow]` |
| 11:20:03 | Server | Zero-window probe |
| 11:20:03 | Client | Window still 0 |
| 11:20:05 | Client | `WIN=16384 [Window Update]` |
| 11:20:05 | Server | Data stream resumes |

The server cannot keep sending because the client advertises zero remaining receive space, not because packets are dropping. On the client, the application is writing slowly to disk and not draining its socket fast enough; I/O queue and socket buffer logs match the timeline. Measure **client** CPU/disk/consumer queues and check window updates. **Never** arbitrarily lower MSS or add link bandwidth to fix receiver backpressure.

If retransmissions occur concurrently, analyze **flow control and packet loss** as two potentially coexisting hypotheses. Declare root cause only when client logs/traces verify the temporal sequence.

## 24. Case Study E — SPAN Duplication and TSO Creating False Warnings

**Simulated context:** A mirror-port capture shows 30% of frames tagged as retransmissions/out-of-order by Wireshark, yet neither host reports matching retransmissions and HTTP 200 performance is steady.

### 24.1. Counter-Evidence

- SPAN mirrored both **ingress and egress** across multiple ports simultaneously, copying transit frames multiple times into the same capture.
- Duplicate records share identical TCP sequence/ACK, L2/TTL/IP ID, and timestamps separated only by mirror switching latency.
- Sender endpoint capture confirms each sequence range left **once**; receiver also got each range once, with steady ACK progress.
- On the sender, host capture also shows TCP payloads exceeding MSS due to **TSO/GSO**, whereas a trusted wire TAP shows no oversized wire packets.

**Conclusion:** Wireshark warning percentages in the SPAN trace are inflated by **capture artifacts** and cannot quantify network packet loss. Reconfigure the mirror within approved scope or capture via a TAP/endpoint rather than changing TCP tuning to erase labels.

Never declare "identical frames are definitely SPAN" without counter-evidence: middleboxes can genuinely duplicate packets. Document capture vantage and limits to avoid missing real bugs.

## 25. Case Study F — TLS/HTTP Timeout and TCP Warnings Must Match the Exact Request

**Simulated context:** `curl https://app.lab.test` from a branch over VPN occasionally times out during TLS handshake. Capture shows server→client retransmissions after ServerHello; the endpoint runs TCP/443 over a small-MTU tunnel.

### 25.1. Layered Investigation

1. **DNS/IP:** An FQDN may have multiple A/AAAA records and load balancers; record real IP, VPN egress, and SNI.
2. **TCP:** SYN/SYN-ACK/ACK succeed, server sends large data segments; client Wireshark shows sequence gaps and dup ACK/SACK.
3. **Routing/MTU:** At the VPN gateway, IP packets with DF set exceed the effective path MTU. ICMP Frag Needed or IPv6 Packet Too Big must reach the sender; if blocked, the sender keeps retransmitting oversized packets.
4. **TLS:** Never assume a certificate bug merely because the TLS handshake stalled. TLS 1.3 Certificates are encrypted; inspect TCP byte ranges, TLS endpoint logs, and true verification errors.
5. **Application:** `curl` timing out during TLS handshake with no HTTP status differs completely from an HTTP 504 returned by a reverse proxy after TLS succeeded.

If gateway captures show oversized packets discarded, ICMP PTB emitted, a firewall dropping PTB, and the sender failing to shrink segments, **you have evidence of a PMTUD black hole**. Client-side TCP retransmissions alone cannot prove PMTU: congestion/loss, TLS bugs, or capture artifacts look similar.

### 25.2. Alternative Branch: TLS Completes, HTTP 503

If Wireshark shows TCP handshake/TLS and HTTP bytes delivered cleanly, and the proxy returns `503` for the matching request ID, investigate backend/upstream health. Retransmissions on an unrelated connection **do not** turn a `503` into network loss. Tie layers together via matching stream and timestamps.

## 26. Decision Flowchart from TCP Labels to Root-Cause Evidence

```mermaid
flowchart TD
    A["See TCP Retransmission/Out-of-Order/Dup ACK"] --> B["Identify tcp.stream, 5-tuple, direction, and time"]
    B --> C{"Capture bidirectional and started from SYN?"}
    C -->|"No"| D["Document capture limits, check loss/offload/SPAN, recapture right flow"]
    C -->|"Yes"| E["Read seq, len, ack, SACK, window in timeline"]
    E --> F{"Did receiver advertise window 0?"}
    F -->|"Yes"| G["Check receiver app/backpressure, ZeroWindowProbe/Update"]
    F -->|"No"| H{"Sequence gaps and Dup ACK/SACK present?"}
    H -->|"Yes"| I["Compare sender egress vs. receiver ingress for same byte range"]
    H -->|"No"| J["Check ACK path, timers, capture artifacts, TLS/HTTP app"]
    I --> K{"Sender sent original range, receiver missed it?"}
    K -->|"Yes"| L["Check intermediate hops to isolate data-path loss"]
    K -->|"No"| M["Check reordering/ACK loss/spurious/capture duplication"]
    D --> N["Consolidate logs, counters, app latency, and confidence"]
    G --> N
    J --> N
    L --> N
    M --> N
    N --> O["Apply approved fix, re-verify failing flow and control"]
```

This diagram guides **the next measurement**, rather than automatically naming a faulty router. If multiple causes coexist (receiver window 0 **and** firewall packet drops), document both evidence chains and prioritize by business impact.

### 26.1. Phrasing Findings with Proper Certainty

- **Solid observation:** "In PCAP C, frame 105 shows ACK=2001, and frame 110 shows ACK=2001 with SACK [3001,5001)."
- **Valid inference:** "The receiver lacks byte range 2001..3000 relative to the packets observed at C."
- **Needs further proof:** "Range 2001..3000 left S yet failed to reach C; which hop dropped it cannot be determined from PCAP C alone."
- **Root cause only with data:** "F ingress observed the original frame; F egress lacked it, with matching tuple/timestamp deny/drop logs. After the approved policy change, the frame reached C and the request succeeded."

A short, properly bounded statement beats a lengthy report asserting certainty straight from Info lines.

## 27. Practice Exercises with Answers

**Exercise 1.** Sender transmits `SEQ=1001 LEN=1000` and `SEQ=2001 LEN=1000`; receiver returns ACK=3001. What does this ACK mean?

*Answer:* The receiver **contiguously** received every byte up through 3000 (assuming consistent state/timeline) and expects byte 3001 next. The ACK does not confirm frame #3001 or HTTP business success.

**Exercise 2.** Receiver sees `SEQ=1001 LEN=1000` then `SEQ=3001 LEN=1000` and sends ACK=2001. Can we conclude packet `SEQ=2001` was dropped at a router?

*Answer:* No. The receiver lacks bytes 2001..3000 at that moment; causes include loss, reordering, capture drop, or delayed transmission. Inspect sender/receiver captures and intermediate counters/logs.

**Exercise 3.** Three `[TCP Dup ACK]` rows appear from client to server. Which direction likely has missing data packets?

*Answer:* ACKs from **client** confirm data traveling **server→client**. Suspect a gap in that data direction, though loss is not yet proven; inspect cumulative ACKs, SACKs, and data packets.

**Exercise 4.** At the receiver, sequence ranges arrive in order 1001..2000, 3001..4000, 2001..3000; the sender transmitted each range once. More likely loss or reordering?

*Answer:* **Reordering** between the two vantages (assuming complete captures), since the missing range arrived late with zero sender retransmissions. Could stem from queues/multipath or NIC/capture ordering, so verify on-wire before blaming a network device.

**Exercise 5.** `[TCP Fast Retransmission]` appears after two visible Dup ACKs in the PCAP. Does this prove the sender violated the "3 Dup ACK" rule?

*Answer:* No. The capture might have dropped an ACK, or the sender uses SACK/RACK/TLP or another recovery algorithm; Wireshark's label is heuristic, not a trace of the sender's internal state machine.

**Exercise 6.** Wireshark displays `[TCP Previous segment not captured]`. How should you phrase the finding?

*Answer:* "The capture did not observe an expected sequence range." Do not write "the router dropped the packet" without proving the sender transmitted it and it failed to cross a specific hop.

**Exercise 7.** Wireshark shows numerous `[TCP ACKed unseen segment]` warnings in a server→client-only capture. Is the receiver sending bogus ACKs?

*Answer:* Not established. A one-way trace lacks the corresponding data/ACK stream; capture both directions on the flow starting from handshake, and check packet drops/SPAN.

**Exercise 8.** The receiver got the first data packet, but its ACK was dropped on the return path. The sender resent the same sequence range. Does the retransmission prove sender→receiver data loss?

*Answer:* No. Original data reached the receiver; **ACK-path loss/delay** deprived the sender of feedback. Use dual-ended and intermediate captures to differentiate.

**Exercise 9.** A TCP capture shows a 4-second `ZeroWindow` from the client, while Ethernet counters show zero drops. Where to investigate first?

*Answer:* The data receiver (client) may not be reading the socket fast enough; check app/process, receive buffers, disk/CPU, window updates, and duration. ZeroWindow is flow control, not proof of WAN loss.


**Exercise 10.** Does `[TCP Window Full]` mean the sender's `cwnd` is full and the network is congested?

*Answer:* No. This analysis typically reflects the **advertised receive window (`rwnd`)**; `cwnd` has no direct field in the TCP header. Distinguish sender-side vs. receiver-side bottlenecks.

**Exercise 11.** A PCAP on a server host shows a 64 KiB TCP payload packet when NIC MTU is 1500. Did the router definitely receive a 64 KiB IP packet?

*Answer:* No. TSO/GSO/GRO/LRO may apply before/after offload. Capture at a reliable on-wire vantage or inspect segmentation/driver settings before claiming oversized packets exceed MTU.

**Exercise 12.** A stream has 100 Retransmission labels. Can you report "the network dropped exactly 100 packets"?

*Answer:* No. One range may be retransmitted multiple times, SPAN can duplicate frames, the PCAP may miss data, and labels are heuristic. Define the exact metric, isolate the stream, and compare sender–receiver captures.

**Exercise 13.** What does SACK block `[3001,5001)` alongside cumulative ACK=2001 mean?

*Answer:* The receiver awaits byte 2001 yet has already received byte range **3001..5000** and reports it to the sender; cumulative ACK cannot advance past the gap even though the receiver buffered later data.

**Exercise 14.** The server transmits `SEQ=1001`, and the receiver reports ACK=2001; later Wireshark sees the sender retransmit range 1001..2000. Is that definitely a spurious retransmission?

*Answer:* Not guaranteed that the sender **received** the ACK before deciding to retransmit; check timestamps and the ACK return path at the sender. Only if the ACK reached the sender prior to retransmission with matching state is spurious retransmission strongly supported.

**Exercise 15.** At a SPAN mirror, one frame appears twice within 10 µs, whereas the sender endpoint transmitted it only once. SPAN Wireshark labels it Retransmission. Should you tweak TCP tuning?

*Answer:* Do not rush. Suspect mirror duplication; inspect ingress/egress SPAN configuration, packet identity, and TAP/receiver captures. A collection artifact is not a TCP sender fault.

**Exercise 16.** TLS 1.3 handshake hangs, server→client shows retransmissions, and ICMP PTB is dropped by a firewall. What could be the cause?

*Answer:* Once proven that large packets exceed path MTU, a router emits PTB for the flow, the firewall drops PTB, and the sender retransmits the same size, that points to a **PMTUD black hole** impacting TCP/TLS; do not assume a certificate fault solely from a handshake timeout.

**Exercise 17.** Client receives HTTP 503 from a reverse proxy; a separate TCP connection shows several Dup ACKs. Can HTTP 503 be blamed on those Dup ACKs?

*Answer:* No evidence supports that. Check request ID, the exact stream, timestamps, upstream logs, and application telemetry. HTTP 503 can come from backend/proxy errors even over a healthy client→proxy TCP transport.

**Exercise 18.** Within the same connection, Wireshark's RTT graph suddenly spikes. Is that enough to conclude physical WAN latency increased?

*Answer:* Not yet. Analyzer RTT is affected by delayed ACKs, capture placement, host queues, the ACK return path, reordering, and capture gaps. Corroborate with endpoint socket/RTT metrics, bidirectional packets, interface counters, and app timing.

**Exercise 19.** Client and server PCAPs both contain `tcp.stream == 4`. Are they guaranteed to be the same connection?

*Answer:* No. Stream indices are strictly local per file; match 5-tuple, NAT mappings, raw SEQ/ACK, TCP timestamps, and capture windows.

**Exercise 20.** Server egress capture contains `SEQ=2001`, client misses it, then a retransmission reaches the client. Is switch X proven to have dropped the packet?

*Answer:* Not yet. You only know the packet disappeared/was unrecorded **between those two vantages** assuming sound captures. Measure before and after switch X with matching counters/logs to prove the hop.

## 28. Sample Wireshark Analysis Report Template for a TCP Incident

### 28.1. Data Collection Sheet

| Field | Simulated Example — Replace with Actual Measurements |
|---|---|
| Ticket / error window | INC-TCP-005, 2026-12-08T09:00:00+07:00 to 09:05 |
| Business symptom | Slow HTTPS response; user observed elevated TTFB on a specific request |
| Source | Client C `192.0.2.10:53124`, VLAN20/VPN noted explicitly |
| Destination | `app.lab.test` → `198.51.100.20:443/TCP`, matching SNI |
| Client / proxy / TLS | Curl/browser version, HTTP/2, TLS 1.3; proxied/direct |
| Capture point A | Server NIC egress, 09:00–09:05, clock UTC+7 |
| Capture point B | Firewall F ingress/egress, both directions |
| Capture point C | Client NIC ingress, same 5-tuple |
| Capture quality | Captured from SYN; zero reported drops; SPAN/offload verified |
| Stream identification | TCP stream inside **each PCAP**, 5-tuple, and NAT mapping |
| Suspect packet | Server data `SEQ=2001 LEN=1000`, original transmission |
| Sender observation | Original packet present, followed by retransmission of bytes 2001..3000 |
| Receiver observation | Original absent; later data received and ACK=2001 + SACK sent |
| Firewall observation | F ingress sees original packet; egress lacks it |
| Rule / counter / log | Matched drop on flow and time, confirmed with owner |
| Recovery | Retransmission reached client; cumulative ACK advanced to 5001 |
| Application impact | Matching HTTP request ID suffered corresponding response delay |
| Ruled-out hypotheses | Pure reordering / ACK-loss / capture duplication refuted by cross-checks |
| Scoped root cause | Data packet dropped traversing F on verified flow |
| Unverified scope | Other flows / other VPNs / UDP / QUIC, overall blast radius |
| Approved change | Policy aligned to design, ID/owner, timestamp, rollback plan |
| Post-fix verification | Previously failing stream shows clean ACK progression; app latency recovered; control healthy |

**This is a template, not real evidence.** Never write "firewall drop" without paired ingress/egress captures or flow-matched logs/counters. A `TCP Retransmission` line is an **analyzer observation** and must never be copied straight into the root-cause column.

### 28.2. Writing a Properly Bounded Conclusion

> In the server capture, TCP byte range 2001..3000 was first transmitted at time T. The F ingress capture confirmed the same flow packet, whereas F egress recorded no such packet during a reliable capture window; F logs show a drop matching the exact tuple and timestamp. The client never observed the first transmission and sent ACK=2001 with trailing SACKs; the server later retransmitted the range, client ACKs advanced to 5001, and the HTTP request resumed. Taken together, multi-point evidence is **consistent with data packets being dropped at F on the measured flow**, rather than relying solely on a Wireshark label. Confirm intended policy, apply an approved change, and re-verify both the failing flow and healthy control endpoints.

**When evidence is insufficient**, state instead: "Wireshark shows duplicate ACKs and retransmissions on stream 7, yet the client PCAP started mid-session and covers only one direction. Packet loss, reordering, ACK-path issues, and capture loss cannot be distinguished yet. Collect simultaneous sender/receiver captures starting from SYN alongside counters on the suspect hop."

### 28.3. Metrics to Include With Clear Definitions

- Number of **inspected TCP streams** and streams with business impact—not just aggregate frame warnings.
- Count of **byte ranges/original packets confirmed missing at the receiver** within the inspected window, plus capture conditions.
- Count of **observed retransmissions** and corresponding ACKs/SACKs—never call this an absolute network loss rate.
- Latency/TTFB/response times of **specific requests**, TCP RTT estimates, and success/error ratios in the same window.
- Tool frame drops, SPAN utilization, NIC/network counters, and relevant firewall/router logs.
- Limitations regarding **clock synchronization, NAT, offloads, sample size, and traffic direction**.

A bare statement like "retransmissions jumped 15%" without denominator, source, and measurement interval is hard to reproduce and risks fixing the wrong component.

## 29. Pre-Conclusion and Case-Closure Checklist

- [ ] Identified symptom, user impact, request ID, FQDN/IP, port, TCP stream, and time window.
- [ ] Checked DNS/IP/routing, TLS, and HTTP to isolate which stages passed vs. truly failed.
- [ ] Documented **capture point**: sender/receiver/firewall/SPAN, direction, and network namespace.
- [ ] Checked start-from-SYN coverage where possible, tool packet drops, snaplen, offloads, and SPAN duplication.
- [ ] Recorded 5-tuples and NAT/translated tuples; avoided using `tcp.stream` across files as a global ID.
- [ ] Distinguished **relative SEQ** from **raw SEQ**, SYN/FIN sequence consumption, and `tcp.len`.
- [ ] Read ACKs in the **reverse direction of data**, calculated missing byte ranges accurately, and never confused ACK numbers with frame numbers.
- [ ] Inspected SACK/DSACK and negotiated options before interpreting Dup ACKs or spurious retransmissions.
- [ ] Evaluated Retransmission, Fast Retransmission, and Out-Of-Order along the timeline without treating labels as root causes.
- [ ] Treated RTO vs. fast recovery strictly as hypotheses; never inferred the sender's TCP algorithm solely from the Info column.
- [ ] Recognized `Previous segment not captured` and `ACKed unseen segment` can arise from missing PCAP records.
- [ ] Checked ZeroWindow, Window Full, Window Update, and receiver backpressure.
- [ ] Checked frame duplication, TSO/GSO/GRO/LRO, and checksum offload before claiming packet-size or duplicate faults.
- [ ] When suspecting data loss, compared **sender egress and receiver ingress** on the exact byte range rather than relying on one PCAP.
- [ ] When suspecting ACK loss, compared **receiver egress and sender ingress** across matching ACKs/windows/SACKs.
- [ ] Before assigning a drop hop, paired ingress/egress captures on the suspect device with matching logs/counters/timestamps.
- [ ] Accounted for ECMP/VPN/NAT/proxy paths and split TCP connections across TLS terminators.
- [ ] Never cited TCP labels on an unrelated flow to explain an HTTP 503 or TLS alert on the failing request.
- [ ] Assessed business impact and healthy controls; never reported a "network loss rate" purely from frame warnings.
- [ ] Avoided disabling firewalls, editing MSS/MTU or TCP sysctls, or reloading services before obtaining proof and approval.
- [ ] Produced a report separating **observations → inferences → missing facts → proven cause**, with owner/change/rollback.
- [ ] After approved remediation, re-verified the previously failing stream, ACK progression, TLS/HTTP health, and healthy control traffic.

### Key Takeaways

**Retransmission** means the sender transmitted a TCP data range again; **Out-Of-Order** means sequence ranges arrived outside expected order; **Duplicate ACK** means a reply whose cumulative ACK has not advanced per receiver logic. All three can appear together during real data loss, yet they can equally stem from **reordering, ACK loss, receiver flow control, or PCAP collection artifacts**. Wireshark surfaces clues worth inspecting—it **does not pinpoint root cause automatically**.

A reliable workflow follows: **isolate the exact TCP stream → inspect byte ranges/SEQ/ACK/SACK/window and timing → audit capture quality → compare data and ACK directions between sender and receiver → pinpoint the failing hop with logs/counters/multi-point captures → tie findings to real TCP/TLS/HTTP errors**. Only alter configurations once backed by evidence and approval, then verify both the recovering flow and healthy control traffic.
