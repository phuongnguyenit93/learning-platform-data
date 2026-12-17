# Measuring TCP Under Varying RTT, Packet Loss, and Bandwidth

## Lesson Objectives

After this lesson, you can:

- Design a TCP measurement with a baseline, workload, and controlled network conditions.
- Explain the effects of RTT, packet loss, and bandwidth limits on TCP throughput.
- Calculate the bandwidth-delay product (BDP) and relate it to TCP windows.
- Use `iperf3`, `tc netem`, `tc htb`, `ss`, `nstat`, and `tcpdump` to generate load and gather evidence.
- Distinguish limits caused by congestion window, receive window, socket buffers, CPU, and shaping.
- Run single-variable, repeatable tests and record reproducible results.
- Interpret the difference between a single TCP flow and multiple parallel flows.
- Avoid drawing network conclusions from a single benchmark run or a single throughput number.

## 1. What Questions Should the Measurement Answer?

TCP throughput depends on many factors simultaneously: link bandwidth, round-trip time (RTT), packet loss, congestion control, receive window, socket buffers, CPU, sending/receiving applications, and intermediate devices. A benchmark is only meaningful when you know exactly which condition changed and which metric is being measured.

Examples of verifiable questions:

- When RTT increases from 10 ms to 100 ms, how much throughput does a single TCP flow achieve?
- When 0.1% random loss is added, how do retransmissions and throughput change?
- When the link is capped at 20 Mbit/s, does TCP approach that limit?
- Do multiple parallel flows improve aggregate throughput or merely mask a single-flow bottleneck?
- When throughput is low, is the bottleneck in congestion, receive window, CPU, or shaping?

Do not combine all these questions into a single run. Measure a baseline first, then vary RTT, loss, or bandwidth one factor at a time.

~~~mermaid
flowchart TD
    A[Baseline without impairments] --> B[Measure RTT and throughput]
    B --> C[Vary RTT, keep other factors constant]
    C --> D[Restore baseline]
    D --> E[Vary packet loss]
    E --> F[Restore baseline]
    F --> G[Limit bandwidth]
    G --> H[Test single flow and multiple flows]
    H --> I[Correlate TCP state, captures, and host metrics]
    I --> J[Conclude within measured conditions]
~~~

## 2. Setting Up Topology and Tools

A minimal test setup has two endpoints:

| Component | Role |
|---|---|
| Client/sender | Runs `iperf3 -c`, generates TCP traffic. |
| Server/receiver | Runs `iperf3 -s`, receives traffic. |
| Link or network path | Where delay, loss, and bandwidth caps are applied. |
| Sender-side capture | Observes segments leaving the sender, ACKs, and retransmissions. |
| Receiver-side capture | Confirms whether segments arrive at the receiver. |

You can use two Linux network namespaces, two VMs, or two physical machines. Namespaces/VMs are convenient for repeatable tests; physical machines are necessary when measuring NICs, drivers, hardware offload, or real physical links.

Documentation example addresses:

- Client: `192.0.2.10/24`
- Server: `192.0.2.20/24`
- TCP test port: `5201`

The `192.0.2.0/24` range is reserved for documentation. Replace it with addresses from your own lab. Verify routes, interfaces, and administrative privileges before modifying qdiscs. Do not apply `tc` to production interfaces or interfaces carrying non-lab traffic.

Pre-benchmark checks:

~~~bash
ip addr
ip route get 192.0.2.20
ping -c 4 192.0.2.20
iperf3 --version
tc -V
~~~

Ping only checks ICMP if permitted; it does not prove TCP port 5201 works. Afterward, verify the listener with `ss -ltnp` or perform a test TCP connection.

## 3. Starting iperf3 and Establishing a Baseline

On the server, start the listener:

~~~bash
iperf3 -s -B 192.0.2.20 -p 5201
~~~

On the client, run a single TCP flow for 30 seconds, omitting the first 3 seconds to reduce startup effects:

~~~bash
iperf3 -c 192.0.2.20 -p 5201 -t 30 -O 3 -i 1
~~~

Key options:

- `-c`: run as client and connect to server.
- `-s`: run as server.
- `-t 30`: send duration of 30 seconds.
- `-O 3`: omit the first 3 seconds from throughput statistics.
- `-i 1`: print statistics at 1-second intervals.
- `-p 5201`: specify the test port.

Record throughput at both sender and receiver if provided in the output. For TCP, receiver metrics are often helpful to see how much data actually arrived at the receiving end; discrepancies between the two sides can arise from interval accounting, retransmissions, and end timing.

Repeat the baseline several times under identical conditions. Record the median and spread rather than picking only the highest run. If results fluctuate widely even before adding impairments, investigate CPU, background traffic, VM scheduling, link negotiation, and host load before comparing scenarios.

You can save JSON output for later analysis:

~~~bash
iperf3 -c 192.0.2.20 -p 5201 -t 30 -O 3 -J > baseline.json
~~~

Keep the command, `iperf3` version, timestamp, endpoints, and output file together. Do not run multiple simultaneous benchmarks over the same link if the goal is measuring an isolated flow.

## 4. Understanding RTT, Bandwidth-Delay Product, and TCP Windows

RTT is the time for a packet to travel from sender to receiver and for its corresponding ACK to return to the sender. For a given bandwidth, a higher RTT means more data must be kept "in flight" to fill the pipe.

The **Bandwidth-delay product (BDP)** estimates how many bits or bytes can sit on the path during one RTT:

\[
\text{BDP (bits)} = \text{Bandwidth (bits/s)} \times \text{RTT (s)}
\]

Convert to bytes by dividing by 8.

Example of a 100 Mbit/s link with 80 ms RTT:

\[
100{,}000{,}000 \times 0.08 = 8{,}000{,}000\text{ bits}
\]

\[
8{,}000{,}000 / 8 = 1{,}000{,}000\text{ bytes}
\]

About 1 MB of data needs to be kept in flight to have a chance of saturating a 100 Mbit/s link at 80 ms RTT. If the congestion window or receive window is much smaller than the BDP, a single TCP flow may not fill the link.

A TCP sender is constrained by both its congestion window (`cwnd`) and the receiver's advertised window (`rwnd`). Generally speaking, unacknowledged data in flight is bounded by the smaller of these two windows. Socket buffers and OS limits can also affect whether the required window is reached.

### BDP Reference Table

| Bandwidth | RTT | Approximate BDP |
|---:|---:|---:|
| 10 Mbit/s | 20 ms | 25 KB |
| 100 Mbit/s | 20 ms | 250 KB |
| 100 Mbit/s | 100 ms | 1.25 MB |
| 1 Gbit/s | 20 ms | 2.5 MB |
| 1 Gbit/s | 100 ms | 12.5 MB |

This is an ideal calculation based solely on bandwidth and RTT. It does not account for Ethernet/IP/TCP overhead, the ACK path, loss, pacing, CPU limits, or competing flows sharing the link. Use BDP to form a hypothesis about windows; verify it with TCP metrics and real measurements.

## 5. Adding High RTT with tc netem

`tc netem` emulates delay, jitter, loss, and other characteristics on interface egress. Adding 50 ms delay on the client side and 50 ms on the server side typically increases observed RTT by around 100 ms, plus processing and other components. Adding 50 ms in only one direction increases RTT by roughly 50 ms.

Example applying 50 ms delay in each direction:

~~~bash
# On client: delay packets going from client to server.
sudo tc qdisc replace dev eth0 root netem delay 50ms

# On server: delay packets going from server to client.
sudo tc qdisc replace dev eth0 root netem delay 50ms
~~~

Replace `eth0` with the correct interface on each endpoint. With network namespaces, run commands in the respective namespace using that namespace's veth interface name.

Verify configuration:

~~~bash
tc qdisc show dev eth0
~~~

Measure RTT before and after using ping or `iperf3`/TCP metrics. Ping is only an ICMP reference; TCP RTT can differ due to queueing, ACK policy, and traffic paths.

Test delay steps incrementally, such as 0 ms, 10 ms, 25 ms, and 50 ms per direction. Change only delay each time, keeping loss, bandwidth cap, payload, flow count, and duration constant.

### Adding Jitter

Example adding an average delay of 40 ms with 5 ms variation:

~~~bash
sudo tc qdisc replace dev eth0 root netem delay 40ms 5ms
~~~

Jitter causes packet arrival times to vary. This can cause RTT samples to fluctuate and introduce variable latency for applications. `netem` generates delay distributions as configured; it does not reproduce all characteristics of cellular, Wi-Fi, or real WAN networks.

## 6. Generating Controlled Packet Loss

TCP is designed to detect loss and retransmit needed data. When loss increases, TCP may shrink its congestion window, wait for a retransmission timeout, or recover via duplicate ACKs/SACK depending on the situation. Thus throughput can drop substantially even when nominal bandwidth is unchanged.

Example generating 0.1% random loss on the client → server direction:

~~~bash
sudo tc qdisc replace dev eth0 root netem loss 0.1%
~~~

To emulate bidirectional loss, apply the corresponding qdisc on egress of both client and server. Loss on the ACK path can also affect TCP progress even if forward data segments are not lost.

Step through small levels, such as 0%, 0.05%, 0.1%, 0.5%, and 1%. These are illustrative experimental levels; you do not need to run every level if the baseline or a lower level already makes the mechanism clear.

Do not look at throughput alone. Also record:

- TCP retransmission count.
- RTT and RTT variation.
- Congestion window if reported by the tool.
- Duplicate ACKs and SACK if negotiated.
- Packet drops at the qdisc, interface, and capture engine.
- Sender/receiver CPU.

Loss generated by `netem` occurs at the egress of the interface where the qdisc is attached. It does not accurately model packet loss locations along a multi-hop network path. Captures before and after the qdisc may see different packets depending on the capture hook and kernel path.

## 7. Limiting Bandwidth with HTB

To test TCP under a defined bandwidth limit, you can use HTB (Hierarchical Token Bucket) as the root qdisc and attach a class for traffic. The example below caps egress on an interface at 20 Mbit/s:

~~~bash
sudo tc qdisc replace dev eth0 root handle 1: htb default 10
sudo tc class replace dev eth0 parent 1: classid 1:10 htb rate 20mbit ceil 20mbit
~~~

Verify:

~~~bash
tc -s qdisc show dev eth0
tc -s class show dev eth0
~~~

HTB shapes traffic leaving that interface. To cap both directions, configure egress separately on both endpoints or use a router namespace with qdiscs on each interface. Do not assume an egress qdisc automatically limits traffic arriving into the same interface.

### Combining Delay/Loss with a Bandwidth Limit

You can attach `netem` as a child qdisc under an HTB class:

~~~bash
sudo tc qdisc replace dev eth0 root handle 1: htb default 10
sudo tc class replace dev eth0 parent 1: classid 1:10 htb rate 20mbit ceil 20mbit
sudo tc qdisc replace dev eth0 parent 1:10 handle 10: netem delay 40ms loss 0.1%
~~~

Queueing and shaping order can affect how delay and loss are applied. For learning purposes, verify with `tc -s` and packet captures that traffic actually traverses the configured class. If a more complex model is needed, build the qdisc hierarchy according to the `tc` documentation for your kernel.

When using HTB, `rate` is the guaranteed rate allocated to the class and `ceil` is the maximum rate the class can borrow in the hierarchy. The example above sets them equal to represent a simple cap. On a shared host, background traffic may also be affected unless classified separately; run only in an isolated lab.

## 8. Cleaning Up Impairments and Restoring the Baseline

After each scenario, delete the root qdisc on the appropriate interface:

~~~bash
sudo tc qdisc del dev eth0 root
~~~

If the command reports no qdisc or an incorrect interface, check with `tc qdisc show dev eth0`. Never delete qdiscs on interfaces that do not belong to the lab. Before running the next scenario, confirm old impairments are removed and run a short baseline check.

With two endpoints, clean up qdiscs on both sides if both directions were configured. Record the cleanup commands in your results so others can restore the initial state.

## 9. Measuring Single Flow vs. Multiple Parallel Flows

A single TCP flow is affected by RTT, loss, congestion window, receive window, and socket limits. Multiple parallel flows can achieve higher aggregate throughput because each flow maintains separate congestion state, though that does not necessarily mean a single application will be faster.

Run one flow:

~~~bash
iperf3 -c 192.0.2.20 -p 5201 -t 30 -O 3 -P 1
~~~

Run four parallel flows:

~~~bash
iperf3 -c 192.0.2.20 -p 5201 -t 30 -O 3 -P 4
~~~

Test the reverse direction:

~~~bash
iperf3 -c 192.0.2.20 -p 5201 -t 30 -O 3 -R
~~~

`-R` reverses the send direction so the server sends data to the client. The reverse path may encounter different qdiscs, routes, NICs, or limits. Record clearly which endpoint is the sender for each test.

Compare:

- Aggregate throughput of one flow vs. multiple flows.
- Per-flow throughput if reported in output.
- CPU and retransmissions.
- Fairness among flows and impact on other traffic.
- RTT and queueing delay when the link is saturated.

Do not use `-P 4` as the sole representative result. If four flows approach the link limit while one flow stays low, investigate BDP, windows, congestion control, and the actual workload.

## 10. Observing TCP State and Retransmissions

During the benchmark, open another terminal on the sender:

~~~bash
ss -ti dst 192.0.2.20
~~~

Information may include RTT, retransmissions, congestion window (`cwnd`), pacing rate, delivery rate, and related fields. Displayed fields depend on the kernel, iproute2, and socket state. Capture snapshots multiple times during the run to see values evolve over time.

Read system TCP counters before and after the test:

~~~bash
nstat -az TcpRetransSegs TcpOutSegs TcpInSegs
~~~

These counters usually accumulate since boot or per network namespace; the delta before and after the test is more meaningful than absolute values. On a shared machine, other traffic also increments these counters. When stricter attribution is needed, use socket metrics, dedicated namespaces, or per-flow captures.

Check interface counters:

~~~bash
ip -s link show dev eth0
~~~

If the NIC supports it, `ethtool -S eth0` can display hardware counters such as RX/TX drops, errors, or queue statistics. Counter names depend on the driver and NIC; not every field exists on every device.

## 11. Packet Capture to Verify Test Conditions

Capture the entire flow during the benchmark:

~~~bash
sudo tcpdump -ni eth0 -nn -s 0 \
  'host 192.0.2.20 and tcp port 5201' \
  -w tcp-benchmark.pcap
~~~

In Wireshark, useful display filters:

| Filter | Purpose |
|---|---|
| `tcp.stream == 0` | Isolate a single TCP stream. |
| `tcp.len > 0` | Display segments with payload. |
| `tcp.analysis.retransmission` | Find retransmissions identified by Wireshark. |
| `tcp.analysis.duplicate_ack` | Find duplicate ACKs. |
| `tcp.analysis.zero_window` | Find where the receiver advertised a receive window of 0. |
| `tcp.analysis.window_full` | Find signs that the sender filled the advertised window. |
| `tcp.flags.syn == 1` | Inspect the handshake and TCP options. |

Captures can be affected by TSO/GSO/GRO/LRO, checksum offload, capture hook location, and packet drops. A large packet in a sender capture is not necessarily an actual Ethernet frame; the NIC may segment it after the capture point. When comparing against a receiver capture, examine sequence ranges and payload bytes rather than only packet counts.

If tcpdump reports packets dropped by the kernel, the absence of a packet in the pcap cannot be used as definitive proof that the packet was lost on the network. Increase the capture buffer or narrow the capture scope/time window in a controlled way, then repeat the measurement.

## 12. Measuring RTT and Throughput Properly

### RTT

RTT can be measured using ping or the TCP stack. Ping is an ICMP round-trip reference, whereas the TCP RTT estimator reflects the flow's ACK timing and can be influenced by delayed ACK, retransmissions, and scheduling. Always state which tool produced the RTT.

Do not halve bidirectional RTT and claim it as one-way delay. Paths can be asymmetric and endpoints incur processing time. Measuring one-way delay between two hosts requires synchronized clocks and knowledge of offset and error bounds.

### Throughput

Throughput is the amount of useful data transferred over an interval. If measuring received bytes:

\[
\text{Throughput (bit/s)} = \frac{\text{Received bytes} \times 8}{\text{Elapsed seconds}}
\]

Distinguish:

- **Link rate:** nominal speed of the interface/link.
- **TCP goodput:** rate of useful TCP payload received, not counting retransmitted bytes as new application data.
- **Application throughput:** rate at which the application actually consumes or processes data.

Tools may compute intervals and total durations differently. Specify whether sender or receiver figures are used and whether warm-up periods were omitted.

## 13. RTT, Loss, and Bandwidth Test Matrix

Vary one factor at a time. A compact matrix might include:

| Group | Example Test Levels | What to Observe |
|---|---|---|
| RTT | 0, 10, 25, 50 ms per direction | Throughput, RTT samples, BDP/window. |
| Loss | 0, 0.05%, 0.1%, 0.5% | Retransmissions, cwnd, throughput, timeouts. |
| Bandwidth cap | 10, 20, 50, 100 Mbit/s | Received throughput, queueing delay, fairness. |
| Flow count | 1, 2, 4, 8 | Aggregate throughput and per-flow throughput. |
| Direction | Client → server, server → client | Route, shaping, and NIC asymmetry. |

You do not need to run the full Cartesian product of every value. Start with a baseline, vary one factor to see the trend, and then select a few meaningful combinations to test interactions. Changing RTT, loss, and bandwidth together makes it very difficult to attribute throughput changes to a single cause.

### Sample Results Table

| Run | Configured RTT | Configured Loss | Bandwidth Cap | Flows | Receiver Throughput | Retransmits | Notes |
|---|---:|---:|---:|---:|---:|---:|---|
| A | 0 ms | 0% | Unlimited | 1 | Record measurement | Record measurement | Baseline |
| B | 25 ms per direction | 0% | Unlimited | 1 | Record measurement | Record measurement | RTT increased only |
| C | 0 ms | 0.1% | Unlimited | 1 | Record measurement | Record measurement | Loss added only |
| D | 0 ms | 0% | 20 Mbit/s | 1 | Record measurement | Record measurement | Rate capped only |
| E | 25 ms per direction | 0.1% | 20 Mbit/s | 1 | Record measurement | Record measurement | Combination after individual baselines |

These rows are a template to fill in, not real benchmark results. Repeat each run, recording median and variance. Do not fill in fabricated numbers as if they were measured.

## 14. Interpreting the Effects of RTT

When RTT increases while bandwidth stays constant:

- BDP increases, so larger windows are needed to keep enough bytes in flight.
- A flow may take longer to ramp up its congestion window after starting.
- Packet loss can have a longer-lasting impact because ACK feedback and recovery take longer.
- Short request-response interactions may become latency-bound even if bulk throughput is fine.

If throughput drops with RTT, inspect `cwnd`, `rwnd`, socket buffers, and flow count. Do not assume TCP throughput always scales inversely with RTT; outcomes depend on congestion control, window scaling, loss, pacing, and workload.

## 15. Interpreting the Effects of Packet Loss

Packet loss can trigger TCP retransmissions and congestion window adjustments. The impact depends on the congestion control algorithm, loss pattern, RTT, SACK, burstiness, and where loss occurs.

- Light random loss may reduce throughput without causing major timeouts.
- Burst loss can drop multiple consecutive segments and make recovery harder.
- Loss of ACKs can also force the sender to wait for later ACKs or retransmit on a timer.
- Loss at the receiver socket queue differs from loss along the path; interface captures and socket counters help distinguish them.

If throughput drops without retransmissions increasing, check other bottlenecks such as CPU, receive window, shaping, or application read rate. If retransmissions spike, compare captures at both ends to identify which packets actually failed to reach the receiver.

## 16. Interpreting the Effects of a Bandwidth Cap

When HTB caps a link at 20 Mbit/s, received TCP throughput generally will not significantly exceed that cap during a steady test, and may be lower due to overhead, the ACK path, shaping bursts, CPU, and competing flows.

If throughput is much lower than the cap:

- Check RTT/BDP and TCP windows.
- Check loss and retransmissions.
- Check qdisc counters, class rates, and backlog.
- Check CPU, NIC, and the receiving application.
- Check other traffic sharing the class/link.

If throughput exceeds the cap figure in a short interval output, check the interval timing, goodput calculation, whether the qdisc is attached to the right interface/direction, and whether test traffic actually traverses the shaped interface. Do not conclude a qdisc is broken from a single short interval.

## 17. Low Single-Flow vs. High Multi-Flow Throughput

Multiple parallel flows can utilize aggregate bandwidth better than a single flow. Possible causes include:

- A single flow has not ramped up `cwnd` sufficiently or is bounded by RTT/windows.
- Socket buffers or the application pipeline of one flow are not large enough.
- One flow encounters loss or hashes onto a different path in a multipath network.
- Multiple flows maintain independent congestion control states and create a larger combined window.

This does not mean connection counts should be increased indefinitely. Too many flows can cause unfairness, increase CPU and memory usage, and degrade other applications. Multi-flow benchmarks are a diagnostic tool; choose production concurrency according to workload requirements and network policy.

## 18. Sources of Bias and Benchmarking Errors

- **CPU bottleneck:** a saturated core can limit packet processing or encryption even with spare link capacity.
- **Virtualization:** scheduling and virtual switches can yield different RTT/throughput than physical hardware.
- **Background traffic:** non-test traffic increases queueing and skews counters.
- **Offload:** TSO/GSO/GRO/LRO make captured packet counts and sizes differ from packets on the wire.
- **Capture drops:** the capture tool cannot keep up; missing packets in a pcap do not equate to network loss.
- **Warm-up:** TCP slow start and process startup make the initial seconds differ from steady state.
- **Single run:** environmental noise can produce outlier results.
- **Wrong shaping direction:** an egress qdisc only affects traffic leaving the configured interface.
- **Leftover qdiscs:** impairments from a previous test corrupt the baseline.
- **Comparing different workloads:** mismatched payload, duration, flow count, or direction.

## 19. Reproducible Benchmarking Procedure

1. Record topology, endpoints, interfaces, OS/kernel, and `iperf3` version.
2. Verify routes, listener, link state, MTU, and clocks.
3. Run the unimpaired baseline multiple times.
4. Save throughput, RTT, retransmissions, CPU, socket metrics, and captures.
5. Add exactly one impairment: RTT, loss, or bandwidth cap.
6. Run the same workload and duration; do not change payload or flow count simultaneously.
7. Repeat to determine stability and compute median/range.
8. Clean up qdiscs, confirm no impairments remain, and re-run a baseline check.
9. Test the reverse direction and other flow counts if the question calls for it.
10. Write conclusions along with data, configuration, and measurement limitations.

### Metadata to Save

~~~text
Test ID:
Timestamp UTC:
Client / Server:
Interface / route:
OS / kernel / iperf3 version:
TCP congestion control:
RTT / jitter / loss:
Bandwidth cap:
Flow count / direction:
Test duration / warm-up:
Receiver throughput:
Retransmissions / RTT / cwnd / rwnd:
CPU / interface drops / qdisc counters:
Capture file / capture drop count:
Qdisc cleanup confirmed:
Notes / limitations:
~~~

## 20. Common Misconceptions

- **"A 100 ms RTT means bandwidth drops."** RTT increases BDP and can constrain a single flow, but it does not change the nominal link speed itself.
- **"One TCP flow always reaches link rate."** Windows, congestion control, RTT, loss, CPU, and the application can limit throughput.
- **"0.1% packet loss always cuts throughput by the same percentage."** TCP reacts to loss based on the congestion algorithm, RTT, pattern, and recovery; there is no simple linear relationship.
- **"iperf3 UDP loss equals packets lost on a router."** Datagrams can be dropped at the sender, NIC, network, receive queue, or process; cross-check counters and captures.
- **"Adding 50 ms one-way delay adds 100 ms to RTT."** It typically adds around 50 ms to RTT; to add around 100 ms, apply 50 ms in both directions.
- **"HTB on one interface caps both directions."** An egress qdisc only shapes traffic leaving that interface.
- **"Four flows being faster than one means single TCP is broken."** Multiple flows maintain separate congestion states; this comparison suggests a per-flow limit but requires further metrics.
- **"A capture showing retransmissions proves packets were lost on the network."** Captures can drop packets; inspect both endpoints and drop counters.
- **"Sender throughput is receiver goodput."** Accounting methods and measurement windows differ; specify which metric is used.
- **"A single benchmark run is enough to conclude."** Repeat runs, hold conditions constant, and report dispersion.

## Key Takeaways

Measuring TCP under RTT, loss, and bandwidth requires a baseline and tests that change one factor at a time. RTT increases BDP; if `cwnd`, `rwnd`, or socket buffers are smaller than the required bytes in flight, a single flow may fail to fill the link. Packet loss can trigger TCP retransmissions and shrink the congestion window; the impact depends on RTT, algorithm, and loss pattern. Use `iperf3` to generate workloads, `tc netem` to emulate delay/loss, HTB to cap egress bandwidth, `ss`/`nstat` to observe TCP state, and `tcpdump` to preserve evidence. Compare single-flow vs. multi-flow, both directions, and receiver goodput. Repeat benchmarks, check CPU/capture drops/offload, clean up qdiscs after every test, and record full conditions so results remain reproducible.
