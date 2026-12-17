# Inter-Flow Competition and Fairness

When multiple connections share a bandwidth-limited link, they compete for queue space and transmission capacity. TCP congestion control adjusts each flow's rate based on congestion signals, yet coexisting flows do not automatically guarantee every application or user receives an equal share of bandwidth.

Fairness depends on how resource sharing is measured, how many flows each application opens, RTT, congestion control algorithms, bottleneck queueing, and network policy. A host opening multiple TCP connections can capture a larger share of capacity than a host opening a single connection, even when both run the exact same application.

After this lesson, you will be able to:

- Explain how multiple TCP flows compete at a bottleneck.
- Describe why AIMD tends to converge toward fair sharing under specific conditions.
- Analyze the impact of differing RTTs and multiple parallel connections.
- Distinguish per-flow, per-user, and per-application fairness.
- Compute and interpret Jain's Fairness Index.
- Explain the roles of queues, AQM, ECN, and per-flow queueing.
- Measure multi-flow throughput using `iperf3`, `ss`, `tc`, and Wireshark.
- Recognize why UDP or an inappropriate congestion control algorithm can adversely affect other flows.

## 1. Competition at a Bottleneck

Suppose multiple hosts transmit data through a router whose Internet uplink is capped at 100 Mbit/s. Each TCP flow can independently accelerate as ACKs arrive and back off upon detecting packet loss or congestion signals. However, the aggregate rate of all flows cannot exceed the link's capacity over the long run.

```text
TCP flow A ----\
                \
TCP flow B ------> [Router / bottleneck queue] ----> 100 Mbit/s
                /
TCP flow C ----/
```

A **bottleneck** is the link or resource whose capacity is lower than the combined demand of competing flows. The queue ahead of the bottleneck absorbs short-term mismatches between arrival rate and service rate. If the queue overflows, packets may be dropped; if queues stay deep, latency climbs due to bufferbloat.

Each TCP flow adjusts `cwnd` at its sender. When multiple flows share a bottleneck, each flow receives signals from ACKs, loss, or ECN and adapts independently. The resulting split depends on how each algorithm responds and how the queue schedules packets.

## 2. AIMD and Fairness Intuition

A classic model of TCP Reno is **AIMD (Additive Increase, Multiplicative Decrease)**:

- When the network does not report congestion, the congestion window grows gradually (additive increase).
- When congestion is detected, the congestion window drops proportionally (multiplicative decrease), typically by roughly half in the Reno model.

Suppose two flows A and B traverse the same bottleneck, share similar RTTs, use the same Reno algorithm, always have data to send, and receive similar congestion signals. When combined throughput exceeds link capacity, both shrink their windows. Then both ramp up gradually. Over time, their operating point tends to move toward a relatively balanced share.

```text
Flow A rate
   ^       /|       /|       /|
   |      / |      / |      / |
   |     /  |     /  |     /  |
   |____/___|____/___|____/___|____> time
        drop       drop       drop

Flow B's rate may oscillate similarly if both flows experience nearly identical conditions.
```

This is an intuition, not a guarantee that every TCP flow will receive exactly half the bandwidth. Real outcomes depend on RTT, algorithms, start times, packet loss, queueing, and how routers handle packets.

## 3. Per-Flow Fairness vs. Per-User Fairness

Networks typically see individual flows or queues, not necessarily which user or application owns a flow. Therefore, clarify which fairness policy you intend to achieve:

- **Per-flow fairness:** each flow receives a similar share of resources as other flows.
- **Per-host fairness:** each host or source address receives a similar share regardless of how many flows it opens.
- **Per-user fairness:** each user or subscriber receives resources according to account policy.
- **Weighted fairness:** flows or classes share capacity according to assigned weights—for instance, one service tier given twice the priority of another.

For example, two users share a 100 Mbit/s link. User A opens one TCP connection, while User B opens four TCP connections. If the router enforces per-flow fair sharing and all five flows experience comparable conditions, each flow may get roughly 20 Mbit/s. User A gets about 20 Mbit/s, while User B gets roughly 80 Mbit/s total. The network is fair per flow, yet unfair per user.

If the goal is equal shares per user, classification or scheduling by host, subscriber, service class, or user identity is required. Relying solely on sender congestion control cannot enforce user-level fairness policies.

## 4. Differing RTTs Introduce Bias

In classic TCP Reno, additive increase generally grows the congestion window by roughly one MSS per RTT. A flow with a shorter RTT completes more round trips in the same wall-clock interval, giving it more opportunities to expand its window than a flow with a longer RTT.

For example, two flows sharing the same bottleneck:

| Attribute | Flow A | Flow B |
|---|---:|---:|
| RTT | 20 ms | 100 ms |
| Approx. RTTs per second | 50 | 10 |
| Algorithm | Reno | Reno |

In an idealized additive-increase model, Flow A can grow its window faster over wall-clock time because its ACK cycle is shorter. This creates an advantage for low-RTT flows. In practice, MSS, delayed ACKs, loss, queueing, and the active congestion control algorithm also affect results.

Modern algorithms can reduce or alter RTT bias. For example, CUBIC designs window growth as a function of elapsed time since a congestion event and is less RTT-dependent than Reno under certain conditions, though that does not mean CUBIC is completely fair against every algorithm or path. BBR estimates bandwidth and baseline RTT to drive pacing/rate; its interaction with other flows depends on version, implementation, and queues.

When measuring fairness, do not compare total speeds alone. Record RTT, loss, algorithm, MSS, and flow counts for each participant.

## 5. Opening Parallel Connections Can Capture More Capacity

An application can open multiple parallel TCP connections to boost throughput. If the network treats each connection as an independent flow, each connection gets its own `cwnd` and congestion control loop. An application opening multiple flows can capture a larger combined share than an application using a single flow.

Example with a 100 Mbit/s bottleneck under ideal conditions:

| Group | Flow count | Average share per flow if split evenly | Group total |
|---|---:|---:|---:|
| Application A | 1 | 20 Mbit/s | 20 Mbit/s |
| Application B | 4 | 20 Mbit/s | 80 Mbit/s |

This table illustrates per-flow sharing, not an exact prediction of real-world results. On live networks, RTT, algorithms, pacing, and queues can shift the split.

Opening multiple connections does not always improve performance. It can:

- Increase contention against other applications.
- Force servers, NATs, firewalls, and network devices to track more state.
- Increase handshake, socket, and memory overhead.
- Mask a single flow with a low `cwnd` without resolving the root cause.
- Violate provider or internal fairness policies.

If higher throughput is needed, first identify whether the limit comes from single-flow constraints, RTT, congestion control, CPU, disk, receive window, or a physical bottleneck. Do not assume adding more connections is the right solution by default.

## 6. Jain's Fairness Index

Jain's Fairness Index evaluates how evenly a resource is distributed across \(n\) participants. Given throughput \(x_i\) for each flow:

\[
J(x_1, x_2, \ldots, x_n) =
\frac{(\sum_{i=1}^{n} x_i)^2}
{n \sum_{i=1}^{n} x_i^2}
\]

The index ranges from `1/n` to `1` when rates are non-negative and at least one rate is positive:

- `1`: all participants receive identical shares.
- Near `1`: relatively even distribution.
- Near `1/n`: one or a few participants dominate most of the resource.

Example with three flows:

| Throughput distribution | Jain index | Interpretation |
|---|---:|---|
| 33.3 / 33.3 / 33.3 Mbit/s | 1.00 | Evenly shared |
| 50 / 25 / 25 Mbit/s | 0.89 | Noticeable skew, not extreme |
| 90 / 5 / 5 Mbit/s | 0.40 | One flow dominates most capacity |

Jain's index does not indicate whether total throughput is high. Three flows all getting 1 Mbit/s yield a Jain index of 1 while the system may be performing terribly. Always report aggregate throughput, per-flow rates, RTT, loss, and queueing delay alongside it.

If flows have different weights, normalize rates by their weights or use a metric aligned with weighted fairness policy. Do not apply an equal-share fairness index to a system intentionally prioritizing different service classes.

## 7. Role of Queueing at the Bottleneck

Even when senders run the same algorithm, how a router queues packets strongly shapes the outcome.

### 7.1. Single Shared FIFO Queue

In a simple FIFO (First In, First Out) queue, packets from multiple flows enter one queue in arrival order. When the queue fills up, arriving packets may be dropped. A flow emitting large bursts can occupy many queue slots, inflating latency for other flows.

FIFO does not inherently allocate bandwidth fairly per flow. It serves packets in queue order; senders react individually to loss or delay, yet flows opening multiple connections can still gain an advantage.

### 7.2. Active Queue Management

Active Queue Management (AQM) proactively manages queues so they do not stay permanently full. Rather than waiting until the buffer overflows before dropping, AQM can drop or mark packets earlier when queue length or queueing delay crosses thresholds.

RED is a historic AQM algorithm using drop probabilities based on average queue length. Modern algorithms such as CoDel and PIE focus on controlling queueing delay. AQM reduces bufferbloat and delivers earlier congestion signals, yet AQM alone does not guarantee per-user fairness if all flows still share a single queue.

### 7.3. Per-Flow Queueing and FQ-CoDel

Fair Queueing creates separate queues or queue buckets per flow and schedules them in round-robin or weighted turns. This prevents a high-rate flow from monopolizing the queue and blocking other flows.

FQ-CoDel combines flow classification with CoDel delay management. Its goal is fairer per-flow sharing alongside low queueing delay. Some implementations classify flows by hashing addresses/ports; hash collisions and classification rules can affect outcomes.

Per-flow fairness still does not equal per-user fairness. If a user opens multiple flows, they can claim multiple queues. Host-level or user-level fairness requires hierarchical scheduling or higher-level classification.

## 8. ECN: Signaling Congestion Without Dropping Packets

Explicit Congestion Notification (ECN) lets ECN-capable routers mark packets upon signs of congestion instead of dropping them. Both endpoints must support and negotiate ECN; the sender receives the echoed congestion signal and scales back its rate per its algorithm.

ECN can help reduce queue-overflow packet loss and retransmission overhead. However:

- ECN requires support on endpoints and relevant network devices.
- Middleboxes may strip or mishandle ECN bits if misconfigured.
- Senders must still react to congestion signals; ECN is not a license for unbounded sending.
- ECN does not automatically divide bandwidth fairly across users.

In Wireshark, you can inspect ECN-related flags in IP and TCP headers, though you must distinguish ECN negotiation during the handshake from congestion marks applied to data packets.

## 9. TCP and UDP Sharing a Link

TCP has built-in congestion control and generally scales back when detecting loss or congestion signals. Plain UDP has no transport-layer congestion control. A UDP application transmitting continuously at a fixed bitrate can keep loading a bottleneck even while competing TCP flows back off.

This can cause UDP to fill queues, driving up loss and RTT for TCP. UDP applications operating on shared networks need rate-control mechanisms, congestion feedback, or a congestion-controlled protocol layered above UDP—such as RTP with appropriate congestion control or QUIC over UDP.

QUIC uses UDP as its underlying transport yet implements congestion control and loss recovery at the QUIC layer. Therefore, do not equate all UDP traffic with an unresponsive sender.

Some real-time applications tolerate losing some datagrams to keep latency low. However, skipping retransmissions does not mean ignoring congestion control. Applications must still reduce sending rate or adapt quality when the network signals congestion.

## 10. Measuring Inter-Flow Competition with iperf3

`iperf3` can generate TCP streams to measure throughput. Run it in authorized environments and choose a duration long enough to observe both startup and steady state.

On the receiver, start the server:

```bash
iperf3 -s
```

On the sender, measure a single flow:

```bash
iperf3 -c 198.51.100.50 -t 30
```

Measure four parallel flows:

```bash
iperf3 -c 198.51.100.50 -t 30 -P 4
```

Report per-second intervals to watch rate dynamics:

```bash
iperf3 -c 198.51.100.50 -t 30 -i 1
```

`-P 4` spawns four parallel streams within one test. Comparing 1 flow versus 4 flows helps expose per-flow caps or multi-connection interactions, though it is insufficient to judge fairness without independent competing flows.

### 10.1. Two-Group Competition Experiment

A controlled test:

1. Start one flow from host A to the receiver and record throughput.
2. While A's flow is running, start a flow from host B across the same bottleneck.
3. Record per-second throughput for both A and B.
4. Repeat with B opening multiple parallel flows.
5. Measure RTT, retransmissions, loss, and queueing delay concurrently.
6. Repeat multiple times under identical durations and network conditions.

Do not run load tests on production networks without permission. An `iperf3` test can consume substantial bandwidth and disrupt other users.

## 11. Tools for Inspecting Queues and TCP

### 11.1. Linux: ss and nstat

```bash
# Detailed TCP state for sockets
ss -ti

# Aggregate TCP statistics
nstat -az
```

`ss -ti` can expose `cwnd`, RTT, retransmissions, and certain pacing metrics depending on the kernel. `nstat` prints aggregate counters, useful for before/after test comparisons though not broken down per flow.

### 11.2. Linux: tc qdisc

```bash
# Inspect queueing disciplines on interfaces
tc qdisc show

# Inspect counters, drops, and backlog on eth0
tc -s qdisc show dev eth0
```

Fields such as `backlog`, `drops`, `overlimits`, and qdisc stats help determine whether queues are building or dropping packets. Exact names and meanings depend on the active qdisc. Read configuration first; changing a qdisc impacts all traffic traversing that interface.

### 11.3. Wireshark

Useful display filters:

```text
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
ip.dsfield.ecn
tcp.flags.ece == 1
tcp.flags.cwr == 1
```

TCP stream graphs and I/O graphs help compare per-flow rates over time. To assess fairness, filter each stream individually, use identical measurement intervals, and record aggregate throughput. A single-point capture cannot reveal full router queueing unless captured at that device.

### 11.4. Windows

PowerShell can list connections and PIDs:

```powershell
Get-NetTCPConnection |
    Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess
```

Aggregate TCP statistics:

```powershell
netstat -s -p tcp
```

To test throughput and competition, `iperf3` can run on Windows if installed. Wireshark helps inspect individual streams; Performance Monitor helps correlate CPU, network interfaces, and application-level queues.

## 12. Fairness Evaluation Workflow

When determining whether flows share a bottleneck reasonably:

1. **Identify the bottleneck:** find the link or queue operating near capacity.
2. **Define the comparison unit:** flow, host, application, or user; do not mix distinct goals.
3. **Measure per flow:** throughput, RTT, loss, connection count, and active duration.
4. **Record algorithms:** congestion control, pacing, MSS, ECN, and queue policies.
5. **Compute fairness:** apply Jain's index or the corresponding weighted fairness metric.
6. **Check aggregate throughput and latency:** high fairness does not guarantee good performance.
7. **Test one change at a time:** per-flow queueing, AQM, ECN, or connection limits in a test environment.
8. **Re-measure:** hold load conditions constant and compare throughput, RTT, loss, queueing delay, and fairness.

| Observation | Possibility to consider |
|---|---|
| One host opens many flows and captures most bandwidth | Per-flow fairness does not equal per-host fairness |
| Shorter-RTT flow achieves higher speed | Algorithmic RTT bias or differing path conditions |
| Fixed-rate UDP slows down TCP | UDP sender is not reacting to congestion |
| High total throughput yet latency spikes sharply | Deep bottleneck queue or bufferbloat |
| High fairness index yet every flow is slow | Low overall capacity or another unresolved bottleneck |
| FQ-CoDel improves latency yet users remain uneven | Per-flow policy does not satisfy per-user goals |

## 13. Common Misconceptions

- **"TCP automatically ensures every user gets equal bandwidth."** Congestion control regulates individual flows; user-level fairness requires proper classification policies.
- **"One TCP connection equals one user."** An application or user can open many flows.
- **"Flows running the same algorithm always split evenly."** RTT, start times, loss, and queues can produce skew.
- **"Opening more connections always boosts performance for free."** It can grab a larger resource share while raising system overhead.
- **"AQM means fair queueing."** AQM manages queue depth and delay; per-flow queueing schedules service across flows.
- **"ECN removes the need for congestion control."** ECN only signals congestion; senders must still scale back rates.
- **"UDP is always unfair."** Plain UDP has no built-in congestion control, yet applications or higher-layer protocols can implement appropriate controls.
- **"A high Jain index proves the network is healthy."** The index measures evenness, not total throughput, latency, or service quality.

## 14. Key Takeaways

Multiple TCP flows compete at bottlenecks and self-regulate via congestion control. Reno's AIMD fosters a tendency toward balanced sharing when flows have comparable RTTs, algorithms, and conditions. Differing RTTs, parallel connections, and queue policies can skew distribution substantially.

Define clearly whether your fairness target is per-flow, per-host, or per-user. Jain's index measures evenness, yet must be paired with total throughput, RTT, loss, and queueing delay. AQM keeps queues under control; per-flow queueing like FQ-CoDel improves sharing among flows; ECN provides congestion signals without necessarily dropping packets. Plain UDP must self-regulate so it does not starve competing flows. Measuring each flow under identical conditions is the first step toward understanding and improving fairness.