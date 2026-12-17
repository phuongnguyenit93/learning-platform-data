# iperf3: Measuring TCP, UDP, and Choosing Experiment Parameters

`iperf3` is a tool that generates test traffic between two endpoints to measure throughput and observe characteristics of TCP or UDP. One side runs in server mode while the other runs as a client and drives the test. For TCP, results typically focus on throughput, retransmissions, and congestion window; for UDP, the receiver reports received bitrate, datagram loss, and a jitter estimate.

A meaningful measurement requires controlling the protocol, traffic direction, stream count, duration, data size, target rate, and endpoint state. `iperf3` results reflect the path and capabilities of the two machines under experimental conditions; they do not automatically prove a production application will achieve the same performance.

After this lesson, you will be able to:

- Start an `iperf3` server and client over IPv4/IPv6.
- Measure TCP throughput in forward, reverse, and multi-stream modes.
- Measure UDP bitrate, packet loss, and jitter using controlled sending rates.
- Choose `-t`, `-i`, `-O`, `-P`, `-R`, `-u`, `-b`, `-l`, `-w`, and related parameters.
- Understand the impact of RTT, BDP, socket buffers, MSS, packet size, and congestion control.
- Save results in JSON format and compare runs under identical conditions.
- Distinguish network bottlenecks from CPU, NIC, socket, firewall, or test-host limitations.
- Design safe, repeatable, and explainable experiment matrices.

## 1. How iperf3 works

### 1.1. Client and server

A basic measurement requires two hosts or two endpoints capable of exchanging data:

```text
Host A (iperf3 client)                        Host B (iperf3 server)
        |                                               |
        |------ TCP control connection --------------->|
        |                                               |
        |====== TCP or UDP test traffic ===============|
        |                                               |
        |<----- results and measurement stats ----------|
```

The server waits for test requests; the client connects to the server, passes test parameters, and initiates the data flow. `iperf3` uses a TCP control connection to coordinate the test session; the test traffic stream can be TCP or UDP. Therefore, a UDP test still requires a working TCP control connection.

### 1.2. Starting the server

On the receiving machine or the host designated as the server:

```bash
iperf3 -s
```

By default, `iperf3` listens on TCP control port 5201. You can specify another port:

```bash
iperf3 -s -p 5205
```

Ensure firewalls allow the TCP control connection to the server port as well as test traffic for the configured protocol/test. For UDP, beyond the TCP control connection, there is UDP data traffic; firewall/NAT policies must allow the data path negotiated by `iperf3`.

### 1.3. Running the client

On the sending machine, use the server's address:

```bash
iperf3 -c 192.0.2.10
```

`192.0.2.10` belongs to a documentation address range. Replace it with an actual test host address you are authorized to use.

By default, the client runs a TCP test for the version's default duration. For comparable reports, explicitly specify duration, reporting interval, and necessary parameters instead of relying on defaults.

### 1.4. Checking the version

```bash
iperf3 --version
iperf3 --help
```

Available options and output formats can vary across versions. If a flag is unrecognized, check `--help` for the exact binary on both client and server. Some newer features require compatible versions on both ends.

## 2. Measuring basic TCP throughput

### 2.1. Single TCP stream

```bash
iperf3 -c 192.0.2.10 -t 30 -i 1
```

Parameters:

- `-c`: run in client mode and specify the server.
- `-t 30`: transmit data for 30 seconds.
- `-i 1`: print statistics at one-second intervals.

By default, the client sends data to the server. Output typically includes per-interval rates and a final summary. A single stream shows the capacity of one TCP flow, though it may be constrained by RTT, congestion window, socket buffers, CPU, or single-flow hashing along the network path.

### 2.2. Reading throughput

Throughput is usually displayed in bit/s, Mbit/s, or Gbit/s. The receiver-side summary indicates how much data the receiving end observed during the test interval. When comparing results, use the same reporting side and the same units.

Do not equate throughput with link speed. For instance, 1 Gbit/s Ethernet does not mean an application achieves exactly 1 Gbit/s of payload; Ethernet/IP/TCP headers, ACKs, pacing, CPU, and competing flows all affect the result.

### 2.3. Retransmissions and congestion window

In TCP mode, output may display retransmission counts and congestion window (`cwnd`) per interval, depending on platform/version and reporting side. Rising retransmissions can indicate packet loss or path problems; `cwnd` variations reflect congestion control responses.

Do not conclude root cause from the `Retr` column alone. Cross-check RTT, packet captures, socket metrics, CPU, NIC counters, and results on both ends. Some OSes or versions do not expose the same level of detail.

## 3. Measuring TCP by direction

### 3.1. Client-to-server direction

```bash
iperf3 -c 192.0.2.10 -t 30 -i 1
```

The client transmits data; the server receives and reports. This is the default test for direction A -> B.

### 3.2. Server-to-client direction

```bash
iperf3 -c 192.0.2.10 -R -t 30 -i 1
```

`-R` (reverse) instructs the server to send data back to the client. This tests direction B -> A. The two directions can differ due to asymmetric routing, shaping, firewalls, Wi-Fi, NIC load, or QoS policies.

### 3.3. Simultaneous bidirectional mode

Some `iperf3` versions support `--bidir` to generate traffic in both directions during the same test:

```bash
iperf3 -c 192.0.2.10 --bidir -t 30 -i 1
```

Check `iperf3 --help` on both ends before using it. If unsupported, run two separate tests or coordinate two processes on a schedule. Bidirectional tests generate higher total load and can yield different results than two unidirectional runs.

### 3.4. Why measure both directions?

A path may have high download speed but low upload speed. Additionally, TCP ACKs travel in the opposite direction of data; congestion on the ACK path can reduce throughput in the forward data direction. Testing each direction independently and simultaneously helps uncover these limits.

## 4. Multiple TCP streams with `-P`

### 4.1. Running parallel streams

```bash
iperf3 -c 192.0.2.10 -P 4 -t 30 -i 1
```

`-P 4` opens four parallel streams. Aggregate throughput can increase if a single stream cannot saturate the path due to RTT, window limits, CPU scheduling, or per-flow hashing limits.

### 4.2. Interpreting results carefully

Multiple streams can raise total throughput, but do not prove a single application connection will be faster. Each stream maintains its own TCP state and congestion control; multiple streams can collectively consume more resources or contend with other traffic.

Compare `-P 1`, `-P 2`, `-P 4`, and `-P 8` under the same conditions. If total throughput rises and then plateaus, inspect CPU, NIC queues, RTT, loss, and link utilization. If throughput increases dramatically only when adding streams, investigate per-flow limits or TCP configuration before blaming the link.

### 4.3. Parallel streams are not always appropriate

Do not use a large `-P` just to produce a high throughput number. An application might open only one TCP connection, in which case a multi-stream benchmark will not reflect real-world experience. High stream counts also increase CPU, socket count, and connection state overhead.

## 5. Measuring UDP: bitrate, loss, and jitter

### 5.1. UDP with a target rate

```bash
iperf3 -c 192.0.2.10 -u -b 20M -l 1200 -t 30 -i 1
```

Key parameters:

- `-u`: use UDP for the test data stream.
- `-b 20M`: set a target sending rate of 20 Mbit/s.
- `-l 1200`: set the buffer/datagram length used for test data.
- `-t 30`: run for 30 seconds.
- `-i 1`: report every second.

For UDP, always specify an explicit bitrate. `-b` is the sender's target rate; the receiver may see less due to packet loss, path capacity, or endpoint processing limits. When using multiple streams, the bitrate limit may apply per stream; check your version's documentation to calculate expected total load.

### 5.2. Why step up UDP rates gradually?

UDP lacks built-in congestion control to back off when the network is congested. If the sender transmits faster than the network or receiver can handle, packets will drop and jitter will rise.

Step through increasing bitrates—for example, 5 Mbit/s, 10 Mbit/s, 20 Mbit/s, then 30 Mbit/s—and stop when loss or latency exceeds safe thresholds. These values are illustrative only; choose test rates appropriate for the environment's capacity and policies.

### 5.3. Reading the UDP receiver report

The UDP summary typically includes:

- Sent bitrate and received bitrate.
- Total datagram count.
- Lost datagram count and loss percentage.
- Jitter estimate.

Prioritize the receiver-side report to see how much data actually reached the receiving endpoint. Sender target rate does not equal receiver goodput.

### 5.4. UDP reverse test

```bash
iperf3 -c 192.0.2.10 -u -b 20M -l 1200 -t 30 -i 1 -R
```

`-R` asks the server to send UDP to the client. Inspect the output to verify which side is sending and which side is reporting loss/jitter. Never assume the reverse direction shares the same QoS, route, or effective bitrate.

## 6. Choosing experiment parameters

### 6.1. Common parameter reference

| Parameter | Effect | When to use |
|---|---|---|
| `-c host` | Run as client to server | Most client measurements. |
| `-s` | Run as server | On the receiving/coordinating endpoint. |
| `-p port` | Select server control port | To avoid the default port or run multiple instances. |
| `-t seconds` | Test duration | Choose long enough to pass startup and observe steady state. |
| `-i seconds` | Reporting interval | Use 1s to spot bursts/fluctuations; use longer intervals to reduce display noise. |
| `-O seconds` | Omit initial seconds from statistics | Exclude TCP slow start/warmup from summary when targeting steady state. |
| `-P n` | Number of parallel streams | Compare per-flow vs. aggregate multi-flow throughput. |
| `-R` | Reverse data direction | Measure server -> client direction. |
| `--bidir` | Simultaneous bidirectional test if supported | Check full-duplex load and bidirectional interaction. |
| `-u` | Use UDP | Measure UDP bitrate, loss, and jitter. |
| `-b rate` | Target rate, especially important for UDP | Generate load at controlled levels. |
| `-l length` | Read/write data buffer length | Test different block/datagram sizes. |
| `-w size` | Socket buffer size | Investigate socket buffer/BDP effects in TCP. |
| `-M mss` | Set TCP MSS | Use only when specifically testing MSS/segmentation behavior. |
| `-4` / `-6` | Select IPv4 or IPv6 | Compare the two address families. |
| `-B address` | Bind to a local address | Choose a source interface/address on multi-NIC hosts. |
| `-J` | Output JSON | Save results for automated parsing and comparison. |
| `--get-server-output` | Fetch server-side output to client | Capture both sides in a single run. |
| `-f format` | Choose display units | Standardize reporting, e.g., `-f m` or `-f g`. |

Not every version supports every option or formats output identically. Consult `iperf3 --help` and documentation for your installed version.

### 6.2. Duration `-t`

Durations that are too short can be skewed by TCP slow start, socket setup, caches, CPU frequency ramp-up, or timer granularity. Durations that are too long increase load and can impact other systems.

For typical baselines, 20–60 seconds can be a starting point in a lab environment; choose duration based on your goal rather than treating it as a rigid rule. For tests assessing long-term stability, run long enough to observe thermal changes, throttling, and queue buildup.

### 6.3. Interval `-i`

A 1-second interval is useful for spotting bursts or short-term fluctuations. However, each interval is also affected by tool sampling and rounding. To evaluate overall performance, examine both per-interval lines and the final summary.

Do not compare a run with `-i 1` against a summary-only run if the question requires pinpointing when loss or throughput shifted.

### 6.4. Omit `-O`

```bash
iperf3 -c 192.0.2.10 -t 30 -O 3 -i 1
```

`-O 3` omits the first three seconds from the test statistics. This helps focus on steady-state performance instead of TCP startup. However, if the goal is to measure connection setup or experience from the very beginning, do not omit this phase.

### 6.5. Buffer size `-l`

`-l` adjusts the test data buffer length. For TCP, it affects the tool's read/write chunk size; TCP remains a byte stream and does not preserve write boundaries. For UDP, it affects the test datagram size as implemented by `iperf3`.

UDP size should fit the Path MTU. Oversized datagrams may undergo IP fragmentation or be dropped if the path does not support them; tiny datagrams raise PPS and processing overhead. Capture traffic to verify actual wire sizes, since `iperf3` test data includes its own header and UDP/IP/Ethernet headers make wire size larger than application payload.

### 6.6. Socket buffer `-w`

```bash
iperf3 -c 192.0.2.10 -w 4M -t 30
```

`-w` sets the requested socket buffer size. A socket buffer that is too small can restrict bytes in flight, especially at high RTT. The operating system may adjust or enforce different limits; inspect actual effective values rather than assuming the requested size is applied verbatim.

### 6.7. MSS `-M`

```bash
iperf3 -c 192.0.2.10 -M 1360 -t 30
```

`-M` requests a TCP MSS. MSS determines TCP segment payload size after accounting for MTU and IP/TCP headers. Do not use it arbitrarily as a "speed booster"; an MSS that is too large may violate PMTU, while a small MSS raises packet rate and overhead. Adjust it only when testing a specific hypothesis about MTU/MSS or tunneling.

## 7. RTT, BDP, and socket buffers

### 7.1. Bandwidth-Delay Product

BDP estimates the amount of in-flight data needed on a path to fully utilize bandwidth over one RTT:

\[
BDP = Bandwidth \times RTT
\]

For example, a 1 Gbit/s link with 40 ms RTT:

\[
BDP = 1{,}000{,}000{,}000 \times 0.04
= 40{,}000{,}000\ bits = 5{,}000{,}000\ bytes
\]

That is roughly 5 MB of in-flight data in decimal units. If the TCP window or effective buffer is much smaller than required, throughput can be capped even when link capacity remains available.

### 7.2. Why can a single stream be slow?

TCP throughput depends on many factors: RTT, `cwnd`, receive window, loss, congestion control, pacing, socket buffers, CPU, and NIC. A single stream may fail to reach line rate on a high-RTT path if the window is insufficient or loss shrinks `cwnd`.

Increasing `-P` can raise total throughput because multiple streams maintain separate congestion windows. That does not prove a single flow can reach the same speed.

### 7.3. Do not raise `-w` mechanically

Larger buffers can help high-BDP paths, but also consume more memory and hold more data in queues, inflating latency if bufferbloat occurs. Measure socket metrics, RTT, `cwnd`, throughput, and queuing before and after changes.

## 8. Saving results and making experiments repeatable

### 8.1. JSON output

```bash
iperf3 -c 192.0.2.10 -t 30 -i 1 -J > tcp-run-01.json
```

JSON saves structured results for script parsing, dashboards, or run comparisons. Keep the raw file intact and record experiment metadata alongside your project's test artifacts.

### 8.2. Fetching server output

```bash
iperf3 -c 192.0.2.10 -t 30 -i 1 --get-server-output
```

Depending on version, server-side output is included in the client output. Collecting both sides lets you compare sender/receiver statistics and spot endpoint-specific differences.

### 8.3. Selecting address and interface

Hosts with multiple NICs or routes may select an unexpected interface. Use `-B` to bind to a specific local address:

```bash
iperf3 -c 192.0.2.10 -B 192.0.2.20 -t 30
```

Also verify the OS routing table to ensure packets egress the intended interface. `-4` and `-6` can explicitly force IPv4 or IPv6 when comparing address families.

### 8.4. Repetition and statistics

A single run can be skewed by background traffic, CPU scheduling, or Wi-Fi fluctuations. Repeat runs under equivalent conditions and report medians alongside ranges/percentiles where appropriate.

Record:

- `iperf3` versions and operating systems on both ends.
- Client/server roles, source/destination addresses, interfaces, and IPv4/IPv6.
- TCP/UDP, stream count, and direction.
- `-t`, `-i`, `-O`, `-b`, `-l`, `-w`, `-M`, and other flags.
- Link speed, RTT, CPU, NIC/driver, and offload settings.
- Throughput, loss, jitter, retransmissions, and test timestamps.

Never compare results if major conditions differ without explicitly noting the differences.

## 9. Sample experiment matrices

### 9.1. TCP matrix

| Goal | Suggested command | What to observe |
|---|---|---|
| Single-stream baseline | `iperf3 -c 192.0.2.10 -t 30 -i 1` | Throughput, retransmissions, `cwnd` if shown. |
| Omit warmup phase | `iperf3 -c 192.0.2.10 -t 30 -O 3 -i 1` | Steady-state throughput. |
| Multiple streams | `iperf3 -c 192.0.2.10 -P 4 -t 30 -i 1` | Total throughput and CPU. |
| Reverse direction | `iperf3 -c 192.0.2.10 -R -t 30 -i 1` | Server -> client performance. |
| Socket buffer | `iperf3 -c 192.0.2.10 -w 4M -t 30` | Changes in throughput/RTT and memory. |
| IPv6 | `iperf3 -6 -c 2001:db8::10 -t 30` | Compare IPv6 path with IPv4. |

`2001:db8::/32` is reserved for documentation. Replace it with your lab IPv6 address.

### 9.2. UDP matrix

| Goal | Suggested command | What to observe |
|---|---|---|
| UDP baseline | `iperf3 -c 192.0.2.10 -u -b 5M -l 1200 -t 30 -i 1` | Receiver bitrate, loss, jitter. |
| Step up bitrate | `iperf3 -c 192.0.2.10 -u -b 20M -l 1200 -t 30 -i 1` | Point where loss/jitter starts climbing. |
| Smaller packets | `iperf3 -c 192.0.2.10 -u -b 5M -l 256 -t 30 -i 1` | PPS and CPU at the same target bitrate. |
| Reverse | `iperf3 -c 192.0.2.10 -u -b 5M -l 1200 -R -t 30 -i 1` | Loss/jitter in server -> client direction. |
| Multiple streams | `iperf3 -c 192.0.2.10 -u -P 2 -b 5M -l 1200 -t 30` | Expected total load and flow distribution. |

When using multiple UDP streams, check how your `iperf3` version applies `-b` per stream so you do not inadvertently generate higher aggregate bitrate than intended.

### 9.3. Change one variable at a time

For example, to test the effect of datagram size:

1. Keep bitrate, duration, endpoints, and stream count constant.
2. Run with `-l 256`.
3. Run with `-l 512`.
4. Run with `-l 1200`.
5. Compare PPS, receiver bitrate, loss, jitter, and CPU.

If you change bitrate, packet size, and stream count simultaneously, you cannot tell which factor caused the difference. Repeat each configuration under consistent background conditions.

## 10. Safety when generating test load

### 10.1. UDP can induce congestion

UDP does not automatically throttle down during network congestion. Setting too high a bitrate can cause packet loss for both the test stream and other traffic sharing the link. Start low, step up gradually, and monitor counters on both ends.

### 10.2. Do not run large tests on unauthorized networks

Test only on endpoints and networks you are authorized to use. Coordinate test windows, maximum bitrates, stream counts, and stop triggers with network administrators when testing in shared or production environments.

### 10.3. Resource limits

High stream counts increase sockets, threads, CPU, and memory usage. High-PPS UDP tests can drive up softirqs, NIC drops, or capture drops. Monitor endpoints and stop immediately if signs of impact to other services appear.

## 11. Combining iperf3 with OS tools

### 11.1. Linux

During tests, monitor:

```bash
ss -tinm
ss -u -a -m
ip -s link show dev eth0
ethtool -S eth0
mpstat -P ALL 1
nstat -az
```

These commands inspect sockets, RTT/`cwnd`/retransmissions (when available), socket memory, interface/NIC drops, per-core CPU, and TCP/UDP counters. Capture counters before and after to compute deltas; exact counter names vary by kernel and driver.

### 11.2. Windows

PowerShell:

```powershell
Get-NetAdapterStatistics
Get-NetTCPConnection
Get-NetUDPEndpoint
netstat -s
```

These commands expose adapter status, TCP connections, UDP endpoints, and protocol statistics. Use Performance Monitor to track CPU, NIC throughput, packet rates, interrupts, and queue-related counters depending on the driver.

### 11.3. Packet capture

Linux:

```bash
sudo tcpdump -ni eth0 -s 0 -w iperf3-run.pcap 'host 192.0.2.10'
```

Wireshark helps examine TCP handshakes, retransmissions, duplicate ACKs, windows, UDP datagram sizes, and timing. However, offloads such as TSO/GSO/GRO can cause host-captured packets to differ from frames on the wire. The capture process can also drop packets at high PPS; verify capture statistics before using a pcap as proof of network loss.

### 11.4. Do not blame the network for every low result

If throughput is low, inspect CPU, memory, NIC drivers, offloads, socket buffers, process affinity, and `iperf3` versions. If an endpoint is a VM or container, inspect the vNIC, host contention, virtual switch, and CPU limits. An underpowered endpoint can yield low results even when physical network bandwidth is idle.

## 12. Interpreting common results

### 12.1. Low single-stream TCP, high four-stream TCP

This may suggest per-flow limits, TCP window constraints, RTT, loss, or CPU scheduling. Inspect BDP, `cwnd`, receive window, congestion control, and retransmissions. Do not conclude four streams is the optimal configuration for an application if the real application only opens a single connection.

### 12.2. UDP sender hits target, receiver reports lower

Inspect receiver loss/jitter reports, NIC RX counters, `UdpRcvbufErrors`, socket queues, and CPU. If a sender capture shows packets leaving but a receiver capture shows nothing arriving, isolate the network path. If the receiver capture sees packets but the application/counter misses them, investigate drops inside the host or capture point.

### 12.3. UDP loss increases as `-b` increases

This indicates the sending rate exceeds the capacity of some segment along the path or the receiver. Identify where loss begins, dial back to a stable rate, and inspect queuing, shaping, NIC/CPU, firewalls, and packet size. Never run at maximum send rate without congestion adaptation in production traffic.

### 12.4. High UDP jitter but low loss

Packets may all arrive, but arrival spacing varies due to queuing, Wi-Fi contention, scheduling, or route variation. Inspect per-interval reports, jitter buffers/deadlines, and percentiles rather than average jitter alone.

### 12.5. TCP results fluctuate across runs

Inspect background traffic, CPU frequency scaling, thermal throttling, route changes, congestion control, NIC offloads, antivirus/firewalls, and stream counts. Repeat multiple runs under consistent conditions and record timestamps.

## 13. Common iperf3 errors

| Symptom | Possible causes | How to check |
|---|---|---|
| `connection refused` | Server not running, wrong port, or listener bound to wrong interface | Check `iperf3 -s`, `ss -lnt`, or `Get-NetTCPConnection`. |
| Timeout | Firewall, routing, NAT, or unreachable server | Check TCP control path, routing, and firewalls on both ends. |
| UDP test returns no receiver result | UDP data path blocked or server unable to process | Check UDP firewall policy and server output. |
| Low TCP throughput | RTT/loss/window/CPU/NIC or endpoint limits | Check `-P`, `-w`, retransmissions, `cwnd`, CPU, and NIC counters. |
| High UDP loss | Target bitrate too high, queue overflow, or weak receiver | Lower `-b`, check packet size, PPS, and socket/NIC drops. |
| Jitter grows with bitrate | Queuing or receiver scheduling | Monitor per-interval jitter, CPU, queues, and latency. |
| Asymmetric directional results | Asymmetric routing, QoS, shaping, or endpoint asymmetry | Run normal and `-R` separately; inspect both sides. |
| JSON missing expected fields | Version differences or mode-dependent output | Check `--version`, `--help`, and the actual JSON schema. |
| More streams do not raise throughput | Link/CPU saturated or shared bottleneck | Monitor CPU, NIC, `qdisc`, RTT, and queues. |

## 14. Repeatable experiment workflow

A basic workflow:

1. Confirm authorization to use both endpoints and the test window.
2. Record `iperf3` versions, OS, NIC, driver, link speed, and route.
3. Start the server on the expected interface/port.
4. Verify the TCP control connection and firewall rules for data traffic.
5. Run a single-stream TCP baseline for 30 seconds at 1-second intervals.
6. Run TCP reverse; then test parallel streams if required by your test goals.
7. Run UDP at a low bitrate with a datagram size suitable for the PMTU.
8. Step up UDP bitrate gradually and watch receiver loss/jitter.
9. Repeat reverse direction and different packet sizes if needed.
10. Collect JSON, server output, CPU/socket/NIC counters, and relevant packet captures.
11. Repeat each configuration at least several times under consistent background conditions.
12. Compare throughput, loss, jitter, retransmissions, latency, and CPU; explicitly state measurement limitations.

## 15. Self-check

**Scenario 1:** What does `iperf3 -c 192.0.2.10 -t 30 -i 1` measure?

**Hint:** It runs default TCP from client to server for 30 seconds and prints statistics every second.

**Scenario 2:** Adding `-P 4` doubles total throughput. Can you conclude a single TCP connection will double in speed?

**Hint:** No. That test runs four separate congestion windows/flows; a single-stream application may still remain capped.

**Scenario 3:** A UDP test uses `-b 50M` and the receiver reports 8% loss. What adjustment should you try first?

**Hint:** Step down the target bitrate while keeping other parameters fixed and observe where loss starts dropping. Also inspect NIC/socket queues and CPU.

**Scenario 4:** Why might `-l 9000` cause problems on an Ethernet path with MTU 1500?

**Hint:** Large datagrams may require IP fragmentation or be dropped if the path does not allow it; verify PMTU and capture traffic. Do not assume every tunnel has a 1500 MTU.

**Scenario 5:** What does `-O 3` mean and when should you avoid using it?

**Hint:** It omits the first three seconds from statistics; avoid it if you want to measure startup/connection setup or experience from the start.

**Scenario 6:** TCP throughput is low at `-P 1` but high at `-P 8`. What causes should you investigate?

**Hint:** BDP, RTT, `cwnd`, receive window, per-flow hashing, loss, CPU scheduling, and congestion control. Compare individual streams against aggregate throughput.

**Scenario 7:** A UDP receiver reports 5 ms jitter. Can you conclude every real-time application will have good quality?

**Hint:** No. You need to know how jitter is calculated, packetization interval, latency, loss bursts, late packets, codecs, and application deadlines.

## Conclusion

`iperf3` generates controlled load to measure TCP throughput and UDP bitrate/loss/jitter. For TCP, start with a single stream before trying reverse or parallel streams; inspect retransmissions, RTT, windows, and endpoint limits. For UDP, set an explicit bitrate, step up gradually, and read the receiver report because UDP does not adapt to congestion on its own. Choose duration, interval, packet size, socket buffers, and stream count based on the question you need to answer. Save JSON along with metadata, test both directions, and correlate CPU, NIC, and socket counters with packet captures. A sound measurement changes one variable at a time, is repeatable, and clearly states both its test conditions and its limits.
