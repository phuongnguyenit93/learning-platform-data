# Measuring Useful Goodput Instead of Only Counting Bytes on the Wire

When evaluating network performance, it is important to distinguish between **bandwidth**, **throughput**, and **goodput**. Bandwidth describes the maximum or nominal transmission capacity of a link; throughput is the data rate observed at a specific layer and measurement point; goodput is the rate of useful data actually received and usable by the application. An interface may report hundreds of megabits per second while the application still receives less useful data due to headers, ACKs, retransmissions, packet loss, duplicate data, or processing time.

Counting bytes on an interface only answers the question "how many bytes passed the measurement point as defined by that counter?" It does not by itself answer "how much new, valid data did the application receive per second?" To evaluate TCP or UDP accurately for your goal, you must clearly specify the measurement layer, start/end points, traffic direction, types of bytes counted, and measurement interval.

## 1. Distinguishing Bandwidth, Throughput, and Goodput

These three concepts are related but not interchangeable:

- **Bandwidth:** the nominal capacity or rate of a link, typically expressed in bits/s such as 100 Mb/s or 1 Gb/s. This is the theoretical or configured limit of the link, not a guarantee of what the application will always achieve.
- **Throughput:** the observed data rate over a time interval at a specific layer. It can be measured at Ethernet, IP, TCP/UDP, or the application layer; each layer counts different bytes.
- **Goodput:** the rate of new, valid payload received and usable by the application, excluding transport overhead as well as retransmitted or duplicate data.

A practical definition:

```text
goodput (bit/s) =
    unique useful application payload bytes received
    * 8
    / measurement interval (seconds)
```

Units must be stated explicitly. `Mb/s` usually denotes megabits per second (10⁶ bits/s), whereas `MB/s` denotes megabytes per second (10⁶ bytes/s). One byte equals 8 bits; 100 MB/s corresponds to 800 Mb/s. Tools may use decimal or binary prefixes such as MiB/s; always check units before comparing.

### Example

Suppose an application receives and verifies 1,000,000,000 bytes of new payload in 10 seconds:

```text
goodput = 1,000,000,000 * 8 / 10
        = 800,000,000 bit/s
        = 800 Mb/s
```

During the same interval, a counter at a network point records 1,050,000,000 bytes in the transmission direction. The rate at that measurement point is 840 Mb/s. The difference may come from headers, retransmissions, duplicate data, or differences in the byte scope counted by that counter. ACKs usually travel in the reverse direction; they are only in the denominator if the measurement combines both directions. This is an illustrative example; attributing root cause requires cross-referencing captures and counters at the exact measurement points.

## 2. Identifying the Layer Being Measured

A packet traverses multiple layers. Each layer can add headers or metadata, so byte counts measured at different points are not identical.

| Layer / Measurement Point | May Include | Does Not By Itself Reveal |
|---|---|---|
| Application | Business payload, application framing, decrypted or verified data | TCP/IP/Ethernet headers and data lost before reaching the application |
| TCP/UDP | Transport headers and transport-layer payload | Total IP/Ethernet overhead on the wire |
| IP | IP header and IP payload | Ethernet framing and physical link overhead |
| Ethernet/NIC | Frame bytes or interface counters as defined by the driver | How many new payload bytes the application received |
| Physical link | May include framing, preamble, inter-frame gap, and line-coding overhead depending on measurement method | Business outcome or unique application data |

For example, TCP payload is encapsulated in a TCP segment; the TCP segment is encapsulated in an IP packet; the IP packet sits inside an Ethernet frame. NIC counters may exclude FCS, preamble, or inter-frame gap depending on hardware and driver. Therefore, you should not take an interface counter and call it application goodput.

When writing reports, explicitly state "L3 throughput at interface X," "TCP payload rate at the receiver," or "application goodput at service Y." Naming both the layer and measurement point enables others to reproduce the measurement and interpret the numbers correctly.

## 3. Which Bytes Count as Useful?

Goodput depends on the application's goal. You must define useful payload before measuring:

- For file transfer, typically new file bytes received and verified for integrity.
- For HTTP, may count response body or business content bytes; state clearly whether compression, framing, and metadata are included.
- For RPC, may count request/response payload or completed operations per second. Counting bytes alone does not fully reflect value when operation sizes vary.
- For media, may count media payload decoded and played before its deadline; bytes arriving too late may no longer be useful.
- For telemetry, may count valid new samples or unique payload bytes after deduplication.

For TCP, the receiving application can count new bytes read from the stream. TCP already handles retransmission and duplicate segment suppression at the transport layer, so the application does not see each retransmission as a new payload copy. When measured at the NIC or in a packet capture, retransmissions still consume link bandwidth without increasing the new bytes delivered to the application. However, if the application resends the same request at the application layer after a timeout, the server may still receive two logical requests; a Request ID/deduplication mechanism is needed to avoid counting or processing the work twice.

For UDP, the receiver should use a Message ID or Sequence Number in the payload if it needs to drop duplicates and detect loss/reordering. UDP does not automatically suppress duplicate datagrams at the transport layer. If you simply sum the Length of every received datagram, the same message sent twice may be counted twice even though the application should only process it once.

## 4. Overhead and Retransmissions Reduce Goodput

Part of link capacity is spent on control information and headers rather than application payload:

- Ethernet header, VLAN tag, and trailer/FCS depending on the measurement point.
- IP header and IPv6 extension headers if present.
- TCP or UDP header.
- TCP ACKs in the reverse direction and control packets.
- Retransmissions when TCP must resend unacknowledged data.
- UDP application-level ACK/retry traffic if implemented by the application.
- Tunnels, VPNs, encapsulation, TLS records, and application protocol framing.

The ratio of payload to total bytes at a measurement point can be estimated as:

```text
payload efficiency =
    useful application payload bits
    / measured network bits
    * 100%
```

This metric is meaningful only when the numerator and denominator share the same direction, same time interval, and clear measurement boundaries. If the denominator includes reverse-direction ACKs while the numerator counts only one-way payload, the ratio is no longer an apples-to-apples comparison.

### Header Examples

With IPv4 and TCP without options, a packet may carry a 20-byte IPv4 header and at least a 20-byte TCP header before the payload. With a base IPv6 header and basic TCP header, headers are 40 + 20 bytes. The UDP header is fixed at 8 bytes, though the IP header and other encapsulations still apply.

This is only overhead at certain layers; Ethernet framing, VLANs, tunnels, TLS, TCP options, and control packets can make total overhead higher. With very small payloads, the header-to-payload ratio is usually higher; batching application records appropriately can reduce overhead, though latency and message size trade-offs must be weighed.

### Retransmissions

TCP retransmissions consume extra bytes on the wire without increasing goodput if that payload was already successfully received earlier. Loss can also reduce the sending rate because congestion control lowers the congestion window. A packet capture can reveal retransmissions; receiver application counters typically count only new stream bytes delivered.

UDP does not retransmit automatically. If the application implements datagram retries, retransmissions increase network throughput, but only the first valid receipt should be counted as useful payload for an operation. If the application does not retry, loss directly reduces the useful bytes received.

## 5. TCP: Measuring New Payload and Understanding Window Limits

TCP throughput is influenced by RTT, congestion window (`cwnd`), receive window (`rwnd`), loss, CPU, socket buffers, and application read/write rates. Unacknowledged data in transit is typically capped by the smaller of `cwnd` and `rwnd`.

A key concept is the **Bandwidth-Delay Product (BDP)**, the amount of data that needs to be "in flight" to fill a link with a given RTT:

```text
BDP (bytes) = bottleneck bandwidth (bits/s) * RTT (seconds) / 8
```

For example, a link with a 1 Gb/s bottleneck and 20 ms RTT:

```text
BDP = 1,000,000,000 * 0.020 / 8
    = 2,500,000 bytes
    ≈ 2.5 MB (decimal)
```

To keep the link continuously busy under ideal conditions, the amount of data allowed outstanding needs to be roughly BDP or greater. If the effective window is much smaller, the sender may have to wait for ACKs before sending more data, resulting in throughput below link capacity.

In practice, TCP is also constrained by congestion control, receive window, pacing, packet loss, CPU, and the application. BDP is a tool for reasoning about required window size, not a promise that simply increasing buffers will reach that speed.

### Reading TCP State

On Linux, `ss -ti` can show per-connection details such as RTT, congestion window, retransmissions, and delivery rate depending on the kernel. These fields help determine whether a flow is window-limited, loss-limited, or latency-limited. Example:

```bash
ss -ti dst 192.0.2.20
```

Output depends on kernel version and observation privileges. `delivery_rate` is an estimate from the TCP stack, not necessarily equal to business goodput; cross-check against the bytes processed by the receiving application.

## 6. UDP: Distinguishing Sending Rate from Useful Receive Rate

With UDP, the sender can transmit datagrams at a configured bitrate without built-in congestion control or flow control in basic UDP. This makes two metrics crucially different:

- **Offered/send rate:** the rate at which the sender attempts to push datagrams into the network.
- **Receive rate/goodput:** the rate of new, valid payload actually received and accepted by the receiver.

If the sender transmits at 50 Mb/s but the receiver reports 5% datagram loss, the useful payload received will be lower than the send rate, even before accounting for duplicates, application errors, or overhead. You must measure at the receiver and use sequence IDs to identify missing, duplicate, and out-of-order datagrams.

Do not raise the UDP send rate just to make the throughput number look higher. If the link or receiver is already overloaded, increasing bitrate can worsen loss and jitter. UDP applications on shared networks need rate control or congestion control suited to the protocol and environment.

## 7. Practical Measurement Tools

### iperf3 for TCP Throughput

Run the server on the receiving machine:

```bash
iperf3 -s
```

Run the client:

```bash
iperf3 -c 192.0.2.20 -t 30 -O 3
```

This command measures a single TCP stream for 30 seconds and omits the first 3 seconds to reduce startup effects in the result. Replace the address with your test server. To measure the reverse direction:

```bash
iperf3 -c 192.0.2.20 -t 30 -O 3 -R
```

To compare a single stream with multiple parallel streams:

```bash
iperf3 -c 192.0.2.20 -t 30 -O 3 -P 4
```

`-P 4` creates four parallel streams. Multiple streams can achieve higher aggregate throughput than one stream when a single TCP flow is bounded by RTT, congestion window, or CPU; however, that result does not prove a single connection can reach the same rate. Report both single-stream and parallel-stream results if the real application uses both patterns.

`iperf3` measures data at the application/socket level and reports transfer speed as defined by the tool; it does not count every Ethernet byte on the wire. TCP benchmark results also do not replace business goodput because synthetic workloads do not necessarily have the same framing, encryption, processing, or verification as the real application.

### iperf3 for UDP

Run the server:

```bash
iperf3 -s
```

Run the UDP client with a target bitrate:

```bash
iperf3 -c 192.0.2.20 -u -b 20M -l 1200 -t 30
```

In this example, `-b 20M` sets a target bitrate of 20 Mb/s and `-l 1200` sets a test datagram size of 1,200 bytes as defined by `iperf3`. Increase the bitrate step by step and monitor receiver-side results, especially datagram loss and jitter. Do not use an arbitrary high bitrate and treat the sender's output rate as goodput.

`iperf3` UDP is useful for testing datagram handling capacity and loss along the path. For true application goodput, have the receiver count unique payload after format validation, application checksum verification if applicable, and duplicate handling.

### Measuring at the Application

For real applications, record:

- New payload bytes accepted by the receiver.
- Completed messages/operations and bytes per operation.
- Messages dropped due to errors, duplicates, expiration, or invalidity.
- Start/end timestamps along with deadlines.
- Processing time and pending request count.

For file transfers, compare the input file size with received output file bytes and verify the checksum/hash after transfer. For RPC, report both bytes/s goodput and operations/s because small and large operations have different value.

## 8. Packet Captures and Interface Counters

Packet captures help explain the gap between network throughput and goodput:

| Tool | Can Help Identify |
|---|---|
| Wireshark | TCP retransmissions, duplicate ACKs, TCP window, packet sizes, UDP datagrams, IP fragmentation |
| tcpdump | Saving captures at an endpoint or interface to compare both sides |
| `ip -s link` | Interface RX/TX bytes, packets, errors, and drops on Linux |
| `ethtool -S` | Detailed NIC/driver counters; field names depend on the device |
| `sar -n DEV 1` | RX/TX rate trends over time on Linux |
| `nstat` / `netstat -s` | System-level TCP/UDP and error counters |
| `Get-NetAdapterStatistics` | Interface statistics on Windows |

Some Linux commands:

```bash
ip -s link show dev eth0
sar -n DEV 1
nstat -az
```

Useful Wireshark display filters:

| Filter | Purpose |
|---|---|
| `tcp` | Show TCP |
| `udp` | Show UDP |
| `tcp.analysis.retransmission` | Find TCP retransmissions identified by Wireshark |
| `tcp.analysis.duplicate_ack` | Find duplicate ACKs |
| `tcp.window_size` | Inspect decoded TCP window field/size |
| `udp.port == 5000` | Filter UDP where one side uses port 5000 |
| `ip.flags.mf == 1 || ip.frag_offset > 0` | Find IPv4 fragments |

Host captures can be affected by checksum offload, TSO, GSO, or GRO. Outbound packets may be segmented by the NIC after the capture point; inbound packets may be coalesced by GRO before the capture tool sees them. Consequently, packet sizes and checksums in an endpoint capture sometimes differ from actual frames on the wire. When verifying wire rate or physical errors, compare captures at multiple points or use appropriate measurement hardware.

Interface counters also have driver-specific semantics. Some counters exclude FCS, preamble, or inter-frame gap; do not add or subtract counters from different layers without understanding their scope.

## 9. Repeatable Benchmarking Methodology

A measurement is only meaningful when conditions and scope are documented. Practical workflow:

1. Define the question: measuring line rate, L3 throughput, TCP payload rate, UDP receive rate, or application goodput.
2. Choose sender/receiver measurement points and direction; record interfaces, addresses, ports, and routes.
3. Document path configuration: NIC speed, MTU, VLAN/tunnels, RTT, network type, and intermediate devices.
4. Define the workload: payload size, connection/stream count, read/write ratio, run duration, and concurrency level.
5. Run a warm-up before sampling so initialization phases do not skew results.
6. Measure during a sufficiently long steady-state window, repeat multiple times, and record individual run results.
7. Monitor CPU, memory, socket queues, retransmissions, loss, jitter, and interface drops concurrently.
8. Measure at the receiving application to count useful bytes/messages actually accepted.
9. Report the median and distribution (p50/p95/p99 where appropriate), rather than cherry-picking the highest run.
10. Record tool versions, OS, kernel, configuration, and any changes between runs.

### Controlling Confounding Factors

- Avoid unrecorded competing workloads on the same path; if cross-traffic exists, measure and report it.
- Monitor sender and receiver CPU so the benchmark is not limited by encryption, copying, or data processing.
- Test both small and large payloads because header-to-payload ratios differ.
- Measure single-flow and multi-flow separately.
- Measure both directions; full-duplex Ethernet may have independent capacity per direction, but real bottlenecks can be asymmetric.
- Do not ignore loss/jitter just because average throughput is high.
- Keep the same measurement boundaries when comparing before/after optimizations.

## 10. High Throughput Does Not Guarantee Good Latency

Throughput measures data volume over an interval; latency measures the time for a message or operation to travel from start to finish. A system can achieve high throughput via long queues while forcing requests to wait a long time.

For instance, large batches can increase bytes/s by reducing call count and overhead, yet make small messages wait longer before being sent. Similarly, oversized buffers can hold excessive queued data and increase bufferbloat. For interactive applications, measure both goodput and p95/p99 latency.

Metrics to examine together:

| Metric | Question Answered |
|---|---|
| Bandwidth / link rate | What is the configured or nominal capacity of the link? |
| Layer throughput | How many bits/bytes pass the measurement point per second? |
| Goodput | How much new, useful payload does the application receive per second? |
| RTT | How long does one round trip between endpoints take? |
| Latency p95/p99 | How long do slow requests in the tail of the distribution take? |
| Loss / retransmissions | How many packets/segments were lost or had to be resent? |
| Jitter | How does latency vary across consecutive datagrams/media packets? |
| Queue depth | How much data is waiting in sockets, workers, or network devices? |

## 11. Reading a Sample Measurement Result

Suppose a 30-second test produces:

| Metric | Result |
|---|---:|
| Nominal link rate | 1 Gb/s |
| Single-stream TCP throughput at tool | 620 Mb/s |
| Four-stream TCP throughput | 910 Mb/s |
| Application goodput under real workload | 560 Mb/s |
| Median RTT | 18 ms |
| Retransmissions in capture | Present, occurring in bursts |

Conclusions that can be drawn:

- Four streams achieve higher aggregate throughput than one stream, but that does not mean a single connection achieves 910 Mb/s.
- Real-workload goodput is lower than the `iperf3` result; check framing, application processing, encryption, request size, concurrency, and queues.
- Burst retransmissions may cause TCP to slow its sending rate; correlate loss timestamps with throughput and RTT.
- The 1 Gb/s link rate is the nominal interface limit, not a guaranteed goodput target.

You cannot determine root cause from this table alone. You also need CPU, socket windows, `cwnd`/`rwnd`, interface drops, packet sizes, and captures at both ends. This example shows why a single throughput number is insufficient for evaluating application experience.

## 12. Misconceptions to Avoid

**"Interface reports 900 Mb/s means the application receives 900 Mb/s of useful data."** Incorrect. Counters can include headers, retransmissions, and non-business traffic.

**"TCP ACKs increase goodput."** ACKs support reliability and flow control, but ACKs themselves are not new application payload.

**"TCP retransmissions are additional useful data delivered."** Incorrect. Retransmissions consume link resources but usually do not increase the new bytes received by the application.

**"UDP send rate is UDP goodput."** Incorrect. The sender may transmit faster than the receiver receives; measure at the receiver along with loss and duplicates.

**"iperf3 results are application performance."** Incorrect. `iperf3` isolates part of the link and socket path; real workloads also involve framing, encryption, processing, databases, and business logic.

**"High throughput means fast request responses."** Incorrect. Long queues or large batches can raise throughput while worsening latency and tail latency.

**"One benchmark run is enough to conclude."** Incorrect. Results depend on cross-traffic, CPU, RTT, congestion, warm-up duration, and network state. Repeat runs and record conditions.

## 13. Workflow for Diagnosing Low Goodput

When interface throughput is high but the application receives little useful data, inspect layer by layer:

1. Verify the goodput definition: which payload bytes are counted, and are duplicate, erroneous, or expired messages excluded?
2. Compare sender application bytes with receiver application bytes over the same interval.
3. Cross-check TCP/UDP socket counters and packet captures for retransmissions, loss, duplicates, reordering, or datagram truncation.
4. Check IP fragmentation, MTU, tunnel overhead, and packet sizes.
5. For TCP, inspect RTT, `cwnd`, `rwnd`, delivery rate, socket buffers, and application read/write speed.
6. For UDP, compare offered rate and receive rate; check sequence gaps, duplicates, jitter, and receiver queues.
7. Check CPU, memory copies, encryption/compression, thread/worker saturation, and downstream latency.
8. Check NIC/interface drops, queue drops, driver counters, and cross-traffic.
9. Re-run the benchmark with the same measurement points and workload after each change.

Goodput is the metric closest to user-perceived value when the goal is payload delivery. Lower-layer throughput remains necessary to find overhead and bottlenecks, but it must be placed alongside the bytes or operations actually accepted by the application. A solid performance report always specifies measurement layer, direction, duration, workload, loss/retransmissions, and latency so numbers can be explained and reproduced.
