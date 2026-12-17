# Slow Transfer Caused by Packet Loss, High RTT, or Small Window

When file downloads or TCP data transfers run much slower than the nominal link speed, check three common factors: **packet loss**, **high RTT**, and **a small effective TCP window**. They can occur simultaneously and amplify one another. A 1 Gb/s link does not guarantee that a single TCP flow achieves 1 Gb/s: the sender can only keep a limited amount of data awaiting ACK, and that amount is constrained by congestion control, flow control, the application, and endpoint resources.

The two key windows are the **congestion window (`cwnd`)**, adjusted by the TCP sender to avoid overloading the network, and the **receive window (`rwnd`)**, advertised by the receiver to cap unread data. Outstanding data generally cannot exceed the smaller of `cwnd` and `rwnd`. If RTT is high while the window is small, the sender must wait for ACKs frequently and cannot fill the pipe. If packet loss occurs, TCP may retransmit and shrink `cwnd`, further reducing throughput.

Good diagnosis requires measuring RTT, loss/retransmissions, windows, application read/write rates, and throughput at the receiver over the same time interval. Do not conclude solely from link speed, a single ping, or a retransmission label in one capture.

## 1. Three Common Causes and Symptoms

| Cause | Slowdown mechanism | Observable symptoms |
|---|---|---|
| Packet loss | TCP must retransmit data; congestion control typically shrinks `cwnd` on congestion | Retransmissions, duplicate ACKs/SACK, RTO, lower delivery rate |
| High RTT | ACKs return slowly; a larger window is needed to keep enough data in flight | Large RTT, low single-flow throughput when `cwnd`/`rwnd` is small relative to BDP |
| Small window | Unacknowledged bytes are capped; sender cannot keep enough data in flight | Low `cwnd` or `rwnd`, small/zero receive window, throughput roughly `window / RTT` |

Other causes can produce similar symptoms: slow application reads/writes, saturated CPU, slow disk, CPU-heavy TLS/compression, broken MTU/PMTUD, bufferbloat, or middlebox shaping. Treat loss, RTT, and windows as hypotheses to verify.

## 2. Understanding `cwnd` and `rwnd`

TCP has two distinct control mechanisms:

- **Congestion control (`cwnd`):** limits how much unacknowledged data the sender may inject into the network. The sender adjusts this window based on congestion signals and the congestion control algorithm.
- **Flow control (`rwnd`):** the receiver advertises how much receive buffer space remains available, preventing the sender from outpacing the receiver's ability to accept and read data.

Conceptually, outstanding data in flight is bounded by:

```text
in-flight data <= min(cwnd, rwnd)
```

Beyond these two windows, the sender is also constrained by data supplied by the application, socket buffers, pacing, link limits, and CPU speed. A simple model for estimating window-limited maximum throughput:

```text
throughput_window (bytes/s) ≈ min(cwnd, rwnd) / RTT

throughput_window (bits/s) ≈ min(cwnd, rwnd) * 8 / RTT
```

This is an approximate ideal bound when the sender always has data to send and ACK clocking runs smoothly. Actual throughput is usually lower due to packet/header overhead, loss, processing, pacing, and other constraints.

### Why Must You Distinguish the Two Windows?

If `rwnd` is small, the receiver is limiting the sender because its receive buffer has little free space or the application reads slowly. If `cwnd` is small, the sender is limiting the rate at which it injects data into the network—often due to connection startup, congestion control, or loss.

Enlarging the receive buffer does not directly fix a congestion window shrunk by loss. Raising the congestion window by swapping algorithms also will not fix a receiver advertising a zero window. Determine which window is the bottleneck before tuning anything.

## 3. High RTT and Bandwidth-Delay Product (BDP)

**RTT (Round-Trip Time)** is the time it takes a signal to travel from sender to receiver and for its corresponding reply to return to the sender. TCP relies on ACKs to confirm data and pace rate adjustments; the higher the RTT, the longer control feedback takes.

**Bandwidth-Delay Product (BDP)** estimates how much data must be in flight to keep a bottleneck link fully utilized across one RTT:

```text
BDP (bytes) = bottleneck bandwidth (bits/s) * RTT (seconds) / 8
```

For example, a path with a 1 Gb/s bottleneck and 80 ms RTT:

```text
BDP = 1,000,000,000 * 0.080 / 8
    = 10,000,000 bytes
    = 10 MB (decimal)
    ≈ 9.54 MiB
```

To approach 1 Gb/s under ideal conditions, the sender must be able to keep around 10 MB of data outstanding. If the effective window is only 256 KiB:

```text
throughput ≈ 262,144 * 8 / 0.080
           ≈ 26.2 Mb/s
```

If the window is only 64 KiB:

```text
throughput ≈ 65,536 * 8 / 0.080
           ≈ 6.55 Mb/s
```

This example shows how a TCP flow can run slowly over a fast link when the window is small relative to BDP. High RTT alone does not inevitably cause low throughput if windows and congestion control scale appropriately; trouble arises when the sender cannot keep enough bytes in flight or when congestion/loss reactions cap the rate.

RTT also affects handshake completion time, loss recovery time, and latency of small request-response exchanges. For applications performing many sequential round trips, high RTT inflates completion time even if bulk-transfer throughput is strong.

## 4. Receive Window and TCP Window Scale

The TCP header has a 16-bit Window field for the receiver to advertise its receive window. Without Window Scale, that field tops out at 65,535 bytes. At high RTT, that cap can be far too small to fill a fast link.

The TCP Window Scale option allows both sides to negotiate a scale factor during SYN/SYN-ACK. Advertised window values after the handshake are interpreted using that negotiated scale factor. Window Scale must be supported by both sides and negotiated at connection establishment; it cannot be enabled retroactively mid-connection.

When diagnosing:

- Check whether SYN and SYN-ACK carry the Window Scale option.
- Inspect the scale factor advertised by each side.
- Track the advertised window throughout the connection, not just on the first packet.
- Verify whether the receiving application reads the socket fast enough for the window to stay open.
- Check socket receive buffers and OS TCP autotuning.

Do not conclude the window is small solely from the raw 16-bit number in Wireshark if the connection negotiated Window Scale. Tools can show both raw window and calculated/scaled window; read the right field.

### Zero Window and Window Updates

If the receiver runs out of room in its receive buffer, it can advertise a **zero window**. The sender pauses transmitting new data and waits for a window update; TCP may use a persist timer/probe to check when the receiver reopens its window.

Zero window normally directs investigation toward the receiver: the application is not reading the socket, processing is blocked, buffers are held, or a downstream is slow. It is a flow-control signal and does not by itself prove network congestion.

## 5. Small Congestion Window and Slow Start

When a TCP connection begins, the sender does not yet know the exact capacity of the path. Congestion control typically starts with a relatively small congestion window and grows it during slow start as ACKs arrive. Afterward, the algorithm shifts to a more conservative congestion-avoidance growth phase.

Consequently, a small file or overly brief test may finish before TCP reaches steady-state speed. When benchmarking:

- Run a warm-up before sampling.
- Measure long enough to separate startup from steady state.
- Report both completion time for small tasks and steady-state throughput for bulk transfers.
- Compare runs under identical conditions.

`cwnd` can shrink when TCP detects congestion/loss. How it shrinks and recovers depends on the congestion control algorithm and detected signals. Not all retransmissions have equal impact: RTO is usually far more severe because the sender stalls waiting for a timeout, whereas fast retransmit/recovery can recover earlier when sufficient ACK/SACK feedback is available.

## 6. How Packet Loss Slows TCP Down

When a segment is lost, the receiver may continue receiving subsequent segments and send duplicate ACKs or SACK information indicating the missing sequence gap. The sender can use fast retransmit to resend missing data without waiting for an RTO.

If enough feedback does not arrive to trigger fast retransmit, the sender may wait for the **Retransmission Timeout (RTO)** before resending. RTO is computed from RTT estimates and RTT variance, with backoff; a timeout can stall a flow much longer than a fast retransmit.

Congestion control typically shrinks `cwnd` when loss is treated as a congestion signal. This protects the network from sustained overload, yet lowers flow throughput until the window grows back.

### Sources of Loss

- Router/switch queues filling when traffic bursts exceed processing capacity.
- Wi-Fi interference, weak signal, or link-layer retransmission limits.
- NIC/driver, interface, or virtual switch packet drops.
- Uplink or ISP/transit congestion.
- Policing/shaping or firewall/middlebox packet discards.
- MTU mismatch or broken Path MTU Discovery causing large packets to fail.
- Endpoint CPU or receive queue unable to keep up with incoming packets.

Not every packet drop comes from congestion. However, TCP congestion control usually has to react conservatively because the sender cannot always tell the exact cause of loss.

### Duplicate ACKs Do Not Always Equal Packet Loss

Duplicate ACKs can occur when segments arrive out of order. The receiver is still waiting for an earlier sequence range, so it keeps ACKing the next missing byte even as later bytes arrive. Reordering can stem from multipath routing, load balancing, or path changes.

Wireshark may label packets as retransmission or fast retransmission based on the observed trace. Inspect neighboring packets, SACK blocks, capture drops, and a receiver-side trace before concluding network loss.

## 7. SACK and Recovering from Multiple Lost Segments

Selective Acknowledgment (SACK) allows the receiver to report non-contiguous blocks of received data beyond the cumulative ACK point. This lets the sender see which sequence ranges are missing and retransmit selectively rather than guessing from cumulative ACKs alone.

SACK is especially helpful when multiple segments in the same window are lost. Check for the SACK Permitted option in SYN and SACK blocks in ACKs when analyzing captures.

SACK does not fix a lossy path; it helps the sender identify what to resend more efficiently. Throughput can still drop because retransmissions consume capacity and congestion control adjusts `cwnd`.

## 8. Example Distinguishing Loss, RTT, and Small Window

Suppose a host downloads a file from a server over a nominal 1 Gb/s link. Three test runs yield:

| Case | RTT | Effective window | Loss signs | Estimated/observed throughput |
|---|---:|---:|---|---:|
| A | 80 ms | 256 KiB | No significant loss seen | Window-limited max ~26.2 Mb/s |
| B | 10 ms | 10 MB | No significant loss seen | Window is large enough for 1 Gb/s by BDP |
| C | 10 ms | Initially large, shrinks after loss | Retransmissions/RTO appear | Throughput fluctuates and drops after loss |

In Case A, the main constraint may be window/RTT. In Case B, BDP is not an obvious bottleneck; if throughput remains low, look for another bottleneck such as the application, CPU, disk, or link capacity. In Case C, loss and congestion response may shrink `cwnd` and cause throughput swings.

The numbers in the table illustrate the reasoning. Actual results depend on MSS, ACK behavior, congestion control, pacing, socket buffers, bottleneck capacity, and competing traffic.

## 9. Measurement Procedure Before Changing Configuration

Measure the same flow consistently:

1. Identify sender, receiver, protocol, port, route, and transfer direction.
2. Record link speed, MTU, baseline RTT, and suspected bottleneck location.
3. Measure single-flow TCP throughput long enough; exclude warm-up when computing steady state.
4. Measure the reverse direction to detect asymmetry.
5. Where appropriate, compare single flow vs. multiple flows; record stream count.
6. Measure at the receiver/application rather than relying only on the sender or interface counters.
7. Collect TCP state, retransmissions, RTT, `cwnd`/`rwnd`, and socket queues during the same window.
8. Check CPU, memory, disk, app read/write rates, and downstreams.
9. Repeat runs several times and compare medians alongside variance.

### iperf3: Single Flow vs. Multiple Flows

On the receiver:

```bash
iperf3 -s
```

On the sender, measure one stream for 30 seconds omitting the first 3 seconds:

```bash
iperf3 -c 192.0.2.20 -t 30 -O 3
```

Compare four parallel streams:

```bash
iperf3 -c 192.0.2.20 -t 30 -O 3 -P 4
```

Measure the reverse direction:

```bash
iperf3 -c 192.0.2.20 -t 30 -O 3 -R
```

If multiple streams achieve significantly higher aggregate throughput than one stream, each individual flow may be constrained by RTT/window/congestion or per-flow limits. That is a clue, not proof on its own. Multiple streams can mask issues and raise total load; do not treat `-P 4` as a default fix for an application.

`iperf3` measures test-stream throughput at the socket/application level as defined by the tool. It does not replace measuring goodput of a real workload with encryption, framing, processing, and storage.

## 10. Reading RTT and Network Paths

`ping` provides a reference RTT to an endpoint, while `traceroute`/`mtr` help observe hops and path changes. However:

- ICMP may be rate-limited or handled differently from TCP traffic.
- Ping RTT is not necessarily equal to TCP flow RTT if routes, policies, or queues differ.
- A hop not replying to traceroute does not prove that hop drops application traffic.
- RTT rising under load can signal queueing/bufferbloat.

Compare TCP RTT from socket statistics against `ping`/`mtr`. If TCP RTT rises alongside retransmissions and falling throughput, investigate congestion/queues. If ping is steady yet TCP is slow, inspect windows, sockets, applications, firewalls, and protocol policies.

## 11. Observing TCP State on Linux

`ss -ti` can display internal per-connection TCP information such as RTT, RTO, congestion window, retransmissions, and delivery rate depending on kernel version:

```bash
ss -ti dst 192.0.2.20
```

Fields to watch:

| Field | General meaning |
|---|---|
| `rtt` | Estimated RTT of the TCP connection |
| `rto` | Current retransmission timeout |
| `cwnd` | Congestion window maintained by the sender |
| `mss` | TCP Maximum Segment Size |
| `retrans` | Retransmitted segment counters/info |
| `delivery_rate` | Estimated data delivery rate by TCP |
| `pacing_rate` | Pacing rate applied by the TCP stack, if enabled |

Exact fields and display format vary by kernel. `delivery_rate` does not necessarily equal application goodput; correlate with bytes actually read/written by the receiver.

To inspect socket queues:

```bash
ss -tinm
```

`Recv-Q`/`Send-Q` and memory stats help spot sockets with queued data. Interpret by socket role and transfer direction: a large receive queue at the receiver can reflect slow application reads, whereas a large send queue can reflect a peer/network not keeping up.

## 12. Analyzing Packet Captures with Wireshark

Useful display filters:

| Filter | Purpose |
|---|---|
| `tcp.analysis.retransmission` | View retransmissions detected by Wireshark |
| `tcp.analysis.fast_retransmission` | View fast retransmissions detected by Wireshark |
| `tcp.analysis.duplicate_ack` | Find duplicate ACKs |
| `tcp.analysis.zero_window` | Find packets advertising zero window |
| `tcp.analysis.window_update` | Find window updates |
| `tcp.options.wscale.shift` | View TCP Window Scale option if dissected |
| `tcp.stream eq 0` | Follow a single TCP stream |

Within a stream, inspect:

- Whether SYN/SYN-ACK negotiated MSS, SACK Permitted, and Window Scale.
- Whether advertised receive window shrinks or hits zero.
- Whether there are sequence gaps, duplicate ACKs, SACK blocks, and retransmissions.
- Whether RTT/ACK timing increases over time.
- Whether the sender is limited by the receive window or the congestion window.
- Whether FIN/RST or long quiet gaps from RTO occur.

A sender-side capture may miss packets or fail to show what the receiver actually got. When suspecting loss, capture simultaneously at both ends or use socket counters to distinguish network loss from capture loss and ACK loss.

## 13. Small Receive Window: Investigating the Receiver

If advertised `rwnd` is frequently small or zero:

1. Check whether the receiving application reads the socket continuously or blocks during processing.
2. Check whether thread/worker pools are exhausted or internal queues are full.
3. Check socket receive buffers and OS TCP autotuning.
4. Check CPU, memory pressure, and garbage collection/runtime pauses.
5. Check whether the application reads in tiny chunks or holds data in buffers too long.
6. Inspect `Recv-Q`, socket memory, and window updates over time.

Do not enlarge receive buffers unboundedly. Large buffers increase memory usage and mask slow application reads; long queues can also inflate latency. Prioritize fixing read/processing speed and setting sensible memory caps.

## 14. Small or Frequently Shrinking Congestion Window: Investigating the Path

If `rwnd` is large while `cwnd` stays small or repeatedly drops:

- Check retransmissions, duplicate ACKs, SACK, and RTO.
- Compare loss over time against throughput and RTT.
- Check interface drops/errors on both endpoints and intermediate devices.
- Check queue congestion on uplinks, Wi-Fi, VPNs, or WAN links.
- Check MTU/PMTUD, ICMP filtering, and packet sizes.
- Identify the active congestion control algorithm; do not change algorithms before establishing a baseline.

Some environments use ECN to signal congestion without dropping packets; in that case, check ECN negotiation/counters and congestion control responses if active. Not every path enables or supports ECN.

## 15. High RTT: Determining Propagation Delay vs. Queueing

High RTT can stem from geographic distance, long routes, tunnels/VPNs, middlebox processing, or queueing. Distinguish:

- **Propagation/route latency:** relatively stable baseline RTT dictated by distance and path.
- **Queueing delay:** RTT rises when links or devices come under load; can fluctuate sharply.
- **Processing delay:** slow endpoint, firewall, proxy, or appliance processing.
- **Retransmission wait:** RTO or recovery stretches transfer duration beyond normal RTT.

If baseline RTT is high yet steady, sizing windows to match BDP can improve bulk throughput. If RTT climbs sharply under load, address queueing/congestion; simply enlarging socket buffers can worsen bufferbloat.

Placing servers closer to clients, using CDNs/edges, reducing sequential request-response round trips, or optimizing routes can lessen RTT impact. For chatty multi-round-trip applications, batching requests or pipelining often helps more than adding bandwidth.

## 16. MTU, MSS, and Path MTU Discovery

Lower-than-expected MTU, tunnel overhead, or blocked PMTUD can prevent large packets from getting through. Symptoms include a successful handshake followed by stalls on large payloads, retransmissions concentrated on large segments, or unexplained throughput drops.

- MSS is the maximum TCP payload in a segment, negotiated in SYN.
- MTU is the maximum packet size on a link; IP/TCP headers leave payload smaller than MTU.
- Path MTU Discovery helps the sender avoid transmitting packets exceeding the path's size limit; ICMP "fragmentation needed" (IPv4) or "Packet Too Big" (IPv6) plays a crucial role.
- Firewalls filtering required ICMP can create a PMTUD black hole.

Inspect MSS, interface/tunnel MTUs, ICMP feedback, and packet sizes in captures. Do not blindly lower MTU network-wide; identify the exact hop/tunnel and configure appropriately.

## 17. Using UDP for Comparison, Not as a Substitute for TCP Diagnosis

UDP has no built-in congestion window, receive window, ACK, or retransmission like TCP. A UDP test can measure offered load, receive rate, packet loss, and jitter, though it does not directly show TCP window behavior.

Example:

```bash
iperf3 -c 192.0.2.20 -u -b 50M -l 1200 -t 30
```

Step up the bitrate gradually and watch receiver-side loss/jitter. If UDP drops packets even at moderate bitrates, there may be a bottleneck or queue drop along the path. If UDP receives cleanly while single-flow TCP is slow, inspect TCP windows, congestion control, the ACK path, sockets, and the application. Treat these results only as clues, since UDP and TCP may hit different policies.

Do not use a UDP send rate as proof that a link can sustain TCP at the same speed. UDP does not self-regulate congestion like TCP; UDP applications must implement appropriate rate/congestion control on shared networks.

## 18. Misconceptions to Avoid

**"High RTT always means a slow link."** False. High RTT increases BDP and slows feedback; if windows are large enough, bulk throughput can still be high.

**"Enlarging the receive buffer fixes all low TCP throughput."** False. The bottleneck could be `cwnd`, loss, CPU, app read rate, congestion, or the path.

**"Duplicate ACKs prove packets were lost."** Not always. Reordering or capture artifacts can also trigger duplicate ACKs/retransmission labels.

**"Zero window is a sign of network congestion."** Not necessarily. Zero window indicates the receiver is advertising no more receive space; usually inspect the receiving application and receive buffer.

**"If one TCP flow is slow, just open more streams."** Multiple flows can mask per-flow limits and raise total load. Identify the root cause of a single flow first.

**"Increasing backlog boosts TCP throughput."** False. Backlog governs connections waiting for `accept()`, not the data window of an established connection.

**"High iperf3 means the real application must reach the same speed."** False. Real applications also have framing, encryption, disk, processing, concurrency, and downstream dependencies.

## 19. Procedure for Troubleshooting Slow TCP Transfers

When TCP transfers run slowly, follow this order:

1. Measure single-flow throughput in both directions and record RTT over the same period.
2. Compare with multiple flows to spot per-flow limits, while keeping single-flow as the baseline.
3. Collect `ss -ti`, socket queues, retransmissions, RTO, `cwnd`, `rwnd`, and delivery rate if provided by the OS.
4. Capture on sender and receiver to verify sequence gaps, ACK/SACK, retransmissions, zero window, and Window Scale.
5. If loss is high, check NIC/drivers, Wi-Fi, interface drops, queues, firewalls, MTU, and middleboxes.
6. If RTT is high, separate baseline RTT from queueing delay; inspect routes, tunnels, bufferbloat, and server placement.
7. If `rwnd` is small/zero, investigate the receiving application, socket buffers, workers, and processing capacity.
8. If `cwnd` is small/dropping, investigate congestion/loss and ACK path health.
9. If both windows are ample, check CPU, disk, TLS, application framing, sender read rate, and receiver write rate.
10. Change one factor at a time, rerun the same benchmark, and compare goodput, latency, loss, and resources.

## 20. Pre-Conclusion Checklist

- Did you measure throughput at the receiver instead of looking only at the sender?
- Did you record RTT and transfer direction?
- Did you distinguish `cwnd` from `rwnd`?
- Did you calculate BDP to know the required window?
- Did you verify the Window Scale option in the handshake?
- Did you distinguish retransmissions, reordering, and capture loss?
- Did you check for zero window/window updates?
- Did you inspect RTO, SACK, and congestion responses?
- Did you check app read/write rates, CPU, disk, and socket queues?
- Did you verify MTU/PMTUD and interface drops?
- Did you compare single-flow vs. multi-flow without treating them as the same measurement?
- Did you rerun the benchmark after every change?

Slow TCP transfers typically result from insufficient in-flight data, loss forcing retransmissions and shrinking the congestion window, or a receiver failing to keep a sufficient receive window open. High RTT increases the required in-flight data via BDP; small windows throttle throughput even on fast links. Measuring RTT, `cwnd`, `rwnd`, retransmissions, and endpoint processing speeds accurately pinpoints whether the limit lies in the network, the receiver, or the application.
