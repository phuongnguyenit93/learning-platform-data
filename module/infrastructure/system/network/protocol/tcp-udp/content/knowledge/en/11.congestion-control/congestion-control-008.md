# BBR and the Path-Model Approach

## Lesson Objectives

After this lesson, you will be able to:

- Explain why BBR uses bottleneck bandwidth and minimum RTT estimates to control sending rate.
- Calculate Bandwidth-Delay Product (BDP) from bandwidth and latency.
- Distinguish pacing rate from congestion window and understand each quantity's role.
- Describe the main phases in BBR's control cycle.
- Compare BBR's model-based approach with loss-driven congestion control algorithms.
- Read BBR-related signals using Linux tools, Wireshark, and throughput/RTT measurements.

## 1. The Congestion Control Problem

TCP must decide how much data it can push into the network without overloading the path. Sending too little wastes available bandwidth. Sending too much causes data to queue at routers or switches, driving up RTT; once queues overflow, packets are dropped and TCP must retransmit.

Traditional algorithms such as Reno and CUBIC primarily adjust the congestion window based on ACK and packet-loss feedback. They typically expand bytes in flight on successful delivery and back off when congestion signals appear. This works well on many networks, yet packet loss does not always accurately reflect link capacity: packets can be dropped by wireless errors, policers, or other faults; conversely, queues can grow deeply before any packet is dropped.

**BBR (Bottleneck Bandwidth and Round-trip time)** tackles the problem by building a model of the network path. Instead of treating packet loss as the primary signal to slow down, BBR estimates the actual rate at which data is delivered to the receiver and the path's minimum RTT. From these two estimates, the algorithm determines how much data should be in flight to utilize the bottleneck efficiently.

BBR is still a TCP congestion control algorithm. It still relies on ACKs, sequence numbers, retransmissions, and standard TCP mechanisms; the difference lies in how it estimates path capacity and regulates sending rate.

## 2. Two Core Quantities in the BBR Model

BBR constructs its model from two key estimates:

- **Bottleneck Bandwidth (`BtlBw`):** the highest delivery rate the flow has recently achieved through the bottleneck over a recent observation window. This is estimated from data confirmed/delivered to the receiver, not simply the nominal link rate reported on a NIC.
- **Round-trip propagation time (`RTprop`):** the minimum RTT observed over a time window. This approaches the baseline path latency when queues are negligible, though it can still include fixed processing overhead at endpoints and intermediate hops.

`BtlBw` can change when competing traffic appears, routes change, or providers adjust resources. `RTprop` can also change when routing changes. BBR continuously refreshes its model rather than assuming fixed path characteristics.

### Measuring Delivery Rate

A TCP sender can estimate delivery rate by comparing the amount of bytes acknowledged over an interval with the elapsed duration. Many samples are collected as ACKs return. The algorithm retains appropriate samples to estimate bottleneck speed.

Measurements must be interpreted carefully:

- If the application has no data to send, the observed rate may fall below true path capacity. This is the *application-limited* state.
- ACKs can arrive clustered together (ACK compression), making a short sample look faster than the actual delivery rate.
- Cross traffic and queue fluctuations cause delivery rate to vary over time.

Consequently, BBR uses multiple samples and version-specific filtering/estimation logic to track path capacity instead of relying on a single packet or single ACK.

## 3. Bandwidth-Delay Product (BDP)

**BDP (Bandwidth-Delay Product)** is the amount of data required in flight to sustain the bottleneck bandwidth over one baseline RTT.

`BDP = BtlBw × RTprop`

Units must be consistent. If bandwidth is in bits/second and RTT is in seconds, the result is in bits; divide by 8 to convert to bytes.

For example, suppose:

- `BtlBw = 80 Mbit/s`
- `RTprop = 25 ms = 0.025 s`

Then:

`BDP = 80,000,000 × 0.025 = 2,000,000 bits`

`2,000,000 / 8 = 250,000 bytes ≈ 250 kB`

The path in this example needs roughly 250 kB of data in flight to drive the bottleneck at 80 Mbit/s under baseline RTT. If bytes in flight are much lower, the bottleneck may be underfed. If bytes in flight are much higher, the excess may sit in queues and inflate RTT.

~~~mermaid
flowchart LR
    A[BtlBw: bottleneck rate] --> C[BDP = BtlBw × RTprop]
    B[RTprop: baseline RTT] --> C
    C --> D[In-flight data needed to fill the pipe]
~~~

BDP is neither router buffer capacity nor total connection transfer size. It is an estimate of the data needed along the path to achieve bottleneck rate over one baseline RTT.

## 4. BBR Controls Pacing Rate and Congestion Window

BBR controls at least two related but distinct dimensions:

- **Pacing rate:** the rate at which the sender releases packets onto the network over time. Pacing spaces transmissions evenly, avoiding large bursts just because many bytes are queued in the socket.
- **Congestion window (`cwnd`):** the cap on unacknowledged data allowed in flight. This window caps total outstanding data even if the pacing rate allows sending fast.

Conceptually, model targets take the form:

`Pacing rate ≈ pacing_gain × BtlBw`

`cwnd ≈ cwnd_gain × BDP`

Gain factors vary by phase and BBR version. Hence, these express the control principle rather than a fixed configuration formula across every kernel or version.

Pacing rate governs packet emission cadence; congestion window governs the maximum unacknowledged data permitted on the path. Both operate alongside the receiver's receive window (`rwnd`). In a simplified view, bytes in flight remain bounded by both the receive window and congestion window, while pacing determines how that data is spaced out over time.

## 5. Main Operational Phases of BBR

BBR refines its model through distinct phases. The familiar phase names from BBRv1 help visualize the cycle; exact control details and signal handling vary across BBR generations and implementations.

### Startup

At connection start, BBR does not yet know `BtlBw`. The Startup phase ramps up sending rate aggressively to quickly discover the rate at which the path can deliver data. Delivery rate climbs until the algorithm sees throughput stop scaling proportionally.

Startup discovers bandwidth quickly, though during this search bytes in flight can overshoot BDP and build a temporary queue.

### Drain

Once a bandwidth estimate is found, BBR slows its sending rate to drain the queue accumulated during Startup. The goal is to bring bytes in flight back near the model target rather than leaving excess data sitting in network buffers.

### ProbeBW

During ProbeBW, BBR cruises around `BtlBw` and periodically raises and lowers pacing gain to probe whether the bottleneck has additional capacity. If delivery rate rises sustainably, the model updates `BtlBw`. If rate drops, the algorithm adjusts to the new samples.

Probing requires balance: sending too low leaves bandwidth unused, while sending too high creates queues or packet loss.

### ProbeRTT

The minimum RTT estimate can grow stale if no low-queue sample has been observed for an extended time. ProbeRTT temporarily trims bytes in flight so queues can drain, then re-measures baseline RTT. This phase is brief but can cause a temporary dip in throughput.

~~~mermaid
flowchart TD
    S[Startup<br/>Discover BtlBw] --> D[Drain<br/>Drain excess queue]
    D --> P[ProbeBW<br/>Maintain and probe bandwidth]
    P -->|Continue transmitting| P
    P -->|Time to refresh baseline RTT| R[ProbeRTT<br/>Reduce inflight, measure RTT]
    R --> P
~~~

Do not treat these phases as four application states directly controlled by users. They are internal modes of the congestion control algorithm.

## 6. How BBR Differs from Loss-Based Algorithms

| Aspect | Reno/CUBIC (loss-based) | BBR (model-based) |
|---|---|---|
| Core signals | ACKs and packet loss to grow/shrink congestion window | Delivery rate and RTT to estimate bottleneck bandwidth and baseline RTT |
| Control goal | Grow window until congestion signals appear, then cut per algorithm | Keep rate near bottleneck capacity and in-flight data near BDP target |
| Packet emission | Primarily paced by window and ACK clock; implementations may add pacing | Uses pacing rate as a core part of the model |
| Reaction to packet loss | Loss is typically the primary trigger to slow down | Loss is still handled, but is not the sole signal for capacity estimation |
| Key considerations | Can fill queues while growing window until loss occurs | Can perform well on large-buffer paths or non-congestion loss, yet can still face fairness or queueing issues depending on version and network |

No algorithm is always fastest on every path. Results depend on RTT, bottleneck speed, cross traffic, loss patterns, policers, buffers, ACK paths, algorithm version, and endpoint implementations.

## 7. BBR Generations and Evaluation Limits

BBRv1 was the first version widely deployed in certain systems. Subsequent generations, commonly called BBRv2 and BBRv3, alter how packet loss, ECN, bytes in flight, and coexistence with other congestion control flows are handled.

Conceptually:

- BBRv1 focused heavily on estimating `BtlBw` and `RTprop`; its reaction to loss and fairness when sharing with some loss-based algorithms drew extensive discussion.
- BBRv2 added explicit use of loss/ECN signals and tighter in-flight bounds to improve queue control and coexistence.
- BBRv3 further refines the model and network signal responses; real behavior depends on the running source code, kernel, and configuration.

A version name alone is not enough to conclude a host runs the exact same behavior or parameters. OS distributions may backport patches, ship custom modules, or expose only specific versions. When comparing results, document the kernel, active algorithm, qdisc, configuration, and test conditions.

Practical limitations include:

- **Fairness:** a BBR flow and a CUBIC flow may not share a bottleneck evenly in some environments. Inspect aggregate throughput and per-flow sharing, not just one connection's speed.
- **Policing:** policy-based rate limiters may drop packets when the sender exceeds configured thresholds. The bandwidth model may take time to adapt.
- **Cross traffic:** competing traffic changes remaining bottleneck capacity. A single measurement does not represent every point in time.
- **Unstable links:** Wi-Fi, cellular, and VPN paths can vary RTT or delivery rate faster than measurement windows.
- **Insufficient application data:** an application-limited flow cannot reveal full path capacity.

BBR does not eliminate retransmissions, guarantee zero packet loss, or guarantee RTT always stays at minimum RTT. It is a congestion control algorithm, not an error-correction or QoS guarantee mechanism.

## 8. Numerical BBR Model Example

Suppose a connection has stable estimates:

- `BtlBw = 200 Mbit/s`
- `RTprop = 40 ms = 0.04 s`

The BDP is:

`200,000,000 × 0.04 = 8,000,000 bits = 1,000,000 bytes ≈ 1 MB`

This indicates roughly 1 MB of data in flight corresponds to one BDP under these estimated conditions. If outstanding data is only around 100 kB, the flow may lack sufficient in-flight data to fill the pipe. If outstanding data rises to many MB, the surplus may sit in queues and inflate RTT.

During a steady phase, if pacing gain is roughly 1, pacing rate is near 200 Mbit/s. If the algorithm temporarily uses a gain above 1 to probe, pacing rate can briefly exceed the current estimate; when gain drops below 1, sending rate slows to drain queues or recalibrate the model.

This is an illustrative model. Exact cwnd values, pacing gains, and phase transitions depend on the BBR version; do not deduce exact kernel settings solely from a BDP calculation.

## 9. Observing Algorithm and Performance on Linux

On Linux, check the default congestion control algorithm and kernel-provided algorithms with these read commands:

~~~bash
sysctl net.ipv4.tcp_congestion_control
sysctl net.ipv4.tcp_available_congestion_control
~~~

The first command shows the current default algorithm for new TCP connections in the corresponding namespace. The second lists algorithms the kernel advertises as available. An algorithm appearing in that list does not prove every connection is using it.

To inspect connection details:

~~~bash
ss -tin
~~~

Detailed output may show the congestion control name, RTT, retransmissions, pacing rate, delivery rate, or other TCP metrics depending on kernel and iproute2 version. Some fields only appear when provided by the OS and when the user has sufficient privileges.

On Linux, the `fq` qdisc is commonly recommended with BBR to support packet-level pacing at the queueing layer. Inspect the active qdisc with:

~~~bash
tc -s qdisc show dev eth0
~~~

Replace `eth0` with the actual interface. Qdisc and algorithm settings may be managed by administrators or network tooling; do not alter them on production hosts purely for experimentation without assessing impact on other connections.

## 10. Measuring Throughput, RTT, and Congestion Signals

`iperf3` can generate a controlled TCP stream to measure throughput between two endpoints. Client example:

~~~bash
iperf3 -c <server-address> -t 30
iperf3 -c <server-address> -t 30 -R
~~~

The second command reverses data direction to test the opposite path. Replace the placeholder with the address of a host running `iperf3`. Measurements should be performed in authorized environments without causing unintended load on shared networks.

When comparing algorithms, keep conditions as consistent as possible:

1. Use the same endpoint pair, network path, and test duration.
2. Record idle RTT and loaded RTT to spot queueing delay.
3. Measure throughput in each direction across multiple runs, not just a single sample.
4. Record packet loss, retransmissions, ECN if present, and competing traffic on the path.
5. Verify which congestion control algorithm the test connection actually used.
6. Compare fairness when multiple flows run concurrently, especially with mixed algorithms.

Wireshark can help inspect ACKs, estimated RTT, retransmissions, packet timing, and ECN flags. However, standard packet captures do not directly show internal model variables such as BBR's `BtlBw`, `RTprop`, pacing gain, or congestion window. Combine captures with `ss`, kernel metrics, and measurement logs.

Useful display filters when checking related signals:

| Filter | Purpose |
|---|---|
| `tcp.analysis.retransmission` | Find segments identified as retransmissions by Wireshark. |
| `tcp.analysis.duplicate_ack` | Find duplicate ACKs. |
| `tcp.flags.ece == 1` | Find segments with the ECN-Echo flag set. |
| `tcp.flags.cwr == 1` | Find segments with the Congestion Window Reduced flag set. |
| `tcp.stream == 0` | Scope analysis to a single TCP stream. |

You cannot judge whether BBR is performing well or poorly from a single retransmission or a single high RTT sample. Examine trends over time, path load, and sender algorithm state.

## 11. Workflow for Reading a Real-World Case

Suppose users report slow TCP file transfers despite a high nominal NIC link speed. Investigate sequentially:

1. Identify the application, both endpoints, transfer direction, and when the issue occurs.
2. Check the congestion control algorithm bound to the connection; do not rely solely on system defaults.
3. Collect baseline RTT, loaded RTT, delivery rate, pacing rate, retransmissions, and receive window state.
4. If delivery rate is low while RTT stays near baseline, check whether the sender has enough data, whether the app is CPU/disk-bound, and whether `rwnd` is limiting.
5. If RTT climbs sharply under load, check queues at the bottleneck, qdisc, buffers, and competing traffic.
6. If many retransmissions or ECN marks appear, inspect path loss/marking and how the algorithm responds.
7. If multiple flows share the path, compare per-flow throughput and fairness.
8. Repeat tests under controlled conditions after identifying the cause; do not switch algorithms based only on a brief test.

## 12. Common Misconceptions

- **"BBR ignores packet loss."** BBR does not rely on loss as the sole signal to estimate bandwidth; loss is still handled by TCP, and newer BBR generations incorporate loss/ECN in specific ways.
- **"BtlBw is the speed printed on the NIC."** BtlBw is an estimate of data delivered through the path bottleneck, which can be far lower than the nominal interface rate.
- **"BDP is router buffer size."** BDP is the product of bottleneck bandwidth and baseline RTT, representing how much data must be in flight to fill the path.
- **"Pacing rate and cwnd are the same thing."** Pacing rate governs emission cadence; cwnd caps total unacknowledged data in flight.
- **"Enabling BBR always lowers RTT and increases throughput."** Outcomes depend on version, network, cross traffic, policers, application behavior, and competing flow algorithms.
- **"Wireshark can directly read the full BBR model."** Captures show packets and timing; internal estimates require appropriate kernel tools or telemetry.
- **"The name BBR means the exact same algorithm on every host."** BBRv1, v2, v3, and vendor implementations can differ; verify the actual version and kernel.

## Key Takeaways

BBR controls TCP using a path model consisting of bottleneck bandwidth (`BtlBw`) and baseline RTT (`RTprop`). Their product is the BDP, estimating how much data should be in flight to utilize the path efficiently. BBR regulates pacing rate to smooth packet transmission and congestion window to cap outstanding data; Startup, Drain, ProbeBW, and ProbeRTT phases discover capacity, drain queues, probe bandwidth, and refresh baseline RTT. When evaluating BBR, consider version, fairness, loss/ECN, RTT, delivery rate, receive window, and competing load; no single algorithm is optimal for every network path.