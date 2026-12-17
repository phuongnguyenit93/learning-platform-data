# Time Synchronization and Correlating Two-Ended Captures

## Lesson Objectives

After this lesson, you will be able to:

- Explain why clocks on two hosts must be synchronized before comparing packet timestamps and logs.
- Distinguish wall clocks, monotonic clocks, clock offset, drift, resolution, and timestamp accuracy.
- Choose between NTP/chrony and PTP according to accuracy requirements and network environment.
- Collect packet captures at sender and receiver with clear metadata, filters, and timing records.
- Match the same TCP segment or UDP datagram across two observation points.
- Compensate for clock offset before calculating one-way delay and pinpointing where packets are lost.
- Recognize factors that skew conclusions, such as NAT, retransmissions, offloads, capture drops, and asymmetric paths.
- Build a verifiable timeline using UTC timestamps, sequence numbers, and application logs.

## 1. Why Is Time Synchronization Needed?

When investigating a network incident, we often need to answer: when did the packet leave the client, when did it reach the server, how long did the server spend processing, when did the response leave the server, and when did the client receive it? With a capture at only one end, we can observe event ordering at that side, but it is hard to tell which hop delayed or dropped the packet.

Two-ended captures let us observe the same flow at two positions. However, timestamps from two captures can only be compared directly when the clock offset between the two machines is known and small relative to the delay being measured. If the receiver's clock runs 80 ms ahead of the sender's clock, raw timestamp subtraction can inflate one-way delay by ~80 ms even when the network is nowhere near that slow.

Time synchronization does not make packets travel faster. It places events onto a common timeline so you can separate:

- Network transit time.
- Queueing time in buffers or intermediate devices.
- Kernel or application processing time.
- Delays from retransmissions, timeouts, or retries.
- Path packet loss versus capture-tool packet drops.

~~~mermaid
sequenceDiagram
    participant A as Sender
    participant N as Network
    participant B as Receiver
    Note over A: Capture A records timestamp tA
    A->>N: TCP segment / UDP datagram
    N->>B: Packet traverses network
    Note over B: Capture B records timestamp tB
    B-->>A: Response or ACK
    Note over A,B: Compare tA and tB only after accounting for clock offset
~~~

## 2. Clock Concepts

### Wall Clock and Monotonic Clock

- **Wall clock:** represents calendar date and time such as UTC or local time. This is the timestamp type usually seen in logs and packet captures. Wall clocks can be adjusted by NTP, administrators, or the OS when skew is detected.
- **Monotonic clock:** a clock strictly for measuring elapsed intervals; its value does not jump backward during wall-clock adjustments. It is suited for measuring durations, timeouts, and latencies within a single process.

Never subtract two monotonic clock values from different machines. Monotonic clocks have per-host origins and are not designed for cross-machine comparison. Use a synchronized wall clock or a shared time source when correlating two hosts.

In applications, good practice is logging UTC timestamps for cross-system correlation while measuring internal processing durations with a monotonic clock. For example, log request arrival time in UTC, but compute processing duration using `monotonic_ns()` or an equivalent monotonic API.

### Offset, Drift, and Skew

- **Clock offset:** the difference between a machine's clock and a reference time source at the same instant.
- **Clock drift:** the rate at which a clock runs faster or slower than reference time. Drift accumulates over time unless corrected.
- **Clock skew:** the difference in running rates between two clocks; operationally, the term is also sometimes used informally for time offset in general.
- **Jitter:** variation in offset measurements or arrival times across samples.
- **Path asymmetry:** different delays on the forward and return paths; this is a source of error when NTP estimates offset.

Clocks may be synchronized at startup yet drift apart if the time source becomes unreachable or the oscillator drifts. Therefore, check synchronization status before, during, and after the capture window rather than checking once at boot.

### Resolution Does Not Mean Accuracy

A timestamp displayed to microseconds or nanoseconds does not mean the clock is accurate to that level. Distinguish:

| Property | Meaning |
|---|---|
| Resolution | Smallest step a clock or timestamp format can represent. |
| Precision | Repeatability/granularity of a measurement. |
| Accuracy | Closeness to true time or the reference source. |
| Synchronization error | Residual difference between the host clock and reference time, or between two hosts. |

A capture with nanosecond timestamps on a host skewed by 5 ms is still unsuitable for claiming a packet took 100 microseconds across a hop. Document both timestamp resolution and estimated synchronization error.

## 3. Standardizing Timestamps and Timezones

To correlate logs across multiple hosts, store timestamps in UTC using an unambiguous format such as ISO 8601 / RFC 3339:

~~~text
2026-12-11T11:42:18.392Z
2026-12-11T18:42:18.392+07:00
~~~

Both timestamps above represent the exact same instant. `Z` denotes UTC; `+07:00` is the timezone offset from UTC. Never store local date/time strings without offsets, because merging logs from machines in different timezones or across DST transitions can invert event ordering.

Recommendations:

- Synchronize hosts to UTC; convert to local time only in presentation layers.
- Record timestamps with timezone offsets or the `Z` suffix.
- Use consistent formatting and retain sufficient resolution for the investigation.
- Record hostname, interface, capture location, and clock source alongside capture data.
- Do not use file copy/modification times on another host as packet timestamps; preserve original timestamps inside the pcap/pcapng file.

## 4. NTP and chrony

**Network Time Protocol (NTP)** synchronizes clocks over a network by exchanging timestamps between clients and time servers. NTP estimates offset and round-trip delay and disciplines the clock accordingly. Accuracy depends on time-source quality, hop count, network load, path asymmetry, and configuration.

NTP is generally suited for servers, workstations, and enterprise systems needing millisecond-level synchronization or better under suitable network conditions. Do not promise fixed accuracy solely because “NTP is enabled”; verify actual measured offset.

`chrony` is a widely used NTP implementation on Linux. Useful read-only commands:

~~~bash
chronyc tracking
chronyc sources -v
timedatectl status
~~~

- `chronyc tracking` shows the reference source, sync status, system time offset, and error bounds.
- `chronyc sources -v` displays time sources, selection state, and measurement details.
- `timedatectl status` displays system time sync status when provided by systemd-timesyncd or an integrated service.

Do not look solely at `System clock synchronized: yes`. Check offset, root delay, root dispersion, selected source, and inspection time. If NTP sources become unreachable or degraded, the clock keeps running while correlation reliability drops.

### NTP on Windows

On Windows, you can inspect the Windows Time service using PowerShell or Command Prompt with appropriate privileges:

~~~powershell
w32tm /query /status
w32tm /query /source
w32tm /query /peers
~~~

`/status` shows status and last sync time; `/source` shows the active time source; `/peers` lists configured peers. `w32tm /resync` forces a state-changing resync; run it only per administrative change procedures, never casually during evidence collection as it can step or slew the wall clock mid-capture.

## 5. PTP for High-Precision Requirements

**Precision Time Protocol (PTP, IEEE 1588)** is used when systems require tighter synchronization than standard NTP, typically in controlled networks such as telecom, industrial, financial, or measurement environments. PTP can reach microsecond or sub-microsecond accuracy on suitable infrastructure, especially when NICs and switches support hardware timestamping and network devices support boundary/transparent clocks.

Common components:

- **Grandmaster clock:** primary time source in the PTP domain.
- **Ordinary clock:** endpoints such as servers or measurement devices participating in PTP.
- **Boundary clock:** switches/routers receiving upstream time and distributing it downstream.
- **Transparent clock:** devices measuring PTP packet residence time and updating correction fields.
- **Hardware timestamping:** NIC or network hardware recording packet timestamps closer to PHY/MAC than user-space or kernel software timestamps.

PTP is not automatically ultra-accurate just because it is enabled. It requires compatible hardware, proper domain/profile setup, a reliable grandmaster, and verification of actual offsets. If one endpoint uses software timestamps and the other uses hardware timestamps, account for each measurement's timestamp point and error margin.

| Criterion | NTP/chrony | PTP |
|---|---|---|
| Typical environment | Enterprise LAN/WAN, servers, and workstations | Managed networks, industrial, telecom, instrumentation |
| Mechanism | Timestamp exchange over NTP | IEEE 1588 clock synchronization using clock roles and delay measurement |
| Accuracy | Usually sufficient for ms-level log correlation; depends on network and config | Can reach µs or better when infrastructure and timestamping support it |
| Special hardware | Not required for general use | Hardware timestamping and PTP-aware switches improve precision substantially |
| Operations | Relatively simple | Requires managing domains, profiles, grandmasters, and topology |

## 6. Checking Sync Quality Before Capturing

Before collecting two-ended captures, record clock status on both hosts. Example operational checklist:

1. Confirm both machines are synced to an approved time source.
2. Record the active NTP/PTP source.
3. Record current offset and estimated error/dispersion if reported by tools.
4. Record timezone, timestamp format, and UTC status.
5. Verify no manual clock changes or abrupt resyncs occur during the capture window.
6. Record sync status again after capture ends to detect drift or lost time sources.

Example Linux checks:

~~~bash
date --utc --iso-8601=ns
timedatectl status
chronyc tracking
chronyc sources -v
~~~

Example Windows checks:

~~~powershell
Get-Date -AsUTC -Format o
w32tm /query /status
w32tm /query /source
~~~

Save outputs alongside the incident ticket or investigation directory. There is no need to dump sensitive configuration details; keep only time source, offset, status, and metadata needed to judge timestamp reliability.

## 7. Collecting Two-Ended Packet Captures

To compare the same flow, capture at sender and receiver over the same timeframe, selecting the right interfaces and filters broad enough not to exclude relevant packets.

Linux example with `tcpdump`:

~~~bash
# On sender: substitute eth0 and tuple for your actual environment.
sudo tcpdump -i eth0 -nn -s 0 -B 4096 \
  'host 203.0.113.20 and tcp port 443' \
  -w sender.pcap

# On receiver: use the receiving-side interface and matching filter.
sudo tcpdump -i eth0 -nn -s 0 -B 4096 \
  'host 203.0.113.10 and tcp port 443' \
  -w receiver.pcap
~~~

Addresses in this example belong to documentation ranges; replace with real addresses. At the receiver, source/destination roles reverse, so `host` filters are usually safer than single-direction filters. With NAT, addresses observed before and after NAT differ; filters must match the capture point.

Option meanings:

- `-i`: capture interface; choose the proper NIC or logical interface.
- `-nn`: skip resolving addresses and ports to names, keeping output stable and avoiding DNS lookups.
- `-s 0`: request full snap length per tool/version capabilities, avoiding payload truncation.
- `-B 4096`: increase kernel capture buffer per tool units; tune for traffic rate and memory.
- `-w`: save capture for offline analysis.

For UDP, replace TCP filter terms with `udp` and the relevant port. When the exact failing flow is unknown, capturing slightly broader briefly and filtering offline is safer than using an overly narrow capture filter. Broad captures still require sufficient disk space, access controls, and data-protection compliance.

### Recording Packet Drops

When stopping `tcpdump`, inspect its final summary: packets captured, packets received by filter, and packets dropped by kernel. Exact counter semantics depend on OS/libpcap and capture method. If the tool or NIC dropped packets, missing packets in the file do not prove network loss.

Under heavy traffic, use file rotation or time/size caps. Always record interface, filter, snap length, timestamp type, and hostname. Avoid running unbounded captures in production.

## 8. Choosing the Right Capture Point and Timestamp Type

A single host can offer multiple observation points:

- Physical interface before or after certain offload steps depending on driver.
- Logical VLAN, bridge, bond/team, or VPN interfaces.
- Virtual switch or hypervisor.
- SPAN/mirror port or network tap.
- NIC hardware timestamping when supported by hardware and driver.

These points can observe packets differently. For example, a capture on the sending host may show one oversized packet before TSO splits it on the NIC; the receiver capture sees smaller segments. GRO/LRO can merge multiple received segments before capture software sees them. Checksum offload can also make sender captures show incomplete checksums.

Therefore, when comparing two captures, record both capture location and offload state. When accurate wire timing is required, prefer a tap or hardware-timestamping device rather than assuming application timestamps reflect wire transmission time.

## 9. Matching the Same Packet at Both Ends

Never match packets by timestamp alone. Identify the exact data using protocol attributes:

### TCP

- Protocol and endpoints (5-tuple); across NAT, tuples can change between points.
- TCP sequence number and acknowledgment number.
- TCP flags, payload length, and partial payload if permitted to store.
- TCP options such as the timestamp option if present.
- Application contents or request IDs if decrypted and authorized for use.

TCP retransmissions produce multiple occurrences of the same sequence number range. When correlating both ends, distinguish the initial transmission from retransmissions; do not count them as separate application messages.

### UDP

UDP headers carry no sequence numbers or ACKs. Match using:

- Source/destination IP and port, accounting for NAT.
- UDP payload length and payload hash/fingerprint if permitted by data policy.
- Application-inserted sequence numbers, message IDs, or timestamps in payload.
- Protocol ID and request ID contents.
- Relative timing after compensating for clock offset.

If UDP payloads carry no IDs, identical datagrams sent back-to-back can be hard to tell apart. When designing application protocols, adding sequence numbers and message IDs makes observing loss, duplicates, and reordering far more reliable.

## 10. Correcting Clock Offset Before Computing One-Way Delay

Suppose the capture on host A records a packet at `tA`, and the capture on host B records the same packet at `tB`. Define:

- `offsetA`: clock A minus reference time.
- `offsetB`: clock B minus reference time.
- `delta = offsetB - offsetA`: how much ahead/behind clock B is relative to clock A.
- `d`: true delay from capture point A to capture point B.

Then:

`tB - tA = d + delta`

And the offset-corrected delay is:

`d = (tB - tA) - delta`

For example, capture B records the packet 14 ms later than capture A. If clock B is 9 ms ahead of clock A (`delta = +9 ms`), the estimated one-way delay is `14 - 9 = 5 ms`.

Without knowing `delta`, raw timestamp subtraction does not produce reliable one-way delay. Pull offsets from NTP/PTP monitoring near the capture window and record estimated uncertainty. If offsets shift noticeably during the capture session, a single constant correction may not suffice; model offset over time or recapture once clocks stabilize.

### Example with Negative Offset

If B is 3 ms behind A, `delta = -3 ms`. If timestamp B is 8 ms later than timestamp A, the estimated true delay is `8 - (-3) = 11 ms`. The sign of the offset matters critically; document the sign convention explicitly instead of writing only “3 ms skew.”

### Measurement Error Margin

Suppose the relative offset uncertainty between two hosts can reach ±2 ms, software timestamps add ±0.2 ms at each end, and the two capture points are not strictly symmetric. One-way delay must be reported with an error interval; never present `5.137 ms` as an exact ground-truth figure.

Network delays smaller than or comparable to clock error cannot be measured reliably by subtracting ordinary host timestamps. Use PTP/hardware timestamping or single-host RTT measurement when appropriate.

## 11. RTT and One-Way Delay Differ

- **RTT (Round-Trip Time):** time from an endpoint sending a packet/request until receiving its corresponding reply/ACK. When measured with a single monotonic clock on one host, no cross-host clock sync is required.
- **One-way delay:** time a packet takes to travel from one capture point to another. Computing it from two hosts' timestamps requires synchronized clocks and a known offset error margin.

RTT includes forward transit, remote processing, and return transit. You cannot divide RTT by two and declare that the one-way delay if paths are asymmetric or remote processing is non-negligible.

In TCP, the stack's RTT estimator derives from ACKs under dedicated rules; Wireshark's displayed values are estimates from the packet capture. For UDP, applications can measure RTT via ID-matched requests/responses using a single sender monotonic clock.

## 12. Correlating Two Captures with Tools

### Merging Capture Files

If both files carry timestamps from synchronized clocks with documented metadata, you can merge them into a unified timeline using `mergecap`:

~~~bash
mergecap -w combined.pcapng sender.pcap receiver.pcap
~~~

`mergecap` orders packets by the timestamps stored in each file; it does not automatically correct clock offsets between two machines. Without synchronization or offset adjustment, the merged file can order packets wrongly in time. Keep originals and document external offset adjustments, or adjust timestamps on copies using an appropriate tool.

### Extracting Timestamps and TCP Fields with tshark

~~~bash
tshark -r sender.pcap -Y "tcp.stream == 0" \
  -T fields -e frame.time_epoch -e ip.src -e tcp.srcport \
  -e ip.dst -e tcp.dstport -e tcp.seq -e tcp.ack -e tcp.len
~~~

This filters an IPv4 TCP stream. For IPv6, use `ipv6.src`/`ipv6.dst`; for UDP, extract `udp.srcport`, `udp.dstport`, `udp.length`, and decoded application fields when supported by Wireshark. Field names depend on protocol and Wireshark version.

### Controlled Manual Comparison

1. Pick a packet with strong identifying traits, such as a TCP sequence range or application message ID.
2. Record timestamps at capture A and capture B.
3. Record the relative clock offset between the two hosts near that moment.
4. Calculate offset-corrected one-way delay and its error margin.
5. Repeat across multiple packets to see whether delay is steady or growing.
6. Check for retransmissions, reordering, capture drops, and NAT/offload differences.

## 13. Locating Where Packets Are Lost or Delayed

Suppose the same TCP segment carries sequence range `1000–1499`:

| Observation | Possible conclusion |
|---|---|
| Present in sender capture, absent in receiver capture | Packet may have been lost in transit, filtered, or missed by receiver capture. Check drop counters and capture points. |
| Present in receiver capture yet missing from app logs | Packet reached host capture point; inspect kernel socket queue, local firewall, process, and parser. |
| Present at receiver with high corrected delay | Possible queueing delay or slow path; inspect intermediate capture points. |
| Retransmitted at sender and original unseen at receiver | Original packet may have been lost in transit or dropped by receiver capture. |
| Receiver sends ACK yet sender never sees ACK | Return path may be dropping packets or sender capture dropped it; check bidirectional captures. |

Captures at two endpoints only bound loss to the segment between those two observation points. Pinpointing the exact device or hop requires intermediate captures or switch/router/firewall telemetry.

Never equate “packet absent from pcap” with “packet definitely lost on the network.” Captures can drop packets due to CPU, buffers, filters, NIC offloads, or capturing an interface outside the actual path.

## 14. Combined Timeline Example: Packets and Application Logs

A TCP request can be recorded across multiple points:

| Event | Host | UTC Timestamp |
|---|---|---|
| Client starts sending request | Client | 10:00:00.100Z |
| Segment carrying final request byte leaves interface | Client capture | 10:00:00.102Z |
| Final segment arrives at server interface | Server capture | 10:00:00.109Z |
| Server application reads full frame | Server log | 10:00:00.110Z |
| Server finishes processing | Server log | 10:00:00.125Z |
| Response leaves server | Server capture | 10:00:00.127Z |
| Response reaches client | Client capture | 10:00:00.134Z |

Numbers are illustrative. Before subtracting Client and Server timestamps, correct for the offset between the two clocks. Interface capture timestamps also differ from when the application calls `read()`; application logs must record their own timestamps. The interval between “packet arrives at server” and “server application reads full frame” can include kernel processing, scheduling, and waiting for remaining segments.

Include request IDs or trace IDs in application logs to correlate packets with requests. Never log sensitive payloads purely for correlation; use non-sensitive IDs and restrict pcap access.

## 15. Common Misconceptions

- **“Nanosecond timestamps mean nanosecond accuracy.”** Timestamp resolution is not clock accuracy.
- **“Enabling NTP guarantees two machines share exact absolute time.”** NTP carries offset and error bounds; inspect sync status near the capture window.
- **“You can subtract monotonic clocks from two machines.”** Monotonic clocks have host-specific origins; use them for local durations, not cross-host timestamp matching.
- **“RTT divided by two equals one-way delay.”** Paths can be asymmetric and remote processing adds delay.
- **“`mergecap` fixes clock skew automatically.”** It merges by stored timestamps; it has no knowledge of host offsets.
- **“A packet missing from a capture was lost on the network.”** Capture drops, filters, offloads, and wrong interfaces can omit packets from files.
- **“TCP packets at both ends must have identical sizes.”** TSO/GSO/GRO/LRO and capture positions can show different segmentation.
- **“NAT prevents correlation.”** NAT rewrites tuples; sequence numbers, payload/message IDs, and mapping logs still support matching.
- **“One capture point pinpoints the dropping hop.”** Two endpoints bound the segment between them; more observation points are needed to isolate a specific device.
- **“Pcap file timestamps match OS file modification time.”** OS file copy/modified timestamps differ from packet timestamps stored inside pcap/pcapng.

## Key Takeaways

To correlate two-ended captures, first know the clock offset and error margin between the two hosts. Use NTP/chrony for routine host synchronization; use PTP and hardware timestamping when high precision is required and supported by infrastructure. Log UTC timestamps with timezones while using monotonic clocks for internal durations. Capture on the right interfaces with appropriate filters, snap lengths, and buffers; verify packet-drop counters. Match identical packets via 5-tuple, TCP sequence/ACK, or application message IDs, accounting for NAT and offloads. One-way delay equals the timestamp delta minus relative clock offset; measure RTT on a single host and do not assume it equals twice one-way delay. `mergecap` merges solely by stored timestamps and does not correct clocks. When a packet is absent from a capture, verify capture health and add intermediate observation points before concluding network loss.
