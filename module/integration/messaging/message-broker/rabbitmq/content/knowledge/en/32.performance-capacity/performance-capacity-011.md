# Identifying CPU, Network, Memory, IOPS, and Consumer Application Bottlenecks

> **Chapter:** Performance and Capacity  
> **Scope:** RabbitMQ AMQP 0-9-1 with Java/Spring AMQP, classic queues, quorum queues, clusters, Linux/containers/Kubernetes, and monitoring. Thresholds, IPs, configurations, and figures in this article are **illustrative examples**, not empirical guarantees or RabbitMQ default limits.

## 1. The Problem: The Queue Is Growing, Yet Where Is the Fault?

An order-processing system uses a three-node RabbitMQ cluster. During a 15-minute peak, producers send ~8,000 messages/second while consumers complete only 5,000 messages/second. `messages_ready` rises continuously. Developers propose adding broker CPU, ops wants more RAM, backend wants more consumers, and infrastructure suspects disk IOPS.

**You cannot pick the right fix from a queue-depth chart alone.** The exact same rising-backlog symptom can stem from:

- A queue leader saturating **one scheduler/CPU core**, even while cluster-wide CPU stays low.
- Slow disk fsync from persistent messages, quorum write-ahead logs, or shared storage.
- Broker **memory/disk alarms** blocking publishers and slowing publisher confirms.
- Network/Load Balancer congestion, high RTT, TCP retransmits, or frequent connection drops.
- Consumers having too few workers, tight DB pools, slow downstream HTTP APIs, or infinite retry loops.
- Prefetch/ACK policies holding messages in `unacked` rather than `ready`.
- The load generator or publisher throttling before traffic even reaches the broker.

**Lesson goal:** establish a repeatable process to **gather evidence → form a hypothesis → run a discriminating test → fix the right bottleneck → re-measure all SLOs**.

You will learn to measure throughput, p95/p99 latency, message flows, CPU, memory, IOPS, network, and business success simultaneously; understand queue-type specifics; and use RabbitMQ CLI, Management API, Prometheus, OS tools, PerfTest, and Spring AMQP instrumentation.

## 2. A Bottleneck Is the Resource Capping Throughput at One Stage

A **bottleneck** is the stage limiting total completion capacity for a defined workload. Whenever one stage runs slower than its predecessor, work piles up or upstream receives backpressure.

```mermaid
flowchart LR
    P["Producer / Outbox"] --> PUB["AMQP publish + confirms"]
    PUB --> EX{{"Exchange / Routing"}}
    EX --> Q[("Queue / Disk / Replication")]
    Q --> C["Consumer + Prefetch"]
    C --> DB["DB / API / Business commit"]
    DB --> ACK["Consumer ACK"]
    ACK -. "ACK to broker" .-> Q
```

Bottlenecks **shift** after every optimization: raising consumer concurrency saturates the DB; upgrading disk IOPS exposes queue leader CPU; adding queue partitions puts heavier load on intra-cluster networking. There is no single universal "RabbitMQ bottleneck".

| User-Visible Symptom | Signatures to Distinguish |
| --- | --- |
| Publishing works, consumption lags | Ready/Unacked rising, low ACK/business success |
| Producer slows down | Rising confirm latency, rising pending confirms, connection blocked, producer network/CPU |
| Choppy message delivery | Delivery/ACK pauses, bursts, connection churn, consumer prefetch |
| High throughput yet bad p99 | Tail latency from disk/GC/downstream/queue waiting |
| Adding nodes yields zero throughput gain | Hot queue leader, client load skew, shared disk/DB bottleneck |
| "No errors logged" yet SLO fails | Wrong measurement units/scope, missing business metrics, timeouts omitted from histograms |

**Define the finish line:** if the SLO counts committed orders/s, `basic.publish` or `basic.deliver` cannot substitute for **business success**. Bottleneck hunting must tie to real completion, not merely broker delivery rates.

## 3. Lock Down Workload, Baseline, and Thresholds Before Investigating

First fix the time window and scope:

1. **Workload:** event types, payload p50/p95/p99, rates and bursts, fanout, queue/exchange counts, queue types, replica counts, TLS, persistent messages.
2. **Producer:** instance/connection/channel counts, confirm mode, outstanding window, batching, outbox/retries.
3. **Consumer:** instance count, `@RabbitListener` concurrency, prefetch, ACK mode, batching, CPU, DB connection pool.
4. **Infrastructure:** RabbitMQ/Erlang versions, node specs, disk class/IOPS, network bandwidth, regions/AZs, vhost, leader placement.
5. **SLOs:** confirmed publishes/s, queue wait p99, processing p99, end-to-end p99, drain time, allowed loss/duplicates, N-1 behavior.

| Signal | Normal State | During Fault (Hypothetical) | Notes |
| --- | ---: | ---: | --- |
| Producer confirmed publishes | 5,000/s | 8,000/s | Producers outpace consumers |
| Queue enqueues | 5,000/s | 8,000/s | Holds only for 1:1 exchange routing |
| Consumer ACKs | 5,000/s | 5,000/s | Consumers appear capacity-capped |
| Ready | ~100 | Grows by 180,000 in 60 s | Bottleneck exists; layer still unknown |
| Unacked | ~200 | 2,000 | Likely near `prefetch × consumers` cap |
| DB p99 | 40 ms | 600 ms | Evidence points downstream |
| Broker avg CPU | 30% | 35% | **Insufficient to rule out** one hot queue replica |

Numbers are illustrative for analysis. Record **timestamps, timezone, run IDs, and recent deployments**; compare charts across identical windows and queues/vhosts. Never compare cluster-wide publish rate against one fanout queue's ACK rate.

### 3.1. Measure Both Rates and States

- **Counter rates:** publishes, deliveries, consumer ACKs, redeliveries, publisher confirms, I/O reads/writes, network bytes.
- **Gauges:** `messages_ready`, `messages_unacknowledged`, consumer count, RAM used, disk free, pending confirms, connection count.
- **Latency distributions:** p50/p95/p99 for confirms, queue waiting, consumer processing, DB queries, and end-to-end.
- **Error signals:** timeouts, NACKs, unroutable returns, memory/disk alarms, reconnects, retries, and DLQs.

Never call `rate()` on `messages_ready` because it is a gauge; never infer "`delivery/s > publish/s` means broker duplication" when fanout, backlog draining, or redelivery exists.

## 4. Quick Bottleneck Identification Table by Evidence

| Suspect | Supporting Evidence Expected Together | Counter-Evidence / Discriminating Test |
| --- | --- | --- |
| Queue leader CPU | One scheduler/core pegged, high queue process reductions/mailbox, peer nodes idle | Shard across multiple queues/leaders and check if throughput climbs |
| Whole-node CPU | `beam.smp` busy across cores, rising run queue, per-node latency climbs | Reduce TLS/connection churn or routing fanout and re-measure |
| Network | NIC near line capacity, retransmits/drops, rising RTT, growing send buffers | Shrink payload or place generator closer to broker; check latency shift |
| RAM | Memory alarm, `mem_used` near watermark, blocked connections; driven by queues/connections/backlog | Inspect `memory_breakdown`, trim load/buffers in lab; confirm alarm clears |
| Disk IOPS/fsync | High `await`/I/O latency, deep disk queues, confirm p99 spikes, rising write/sync time | Change storage IOPS/latency in lab holding workload fixed |
| Consumer/DB | Ready/Unacked climb, low ACKs, consumer timer/DB pool p99 high, broker has headroom | Swap in lightweight sink consumer or scale DB capacity cleanly |
| Publisher/load generator | Producer CPU 100%, confirm window full, broker idle | Add producer host, profile Java/GC, check generator rate caps |
| Retry loop | Huge redeliveries, flat business success, poison messages looping | Add bounded retries/DLQ; verify good-message throughput recovers |
| Routing/topology | High publish-in yet queues stay empty; rising returns/unroutable | Inspect exchanges, bindings, vhosts, mandatory flags |

**A single signal rarely suffices.** Low CPU paired with high `iowait` suggests threads waiting on disk; high network traffic can be a **symptom** of fanout or retries rather than the root bottleneck.

## 5. Collecting Data at the Right Layer Without Overloading Systems

Monitor three layers simultaneously:

| Layer | Appropriate Tools | What to Capture |
| --- | --- | --- |
| OS/VM/container | Node exporter, `top`, `pidstat`, `iostat`, `sar`, `ss`, cgroup metrics, cloud monitoring | CPU user/system/iowait, RSS/cache, disk latency/IOPS, NIC and TCP retransmits |
| RabbitMQ node, queue, and connection | Management UI/API, `rabbitmq-diagnostics`, Prometheus Plugin, `rabbitmq_top` | Message flows, memory/disk alarms, scheduler run queues, memory breakdown, I/O times, queue metrics |
| Java/Spring AMQP + DB | Micrometer/OpenTelemetry, JVM GC, Spring listener metrics, JDBC pool, DB slow-query logs | Confirm p99, in-flight publishes, listener successes/exceptions, processing p99, connection pool waits |

These commands are **read-only** and require suitable broker/host permissions:

```bash
# On a RabbitMQ node, inspect node/cluster/queues quickly.
rabbitmq-diagnostics status
rabbitmq-diagnostics memory_breakdown
rabbitmqctl cluster_status
rabbitmqctl list_queues -p "perf.lab" \
  name type messages_ready messages_unacknowledged consumers

# On a Linux host (tools depend on distro packages).
top
vmstat 1
iostat -xz 1
sar -n DEV 1
ss -s
df -h
```

Never assume minimal containers include `pidstat`, `iostat`, or `sar`. In Kubernetes, rely on host monitoring/Node Exporter and cgroup stats; `kubectl top` hides IOPS and fsync latency. Read metrics where **actual resources live** (node disks or storage provisioner), not just Pod CPU.

### 5.1. Record Metadata for Reproducibility

Every run should capture: cluster/node names, vhost/queues, queue types, replicas, leader placement, payloads, producer/consumer counts, prefetch, confirms, ACK mode, TLS, disk class, target rate, achieved rate, window, and timeout percentage.

Sample across multiple scrape intervals; RabbitMQ recommends moderate Prometheus scrape intervals in production (often 15–30 seconds depending on scale) and warns against aggressively polling every queue/channel via Management API. Overly aggressive monitoring can **create a CPU bottleneck itself**.

## 6. Finding CPU Bottlenecks: Look at Individual Cores, Schedulers, and Hot Queues

A queue replica's **hot processing path is bounded by one CPU core**. On a 16-vCPU node, a single busy queue can max out one scheduler/core while **average node CPU reads only a few percent to tens of percent**. Looking solely at cluster average CPU is a classic mistake.

Common signatures:

- One queue/leader hits a flat publish or delivery ceiling as load climbs.
- One or a few Erlang schedulers run hot; Erlang run queue climbs and the queue process accrues heavy reductions/mailbox depth.
- Peer nodes sit idle; adding consumers to **that same queue** fails to scale throughput.
- Confirm/queue latency rises while disk and network remain unsaturated.
- Adding node CPU does not scale throughput proportionally when one queue replica bounds execution.

### 6.1. Reading OS and BEAM CPU Properly

```bash
# On Linux, replace <BEAM_PID> with the verified beam.smp PID.
ps -eo pid,comm,%cpu,%mem --sort=-%cpu | head
top -H -p <BEAM_PID>

# RabbitMQ: runtime breakdown and top Erlang processes with admin rights.
rabbitmq-diagnostics status
rabbitmq-diagnostics observer
```

`top -H` requires a real numeric PID, not literal `<BEAM_PID>`. `observer` is an interactive diagnostic tool that adds overhead—use briefly and per operational policy.

Distinguish:

- **CPU usage:** `beam.smp` actively burning core cycles on Erlang scheduling, TLS, routing, or GC.
- **Run queue:** runnable Erlang processes waiting for schedulers; correlate with CPU, I/O, and time patterns before drawing conclusions.
- **System `iowait`:** CPU looks idle because processes wait on disk—adding CPUs **will not** fix this.
- **Kubernetes CPU throttling:** containers hitting CPU limits get throttled even when the host node has idle cores; check `container_cpu_cfs_throttled_seconds_total` or version-appropriate cgroup metrics.
- **Connection churn / TLS handshakes:** opening/closing many TCP/TLS connections burns CPU without moving messages.

### 6.2. Experiment to Confirm a Hot-Queue CPU Bottleneck

On a lab cluster, holding payload, persistence, confirms, consumer ACK, and disk constant:

1. Ramp publish rate on one queue from low to high; record confirmed publishes/s, ACKs/s, p99, CPU/schedulers, disk, and NIC.
2. Once throughput plateaus and the queue process runs hot, create **N independent queues** with stable producer routing hashed by `orderId`.
3. Spread queue leaders across nodes and replay the same aggregate traffic.
4. Check whether total throughput rises, p99 drops, and CPU spreads across cores.
5. Verify ordering/partitioning impact; **never** split a production queue into shards without checking global-ordering requirements.

**Candidate remedies:** sharding across multiple queues, balancing leaders, trimming routing/priority overhead, tuning TLS/connection counts, or adopting streams/partitioned streams when use cases match. Adding consumers to a single queue **rarely overcomes a queue-leader core cap**.

## 7. Application CPU Bottlenecks Differ from Broker CPU

A Java producer can saturate CPU on JSON serialization, compression, encryption, GC, or object allocation while broker CPU idles. A consumer can bottleneck on decoding, validation, cryptography, or business logic.

| Observation | Suspect | Test |
| --- | --- | --- |
| Publisher CPU 100%, broker idle, send rate flat | Serialization/GC, sync confirms, or load generator | Java Flight Recorder / async-profiler; check outstanding confirms |
| Listener JVM CPU high, DB fast | Business logic/JSON/crypto, GC | CPU profile, GC pauses, stack traces |
| High GC pause p99, choppy ACK rate | Heap pressure/allocations, oversized batches | GC logs, allocation profiles, listener timers |
| Low CPU yet blocked threads | DB pool, socket/read timeouts, lock contention | Thread dumps, Hikari metrics, downstream spans |
| High broker node CPU, idle apps | RabbitMQ queue leader/replication/routing | Node/queue/scheduler metrics, topology test |

**Never add broker nodes before inspecting consumer JVMs and DB pools.** Systems often crawl downstream while the broker has plenty of headroom.

## 8. Network Bottlenecks: Bytes/s, RTT, Retransmits, and Inter-Node Links

RabbitMQ moves bytes across several network hops:

```mermaid
flowchart LR
    P["Publisher"] -->|"AMQP/TLS ingress"| A["Node A: connection"]
    A -->|"intra-cluster route / replicate"| B["Node B: queue leader"]
    B -->|"replica replication"| C["Node C: follower"]
    B -->|"AMQP delivery/TLS egress"| CON["Consumer"]
```

Networking can bottleneck even with idle broker CPU and disk:

- **Bandwidth:** NICs, cloud egress quotas, pod CNI, overlay/VXLAN, or LB throughput.
- **RTT/packet loss:** severely hits publishers waiting synchronously for confirms, flow control, and low-prefetch consumers.
- **TCP retransmits:** packet loss, NIC errors, bufferbloat, or unstable paths.
- **Multi-hop routing:** producer hits A, leader sits on B, replica on C; fanout/retries amplify traffic.
- **Connection churn:** LB idle timeouts, firewall resets, DNS changes, or heartbeat timeouts.
- **TLS:** handshakes and cipher work consume CPU; TLS does not expand network capacity.

### 8.1. Preliminary Bandwidth Math Without Underestimating True Demand

A `1 Gbit/s` link has a theoretical ceiling of:

```text
1,000,000,000 bits/s / 8 = 125,000,000 bytes/s
                         ≈ 119.21 MiB/s

At 4 KiB payload and 10,000 messages/s:
  Ingress body-only ≈ 39.06 MiB/s
```

That is **body-only**, excluding AMQP framing, TLS/TCP/IP headers, routing fanout, consumer egress, quorum replication, and retransmits. When one NIC handles both ingress and multi-consumer egress, bidirectional load far exceeds 39 MiB/s. Measure actual NIC counters and cloud provider caps.

**Bandwidth-delay product:** at high RTT, filling the pipe requires enough in-flight data. Synchronous per-message confirm waits, tiny consumer prefetch, or small TCP buffers leave throughput low even on wide links.

### 8.2. Collecting Network Metrics

```bash
# Linux host; read-only stats, modifies no network config.
sar -n DEV 1
sar -n TCP,ETCP 1
ip -s link
ss -ti
ss -s

# On broker with admin rights:
rabbitmqctl list_connections name user vhost state peer_host
rabbitmq-diagnostics -s listeners
```

Track TCP `retransmits`, packet drops, NIC errors, RTT, connection resets, interface in/out bytes/s, and broker-blocked connections. Behind a TCP load balancer, measure **both sides of the LB**; passing TCP health checks does not prove end-to-end AMQP throughput.

### 8.3. Test Isolating Network from Broker CPU/Disk

In an authorized environment:

1. Run identical payload/rate between publisher and broker within the same zone, then cross-zone, holding RabbitMQ config and queue type fixed.
2. Measure publish-to-confirm p95/p99, broker CPU, disk wait, and network retransmits.
3. Vary payload size (1 KiB, 8 KiB, 64 KiB) while holding **total bytes/s or msg/s** fixed per test goal.
4. If p99 scales directly with RTT under sync confirms, test a **bounded in-flight confirm window**—never disable confirms.
5. If throughput hugs NIC/egress caps and retransmits climb, fix network segmentation, infra limits, fanout/retries, or placement rather than blindly adding RAM.

Use `iperf3` or `tc netem` **strictly inside authorized, scoped network labs**, as synthetic traffic/packet loss harms co-located services. Never expose Erlang distribution ports to the public internet to "save hops".

## 9. Memory Bottlenecks: Memory Alarms, BEAM RSS, Page Cache, and Leaks

RabbitMQ uses `vm_memory_high_watermark` to protect nodes as memory grows. Per current docs, the default relative threshold is typically **60%** of RAM detected by RabbitMQ. When a **memory alarm** fires, publisher connections across the cluster may be blocked to relieve pressure, spiking confirm latency and pending counts while cutting publish throughput.

**The watermark is not a hard cap:** live usage can overshoot before controls take effect. In Kubernetes/containers, RabbitMQ recommends an **absolute memory threshold** because cgroup/host limit detection does not always reflect usable pod RAM accurately.

### 9.1. Do Not Equate All Memory Metrics

| Concept | Where Measured | Interpretation |
| --- | --- | --- |
| RabbitMQ `mem_used` | Node status / HTTP API / Prometheus | Footprint per RabbitMQ's configured memory calculation strategy |
| `mem_limit` | RabbitMQ | Alarm trigger watermark, **not max physical RAM** |
| `beam.smp` RSS | OS/process metrics | Physical resident memory of the BEAM process |
| Erlang allocator reserved/allocated | Runtime / `memory_breakdown` | Can exceed "currently used" due to allocator fragmentation/caching |
| Kernel page cache | OS/cgroup | Filesystem cache, heavily leveraged by streams |
| Kubernetes memory working set | cgroup/container exporter | Read alongside RSS, page cache, and OOM events |
| Java consumer heap | JVM metrics | Completely separate from RabbitMQ node RAM |
| Outstanding confirms/outbox | Application | Publisher buffers, not visible in broker queue Ready |

A large cache does not prove a memory leak. RabbitMQ streams/quorum/classic v2 rely more heavily on disk/page cache than the outdated mental model "every message lives on the heap". Inspect **`memory_breakdown` and trends** before purging queues or raising watermarks.

### 9.2. Commands to Investigate Memory, Alarms, and Connections

```bash
rabbitmq-diagnostics status
rabbitmq-diagnostics memory_breakdown
rabbitmqctl list_connections name state user vhost

# Linux host: separate RAM from page cache.
free -h
cat /proc/meminfo
vmstat 1
```

Correlate memory growth with changing variables:

- **Connections/channels/queues climbing:** possible topology/client connection leaks, channel leaks, or overly aggressive monitoring polls.
- **Ready/backlog climbing:** producers outpace consumers, raising metadata/buffer use; do not assume full bodies sit on the heap.
- **Unacked climbing:** high prefetch, consumers failing to ACK, channels holding deliveries; broker retains delivery state.
- **Memory climbing steadily with flat traffic/queue counts:** inspect breakdown and process/ETS stats for leaks or allocator behavior.
- **Large reclaimable page cache:** not automatically bad; check memory pressure, PSI, major page faults, and disk I/O during reclamation.
- **Cgroup OOMKill without broker alarm:** verify absolute thresholds, cgroup limits, effective config, and container runtime reporting.

### 9.3. Fix Root Causes Instead of Blindly Raising Watermarks

| Cause | Verified Mitigation |
| --- | --- |
| Persistently slow consumers | Fix DB/API bottlenecks; govern ingress rate, prefetch, concurrency |
| Continuously rising connections/channels | Fix connection pooling/caching, leaks, heartbeats, and reconnects |
| Excessive retained backlog | Align retention/TTL/DLQ, disk capacity, and backpressure with safety contracts |
| Too many queues/metadata | Audit topology, limit dynamic provisioning, consolidate workloads |
| Low cgroup limit | Increase resource requests/limits based on measurements; configure absolute watermark |
| Large publisher buffers/outbox | Bound outstanding confirms, backoff retries, enforce app quotas |

**Never** push `vm_memory_high_watermark` near 100% just to "silence alarms"—that invites OOM kills and turns graceful throttling into crashes. Never discard backlogged messages if business forbids data loss.

## 10. Disk Bottlenecks: IOPS, Bandwidth, `fsync` Latency, and Disk Alarms

Persistent messages, quorum replication, streams, and deep backlogs drive disk load. A disk bottleneck often leaves CPU looking **idle** while processes wait on storage.

Three distinct quantities:

- **IOPS:** read/write operations per second.
- **Disk throughput:** bytes/s read/written; large payloads saturate throughput first.
- **I/O latency/`fsync`:** completion time per read/write/sync; a queue can stall on high p99 `fsync` long before hitting advertised IOPS ceilings.

```text
Two workloads both writing 100 MiB/s of bodies:
  - tiny messages, huge op counts   → easily IOPS-bound
  - large messages, fewer ops       → easily throughput-bound

Either can still bottleneck on p99 fsync or quorum replication.
```

Quorum queues use consensus replication and write-ahead logs; slow disks raise publisher confirm latency. Streams rely on retention, segments, and page cache; measure I/O matching the workload. Low free space fires `disk_free_limit` alarms and **blocks publishing**; plenty of free disk **does not** guarantee spare IOPS.

### 10.1. Observations to Collect

| Source | Metric / Signal | Meaning |
| --- | --- | --- |
| Linux `iostat -xz 1` | `r/s`, `w/s`, `rkB/s`, `wkB/s` | Device IOPS and throughput |
| Linux `iostat` | `r_await`, `w_await`, `aqu-sz` | Disk latency and queue depth |
| Linux `iostat` | `%util` | Rough busyness indicator; **not** conclusive on NVMe/multiqueue |
| Cloud volume | Provisioned IOPS, burst credits, throttling, latency | Storage service caps rather than CPU |
| RabbitMQ node | `disk_free`, `disk_free_limit`, disk alarm | Free capacity exhaustion / resource protection |
| RabbitMQ persister metrics | Read/write/sync ops, bytes, time counters | Broker-reported disk I/O footprint |
| Queue metrics | Ready, Unacked, publish/ACK, quorum state | Which workload generates the I/O |

In Linux, `await` reflects **measured block-device** completion time rather than RabbitMQ's exact p99 `fsync`—averages can mask tails and include queueing. `%util=100` on NVMe/multiqueue devices alone does not prove disk saturation; correlate latency, throughput, IOPS, cloud throttling, and app p99.

### 10.2. Read-Only Node Commands

```bash
iostat -xz 1
df -h
lsblk -o NAME,TYPE,SIZE,ROTA,MOUNTPOINT

rabbitmq-diagnostics status
rabbitmqctl list_queues -p "perf.lab" \
  name type messages_ready messages_unacknowledged
```

In Kubernetes, disks often back PVCs via network block storage; `iostat` inside a container hides underlying backend behavior. Inspect cloud disk latency/IOPS, host Node Exporter, and StorageClass specs.

### 10.3. Experiment to Confirm a Disk Bottleneck

On a test cluster:

1. Run PerfTest with production-like payloads, persistence, confirms, and queue type; record confirm p99, ACKs, throughput, and node disk metrics.
2. Hold total msg/s fixed and sweep payload size to distinguish byte/s limits from IOPS limits.
3. Hold workload fixed and upgrade lab disk IOPS/throughput or volume class to check if p99/throughput improves.
4. For quorum queues, measure **every replica node** and inter-node links, not only the client-facing node.
5. Run long enough to trigger WAL/segment/compaction, page cache behavior, and backlog effects; 15-second tests are too short.

Cutting `fsync` calls by turning off publisher confirms or switching to transient messages boosts benchmarks invalidly when data durability is required. For higher durable throughput, upgrade storage, add queues/leaders, batch safely, and align topology/queue types with RPO.

## 11. Distinguishing Memory Alarms, Disk Alarms, and "Pre-Alarm" Bottlenecks

| State | Publishing | Common Metrics | Conclusion |
| --- | --- | --- | --- |
| Memory alarm active | Publishers may be blocked | `mem_used ≥ mem_limit`, blocked connections | Node self-protection; find RAM pressure source |
| Disk alarm active | Publishers may be blocked | `disk_free ≤ disk_free_limit` | Low disk reserve; not necessarily IOPS saturation |
| Slow disk I/O with ample free disk | Confirms/ACKs/throughput lag | High `w_await`, sync latency, storage throttling | Latency/IOPS bottleneck even with `alarm = false` |
| Hot queue leader CPU | One queue hits ceiling | Hot core/scheduler, high queue process activity | Queue processing limit; extra consumers rarely help |
| Network congestion | Resets / slow confirms | Retransmits, RTT, NIC/LB saturation | Investigate network path and endpoints |
| Slow consumer DB | Publishes stay healthy, backlog builds | High processing p99 and DB pool waits | Fix app/DB rather than adding broker RAM |

RabbitMQ **resource alarms are safety circuit-breakers**, not detectors for **every bottleneck**. A cluster with terrible CPU or disk p99 can show zero alarms. Conversely, a memory alarm can fire from publisher/consumer imbalance without any CPU shortage.

## 12. Consumer Applications: ACK, Prefetch, Concurrency, and DB Pools

The consumer application often limits the pipeline even when RabbitMQ is idle. Correlate per queue/vhost:

- `messages_ready`: messages awaiting dispatch.
- `messages_unacknowledged`: delivered, unacked deliveries.
- `consumers`: active consumer registrations.
- `deliver_get` and `ack`: dispatch and acknowledgement rates.
- `redeliver`: redeliveries (subset of deliveries).
- **Business success/s** and p95/p99 processing duration: application-side.
- Pool waits/active connections, DB query p99, HTTP client retries: downstream.

| Signal | Hypothesis | Test |
| --- | --- | --- |
| Ready rising, `consumers=0` | Listener stopped or wrong connection | Check Spring container, credentials, vhost |
| Ready rising, Unacked ≈ `prefetch × consumers` | Consumers receive full quota yet process/ACK slowly | Inspect DB/API timers, thread dumps, optimize processing |
| Ready ≈ 0, Unacked high, low ACKs | Consumers hold messages too long | Check thread pools, deadlocks, batching/blocking code |
| Ready high, Unacked low, low consumer CPU | Prefetch too small, idle channels, capacity settings | Step prefetch up cleanly and measure ACKs |
| High ACK/s, low business success/s | Early ACK or swallowing errors | Audit transaction boundaries and logging |
| High redeliveries/s, low ACKs | NACK requeue loop, timeouts, reconnects | Inspect retry policies, poison messages, DLQ |
| Adding consumer instances leaves throughput flat | DB pool/API quota/lock contention | Check DB active/idle/wait, downstream queueing |
| Slow confirms alongside low ACKs | Broker resource alarm or shared infra contention | Check CPU/disk/network, alarms, downstream app |

### 12.1. More Threads Do Not Equal More Capacity

Suppose one consumer averages 100 ms/message (including DB work):

```text
One sequential worker ~ 1 / 0.1 = 10 messages/s.
1,000 messages/s target requires 100 concurrent work slots (ideal).

If the DB pool has only 20 connections and each transaction holds one for 100 ms:
  Max DB service capacity ≈ 20 / 0.1 = 200 txn/s
  (before lock contention, network, and overhead).

Scaling listeners to 100 workers will not give 1,000 txn/s;
  DB pool wait time rises and tail latency worsens.
```

This is a preliminary model, not a framework performance guarantee. Measure p99, actual active connections, wait times, and transaction costs on real traffic.

### 12.2. Never Configure Prefetch and ACK by Intuition

In Spring AMQP:

- `AcknowledgeMode.AUTO` means the container sends consumer ACK after the listener succeeds—**not** AMQP no-ack.
- `AcknowledgeMode.MANUAL` requires code to call `basicAck`/`basicNack` on the live channel.
- `AcknowledgeMode.NONE` means the broker expects no ACK.
- `prefetch=100` lets each consumer hold up to 100 unacked deliveries without adding worker threads.
- `defaultRequeueRejected=true` on recurring exceptions creates hot requeue loops; use bounded retries, backoff, DLX/DLQ, and idempotency.

ACKing **before DB commit** prevents broker recovery if the app crashes mid-transaction. Committing DB before losing connection pre-ACK causes RabbitMQ to **redeliver**, requiring idempotent consumers. Altering ACK mode merely to boost throughput risks breaking the data contract.

## 13. Discriminating Test: "Slow Broker" vs. "Slow Consumer"

A decisive experiment **holds workload and topology fixed** and alters one variable:

1. Measure baseline with the real consumer: confirmed publishes/s, ACKs/s, business successes/s, Ready/Unacked, disk/NIC/CPU.
2. In **test**, swap the real consumer for a minimal "sink consumer" that inspects the envelope and ACKs immediately without DB/API calls. **Never** do this on production queues because it skips business side effects.
3. If the queue drains fast and broker metrics stay healthy with the sink, the bottleneck is likely in the consumer/DB.
4. If even the sink misses target rates while broker CPU/disk/network saturate, investigate broker/infrastructure.
5. Re-run the real consumer against scaled DB capacity or a fixed-latency stub to observe ACK/s and p99 shifts.
6. Watch for **misleading shifts**: a fast sink raises ACK rates and may shift the bottleneck from the app onto the broker—keep payload, rate, and failure semantics realistic.

**Note:** a deep backlog with slow ACKs never by itself proves "RabbitMQ is underpowered." The broker delivers and awaits ACKs—it has no visibility into downstream locks or external APIs.

## 14. Prometheus: Picking Metrics at the Right Layer and Scope

RabbitMQ's Prometheus Plugin offers aggregated `/metrics` and selective `/metrics/detailed`. On large clusters, **never** enable per-object metrics for every channel/connection just to debug one bottleneck. Pick targeted families over a synchronized window.

### 14.1. Enabling on a Test Broker

```bash
# Run only on authorized test RabbitMQ / nodes.
rabbitmq-plugins enable rabbitmq_prometheus
rabbitmq-diagnostics -s listeners

# Private metrics endpoint example on default port.
curl --fail --silent --show-error \
  "http://127.0.0.1:15692/metrics/detailed?family=node_coarse_metrics&family=node_metrics&family=node_persister_metrics"
```

Depending on version, add `queue_coarse_metrics` and `queue_delivery_metrics` plus `vhost`/`queue` filters for queue-level data:

```bash
curl --fail --silent --show-error \
  "http://127.0.0.1:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_delivery_metrics&vhost=perf.lab&queue=^orders\\."
```

**Verify URL encoding** for dots, backslashes, and vhosts in your environment, and confirm metrics appear. `/metrics/detailed` exports only requested families. Port `15692` should stay restricted to private monitoring networks or behind TLS/auth—never public.

### 14.2. Documented RabbitMQ Metric Names

| Family | Detailed Metric | Type | Purpose |
| --- | --- | --- | --- |
| `node_coarse_metrics` | `rabbitmq_detailed_process_resident_memory_bytes` | Gauge | RabbitMQ process memory footprint |
| `node_coarse_metrics` | `rabbitmq_detailed_disk_space_available_bytes` | Gauge | Node free disk |
| `node_coarse_metrics` | `rabbitmq_detailed_process_open_fds` | Gauge | Open file descriptors |
| `node_metrics` | `rabbitmq_detailed_resident_memory_limit_bytes` | Gauge | Memory high watermark |
| `node_metrics` | `rabbitmq_detailed_disk_space_available_limit_bytes` | Gauge | Disk free low watermark |
| `node_metrics` | `rabbitmq_detailed_erlang_scheduler_run_queue` | Gauge | Waiting runnable Erlang work |
| `node_persister_metrics` | `rabbitmq_detailed_io_read_ops_total` | Counter | Broker read ops |
| `node_persister_metrics` | `rabbitmq_detailed_io_write_ops_total` | Counter | Broker write ops |
| `node_persister_metrics` | `rabbitmq_detailed_io_write_bytes_total` | Counter | Broker bytes written |
| `node_persister_metrics` | `rabbitmq_detailed_io_sync_ops_total` | Counter | Broker sync ops |
| `node_persister_metrics` | `rabbitmq_detailed_io_write_time_seconds_total` | Counter | Cumulative write duration |
| `node_persister_metrics` | `rabbitmq_detailed_io_sync_time_seconds_total` | Counter | Cumulative sync duration |
| `queue_coarse_metrics` | `rabbitmq_detailed_queue_messages_ready` | Gauge | Waiting messages |
| `queue_coarse_metrics` | `rabbitmq_detailed_queue_messages_unacked` | Gauge | Unacked messages |
| `queue_delivery_metrics` | `rabbitmq_detailed_queue_messages_acked_total` | Counter | Consumer ACKs |
| `queue_delivery_metrics` | `rabbitmq_detailed_queue_messages_redelivered_total` | Counter | Redeliveries |

`connection_coarse_metrics` also provides `rabbitmq_detailed_connection_incoming_bytes_total` and `rabbitmq_detailed_connection_outgoing_bytes_total` for per-connection debugging, though **cardinality is expensive** across all connections. Check OS/node NIC metrics first for bandwidth limits.

### 14.3. Diagnostic PromQL by Node and Queue

**Footprint ratio vs. memory watermark** per `instance`:

```promql
rabbitmq_detailed_process_resident_memory_bytes
/
clamp_min(rabbitmq_detailed_resident_memory_limit_bytes, 1)
```

This is a **ratio**, not OOM probability or % physical RAM; accuracy depends on how RabbitMQ reports RSS/limits. Read alongside `memory alarm` and OS/cgroup metrics.

**Disk free relative to alarm threshold:**

```promql
rabbitmq_detailed_disk_space_available_bytes
/
clamp_min(rabbitmq_detailed_disk_space_available_limit_bytes, 1)
```

Values near or below 1 warrant action. Never treat this ratio as IOPS/latency headroom: a mostly empty disk can still write slowly.

**I/O write operations/s:**

```promql
rate(rabbitmq_detailed_io_write_ops_total[5m])
```

**I/O write bytes/s:**

```promql
rate(rabbitmq_detailed_io_write_bytes_total[5m])
```

**Mean write duration per operation** (seconds/op):

```promql
rate(rabbitmq_detailed_io_write_time_seconds_total[5m])
/
clamp_min(rate(rabbitmq_detailed_io_write_ops_total[5m]), 0.001)
```

**Note:** this is **mean write time from RabbitMQ counters**, not p95/p99 storage-backend `fsync` latency; never use it in place of OS/cloud storage histograms. You can compute a similar ratio from `io_sync_time_seconds_total` and `io_sync_ops_total` after confirming series and matching scopes/labels exist.

**Per-queue backlog:**

```promql
sum by (vhost, queue) (
  rabbitmq_detailed_queue_messages_ready
)
```

**Consumer ACKs/s:**

```promql
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_acked_total[5m])
)
```

**Redeliveries/s:**

```promql
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_redelivered_total[5m])
)
```

**Never mix metric scopes:** node metrics scope by `instance`, whereas queue metrics scope by `vhost` and `queue`. Across multi-node scrapes, verify whether queue metrics export once per leader or duplicate across replicas before running `sum`; never blindly sum cluster-wide metrics exported on every node.

### 14.4. Combining OS/Network Exporters and DB Metrics

RabbitMQ sees only part of the picture. Pair with:

- Node Exporter CPU `node_cpu_seconds_total{mode="iowait"}`, IRQ/system/user/idle, disk I/O times, and network bytes/drops.
- Cgroup/Kubernetes CPU throttling and memory OOM events.
- Cloud volume latency/throughput/IOPS/throttling.
- JVM `jvm_gc_pause_seconds`, JVM CPU, Hikari `hikaricp_connections_pending`, and pool active/idle.
- App counters/histograms: `app_order_processed_total`, `app_order_processing_seconds`, DB transaction time, HTTP client latency.

Exact JVM/Hikari/Micrometer names vary by registry/bindings/Spring Boot version; verify actual names in `/actuator/prometheus` before finalizing dashboards. Standardize `app`/`cluster`/`vhost`/`queue` labels and **never** attach `eventId`, `orderId`, or payloads as metric labels.

## 15. Instrumenting Spring AMQP to Surface Consumer Bottlenecks

RabbitMQ sees `basic.deliver` and `basic.ack`, yet cannot see when DB commits or downstream APIs finish. Use Micrometer to track **business outcomes**, processing latency, and separate failures from wait time.

### 15.1. Baseline Configuration with Explicit ACK and Prefetch

Example `application-perf.yml` against a **lab** RabbitMQ:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: perf.lab
    username: perf-app
    password: ${RABBITMQ_PASSWORD}
    requested-heartbeat: 30s
    connection-timeout: 5s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 50
        concurrency: 4
        max-concurrency: 8
        default-requeue-rejected: false
```

Non-TLS port 5672 is **only for isolated test brokers**. Production needs TLS, proper hostnames, and secure credentials. `default-requeue-rejected=false` rejects without requeueing; without a DLX/DLQ, failed messages drop. Never enable this when business forbids data loss.

### 15.2. Application Instrumentation Avoiding High-Cardinality Labels

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;
import org.springframework.stereotype.Component;

@Component
public class ConsumerWorkMetrics {
    private final MeterRegistry registry;

    public ConsumerWorkMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public long begin() {
        return System.nanoTime();
    }

    public void finish(String result, long startedNanos) {
        registry.counter("app.orders.processed", "result", result)
                .increment();
        Timer.builder("app.orders.processing")
                .tag("result", result)
                .register(registry)
                .record(System.nanoTime() - startedNanos,
                        TimeUnit.NANOSECONDS);
    }
}
```

`result` uses only fixed values like `success`/`failure`. Never tag `orderId`, `eventId`, `correlationId`, or exception messages.

### 15.3. Listener ACKing After Business Transaction

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersConsumer {
    private final OrdersBusinessService service;
    private final ConsumerWorkMetrics metrics;

    public OrdersConsumer(
            OrdersBusinessService service,
            ConsumerWorkMetrics metrics) {
        this.service = service;
        this.metrics = metrics;
    }

    @RabbitListener(queues = "orders.work")
    public void onMessage(String payload) {
        long started = metrics.begin();
        try {
            // Business service must guarantee idempotency
            // and full transaction commit before returning.
            service.processAndCommitIdempotently(payload);
            metrics.finish("success", started);
        } catch (RuntimeException e) {
            metrics.finish("failure", started);
            throw e; // Container applies ACK/NACK/retry policy.
        }
    }
}
```

`OrdersBusinessService` is an **app-defined service**, not a Spring AMQP class. Real implementations parse the envelope, validate schemas/tenants, insert the event ID into an inbox transactionally, and wire retry/DLQ handling.

With Spring `acknowledge-mode=auto`, the container ACKs **once the listener returns cleanly**. If the transaction has not committed by return time, metrics and ACKs lie. Propagate failures or route to DLQ per contract.

**Reading metrics together:**

| Broker ACK/s | App Success/s | App Latency p99 | Interpretation |
| ---: | ---: | ---: | --- |
| High | High | Low | Healthy progress; still watch queue wait and tails |
| High | Low | Low | Broken ACK semantics (ACKing errors) or mismatched metric scope |
| Low | Low | High | Likely app/DB/API bottleneck |
| Low | Low | Low | Missing deliveries/consumers, low prefetch/connections, or empty queue |
| High | High | High | Good throughput, yet tail SLO may be failing |

**Limitation:** definitive proof of business completion requires checking business DB/side effects, not just incrementing an in-code counter. Cross-check trace spans and DB pool metrics.

## 16. Verifying the Publisher Is Not the Bottleneck

Publishers can bottleneck on synchronous confirms, pending windows, serialization, networking, or resource alarms. Measure:

- `publish attempts/s` vs. **broker-confirmed publishes/s**.
- `confirm latency` p50/p95/p99; ACK/NACK/returned.
- `pending confirms` and semaphore/window wait time.
- Producer CPU/GC, outbound bytes, and TCP RTT.
- `connection.blocked` from memory/disk alarms and socket timeouts.

### 16.1. Measuring Confirm Latency Example

```java
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ObservablePublisher {
    private final RabbitTemplate template;
    private final MeterRegistry registry;

    public ObservablePublisher(
            RabbitTemplate template, MeterRegistry registry) {
        this.template = template;
        this.registry = registry;
    }

    public String publish(byte[] body) {
        String eventId = UUID.randomUUID().toString();
        CorrelationData data = new CorrelationData(eventId);
        long started = System.nanoTime();

        data.getFuture().whenComplete((confirm, error) -> {
            registry.timer("app.publish.confirm.duration")
                    .record(System.nanoTime() - started,
                            TimeUnit.NANOSECONDS);
            String result = error != null || confirm == null
                    || !confirm.isAck() ? "failed" :
                    data.getReturned() != null ? "returned" : "ack";
            registry.counter(
                    "app.publish.confirm", "result", result).increment();
        });

        template.convertAndSend(
                "orders.events",
                "orders.created",
                body,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    return message;
                },
                data);
        return eventId;
    }
}
```

**This measures latency only; it is not a complete production publisher:** it lacks synchronous `convertAndSend` exception handling, future timeouts, bounded outstanding confirms, outbox, and retries. Production requires all of these.

Publisher confirm ACK **does not prove consumer success**. `CorrelationData#getReturned()` depends on mandatory/returns to detect unroutable messages. Never "fix" poor throughput by disabling confirms if SLAs require data safety.

## 17. PerfTest: Isolating Broker Performance from Application Load

RabbitMQ **PerfTest** generates rate-bounded AMQP workloads with persistent messages, confirms, consumer QoS, and configurable producers/consumers. It isolates **broker/data paths from business code**, though simple runs may diverge from real production workloads.

Example on an **isolated RabbitMQ lab** where `PERFTEST_URI` points to an authorized endpoint:

```bash
# One producer, one consumer, 2 KiB payload, persistent,
# manual consumer ACK, max 200 unconfirmed publishes.
java -jar perf-test.jar \
  --uri "$PERFTEST_URI" \
  --id "bottleneck-baseline" \
  -x 1 -y 1 -u "perf.bottleneck.001" \
  -s 2048 -f persistent -q 100 -c 200 \
  --rate 1000 -z 180
```

`--rate 1000` applies **per producer**, `-c 200` sets the publisher confirm window, `-q 100` sets consumer prefetch, and `-f persistent` sets delivery mode. To benchmark quorum queues, predeclare the queue type per PerfTest docs and ensure no `PRECONDITION_FAILED` mismatch occurs.

### 17.1. Five Variable-Isolation Experiments

| Experiment | Held Fixed | One Variable Changed | If Throughput Shifts |
| --- | --- | --- | --- |
| Queue CPU bottleneck | Payload, queue type, disk/network | One queue vs. multiple queues/spread leaders | Scaling with queue count points to hot queue |
| Network saturation | Queue, confirms, consumer ACK | RTT/distance or payload bytes/s | Scaling with bytes/RTT points to network |
| Disk pressure | Payload, rate, queue type | Lab volume IOPS/disk class | Confirm p99 drops on faster disk → storage |
| Consumer bottleneck | Broker, queue, arrival rate | Real consumer vs. lightweight sink | Faster sink points to app/DB |
| Prefetch bottleneck | Queue, consumers, DB latency | Prefetch 10/50/200 | Throughput/Unacked/fairness shifts |

Preserve **safety semantics** across comparisons: persistent messages, publisher confirms, ACKs, replica counts, and queue types must stay consistent. Switching to no-ack and disabling confirms boosts numbers merely by **dropping production guarantees**.

### 17.2. When PerfTest and the Real Application Disagree

PerfTest might hit 15,000 msg/s while the Spring app hits only 4,000 business successes/s. Check:

1. Did PerfTest match payload distributions, fanout, TLS, queue type, and persistence/confirms?
2. Did PerfTest use manual consumer ACKs or no-ack?
3. Does the Spring app make DB/API calls and idempotency checks omitted by PerfTest?
4. Does the producer app serialize JSON/Avro, compress, or wait synchronously per confirm?
5. Are DB connection pools, CPU/JVM GC, tracing overhead, or retries capping the app?
6. Did both measure steady-state over equal durations rather than comparing a short burst?
7. Was the quoted number target `--rate` or actual measured throughput?

**Valid conclusion:** PerfTest demonstrates **broker/AMQP path** capability, never end-to-end business SLOs.

## 18. Root-Cause Diagnostic Runbook

When `Ready` climbs or end-to-end p99 breaches SLO, investigate in **lowest-risk order**:

1. **Confirm exact scope:** cluster/node/vhost/queue, exchange, queue type, leader, time window, recent changes.
2. **Separate publishing from processing:** measure confirmed publishes/s, enqueues/s, deliveries/s, ACKs/s, and business successes/s. If publishing lags, inspect producer/broker; if Ready rises with low ACKs, inspect consumers.
3. **Check protection alarms:** memory/disk alarms, blocked connections, and free disk; never push higher load while the broker protects itself.
4. **Inspect CPU:** node/process/scheduler/queue process, container CPU throttling, and load-generator CPU. Is one hot queue pegged or all cores busy?
5. **Inspect I/O:** disk `await`, cloud storage throttling, RabbitMQ sync/write times; does confirm p99 correlate?
6. **Inspect network:** NIC in/out, RTT, retransmits, LB idle timeouts, intra-cluster traffic, and TLS cost.
7. **Inspect consumers:** consumer count, Unacked, `prefetch × consumers`, JVM/GC, DB pool waits, downstream APIs, and retry loops.
8. **Form a falsifiable hypothesis:** e.g., "If the DB pool is the limit, swapping in a lab sink consumer will lift ACK/s sharply without spiking broker resources."
9. **Test safely:** change one variable on a test cluster while preserving message safety and payload/rate; measure p95/p99, timeouts, and loss/duplicates.
10. **Remediate cleanly:** fix the right layer rather than scaling the whole cluster by guesswork.
11. **Re-test peaks and failure modes:** fixing one bottleneck reveals the next; never stop after one smoke check.
12. **Document:** evidence, hypothesis, change, rollback, before/after metrics, run ID, and owner.

```mermaid
flowchart TD
    A["SLO failure or growing backlog"] --> B{"Broker memory/disk alarm active?"}
    B -->|"Yes"| C["Check mem/disk, keep backpressure, protect data"]
    B -->|"No"| D{"Publish confirmed rate meets demand?"}
    D -->|"No"| E["Producer CPU/confirm window; hot queue CPU; disk sync; network"]
    D -->|"Yes"| F{"Consumer ACK and business success low?"}
    F -->|"Yes"| G["Ready/Unacked; prefetch; JVM; DB pool; HTTP API; retries"]
    F -->|"No"| H["Measure queue wait p99, routing, fanout, E2E SLO"]
    C --> I["Run controlled discriminating test"]
    E --> I
    G --> I
    H --> I
    I --> J["Re-measure throughput + p99 + safety"]
```

### 18.1. Interpreting "Hit a Ceiling" Signals

If `publish confirmed/s` stops climbing as `--rate` increases:

- **Maybe CPU:** queue process/scheduler saturated → sharding across queues helps.
- **Maybe disk:** high I/O sync p99 → faster storage / higher IOPS helps.
- **Maybe network:** bytes/s near line rate or high RTT/retransmits → network upgrades or locality help.
- **Maybe producer:** client CPU/GC or confirm window full → scaling client capacity helps.
- **Maybe blocked:** memory/disk alarms protecting the broker → adding load worsens everything.

Back every candidate cause with **supporting metrics** and a **falsifying test**. Never claim "adding CPU fixed it" if you changed storage or queue placement at the same time.

## 19. Practical Case Studies: Same Backlog, Different Causes

### 19.1. Case A — Low Total CPU Yet One Queue Hits a Ceiling

**Hypothetical symptoms:**

- Three-node RabbitMQ cluster, 16 vCPUs each; Node A average CPU ~18%.
- One queue `orders.single` caps out in ACKs/s as publishes rise.
- One Erlang scheduler runs hot; disk latency and network remain unsaturated.
- Raising consumers from 8 to 32 fails to lift ACKs/s.

**Hypothesis:** the queue replica/hot path is hitting a local single-core CPU cap, not cluster capacity.

**Test:** hash `orderId` across 8 lab queues, spread leaders across nodes, and hold rate/payload/safety fixed. Rising throughput and better p99 support the hypothesis.

**Caution:** sharding changes relative order across queues; preserve ordering only per key when explicitly designed. Never split a live production queue without a migration plan.

### 19.2. Case B — Ample CPU Yet Terrible Publisher Confirm p99

**Hypothetical symptoms:**

- Plenty of free disk, `memory alarm = false`.
- Confirm p99 spikes on persistent publishes to quorum queues.
- `iostat` shows elevated `w_await`; cloud volume shows IOPS throttling.
- Disk write/sync counters climb simultaneously.

**Hypothesis:** disk latency/IOPS or storage throttling is limiting, not RAM.

**Test:** in test, keep messages/payloads/queues/replicas identical while changing storage class or provisioned IOPS. Dropping confirm p99 adds evidence. Also measure inter-node networking since quorum replication waits on network too.

**Never fix by:** disabling publisher confirms or switching to non-persistent messages if business requires event preservation.

### 19.3. Case C — Ready Climbs While DB Pool Exhausts Connections

**Hypothetical symptoms:**

- Confirmed publishes/s stay high; broker CPU/disk/network look normal.
- Consumer `Unacked` sits near `prefetch × consumers`, low ACKs.
- `hikaricp_connections_pending` climbs alongside DB query p99 and wait time.
- Raising consumer concurrency increases timeout errors.

**Hypothesis:** the downstream database is the bottleneck, not the broker.

**Test:** a sink consumer **on a test queue** skipping DB calls shoots ACK/s upward; speeding up DB queries or scaling DB capacity safely also improves the real consumer.

**Fix:** optimize queries/indexes/transactions, cap concurrency to prevent pointless queueing, and evaluate contract-safe caching/batching. Never turn on no-ack just to empty the queue.

### 19.4. Case D — RAM Alarm Despite No "CPU Shortage"

**Hypothetical symptoms:**

- Producer hits `connection.blocked`, pending confirms climb.
- RabbitMQ `mem_used` hugs watermark; queue/connection counts grow.
- Memory breakdown shows connections/channels or metadata growing over time.
- Worker/business successes stay below target.

**Hypothesis:** memory pressure stems from connection/channel growth or backlog, causing the broker to block publishes for protection.

**Test:** fix the connection leak or throttle backlog sources in lab; confirm alarms clear and publishers resume. Raising the watermark without fixing the root cause leaves OOM risk intact.

### 19.5. Case E — Inter-Node Networking Is the Bottleneck

**Hypothetical symptoms:**

- Producers connect to Node A while quorum leader and replicas reside on B/C.
- Interface A–B or cross-AZ link nears quota; retransmits/RTT climb.
- Broker CPU/disk stay moderate while confirm p99 rises on large payloads.
- Placing producers closer to leaders/adjusting placement in lab cuts p99.

**Hypothesis:** cross-zone network paths/bandwidth and intra-cluster replication are the limit.

**Test:** hold workload constant, measure per-node NICs and cloud link quotas, and compare latency/success across placements. Never hardcode clients to one static leader IP because leaders move on failover.

## 20. Eight Lab Exercises to Verify Bottlenecks

> **Lab safety:** run only on a **dedicated lab broker/cluster/vhost**. Never test NACK loops, node kills, packet loss, RAM/disk exhaustion, or extreme load against production/shared brokers. Never run `purge_queue`/`delete_queue` to "clean up" when business messages exist.

### Exercise A — Full-Stack Metric Baseline

1. Create queue and exchange in `perf.lab`.
2. Run PerfTest with persistent + confirms + consumer ACK, 2 KiB payload, low rate.
3. Collect confirmed publishes/s, ACKs/s, Ready/Unacked, CPU, disk, NIC, and p99.
4. Record versions, flags, node/queue placement, and timestamps.
5. Verify event/ACK counts match topology (no unintended fanout).

**Pass:** complete app/broker/OS baseline report with accurate units for every metric.

### Exercise B — Hot-Queue CPU vs. Multiple Queues

1. Hold one queue and ramp traffic until throughput plateaus.
2. Measure per-core/scheduler usage, queue leader process, and disk/RTT.
3. Switch to multiple lab queues with leaders spread across nodes.
4. Keep aggregate payload, confirms, ACKs, and traffic identical.
5. Compare throughput/latency and note per-key ordering trade-offs.

**Pass:** distinguish cluster average CPU from single-queue replica core limits.

### Exercise C — Network Bandwidth and RTT

1. Baseline a publisher in the same zone as RabbitMQ.
2. Measure NIC bytes/s and RTT; step payload size upward.
3. Re-run from an **authorized** remote network zone.
4. Watch confirm p99, retransmits, connection resets, and generator CPU.
5. Test a bounded confirm window if the publisher waited synchronously per confirm.

**Pass:** prove or rule out a network bottleneck with evidence.

### Exercise D — Memory Pressure from Connection/Queue Growth

1. On a test broker, safely scale connections or queues within bounds.
2. Monitor `mem_used`, `memory_breakdown`, and OS RSS.
3. Observe memory alarms without driving the broker into OOM.
4. Tear down test connections and watch memory/metrics recover.
5. Distinguish allocator/page cache from leaks.

**Pass:** explain why "raising the watermark" does not fix root causes.

### Exercise E — Disk IOPS and Durable/Quorum Queues

1. Use persistent messages and the required queue type.
2. Measure `iostat`, cloud storage metrics, confirm p99, and RabbitMQ I/O sync times.
3. Compare small payloads/high IOPS vs. large payloads/fewer ops under controlled load.
4. In lab, switch disk class or provisioned IOPS holding workload steady.
5. Run long enough to observe flushes/segments/compaction.

**Pass:** separate free disk space from disk performance and p99 `fsync`.

### Exercise F — Consumer/DB Bottleneck

1. Run a real Spring consumer instrumented for business success and Hikari DB pool metrics.
2. Drive traffic until Ready climbs; capture Unacked and processing p99.
3. In lab, swap in a sink consumer or mock DB.
4. If ACK/s jumps, profile DB waits/CPU/app logic.
5. Set concurrency/prefetch within downstream capacity.

**Pass:** avoid mistaking RabbitMQ backlog for a RabbitMQ CPU bottleneck.

### Exercise G — Retry Loop and Message Safety

1. On a test queue, inject a poison message where the consumer NACK-requeues **for a brief, strictly bounded test window**.
2. Observe deliveries/s, redeliveries/s, and business successes/s.
3. Stop the loop and replace with bounded retries/backoff/DLQ.
4. Compare good-message throughput and resource usage.
5. Verify event IDs prevent duplicate business side effects.

**Pass:** explain why high delivery rate can be a symptom of failure.

### Exercise H — Evidence-Backed Root Cause Report

1. Take one of the five hypothetical cases from Section 19.
2. Document symptoms, metrics, hypothesis, and discriminating test.
3. Apply **one** change and re-benchmark.
4. Report before/after: business success/s, p99, backlog, CPU, disk, NIC, memory alarms, retries.
5. Document limitations, data-safety impact, rollback plan, and owner.

**Pass:** another engineer can reproduce the test without relying on "it feels faster".

## 21. Pre-Optimization Checklist for Production

A performance fix is complete only when every item below is answered:

- [ ] Defined **SLOs**: confirmed publishes/s, business successes/s, p95/p99, loss/duplicate bounds, and backlog drain.
- [ ] Verified exchanges, bindings, vhost, queue types, quorum replicas, leader placement, and routing fanout.
- [ ] Collected producer, broker, consumer, OS, and DB metrics over the **exact same time window**.
- [ ] Distinguished **counters, rates, and gauges**; never confused deliveries with business success.
- [ ] Inspected CPU **per core/scheduler**, not just cluster average CPU.
- [ ] Checked container CPU throttling, JVM/BEAM GC, scheduler run queues, and connection churn.
- [ ] Measured NIC throughput, RTT, retransmits, load balancers, and intra-cluster traffic.
- [ ] Cross-checked `mem_used`, `mem_limit`, cgroup/OS RSS, page cache, and memory alarms.
- [ ] Measured disk latency/IOPS/throughput, sync/write counters, free disk, and disk alarms.
- [ ] Inspected per-queue Ready, Unacked, prefetch, consumers, ACKs/s, and redeliveries/s.
- [ ] Measured DB pool waits, query latency, downstream APIs, app processing p99, and business successes/s.
- [ ] Rejected "optimizations" built on **disabling confirms, enabling no-ack, or purging backlogs** when data loss is forbidden.
- [ ] Ran a **falsifying test** for each hypothesis in isolation while holding other variables fixed.
- [ ] Evaluated the next downstream bottleneck post-change, not just a single throughput bump.
- [ ] Tested baseline, peak, burst, soak, and node/consumer failures per SLO requirements.
- [ ] Archived before/after reports, raw data, timestamps, workload profile, versions, and run IDs.
- [ ] Prepared rollback plan, owner, and data-preservation plan for queue/topology/policy changes.

### 21.1. Right Action per Confirmed Cause

| Confirmed Root Cause | Remediation Direction | Must Re-Measure After Change |
| --- | --- | --- |
| Single-queue CPU hot path | Shard across queues/partitions; balance leaders; consider streams | Ordering, throughput, p99, disk/network |
| Whole-node CPU saturated | Cut connection churn/TLS cost, unnecessary routing, balance load or add CPU | p99, schedulers, node resources |
| Network bandwidth/RTT | Trim unnecessary fanout, optimize locality, expand bandwidth, tune bounded confirm window | Confirm p99, loss/retransmits, network bytes |
| Memory pressure | Fix connection leaks/slow consumers, bound buffers, right-size cgroups/RAM | Alarms, RSS, Ready/Unacked, blocked publishers |
| Disk IOPS/fsync | Provision faster storage, balance queue leaders/replicas, bound backlogs | Confirm p99, I/O latency, disk growth |
| Consumer DB/API | Optimize queries/pools, cap concurrency, batch safely, cache cleanly | Business success/s, p99, DB wait, ACKs |
| Requeue/poison loop | Bounded retries + backoff + DLQ + idempotent consumers | Redeliveries, DLQ, good-message latency |
| Publisher-limited | Optimize serialization, async bounded confirms, cap pending, scale producers cleanly | Actual confirmed rate, client CPU, timeouts |

**Golden rule:** the right fix improves **business success and latency SLOs without weakening data safety**, never merely shrinking one CPU or queue-depth graph.

## 22. Self-Check Questions

1. Why can a cluster at 20% average CPU still bottleneck on a single queue?
2. What characteristic CPU limit constrains a single RabbitMQ queue replica's hot path?
3. Why does adding consumers to one queue often fail to increase throughput?
4. Which evidence separates a queue-leader CPU bottleneck from a disk `fsync` bottleneck?
5. Does high `iowait` mean you should add CPU, or inspect I/O first?
6. When can high `beam.smp` CPU come from connection churn/TLS rather than routing?
7. Why must container CPU throttling be checked even when host CPU has spare headroom?
8. What does 100% publisher JVM CPU alongside an idle broker suggest?
9. How does body-only ingress network traffic differ from total fanout/replication traffic?
10. Why can enlarging payloads at fixed msg/s saturate a NIC?
11. How do RTT and synchronous per-message confirm waits affect throughput?
12. Which signals confirm network congestion beyond raw bytes/s?
13. Why does a passing TCP load-balancer health check not prove healthy message processing?
14. How does a memory alarm differ from a hard RAM cap?
15. What is RabbitMQ's typical default relative memory watermark?
16. Why should containers/Kubernetes generally use an absolute memory watermark?
17. Which memory consumers does `memory_breakdown` help distinguish?
18. Does a large page cache during stream workloads prove a broker memory leak?
19. How can high `messages_unacked` connect consumer behavior to memory pressure?
20. Does 40% free disk prove disk IOPS is unbottlenecked?
21. Do IOPS, byte throughput, `await`, and `fsync` p99 measure the same thing?
22. Why isn't `%util=100` on NVMe sufficient to declare storage saturated?
23. How does a disk alarm differ from a disk IOPS bottleneck?
24. Why measure disks across **all quorum replica nodes**, not just the AMQP-facing node?
25. Which `node_persister_metrics` counters track cumulative write/sync durations?
26. Why is `rate(messages_ready[5m])` an invalid query for queue depth?
27. When should you use `/metrics/detailed` instead of scraping every per-object metric?
28. Why doesn't low consumer ACK/s automatically prove a slow broker?
29. How does Spring `AcknowledgeMode.AUTO` differ from protocol no-ack?
30. With a 20-connection DB pool and 100 ms transactions, can 200 listener threads achieve 2,000 msg/s?
31. Why does ACKing before business commit risk losing events?
32. Why does committing business work before ACK still require idempotent consumers?
33. What does high redelivery/s with flat success/s indicate?
34. What hypothesis does a lab sink consumer confirm or refute?
35. Why can PerfTest achieve higher rates than an application-level load test?
36. Which variables must stay constant when comparing persistent vs. transient or classic vs. quorum?
37. Does a publisher confirm ACK guarantee a consumer committed to the DB?
38. When should you shard queues instead of merely adding RabbitMQ nodes?
39. Why can optimizing disk make CPU or network become the next bottleneck?
40. How should a solid root-cause report present hypothesis, test, evidence, and rollback?

## References

- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Queues: CPU Utilisation and Parallelism](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Runtime Tuning](https://www.rabbitmq.com/docs/runtime)
- [RabbitMQ — Resource Alarms](https://www.rabbitmq.com/docs/alarms)
- [RabbitMQ — Memory Threshold and Limit](https://www.rabbitmq.com/docs/memory)
- [RabbitMQ — Reasoning About Memory Use](https://www.rabbitmq.com/docs/memory-use)
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist)
- [RabbitMQ — Networking](https://www.rabbitmq.com/docs/networking)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — PerfTest](https://perftest.rabbitmq.com/)
- [Spring Boot — AMQP Messaging with RabbitMQ](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring AMQP — Consumer Acknowledgements](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/publisher-confirms-returns.html)
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)