# Distinguishing Retransmissions, Resets, and Timeouts Through Packet Capture and Traffic Analysis

**Retransmission, reset (connection reset), and timeout** can all appear when an application reports "connection failed," "read timed out," or "broken pipe." However, they **are not three different names for the same fault**. Retransmission is the behavior of resending data/segments when TCP has not yet acknowledged full receipt; **TCP RST** is a flag indicating that a connection or segment is not accepted under the TCP state; and a **timeout** is the result of a timer in TCP, TLS, a proxy, or the application expiring before the awaited condition completes. A single incident chain may involve all three, but causality must never be inferred merely from seeing them in the same packet capture.

In the **SECURITY_NETWORK_SECURITY** module, PCAP reading skills help investigate the effects of **firewalls/NGFWs, NAT, VPNs, IDS/IPS, container/Kubernetes networking, service mesh/mTLS, DNS, cloud load balancers, network segmentation, and connection security**. This lesson belongs to the **Packet Capture and Traffic Analysis** chapter. The goal is to trace from **packet evidence → transport state → plausible causes → additional evidence needed → safe remediation**, rather than concluding "network outage" or "firewall block" just because red lines appear in Wireshark.

All examples use documentation IP ranges **192.0.2.0/24**, **198.51.100.0/24**, **203.0.113.0/24**, **2001:db8::/32**, or private lab **10.20.0.0/16**. Several timelines use **hypothetical timestamps and sequence numbers for learning**, not excerpts from production PCAPs. Only capture, analyze, and run commands on authorized devices, applications, and connections. PCAPs can contain cookies, tokens, hostnames, internal details, or user data even when configured to capture headers only.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **TCP retransmission**, **fast retransmission**, **spurious retransmission**, **TCP reset**, and different types of **connection/request/idle/response timeouts**.
2. Explain the **TCP three-way handshake, sequence numbers, acknowledgment numbers, receive window, FIN/RST** processes and how they relate to observed failures.
3. Read signs of **SYN retries, data retransmissions, duplicate ACKs, SACK, out-of-order, zero window, RST, and FIN** in PCAPs.
4. Determine why **retransmissions can be visible without real packet loss**, or why packet loss can occur without a capture point seeing the lost packet.
5. Separate **TCP retransmission timeout (RTO)** from **application-reported timeouts**, as well as timeout sources across DNS, connect, TLS, HTTP, RPC, proxies, service meshes, and load balancers.
6. Understand the differences between **RST from client/server/proxy/firewall**, and what can and cannot be determined from source IP and TCP flags.
7. Analyze the impact of **NAT/SNAT/DNAT, VPN tunnels, cloud load balancers, Kubernetes Services, CNI, proxies, and TLS termination** on packet capture interpretation.
8. Use **Wireshark display filters, Follow TCP Stream, Expert Information, I/O Graphs, tshark, tcpdump, and ss** within proper scope.
9. Recognize limitations from **asymmetric routing, late capture start, packet capture loss, GRO/GSO/TSO/checksum offloads, NIC mirroring, and clock skew**.
10. Distinguish **TCP/HTTP2 stream errors, TLS alerts, gRPC deadlines, and QUIC/UDP loss recovery**, without mislabeling other protocols as TCP RST.
11. Build a **packet timeline and evidence table** to isolate the failure point instead of blaming the server or firewall without grounds.
12. Execute **positive/negative tests, runbooks, and PCAP protection** for troubleshooting and security investigations.

## 2. Quick Comparison Table

| Signal | Nature | Typically Seen in PCAP? | What Must Not Be Inferred Immediately |
| --- | --- | --- | --- |
| **TCP retransmission** | The same sequence byte range is resent or the analyzer believes it was resent | TCP segment with overlapping/repeated **sequence range**; Wireshark may label **[TCP Retransmission]** | Cannot yet confirm network packet loss or a sender fault |
| **Fast retransmission** | Sender retransmits early based on loss signals from ACK/SACK | Retransmitted segment after matching ACKs/SACKs; Wireshark may label **[TCP Fast Retransmission]** | Does not prove the exact sender algorithm solely from the Wireshark label |
| **Spurious retransmission** | Data already received was still resent | ACK/SACK shows bytes were already received before the duplicate, if capture is complete | Does not mean the application sent two requests |
| **TCP RST** | An endpoint/intermediary sends a TCP segment carrying the **RST** flag | **tcp.flags.reset == 1**, with source/destination, seq/ack | Uncertain who generated RST or why from a single capture point |
| **TCP FIN** | One side closes its send direction in an orderly way | **tcp.flags.fin == 1**, followed by ACK/traffic on the other direction | Not automatically a network failure |
| **Connect timeout** | Client fails to establish connection within deadline | May see repeated SYNs without SYN-ACK; or no SYN seen at capture point | Does not automatically prove firewall blocking |
| **Read/response timeout** | Application does not receive data fast enough | May see TCP connection still open, ACKs/keepalives, or no data | Does not imply TCP retransmission |
| **Idle timeout** | Inactivity exceeding proxy/NAT/app timer | After an idle interval, connection closes via RST/FIN or silently expires | Does not pinpoint which timer fired without logs |
| **TLS handshake timeout** | TLS fails to complete within deadline | May see TCP established and partial TLS handshake | Not necessarily packet loss; could be cert/mTLS/policy/CPU |
| **gRPC DEADLINE_EXCEEDED** | Logical RPC deadline expired | May still see TCP/HTTP2 frames and connection reuse | Not a TCP RST |
| **QUIC packet loss** | QUIC loss recovery over UDP | UDP/443 packets; QUIC frames visible only when decrypted/metadata decoded | Not a TCP retransmission |

**Core rule:** **A TCP reset is a packet-level event; a timeout can be an application-level decision; retransmission is a data delivery recovery mechanism.** These three events are often related but do not substitute for one another.

## 3. TCP Connections and Where the Three Phenomena Occur

In TCP, the client normally starts with **SYN**, the server replies **SYN-ACK**, and the client sends **ACK**. As data transfers, TCP tracks sequence bytes and acknowledgments. On teardown, endpoints may use **FIN** for orderly per-direction closing or **RST** to abort/reject a connection based on state.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN seq=x
    S-->>C: SYN,ACK seq=y ack=x+1
    C->>S: ACK ack=y+1
    C->>S: DATA seq=x+1 len=100
    S-->>C: ACK ack=x+101
    Note over C,S: Data may continue transferring, or loss may occur
    C->>S: FIN seq=x+101
    S-->>C: ACK ack=x+102
    S-->>C: FIN
    C->>S: ACK
```

This is a normal flow **without retransmissions or resets**. The FIN ordering can differ, and both sides can close simultaneously. A timeout event can occur at **any waiting step**, depending on socket APIs, TCP timers, and application deadlines.

### 3.1. What Packet Capture Sees

At an appropriate point, PCAP can provide:

- IP/port/protocol, TCP flags, sequence/ack, window, and timestamps.
- Segment direction, relative ordering, and retransmission candidates.
- Certain TCP options: MSS, window scale, SACK permitted, timestamps.
- DNS, TLS handshakes, and plaintext HTTP if unencrypted/at an appropriate capture point.
- ICMP errors and certain routing/network signals.

It typically **does not directly provide**:

- Exception stack traces in Java/Go/.NET.
- Timers/thresholds of HTTP clients or proxies.
- Whether a database transaction committed.
- Firewall rule IDs without firewall logs.
- End-user identity when connections pass through a gateway.
- Encrypted HTTPS payloads without authorized decryption capabilities.

## 4. Three Typical Timelines to Remember

### 4.1. Retransmission: Segment Unacknowledged Within Expected Time

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: TCP DATA seq=1001 len=500
    Note over C,S: Packet or ACK may be lost/delayed
    C->>S: Retransmitted DATA seq=1001 len=500
    S-->>C: ACK=1501
    Note over C,S: TCP can continue
```

The same byte range 1001–1500 is sent again. Examine **the initial segment, preceding/subsequent ACKs, capture completeness, and sensor placement** to determine why the second copy exists.

### 4.2. Reset: One Side Sends RST

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN
    S-->>C: SYN,ACK
    C->>S: ACK
    C->>S: Request data
    S-->>C: RST
    Note over C,S: TCP connection can no longer continue as before
```

If the RST is actually processed by the endpoint, the connection resets; the application may report **Connection reset by peer** or **ECONNRESET**, though exact messages vary by OS/API. You cannot conclude solely from a source IP matching the server that **the server application initiated the reset**: proxies, firewalls, or on-path devices can generate RSTs using addresses aligned with the sending direction.

### 4.3. Timeout: There Is No Mandatory "TIMEOUT" Packet

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN attempt 1
    Note over C,S: No SYN,ACK seen at observation point
    C->>S: SYN retransmission
    Note over C: Connect deadline expires
    Note over C,S: Application reports connect timeout, possibly with no RST
```

**A timeout is a timing condition**, not a TCP flag. Many applications handle an expired deadline by closing the socket, sometimes emitting FIN/RST or generating no new observable packet. Therefore, do not search for a **tcp.timeout** filter as if it were a TCP flag.

## 5. Choose the Capture Point Before Concluding

A connection may traverse **client → Wi-Fi → router/firewall → NAT → load balancer → server/Pod**. Captures at each point can show different packet counts and formats.

```mermaid
flowchart LR
    C["Client process\nsocket + capture C"]
    F["Firewall / NAT\ncapture F"]
    L["Load balancer / Proxy\ncapture L"]
    S["Server / Pod\ncapture S"]
    C -->|"Original tuple"| F -->|"Translated tuple"| L -->|"New or forwarded connection"| S
```

### 5.1. Inference Capability Table

| Observation | What Can Be Stated | What Cannot Yet Be Stated |
| --- | --- | --- |
| Client sees outgoing SYN | Client stack emitted SYN at that hook | Packet reached the server |
| Firewall ingress sees SYN | SYN reached the observation point | Server received it |
| Server sees SYN | SYN reached server capture point | Application listener accepted the connection |
| Server sees outgoing SYN-ACK | Server stack responded | Client received SYN-ACK |
| Client sees no response | No response in client capture | Server definitely did not send one |
| One capture has RST with source=server | RST packet seen matching tuple | Server app definitely generated RST |
| Both sides see matching RST | Can narrow down origin/path segment | Must check proxy/NAT/timestamps/capture loss |

### 5.2. Capture Point and Offloading

Client/host captures can sit **before or after TSO/GSO/GRO/LRO, checksum offload, and segmentation**. Captures on a TAP/SPAN between devices are closer to "wire" traffic, but can still miss packets due to mirror overload. Saying "PCAP is absolute truth" is wrong without knowing the **capture hook and collection fidelity**.

### 5.3. Two-Sided Capture Is a Strong Check

When authorized and safe, capturing simultaneously at **client and server** distinguishes:

- Client sees send, server does not → packet may be lost/blocked on path or server capture dropped it.
- Server sees packet and response, client does not → check return path/asymmetric routing.
- Client/server see identical segments yet app times out → inspect receive-window, TLS/application/proxy deadlines.
- Same RST appears at multiple points → narrow down origin segment, still verify true source.

Do not run broad production captures by default; pick a bounded **5-tuple/filter/short duration**.

## 6. Reading Sequence Numbers, ACKs, and TCP Payload Length

In TCP, a **sequence number is the byte sequence number** in a unidirectional data stream. Each sender has its own sequence space; a standard ACK indicates the **next expected byte** under cumulative ACK rules.

Assuming relative sequence numbers are enabled in Wireshark:

```text
Client -> Server: seq=1   len=500   bytes 1..500
Server -> Client: ack=501           expects byte 501 next
Client -> Server: seq=501 len=300   bytes 501..800
Server -> Client: ack=801
```

**Do not mistake seq=501 for the 501st packet.** TCP numbers **bytes**, not packets. Different capture points may display different absolute or relative sequence numbers.

### 6.1. Quick Field Reference

| Field | How to Read It | Pitfall |
| --- | --- | --- |
| **tcp.seq** | Sequence number (usually relative by default in Wireshark) | Not necessarily the 32-bit wire value if relative is enabled |
| **tcp.ack** | Next expected sequence byte for the reverse direction | Does not confirm the application processed the data |
| **tcp.len** | TCP payload length inside the segment | Does not equal Ethernet frame length |
| **tcp.window_size_value** | Raw window field in the TCP header | May need window scale to know true advertised receive window |
| **tcp.analysis.ack_rtt** | Dissector RTT estimate under specific conditions | Does not represent full end-to-end application latency |
| **tcp.options.sack** | SACK blocks in TCP options | Absence of option does not prove SACK was never negotiated |
| **tcp.flags.reset** | TCP RST flag | Does not indicate why the reset occurred |
| **tcp.flags.fin** | TCP FIN flag | Orderly close of send direction, not necessarily an error |

### 6.2. SYN and FIN Also Consume Sequence Space

In TCP, **SYN** and **FIN** each consume one sequence number per TCP rules. For example, SYN `seq=1000` is acknowledged with `ack=1001`, even though it carries zero standard application payload bytes.

### 6.3. Sequence Wraparound

TCP sequence numbers are 32-bit and wrap around; analyzers track context to interpret them. In mid-stream captures, relative seq and stream reconstruction can be skewed. Never compare absolute seq numbers across two distinct connections and conclude retransmission.

## 7. What Is a Retransmission Really?

**Retransmission** occurs when the sender resends bytes not yet sufficiently acknowledged under TCP loss recovery logic. This turns packet loss/reordering into a more reliable byte stream, but **does not guarantee the application will succeed before its deadline**.

### 7.1. Same Byte Range Example

```text
t=0.000 Client -> Server  Seq=1001 Len=1200
t=0.220 Client -> Server  Seq=1001 Len=1200  [candidate retransmission]
t=0.235 Server -> Client  Ack=2201
```

To verify whether this is a real sender retransmit or just a duplicated capture, check:

- Same **connection/sequence space** and byte range.
- Was the first segment observed?
- Did an ACK from the destination appear before the repeat?
- Are there **duplicate frames** from SPAN/multiple interfaces?
- Is payload/length identical or only overlapping? TCP can retransmit **a partial byte range** with different segmentation.
- Are RTT and capture timestamps reliable?

### 7.2. Retransmission Does Not Equal an Application Retry

A Java HTTP client may issue **one HTTP POST** on a TCP socket; the TCP stack retransmits a segment containing POST bytes. That retransmission **does not create a second HTTP transaction** on the server if TCP stream semantics work properly. Conversely, an **application retry** may resend POST over a **new connection** with new sequence numbers, risking duplicate side effects.

To tell them apart, track **logical request IDs, HTTP/proxy logs, TCP stream identifiers, and app retry policies**. Never equate **TCP retransmission** with **HTTP/gRPC retry**.

### 7.3. Retransmissions Do Not Mean Data Is Corrupted

Healthy TCP networks can still experience rare retransmissions from transient congestion, wireless interference, or reordering. Evaluate **rate over a window, latency SLOs, RTT, packet drops, and recovery behavior** rather than reacting to a single warning label.

## 8. Why Does TCP Retransmit?

A retransmission has many possible causes:

| Possibility | Scenario | Additional Evidence |
| --- | --- | --- |
| **Data packet loss** | Segment did not reach receiver | Sender saw send, receiver did not; interface/drop counters |
| **ACK loss** | Receiver got data but ACK was lost | Receiver capture shows segment; ACK never reached sender |
| **Packet reordering** | Segment arrives after later segments on same connection | Out-of-order, SACK, multi-path/ECMP patterns |
| **ACK delay** | ACK arrives late relative to recovery timer | RTT variation, delayed ACK behavior, capture timing |
| **Congestion / buffer drops** | Queue full at link/router/tunnel | Interface drops, ECN, RTT, utilization |
| **Wi-Fi/mobile loss** | Radio interference/roaming | Link-layer retries, radio telemetry |
| **Asymmetric path** | Issue in one direction | Bidirectional captures, routing/NAT/firewall |
| **MTU/PMTUD issue** | Certain segment sizes fail to arrive | Small works/large fails, ICMP PTB handling |
| **Middlebox behavior** | Firewall/IPS/proxy resets/drops traffic | Device logs and captures around middlebox |
| **Host scheduling delay** | Receiver/sender CPU overloaded | Socket counters, host CPU/softirq, app threads |
| **Spurious retransmission** | Timeout/ACK ambiguity, segment already received | DSACK/Eifel/RACK signals when available |
| **Capture artifact** | Packet duplication, missing capture, offload | Capture drop counters, alternate observation points |

### 8.1. Retransmission Is a Symptom, Not a Fault Location

When a sender sees bytes needing retransmission, it could be due to the **forward data path** or the **reverse ACK path**. Never conclude "client→server packet loss" without checking the receiver side and reverse path.

### 8.2. Congestion Is Not Always on the Internet

Packet loss sources include **veth/CNI queues, host NICs, ToR switches, cloud gateways, VPN encapsulation, Wi-Fi, NAT state, or server receive paths**. Interface statistics at multiple points help isolate it, though cloud-managed networks may not expose all counters.

## 9. RTO: TCP Retransmission Timeout

**TCP retransmission timeout (RTO)** is the timer used by a TCP sender when suitable acknowledgments for sent bytes have not arrived. Classic principles are described in **RFC 6298**, while modern TCP stacks may also employ SACK/RACK/TLP and implementation-specific tuning.

### 9.1. Estimator Model

A classic model uses **Smoothed RTT (SRTT)**, **RTT variation (RTTVAR)**, and a safety margin:

```text
RTO = SRTT + max(G, K * RTTVAR)

where:
  SRTT  = smoothed round-trip time
  RTTVAR= round-trip time variation estimate
  G     = clock granularity
  K     = constant used by the algorithm (traditionally 4)
```

This lesson does not use this formula to deduce exact live RTO from a single PCAP. Initial values, floor/cap, backoff, and whether the sender uses RACK/TLP or loss probes depend on **OS/kernel/version/config/state**. TCP can back off RTO after consecutive expirations.

### 9.2. Do Not Equate the Gap Between Two Packets with RTO

Intervals seen in a PCAP can be affected by:

- Sender starting the timer before/after the observed segment.
- Capture missing segments or timestamp skew.
- Delayed ACK and retransmission strategy.
- Fast path congestion/loss detection firing before the timer.
- TCP stack scheduling/kernel timer granularity.
- Proxy retransmits belonging to a separate TCP connection.
- A packet mirrored twice creating an artificial gap.

Only with **sender socket TCP metrics/stack traces** and a complete capture can RTO be deduced with high confidence.

### 9.3. Exponential Backoff Without ACKs

When ACKs remain missing, the sender generally increases wait intervals via backoff within implementation bounds. This can cause the application to hit a **read/connect timeout earlier while TCP is still trying to recover**. The application timeout is not a separate faulty packet.

## 10. Fast Retransmit and Duplicate ACKs

In traditional TCP loss recovery, a sender can infer a lost segment when the receiver reports receiving data past a gap. **Duplicate acknowledgments** and **SACK** tell the sender certain bytes are missing.

### 10.1. A Sequence Diagram with a Gap

```mermaid
sequenceDiagram
    participant C as Sender
    participant S as Receiver
    C->>S: Data seq=1001 len=500
    C--xS: Data seq=1501 len=500 (lost)
    C->>S: Data seq=2001 len=500
    S-->>C: ACK 1501 + SACK 2001..2500
    C->>S: Retransmit seq=1501 len=500
    S-->>C: ACK 2501
```

The diagram illustrates **cumulative ACK and SACK**. There is no guarantee a sender always retransmits immediately upon a single SACK; actual recovery logic and duplicate ACK thresholds depend on implementation/cwnd/timing.

### 10.2. Duplicate ACKs Do Not Prove Packet Loss

Duplicate ACKs can arise from:

- **Out-of-order** packet arrival.
- Duplicated segments.
- ACK generation behavior.
- Network reordering/duplication.
- Incorrect/incomplete capture.
- **Zero window/window probes** or other TCP states requiring context.

A **[TCP Dup ACK]** line in Wireshark is an **analyzer heuristic**, not confirmation the sender triggered fast retransmit.

### 10.3. Fast Retransmission vs. RTO Retransmission

- **Fast loss recovery:** sender relies on ACK/SACK/gap signals to retransmit before the state retransmission timer expires.
- **RTO-based recovery:** lacking sufficient ACK/loss signals, the timer expires.
- **RACK/TLP/modern recovery:** logic also considers packet transmission order/timing and tail loss probes; never oversimplify everything into "3 dup ACKs always means fast retransmit."

## 11. SACK, DSACK, and Out-of-Order

**Selective Acknowledgment (SACK)** allows the receiver to report byte blocks received beyond a gap relative to the cumulative ACK, helping the sender avoid resending already-delivered data.

### 11.1. SACK Example

```text
Receiver has:
  bytes 1001..1500        -> cumulative ACK=1501
  bytes 2001..2500        -> SACK block [2001,2501)
  missing bytes 1501..2000

Sender may retransmit:
  seq=1501 len=500
```

SACK blocks describe received ranges; they **do not by themselves state whether the gap was packet loss or reordering**.

### 11.2. DSACK: Indication of Duplicate Data

**Duplicate SACK (DSACK)** can inform the sender that the receiver already saw duplicate bytes, helping detect some **spurious retransmissions**. However, not every capture retains full TCP options or ACK history for interpretation. A DSACK event does not automatically prove fault by a specific network operator.

### 11.3. Out-of-Order Is Not Retransmission

A segment arriving after a segment with a higher sequence number may be labeled **Out-Of-Order** by Wireshark. This can stem from **ECMP, wireless links, queueing, or capture paths**; the sender did not necessarily retransmit that segment. Compare **sequence ranges, arrival order at receiver, timestamps, and ACKs**.

### 11.4. Segments with Different Lengths Can Still Overlap Byte Ranges

A sender can re-segment data into different sizes. If a second packet overlaps part of a prior byte range, analyzers may tag retransmissions/overlaps differently. **Do not compare packet sizes or TCP checksums alone** to identify retransmits.

## 12. Spurious Retransmissions and Capture Artifacts

A **spurious retransmission** occurs when a sender resends bytes that the receiver had actually already received. Causes include delayed/lost ACKs, sequence ambiguity, or suboptimal timer/recovery decisions.

### 12.1. What Constitutes Strong Evidence?

- Receiver-side capture confirms the original segment arrived.
- Receiver sent ACK/SACK before the sender retransmitted, accounting for clock uncertainty.
- TCP DSACK/Eifel or kernel metrics indicate spurious recovery.
- No capture loss distorting sequence/timing.
- Sender-side evidence distinguishing lost ACKs from premature timer decisions.

A Wireshark **[TCP Spurious Retransmission]** label is helpful, yet should not be treated as a final verdict—especially with late captures, missing handshakes, missing ACKs, or NAT/proxies splitting TCP streams.

### 12.2. What Is a Duplicate Packet at SPAN?

A SPAN/mirror can feed the same packet from **ingress and egress directions** into a sensor, causing the collector to store two copies close in time. With identical sequence/ack and IP ID, Wireshark may occasionally flag them as duplicate/retransmission packets.

Check:

- Interface ID/direction in pcapng.
- Ethernet MACs and VLAN tags.
- Extremely tight capture timestamps.
- Whether duplicate counts align with mirror topology.
- Whether the duplicate actually appeared on the destination wire.

**Never inflate retransmission counters from duplicate lines in a PCAP** when multiple observation points are combined.

## 13. Evaluating Retransmission Rates in Proper Context

A few retransmission labels are insufficient to declare a link faulty. Define the **denominator** and align sources:

| Metric | Possible Meaning | Caveats |
| --- | --- | --- |
| **Retransmitted segments / all TCP segments** | Share of segments flagged by analyzer as retransmissions | Can be skewed by capture loss/offloads |
| **Retransmitted bytes / original delivered bytes** | Relative retransmission overhead | Must eliminate double-counting and know scope |
| **TCP stack retransmission counters** | Sender/host telemetry for retransmits | May aggregate across many connections |
| **Loss recovery episodes** | How often TCP entered recovery | Does not equal count of retransmitted packets |
| **RTT p95/p99 and variation** | Latency impacting timers/proxies | Separate network RTT from app latency |
| **Connection timeout/error rate** | User-facing impact | Requires app/proxy logs |
| **Interface discards/errors** | Supporting evidence of network bottleneck | May not be per-flow |

### 13.1. Before/After Change Comparisons

When evaluating a firewall rule, VPN gateway, or MTU adjustment:

- Use the same **capture point and filter**.
- Ensure comparable workload/traffic volume.
- Document sampling/loss and packet offload configuration.
- Track **SLO impact**, not just Wireshark label counts.
- Never alter production policies solely because one pcap showed a few retransmissions.

## 14. What Is TCP Reset (RST)?

**RST** is a TCP header flag used to reset or reject a connection/segment under conditions defined by the TCP state machine. Common cases include **SYN to an unlistening port** triggering a TCP RST from the target host (if not dropped by a firewall), or an endpoint **aborting** an active connection.

### 14.1. Identification

```text
Client -> Server: SYN  Seq=1000
Server -> Client: RST,ACK  Ack=1001
```

This trace can correspond to **Connection refused** on a connect call, yet you still must inspect **actual source host, firewall reject policy, protocol, and NAT path**.

### 14.2. RST on an Active Connection

```text
Client -> Server: TCP data
Server -> Client: ACK
Server -> Client: RST
Application on client: "connection reset by peer"
```

Not every RST comes from a server application error: causes include **abortive socket close (SO_LINGER), process crash/termination, proxy health/reuse, idle stale connection, firewall reset policy, or middlebox intervention**.

### 14.3. Resets Can Be Legitimate

An RST can be a valid response rejecting a SYN to an unserved port, or an application intentionally tearing down an unneeded connection. **A rising RST rate** may signal an issue, whereas individual RSTs are not inherently malicious.

## 15. FIN vs. RST: Graceful Close and Abort

| Attribute | FIN | RST |
| --- | --- | --- |
| Meaning | Sender has no more data to send under orderly close | Resets/rejects connection per TCP state |
| Common scenarios | HTTP keep-alive scheduled expiry, normal app close | No listener, abortive close, stale pooled socket, middlebox reset |
| Can data still be received? | TCP half-close may keep receiving in reverse direction | Reset terminates connection state immediately |
| What does the app see? | EOF/connection close depending on protocol | ECONNRESET/connection refused depending on phase |
| Proves an error? | No | Not always |
| What to analyze | FIN/ACK sequence, remaining data, HTTP status | Source, seq, timing, prior segments, proxy/firewall logs |

### 15.1. Half-Close

TCP lets one endpoint **send FIN** while continuing to receive data from the peer as appropriate. Do not treat the first FIN packet as proof all operations on the connection are complete.

### 15.2. FIN After Timeout

A client reaching an **application deadline** may **close the socket with FIN or RST**, depending on socket state, unread data, OS, and close method. When seeing FIN after silence, check app logs to confirm which timer expired.

### 15.3. RST After FIN/ACK

An RST can appear when packets arrive at an **already closed socket**, during race conditions, or on connection pool reuse. Inspect the sequence timeline and direction rather than assuming the server app intentionally rejected sensitive data.

## 16. Who Sent the RST: Host, Proxy, or Firewall?

A packet carrying the server's source IP is insufficient to identify the **RST generator**. RSTs can originate from:

- **Server TCP stack**: no listener, socket reset.
- **Server application**: via socket close/abort/certain errors.
- **Client**: client abort or invalid-state close.
- **Reverse proxy/load balancer**: upstream leg closed/timed out.
- **Firewall/IPS** configured with **reject-with-tcp-reset**.
- **NAT** when state expired or middlebox reset behavior.
- **Host endpoint protection** or TCP proxy in a service mesh.
- **Spoofed/injected RST** on an unprotected path, depending on attacker position and TCP protections.

### 16.1. Ask the Right Questions

1. Was the RST seen in **client, firewall ingress/egress, or server captures**?
2. Before the RST, was there SYN, data, or an **idle interval**?
3. Does the RST carry seq/ack matching the connection state?
4. Is there source/destination **NAT translation**?
5. Do server/proxy/NGFW logs record a **close/reset reason**?
6. Was the TCP connection to the app terminated by an **L7 proxy** into two separate connections?
7. Do TTL/hop limit, TCP options, or interface metadata differ from typical server packets? Treat these only as **hints**, not definitive identity.
8. When capturing at the server, does the RST appear on the **server's outbound side** or only at the client beyond a middlebox?

### 16.2. A Spoofed/Middlebox RST Cannot Be Attributed from TTL Alone

TTL, IP ID, TCP timestamps, or MACs can hint at path differences against a baseline, but **routing asymmetry, proxying, virtual NICs, and offloads** can all alter them. Attributing an RST origin requires **multi-point captures and device logs**, avoiding blaming a firewall/IPS or partner from a single field.

## 17. TCP Reset on Closed Port, Firewall Reject, and Firewall Drop

Three scenarios commonly confused:

```mermaid
flowchart TD
    A["Client sends SYN"]
    B{"What reaches client?"}
    C["RST/ACK"]
    D["ICMP error / reject"]
    E["No visible response"]
    F["Connection refused possible"]
    G["Immediate network error possible"]
    H["SYN retries, then connect timeout possible"]
    A --> B
    B --> C --> F
    B --> D --> G
    B --> E --> H
```

### 17.1. No Listener

A target host receiving SYN on a TCP port with no listener may reply **RST/ACK**. This is valid TCP behavior, not a broken network path.

### 17.2. Firewall Reject-with-Reset

A firewall can actively reply RST to fail connections fast. A client capture looks identical to no-listener without further evidence. You need **policy logs, server-side tests, and captures across the firewall**.

### 17.3. Firewall Drop

If a firewall **silently drops** SYN or its reply, the client may emit **SYN retransmissions** and report connect timeout. Yet this looks identical to **lost routing, server down, asymmetric return path, or incomplete capture**. Never assert a firewall drop without a verdict or traversal proof.

### 17.4. ICMP Differs from TCP RST

A router/firewall may send **ICMP Destination Unreachable / Administratively Prohibited** or another network error depending on IP family and policy. ICMP is not TCP RST; applications may translate these transport errors into different "network unreachable" or timeout messages.

## 18. Timeouts Span Multiple Layers, Not One TCP Flag

An HTTPS request can pass through many timers:

```mermaid
flowchart TD
    A["DNS query"]
    B["TCP connect"]
    C["TLS handshake"]
    D["HTTP request write"]
    E["Wait response headers"]
    F["Read response body"]
    G["Idle keep-alive / pooled socket"]
    H["Total request deadline"]
    A --> B --> C --> D --> E --> F --> G
    H -. "covers selected phases by client implementation" .-> A
    H -. "deadline can expire at any phase" .-> F
```

### 18.1. Timeout Classification Table

| Timeout | Where Is the Timer? | What PCAP May Show | Key Nuance |
| --- | --- | --- | --- |
| **DNS resolution** | OS stub, resolver, library | Repeated/unanswered DNS queries or no query seen | Caching/DoH can shift paths |
| **TCP connect** | Kernel TCP + client connect deadline | SYN/SYN retransmissions; no SYN-ACK observed | Firewall, routing, server listener, reverse path |
| **TLS handshake** | TLS library/proxy/app | TCP established, incomplete handshake | Certificate, mTLS, fragmentation, app scheduling |
| **Write/send** | Socket/API/proxy | TCP window/ACK behavior, possible stalls | Local buffer/write timeout is not always packet loss |
| **Time to first byte** | HTTP/RPC client | Request sent, awaiting response | Backend work/queueing; TCP remains healthy |
| **Read idle** | Client/proxy/app | Long gap without payload, possibly ACKs | Reflects only one layer's timer |
| **Overall request deadline** | Application/gateway | Any TCP state possible | No TCP TIMEOUT packet exists |
| **Load balancer idle** | LB/proxy | Idle interval then FIN/RST or silent expiry | Vendor-specific behavior |
| **NAT idle/state timeout** | NAT/conntrack | Stale session blackhole or reset | Keepalive/reconnect tuning |
| **TCP retransmission RTO** | Kernel sender | Segment retransmitted per timer/recovery | Distinct from HTTP request deadline |
| **TCP keepalive failure** | Kernel socket | Keepalive probes and missing responses | Defaults/timers vary by OS |
| **gRPC deadline** | RPC client/server | HTTP/2/gRPC stream events if visible | Not a TCP RST |
| **Database query timeout** | Driver/server/app | TCP established without timely reply | SQL lock/CPU/app logic |

### 18.2. Client Timeout Does Not Prove the Server Never Processed It

Especially for **POST/charge, database commit, or update APIs**, the server may have completed the transaction before the response reached the client. A client timing out and retrying at the application layer can cause duplicate side effects without **idempotency**. TCP retransmitting a segment **differs** from an application retry resending a transaction.

## 19. Connect Timeout: Reading the SYN Sequence Carefully

Illustrative timeline:

```text
0.000  Client -> Server  SYN seq=1000
1.000  Client -> Server  SYN seq=1000   [retry]
3.000  Client -> Server  SYN seq=1000   [retry]
5.000  Application logs: connect timeout
```

**Timings in this example are not universal OS TCP defaults.** A client library with a 5-second timeout may fail before the kernel exhausts its SYN retries. Conversely, OS retry behavior depends on socket lifetime.

### 19.1. What to Check

- Did DNS hostname → A/AAAA resolve properly?
- Did SYN leave the client interface and reach the **firewall/server capture**?
- Was SYN-ACK emitted and did it return to the client?
- Are port listener/bind address and service target healthy?
- Do Security Groups/NACLs/Kubernetes NetworkPolicy allow the return path?
- Which address did IPv4/IPv6/Happy Eyeballs try?
- What is the client/proxy timeout, and were multiple concurrent attempts made?

### 19.2. Many Reasons Why SYN Is Missing in PCAP

Wrong capture interface, IP-specific filter while client used IPv6, app never connected due to DNS failure, HTTP proxy used, connection pooling reused a socket, or capture started too late. **Absence of SYN** does not automatically prove TCP connect was never attempted.

## 20. Read Timeout: TCP Connects Fine, but Application Waits Too Long

A response timeout can occur when:

1. TCP handshake completes.
2. Client sends HTTP request; TCP ACK arrives.
3. Backend stalls on DB lock/queue/CPU or upstream call.
4. Client waits past its deadline and closes the socket.
5. Server sends response after deadline and may hit **broken pipe/RST**.

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant S as Server
    C->>S: SYN / SYN-ACK / ACK
    C->>S: HTTP request payload
    S-->>C: TCP ACK
    Note over S: DB lock / CPU / queue delay
    Note over C: Response deadline expires
    C->>S: Close / FIN or RST (implementation-dependent)
    S-->>C: Late HTTP response attempt
    Note over C,S: Reset may appear, yet root cause is slow application
```

### 20.1. TCP ACK Does Not Mean the Request Was Processed

ACK confirms the receiver's TCP stack placed bytes into its receive buffer per protocol; **it does not prove an application worker read, authenticated, or committed the transaction**.

### 20.2. Application "Socket Timeout" Requires a Stack Trace

Libraries name exceptions **ReadTimeoutException, SocketTimeoutException, DeadlineExceeded** depending on API. Knowing which timer expired requires **client configs/logs, proxy access logs, server request timelines, and DB/backend metrics**. PCAP alone does not name the timer.

## 21. TLS Handshake Timeout and Certificate Failures

The TLS handshake runs **after TCP is established** for TLS over TCP. If TLS fails to complete, the app may report a handshake timeout or TLS alert.

### 21.1. Cases

| Observation | Possibility | Required Evidence |
| --- | --- | --- |
| TCP established, ClientHello sent, no response | TLS listener/proxy silent; packet loss; app queue/CPU | Multi-point captures, server TLS logs |
| ServerHello/Certificate arrives, then alert | Trust/certificate/protocol negotiation | TLS alerts and application logs |
| TLS alert to client | TLS layer actively signaling error | Alert type (if visible), peer/cert policy |
| RST immediately after ClientHello | Server/proxy/IPS abort or policy | Proxy/WAF logs, RST source tracing |
| TLS handshake succeeds, response timeout | Backend/application latency | HTTP/app traces, DB metrics |

### 21.2. mTLS

**Mutual TLS** may require a client certificate. If credentials are invalid, a peer may **send a TLS alert and close**; some appliances reset. Never fix this by disabling certificate verification or switching to plaintext. Check **issuer, SAN, trust bundle, EKU, certificate TTL, SNI, and expected workload identity**.

### 21.3. Do Not Equate RST with TLS Alert

A **TLS alert** is a TLS protocol message; a **TCP RST** is a transport flag. They can appear close together yet belong to separate layers. In TLS 1.3, some handshake messages are encrypted; never assume Wireshark can decode full contents without valid keys and authorization.

## 22. Idle Timeout, Connection Pools, and Stale Connections

An HTTP keep-alive connection can sit idle for a while. The client thinks the socket is usable, while a load balancer, NAT, firewall, or server has already closed or evicted its state.

### 22.1. Classic Timeline

```text
12:00:00 TCP connection established; request succeeds
12:00:05 Connection becomes idle
12:02:05 Proxy/NAT idle state expires (hypothetical)
12:03:00 Client reuses cached connection
12:03:00 Connection may fail with RST, write error, or timeout
```

Exact behavior depends on **proxy, NAT, OS, and connection pooling**:

- Proxy/server may send **FIN** on graceful close.
- It may send **RST** when reuse/abort is encountered.
- Firewalls/NATs may silently drop state, causing packets to vanish and time out.
- HTTP clients may detect stale sockets and open a new connection.
- L7 proxies may retry suitable requests, creating risk for non-idempotent operations.

### 22.2. Fix at the Right Layer

- Align **client pool max idle age**, connection keepalive, and proxy idle timeouts with SLOs.
- Log connection lifecycle metrics and close reasons.
- Separate **network keepalive** from **application health checks**.
- Never enable unconditional retries on non-idempotent POSTs.
- Never disable firewall state timeouts system-wide to mask a broken client pool.

### 22.3. TCP Keepalive Differs from HTTP Keep-Alive

**TCP keepalive** is a kernel probe for idle sockets per configuration. **HTTP keep-alive** reuses a TCP connection across multiple HTTP requests. They can coexist, yet **they are neither the same timer nor the same protocol**.

## 23. Zero Window, Receive Window, and Flow-Control Stalls

A receiver can advertise a **receive window of 0** when buffer space is full, preventing the sender from transmitting more payload under flow control. This is not necessarily packet loss.

### 23.1. Wireshark Indicators

- **TCP Window Full** when unacknowledged in-flight data reaches the peer's advertised window.
- **TCP ZeroWindow** when the receiver advertises `window=0`.
- **TCP ZeroWindowProbe** from the sender probing when transmission can resume.
- **TCP Window Update** when the receiver reopens the window.

These labels rely on complete captures and window scaling state. Never conclude "server CPU 100%" just from ZeroWindow; causes include **slow socket reads by the app, receiver buffer pressure, scheduling, or stalls at another layer**.

### 23.2. Distinguish from Congestion Window

- **Receive window (rwnd):** capacity advertised by the receiver.
- **Congestion window (cwnd):** sender-side limit on in-flight data based on network conditions.

`rwnd=0` points to **receiver-side flow control**, distinct from packet loss/congestion. Measuring actual cwnd/RTT/retransmit timeouts requires **sender TCP_INFO, `ss -ti`, kernel metrics, or traces**.

### 23.3. Zero Window Can Trigger Application Timeouts

An application may hit a write/read deadline while TCP remains connected and window probes continue. Such timeouts need not produce RSTs or data retransmissions. Examine **window timelines and app consumption rates**.

## 24. MTU, MSS, Fragmentation, and "Black-Hole" Networks

**Maximum Transmission Unit (MTU)** is the maximum transmission size at a link/interface layer; **TCP Maximum Segment Size (MSS)** is the maximum TCP payload per segment advertised to the peer during setup. If the path includes **VPN, GRE/VXLAN/overlay, IPsec, or cloud encapsulation**, effective MTU can be smaller than host interface MTU.

### 24.1. Typical Symptoms

- TCP three-way handshake succeeds.
- Very small requests/responses work.
- Above a certain payload size, repeated retransmissions or request timeouts occur.
- Firewall/drop logs show no rule violation.
- ICMP **Fragmentation Needed** (IPv4) or **Packet Too Big** (IPv6) may be missing if PMTUD is blocked.

### 24.2. Why an "MTU Black Hole" Looks Like an App Bug

If the sender never receives the signal to shrink packet size and segments exceed path MTU, packets drop along the path. The sender keeps retrying loss recovery while the application sees only **read timeouts** or missing responses after the TLS handshake. Never conclude "database is slow" when the path simply passes small packets and drops large ones.

### 24.3. Safe Verification

- Compare segment sizes/MTU/MSS across client, VPN gateway, server, and CNI.
- Look for **ICMP PTB/Fragmentation Needed** in both directions.
- Check outer tunnel overhead and PMTUD behavior.
- Where authorized, run **path MTU diagnostics** or bounded payload tests against a lab endpoint.
- Avoid blocking ICMP PTB indiscriminately in firewalls; doing so breaks PMTUD.
- Never alter production MTUs without evidence and a rollback plan.

### 24.4. Why Inspect TLS Too?

TLS records can span multiple TCP segments; **the TLS handshake may appear normal** until larger payloads are transmitted. One TLS record does not equal one IP packet.

## 25. Asymmetric Routing and Return Paths

**Asymmetric routing** happens when client→server and server→client paths differ. It can be an intentional design in multi-homed networks, ECMP, VPNs, or transit routing, yet it makes single-point captures appear to miss ACKs/responses.

### 25.1. Signs

- Sensor at firewall A sees SYN without SYN-ACK.
- Server capture sees SYN and emits SYN-ACK.
- Client capture receives SYN-ACK via firewall B.
- Stateful firewalls at A/B may drop traffic if only one side holds state.
- Wireshark flags **TCP Previous Segment Not Captured** even though packets merely took another route.

### 25.2. Verification Method

1. Identify **true source/destination** pre/post-NAT.
2. Capture routes/next hops/ECMP paths at the time of failure.
3. Place captures at **both ends and key intermediate points**.
4. Check **firewall state tracking** and return-path policies.
5. Compare **timestamps, seq/ack ranges, TCP options, and source/destination tuples**.
6. Never treat a one-way capture as the full conversation.

### 25.3. Packet Reordering from Multipath

If packets in one TCP connection traverse paths with different latencies, the receiver sees **out-of-order** arrivals and sends ACKs/SACKs hinting at gaps. Senders may trigger recovery even when packets merely arrived late. Distinguish **reordering** from **real drops** via receiver-side captures and sequence timelines.

## 26. NAT, SNAT/DNAT, and State Timeouts

NAT can rewrite IPs and ports of a flow at a gateway/host, changing the 5-tuple observed in PCAPs.

```text
Before SNAT:
  10.20.4.15:53144 -> 198.51.100.20:443

After SNAT:
  203.0.113.10:62001 -> 198.51.100.20:443

Return before reverse translation:
  198.51.100.20:443 -> 203.0.113.10:62001

Return toward client:
  198.51.100.20:443 -> 10.20.4.15:53144
```

### 26.1. NAT State Timeout vs. TCP Socket Timeout

A NAT gateway may evict a flow mapping after an idle period. Client and server may both consider the TCP connection alive, yet arriving packets lack a mapping and get **dropped** (causing retransmissions/timeouts) or **rejected/reset** depending on implementation.

Inspect:

- NAT/conntrack **idle timeout** and L4 protocol.
- TCP keepalive/client pool age.
- Original/translated tuples and port reuse.
- Drop counters and gateway flow logs.
- Do new connections succeed while old sockets fail?
- Are many clients exhausting a shared source NAT port pool?

### 26.2. Port Reuse Can Conflate Two Connections

A gateway can reuse an ephemeral port after cleaning old state, so **time windows** and tuple mappings determine which connection is involved. Never stitch two PCAPs from different times solely by public source IP/port.

### 26.3. Kubernetes Service DNAT

An app calls **inventory Service ClusterIP:80**, while packets actually land on Pod backend:8080. Differing destination IPs/ports across pre-DNAT and post-DNAT PCAPs are normal. Pinpointing an RST source requires knowing **Service VIP, selected endpoint, CNI hooks, and mesh sidecars**.

## 27. Reverse Proxies, Load Balancers, and Service Meshes

In cloud or Kubernetes architectures, **one HTTP request can traverse multiple TCP connections**:

```mermaid
flowchart LR
    C["Client TCP connection A"]
    I["Ingress / L7 proxy"]
    M["Mesh proxy TCP connection B"]
    A["Application TCP connection C or local hop"]
    C --> I --> M --> A
```

### 27.1. Why Concluding "Server Reset" May Be Wrong

- Client sees RST from the **ingress IP**, not the app.
- Ingress may close due to **idle timeout, upstream timeout, overload, or client cancellation**.
- A service mesh proxy can reset an HTTP/2 stream without resetting the TCP connection.
- The backend server might return 200 to a retry after the proxy's client deadline expired.
- LB health check failures can cut connections during draining/rebalancing.
- An RST on client→proxy differs from an RST on proxy→server.

### 27.2. Sources to Correlate

| Hop | Evidence |
| --- | --- |
| Client → ingress | Client PCAP, edge TCP flags, LB access log |
| Ingress → service | Upstream attempts, destination endpoint, proxy close reason |
| Service mesh sidecar/waypoint | mTLS identity, L4/TLS/HTTP routes, reset/timeout metrics |
| App socket | TCPINFO/ss, server app log, graceful shutdown |
| App → DB/dependency | Separate flow/trace, deadline, resource metrics |

### 27.3. "Upstream Reset Before Response Started"

Some gateways/proxies log **upstream reset**. This means the **proxy lost or received a reset on the upstream connection/stream** per proxy state; it does not prove the database or application sent a TCP RST. Inspect **upstream transport subtype, response flags, logs, and proxy/server PCAPs**.

### 27.4. Canaries, Retries, and Request Amplification

An ingress may retry a failed request on another upstream connection. PCAPs may show **multiple TCP connections or HTTP requests**, not TCP retransmissions on one 5-tuple. For **non-idempotent POSTs**, app/proxy retries need explicit business contracts to prevent duplicate transactions.

## 28. Designing Packet Captures: From Hypothesis to Filter

Before opening Wireshark/tcpdump, answer:

1. Which application failed, **source/destination/hostname**, and exact timestamp?
2. Is the error **connect timeout, read timeout, RST, HTTP 502/504, or gRPC deadline**?
3. Are there **proxies, NAT, service mesh, VPN, cloud LB, or DNS64** on path?
4. Do we need to observe the **TCP handshake or request/response**?
5. Which capture points are feasible and authorized?
6. Which addresses can change via DNS, SNAT, and Service DNAT?
7. Is traffic **IPv4/IPv6, TCP/UDP, QUIC, or HTTP/2**?
8. Could captures hold PII/credentials; who can read them and for how long?
9. When will capture stop (duration, packet count, file size)?
10. Are **app/proxy/host logs** available for correlation?

### 28.1. Filtering to Reduce Risk

- Prefer **one endpoint, one port, and a short duration**.
- Limit **snaplen** when only TCP headers are needed, remembering TCP options/VLAN/IPv6 can be long; too small a snaplen drops needed data.
- Use **ring buffers** and strict file permissions for longer lab captures.
- Avoid capturing plaintext authentication/session cookies broadly.
- Maintain authorization, retention, and redaction policies for PCAPs.
- If only network counters are needed, **flow logs/ss/proxy metrics** are less intrusive than packet capture.

### 28.2. Capture at Client or Server?

- **Client-side:** shows packets leaving client stack and responses reaching that hook.
- **Server-side:** shows packets arriving at server and responses emitted per hook.
- **Firewall/proxy:** shows policy/translation and per-hop state.
- **CNI/eBPF:** can attach Pod identity/NetworkPolicy verdicts, subject to offload/hook limits.
- **TAP/SPAN:** closer to wire, yet risks duplicate/missed packets from mirror setup.

### 28.3. Two-Ended Captures Need Clock Sync

When comparing packet sequences between client and server, use reliable timestamps and account for **clock offset**. Never treat raw timestamp differences between unsynchronized hosts as one-way network latency. Seq/ack/TCP timestamps help correlate events despite clock skew.

## 29. tcpdump: Bounded Sampling and Reading Back

**tcpdump** is a CLI tool using libpcap/BPF to capture and read packets. Examples below are strictly for authorized labs. Interface **eth0**, addresses, and file paths are placeholders to be replaced with actual values.

### 29.1. Capture TCP to a Test Endpoint

```bash
# In an authorized lab. PCAP file must reside where only authorized users can read.
# -c caps packet count; -s caps bytes retained per packet.
tcpdump -i eth0 -nn -s 128 -c 200 \
  -w /secure-lab/captures/one-connection.pcap \
  'host 198.51.100.20 and tcp port 443'
```

**Note:** a 128-byte snaplen can still hold partial payloads and sensitive metadata; "headers only" is never guaranteed when TCP/IP headers are short. Restrict file permissions, duration, sources, and retention, and protect PCAPs per policy.

### 29.2. Read Back a Captured PCAP (Read-Only)

```bash
tcpdump -nn -tttt -r /secure-lab/captures/one-connection.pcap

# Print only TCP packets with the RST flag in the lab file.
tcpdump -nn -r /secure-lab/captures/one-connection.pcap \
  'tcp[tcpflags] & tcp-rst != 0'
```

This syntax uses **tcpdump capture/read filters (BPF)**, not Wireshark display filter syntax. Expressions like **tcp[tcpflags]** apply in matching IPv4/TCP contexts; with IPv6/extension headers, verify your BPF expression actually handles those cases rather than assuming it matches all packets.

### 29.3. Watching Flags Only vs. Capturing Full Context

Within lab authorization, filters focusing on SYN/RST/FIN shrink data volume, yet **cannot distinguish retransmissions from timeouts** due to missing data/ACK packets, sequence context, and RTT. Narrowly scoped full-session captures are usually more informative than isolated RST packets.

### 29.4. Never Capture Other Systems Without Permission

Even read-only commands can collect sensitive traffic. Never alter mirror/SPAN settings or deploy privileged Pod/host agents without approval. Using **Wireshark/tcpdump** never implicitly authorizes reading another tenant's traffic.

## 30. tshark: Reading and Extracting Fields from PCAP

**tshark** is Wireshark's CLI, helpful for extracting timelines/fields for comparison. Display filter field names can vary across versions/dissectors; verify against your installed version.

### 30.1. Inspect Packets Carrying RST

```bash
tshark -r /secure-lab/captures/one-connection.pcap \
  -Y 'tcp.flags.reset == 1' \
  -T fields \
  -e frame.number \
  -e frame.time_relative \
  -e ip.src -e tcp.srcport \
  -e ip.dst -e tcp.dstport \
  -e tcp.seq -e tcp.ack \
  -e tcp.flags
```

**ip.src/ip.dst** apply to IPv4; for IPv6, add **ipv6.src/ipv6.dst** or equivalent fields. Relative seq/ack numbers depend on preferences.

### 30.2. Check Packets Flagged as Retransmissions by the Analyzer

```bash
tshark -r /secure-lab/captures/one-connection.pcap \
  -Y 'tcp.analysis.retransmission || tcp.analysis.fast_retransmission || tcp.analysis.spurious_retransmission' \
  -T fields \
  -e frame.number \
  -e frame.time_relative \
  -e tcp.stream \
  -e tcp.seq \
  -e tcp.ack \
  -e tcp.len \
  -e tcp.analysis.retransmission \
  -e tcp.analysis.fast_retransmission \
  -e tcp.analysis.spurious_retransmission
```

**Wireshark TCP analysis flags are heuristics derived from observed packets**, not flags written into TCP headers by the sender. A filter returning zero rows may reflect missing prior bytes, analyzer preferences, missing segments, or non-TCP traffic.

### 30.3. Export a TCP Stream Timeline

```bash
tshark -r /secure-lab/captures/one-connection.pcap \
  -Y 'tcp.stream == 0' \
  -T fields \
  -e frame.number \
  -e frame.time_relative \
  -e ip.src -e tcp.srcport \
  -e ip.dst -e tcp.dstport \
  -e tcp.flags \
  -e tcp.seq \
  -e tcp.ack \
  -e tcp.len
```

**tcp.stream == 0** is an analyzer-assigned index inside **that specific PCAP**, not a network session ID for directly joining two separate PCAPs. Across multiple capture points, correlate via **translated 5-tuples + timestamps + sequence/ACK context**.

## 31. Wireshark: Interactive Analysis Workflow

A useful workflow for an authorized PCAP:

1. Open a **PCAP/PCAPNG** with documented origin and timing.
2. Verify **capture interface, direction, timestamps, snaplen, and file integrity**.
3. Use **Statistics → Conversations** and **Endpoints** to locate the 5-tuple.
4. Filter relevant IP/port and select the right **TCP stream**.
5. Inspect the **three-way handshake**, SYN options, and session start.
6. Check **relative seq/ack, TCP length, ACK/SACK, window, and flags**.
7. Check **Analyze/Expert Information** for hints of retransmission/RST/ZeroWindow.
8. Inspect packets before and after the event rather than reading a single error row.
9. Use **Time Display Format / I/O Graphs / TCP Stream Graphs (Time-Sequence/RTT)** per version capabilities.
10. Gather DNS/TLS/HTTP2 context and correlate proxy/app logs.
11. Document **capture point + evidence + uncertainty** in your conclusion.

### 31.1. "Follow TCP Stream" Does Not Guarantee Readable HTTPS Content

Follow TCP Stream displays reassembled stream bytes, which for HTTPS is normally encrypted TLS data without authorized session keys. **You do not need payload decryption to inspect retransmissions/RST/ACK.** When authorized to use session keys for TLS analysis, restrict storage/sharing since secret content can be exposed.

### 31.2. Expert Information Is a Hint, Not Final Proof

**[TCP Retransmission], [TCP Dup ACK], [TCP Out-of-Order], [TCP Previous segment not captured], [TCP ZeroWindow]** are dissector analytical labels, not TCP header flags. Verify **capture completeness, context, and version-specific heuristics**.

### 31.3. How Do TCP Stream Graphs Help?

- **Time-Sequence (Stevens):** visualize sequence progression, retransmissions, and gaps.
- **Round Trip Time:** inspect RTT estimates, keeping ACK sampling ambiguity in mind.
- **Window Scaling:** track advertised window evolution.
- **I/O Graph:** compare traffic volume over time.
- Menu/view names may vary across Wireshark versions; verify in your installed tool.

## 32. Wireshark Display Filters Table for Troubleshooting

These are **display filters** (not tcpdump BPF):

| Question | Sample Wireshark Display Filter | Note |
| --- | --- | --- |
| TCP only | **tcp** | Excludes QUIC UDP/443 |
| TCP for one host | **ip.addr == 192.0.2.10 && tcp** | IPv4; use **ipv6.addr** for IPv6 |
| One TCP stream | **tcp.stream == 0** | Stream index within open file |
| RST | **tcp.flags.reset == 1** | Packet-level flag |
| SYN without ACK | **tcp.flags.syn == 1 && tcp.flags.ack == 0** | May include SYN retransmissions |
| FIN | **tcp.flags.fin == 1** | Orderly close signal |
| Retransmission heuristic | **tcp.analysis.retransmission** | Heuristic; not necessarily wire loss |
| Fast retransmission heuristic | **tcp.analysis.fast_retransmission** | Not standalone proof of sender algorithm |
| Spurious retransmission | **tcp.analysis.spurious_retransmission** | Requires ACK/capture history |
| Duplicate ACK | **tcp.analysis.duplicate_ack** | Could be reordering |
| Out of order | **tcp.analysis.out_of_order** | Could be multipath/capture |
| Lost segment indicator | **tcp.analysis.lost_segment** | Could be missing capture |
| Zero window | **tcp.analysis.zero_window** | Identifies receiver advertised window |
| Zero window probe | **tcp.analysis.zero_window_probe** | Persist timer/flow control behavior |
| HTTP/2 traffic | **http2** | Only when dissector detects/decrypts |
| DNS | **dns** | Encrypted DoH content invisible without decryption |
| ICMP errors | **icmp || icmpv6** | Inspects unreachable/PTB per IP family |

### 32.1. Overly Narrow Capture Filters Break TCP Analysis

If you **capture only RST** or filter out data/ACKs before saving, Wireshark lacks history to infer retransmissions. **Applying display filters after capturing sufficient context** is generally better than overly narrow capture filters.

### 32.2. TCP Analysis Flags Depend on Preferences

Some hints appear only when **Analyze TCP sequence numbers** and related preferences are enabled. Two analysts opening the same PCAP with different versions/preferences may see different labels; share **raw field values and packet references**, not just screenshots of the "Info" column.

### 32.3. Do Not Assume Filtering Port 443 Covers HTTP/3

QUIC normally runs on UDP/443, carrying TLS inside QUIC rather than TCP. Filtering **tcp.port == 443** misses QUIC traffic. When debugging an HTTP/3 domain, check **udp.port == 443**, protocol negotiation, and gateway support.

## 33. Building an Evidence-Backed Timeline

To compare retransmissions, resets, and timeouts, build a table of **frame/time/direction/seq/ack/len/flags/app log**.

### 33.1. Sample Table

| Relative Time | Direction | TCP seq/ack, len | Flags/Label | What Is Established |
| --- | --- | --- | --- | --- |
| 0.000 s | C→S | seq=0 | SYN | Client attempted TCP handshake |
| 0.015 s | S→C | ack=1 | SYN,ACK | Server/proxy responded at capture point |
| 0.018 s | C→S | ack=1 | ACK | Client completed handshake view |
| 0.020 s | C→S | seq=1 len=200 | PSH,ACK | 200 bytes sent from client |
| 0.028 s | S→C | ack=201 | ACK | Receiver TCP acknowledged bytes |
| 0.900 s | C→S | — | FIN/RST or no packet | Depends on app deadline/close behavior |

**Supported conclusions:** request bytes were ACKed at TCP; no response arrived before 0.9 s at the capture point. **Unsupported conclusions:** the server application finished or committed business logic.

### 33.2. Example of a Retransmission That Eventually Succeeds

```text
0.000 C -> S  seq=1 len=1000
0.025 S -> C  ack=1, sack=(1001..2001)   (illustrative gap context)
0.045 C -> S  seq=1 len=1000  [retransmission candidate]
0.060 S -> C  ack=2001
0.080 S -> C  data, application response
```

**Caution:** an example showing SACK after out-of-order data **omits intermediate packets**; it is an analytical pattern, not a replayable trace. In real PCAPs, inspect the exact SACKed segments and per-direction ACKs.

### 33.3. Timeout Without Retransmission

```text
0.000 C -> S  TCP handshake completes
0.010 C -> S  HTTP request bytes
0.012 S -> C  TCP ACK for request
0.800 (no response payload yet)
1.000 Client library reports response timeout
1.005 Client closes socket / sends FIN or RST depending on implementation
```

In this example, **no TCP loss is needed**; the server may be waiting on a database lock. Thus a chart showing zero retransmissions does not prove application responsiveness.

### 33.4. RST Before vs. After Handshake

- **SYN → RST/ACK**: suggests **port refused** or reject-with-reset.
- **Established → RST after request**: could be application abort, proxy timeout, kernel state, or firewall.
- **Idle → reuse → RST**: suggests stale pooled connection and idle state mismatch.
- **FIN → data → RST**: could be race/unread data/closed socket; inspect sequence context.

## 34. Capture Loss, Duplicates, Segmentation, and Checksum Offload

Tool/driver behaviors can make a healthy network look faulty in PCAP.

### 34.1. Packet Capture Loss

**Tcpdump/libpcap capture drops** or SPAN oversubscription can omit packets. Jumping from seq 1001 to 3001 prompts Wireshark to flag **Previous segment not captured**. That could be network loss **or loss at the sensor alone**.

### 34.2. TSO/GSO/GRO/LRO

- **TSO/GSO:** host passes a large TCP buffer/segment before the NIC splits it into wire packets.
- **GRO/LRO:** host merges multiple incoming packets into one large buffer/segment at the observation hook.
- Result: host PCAPs show **TCP lengths exceeding MSS**, skewing "bad segment/overlap" analysis relative to wire frames.

### 34.3. Checksum Offloading

An outbound packet at a capture hook may show **incorrect TCP checksum** because the NIC has not computed it yet. Never assume wire corruption. Compare against a **wire capture** or disable dissector checksum verification during analysis, without disabling production offloads as a "fix" without proof.

### 34.4. Duplicate SPAN Frames and Packet Ordering

Mirrored packets can appear twice if collected on both ingress and egress, or arrive at the capture interface out of order. Check **frame.interface_id, link-layer metadata, timestamp resolution, and capture setup**. Preserve interface metadata in multi-interface pcapng rather than stripping it during conversion.

### 34.5. Missing Handshake from Mid-Session Capture

Starting a capture after a TCP connection is established leaves Wireshark without initial sequence context/options, yielding less accurate labels. Never claim "no SYN means a weird connection" when capture began mid-traffic.

## 35. HTTPS, HTTP/2, gRPC, and Application Retries

One TCP connection can carry multiple HTTP requests (HTTP/1.1 keep-alive) or concurrent multiplexed streams (HTTP/2). **Resetting an HTTP/2 stream** differs from **resetting the entire TCP connection**.

### 35.1. Concepts to Separate

| Event | Layer | What PCAP Shows When Observable? |
| --- | --- | --- |
| **TCP RST** | TCP | Packet with RST bit |
| **TLS alert/close_notify** | TLS | TLS record/alert, possibly encrypted per TLS version |
| **HTTP 503/504** | HTTP | Status response if decrypted/logged by proxy |
| **HTTP/2 RST_STREAM** | HTTP/2 | Frame resetting **one stream**; TCP connection can continue |
| **HTTP/2 GOAWAY** | HTTP/2 | Signal to stop opening new streams and coordinate close |
| **gRPC DEADLINE_EXCEEDED** | RPC | gRPC status; does not equate to TCP reset |
| **App retry** | HTTP/RPC client/proxy | Logical request creates a new attempt, possibly on another TCP connection |
| **TCP retransmission** | TCP | Same sequence byte range resent on the same connection |

### 35.2. HTTP/2 RST_STREAM Is Not a TCP RST Packet

The name **RST_STREAM** can mislead: it is an HTTP/2 frame, not a TCP header RST bit. A proxy can reset one stream on deadline while keeping the TCP connection alive for other streams. Filtering solely for **tcp.flags.reset == 1** will miss stream resets.

### 35.3. gRPC Retries

A gRPC client may retry unary RPCs per configuration or transparent retry rules. **Non-idempotent RPCs** require business contracts/idempotency before enabling retries. An RPC timeout can occur even over completely healthy TCP.

### 35.4. TLS Does Not Eliminate TCP Loss

Even with encrypted payloads, TCP still transports TLS record bytes and retransmits as needed. You can inspect **seq/ack/retransmissions/RST** without reading plaintext HTTP. Conversely, never use packet metadata to claim an API request body was processed by the app.

## 36. UDP, DNS, and QUIC: Do Not Apply TCP RST/Retransmission Directly

**UDP** has no TCP sequence/ack state or TCP RST bit. **QUIC** runs over UDP with its own ACK/loss recovery mechanisms, yet **does not retransmit identical packets byte-for-byte like TCP**; QUIC recovers frames/streams using new packets and new packet numbers.

### 36.1. Examples

- Unanswered DNS UDP query → resolver timeout and potential query retry; **not a TCP retransmission**.
- QUIC UDP/443 packet loss → QUIC ACK/loss detection, PTO (**Probe Timeout**), and frames resent in new packets; **no TCP RST**.
- HTTP/3 stream reset → **QUIC stream-level event**, not TCP RST.
- ICMP Port Unreachable may appear when a UDP service/route rejects traffic, yet it is not TCP RST.

### 36.2. Wireshark with QUIC

A UDP/443 capture can be recognized as QUIC by dissectors, though most encrypted content requires authorized decryption to inspect. Rely on **QUIC/UDP counters, endpoint logs, RTT/loss metrics**, and HTTP/3 proxy telemetry; never use **tcp.analysis.retransmission** to measure QUIC loss.

### 36.3. DNS Timeout Before TCP

If a resolver fails to return an IP, the client may throw **UnknownHostException** or DNS timeout without sending a single SYN to the app server. Before blaming a TCP/443 firewall, check **DNS query paths, caches, split-horizon views, and DoH/DoT**.

## 37. Analysis in Firewall, IDS/IPS, and Security Policy Contexts

A packet trace aids network security policy investigations when correlated with layer-appropriate policy decisions.

### 37.1. Diagnostic Examples

| Observation | Possibility | Required Evidence |
| --- | --- | --- |
| Repeated SYNs, no client response | Silent drop/routing/return path/server down | Multi-point captures, firewall verdicts |
| SYN→RST | No listener or reject-with-reset | Server listener, firewall logs |
| TLS ClientHello→RST | Proxy/IPS/TLS policy/app abort | TLS/proxy logs, RST origin localization |
| HTTP request ACKed, no response payload | Backend stalled or response blocked | Server traces, reverse direction, queues |
| RST after fixed idle period | Idle timer mismatch at LB/NAT/proxy | Device timeout configs/close reasons |
| Retransmissions rise inside VPN | Loss, MTU/PMTUD, congestion, path change | Tunnel counters/outer-inner captures |
| One client fails, others succeed | Client path/policy/cert/IP family | Compare identical endpoint and source policies |
| Only Pods on one node fail | Host/CNI NIC, kube-proxy/conntrack/MTU | Node counters, CNI logs, historical Pod mapping |
| Only TLS/HTTP/2 streams fail | L7 proxy/service mesh, server limits | Upstream reset reasons, stream IDs, app logs |

### 37.2. A Firewall Rule Is Not Transport Success

**ACCEPT** on a firewall merely states policy at that observation point permitted the packet/flow. The server may not be listening, the return path may drop, mTLS may fail, or the app may time out. **Never "fix" a failing connection by opening any-any.**

### 37.3. RST Injection Is a Hypothesis Needing Evidence

An IPS/firewall can actively forge RSTs by rule, yet never attribute this from a single client-side RST alone. Check **IPS action logs, TCP state, TTL/sequence patterns, multi-point captures, and where the RST first appears**.

### 37.4. Test Only Within Authorized Scope

Never inject spoofed TCP RSTs into others' connections, scan partner ports, or intentionally induce production packet loss. Simulate these conditions **in approved labs or test environments** using controlled harnesses, test proxies, and fault injection with rollback.

## 38. Decision Tree: Are You Seeing a Retransmission, Reset, or Timeout?

```mermaid
flowchart TD
    A["Application reports connection error/latency"]
    B{"TCP RST packet\nobserved in relevant flow?"}
    C["Record RST direction/time/seq;\ncheck server/proxy/firewall source"]
    D{"TCP sequence bytes\nobserved again?"}
    E["Retransmission candidate:\ncheck ACK/SACK, capture drops, sender metrics"]
    F{"Timeout in app/proxy\nlogs with named timer?"}
    G["Classify DNS/connect/TLS/read/idle/deadline;\ncorrelate packet timeline"]
    H["Inspect FIN/zero window/HTTP2/QUIC\nand missing capture coverage"]
    I["Compare multi-point captures +\nnetwork policy + endpoint logs"]
    A --> B
    B -- "Yes" --> C --> I
    B -- "No" --> D
    D -- "Yes" --> E --> F
    D -- "No" --> F
    F -- "Yes" --> G --> I
    F -- "No" --> H --> I
```

**The decision tree does not force every incident into one branch.** A connect timeout can involve **SYN retransmissions** followed by the app closing the socket. A slow server can send **RST after the client deadline**. What matters is building a **layered timeline identifying the component responsible for ending the request**, rather than grabbing the first visible label.

### 38.1. Questions That Must Always Be Answered

- Where is the capture point, and does it see **both directions**?
- Are **pre/post-NAT 5-tuples** mapped properly?
- Were SYN and full sequence history captured?
- Which **TCP stream** do retransmissions belong to?
- Who sent the RST and **where did the RST first appear**?
- Which **named timer** timed out in logs?
- TCP ACK confirmed bytes, yet did the application process them?
- Is there **loss, zero window, MTU/PMTUD, or app queueing**?
- Is there a **proxy/LB/mesh** opening a separate connection?
- What evidence is still missing and how confident is the conclusion?

## 39. Scenario A — SYN Retransmissions Leading to Connect Timeout

**Context:** a Java client calls **https://inventory.lab.example:443** behind a private load balancer. The application logs **connect timed out** after a configured deadline.

### 39.1. Hypothetical PCAP Trace

```text
Frame  Time      Direction   TCP
1      0.000     C -> VIP    SYN Seq=0 Win=64240
2      1.000     C -> VIP    SYN Seq=0 [candidate SYN retransmission]
3      3.000     C -> VIP    SYN Seq=0 [candidate SYN retransmission]
(no SYN,ACK visible in this capture)
Client log at 4.000: ConnectTimeoutException
```

### 39.2. Analysis

- Client SYNs and retries are present, with no response at the **client vantage**.
- Unknown whether packets **reached the LB/server**.
- Unknown whether **SYN-ACK was emitted and lost on the reverse path**.
- With a 4-second app deadline, the client stops before the kernel finishes all retry attempts.
- Did DNS return the VIP? If the client actually used IPv6 or an HTTP proxy, the filter may be watching the wrong flow.

### 39.3. Verification

Check **LB listener/target health, cloud firewall/SG/NSG, routes/NACLs, server-side capture, and drop counters**. If the server misses SYN while the edge sees it, narrow down the hop. If the server sends SYN-ACK yet the client misses it, examine **return routes, stateful firewalls, and NAT**.

**Safe conclusion:** connect timeout with SYN retries; **root cause undetermined** without further evidence—do not assume "firewall blocked."

## 40. Scenario B — SYN Receives Immediate RST/ACK

**Context:** a caller hits TCP/8443 on a newly deployed service; the application throws **Connection refused**.

### 40.1. Timeline

```text
0.000 C -> S SYN      seq=1000
0.004 S -> C RST,ACK  ack=1001
0.005 App connect error: ECONNREFUSED
```

### 40.2. Analysis

- RST/ACK appears rapidly after SYN.
- Suggests **no listener on the target port**, or a middlebox configured with **reject-with-reset**.
- No packet loss/retransmission is needed for this failure.
- If a Kubernetes Service has the wrong **targetPort**, the backend can reply RST even while Service/Pod passes readiness on another probe port.

### 40.3. Verification

- Run **`ss -lnt`** on the server in the right namespace/host.
- Check Service **port/targetPort**, EndpointSlice, and Pod readiness.
- Check **firewall reject logs** and whether the RST appears in a server-side capture.
- If visible only at the client, do not blame the server app.

**Safe conclusion:** TCP connect rejected with RST per capture; whether listener or firewall must be verified.

## 41. Scenario C — Request Is TCP-ACKed, but Read Times Out

**Context:** an API slows down during a database lock. The application client logs **ReadTimeoutException**, yet the network shows no packet loss.

### 41.1. Timeline

```text
0.000 TCP handshake completes
0.010 C -> S HTTP request bytes Seq=1 Len=250
0.011 S -> C ACK=251
0.012..1.012 no response payload visible
1.013 Client logs read timeout
1.014 Client closes socket
1.350 Server application finishes DB query and tries to reply
```

### 41.2. Analysis

- TCP ACK only confirms the **server TCP stack received bytes**.
- Zero retransmissions do not imply fast application replies.
- Missing response payload could mean **server has not sent it, proxy buffering, TLS issues, or incomplete capture**.
- Any RST/FIN after 1.013 likely stems from the **client hitting its deadline**, not a network root cause.

### 41.3. Verification

Inspect **HTTP request IDs/trace spans, server queues/thread pools, DB slow queries/locks, proxy upstream response times**, and server captures. If the server replies after the client deadline, address **backend latency/timeout budgets** rather than opening firewall any-any.

**Conclusion:** application-layer response/read timeout is the strong candidate; inspect app traces for backend stalls.

## 42. Scenario D — Stale Connection Pool Hits RST After Idle

**Context:** an API client reuses a TCP socket after minutes idle; the first request after idle fails, while the subsequent request succeeds.

### 42.1. Trace

```text
12:00:00 connection established; application request succeeds
12:00:05 idle begins
12:02:05 LB/firewall/NAT may expire state (hypothesis)
12:03:00 client sends new data on old socket
12:03:00..12:03:05 RST or timeout, depending on path
12:03:05 new TCP connection; new request succeeds
```

### 42.2. Analysis

- Differs from immediate post-handshake server resets.
- **Idle state mismatch** is likely when failures hit only old sockets.
- No RST at all may occur if NAT silently drops packets.
- App retries may resend the same request on a new connection; enforce idempotency for writes.
- Do not conclude an idle timer is exactly 120 seconds from one occurrence; verify configs/logs and repeat measurements.

### 42.3. Remediation

Compare **LB idle timeouts, client connection max idle age, TCP keepalives, NAT state, HTTP keepalive, and close/draining behavior**. Tune keepalive/recycling appropriately rather than raising timeouts indefinitely.

## 43. Scenario E — Retransmission Caused by Lost ACK

**Context:** client sends data, server receives and emits ACK, yet ACK gets lost on the return path.

### 43.1. Two Observation Points

```text
At client:
  t=0.000 C -> S Data seq=1001 len=500
  t=0.250 C -> S Data seq=1001 len=500 [retransmission candidate]
  t=0.270 S -> C ACK=1501

At server:
  t=0.010 C -> S Data seq=1001 len=500
  t=0.011 S -> C ACK=1501 (not observed at client)
  t=0.260 C -> S duplicate byte range seq=1001 len=500
```

### 43.2. Analysis

- **The server received the original data segment.**
- **The client did not receive the initial ACK** per client capture.
- Retransmission does not mean the initial data packet dropped.
- Indicates **reverse-path ACK loss/delay**, or capture missingness. Synchronize clocks and verify ACK actually left the server wire.

### 43.3. Distinguishing Application Retries

If the client has **one TCP stream**, identical seq range, and no second logical HTTP request on the server, it is transport retransmission. If **two distinct HTTP requests or connections** carry the same operation, investigate **application/proxy retries** separately.

## 44. Scenario F — ZeroWindow Causes Request Timeout

**Context:** a slow receiver stops reading the socket; advertised TCP receive window drops to zero. The sender cannot push a large body.

### 44.1. Trace

```text
0.000 C -> S Data Len=1200
0.005 S -> C ACK + Window=0
0.200 C -> S ZeroWindowProbe (candidate)
0.205 S -> C ACK + Window=0
1.000 Client write timeout
```

### 44.2. Analysis

- **Flow-control stall** is far likelier than packet loss.
- ZeroWindow does not prove a TCP stack bug; the receiver app may be **failing to drain buffers** due to CPU, queues, or downstream I/O.
- Application timeout happens even without connection resets.
- If capture lacks TCP window scaling context, inspect the handshake to know the effective advertised window.

### 44.3. Verification

Inspect **server process CPU, receive queues, socket memory, thread pools, stream backpressure, app drain rate**, and `ss -ti` on the endpoint. Never blindly inflate kernel buffers to mask application stalls.

## 45. Scenario G — VPN MTU Breaks Large Requests Only

**Context:** TCP handshakes and small GETs work over VPN. Large HTTPS uploads stall, retransmissions climb, and the client hits its response deadline.

### 45.1. Trace

- SYN/SYN-ACK/ACK succeed.
- Small TCP segments traverse cleanly.
- When transmitting large data, a byte range retransmits repeatedly.
- **ICMP Packet Too Big/Fragmentation Needed** may appear—or be absent if blocked.
- Gateway logs show tunnel encapsulation overhead.

### 45.2. Analysis

A strong candidate is **path MTU black hole / blocked PMTUD**, though congestion, queue drops, reverse-path ACK loss, or app rate limits remain possible. A sender-only PCAP snippet is inconclusive.

### 45.3. Verification

Run controlled **payload/packet size tests**, compare tunnel MTU/MSS, ICMP PTB, dual-ended captures, and interface errors. Adjust **MSS clamping/MTU/PMTUD firewall rules** only under change control with rollback.

## 46. Scenario H — Kubernetes Pod Sees RST While App Server Never Emitted One

**Context:** a Pod calls the inventory Service; the client sees a TCP RST appearing to come from the server IP. Server app logs show zero requests.

### 46.1. Possibilities

- Kubernetes Service has **no valid endpoints** or specific route/kube-proxy/dataplane behavior.
- Reverse proxy/service mesh sidecar/waypoint closed the connection.
- Firewall/IPS rejected with reset.
- Backend process on another node is not listening.
- NAT translation/timestamps misread.
- Client and server PCAPs are on different **TCP legs**.

### 46.2. Analysis

1. Verify **Service, EndpointSlice, targetPort, and selected Pods**.
2. Inspect **CNI flow verdicts** and packets on host/node/Pod.
3. Check mTLS identity/AuthorizationPolicy/sidecar health.
4. With an L7 proxy, inspect **upstream reset reasons** instead of guessing from client RSTs.
5. Correlate **original/translated 5-tuples**.
6. If RST appears only on the client, there is insufficient evidence to blame the app server.

**Conclusion:** network/proxy reset needs localization; never assume an application bug by default.

## 47. Scenario I — HTTP/2 RST_STREAM Mistaken for TCP Reset

**Context:** a gRPC client receives **UNAVAILABLE** or stream reset; the infrastructure team filters **`tcp.flags.reset == 1`** and finds zero packets.

### 47.1. Analysis

- HTTP/2 **RST_STREAM** closes **one RPC stream** without resetting the TCP connection.
- gRPC deadlines/cancellations operate at stream-level semantics.
- Server/ingress proxies keep serving other streams over that same socket.
- gRPC usually runs over TLS, hiding RST_STREAM from plaintext PCAPs without authorized decryption.

### 47.2. Right Evidence

Combine **gRPC client/server logs, HTTP/2 stream IDs, proxy response flags, application deadlines, TLS transport state**, and TCP PCAPs. Established TCP with zero RSTs does not mean "no network/protocol fault"; the issue can be **stream-level** or an **application deadline**.

## 48. Scenario J — QUIC/HTTP3 Timeout Without TCP Retransmissions

**Context:** a web app using HTTP/3 experiences stalls; captures show only UDP/443 with no TCP SYN, ACK, or RST.

### 48.1. Explanation

- QUIC does not use TCP 3-way handshakes or TCP RSTs.
- QUIC implements its own **packet numbers, ACK frames, and loss recovery**.
- **PTO (Probe Timeout)** in QUIC is not TCP RTO.
- QUIC stream errors/connection closes must be read from endpoint/QUIC telemetry, or authorized decrypted captures.

### 48.2. Verification

Check **client/edge HTTP/3 negotiation, QUIC transport metrics, UDP egress policy, path MTU/ICMP, NAT rebinding, and protocol fallback**. Opening TCP/443 alone does not fix UDP/443/HTTP3. Keep retries/idempotency at the application layer when requests have side effects.

## 49. Scenarios K and L — Post-Timeout Reset and Late-Start Captures

### 49.1. Case K — Client Times Out First, Server Sees RST Afterward

**Context:** an HTTP client exceeds its overall request deadline and closes the socket. The server finishes seconds later, tries to write the response, and logs **broken pipe** or **connection reset**.

```text
t=0.000 TCP connection established
t=0.020 Client sends request, server TCP ACKs bytes
t=1.000 Client deadline expires; closes local socket
t=1.100 Client/OS sends FIN or RST (depends on state)
t=1.500 Server attempts late response
t=1.501 Server may see RST/error while writing
```

**Mistake:** seeing "connection reset by peer" in server logs and concluding **the server reset caused the client timeout**. The true causality may be **slow backend → client deadline expires → socket closed → server writes to closed socket**.

**Verification:** compare **client deadline logs, server processing times, TCP ACK/close timeline, and proxy upstream timeouts**. Never infer whether a server commit occurred solely from FIN/RST. For writes, inspect **business transaction state/idempotency**.

### 49.2. Case L — Late PCAP Start Causes False Retransmission Labels

**Context:** an engineer starts capturing after a session is already established. Wireshark flags **Previous segment not captured** and several **Retransmissions**, even though client/server TCP stack counters barely budged.

**Possibilities:**

- Capture started mid-way through a long stream.
- SPAN mirror dropped packets under load.
- Same packet mirrored twice.
- Segmentation/offload at the capture hook altered wire representation.
- Analyzer missed reverse-direction ACKs.

**Verification:** collect a short capture covering **handshake→problem**, inspect drop statistics, check TSO/GRO settings, use endpoint counters, and capture at two points if authorized. Never declare real network packet loss solely from dissector labels.

### 49.3. Common Case — Faults After Failover Path Changes

An application stable before an AZ/region failover develops retransmissions, RSTs, and timeouts afterward. Causes include **changed return routes, firewall state mismatches, new tunnel MTUs, stale DNS endpoints, or cert/trust domains**. Inspect the **change timeline and new topology**; a PCAP from the old region does not represent the current path.

## 50. Runbook: Systematic Investigation of Retransmissions, Resets, and Timeouts

### Step 1 — Gather Exact Fault Description

Record **UTC timestamps, user/request ID, source/destination IP/port, hostname, protocol, full application exception, start/end times, proxies/gateways, environment, and latest deployment changes**.

Ask focused questions:

- Did the app report **connect timeout**, **read timeout**, **connection refused**, **connection reset**, or **HTTP 504/gRPC deadline**?
- Does it affect every request or only a **subset of clients/AZs/Pods**?
- Is it reproducible in lab/staging?
- Does it happen only on **reused idle connections**, **large payloads**, or every connection?
- Did it begin **after a policy/certificate/MTU/deployment change**?

### Step 2 — Diagram the Full Data Path

```text
Client process
  -> local TCP/TLS stack
  -> Wi-Fi / host firewall / VPN (if present)
  -> router / cloud SG / NAT
  -> public or internal load balancer
  -> reverse proxy / service mesh
  -> Kubernetes Service / endpoint
  -> server socket / application
  -> database / downstream dependency

For each hop record:
  observation point
  original and translated 5-tuples
  source identity / owner
  TLS termination point
  idle/connection timeout
  logs and capture availability
```

Never capture at the backend assuming you are observing the **end-user's direct TCP connection** when an L7 proxy opens a fresh upstream socket.

### Step 3 — Verify PCAP Fidelity

- Does the capture cover **both directions**?
- Did it capture from **SYN** or mid-session?
- Are there **tcpdump capture drops** or SPAN overflows?
- Do host offloads/virtual NICs affect segmentation/checksums?
- How are timestamps and **time synchronization** across points?
- Did filters exclude **IPv6/UDP/QUIC** traffic?
- Does **NAT/Service DNAT** shift tuples?
- Are there **multiple interfaces** and duplicate mirror frames?
- Can **endpoint TCP stack metrics** cross-check findings?

### Step 4 — Build a TCP-Layer Timeline

Pick the right stream and record:

1. Did **SYN/SYN-ACK/ACK** complete?
2. Which segments carry **data bytes**, sequence ranges, and confirming ACKs?
3. Which **retransmissions** share identical byte ranges and how long after the first?
4. Are there **SACK, duplicate ACKs, zero window, or out-of-order** markers?
5. Did RST/FIN occur **before or after request/deadline**?
6. Are there ICMP/network errors or **PMTUD** signals?
7. Where do **client and server captures** diverge?

### Step 5 — Check Timers at the Right Layer

- DNS: resolver query latency/failure?
- Connect: SYN path and server listener?
- TLS: ClientHello/ServerHello/alerts and cert validation?
- HTTP: headers/body sent, slow first byte?
- App: thread pools, queues, DB locks/dependency retries?
- Proxy: upstream timeout/idle/retry/circuit breaker?
- NAT/LB: state expiry, keepalives, connection draining?
- TCP: RTO/loss recovery/receive-window?
- RPC: deadline propagation/cancellation?

A **client read timeout** may be unrelated to RTO; inspect timeout config logs and application outcomes.

### Step 6 — Correlate Other Evidence

| Question | Sources to Inspect |
| --- | --- |
| Did packets reach the server? | Server capture / NIC counters / CNI flows |
| Did the firewall drop packets? | NGFW/SG/NetworkPolicy verdicts, drop counters |
| Who sent the RST? | Multi-point PCAP + proxy/device close logs |
| Was HTTP upstream too slow? | Proxy timings, APM traces, application logs |
| Were TLS/mTLS accepted? | TLS handshake logs, cert SAN/CA, mesh AuthZ |
| Did NAT/LB idle expire? | NAT/LB state/idle configs and connection logs |
| Did TCP sender really retransmit? | TCP_INFO, kernel counters, sender-side capture |
| Is there packet loss on an interface? | Interface error/discard/queue metrics |
| Did DNS endpoint change? | DNS query/answer TTLs, routing, address family |
| Did the transaction commit? | Application/database audit and operation IDs |

### Step 7 — Isolate and Apply Controlled Changes

- If **no listener**: fix bind/port/readiness and service routing.
- If **proven firewall drop**: adjust **minimal source–dest–port** rule, never any-any.
- If **receive window zero**: resolve resource/app backpressure.
- If **proven loss/MTU**: fix interface/tunnel/PMTUD under change control with rollback.
- If **proxy idle mismatch**: align pool/keepalive settings sensibly.
- If **server latency**: resolve DB/CPU/queues rather than merely bumping timeouts.
- If **TLS policy**: fix certs/trust rather than disabling verification.
- If **PCAP incomplete**: improve capture/telemetry before claiming root cause.

### Step 8 — Verify Recovery and Protect Data

After changes, run **positive and negative tests**; confirm SLOs, application errors, RST/retransmission counters, and that policies still deny unauthorized connections. Protect PCAPs/stack traces holding sensitive data, archive **evidence/provenance**, and state conclusion confidence.

## 51. Diagnostic Report Template with Provenance

A useful report never says "Wireshark flagged TCP Retransmission so the link is broken." It separates **observations, hypotheses, corroborating evidence, and next steps**.

### 51.1. Conclusion Table Template

| Field | Example |
| --- | --- |
| **Incident ID** | INC-LAB-004 |
| **Time** | 2026-11-28 09:10–09:15 UTC |
| **User-visible symptom** | Inventory API timed out after 1 s |
| **Flow** | orders-api → inventory-api TCP/8080 |
| **Capture points** | Client Pod, server Pod (UTC-synchronized) |
| **Packet observation** | SYN/SYN-ACK/ACK succeeded; request bytes ACKed; no response payload before deadline |
| **RST** | RST from client after deadline; check client close semantics |
| **Retransmission** | No loss evidence within current capture scope |
| **Application evidence** | Server trace shows DB query took 1.3 s |
| **Root cause confidence** | High for DB latency; not proven all requests share identical cause |
| **Immediate fix** | Optimize query/reduce queueing; tune deadlines and retries per policy |
| **Security invariant** | Do not disable mTLS/NetworkPolicy to fix timeouts |
| **Validation** | p95 request latency improved; allow/deny tests remain PASS |

### 51.2. Custom JSON Example

```json
{
  "incident_id": "INC-LAB-004",
  "analysis_time": "2026-11-28T09:15:00Z",
  "source_asset": "orders-api",
  "destination_asset": "inventory-api",
  "flow": {
    "protocol": "tcp",
    "destination_port": 8080,
    "original_source_ip": "10.20.4.15",
    "translated_source_ip": null
  },
  "capture": {
    "points": ["client-pod", "server-pod"],
    "two_direction_coverage": true,
    "capture_loss_verified": false,
    "clock_synchronization_verified": true,
    "tcp_streams_correlated": true
  },
  "observations": {
    "three_way_handshake_completed": true,
    "request_bytes_acknowledged": true,
    "retransmission_confirmed": false,
    "tcp_rst_observed": true,
    "rst_relative_to_deadline": "after_client_deadline",
    "application_timeout_class": "response_deadline"
  },
  "correlation": {
    "server_trace_id": "trace-demo-001",
    "database_query_ms": 1300,
    "client_deadline_ms": 1000
  },
  "assessment": {
    "likely_cause": "backend_latency_exceeds_client_deadline",
    "confidence": "high_for_observed_request",
    "cannot_conclude": [
      "all_other_requests_share_same_cause",
      "transaction_was_not_committed"
    ]
  },
  "sensitive_payloads_in_report": false
}
```

This is a **custom report schema**, not standard output from Wireshark, tshark, Envoy, or applications. **`capture_loss_verified=false`** means not fully verified, **not** proven zero loss. **`retransmission_confirmed=false`** reflects only the observed incident evidence, not network-wide statistics.

### 51.3. Recommended Conclusion Language

- **Confirmed:** "Observed TCP RST at point C at 09:10:02."
- **Likely:** "Read timeout correlates with server trace exceeding client deadline."
- **Undetermined:** "Not yet proven whether RST originated from server process or proxy."
- **Further evidence needed:** "Need pre/post-firewall captures and upstream close-reason logs."
- **Inappropriate:** "Firewall definitely broke the connection because Wireshark showed red."

## 52. Test Matrix for Retransmissions, Resets, and Timeouts

This matrix is designed for **authorized labs or test environments**, never as instructions to generate disruptive traffic out of scope. Fault injection scenarios require **an owner, change window, load caps, rollback, and proper notice**.

| ID | Observation / Test Scenario | Expected Outcome |
| --- | --- | --- |
| **T01** | Normal TCP handshake | SYN/SYN-ACK/ACK in proper directions |
| **T02** | Port with no listener in lab | RST/ACK or policy-appropriate response; do not call timeout if RST received |
| **T03** | Firewall configured reject-with-reset in lab | Client sees RST; firewall log confirms origin |
| **T04** | Firewall configured silent drop in lab | SYN attempts/timeout per timer; do not assume no-listener |
| **T05** | Server receives SYN, client misses SYN-ACK | Check return path/multi-point captures |
| **T06** | DNS resolution fails before TCP | No SYN sent to intended app; classify DNS |
| **T07** | IPv4 times out while IPv6 works | Separate flows across address families |
| **T08** | Connect deadline shorter than kernel retry window | App timeout does not mean TCP exhausted retries |
| **T09** | Send TCP data and receive normal ACK | Do not mistake ACK for HTTP success |
| **T10** | Retransmit identical byte range | Read seq/ack/len and sender evidence |
| **T11** | Sender retransmits partial segment | Identify overlapping sequence bytes |
| **T12** | ACK loss on reverse path | Separate data receipt from missing ACK |
| **T13** | Packet reordering in lab | Do not label every out-of-order as packet loss |
| **T14** | SACK block reports received range | Analyze cumulative ACK and gap accurately |
| **T15** | Duplicate ACK without real loss | Do not claim definite fast retransmit |
| **T16** | Spurious retransmission with DSACK evidence | Record appropriate confidence level |
| **T17** | RTO-based loss recovery per sender metrics | Correlate timer/pcap; do not estimate RTO arbitrarily |
| **T18** | RTT variation without packet loss | Do not raise loss alerts solely for high RTT |
| **T19** | Long TCP connection spans past capture window | Do not count flow records as app requests |
| **T20** | Application HTTP retry on new connection | Separate TCP retransmit from request retry |
| **T21** | POST app retry when response lost | Verify idempotency/transaction state |
| **T22** | FIN graceful close | Do not label as reset/error |
| **T23** | TCP half-close | Do not assume bidirectional close |
| **T24** | Server-side abort triggers RST | Correlate host/proxy close logs |
| **T25** | Client cancels request and sends RST | Identify RST after app deadline |
| **T26** | RST source looks like server yet came from firewall | Localize via multi-point evidence |
| **T27** | RST after stale pooled socket reuse | Check idle timers and connection recycling |
| **T28** | NAT state silently expires | Timeout need not generate RST |
| **T29** | Shared SNAT gateway mapping | Correlate original/translated tuples |
| **T30** | Kubernetes Service DNAT | Map VIP/targetPort/backend properly |
| **T31** | Proxy has two TCP legs | Never equate seq numbers across legs |
| **T32** | Upstream proxy logs reset reason | Do not assume TCP RST if only HTTP stream reset |
| **T33** | Read timeout after request ACKed | Separate backend stall from TCP loss |
| **T34** | TCP ZeroWindow | Analyze receiver flow control |
| **T35** | ZeroWindowProbe and Window Update | Do not confuse with data packet retransmission |
| **T36** | Unanswered TLS ClientHello | Check TLS logs and return path |
| **T37** | TLS certificate validation failure | Keep TLS verification enabled; separate alert/RST |
| **T38** | mTLS client identity rejected | Do not retry/fallback to plaintext |
| **T39** | HTTP 504 from proxy timeout | Do not conclude network packet loss |
| **T40** | gRPC DEADLINE_EXCEEDED | Do not call it a TCP reset |
| **T41** | HTTP/2 RST_STREAM | Distinguish stream-level from TCP RST |
| **T42** | HTTP/2 GOAWAY during draining | Do not mislabel as TCP loss |
| **T43** | QUIC UDP/443 packet loss recovery | Do not apply TCP retransmission filters |
| **T44** | HTTP/3 QUIC PTO | Do not call it TCP RTO |
| **T45** | Tunnel MTU smaller than host MTU | Recognize small success / large timeout |
| **T46** | ICMP Packet Too Big permitted | Observe proper PMTUD execution |
| **T47** | ICMP PTB blocked in lab | Spot black-hole symptom; do not misdiagnose DB |
| **T48** | Asymmetric routing | Do not infer packet loss from one-way capture |
| **T49** | ECMP reordering | Separate out-of-order from true loss |
| **T50** | Mid-session TCP capture | Recognize missing handshake/sequence history |
| **T51** | SPAN duplicate packet | Do not count as real retransmission |
| **T52** | SPAN/pcap capture drops | Include quality warning before concluding |
| **T53** | TSO/GSO large segments in host capture | Avoid false MSS/wire-size assumptions |
| **T54** | GRO/LRO receive coalescing | Do not treat each buffer as a wire packet |
| **T55** | Checksum offload shows "bad" checksum | Do not conclude wire corruption |
| **T56** | Dual-interface PCAP with interface IDs | Preserve provenance and direction |
| **T57** | TCP streams reuse ports after closing | Do not merge connections from different times |
| **T58** | TCP relative seq numbers toggled | Interpret sequence numbers accurately |
| **T59** | TCP timestamps/clock skew across two captures | Avoid computing wrong one-way latency |
| **T60** | tshark display filter for RST | Selects only packets with TCP RST |
| **T61** | Wireshark TCP analysis disabled/partial capture | Do not treat absent labels as zero retransmissions |
| **T62** | App timeout log and PCAP share request ID | Correlate timing layers and byte ranges |
| **T63** | NetworkPolicy deny behind service mesh | Separate CNI verdict from RST/timeout |
| **T64** | Server CPU/thread pool saturated | TCP remains healthy while app deadline expires |
| **T65** | L7 proxy retries upstream | Do not confuse with client-leg TCP retransmit |
| **T66** | Load balancer draining during rollout | Separate FIN/RST from migration/timeout |
| **T67** | PCAP exposes tokens/cookies in lab | Redaction and access control work properly |
| **T68** | Multi-source triage shows discrepancies | Report provenance/uncertainty rather than guessing |
| **T69** | Incident fix plus negative firewall regression | Valid flow recovers; unauthorized path stays blocked |
| **T70** | Single RST packet with zero context | Report **insufficient evidence** instead of claiming root cause |

### 52.1. How Positive and Negative Tests Differ

- **Positive test:** an authorized connection with valid TLS/service identity traverses permitted firewalls/meshes and succeeds; captures/logs contain complete evidence.
- **Negative test:** an unauthorized endpoint/port is denied per policy; verify whether it is **RST reject, ICMP reject, or silent drop** rather than assuming all denies behave identically.
- **Failure simulation:** run only in authorized labs with clear start/stop, low load, rollback, and zero third-party impact.
- **Capture quality test:** intentionally test partial capture/offload setups in the lab to verify analysts flag insufficient evidence.

## 53. Common Misconceptions

| Misconception | Why It Is Wrong | Correct Understanding |
| --- | --- | --- |
| "Retransmission means packet definitely dropped on the wire" | ACK loss/capture artifacts/reordering look similar | Multi-point evidence |
| "TCP retransmission equals HTTP retry" | TCP resends byte ranges; app retry creates a new logical operation | Separate transport and app |
| "A red Wireshark line is a security breach" | Coloring/expert heuristics | Inspect flags/seq/context |
| "Fast retransmission always triggers after exactly 3 dup ACKs" | Modern SACK/RACK/TLP recovery | Sender implementation context |
| "Duplicate ACK proves packet loss" | Reordering/duplication also triggers it | SACK/receiver evidence |
| "Previous segment not captured means network loss" | Can be capture loss | Capture drops/points |
| "Spurious retransmission is always a TCP bug" | ACK ambiguity/reordering and timers | DSACK/stack evidence |
| "Sequence number counts packets" | TCP numbers bytes | Byte ranges and ACK |
| "ACK means server application processed the request" | TCP ACK only confirms the receive buffer | Application trace |
| "RST means server app crashed" | Firewalls, proxies, clients, and kernels all generate RST | Localization/logs |
| "RST source IP proves who generated it" | Middleboxes can spoof tuple addresses | Multi-point captures |
| "RST is always an attack" | Valid resets/port refused exist | Context and policy |
| "FIN is the same as RST" | FIN is graceful close; RST is reset | Exact TCP flags |
| "No RST means no error" | Timeouts, stream resets, silent drops | App/proxy/TCP evidence |
| "Timeout is a packet flag" | It is a timer decision | Client/proxy/OS logs |
| "Read timeout proves packet loss" | Backend/DB may be slow | Traces/ACK/timings |
| "Connect timeout proves firewall block" | Routing, reverse path, listener, capture gaps | Device verdict |
| "TCP RTO always equals HTTP request timeout" | Kernel and app timers are separate | Compare deadlines |
| "TLS alert is a TCP reset" | Different protocols/layers | TLS vs. TCP evidence |
| "TLS handshake success proves app AuthZ" | TLS secures channel, doesn't grant data permissions | App/mesh AuthZ |
| "443 is always HTTPS over TCP" | QUIC uses UDP/443 and other traffic exists | Protocol identification |
| "HTTP/2 RST_STREAM is TCP RST" | Resets one stream; socket may survive | HTTP/2 telemetry |
| "gRPC DEADLINE_EXCEEDED is a TCP timeout" | It is an RPC deadline | Stream/app logs |
| "QUIC retransmission works like TCP retransmission" | QUIC packet numbers and frame recovery differ | QUIC metrics |
| "ZeroWindow means network packet loss" | Receiver flow control | rwnd/app consumption |
| "Raising timeouts always fixes the fault" | Can mask bottlenecks/hold resources | SLOs, root cause |
| "Client idle timer always matches NAT timer" | Different devices | Document path |
| "Seeing RST after deadline means RST was root cause" | May be client aborting because server was slow | Causal timeline |
| "Host PCAP shows exact wire packets" | Offloads alter representation | Capture hook |
| "Bad checksum in PCAP means broken NIC" | Checksum offload creates false warnings | Wire verification |
| "One PCAP always sees both directions" | Asymmetry/filters | Observation point |
| "Packet loss over VPN is caused by VPN encryption" | MTU, routing, congestion, host CNI exist | Multi-layer diagnosis |
| "MTU doesn't matter when handshake works" | Large payloads can fail | PMTUD/MSS evidence |
| "Firewall ACCEPT equals app success" | Network policy differs from app | HTTP trace |
| "Opening all ports fixes timeouts" | Expands attack surface without fixing root cause | Least-privilege changes |
| "No need to protect PCAP because HTTPS is encrypted" | Headers, DNS, TLS metadata, and plaintext remain sensitive | Privacy/RBAC/retention |

## 54. Safe Packet Capture Analysis Checklist

- [ ] Have approved **access authorization and capture scope**.
- [ ] Know request ID, source/destination hostname, IP, port, and protocol.
- [ ] Classified app error: **connect, read, idle, TLS, deadline, connection refused, or reset**.
- [ ] Mapped data path client→VPN/firewall→NAT→LB/proxy→server/Pod.
- [ ] Identified TLS termination points and which **TCP legs** each proxy creates.
- [ ] Identified observation points/capture hooks and NAT translated tuples.
- [ ] Captures have timestamps, interface IDs/directions, and bidirectional coverage.
- [ ] Captured from handshake when possible; did not treat missing SYN as an error on mid-session captures.
- [ ] Recorded packet drops, snaplen, mirror setup, and offload config.
- [ ] Did not count duplicate SPAN frames as real retransmissions.
- [ ] Read **TCP seq/ack/len** and distinguished bytes from packets.
- [ ] Evaluated cumulative ACK, SACK, DSACK, and duplicate ACK in context.
- [ ] Distinguished **retransmission**, **fast recovery**, **out-of-order**, and **spurious retransmission**.
- [ ] Avoided declaring real packet loss solely from Wireshark heuristics.
- [ ] Identified RST/FIN direction, time, sequence, and connection state.
- [ ] Separated pre-handshake, mid-session, and post-deadline RSTs.
- [ ] Avoided blaming the server app for RST without corroborating captures/device logs.
- [ ] Checked SYN retries and responses on both client/server before calling connect timeouts a firewall block.
- [ ] Distinguished TCP RTO from HTTP/gRPC request deadlines.
- [ ] Checked DNS, TLS handshake, app queue/DB latency, and proxy timeouts.
- [ ] Checked **ZeroWindow/Window Full** and receiver-side flow control.
- [ ] Checked **path MTU/PMTUD, ICMP PTB, and VPN tunnel overhead** when only large requests fail.
- [ ] Checked asymmetric routing and return path/ECMP.
- [ ] Checked NAT state, idle timeouts, connection pooling, and port reuse.
- [ ] Distinguished HTTP/2 **RST_STREAM**, TLS alerts, and QUIC PTO from TCP RST/RTO.
- [ ] Used matching Wireshark/tshark filters without confusing them with BPF capture filters.
- [ ] For application retries, verified logical operations and idempotency.
- [ ] Correlated logs from firewall/IPS, CNI, mesh, LB, application, and IAM/traces.
- [ ] When evidence was missing, stated **undetermined** and proposed targeted follow-up capture.
- [ ] Applied thresholds/baselines and SLOs rather than treating every retransmission as an incident.
- [ ] Avoided arbitrary production firewall/TLS/MTU edits or disabling security controls.
- [ ] Ran positive/negative regression tests after changes.
- [ ] Avoided fault injection/scanning/packet crafting on unauthorized systems.
- [ ] Protected PCAPs/logs with access control, retention, encryption, and redaction where needed.
- [ ] Report includes timestamps, 5-tuple, capture point, frame refs, provenance, and confidence.
- [ ] Documented owner, incident/change ID, rollback, and post-check.

## 55. Summary

**Retransmission, reset, and timeout** are three distinct phenomena: **TCP retransmission** involves resending byte ranges for loss recovery; **TCP RST** is a signal resetting/rejecting a connection per TCP state; and a **timeout** is a timer expiration in TCP, TLS, a proxy, or an application that may **produce no dedicated packet**. A single failed request can exhibit retransmissions, hit an application deadline, and end with an RST. Therefore, build a **layered causal timeline**.

Reliable PCAP analysis rests on **5-tuple, seq/ack, TCP length, SYN/ACK/FIN/RST, SACK/duplicate ACK, receive window, timing, and capture point**, while accounting for **capture loss, offloads, NAT, proxies, VPNs, MTU, asymmetric routing, TCP streams vs. HTTP/2 streams, and HTTP/3/QUIC**. **Wireshark Expert Information labels are hints**, not final verdicts on where packets dropped or who sent a reset. Only combining **multi-point captures, endpoint TCP metrics, firewall/mesh/proxy logs, and application traces** establishes root cause cleanly.

In the **SECURITY_NETWORK_SECURITY** module, learners achieve mastery when they can **accurately separate transport symptoms from application errors, gather missing evidence at the right place, propose narrow fixes preserving mTLS/firewalls/NetworkPolicy, safeguard PCAP data, and verify outcomes with valid tests**. Success is not finding the most red rows—it is **knowing what actually occurred, what remains unproven, and why the fix fits a secure network**.
