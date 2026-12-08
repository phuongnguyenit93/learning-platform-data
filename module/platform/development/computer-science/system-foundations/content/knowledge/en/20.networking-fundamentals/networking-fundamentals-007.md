# Transmission, Propagation, Processing, and Queuing Delay

When a packet travels from a client to a server, it does not appear at the destination immediately after the application invokes a send call. The packet must be processed at the sender, wait for transmission resources, be placed onto the physical link, propagate across the medium, and continue through intermediary devices. At each router or switch, the packet may wait in a queue before being forwarded.

To analyze that time, computer networking typically divides delay into four components:

- **Transmission delay (serialization delay):** time required to push all bits of the packet onto the link.
- **Propagation delay:** time for a signal to travel across the physical distance from one end of the link to the other.
- **Processing delay:** time a device takes to inspect and decide how to handle the packet.
- **Queuing delay:** time a packet waits before being served on a network resource.

The four components have different causes and mitigation strategies. Increasing bandwidth can reduce transmission delay, yet does not make signals propagate faster in optical fiber. Replacing a router with a faster one can reduce processing delay, yet does not resolve an overloaded queue. Accurate diagnosis requires knowing where the packet is spending its time.

## 1. Timing Model of a Packet

Consider a packet of size \(L\) bits traversing a link from device A to device B. In the basic model, the one-way delay of the packet on the link comprises:

\[
d_{link}=d_{queue}+d_{trans}+d_{prop}+d_{proc}
\]

Where:

- \(d_{queue}\): waiting time in the queue before transmission.
- \(d_{trans}\): serialization time to push all bits onto the link.
- \(d_{prop}\): time for the signal to propagate across the link.
- \(d_{proc}\): time the device takes to process the packet at the point under consideration.

Actual ordering may vary depending on device design. For example, a router may inspect the header before placing the packet into an output queue; some devices use multiple queues and hardware pipelines. The formula is a timing decomposition for analysis, not a claim that every device executes four steps in a single strict sequence.

~~~mermaid
flowchart LR
    A["Packet arrives at device"] --> B["Processing"]
    B --> C["Queuing"]
    C --> D["Transmission"]
    D --> E["Propagation"]
    E --> F["Packet reaches next hop"]
~~~

A path spanning multiple hops repeats processing, waiting, transmission, and propagation. Thus, end-to-end delay is typically the sum of delays across hops, plus time at hosts, proxies, or applications if the measurement scope includes them.

## 2. Transmission Delay – Time to Push Bits Onto the Link

Transmission delay, also called serialization delay, is the time required to push all bits of a packet onto a link.

\[
d_{trans}=\frac{L}{R}
\]

Where:

- \(L\) is the number of bits actually transmitted on the link.
- \(R\) is the link rate in bits per second.
- \(d_{trans}\) is in seconds.

For example, a 1,500-byte packet is placed onto a 100 Mbps link. Assuming 1,500 bytes is the total byte count used in the calculation:

\[
L=1500\times 8=12000\text{ bit}
\]

\[
d_{trans}=\frac{12000}{100\times 10^6}
=0,00012\text{ s}=0,12\text{ ms}
\]

If the same packet travels over a 10 Mbps link:

\[
d_{trans}=\frac{12000}{10\times 10^6}
=0,0012\text{ s}=1,2\text{ ms}
\]

Reducing link speed tenfold increases transmission delay tenfold when packet size remains unchanged.

### Which Bytes Are Counted?

When computing serialization delay, \(L\) must represent the bits actually occupying time on the link. Depending on the measurement point and technology, the size may include:

- Upper-layer payload.
- IP and TCP/UDP headers.
- Link-layer headers and trailers.
- Auxiliary bytes or inter-frame gaps per transmission technology conventions.

If a problem states "a 1,500-byte IP packet," do not automatically add an Ethernet header unless specified. If measuring occupancy time on an Ethernet link, include the frame and relevant overhead according to the measurement convention.

### What Does Transmission Delay Depend On?

For a given packet size, higher link speed yields lower serialization time. For a given speed, larger packets yield higher serialization time.

| Change | Effect on transmission delay |
|---|---|
| Increase bandwidth \(R\) | Decreases \(L/R\). |
| Increase packet size \(L\) | Increases \(L/R\). |
| Split data into many small packets | Total bits and overhead may rise; each individual packet has shorter serialization time. |
| Use data compression | May reduce bits transmitted, at the cost of CPU time to compress/decompress. |

Increasing bandwidth does not necessarily make the entire request much faster. If transmission delay is only 0.1 ms while propagation delay is 40 ms, doubling bandwidth saves only about 0.05 ms on the transmission component.

## 3. Propagation Delay – Time for Signals to Cross Distance

Propagation delay is the time required for a signal to travel from one end of a link to the other. It depends on distance and propagation velocity in the medium:

\[
d_{prop}=\frac{D}{V}
\]

Where:

- \(D\) is physical distance.
- \(V\) is signal propagation speed in the medium.
- \(d_{prop}\) is in seconds.

In optical fiber, propagation speed is approximately \(2\times 10^8\) meters/second, roughly two-thirds the speed of light in a vacuum.

For example, two points 1,000 km apart connected by an optical fiber route with an exact physical length of 1,000 km:

\[
d_{prop}=\frac{1.000.000}{2\times 10^8}
=0,005\text{ s}=5\text{ ms}
\]

This is the one-way propagation delay over the assumed route. Actual cable routes can be longer than geographic straight-line distance because they follow physical infrastructure and routing paths.

### Propagation Delay Differs From Transmission Delay

These two concepts are often confused because both describe time for a packet to cross a link:

| Characteristic | Transmission delay | Propagation delay |
|---|---|---|
| Question | How long to push all bits onto the link? | How long does a bit take to travel the length of the link? |
| Formula | \(L/R\) | \(D/V\) |
| Depends on | Packet size and bandwidth | Distance and medium |
| Increasing bandwidth | Decreases transmission delay | Does not directly reduce propagation delay |
| Increasing distance | Does not directly change serialization time | Increases propagation delay |

Think of a convoy of cars passing through a tollgate: transmission delay is like the time for the entire convoy to pass through the gate; propagation delay is like the time for the first car to drive from the gate to the destination. A wider road lets the convoy pass the gate faster, but it does not shorten the length of the road.

### Why Do High-Speed Fiber Links Still Have Latency?

Optical fiber offers large bandwidth, yet signals still propagate at a finite velocity. An intercontinental link spanning thousands of kilometers can produce tens of milliseconds of propagation delay for RTT, even when the transmission delay of a small packet is only a few microseconds.

Therefore, increasing bandwidth is appropriate when large volumes of data must be transferred; placing compute or caches closer to users is more effective when propagation time must be reduced.

## 4. Processing Delay – Time a Device Takes to Handle a Packet

Processing delay is the time a device requires to receive and process a packet before deciding to forward it, drop it, or place it into the appropriate queue.

On a router, processing tasks may include:

- Checking header structure and packet length.
- Verifying checksums or technology-specific validation fields.
- Looking up the routing table or forwarding table.
- Determining the output interface and next hop.
- Applying ACLs, firewall rules, NAT, or policies.
- Classifying for QoS and selecting a queue.
- Performing encapsulation or decapsulation.

On a host, processing delay can also arise when the kernel handles packets, copies data between buffers, wakes threads, or delivers data to sockets. When measuring application response time, server and dependency processing times may also fall within the measurement.

### Is Processing Delay Constant?

No. It varies according to:

- Device type and forwarding architecture.
- Number of firewall, ACL, or NAT rules.
- Lookup table size and cache hit/miss behavior.
- Encryption, decryption, or deep inspection features.
- CPU load and contention among tasks.
- Packet size and whether the device processes per packet or per byte.

Hardware routers can forward packets in very short times when lookup tables sit in hardware pipelines. If a packet takes a slow path, control-plane CPU processing, or complex inspection, processing delay can grow substantially.

### Processing Delay Differs From Queuing Delay

Processing delay is the time a device spends performing work on a packet. Queuing delay is the time a packet waits for its turn to be processed or transmitted on a busy resource.

For example, a router takes 20 microseconds to look up and classify a packet. If the output link is busy with earlier packets, the new packet may wait an additional 2 milliseconds in the output queue. Then:

- Processing delay: 0.02 ms.
- Queuing delay: 2 ms.

Upgrading router CPU can reduce processing delay, but it will not eliminate the 2 ms wait in the output queue if the cause is a saturated link.

## 5. Queuing Delay – Waiting Time in a Queue

Queuing delay is the time a packet must wait before a network resource can serve it. Queues can reside at:

- Output queues of a switch or router.
- Input queues when multiple streams contend for an output port.
- NIC transmit queues or receive queues.
- Wi-Fi access points when devices contend for airtime.
- Queues inside the kernel, proxies, or network appliances.

If a packet arrives when the resource is idle, queuing delay can be near 0. If many packets arrive in a burst or the average arrival rate approaches the service rate, waiting times can surge sharply.

### Visual Example

Suppose an output link serves packets sequentially. Each packet takes 0.1 ms to transmit. When three packets are ahead of a newly arriving packet (including the one currently being transmitted), the new packet may wait roughly 0.3 ms before starting serialization, excluding propagation delay.

~~~mermaid
sequenceDiagram
    participant Q as Output queue
    participant L as Link
    Q->>L: Packet A (0.1 ms)
    Note over Q,L: Packets B and C are waiting
    Q->>L: Packet B (0.1 ms)
    Q->>L: Packet C (0.1 ms)
    Q->>L: Packet D starts after ~0.3 ms wait
~~~

This is a simplified example with equal-sized packets and no other processing times. In practice, packets vary in size, schedulers may share the link across multiple queues, and service times fluctuate.

### Load and Resource Utilization

Let:

- \(\lambda\): average packet arrival rate, in packets/s.
- \(\mu\): average service rate, in packets/s.
- \(\rho=\lambda/\mu\): resource utilization in a single-server model.

When \(\rho\) is low, the resource has ample idle intervals and queues stay short. As \(\rho\) approaches 1, the resource is nearly always busy; even a small burst can build a sizable queue. If \(\lambda\geq\mu\) over an extended period, an ideal unbounded queue grows without bound.

In real routers, buffers are finite. When full, the device may drop packets, mark congestion, or apply queue management policies. Thus, excessive load increases both queuing delay and packet loss.

## 6. The M/M/1 Queuing Model

M/M/1 is a simple theoretical model for understanding the relationship between arrival rate, service rate, and waiting time. Notation:

- First M: inter-arrival times are assumed exponentially distributed, corresponding to a Poisson arrival stream.
- Second M: service times are assumed exponentially distributed.
- 1: there is one server handling one packet at a time.

The model assumes an infinite FIFO queue, stationary arrival and service rates, and stability condition \(\lambda<\mu\). It is an analytical reasoning model, not an exact representation of every router or Wi-Fi link.

Utilization:

\[
\rho=\frac{\lambda}{\mu},\qquad 0\leq\rho<1
\]

Average service time:

\[
S=\frac{1}{\mu}
\]

Average total time in the system, including waiting and service:

\[
W=\frac{1}{\mu-\lambda}
\]

Average waiting time in the queue, excluding service time:

\[
W_q=\frac{\lambda}{\mu(\mu-\lambda)}
=\frac{\rho}{\mu-\lambda}
\]

### Example: A Resource Serving 1,000 Packets per Second

Suppose:

- \(\mu=1000\) packets/s.
- Average service time \(S=1/1000=0.001\) s = 1 ms.

When arrival rate is 800 packets/s:

\[
\rho=\frac{800}{1000}=0,8
\]

\[
W=\frac{1}{1000-800}=0,005\text{ s}=5\text{ ms}
\]

\[
W_q=5-1=4\text{ ms}
\]

When arrival rate increases to 950 packets/s:

\[
\rho=\frac{950}{1000}=0,95
\]

\[
W=\frac{1}{1000-950}=0,02\text{ s}=20\text{ ms}
\]

\[
W_q=20-1=19\text{ ms}
\]

Arrival rate rose only from 800 to 950 packets/s, yet average queuing wait in the model jumped from 4 ms to 19 ms. This illustrates why latency can escalate rapidly as a link or queue nears saturation.

| Arrival rate \(\lambda\) | Utilization \(\rho\) | Service time \(S\) | Average wait \(W_q\) | Total system time \(W\) |
|---:|---:|---:|---:|---:|
| 500 packets/s | 0.50 | 1 ms | 1 ms | 2 ms |
| 800 packets/s | 0.80 | 1 ms | 4 ms | 5 ms |
| 900 packets/s | 0.90 | 1 ms | 9 ms | 10 ms |
| 950 packets/s | 0.95 | 1 ms | 19 ms | 20 ms |

These figures are expected values under M/M/1. Real network queues have finite buffers, bursts, multiple priority classes, and varying packet sizes; do not use this table to predict the exact latency of a specific router.

## 7. Relationship Between Queuing Delay and Packet Size

In packet-switched networks, an output link typically serves packets sequentially or via a scheduler. Long packets occupy the link longer than short packets because transmission delay \(L/R\) is larger.

On the same 100 Mbps link:

| Packet size | Bits | Transmission delay |
|---:|---:|---:|
| 500 bytes | 4,000 bits | 0.04 ms |
| 1,500 bytes | 12,000 bits | 0.12 ms |
| 9,000 bytes | 72,000 bits | 0.72 ms |

A large packet ahead in the queue forces smaller packets behind it to wait longer. This is a form of head-of-line waiting in a FIFO queue. Schedulers can reorder or share resources across classes, though this also introduces trade-offs in fairness and latency.

### FIFO, Priority, and Weighted Scheduling

- **FIFO:** serves in arrival order. Simple and fair by arrival sequence, though small packets can wait behind large packets.
- **Strict priority:** high-priority queues are served first. Latency for prioritized classes can stay low, while lower classes risk starvation if high-priority traffic is continuous.
- **Weighted fair queuing (WFQ) or weighted schedulers:** share capacity according to weights, helping control fairness and bound waiting times across classes.

QoS does not increase physical bandwidth. It determines how service time is distributed among flows.

## 8. Multi-Hop Delay

A packet traversing multiple routers or switches incurs delay components at each hop. Under a store-and-forward model measured from when the packet begins transmission until its last bit reaches the destination:

\[
d_{end-to-end}
=\sum_{i=1}^{H}
(d_{proc,i}+d_{queue,i}+d_{trans,i}+d_{prop,i})
\]

Where \(H\) is the number of modeled links/hops. Measurement boundaries must be clearly defined so processing delay at the same device is not double-counted and host processing time is not omitted.

### Three-Hop Example

Suppose a 1,500-byte packet traverses three 100 Mbps links. Transmission delay on each link is 0.12 ms. Remaining components are given in the table:

| Hop | Processing | Queuing | Transmission | Propagation | Total |
|---|---:|---:|---:|---:|---:|
| Access switch | 0.02 ms | 0.10 ms | 0.12 ms | 0.01 ms | 0.25 ms |
| Edge router | 0.05 ms | 1.50 ms | 0.12 ms | 0.50 ms | 2.17 ms |
| WAN router | 0.05 ms | 0.20 ms | 0.12 ms | 4.00 ms | 4.37 ms |
| **Total** | **0.12 ms** | **1.80 ms** | **0.36 ms** | **4.51 ms** | **6.79 ms** |

Total one-way delay according to the model is:

\[
0,12+1,80+0,36+4,51=6,79\text{ ms}
\]

In this example, propagation delay is the largest component overall, while the edge router generates the largest queuing delay. Increasing link bandwidth alone leaves the 4.51 ms propagation component virtually unchanged. Reducing load or improving queue management at the edge router can reduce the 1.5 ms queuing component under corresponding conditions.

## 9. Store-and-Forward vs. Cut-Through Switching

Switches can use different approaches to decide when to begin forwarding a frame.

### Store-and-Forward

The switch receives the entire frame into a buffer before inspecting and forwarding it. This allows full frame validation, such as checking the FCS before transmitting out the next port.

In return, the switch must wait to receive the entire frame before beginning transmission on the next link. Across multiple store-and-forward hops, a frame's serialization delay can accumulate at each link.

### Cut-Through

The switch begins forwarding the frame after receiving enough of the header to determine the outgoing port. It does not wait for the entire frame to arrive before starting transmission on the next link.

Cut-through can reduce forwarding latency, particularly for large frames and short paths. However:

- The switch may begin forwarding a frame before knowing whether the trailing CRC/FCS is valid.
- If the outgoing port is slower than the incoming port, the switch still needs buffering and may have to wait.
- Availability, trigger conditions, and actual latency savings depend on the device.

### Comparison

| Characteristic | Store-and-forward | Cut-through |
|---|---|---|
| Forwarding starts | After receiving the entire frame | After receiving enough header |
| FCS check before forward | Can inspect the complete frame | Cannot wait for the trailing FCS before starting |
| Latency for large frames | Typically higher | Potentially lower |
| Buffering | Must store frame before forwarding | Still needs buffering for port-speed mismatches |
| Trade-off | Full frame verification | Lower waiting time, but may forward corrupted frames before detection |

## 10. Pipelining: Single-Packet Latency vs. Multi-Packet Throughput

A common misconception is assuming that if one packet takes 10 ms to cross a path, 100 packets will take 1 second. That holds only in a strictly sequential model with no pipelining and no overlap.

In networks, different packets can simultaneously be on different links. While packet A is propagating on link 2, packet B can already be transmitting on link 1. This is pipelining.

~~~mermaid
sequenceDiagram
    participant H as Host
    participant R as Router
    participant S as Server
    H->>R: Packet 1
    H->>R: Packet 2
    R->>S: Forward packet 1
    H->>R: Packet 3
    R->>S: Forward packet 2
    Note over H,S: Multiple packets can occupy different links concurrently
    R->>S: Forward packet 3
~~~

For a long flow, once the pipeline is filled, throughput is typically limited by the bottleneck link, congestion control, transmission window, and processing speed. Individual packet latency still depends on the time required to traverse the whole path.

Therefore:

- **Latency** answers how long one packet or request takes to complete.
- **Throughput** answers how much data or how many packets are successfully transferred per unit of time.

A path can have high latency yet high throughput if enough data is in flight along the path and it is not constrained by windows or congestion.

## 11. Quick Calculation of Delay Components

The following code snippet is an approximation helper for a single link. It separates serialization and propagation times; processing and queuing delays are passed in from measurements or problem assumptions.

~~~python
def link_delay_ms(
    packet_bytes: int,
    rate_mbps: float,
    distance_km: float,
    processing_ms: float = 0.0,
    queueing_ms: float = 0.0,
    propagation_speed_mps: float = 2e8,
) -> dict[str, float]:
    packet_bits = packet_bytes * 8
    rate_bps = rate_mbps * 1_000_000

    transmission_ms = packet_bits / rate_bps * 1000
    distance_m = distance_km * 1000
    propagation_ms = distance_m / propagation_speed_mps * 1000

    total_ms = (
        processing_ms
        + queueing_ms
        + transmission_ms
        + propagation_ms
    )

    return {
        "processing_ms": processing_ms,
        "queueing_ms": queueing_ms,
        "transmission_ms": transmission_ms,
        "propagation_ms": propagation_ms,
        "total_ms": total_ms,
    }


print(link_delay_ms(
    packet_bytes=1500,
    rate_mbps=100,
    distance_km=1000,
    processing_ms=0.05,
    queueing_ms=0.2,
))
~~~

With the parameters above:

- Transmission delay = 0.12 ms.
- Propagation delay = 5 ms.
- Processing delay = 0.05 ms.
- Queuing delay = 0.2 ms.
- Total = 5.37 ms.

This models a single hypothetical link. When applying to multiple hops, compute each link and device separately, then sum according to the exact measurement boundaries. Do not double-count a component if the start/end measurement points already include it.

## 12. How to Identify the Dominant Component

Do not jump to conclusions from a single ping. Observe the system across multiple conditions and measurement points.

### Signs of Significant Transmission Delay

- Large packets take noticeably longer serialization time than small packets on the same link.
- Increasing bandwidth reduces transfer time for large payloads.
- Link rate or output capacity is markedly low relative to the amount of data being sent.

Suitable measurements: check link speed, frame size, output rate, link occupancy time, and throughput.

### Signs of Dominant Propagation Delay

- RTT stays relatively stable even under low load.
- Physical path is long or crosses WAN/satellite links.
- Increasing bandwidth barely changes RTT.

Suitable measurements: check topology, endpoint locations, cable routes, and measure RTT over multiple times. Traceroute can hint at paths, though it does not give exact physical distances.

### Signs of Elevated Processing Delay

- A specific device shows high handling time.
- CPU, firewall inspection, NAT, or packet processing is overloaded.
- Packets are delayed even when output queues are short.

Suitable measurements: device telemetry, CPU utilization, packet processing counters, proxy/service handling times, and comparing fast path versus slow path.

### Signs of Elevated Queuing Delay

- RTT jumps sharply when heavy load begins.
- Latency drops when load stops.
- Output queue depth or buffer occupancy rises.
- Drops, ECN markings, or retransmissions occur at the same time.

Suitable measurements: queue depth, queuing time, interface utilization, drop counters, ECN marks, and idle latency versus loaded latency.

### Diagnostic Direction Table

| Symptom | Suspected component | Direction to inspect |
|---|---|---|
| Large packets slower on low-speed link | Transmission | Packet size, link rate, bottleneck bandwidth. |
| RTT consistently high matching distance | Propagation | Topology, locations, physical path, baseline RTT. |
| A router or firewall adds delay | Processing | CPU, fast path, ACL/NAT/inspection. |
| RTT spikes sharply as load increases | Queuing | Queue depth, buffers, congestion, scheduler. |
| High throughput yet slow responses | Propagation/processing/queuing | Measure per hop and application handling time. |

## 13. Delay Mitigation Measures by Cause

| Component | Applicable measures | Limitations to keep in mind |
|---|---|---|
| Transmission | Increase bandwidth, reduce payload, compress, optimize packetization | Compression costs CPU; bandwidth does not shorten propagation. |
| Propagation | Place servers/caches closer to clients, choose shorter routes, edge computing | Constrained by physical distance and infrastructure. |
| Processing | Optimize forwarding path, remove redundant rules, increase processing capacity | Faster CPU does not clear queues on another link. |
| Queuing | Reduce load, shaping, AQM, QoS, proper scheduling, add capacity | Prioritizing one class can make other classes wait longer. |

### Reducing Queuing Does Not Mean Eliminating All Buffers

Buffers absorb short bursts and prevent immediate drops. Eliminating buffers completely can increase packet loss when multiple packets arrive concurrently. The goal is managing queues at an appropriate level, avoiding prolonged queue buildup, and enforcing sensible service policies.

### Balancing Latency and Throughput

Some techniques that optimize throughput can increase latency—for example, batching data before sending or holding packets in large buffers. Conversely, shrinking batch sizes can improve response time while increasing per-byte overhead.

Systems must choose targets based on application type: voice/video and gaming are sensitive to latency/jitter; backups and bulk transfers usually prioritize throughput; RPCs may require both low p95/p99 latency and steady throughput.

## 14. Common Misconceptions

- **Transmission and propagation are the same:** transmission depends on bit count and link rate; propagation depends on distance and medium.
- **Increasing bandwidth makes signals travel faster:** bandwidth reduces serialization time, without changing signal propagation velocity in cables.
- **Router packet processing is the entire processing delay:** host, NIC, firewall, proxy, and application time may also be included depending on measurement scope.
- **Queuing delay is packet transmission time:** queuing is waiting time; transmission is link occupancy time to push bits onto the wire.
- **Queuing is always constant:** it varies with load, bursts, schedulers, and packet sizes.
- **A router with a fast CPU cannot have queuing delay:** an output link can still saturate even when CPU processing is very fast.
- **When packets cross multiple hops, every packet waits for the entire previous packet:** pipelining allows multiple packets to coexist on different links.
- **RTT equals twice the propagation delay:** RTT also includes transmission, queuing, and processing, and the return path may differ from the outbound path.
- **M/M/1 accurately predicts every router:** it is a theoretical model with specific assumptions, useful for understanding trends.
- **Larger buffers are always better:** oversized buffers can hold packets too long and drive up latency.
- **QoS increases capacity:** QoS allocates existing capacity according to policy.

## 15. Practice Exercises

### Exercise 1 – Transmission Delay

A 2,000-byte packet is transmitted over a 20 Mbps link. Calculate the transmission delay, ignoring overhead outside the given size.

Hint:

\[
L=2000\times 8=16000\text{ bit}
\]

\[
d_{trans}=\frac{16000}{20\times 10^6}
=0,8\text{ ms}
\]

### Exercise 2 – Propagation Delay

Two routers are 600 km apart along an optical fiber route with a propagation speed of \(2\times10^8\) m/s. Calculate the one-way propagation delay:

\[
d_{prop}=\frac{600.000}{2\times10^8}
=0,003\text{ s}=3\text{ ms}
\]

### Exercise 3 – Total Single-Hop Delay

A packet has:

- Processing delay: 0.04 ms.
- Queuing delay: 0.6 ms.
- Transmission delay: 0.2 ms.
- Propagation delay: 1.5 ms.

Total delay:

\[
d=0,04+0,6+0,2+1,5=2,34\text{ ms}
\]

Queuing delay is the largest component in this example. Optimizing the router CPU affects only 0.04 ms; reducing queuing has greater potential impact.

### Exercise 4 – M/M/1 Queue

A server serves an average of 2,000 packets/s. The arrival rate is 1,800 packets/s. Calculate \(\rho\), \(W\), and \(W_q\):

\[
\rho=\frac{1800}{2000}=0,9
\]

\[
W=\frac{1}{2000-1800}=0,005\text{ s}=5\text{ ms}
\]

\[
W_q=\frac{1800}{2000(2000-1800)}
=0,0045\text{ s}=4,5\text{ ms}
\]

Average service time is 0.5 ms; the remaining time in \(W\) is average waiting time.

### Exercise 5 – Reading a Multi-Hop Path

A path has three hops. Processing delays are 0.03, 0.04, and 0.05 ms respectively. Queuing delays are 0.1, 1.2, and 0.2 ms respectively. Transmission delay per hop is 0.1 ms. Propagation delays are 0.2, 0.8, and 2 ms respectively.

Sum by component:

- Processing: \(0,03+0,04+0,05=0,12\) ms.
- Queuing: \(0,1+1,2+0,2=1,5\) ms.
- Transmission: \(3\times0,1=0,3\) ms.
- Propagation: \(0,2+0,8+2=3\) ms.

Total:

\[
d_{end-to-end}=0,12+1,5+0,3+3=4,92\text{ ms}
\]

The second hop has the largest queuing delay. The third hop contributes the largest propagation delay.

## 16. Latency Analysis Workflow

When investigating a slow application or link, follow this sequence:

1. **Define scope:** measuring one link, one hop, RTT, or total request time.
2. **Clarify units and sizes:** bits/bytes, packets/frames, ms/s; note whether overhead is included.
3. **Measure idle baseline:** capture RTT and baseline processing time to identify near-constant components.
4. **Measure under load:** observe queue depth, latency, throughput, drops, and ECN.
5. **Isolate hops:** use telemetry or measurements at appropriate points; avoid assuming a non-responding traceroute hop is dropping traffic.
6. **Compute transmission:** use actual transmitted size and link rate.
7. **Estimate propagation:** use physical distance/route and medium speed; cross-check against idle RTT.
8. **Measure processing:** inspect handling times at routers, firewalls, proxies, and servers.
9. **Locate queuing:** compare idle latency with loaded latency and inspect queue occupancy.
10. **Test controlled changes:** alter one variable, re-measure the same workload, and verify no other traffic class degrades.

## 17. Self-Check Questions

1. What formula calculates transmission delay? What units do the variables have?
2. Why does propagation delay not decrease when bandwidth increases?
3. How much serialization time does a 1,500-byte frame require on a 100 Mbps link?
4. Approximately what is the one-way propagation delay on a 2,000 km fiber route if signals propagate at \(2\times10^8\) m/s?
5. How do processing delay and queuing delay differ?
6. What queues can exist between a host and a router?
7. Why does queuing delay rise sharply as \(\rho\) approaches 1 in the M/M/1 model?
8. What is the stability condition for M/M/1?
9. Why is M/M/1 only an approximation for real networks?
10. How does store-and-forward differ from cut-through in when forwarding starts?
11. How does pipelining change multi-packet throughput without eliminating per-packet latency?
12. If RTT spikes sharply when load increases, which component should be checked first?
13. If RTT stays consistently high despite large link bandwidth, which factor should be investigated?
14. Why can QoS lower latency for one class while making another class wait longer?

If you can compute \(L/R\) and \(D/V\) separately, distinguish processing time from waiting time, sum delays across hops, and explain the impact of queue utilization, you have the foundation to analyze real-world link latency.

## Conclusion

A packet's delay arises from multiple sources. Transmission delay is the time to put bits onto the link; propagation delay is the time for signals to cross distance; processing delay is the time devices spend handling packets; queuing delay is the time spent waiting for resources. These components repeat across hops and dominate differently depending on packet size, bandwidth, distance, device capability, and network load.

Reducing latency requires identifying the dominant component. Increasing bandwidth directly reduces only serialization; placing services closer to users reduces propagation; optimizing forwarding reduces processing; and controlling congestion and queues reduces queuing. The M/M/1 model clarifies why queues grow rapidly near saturation, while store-and-forward, cut-through, and pipelining explain how devices forward streams of packets. Measuring per hop and under both idle and loaded states turns a vague observation like "the network is slow" into testable hypotheses.
