# TCP Segments and UDP Datagrams

## Learning Objectives

After this lesson, you will be able to:

1. Explain where a **TCP segment** and **UDP datagram** sit in the OSI/TCP-IP models and how they are encapsulated inside an IP packet.
2. Read the key fields of TCP and UDP headers, especially ports, sequence number, acknowledgment number, flags, length, window, and checksum.
3. Analyze a TCP flow with handshake, data transfer, acknowledgment, and retransmission; contrast it with how UDP sends independent datagrams.
4. Choose TCP or UDP based on application requirements and recognize security implications: stateful filtering, address spoofing, SYN floods, UDP amplification, and transport encryption.
5. Use Wireshark or `tcpdump` to observe and interpret packets without confusing network symptoms with proof of an attack.

## 1. Where Do TCP Segments and UDP Datagrams Sit in the Network?

In the **OSI** model, both TCP (Transmission Control Protocol) and UDP (User Datagram Protocol) are placed at **Layer 4 – Transport**. In the **TCP/IP** model, they belong to the transport layer, above IP and below application protocols like HTTP, DNS, or real-time protocols.

- A **TCP segment** is TCP's data unit, consisting of a *TCP header* and application-provided data (if any). TCP provides a **bidirectional byte stream** with connection setup, ordering, acknowledgments, and retransmission.
- A **UDP datagram** consists of a *UDP header* and an application message. UDP provides **connectionless message delivery at the UDP layer**, without built-in guarantees of delivery, ordering, or single delivery.
- Both use **ports** so the operating system can dispatch data to the right application/socket; the source–destination IP pair enables routing across networks.

```text
Application:    HTTP, DNS, SSH, VoIP, QUIC, ...
                      |
Transport:      TCP segment     or     UDP datagram
                      |                    |
Internet:          IPv4 / IPv6 packet (IP header + transport payload)
                      |
Link:             Ethernet frame / Wi-Fi frame / ...
                      |
Physical:        electrical, optical, or radio signals
```

For example, when a browser reaches a server via **HTTPS over HTTP/2**, application data is typically encrypted with TLS and carried over TCP; when using **HTTP/3**, data travels over QUIC on UDP. Thus, **UDP does not imply lack of security or application-level reliability**: QUIC adds encryption, acknowledgments, retransmission, and congestion control at the protocol layer running over UDP.

### Distinguishing Easily Confused Concepts

| Concept | Unit / Structure | Role |
|---|---|---|
| TCP segment | TCP header + TCP data portion | Carries a chunk of the TCP byte stream |
| UDP datagram | UDP header + one UDP message | Preserves message boundaries sent by the application |
| IP packet (IP datagram) | IP header + payload, e.g., TCP/UDP | Carries information for forwarding across networks |
| Ethernet frame | Link header/trailer + IP packet | Delivers data over a single Ethernet link |

The word **datagram** can appear for both IP and UDP. Always clarify whether you mean an *IP datagram* or a *UDP datagram*. Normally one IP packet holds one TCP segment or UDP datagram, though IP fragmentation can split parts of an IP datagram across multiple IP fragments.

## 2. Structure of a TCP Segment

### 2.1. Header Fields

A TCP header is **at least 20 bytes** and at most **60 bytes** per the *Data Offset* field. It can exceed 20 bytes when carrying options such as MSS, Window Scale, SACK Permitted, or Timestamps.

```text
  0                      15 16                     31
 +------------------------+------------------------+
 |    Source Port (16)    | Destination Port (16)  |
 +------------------------+------------------------+
 |                 Sequence Number (32)            |
 +-------------------------------------------------+
 |              Acknowledgment Number (32)         |
 +-----+----------+--------+-----------------------+
 |Data | Reserved | Flags  |     Window (16)       |
 |Off. |          |  (8)   |                       |
 +------------------------+------------------------+
 |     Checksum (16)      |   Urgent Pointer (16)  |
 +------------------------+------------------------+
 |        Options + Padding (if any)               |
 +-------------------------------------------------+
 |               Application Data ...              |
 +-------------------------------------------------+

 Each full row represents 32 bits (4 bytes).
```

| Field | Width | Practical Meaning |
|---|---:|---|
| Source Port / Destination Port | 16 bits each | Source and destination ports; together with IPs and protocol, identify a flow. |
| Sequence Number (SEQ) | 32 bits | Numbers **bytes** in each direction of the connection for reordering and acknowledgment. |
| Acknowledgment Number (ACK number) | 32 bits | When the ACK flag is set, indicates the **next byte** expected by the receiver; cumulative acknowledgment. |
| Data Offset | 4 bits | Number of **4-byte** words in the TCP header: value 5 equals 20 bytes. |
| Flags / Control bits | Commonly 8 bits | Controls connection setup, teardown, reset, and other behaviors. |
| Window | 16 bits | Advertised receive window, scaled by any negotiated Window Scale factor. |
| Checksum | 16 bits | Detects transmission errors over header, payload, and IP pseudo-header; **does not** authenticate identity. |
| Urgent Pointer | 16 bits | Associated with the URG flag; rarely used in modern applications. |
| Options + Padding | Variable | MSS, Window Scale, SACK, Timestamp; padding aligns the header to 4-byte boundaries. |

A TCP segment can carry **no application data**, such as SYN, SYN-ACK, or a pure ACK. Conversely, one application write call does not strictly correspond to one TCP segment: TCP is a *byte stream* and may coalesce or split data based on MSS, buffers, transmission algorithms, and OS/NIC offloading.

### 2.2. Key Flags

| Flag | Meaning | Analytical Indicator |
|---|---|---|
| `SYN` | Synchronizes sequence numbers when opening a connection | Normally at handshake start; **consumes one SEQ number**. |
| `ACK` | Acknowledgment number field is valid | Normally set on segments after the initial SYN. |
| `FIN` | Sender has finished sending data in one direction | Closes one direction of the connection; **consumes one SEQ number**. |
| `RST` | Resets/aborts the connection | Can come from an application, OS, or network device; does not by itself prove an attack. |
| `PSH` | Hints to deliver buffered data to the application promptly | **Does not** define message boundaries. |
| `URG` | Urgent Pointer is valid | Rare; applications should not build protocols relying on it. |
| `ECE`, `CWR` | Supports Explicit Congestion Notification (ECN) | Related to congestion signaling when both peers support ECN. |

### 2.3. TCP Three-Way Handshake and Byte Numbering Example

Suppose client `203.0.113.10:51514` connects to server `198.51.100.20:443`. Both IP addresses belong to documentation ranges and do not represent a real server. SEQ numbers in this example are simplified for easy math; in real implementations, initial sequence numbers are far less predictable.

```text
Client: 203.0.113.10:51514                 Server: 198.51.100.20:443

   SYN, SEQ=1000                ------->
                                <-------  SYN, ACK, SEQ=5000, ACK=1001
   ACK, SEQ=1001, ACK=5001      ------->

   DATA, SEQ=1001, LEN=1200     ------->
                                <-------  ACK=2201
```

Explanation:

1. The client sends `SYN` with initial SEQ 1000.
2. The server acknowledges the SYN with `ACK=1001` and sends its own SYN with initial SEQ 5000.
3. The client acknowledges with `ACK=5001`. Both sides can begin transferring TCP data; any TLS handshake runs on top of TCP.
4. The client sends **1,200 bytes** starting at SEQ=1001, so upon contiguous receipt, the server acknowledges `ACK=1001+1200=2201`.

Notes when reading counters:

- **SEQ counts bytes, not segments**. After sending `N` bytes, the next SEQ typically advances by `N` (modulo 2³²).
- `SYN` and `FIN` each occupy one position in SEQ space; a pure ACK with no payload generally does not advance SEQ.
- `ACK=2201` means the receiver has contiguously received up through byte 2200 in the client → server direction. It **does not** guarantee the server application has read or processed that data.
- TCP ACKs are **per direction**. Client and server SEQ/ACK streams use two independent number spaces.

During normal teardown, each peer sends `FIN` for its transmit direction and the other acknowledges it. `RST` indicates an abrupt close; not every connection in a capture shows a full FIN sequence if captured mid-flow or amid packet loss.

### 2.4. How Does TCP Provide Reliability?

**Ordering and retransmission.** The receiver uses SEQ to reorder bytes, discard duplicates, and acknowledge contiguously received data. The sender retransmits on timeout or loss signals from ACK/SACK. TCP delivers an ordered byte stream while connected; if delivery cannot complete, the connection fails/errors.

**Flow control.** The receiver's advertised `Window` limits how much unacknowledged data the sender may place into the receive buffer. If `Window=0`, the sender normally waits until buffer space opens. Distinguish this from **congestion control**, which limits in-flight data to avoid overloading the network. The sender must respect both the receive window and congestion limits.

**Selective acknowledgment (SACK).** When supported by both peers, SACK lets the receiver report out-of-order byte blocks received. SACK supplements cumulative ACKs so the sender knows more precisely which gaps to retransmit.

**No built-in encryption.** SEQ, ACK, checksums, and retransmission solve data transport, **not** confidentiality or authentication against an active attacker. Applications typically add TLS (e.g., HTTPS) or an equivalent security layer.

## 3. Structure of a UDP Datagram

The UDP header is fixed at **8 bytes** with just four 16-bit fields:

```text
  0                      15 16                     31
 +------------------------+------------------------+
 |    Source Port (16)    | Destination Port (16)  |
 +------------------------+------------------------+
 |      Length (16)       |      Checksum (16)     |
 +------------------------+------------------------+
 |               Application Data ...              |
 +-------------------------------------------------+
```

| Field | Meaning |
|---|---|
| Source Port | Source port; helps the receiver send replies back to the right socket. |
| Destination Port | Target application port, e.g., UDP/53 for traditional DNS. |
| Length | Length of the **entire UDP datagram**, including the 8-byte header and payload. |
| Checksum | Detects bit errors across the UDP header, data, and IP pseudo-header. |

For example, a **32-byte** DNS message inside a UDP datagram has `UDP Length = 8 + 32 = 40 bytes`. With a 20-byte IPv4 header and no IP options, total IP packet length is `20 + 40 = 60 bytes` (excluding Ethernet or Wi-Fi headers/trailers).

**Checksums in IPv4 and IPv6:**

- In **IPv4**, the UDP checksum may be omitted per standard; on the wire, zero indicates no checksum was generated. Enabling checksums whenever possible remains safer for catching accidental corruption.
- In **IPv6**, the UDP checksum is generally **mandatory**, barring standardized exceptions for specific tunneling scenarios. Never assume a zero checksum is valid in IPv6.
- A checksum **is not a MAC/digital signature**. An attacker can modify data and recompute the checksum, so defending against tampering or eavesdropping requires mechanisms like DTLS, QUIC, or network-layer protection.

### 3.1. What UDP Does and Does Not Do

UDP sends each application message as a separate datagram, preserving **message boundaries** at the socket layer. However:

- Datagrams can be **lost**, **delayed**, **reordered**, or **duplicated**.
- UDP has no built-in three-way handshake, ACKs, retransmission, flow control, or congestion control like TCP.
- A successful `sendto()` call only means the OS accepted the data for sending; it **does not** prove the destination received it.
- A `recvfrom()` call with too small a buffer can truncate the datagram, depending on the OS and API.
- UDP shares the underlying IP infrastructure and remains subject to MTU, routing, NAT, firewalls, and packet loss.

Applications such as live voice/video favor low latency and implement custom adaptation for loss. DNS uses UDP for standard queries but can use TCP when appropriate; DNS also has secured variants. QUIC uses UDP as a substrate to build a secure transport with tailored reliability.

### 3.2. Why Avoid Oversized Datagrams?

UDP does not automatically split one message into multiple smaller datagrams and reassemble them at the receiver. If a UDP datagram exceeds the path MTU, it may trigger **IP fragmentation** or be dropped, depending on IP version, configuration, and network policy.

IP fragmentation carries risks: losing even **one fragment** prevents reassembly of the entire datagram; some firewalls/NATs handle fragments poorly; isolated fragments are hard to inspect. In IPv6, routers do not fragment in transit, so the sender must keep sizes within the path MTU.

Therefore, UDP applications should size payloads to match the actual path MTU, use Path MTU Discovery when appropriate, and adapt sizes dynamically rather than assuming every path has a 1500-byte MTU.

## 4. Comparing TCP Segments and UDP Datagrams

| Criterion | TCP Segment | UDP Datagram |
|---|---|---|
| Transport header | Minimum 20 bytes, may include options | Fixed 8 bytes |
| Connection setup | Stateful connection, usually initiated with three-way handshake | No handshake at the **UDP layer** |
| Data model | Byte stream; does not preserve write boundaries | Message/datagram-oriented |
| Ordering & retransmission | Built-in ACKs, sequencing, and retransmission | Not provided by UDP; upper layers may add them |
| Flow/congestion control | Built-in | Handled by upper protocol/app if needed |
| Packet loss impact | Triggers retransmission and stalls later bytes | Lost datagrams are not automatically recovered |
| Overhead | Larger header and state maintenance; not always slower than UDP | Small header, minimal transport logic; does not guarantee lower real-world latency |
| Encryption/auth | None by default | None by default |
| Common examples | SSH, HTTPS over HTTP/1.1 or HTTP/2, SMTP | Standard DNS, VoIP, QUIC/HTTP/3 |

The decision rests on **application requirements**, not slogans like "TCP is safe, UDP is fast." For example, file transfers need every byte complete and ordered; real-time audio may tolerate minor frame loss to preserve low latency. QUIC shows that a protocol on UDP can still implement ACKs, retransmission, congestion control, and encryption.

## 5. MSS, MTU, Segmentation, and Fragmentation

These are four distinct concepts:

- **MTU (Maximum Transmission Unit):** the maximum IP packet size a link/path can carry without IP-level fragmentation. Ethernet MTU is commonly 1500 bytes, though real paths can be smaller.
- **MSS (Maximum Segment Size):** the maximum number of **TCP payload bytes** a receiver advertises it can accept per TCP segment. MSS is typically announced in TCP SYN; it excludes TCP/IP headers.
- **TCP segmentation:** splitting a byte stream into TCP segments fitting MSS and transmit limits; the receiver reconstructs the stream by SEQ.
- **IP fragmentation:** splitting an IP datagram into fragments at the IP layer where permitted. TCP segmentation is not the same as IP fragmentation.

Example with **MTU = 1500 bytes**, 20-byte IPv4 header, and 20-byte TCP header (no extra options on data segments):

```text
Reference TCP MSS = 1500 - 20 (IPv4) - 20 (TCP) = 1460 bytes
With 40-byte IPv6 base header and 20-byte TCP header:
Reference MSS     = 1500 - 40 (IPv6) - 20 (TCP) = 1440 bytes
```

These are illustrative under the stated assumptions. TCP options, IPv6 extension headers, tunnels/VPNs, PPPoE, and path MTUs reduce available payload space. **MSS is negotiated during TCP setup; MTU is the path transmission limit**, and both must be considered together to prevent oversized packets.

In sender-side captures, TCP segments may appear larger than MTU due to **TCP Segmentation Offload (TSO/GSO)**: the OS/NIC has not yet split the data into wire-sized segments at the capture point. On the receiver, **GRO/LRO** may coalesce segments before analysis tools see them. Never conclude the network is transmitting oversized frames solely from a single host capture.

## 6. Network Security Perspective

### 6.1. Access Control and Connection State

Firewalls must combine **source/destination IP, protocol, and port** with appropriate identity/policy rules. `TCP/443` and `UDP/443` are **two different protocol flows** despite sharing port number 443; allowing TCP/443 does not automatically allow HTTP/3 over UDP/443.

Stateful firewalls track TCP state via SYN, ACK, FIN, RST, and timeouts. For UDP, devices usually keep **pseudo-session state (connection tracking)** using addresses, ports, and timeouts to permit return traffic. UDP itself has no TCP-equivalent connection state.

**An open port does not mean a secure application.** Authentication, least privilege, attack-surface reduction, source filtering, and encryption remain essential; port filtering is just one defense layer.

### 6.2. Related Threats

| Phenomenon / Threat | TCP or UDP | Mechanism and Typical Mitigations |
|---|---|---|
| SYN flood | TCP | High SYN volume strains queues/state tables; consider SYN cookies, rate limiting, DDoS protection, and tuning. |
| Forged RST or session hijack | TCP | Attacker tries to craft matching segments; defend with unpredictable ISNs, anti-spoofing filters, and TLS at app layer. |
| UDP reflection/amplification | UDP | Spoofs victim source IP so servers send large replies to the victim; deploy anti-spoofing/BCP 38, block open reflectors, rate-limit, harden services. |
| Port scanning / service probing | Both | TCP SYN or UDP probes infer listening services; enforce access control, minimize exposed services, log and monitor. |
| Data exposure or tampering | Both | Transport checksums do not replace encryption/auth; apply TLS, DTLS, QUIC, or suitable protection. |
| Fragmentation evasion | IP carrying TCP/UDP | Incomplete or overlapping fragments complicate parsing; normalize consistently and enforce uniform reassembly/firewall rules. |

**On spoofing:** TCP's handshake makes completing a session with a spoofed source IP harder in many cases, though it does not eliminate all TCP spoofing or attacks. UDP lacks a built-in handshake, making certain UDP services prone to abuse as reflectors if they send large responses to unverified sources.

**On encryption:** TCP + TLS and UDP + QUIC/DTLS secure upper protocol layers. However, IP headers and routing/port metadata generally remain visible even when application payloads are encrypted.

## 7. Observing in Wireshark and tcpdump

Capture packets only on machines/networks you are authorized to administer or inspect. Captures can contain tokens, internal IPs, visited domains, and personal data; store and share them securely.

### 7.1. Wireshark Display Filters

These are **display filters** (filtering already captured packets), distinct from `tcpdump` capture filter syntax.

| Filter | Purpose |
|---|---|
| `tcp` | Show TCP packets. |
| `udp` | Show UDP packets. |
| `tcp.port == 443` | TCP with source or destination port 443. |
| `udp.port == 53` | UDP with source or destination port 53. |
| `tcp.flags.syn == 1 && tcp.flags.ack == 0` | Find initial TCP SYN packets. |
| `tcp.flags.reset == 1` | Find segments with the RST flag set. |
| `tcp.analysis.retransmission` | View packets flagged by Wireshark as TCP retransmissions. |
| `tcp.stream == 0` | View all packets belonging to TCP stream 0 in the capture. |

For example, when troubleshooting HTTPS: find `tcp.flags.syn == 1 && tcp.flags.ack == 0`, check whether SYN-ACK returns, then inspect ACKs and retransmissions. If the TCP handshake finishes yet the application fails, move on to DNS, TLS, HTTP, proxy/firewall policies, and app logs; **TCP success does not prove application success**.

### 7.2. Illustrative tcpdump Commands

These commands run on Linux with `tcpdump`; replace `eth0` with the actual interface name. `-n` disables address/port name resolution, `-i` selects the interface, `-c` caps packet count, and `-s 0` captures full packet lengths permitted by the tool.

```bash
# Capture up to 20 TCP packets involving port 443
sudo tcpdump -ni eth0 -c 20 'tcp port 443'

# Observe UDP packets for traditional DNS
sudo tcpdump -ni eth0 -c 20 'udp port 53'

# Save for Wireshark analysis (treat pcap files as sensitive data)
sudo tcpdump -ni eth0 -s 0 -c 100 -w /tmp/transport-sample.pcap 'tcp or udp'

# Read back the capture with more detail
tcpdump -nn -vv -r /tmp/transport-sample.pcap
```

Common patterns in `tcpdump` output:

```text
Flags [S]   : TCP SYN
Flags [S.]  : TCP SYN + ACK
Flags [.]   : TCP ACK
Flags [P.]  : TCP PSH + ACK
Flags [F.]  : TCP FIN + ACK
Flags [R]   : TCP RST (may appear with other flags)
UDP, length 32 : 32 bytes of UDP payload reported by tcpdump
```

Note: `UDP, length 32` in `tcpdump`'s summary line usually denotes **32 bytes of UDP payload**, whereas the **UDP header's** `Length` field will be **40 bytes** (8-byte header + 32-byte payload). Do not confuse a tool summary label with the header field.

### 7.3. Diagnostic Scenarios

| Observation | May Suggest | Further Verification |
|---|---|---|
| Repeated SYNs with no SYN-ACK in capture | Server not listening, packets filtered, return path lost, or capture missed reverse traffic | Firewall logs, routing, capture point, service status. |
| Heavy TCP retransmissions | Packet loss, congestion, receiver/path issue | RTT, SACK, interface counters, offloads, capture placement. |
| Frequent RSTs | App/OS actively resetting, or middlebox intervention | Identify RST sender, app logs, firewall rules. |
| UDP requests with no response | Server silent, packet loss, UDP filtered, reply to different port, or one-way protocol | Server logs, both ends of path, NAT timeouts, app protocol design. |
| Bad checksum reported on sender capture | Checksum offload hasn't computed checksum yet at capture time | Capture on receiver or disable offload in controlled test environment. |

Tools flag "retransmission" using **heuristics** over visible packets; incomplete captures can mislead them. Always check timestamps, both directions, capture points, and corresponding logs before concluding.

## 8. Self-Check Exercises

**Exercise 1 — Calculate UDP length.** An application sends a 100-byte UDP payload over IPv4 with a 20-byte IP header and no options. Compute the UDP Length and IP Total Length.

**Answer:** UDP Length = `8 + 100 = 108 bytes`; IP Total Length = `20 + 108 = 128 bytes`.

**Exercise 2 — Read TCP ACK.** After completing the handshake, the client sends 600 bytes starting at `SEQ=7001`. The server receives all bytes contiguously without loss. What is the next ACK acknowledging this data?

**Answer:** `ACK = 7001 + 600 = 7601`. The ACK shows the next byte the server expects, not proof the application processed those 600 bytes.

**Exercise 3 — Read firewall policy.** A system allows outbound TCP/443 but blocks outbound UDP/443. HTTP/2 over HTTPS works, while HTTP/3 cannot connect directly. Why?

**Answer:** HTTP/2 typically uses TLS over TCP/443; HTTP/3 uses QUIC over UDP/443. Port 443 is identical, but the **transport protocol** differs, yielding opposite firewall outcomes. Depending on client and server, the browser may fall back to HTTP/2.

**Exercise 4 — Evaluate attack indicators.** You see a host sending many UDP requests with no replies in the capture. Can you conclude it is a UDP flood?

**Answer:** **Not yet.** You must inspect packet rate, size, targets, normal baseline, target logs, return flow, and capture placement. Some UDP applications do not send replies to every datagram.

## 9. Takeaways for Designing and Auditing Secure Networks

- TCP carries an **ordered byte stream**; UDP carries **message-bounded datagrams**. Both rely on IP for forwarding.
- Minimum TCP header is **20 bytes**; UDP header is **8 bytes**. TCP includes SEQ/ACK, flags, and window; UDP has Length without built-in reliability at the UDP layer.
- **Transport checksums detect accidental errors**, providing neither authentication nor encryption. Choose TLS, DTLS, QUIC, or appropriate protections for sensitive data.
- **TCP segmentation differs from IP fragmentation**. Account for MSS, MTU, path properties, VPN/tunnels, and NIC offloads when inspecting pcaps.
- Security rules must distinguish **TCP/port** from **UDP/port** and handle connection state and NAT accurately.
- When analyzing traffic, correlate headers, bidirectional flows, logs, and capture placement before inferring faults or attacks.

### Standards for Further Reference

- [RFC 9293 — Transmission Control Protocol (TCP)](https://www.rfc-editor.org/rfc/rfc9293): TCP header structure, sequence/acknowledgment, and connection mechanics.
- [RFC 768 — User Datagram Protocol](https://www.rfc-editor.org/rfc/rfc768): UDP header format, length, and checksum.
- [RFC 8200 — Internet Protocol, Version 6 (IPv6)](https://www.rfc-editor.org/rfc/rfc8200): IPv6 packets and in-transit fragmentation restrictions.
- [RFC 9000 — QUIC: A UDP-Based Multiplexed and Secure Transport](https://www.rfc-editor.org/rfc/rfc9000): example of a reliable, secure transport built on UDP.
