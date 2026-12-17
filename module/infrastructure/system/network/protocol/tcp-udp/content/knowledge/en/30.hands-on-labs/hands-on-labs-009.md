# Diagnosing a Failed Transfer Session from PCAP and Logs

When a TCP/UDP session becomes slow, loses data, or disconnects unexpectedly, three sources of evidence must be correlated: a **packet capture (PCAP)** showing which packets appeared at an observation point, **application logs** showing what the request/session was doing, and **OS counters** showing whether the host dropped packets or ran out of resources. A standalone PCAP is rarely enough to pinpoint root cause because packets can be lost before the capture point, after the capture point, or right inside a host socket queue.

This hands-on lab uses a repeatable workflow to isolate the right flow, build a timeline, read handshakes/ACKs/retransmissions or UDP sequences, correlate with logs, and write an evidence-backed conclusion. All illustrative addresses, ports, timestamps, and logs are simulated data for instructional use.

After this lesson, you can:

- Preserve original PCAPs/logs and document the capture point, time range, timezone, and clock skew.
- Identify flows by protocol, source/destination IP, and port; trace tuple changes across NAT/proxies.
- Use Wireshark, `tshark`, and `tcpdump` to filter, build timelines, and extract required fields.
- Read TCP handshakes, sequence/ACK numbers, retransmissions, duplicate ACKs, zero windows, FIN, and RST.
- Analyze UDP using application-layer sequence numbers, packet timing, ICMP, and drop counters.
- Correlate packets with connection IDs, request IDs, and timestamps in logs.
- Distinguish network issues, host/socket queue issues, application issues, and capture limitations.
- Write an incident report containing hypotheses, evidence, confidence levels, and next verification steps.

## 1. Investigation Objectives and Principles

### 1.1. What Can a PCAP Answer?

A PCAP records packets observed by a capture mechanism at an interface or network point. It can show:

- Which packets appeared, in what observed order, and at what timestamps.
- Addresses, ports, protocol, sizes, and partial or full payloads if unencrypted.
- TCP handshakes, ACKs, retransmissions, FIN/RST, and advertised windows.
- UDP datagram sizes, frequency, inter-packet intervals, and related ICMP messages.
- Whether a packet appeared at point A but not at point B, provided captures are sufficiently synchronized and complete.

A PCAP alone does not show whether the application processed a request. A TCP ACK confirms bytes were accepted by the receiving TCP stack per TCP semantics; it does not confirm business logic ran or a response committed. For UDP, seeing a datagram on the NIC does not prove the application read it.

### 1.2. What Do Logs Answer?

Application logs can show:

- When a request/session started and ended.
- Connection ID, request ID, stream ID, or correlation ID.
- `connect` errors, timeouts, parse errors, authentication failures, cancellations, or business logic errors.
- Queue wait duration, processing duration, and when responses were written.
- Peer addresses observed by the application behind NAT/proxies.

Logs are useful only with reliable timestamps and clear correlation keys. A line reading "request timeout" does not pinpoint where packets were lost; it must be tied to a flow and PCAP timeline.

### 1.3. Host Counters Help Identify On-Host Drops

NIC, kernel, and socket counters can reveal packets dropped before reaching the application or resource exhaustion:

- Interface/NIC RX/TX errors and drops.
- UDP receive buffer errors.
- TCP retransmissions and listen drops/overflows.
- Socket memory/queues and TCP states.
- CPU/softirq, queue backlog, and file descriptors.
- Capture tool/kernel drop counts for the PCAP session itself.

Counters are usually cumulative. Record start and end values and compute deltas for the exact incident window. Never infer cause from a large cumulative total without knowing when it incremented.

### 1.4. Do Not Conclude Beyond the Observation Point

If a client PCAP shows an outgoing packet that does not appear in a server PCAP, the packet may have been lost in transit between the two points; or the server capture may have used the wrong interface, wrong filter, or dropped packets itself. If a server PCAP shows the packet arriving while the application logged no receipt, investigate stages after capture: NIC/driver, network stack, firewall, socket queue, truncation, and application reader.

A sound conclusion states clearly "packet not seen at capture point X during interval Y" instead of asserting "packet was definitely dropped by router Z" without supporting capture/counter evidence.

## 2. Preparing and Preserving Evidence

### 2.1. Scoping the Incident

Before opening Wireshark, document:

- Affected service and endpoints.
- Protocol (TCP or UDP) and expected application port.
- Start/end times and timezone.
- Clients, servers, proxies, NATs, load balancers, or gateways along the path.
- Specific symptom: connect timeout, request timeout, slow response, datagram loss, disconnect, or reset.
- A successful baseline request/session for comparison if available.

Narrow down to a specific session using timestamp, connection ID, or request ID before inspecting the entire capture file.

### 2.2. Preserving Original Files

Keep original PCAPs and logs read-only, create working copies, and record hashes to detect tampering or changes:

```bash
sha256sum incident.pcap
sha256sum application.log
```

On Windows PowerShell:

```powershell
Get-FileHash .\incident.pcap -Algorithm SHA256
Get-FileHash .\application.log -Algorithm SHA256
```

Record hashes, filenames, sizes, capture times, capture hosts, and interfaces in the incident record. If PCAPs contain sensitive payloads, share only per security policy and restrict access.

### 2.3. Recording Capture Points and Capture Limits

Each file needs metadata:

| Field | Example |
|---|---|
| Capture point | Client host `eth0` |
| Direction | Ingress and egress |
| Interface | `eth0` |
| Capture filter | `host 198.51.100.40 and tcp port 443` |
| Snap length | Full packet or chosen limit |
| Start/end | UTC timestamp |
| Capture drops | Value reported by tool on exit |
| Offload | TSO/GSO/GRO/checksum offload if known |

Whenever possible, capture at both client/server endpoints and at relevant proxies/gateways. A single capture on one host cannot pinpoint every drop location.

### 2.4. Time Synchronization

Correlating logs and PCAPs requires knowing how much machine clocks skew. Record timezone, NTP/PTP status, and estimated clock offset. If clocks cannot be synchronized, prioritize correlation IDs, TCP sequence/ACKs, and intra-host event ordering; never subtract timestamps from two unsynchronized hosts and call the difference one-way latency.

PCAP timestamps are typically stored in epoch time and displayed in the tool's timezone. Standardize on one timezone—usually UTC—before building a timeline.

## 3. Capturing PCAPs Under Control

### 3.1. Capturing with tcpdump

Capture an illustrative TCP flow to a server:

```bash
sudo tcpdump -ni eth0 -s 0 -w tcp-session.pcap \
  'host 198.51.100.40 and tcp port 443'
```

Capture UDP to an application port:

```bash
sudo tcpdump -ni eth0 -s 0 -w udp-session.pcap \
  'host 198.51.100.40 and udp port 5004'
```

`-n` skips reverse DNS, `-i` selects the interface, `-s 0` requests full snap length per tool capability, and `-w` writes the PCAP. Replace the interface, addresses, and ports with those of your authorized environment.

### 3.2. Ring-Buffer Captures for Large Sessions

For long sessions, use ring files to bound disk usage and retain segments near the incident:

```bash
sudo tcpdump -ni eth0 -s 0 -G 300 -W 12 \
  -w 'capture-%Y%m%d-%H%M%S.pcap' \
  'host 198.51.100.40 and tcp port 443'
```

This example rotates files every 5 minutes and retains up to 12 files per `tcpdump` behavior. Check `tcpdump --help`/man pages for your exact version before applying, as naming and overwrite behavior depend on flags. Ring buffers overwrite older files; ensure sufficient capacity and retention window.

### 3.3. Capturing on Windows

You can use Wireshark/Npcap or Packet Monitor (`pktmon`) depending on permissions and Windows version. Record the captured interface/component and check capture drops. When comparing two hosts, synchronize clocks and identify the exact capture point on each machine.

### 3.4. Capture Drops and Truncation

When stopping `tcpdump`, inspect statistics for packets captured, received by filter, and dropped by kernel. If the capture process cannot keep up with PPS, the file may miss packets even if the network dropped nothing. Too short a snap length can truncate payloads, preventing dissectors from decoding complete messages.

"Incorrect" checksums in host captures can also result from checksum offload: the packet was captured before the NIC computed the final checksum. Check offload settings and capture location before concluding packets had bad checksums on the wire.

## 4. Step 1: Identifying the Right Flow

### 4.1. Using the 5-Tuple

A flow is typically identified by:

```text
protocol, source IP, source port, destination IP, destination port
```

TCP example:

```text
TCP 10.20.1.25:51432 -> 198.51.100.40:443
```

UDP example:

```text
UDP 10.20.1.25:53000 -> 198.51.100.60:5004
```

Ephemeral source ports can change across connections. Do not filter solely by destination port if the PCAP contains multiple clients or sessions.

### 4.2. NAT and Proxies Alter Tuples

If a client traverses NAT, the server may see a public source IP/port differing from the client's local tuple. A TCP proxy can terminate one connection and open a second connection to a backend; the two legs have independent sequence numbers and ports.

Example:

```text
Client -> NAT:       10.20.1.25:51432 -> 198.51.100.40:443
NAT -> Server:       203.0.113.15:62010 -> 198.51.100.40:443
```

Do not expect sequence numbers or packet timestamps to match identically across a TCP-terminating proxy. Use proxy request IDs, trace IDs, or upstream/downstream logs to stitch the two connections together.

### 4.3. Basic Wireshark Filters

```text
ip.addr == 198.51.100.40 && tcp.port == 443
tcp.stream eq 7
ip.addr == 198.51.100.60 && udp.port == 5004
```

`tcp.stream eq 7` selects a TCP stream by the index Wireshark assigned in the current file; this index is not a global connection ID and may differ in another file. For IPv6, use `ipv6.addr` or filter by `tcp.port`/`udp.port`.

### 4.4. Finding Flows with tshark

List basic fields:

```bash
tshark -r tcp-session.pcap \
  -T fields \
  -e frame.time_epoch -e ip.src -e tcp.srcport \
  -e ip.dst -e tcp.dstport -e tcp.flags -e tcp.len
```

For IPv6 PCAPs, add `ipv6.src` and `ipv6.dst`. If a field is absent in a packet, output may leave it blank; that does not mean the packet lacked an IP address of another address family.

## 5. Step 2: Building a Timeline and Correlating Logs

### 5.1. Minimal Timeline

Build a chronological table:

| Time | Source | Event | Meaning |
|---|---|---|---|
| 10:15:00.100 UTC | Client PCAP | SYN | Client initiates TCP connection. |
| 10:15:00.120 UTC | Server PCAP | SYN-ACK | Server receives SYN and replies. |
| 10:15:00.121 UTC | Client PCAP | ACK | TCP handshake completes at client. |
| 10:15:00.130 UTC | Client log | request_id=`r-42` sent | Application logs sending request. |
| 10:15:00.145 UTC | Server log | request_id=`r-42` accepted | Server application receives request. |
| 10:15:05.130 UTC | Client log | request timeout | Caller hits deadline waiting for response. |

This is illustrative data. In real analysis, use original timestamps and explicitly note clock skew.

### 5.2. Preferred Correlation Keys

Correlate in priority order:

1. Request ID / trace ID / session ID logged on both sides.
2. Connection ID combined with 5-tuple and time window.
3. UDP stream ID / sequence number inside the payload.
4. Nearby timestamps, only after assessing clock offset.

Do not link two log lines simply because they happened within the same second. Many requests can run concurrently over the same connection.

### 5.3. Normalizing Timestamps

If logs use local timezone timestamps, convert to UTC before aligning with PCAPs. Record timestamp precision (millisecond, microsecond, or nanosecond). Logs with only one-second precision cannot establish the ordering of packets spaced milliseconds apart.

### 5.4. Separating Network Time from Application Time

Separate the milestones:

- `connect_start` and `connect_complete`.
- `request_enqueue`, `request_write_start`, `request_write_complete`.
- `server_socket_read`, `request_parse_complete`, `handler_start`.
- `handler_complete`, `response_enqueue`, `response_write_complete`.
- `client_response_read` and `request_done`.

If the PCAP shows bytes arriving early at the server host while `handler_start` appears late, the delay may lie in the socket reader, parser, queue, or scheduler. If the server sends the response early while the client PCAP never sees it, investigate the return path or capture point.

## 6. Step 3: Reading TCP Handshakes and Connection Teardown

### 6.1. Three-Way Handshake

In Wireshark, filter:

```text
tcp.flags.syn == 1
```

A normal handshake has SYN, SYN-ACK, then ACK. Check:

- Did SYN leave the client?
- Did SYN reach the server capture?
- Did the server send SYN-ACK?
- Did SYN-ACK return to the client?
- Did the client send the final ACK?
- Were there retransmissions or RSTs during setup?

If you only have a single-sided capture, restrict conclusions to that side. For example, seeing repeated client SYNs with no SYN-ACK at the client does not prove the server never received SYN; the reply may have been blocked or lost on the return path.

### 6.2. Repeated SYNs with No SYN-ACK

Possibilities to check:

- Server is not listening on that port or destination address is wrong.
- Firewall/security group/NAT blocks incoming SYN or returning SYN-ACK.
- Asymmetric routing or broken return path.
- Overloaded server/NIC/CPU or SYN queue pressure.
- Single-ended capture missed packets or used wrong interface/filter.

Correlate server listeners (`ss -lnt`), `SYN_RECV`, firewall counters, NIC drops, and captures at both ends. Do not conclude "port closed" solely from a SYN timeout; closed ports can emit RST depending on the firewall or stack.

### 6.3. FIN and RST

Filters:

```text
tcp.flags.fin == 1
tcp.flags.reset == 1
```

FIN is a graceful one-way close; RST resets the connection. RST can appear due to an application abort, an invalid socket state, a firewall/proxy, or the stack rejecting a segment. Identify which endpoint emitted the RST and check log events immediately preceding it.

A peer's FIN while the local application still holds the socket open can lead to `CLOSE_WAIT`. `TIME_WAIT` after active close is normal; do not treat every `TIME_WAIT` as a leak.

## 7. Step 4: Analyzing Sequence Numbers, ACKs, and Retransmissions

### 7.1. Sequence and ACK Numbers

TCP sequence numbers count bytes in the stream. The ACK number usually indicates the next byte expected by the receiver. If a receiver ACKs `Ack=5001`, it typically means contiguous bytes up through `5000` have been received on that stream.

ACK is a TCP-layer acknowledgment. It does not confirm that the application parsed the message, wrote to a database, or completed the request. Correlate ACKs with application logs to distinguish transport delivery from business processing progress.

### 7.2. Retransmissions

Wireshark filters:

```text
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.spurious_retransmission
```

Retransmissions show the sender resending data that TCP believes went unacknowledged in time or was inferred lost. Causes can include packet loss, congestion, ACK loss, reordering, or an incomplete capture.

A retransmission flag inferred by Wireshark does not by itself prove a router dropped the packet. Check the sequence range, subsequent ACKs, duplicate ACKs, SACK blocks, and the capture at the other endpoint.

### 7.3. Duplicate ACKs and SACK

Duplicate ACKs can appear when a receiver gets segments beyond a missing byte gap. SACK (Selective Acknowledgment) tells the sender which non-contiguous byte blocks arrived. These are useful evidence of gaps or reordering, though captures at both ends are still needed to localize the issue.

If the receiver sees later segments without earlier ones in the same stream, a gap occurred in transit or during capture. If the server PCAP has all segments while the client PCAP is missing some, investigate the return path or client capture; if the server PCAP is missing them too, investigate upstream of the server capture.

### 7.4. Zero Window and Window Updates

Filter:

```text
tcp.window_size == 0
```

Zero Window indicates the receiver is advertising zero available receive window at that moment. The sender may pause payload transmission and probe the window per TCP rules. Causes include slow application reads, a full socket receive buffer, or an overloaded receiver host.

Look for a subsequent Window Update to see if the receiver reopens the window. Correlate with reader logs, queue depth, CPU, and socket memory. Do not confuse zero window with congestion window: receive window is receiver-side flow control; `cwnd` is sender-side congestion control.

### 7.5. RTT and Wait Times

Wireshark can estimate TCP RTT from segment/ACK pairs. High RTT increases request/response latency and impacts throughput. However, RTT measured from a single-point capture includes stack and queueing times relative to that observation point; it does not necessarily equal pure path propagation delay.

Compare RTT over time against application log latency. If RTT stays flat while request latency rises, investigate server queues/handlers. If RTT rises alongside retransmissions and queueing, investigate congestion, loss, or the network path.

## 8. Step 5: Analyzing UDP Without Transport ACKs

### 8.1. Using Application-Layer Sequence Numbers

The UDP header lacks sequence numbers, ACKs, and retransmissions. If an application needs to detect missing datagrams, the payload needs a stream/session ID and sequence number. RTP provides RTP sequence numbers and timestamps; custom protocols must define their format explicitly.

You cannot look at two consecutive UDP datagrams in a PCAP and claim loss simply because payloads differ. You must know the expected packet rate, sequence space, or send schedule.

### 8.2. Reading Gaps and Reordering

Suppose the sender transmits sequences `700, 701, 702, 703, 704`; receiver logs show `700, 701, 704, 702, 703`.

- If all sequences arrive within the reorder window, there is no final loss; there is reordering.
- If `702` and `703` fail to arrive before the deadline, the application may mark them late/missing even if they arrive afterward.
- If sequences remain missing after the measurement timeout, count loss per the defined window policy.

Record duplicates, reordering, late arrivals, and final loss separately. A single loss percentage can obscure burst loss or packets arriving past deadline.

### 8.3. Comparing Captures with Application Counters

If a receiver-side PCAP shows datagrams that the application never logged, packets may have been dropped after the capture point or discarded by the application:

- NIC/driver or network stack drop after the capture hook.
- Firewall/socket filter.
- UDP receive queue/socket buffer overflow.
- Undersized application buffer causing truncation.
- Slow reader/worker or parser rejecting the message.
- Capture timestamp/file loss or mismatched filters.

Check `UdpRcvbufErrors`, NIC RX drops, capture drops, receive buffer sizes, and parse error logs. Do not blame the network for every sequence gap.

### 8.4. ICMP and Path Errors

Filters:

```text
icmp
icmpv6
```

ICMP Destination Unreachable, Port Unreachable, or Fragmentation Needed (IPv4) can explain some UDP failures. ICMPv6 Packet Too Big can signal Path MTU limits. Firewalls may filter ICMP, so the absence of ICMP does not prove the absence of MTU issues.

Oversized UDP datagrams can trigger IP fragmentation; if one fragment is lost, the entire datagram fails delivery. Keep payloads within PMTU and check for fragmentation/ICMP in PCAPs.

## 9. Using Wireshark to Reconstruct a Session

### 9.1. Opening Files and Checking Metadata

Open a working copy of the PCAP in Wireshark. Before filtering, inspect:

- Capture interface/point and covered time span.
- Capture comments or metadata provided by the collector.
- Packet counts, packet lengths, and any capture drops.
- Presence of multiple interfaces, encapsulations, VLANs, or tunnels.
- Protocol hierarchy to confirm the expected traffic types are present.

If a PCAP begins mid-session, SYN and earlier packets will be missing. Do not interpret a missing handshake as an error if the file does not cover connection setup time.

### 9.2. Follow TCP Stream

Select a packet in the flow and use **Follow → TCP Stream** to view the reassembled byte stream. This is helpful for plaintext protocols. If payloads are TLS-encrypted, you will only see TLS records/metadata unless you have valid key logs and authorization to decrypt.

Follow Stream shows sequential stream data, but does not replace timing analysis. Return to the packet list to examine sequences, ACKs, retransmissions, and delays.

### 9.3. Expert Information

Wireshark Expert Information groups warnings like retransmissions, duplicate ACKs, malformed packets, resets, or protocol warnings. These are automated heuristics, not root-cause conclusions. Open the underlying packets and verify header fields, sequence ranges, and capture context.

### 9.4. I/O Graphs

I/O Graphs plot packets/bytes per interval. Apply a display filter for a single flow and compare:

- Packets per second.
- Bytes/bits per second.
- Bursts and idle gaps.
- Timing of retransmissions or UDP sequence gaps.

Set intervals small enough to reveal events without falling below timestamp precision. Graphing the whole file mixes unrelated flows together.

## 10. Extracting Data with tshark

### 10.1. Listing TCP Packets Chronologically

```bash
tshark -r tcp-session.pcap \
  -Y 'tcp' \
  -T fields \
  -e frame.number -e frame.time_epoch \
  -e ip.src -e tcp.srcport -e ip.dst -e tcp.dstport \
  -e tcp.seq -e tcp.ack -e tcp.len -e tcp.flags
```

These fields help construct packet/sequence timelines. For IPv6, use `ipv6.src` and `ipv6.dst`. `tcp.seq`/`tcp.ack` may be displayed by Wireshark as relative sequence numbers; note whether relative or absolute mode is used when comparing across tools.

### 10.2. Viewing Only Retransmissions and Duplicate ACKs

```bash
tshark -r tcp-session.pcap \
  -Y 'tcp.analysis.retransmission || tcp.analysis.duplicate_ack' \
  -T fields \
  -e frame.time_epoch -e ip.src -e ip.dst \
  -e tcp.seq -e tcp.ack -e tcp.analysis.flags
```

Empty output only means Wireshark did not flag those analysis conditions in the file read; it does not prove zero path loss. The capture may lack the start of the session, packets may have dropped at capture, or heuristics may not have matched.

### 10.3. Extracting UDP Timing and Lengths

```bash
tshark -r udp-session.pcap \
  -Y 'udp' \
  -T fields \
  -e frame.time_epoch -e ip.src -e udp.srcport \
  -e ip.dst -e udp.dstport -e udp.length -e frame.len
```

`udp.length` includes the 8-byte UDP header plus payload. `frame.len` is the captured frame length according to the file's link-layer encapsulation; not all captures share identical encapsulation.

### 10.4. Exporting CSV for Analysis

You can export fields using `-E header=y -E separator=,` or another delimiter. If payloads contain delimiters, configure proper quoting/encoding and validate the CSV before analyzing. Never modify original PCAPs; write derived data to working files with metadata.

## 11. Lab A: TCP Handshake Completes, Request Times Out

### 11.1. Symptom

The client reports request timeouts to the API server. The TCP connection succeeds; there are no connect failure errors. The goal is to determine whether the delay occurred in transport, socket reader, server queue, or handler.

### 11.2. Simulated Flow and Logs

Client-side flow:

```text
TCP 10.20.1.25:51432 -> 198.51.100.40:443
```

Client log:

```text
2026-05-14T10:15:00.100Z INFO conn_id=c-81 connect_start peer=198.51.100.40:443
2026-05-14T10:15:00.122Z INFO conn_id=c-81 connect_complete duration_ms=22
2026-05-14T10:15:00.130Z INFO conn_id=c-81 request_id=r-42 write_complete bytes=640
2026-05-14T10:15:05.130Z WARN conn_id=c-81 request_id=r-42 timeout_ms=5000
```

Server log:

```text
2026-05-14T10:15:00.146Z INFO conn_id=s-991 peer=203.0.113.15:62010 request_id=r-42 read_complete bytes=640
2026-05-14T10:15:00.147Z INFO conn_id=s-991 request_id=r-42 queued worker_queue_depth=184
2026-05-14T10:15:05.400Z INFO conn_id=s-991 request_id=r-42 handler_start
2026-05-14T10:15:05.430Z INFO conn_id=s-991 request_id=r-42 handler_complete
2026-05-14T10:15:05.431Z INFO conn_id=s-991 request_id=r-42 response_write_complete bytes=128
```

These lines are illustrative data. `r-42` is the correlation ID tying logs across the proxy; `conn_id` differs because a proxy/NAT creates a separate connection on the server side.

### 11.3. Simulated Packet Timeline

| Time UTC | Packet/Event | Interpretation |
|---|---|---|
| 10:15:00.100 | Client → Server: SYN | Connection initiated. |
| 10:15:00.111 | Server → Client: SYN-ACK | Server handshake reply. |
| 10:15:00.122 | Client → Server: ACK | Handshake completed. |
| 10:15:00.130 | Client → Server: TCP payload 640 B | Request bytes transmitted. |
| 10:15:00.143 | Server → Client: ACK | Server TCP stack acknowledges bytes. |
| 10:15:00.146 | Server application log: read complete | Application reader received complete request. |
| 10:15:05.130 | Client application log: timeout | Caller exceeded 5-second deadline. |
| 10:15:05.431 | Server → Client: TCP payload 128 B | Response sent after client deadline. |

### 11.4. Analysis Steps

1. Filter the correct TCP stream by 5-tuple and verify handshake completion.
2. Check whether the request payload received a TCP ACK. In this example, the server ACKed the bytes before the application logged `read_complete`.
3. Look for retransmissions, duplicate ACKs, zero windows, or RTT spikes during the request/response window.
4. Correlate `request_id=r-42` between client and server logs.
5. Compare timestamps of server `read_complete`, `queued`, and `handler_start`.
6. Compute queue wait time: roughly 5.25 seconds between `queued` and `handler_start` in this example.
7. Verify the response packet left the server after the client had already timed out.

### 11.5. Conclusions That Can Be Drawn

In this illustrative dataset, the handshake completed quickly, request bytes were ACKed, and server application logs confirmed reading the full request. There is no direct evidence that the request was lost in transit. The primary delay occurred between enqueue and handler start; the server sent the response past the client's deadline.

The appropriate conclusion is that **server-side worker queue/processing delay** is the direct cause supported by evidence. Next steps are investigating worker capacity, queue policies, CPU, and downstream dependencies. Do not conclude "the network has zero issues" from a single flow; state only that this PCAP shows no retransmissions or transport gaps explaining the timeout.

## 12. Lab B: TCP Retransmissions or Zero Window

### 12.1. Symptom

A client transfers files slowly, throughput drops, and latency climbs. The PCAP shows many packets flagged by Wireshark as retransmissions.

### 12.2. Inspection Steps

1. Select the TCP stream and display `tcp.analysis.retransmission` along with `tcp.analysis.duplicate_ack`.
2. Inspect the retransmitted sequence ranges and receiver ACKs/SACKs.
3. If captures exist at both ends, determine whether the original segments appeared at the sender and receiver.
4. Check duplicate ACKs, SACK blocks, and retransmission timing.
5. Check RTT, advertised receive windows, and zero-window events.
6. Correlate NIC/interface drops, congestion metrics, CPU/softirq, and routes.

### 12.3. Interpretation Patterns

| Evidence | Hypothesis | Next Verification |
|---|---|---|
| Sender capture has segment; receiver capture does not; sender retransmits | Segment may have been lost between capture points | Capture at intermediate hops; check interface/switch/router counters. |
| Receiver sees later segments but misses a sequence range; sends duplicate ACK/SACK | Gap or reordering on the path to receiver | Compare two-ended captures and check if missing segments arrive late. |
| Receiver advertises zero window; sender stops sending payload | Receiver's receive buffer has no space left | Check slow-reading app, socket receive queue, and window updates. |
| RTT rises alongside queue depth and retransmissions | Congestion/queueing may be occurring | Check qdiscs, interface utilization, path, and competing traffic. |
| Only single-ended capture shows retransmissions | Sign TCP is resending data | Insufficient to locate drop point; gather other-end capture/counters. |

### 12.4. Avoiding Wrong Conclusions

Retransmissions can be caused by packet loss, ACK loss, or reordering. Wireshark analysis flags are heuristics based on captured packets. If the capture started mid-session, dropped packets in the capture buffer, or experienced packet offload/coalescing, analysis flags may be incomplete.

Zero window only says the receiver advertised no additional receive space at that moment. Investigate socket reads and application queues; do not confuse it with the sender's congestion window.

## 13. Lab C: UDP Sequence Gaps and Jitter

### 13.1. Symptom

A telemetry application receives UDP irregularly. A dashboard reports 2% loss and rising jitter, yet the receiver-side PCAP appears to contain more datagrams than the application recorded.

### 13.2. Simulated Logs

```text
2026-05-14T11:00:00.000Z INFO stream=cam-7 seq=700 received
2026-05-14T11:00:00.020Z INFO stream=cam-7 seq=701 received
2026-05-14T11:00:00.040Z WARN stream=cam-7 seq=704 gap_before=702-703
2026-05-14T11:00:00.041Z INFO stream=cam-7 seq=702 received late=true
2026-05-14T11:00:00.043Z INFO stream=cam-7 seq=703 received late=true
2026-05-14T11:00:00.060Z INFO stream=cam-7 seq=705 received
```

The illustrative logs show sequences 702 and 703 arriving after 704. If the application marked them missing before the reorder window elapsed, dashboard loss can appear higher than final loss.

### 13.3. Analysis Procedure

1. Filter the exact UDP flow by 5-tuple and payload stream ID.
2. Check packet rate, datagram length, and interarrival times in the PCAP.
3. Compare sequence numbers in the PCAP against application receive logs.
4. Determine whether the receiver received 702/703 after its deadline.
5. Read `UdpRcvbufErrors`, NIC RX drops, and socket receive queue depth during the same interval.
6. Check capture drops to ensure the PCAP itself did not miss packets.
7. Calculate loss relative to the reorder window and report late arrivals separately.
8. Compare tool jitter estimates with the application's calculation.

### 13.4. Conclusions That Can Be Drawn

If the receiver PCAP contains datagrams 702/703 and the application logged them as late, the packets reached the capture point but arrived out of order. The cause may be reordering or queueing; they should not be counted as permanent network loss if the reorder window policy permits them.

If the PCAP contains datagrams that the application never logged, check socket queues, truncation, parsers, and workers. If the receiver PCAP lacks datagrams present in the sender PCAP, continue isolating the network path or capture loss. A standalone sequence gap is insufficient to identify the drop location.

## 14. Symptom-Based Diagnostic Table

| Symptom | Evidence to Look for in PCAP | Logs/Counters to Correlate |
|---|---|---|
| TCP connect timeout | Repeated SYNs, missing SYN-ACK or final ACK | Listener, firewall, `SYN_RECV`, routes, and NIC drops. |
| TCP request timeout after connect | Request bytes, ACK, retransmissions, zero window, response timing | Request ID, queue wait, handler start/end, downstream latency. |
| Low TCP throughput | Retransmissions, duplicate ACKs, RTT, windows, pacing | CPU, `cwnd`/`rwnd`, NIC queues, qdiscs, and socket metrics. |
| Unexpected TCP reset | RST direction, packets immediately preceding reset | Application close/errors, proxy timeouts, firewall logs. |
| Slow TCP close | FIN/ACK sequence, FIN retransmissions | Shutdown path, peer half-close, `CLOSE_WAIT`/`FIN_WAIT_2`. |
| UDP loss | Sequence gaps if payload has sequences; two-ended captures | UDP receive errors, NIC drops, application counters, capture drops. |
| High UDP jitter | Interarrival variation, bursts, and queueing | Sender pacing, receiver scheduling, CPU/queue depth. |
| Large UDP packets failing | Fragmentation, ICMP Packet Too Big/Fragmentation Needed | PMTU, tunnel MTU, firewall ICMP policy, and datagram size. |
| PCAP and logs do not match | Timestamps, tuples, and capture points | Clock offset, NAT/proxy mapping, request/stream IDs. |

## 15. End-to-End Investigation Checklist

### 15.1. Preservation and Scoping

- [ ] Preserve original PCAP/logs and record SHA-256 hashes.
- [ ] Record capture point, interface, direction, filter, and capture window.
- [ ] Record timezone, clock offset, and timestamp precision.
- [ ] Identify protocol, 5-tuple, request/session ID, and symptoms.
- [ ] Check capture drops, snap length, and offload settings.

### 15.2. Packet Analysis

- [ ] Isolate the exact flow; separate legs if a proxy is present.
- [ ] Build a timeline of handshake, payload, ACK, and close.
- [ ] For TCP, check retransmissions, duplicate ACKs, SACK, zero window, and FIN/RST.
- [ ] For UDP, check sequences, reordering, duplicates, late arrivals, packet sizes, and ICMP.
- [ ] Compare captures at both ends if localizing a drop segment is required.

### 15.3. Correlating Logs and Counters

- [ ] Match using request ID / trace ID / connection ID before approximate timestamps.
- [ ] Correlate socket reads, enqueue, handler execution, and response times.
- [ ] Read NIC, interface, TCP/UDP MIB, and socket queue counters.
- [ ] Compute deltas over the exact incident window.
- [ ] Check CPU, worker queues, memory, and file descriptors.

### 15.4. Conclusions and Verification

- [ ] Document what was directly observed.
- [ ] Separate proven facts from hypotheses.
- [ ] State limitations of the PCAPs/logs and capture points.
- [ ] Choose a next verification step capable of distinguishing between hypotheses.
- [ ] After a change, repeat the same workload and compare the same metrics.

## 16. Incident Report Template

```text
Incident:
  Service / environment:
  Start and end time (UTC):
  User-visible symptom:

Flow:
  Protocol:
  Source tuple at client:
  Tuple observed at server (after NAT/proxy):
  Connection / request / stream ID:

Evidence:
  PCAP files and SHA-256:
  Capture points / interfaces / filters:
  Capture drops / snap length / offload notes:
  Relevant packet numbers and timestamps:
  Relevant application log lines:
  Relevant counter deltas:

Timeline:
  Event 1:
  Event 2:
  Event 3:

Finding:
  Directly observed:
  Most likely cause:
  Confidence and remaining uncertainty:

Next verification:
  Action:
  Expected evidence:
  Success/failure criterion:
```

This template separates evidence from inference. If data is insufficient to determine root cause, state "undetermined" and propose additional captures or counters instead of guessing.

## 17. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| TCP ACK means the application processed the request | ACK confirms bytes at the TCP stack; the application may not have read or processed them yet. |
| Wireshark flagging retransmission means a router definitely dropped the packet | It could be loss, ACK loss, reordering, or an incomplete capture; cross-check both ends. |
| Missing SYN in PCAP means the connection had no handshake | The file may have started mid-session or the filter excluded SYN. |
| Client sent SYN without seeing SYN-ACK means server never got SYN | Only proves the client capture saw no reply; server-side capture/counters are needed. |
| UDP packet gap always means network loss | Requires sequence numbers, reorder windows, and checking capture/socket/app drops. |
| UDP has no ACK so loss cannot be measured | Applications can add sequence numbers or use RTP/RTCP/iperf3. |
| Receiver PCAP seeing a packet means the application received it | Packets can be dropped after the capture hook, in socket queues, or in parsers. |
| Capture drops do not affect conclusions | The capture process/kernel can drop packets itself; always inspect drop stats. |
| PCAP and log timestamps can always be compared directly | Must account for timezone, clock offset, and timestamp precision. |
| Tuples stay identical across NAT/proxies | NAT rewrites source tuples; TCP proxies can terminate and create independent connections. |
| Zero window and congestion window are the same | Zero window is receiver flow control; `cwnd` is sender congestion control. |
| RST always means the application actively closed | Firewalls, proxies, or TCP stacks can emit RST; verify the sender and related logs. |

## 18. Self-Check

**Scenario 1:** Client PCAP shows SYN and retransmissions, but no SYN-ACK. Can you conclude the server is down?

**Hint:** Not yet. Check server-side captures, listeners, firewalls, return routes, NAT, and capture drops. The client PCAP only shows that SYN-ACK never reached the client's observation point.

**Scenario 2:** TCP request payload is ACKed immediately, but the response arrives 5 seconds later. Server logs show the request sat in a worker queue for 4.8 seconds. Where is the bottleneck likely located?

**Hint:** In server-side queueing/worker scheduling or processing capacity after the TCP stack received the data. ACK does not prove the handler ran.

**Scenario 3:** Wireshark flags a retransmission, yet the receiver-side PCAP shows the original segment. What could have happened?

**Hint:** The ACK may have been lost or delayed, packets may have been reordered, or captures may be unsynchronized/incomplete. Compare sequences/ACKs at both ends and timestamps.

**Scenario 4:** UDP sender capture shows sequences 900–910; receiver capture shows all of 900–910, but application logs miss 905. What should you check?

**Hint:** Drops after the capture point, UDP socket receive buffers, NIC/kernel counters, truncation, parsers/filters, and reader speed. Do not immediately blame the network.

**Scenario 5:** UDP receiver sees sequences 100, 102, 101, 103. Is this loss or reordering?

**Hint:** Reordering; all sequences are present. Only classify as late/lost according to the application's deadline or reorder window.

**Scenario 6:** Server PCAP shows a different source port than the client PCAP. Are the two files necessarily from different flows?

**Hint:** They may belong to the same flow traversing NAT/PAT or a proxy. Correlate mapping logs, timing, destination tuples, and request/trace IDs.

**Scenario 7:** Capture reports packets dropped by kernel during high UDP PPS. Can that PCAP be used to compute exact end-to-end loss?

**Hint:** Not without quantifying capture loss. Supplement with application sequence counters, NIC/socket counters, or a capture setup with adequate capacity.

## Conclusion

Diagnosing a failed transfer session requires correlating PCAPs, application logs, and host counters along the same flow and timeline. For TCP, read handshakes, sequence/ACKs, retransmissions, windows, and FIN/RST to identify the connection phase; for UDP, use application-layer sequences, timing, ICMP, and socket/NIC counters to distinguish loss, reordering, and late arrivals. Always document capture points, clock offsets, NAT/proxy tuples, and capture drops. A packet appearing in a PCAP does not prove the application processed it, and a packet absent from a file does not prove the network dropped it. A sound report concludes only what evidence supports, states remaining uncertainty explicitly, and proposes the next measurement capable of verifying the root cause.
