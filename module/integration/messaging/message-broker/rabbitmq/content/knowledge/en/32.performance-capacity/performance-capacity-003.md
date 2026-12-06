# Sizing Disk Capacity by Message Size, Retention, and Replica Count

## Learning Objectives

After this lesson, you will be able to:

1. Estimate how much data RabbitMQ must store from **actual message sizes**, ingress rates, peak backlogs, retention, and the number of resources receiving the same event.
2. Distinguish disk usage across **non-replicated classic queues**, **quorum queues with replicas and Raft WAL**, and **append-only streams with segment-based retention**.
3. Convert **logical capacity** into **per-node physical capacity**, applying accurate replication factors instead of assuming "an N-node cluster means N copies per queue".
4. Model scenarios including **stopped consumers, broker/destination failures, retry/DLX, burst traffic, replica catch-up, compaction, and increased retention**.
5. Set **operational overhead, disk reserves, disk free alarms, and safe fill thresholds** without confusing them with raw payload size.
6. Build a capacity worksheet, compute it in Java, cross-check via RabbitMQ CLI/Prometheus, and calibrate with production operational data.
7. Choose optimization strategies: capping backlogs, shrinking payloads, offloading large files to object storage, picking the right queue type, and verifying integrity with publisher confirms/consumer ACKs.

This lesson belongs to the **Performance and Capacity** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. The module focuses on asynchronous messaging with RabbitMQ, exchanges, queues, bindings, routing, and Java/Spring AMQP; practicing publisher confirms, consumer acknowledgements, retries, DLX, quorum queues, load limits, security, and cluster operations. **Disk capacity sizing is a data and recovery problem:** underestimating inputs can cause the broker to block publishers right in the middle of a traffic spike, even when CPU and RAM still have room.

> **Context:** RabbitMQ 4.x (November 2026). Classic queues in 4.x **do not replicate messages**. Quorum queues have Raft members; streams have replicated logs and retention. The formulas here are **estimation models**, not substitutes for storage measurements on your actual broker version, queue type, message shape, and infrastructure.

## 1. Framing the Problem with Measurable Questions

A prompt like "10 million events per day, how many GB?" is **not enough** to size RabbitMQ disks. At minimum you need:

| Input Group | Symbol | Required Question |
| --- | --- | --- |
| Normal/peak traffic | `λ_avg`, `λ_peak` (messages/s) | How many messages enter **each queue/stream** post-routing? |
| Message size | `S_payload`, `S_props`, `S_effective` (bytes) | What are payload size, headers/properties size, and p95/p99 message sizes? |
| Data retention duration | `T_backlog`, `T_retention` (s) | How long can consumers be down? How many days does a stream retain logs? |
| Queue drain rate | `μ` (messages/s) | How many messages/s can consumers ACK during normal operation and incidents? |
| Replica count | `R_q` | How many **actual replicas** does the queue/stream have, and on which nodes? |
| Routing fan-out | `F` | Is an event routed to one queue or multiple queues/streams? |
| Real disk factor | `K_storage` | How much overhead do WAL, index, segments, snapshots, compaction, and files add? |
| Reserve capacity | `U_target`, `B_reserve` | Target max disk fill of 65–70%? How much free space is needed for recovery? |
| Outages to survive | `T_outage` | Duration of consumer outage, network partition, node/disk loss, or zone loss? |

**Calculate per vhost/queue/stream and sum per node**, rather than taking total app messages/s and multiplying blindly by node count. One event sent to an exchange can go to *multiple queues*; a stream can retain that event for days while a quorum work queue keeps it only until consumer ACK.

### 1.1. Three Quantities That Must Not Be Conflated

~~~mermaid
flowchart TD
    A["Business events/s × bytes/event"] --> B["Logical data ingress"]
    B --> C["Lifetime in each queue/stream"]
    C --> D["Logical live data bytes"]
    D --> E["Actual replica count + resource placement"]
    E --> F["Physical copies across nodes"]
    F --> G["Index/WAL/segments/compaction + reserve"]
    G --> H["Volume capacity to provision per node"]
~~~

- **Logical data:** bytes of messages/records retained per the business contract.
- **Physical data footprint:** actual bytes on volumes due to replicas, logs, metadata, snapshots, compaction, and multiple copies of the same event.
- **Provisioned disk capacity:** volume size to allocate, larger than physical footprint due to disk free watermarks, recovery reserves, growth, and co-located workloads.

Never treat `logical data × replicas` as exact disk usage: classic queues have index/message stores; quorum queues have Raft WAL/segments/snapshots; streams delete by **segment** and keep at least one segment with messages. `K_storage` is a **planning assumption** to calibrate via benchmarks, not a RabbitMQ constant.

## 2. Byte Units: 1 GB Differs from 1 GiB

Cloud platforms, filesystems, and dashboards may display different units:

| Unit | Value in Bytes | Remember |
| --- | ---: | --- |
| 1 KiB | 1,024 | `2^10` bytes |
| 1 MiB | 1,048,576 | `2^20` bytes |
| 1 GiB | 1,073,741,824 | `2^30` bytes |
| 1 GB | 1,000,000,000 | Base-10 |
| 1 TB | 1,000,000,000,000 | Base-10 |

For example, `2 KiB` is **2,048 bytes**, not 2,000 bytes. If a dashboard shows 100 GiB while cloud capacity reports 100 GB, the gap becomes significant at multi-TB scale.

### 2.1. Effective Message Size

An AMQP message typically contains:

~~~text
AMQP message
├── Body (JSON, Avro, Protobuf, ...)
├── Properties (messageId, timestamp, contentType, deliveryMode, ...)
├── Headers (traceparent, correlationId, eventType, ...)
└── RabbitMQ storage structures (index/WAL/segment...)
~~~

Initial definition:

\[
S_{\text{effective}} = S_{\text{payload}} + S_{\text{headers+properties}}
\]

In this lesson, `S_effective` does **not yet** include all internal per-record disk overhead; those are estimated using `K_storage` and separate segment/WAL reserves. When measuring directly, you can replace the model with `disk_delta / number_of_live_messages` for your specific workload.

**How to gather size samples?**

1. Collect the distribution of `body.length` and encoded header/property sizes **after serialization** from test environments or sample traffic, not from Java object heap size.
2. Measure the **weighted average** for bytes/s, and inspect P95/P99/max message sizes for memory, network, and worst-case sizing.
3. If one exchange fans out to 4 queues, count four **logical destinations**; however, the classic shared message store may share certain records on the same vhost/node — do not assume physical usage is always exactly `4 × payload`.
4. Separate small event metadata from messages carrying attachments; a few 1 MiB messages can dominate disk usage even when P50 is 1 KiB.
5. For streams, measure **bytes/record stored in the log**, including metadata/chunks/bloom filters/offset tracking from real measurements.

Example Orders event:

~~~json
{
  "eventId": "evt-1001",
  "eventType": "order.created",
  "occurredAt": "2026-11-28T00:00:00Z",
  "orderId": "ORD-1001",
  "items": [
    {"sku": "SKU-A", "quantity": 2},
    {"sku": "SKU-B", "quantity": 1}
  ]
}
~~~

This body is illustrative only; **never eyeball message sizes**. A real system may add 300–1,000 bytes of trace headers or use different compression/serialization. For transparent estimation, the examples below assume:

~~~text
S_payload            = 2 KiB = 2,048 bytes
S_headers+properties =           256 bytes
S_effective          =         2,304 bytes/message
~~~

## 3. Core Formulas: Write Rate, Backlog, and Retention

For a resource receiving `λ` messages/s, each `S_effective` bytes:

\[
W_{\text{logical}} = \lambda \times S_{\text{effective}}\quad(\text{bytes/s})
\]

If a message lives an average of `T` seconds under nearly steady traffic, live messages are approximately:

\[
N_{\text{live}} \approx \lambda \times T
\]

And logical bytes are approximately:

\[
B_{\text{logical}} \approx \lambda \times T \times S_{\text{effective}}
\]

**Interpret `T` by resource type:**

- Classic/quorum **work queue**: `T` is how long messages remain **uncompleted** in the queue (ready, unacked, delayed/pending dead-lettering depending on type), **not a fixed retention**.
- Stream: `T` corresponds to **age-based retention** or byte cap per policy; records remain after consumers read/ACK.
- Retry/DLX: an event can also reside in **other queues**, so add the byte footprint across every location holding it, not just the main queue.

### 3.1. Work Queue: Backlog Grows When Consumers Are Slow

With `λ_in` messages/s enqueued and `μ_ack` messages/s completed (ACKed):

\[
\Delta N_{\text{backlog}} \approx \max(0,\lambda_{\text{in}}-\mu_{\text{ack}})\times T_{\text{degraded}}
\]

Worst-case total backlog to consider:

\[
N_{\text{peak}} \approx N_{\text{baseline}} + \Delta N_{\text{backlog}} + N_{\text{retry/inflight}}
\]

**Example:** Orders emits 200 events/s, Inventory hits a 90-minute DB outage and ACKs zero events:

~~~text
T_outage             = 90 minutes = 5,400 seconds
λ_in                 = 200 messages/s
μ_ack                = 0 messages/s
Backlog growth       = (200 - 0) × 5,400
                     = 1,080,000 messages
Logical bytes        = 1,080,000 × 2,304
                     = 2,488,320,000 bytes
                     ≈ 2.49 GB ≈ 2.32 GiB
~~~

If consumers still process `μ_ack=120/s` during the incident:

~~~text
Backlog growth = (200 - 120) × 5,400 = 432,000 messages
Logical bytes  = 432,000 × 2,304
               = 995,328,000 bytes ≈ 0.995 GB
~~~

**Do not ignore catch-up:** once the DB recovers, if ingress stays 200/s and consumers process 500/s, net backlog reduction is only `500 − 200 = 300 messages/s`. For 1,080,000 backlogged messages, ideal drain time is `1,080,000 / 300 = 3,600 s` = **60 minutes**, excluding broker/DB limits and retries. If `μ_ack ≤ λ_in`, the backlog will **not shrink**.

### 3.2. Stream: Time-Based Retention

For a stream retaining messages for `T_retention` seconds:

\[
B_{\text{stream,logical}} \approx \lambda\times T_{\text{retention}}\times S_{\text{effective}}
\]

Example at the same 200 events/s with **24-hour** retention:

~~~text
T_retention         = 24 × 3,600 = 86,400 seconds
Records             = 200 × 86,400 = 17,280,000
Logical log bytes   = 17,280,000 × 2,304
                    = 39,813,120,000 bytes
                    ≈ 39.81 GB ≈ 37.08 GiB
~~~

This assumes the stream receives 200 events/s continuously across the 24-hour window; if traffic bursts, integrate bytes over each interval rather than using a single average as an upper bound.

### 3.3. Stream: Byte-Based Retention

RabbitMQ streams support `x-max-age` and `x-max-length-bytes` (or equivalent policies). When both are set, logs are trimmed when either retention condition is exceeded, **by whole segments**.

Steady-state approximation:

\[
B_{\text{stream,logical}} \approx
\min(W_{\text{logical}}\times T_{\text{age}},B_{\text{max-length}})
\]

**Do not interpret `min(...)` as an exact hard disk quota:** RabbitMQ deletes **entire segments**, not individual records, and must keep at least one segment containing messages. The active segment, chunks, indexes, offset tracking, and background cleanup timing cause physical size to exceed the formula. `max-length-bytes` applies to **one logical stream**, not the combined bytes across all three replicas.

Example stream settings:

~~~text
x-max-age             = 7D
x-max-length-bytes    = 50,000,000,000
x-stream-max-segment-size-bytes = 500,000,000 (sample)
~~~

If log generation is equivalent to 15 GB/day, age retention allows 105 GB, so the 50 GB size cap governs. Still, you must reserve space for **segment slack, storage overhead, and replica copies**. Without retention settings, a stream can grow until disk exhaustion; consumer ACKs do not delete records.

## 4. Each RabbitMQ Resource Stores Data Differently

| Characteristic | Classic Queue 4.x | Quorum Queue | Stream |
| --- | --- | --- | --- |
| Model | Non-replicated work queue | Work queue with replicated Raft log | Replicated append-only log |
| On consumer ACK | Message ends logical lifecycle | Message ends logical lifecycle; WAL/segments compact later | Record **still remains** until retention deletes it |
| Default replicas | 1 (non-replicated) | Per queue members; commonly 3 | Per `x-initial-cluster-size`/replica set |
| Storage | Queue index, per-queue/shared message store | WAL, segment files, snapshots, compaction | Log chunks/segments, indexes/filter/offset metadata |
| Consumer-rate dependency | Determines ready/unacked backlog | Determines backlog and log reclaim speed | Does not directly govern retained log bytes |
| Age controls | Message TTL/queue TTL, not equivalent to stream retention | TTL, delivery limit, delayed/retry, DLX | `x-max-age` and `x-max-length-bytes` |
| Must provision for | Peak unacked/ready backlog | Peak backlog × members + compaction/WAL spare | Retention window × replicas + segment spare |

### Classic Queue: Non-Replicated, Still Has Disk Overhead

Classic queues in 4.x use storage v2 with an on-disk index, a per-queue message store for small messages, and a shared message store for large messages. **A classic durable queue stores data only on its owning node**, even inside a three-node cluster. The shared store can optimize space when multiple queues on the same vhost/node reference the same message, but it must not be applied as a universal reduction factor across all topologies.

**Durable + persistent messages** and publisher confirms are critical for data safety, yet there is no cluster replica to recover automatically if **the owning node's disk is lost**.

### Quorum Queue: Raft WAL and Compaction

Quorum queues record operations such as enqueue and ACK in logs; each node has a shared WAL plus segment files per queue member. Unacked message data and uncompacted log entries can occupy **more disk** than `live payload × replicas`.

RabbitMQ 4.3 improved Raft log compaction: it can reclaim segments with no live entries and merge sparse segments via background major compaction, even with out-of-order ACKs. **Disk footprint still does not drop instantaneously** after consumer ACKs; allow headroom for WAL rotation, snapshots, compaction, copy-on-write, replica catch-up, and messages pending at-least-once dead-lettering.

**With large payloads (MiB scale)**, overhead and write amplification can be high. RabbitMQ recommends generous disk headroom and considering sending metadata/URLs to object storage instead of stuffing whole large files into quorum messages.

### Stream: Retention Is a Log Limit, Not "Self-Emptying Queue"

Streams are always durable, retain logs by `max-age`/`max-length-bytes`, and clean up **old segments**. Default stream segment size in current documentation is **500,000,000 bytes** unless configured otherwise; each replica keeps stream files on its member node. Broker-stored offset tracking also consumes space.

Never use `messages_ready` of a work queue to estimate "remaining unstored records" for a stream. A consumer can read the entire stream, yet disk still holds the log until retention triggers.

## 5. From Logical to Physical: Multiply Replicas in the Right Places

For each resource `i`:

\[
B_{\text{replicated},i} \approx B_{\text{logical},i}\times R_i
\]

Raw cluster-wide bytes:

\[
B_{\text{raw,cluster}}\approx
\sum_{i=1}^{n} B_{\text{logical},i}\times R_i
\]

This is **live data bytes scaled by replicas**, before overhead and spare capacity. If an event routes to one quorum work queue and one stream, those are **two independent resources**: compute **both**, then multiply each by its own replication factor.

### 5.1. Do Not Equate RabbitMQ Node Count with Replica Count

| Cluster | Resource | Actual Membership | Replication Factor to Use |
| --- | --- | --- | ---: |
| 3 nodes A/B/C | Classic queue on B | B | 1 |
| 3 nodes A/B/C | Quorum queue on A/B/C | A, B, C | 3 |
| 5 nodes A/B/C/D/E | Quorum queue on A/B/C | A, B, C | 3, **not 5** |
| 5 nodes A/B/C/D/E | Stream only on A/C/E | A, C, E | 3 |
| 3 nodes A/B/C | Stream on A/B/C | A, B, C | 3 |

**Important:** `x-quorum-initial-group-size=3` or `x-initial-cluster-size=3` is a declaration-time request, not proof that all members exist, are healthy, and are in sync. Use actual RabbitMQ state to verify.

~~~bash
# Inspect queue/stream state in the lab vhost:
rabbitmqctl list_queues -p capacity-lab \
  name type messages_ready messages_unacknowledged consumers

rabbitmq-queues quorum_status -p capacity-lab orders.capacity.quorum.q
rabbitmq-streams stream_status -p capacity-lab orders.capacity.stream

# Verify the cluster has the expected nodes:
rabbitmq-diagnostics cluster_status
~~~

If a quorum queue has only **one** member on a single-node cluster, the data belongs to a quorum-typed queue yet **cannot survive a node failure**. Do not multiply by three in a budget simply because the queue name contains `quorum`.

### 5.2. Calculate Per Node, Not Just Cluster Total Divided by N

Suppose there are three RabbitMQ nodes A/B/C:

~~~mermaid
flowchart TB
    EV["Orders events"] --> X{"orders.events.x"}
    X --> QQ[("Quorum queue: 3 members")]
    X --> ST[("Stream: 3 replicas")]
    QQ --> A["Node A<br/>quorum member A"]
    QQ --> B["Node B<br/>quorum member B"]
    QQ --> C["Node C<br/>quorum member C"]
    ST --> A
    ST --> B
    ST --> C
~~~

If every resource has **one replica on every node**, raw data per node is similar. In a cluster with **many** quorum queues/streams, placement can skew: A holds 20 members, B holds 11, C holds 9. Then:

\[
B_{\text{raw,node }j}\approx
\sum_{i:j\in\operatorname{members}(i)}
B_{\text{logical},i}
\]

Dividing `B_cluster / node_count` is wrong whenever resource replicas are unevenly placed. In production sizing, maintain a **member-placement table** listing resource, replica count, node names, byte allocation, and disk I/O rate.

| Resource | Logical Data | Members | Node A Est. | Node B | Node C |
| --- | ---: | --- | ---: | ---: | ---: |
| `orders.work.quorum` | 2.49 GB | A/B/C | 2.49 GB | 2.49 GB | 2.49 GB |
| `orders.events.stream` | 39.81 GB | A/B/C | 39.81 GB | 39.81 GB | 39.81 GB |
| `notifications.classic` | 8 GB | A | 8.00 GB | 0 | 0 |
| **Total raw** | — | — | **50.30 GB** | **42.30 GB** | **42.30 GB** |

Node A hits risk first even though cluster total has spare room. If Node A holds a classic queue, losing Node A will not automatically recover that queue's data from peer nodes via shared metadata alone.

### 5.3. Why Replica Copies Do Not Equal Network Messages

Each publish to an exchange can fan out to multiple queues (routing fan-out), and each queue/stream replicates via its own storage mechanism. Distinguish:

\[
\text{Event fanout copies} \ne \text{Quorum/stream replica copies}
\]

For example, an event routed to **2 quorum queues** (3 members each) and **1 stream** (3 replicas) has a raw upper-bound model of **9 logical copies** of the payload, not 3. Actual disk usage may differ due to shared stores, metadata, WAL, and compression/chunking. Never build a blanket formula like `cluster_nodes × fanout × retention` when each queue has a different retention lifetime.

## 6. Storage Factor, Reserves, and Target Disk Utilization

Per-node disk provisioning formula:

\[
C_{\text{node}}\gtrsim
\max\left(
\frac{B_{\text{raw,node}}\times K_{\text{storage}}}{U_{\text{target}}},
\;B_{\text{raw,node}}\times K_{\text{storage}}+B_{\text{reserve,absolute}}
\right)
\]

Where:

- `B_raw,node`: live data bytes based on actual replica membership.
- `K_storage`: factor measured from real disk footprint, covering index/WAL/snapshots/compaction/segment slack; **1.30** is merely a lab assumption.
- `U_target`: maximum utilization ratio at **peak**; e.g., **0.70** means not exceeding 70%.
- `B_reserve,absolute`: **minimum free space** required for recovery, compaction, OS, or operational goals.

**Do not double-count reserves.** Choosing a 70% target via `B / 0.7` already leaves 30% **unused** space. The `max(...)` checks both the proportional reserve and an absolute floor—do not add another 30% on top and then divide by 0.7.

### 6.1. Overhead Factors Are Assumptions Until Measured

| Component | Why Footprint Can Increase |
| --- | --- |
| Classic queue index/message store | Entry metadata, index segments, unreclaimed shared-store files |
| Quorum WAL/segments | Enqueue/ACK operations, pending log compaction |
| Quorum snapshots/checkpoints | Creating, writing, and replacing snapshots |
| Stream segments/chunks | Segment-level cleanup; active segment not yet eligible by age/size |
| Stream offset/filter metadata | Offset tracking, index, filter files |
| Retry/DLQ | Events living across multiple resources or pending dead-lettering |
| Replication catch-up | New/recovering node/replica copying data |
| Volume backups/snapshots | May require capacity **outside** active broker data |
| Filesystem/data partition | Metadata, log files, and maintenance overhead |

There is no universal factor published by RabbitMQ that holds for every case, such as "quorum always costs 1.25× payload". For small messages, metadata ratio is high; for very large messages, throughput and compaction behave differently; streams have distinct segment slack.

**Practical procedure:** record disk used before a benchmark, inject a representative workload, maintain target retention/backlog and wait for steady state/compaction, then calculate:

\[
K_{\text{measured}}=
\frac{\Delta\text{physical disk used}}
{\Delta\text{logical live payload bytes on this node}}
\]

If numerator and denominator span multiple resources, annotate clearly. Run on the same RabbitMQ release, queue type, storage volume, and traffic distribution for valid numbers. Do not apply a stream's factor to a quorum queue.

### 6.2. Reserving Space for Disk Alarms

RabbitMQ enforces a **disk free alarm**: when free space falls below `disk_free_limit`, the broker **blocks publisher connections** to reduce the risk of running out of disk. The default value can be far too low for production; set a meaningful threshold relative to throughput, disk speed, memory, and operational response time.

Example configuration:

~~~ini
# rabbitmq.conf on lab RabbitMQ; 10 GiB choice is illustrative.
disk_free_limit.absolute = 10GB
~~~

Check the exact size syntax for your RabbitMQ version's config parser (official examples use `1GB` or byte values). When a disk alarm triggers, publishers may be blocked while consumers/monitoring keep running—the broker does not immediately "crash and lose messages".

**Headroom must exceed the watermark.** If a 100 GB data volume already uses 98 GB, a 10 GB `disk_free_limit` immediately triggers an alarm; systems are not designed to "consume all 100 GB". Nor does the disk alarm replace filesystem quotas: under extreme write spikes, disk can fill before the next check cycle.

To choose a realistic reserve:

1. Determine peak write bytes/s **per node**, including replication, compaction, and co-located workloads.
2. Choose a response window long enough for on-call to expand volumes, throttle ingress, or restore consumers.
3. Calculate potential disk growth over that window plus WAL/segment/snapshot/catch-up overhead.
4. Set `disk_free_limit` so publishers block before safe space is exhausted.
5. Configure **earlier alerts** ahead of RabbitMQ's threshold: e.g., free < 25%, or predicted free disk hitting the watermark within 60 minutes.

### 6.3. Size I/O Throughput Too, Not Just Capacity

With logical ingress `λ×S` and replication factor `R`:

\[
\text{Replicated input bytes/s}\approx
\lambda\times S_{\text{effective}}\times R
\]

This is an **estimate of payload bytes written across replicas**, not exact disk I/O bytes: WAL, indexes, compaction, replication protocol, fsync, OS page cache, batching, and readers add read/write amplification.

For 200 messages/s, 2,304 bytes/message, 3 replicas:

~~~text
One resource:
200 × 2,304 × 3 = 1,382,400 B/s ≈ 1.38 MB/s (raw replicated payload)

Two independent resources, quorum + stream:
2 × 1,382,400 = 2,764,800 B/s ≈ 2.76 MB/s cluster-wide
~~~

Storage must have adequate **IOPS, throughput, latency, and capacity**. SSD/NVMe generally fits write-heavy quorum/stream workloads better, yet always benchmark with real confirms, queue counts, message sizes, and replication before finalizing volume specs.

## 7. Complete Case Study: 90-Minute Quorum Backlog + 24-Hour Stream Retention

An e-commerce system routes each `order.created` event to **two separate destinations**:

- `orders.work.quorum.q`: critical Inventory work queue; designed to survive **90 minutes** of DB/consumer outage, replica count **3**.
- `orders.events.stream`: Analytics replays events for **24 hours**, replica count **3**; consumer reads do not delete records from the log.

Assume both have **exactly three members across three RabbitMQ nodes A/B/C**, and each node holds one member of each resource.

### 7.1. Assumption Set for Reproducibility

| Variable | Value | Source / Meaning |
| --- | ---: | --- |
| Ingress to **each** resource | 200 messages/s | Same event fanned out by exchange to quorum + stream |
| Average body | 2,048 B | 2 KiB after serialization |
| Average headers/properties | 256 B | Measured or lab assumption |
| Effective average | **2,304 B** | Payload + app metadata |
| Max quorum backlog | **5,400 s** | 90-minute DB/consumer outage |
| Quorum members | **3** | A/B/C |
| Stream retention | **86,400 s** | 24 hours |
| Stream replicas | **3** | A/B/C |
| Assumed `K_storage` | **1.30** | Internal WAL/index/segments/compaction/spare (must be re-measured) |
| `U_target` | **70%** | Peak disk volume utilization |
| Placement | Balanced | Each resource has one member on each node |

~~~mermaid
flowchart LR
    P["Orders Publisher<br/>200 events/s"] --> X{"orders.events.x"}
    X --> QQ[("orders.work.quorum.q<br/>90-minute backlog")]
    X --> ST[("orders.events.stream<br/>24-hour retention")]
    QQ --> Q3["3 × replicated members<br/>A/B/C"]
    ST --> S3["3 × replicated log<br/>A/B/C"]
~~~

### 7.2. Step 1 — Compute Message/Record Counts and Logical Bytes

**Quorum queue during incident:**

~~~text
N_quorum_peak = 200 × 5,400 = 1,080,000 messages
B_quorum_logic = 1,080,000 × 2,304 = 2,488,320,000 B
               = 2.48832 GB ≈ 2.3175 GiB
~~~

**Stream with 24-hour retention:**

~~~text
N_stream = 200 × 86,400 = 17,280,000 records
B_stream_logic = 17,280,000 × 2,304 = 39,813,120,000 B
               = 39.81312 GB ≈ 37.08 GiB
~~~

**Combined logical live data across both resources:**

~~~text
B_logic_total = 2,488,320,000 + 39,813,120,000
              = 42,301,440,000 B = 42.30144 GB
~~~

### 7.3. Step 2 — Multiply by Each Resource's Replica Count

~~~text
Quorum physical raw  = 2,488,320,000 × 3
                     = 7,464,960,000 B ≈ 7.46 GB
Stream physical raw  = 39,813,120,000 × 3
                     = 119,439,360,000 B ≈ 119.44 GB

Cluster physical raw = 126,904,320,000 B ≈ 126.90 GB
Raw per node         = 42,301,440,000 B ≈ 42.30 GB
~~~

If the stream were configured with only **two replicas**, you would use `R_stream=2` rather than multiplying by three cluster nodes. However, two members cannot lose one member and retain majority under quorum rules, so that is not a sensible way to trim capacity if HA SLOs require surviving a node loss.

### 7.4. Step 3 — Add Overhead and Provisioning Target

~~~text
Raw per node               = 42.30144 GB
Operational footprint      = 42.30144 × 1.30
                           = 54.991872 GB/node

Required provisioned disk  = 54.991872 / 0.70
                           ≈ 78.56 GB/node
~~~

**Initial estimate:** allocate at least roughly **80 GB usable data volume per node** under these assumptions; in practice consider **100 GB/node or more** to allow room for OS/logs, growth, compaction/catch-up, volume snapshots, and recovery SLAs. `80 GB` is a model output, **not a universal production recommendation**.

| Item | Per Node | 3 Nodes |
| --- | ---: | ---: |
| Quorum raw live data | 2.49 GB | 7.46 GB |
| Stream raw live data | 39.81 GB | 119.44 GB |
| Total raw | **42.30 GB** | **126.90 GB** |
| After `K_storage=1.30` | **54.99 GB** | **164.98 GB** |
| Capacity at 70% target | **78.56 GB** | **235.68 GB** |
| Suggested lab trial volume | **100 GB/node** | **300 GB total provisioned** |

With a **100 GB/node** data volume, a 54.99 GB footprint consumes about **55%** of disk before any unmodeled workloads. The remaining ~45 GB is operational and growth headroom; **do not** treat all of it as free space to burn down to 0.

### 7.5. When Does This Result Break Down?

Recompute the model if:

- Ingress `λ` of 200/s is only an average while sales peaks sustain 2,000/s.
- Real messages have a P99 payload of 1 MiB or huge headers.
- The analytics stream retains 7 days instead of 24 hours, or retention is temporarily disabled.
- Fan-out adds three retries/DLQ/business queues carrying the same event.
- The quorum queue does not actually have three members, or node placement is skewed.
- Compaction lag on a broker version/workload makes `K_storage=1.30` insufficient.
- A node is recovering replicas after an incident and needs extra read/write capacity for catch-up.
- A mirror/shovel topology copies events to another cluster, requiring disk budgeting on both clusters.

**Sizing rule:** the modeled figure is an **explainable baseline**, not a guarantee that real disk usage stops at that exact number.

## 8. Java 17 Capacity Calculator: Per-Resource and Per-Node

With many queues/streams, a safer approach than a single aggregate formula is calculating **per resource** and placing copies onto **exact member nodes**. The standalone Java class below requires no RabbitMQ broker or external libraries; it takes simulated workloads and prints cluster/node capacities.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class RabbitMqDiskCapacityCalculator {
    private static final BigDecimal ONE_GB =
        new BigDecimal("1000000000");
    private static final BigDecimal STORAGE_FACTOR =
        new BigDecimal("1.30");
    private static final BigDecimal TARGET_UTILIZATION =
        new BigDecimal("0.70");

    record Workload(
        String name,
        long messagesPerSecond,
        long effectiveBytesPerMessage,
        long liveSeconds,
        List<String> replicaNodes
    ) {
        Workload {
            if (messagesPerSecond < 0
                    || effectiveBytesPerMessage <= 0
                    || liveSeconds < 0
                    || replicaNodes == null || replicaNodes.isEmpty()) {
                throw new IllegalArgumentException(
                    "Invalid capacity model input");
            }
            // Members of the same resource must be on distinct nodes.
            if (replicaNodes.stream().distinct().count()
                    != replicaNodes.size()) {
                throw new IllegalArgumentException(
                    "One replica per node for a resource");
            }
        }

        BigDecimal logicalBytes() {
            return BigDecimal.valueOf(messagesPerSecond)
                .multiply(
                    BigDecimal.valueOf(effectiveBytesPerMessage))
                .multiply(BigDecimal.valueOf(liveSeconds));
        }
    }

    private static String gb(BigDecimal bytes) {
        return bytes.divide(
            ONE_GB, 2, RoundingMode.HALF_UP) + " GB";
    }

    public static void main(String[] args) {
        List<Workload> resources = List.of(
            new Workload(
                "Orders quorum backlog 90 min",
                200, 2304, 5400, List.of("A", "B", "C")),
            new Workload(
                "Orders stream retention 24 h",
                200, 2304, 86400, List.of("A", "B", "C"))
        );

        Map<String, BigDecimal> rawByNode =
            new LinkedHashMap<>();
        for (Workload resource : resources) {
            BigDecimal logical = resource.logicalBytes();
            BigDecimal replicated = logical.multiply(
                BigDecimal.valueOf(
                    resource.replicaNodes().size()));
            System.out.printf(
                "%s: logical=%s, replicated=%s%n",
                resource.name(), gb(logical), gb(replicated));

            for (String node : resource.replicaNodes()) {
                rawByNode.merge(
                    node, logical, BigDecimal::add);
            }
        }

        BigDecimal rawCluster = BigDecimal.ZERO;
        for (Map.Entry<String, BigDecimal> entry
                : rawByNode.entrySet()) {
            BigDecimal raw = entry.getValue();
            rawCluster = rawCluster.add(raw);

            BigDecimal footprint =
                raw.multiply(STORAGE_FACTOR);
            BigDecimal provisioned =
                footprint.divide(
                    TARGET_UTILIZATION, 0,
                    RoundingMode.CEILING);

            System.out.printf(
                "Node %s: raw=%s, footprint=%s, "
                    + "min_provisioned=%s%n",
                entry.getKey(), gb(raw),
                gb(footprint), gb(provisioned));
        }
        System.out.println(
            "Raw cluster total: " + gb(rawCluster));
    }
}
~~~

**Expected output (approximate):**

~~~text
Orders quorum backlog 90 min: logical=2.49 GB, replicated=7.46 GB
Orders stream retention 24 h: logical=39.81 GB, replicated=119.44 GB
Node A: raw=42.30 GB, footprint=54.99 GB, min_provisioned=78.56 GB
Node B: raw=42.30 GB, footprint=54.99 GB, min_provisioned=78.56 GB
Node C: raw=42.30 GB, footprint=54.99 GB, min_provisioned=78.56 GB
Raw cluster total: 126.90 GB
~~~

**Calculator limitations:**

- Inputs assume steady **average message rates and bytes** over a window; it does not simulate time-varying bursts.
- `liveSeconds` represents **worst-case backlog age** for a queue or retention window for a stream, not a generic TTL.
- Does not model dead data awaiting WAL/segment compaction; rely on calibrated `K_storage`.
- Does not enforce an absolute disk-free floor; apply the `max(...)` formula in Section 6 if a fixed minimum free space is needed.
- Does not auto-discover live node members; operators must supply placement lists from CLI/metrics.
- Does not output **IOPS, disk latency, network bandwidth, or RTO**; sufficient capacity does not guarantee sufficient performance.

### 8.1. How to Incorporate Burst Traffic into the Calculator

Replace a single `(messagesPerSecond, liveSeconds)` pair with multiple **time buckets**:

~~~text
00:00–00:30    200 msg/s × 1,800 s × S
00:30–01:00  1,000 msg/s × 1,800 s × S
01:00–01:30    300 msg/s × 1,800 s × S
~~~

Then sum:

\[
B=\sum_k \lambda_k \times \Delta t_k \times S_k
\]

For a work queue, subtract messages **ACKed** within each bucket without letting backlog go below 0. For an age-retained stream, include **buckets still inside the retention window**, without subtracting consumer ACKs.

**Do not multiply P99 message size × P99 messages/s × full retention** and call it 99th-percentile capacity: both percentiles may not coincide. Construct a **reasonable worst-case** scenario from realistic traffic shapes and message size distributions, then perform sensitivity analysis.

### 8.2. How Input Changes Affect Capacity

For the problem above, independent changes have the following impacts:

| Change | Primary Consequence | Must Recalculate |
| --- | --- | --- |
| Message body grows from 2 KiB to 4 KiB, headers stay 256 B | `S_effective` rises from 2,304 to 4,352 B (~**1.89×**) | Quorum + stream bytes and write bandwidth |
| Stream retention 24 h → 48 h | Raw stream bytes roughly **double** unless capped by size retention | Per-replica stream data, segment reserve |
| Quorum members 3 → 5 | Raw quorum replicated bytes roughly **×5/3** | Placement and majority; do not multiply stream if stream stays at 3 |
| Consumer outage 90 → 180 minutes | Worst-case quorum backlog roughly **doubles** | Queue peak + recovery drain time |
| Fan-out to one additional queue | Adds footprint of the **new queue** | That queue's own retention/age and replicas |
| **Sustained** ingress 200 → 400/s | Steady-state stream bytes/retention roughly double | Disk, network, I/O/CPU |
| One node adds 10 large classic queues | Only that node gains data | Placement and hotspot node disk alarms |

Key point: **quorum members and stream replicas do not have to scale together**, because each resource has independent membership.

## 9. Declaring a Lab Topology to Verify Calculations

To test routing the same message into both a **quorum queue** and a **stream**, use Spring AMQP or the RabbitMQ Java Client. The example below targets a **real three-node lab cluster** with vhost `capacity-lab` and an account granted appropriate configure/write/read permissions.

### 9.1. Java Client Declaring Both Resources

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.util.HashMap;
import java.util.Map;

public final class CapacityLabTopology {
    public static void main(String[] args) throws Exception {
        String user = System.getenv("RMQ_USER");
        String password = System.getenv("RMQ_PASSWORD");
        if (user == null || password == null) {
            throw new IllegalStateException(
                "Set RMQ_USER and RMQ_PASSWORD for LAB");
        }

        ConnectionFactory f = new ConnectionFactory();
        f.setHost(
            System.getenv().getOrDefault("RMQ_HOST", "localhost"));
        f.setVirtualHost("capacity-lab");
        f.setUsername(user);
        f.setPassword(password);

        try (Connection connection =
                 f.newConnection("capacity-topology");
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                "orders.capacity.x",
                BuiltinExchangeType.FANOUT, true);

            Map<String, Object> quorum = Map.of(
                "x-queue-type", "quorum",
                "x-quorum-initial-group-size", 3);
            channel.queueDeclare(
                "orders.capacity.quorum.q",
                true, false, false, quorum);

            Map<String, Object> stream = new HashMap<>();
            stream.put("x-queue-type", "stream");
            stream.put("x-initial-cluster-size", 3);
            stream.put("x-max-age", "1D");
            // 100 GB logical per stream: merely a retention guardrail.
            stream.put("x-max-length-bytes", 100_000_000_000L);
            stream.put("x-stream-max-segment-size-bytes", 500_000_000);

            channel.queueDeclare(
                "orders.capacity.stream",
                true, false, false, stream);

            channel.queueBind(
                "orders.capacity.quorum.q",
                "orders.capacity.x", "");
            channel.queueBind(
                "orders.capacity.stream",
                "orders.capacity.x", "");
            System.out.println(
                "Quorum queue + stream provisioned in LAB");
        }
    }
}
~~~

The example intentionally uses a **fanout exchange** so every event goes to both destinations. If a queue already exists with a different type, RabbitMQ rejects redeclaration with `PRECONDITION_FAILED`; `x-queue-type` is not a policy key that converts queue types in place.

**Do not confuse `x-max-length-bytes=100 GB` with total physical space:** on a three-replica stream, a 100 GB logical stream log can produce ~300 GB of raw replicated data plus segment/metadata overhead. This setting will not protect a cluster with only 50 GB provisioned per node.

### 9.2. Spring AMQP Declaring the Equivalent Topology

~~~java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.FanoutExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class CapacityQueuesConfiguration {
    @Bean
    public Declarables capacityResources() {
        FanoutExchange exchange =
            new FanoutExchange("orders.capacity.x", true, false);

        Queue quorum = QueueBuilder.durable(
                "orders.capacity.quorum.q")
            .withArgument("x-queue-type", "quorum")
            .withArgument("x-quorum-initial-group-size", 3)
            .build();

        Queue stream = QueueBuilder.durable(
                "orders.capacity.stream")
            .withArgument("x-queue-type", "stream")
            .withArgument("x-initial-cluster-size", 3)
            .withArgument("x-max-age", "1D")
            .withArgument(
                "x-max-length-bytes", 100_000_000_000L)
            .build();

        return new Declarables(
            exchange, quorum, stream,
            BindingBuilder.bind(quorum).to(exchange),
            BindingBuilder.bind(stream).to(exchange));
    }
}
~~~

Both snippets represent **two ways to create the same topology**; **do not run both against an existing queue with differing arguments**, or a precondition mismatch occurs. The Spring snippet omits `x-stream-max-segment-size-bytes` unlike the Java snippet; to match arguments, add it before the queue is created, or run only one variant.

Production typically **provisions topology separately from runtime** so publishers/consumers do not need configure permissions. In sizing models, topology and queue types must be approved inputs rather than relying on service startup accidentally declaring default classic queues.

### 9.3. Checking Actual Queue Types and Replica Counts

~~~bash
# Inspect the RabbitMQ cluster; do not assume 3 containers equal 1 cluster.
rabbitmq-diagnostics cluster_status

rabbitmqctl list_queues -p capacity-lab \
  name type messages_ready messages_unacknowledged consumers

rabbitmq-queues quorum_status \
  -p capacity-lab orders.capacity.quorum.q

rabbitmq-streams stream_status \
  -p capacity-lab orders.capacity.stream
~~~

**Keep sources and destinations distinct when benchmarking:** a long-retention stream keeps its log even after a quorum queue ACKs everything, so never compare `messages_ready` across the two and assume equal disk usage.

### 9.4. Sample Producer for Measuring Actual Bytes

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;

import java.util.Arrays;

public final class CapacityLabPublisher {
    public static void main(String[] args) throws Exception {
        String user = System.getenv("RMQ_USER");
        String password = System.getenv("RMQ_PASSWORD");
        if (user == null || password == null) {
            throw new IllegalStateException("Lab credentials required");
        }

        ConnectionFactory f = new ConnectionFactory();
        f.setHost(
            System.getenv().getOrDefault("RMQ_HOST", "localhost"));
        f.setVirtualHost("capacity-lab");
        f.setUsername(user);
        f.setPassword(password);

        // 2 KiB body; metadata properties have separate size.
        byte[] payload = new byte[2048];
        Arrays.fill(payload, (byte) 'A');

        try (Connection connection =
                 f.newConnection("capacity-producer");
             Channel channel = connection.createChannel()) {
            channel.confirmSelect();
            // Only 1000 events, avoiding an accidental huge backlog.
            for (int i = 0; i < 1000; i++) {
                channel.basicPublish(
                    "orders.capacity.x", "",
                    MessageProperties.PERSISTENT_BASIC,
                    payload);
            }
            channel.waitForConfirmsOrDie(15_000);
            System.out.println("1000 events confirmed by broker");
        }
    }
}
~~~

This sample producer does not reflect the **256 bytes of headers/properties** in our formula because `PERSISTENT_BASIC` has minimal metadata. To verify the `2,304 bytes` assumption, add headers/IDs of **measurable size**, then read disk deltas. Never extrapolate directly from 1,000 small messages to tens of millions of production events with different payload/header distributions.

**Publisher confirms** establish that the broker accepted the publish; they do not prove consumers have ACKed or data has compacted. When measuring disk footprint, distinguish **while writing**, **steady backlog**, **post-consumer ACK**, and **post-segment retention cleanup**.

## 10. Calibrating the Model with Real Disk Data

Do not pick `K_storage=1.30` for production simply because the worked example used it. A capacity test must reproduce the real **queue type, replica count, resource count, payload distribution, publisher confirms, consumer ACKs, and retention**.

### 10.1. Phased Measurement Procedure

1. **Prepare a lab cluster** matching production RabbitMQ release, disk type/volume settings, and vhost/queue types.
2. **Measure baseline:** used space on the filesystem holding RabbitMQ data on **each node** after clean startup.
3. **Write while consumers are off/slow:** publish realistic message-size distributions and rates over a controlled window.
4. **Verify message counts** via publisher confirms + queue counters; record `messages_ready`, `messages_unacknowledged`, stream record counts, and actual per-node disk used.
5. **Enable consumer drain:** ACK work-queue messages and measure how long disk usage takes to reclaim. Never assume footprint drops simultaneously with ACKs.
6. **Wait for stream retention enforcement:** continue publishing or wait for old segment deletion; measure physical size and cleanup timing.
7. **Simulate a node failure and replica catch-up:** measure disk write amplification and lowest free space during recovery.
8. **Compute `K_storage` per queue type and workload**, update the worksheet, and add headroom per failure SLOs.

### 10.2. Collecting Data from RabbitMQ and OS

~~~bash
# On each LAB RabbitMQ node (do not run destructive commands):
rabbitmq-diagnostics status
rabbitmq-diagnostics cluster_status

# Observe queue count and types in the vhost:
rabbitmqctl list_queues -p capacity-lab \
  name type messages_ready messages_unacknowledged consumers

# Replicated resource membership:
rabbitmq-queues quorum_status \
  -p capacity-lab orders.capacity.quorum.q
rabbitmq-streams stream_status \
  -p capacity-lab orders.capacity.stream

# If RabbitMQ runs on Linux, check the actual volume:
# df -h /var/lib/rabbitmq
~~~

**Do not guess where RabbitMQ stores its database as `/var/lib/rabbitmq`:** container deployments, Kubernetes PVCs, `RABBITMQ_MNESIA_DIR`, or custom configurations may store data elsewhere. Locate the authorized data mount in your infrastructure and measure usage on that mount. `df` reports **usable/free filesystem space**, not only bytes belonging to one queue; account for OS/filesystem overhead and shared workloads on the mount.

RabbitMQ Management UI does not guarantee an **exact, consistent disk-bytes column across all queue types** to replace filesystem measurement. Use broker metrics for context (message counts, queue types, throughput, leader/replicas) and filesystem metrics for true footprint.

### 10.3. Prometheus Metrics for Disk Free and Watermarks

Enable the exporter on lab nodes:

~~~bash
rabbitmq-plugins enable rabbitmq_prometheus
~~~

RabbitMQ exposes `/metrics` and `/metrics/detailed`; under detailed metric groups:

| Metric | `/metrics/detailed` Family | Meaning |
| --- | --- | --- |
| `rabbitmq_detailed_disk_space_available_bytes` | `node_coarse_metrics` | Free disk bytes seen by the node |
| `rabbitmq_detailed_disk_space_available_limit_bytes` | `node_metrics` | Node's disk-free low watermark |
| `rabbitmq_detailed_io_write_bytes_total` | `node_persister_metrics` | Disk write bytes reported by the broker |
| `rabbitmq_detailed_io_read_bytes_total` | `node_persister_metrics` | Disk read bytes reported by the broker |
| Queue ready/unacked | `queue_coarse_metrics` | Undelivered/unacked message counts |

Exact metric names, labels, and endpoint families vary by RabbitMQ version and export mode. Inspect **live metrics on your cluster** before writing alerts. Scrape node/queue metrics selectively to avoid Prometheus series explosion; `/metrics/per-object` can be expensive on clusters with many queues.

Prometheus query examples:

~~~promql
# Free disk space per node (bytes).
rabbitmq_detailed_disk_space_available_bytes

# Disk alarm threshold per node (bytes).
rabbitmq_detailed_disk_space_available_limit_bytes

# Disk write rate (bytes/s) per node.
rate(rabbitmq_detailed_io_write_bytes_total[5m])
~~~

When Prometheus series share the `node` label, you can compute distance to alarm:

~~~promql
rabbitmq_detailed_disk_space_available_bytes
  - on (node)
rabbitmq_detailed_disk_space_available_limit_bytes
~~~

**Condition:** both metrics share the same node identifier without many-to-many vector matching; in real clusters, also match labels like `cluster`, `job`, and `instance` so similarly named nodes across environments do not collide. Fix scrape labels/PromQL properly rather than dropping labels and summing multiple clusters together.

### 10.4. Alerting Ahead of Disk Alarms

An example trend alert—**illustrative only**—predicting free space one hour ahead using a 30-minute linear slope:

~~~promql
predict_linear(
  rabbitmq_detailed_disk_space_available_bytes[30m],
  3600
) < 20000000000
~~~

Here `20,000,000,000` bytes = **20 GB** is merely a lab policy. Linear prediction is **unreliable when retention/compaction frees disk in steps**, during volume expansion, or during bursts; combine it with absolute free space, disk alarms, backlog growth, message rates, and historical usage.

### 10.5. Disk Alarms Are Cluster-Wide

**One node hitting a disk alarm can cause the entire cluster to block publisher connections**, not just that node. RabbitMQ still tries to let consumers drain backlogs; publishers may receive connection-blocked notifications, stall, or time out.

Therefore:

- Size for the **node that fills first**, not total cluster free space.
- Use publisher confirms and controlled retries; publishers uncertain whether a timed-out message committed must handle `UNKNOWN` outcomes and duplicates.
- Never set `disk_free_limit` ultra-low to "raise throughput"; sudden disk exhaustion is far worse.
- When a node runs out of disk, address the **source of backlog** and capacity plan, not just restarting RabbitMQ.

## 11. Impact of Retries, DLX, TTL, Overflow, and Fan-out

### 11.1. A Retry Queue Is Another Storage Location

~~~mermaid
flowchart LR
    EX{"orders.events.x"} --> Q[("orders.main.quorum.q")]
    Q -->|reject/retry| RX{"orders.retry.x"}
    RX --> RQ[("orders.retry.q<br/>TTL / backoff")]
    RQ -->|expire to DLX| EX
    Q -->|permanent failure| PX{"orders.parking.x"}
    PX --> PQ[("orders.parking.q")]
~~~

If the main queue holds 1 million messages, the retry queue holds 200,000 messages, and parking holds 50,000 messages:

~~~text
Main logical bytes    ≈ 1,000,000 × S_effective
Retry logical bytes   ≈   200,000 × S_effective
Parking logical bytes ≈    50,000 × S_effective
~~~

**Size each queue by its own type and replica count.** If main is quorum 3 replicas, retry is classic 1 replica, and parking is quorum 3 replicas, apply each factor and sum by node placement.

An event may move from main to retry and then to parking, so it does not necessarily reside in **all three simultaneously**. For worst-case sizing, model **states that can coexist**, including dead-letter delays, duplicate publishes, and pending at-least-once DLX. Never add peak sizes from three different timestamps and present that as an exact snapshot.

### 11.2. At-Least-Once Dead-Lettering Adds Pending Data

With quorum queues using `dead-letter-strategy=at-least-once` and matching configuration, messages may remain on the source until the **target confirms**. When the DLX destination is unavailable, the source queue accumulates **pending dead-lettered messages**, consuming disk across quorum replicas.

In that situation, message counts visible on one queue rarely capture the whole pipeline footprint. Track dead-letter backlog, source retention, target queue capacity, disk alarms, and the same `eventId` across stages; **at-least-once can create duplicates at the destination**.

### 11.3. TTL and Queue Length Limits Are Not Exact Disk Quotas

| Mechanism | What It Bounds | What It Does Not Guarantee |
| --- | --- | --- |
| `x-message-ttl` | Message lifetime in the queue | Does not guarantee bytes are reclaimed the exact millisecond TTL expires |
| `max-length` | Count of ready messages per queue-type semantics | Not equivalent to bytes stored on disk |
| `max-length-bytes` on work queue | Byte size of **ready messages** per RabbitMQ semantics | Does not cap WAL/index, unacked messages, or replicas |
| `overflow=reject-publish` | Can reject new publishes at limit | Does not clean existing data or increase disk reserves |
| `overflow=drop-head` | Drops oldest message to make room | Can **lose business data**; avoid silently enabling on critical events |
| Stream `max-age`/`max-length-bytes` | Time/size-based log retention | Cleans up by segment, not a hard volume quota |

For quorum queues, certain length limits also count delayed messages and messages pending at-least-once dead-lettering depending on RabbitMQ version. **Check exact queue-type/version semantics** before treating `x-max-length-bytes` as a disk-cap mechanism.

### 11.4. Preventing Oversized Messages

A single 50 MiB publish can consume more RAM/disk/network and replication traffic than thousands of small events. RabbitMQ enforces `max_message_size` and protocol limits, but broker limits do not replace producer validation.

For large payloads:

1. Store files/blobs in object storage with appropriate lifecycle/retention.
2. Publish only an **appropriately scoped object key/URL**, checksum, version, and small metadata via RabbitMQ.
3. Maintain consistency between blob commit and event publish using an outbox/transactional workflow.
4. Size blob storage **separately** from RabbitMQ; do not assume blob data is protected just because queues are replicated.

Shrinking message bodies also reduces replicated network bytes, I/O pressure, publisher confirm latency, and node recovery catch-up time.

## 12. Sizing for Failure Scenarios and Recovery Time

A capacity plan built only on "consumers working normally" underestimates disk requirements dramatically.

| Scenario | Message Age / Backlog | Disk Pressure |
| --- | --- | --- |
| Normal | Consumer ACKs match ingress | Quorum backlog low; stream still holds retention |
| Consumer DB down 90 min | Quorum backlog grows by `λ×5,400` | Must fit backlog + WAL/segments |
| Consumer slower than producer for 6 h | Backlog grows by `(λ−μ)×6h` | Use net differential rate, not raw ingress |
| Stream reader offline 3 days | Stream retains logs per retention | Disk depends on retention/publishes, not reader ACKs |
| Node loss and replica recovery | One member absent then catches up | Raises disk I/O and temporary/catch-up space |
| DLQ destination offline | Pending dead-letters grow on source | Need reserve on source quorum and target alerts |
| Region/network outage with Shovel | Dedicated source queue builds backlog | Size backlog on the **source cluster**, not just destination |
| Ingress spikes 5× during flash sale | Bytes/s and potential backlog rise | Integrate burst and measure write bandwidth |
| Stream retention changed 1 d → 7 d | Live log window expands | Per-replica stream storage scales with retained data |

### 12.1. Failure of One of Three Replicas

With a three-member quorum queue or stream, if one node dies and two keep majority, service can continue (after failover), yet:

- **Each surviving member still holds a full copy of required logical data**; storage does not become "2/3 size" per node.
- When the failed node returns, catching up logs/segments generates **write traffic and recovery time**.
- When replacing a node, bootstrapping/catching up may require the **full data footprint** on the new replica.
- Disk reserves on surviving nodes and the replacement node's volume must be planned separately.

Never treat replication factor 2 as a steady-state plan just because one node is down temporarily; restore 3-member redundancy per SLO.

### 12.2. Sizing by Failure Domain

Three replicas in a single availability zone **offer no protection** if that entire zone fails. If RPO/RTO requirements cover zone loss:

1. Design AZ-distributed placement according to your RabbitMQ version and cluster network capabilities.
2. Ensure each AZ/node has enough disk, bandwidth, and CPU for recovery, leader election, and catch-up.
3. Inspect placement **per queue/stream**; do not assume RabbitMQ spreads members evenly across AZs automatically.
4. Use multiple clusters with Federation/Shovel when cross-region latency is too high for Raft consensus.
5. **Size disk on each cluster separately**, e.g., source + destination + bridge retention; Shovel is not an internal replica.

Capacity is part of availability: a cluster with quorum majority but exhausted disk/free reserves will still block traffic.

## 13. Runbook When Disk Usage Rises Rapidly

~~~mermaid
flowchart TD
    START["Free disk dropping / publisher blocked"] --> ALARM{"Disk/memory alarm active?"}
    ALARM -->|Yes| PROTECT["Protect publisher state:<br/>confirms, timeouts, deduplicated retries"]
    ALARM -->|No| FORECAST["Inspect disk growth rate<br/>and early alerts"]
    PROTECT --> Q{"Ready/unacked rising?"}
    FORECAST --> Q
    Q -->|Yes| CONSUMER["Check consumer ACK throughput,<br/>DB errors, prefetch, and retries"]
    Q -->|No| STREAM{"Long stream retention?"}
    STREAM -->|Yes| RET["Check max-age/max-length,<br/>segment cleanup, and replay SLO"]
    STREAM -->|No| WAL["Check quorum WAL/compaction,<br/>replica catch-up, and new queues"]
    CONSUMER --> FIX["Restore processing / throttle ingress<br/>or safely expand data volume"]
    RET --> FIX
    WAL --> FIX
~~~

### 13.1. Safe Investigation Steps

1. **Assess severity:** how much free disk remains on each RabbitMQ node; which node's `disk_free_limit` and alarm triggered?
2. **Protect data safety:** are publishers awaiting confirms or timing out? Never retry infinitely with new `messageId`s; use stable event IDs, outbox, and idempotent consumers.
3. **Inspect growing vhosts/queues:** where are ready/unacked messages rising—DLQs, streams, retry queues, Shovel bridges, or quorum delayed messages?
4. **Check stream retention:** age/bytes config and segment cleanup schedule; did a recent retention increase intentionally grow data?
5. **Check WAL/compaction:** quorum consumers ACKing while files do not shrink immediately can indicate background compaction; inspect snapshots/logs and I/O instead of deleting files manually.
6. **Check placement/catch-up:** did one node gain new replicas? Is there a rolling restart, member rebalance, or new node bootstrapping?
7. **Choose remediation:** restore consumers, fix DLX, apply backpressure, expand volumes, reduce retention under change control, or migrate workloads.
8. **Verify recovery:** alarms cleared, publishers unblocked, confirms working, backlog shrinking, no lost `eventId`s, downstream DB idempotent.

**Never** attempt a quick fix by manually deleting WAL, snapshot, or stream segment files inside the RabbitMQ data directory. Those files belong to the storage format and consensus state; deleting them directly can corrupt queues beyond recovery or lose data.

### 13.2. When Is Reducing Retention Acceptable?

Shortening stream retention can **delete history that consumers have not yet replayed**. Before changing it:

- Check consumer-group/offset lag and whether remaining retention still covers catch-up.
- Confirm events are archived elsewhere if historical recovery is needed.
- Obtain business approval for reducing retention days/bytes, not just broker-ops sign-off.
- Perform backups/reconciliation before cutover; never treat replication as backup.
- Afterward, monitor segment deletions, disk usage, and consumer offset errors.

For quorum/classic queues, tightening message TTL or overflow policies to shed backlog is also a **business data change** that risks dropping unprocessed events. Safe long-term fixes are usually **scaling processing capacity, splitting flows, or controlling ingress** rather than silently dropping messages.

### 13.3. When Should Volume Size Be Increased?

Prioritize expanding volumes when:

- Predicted free disk hits the watermark faster than an incident can be resolved.
- Measured `K_measured` exceeds plan across multiple benchmark/retention cycles.
- New replicas/stream partitions/queues skew per-node placement.
- RPO/RTO increases, requiring longer outages or retention to be buffered.
- Planned worker rollouts increase temporary retry/DLX or warm-up data.

Expanding volumes also requires checking cloud provider limits, filesystem resizing, encryption, provisioned IOPS/throughput, and compatibility with RabbitMQ node lifecycles. A huge volume with tiny IOPS still drives high publish confirm latency and causes disk backlogs to grow.

## 14. Capacity and Data-Protection Test Matrix

A capacity test needs **baseline + failure scenarios + post-recovery measurements**, not just sending a few messages and checking queue count.

| Code | Test | What to Measure | Expected Outcome |
| --- | --- | --- | --- |
| C01 | Publish 1,000 events of known size | Body/header bytes, queue count | Message shape matches contract |
| C02 | Stop quorum consumers for 10 min | `λ`, ready/unacked, disk delta per member | Disk grows proportionally to backlog without unexpected spikes |
| C03 | Start consumers and ACK backlog | Drain rate, compaction lag, disk trend | Logical queue drops first; disk may reclaim later |
| C04 | 1-day stream retention; reader reads all | Stream size/retention, reader offsets | ACKs do not delete retained logs |
| C05 | Short stream max-age in lab | Segment deletion timing/size | Cleanup happens by segment, not per record |
| C06 | 3-member quorum loses one node | Quorum status, disk writes, catch-up | Two members retain majority; replica catch-up adds I/O |
| C07 | Single-member quorum queue | Status and fault tolerance | Must not be certified as node-fault tolerant |
| C08 | Inject 5× peak traffic for bounded window | Bytes/s, disk IOPS, confirm P95, free disk | Capacity model uses bursts, not daily averages |
| C09 | DLX destination unavailable | Pending DLX, source footprint | Confirms retained data still needs disk space |
| C10 | One node gets 10 extra classic queues | Per-node bytes and free disk | Node placement skew is observable |
| C11 | Low disk threshold in isolated lab | Resource alarm, connection blocked | Publishers block while consumers can still drain |
| C12 | Stream retention 24h → 48h | Byte footprint over time | Forecast grows unless size cap already governs |
| C13 | Message size 2× | Bytes/s, physical disk, confirm latency | Disk delta tracks model plus overhead |
| C14 | New node receives replica | Initial copy, free disk, catch-up duration | Room exists for member data and recovery |
| C15 | Shovel source/destination interrupted | Backlog on each cluster | Disk sized per cluster, not mistaken for one replicated queue |
| C16 | Disk alarm triggered on one node | Publisher status across nodes | Cluster-wide impact observed and safely recovered |

### 14.1. Do Not Fake Replication with Standalone Containers

Three separate RabbitMQ containers **do not automatically form a RabbitMQ cluster**. To test quorum/streams:

- RabbitMQ nodes must actually join one cluster on **independent** storage volumes.
- Verify `cluster_status`, `quorum_status`, and `stream_status` before fault injection.
- For tests verifying publisher-confirmed data, record confirmed `eventId` sets and reconcile after node recovery.
- Ensure no stray consumers read test queues and skew assertions via competing consumption.
- Never use `Thread.sleep(1000)` to assert segment retention cleanup; wait for observable conditions with a bounded timeout.
- Never delete volumes or force-reset nodes to simulate failure in production.

### 14.2. Calculating Error from Measurements

Suppose the sizing model predicts Node A uses `10 GB` after a batch, while filesystem measurement shows `13 GB` growth:

\[
K_{\text{observed}} = \frac{13}{10}=1.30
\]

Before adopting `K_observed=1.30` for production:

1. Measure logical live data at the same timestamp, not while queues are partially drained.
2. Ensure baseline was cleanly subtracted with no competing workloads on the data volume.
3. Repeat with larger message counts so fixed overhead does not skew small samples.
4. Repeat at steady state, post-ACK/compaction, and post-stream retention cleanup.
5. Measure per node rather than cluster-wide; distinguish raw payload, disk used, and **bytes written** (I/O counter).
6. Use percentile/worst-case `K` per workload rather than trusting a single run.

**Do not use `disk_write_bytes_total / message_count` directly as "message footprint":** the I/O write counter includes multiple writes from WAL, snapshots, segment rewrites, and internal tasks. It measures write traffic, not bytes currently occupying disk.

## 15. Common Capacity Planning Mistakes

| Mistake | Harm | Fix |
| --- | --- | --- |
| "3-node cluster = 3 copies of every queue" | Mis-sizes classic queues, single-member quorums, or real stream membership | Read leader/members per resource |
| Multiplying payload by retention without headers/props | Underestimates message size | Measure serialized bytes + metadata |
| Using P50 message size as average bytes | Large messages drive disk usage up | Use weighted mean + tail distribution |
| Treating current queue depth as peak capacity | Ignores consumer outages and bursts | Model `λ−μ` and outage duration |
| Subtracting ACKed messages from streams | Misunderstands append-only logs | Size retention by time/segments |
| Treating work-queue TTL as exact retention | Cleanup is not instant; unacked/retries exist | Monitor actual queue state + disk usage |
| Treating `x-max-length-bytes` as filesystem cap | Omits replicas/WAL/unacked/index | Size physical footprint and headroom separately |
| Expecting disk to drop immediately on quorum ACK | WAL/compaction are asynchronous | Measure post-ACK and compaction window |
| Sizing only one queue after exchange fanout | Misses other destination copies | Enumerate every binding and retention |
| Dividing 3-member quorum across 5 nodes by 5 | Wrong per-node byte distribution | Sum by actual membership |
| Forgetting retry/DLX/parking | Runs out of disk during business errors | Size separate backlogs and overlaps |
| Setting disk free limit to tens of MB | Publishers block too late; risk disk exhaustion | Set realistic reserve and early alerts |
| Sizing on cluster total free disk | One full node can block the whole cluster | Alert per node and inspect skew |
| Picking 70% target and adding 30% on top | Double-counts reserve | Use `max(B/U, B+absoluteReserve)` |
| Assuming `max-age` deletes individual records on the dot | Streams clean up by segment | Leave slack and observe cleaner |
| Treating data replication as backup | Does not protect against accidental deletes/bad retention | Design separate backups and disaster recovery |
| Mixing decimal GB and binary GiB | Off by GBs/TBs at scale | Label base-10/base-2 explicitly in worksheets |
| Provisioning large capacity with poor IOPS/latency | Slow publish confirms, insufficient throughput | Benchmark disk/network/CPU |
| Manually deleting WAL/stream files when disk fills | Corrupts state machines/replication | Follow RabbitMQ recovery runbooks, never edit data dir |
| Extrapolating 1,000-message tests to 50 million | Fixed overhead and compaction unrepresented | Run full-duration tests with realistic workload shapes |

## 16. Pre-Deployment Sizing Checklist

1. **Measure traffic** `λ_avg`, `λ_peak`, plus average and tail body/header/property sizes per event type.
2. **Enumerate fan-out:** which queues/streams receive each event? Are there retries/DLQs/Shovels to other clusters?
3. **Record queue types** and actual member/replica counts rather than guessing from node count.
4. **For classic/quorum queues**, select longest outage to survive; compute `max(λ−μ,0)×T` plus baseline/unacked/pending.
5. **For streams**, pick `max-age`/`max-length-bytes` retention, segment size, and consumer lag/replay policy.
6. **Compute logical bytes** per resource with unambiguous units.
7. **Map copies onto individual nodes** and identify the highest-risk disk node.
8. **Measure `K_storage`**, account for I/O amplification and WAL/segment/catch-up growth.
9. **Set target utilization + absolute reserve** without double-counting.
10. **Configure disk free alarms**, early alerts, and volume expansion plans; remember alarms act cluster-wide.
11. **Test consumer loss, peak traffic, single-node failure, and replica recovery** in isolation.
12. **Reconcile event IDs, confirms, ACKs, and DLQs** without trading away data safety to force disk usage lower.

## 17. Lab Exercises and Self-Assessment Questions

### Exercise A — Sizing a Quorum Queue

Given `λ=500 messages/s`, body `1 KiB`, headers/properties `128 B`, consumers may be down for `2 hours`, quorum queue with `3 members` on separate nodes.

1. Compute `S_effective`, backlog count, and logical bytes.
2. Compute raw replicated data across the cluster and per member.
3. With `K_storage=1.35` and `U_target=0.65`, compute minimum data volume per node assuming no other workloads.
4. Explain why the result must still be measured after WAL compaction and disk reserves.

**Verification hint:** `S_effective=1,152 B`; backlog `3,600,000 messages`; logical bytes `4,147,200,000 B`. Finish the remaining steps.

### Exercise B — Age- vs. Byte-Based Stream Retention

A stream receives `800 messages/s`, averaging `1,500 B`/record, retention `48 hours`, and `max-length-bytes=60 GB`; 3 replicas, segment size 500 MB.

1. Compute bytes for **48 hours** without a size cap.
2. Determine which retention limit governs at steady state.
3. Estimate replicated logical bytes, then list sources of overhead/segment slack.
4. If a consumer lags 72 hours, can it replay everything? What else must be checked?
5. Why does a 60 GB setting not mean the cluster only needs 60 GB of disk?

### Exercise C — Skewed Placement

Cluster A/B/C has three quorum queues:

~~~text
Queue Q1: 10 GB logical, 3 members A/B/C
Queue Q2: 20 GB logical, 3 members A/B/C
Queue Q3:  8 GB logical, 1 member A
~~~

1. Compute raw bytes individually for A, B, and C.
2. With overhead factor `1.3`, which node hits disk alarm first?
3. Can single-member Q3 survive a node failure?
4. If Q3 moves to three members, how does raw footprint change?

### Exercise D — RabbitMQ Cluster Verification Test

1. Create the lab vhost, quorum queue, and stream per `CapacityLabTopology`; inspect `quorum_status`/`stream_status`.
2. Publish a batch of events, measure bodies/headers and actual disk delta per node.
3. Stop the quorum consumer; measure backlog and disk growth after 5 minutes.
4. Start the consumer; observe ACKs → compaction and stream retention.
5. Stop **one node in the lab cluster**; observe quorum/stream catch-up and I/O spikes when the node returns.
6. Feed measurements into `RabbitMqDiskCapacityCalculator`, compare with estimates, and record `K_measured`.

**Pass:** reproducible calculation, clear replica lists, and measured per-node physical disk footprint before/after failure.

### Self-Assessment Questions

1. Why can a classic queue and a one-day retention stream use vastly different disk at the same throughput?
2. Does a RabbitMQ 4.x classic queue replicate data across a three-node cluster?
3. What is the backlog growth formula when `λ=300/s`, `μ=180/s`, and consumers are degraded for 30 minutes?
4. Why does `S_payload` differ from `S_effective`?
5. Does stream `max-length-bytes` apply per replica or to total cluster physical storage?
6. Why might compaction keep disk usage from dropping immediately after ACKs?
7. Why should you avoid `raw_cluster_bytes / cluster_nodes` when placement is skewed?
8. How does raising retention from 24h to 72h affect storage when `max-length-bytes` does not govern?
9. When one node triggers a disk alarm, what happens to publisher connections across the cluster?
10. Why does replication not replace backups, and why can a large volume still lack sufficient IOPS?

## 18. Official References

- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues): storage v2, non-replicated queues, per-queue/shared message stores, and indexes.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft members, log, quorum WAL, snapshots/compaction, disk provisioning, and at-least-once dead-lettering.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): `max-age`/`max-length-bytes` retention, segment size, stream replicas, log replay, and disk semantics.
- [RabbitMQ — Persistence Configuration](https://www.rabbitmq.com/docs/persistence-conf): classic/quorum/streams storage architectures and valid tuning.
- [RabbitMQ — Free Disk Space Alarms](https://www.rabbitmq.com/docs/disk-alarms): `disk_free_limit`, free disk watermarks, publisher blocking, and safety margins.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): cluster-wide alarm behavior, notifications, and blocked-producer behavior.
- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): `rabbitmq_prometheus`, node disk free/limit/IO metrics, and scrape overhead.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue types, declaration equivalence, and cluster placement.
- [RabbitMQ — Queue Length Limits](https://www.rabbitmq.com/docs/maxlength): `max-length`, `max-length-bytes`, overflow, and why limits are not physical disk caps.
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): message TTL, queue expiry, backlog effects, and cleanup limits.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter routing, retry/parking, and pending data.
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering): cluster metadata, node membership, and replication differences.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): meaning of publisher confirms/consumer ACKs for live backlog estimation.
- [RabbitMQ — Production Checklist](https://www.rabbitmq.com/docs/production-checklist): storage planning, infrastructure, security, and operational monitoring.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `queueDeclare`, publish confirms, ACKs, and client reliability.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `Declarables`, `RabbitAdmin`, and topology configuration.

> **Takeaway:** RabbitMQ disk sizing is a **per-resource + per-replica + per-node + per-failure-scenario problem**. The formula `λ × S_effective × T` gives only **live logical bytes**; arriving at provisioned capacity requires **actual replica counts, backlog/retention semantics, WAL/index/segment/compaction overhead, placement, disk alarms, and recovery headroom**. Measure and calibrate on real workloads before locking production volumes.