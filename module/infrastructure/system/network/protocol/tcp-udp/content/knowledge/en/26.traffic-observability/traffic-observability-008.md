# UDP Flow Statistics: Rate, Packet Loss, and Jitter

UDP has no built-in ACK, sequence number, or retransmission like TCP. Consequently, seeing an open socket or counting sent bytes is not enough to know whether a UDP flow is healthy. To measure flow quality, an application or measurement tool must track datagram counts, bytes, send/receive rates, inter-packet timing, missing packets, duplicates, and out-of-order arrivals.

Three key metric groups are **rate**, **packet loss**, and **jitter** (arrival-time variation). You must measure send and receive directions separately, define where measurements are taken, synchronize clocks when comparing two hosts, and distinguish network packet loss from drops at the NIC, kernel, socket queue, application, or the capture tool itself.

After this lesson, you will be able to:

- Calculate bitrate and packet rate (PPS) from bytes, datagrams, and measurement duration.
- Distinguish sending rate from receiving rate and understand why they can differ.
- Estimate packet loss using application-layer sequence numbers or measurement tool reports.
- Distinguish loss, duplicates, reordering, and late datagrams.
- Explain jitter and the interarrival jitter formula used in RTP.
- Measure UDP using `iperf3`, Wireshark, `tcpdump`, `ss`, `nstat`, and NIC counters.
- Design measurements with clear baselines, intervals, percentiles, and capture points.
- Isolate drops across the network, NIC, kernel socket queue, and application.

## 1. UDP Needs Application-Layer Telemetry

### 1.1. UDP Does Not Report Whether Packets Arrived or Were Lost

UDP provides independent datagrams without connection setup or per-datagram ACKs. When a sender's `sendto()` call succeeds, it normally means only that the data was accepted locally under the API contract; it does not prove the datagram reached the peer's NIC, was accepted by the peer's kernel, or was processed by the peer's application.

UDP also has no transport sequence number for the receiver to detect missing datagrams. If an application needs loss measurement, it must add sequence numbers, use a protocol such as RTP/RTCP, or use a tool like `iperf3` with its own statistics mechanism.

### 1.2. Defining the Flow to Measure

Before measuring, define a flow using appropriate attributes:

- Source and destination IP/port.
- Address family (IPv4 or IPv6).
- Application protocol, version, and stream/session ID if present.
- Measurement direction: sender → receiver or receiver → sender.
- Duration, datagram size, and target rate.
- Counter placement: application, socket, host NIC, switch mirror, or receiver.

One IP/port pair can carry multiple message types or logical sessions. If separate business flows must be isolated, include a flow ID or session ID in the application header rather than relying solely on the UDP tuple.

### 1.3. Core Metric Set

| Metric | Meaning | Common units |
|---|---|---|
| Datagrams sent/received | Number of datagrams sent/received by the application in the interval | packets or datagrams |
| Bytes sent/received | Total payload bytes or bytes at a chosen layer | bytes, KiB, MiB |
| Bitrate | Bits per second | bit/s, kbit/s, Mbit/s |
| Packet rate | Datagrams per second | packets/s (PPS) |
| Loss count/ratio | Count and percentage of datagrams not observed at the receiver | packets, % |
| Reordering | Datagrams arriving out of sequence order | packets, % |
| Duplicate | Datagrams carrying a previously seen sequence number | packets, % |
| Jitter | Variation in arrival timing between datagrams | ms or clock units |
| Latency | Time from send timestamp to receive/response timestamp | ms, p50/p95/p99 |

Do not mix payload bitrate with wire bitrate. Payload bitrate counts only application bytes; wire bitrate also includes UDP, IP, Ethernet, and link overhead. When comparing tools, use the exact same definition at both ends.

## 2. Calculating Bitrate and Packet Rate

### 2.1. Received Bitrate

If the receiver counts `B` bytes over `T` seconds, the average payload bitrate is:

\[
Rate_{bit} = \frac{8B}{T}\quad bits/s
\]

For example, an application receives 15,000,000 bytes in 10 seconds:

\[
Rate_{bit} = \frac{8 \times 15,000,000}{10}
= 12,000,000\ bits/s = 12\ Mbit/s
\]

This is payload bitrate from application counters. Including UDP/IP or Ethernet headers yields a higher figure.

### 2.2. Packet Rate

If `N` datagrams arrive in `T` seconds:

\[
PPS = \frac{N}{T}\quad datagrams/s
\]

For instance, receiving 50,000 datagrams in 5 seconds equals 10,000 datagrams/s. Combining PPS with bitrate helps spot workloads with many tiny packets versus fewer large packets.

### 2.3. Average Datagram Size

If total payload is `B` bytes across `N` datagrams:

\[
AveragePayload = \frac{B}{N}\quad bytes/datagram
\]

Averages can hide size distributions. When both 80-byte and 1,200-byte datagrams occur, track a histogram or size percentiles instead of relying solely on the mean.

### 2.4. Per-Interval Rate

A 60-second average can mask bursts or stalls. Split measurements into shorter intervals, such as 1 second:

| Interval | Datagrams received | Payload bytes | Payload bitrate | PPS |
|---|---:|---:|---:|---:|
| 0–1 s | 8,000 | 8,000,000 | 64 Mbit/s | 8,000 |
| 1–2 s | 12,000 | 12,000,000 | 96 Mbit/s | 12,000 |
| 2–3 s | 4,000 | 4,000,000 | 32 Mbit/s | 4,000 |

Intervals reveal load changes over time. For real-time workloads, observe both averages and short intervals to spot bursts, gaps, and queue buildup.

## 3. Measuring Packet Loss with Sequence Numbers

### 3.1. Adding Application-Layer Sequence Numbers

Because UDP provides no sequence number, a measurement protocol can add a sequence number to each datagram's header:

```text
+------------------+------------------+-------------------+
| Version / Flags  | Stream ID        | Sequence Number   |
+------------------+------------------+-------------------+
| Send Timestamp   | Payload Length   | Application Data  |
+------------------+------------------+-------------------+
```

The receiver tracks sequence numbers and detects gaps, out-of-order arrivals, and duplicates. The header must clearly specify byte order, sequence width, wrap-around rules, and stream/session identification.

### 3.2. Packet Loss Ratio

In a basic measurement, if the sender transmits `N_sent` datagrams with unique sequence numbers and the receiver observes `N_received_unique` matching datagrams within the measurement window:

\[
LossCount = N_{sent} - N_{received\_unique}
\]

\[
LossRate = \frac{N_{sent} - N_{received\_unique}}{N_{sent}} \times 100\%
\]

For example, the sender transmits 100,000 datagrams and the receiver receives 99,700 unique sequence numbers:

\[
LossRate = \frac{100,000 - 99,700}{100,000}\times100\%
= 0.3\%
\]

The calculation must account for late datagrams and reordering. If the receiver closes the window too early, delayed packets may be miscounted as lost. Define a wait/reorder window and report late arrivals separately if appropriate.

### 3.3. Reordering and Duplicates Are Not Loss

Suppose the sender transmits sequences `100, 101, 102, 103`, and the receiver sees `100, 102, 101, 103`. No packet was lost, yet `102` arrived before `101`: this is reordering.

If the receiver sees `100, 101, 101, 102`, sequence `101` appears twice: this is a duplicate. A duplicate does not mean an extra distinct datagram was delivered.

| Observation | Interpretation |
|---|---|
| Temporary sequence gap later filled | Reordering or late packet; not yet final loss. |
| Sequence gap remains after reorder timeout | Can be counted as loss per measurement policy. |
| Same sequence appears multiple times | Duplicate datagram or application-layer sender retry. |
| Packet arrives after application deadline | Late packet; may be unusable for real-time apps even though not lost at transport. |

### 3.4. Sequence Number Wrap-Around

With finite bit width, sequence numbers wrap back to 0 after the maximum value. A 16-bit field wraps from 65,535 to 0; 32-bit fields have a much longer cycle. The receiver must compare sequences using modular arithmetic and bound the reorder window to distinguish new packets from stale ones.

Do not use naive integer comparisons that ignore wrap-around. If multiple streams share one socket, each stream needs its own sequence space or a stream ID to avoid cross-stream confusion.

### 3.5. Aligning Sender and Receiver Counters

To compute loss accurately, sender and receiver must agree on the measurement window. Session IDs, sequence ranges, and start/end times can define it. If the two machines lack synchronized clocks, do not subtract their absolute timestamps to infer one-way latency.

Sequence numbers let you count missing datagrams without synchronized clocks across hosts. To measure one-way latency, clocks must be synchronized with a known error margin; otherwise, measure round-trip time or single-host clock timestamps.

## 4. What Is Jitter?

### 4.1. Non-Constant Delay

Two datagrams sent 20 ms apart might arrive 20 ms, 18 ms, or 45 ms apart. Variation in inter-arrival spacing is generally called packet delay variation; in many real-time applications, it is referred to as jitter.

High jitter can cause choppy audio/video, force larger playback buffers, or make packets miss deadlines. Jitter differs from latency: a flow can have high yet steady latency, or low average latency with wild spikes.

### 4.2. Interarrival Spacing

Let `A_i` be the time the receiver receives the `i`-th datagram. The interarrival time is:

\[
I_i = A_i - A_{i-1}
\]

If a sender transmits evenly every 20 ms, the receiver might observe interarrival times of 19 ms, 21 ms, 35 ms, and 5 ms. Variation around the sending cadence reflects jitter and bursts.

There are multiple ways to quantify jitter. A dashboard must state whether it reports interarrival standard deviation, peak-to-peak variation, delay-variation percentiles, or the RTP interarrival jitter algorithm; these numbers are not interchangeable.

### 4.3. RTP Interarrival Jitter

RTP (RFC 3550) defines an interarrival jitter estimate based on transit-time differences between consecutive packets. Let:

- `S_i` be the send timestamp of packet `i`, converted to RTP clock units.
- `R_i` be the arrival time of packet `i` in the same clock units.
- `T_i = R_i - S_i` be the transit time.
- `D(i-1,i) = T_i - T_{i-1}` be the transit difference between consecutive packets.

The receiver updates the jitter estimate using a smoothing filter:

\[
J_i = J_{i-1} + \frac{|D(i-1,i)| - J_{i-1}}{16}
\]

This smoothing filter prevents the estimate from jumping on single outlier packets. Results are usually reported in RTP timestamp clock units and converted to milliseconds via the corresponding clock rate.

For example, with an 8,000 Hz audio RTP clock, one timestamp unit equals 1/8,000 second = 0.125 ms. A jitter estimate of 80 units equals roughly 10 ms. Clock rate must come from the payload format/codec; never assume every RTP stream uses 8 kHz.

### 4.4. Jitter Is Not a Single Universal Formula

In non-RTP tools or applications, “jitter” may be calculated differently. Some tools report standard deviation of interarrival times, some report mean absolute transit difference, and others report percentile delay variation.

When comparing two reports, ask:

- Were timestamps recorded at the sender or receiver?
- Are clocks synchronized?
- Is jitter computed across consecutive packets or against expected cadence?
- Are reordered, duplicate, and late packets excluded?
- What smoothing factor is used?
- Are units ms, microseconds, or RTP clock ticks?

## 5. How Do Loss, Latency, Jitter, and Throughput Relate?

### 5.1. Metrics Describe Different Problems

| Metric | Question answered | Example problem |
|---|---|---|
| Throughput/bitrate | How much data arrives per unit time? | Link or receiver fails to sustain target rate. |
| PPS | How many datagrams are processed per second? | CPU or NIC hits packet-rate limits. |
| Loss | How many datagrams never arrived within the window? | Queue overflow, congestion, firewall drop, or link error. |
| Latency | How long do packets take to arrive/respond? | Long path, queueing, slow application processing. |
| Jitter | How strongly does delay vary across packets? | Variable queues, scheduling, wireless contention, or route changes. |
| Reordering | Do packets arrive out of sending order? | Multipath, load balancing, or paths with differing latency. |

A flow with good average throughput can still suffer loss bursts or high jitter. For real-time media, p95/p99 latency, jitter, and late packets can matter more than average bitrate.

### 5.2. Queueing Creates Latency and Jitter

When packets arrive faster than they can be processed or forwarded, they queue up. Rising queue depth increases latency; rapid changes in queue depth cause interarrival times at the receiver to fluctuate. When queues fill, packets are dropped.

This is why a single congested path can exhibit high latency, high jitter, and packet loss simultaneously. Still, the three metrics do not always rise together; measure each independently.

### 5.3. Burst Loss vs. Random Loss

Two measurements with the same 1% loss rate can affect applications very differently:

- Random loss: scattered losses, such as one packet in every 100.
- Burst loss: several consecutive packets dropped followed by loss-free intervals.

Real-time applications are especially sensitive to burst loss because multiple frames or a contiguous audio segment can be ruined. Report loss per interval, longest consecutive loss burst, and recovery duration rather than only session-wide average loss.

## 6. Measuring UDP with iperf3

### 6.1. Running the Server

On the receiving host:

```bash
iperf3 -s
```

By default, the server waits for the client control connection and receives the test stream. Ensure firewalls permit both the control port and the UDP data stream per your `iperf3` configuration.

### 6.2. Testing UDP at a Target Rate

On the sending host:

```bash
iperf3 -c 192.0.2.60 -u -b 20M -l 1200 -t 30 -i 1
```

Meaning:

- `-c`: measurement server address.
- `-u`: use UDP.
- `-b 20M`: target send bitrate of 20 Mbit/s.
- `-l 1200`: requested buffer/datagram payload size for the test stream.
- `-t 30`: run for 30 seconds.
- `-i 1`: report at 1-second intervals.

Replace addresses, bitrates, and sizes with values appropriate for your authorized environment. `-b` is the sender's target rate; receiver results can be lower if packets are dropped or the path cannot sustain it.

### 6.3. Measuring the Reverse Direction

```bash
iperf3 -c 192.0.2.60 -u -b 20M -l 1200 -t 30 -i 1 -R
```

`-R` instructs the server to send toward the client, testing the reverse path. Do not assume both directions have equal quality; routing, shaping, Wi-Fi, firewalls, and device loads can be asymmetric.

### 6.4. Reading the Results

`iperf3` UDP reports typically include receiver bitrate, datagram count, jitter, and lost/total datagrams. Exact fields vary by version. Check the receiver report and server output rather than relying solely on sender numbers.

Illustrative hypothetical output interpretation:

```text
Sender target:       20.0 Mbit/s
Receiver bitrate:    18.7 Mbit/s
Datagrams:           50,000 total
Lost datagrams:      250
Loss ratio:          0.5%
Jitter estimate:     4.2 ms
```

This shows the receiver observed less than the target rate, 0.5% of datagrams were counted as lost, and jitter was estimated at 4.2 ms per `iperf3`'s calculation. This is an illustration only, not a universal quality threshold for all applications.

### 6.5. Stepping Up Load Controlledly

Test multiple bitrates and datagram sizes to find where loss or jitter begins climbing. Increase load in steps, keep test durations long enough to be representative, and stop before exceeding safe limits for the environment. UDP does not back off automatically during congestion; the sender must pick safe rates.

`iperf3` is a load-generation tool, not a full model of production applications. It does not faithfully mimic every burst pattern, codec, pacing behavior, packet-size distribution, or application deadline logic.

## 7. Measuring with In-App Sequence Numbers

### 7.1. Minimal Measurement Header

A measurement datagram might contain:

```text
struct MeasurementHeader {
    uint32_t stream_id;
    uint32_t sequence;
    uint64_t send_timestamp_ns;
    uint16_t payload_length;
    uint16_t flags;
}
```

This is a conceptual layout; implementations must define network byte order, alignment, versioning, and wrap-around handling. Never transmit raw native structs across different architectures without explicit serialization.

### 7.2. Receiver Statistics Tracking

Per stream, a receiver can maintain:

- `received_unique`: new, valid sequence numbers.
- `duplicate_count`: sequence numbers already seen.
- `reordered_count`: sequences arriving after a higher already-received sequence.
- `missing_pending`: gaps whose reorder window has not yet expired.
- `lost_final`: gaps still missing after the wait deadline expires.
- `bytes_received`: total payload bytes.
- `arrival_interval`: spacing between consecutive arrival timestamps.

If a packet arrives late after already being counted as lost, apply a clear late-arrival policy: leave final loss unchanged and track late recovery separately, or adjust metrics within a defined correction window. Never silently rewrite historical counts without documenting the rule.

### 7.3. Gap and Reorder Detection Pseudocode

```text
on_datagram(stream_id, sequence, payload, arrival_time):
    state = stream_state[stream_id]

    if sequence already seen:
        duplicate_count += 1
        return

    mark sequence as seen
    received_unique += 1
    bytes_received += payload.length

    if sequence is behind highest_sequence:
        reordered_count += 1
    else if sequence > highest_sequence + 1:
        add missing sequence range to pending gaps

    highest_sequence = max_sequence_under_modulo_rules(...)
    expire gaps older than reorder_deadline as lost
```

This pseudocode omits modular arithmetic details and memory bounds. Production systems must bound tracked sequence history, define reorder windows, validate headers, and prevent unbounded memory allocation triggered by peer-supplied sequence values.

### 7.4. Computing One-Way Latency

If the sender records `S_i` and the receiver records `R_i`, one-way delay is estimated by `R_i - S_i` only when both hosts' clocks are sufficiently synchronized with a known error margin. NTP may suffice for some operational checks; high-precision measurements may require PTP or hardware timestamping.

Without trustworthy clock synchronization, measure round-trip time via request/response on a single host's clock, or measure interarrival jitter at the receiver alone. Never subtract timestamps from unsynchronized machines and treat the result as true latency.

## 8. Observing with Wireshark and tcpdump

### 8.1. Wireshark Display Filters

Useful filters:

```text
udp
udp.port == 5004
udp.length > 1200
ip.addr == 192.0.2.60 && udp
```

Substitute the port, address, and threshold for your measured flow. `udp.length` includes both the 8-byte UDP header and payload, so payload length is typically 8 bytes less than `udp.length`.

### 8.2. Statistics and I/O Graphs

In Wireshark, Conversations, Endpoints, and I/O Graphs help inspect:

- Packets per interval.
- Bytes or bits per interval.
- Top endpoints and address/port pairs exchanging the most traffic.
- Bursts, quiet intervals, and rate shifts.
- Packet size distributions.

Choose consistent units and intervals. A bytes/s graph is not the same as packets/s; an unfiltered graph across the entire capture may combine unrelated flows. Use display filters to isolate the target flow.

### 8.3. RTP Analysis

If UDP carries RTP, Wireshark's RTP Stream Analysis tool displays sequence numbers, packet loss, jitter, and stream statistics once Wireshark recognizes/decodes RTP. RTP jitter metrics follow the interarrival jitter model; verify the payload format's clock rate.

If the payload is a custom UDP protocol, Wireshark cannot infer packet loss from the UDP header alone. You need a protocol dissector or application payload sequence numbers.

### 8.4. Capturing with tcpdump

```bash
sudo tcpdump -ni eth0 -s 0 -w udp-observation.pcap 'udp and host 192.0.2.60'
```

`-s 0` requests full snaplen per tool capabilities. Choose the right interface and filter to limit capture load. At high PPS, the capture process or kernel capture buffer itself can drop packets; check tcpdump's end-of-session statistics and consider an independent capture point.

### 8.5. Capture Drops Are Not Network Loss

If tcpdump reports packets dropped by kernel, the capture socket could not drain packets fast enough. Do not count packets missing from a pcap file as network loss if the capture point dropped them.

Compare sender/receiver captures, NIC/kernel counters, and application sequence numbers. If the receiver application reports gaps while the receiver capture sees all datagrams, investigate socket queues, truncation, or slow application reads. If the sender capture sees packets going out while the receiver capture sees none, investigate the path or capture point.

## 9. OS and Socket Counters

### 9.1. Linux: UDP MIB Counters

```bash
nstat -az | grep -E 'Udp(In|Out|Rcvbuf|Sndbuf|InErrors)'
netstat -su
```

Common counters, depending on kernel version:

- `UdpInDatagrams`: UDP datagrams delivered to applications/sockets.
- `UdpOutDatagrams`: UDP datagrams sent from the host.
- `UdpInErrors`: aggregate UDP receive errors.
- `UdpRcvbufErrors`: datagrams dropped due to insufficient receive buffer/socket queue space.
- `UdpSndbufErrors`: errors related to send buffers or transmission resources.
- `UdpInCsumErrors`: detected UDP checksum errors.

MIB counters are cumulative and can vary across kernels. Record start and end values to compute deltas. An increasing counter does not automatically indicate network path loss; for example, `UdpRcvbufErrors` points to host-side receive buffer drops.

### 9.2. Inspecting Socket Memory and Queues

```bash
ss -u -a -m
```

This command can display UDP sockets along with memory/queue usage depending on kernel and iproute2 versions. Check which sockets show growing receive memory, large queues, or abnormal state. Exact formatting varies across versions.

`SO_RCVBUF` sizes the kernel receive buffer, not the buffer passed to each `recvfrom()` call. Increasing receive buffers can absorb short bursts, but will not fix an application that consistently reads too slowly; it also increases memory usage when many sockets exist.

### 9.3. NIC and Interface Counters

```bash
ip -s link show dev eth0
ethtool -S eth0
```

`ip -s link` shows interface packet/byte/error/drop totals. `ethtool -S` provides driver/NIC-specific counters, potentially including RX missed, no-buffer, queue drops, or hardware errors. Counter names depend on vendor and driver.

If NIC drops rise while `UdpRcvbufErrors` stays flat, packets may be lost before reaching the UDP socket. If socket receive errors climb while NIC counters stay clean, investigate kernel queues and application read rates.

### 9.4. Windows

PowerShell:

```powershell
Get-NetAdapterStatistics
Get-NetUDPEndpoint
netstat -s -p udp
```

These commands show adapter statistics, UDP endpoints, and protocol counters. Exact detail depends on Windows version and drivers. Correlate OS counters with application logs carrying sequence numbers; adapter counters do not replace end-to-end measurements.

## 10. Jitter Buffers and Real-Time Application Deadlines

### 10.1. What Does a Jitter Buffer Do?

Voice/video applications often use a jitter buffer to hold incoming packets briefly, sort them by sequence/timestamp, and play them out smoothly. The buffer absorbs arrival-time variation and packet reordering.

A buffer that is too small causes slightly delayed packets to be discarded even though they were not lost on the network. A buffer that is too large adds interactive latency. Size the buffer according to codec traits, packetization interval, jitter distribution, and acceptable application latency.

### 10.2. Late Packets Differ from Lost Packets

A packet can arrive after the moment the application needed to play it. At the network layer, it arrived; at the application layer, it missed its deadline and may be dropped. Reports should separate:

- Network loss: sequences never received within the measurement/reorder window.
- Late arrival: packets arriving past the playback/processing deadline.
- Reordering: packets arriving out of sequence order yet within the wait window.
- Duplicate: the same sequence received multiple times.

For real-time media, late loss can matter just as much as whether a packet eventually arrives.

### 10.3. Sizing Buffers by Percentiles

Do not size a jitter buffer solely around average jitter. If p95 delay variation is 18 ms while p99 is 70 ms, a 20 ms buffer handles most packets yet still suffers tail late drops. Choosing buffer size balances latency against on-time delivery ratio.

Track p50/p95/p99 interarrival variation, late-packet ratio, and end-to-end latency under the same workload. No single jitter threshold fits every codec, network, and user experience goal.

## 11. Measurement and Isolation Workflow

When a UDP flow has low bitrate, high loss, or abnormal jitter:

1. Identify stream ID/tuple, direction, packet size, target bitrate, and interval.
2. Measure sender datagrams/bytes and receiver unique datagrams/bytes within the same session window.
3. For end-to-end loss, use sequence numbers or tools with sequence tracking; account explicitly for reordering and late arrivals.
4. Measure jitter at the receiver, documenting the algorithm, clock rate, and units.
5. Run `iperf3 -u` with stepped load to locate the threshold where loss or jitter climbs.
6. Capture at sender and receiver; check capture drops before concluding network loss.
7. Read `UdpRcvbufErrors`, NIC RX drops, interface counters, and socket memory to spot host-side drops.
8. Inspect CPU, PPS, worker queues, and how fast the application calls `recvfrom()`.
9. Check Wi-Fi signal/retries, switch/router queues, QoS, shaping, firewalls, and routing if packets vanish between two capture points.
10. Repeat the exact measurement after each change and compare throughput, loss, jitter, p95/p99 latency, and CPU.

### 11.1. Root-Cause Orientation Table

| Observation | Where to look first |
|---|---|
| High sender count, low receiver count; packet in sender capture, missing from receiver capture | Path, switches/routers, wireless, firewall, or intermediate capture points. |
| Receiver capture sees packets yet app sequence counter has gaps | NIC/driver/kernel/socket queue, filters, truncation, or app read/parsing. |
| `UdpRcvbufErrors` increasing | Socket receive buffer/queue and application reading speed. |
| NIC RX missed/drops increasing | RX rings, driver, IRQ/softirq, RSS, and CPU packet processing. |
| Low loss yet high jitter | Queueing, scheduling, wireless contention, route variation, or sender bursts. |
| Average bitrate met yet p99 jitter/loss bursts are bad | Short intervals, queue depth, burst pattern, and app deadlines. |
| Actual sender bitrate below target | Sender pacing, CPU, send buffer, qdisc, or tool limits. |
| Capture reports kernel drops | Capture host cannot keep up; do not use that pcap as loss ground truth. |

## 12. Designing Dashboards and Reports

A dashboard for a UDP flow should include:

- Sent/received datagrams and payload bytes.
- Send/receive bitrate and PPS per interval.
- Loss count, loss ratio, and burst loss length.
- Duplicate, reordering, and late-packet counts.
- Jitter estimate along with its definition and clock rate.
- Latency p50/p95/p99 when clock measurement is valid.
- Datagram size histogram.
- Socket/NIC drop counters and capture drop counters.
- Per-core/softirq CPU, queue depth, and application processing time.

Label the dashboard with application version, receiver location, interface, network path, packet size, and QoS settings. Reporting simply “UDP loss 1%” without the measurement method, window, and observation point makes comparisons unreliable and invites misdiagnosis.

## 13. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| `sendto()` succeeding means the peer got the datagram | It only confirms local send handoff per API semantics; UDP has no transport ACK. |
| UDP has built-in sequence numbers to measure loss | Detecting loss/reordering requires application sequence numbers or a protocol like RTP. |
| Loss ratio is simply sender count minus receiver count immediately | You need an aligned session/window and reorder timeout to avoid counting delayed packets as lost. |
| Reordering is packet loss | Packets can arrive out of order yet all still arrive. |
| Jitter and latency are identical | Latency is delay; jitter is variation in delay/interarrival per measurement definition. |
| Average jitter fully describes real-time quality | Examine distribution, percentiles, bursts, and late packets. |
| High bitrate means packet processing is not bottlenecked | High PPS with small packets can saturate CPU/NIC well before line rate. |
| `UdpRcvbufErrors` means packets were lost on the Internet | It indicates drops at the host's receive buffer, not path loss. |
| Missing packets in a pcap always mean network loss | Capture sockets and kernels can also drop packets. |
| Increasing `SO_RCVBUF` fixes every loss | It helps absorb bursts, not NIC drops, path loss, or sustained slow app processing. |
| RTP jitter and every tool's jitter use the same formula | Always state the algorithm, clock rate, and units for each tool. |

## 14. Self-Check

**Scenario 1:** The receiver records 24,000,000 payload bytes over 8 seconds. What is the average payload bitrate?

**Hint:** `8 × 24,000,000 / 8 = 24,000,000 bits/s`, equal to 24 Mbit/s.

**Scenario 2:** The sender transmits 200,000 unique sequence numbers; the receiver gets 199,000 unique sequences after the reorder window expires. What is the loss ratio?

**Hint:** `(200,000 - 199,000) / 200,000 × 100% = 0.5%`.

**Scenario 3:** The receiver observes sequences `10, 12, 11, 13`. Is there packet loss?

**Hint:** There is no final loss in this sequence; packet 12 arrived before 11, so this is reordering.

**Scenario 4:** RTP jitter estimate is 80 timestamp units at an 8 kHz clock rate. How do you convert this to milliseconds?

**Hint:** `80 / 8000` seconds = 0.01 seconds = 10 ms.

**Scenario 5:** `UdpRcvbufErrors` climbs while the application receives fewer datagrams than sent. Where should you investigate?

**Hint:** Inspect socket receive buffer/queues, application read rate, worker backlog, and memory pressure before concluding network loss.

**Scenario 6:** Receiver capture shows all packets, yet the application reports sequence gaps. What causes are possible?

**Hint:** Packets could be dropped after the capture point at the NIC/driver/kernel/socket queue, truncated, filtered, or discarded by the parser. Check socket/NIC counters and application logs.

## Conclusion

UDP provides no built-in ACK or sequence numbers, so loss and ordering measurements rely on application-layer sequence tracking or specialized tools. Compute bitrate from bytes and elapsed time, PPS from datagrams and intervals, and always report jitter alongside its algorithm and units. For RTP, interarrival jitter is a smoothed estimate of transit-time variation; for other protocols, define the calculation clearly. To isolate causes, compare sender/receiver counts, packet captures, capture drops, UDP MIB counters, NIC drops, socket queues, and application read speed. A sound report separates network loss, host queue drops, truncation, reordering, and late packets while keeping workload and intervals consistent in before/after comparisons.
