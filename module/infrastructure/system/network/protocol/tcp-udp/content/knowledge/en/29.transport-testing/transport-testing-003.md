# Testing Bandwidth Limits and Queueing

A link may achieve high speeds with a single data stream yet become slow or exhibit high latency when multiple applications transmit together. The cause may lie in bandwidth limits, queueing at a bottleneck, how routers process packets, or how TCP/UDP reacts as load increases. Accurate diagnosis requires measuring both **throughput** and **latency under load**, while observing queues and drop counters.

Bandwidth-limit testing identifies the actual rate a single flow or multiple flows can achieve. Queue testing reveals how long packets must wait before transmission, whether queues fill up, and whether queue management mechanisms keep latency reasonable. A link reporting high throughput while accumulating megabytes in queues can still cause delays for voice calls, games, or interactive requests.

In the NETWORK_PROTOCOL_TCP_UDP module, this lesson connects TCP/UDP measurements to shaping, policing, queueing delay, and bufferbloat. After this lesson, you will be able to run controlled tests with iperf3, limit rates in a lab using Linux `tc`, measure idle and loaded RTT, read queue counters, and distinguish bandwidth limits from queueing issues.

## 1. Quantities to Measure

Before running tools, align on the meaning of each metric:

- **Link rate:** nominal link speed, such as 1 Gbit/s Ethernet or negotiated Wi-Fi rate. This is not the guaranteed application data rate.
- **Throughput:** bits transferred across a measurement point per unit of time.
- **Goodput:** useful application data, excluding headers, retransmissions, and protocol overhead.
- **Latency:** time required for a packet or operation to travel from one measurement point to another.
- **RTT (Round-Trip Time):** time for a packet to reach a peer and for the response to return.
- **Jitter:** delay variation across packets or measurement samples.
- **Packet loss:** percentage of packets lost within the measurement scope.
- **Queue occupancy/backlog:** amount of packets or bytes waiting to be transmitted in a queue.
- **Queueing delay:** time a packet waits in a queue before being serviced.

TCP throughput is usually measured by TCP data received at the far end. UDP tests typically send at a configured target rate; results must also consider loss and jitter to determine whether the network sustains that rate. Do not compare two results if duration, direction, packet size, or stream count differ.

### Throughput vs. Goodput

If a TCP flow transfers 100 Mbit/s at the transport layer, the useful application data rate will be lower due to TCP/IP/Ethernet headers, ACKs, retransmissions, and other overhead. When evaluating application performance, distinguish wire packet rates from the amount of data actually received and usable by the application.

## 2. Bottlenecks and Bandwidth Limits

An end-to-end path typically traverses multiple links and devices. Maximum throughput is usually capped by the component along the path with the lowest service capacity, known as the **bottleneck**.

~~~text
Client
  |
  | 1 Gbit/s
  v
Switch
  |
  | 1 Gbit/s
  v
Router / WAN bottleneck
  |
  | 100 Mbit/s
  v
Server

End-to-end throughput cannot exceed the 100 Mbit/s bottleneck capacity
under ideal conditions and with no other limits.
~~~

Actual throughput can fall below the bottleneck rate due to:

- Headers and protocol overhead.
- TCP congestion control, RTT, and transmission windows.
- Packet loss, retransmissions, or ECN.
- CPU, VPN/TLS encryption, disk I/O, or application limits.
- NIC, Wi-Fi airtime, virtual switch, or hypervisor limits.
- Shaping/policing at a router or network provider.

Therefore, an iperf3 result lower than the link rate does not by itself prove that a queue is congested. Measure RTT, loss, CPU, and queue counters to find the true constraint.

## 3. How Do Queues Form?

A router or host can receive packets faster than its egress interface can transmit them out. Arriving packets are placed into a queue to wait their turn:

~~~text
Fast packet arrivals
       |
       v
 +------------------+
 | Egress queue     |  waiting packets
 | [P1][P2][P3][P4] |
 +------------------+
       |
       | fixed service rate
       v
 Interface transmits packets to network
~~~

Queues absorb traffic bursts and help share a link across multiple flows. However, overly long queues force packets to wait longer. If a queue fills up, new packets may be dropped or handled by another queue management mechanism.

### Queueing Delay

A simple estimate:

~~~text
Queueing delay (seconds) ≈ queued_bits ÷ service_rate_bits_per_second
~~~

For example, a queue holding 1 MB of data on a link serving at 100 Mbit/s:

~~~text
Queueing delay ≈ 1,000,000 bytes × 8 ÷ 100,000,000 bit/s
               ≈ 0.08 seconds
               ≈ 80 ms
~~~

If the queue holds 10 MB at the same rate, the estimated waiting time rises to roughly 800 ms. This is queueing wait time alone, excluding propagation delay, serialization of new packets, or endpoint processing.

Queues can be measured in bytes, packets, or time. The same packet count with different packet sizes produces different data volumes and wait times.

## 4. BDP and Queue Sizing

Bandwidth–Delay Product (BDP) estimates how much data can be in flight on the path during one RTT:

~~~text
BDP (bytes) = bottleneck_bandwidth (bits/s) × RTT (s) ÷ 8
~~~

For example, a 100 Mbit/s bottleneck and a 40 ms RTT:

~~~text
BDP = 100,000,000 × 0.040 ÷ 8
    = 500,000 bytes
    = 500 KB
~~~

BDP is not a mandatory queue size. It helps gauge how much outstanding data is needed to keep the link busy. A queue much larger than the BDP allows a huge volume of data to wait, raising latency under sustained load. Conversely, a queue that is too small can drop packets during bursts or when multiple flows share the link.

The goal is not to eliminate all queues. The goal is to maintain enough queueing to absorb bursts and sustain throughput while preventing queueing delay from growing unchecked.

## 5. FIFO, Tail Drop, and Active Queue Management

### FIFO

FIFO (First In, First Out) services packets in arrival order. It is simple and easy to understand, but does not distinguish interactive flows from bulk transfers. A large flow can occupy most of the queue and force small packets from other flows to wait behind it.

### Tail Drop

With tail drop, once a queue reaches its limit, newly arriving packets are dropped. TCP typically detects packet loss via retransmissions/duplicate ACKs or related signals and slows down via congestion control. Pure UDP does not automatically slow down on drops; the application needs its own adjustment logic if required.

Tail drop is simple to implement but can cause multiple TCP flows to lose packets around the same time (global synchronization), and the queue can stay at high latency until it fills completely.

### Active Queue Management (AQM)

AQM aims to detect queue buildup before the queue is full and proactively drops or marks packets to signal congestion. Common algorithms include:

- **RED (Random Early Detection):** uses average queue depth and probability to drop/mark early before the queue fills.
- **CoDel:** monitors how long packets stay in the queue (sojourn time) and adjusts dropping/marking when delay stays too high for too long.
- **PIE:** adjusts drop/mark probability based on estimated queueing delay.

If ECN is enabled and supported by endpoints, AQM can mark rather than drop packets in appropriate cases. ECN usage depends on configuration and path support.

### Fair Queueing

Fair queueing divides traffic into per-flow or per-class queues so one heavy flow cannot easily monopolize the queue ahead of others. Several mechanisms combine fairness with AQM:

- **FQ-CoDel:** hashes flows into multiple queues and applies CoDel to control delay while serving flows more fairly.
- **CAKE:** a qdisc combining shaping, AQM, and flow isolation, commonly used on home routers or gateways to control bufferbloat.

These qdiscs do not increase the physical link speed. They improve how the bottleneck is shared and control latency under load.

## 6. How Do Shaping and Policing Differ?

Two common ways to enforce rate limits:

**Traffic shaping** buffers packets in a queue when the arrival rate exceeds the allowed rate, then emits packets at the configured rate. Shaping intentionally slows traffic and introduces queueing where shaping occurs.

**Traffic policing** meters the rate and handles excess packets by dropping or marking them according to policy. Policing generally does not queue packets to wait for tokens; it caps traffic by discarding or remarking excess packets.

| Attribute | Shaping | Policing |
|---|---|---|
| When traffic exceeds rate | Queues packets and transmits later | Typically drops or marks excess packets |
| Creates a queue | Yes | Not as a primary mechanism |
| Common observed impact | Increases queueing delay if queue builds | Increases packet loss/marking when threshold exceeded |
| Typical placement | Egress | Ingress or egress depending on device |
| Purpose | Smooth bursts and limit transmission rate | Enforce traffic rate limits |

### Token Bucket

A shaper or policer commonly uses a token bucket model:

- Tokens accumulate at the configured rate.
- The bucket has a maximum capacity, determining the allowable burst.
- Packets need sufficient tokens to be transmitted under the policy.
- With a shaper, packets wait when tokens are insufficient.
- With a policer, excess packets may be dropped or marked.

Two key parameters:

- **Rate:** allowed average rate, e.g., 20 Mbit/s.
- **Burst:** amount of data that can be sent in a burst before waiting for tokens to refill.

A burst that is too small can make rate limiting unstable due to timer/packet granularity; a burst that is too large permits short traffic spikes above the desired instantaneous rate.

## 7. Creating Bandwidth Limits in a Lab with Linux tc

Linux `tc` (traffic control) configures qdiscs, classes, and filters to control packets on interfaces. A qdisc attached to an interface's egress is where packets are queued before transmission.

First, inspect interfaces and current qdiscs:

~~~bash
ip -br link
tc qdisc show dev veth-a
tc -s qdisc show dev veth-a
~~~

In these examples, `veth-a` is a placeholder interface in an isolated lab. Replace it with your lab interface. Do not replace the root qdisc on a production interface without evaluating existing policies, as doing so can overwrite the current queue configuration.

### Limiting Egress with TBF

Token Bucket Filter (TBF) is a simple shaper:

~~~bash
sudo tc qdisc replace dev veth-a root tbf rate 20mbit burst 64kb latency 50ms
~~~

Parameters:

- `rate 20mbit`: limits average transmission rate to roughly 20 Mbit/s.
- `burst 64kb`: token bucket size, specified in bytes with the `kb` suffix.
- `latency 50ms`: target maximum wait time for a packet in the queue; the kernel uses this to compute the queue limit.
- `root`: attaches the qdisc at the egress root of the interface.

TBF slows packets by holding them in a queue when tokens are unavailable. It limits the egress of `veth-a`; limiting the reverse direction requires configuring the egress of the peer interface.

View statistics:

~~~bash
sudo tc -s qdisc show dev veth-a
~~~

Output can display bytes, packets, drops, overlimits, backlog, and other counters. `overlimits` generally indicates packets that encountered the qdisc's token/rate limit; it does not mean every such packet was dropped. `backlog` shows data waiting in the queue at the moment of inspection.

### Simulating Delay and Loss in the Lab with netem

`netem` emulates delay, jitter, loss, and other network traits:

~~~bash
sudo tc qdisc replace dev veth-a root netem delay 20ms 5ms distribution normal loss 0.1%
~~~

This example adds roughly 20 ms delay with 5 ms variation on a normal distribution and 0.1% emulated loss on `veth-a` egress. Applying the delay in both directions raises RTT by roughly the sum of both one-way delays; configuring only one direction increases RTT by less.

The `replace ... root netem` command replaces the current root qdisc on the interface, so in this sequence it replaces TBF if TBF was previously configured. To combine multiple qdiscs, build an appropriate hierarchy/class tree; do not assume two root commands coexist independently.

### Observing and Removing Lab Configurations

~~~bash
# View qdisc and counters
sudo tc -s qdisc show dev veth-a

# Delete root qdisc on the lab interface
sudo tc qdisc del dev veth-a root
~~~

Only delete qdiscs on test interfaces you manage. If an interface has an existing policy, save its configuration and understand the impact before making changes.

## 8. Measuring TCP Throughput with iperf3

iperf3 generates test traffic between two endpoints. It is useful for measuring TCP throughput independent of disk or business application logic.

On the receiver:

~~~bash
iperf3 -s
~~~

On the sender, run a single TCP stream for 30 seconds:

~~~bash
iperf3 -c 192.0.2.20 -t 30 -P 1
~~~

Measure the reverse direction:

~~~bash
iperf3 -c 192.0.2.20 -t 30 -P 1 -R
~~~

Compare a single stream with multiple streams:

~~~bash
iperf3 -c 192.0.2.20 -t 30 -P 4
~~~

Save results as JSON:

~~~bash
iperf3 -c 192.0.2.20 -t 30 -P 1 -J > tcp-result.json
~~~

`-P 4` opens four parallel streams. Aggregate throughput may rise if a single stream is bottlenecked by congestion control, RTT, or CPU, though multiple streams also increase load and compete with other traffic. Report stream count explicitly; do not use multi-stream results to claim the performance of a single TCP connection.

TCP adjusts its congestion window based on network feedback. Thus, a TCP test measures TCP performance under those conditions, not raw link capacity independent of congestion control.

## 9. Measuring UDP at a Target Rate

UDP testing lets you set a target sending rate using `-b`. This helps locate the load level where loss or jitter starts rising:

~~~bash
iperf3 -c 192.0.2.20 -u -b 10M -l 1200 -t 30 --get-server-output
~~~

In this example:

- `-u`: uses UDP.
- `-b 10M`: sets target send rate to 10 Mbit/s.
- `-l 1200`: sets test buffer/datagram size to 1200 bytes.
- `-t 30`: runs for 30 seconds.
- `--get-server-output`: requests server-side output if supported by the version.

Increase the rate in steps—for example, 10 Mbit/s, 20 Mbit/s, 30 Mbit/s—and monitor loss and jitter. Stop increasing when loss exceeds the target threshold or when the test begins impacting other traffic.

Measure the reverse direction with `-R`:

~~~bash
iperf3 -c 192.0.2.20 -u -b 10M -l 1200 -t 30 -R --get-server-output
~~~

A UDP sender does not automatically slow down just because the network is congested. Setting a rate higher than service capacity can fill queues and drop packets. This is why UDP tests must set explicit rates, monitor loss, and remain strictly within controlled bounds.

## 10. Measuring Idle vs. Loaded Latency

Measuring throughput alone does not tell you whether users suffer increased latency. To detect queueing delay, measure RTT in two states:

1. **Idle latency:** measure RTT with no test traffic running.
2. **Loaded latency:** measure RTT concurrently with a throughput test.

On Linux, run ping in one terminal:

~~~bash
ping -i 0.2 192.0.2.20
~~~

In another terminal, run iperf3 TCP or UDP. Compare loaded RTT against the baseline. If RTT spikes sharply as throughput nears the limit, queues at the bottleneck may be building up.

Example:

| State | RTT p50 | RTT p95 |
|---|---:|---:|
| Idle | 18 ms | 22 ms |
| High-load TCP | 20 ms | 180 ms |
| Near-limit UDP | 19 ms | 240 ms |

These figures are illustrative only. Increased RTT under load can stem from queueing delay, though CPU, Wi-Fi airtime, scheduling, and intermediate devices must also be checked. Use multiple samples and percentiles instead of looking at a single ping value.

### Bufferbloat

**Bufferbloat** occurs when excessively large buffers or poor queue management cause packets to wait a long time when a link is busy. Throughput can remain high while latency increases substantially, making interactive applications sluggish.

For example, a router holding multiple MBs of packets ahead of a 100 Mbit/s WAN link. File transfers may approach full speed, while DNS, voice, or games sit behind bulk data and wait hundreds of milliseconds.

AQM and fair queueing such as FQ-CoDel or CAKE can reduce queueing delay and improve sharing across flows. Shaping slightly below the true bottleneck rate can also move the queue from an uncontrollable ISP device to a router you manage, where AQM can be applied.

## 11. Reading Queue and Interface Counters

On Linux, start with:

~~~bash
# Queue discipline and statistics
tc -s qdisc show dev eth0

# Interface statistics, bytes, packets, errors, and drops
ip -s link show dev eth0

# TCP socket info and congestion
ss -tin
~~~

If the NIC supports it, inspect driver counters:

~~~bash
ethtool -S eth0
~~~

Metrics to watch:

- **backlog:** bytes/packets waiting in the qdisc.
- **drops:** packets dropped at the qdisc.
- **overlimits:** number of times the qdisc hit its configured limit; exact meaning depends on the qdisc.
- **requeues:** packets placed back into the queue by qdisc/driver mechanics.
- **interface drops/errors:** packets dropped or errored at the interface/driver.
- **TCP retransmissions:** may indicate loss, reordering, or link issues; corroborate with packet captures.
- **RTT/cwnd/delivery rate:** helps check whether TCP is constrained by congestion control.

An incrementing counter does not by itself pinpoint the root cause. Capture values before and after the test, compute deltas over the same interval, and compare against packet captures.

## 12. Interpreting Results: Bandwidth or Queueing?

| Observation | Possible Interpretation | Next Step |
|---|---|---|
| Low throughput, idle RTT already high | Possible window/RTT limit, route, or bottleneck | Calculate BDP, inspect TCP windows and route |
| Throughput hits a flat ceiling, loaded RTT spikes | Shaping or a queue bottleneck may be limiting | Inspect qdiscs, backlog, and AQM |
| UDP loss rises above a rate threshold | Send rate exceeds service capacity or queue fills | Lower rate, inspect drops and bottleneck location |
| Low TCP throughput, retransmissions rise | Loss, congestion, or link errors | Inspect sequence/ACKs, interface drops, and qdiscs |
| Good throughput but loaded ping jumps sharply | Bufferbloat or unsuitable queue prioritization | Inspect queueing delay, shaping, and AQM |
| One direction good, reverse direction poor | Asymmetric bottleneck or policy | Measure `-R`, inspect qdiscs on both egresses |
| iperf3 good but application slow | Disk, CPU, TLS, request pattern, or app bottleneck | Measure end-to-end and profile the application |

Good results require considering throughput, latency, and loss together. Do not optimize one metric by breaking the others.

## 13. Controlled Testing Workflow

A reproducible workflow:

1. **Select two endpoints:** verify CPU, NIC, routes, and iperf3 versions on both ends.
2. **Record path settings:** interfaces, MTU, qdiscs, rate limits, VPNs, and Wi-Fi if applicable.
3. **Measure baseline:** idle ping/RTT, packet loss, and unloaded throughput.
4. **Measure single-stream TCP:** run 30–60 seconds, testing both directions.
5. **Measure multi-stream TCP:** only to evaluate fairness or link utilization; record stream count.
6. **Measure stepped-rate UDP:** start low, step up gradually, watch receiver loss/jitter.
7. **Measure loaded latency:** run ping while iperf3 generates load.
8. **Read queue counters:** capture `tc -s qdisc` and `ip -s link` before and after tests.
9. **Repeat runs:** keep duration, packet size, stream count, and direction constant for comparisons.
10. **Change one variable at a time:** rate, qdisc, queue limit, or stream count; do not change everything at once.

Testing on a live user-facing network can consume bandwidth and add latency for real traffic. Prefer labs, dedicated VLANs, or coordinated windows; bound rates and durations, and stop immediately if unexpected impact occurs.

## 14. Hands-on Example: Simulating a 20 Mbit/s Bottleneck

Suppose two network namespaces are connected by a veth pair in a lab. `veth-a` is the sender-side egress. Attach TBF to rate-limit the outbound direction:

~~~bash
sudo tc qdisc replace dev veth-a root tbf rate 20mbit burst 64kb latency 50ms
~~~

On the receiver, start the iperf3 server:

~~~bash
iperf3 -s
~~~

On the sender, measure TCP:

~~~bash
iperf3 -c 192.0.2.20 -t 30 -P 1
~~~

Next, measure UDP at a rate below the limit:

~~~bash
iperf3 -c 192.0.2.20 -u -b 15M -l 1200 -t 30 --get-server-output
~~~

Repeat with a rate near or above the limit, such as 25 Mbit/s, and watch loss and queue counters. Do not expect the receiver to get the full 25 Mbit/s when the egress shaper only allows roughly 20 Mbit/s.

While load is running, ping the receiver and inspect `tc -s qdisc show dev veth-a`. If backlog/drops rise and RTT climbs, there is evidence that the queue is affecting latency. Try another qdisc in the lab, such as FQ-CoDel:

~~~bash
sudo tc qdisc replace dev veth-a root fq_codel
sudo tc -s qdisc show dev veth-a
~~~

Note: replacing the root qdisc with FQ-CoDel removes the prior TBF rate limit. To combine shaping and AQM, configure an appropriate hierarchy (e.g., a parent shaper and child qdisc), or use an integrated qdisc like CAKE if supported by the kernel. Do not compare two runs if rate-limit conditions differ.

## 15. Why Test Both Directions?

Paths can be asymmetric:

- Download is capped on WAN ingress while upload has a different rate.
- A router applies shaping on one egress interface but not the other.
- Outbound and return routes differ.
- Wi-Fi clients have different airtime or signal quality per direction.
- Server and client have different CPUs or NICs.

With iperf3, `-R` reverses the transmit direction. Combine it with ping and qdisc counters on both endpoints to locate where the bottleneck sits. A measurement solely from A to B does not fully describe performance from B to A.

## 16. Common Mistakes That Skew Tests

- **Using link rate as expected throughput:** overhead and bottlenecks make goodput lower than nominal speed.
- **Omitting stream count:** one stream and multiple streams can yield very different numbers.
- **Testing UDP without `-b`:** tool defaults may not match the intended workload.
- **Ignoring the receiver report:** UDP loss/jitter must be read from the receiving side.
- **Measuring ping only while idle:** misses queueing delay under load.
- **Testing only one direction:** overlooks asymmetric bottlenecks or policies.
- **Running disk benchmarks concurrently:** disk I/O may become the bottleneck instead of the network; iperf3 avoids most disk dependencies of file transfers.
- **Saturating endpoint CPU:** encryption, packet copying, or user-space processing can cap throughput.
- **Failing to compute delta queue counters:** cumulative totals from boot do not isolate the current test.
- **Setting arbitrarily high test rates:** can disrupt other traffic and produce useless results.
- **Replacing qdiscs on active interfaces:** can overwrite existing shaping/QoS policies.
- **Confusing overlimits with drops:** a qdisc can delay packets due to rate limits without dropping them.

## 17. Common Misconceptions

- **High throughput means good latency.** A queue can preserve throughput while driving RTT up sharply.
- **Queues are always bad.** Queues absorb bursts; the problem is queues that grow too long or are poorly managed.
- **Shaping and policing are identical.** Shaping queues and delays; policing typically drops/marks traffic exceeding the rate.
- **TBF limits only the egress of the configured interface.** Limiting the reverse direction requires checking the corresponding egress.
- **UDP slows down automatically during congestion.** Set an explicit rate and monitor loss/jitter.
- **`overlimits` does not mean packets were dropped.** Inspect drops and backlog separately.
- **FQ-CoDel does not increase link capacity.** It improves fairness and controls queueing delay.
- **Loaded ping measures end-to-end impact.** It does not by itself isolate whether the queue resides in a router, NIC, Wi-Fi, or endpoint.
- **A single iperf3 run represents all workloads.** Test appropriate directions, stream counts, and packet sizes/rates.
- **Replacing a root qdisc may overwrite an existing configuration.** Only perform this in a lab or after understanding existing policies.

## Self-Check

1. A 100 Mbit/s bottleneck holds 1 MB of data in its queue. What is the estimated queueing delay?
2. How do shaping and policing differ when traffic exceeds the rate?
3. Why should RTT be measured both while idle and while iperf3 is running?
4. iperf3 TCP with `-P 4` gives higher throughput than `-P 1`. What does that prove, and what does it not prove?
5. A UDP test sets `-b 30M` while a shaper limits to 20 Mbit/s. Which metrics should you monitor?
6. In `tc -s qdisc`, what might it mean if `overlimits` increases while `drops` does not?
7. Why must both transmission directions be tested?
8. Why shouldn't you replace the root qdisc on a production interface just to try out a command?

**Suggested Answers:** (1) 1,000,000 × 8 ÷ 100,000,000 = 0.08 seconds, or roughly 80 ms. (2) Shaping buffers packets in a queue to transmit later; policing typically drops or marks packets exceeding the rate. (3) The difference between loaded RTT and baseline shows the impact of queueing and load on latency. (4) A single stream may have been limited by congestion control, RTT, or CPU; multiple streams utilize the link better, but that does not prove a single connection achieves that rate or that every application will see the same result. (5) UDP loss, jitter, receiver bitrate, qdisc backlog, and drops. (6) The qdisc hit its token/rate limit and delayed packets in the queue without needing to drop them yet. (7) Bottlenecks, shaping, and routes can be asymmetric. (8) Replacing the root qdisc can overwrite existing QoS/shaping and disrupt live traffic.
