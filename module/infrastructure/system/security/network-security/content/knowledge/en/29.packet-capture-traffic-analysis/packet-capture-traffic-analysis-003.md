# TCP Handshake in Packet Captures: Reading SYN, SYN/ACK, ACK and Pinpointing Connection Failures

## 1. Why Read the TCP Handshake from a Packet Capture?

An application reports *connection timed out*, a VPN connects but cannot reach the database, a load balancer repeatedly marks a backend **unhealthy**, or a firewall logs numerous TCP SYNs without completed sessions. These situations require investigators to understand the **TCP three-way handshake** in **packet captures**, rather than merely inferring from a port in `LISTEN` state or a `connection failed` log line.

With a capture placed at the right location, you can determine **who actively initiated the connection, actual addresses/ports, TCP flags, sequence and acknowledgment numbers, observed latency, TCP options, retransmissions, and RST/ICMP responses**. When a packet is missing, you must evaluate **the capture point, filters, NAT, asymmetric paths, and potential packet loss within the capture tool itself** before concluding the network dropped it.

This topic belongs to the **Packet Capture and Traffic Analysis** chapter of the **SECURITY_NETWORK_SECURITY** module: packet analysis enables evidence-based verification of network segmentation, firewalls, VPNs, IDS/IPS, TLS, DNS, network threat modeling, and secure network architecture. The TCP handshake establishes **transport state**; it does not by itself authenticate users or encrypt application data.

### Learning Objectives

After this lesson, learners will be able to:

1. Accurately describe the core states of **TCP active open** and **passive open**, including SYN, SYN/ACK, and ACK.
2. Read **source/destination IP/port, flags, sequence/acknowledgment numbers, window, and TCP options**, distinguishing absolute from relative numbers.
3. Prove how **SYN and FIN each consume one sequence number**, whereas pure ACK consumes zero sequence space.
4. Use **Wireshark**, **tshark**, and **tcpdump** to isolate a specific TCP flow and distinguish BPF capture filters from display filters.
5. Estimate handshake timing from a capture and recognize the limits of inferring **RTT**.
6. Explain **MSS, Window Scale, SACK Permitted, Timestamps, and ECN** in SYN and SYN/ACK packets.
7. Distinguish **SYN retransmission, TCP RST, silent drop, ICMP reject, backlog pressure, and SYN cookies** via observable and unobservable evidence.
8. Identify how **NAT, proxies, load balancers, TLS termination, asymmetric routing, offloads**, and capture vantage affect analysis.
9. Perform safe labs within controlled scope, build **positive/negative test** matrices, and store evidence with data protection.
10. Write an incident runbook for TCP connect and cybersecurity investigations without overclaiming from a single pcap.

> **Scope and safety:** Examples use documentation IPs `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` and hostnames `*.example.test` per RFC 5737. Capture only on hosts, interfaces, and connections you are authorized to manage/test; do not eavesdrop on others' traffic, send SYN floods, run wide port scans, or disable firewalls/IDS for exercises. When adapting command examples, replace hosts/ports with approved lab endpoints. Pcap files may contain cookies, tokens, internal addresses, and sensitive data even when targeting only handshakes.

## 2. Where Does TCP Sit in the Network Model?

TCP is a **connection-oriented** transport protocol providing an ordered byte stream with acknowledgment, retransmission, and flow control mechanisms. Before most applications exchange data over a standard TCP connection, both ends establish transport state. TCP runs over IP; beneath IP may be Ethernet, Wi-Fi, a VPN tunnel, an overlay, or another medium.

~~~mermaid
flowchart LR
    APP["Application / HTTP or SSH"] --> TCP["TCP transport"]
    TCP --> IP["IPv4 / IPv6"]
    IP --> LINK["Ethernet / Wi-Fi / overlay"]
    CAP["Packet capture at interface"] -. "Observes packet headers and payload if available" .-> LINK
    FW["Firewall / NAT / proxy"] -. "May filter, translate addresses, terminate, or open a new connection" .-> IP
~~~

A TCP flow is typically identified by **protocol, source/destination addresses, and source/destination ports**:

~~~text
TCP/IPv4 flow (client -> server direction):
  Source IP:      192.0.2.10
  Source port:    51514
  Destination IP: 198.51.100.20
  Destination port: 443
  Protocol:       TCP (IP protocol number 6)

Response direction:
  198.51.100.20:443 -> 192.0.2.10:51514
~~~

With IPv6, the same principle applies using two IPv6 addresses. A **5-tuple** helps group packets at an observation point, but **NAT/proxies can alter the tuple** between capture points. Furthermore, the same tuple can be reused over time after a previous connection closes; examine timestamps, SYN sequence numbers, and the TCP lifecycle to tell them apart.

### 2.1. A TCP Handshake Is Not a TLS Handshake

| TCP Handshake | TLS Handshake |
|---|---|
| Creates transport state and synchronizes sequence spaces | Negotiates channel protection and authenticates peers per configuration |
| Observed mainly via SYN, SYN/ACK, ACK | Observed via TLS records or QUIC crypto after/outside TCP depending on protocol |
| Does not verify user/application identity and does not encrypt | Can verify certificate/hostname, exchange keys, and protect data |
| Can complete even if the application returns HTTP 403/500 | Can fail even when the TCP connection succeeded |
| TCP SYN can carry TCP options | TLS ClientHello resides inside the byte stream after TCP is established in standard TLS-over-TCP |

**A successful TCP connect does not prove HTTPS, SSH login, VPN application access, or authorization to use the service succeeded.** With HTTP/3, **QUIC runs over UDP**, so there is no TCP three-way handshake for the HTTP/3 connection itself.

## 3. Three-Way Handshake: SYN → SYN/ACK → ACK

Suppose client `192.0.2.10:51514` actively connects to server `198.51.100.20:443`:

~~~mermaid
sequenceDiagram
    participant C as Client 192.0.2.10:51514
    participant S as Server 198.51.100.20:443
    C->>S: SYN, seq=x, ACK flag=0
    S-->>C: SYN,ACK, seq=y, ack=x+1
    C->>S: ACK, seq=x+1, ack=y+1
    Note over C,S: Connection established on both sides per TCP state
    C->>S: Application data / TLS ClientHello may follow
~~~

### 3.1. Packet 1 — Client Sends SYN

The client wants to initiate a connection, so it sets the **SYN flag** and selects an **Initial Sequence Number (ISN)**, e.g., `x=1000`. The SYN may carry options for MSS, window scaling, SACK permitted, and timestamps. SYN typically carries no application data in standard TCP.

~~~text
192.0.2.10:51514 -> 198.51.100.20:443
Flags: [S]
Seq: 1000  (absolute, example)
Ack: invalid because ACK flag is not set
TCP payload length: 0
~~~

The client machine usually transitions from `CLOSED` to `SYN-SENT`. Seeing a SYN in a client-side pcap **does not prove the server received it**.

### 3.2. Packet 2 — Server Replies SYN/ACK

If the path to the server and policies permit, the TCP listener can reply:

~~~text
198.51.100.20:443 -> 192.0.2.10:51514
Flags: [S.]
Seq: 7000 (server ISN y)
Ack: 1001 (= client ISN + 1)
TCP payload length: 0
~~~

The server both **synchronizes its own sequence space** with SYN and acknowledges the client's SYN. In a normal passive open, the server enters `SYN-RECEIVED` and awaits a valid ACK; specific implementations may use SYN cookies, offloads, or different state handling.

### 3.3. Packet 3 — Client ACKs the Server's SYN

~~~text
192.0.2.10:51514 -> 198.51.100.20:443
Flags: [.]
Seq: 1001
Ack: 7001 (= server ISN + 1)
TCP payload length: 0
~~~

The final ACK confirms the server's ISN. The client can consider the connection established upon receiving a valid SYN/ACK and sending ACK; the server considers it complete upon receiving the matching ACK per the TCP state machine, aside from special mechanisms. Hence, seeing ACK emitted in a **client** capture does not prove that ACK reached the server.

### 3.4. SYN Consumes One Sequence Number

In TCP sequence space, **SYN and FIN each occupy one sequence number**; application payload occupies sequence numbers equal to the **number of data bytes**. A pure ACK consumes zero sequence numbers. Simple formula for a standard segment:

\[
\mathrm{next\ seq}=\mathrm{seq}
+\mathrm{payload\ bytes}
+I_{\mathrm{SYN}}
+I_{\mathrm{FIN}}
\]

Where each SYN/FIN indicator equals 1 if the flag is present and 0 otherwise. TCP sequence numbers are **32-bit and wrap around**; simple arithmetic must account for modulo \(2^{32}\) when analyzing long connections or values near the limit.

### 3.5. A Normal Handshake Says Nothing About Application Data

After the three steps, the client may send a TLS ClientHello, SSH version exchange, or plaintext HTTP request depending on the service. A listening TCP port may complete the handshake while the **application process immediately fails**, authentication fails, or a proxy returns an upstream error. Always inspect packets **after the final ACK** and corresponding logs when investigating service health.

## 4. Reading a Standard Packet Trace

Below is a **simulated `tcpdump`-style output** with TCP options omitted to highlight flags and sequence/ack numbers:

~~~text
12:00:00.000000 IP 192.0.2.10.51514 > 198.51.100.20.443:
  Flags [S], seq 1000, win 64240, length 0
12:00:00.025000 IP 198.51.100.20.443 > 192.0.2.10.51514:
  Flags [S.], seq 7000, ack 1001, win 65160, length 0
12:00:00.025500 IP 192.0.2.10.51514 > 198.51.100.20.443:
  Flags [.], ack 7001, win 502, length 0
~~~

**Important note:** the final ACK line in real captures may include `seq` or have it omitted by the formatter depending on verbosity and whether `tcpdump` displays **relative sequence numbers**. The snippet above illustrates syntax, **not an actual executed log**. `win` numbers only have exact meaning when window scale negotiation and formatter settings are known; you cannot compare `win 502` and `win 64240` as the same *effective window* unit without context.

### 4.1. Packet-by-Packet Interpretation Table

| # | Source → destination | TCP flags | Absolute Seq | Absolute Ack | Meaning |
|---|---|---|---:|---:|---|
| 1 | Client:51514 → Server:443 | SYN | 1000 | Invalid | Requests connection open |
| 2 | Server:443 → Client:51514 | SYN, ACK | 7000 | 1001 | Acknowledges client SYN, announces server ISN |
| 3 | Client:51514 → Server:443 | ACK | 1001 | 7001 | Acknowledges server SYN |

### 4.2. Common TCP Flags

| `tcpdump` Symbol | Flag | Basic Meaning |
|---|---|---|
| `S` | SYN | Synchronizes sequence numbers, proposes connection |
| `.` | ACK | Acknowledgment number field is valid |
| `F` | FIN | Sender has no more data to send past the FIN position |
| `R` | RST | Resets/aborts connection or rejects a segment per state |
| `P` | PSH | Hints to push buffered data to the receiving application |
| `U` | URG | Urgent pointer is significant when used |
| `E` | ECE | ECN-related when negotiated/used |
| `W` | CWR | Congestion Window Reduced, ECN-related |

A single segment **can carry multiple flags simultaneously**. For example, `[S.]` is SYN+ACK; `[P.]` is PSH+ACK; `[R.]` is RST+ACK. Never infer TCP state from **a single** flag without examining sequence, ack, flow, and direction.

### 4.3. `length 0` Is Common During Handshakes

In standard TCP, SYN, SYN/ACK, and the completing ACK typically have `TCP payload length = 0`; options live in the **TCP header** and do not increase TCP data length. **TCP Fast Open** and certain special cases can place data inside SYN; do not assert that every SYN must have zero payload. Additionally, packets may be truncated by capture `snaplen`, leaving data/options incomplete.

## 5. Sequence and Acknowledgment Numbers: Absolute, Relative, and Wraparound

The **Sequence Number** in the TCP header is the sequence number of the first byte of segment data (or ISN on SYN). When the ACK flag is set, the **Acknowledgment Number** indicates the **next byte expected** from the peer, meaning the receiver confirms contiguous receipt of all bytes prior to that ack value under TCP semantics.

### 5.1. Absolute Sequence Numbers

On the wire, the TCP header holds 32-bit numbers. For example:

~~~text
Client SYN absolute seq = 3,200,000,000
Server SYN/ACK absolute ack = 3,200,000,001
~~~

ISNs are chosen to protect connection correctness and reduce sequence collisions across incarnations; **do not infer ISNs sequentially per connection or purely by wall-clock time in manual examples**.

### 5.2. Relative Sequence Numbers in Wireshark

Wireshark commonly enables **Relative sequence numbers**, displaying values relative to each direction's ISN for readability:

~~~text
Frame 1  Client -> Server SYN      Seq=0       Len=0
Frame 2  Server -> Client SYN,ACK  Seq=0 Ack=1 Len=0
Frame 3  Client -> Server ACK      Seq=1 Ack=1 Len=0
Frame 4  Client -> Server data     Seq=1       Len=120
Frame 5  Server -> Client ACK      Ack=121
~~~

On line 5, `Ack=121` is the **client-side relative number**, because the client used one sequence number for SYN and sent 120 data bytes from relative `Seq=1` through `120`; the next expected byte is `121`. Wireshark can show the raw sequence underneath in the header tree, or you can disable relative sequence display in preferences.

**Do not confuse relative `Seq=0` with an actual ISN=0 on the wire.** When comparing pcaps across two locations, use raw absolute numbers, TCP stream mapping, timestamps, and 5-tuples accounting for NAT.

### 5.3. ACK Is Cumulative Acknowledgment

TCP ACK is normally **cumulative**: `Ack=N` confirms contiguous receipt of all bytes prior to N, not just the most recent individual packet. With SACK negotiated, the TCP receiver can also report **out-of-order byte blocks** alongside the cumulative ACK, helping the sender retransmit more accurately.

### 5.4. ACK Number Is Only Valid When the ACK Flag Is Set

In the initial SYN, an acknowledgment number field still occupies bits in the TCP header, yet **is not used as an acknowledgment** because the ACK flag is unset. Avoid interpreting the raw ACK number value on a segment without the ACK flag as a peer response.

### 5.5. Data on the Final ACK Packet

The handshake-completing ACK is usually empty, but TCP allows accompanying data when state and implementation permit. Therefore, filtering strictly for **`tcp.len == 0`** can miss a final ACK carrying data in specific cases; inspect flags/seq/ack and state rather than relying on a rigid three-empty-packet template.

## 6. TCP States During and After the Handshake

TCP maintains a **state machine** on each endpoint, while a pcap file is only packet evidence at one observation point. A packet capture is not always enough to deduce the exact kernel state on both hosts.

| State | Typical Location | Meaning |
|---|---|---|
| `LISTEN` | Server before connection | Waiting for connection requests on a configured local address/port |
| `SYN-SENT` | Client after sending SYN | Waiting for SYN/ACK or simultaneous open |
| `SYN-RECEIVED` | Server after receiving SYN and sending SYN/ACK | Waiting for acknowledgment of its SYN; implementations may use SYN cookies |
| `ESTABLISHED` | Both ends after valid handshake | Byte stream can be exchanged per TCP |
| `FIN-WAIT-*`, `CLOSE-WAIT`, `LAST-ACK` | Orderly close phase | Usually involves FIN/ACK, **distinct from connection open handshake** |
| `TIME-WAIT` | An endpoint after closing per TCP conditions | Helps handle old segments and connection teardown edge cases |
| `CLOSED` | No active connection state | May accept a valid SYN to start a new session |

### 6.1. Difference Between Active Open and Passive Open

In the typical model, **the client performs an active open** (sends SYN) and the server performs a **passive open** (LISTEN). However, peer-to-peer applications or special scenarios can trigger a **simultaneous open**: both peers actively send SYN and then exchange SYN/ACK per the TCP state machine. **Do not treat the 3-packet pattern as the sole valid TCP connection sequence.**

### 6.2. `accept()` and the Server-Side Handshake

A server application typically calls `listen()` and then `accept()` to obtain connections completed by the TCP stack. SYN/ACK packets may be generated by the kernel before the application process pops the established socket. A server with stalled application threads or an overloaded accept queue can exhibit differing TCP behavior depending on implementation/backlog; **do not conclude the application processed the request just because SYN/ACK was sent**.

### 6.3. Half-Open Does Not Always Mean an Attack

In the context of a SYN backlog, a connection in `SYN-RECEIVED` **that has not yet received the final ACK** is often called half-open. It can arise from flaky networks, packet loss, a disconnected peer, firewall state, or malicious traffic. Examine **SYN/ACK/ACK ratios against baseline, backlog metrics, source identity/network, and service impact** before classifying it as a SYN flood.

### 6.4. Final ACK Does Not Reach the Server

~~~mermaid
sequenceDiagram
    participant C as Client
    participant F as Firewall / network
    participant S as Server
    C->>F: SYN
    F->>S: SYN
    S-->>F: SYN/ACK
    F-->>C: SYN/ACK
    C->>F: Final ACK
    Note over F,S: ACK may be dropped further along the path
    S-->>F: SYN/ACK retransmission on timeout if needed
    F-->>C: SYN/ACK again
~~~

On the client, you may see **ACK transmitted** while the server keeps **retransmitting SYN/ACK**. This is a clue that the server has not completed its progression as expected; however, it could also stem from missing capture packets, duplicates, offload state, or a retransmission emitted before the ACK was processed. Correlate **both sides and timestamps**.

## 7. TCP Options in SYN and SYN/ACK

SYN packets carry substantial negotiation metadata. Analysts should not stop at the three flags; **TCP options affect performance, flow control, and how subsequent packets are interpreted**.

### 7.1. Example Options

~~~text
Client SYN:
  MSS 1460
  SACK permitted
  Timestamp TSval=100000 TSecr=0
  Window Scale=7

Server SYN/ACK:
  MSS 1380
  SACK permitted
  Timestamp TSval=600000 TSecr=100000
  Window Scale=8
~~~

These values are **illustrative**, not real host output. Syntax and option ordering in traces depend on OS, TCP stack, and formatter.

### 7.2. MSS — Maximum Segment Size

The **MSS option** in SYN/SYN/ACK announces the **maximum TCP data payload size per segment that the option sender is willing to receive**, not the link MTU and excluding TCP/IP headers.

On an IPv4 path without IP/TCP options, a 1500-byte MTU commonly yields **MSS 1460** due to a 20 B IPv4 header + 20 B TCP header. In practice, **IPv6, VPN/tunnel encapsulation, TCP options, and path MTU** can change this figure. If a tunnel adds overhead without MSS clamping or PMTUD fails, a TCP handshake can succeed while **large payloads stall**.

**MSS is unidirectional**: the server sends MSS in SYN/ACK to state the size it can receive, and the client sends MSS in SYN to state the size the client can receive. Do not assume both peers use the same MSS based on one SYN.

### 7.3. Window Scale

The TCP header has a **16-bit advertised Window** field. The **Window Scale option** is negotiated in SYN/SYN/ACK to permit effective receive windows larger than 65,535 bytes on supporting connections. A peer's declared scale factor applies to **window values advertised by that peer** after the handshake per standard; **do not arbitrarily multiply the raw window in SYN by the scale factor**.

Example:

~~~text
Server SYN/ACK announces Window Scale=8
Later server ACK advertises raw window=512
Effective advertised receive window (illustrative) = 512 * 2^8
                                               = 131072 bytes
~~~

Accurate interpretation requires inspecting SYN negotiation in both directions, Wireshark's `Calculated window size`, window scaling settings, and whether the capture includes the full handshake. If a pcap starts mid-flow, the analyzer may not know the scale factor.

### 7.4. SACK Permitted and SACK Blocks

**SACK Permitted** in SYN indicates an endpoint supports **Selective Acknowledgment**. When both peers negotiate it properly, subsequent ACKs can carry **SACK blocks**, specifying out-of-order byte ranges received. Do not confuse **SACK Permitted** in the handshake with **SACK blocks** appearing during data transfer.

SACK helps the sender recover from packet loss more efficiently in many cases, yet merely observing the SACK option does not prove **loss has occurred**. Inspect ACKs, sequence gaps, retransmissions, and the network path.

### 7.5. TCP Timestamps

The **Timestamp option** generally includes `TSval` (sender's timestamp value) and `TSecr` (peer echo per TCP semantics). It supports RTT measurement and Protection Against Wrapped Sequences (PAWS) per RFC 7323. Do not treat `TSval` as a UTC wall clock or assume 1-millisecond units: tick granularity depends on implementation.

A SYN may have `TSecr=0` and SYN/ACK echo the client's `TSval` in `TSecr`, but inspect the actual negotiated TCP options and session. TCP timestamps differ from **capture timestamps recorded by pcap/OS**.

### 7.6. ECN and Other Features

If **Explicit Congestion Notification (ECN)** is used, ECE/CWR flags and IP ECN bits negotiate/signal congestion per TCP rules. **Do not infer active congestion merely because SYN carries ECN-setup flags.** Some implementations use the TCP Fast Open option; if application data appears in SYN, inspect capabilities, cookies, and state rather than discarding packets via a "every SYN has length 0" assumption.

### 7.7. Summary Table of TCP SYN Options

| Option | Typically Appears In | Indicates | Does Not Prove on Its Own |
|---|---|---|---|
| MSS | SYN, SYN/ACK | Receive segment data limit | Actual end-to-end path MTU |
| Window Scale | SYN, SYN/ACK | Capability to scale advertised receive window | Actual throughput or send congestion window |
| SACK Permitted | SYN, SYN/ACK | Agreement to support selective ACKs | Packet loss has occurred |
| Timestamp | SYN, SYN/ACK and later segments if negotiated | Echo/PAWS/RTT support | Unix time or exact latency without context |
| TCP Fast Open | SYN and supporting cases | Capability to send early data | That every app/path supports it |
| ECN signaling | TCP flags and IP bits | Agreement to use ECN | Active congestion during the handshake |

## 8. Where to Capture? Choose the Observation Point Before Choosing a Filter

Capturing at the client, firewall, SPAN port, server host, or proxy can yield **different pictures of the same request**:

~~~mermaid
flowchart LR
    C["Client host"] --> R["Router / VPN"]
    R --> FW["Stateful firewall / NAT"]
    FW --> LB["Load balancer / proxy"]
    LB --> S["Backend server"]
    PC["Capture C"] -. "Pre-NAT packets" .-> C
    PF["Capture F"] -. "Outside/inside firewall" .-> FW
    PL["Capture L"] -. "Frontend or upstream proxy" .-> LB
    PS["Capture S"] -. "Packets received by server host" .-> S
~~~

### 8.1. Questions to Answer Before Capturing

1. **Who are the actual protocol client and server at the measurement point?** A proxy can become a new client toward the backend.
2. Which **interface** is captured, pre/post-NAT, inside a namespace/Pod or on the node host?
3. Are **both directions** of a flow visible? Is there asymmetric routing/ECMP?
4. Does VPN/overlay/encapsulation make observed packets **outer tunnels** instead of inner TCP?
5. Do **NIC offloads, GRO/LRO/TSO/GSO, or checksum offloads** make packets look different from on-wire frames?
6. Are clocks across two devices sufficiently synchronized to compare timestamps?
7. Are there **snaplen truncation, capture drops, sampling, or mirror port oversubscription**?
8. Does the data contain PII or secrets requiring protection?

### 8.2. SPAN/Mirror Does Not Guarantee Every Packet

Switch SPAN or cloud traffic mirroring can be capacity-constrained, dropping packets due to oversubscription, sampling, or buffer exhaustion. A device may mirror **one direction**, strip original link-layer headers, or create duplicates. Never infer "the server did not send SYN/ACK" merely because a mirror capture missed it.

### 8.3. Asymmetric Routing

In asymmetric routing, **client→server SYN** traverses firewall A while **server→client SYN/ACK** traverses firewall B. Capturing on A may see only one direction. A stateful firewall without shared session state may drop return traffic, yet you must verify **effective routes, firewall rules/logs, and flow directions**; a one-way pcap alone is inconclusive.

### 8.4. NAT and 5-Tuple Translation

For example, SNAT can transform:

~~~text
Before SNAT:
  192.0.2.10:51514 -> 198.51.100.20:443

After SNAT (illustrative):
  203.0.113.10:62001 -> 198.51.100.20:443

Return packet observed at server:
  198.51.100.20:443 -> 203.0.113.10:62001
~~~

To match pcaps across both sides of NAT, use **NAT translation/session table logs with timestamps** and sequence/ack progression rather than grepping for the original client IP. When a proxy **terminates and opens a new TCP connection**, ISNs, ports, and timings can be completely different, so do not join the two legs as a single handshake.

## 9. Preparing Safe Packet Captures with tcpdump

`tcpdump` uses **capture filters** typically written in Berkeley Packet Filter (BPF) syntax; this filter decides which packets are accepted/recorded at capture time, unlike Wireshark display filters.

### 9.1. Confirm the Right Interface and Target

~~~bash
# Read-only on an authorized Linux host.
ip -br address
ip route get 198.51.100.20

# List interfaces to pick the right capture device;
# viewing interfaces may require privileges depending on OS.
tcpdump -D
~~~

`ip route get` shows the expected route/source IP on that host, but does not prove **firewall or return path** behavior. Use real lab endpoints when testing; IPs in examples are documentation addresses.

### 9.2. Filtering Tightly for a Single Test TCP Connection

~~~bash
# On an authorized host; substitute lab IP/port/interface.
# -nn: disable name resolution; -i: interface; -s 96: capture 96 bytes/packet;
# -c 20: cap packet count so command terminates; -w: write pcap.
sudo tcpdump -i eth0 -nn -s 96 -c 20 \
  -w /tmp/tcp-handshake-lab.pcap \
  'tcp and host 198.51.100.20 and port 443'
~~~

**This is a capture command**, not a purely passive read-only command: it writes a file and accesses packet data. Run only when authorized on that interface/traffic. `-s 96` reduces recorded payload **but does not guarantee excluding all sensitive payload or metadata**; TCP headers with many options vary in length and partial application data may still be captured. Analyzing TLS or full options may require a larger snaplen paired with stricter data-handling controls.

Do not assume `/tmp` is secure forensic storage. In real incidents, use restricted-access directories with policy-compliant encryption and retention; `/tmp/...` is solely a controlled personal lab example.

### 9.3. Reading a Captured Pcap Without Live Listening

~~~bash
# Read-only on an authorized pcap file.
tcpdump -nn -tttt -r /tmp/tcp-handshake-lab.pcap \
  'tcp and host 198.51.100.20 and port 443'
~~~

`-r` reads a pcap; analyzing the file can still expose addresses/ports and payloads if verbose/hex dumps are enabled, so do not paste output carelessly into chats/tickets. `-tttt` prints timestamps in tcpdump/host format; record the **timezone** when comparing logs across sources.

### 9.4. Viewing Only SYN-Related Packets with BPF

~~~bash
# SYN bit set: includes SYN and SYN/ACK.
sudo tcpdump -i eth0 -nn -c 30 \
  'tcp and host 198.51.100.20 and (tcp[13] & 2 != 0)'

# Only SYN with SYN=1, ACK=0; excludes SYN/ACK.
sudo tcpdump -i eth0 -nn -c 30 \
  'tcp and host 198.51.100.20 and (tcp[13] & 18 = 2)'
~~~

In the TCP header, the flags byte is at offset 13: SYN bit `0x02`, ACK bit `0x10`; mask `0x12` (18 decimal) isolates **SYN without ACK**. This is BPF capture filter syntax, **not a Wireshark display filter**. With encapsulation, IPv6 extension headers, offloads, or special paths, offset assumptions/filter behavior must be verified on real interfaces; prefer standard BPF primitives and validate with a sample capture.

### 9.5. Do Not Capture Only SYN When Proving Handshake Completion

A filter keeping only SYN/SYNACK **discards the final ACK** (a pure ACK lacks the SYN bit), making the analyst think the third packet is missing. When proving all three steps, filter by **host/port/5-tuple** to capture response packets too, or capture slightly broader within authorization and narrow down via display filters during analysis.

### 9.6. Packet Drop Counters in tcpdump Itself

When `tcpdump` exits, it typically reports packets captured, received by filter, and dropped by kernel (as supported by the platform). **Capture drops ≠ network packet drops.** If the capture process drops packets due to buffer/CPU pressure, the pcap may lack ACK/SYNACK even though the network delivered them. Some platforms do not report all counters accurately, so a `0` must also be interpreted per implementation.

## 10. Wireshark: Finding a TCP Stream and Inspecting SYN/ACK Visually

**Wireshark** lets you inspect individual frames, dissect headers, follow a TCP stream, and review **Expert Information**. For safe analysis, open **authorized files**; avoid running live captures on unauthorized interfaces.

### 10.1. Useful Display Filters

~~~wireshark
# Only frames dissected as TCP.
tcp

# SYN bit set (includes SYN/ACK):
tcp.flags.syn == 1

# Initial SYN (SYN=1 and ACK=0):
tcp.flags.syn == 1 && tcp.flags.ack == 0

# SYN/ACK:
tcp.flags.syn == 1 && tcp.flags.ack == 1

# RST:
tcp.flags.reset == 1

# A Wireshark-assigned TCP stream in the file:
tcp.stream == 3

# Specific IPv4 source/destination address and port:
ip.addr == 198.51.100.20 && tcp.port == 443
~~~

These are **Wireshark display filter syntax** expressions meant to be used **one expression at a time**, not pasted together as a script file. `tcp.stream` is a **local analyzer index within the file/session**, not a network-wide identifier, and can change if files are filtered, merged, or reordered.

### 10.2. Steps to Analyze the Three Packets

1. Open an authorized pcap and select a packet matching `tcp.flags.syn == 1 && tcp.flags.ack == 0`.
2. Check **Ethernet/IP source-destination, source/destination ports**, and timestamp.
3. Right-click **Follow → TCP Stream** or filter `tcp.stream == N` to isolate that connection in the file.
4. Under **Transmission Control Protocol**, inspect flags, raw/relative Seq, Ack, `TCP Len`, Window, and options.
5. Locate the reverse SYN/ACK and check that Ack equals `client ISN + 1`.
6. Locate the subsequent ACK from the client and check that Ack equals `server ISN + 1`.
7. Check when application data begins and whether RST/retransmissions occur; note capture point and timing.
8. If a packet is missing, inspect **Expert Info, TCP analysis flags, and capture statistics** as hints rather than absolute verdicts.

### 10.3. Display Fields and Protocol Layers

| Wireshark Field / Concept | Used For | Limitations |
|---|---|---|
| `tcp.flags.syn` / `.ack` | SYN and SYN/ACK packets | Flags represent only a single segment |
| `tcp.seq` / `tcp.ack` | Seq/Ack per relative display preference | May differ from raw header values |
| `tcp.seq_raw` / `tcp.ack_raw` | Raw 32-bit values when field exists in version | Verify field availability per version |
| `tcp.len` | TCP segment payload data length | Differs from frame length; affected by offload/snaplen |
| `tcp.options.mss_val` | MSS option if present | Not full path MTU |
| `tcp.options.wscale.shift` | Window scale option per dissector | Often missing if capture starts mid-session |
| `tcp.analysis.retransmission` | Analyzer-flagged retransmission | Heuristic can misfire when capture misses packets |
| `tcp.analysis.duplicate_ack` | Analyzer-flagged duplicate ACK | Not standalone proof of link fault |
| `frame.time_relative` | Relative time from start of capture | Not the flow's RTT |
| `tcp.stream` | Groups packets into a stream | Index meaningful only within file/analyzer |

### 10.4. Follow TCP Stream Can Expose Plaintext

**Follow TCP Stream** reconstructs application bytes. With SSH/TLS, payloads are normally encrypted after the security handshake; however, **SNI, certificate metadata, and endpoint addresses** may still be exposed depending on protocol, while plaintext HTTP/legacy protocols can expose **cookies, credentials, and tokens**. Open/share only when needed and enforce data protection policies.

## 11. tshark: Extracting Handshakes from Pcap via CLI

`tshark` is the CLI tool in the Wireshark ecosystem using the same dissectors and display filters. It is useful for **tabulating TCP fields** without launching the GUI.

### 11.1. Display Only TCP SYN/SYNACK in a Pcap

~~~bash
# Read existing file, no live capture.
tshark -r /tmp/tcp-handshake-lab.pcap \
  -Y 'tcp.flags.syn == 1' \
  -T fields \
  -e frame.number \
  -e frame.time_epoch \
  -e ip.src \
  -e tcp.srcport \
  -e ip.dst \
  -e tcp.dstport \
  -e tcp.flags \
  -e tcp.seq \
  -e tcp.ack
~~~

`-r` reads the pcap, `-Y` applies a **display filter**, and `-T fields` outputs selected fields. If the file contains IPv6 packets, also include **`ipv6.src`, `ipv6.dst`** or handle both address families. To compare raw values, select supported raw fields such as `tcp.seq_raw` and `tcp.ack_raw` for your TShark version.

### 11.2. Filter a Complete Single Stream

~~~bash
# Stream number 3 is an example; obtain from the analyzed pcap.
tshark -r /tmp/tcp-handshake-lab.pcap \
  -Y 'tcp.stream == 3' \
  -T fields \
  -e frame.number \
  -e frame.time_relative \
  -e ip.src \
  -e ip.dst \
  -e tcp.flags.str \
  -e tcp.seq \
  -e tcp.ack \
  -e tcp.len
~~~

Depending on the dissector version, `tcp.flags.str` may not exist or may format differently. If a field is unavailable, inspect the field list of your **installed version** and replace it with `tcp.flags` or boolean flags. Never rely on unverified field names for production parsers.

### 11.3. Comparing Capture Filters and Display Filters

| Task | tcpdump/libpcap BPF | Wireshark/tshark Display |
|---|---|---|
| Only TCP to host | `tcp and host 198.51.100.20` | `tcp && ip.addr == 198.51.100.20` |
| Initial SYN | `tcp[13] & 18 = 2` in suitable expression | `tcp.flags.syn == 1 && tcp.flags.ack == 0` |
| SYN/ACK | Bitmask with SYN+ACK | `tcp.flags.syn == 1 && tcp.flags.ack == 1` |
| TCP stream index | No local dissector stream index | `tcp.stream == N` |
| TCP retransmission heuristic | Cannot determine from static BPF alone | `tcp.analysis.retransmission` if flagged by analyzer |

**BPF** runs in the capture path to reduce recorded packets. **Display filters** run after packets are captured and can leverage **stateful/analyzer-derived fields** like stream index and retransmission heuristics. If you captured only SYN with BPF, a display filter cannot "recover" the discarded final ACK.

### 11.4. Exporting Results Safely

When attaching a summary table to a ticket, include only **frame number, relative time, anonymized endpoints/ports, flags, seq/ack, necessary TCP options, and confidence-bounded conclusions**. Do not export full payloads, DNS user info, or session tokens. When preserving originals, record checksums/file metadata under authorized forensic procedures; **never edit an original pcap and claim it remains raw evidence**.

## 12. Measuring TCP Handshake Timing and Limits of Inferring RTT

Three packets in a capture carry timestamps:

~~~text
Frame 1: t1=12:00:00.000  Client -> Server  SYN
Frame 2: t2=12:00:00.025  Server -> Client  SYN/ACK
Frame 3: t3=12:00:00.026  Client -> Server  ACK
~~~

If captured on the **client host**, an observed estimate is:

\[
\Delta t_{\mathrm{SYN\rightarrow SYNACK}}=t_2-t_1=25\ \mathrm{ms}.
\]

This often approximates one **handshake round trip** from client to server and back, plus hop processing/queueing and capture timestamp behavior. **Do not assume this is pure link RTT**: the server may delay replying SYN/ACK, SYN/ACK may originate from a proxy/SYN proxy, and packet timestamping may exhibit jitter.

### 12.1. What About the Final ACK?

At the client, \(t_3-t_2=1\) ms primarily reflects immediate client/capture-path processing, not the network path. Likewise, \(t_3-t_1=26\) ms does not prove the final ACK reached the server. Determining **when the server received ACK** requires server-side observation/telemetry with synchronized clocks or server-local measurement.

### 12.2. Capturing at the Server

A server-side capture measures from **SYN receipt** to **final ACK receipt**, encompassing server SYN/ACK generation time and the response's round trip via the client—a different metric from client-side \(t_2-t_1\). Avoid comparing numbers from two vantages as identical latency metrics without stating the reference points.

### 12.3. Separating DNS, TCP, TLS, and Application Latency

~~~text
Client application timer
| DNS | TCP SYN/SYNACK/ACK | TLS handshake | HTTP request/response |

tcpdump:
  sees TCP flags and potentially TLS records/metadata

curl timing:
  reports elapsed milestones per curl's measurement model

application trace:
  shows backend handler/dependency spans
~~~

**TCP handshake latency is only one component**, and occurs only when opening a new connection. With HTTP keep-alive/HTTP2 multiplexing, many requests share one connection; with HTTP/3, QUIC uses no TCP handshake. When connection pooling is active, comparing "total request time" against a TCP SYN latency on an older connection targets the wrong object.

### 12.4. How Retransmissions Inflate Timing

~~~text
t0      SYN #1
t0+RTO  SYN retransmission #2 (if TCP timer/logic retransmits)
t0+...  SYN/ACK received
t0+...  ACK completes
~~~

If the first packet is lost, SYN is retransmitted per the TCP stack's retransmission timeout and backoff logic. Retry intervals **are not necessarily fixed or identical across all OSes**. If capture starts mid-process, the first visible segment might already be a retransmission. Do not infer root cause from time gaps without capture completeness and endpoint telemetry.

### 12.5. Measuring Delay Across Two Capture Points

To prove a packet was held up at a firewall/IPS, capture on **both sides of the device** with:

- Matching TCP flow mappings (accounting for NAT translation).
- Timestamping/clock sync precise enough for the target measurement.
- Packet signatures: ports, sequence, options, IP ID where applicable, and authorized payload hashes.
- Packet capture drop statistics.
- Device evidence: queues, policy, CPU, session state.

When clocks are unsynchronized, comparing absolute timestamps can yield **negative** or artificially large latencies. Two unsynchronized pcaps cannot reliably compute one-way delay.

## 13. Observable Handshake Failure Patterns

There is no single flawless "error map" from packet flags: a firewall may actively reject or silently drop; a client may stop retrying; a server may send RST; a proxy may reply SYN/ACK even when the backend is down. Below are **common patterns**, not mandatory conclusions.

### 13.1. Repeated SYN Only, No SYN/ACK Seen

~~~text
Client -> Server  SYN seq=1000
Client -> Server  SYN seq=1000   (after a wait)
Client -> Server  SYN seq=1000   (after another wait)
... client connect timeout
~~~

**Hypotheses:** outbound SYN dropped, return SYN/ACK dropped, server not receiving or not replying, one-way capture, broken NAT state/route, host/network unreachable, or SYN backlog pressure. A client-side pcap **cannot identify the dropping hop**. You need server/intermediary captures, firewall logs, and route evidence.

### 13.2. SYN → RST,ACK

~~~text
Client -> Server  SYN seq=1000
Server -> Client  RST,ACK ack=1001
~~~

**Hypotheses:** no process listening on port, TCP stack rejects request, firewall/policy active reject, or a middlebox spoofing/generating RST. **An RST carrying the server's source IP does not prove the application server generated it**; NATs, firewalls, and proxies can reply on its behalf.

### 13.3. SYN → ICMP Unreachable / Administratively Prohibited

~~~text
Client -> Server  TCP SYN
Router/firewall -> Client  ICMP destination unreachable (type/code depends on IPv4/IPv6)
~~~

This may be a route reject, firewall ACL, or network control. Read the **ICMP type/code, quoted IP header, and router source** per protocol. **Do not automatically conclude all ICMP unreachables stem from firewall policy**, nor treat missing ICMP as proof of a DROP (ICMP may be rate-limited or blocked).

### 13.4. SYN/ACK Seen at Server, Not Seen at Client

~~~mermaid
sequenceDiagram
    participant C as Client
    participant F as Return-path device
    participant S as Server
    C->>F: SYN
    F->>S: SYN
    S-->>F: SYN/ACK
    Note over F,C: Return path/ACL/NAT/routing must be verified
    C->>C: Timeout / SYN retransmission
~~~

If a server-side capture shows **SYN/ACK emitted**, while the client does not see it **arrive**, prioritize checking **return routes, policy state, NAT, tunnel/MTU, packet capture completeness, and middleboxes**. Only attribute the drop to a specific device when logs/packet evidence exist at that hop.

### 13.5. Client Sees SYN/ACK and Sends ACK, Server Keeps Resending SYN/ACK

Suggests the **final ACK did not arrive or was not accepted at the server**, or that the captures do not represent the same flow/path/clock. Correlate client ACK against server ISN, NAT translated tuple, stateful firewall path, and server-side ACK capture before assigning blame.

### 13.6. Handshake Completes, Immediate RST Follows

~~~text
SYN -> SYN/ACK -> ACK -> TLS ClientHello / application bytes -> RST
~~~

The fault likely lies in **the application, TLS policy, proxy reset, idle/session rules, or upstream services**, not necessarily in the TCP 3-way handshake. Check who sent RST, seq/ack, payload length, proxy logs, server app logs, and TLS termination point. An RST after app data can also reflect a peer timeout/abort.

### 13.7. SYN/ACK Retransmissions Do Not Equal a SYN Flood

A server may retransmit SYN/ACK because ACK was lost in transit, the client died, the return path dropped it, or the server is overloaded. Examine **source distribution, rate per second, unique tuples, backlog, SYN cookie counters, and legitimate client experience** before suspecting a SYN flood.

### 13.8. Pattern Comparison Table

| Pattern at Stated Vantage | What to Verify | What Not to Conclude Immediately |
|---|---|---|
| Client sees repeated SYN | Outbound/return path, server listener, capture scope | Firewall definitely drops SYN |
| Client sees immediate RST | RST origin, port listener, reject policy | Server has a vulnerability |
| Server sees SYN, sends no SYN/ACK | Host policy, TCP stack, backlog, interface drops | Network definitely blocks return |
| Server sends SYN/ACK, client doesn't get it | Reverse path, NAT, stateful firewall, SPAN completeness | Server application is broken |
| Client sends ACK, server keeps retrying SYN/ACK | ACK path, tuple, server state, capture gaps | Client is established on both sides |
| SYNs spike, completed handshakes drop | Load/backlog, source distribution, bot/attack evidence | Definitely an attack |
| Three-way succeeds, TLS fails | Certificate/SNI/trust/handshake/inspection | TCP handshake failed |
| TCP OK, HTTP 503 | Backend/ingress/upstream/application health | IP connectivity blocked |

## 14. Firewalls, IDS/IPS, NetworkPolicy, and TCP State

In a **stateful firewall**, allowing an initial SYN creates state for return packets, after which `SYN/ACK` and `ACK` must match flow/state per policy and implementation. **Not all firewalls track TCP state identically**: TCP sequence validation, SYN proxy, loose/asymmetric modes, conntrack, offloading, timeouts, and reset actions vary.

### 14.1. NetworkPolicy in Kubernetes

An L3/L4 `NetworkPolicy` can allow Pod A to reach Pod B by selector/port while blocking other sources, provided **the CNI actually enforces it**. A capture from Pod A showing outgoing SYN without SYN/ACK does not prove a CNI drop; use a **positive control to the same destination, CNI flow logs/metrics, and inspect both egress and ingress policies**.

NetworkPolicy also **does not authenticate application or user identity**; allowed sources may still require mTLS/JWT and app authorization. When security policy mandates blocking traffic, packet drops are the **intended outcome**, not an availability outage for unauthorized callers.

### 14.2. Firewall-Generated TCP RST

A firewall may actively reject connections with a TCP RST instead of silent drop. In a pcap, the RST can look like it came from the server because the appliance spoofs the flow addresses; inspect **firewall action logs, packet TTL/hop-limit, timing, options, and dual-sided captures**, without treating TTL differences as sole conclusive proof.

### 14.3. SYN Proxy and SYN Cookies

A **SYN proxy** appliance can return SYN/ACK to the client **before the backend server ever receives a handshake**. Thus, a client capture showing SYN/ACK from the "server IP" **does not prove the backend is ready**. SYN cookies in the TCP stack reduce per-connection state overhead when under SYN pressure per implementation. Distinguish **middlebox SYN proxies** from **endpoint SYN cookies**, and avoid inferring deployment details solely from TCP flags.

### 14.4. TCP Segmentation and IDS/IPS

An inline IDS/IPS can perform stateful TCP reassembly, source/destination policy checks, and signature matching. Strictly configured devices may block or reset segments with anomalous flags/sequences, while passive IDS merely alerts. When investigating:

- Determine whether IDS is **inline or out-of-band**, and its actual block/drop/reset action.
- Correlate policy ID, source identity, and pcaps before/after the device.
- Check whether normalization, retransmissions, and TCP options confuse analyzers.
- Maintain **legitimate traffic** as a positive control and **prohibited traffic** as a negative control.
- Never disable inspection or allow any-any just to "quick-fix" a timeout.

### 14.5. Risk of False Negatives in Monitoring

A firewall policy change can reject valid SYNs before they reach the backend. Backend metrics will **record zero HTTP errors** because requests never reach the application. Monitoring must include **authorized synthetic TCP/TLS/HTTPS probes, firewall deny logs, and network drops**, not just server 5xxs.

## 15. Offloads, Checksums, and "Phantom Packet" Artifacts in Captures

When capturing directly on a host, software may observe packets **before or after hardware NIC operations**. Thus a host pcap does not always mirror the exact Ethernet frames transmitted on the wire.

### 15.1. Checksum Offload

An outgoing TCP segment may be captured **before the NIC computes the real TCP checksum**. Wireshark may flag `incorrect checksum` even though the packet on the wire has a valid checksum computed afterward by hardware.

**Never conclude the network is corrupting checksums solely from a source-host capture with checksum offload enabled.** Check capture location, NIC offload capabilities, receiver-side or TAP/SPAN captures, and receiver error counters. If genuine checksum errors occur at receipt, verify via appropriate interface/driver telemetry and packet evidence.

### 15.2. GRO/LRO/GSO/TSO

| Mechanism | Brief Principle | Effect When Reading Pcap |
|---|---|---|
| **TSO** (TCP Segmentation Offload) | NIC splits a large buffer into multiple TCP segments on transmission | Source capture can show "giant" unsplit TCP packets |
| **GSO** (Generic Segmentation Offload) | Software segmentation deferral in the network stack | Captured packet sizes differ from on-wire |
| **GRO** (Generic Receive Offload) | Coalesces received packets for efficient processing | Host capture can show merged payloads |
| **LRO** (Large Receive Offload) | NIC/driver merges multiple TCP segments | Packet counts/sizes differ from wire packets |
| **Checksum offload** | NIC computes/verifies checksums | May show uncomputed checksums or hardware-verified packets |

These mechanisms generally **do not alter the three SYN/SYNACK/ACK flags**, yet they can confuse payload, segmentation, checksum, and RTT/packet-count analysis. Implementations vary by NIC/OS/driver. Modify/disable offloads only in **authorized labs** with rollback; never disable production offloads just for a "clean" packet trace.

### 15.3. VLAN Tags and Encapsulation

VLAN tagging can be stripped/inserted via NIC offload, so host captures may omit tags visible on switches. With **VXLAN, Geneve, GRE, WireGuard/IPsec, or cloud overlays**, observers on outer interfaces may see **outer IP/UDP headers** instead of the inner TCP handshake. Applying `tcp and port 443` on an outer interface can fail to match encapsulated TCP.

To inspect the inner handshake, capture at the **right virtual interface/namespace or decrypt/decapsulate with authorization and capable tools**, rather than inferring absence from a non-matching filter.

### 15.4. NIC and Capture Loss vs. Network Loss

Captures can drop frames due to kernel drops, wrong BPF filters, short snaplens, or overloaded mirror ports. To prove **real network packet loss**:

1. Check capture loss counters and collector health.
2. Compare source/receiver captures of the same flow if available.
3. Check intermediary/host NIC counters.
4. Inspect TCP retransmission/ACK progression.
5. State the **first proven loss location** and confidence level.

A Wireshark-inferred retransmission marker is merely an **analytical hint based on packets present in the file**; when a capture misses the start of a flow, heuristics can mislabel packets. Avoid using a single marker as a forensic verdict.

## 16. NAT, Load Balancers, Proxies, VPNs, and TLS Termination

An HTTPS request in a cloud/container network can traverse **multiple independent TCP connections**:

~~~mermaid
flowchart LR
    C["Browser / client"] <-->|"TCP connection #1"| CDN["CDN / external LB"]
    CDN <-->|"TCP connection #2"| ING["Ingress proxy"]
    ING <-->|"TCP connection #3"| API["Backend API"]
    API <-->|"TCP connection #4"| DB["Database"]
~~~

Connections can differ in **source/destination ports, ISNs, RTT, TCP options, MSS, congestion state, and TLS termination**. When a reverse proxy terminates the client TCP connection and opens a new upstream connection, **never compare sequence numbers directly across both legs** as a single flow.

### 16.1. L4 Passthrough vs. TCP Termination

- **L4 load balancers preserving end-to-end TCP semantics** in certain designs forward/NAT packets to backends; seq/ack progression may remain continuous across translation.
- **Full proxies** terminate TCP at the proxy and actively open a new connection to the backend; two separate handshakes occur.
- **SYN proxies** may reply SYN/ACK on behalf of backends to validate clients before forwarding or opening backend connections.
- **Service mesh sidecars/waypoints** may establish mTLS-protected connections between proxies alongside local app hops, depending on topology.

Do not infer LB/mesh mode solely from service names or annotations. Inspect **data plane config** and dual-sided captures to locate the TCP termination point.

### 16.2. Client Handshake Success Does Not Prove Backend Success

A client can complete a handshake with a CDN or gateway and still receive HTTP 502/503 because the backend is unreachable. Capturing only on the client shows a **perfectly clean** TCP 3-way handshake even though the request fails. Inspect backend health, upstream connection metrics, proxy logs, and if authorized, **capture the upstream leg**.

### 16.3. VPN and Tunnel Encapsulation

With IPsec/WireGuard or VPN tunnels:

~~~text
Inner TCP:
  Client private IP:51514 -> Service private IP:443, SYN

Outer tunnel packet:
  VPN endpoint A -> VPN endpoint B, encrypted encapsulation
~~~

In an outer network capture, the inner TCP SYN may be **invisible** due to encryption/encapsulation. Inspect handshakes at **client pre-tunnel, the tunnel interface (if supported), or server post-decapsulation** with proper authorization. When a VPN is up yet services remain unreachable, separate **tunnel establishment** from **inner TCP connection**.

### 16.4. MTU and MSS with Overlays

If tunnel overhead lowers effective MTU, **small SYN/SYNACK/ACK packets may succeed** while large TLS certificate chains or HTTP responses stall/drop due to PMTUD/fragmentation. This is why you **never declare an application path healthy based solely on three handshake packets**. Check segment sizes, MSS clamping, ICMP Packet Too Big, IPv4/IPv6 behavior, and post-handshake TLS/data packets.

### 16.5. Capturing with NAT Hairpin and Dual Stack

In NAT hairpinning, internal clients and servers route out through a NAT address and back. With IPv4/IPv6 dual stack, clients may initiate **multiple connection attempts across A/AAAA addresses** (Happy Eyeballs or client-specific selection). A failed IPv6 attempt followed by a successful IPv4 attempt may let the user succeed with added delay; analyze **both attempts**, not only the winning flow.

### 16.6. TLS Does Not Hide TCP Flags

With standard TLS-over-TCP, TCP/IP headers and SYN flags remain observable on the wire, while application payloads after TLS setup are encrypted. **TCP-level metadata**—IPs, ports, flags, sizes, timing—can still be sensitive; do not assume TLS encryption permits sharing pcaps indiscriminately.

## 17. SYN Floods, Backlogs, and Handshake-Based Security Analysis

A SYN flood is a **denial-of-service** pattern aiming to exhaust handshake state or processing capacity on a server/middlebox, typically involving high volumes of SYNs and incomplete connections. However, **many SYNs alone do not prove an attack**: causes can include legitimate flash crowds, short-lived connections, client failures, retries, or SYN proxies.

### 17.1. Metrics to Observe

| Metric / Evidence | How to Use | Limitations |
|---|---|---|
| SYN packets/s | Trend of new attempts at measurement point | Retransmissions may count one attempt multiple times |
| SYN/ACK responses/s | Server/PEP response rate | Missing responses in one capture do not prove non-emission |
| Established/accepted connections/s | Connection completion capability | Depends on server kernel/app logs |
| SYN-RECEIVED/backlog occupancy | Pending ACK count per implementation | SYN cookies alter state counting |
| SYN retransmission rate | Path failure/overload signals | Does not distinguish loss from attack alone |
| Source IP/AS distribution | Patterns, concentration, spoofing clues | Source IP may be NATed, spoofed, or proxied |
| CPU/conntrack/memory/pps | Host and firewall capacity pressure | Low bandwidth can still saturate pps |
| Legitimate connection success/latency | Real user impact | Requires synthetics from trusted locations |
| SYN cookies activation counters | Hints host is mitigating backlog pressure | OS/config/counter-dependent; does not prove attack |

### 17.2. What Are SYN Cookies Conceptually?

A TCP stack may use **SYN cookies** to avoid storing per-connection state upon receiving SYN under pressure. State bits are encoded into the SYN/ACK sequence number, and the server validates the subsequent ACK. Because **no standard per-half-open state is retained** during that phase, certain TCP options/capabilities may be constrained depending on implementation.

**Never rely on ISN patterns in a pcap alone to assert a host uses SYN cookies**, as ISN selection and encoding vary by stack. Rely on **kernel metrics, configuration, server logs, and context**. Likewise, enabling SYN cookies does not replace ingress rate limits, upstream capacity, firewall rules, or clean handling of valid traffic.

### 17.3. SYN Flood vs. SYN Scanning

| Indicator | SYN Scan | SYN Flood |
|---|---|---|
| Typical goal | Discover open services/ports | Degrade connection-handling capacity |
| Destination port distribution | Often many ports | Usually one or a few critical services |
| Rate/volume | May be low or high | Typically high relative to baseline/capacity |
| Do connections complete? | Often intentionally left incomplete | Often incomplete or flooded attempts |
| Key evidence | Port coverage and pattern | Impact on backlog/pps/availability |

**No threshold or pattern automatically classifies intent.** Admin/monitoring tools can also generate SYN attempts; cross-check authorized scans, change tickets, and origin.

### 17.4. Investigating Without Reproducing an Attack

Never generate SYN flood traffic to "test DDoS protection" in production. In authorized environments, you can:

1. Analyze **legitimately captured pcaps** or small synthetic traces.
2. Count SYN, SYN/ACK, and ACK completions per window.
3. Correlate legitimate client SLIs with kernel/firewall state metrics.
4. Review **rate-limit/WAF/DoS protection events** and false positives.
5. Validate before/after policy changes using **low-rate canary requests**.

Concluding "SYN flood" requires **evidence of abnormal load and impact**, not just a screenshot showing lots of `[S]`.

### 17.5. Security and Privacy

Packet captures can be sensitive investigative data containing network topology, service identities, auth tokens, or unencrypted content. Data protection is part of security: bound scope/time windows, restrict file permissions, encrypt in transit/at rest, enforce retention, and track chain of custody for forensics. **Never upload raw pcaps to public forums for help.**

## 18. Case Study 1: SYN/ACK Lost on the Return Path Through a Firewall

### 18.1. Hypothetical Lab Context

An internal application connects to a database through a stateful firewall:

~~~text
Client 192.0.2.10:51514
  -> Router A
  -> Firewall F
  -> Database 198.51.100.20:5432

Symptom:
  Client reports connection timeout.
  Database process is in LISTEN state.
  Host health and client-side routing appear normal.
~~~

Immediately after a route/ACL change, a **client-side** capture shows repeated SYNs; a **database-side** capture receives SYN and **emits SYN/ACK**. The return path may traverse a **different firewall** due to asymmetric routing, or firewall state may mismatch NAT mappings.

### 18.2. Illustrative Pcap Data

~~~text
CLIENT CAPTURE (example, relative timestamps)
0.000 192.0.2.10:51514 -> 198.51.100.20:5432 SYN   seq=9000
1.010 192.0.2.10:51514 -> 198.51.100.20:5432 SYN   seq=9000
3.030 192.0.2.10:51514 -> 198.51.100.20:5432 SYN   seq=9000

SERVER CAPTURE (independent clock; illustrative)
0.105 192.0.2.10:51514 -> 198.51.100.20:5432 SYN     seq=9000
0.106 198.51.100.20:5432 -> 192.0.2.10:51514 SYN,ACK seq=6000 ack=9001
1.115 192.0.2.10:51514 -> 198.51.100.20:5432 SYN     seq=9000
1.116 198.51.100.20:5432 -> 192.0.2.10:51514 SYN,ACK seq=6000 ack=9001
~~~

**Do not subtract 0.000 at the client from 0.105 at the server to infer one-way delay** since clocks are not confirmed synchronized. The data only proves which packets each vantage **captured**; it does not yet prove Firewall F dropped them.

### 18.3. Suspected Sequence Diagram

~~~mermaid
sequenceDiagram
    participant C as Client
    participant F as Firewall F
    participant S as Database
    C->>F: SYN
    F->>S: SYN
    S-->>F: SYN/ACK
    Note over F,C: SYN/ACK does not appear in client capture
    C->>F: SYN retransmission
    Note over F,S: Inspect reverse path and session state
~~~

### 18.4. Questions to Investigate

| Question | Evidence Source | Why It Matters |
|---|---|---|
| Did the server actually emit SYN/ACK? | Server capture, TCP/kernel counters | Rules out listener application inaction |
| Which firewall does return traffic traverse? | Routing tables, authorized traceroute, cloud routes | Asymmetric paths can bypass state |
| Does the firewall hold state for the original SYN? | Conntrack/session table, policy logs | Stateful return paths require matching state |
| Is SNAT/DNAT active on the flow? | Translation table and pre/post captures | Return tuple may differ |
| Is there a matching block/deny log? | Firewall rule ID, timestamp, flow | Pinpoints the specific enforcement point |
| Did the client capture drop packets? | Capture counters, NIC/offload context | Prevents false conclusions from pcap |
| Is there IPv6/alternate connection traffic? | Client resolver/captures | Avoids conflating separate attempts |

### 18.5. Proper Remediation Approach

1. Confirm the **client is authorized** to reach the database on the specified port per policy.
2. Check **return routes** and session/NAT state for asymmetry.
3. Optionally collect a **short scoped capture on both sides of the firewall** in the lab with proper time/authorization.
4. Fix routing/stateful firewall design under change control; never open all TCP sources or disable inspection.
5. Afterward, test **SYN → SYN/ACK → ACK** from an authorized client and **separate SQL authentication** if needed.
6. Retain a **negative test**: an unauthorized client must still be denied by the firewall/NetworkPolicy.
7. Gather post-change log/capture evidence and monitor TCP connect success, latency, and firewall state.

### 18.6. Expected Outcome (Pending Execution)

~~~text
Authorized client:
  SYN reaches database: PASS
  SYN/ACK reaches client: PASS
  Final ACK reaches database: PASS
  TCP established according to both endpoints: PASS
  Database authentication/application response: verified separately

Unauthorized client:
  No access to database port by intended policy: PASS
  Enforcement decision logged: PASS

Status: PENDING controlled test
~~~

**Takeaway:** "server sends SYN/ACK while client times out" narrows the investigation to the **return path, middleboxes, and capture completeness**, yet **cannot single out one culprit** without hop-level evidence.

## 19. Case Study 2: TCP Handshake Completes with Proxy, but Backend Fails

### 19.1. Hypothetical Context

A user calls `https://api.example.test`; API traffic goes through a CDN and then a cloud load balancer/ingress performing **TCP termination**. After a Kubernetes Service target port change, some upstream backends stop accepting TCP connects.

The client sees:

~~~text
Client -> Public proxy: SYN
Proxy  -> Client: SYN/ACK
Client -> Proxy: ACK
Client -> Proxy: TLS ClientHello
Proxy  -> Client: TLS handshake response
Client -> Proxy: HTTPS GET
Proxy  -> Client: HTTP 503 (decrypted at client)
~~~

The investigator opens only the client-side pcap, sees all three TCP steps succeed, and concludes **"the network is completely fine,"** escalating to business logic. That conclusion is too broad: the client only proved TCP establishment with the **public proxy**.

### 19.2. Separate Upstream Handshake

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as CDN / Ingress Proxy
    participant S as Backend Pod
    C->>P: SYN
    P-->>C: SYN/ACK
    C->>P: ACK
    Note over C,P: Frontend TCP connection established
    P->>S: SYN to backend targetPort
    S-->>P: RST or no response
    Note over P,S: Upstream TCP connection failed
    P-->>C: HTTP 502/503 depending on proxy behavior
~~~

### 19.3. Comparing Evidence

| Source | Observation | Meaning |
|---|---|---|
| Client pcap | Frontend SYN/SYNACK/ACK succeeds | Connection to proxy established |
| Proxy access log | Client request for right hostname/path | Request entered proxy |
| Proxy upstream log | Connection refused/timeout to Pod/Service | Failure on proxy→backend leg |
| Backend pcap | SYN to wrong port or RST reply | Reveals listener/port mismatch |
| Kubernetes Service/EndpointSlice | `port`, `targetPort`, endpoints readiness | Service→backend mapping |
| Application log | No corresponding request received | Failure occurred before app handler |

### 19.4. Controlled Remediation

1. Verify whether the **proxy actually terminates TCP** and opens a separate upstream connection.
2. Reconcile **backend Service port, targetPort, Pod listener**, and readiness.
3. Check **NetworkPolicy source egress/destination ingress** and cloud firewalls.
4. Edit only authorized manifests/routes with rollback and test from proxy to backend.
5. Re-test from client: valid TCP/TLS, expected HTTP response; verify direct backend bypass from unauthorized sources remains DENY.

### 19.5. Similar Scenarios

A SYN proxy can complete the client's initial handshake even while the backend is unhealthy; a WAF/ingress can **return 403** before contacting upstream; a TLS-terminating gateway can accept TCP and then **reject a client certificate or JWT**. All prove one rule: **TCP handshake success at hop A does not imply end-to-end service success**.

**Takeaway:** with proxies/LBs/service meshes, always distinguish **front-end and back-end TCP legs**, TLS termination points, and per-hop source/destination identities.

## 20. Safe Lab: Generating and Reading a Handshake on Loopback

### 20.1. Scope

This lab uses **a Linux lab machine under your own control** and the `127.0.0.1` loopback address, sending zero external traffic. The objective is simply to open one TCP connection, capture a handful of packets, read **SYN/SYNACK/ACK**, and compare against the response when no listener exists on a test port.

**Requirements:** Linux with `tcpdump`, `nc` or equivalent TCP listener tool; authorized `sudo`/capture permissions on the lab host; `lo` interface; never use others' machines or production hosts. `nc` syntax varies across **OpenBSD netcat, GNU netcat, and Ncat**, so check `nc -h` on your installed binary first. The commands below are templates not guaranteed to run verbatim across every distro.

### 20.2. Check Lab Port and Ensure No Conflicting Listener

~~~bash
# Read-only on lab host, inspect TCP listeners.
ss -lnt

# Example test port 18080; ensure no other process is using it.
ss -lnt '( sport = :18080 )'
~~~

Never stop an active service just to claim a port. If `18080` is busy, choose another approved lab port and adjust both capture and test commands.

### 20.3. Open a TCP Listener Only on Loopback

In **terminal A** of the Linux lab, some OpenBSD netcat versions support:

~~~bash
# Lab only: restrict bind to loopback.
nc -l 127.0.0.1 18080
~~~

If your `nc` requires `-p` or lacks that bind syntax, adapt to your installed version or use an existing lab test server. Never switch to `0.0.0.0` out of convenience, as that exposes the listener on all interfaces. This terminal may keep waiting until the client closes; test only one session.

### 20.4. Capture the Handshake in Terminal B

~~~bash
# Lab only: capture at most 12 packets on this loopback port.
# Output file strictly for use on the controlled lab host.
sudo tcpdump -i lo -nn -s 96 -c 12 \
  -w /tmp/loopback-handshake-lab.pcap \
  'tcp and host 127.0.0.1 and port 18080'
~~~

`-c 12` exits once 12 **filter-matching** packets arrive; a simple exchange may generate fewer than 12, leaving the command waiting. In that case, **stop with Ctrl+C** after sending the single test connection and waiting briefly for buffers to flush. Do not generate extra connections just to hit the packet count; record the actual packet count.

### 20.5. Initiate Exactly One Connection from Terminal C

~~~bash
# Lab only: nc TCP client to loopback listener.
printf 'lab-only\n' | nc -w 2 127.0.0.1 18080
~~~

Depending on the `nc` variant, `-w` governs connect/IO timeouts differently. If the client waits on EOF or the listener stays open, terminate cleanly with Ctrl+C per your lab environment. **One connection** is enough to observe; do not generate load or scans.

### 20.6. Analyze the Resulting File

~~~bash
# Read file, inspecting TCP flags and relative seq/ack.
tcpdump -nn -tttt -r /tmp/loopback-handshake-lab.pcap

# If tshark is available, extract key fields only.
tshark -r /tmp/loopback-handshake-lab.pcap \
  -Y 'tcp.flags.syn == 1 || tcp.flags.ack == 1' \
  -T fields \
  -e frame.number -e frame.time_relative \
  -e tcp.srcport -e tcp.dstport \
  -e tcp.flags -e tcp.seq -e tcp.ack -e tcp.len
~~~

The filter `tcp.flags.ack == 1` also matches **ACK/data/FIN packets with ACK set**, not just the third ACK. Filter by the specific **TCP stream** and inspect timestamps to mark which packet actually completed the handshake.

### 20.7. Loopback Notes

- Both client and server reside on the same host, yielding **extremely low RTT** unrepresentative of the Internet/VPN.
- Loopback captures may exhibit **different packet presentation/offloads than physical network interfaces**.
- Interface directions and Ethernet framing may differ from physical NICs.
- `tcpdump` is not a TCP listener application; it only observes packets processed by the kernel networking stack.
- Subsequent `PSH,ACK`, FIN, or RST packets after the three frames depend on the `nc` implementation and socket teardown.

### 20.8. Testing "Connection Refused" on a Closed Port

In the lab, after confirming **no listener** exists on port `18081`, capture briefly on `lo` and attempt **one connection**:

~~~bash
# On lab host, after verifying port 18081 has no listener.
ss -lnt '( sport = :18081 )'

# Capture terminal: filter exact port and stop with Ctrl+C once captured.
sudo tcpdump -i lo -nn -s 96 \
  'tcp and host 127.0.0.1 and port 18081'

# Separate terminal, one short-timeout connection attempt.
nc -w 2 -z 127.0.0.1 18081
~~~

Depending on OS/stack, the client may see **SYN → RST,ACK** for a closed port; if that pattern is absent, check the local firewall, tooling, and capture. Netcat's `-z` probes connectivity without sending payload, though behavior varies by implementation; use strictly on **one controlled loopback port**, never expanding into a port scan.

### 20.9. Lab Report Template

~~~yaml
lab_id: TCP-LOOPBACK-HANDSHAKE-01
environment: authorized-local-linux-lab
interface: lo
source_ip: 127.0.0.1
destination_ip: 127.0.0.1
destination_port: 18080
expected:
  - syn-client-to-server
  - synack-server-to-client
  - ack-client-to-server
  - sequence-acknowledgment-consistency
evidence_to_record:
  - capture-start-time-and-timezone
  - capture-filter-and-snaplen
  - pcap-file-checksum-if-required
  - packet-count-and-capture-drops
  - frame-numbers-and-relative-times
  - syn-synack-ack-flags-and-seq-ack
  - negotiated-tcp-options-if-present
  - tcp-connection-outcome
result: pending
~~~

**Never mark "PASS" merely from running the command.** Inspect the actual packets in the pcap and record observed values. When a lab genuinely cannot run due to missing capture privileges or tools, mark **NOT RUN**, not a TCP failure.

## 21. 36-Case Test Matrix for Handshake and Capture Quality

The tests below represent an **authorized verification plan**, not executed runs. Each case must record **network vantage, 5-tuple, interface, capture/filter, expected packet sequence, and confidence level**.

| Test ID | Objective | Test / Evidence Source | PASS Criteria |
|---|---|---|---|
| **HS-01** | Normal TCP active open | Local loopback connection | SYN→SYN/ACK→ACK in proper direction |
| **HS-02** | Valid SYN Seq/Ack | Compare raw ISN x with SYN/ACK ack | Ack=x+1 |
| **HS-03** | Valid SYN/ACK Seq/Ack | Compare server ISN y with final ACK | Ack=y+1 |
| **HS-04** | Relative sequence display | Wireshark/tshark relative vs. raw | Does not confuse relative Seq=0 with actual ISN |
| **HS-05** | Pure ACK consumes no sequence space | Inspect segment without payload/FIN/SYN | Next seq does not increment for ACK flag |
| **HS-06** | SYN and FIN consume sequence space | Compare flow data + flags | Next expected byte matches |
| **HS-07** | Repeated 5-tuple across sessions | Segment by timestamps and SYN ISNs | Does not merge two incarnations into one |
| **OPT-01** | MSS option | Read client/server SYN options | Distinguishes each direction, avoids confusing with MTU |
| **OPT-02** | Window Scale negotiation | Inspect both SYN and SYN/ACK | Scale applied to correct window direction |
| **OPT-03** | SACK Permitted | Inspect SYN options | Does not infer packet loss |
| **OPT-04** | TCP Timestamps | TSval/TSecr in supporting capture | Does not confuse TSval with UTC |
| **OPT-05** | Data in SYN if applicable | Authorized trace with TCP Fast Open | Does not drop segment solely for SYN+payload |
| **TIME-01** | Client TCP handshake RTT estimate | SYN and SYN/ACK timestamps at same vantage | Units and limitations documented accurately |
| **TIME-02** | Server ACK receipt | Server-side capture | Does not treat client ACK send as server receipt |
| **TIME-03** | Clock skew across two pcaps | Compare clocks and time sync | Does not produce false negative one-way delay |
| **TIME-04** | TCP vs. TLS/app duration | Packet capture + client timers | Does not equate SYN RTT to total request time |
| **FAIL-01** | Closed port | Controlled single loopback connection | RST/response interpreted properly |
| **FAIL-02** | SYN retransmission | Analyze existing lossy lab pcap | Avoids guessing a single root cause |
| **FAIL-03** | Missing SYN/ACK at client | Dual-sided captures + route evidence | Names failing hop only with proof |
| **FAIL-04** | Final ACK misses server | Dual-sided captures + server state | Does not infer server established from client pcap |
| **FAIL-05** | ICMP reject | Analyze lab trace with ICMP type/code | Distinguishes ICMP from TCP RST |
| **FAIL-06** | Post-handshake RST | Follow past final ACK | Separates handshake from TLS/app failure |
| **PATH-01** | Firewall allow works | Approved client TCP test | Handshake completes at destination |
| **PATH-02** | Firewall deny works | Authorized negative test from lab | Denied by intended firewall/PEP |
| **PATH-03** | NAT translation | Pre/post-NAT captures and mappings | Tuple mapped accurately, not relying on one IP |
| **PATH-04** | Asymmetric return path | Routes, state logs, two-sided capture | Return path identified properly |
| **PATH-05** | TCP termination at proxy | Frontend/upstream flows | Recognizes two separate handshakes |
| **PATH-06** | VPN encapsulation | Outer vs. inner capture points | Does not confuse tunnel packets with inner TCP |
| **PATH-07** | Dual-stack attempts | IPv4 and IPv6 packets | Analyzes both attempts, not just successful flow |
| **CAP-01** | BPF vs. display filter difference | SYN-only filter vs. full stream | Does not blame network drop when filter discarded ACK |
| **CAP-02** | Capture loss vs. network loss | `tcpdump`/SPAN drop metrics | Does not conflate the two drop types |
| **CAP-03** | Checksum offload | Host vs. receiver capture | Does not claim corrupted wire packets without cross-check |
| **CAP-04** | GRO/TSO effect | Host stack vs. interface observation | Understands packet size/count differences |
| **CAP-05** | Adequate snaplen for TCP options | Compare caplen and header fields | Does not treat truncated options as malformed packets |
| **SEC-01** | Suspected SYN flood | Rate/backlog/legit SLI/host metrics | Does not conclude attack solely from many SYNs |
| **SEC-02** | SYN proxy/middlebox response | Device policy + upstream capture | Does not mistake proxy reply for backend |

### 21.1. Evaluating PASS, FAIL, INCONCLUSIVE

- **PASS:** positive flow proves endpoint liveness; negative flow is denied by the **intended policy**; Seq/Ack/flags match the capture and artifacts suffice for verification.
- **FAIL:** state/sequence misread, filter discarded ACK yet concluded network drop, proxy frontend interpreted as backend, or an unauthorized flow actually bypassed policy.
- **INCONCLUSIVE:** one-way capture, missing SYN, unknown clock skew, capture drops, unclear NAT mapping, backend down during a DENY test, or unknown TCP middlebox implementation.

For example: SYN appearing twice on the client does not prove the server is down, a firewall is dropping, or an attack is underway. Only record **observed SYN retransmission pattern**, while **root cause** awaits return-path or server-side evidence.

### 21.2. Sample Test Evidence

~~~yaml
test_id: PATH-03
environment: authorized-nat-lab
observation_window_utc: pending
client:
  ip: 192.0.2.10
  source_port: 51514
server:
  ip: 198.51.100.20
  port: 443
nat:
  translated_source_ip: 203.0.113.10
  translated_source_port: 62001
capture_points:
  - pre-nat-client-segment
  - post-nat-server-segment
evidence:
  - packet-timestamps-and-filter
  - syn-seq-and-ack-correspondence
  - nat-session-translation-logs
  - capture-drop-counters
  - policy-rule-and-change-revision
result: pending-execution
~~~

Addresses/ports in the sample are **examples**, not a real NAT table. All raw evidence pcaps must be stored and permissioned per organizational policy.

## 22. Troubleshooting Handshakes: From Symptom to Verification

### 22.1. Diagnostic Table

| Symptom | Possible Causes | Required Evidence |
|---|---|---|
| Only SYN seen on client | Outbound/return drop, one-way capture, server not replying | Server capture, routes, firewall/ACL logs |
| Repeated SYN and timeout | SYN/SYNACK loss, state/backlog, network path | Inter-arrival times, retrans metrics, both sides |
| SYN then RST,ACK | Closed port, OS/proxy active reject, firewall TCP reset | Origin of RST, listener config, rule ID |
| SYN then ICMP unreachable | Router/ACL reject, route failure | ICMP type/code and quoted IP/TCP header |
| Server sees SYN, no SYNACK | Host firewall/kernel/listener/backlog, capture gap | Host TCP counters, local capture and logs |
| Server sends SYNACK, client doesn't see it | Return route, NAT/session state, asymmetric path | Return captures, translation state, route evidence |
| Client sends final ACK, server resends SYNACK | Lost ACK, rejected ACK, state mismatch, capture gaps | Server capture, sequence, tuple, conntrack |
| Handshake OK, HTTPS fails | TLS certificate/SNI/trust, gateway, upstream | Client TLS logs, proxy/backend evidence |
| Handshake OK, HTTP 503 | Backend health, service port, upstream connection | LB/ingress logs, EndpointSlice, second TCP leg |
| Handshake OK over VPN, app hangs on large data | MTU/MSS/PMTUD, app/proxy size constraints | MSS options, path MTU, TLS/data packets |
| TCP options "disappeared" | Capture started mid-flow, low snaplen, middlebox rewrite | Both-side SYN, caplen, capture point |
| Seq=0 across multiple streams | Relative numbering, not identical ISNs | `tcp.seq_raw`, stream mapping |
| `Ack` doesn't equal payload byte count | SYN/FIN sequence, multiple segments, relative numbering | ISN, SYN/FIN, TCP len, cumulative ACK |
| "Bad" TCP checksum at source | TX checksum offload or genuine packet corruption | Receiver/SPAN capture, NIC offload state |
| TCP segment larger than MTU | TSO/GSO/GRO or capture offload | Physical capture, stack configuration |
| Wireshark flags retransmissions yet app works | Missing packets/out-of-order, capture duplicates | Capture drops, sequence progression, both sides |
| tcpdump misses the third ACK | SYN-only BPF filter, capture stopped too early | Capture filter, start/end timestamps |
| Client flow tuple differs from server | SNAT/DNAT, port mapping, proxy | NAT logs, pre/post captures |
| Firewall misses return traffic | Asymmetric routing, wrong mirror/zone, overlay | Routes, ingress/egress interfaces, middlebox |
| IDS alerts without blocking | Passive/out-of-band mode, alert-only action | Sensor policy/action mode |
| SYNs/s spikes sharply | Legit traffic spike, retries, scan, DoS | Load, source distribution, backlog, user impact |
| Backend sees no SYN though proxy sent SYN/ACK | SYN proxy or TCP-terminating LB | Frontend/backend captures, proxy config |
| IPv4 OK, IPv6 times out | AAAA records, IPv6 ACL/routes, address selection | Separate IPv4/IPv6 flow captures |
| DNS OK, no TCP SYN emitted | Proxy selection, client OS policy, local firewall/app | Client application/socket logs, interface capture |
| Negative RTT when comparing server/client pcaps | Clock skew or differing timestamp sources | Time sync, local relative times, clock origin |
| Zero packets captured on eth0 | Flow actually traverses `lo`, `tun0`, `veth`, CNI/overlay | Routes, interface inventory, namespace |
| TCP established yet user gets 403 | Application authz or WAF/mTLS layer after TCP | HTTP and security decision logs |
| Many resets during connection reuse | Keepalive/idle timeout, proxy close, app reset | Connection timeline, idle config, packet direction |

### 22.2. Ordered Diagnostic Questions

1. **Right connection?** Confirm hostname, resolved A/AAAA, source port, destination port, TCP stream, and timestamp.
2. **Did client emit SYN?** If not, check client application, local routing, and network stack; do not immediately blame the server.
3. **Did server receive SYN?** If not, investigate network path, ACL/NAT, and capture visibility.
4. **Did server emit SYN/ACK or RST?** If not, inspect listener, host firewall, backlog, and kernel telemetry.
5. **Did SYN/ACK reach client?** If not, inspect return path, NAT/state, reverse routes, and mirror completeness.
6. **Did client ACK properly?** Verify seq/ack, flags, and alignment between both directions.
7. **Did final ACK reach server?** Never use a client-side capture as server-side evidence.
8. **Is there another handshake/proxy leg?** If LB/CDN/ingress exists, extend the investigation to the upstream flow.
9. **What happened after established?** TLS, app protocol, RST, FIN, HTTP status, timeouts, MTU, and dependencies.
10. **Do logs/policies corroborate?** Tie evidence to firewall rules, route revisions, Pod UIDs, or proxy configs.

### 22.3. Distinguishing Three Types of Statements

**Observed:** "Client pcap contains three SYNs with identical tuple and ISN, spaced over time, with no SYN/ACK in the file."

**Hypothesis:** "The return path may be blocked by firewall/NAT or the server is not responding."

**Proven Conclusion:** "Firewall F logged drop for session X by rule Y at timestamp Z; pre-firewall capture contains SYN/ACK while post-firewall capture lacks it; rolling back the change restored the same authorized flow." Only make the third statement once all supporting evidence exists.

### 22.4. Risk of Relying Only on HTTP Status

A TCP reset or timeout **before TLS** produces no HTTP status code. Conversely, a clean TCP handshake does not prevent HTTP 401/403/404/500. Thus user-facing availability requires **authorized client-side synthetic TCP/TLS/HTTP metrics**, not solely backend HTTP 5xx counts.

## 23. Runbook for Investigating TCP Handshakes from Packet Captures

### Step 1 — Define Authorization, Objective, and Scope

Before capturing:

~~~yaml
# Policy-as-intent for a case/ticket; not an executable program.
case_id: TCP-HANDSHAKE-LAB-003
purpose: investigate-authorized-tcp-connect-failure
authorized_network: controlled-lab
request_owner: application-or-network-team
source: 192.0.2.10
destination: 198.51.100.20
destination_port: 443
protocol: TCP
allowed_capture_points:
  - client-lab-host
  - server-lab-host
capture_window_minutes: 2
capture_filter: host-specific-tcp-port
data_handling:
  - no-unnecessary-payload
  - access-controlled-storage
  - limited-retention
expected_evidence:
  - tcp-flags-seq-ack
  - capture-drop-stats
  - firewall-route-state-logs
  - positive-and-negative-policy-test
status: planned
~~~

This describes the **authorized capture scope**. Knowing source/destination IPs does not grant permission to capture. Define data ownership, tenant privacy, and raw pcap handling.

### Step 2 — Diagram the Network Path

~~~mermaid
flowchart LR
    C["Client"] --> R["Gateway / VPN / overlay"]
    R --> F["Firewall / NAT"]
    F --> P["LB / proxy / ingress"]
    P --> S["Backend"]
    C -. "Source capture" .-> CAP1["Pcap A"]
    F -. "Boundary capture" .-> CAP2["Pcap B"]
    S -. "Receive capture" .-> CAP3["Pcap C"]
~~~

Clearly mark **TCP termination points, NAT mappings, interface/tunnel names, IPv4/IPv6, and hops where plaintext is invisible**. Capturing at every hop is unnecessary: pick two or three points that answer the question while minimizing exposure.

### Step 3 — Align Time and Capture Settings

- Record UTC start/end, device hostname, interface, timezone, and clock sync.
- Filter tightly on source/destination/port; avoid capturing entire subnets unnecessarily.
- Set `snaplen` large enough for TCP headers/options without capturing unneeded application payloads.
- Record tcpdump/Wireshark/tshark versions so others can reproduce parsing.
- Bound duration/packet count, file permissions, and retention.
- Record capture drop counters afterward.

### Step 4 — Generate One Authorized Test

Use an **authorized client** to initiate a single test connection to the approved endpoint. If the service is HTTP/TLS, keep TLS verification intact and optionally use a low-impact `curl` request:

~~~bash
# ILLUSTRATIVE: use only after replacing hostname with an authorized lab service.
curl --verbose --head \
  --connect-timeout 3 --max-time 10 \
  https://api.lab.example.test/health
~~~

This command may trigger **multiple TCP connection attempts** depending on DNS/IPv4/IPv6/proxy/retry behavior; correlate logs to pick the right flow. `HEAD` may not be supported by every server; receiving `405 Method Not Allowed` does not mean the TCP handshake failed. If the endpoint only accepts GET, use a low-impact GET within lab scope.

### Step 5 — Analyze SYN, SYN/ACK, and ACK

Record:

~~~text
Packet #1:
  timestamp, source/dest, flags SYN, absolute and relative seq
  MSS, WScale, SACK, TS options, TCP payload length

Packet #2:
  timestamp, reversed endpoints, flags SYN+ACK
  server seq, ack matching client ISN+1, negotiated options

Packet #3:
  timestamp, client -> server, ACK flag
  seq matching client SYN consumption and ack=server ISN+1

Outcome:
  observed-at-client? observed-at-server? established in endpoint telemetry?
  TLS or application result? packet capture completeness?
~~~

If three packets are missing, record **exactly which packets exist in the file** and verify filters/coverage. Never assume SYN/ACK existed just because the service ought to be running.

### Step 6 — Correlate Logs and Captures at Boundaries

| System | Correlatable Information |
|---|---|
| Client | Socket error, source port, connect timestamp, DNS result |
| Host TCP stack | SYN-SENT/SYN-RECEIVED, retransmissions, listener/backlog |
| Firewall/CNI | Rule/action, flow ID, session state, NAT translation |
| Cloud LB/ingress | Frontend connect result and upstream connect result |
| VPN gateway | Tunnel and inner route/ACL status |
| Backend | Listener, accept queue, application/TLS errors |
| Metrics backend | TCP connect success/latency, 5xx, packet drops, pps |

Correlate via **timestamps, connection identifiers/5-tuple, post-NAT source/destination, and request IDs** when available. Never blend packets from different clients or retries into a single misleading story.

### Step 7 — State Conclusions with Confidence Levels

Example:

~~~text
OBSERVED:
  Client sends SYN twice, same absolute ISN and 5-tuple.
  Server capture receives both SYNs and emits SYN/ACKs.
  Client capture has no SYN/ACK.

LIKELY:
  Return path issue or capture visibility gap.

NOT YET PROVEN:
  Which firewall/device dropped the response.

NEXT:
  Review return routes/NAT/ACL; scoped dual-side capture.
~~~

This report is far better than "network broken" because it states **exact evidence, limitations, and the next discriminating step**.

### Step 8 — Controlled Remediation and Regression Testing

Once root cause is proven and approved, change **only the necessary route/ACL/Service port/TLS configuration** with a change diff, owner, and rollback. Repeat:

- **Positive:** approved client completes TCP handshake and valid TLS/application request.
- **Negative:** unapproved source remains blocked by the right firewall/NetworkPolicy.
- **Telemetry:** error rate, TCP SYN retransmissions, connect latency, and capture drops return to baseline.
- **Safety:** pcap properly permissioned/retained, no credentials exposed.

### Step 9 — Post-Check After Resolution

Verify whether the same issue could recur across **IPv6, DR regions, proxy upstream legs, container network namespaces, or VPN split routes**. If triggered by a policy deploy, add authorized regression checks or operational alerts; never leave a wide-open firewall change as a permanent workaround.

## 24. Self-Check Exercises and Analysis Practice

### Exercise 1 — Identify the Three Packets

A trace shows three TCP segments:

~~~text
A -> B: SYN
B -> A: SYN,ACK
A -> B: ACK
~~~

**Question:** which endpoint actively opened the connection under the normal model, and what state is the server typically in right after emitting SYN/ACK?

*Suggested answer:* A is the active opener/client; B is the passive opener/server and is typically in `SYN-RECEIVED` waiting for a valid ACK, with the caveat that implementations may use SYN cookies or special mechanisms.

### Exercise 2 — ACK of SYN

The client sends SYN with absolute `Seq=123456`. What `Ack` value must the server's SYN/ACK carry upon normal SYN receipt?

*Answer:* `Ack=123457`, because SYN consumes one sequence number.

### Exercise 3 — Final ACK

The server's SYN/ACK has `Seq=900000` and `Ack=123457`. What `Ack` value does the client's next ACK packet (with no payload) require?

*Answer:* `900001`. The client's sequence number after SYN is `123457` assuming no other data.

### Exercise 4 — Relative Seq=0

Wireshark displays `Seq=0` for both sides' SYN packets. Are both ISNs on the wire necessarily 0?

*Answer:* No; Wireshark is likely displaying **relative sequence numbers**. Inspect raw sequence fields or disable the preference.

### Exercise 5 — Data After Handshake

The client sends SYN `Seq=500`, completes the handshake, and then sends 200 bytes of application data starting at `Seq=501`. Once the server receives contiguously, what `Ack` is expected after the data?

*Answer:* `701` (`500 + 1 SYN + 200 bytes`).

### Exercise 6 — Pure ACK

A pure ACK has payload length 0, no SYN/FIN, and `Seq=701`. Does the ACK flag itself increment `Seq` by one?

*Answer:* No; pure ACK consumes no sequence space.

### Exercise 7 — TCP Flags

What do `[S.]`, `[R.]`, and `[P.]` mean in `tcpdump` output?

*Suggested answer:* SYN+ACK; RST+ACK; PSH+ACK. Inspect direction and state to interpret behavior.

### Exercise 8 — MSS and MTU

A client SYN announces MSS=1460. Can we conclude every link along the entire path has a 1500-byte MTU?

*Answer:* No. MSS is an endpoint's receive TCP payload limit, whereas path MTU, tunnels/VPN/IP options, and middleboxes may differ.

### Exercise 9 — Window Scale

A peer announces Window Scale=7 in SYN and later advertises raw window=1000 in an appropriate ACK. What is the effective advertised receive window?

*Suggested answer:* `1000 × 2^7 = 128000 bytes`, assuming valid scale negotiation and that the window belongs to the peer that announced that scale.

### Exercise 10 — SACK Permitted

SYN contains `SACK Permitted`. Does that prove packet loss occurred?

*Answer:* No. It merely negotiates SACK support; ACK/SACK blocks and packet evidence are needed to show loss/reordering.

### Exercise 11 — Timestamps

SYN contains `TSval=12345678`. Is this a Unix timestamp convertible directly to wall-clock date/time?

*Answer:* No; TCP timestamps have implementation-dependent clock/tick semantics and differ from capture timestamps.

### Exercise 12 — Measuring RTT

A client capture shows SYN at `t=0.000` and SYN/ACK at `t=0.040`. Can we state the exact network RTT is 40 ms?

*Hint:* you can only state that the **observed SYN→SYN/ACK interval is 40 ms** at that vantage; server processing, proxies, capture timestamp jitter, and path effects must be evaluated separately.

### Exercise 13 — Client Sent ACK

The client capture shows the final ACK, yet the server keeps retransmitting SYN/ACK. Can we conclude the server is definitely established?

*Answer:* No. The ACK may not have arrived or may have been rejected, or capture/state is incomplete. Server-side evidence is required.

### Exercise 14 — SYN-Only Filter

A pcap captured with BPF `tcp[13] & 2 != 0` contains only SYN and SYN/ACK. Why is the third ACK missing?

*Answer:* Pure ACKs lack the SYN bit and were **excluded by the capture filter**, not necessarily lost on the network.

### Exercise 15 — SYN Followed by RST

The client sees SYN→RST,ACK. What could have happened? Should we conclude the server process generated RST?

*Hint:* closed port, OS reject, or firewall/proxy generating RST. Use listeners, firewall logs, and dual-sided captures to determine the origin.

### Exercise 16 — Repeated SYN

The client sends three SYNs with the same ISN and sees no SYN/ACK. State **four hypotheses** that cannot be treated as proven conclusions.

*Hint:* outbound SYN drop, return SYN/ACK drop, server listener/backlog issue, one-way capture/sampling, or broken NAT state/routing.

### Exercise 17 — NAT

Pre-NAT, the packet is `192.0.2.10:51514 → 198.51.100.20:443`. Post-NAT, the source becomes `203.0.113.10:62001`. Can you locate the same flow on the server solely by `192.0.2.10`?

*Answer:* No. You must translate the source IP/port using NAT mappings and timestamps; proxy termination even opens a new flow.

### Exercise 18 — Offload

A source pcap reports incorrect TCP checksums and data segments larger than MTU. What should be checked before blaming the wire?

*Hint:* checksum offload, TSO/GSO/GRO, capture stage, receive-side/SPAN captures, and NIC errors.

### Exercise 19 — SYN Flood

Over five minutes, SYNs/s jump 10× and completed handshakes drop. Can we conclusively declare a DDoS?

*Answer:* No. Inspect source distribution, backlog/CPU/pps/conntrack, legitimate traffic impact, retry rates, change history, and security enforcement evidence.

### Exercise 20 — VPN

An outer VPN interface shows only encrypted UDP packets and no SYN to the internal app. Can we claim the client never sent a TCP SYN?

*Hint:* no. Inner TCP may be inside the encrypted tunnel. Capture on the pre-tunnel/decapsulated path where authorized.

### Exercise 21 — TLS and TCP

TCP SYN/SYNACK/ACK succeeds, then the TLS handshake fails due to a certificate hostname mismatch. Should this be marked as a TCP handshake failure?

*Answer:* No. This is a **TLS identity validation** failure after TCP established; user-visible HTTPS still fails.

### Exercise 22 — Proxy and Backend

Client TCP succeeds with the CDN, yet the CDN returns 503 because the upstream Pod has no listener. Where else should you capture?

*Hint:* on the **upstream TCP leg** from CDN/ingress to Service/Pod; reconcile targetPort, EndpointSlice, NetworkPolicy, and proxy connect logs.

### Exercise 23 — Positive and Negative Controls

An unauthorized Pod times out reaching the DB, while the DB service is down. Can you mark NetworkPolicy deny as PASS?

*Answer:* No. You need an authorized source succeeding to the same destination plus CNI/firewall logs proving the specific rule denied the unauthorized flow.

### Exercise 24 — Forensics Data

Why shouldn't you post a full pcap on a public forum to get help reading a handshake, even for HTTPS traffic?

*Hint:* pcaps contain IPs, hostnames, metadata, SNI/certs depending on protocol, timings, pre-TLS plaintext, or credentials from unrelated flows. Extract/redact minimally and protect original evidence.

### Exercise 25 — Synthesis Analysis

Given **client → VPN → firewall NAT → full-proxy load balancer → API Pod**: the client sees repeated SYNs, while the API server sees none. Sketch **the TCP legs**, propose **three capture points**, describe **two positive/negative tests**, and outline a NAT/return-path verification plan.

*Hint:* separate client→LB frontend from LB→API upstream; capture at client pre-tunnel, firewall post-decapsulation/NAT or LB frontend, and LB upstream/API; inspect routes, NAT mappings, and proxy sessions/logs. Positive test from an approved client to the target service; negative test from an unauthorized client must be blocked by the right PEP. Never blame the API Pod when the client cannot even handshake with the frontend gateway.

## 25. Practical TCP Handshake Investigation Checklist

### 25.1. Capture Authorization and Objective

- [ ] Identified **connection owner, investigative goal, source/destination, and legal/capture authorization scope**.
- [ ] Scoped capture to the exact **host, interface, namespace, network segment, and time window**; avoided capturing unrelated traffic.
- [ ] Replaced all addresses/hostnames/ports in sample commands with **approved lab endpoints**.
- [ ] Used **header-only capture** if sufficient; accounted for snaplen, options, and payload leakage risk.
- [ ] Stored pcap files with **controlled access, restricted permissions, encryption/retention, and chain of custody** where needed.
- [ ] Avoided SYN floods, wide port scans, or disabling security controls just to verify behavior.

### 25.2. Verifying the Three Steps Properly

- [ ] Identified **active opener, passive opener, 5-tuple, capture interface, and connection direction**.
- [ ] Confirmed client→server SYN with ACK flag unset in normal active open.
- [ ] Confirmed response SYN/ACK with `Ack = client ISN + 1`.
- [ ] Confirmed final client→server ACK with `Ack = server ISN + 1`.
- [ ] Distinguished **absolute Seq/Ack from Wireshark relative display**.
- [ ] Remembered **SYN/FIN consume one sequence number, TCP data consumes exact byte count, and ACK alone consumes none**.
- [ ] Concluded the server received the final ACK only with server/endpoint evidence; never inferred solely from client transmission.
- [ ] Distinguished standard handshakes from TCP Fast Open, simultaneous open, or SYN proxies when evidence applies.

### 25.3. TCP Options and Performance Parameters

- [ ] Read **MSS per direction**, distinguishing MSS from link/path MTU and encapsulation.
- [ ] Applied **Window Scale** to the right direction without arbitrarily scaling the SYN raw window.
- [ ] Distinguished **SACK Permitted** in handshake from SACK blocks during data transfer.
- [ ] Treated **TSval/TSecr** as TCP timestamp fields, not UTC.
- [ ] Did not infer active ECN congestion merely from negotiation flags.
- [ ] When handshake succeeds yet large payloads fail, checked **MTU/PMTUD, TCP segment sizes, TLS payloads, and tunnel overhead**.
- [ ] Measured SYN→SYN/ACK elapsed time at the **exact vantage**, avoiding mistaking it for server processing time or exact one-way latency.

### 25.4. Capture Quality and Tooling

- [ ] Recognized **BPF capture filters** and **Wireshark display filters** differ in syntax and capability.
- [ ] Avoided using SYN-only capture filters and then concluding the final ACK was lost.
- [ ] Checked **packet count, capture drops, snaplen, and stop time**.
- [ ] Checked **SPAN/mirror direction, oversubscription, sampling, and return path**.
- [ ] Accounted for **checksum offload, GRO/LRO/GSO/TSO**, avoiding treating every unusual packet as a wire fault.
- [ ] Separated **inner vs. outer packets** with VPN/overlay/VXLAN/IPsec.
- [ ] Obtained raw sequence values and TCP stream mappings before comparing two pcaps.
- [ ] Synchronized **timestamps/timezones**; avoided computing one-way delay from unreliable clocks.

### 25.5. Firewalls, NAT, Proxies, and Security

- [ ] Checked **routes/firewalls/CNI/NAT/session state** in both directions.
- [ ] Obtained NAT translation mappings when source/destination IPs or ports differ across captures.
- [ ] Checked whether **load balancers/TCP proxies/SYN proxies/service meshes** open separate connections.
- [ ] Did not confuse a proxy SYN/ACK with backend application readiness.
- [ ] Distinguished **RST active reject, ICMP reject, silent drop, and TCP timeout** via packet/log evidence.
- [ ] Included a **positive control** from an authorized source and a **negative control** from a prohibited source to the matching destination/port.
- [ ] Did not treat an intended policy deny as an outage for authorized users.
- [ ] When suspecting a SYN flood, examined **SYNs/s, completed connections, backlog/SYN cookies, pps, conntrack, legitimate user impact, and source patterns**.
- [ ] Avoided labeling traffic an "attack" solely from repeated SYNs or one Wireshark filter.
- [ ] Separated TCP failures from **TLS certificate/SNI/authentication, HTTP statuses, and application permissions**.

### 25.6. Reporting and Remediation

- [ ] Structured reports into **OBSERVED / LIKELY / NOT PROVEN / NEXT ACTION**, avoiding claims beyond evidence.
- [ ] Specified **capture location, interface, time window, direction, filter, drops, 5-tuple, and TCP flags/Seq/Ack**.
- [ ] Cited **firewall rule ID, NAT state, service owner, config revision, and log correlation** when stating root cause.
- [ ] Applied route/ACL/proxy/service port changes with **approval, canary, rollback, and post-change validation**.
- [ ] Re-tested both **handshake for authorized sources** and **deny for unauthorized sources** after remediation.
- [ ] Protected pcaps, logs, and investigative artifacts per **privacy/security retention**, keeping raw payloads/tokens secure.

**Conclusion:** The three packets **SYN → SYN/ACK → ACK** mark TCP state establishment, but reading them accurately requires understanding **sequence space, TCP flags, negotiated options, capture points, NAT/firewall/proxy paths, and capture fidelity**. A pcap tells you **which packets were observed at that point**, not whether every packet reached the peer or whether the application is healthy. Reliable investigation **narrows hypotheses hop by hop, verifies both directions, and applies positive/negative controls**, while cleanly separating TCP connection faults from TLS, authorization, and business logic.

### References

- [RFC 9293 — Transmission Control Protocol (TCP)](https://www.rfc-editor.org/rfc/rfc9293): TCP header, sequence space, flags, handshake, and state machine.
- [RFC 7323 — TCP Extensions for High Performance](https://www.rfc-editor.org/rfc/rfc7323): Window Scale, TCP Timestamps, and PAWS.
- [RFC 2018 — TCP Selective Acknowledgment Options](https://www.rfc-editor.org/rfc/rfc2018): SACK Permitted and SACK blocks.
- [RFC 5681 — TCP Congestion Control](https://www.rfc-editor.org/rfc/rfc5681): congestion window and loss-related behavior.
- [RFC 3168 — ECN Addition to IP](https://www.rfc-editor.org/rfc/rfc3168): TCP/IP ECN signaling and congestion indication.
- [RFC 7413 — TCP Fast Open](https://www.rfc-editor.org/rfc/rfc7413): data in SYN and TCP Fast Open effects.
- [RFC 4987 — TCP SYN Flooding Attacks and Common Mitigations](https://www.rfc-editor.org/rfc/rfc4987): SYN flooding, SYN cookies, and defensive strategies.
- [RFC 5737 — IPv4 Address Blocks Reserved for Documentation](https://www.rfc-editor.org/rfc/rfc5737): documentation IP ranges.
- [Wireshark User's Guide — Display Filters](https://www.wireshark.org/docs/wsug_html_chunked/ChapterWork.html): reading and filtering packets in Wireshark.
- [Wireshark Display Filter Reference — TCP](https://www.wireshark.org/docs/dfref/t/tcp.html): flags, sequence, acknowledgment, options, and analysis fields.
- [Wireshark User's Guide — Follow TCP Stream](https://www.wireshark.org/docs/wsug_html_chunked/ChAdvFollowStreamSection.html): analyzing a single TCP stream properly.
- [Wireshark TShark Manual](https://www.wireshark.org/docs/man-pages/tshark.html): extracting packet fields from pcap via CLI.
- [tcpdump Manual](https://www.tcpdump.org/manpages/tcpdump.1.html): pcap capture/read options and output format.
- [pcap-filter Manual](https://www.tcpdump.org/manpages/pcap-filter.7.html): BPF capture filter syntax.
- [Linux Kernel — Networking Documentation](https://docs.kernel.org/networking/index.html): network stack/offload features per implementation.
- [NIST SP 800-94 — Guide to Intrusion Detection and Prevention Systems](https://csrc.nist.gov/pubs/sp/800/94/final): IDS/IPS deployment, visibility, and operational constraints.
- [NIST SP 800-61 Rev. 3 — Incident Response Recommendations](https://csrc.nist.gov/pubs/sp/800/61/r3/final): investigation workflow and evidence preservation.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): log provenance and sensitive data handling.
