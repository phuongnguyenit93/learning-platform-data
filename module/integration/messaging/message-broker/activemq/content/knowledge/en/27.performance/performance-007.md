# Estimating Backlog Capacity, Recovery Speed, and Time to Queue Exhaustion

> **Chapter:** Performance  
> **Scope:** Quantifying message/byte backlogs, consumption capacity, post-outage drain times, and when a broker hits memory/store/disk limits on **Apache ActiveMQ Classic** and **ActiveMQ Artemis**. Focuses on measurement models, sizing formulas, bounded load probes, dashboards, and operational decisions. Configuration numbers are illustrative; actual capacity must be measured using the target environment's message profile, persistence mode, transactions, consumers, and storage.

## 1. Backlog Is a Quantity with a Rate of Change

Seeing 100,000 messages in a queue is not enough to conclude the broker is about to fill up. If each message is only a few hundred bytes and consumers outpace producers, the backlog may be safe. Conversely, 2,000 messages carrying multi-MiB payloads can consume significant disk and take a long time to drain.

To assess accurately, monitor simultaneously:

- **Message backlog:** count of messages waiting to be processed/ACKed.
- **Byte backlog:** total payload and overhead bytes the broker must retain.
- **Ingress rate (λ):** rate at which messages are enqueued/accepted.
- **Egress/ACK rate (μ):** rate at which messages are processed and confirmed complete.
- **Oldest-message age:** age of the oldest waiting message; reflects accumulated delay.
- **In-flight/delivering:** messages dispatched to consumers but not yet ACKed/committed.
- **Remaining capacity:** broker/store/page/filesystem space that can still be used safely.

```mermaid
flowchart LR
    P["Producers<br/>ingress λ"] --> Q[("Queue / Address<br/>backlog B")]
    Q --> C["Consumers<br/>ACK rate μ"]
    Q --> D["Persistent store / paging"]
    C --> R["Downstream DB / service"]
    M["Metrics: count, bytes,<br/>age, in-flight, disk"] -.-> Q
```

If `λ > μ` over an interval, backlog grows. If `μ > λ`, backlog shrinks. If both rates are nearly equal, the queue may appear steady for minutes yet lack sufficient headroom to recover after an outage.

**Never use `QueueSize` alone for sizing.** Queue count ignores payload sizes, in-flight messages, DLQs, durable topic subscriptions, and journal/page overhead. You need **counts, bytes, rates, and time**.

## 2. Mathematical Model for Backlog

### 2.1 Message Backlog When Consumers Stop

Let:

- `B0`: pending message count at start time.
- `λ`: ingress rate in messages/second.
- `μ`: ACK rate in messages/second.
- `T`: measurement interval in seconds.

Over a window where rates are relatively steady:

```text
ΔB = (λ - μ) × T
B(T) = max(0, B0 + ΔB)
```

If consumers stop completely, `μ = 0`:

```text
B_after_outage = B0 + λ × T_outage
```

Example: a queue holds 20,000 messages; producers keep sending 350 msg/s while consumers are down for 12 minutes. New backlog is approximately:

```text
T = 12 × 60 = 720 s
B = 20,000 + 350 × 720
  = 272,000 messages
```

This is a linear approximation. If producers hit flow control, rate limits, or upstream stops sending, actual ingress differs. If consumers stay partially active, replace `μ=0` with the actual ACK rate during the outage.

### 2.2 Byte Backlog and Message Size

Let `Savg` be the average message size measured at the broker or estimated from wire/persisted representation. Byte backlog is approximately:

```text
B_bytes ≈ B_messages × Savg
growth_bytes_per_sec ≈ λ × S_in - μ × S_out
```

Where `S_in` is the average size of arriving messages and `S_out` is the average size of ACKed messages. Do not assume they are equal: consumers may finish small/fast messages first while large messages lag, or vice versa.

Example with 272,000 messages and 4 KiB average payload:

```text
Payload backlog ≈ 272,000 × 4,096
                = 1,114,112,000 bytes
                ≈ 1.04 GiB
```

This is only a **payload estimate**. Real stores also hold headers/properties, journal records, indexes, transaction metadata, page/segment overhead, replication, and file allocations. Measure the storage factor on your actual workload:

```text
storage_factor = measured_store_growth_bytes
                 / acknowledged_or_pending_payload_bytes

estimated_store_bytes = payload_backlog_bytes × storage_factor
```

Measure this factor across multiple batches and payload sizes; never reuse one generic factor across different brokers, persistence adapters, or protocols.

### 2.3 Topic Fan-Out and Subscription Backlog

On a topic, one publication may be retained for multiple durable subscriptions. If an event is retained by `N` independent subscriptions, logical retained volume scales with the sum of subscription backlogs:

```text
topic_retained_backlog_bytes
  ≈ Σ(subscription_i_pending_messages
      × subscription_i_avg_message_bytes)
```

Do not mechanically multiply topic message counts by online subscriber count. Count only queues/subscriptions that actually retain copies or references under broker semantics, including offline durable subscribers. Verify queue/address mappings, subscription backlogs, and storage implementation to avoid double-counting.

### 2.4 In-Flight Is Not Pending, Yet Still Incomplete Work

Consumers can receive messages before ACKing/committing. Brokers typically report `InFlightCount` (Classic) or delivering count (Artemis) separately. Watching only pending queue size can make backlog look like it is shrinking while many messages are still mid-processing and eligible for redelivery on crash.

For capacity and processing SLAs, track:

```text
work_not_completed
  = pending_messages + in_flight_or_delivering_messages
```

With long transactions or large prefetch, in-flight counts can be substantial. Do not add in-flight directly into disk backlog as if all of it sits identically in the queue journal; use it to gauge **uncompleted work** and redelivery exposure.

## 3. Calculating Post-Outage Recovery Time

### 3.1 Drain Time When Consumers Return

When broker/consumers recover, consumers must drain the old backlog alongside newly arriving messages. Given:

- `Bpeak`: backlog when the outage ends.
- `λnormal`: ongoing ingress rate during recovery.
- `μrecovered`: actual ACK rate after recovery.

Approximate drain time:

```text
net_drain_rate = μrecovered - λnormal

if net_drain_rate <= 0:
    backlog does not shrink
else:
    T_drain ≈ Bpeak / net_drain_rate
```

Example: backlog of 272,000 messages; normal ingress 350 msg/s; recovered consumers ACK 900 msg/s:

```text
net_drain_rate = 900 - 350 = 550 msg/s
T_drain ≈ 272,000 / 550
        ≈ 494.5 s
        ≈ 8.24 minutes
```

If consumers only reach 300 msg/s, `μrecovered < λnormal`; the queue keeps growing even though the service reports "UP." That is why recovery targets must require **recovery throughput exceeding ingress**, not merely successful process restarts.

### 3.2 Calculating Required Capacity to Drain Within a Deadline

To clear backlog `Bpeak` within `Ttarget` seconds while ingress continues at `λnormal`:

```text
μ_required >= λnormal + (Bpeak / Ttarget)
```

Example: draining 272,000 messages within 10 minutes (600 seconds) while ingress remains 350 msg/s:

```text
μ_required >= 350 + (272,000 / 600)
           >= 803.34 msg/s
```

Use **measured ACK rates under realistic load** with a safety margin; never treat a single-producer benchmark as production consumer capacity. Downstream DB/APIs, lock contention, batch size, transaction commits, prefetch, message size, and ordering keys can all reduce `μrecovered`.

### 3.3 Consumer Concurrency Does Not Scale Linearly Forever

A rough approximation:

```text
μ_total ≈ N_effective_consumers × μ_per_consumer
```

However, `N_effective_consumers` may be smaller than process/pod count:

- Only one consumer on a queue is effectively active due to configuration, locks, or ordering constraints.
- Database connection pools or downstream rate limits become the bottleneck.
- High consumer prefetch increases in-flight counts and memory without speeding up processing.
- Adding consumers triggers DB, CPU, or storage contention, or alters ordering semantics.
- Topic subscriptions hold independent backlogs and cannot be drained by scaling consumers on another queue.

Benchmark across concurrency levels (1, 2, 4, 8…) while measuring ACK rate, p95/p99 latency, DB saturation, in-flight counts, and redeliveries. Pick the point with the **highest net drain rate where downstream stays stable**.

### 3.4 Recovery Must Include Startup and Reconnect Time

Total recovery time is more than just draining:

```text
T_recovery_total
  = T_detect
  + T_promote_or_restart
  + T_client_reconnect
  + T_consumer_warmup
  + T_drain
```

Measure each component to find the bottleneck. If broker promotion takes 8 seconds while client reconnect/backoff takes 90 seconds, tuning journal recovery will barely improve RTO.

## 4. Estimating Time to Queue/Store/Disk Exhaustion

### 4.1 Capacity Is More Than the Configured Limit

Safe usable capacity must reserve space for active journal files, compaction/checkpoints, logs, backups, metadata, page files, and co-located workloads on the same volume.

```text
physical_usable_bytes
  = filesystem_capacity_bytes
    - reserved_free_bytes
    - other_workload_bytes

usable_store_capacity_bytes
  = min(broker_store_limit_bytes, physical_usable_bytes)
    # only when the broker has a store limit with matching semantics

remaining_capacity_bytes
  = usable_capacity_bytes - current_usage_bytes
```

Where:

- `broker_store_limit_bytes`: persistent store cap such as Classic `storeUsage`, if configured. **Do not treat Artemis `max-size-bytes` or `page-size-bytes` as disk limits**; they govern address memory/paging behavior, not filesystem quotas.
- `filesystem_capacity_bytes`: actual mounted filesystem size backing store/paging.
- `reserved_free_bytes`: operational headroom reserved for broker recovery, journal rotation, compaction, and incident response.
- `other_workload_bytes`: logs, backups, snapshots, non-broker files, or other datasets sharing the volume.

`usable_store_capacity_bytes` is only meaningful when the broker limit and physical store span the exact same scope. When no matching broker store limit exists (e.g., Artemis paging filesystem), use `physical_usable_bytes` and monitor address memory policies separately. If broker store and paging reside on **two separate volumes**, calculate each volume independently. With shared filesystems/replication, account per node and shared pool; never add two replicas' capacities as if they were one combined write pool.

### 4.2 Time-to-Exhaustion

When byte usage grows at a steady positive rate `g`:

```text
time_to_exhaustion_seconds
  = remaining_capacity_bytes / g_bytes_per_second
```

When backlog bytes grow from ingress and egress:

```text
g_bytes_per_second
  ≈ λ × S_in × storage_factor_in
    - μ × S_out × reclaim_factor
```

This is an approximate model. Actual storage reclamation lags across journal segments, checkpoints, paging/depaging, and ACK cleanup. For reliable alerting, **measure the actual slope of disk/store/page usage** over time windows, then cross-check against the rate model for explanation.

Example: volume has 120 GiB usable left; usage is growing at 180 MiB/s:

```text
remaining = 120 × 1024 = 122,880 MiB
time_to_exhaustion = 122,880 / 180
                   ≈ 682.7 seconds
                   ≈ 11.4 minutes
```

This is an urgent alert if expanding disk, throttling ingress, or restoring consumers takes longer than 11 minutes. Never wait for usage to reach 100% before declaring an incident.

### 4.3 Do Not Extrapolate from One Short Window

Growth rates fluctuate due to:

- Batch commits, journal rotation, checkpoints, and compaction.
- Consumer drains or backlog shifting to DLQ.
- Skewed message size distributions (occasional huge payloads).
- Offline durable subscriptions and topic fan-out.
- Backups/snapshots or log rotation on the same volume.
- Paging/depaging and caching causing disk I/O/bytes to oscillate.

Use multiple windows (e.g., 5 minutes, 30 minutes, 2 hours) and matching time-of-day baselines for periodic workloads; trigger alerts from **conservative estimates** over representative windows after checking trends. When the rate is negative or near zero, never report time-to-full as infinite certainty.

### 4.4 Sizing Volumes from an Outage Budget

If the system must survive a consumer outage of `Toutage`, ingress `λ`, and average payload `Savg`:

```text
backlog_payload_bytes
  ≈ λ × Toutage × Savg

required_store_bytes
  ≈ backlog_payload_bytes × storage_factor
     + baseline_store_bytes
     + safety_reserve_bytes
```

For multiple queues/addresses, size each stream by its profile and sum backlogs sharing a volume; add DLQs, durable subscriptions, in-flight/recovery overhead, and backups if sharing the filesystem. Sizing must include **drain capability**: having enough disk to store a backlog does not guarantee consumers can drain it within SLA.

## 5. Measure Real Values Instead of Guessing Storage Factor and Throughput

### 5.1 Baseline Values to Capture Before Load Testing

Record on an empty or steady-state broker:

| Group | Baseline Values |
|---|---|
| Broker | Product/version, persistence adapter, address/queue policy, HA mode |
| JVM/OS | Max/used heap, RSS, container limits, CPU, thread count |
| Storage | Store/page/temp paths, filesystem size/free, inodes, I/O latency |
| Destination | Queue/address size/count, consumer count, durable subscriptions |
| Message | Delivery mode, payload size distribution, header/property profile |
| Producer | Client count, send rate, transaction batch, retry behavior |
| Consumer | Concurrency, prefetch, batch/transaction, downstream latency |
| Metrics | Enqueue/dequeue/ACK rates, pending/in-flight, oldest age, store/page growth |

A benchmark with small non-persistent messages and one local consumer cannot predict capacity for a persistent workload with large payloads and DB commits.

### 5.2 Estimating the Storage Factor

On an isolated lab broker:

1. Record baseline bytes on the exact store/page volume.
2. Send a batch with a known message count and payload size, using production-expected delivery mode and transaction batch.
3. Wait for the broker to finish persistence/flushes per workload semantics and measure folder/volume growth.
4. Compute `storage_factor` as **added bytes / sent payload bytes**.
5. Repeat across several payload sizes (e.g., 1 KiB, 16 KiB, 256 KiB), batch sizes, and consumer states.
6. Drain messages, wait for cleanup/compaction, and record **peak allocated bytes** separately from **steady-state retained bytes**.

Do not take journal directory size immediately after ACK as the storage factor; segments may still contain unrelated records or await cleanup.

### 5.3 Estimating Consumer ACK Rate

Run consumers with identical:

- Consumer/session counts and prefetch.
- Transaction batch size and commit frequency.
- Message payload distribution.
- DB/API latency, indexes/locks, and connection pools.
- Retry/redelivery and ordering constraints.

Measure `ACK rate = committed_messages / elapsed_seconds`; never treat `receive()` calls as completed throughput. With transacted sessions, count messages only after `Session.commit()` succeeds. If downstream DB commits before JMS ACK, measure both business commits and JMS commits to quantify the duplicate window.

### 5.4 Bursts vs. Steady State Are Different Tests

**Steady-state:** `λ` stays comfortably below `μ` to absorb jitter; queues do not grow long-term.

**Burst:** `λ` temporarily exceeds `μ`; measure peak backlog and post-burst drain time.

**Outage:** `μ=0` or drops sharply; size for consumer downtime and reconnect delays.

**Recovery:** consumer capacity rises so `μrecovered > λnormal`; measure net drain rate, not just gross ACK rate.

A system with healthy steady state can still fail when bursts/outages exhaust disk before consumers recover.

## 6. Classic and Artemis: Collecting Metrics at the Right Layer

### 6.1 ActiveMQ Classic

On Classic, monitor the broker-level Usage Manager alongside destination-level backlog:

| MBean/Group | Common Attributes | Unit/Meaning |
|---|---|---|
| BrokerView | `MemoryPercentUsage` | % of broker memory usage manager |
| BrokerView | `StorePercentUsage` | % of store usage manager |
| BrokerView | `TempPercentUsage` | % of temporary usage manager |
| BrokerView | `CurrentConnectionsCount` | Active client connections |
| QueueView | `QueueSize` | Pending messages per queue view |
| QueueView | `InFlightCount` | Dispatched but unACKed messages |
| QueueView | `EnqueueCount` / `DequeueCount` | Cumulative counters; take delta over time for rates |
| QueueView | `ConsumerCount` | Consumers attached to the queue |

ObjectName/attribute names and statistical scopes can vary across Classic releases and JMX/exporter plugins. Verify MBeans on your actual broker; never take one queue metric and label it broker-wide. `EnqueueCount` is a cumulative counter, **not msg/s**; divide delta by elapsed time.

Combine JMX with:

- Actual KahaDB directory size and filesystem free space.
- Disk write latency, free bytes/inodes.
- Send latency/blocked producers and consumer ACK rate.
- Queue age, pending/in-flight, DLQ, and durable subscriptions.

`StorePercentUsage` reflects the usage manager relative to the configured store limit; it **does not tell you** how many physical bytes remain on the volume if logs/backups share it or if the configured limit differs from real disk capacity.

### 6.2 ActiveMQ Artemis

Artemis separates addresses and queues, so collect metrics at both levels:

| Object | Metrics to Use | Question |
|---|---|---|
| Broker | Global memory usage/limit, connection count, disk/HA state | Does the broker still have overall headroom? |
| Address | Address size, message count, page count/bytes | Which address is paging and growing fast? |
| Queue | Message count, delivering count, consumer count, added/acknowledged | Which consumers are falling behind? |
| Journal | File count/bytes, I/O latency, recovery/compaction | Is persistence bottlenecking or growing abnormally? |
| Large-message store | File count/bytes | Are large payloads holding disk after ACK? |
| Filesystem | Free bytes/inodes, latency, errors | How much physical capacity remains? |

Management API/JMX attributes and metrics plugins vary by version. Use a compatible broker management interface or exporter; normalize metric names/units in observability so dashboards never mix bytes with counts or percentages. For topics/MULTICAST, inspect **each subscription queue**, not just the aggregate address, when assessing consumer backlog.

### 6.3 Notes When Comparing Classic and Artemis

| Question | Classic | Artemis |
|---|---|---|
| Broker memory pressure | SystemUsage memory | Global/address memory policy |
| Persistent capacity | StoreUsage + persistence adapter + filesystem | Journal, paging, large-message store + filesystem |
| Temporary pressure | TempUsage/cursor behavior | Queue/address lifecycle, memory/paging; no direct TempUsage equivalent |
| Backlog count | QueueSize, InFlightCount | Queue message count, delivering count |
| Topic backlog | Durable subscription destinations | Multicast subscription queues |
| Backpressure | Producer flow control/resource limits | PAGE/BLOCK/FAIL/DROP address full policy |

Never equate `StorePercentUsage=80%` with `address size=80 MiB`. One is a percentage of a usage manager; the other is an address byte size. Translating dashboards between brokers must preserve **semantics and units**, not just rename metrics.

### 6.4 Configuring Limits and Policies for Metric Correlation

Classic: place inside `<broker>` in `activemq.xml`; merge into existing `<systemUsage>`, never create duplicate blocks:

```xml
<systemUsage>
    <systemUsage>
        <memoryUsage>
            <memoryUsage limit="512 mb"/>
        </memoryUsage>
        <storeUsage>
            <storeUsage limit="80 gb"/>
        </storeUsage>
        <tempUsage>
            <tempUsage limit="20 gb"/>
        </tempUsage>
    </systemUsage>
</systemUsage>
```

Values are illustrative. `storeUsage limit` must be smaller than filesystem capacity after subtracting logs, indexes, backups, and reserves. `memoryUsage limit` is not `-Xmx`; leave heap headroom for broker objects/GC and the rest of the JVM. On Classic, watch all three Usage Managers alongside queue counters; never let one stand in for the others.

Artemis: example address policy inside `<core>` of `broker.xml`:

```xml
<global-max-size>536870912</global-max-size>

<address-settings>
    <address-setting match="orders.#">
        <max-size-bytes>67108864</max-size-bytes>
        <page-size-bytes>10485760</page-size-bytes>
        <address-full-policy>PAGE</address-full-policy>
    </address-setting>
</address-settings>
```

`global-max-size` caps broker-wide memory; `max-size-bytes` and `page-size-bytes` apply to matching addresses. `PAGE` spills messages to the paging store once the address hits its memory threshold, yet **does not cap paging filesystem usage**. With `BLOCK`/`FAIL`, applications must handle blocked sends/exceptions; never switch to `DROP` without an explicit decision accepting message loss.

### 6.5 Computing Rates Properly from Counters

Given cumulative counters scraped at two timestamps:

```text
enqueue_rate = (enqueue_count_t2 - enqueue_count_t1) / (t2 - t1)
ack_rate     = (ack_or_dequeue_count_t2 - ack_or_dequeue_count_t1)
               / (t2 - t1)
```

If counters reset due to broker restart, process restart, or exporter reset, detect the reset before computing deltas. Never divide the current counter by uptime when traffic is bursty or counters have rolled over.

## 7. Lab: Bounded Load Generator and Consumer Drain Probe

The goal is to measure ingress rate, ACK rate, and byte growth on a dedicated queue without filling the broker. The example uses **ActiveMQ Classic 5.x, Java 17, Gradle 8.x, and `javax.jms`**. For Artemis/Spring Boot 3, use the Artemis Jakarta JMS client and matching protocol; never swap only the broker URL while keeping the Classic client.

### 7.1 Project Layout and Dependencies

`settings.gradle`:

```groovy
rootProject.name = 'activemq-backlog-probe'
```

`build.gradle`:

```groovy
plugins {
    id 'java'
    id 'application'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation 'org.apache.activemq:activemq-client:5.18.3'
    runtimeOnly 'org.slf4j:slf4j-simple:1.7.36'
}

application {
    mainClass = 'lab.BacklogProbe'
}
```

Versions serve as API anchors, not claims of latest or production-approved releases. Queue `lab.capacity.probe` must be pre-created; the lab broker needs adequate space, JMX/metrics enabled, and no real data.

### 7.2 Java Probe Sending Persistent Messages at a Bounded Rate

Create `src/main/java/lab/BacklogProbe.java`:

```java
package lab;

import java.time.Instant;
import java.util.concurrent.locks.LockSupport;
import javax.jms.Connection;
import javax.jms.DeliveryMode;
import javax.jms.JMSException;
import javax.jms.Message;
import javax.jms.MessageConsumer;
import javax.jms.MessageProducer;
import javax.jms.Queue;
import javax.jms.Session;
import javax.jms.TextMessage;
import org.apache.activemq.ActiveMQConnectionFactory;

public final class BacklogProbe {
    private static final String QUEUE = "lab.capacity.probe";
    private static final int COMMIT_BATCH = 100;

    private BacklogProbe() { }

    public static void main(String[] args) throws Exception {
        if (args.length == 0
                || ("send".equals(args[0]) && args.length != 4)
                || ("drain".equals(args[0]) && args.length != 2)
                || (!"send".equals(args[0]) && !"drain".equals(args[0]))) {
            usage();
            return;
        }

        String mode = args[0];
        String url = env("BROKER_URL", "tcp://127.0.0.1:61616");
        String user = System.getenv("BROKER_USER");
        String password = System.getenv("BROKER_PASSWORD");
        ActiveMQConnectionFactory factory =
                new ActiveMQConnectionFactory(url);

        Connection connection = user == null || user.isBlank()
                ? factory.createConnection()
                : factory.createConnection(user, password);
        try {
            connection.start();
            Session session = connection.createSession(
                    true, Session.SESSION_TRANSACTED);
            try {
                Queue queue = session.createQueue(QUEUE);
                if ("send".equals(mode)) {
                    send(session, queue,
                            Integer.parseInt(args[1]),
                            Integer.parseInt(args[2]),
                            Double.parseDouble(args[3]));
                } else {
                    drain(session, queue, Integer.parseInt(args[1]));
                }
            } finally {
                session.close();
            }
        } finally {
            connection.close();
        }
    }

    private static void send(
            Session session, Queue queue, int count,
            int payloadBytes, double targetRate) throws Exception {
        if (count < 1 || count > 50_000
                || payloadBytes < 1 || payloadBytes > 256 * 1024
                || targetRate < 0.1 || targetRate > 10_000) {
            throw new IllegalArgumentException(
                    "count=1..50000, payloadBytes=1..262144, "
                    + "rate=0.1..10000 msg/s");
        }

        MessageProducer producer = session.createProducer(queue);
        producer.setDeliveryMode(DeliveryMode.PERSISTENT);
        // ASCII payload: char count approximates UTF-8 body byte count.
        String body = "x".repeat(payloadBytes);
        long intervalNanos = (long) (1_000_000_000d / targetRate);
        long nextSendAt = System.nanoTime();
        int pending = 0;
        long started = System.nanoTime();

        try {
            for (int sequence = 1; sequence <= count; sequence++) {
                TextMessage message = session.createTextMessage(body);
                message.setStringProperty("probeRun", "capacity-lab");
                message.setIntProperty("sequence", sequence);
                message.setLongProperty("createdAtEpochMs",
                        System.currentTimeMillis());
                producer.send(message);
                pending++;

                if (pending == COMMIT_BATCH || sequence == count) {
                    try {
                        session.commit();
                        pending = 0;
                    } catch (JMSException uncertain) {
                        System.err.println(
                                "SEND_COMMIT_OUTCOME_UNKNOWN sequence="
                                + sequence);
                        throw uncertain;
                    }
                }

                nextSendAt += intervalNanos;
                long waitNanos = nextSendAt - System.nanoTime();
                if (waitNanos > 0) {
                    LockSupport.parkNanos(waitNanos);
                } else {
                    // Do not emit catch-up bursts when broker/commit slows down.
                    nextSendAt = System.nanoTime();
                }

                if (sequence % 1000 == 0 || sequence == count) {
                    double elapsed =
                            (System.nanoTime() - started) / 1_000_000_000d;
                    System.out.printf(
                            "%s SENT committedUpTo=%d avgRate=%.1f msg/s%n",
                            Instant.now(), sequence, sequence / elapsed);
                }
            }
        } finally {
            producer.close();
        }
    }

    private static void drain(
            Session session, Queue queue, int maxMessages)
            throws JMSException {
        if (maxMessages < 0 || maxMessages > 1_000_000) {
            throw new IllegalArgumentException(
                    "maxMessages=0..1000000; zero means until idle");
        }
        MessageConsumer consumer = session.createConsumer(queue);
        long started = System.nanoTime();
        long committed = 0;
        int pending = 0;
        try {
            while (maxMessages == 0 || committed + pending < maxMessages) {
                Message message = consumer.receive(1000);
                if (message == null) {
                    if (pending > 0) {
                        session.commit();
                        committed += pending;
                        pending = 0;
                    }
                    // Queue went idle: natural stop condition for a single drain.
                    break;
                }

                pending++;
                if (pending == COMMIT_BATCH
                        || committed + pending == maxMessages) {
                    session.commit();
                    committed += pending;
                    pending = 0;
                    double elapsed =
                            (System.nanoTime() - started) / 1_000_000_000d;
                    System.out.printf(
                            "%s ACK_COMMITTED total=%d rate=%.1f msg/s%n",
                            Instant.now(), committed, committed / elapsed);
                }
            }
            if (pending > 0) {
                session.commit();
                committed += pending;
            }
            double elapsed =
                    (System.nanoTime() - started) / 1_000_000_000d;
            System.out.printf(
                    "DRAIN COMPLETE committed=%d elapsed=%.2fs rate=%.1f%n",
                    committed, elapsed, committed / Math.max(elapsed, 0.001));
        } finally {
            consumer.close();
        }
    }

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank() ? fallback : value;
    }

    private static void usage() {
        System.out.println("send <count> <payloadBytes> <targetMsgPerSec>");
        System.out.println("drain <maxMessages>; 0 means drain until idle");
    }
}
```

The code uses local JMS transactions, sends persistent messages, and commits in batches. The rate is a **target cap**, not guaranteed if broker/commits are slow. `payloadBytes` is the ASCII character count in the body, not actual on-disk record size; headers, journal, indexes, and broker overhead must be measured separately.

### 7.3 Running the Controlled Load Test

```bash
# Generate wrapper and build once.
gradle wrapper --gradle-version 8.10.2
./gradlew installDist

# Send 5,000 messages, 4 KiB body, max 200 msg/s.
./build/install/activemq-backlog-probe/bin/activemq-backlog-probe send 5000 4096 200

# Observe JMX: QueueSize, InFlightCount, EnqueueCount/DequeueCount,
# MemoryPercentUsage, StorePercentUsage, TempPercentUsage.

# Drain up to 5,000 messages, batched transactional ACK.
./build/install/activemq-backlog-probe/bin/activemq-backlog-probe drain 5000
```

On Windows, use `.\gradlew.bat` and the scripts in `build\install\activemq-backlog-probe\bin`. Supply `BROKER_URL`/credentials via environment variables if needed; never hardcode passwords in source or command lines. Run on an empty lab queue, start at a low rate, watch free disk, and stop before safety thresholds.

### 7.4 Measuring Ingress, Egress, and Storage Factor

During sending:

- Compute ingress from `EnqueueCount` delta divided by elapsed time, cross-checked against producer-committed messages.
- Compute egress from `DequeueCount`/committed ACKs, not raw receive counts.
- Sample `QueueSize` and `InFlightCount` periodically; when transacted consumers receive without committing yet, in-flight rises.
- Measure store directory/volume bytes before and after the persistent batch.
- Compute `storage_factor` from actual byte growth divided by payload bytes; repeat across payload sizes and batch sizes.

After draining, wait for cleanup/checkpoints per broker lifecycle and measure again. Record peak disk and steady-state disk separately; journal segments are not always reclaimed the instant a queue empties.

## 8. Worked Example: From Outage to Sizing and Recovery Targets

Suppose a measured workload gives:

| Parameter | Value |
|---|---:|
| Initial backlog `B0` | 25,000 msg |
| Normal ingress `λ` | 420 msg/s |
| Consumer downtime | 900 s (15 minutes) |
| Average payload | 6 KiB/msg |
| Lab-measured storage factor | 1.7 |
| Post-recovery ACK rate `μrecovered` | 950 msg/s |

### 8.1 Backlog at End of Outage

```text
Bpeak = B0 + λ × Toutage
      = 25,000 + 420 × 900
      = 403,000 messages
```

### 8.2 Estimated Payload and Store Capacity

```text
payload_bytes = 403,000 × 6 × 1,024
              = 2,476,032,000 bytes
              ≈ 2.31 GiB

estimated_store_growth
  = 2.31 GiB × 1.7
  ≈ 3.93 GiB
```

With an existing 28 GiB store baseline and a 12 GiB safety reserve, at least ~`28 + 3.93 + 12 = 43.93 GiB` of usable capacity is required for this scenario alone, excluding co-located workloads, DLQs/durable subscriptions, and post-outage growth. Round up capacity per infrastructure standards rather than provisioning tightly to the theoretical figure.

### 8.3 Drain Time

```text
net_drain_rate = 950 - 420 = 530 msg/s
T_drain = 403,000 / 530
        ≈ 760.4 s
        ≈ 12.7 minutes
```

If the SLO requires draining within 10 minutes:

```text
μ_required >= 420 + 403,000 / 600
           >= 1,091.7 msg/s
```

Current consumer capacity of 950 msg/s **misses** the 10-minute target. Either scale consumer/downstream capacity or throttle ingress during the recovery window. Never declare "HA succeeded" merely because the broker came back active in 20 seconds; draining the backlog may still take over 12 minutes.

## 9. Alerts, Dashboards, and SLOs

### 9.1 Minimum Metric Set

| Group | Metric | Purpose |
|---|---|---|
| Backlog | Pending message count + bytes | Quantify remaining work |
| Delivery | In-flight/delivering | Measure dispatched but uncompleted messages |
| Rate | Enqueue/s, ACK/dequeue/s | Compute net growth/drain |
| Age | Oldest pending message age | Detect SLA latency breaches |
| Capacity | Store/page usage, filesystem free bytes | Predict exhaustion time |
| Consumer | Consumer count, processing latency, commit rate | Distinguish dead consumers from slow downstream |
| Failure | Redelivery, expired, DLQ rates | Spot poison messages / retry loops |
| JVM/OS | Heap, RSS, GC, CPU, disk I/O | Locate bottlenecks beyond queue count |

### 9.2 Alerts Should Use Time-Remaining Projections

Example normalized metrics emitted by an operations/exporter layer:

- `broker_store_used_bytes`
- `broker_store_usable_bytes`
- `broker_disk_free_bytes`
- `broker_disk_growth_bytes_per_second`
- `queue_pending_messages`
- `queue_inflight_messages`
- `queue_enqueue_rate_per_second`
- `queue_ack_rate_per_second`

These are **illustrative internal metric names**, not claims of exact names emitted by Classic/Artemis exporters. Configure alerts:

```text
store_ratio = broker_store_used_bytes / broker_store_usable_bytes
store_remaining = broker_store_usable_bytes - broker_store_used_bytes
time_to_store_limit = store_remaining / positive_store_growth_rate

backlog_work = queue_pending_messages + queue_inflight_messages
net_growth = queue_enqueue_rate_per_second
             - queue_ack_rate_per_second
```

Example alert tiers:

| Alert | Suggested Condition | Action |
|---|---|---|
| Backlog growing | `net_growth > 0` sustained for several minutes | Determine producer burst vs. consumer lag |
| Drain impossible | `μrecovered <= λnormal` | No net recovery; shed/throttle ingress or scale capacity |
| Recovery SLO risk | `estimated_drain_time > recovery_deadline` | Enable recovery capacity or controlled ingress throttling |
| Store exhaustion risk | `time_to_store_limit < incident_response_time` | Execute storage/backlog runbook |
| Disk exhaustion risk | `time_to_disk_full < disk_expansion_time` | Expand volume / slow growth before full |
| Old message SLA | `oldest_message_age > business_SLA` | Check downstream, retry loops, and consumer concurrency |

Avoid one-size-fits-all percentage thresholds across brokers. Use hysteresis, sustain windows, safety reserves, and clear owners. Alerting on `store_ratio` without filesystem free space can miss disks filled by logs/backups; alerting on disk free without broker store metrics cannot explain which backlog is growing.

### 9.3 Dashboards Must Preserve Time Series and Partitioning

Organize dashboards by:

1. **Broker/node:** heap/RSS/GC, memory/store/temp or global memory, filesystems, and HA state.
2. **Queue/address:** pending count/bytes, in-flight, oldest age, enqueue/ACK rates, consumer count.
3. **Subscription:** per-durable-subscription backlog, offline subscriber age, and fan-out.
4. **Storage path:** journal, paging, large message, temp, logs/backups per mount point.
5. **Service:** producer send latency, consumer processing/commit latency, DB saturation, and retries.

Never average across all queues or brokers to hide a single rapidly growing destination. Use top-N views sorted by byte growth, oldest age, and time-to-exhaustion.

## 10. Runbook When Backlog Grows or Queues Near Exhaustion

### 10.1 Identify the Cause

1. **Backlog count rising, bytes flat:** likely many small messages or falling ACK rate; check consumer concurrency and downstream latency.
2. **Bytes growing faster than count:** larger payloads, large messages, headers/properties, or fan-out; inspect size distributions.
3. **Pending steady, in-flight high:** consumers received messages but processing/commits are slow, prefetch is high, or transactions are long.
4. **Enqueue rising, ACK near 0:** dead consumers, auth/ACL failures, missing consumers, or downstream outage.
5. **ACK rate high yet oldest age stays high:** newer messages processed first, poison/priority/ordering issues, or backlog sitting in another subscription.
6. **Store/page growing without matching queue count:** journal/index/large messages/other destinations, or space not yet reclaimed.

### 10.2 Ordered Actions

- Throttle producer ingress/bursts via rate limits or upstream backpressure; preserve business event IDs for safe retries.
- Restore consumers and downstream health before scaling; avoid piling more load onto an overloaded DB.
- Scale concurrency in steps while measuring net drain rate and p95/p99; preserve ordering/partition semantics.
- Near disk limits, expand the right volume or drain backlog per workflow; never delete journal/page files.
- Handle DLQ/poison messages per runbook; never bulk-replay without idempotency.
- On Artemis `PAGE`, monitor depaging and disk; on `BLOCK`/`FAIL`, watch producer waits/errors; never switch to `DROP` on data-critical queues.
- Recalculate time-to-exhaustion after every intervention to confirm sufficient response margin.

### 10.3 Decisions When Backlog Exceeds Projected Capacity

If `time_to_exhaustion` is shorter than response time:

1. Declare an incident and assign an incident coordinator.
2. Temporarily throttle or pause non-essential ingress by business priority.
3. Verify consumers/downstream can safely absorb higher load.
4. Expand storage volumes or adjust capacity per approved procedures.
5. Do not restart the broker repeatedly; restarts do not erase persistent backlog.
6. Monitor queues, DLQs, disk, and commit outcomes until growth turns negative or stabilizes safely.

**Never use queue purging as a default capacity relief measure.** Purging loses business messages; execute it only with data-owner approval, captured snapshots/evidence, and recovery procedures if needed.

## 11. Common Estimation Mistakes

| Mistake | Why It Is Wrong | Fix |
|---|---|---|
| Using message count instead of byte backlog | Message sizes vary | Measure payload distribution and storage factor |
| Using producer send rate as accepted ingress rate | Sends can block/reject/roll back | Use broker enqueue counter deltas and commits |
| Using receive count as ACK rate | Receive does not prove commit | Count messages after ACK/transaction commit |
| Assuming producers stop when consumers stop | Upstream may keep publishing | Model outages using measured λ |
| Drain time = backlog / gross consumer rate | Producers continue ingress | Use μ - λ |
| Adding queue depth + in-flight and treating all as disk bytes | In-flight has different semantics from pending | Separate uncompleted work from storage accounting |
| Reusing one storage factor for all payloads | Overhead varies by size/batch/store | Measure across sizes and transaction modes |
| Treating Artemis `PAGE` as infinite capacity | Page files still consume disk | Compute filesystem time-to-full |
| Treating Classic `StorePercentUsage` as free disk | Usage manager differs from filesystem | Monitor both |
| Ignoring durable topic subscriptions | Offline subscribers keep separate backlogs | Account per subscription/queue |
| Omitting DLQs and large-message stores | Failed/large payloads retain disk | Measure retention and bytes separately |
| Extrapolating long-term trends from short averages | Workloads have bursts/seasonality | Use multiple windows, peaks, and safety margins |

## 12. Quantitative Exercises and Acceptance Checklist

### Exercises

1. A queue holds 18,000 messages, ingress is 240 msg/s, and consumer ACK is 190 msg/s. After 25 minutes at constant rates, what is the estimated backlog?
2. During an 8-minute outage, consumers stop completely while producers send 500 msg/s. By how many messages does the backlog grow?
3. Backlog is 150,000 messages, ingress is 200 msg/s, and recovered consumer ACK is 700 msg/s. Approximate drain time?
4. To drain that same backlog in 5 minutes while ingress remains 200 msg/s, what minimum ACK rate is needed?
5. 80,000 messages with 12 KiB average payload and measured storage factor 1.9. Approximate store growth in GiB?
6. Usable store remaining is 35 GiB, usage grows at 95 MiB/s. Approximate time-to-exhaustion?
7. Why does a dropping queue pending count not guarantee topic durable subscription backlogs are also shrinking?
8. Classic `StorePercentUsage` rises while filesystem free space barely changes. What configuration/measurement causes should you inspect?
9. Artemis `PAGE` policy is active; queue count stays steady yet paging bytes grow. What could explain this?
10. Post-outage, ACK rate hits 900 msg/s while ingress is 920 msg/s. Why is there no recovery even though consumers are running?

### Checklist Before Publishing Capacity Numbers

- [ ] Ingress and ACK rates measured via counter/commit deltas, not just app logs.
- [ ] Backlog count, bytes, in-flight, and oldest-message age captured.
- [ ] Message size distribution and storage factor measured on actual broker/version/persistence mode.
- [ ] Accounted for outage duration, bursts, DLQs, durable subscriptions, and large messages.
- [ ] Drain time uses net rate `μ - λ`; if non-positive, explicitly noted that draining is impossible.
- [ ] Store capacity subtracts reserved free bytes, other workloads, and journal/page overhead.
- [ ] Time-to-exhaustion uses multi-window trends with safety reserves.
- [ ] Classic tracks memory/store/temp separately; Artemis tracks global/address/page/journal/filesystem.
- [ ] Consumer throughput benchmarked with real downstream DB/API and transaction semantics.
- [ ] Runbooks exist for ingress throttling, consumer scaling, storage expansion, and DLQ handling.
- [ ] Alerts fire on time-to-limit and recovery deadlines, not just usage percentages.
- [ ] Never purged messages or deleted journal/page files to make metrics look clean.

**Conclusion:** Backlog sizing requires combining **λ, μ, outage duration, payload bytes, and storage factor**. When consumers stop, backlog grows roughly as `λ × T`; on recovery, backlog shrinks only when `μrecovered > λnormal`, with drain time `Bpeak / (μrecovered - λnormal)`. Time to store/disk exhaustion must rely on **remaining usable capacity and measured byte growth rates**, reserving headroom for journals, paging, DLQs, subscriptions, and co-located workloads. Classic requires watching Usage Managers/KahaDB alongside queue counters; Artemis requires watching address/queue/page/journal metrics alongside the filesystem. A credible capacity plan proves both **ability to hold the backlog** and **ability to drain it before the deadline**, not merely that the broker still accepts connections.
