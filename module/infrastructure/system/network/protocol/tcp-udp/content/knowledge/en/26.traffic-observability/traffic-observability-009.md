# Limitations of Inferring from a Single-Sided Capture

A packet capture is a record of packets observed at a single vantage point over a specific period. It is invaluable for inspecting handshakes, sequence numbers, ACKs, retransmissions, packet sizes, and transmission pacing. However, **a capture from one side is not a complete record of the entire path**. It only shows what appeared at that capture point, as collected by that tool and hardware.

If a client capture shows SYN being sent out without seeing SYN-ACK return, we know the client-side capture did not record a SYN-ACK during the observation window. We cannot yet conclude that SYN failed to reach the server, that the server did not reply, or that a specific firewall dropped the packet. The packet might have been lost at any hop, the response might have taken another path, the capture might have dropped packets, or the chosen interface might not see return traffic.

To diagnose confidently, distinguish **direct observations**, **inferences consistent with the observation**, and **verified root causes**. Combining captures at both ends or multiple hops with socket state, application logs, firewall/NAT counters, interface counters, and synchronized timestamps narrows down where the fault lies.

## 1. Captures Only Observe a Single Vantage Point

A vantage point is the location where packets are collected. It can be:

- A network interface on the client machine.
- A network interface on the server.
- The WAN or LAN port of a router/firewall.
- A switch SPAN/mirror port.
- A network TAP placed on a cable segment.
- A virtual switch, container bridge, or tunnel interface.

Each location sees a different slice of the flow:

```mermaid
flowchart LR
    C[Client] -->|A: client capture| R[Router / NAT / Firewall]
    R -->|B: LAN capture| S[Server]
    S -->|Response| R
    R -->|Response| C
    A1[Capture A] -.-> C
    B1[Capture B] -.-> S
    R1[Capture WAN/LAN] -.-> R
```

For example, a capture at the client can see packets before they leave the NIC or after they are delivered up the network stack, depending on the capture mechanism. A capture at the server only sees packets that reached the server's capture hook; it does not reveal which hops they traversed beforehand. A capture at the WAN gateway can see public addresses before DNAT, whereas a capture on the LAN behind DNAT sees translated private addresses.

Therefore, when reading any capture, always ask:

1. Which host and interface was the capture taken on?
2. Is it before or after NAT, firewall, proxy, or tunnel?
3. Does it observe inbound, outbound, or both directions?
4. Were packets captured at the network stack, virtual switch, NIC, or wire?
5. Does the capture timeframe cover the entire incident?

Without answers to these questions, an isolated packet trace is very easy to over-interpret.

## 2. What a Capture Can Prove

If a capture is valid, suffered no packet loss, and sits at the right point, it can prove packets were observed at that point with the decoded fields.

Examples:

- A SYN with specific source/destination IP and port appeared in the capture.
- A SYN-ACK appeared at the captured interface.
- A TCP segment carried a specific sequence number, ACK number, flags, and window field.
- A UDP datagram with a specific source/destination port and length was observed.
- Two packets appeared separated by a certain time delta according to capture timestamps.
- A packet carried visible payload or payload truncated at the snap length.

Yet a single-sided capture typically cannot prove:

- The packet reached the application at the remote end.
- The application read, parsed, or processed the payload.
- A packet's absence from the capture means it did not exist on the network.
- A specific firewall dropped the packet.
- A TCP retransmission was definitely caused by path packet loss of the prior packet.
- A UDP datagram missing from the capture was definitely lost on the network.
- A timestamp on one host is the exact moment the packet appeared on the wire.

The difference lies between “not observed at the capture point” and “did not happen.” These two statements are not equivalent.

## 3. TCP Example: Seeing SYN Without Seeing SYN-ACK

Suppose the client runs:

```bash
curl --connect-timeout 5 https://198.51.100.20:443/
```

The client capture records:

```text
10.0.0.15:51000 -> 198.51.100.20:443  SYN
10.0.0.15:51000 -> 198.51.100.20:443  SYN retransmission
10.0.0.15:51000 -> 198.51.100.20:443  SYN retransmission
```

No SYN-ACK appears in the same capture. What is observed is that the client-side capture recorded the SYN and its retransmissions, while recording no returning SYN-ACK during that window.

Multiple possibilities remain open:

- SYN failed to leave the host due to a local, routing, or driver issue past the capture hook.
- SYN left the client but was dropped in transit.
- SYN reached the server, but a firewall or server did not respond.
- Server sent SYN-ACK, but it was dropped on the return path.
- The response took a different interface or asymmetric route unseen by the capture.
- The capture missed SYN-ACK due to a filter, buffer overflow, wrong interface, or misaligned capture window.

You cannot conclude “the server is down” or “the firewall blocked the port” from the client capture alone. The next step is checking client routing/sockets, capturing at the WAN/LAN gateway, and capturing at the server during the same test attempt.

## 4. TCP Example: Seeing SYN-ACK on One Side While the Client Times Out

If a server capture shows incoming SYN and outgoing SYN-ACK, that proves the server-side capture observed both SYN and SYN-ACK at that point. It does not prove the client received SYN-ACK.

If the client never records SYN-ACK, the response may have been lost past the server capture point, dropped by NAT/firewall, sent along a broken return route, or missed by the client capture. Checking bidirectional routing and capturing at the gateway clarifies where the response went.

If the client capture sees SYN-ACK without a final ACK, the client stack may not have sent ACK, the ACK packet may have been lost past the capture point, the capture may have dropped it, or the client process/socket may have been torn down. Correlate server socket state and server-side packets to see whether the server received the final ACK.

The TCP handshake is:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN
    S->>C: SYN-ACK
    C->>S: ACK
    Note over C,S: All three steps must be observed at appropriate points
```

A capture seeing only one or two steps cannot fully describe the state at both endpoints. The same packet can appear at one point yet vanish before the next point.

## 5. ACKs and Retransmissions Must Be Interpreted Carefully

TCP ACK is a transport-layer acknowledgment. The ACK number usually confirms the next byte expected by the receiver; ACKs can be cumulative and may carry SACK information. An ACK does not confirm that the application read or processed the bytes.

When a capture shows duplicate ACKs or retransmissions:

- Path packet loss may have occurred.
- Packets may have arrived out of order, causing the receiver to repeat ACKs for the missing byte.
- An ACK may have been lost, making the sender retransmit even though the receiver already got the data.
- The capture may have dropped a segment, causing the analyzer to infer a false gap.
- TSO/GSO/GRO/LRO may make host-observed packets look different from wire segments/frames.

Wireshark uses heuristics to apply labels such as **TCP Retransmission**, **Fast Retransmission**, **Duplicate ACK**, or **Previous segment not captured**. These are inferences from observed packets, not independent proof of a physical cause.

### Example: Lost ACK vs. Lost Data

Suppose the sender transmits byte sequences 1000–1999. The receiver gets all the data and sends ACK 2000, but the ACK is lost on the return path. Seeing no ACK within its timeout, the sender retransmits bytes 1000–1999. The receiver gets the duplicate segment, discards the already-received bytes, and resends ACK.

If you capture only at the sender, you see the retransmission without seeing the first ACK. That does not prove the receiver never received the data. A capture at the receiver can show that the initial data arrived and the ACK was transmitted.

## 6. UDP: No Standard ACK to Prove Packet Loss

Base UDP has no sequence numbers, ACKs, or retransmissions at the transport layer. Hence, a sender-side capture showing a datagram reaching the capture hook does not prove the receiver got it. Likewise, a receiver-side capture lacking the datagram is not enough to confirm whether it was lost on the network, filtered by a firewall, or dropped by the capture.

To measure loss/reordering/duplicates in a UDP application, payloads should carry:

- Message IDs or sequence numbers.
- Timestamps or deadlines when latency analysis is needed.
- Session/flow identifiers when multiple flows coexist.
- Feedback mechanisms or receiver telemetry when delivery confirmation is required.

For example, the sender sends sequences 100, 101, 102, 103; the receiver records only 100, 102, 103. We can state that the receiver application/capture did not observe sequence 101 within the observation scope. To conclude datagram 101 was lost on the network, we must rule out capture drops, filters, socket overflows, firewall drops, and cases where the application discarded the datagram.

If the application receives datagram 101 after 102, that is reordering. If it receives sequence 102 twice, that is a duplicate within the application's view; you must check whether duplication came from application retries, network duplication, or capture artifacts.

## 7. NAT, Firewalls, and Proxies Alter What Captures See

NAT can rewrite source/destination IPs and ports. Captures before and after NAT therefore show different tuples even for packets belonging to the same logical flow.

| Capture point | Observable tuple |
|---|---|
| LAN before SNAT | 10.0.0.15:51000 -> 198.51.100.20:443 |
| WAN after SNAT | 203.0.113.8:62001 -> 198.51.100.20:443 |
| Server behind DNAT | May see public source and private destination depending on NAT rule |
| Behind reverse proxy | Backend server sees proxy IP/port instead of original client socket |

When comparing captures on both sides, do not match solely on IP/port. Check timestamps, protocol, TCP sequence/ACK, payload length, NAT conntrack state, and mapping logs. With TCP-terminating proxies, client-to-proxy and proxy-to-server are **two separate TCP connections** with independent sequence numbers and handshakes.

A firewall can drop a packet after it was captured at the ingress interface. If a capture sees a packet enter a router but not leave its egress interface, suspect filtering, routing, NAT, or forwarding failure; check firewall counters/logs and routes to distinguish them.

A capture at the server does not show whether an upstream firewall received the packet. A capture at the WAN router does not prove the packet was delivered to the server.

## 8. Encryption Obscures Application Contents

TLS encrypts application payloads. Captures can still reveal IPs/ports, TCP sequence/ACK, packet sizes, timing, retransmissions, and partial handshake metadata, but HTTP or RPC contents inside are unreadable without appropriate decryption keys.

QUIC runs over UDP and encrypts most transport/application metadata after the handshake. A UDP capture reveals datagram sizes, timing, addresses, and certain header bits, without exposing stream frames or business messages.

When you need to know which messages an application sent/received, combine:

- Application logs carrying request/trace IDs.
- Metrics on bytes/messages parsed and processed.
- TLS/QUIC key logs in authorized test environments if capture decryption is required.
- Proxy logs or tracing at the TLS termination point.
- Server/client instrumentation recording business state.

Never infer “the application never sent the request” simply because Wireshark displays encrypted data or cannot decode the payload.

## 9. Offloads Make Host Captures Differ from Wire Captures

NICs and kernels perform optimizations such as:

- **TSO (TCP Segmentation Offload):** the host hands a large buffer to the NIC; the NIC splits it into multiple TCP segments when transmitting onto the wire.
- **GSO (Generic Segmentation Offload):** the kernel defers packet segmentation to lower layers.
- **GRO (Generic Receive Offload):** the kernel merges multiple received packets into a larger buffer.
- **LRO (Large Receive Offload):** the NIC/driver coalesces incoming packets as supported.
- **Checksum offload:** the NIC computes or verifies checksums on behalf of the CPU.

As a result, a host capture can show packets larger than MTU, coalesced packets, or seemingly invalid outbound checksums before the NIC computes the real checksum. This is not necessarily a wire-level error.

When you need to verify true frame sizes, packet segmentation, or wire checksums, use a TAP or SPAN at an appropriate point, or test in a lab environment with controlled offload settings. Do not toggle offloads arbitrarily on production systems, as that can impact CPU and performance.

## 10. Captures Can Drop Packets Too

Not all packet loss shown in analysis is network loss. The capture process itself can drop packets:

- Insufficient kernel capture/ring buffers.
- CPU unable to keep up with packet rates.
- A capture filter excluding needed packets.
- Snap length too short, truncating payloads.
- NIC/driver dropping packets before reaching the capture hook.
- An oversubscribed SPAN/mirror port when aggregate traffic exceeds the mirror port's speed.
- Slow disk writes or full storage for the capture process.
- Capturing only one interface while traffic traverses another.

Distinguish:

- **Network loss:** packets never reach the endpoint because they were lost in transit or dropped by network devices.
- **Capture loss:** packets may have traversed the network point, but the tool failed to record them.
- **Application/socket drop:** packets arrived at the host, but were dropped by local firewall, socket buffer, kernel queue, or application before processing.

When using tcpdump, check end-of-session statistics for packets received by filter, packets captured, and packets dropped by kernel. Exact counting behavior depends on OS/libpcap. If the capture reports drops, do not treat gaps in the trace as proof of network packet loss.

## 11. Capture Filters, Display Filters, and Snap Length

Capture filters determine which packets are recorded into the file. Display filters only determine which packets are shown after capture.

BPF capture filter example:

```bash
sudo tcpdump -i eth0 -nn -s 0 -w client.pcap 'host 198.51.100.20 and tcp port 443'
```

This filter records only TCP port 443 traffic involving the specified host. If the issue involves DNS, ICMP, or other UDP traffic, those packets will be absent from the file.

Wireshark display filter examples:

```text
tcp.stream eq 0
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
udp.port == 5353
icmp || icmpv6
```

Display filters can be changed to inspect different packets within the same file; packets excluded by a capture filter cannot be recovered from that file.

Snap length (the `-s` parameter) caps how many bytes are saved per packet. `-s 0` generally asks libpcap to capture full packets per platform limits; capturing full payloads produces larger files and stores sensitive data. If only headers are needed, a smaller snap length may suffice, though payloads and some application protocols cannot then be decoded.

## 12. Timestamps and Latency Measurement Limits

Timestamps in a capture reflect when the device/capture stack recorded each packet. They may be software timestamps or hardware timestamps, with differing placement and precision.

A single-sided capture can measure intervals between packets observed at that exact point, such as inter-arrival time or the gap between SYN and SYN-ACK if both directions pass the capture hook. However, it cannot measure one-way latency from client to server on its own because it lacks timestamps from both ends.

To compare timestamps across two machines:

- Synchronize clocks via NTP/PTP suited to the required accuracy.
- Record clock error margins and timestamp types (software/hardware).
- Prefer hardware timestamps when precise wire-level timing is needed and supported by devices.
- Ensure both captures share the same time reference without clock steps mid-session.

RTT can be estimated at one endpoint if the capture sees both outgoing packets and corresponding replies, provided pairs are matched accurately. TCP delayed ACK, cumulative ACK, piggybacking, and retransmissions can break naive pairing.

## 13. Sampling and Interface Counters Have Limits Too

Some systems sample packets instead of capturing every packet to lower overhead. Sampling is helpful for trends and traffic profiles, but can miss short bursts, small flows, or rare packets. Never use a sampled trace to assert that a specific packet did or did not occur.

Interface counters such as RX/TX bytes, packets, errors, and drops are typically aggregate counters per interface or queue. They do not distinguish applications, flows, retransmissions, or useful payloads. Counters can reset when interfaces/devices restart, and byte accounting scope varies by driver.

When comparing counters over time, take deltas between two readings and note timestamps, interface state, resets/reboots, and units. To attribute traffic to a specific flow, filter by 5-tuple or use appropriate flow telemetry.

## 14. Correlating Flows Across Multiple Observation Points

When captures exist at client, gateway, and server, build a timeline and match packets using appropriate signals:

1. Protocol and 5-tuple (source/destination IP, source/destination port, protocol).
2. TCP sequence number, ACK number, flags, and payload length.
3. Application-supplied UDP payload IDs/sequence numbers.
4. Timestamps, accounting for clock offset and error margin.
5. NAT mapping/conntrack entries when tuples change.
6. Proxy connection IDs or trace/request IDs when a proxy terminates and opens a new TCP connection.

Packets in two captures will not always share identical tuples. NAT rewrites tuples; proxies create two connections; tunnels add headers; load balancers can shift paths. Matching solely by source/destination port can mislink flows reusing ports over time.

### Two-Sided Timeline Example

| Time | Client capture | Server capture | Assessment |
|---|---|---|---|
| t0 | Outgoing SYN | SYN not seen | Packet may not have reached server or server capture missed it |
| t1 | SYN retransmission | SYN appears | Delay occurred or first packet was not recorded at server |
| t2 | SYN-ACK not seen | Outgoing SYN-ACK | Response left server capture point yet did not appear at client |
| t3 | Final ACK not seen | SYN retransmission | Check return path and client-side capture |

This table only illustrates trace correlation. Only once capture coverage, timestamps, and mappings are verified can you conclude packets were lost between two points.

## 15. Investigation Workflow When Only One Capture Exists

When only a single-sided capture is currently available, follow this sequence:

1. Document the exact host, interface, position relative to NAT/proxy, and capture direction.
2. Verify start/end times cover the entire incident.
3. Check capture filter, snap length, capture drop counters, and file completeness.
4. Identify the flow by protocol, addresses, ports, and timestamps.
5. For TCP, read handshake, sequence/ACK, window, FIN/RST, and retransmissions along the timeline.
6. For UDP, look for sequence/message IDs or application telemetry; if absent, document the loss-detection limitation.
7. Correlate socket state and application logs on the captured host itself.
8. List hypotheses consistent with the trace, distinguishing supported hypotheses from untested ones.
9. Request additional captures at the next hop along the path or at the peer.
10. Do not blame the firewall, ISP, server, or application without evidence at the relevant boundary.

## 16. Multi-Point Capture Workflow for Verification

When additional data can be collected, execute a controlled test:

1. Record start time, client/server IPs, ports, protocol, and request/trace ID.
2. Capture simultaneously at client and server; add WAN/LAN gateway if NAT/firewall is suspected.
3. Use a capture filter broad enough not to exclude ICMP, TCP control packets, or related UDP.
4. Use a snap length suited to the goal; protect capture files because payloads can hold sensitive data.
5. Record capture drop and interface drop statistics at every point.
6. Synchronize clocks or record exact clock offsets.
7. Trigger a single easily correlated request with an ID and log timestamps at both applications.
8. Compare packets at each boundary: ingress, egress, post-NAT, and socket endpoint.
9. Cross-check firewall logs, conntrack/NAT state, socket queues, and application logs.
10. Repeat once after changing a single variable to confirm the hypothesis.

If a gateway capture sees an ingress packet without egress, inspect forwarding, ACL/firewall, NAT rules, routing, and gateway drop counters. If gateway egress sees the packet while the server does not, inspect switch/VLAN, host NIC, host firewall, and server capture setup. If the server sees the packet while the application does not process it, inspect socket bind, receive queue, parser, process, and application logs.

## 17. Useful Tools

### Linux

Capture:

```bash
sudo tcpdump -i eth0 -nn -s 0 -B 4096 -w trace.pcap 'host 198.51.100.20'
```

Inspect interfaces and sockets:

```bash
ip -s link show dev eth0
ss -ti
ss -u -a -m
```

The `-B 4096` parameter requests a larger capture buffer in KiB on supporting tcpdump/libpcap versions. It can reduce capture drops, though it does not guarantee zero loss. Monitor end-of-session statistics and CPU/disk resources.

### Windows

Windows can use Wireshark/Npcap or Packet Monitor (pktmon) to collect packets across different networking components. Syntax and filtering capabilities depend on Windows version. When comparing with Linux captures, record the exact interface/component and capture point rather than treating two vantage points as equivalent.

### Wireshark

Common display filters:

| Filter | Purpose |
|---|---|
| tcp.stream eq 0 | Follow a single TCP stream |
| tcp.flags.syn == 1 | Find segments with SYN |
| tcp.analysis.retransmission | View analyzer-inferred retransmissions |
| tcp.analysis.duplicate_ack | View detected duplicate ACKs |
| tcp.window_size | Inspect decoded window information |
| udp | View UDP datagrams |
| icmp \|\| icmpv6 | View ICMP/ICMPv6 messages |

`tcp.analysis.*` labels are heuristics based on the available trace. Inspect neighboring packets and check capture drops before treating them as proof of network loss.

## 18. Security and Privacy When Capturing Packets

Packet captures can contain sensitive information:

- Cookies, tokens, or authentication headers if traffic is unencrypted.
- Business payloads, personal data, or identifying information.
- DNS queries, internal IP addresses, and network topology.
- TLS/QUIC metadata such as endpoints, timing, and traffic sizes.

Capture only the needed scope and duration, restrict file access permissions, protect files in transit/at rest, and enforce appropriate retention. If only headers are needed, consider shorter snap lengths or tighter capture filters. Never send captures containing sensitive data outside the organization without approval.

## 19. Common Misconceptions

**“A packet missing from the capture means it was never sent.”** Incorrect. The packet may have crossed another interface, been excluded by a capture filter, been dropped during capture, or occurred outside the capture window.

**“Seeing SYN at the client means the server received SYN.”** Incorrect. A client capture only proves the packet appeared at the client point; server or gateway captures are needed to verify arrival.

**“Not seeing SYN-ACK means the server did not reply.”** Incorrect. The response could have been lost on the return path, routed differently, or missed by the capture.

**“Wireshark marking a retransmission means the network definitely lost the prior segment.”** Incorrect. It could stem from loss, reordering, ACK loss, capture loss, or offload artifacts.

**“A UDP datagram missing from the receiver capture means the network dropped it.”** Incorrect. It may have been filtered, dropped by socket overflow, ignored by the app, or missed by the capture.

**“Host captures always match packets on the wire.”** Incorrect. TSO/GSO/GRO/LRO and checksum offload can alter how packets appear in host captures.

**“One capture can measure accurate one-way latency.”** Incorrect without timestamps at both ends and proper clock synchronization.

**“Both-end captures can always be matched by IP/port.”** Incorrect when NAT, proxies, tunnels, load balancers, or port reuse are present; sequence numbers, mappings, and application IDs are also needed.

## 20. Checklist Before Concluding from a Packet Trace

Before writing an incident conclusion:

1. Identify the exact vantage point, interface, direction, and position relative to middleboxes.
2. Verify capture filter, snap length, capture timeframe, and packet-drop counters.
3. Distinguish observed packets from packets inferred to have reached an endpoint.
4. For TCP, check handshake, sequence/ACK, retransmissions, windows, and socket state.
5. For UDP, use sequence IDs/telemetry to separate loss, duplicates, and reordering.
6. Account for NAT, firewalls, proxies, asymmetric routing, and tunnels.
7. Account for encryption and limits on decodable content.
8. Account for TSO/GSO/GRO/LRO, checksum offload, and SPAN oversubscription.
9. Check timestamps, clock offsets, and timestamp types before computing latency.
10. Correlate captures with application logs, interface counters, and middlebox state.
11. State confidence levels explicitly: direct observation, consistent hypothesis, or verified cause.
12. When end-to-end conclusions are required, collect captures at the next boundaries and the remote endpoint.

A single-sided packet capture is valuable evidence of what one observation point recorded, not the full story of a connection. Sound interpretation ties every claim to its vantage point, checks for capture drops or transformations, and verifies the path at relevant boundaries. When data is insufficient, the most accurate conclusion states what was observed, which hypotheses remain open, and which additional captures will separate them.
