# CPU, NIC, IRQ, and Packet Processing Bottlenecks

TCP/UDP performance does not depend solely on link bandwidth. Every packet passes through multiple steps in the NIC, memory, driver, CPU, and network stack before reaching the application. If any processing stage fails to keep up with incoming packet rates, the system may experience higher latency, drop packets, or fail to reach target throughput even while the physical link still has spare capacity.

When diagnosing, distinguish **bit rate** (bits per second) from **packet rate** (packets per second). A stream of small packets can trigger far more per-packet processing than a stream with the same bit rate using large packets. Therefore, CPU, NIC queues, interrupts, softirqs, caches, and how flows are distributed across cores can all become bottlenecks.

After this lesson, you will be able to:

- Describe the basic packet path across NIC, DMA, ring buffers, IRQs, driver, and network stack.
- Distinguish hard IRQ, softirq, NAPI, and interrupt moderation on Linux.
- Explain RSS, RPS, RFS, XPS, and the role of multiple NIC queues.
- Identify bottlenecks caused by CPU, NIC queues, IRQ imbalance, socket buffers, or the application.
- Read counters and metrics using `ethtool`, `/proc`, `mpstat`, `sar`, `ss`, and Windows tools.
- Evaluate trade-offs between throughput, packet rate, latency, and CPU utilization.
- Build a before/after measurement process when changing NIC or network stack settings.

## 1. Why Can Packet Processing Become Bottlenecked?

### 1.1. Bit Rate Does Not Capture Full Processing Cost

Bit rate measures bits transmitted per second. Packet rate (PPS) measures packets processed per second. At the same bit rate, small packets generate far more packets than large packets, forcing the NIC, driver, and CPU to process more headers, descriptors, metadata, and state transitions.

Simple example for 1 Gbit/s payload:

| Assumed Payload Size | Approximate Packets per Second |
|---:|---:|
| 1,000 bytes | 125,000 PPS |
| 100 bytes | 1,250,000 PPS |
| 64 bytes | 1,953,125 PPS |

These numbers are simply `bit rate / (payload bytes × 8)`, excluding Ethernet/IP/TCP/UDP headers, preambles, inter-frame gaps, and other wire overhead. They illustrate how small packets drive PPS sharply upward.

A system can achieve high throughput with large packets yet hit a CPU limit when processing many small packets. When benchmarking, record throughput, PPS, packet size, and CPU utilization together.

### 1.2. Resources Involved

A packet can consume multiple resource types:

- **NIC:** packet transmit/receive capacity, hardware queue count, descriptor rings, and offload capabilities.
- **DMA and memory:** the NIC reads/writes packet data and descriptors via DMA; memory access and cache locality affect cost.
- **IRQ and CPU:** interrupt handling, driver, NAPI/softirq, routing, firewall, conntrack, and protocol stack.
- **Socket buffers:** hold data waiting for the application to read or awaiting transmission.
- **Application:** parsing, copying, encryption, decryption, logging, database access, and business logic.

The bottleneck can sit at any step. Even if aggregate CPU utilization is below 100%, a single core or single queue may be saturated.

## 2. Receive Packet Path

### 2.1. From NIC to Application

A common receive path on a Linux host can be summarized as:

```text
Network
  |
  v
NIC receives frame
  |
  v
RX descriptor ring / DMA into memory
  |
  v
IRQ or interrupt moderation
  |
  v
Driver / NAPI poll
  |
  v
Linux network stack
  |       (Ethernet -> IP -> TCP/UDP, routing, filtering)
  v
Socket receive queue
  |
  v
Application calls recv()/recvfrom()
```

This model helps locate processing layers. Exact details vary by NIC, driver, kernel, offloads, and socket type.

### 2.2. RX Descriptor Ring and DMA

The driver prepares a queue of receive descriptors (the RX ring). Each descriptor points to memory regions the NIC can use to write packet data or metadata. When a frame arrives, the NIC writes data to memory via DMA and updates descriptor status.

The ring has a finite number of descriptors. If the NIC receives packets faster than the driver/kernel can harvest completed descriptors and replenish new ones, the ring can run out of space. Depending on device, driver, and conditions, packets may be dropped or error/drop counters incremented.

Increasing ring size can help absorb short bursts. It does not make the CPU process faster and does not solve a sustained arrival rate exceeding processing capacity. An overly large ring can also increase memory usage and latency because packets wait longer.

### 2.3. Interrupts and Driver

The NIC must notify the CPU when receive/transmit work needs attention. A basic mechanism raises an interrupt per packet or packet group. Raising too many interrupts at high speed makes the CPU spend substantial time entering and exiting interrupt handlers.

Modern NICs typically support **interrupt moderation/coalescing**: grouping multiple events or waiting briefly before raising an interrupt. This lowers interrupt count at the risk of higher latency since packets wait until the next notification.

### 2.4. NAPI and Softirq on Linux

Linux uses NAPI to combine interrupts with polling. An interrupt generally signals that a queue has data; the driver schedules a NAPI poll and processes a batch of packets within a budget. During polling, the driver may suppress or pause interrupts for that queue to avoid interrupt storms.

Packets continue through the network stack in softirq context or equivalent handling. Network work commonly involves `NET_RX` and `NET_TX` softirqs.

If CPUs spend excessive time in softirqs, applications may starve for CPU even when no single user-space process maxes out a core. When poll budgets are repeatedly exhausted or backlogs grow, latency and drops can increase.

## 3. Transmit Packet Path

### 3.1. From Application to NIC

Conceptual transmit path:

```text
Application send()/sendto()
  |
  v
Socket send buffer
  |
  v
TCP/UDP and IP network stack
  |
  v
Traffic control / qdisc
  |
  v
Driver / TX descriptor ring
  |
  v
DMA and NIC transmits frame
  |
  v
Network
```

TCP also involves segmentation, retransmissions, congestion control, and pacing depending on configuration. UDP carries less transport state, yet still passes through IP, qdisc, driver, and NIC.

### 3.2. TX Ring and Completion

The driver places transmit descriptors onto the TX ring so the NIC reads data via DMA and emits frames. Once the NIC finishes, it updates descriptors or notifies the driver to reclaim resources.

If the application generates packets faster than the NIC/driver can transmit, send queues may grow or send calls may be throttled. If the NIC falls behind, you may see TX queue timeouts, queue stop/wake events, or error counters depending on the driver.

### 3.3. qdisc and Software Queues

Before reaching the driver, Linux can pass packets through a queueing discipline (qdisc). qdiscs provide scheduling, shaping, prioritization, and queue management. A misconfigured qdisc or queue can introduce delay or cap throughput.

When investigating, distinguish whether packets are waiting in sockets, qdisc, driver/NIC rings, or already out on the wire. A large queue can keep throughput looking steady while driving latency up via bufferbloat.

## 4. IRQ, Hardirq, and Softirq

### 4.1. Hard IRQ

**Hard IRQ** is the hardware-triggered interrupt handler context. Handlers should perform brief work: acknowledge the interrupt, capture necessary state, and schedule deferred processing.

Never perform heavy tasks like business-level parsing, synchronous logging, or blocking I/O inside a hard IRQ. Doing so holds the CPU in interrupt context too long and delays handling other events.

### 4.2. Softirq

**Softirq** is Linux's deferred work mechanism for running follow-up tasks after a hard IRQ. Receive and transmit packet processing can run in softirq context. Thus, heavy network load often shows up as high softirq CPU usage.

In `top`, the CPU line may display `hi` (hardware interrupt) and `si` (software interrupt). In `mpstat`, columns such as `%irq` and `%soft` track CPU time spent on these tasks. Exact labels and granularity vary by tool and kernel version.

### 4.3. Interrupt Moderation

Interrupt moderation lets the NIC batch notifications to cut interrupt rates. It can be tuned by packet count, time interval, or adaptive algorithms depending on the NIC/driver.

Key trade-offs:

- More coalescing: lowers interrupt rate and CPU overhead, often improving throughput at high PPS.
- Less coalescing: processes packets sooner, generally lowering latency while raising interrupt overhead.
- Adaptive settings: driver/NIC adjusts coalescing dynamically with load; results depend on hardware.

No single setting suits every workload. Real-time or latency-sensitive trading systems may prioritize low latency; high-throughput servers may prioritize CPU efficiency.

## 5. Multiple Queues and Load Distribution

### 5.1. RSS on the NIC

**Receive Side Scaling (RSS)** enables the NIC to distribute flows across multiple RX queues using a hash of header fields, usually IP addresses and ports. Each queue can be handled by a dedicated CPU/IRQ, exploiting multiple cores.

RSS generally keeps packets belonging to the same flow on the same queue to preserve locality and ordering to an appropriate degree. RSS does not scatter every packet randomly across cores.

If there is only a single TCP flow, RSS can pin that flow to one queue/core; that core can become a bottleneck even while other cores sit idle. With many independent flows, RSS spreads load more effectively.

### 5.2. MSI-X and Per-Queue IRQs

NICs supporting MSI-X can raise multiple interrupt vectors, usually allowing the driver to bind vectors to individual queues or queue groups. This distributes RX/TX processing across multiple CPUs.

If multiple queues map to the same CPU, or IRQ affinity mismatches the NIC's NUMA node, load distribution can become skewed. Inspect actual queue/vector/CPU mappings rather than looking only at total configured queues.

### 5.3. RPS, RFS, and XPS on Linux

Linux provides software-level steering mechanisms:

- **RPS (Receive Packet Steering):** steers received packet processing to other CPUs in software where appropriate.
- **RFS (Receive Flow Steering):** tries to steer a flow's packets to the CPU where the application handling that flow is running, improving cache locality.
- **XPS (Transmit Packet Steering):** selects TX queues based on CPU or flow to distribute the transmit path.

These mechanisms can help balance load or boost cache locality, but can also add cross-CPU overhead, synchronization, and cache misses. Benchmark before enabling or altering masks.

### 5.4. RSS Hashing and Flow Affinity

If every packet of a flow always lands on the same queue, one elephant flow can overload that queue. Adding queues will not speed up a single flow if the hash still maps it to one queue.

Some NICs support RSS hashing over different fields or multiple contexts; capabilities depend on hardware. Do not break flow affinity arbitrarily, as spreading a single flow across CPUs can trigger software reordering overhead.

## 6. NUMA, Cache, and Copy Costs

### 6.1. NIC and CPU on Different NUMA Nodes

Multi-socket servers can have multiple NUMA nodes. A NIC is typically attached close to one specific node. If IRQs, NAPI, and the packet-processing application run on CPUs in a remote node, memory accesses cross the interconnect, increasing latency and hurting cache efficiency.

At high performance, check the NIC's NUMA node, IRQ-handling CPUs, and application CPUs. Keeping processing near memory and the NIC improves locality, though overall load and co-located applications must be considered.

### 6.2. Cache Locality and False Sharing

Each packet carries metadata and descriptors. If multiple cores repeatedly update data sharing the same cache line, cache coherence traffic rises. Shared structures or counters updated from many CPUs can suffer false sharing.

Per-CPU/per-queue counters, batch processing, and clear data ownership reduce contention. This is deep optimization; pursue it only after profiling points to cache or synchronization bottlenecks.

### 6.3. Copies and Zero-Copy

Traditional receive/send paths can require copying data between kernel and user space. Copying consumes CPU and memory bandwidth. Mechanisms such as `sendfile`, `MSG_ZEROCOPY`, `AF_XDP`, or DPDK can eliminate certain copies or bypass parts of the network stack.

Zero-copy does not mean zero copying occurs in every scenario. It can introduce costs for buffer management, memory pinning, completion tracking, and ownership. These approaches fit specialized workloads and demand measurement alongside operational complexity trade-offs.

## 7. Offloads and Their Impact on CPU

### 7.1. Checksum Offload

The NIC can compute or verify IP/TCP/UDP checksums instead of the CPU, cutting per-packet CPU work. When capturing directly on the host, Wireshark sometimes reports invalid checksums because packets are captured before the NIC completes TX checksum offload. Never conclude packets are corrupted solely from host-capture checksum warnings without checking offloads.

### 7.2. TSO, GSO, GRO, and LRO

- **TSO (TCP Segmentation Offload):** NIC splits a large TCP buffer into multiple segments on transmit.
- **GSO (Generic Segmentation Offload):** kernel keeps a large packet in generic form and segments it at an appropriate point.
- **GRO (Generic Receive Offload):** kernel can merge compatible received packets into larger units to reduce processing overhead.
- **LRO (Large Receive Offload):** aggregation in the NIC/driver, depending on device and configuration.

Offloads lower CPU cost per byte or packet, while making packets at capture hooks look different from physical frames on the wire. Host captures may display very large segments or coalesced packets.

### 7.3. UDP Segmentation and Receive Coalescing

Some systems support UDP segmentation offload or corresponding coalescing mechanisms. Availability and capture appearance depend on NIC, kernel, and APIs. Do not assume all UDP datagrams are split/merged like TCP; application datagram boundaries still follow specific API and configuration behavior.

### 7.4. Checking Offloads Before Changing

On Linux:

```bash
ethtool -k eth0
```

This lists enabled/disabled offload features per the driver. You can experiment in test environments, though disabling offloads can spike CPU and slash throughput. Change only with a clear hypothesis, record baseline settings, and re-measure.

## 8. Signs of Different Bottleneck Types

### 8.1. CPU or Softirq Saturation

Possible symptoms:

- One core near 100% while overall CPU still has idle capacity.
- `%soft` or `si` climbs sharply as traffic grows.
- Throughput plateaus despite spare link bandwidth.
- Latency rises and packet drops appear as PPS grows.

What to check: IRQ distribution, queue count, RSS hash, softirqs, CPU affinity, NUMA, and processing costs of firewalls/conntrack/packet filtering.

### 8.2. Overloaded NIC Queue or Ring

Possible symptoms:

- RX missed/no-buffer/drop counters rising.
- One RX queue heavily loaded compared to others.
- Driver reporting ring or queue errors.
- Switch/TAP capture confirms packets arriving while the host fails to deliver them up the stack.

Specific counter names are vendor/driver-defined. Consult NIC documentation and track deltas over time rather than cumulative totals since boot.

### 8.3. IRQ Imbalance

If many NIC IRQs land on one CPU, that core can saturate while other CPUs sit idle. Check `/proc/interrupts`, queue/vector mappings, and affinity. Avoid spreading IRQs blindly; preserve locality with the NIC/NUMA node and application.

### 8.4. Socket Queue or Slow-Reading Application

If the NIC and network stack receive packets fine while the application reads too slowly, the socket receive queue can grow or drop packets. For TCP, the receiver shrinks its advertised window; for UDP, datagrams drop when the queue fills.

What to check: `recv()` call rate, message processing time, application queue depth, `SO_RCVBUF`, CPU, and blocking calls. Increasing socket buffers absorbs bursts but does not fix sustained slow application processing.

### 8.5. TX Bottleneck

If sending is slow, check send queues, qdisc, TX rings, NIC counters, pacing, and packet-processing CPU. TCP throughput may be bounded by `cwnd`/`rwnd`, loss, or RTT instead of the NIC. UDP senders may be constrained by socket buffers, qdisc, or NIC queues.

## 9. Observation Tools on Linux

### 9.1. Interface Counters

```bash
ip -s link show dev eth0
```

Displays interface-level byte, packet, error, and drop counts. Capture two snapshots and compute deltas across the test interval. Interface counters do not reveal full root cause; combine them with detailed driver counters.

### 9.2. NIC Counters and Settings with ethtool

```bash
ethtool -S eth0
ethtool -l eth0
ethtool -x eth0
ethtool -k eth0
ethtool -c eth0
```

General meanings:

- `-S`: detailed driver/NIC statistics, often including per-queue counters.
- `-l`: current channel/queue counts and supported maximums.
- `-x`: RSS indirection table and hash info if supported by NIC/driver.
- `-k`: offload status.
- `-c`: interrupt coalescing settings if supported by device.

Counter names, capabilities, and exact syntax depend on driver and `ethtool` version. Not all devices support every flag.

### 9.3. IRQ and Softirq

```bash
cat /proc/interrupts
cat /proc/softirqs
```

`/proc/interrupts` shows interrupt counts per CPU and device/vector. `/proc/softirqs` shows softirq counts per CPU. Take two readings over a measurement interval to view deltas; cumulative counts since boot do not directly reflect current rates.

### 9.4. Per-Core CPU Monitoring

```bash
mpstat -P ALL 1
```

Watch `%irq`, `%soft`, `%sys`, `%usr`, and idle per CPU. If one core is saturated while others sit idle, inspect queue/IRQ affinity and flow distribution.

### 9.5. Network Softnet and Protocol Counters

```bash
cat /proc/net/softnet_stat
nstat -az
```

`softnet_stat` holds per-CPU internal counters; column layout and meaning depend on kernel version. Certain fields help spot dropped packets or budget exhaustion, though they must be decoded against the running kernel's documentation. `nstat` prints IP/TCP/UDP MIB counters; track deltas and correlate with real load.

### 9.6. Sockets and Queues

```bash
ss -tinm
ss -u -a -m
```

These commands show sockets, queue memory, RTT, retransmissions, and TCP metrics depending on version. They help separate socket/transport issues from NIC issues, though they do not replace driver counters.

## 10. Observation Tools on Windows

### 10.1. Adapter Counters

PowerShell:

```powershell
Get-NetAdapterStatistics
Get-NetAdapter
```

Displays adapter statistics and link state. Counter names and detail depend on the driver.

### 10.2. RSS and Adapter Properties

```powershell
Get-NetAdapterRss
Get-NetAdapterAdvancedProperty
```

`Get-NetAdapterRss` reports Receive Side Scaling status and configuration if supported by the adapter/driver. Advanced properties list features such as interrupt moderation, offloads, or queue settings; not all adapters expose the same property set.

### 10.3. Performance Monitor and DPCs

Performance Monitor provides counter sets for Network Interface, Processor, Interrupts, and DPCs. Monitor:

- Adapter Bytes/sec and Packets/sec.
- Per-core Processor utilization.
- Interrupts/sec and DPCs Queued/sec.
- CPU time spent in DPC/interrupts if counters are available.
- Output queue length and error/drop counters.

If DPCs/interrupts consume heavy CPU, check NIC drivers, RSS, interrupt moderation, and queue distribution. Compare across identical workloads and durations.

### 10.4. Packet Monitor

Windows Packet Monitor (`pktmon`) can capture and trace packets across system networking components. It is useful for locating which component drops packets, though syntax and export capabilities vary by Windows version. Check `pktmon help` on the target host before using in operational workflows.

## 11. Controlled Measurement

### 11.1. Establishing a Baseline

Before modifying RSS, IRQ affinity, ring sizes, or offloads, record:

- NIC model, driver, firmware, link speed, and duplex.
- Kernel/Windows version and driver version.
- Queue/channel counts, RSS mapping, and IRQ affinity.
- Current offload and interrupt moderation settings.
- Per-core CPU utilization, IRQ/softirq, or DPC time.
- Throughput, PPS, p50/p95/p99 latency, and packet loss/drop counters.
- Packet size, flow count, direction, and test duration.

Without a baseline, it is hard to tell whether a configuration change improved performance or merely shifted the bottleneck elsewhere.

### 11.2. Using iperf3 for TCP and UDP

Server:

```bash
iperf3 -s
```

TCP Client:

```bash
iperf3 -c 192.0.2.50 -t 30
```

UDP Client with bounded target rate in a test environment:

```bash
iperf3 -c 192.0.2.50 -u -b 100M -l 1200 -t 30
```

Replace the address and rate with values permitted for your environment. UDP tests can cause packet loss if sent faster than network/receiver capacity; never run heavy load on production networks without approval.

Vary datagram sizes and flow counts to see whether limits lie in PPS, throughput, or a single flow. Measure latency and drops concurrently rather than checking Mbit/s alone.

### 11.3. Analyzing Packet Captures

Capture with:

```bash
sudo tcpdump -ni eth0 -s 0 -w network-load.pcap
```

In Wireshark, examine:

- TCP retransmissions, duplicate ACKs, zero window, and RTT.
- UDP packet rate, payload length, and datagram loss if application sequence IDs exist.
- IP fragmentation and ICMP/PMTU signals.
- Packet timing and burst patterns.

Offloads can make host captures differ from wire frames. When verifying exact wire packets, capture on a TAP/switch mirror or an off-host network point.

### 11.4. Changing One Variable at a Time

A sound experimental workflow:

1. Measure baseline under a fixed workload.
2. Change one factor, such as RSS queue mapping or interrupt moderation.
3. Re-run the exact same workload for the same duration.
4. Compare throughput, PPS, latency, per-core CPU, and drop counters.
5. Repeat runs to rule out random variance.
6. Keep the change only if it improves target metrics without significantly degrading others.

Do not change ring size, RSS, IRQ affinity, and offloads simultaneously; if results shift, root cause becomes impossible to isolate.

## 12. Troubleshooting Paths by Bottleneck Type

| Primary Symptom | Hypothesis to Test | Investigation / Experiment |
|---|---|---|
| One core high softirq/IRQ, others idle | IRQ/queue imbalance or one hot flow | Check RSS, MSI-X vectors, affinity, and flow count. |
| RX missed/no-buffer increasing | NIC RX ring or driver cannot absorb bursts | Check ring size, NAPI budget, queue distribution, and stack drain rate. |
| UDP drops rising, app reading slowly | Socket receive queue or worker queue full | Read socket faster, use policy-bounded queues, measure `SO_RCVBUF`. |
| Low throughput, low CPU, high retransmissions | Loss, RTT, `cwnd`/`rwnd`, or path | Inspect TCP metrics, packet captures, switch/router, and receive window. |
| High PPS causes sharp CPU spike | Per-packet cost or missing batching/offload | Check GRO/TSO/checksum offload, batching, and queue count. |
| Latency rises at high throughput | Interrupt moderation, queuing, or bufferbloat | Check coalescing, qdisc, and queue depths. |
| High DPC/interrupts on Windows | Driver/queue/interrupt processing | Check RSS, driver, adapter properties, and PerfMon. |
| One flow slow despite idle cores | Flow pinned to one queue/core or transport limit | Check RSS hash, `cwnd`/`rwnd`, RTT, and application. |

Do not apply changes from this table mechanically. Each symptom is a hypothesis to test using counters and repeatable measurements.

## 13. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| A 10 Gbit/s link means the CPU can always process 10 Gbit/s | CPU can hit PPS, IRQ, memory, or stack limits before the link saturates. |
| Spare overall CPU means no CPU bottleneck | A single core, IRQ vector, or softirq queue can saturate independently. |
| Increasing RX ring always boosts throughput | Larger rings only absorb bursts better; they do not fix sustained processing shortfalls and can increase latency. |
| Multiple queues always speed up a single flow | RSS typically hashes one flow to one queue for locality; a single flow can stay bounded by one core. |
| More interrupts are always better | Excessive interrupts raise overhead; moderation cuts overhead at the cost of potential latency. |
| Disabling offloads makes captures more accurate and improves performance | Disabling offloads can raise CPU; host captures naturally observe packets before/after offload stages. |
| Raising `SO_RCVBUF` fixes all packet drops | It affects only the socket receive buffer; drops can happen at NIC, driver, softnet, firewall, or app. |
| A high cumulative counter proves an active fault | Inspect deltas over the measurement window and correlate with workload. |
| High throughput means good latency | Queuing can sustain high throughput while raising p95/p99 latency. |
| Host packet captures always match wire frames | Offloads, capture drops, and hook placement can make captures differ from wire reality. |

## 14. Self-Check

**Scenario 1:** Two tests both achieve 1 Gbit/s, but Test A uses large packets and Test B uses very small packets. Why might Test B consume more CPU?

**Hint:** Test B generates far higher PPS, multiplying header, descriptor, queue, and protocol-stack processing operations.

**Scenario 2:** A 16-core machine shows only one core near 100% softirq while receiving traffic. What should you inspect?

**Hint:** Check RX queues, RSS hash/indirection table, MSI-X IRQ mapping, affinity, and whether the workload has a single large flow mapped to one queue.

**Scenario 3:** `ethtool -S` shows RX missed increasing during bursts, yet average throughput meets target. Can you conclude there is no problem?

**Hint:** No. Burst drops can cause packet loss and retransmissions/latency spikes. Check deltas, timestamps, specific queues, and SLA requirements.

**Scenario 4:** After increasing interrupt coalescing, throughput increases but p99 latency worsens. Why?

**Hint:** The NIC batches notifications to lower interrupt overhead, causing packets to wait longer before the CPU processes them. This is the throughput/CPU vs. latency trade-off.

**Scenario 5:** `SO_RCVBUF` was increased, yet UDP packets still drop at the NIC RX counter. What should you check next?

**Hint:** Drops are occurring before the socket queue; inspect RX rings, queue distribution, IRQ/softirq, driver/NIC, and CPU packet-processing capacity.

**Scenario 6:** A server capture shows TCP segments larger than the Ethernet MTU. Can you conclude wire packets exceed MTU?

**Hint:** Not yet. TSO/GSO/GRO/LRO can make host captures show large units before segmentation or after coalescing. Capture at an independent network point to verify wire frames.

## Conclusion

Packet processing bottlenecks can arise in NIC rings, DMA/memory, interrupts, softirq/NAPI, RSS queues, socket buffers, or the application. Small packets drive up PPS and can saturate CPU even before bit rate reaches link speed. Measure per core, per queue, and per counter; separate flow control, congestion, NIC drops, and queue overflows. RSS, IRQ affinity, interrupt moderation, offloads, and ring sizes all carry trade-offs, so change only one factor at a time after establishing a baseline. Combine `ethtool`, `/proc`, `mpstat`, `sar`, `ss`, Windows tools, and packet captures to pinpoint the exact bottleneck before tuning.
