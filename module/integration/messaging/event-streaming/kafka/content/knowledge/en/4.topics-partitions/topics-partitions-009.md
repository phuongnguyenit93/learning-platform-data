# Hot Partitions, Skewed Keys, and Load Distribution Strategies

In Kafka, a topic is split into partitions so producers can write in parallel and consumer groups can process in parallel. However, creating many partitions does not automatically distribute load evenly. If most events carry the same key, the partitioner will consistently route them to the same partition. That partition can become a **hot partition**: write rate, data volume, or processing workload is significantly higher than on the remaining partitions.

This phenomenon commonly appears when one large tenant, popular account, top-selling product, or chatty device emits data far more frequently than the rest. Handling it properly requires distinguishing the cause of load skew, understanding business ordering requirements, and choosing an appropriate partitioning strategy. In event streaming systems using Apache Kafka and Java/Spring Kafka, key design is an architectural decision that directly impacts throughput, latency, and scalability.

## 1. What Is a Hot Partition?

A partition is considered hot when it receives or serves significantly higher load than other partitions in the same topic. Load can be measured in several ways:

- Records written per second.
- Bytes written per second.
- Log storage growth over time.
- Fetch rate and data volume consumers must process.
- Consumer lag and record processing time.

Do not count only records. A partition receiving 1,000 records/second with 1 KB payloads can be lighter than a partition receiving 500 records/second with 100 KB payloads. Track both record rate and byte rate.

For example, suppose topic `orders` has 4 partitions. One large tenant accounts for 70% of total events and the producer uses `tenantId` as the key. All events for that tenant go to the same partition. The other three partitions remain relatively idle while the partition holding the large tenant accumulates rising lag.

```mermaid
flowchart TB
    P[Producer sends events] --> K{Key = tenantId}
    K -->|tenant-small-A| A[Partition 0]
    K -->|tenant-small-B| B[Partition 1]
    K -->|tenant-small-C| C[Partition 2]
    K -->|tenant-large| D[Partition 3 - HOT]
    A --> CA[Consumer processes normally]
    B --> CB[Consumer processes normally]
    C --> CC[Consumer processes normally]
    D --> CD[Consumer slows down, lag rises]
```

A hot partition does not necessarily mean a broker is broken. It is a symptom of imbalanced load. Left unaddressed, a hot partition can increase producer latency, consumer lag, recovery times, and disk/network pressure on the leader broker.

## 2. Distinguishing Key Skew, Partition Skew, and Broker Skew

These three concepts are related but not synonymous:

| Phenomenon | Symptom | Common Causes |
| --- | --- | --- |
| Key skew | A few keys appear far more frequently than others. | One tenant, account, device, or product generates high event volume. |
| Partition skew | One or a few partitions show higher record/byte rates than the rest. | Key skew, explicit partition assignment, custom partitioner, or unevenly distributed data. |
| Broker skew | One broker carries more traffic, requests, or disk usage than other brokers. | Leaders of multiple hot partitions sit on the same broker, imbalanced replicas, or uneven broker resources. |

A high-traffic key typically heats up the partition it maps to. However, broker skew can also happen when several moderately loaded partitions share leaders on one broker. Conversely, a single hot partition can overload its leader broker even while other brokers have spare capacity.

Furthermore, a slow consumer is not always caused by a hot partition. A partition may receive normal load while its consumer runs slowly due to external API calls, database queries, lock contention, or CPU-heavy business logic. Determine whether the bottleneck sits at the producer, broker, network, or consumer before changing partitioning.

## 3. Why Can Keys Skew Load?

Producers typically choose partitions by key. With the Java producer's default partitioner, the serialized key is hashed to pick a partition. Records with the same key usually go to the same partition as long as partition count and routing config stay constant.

This is very useful for preserving per-entity order. For example, all events for an order keyed by `orderId` stay in the same partition. Yet if `tenantId` is used as the key, every event for that tenant concentrates into one partition—even if the tenant has thousands of orders or devices.

Common causes include:

1. **Uneven key frequencies.** One large tenant emits millions of events while many smaller tenants emit only a few hundred.
2. **Low-cardinality keys.** The application uses only a handful of values such as `status`, `country`, or `eventType`; many records pile into a small set of keys.
3. **Overly broad key scope.** Using `tenantId` when business logic only needs ordering by `orderId` bundles unrelated orders into one partition.
4. **Hardcoded partition assignment.** The application passes the same explicit partition for many records, or a custom partitioner has skewed logic.
5. **Uneven payload sizes.** Record rates may look balanced, yet one partition receives huge payloads that spike byte rate and processing cost.
6. **Imbalanced leader/replica placement.** Traffic concentrates on one broker due to leader locations even when partition counts per broker look similar.

### Example of an Unsuitable Key Choice

Suppose a topic stores order events across multiple tenants:

| Tenant | Events/Second |
| --- | ---: |
| tenant-A | 100 |
| tenant-B | 120 |
| tenant-C | 80 |
| tenant-MEGA | 8,000 |

Using `tenantId` as the key funnels every event from `tenant-MEGA` into one partition. Expanding the topic from 4 to 16 partitions does not split one key into 16 streams. The same key still maps to one partition at a time.

If business logic needs per-order ordering, `orderId` is usually a better key than `tenantId`: different orders spread across multiple partitions, while updates to the same order stay on the same partition.

## 4. Identifying Hot Partitions Using Metrics

Do not conclude a partition is hot from a single record-count snapshot. Compare across time windows and across multiple metrics.

### Metrics to Monitor

| Metric | Investigation Insight |
| --- | --- |
| Per-partition record rate | Which partition receives the most events. |
| Per-partition byte rate | Which partition receives the most data; vital when payload sizes vary. |
| Per-partition log size | Which partition grows fastest or consumes the most disk. |
| Per-partition consumer lag | Which partition has a steadily growing backlog of unprocessed records. |
| Produce/fetch request latency | Whether producers or consumers are experiencing high latency. |
| Leader and ISR | Which broker leads the hot partition and whether replicas keep up. |
| Per-broker CPU, disk I/O, network | Identifies which broker or resource is the bottleneck. |

Some default Kafka metrics operate at the client, topic, or broker level rather than exposing granular per-partition traffic. You may need JMX/metrics exporters, platform observability tools, consumer group metrics, and application instrumentation to collect per-partition record/byte rates. The consumer group describe command helps inspect per-partition lag:

```bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group order-projection
```

This command reports current offset, log end offset, and lag per partition for the group; it does not directly measure record rate or byte rate. To inspect leader, replica, and ISR placement for a topic:

```bash
kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --topic orders
```

### Quantifying Skew

Let `R_i` be the record rate or byte rate of partition `i`, across `N` partitions:

```text
average = (R_1 + R_2 + ... + R_N) / N
skew_ratio = max(R_i) / average
```

For example, four partitions with byte rates of 10, 12, 9, and 49 MB/s:

- Average is 20 MB/s.
- Hottest partition is 49 MB/s.
- Skew ratio is 49 / 20 = 2.45.

The hottest partition receives roughly 2.45 times the average. This is an investigation signal, not a universal alert threshold for every system. Set thresholds based on baseline load, broker capacity, SLAs, and lag trends.

Also examine behavior over time. A partition may run hot for a few minutes during a flash sale and then return to normal. Looking only at total log size or a single snapshot can confuse accumulated volume with current throughput.

## 5. Choosing Keys Based on Required Ordering Scope

Sustainable fixes usually begin by re-selecting the key to match actual business invariants.

| Ordering Requirement | Typical Suitable Key | Consequence |
| --- | --- | --- |
| Keep updates for one order ordered | `orderId` | Different orders can run in parallel. |
| Keep transactions for one account ordered | `accountId` | A very active account can still become a hot key. |
| Keep events for one device ordered | `deviceId` | Many devices distribute across partitions. |
| Keep updates per warehouse within a tenant ordered | `tenantId + warehouseId` | Different warehouses for the tenant run in parallel; no tenant-wide order. |
| No per-entity ordering needed | Null key or suitable distribution key | Maximizes spread, though applications get no key-based ordering. |

Never choose a key merely to make partition counts look evenly balanced. Keys must reflect the scope business logic needs serialized. When switching a key from `tenantId` to `orderId`, confirm consumers do not rely on tenant-wide total order.

High key cardinality alone also does not guarantee even distribution. If one key accounts for 80% of traffic while millions of remaining keys share 20%, a hot partition will still exist despite millions of distinct keys. Examine per-key frequency (heavy hitters), not just unique key count.

## 6. Load Distribution Strategies

### 6.1. Use a More Granular Key

If business logic needs ordering per order, use `orderId` instead of `tenantId`. This is typically the simplest way to spread load across independent entities.

For example:

- Before: `key = tenantId`
- After: `key = tenantId + "#" + orderId`

If `orderId` is already globally unique, using `orderId` alone may suffice. Use a composite key when namespacing or distinguishing identical IDs across tenants is required.

This does not spread a single high-traffic entity. If all records still share the same `orderId`, they still enter one partition.

### 6.2. Shard a Hot Key Using a Stable Sub-Key

When one tenant has many orders and ordering is only required per order, the tenant can be split into multiple shards derived from `orderId`. Events for the same order always get the same shard; different orders spread across shards.

Example with 16 shards:

```java
int shardCount = 16;
int shard = Math.floorMod(orderId.hashCode(), shardCount);
String key = tenantId + "#" + shard;
```

Records for an order with the same `orderId` always compute the same shard. However, different orders may share a shard and have no total ordering across shards. The partitioner still hashes the composite key to pick a partition; verify actual distribution because multiple shards can still hash to the same partition depending on partition count and shard choice.

This is a data-contract change. Consumers must know how shards are computed if they reconstruct keys or aggregate data. Shard count should be explicitly configured, kept stable, and changed deliberately; changing the shard count can send new events for the same entity to a different partition.

### 6.3. Use Null Keys When Key Ordering Is Unnecessary

If records do not require per-entity ordering, omit the key so the producer distributes records using its keyless strategy. The default Java producer uses sticky partitioning for null-key records to pack batches efficiently before rotating partitions per client policy.

This can smooth distribution when keys cause skew, yet consumers lose key-based ordering guarantees. Use it only when business logic permits independent event processing or has another sorting/synchronization mechanism.

### 6.4. Isolate Heavy Tenants or Special Workloads into Separate Topics

If a tenant or event group generates massive traffic with operational characteristics distinct from the rest, isolate it into a dedicated topic. Separate topics allow independent partition counts, retention, quotas, ACLs, and consumers.

For example:

- `orders-standard`: most tenants with moderate traffic.
- `orders-large-tenant`: heavy tenant requiring a dedicated consumer pool.

Topic isolation contains noisy neighbors and enables independent load management. However, topic counts, partitions, ACLs, dashboards, and operational overhead increase. Define clear criteria for moving tenants in or out of dedicated streams, and avoid one-topic-per-customer if customer counts are large.

### 6.5. Increase Partition Count When Sufficient Independent Keys Exist

Increasing partitions can raise consumer group parallelism and give distinct keys more destinations. However, increasing partitions never solves a hot key: one key still maps to one partition at a time.

Additionally, when partition count changes, hash-to-partition results can change. Old records stay in old partitions while new records may move to new partitions. If the system relies on per-key ordering across the data lifecycle, carefully evaluate partition scaling.

### 6.6. Rebalance Leaders and Replicas Across Brokers

If the root issue is broker skew, consider partition reassignment or leader balancing to distribute broker load. This relieves overloaded brokers when too many partition leaders sit on one node.

However, moving a hot partition to another broker only relocates the load. It does not subdivide that partition's traffic. If the bottleneck is a hot key inside one partition, fix it via key design or stream architecture.

## 7. The Core Trade-Off: Load Distribution vs. Ordering

Kafka guarantees order within one partition. When splitting a hot key into multiple shards, records within the same shard remain ordered, while ordering across shards is not guaranteed.

Example tenant with 16 shards:

- Order A maps to shard 3.
- Order B maps to shard 11.
- Events for A and B can be processed in parallel.
- You cannot assume A's event is always processed before B's solely because A's timestamp is earlier.

If business logic requires strict tenant-wide ordering, spreading the whole tenant across multiple partitions breaks that guarantee. Verify whether tenant-wide ordering is truly required or whether ordering per order, account, or finer entity suffices.

When global ordering is genuinely mandatory, options typically include accepting a single sequential stream with bounded throughput, using a sequencer/coordinator to assign order, or redesigning business flows into independent streams followed by result aggregation. No partitioner configuration can split a sequentially dependent chain across multiple partitions while automatically preserving total order.

### Re-Aggregating After Fan-Out

A common pattern is sharding an input stream for parallel processing and then using Kafka Streams or a consumer to aggregate results. Yet if the final step must update a single state under the same hot key, that aggregation step can itself become a hot partition.

To avoid pushing the bottleneck downstream, consider:

- Windowed aggregation if business rules allow time-windowed summaries.
- Maintaining per-shard state and merging only at query time.
- Generating snapshots or rollups on a schedule instead of synchronously on every event.
- Using a controlled sequential merge step if final output strictly requires total ordering.

## 8. Implementation Example with Java/Spring Kafka

Suppose a large tenant has thousands of orders. The requirement is per-order event ordering without needing tenant-wide order. Combine `tenantId` with a shard computed from `orderId`.

```java
public record OrderEvent(
        String tenantId,
        String orderId,
        String eventType,
        Instant occurredAt
) {}
```

Producer:

```java
@Service
public class OrderEventPublisher {
    private static final int SHARD_COUNT = 16;

    private final KafkaTemplate<String, OrderEvent> kafkaTemplate;

    public OrderEventPublisher(
            KafkaTemplate<String, OrderEvent> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public CompletableFuture<SendResult<String, OrderEvent>> publish(
            OrderEvent event) {

        int shard = Math.floorMod(
            event.orderId().hashCode(),
            SHARD_COUNT
        );

        String key = event.tenantId() + "#" + shard;

        return kafkaTemplate.send("orders", key, event);
    }
}
```

Events with the same `orderId` always produce the same shard and key. Different orders within the same tenant distribute across shards. The default partitioner hashes the key to choose a partition.

This example fits only when ordering is per order. If tenant-wide ordering is required, sharding violates that constraint. In production, externalize shard count as versioned configuration, log/emit shard metrics for debugging, and verify actual distribution before shifting traffic.

### Keeping Business Keys Separate from Sharding Keys

Another option is keeping `orderId` inside the value while using a composite key for partitioning:

```text
Kafka key: tenantId#shard
Value:
{
  "tenantId": "tenant-MEGA",
  "orderId": "ORD-1001",
  "eventType": "OrderPaid"
}
```

Consumers must read `orderId` from the payload to update the right order's state. Never assume the Kafka key always equals the primary business ID once sharding is introduced.

## 9. Actions That Do Not Fix Hot Keys

| Action | Why It Is Insufficient |
| --- | --- |
| Only increasing partition count | The same key still maps to one partition at a time. |
| Only adding more consumers | Within one consumer group, a partition is assigned to at most one consumer at a time; extra consumers cannot split one partition into multiple threads. |
| Only increasing `batch.size` or `linger.ms` | Improves request efficiency, but does not distribute write load of a hot key. |
| Only enabling compression | Reduces transmitted/stored bytes in some workloads, but does not split processing load; may raise CPU usage. |
| Only moving the leader to another broker | Moves which broker bears the load, without splitting the hot partition. |
| Adding random suffixes to keys arbitrarily | Spreads load, yet breaks per-entity ordering and complicates retries/aggregation. |

Those measures still help other bottlenecks—for instance, adding consumers helps when underutilized partitions exist, and compression helps when network or disk is saturated. Always diagnose the true root cause before choosing a fix.

## 10. Production Hot-Partition Remediation Runbook

Follow these steps to reduce risk when modifying a live system:

1. **Scope the issue:** record the topic, partition, leader broker, consumer group, and when heat symptoms started.
2. **Measure load:** compare record rate, byte rate, log growth, and lag across partitions; pinpoint which metric is skewed.
3. **Identify heavy hitters:** sample key frequencies in the application or observability pipeline. Avoid logging full payloads if sensitive; log masked/hashed keys and counts only.
4. **Confirm ordering:** verify whether business logic requires ordering by tenant, account, order, device, or independent records.
5. **Choose a strategy:** re-key, composite key, stable sharding, topic isolation, partition scaling, or broker rebalancing depending on root cause.
6. **Assess migration:** plan how consumers handle old/new keys, events for the same entity split across partitions, replays, and duplicates.
7. **Load test:** run representative traffic with production-like key skew; measure p95/p99 latency, byte rate, lag, CPU, disk, and network.
8. **Roll out gradually:** shift a portion of traffic, monitor skew ratio and lag, then expand.
9. **Verify post-change:** confirm ordering within committed boundaries, record counts, duplicates, deserialization errors, and replay readiness.

For immediate pressure relief, you can apply producer rate limiting, backpressure at ingestion, or isolate the heavy tenant. These are shock absorbers while redesigning keys or streams; monitor upstream queues and latency so backlogs do not simply spill into another system.

## 11. Hands-On Lab: Simulating Key Skew and Comparing Sharding

Run on a test cluster with topic `orders-skew-lab` configured with 12 partitions. Build a producer emitting events with this distribution:

- 90% of records belong to `tenant-MEGA`.
- 10% of remaining records split evenly across many smaller tenants.
- Each tenant has many `orderId`s.
- Use comparable payload sizes so record rate and byte rate are comparable.

### Run A: Tenant Key

Send records with key:

```text
key = tenantId
```

Observe which partition receives `tenant-MEGA` data, record rates, and consumer lag. Record the skew ratio.

### Run B: Order Key

Send the same event set with key:

```text
key = tenantId + "#" + orderId
```

Check whether events for the same order remain on the same partition, and across how many partitions `tenant-MEGA`'s load spreads.

### Run C: Sharded Key

Use 16 stable shards computed from `orderId`:

```text
shard = floorMod(hash(orderId), 16)
key = tenantId + "#" + shard
```

Compare partition load and verify per-order ordering. Note that 16 shards do not guarantee each shard maps to a distinct partition; the partitioner still hashes the key and modulo by the topic's partition count determines placement.

### Results Table

| Keying Strategy | Hottest Partition (records/s) | Average Partition (records/s) | Skew Ratio | Preserved Ordering |
| --- | ---: | ---: | ---: | --- |
| `tenantId` | — | — | — | Per tenant |
| `tenantId#orderId` | — | — | — | Per order |
| `tenantId#shard` | — | — | — | Per shard; same order shares shard |

Fill in metrics from actual runs. Beyond skew ratio, compare p99 producer latency, consumer lag, broker/consumer CPU, and processing time. A partitioning strategy is suitable only when load distributes more evenly while still honoring business ordering and query requirements.

## 12. Key Takeaways

- A hot partition receives or serves significantly higher load than sibling partitions; measure record rate, byte rate, log growth, and consumer lag together.
- Key skew happens when a few keys dominate frequency. Hash partitioners do not balance by traffic weight per key.
- Increasing partition counts never splits a single hot key; identical keys still route to one partition at a time.
- Choose keys according to the ordering scope truly needed. If only per-order order is required, `orderId` typically fits better than `tenantId`.
- Sharding a hot key increases parallelism at the cost of losing order across shards. Apply only when business rules allow.
- Leader balancing resolves broker skew, not the load of a single hot partition.
- Measure load, identify heavy hitters, verify ordering, and test with realistic data distributions before modifying production.

Distributing load in Kafka is a balancing act between parallelism and event ordering. Good design starts by asking at what level business logic needs ordering, then chooses keys, shard counts, and partition counts accordingly. When keys reflect true independent processing units, Kafka exploits multiple partitions effectively without breaking stream semantics.
