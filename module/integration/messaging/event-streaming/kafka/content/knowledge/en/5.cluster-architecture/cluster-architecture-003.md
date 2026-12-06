# Read flow from consumer to broker

In Kafka, a consumer does not receive messages by connecting to a central queue and waiting for the broker to push each message. The consumer actively sends read requests (fetch) to the broker acting as the leader of each partition assigned to it. Before fetching, the client needs to know broker addresses and leaders via metadata; if participating in a consumer group, it must also coordinate with the group coordinator to receive assignments and store offsets.

Understanding this flow helps explain why consumers need bootstrap servers, why clients must refresh metadata when a broker leader changes, why offsets are committed to the coordinator, and why a consumer group can rebalance when membership changes.

## 1. Components involved in the read flow

A Kafka read flow has several distinct roles:

- **Consumer application:** the application that calls `poll()`, processes records, and decides when to commit offsets.
- **Bootstrap broker:** the first broker the client connects to in order to fetch metadata. This is not necessarily the broker that will serve every fetch.
- **Partition leader:** the broker acting as the leader of the partition; consumers normally send Fetch requests to this broker.
- **Group coordinator:** the broker responsible for managing membership, generation, and offsets of a consumer group.
- **Controller:** the component that manages metadata and cluster state changes, such as leader changes. The controller is not the endpoint receiving every Fetch request from consumers.
- **Replica/follower:** a broker holding a copy of a partition to increase fault tolerance and potentially take over when the leader changes.

Overview diagram:

```mermaid
flowchart TD
    C["Consumer application"] -->|"1. Bootstrap / Metadata"| B["Bootstrap broker"]
    B -->|"Broker + partition leader metadata"| C
    C -->|"2. FindCoordinator / JoinGroup"| G["Group coordinator"]
    G -->|"Membership / assignment coordination"| C
    C -->|"3. Fetch(topic, partition, offset)"| L["Partition leader broker"]
    L -->|"Record batches + watermark"| C
    C -->|"4. Commit offset"| G
    G --> O[("__consumer_offsets")]
    K["Kafka controller"] -. "Manages metadata and leader changes" .-> L
    L -. "Replication" .-> R["Follower replicas"]
```

The group coordinator and partition leader are two different logical roles. A single broker can hold both roles simultaneously for different resources, yet the consumer still performs two types of communication with separate purposes: the coordinator manages the group and offsets; the leader serves partition data.

## 2. Step 1 — Bootstrap and fetch metadata

The application configures `bootstrap.servers` with one or more broker addresses:

```properties
bootstrap.servers=broker-1:9092,broker-2:9092,broker-3:9092
```

This is a list of starting points for the client to connect to the cluster. The client does not need to know the leader of each partition in advance. Once connected to a broker, it can request metadata to learn:

- The list of brokers and their advertised connection addresses.
- Relevant topics and partitions.
- Which broker is currently the leader of each partition.
- Partition replicas and ISR status.
- The current partition count of the topic.

For example, topic `orders` has three partitions:

| Partition | Current leader | Illustrative replicas |
|---|---|---|
| `orders-0` | Broker 1 | Broker 1, 2, 3 |
| `orders-1` | Broker 2 | Broker 2, 3, 1 |
| `orders-2` | Broker 3 | Broker 3, 1, 2 |

A consumer needing to read `orders-0` sends Fetch requests to Broker 1. When reading `orders-1`, it sends requests to Broker 2. A single consumer can fetch multiple partitions from multiple brokers within the same cycle.

**The bootstrap broker is not a proxy for all data.** After receiving metadata, the client typically connects directly to the required leader brokers. If a leader changes, the client receives an appropriate error or detects stale metadata, then refreshes metadata and sends fetches to the new leader.

### 2.1. Why is advertised.listeners important?

Brokers advertise addresses for clients to use after receiving metadata. The `advertised.listeners` value must be reachable from the consumer's network.

For example, an application running inside a Docker network may reach `kafka:9092`, whereas an application running on the host machine needs a listener advertising `localhost:29092`. If the broker returns metadata containing a hostname that only resolves inside containers to an external client, the client may bootstrap successfully but fail to fetch.

When debugging, check all of the following:

- Addresses in `bootstrap.servers`.
- The listener the client connects to.
- Broker addresses returned in metadata.
- DNS, ports, firewalls, and routes from the exact environment running the consumer.

### 2.2. When is metadata refreshed?

The client keeps metadata in memory to avoid querying the cluster for every record. Metadata is updated periodically or when encountering errors indicating that current information is no longer accurate, such as when a leader has moved to another broker or a topic was just modified.

Do not hard-code partition leaders in the application. The leader role can change when a broker stops, a partition recovers, or the cluster performs reassignment.

## 3. Step 2 — Consumer joins a consumer group

If the application uses `subscribe()` with `group.id`, it joins a consumer group. Instances sharing the same `group.id` divide reading the partitions of the subscribed topics according to the group's assignment.

Example:

```properties
group.id=order-projection
```

A topic with six partitions and a group with three consumers can receive an assignment such as:

| Consumer | Assigned partitions |
|---|---|
| Consumer A | 0, 1 |
| Consumer B | 2, 3 |
| Consumer C | 4, 5 |

Within the same group, at any given time, a partition is assigned to at most one active consumer. If there are eight consumers but the topic only has six partitions, at least two consumers may not be assigned any partition. Another group can still read all six partitions independently.

### 3.1. What does the group coordinator do?

The consumer must find the broker acting as the group coordinator. The client sends a request to locate the coordinator based on `group.id`, then connects to that broker to join the group.

In the classic consumer group protocol, the steps are typically described as:

1. `FindCoordinator`: locate the broker managing the group.
2. `JoinGroup`: register membership, subscription metadata, and supported protocols.
3. `SyncGroup`: synchronize the chosen assignment.
4. `Heartbeat`: maintain member liveness.
5. `OffsetCommit` and `OffsetFetch`: store or read consumption positions.

Newer Kafka versions include a new consumer group protocol with a different assignment distribution and heartbeat mechanism. Therefore, API names and sequence details may vary by client version, broker version, and group protocol configuration; the steps above describe the core logical responsibilities.

The coordinator manages membership, generation, and offsets. It is not the broker to which the consumer must send every Fetch request.

### 3.2. How is partition assignment decided?

The partition assignor decides which partitions belong to which consumer. Common strategies in the Java client include:

- **RangeAssignor:** divides consecutive partitions among consumers per topic.
- **RoundRobinAssignor:** distributes partitions sequentially across eligible consumers.
- **StickyAssignor:** tries to keep assignments stable across rebalances while balancing load.
- **CooperativeStickyAssignor:** supports incremental assignment transfers to reduce revoking all partitions during a single rebalance.

The suitable strategy depends on the client version, protocol, and subscription pattern. Do not assume partition counts are always split strictly evenly among consumers, especially when a group subscribes to multiple topics with different partition counts.

### 3.3. When does a rebalance occur?

A group may need to redistribute partitions when:

- A new consumer joins.
- A consumer leaves the group or is considered inactive.
- A consumer fails to send heartbeats on time.
- A topic's partition count is increased.
- Consumer subscriptions change.
- Certain configuration or protocol changes require recalculating assignments.

During a rebalance, a consumer may have to stop processing currently owned partitions, finish or abort in-flight work, and then receive a new assignment. Depending on the protocol and assignor, the degree of disruption varies.

Commonly related configurations:

| Configuration | Role |
|---|---|
| `session.timeout.ms` | Duration the coordinator waits for heartbeats before considering a consumer inactive |
| `heartbeat.interval.ms` | Interval between sending heartbeats in protocols that support this configuration |
| `max.poll.interval.ms` | Time limit between `poll()` calls to detect a consumer making no processing progress |
| `group.instance.id` | Static member identifier, helping reduce rebalances when an instance restarts with the same identity |

Do not increase timeouts just to mask stalled processing. Measure batch processing time, design work limits per poll, and ensure the consumer continues calling `poll()` as required by the client.

## 4. Step 3 — Consumer sends Fetch requests to the partition leader

After receiving an assignment, the consumer determines the offset to read for each partition. The client sends Fetch requests to the broker holding the leader of that partition.

For example, the consumer is assigned:

- `orders-0`, starting from offset 120.
- `orders-1`, starting from offset 85.

It can send corresponding read requests to each partition's leader broker. A Fetch request essentially includes partition details, starting offset, data limits, and other read parameters.

In the normal flow, consumers fetch from the partition leader. Certain rack-aware configurations can allow reading from an eligible replica, but this requires separate design and verification. The broker serving the fetch validates the request, reads matching record batches from the log, and returns the result to the consumer. The broker may serve data from the OS page cache or perform disk I/O when needed. Kafka leverages sequential logs and batching to read efficiently.

### 4.1. Detailed fetch flow

```mermaid
sequenceDiagram
    participant App as Consumer app
    participant Client as Kafka consumer client
    participant Leader as Partition leader
    participant Disk as Log / page cache
    App->>Client: poll()
    Client->>Leader: Fetch(partition, offset, limits)
    Leader->>Leader: Check leader and partition state
    Leader->>Disk: Read log segment from offset
    Disk-->>Leader: Record batches
    Leader-->>Client: Fetch response + watermark
    Client-->>App: ConsumerRecords
    App->>App: Deserialize and process records
```

Consumers typically fetch in batches rather than requesting one record at a time. This reduces round trips and takes advantage of sequential data transfer.

If there is not yet enough data to return, the broker can hold the request waiting according to fetch parameters such as `fetch.min.bytes` and `fetch.max.wait.ms`. This long-polling mechanism balances latency and batching efficiency.

### 4.2. Fetch size limits

Several important configurations:

| Configuration | Meaning |
|---|---|
| `fetch.min.bytes` | Minimum amount of data the broker attempts to accumulate before returning a response |
| `fetch.max.wait.ms` | Maximum time the broker waits to satisfy the minimum fetch condition |
| `max.partition.fetch.bytes` | Limit on fetch data per partition in a single response |
| `fetch.max.bytes` | Limit on total fetch data in a single request |
| `max.poll.records` | Maximum number of records returned to the application in a single `poll()` call |

Fetch limits and the limit on records returned to the application are distinct concepts. The client can receive data batches over the network and then return only a limited number of records for the current `poll()` call.

Values that are too small can reduce throughput or force the consumer into many fetch rounds. Values that are too large can increase memory usage and batch processing time. In addition, a single record batch can exceed normal fetch limits in certain cases so the consumer can still make progress when encountering large batches; therefore, message sizes and fetch settings must be configured compatibly.

### 4.3. What information does the broker return?

A Fetch response contains record batches and partition state information. Important fields include:

- **High watermark (HW):** the exclusive boundary offset up to which data has been confirmed replicated per Kafka's definition; records with offsets below HW can be read by normal consumers.
- **Last stable offset (LSO):** the exclusive boundary offset for `read_committed` consumers; consumers do not read past LSO to avoid seeing results of unfinished transactions.
- **Log start offset:** the earliest offset still retained in the log, which can advance when retention deletes old data.
- **Errors/leader state:** error codes for the client to update metadata or retry depending on the error type.

An offset is a position within an individual partition, not a topic-wide global sequence number. `orders-0:120` and `orders-1:120` are two independent positions.

## 5. Step 4 — Deserialize and process records in the application

When the client receives record batches, the Kafka client decodes framing/protocol and invokes deserializers to convert keys and values into application data types. The `poll()` API returns a collection of `ConsumerRecords`, which may contain records from multiple assigned partitions.

Java configuration example:

```java
Properties props = new Properties();

props.put(
    ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
    "localhost:9092"
);
props.put(
    ConsumerConfig.GROUP_ID_CONFIG,
    "order-projection"
);
props.put(
    ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class.getName()
);
props.put(
    ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class.getName()
);
props.put(
    ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG,
    "false"
);
props.put(
    ConsumerConfig.AUTO_OFFSET_RESET_CONFIG,
    "earliest"
);

KafkaConsumer<String, String> consumer =
    new KafkaConsumer<>(props);
```

Subscribing to a topic and reading data:

```java
consumer.subscribe(List.of("orders"));

try {
    while (true) {
        ConsumerRecords<String, String> records =
            consumer.poll(Duration.ofMillis(500));

        for (ConsumerRecord<String, String> record : records) {
            System.out.printf(
                "topic=%s partition=%d offset=%d key=%s value=%s%n",
                record.topic(),
                record.partition(),
                record.offset(),
                record.key(),
                record.value()
            );

            processOrderEvent(record.value());
        }

        // Commit after the batch has been processed successfully.
        consumer.commitSync();
    }
} finally {
    consumer.close();
}
```

This is an illustrative example of a single-threaded sequential consumer. In a real application, exception handling, shutdown signals, retries, dead-letter flows, and processing-time management must be added. If a record in the batch fails, do not commit offsets past that record unless business policy explicitly defines how to handle the error.

`KafkaConsumer` is not thread-safe when multiple threads call APIs on the same instance concurrently. To process in parallel, design partition pause/resume clearly, manage offsets per partition, and ensure commits do not advance past unfinished work.

### 5.1. Where do offsets start?

If the group already has a valid committed offset for the partition, the consumer resumes from that position. If there is no offset yet, or the offset is no longer within the readable data range, `auto.offset.reset` determines the behavior:

- `earliest`: start from the earliest offset still retained.
- `latest`: start from the current end of the log.
- `none`: throw an error if no valid offset exists.

`auto.offset.reset` does not overwrite an existing valid committed offset. It is the fallback policy when the client has no valid starting position.

### 5.2. An offset is the next position to read

When a consumer reads the record at offset 120, the committed position is usually 121, i.e., the next offset to read. Committed offsets are stored by the tuple:

`(group.id, topic, partition)`

Each partition has its own position. Therefore, a consumer group may have read up to offset 500 of partition 0 while only reaching offset 90 of partition 1.

## 6. Step 5 — Commit offsets to the group coordinator

After processing records, the consumer needs to save progress so it can resume next time. The client sends an OffsetCommit request to the group coordinator. The coordinator stores offsets by group, topic, and partition in the internal `__consumer_offsets` topic.

There are two common commit approaches:

- **Auto commit:** the client commits automatically at a configured interval.
- **Manual commit:** the application calls `commitSync()` or `commitAsync()` upon reaching an appropriate processing milestone.

For business processing requiring control, manual commit after successful processing is usually easier to reason about. However, if the application writes to a database successfully but crashes before committing the offset, the record may be read again. This is why consumers should be idempotent or have deduplication mechanisms.

### 6.1. Early commit vs. late commit

| Commit timing | Consequence when the consumer fails |
|---|---|
| Commit before processing | Processing can be lost: the offset advanced while business work is incomplete |
| Commit after successful processing | Duplicate processing can occur if crashing before commit; typically at-least-once |
| Commit together with output in a Kafka transaction | Can achieve exactly-once semantics within properly configured Kafka flows |
| Write to database then commit Kafka offset | The two operations are not automatically in the same transaction; requires idempotency/outbox or coordination mechanism |

An offset commit is not a per-message acknowledgement in the style of traditional queues. It is a checkpoint of the group's read progress.

### 6.2. Consumer groups and offset storage

Each group has independent offsets. Example:

| Group | Topic/partition | Committed offset |
|---|---|---:|
| `billing` | `orders-0` | 120 |
| `inventory` | `orders-0` | 95 |
| `analytics` | `orders-0` | 400 |

All three groups read the same partition yet can be at different positions. This allows one application to process business events in near real time, while an analytics pipeline can read more slowly or replay data.

The `__consumer_offsets` topic is a Kafka internal topic. Do not delete or directly edit this topic to reset a group. Use consumer group administration tools or appropriate APIs to view and modify offsets.

## 7. Read isolation: reading replicated data or committed transactions?

With non-transactional producers, consumers typically read data under the default `read_uncommitted` policy. When producers use transactions, consumers can choose:

- **read_uncommitted:** can see transactional records before the transaction finishes and can see records belonging to aborted transactions.
- **read_committed:** returns only records belonging to committed transactions, while filtering out records from aborted transactions.

With `read_committed`, the consumer does not read past the last stable offset. If an open transaction exists on a partition, data behind that transaction may have to wait for the commit/abort outcome before being returned.

Example:

```properties
isolation.level=read_committed
```

Choose `read_committed` when the application must process only committed transaction results, especially in consume-transform-produce pipelines using Kafka transactions. Understand that this mode may temporarily hide newer data while a long-running transaction remains open.

## 8. Consumer lag and keeping up with the producer

Consumer lag reflects the distance between a partition's latest data position and the consumer's processed/committed progress. The exact calculation depends on the metric and monitoring tool; distinguish between log end offset, high watermark, committed offset, and the consumer's current position.

Sustained rising lag can be caused by:

- Producer increasing write rate.
- Consumer processing records slowly.
- Downstream database or API bottlenecked.
- Consumer rebalancing frequently.
- Fetch batches too small or high network latency.
- A hot partition forcing one consumer to process too much data.
- Consumer failing and retrying the same record repeatedly.

Several checks to perform:

1. Compare producer and consumer record rates and byte rates.
2. Inspect lag per partition to spot hot partitions.
3. Check record processing time and downstream call durations.
4. Check rebalance logs, heartbeats, and fetch errors.
5. Compare partition count against consumer count in the group.
6. Check disk, network, and broker leader status.

Increasing the number of consumers only increases parallelism while the group still has unassigned partitions. A single partition cannot be split across multiple consumers in the same group to read in parallel in the standard model.

## 9. Read flow in Spring Kafka

Spring Kafka wraps `KafkaConsumer` inside a listener container. Applications typically declare listeners using `@KafkaListener`, while the container manages the poll loop, consumer threads, assignments, and lifecycle.

Example:

```java
@Component
public class OrderListener {

    @KafkaListener(
        topics = "orders",
        groupId = "order-projection",
        concurrency = "3"
    )
    public void onMessage(
            ConsumerRecord<String, String> record) {

        processOrderEvent(record.value());
    }
}
```

`concurrency = "3"` instructs the listener container to create three consumer threads for this endpoint. The actual number of consumers assigned partitions still depends on the partition count and other consumers in the same group.

Spring Kafka provides acknowledgment modes and offset management. With standard listeners, the container can commit according to the configured ack mode. If the listener uses manual acknowledgment, the application needs to call `Acknowledgment.acknowledge()` after processing succeeds.

Manual acknowledgment example:

```java
@KafkaListener(
    topics = "orders",
    groupId = "order-projection"
)
public void onMessage(
        ConsumerRecord<String, String> record,
        Acknowledgment acknowledgment) {

    processOrderEvent(record.value());
    acknowledgment.acknowledge();
}
```

Container factory configuration, `AckMode`, error handlers, and retry topics must align with the Spring Kafka version in use. For the manual acknowledgment example, configure the container factory to use `AckMode.MANUAL` or `AckMode.MANUAL_IMMEDIATE` according to the desired semantics so `Acknowledgment` is handled properly. Do not also manually commit directly via `KafkaConsumer` inside a Spring-managed listener unless you clearly understand consumer and offset ownership.

## 10. Common errors in the read flow

### 10.1. Bootstrap succeeds but fetch times out

A common cause is that the broker advertises an address in metadata that the consumer cannot reach. Check `advertised.listeners`, DNS, port mappings, and networking from the exact environment running the application.

### 10.2. Consumer receives no records even though the topic has data

Check:

- Is the consumer subscribed to the right topic?
- Does the group have assigned partitions?
- Did `auto.offset.reset` cause the consumer to start at the end of the log?
- Does the group already have an old committed offset?
- Are records filtered by `read_committed` because of an unfinished transaction?
- Is the consumer reading from the wrong cluster or listener?

You can use `kafka-consumer-groups.sh --describe` to inspect members, assignments, current offset, log end offset, and lag.

### 10.3. Consumer re-reads records after restart

If the application finished processing but did not commit the offset, records can be redelivered. This is normal at-least-once behavior. Check commit timing, auto commit, and business idempotency design.

### 10.4. Consumer skips some records

The application may have committed offsets before finishing processing, or an exception handler/business logic intentionally skipped records. Inspect committed offsets per partition and processing logs. Do not alter offsets immediately before determining why records were skipped.

### 10.5. Consumer rebalances continuously

Check processing time between `poll()` calls, heartbeats, networking, session timeout, max poll interval, and exceptions in the listener. If processing a batch takes too long, reduce `max.poll.records`, offload heavy work from the poll thread in a controlled manner, or adjust timeouts after measuring.

### 10.6. Consumer lag increases despite higher concurrency

If the consumer count exceeds the partition count, additional consumers will not receive partitions. If lag is concentrated on one partition, review the key and load distribution. If the consumer fetches quickly but processes slowly, the bottleneck may be in the database, API, or application logic.

## 11. Diagnostic procedure from consumer to broker

When diagnosing a consumer, follow this order:

1. **Bootstrap:** verify `bootstrap.servers` and connectivity to at least one broker.
2. **Metadata:** verify the client receives the broker list and partition leaders with reachable addresses.
3. **Group:** verify `group.id`, coordinator, membership, and rebalance state.
4. **Assignment:** verify the consumer is assigned the expected partitions to read.
5. **Fetch:** verify requests reach the broker leader, starting offsets, and fetch errors.
6. **Deserialize:** verify key/value deserializers and schema compatibility.
7. **Process:** measure processing duration and exception handling.
8. **Commit:** verify offsets are committed after the right business milestone.
9. **Lag:** compare committed/current offsets against log end or high watermark per the metric used.

Command to inspect group status:

```bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group order-projection
```

This command helps inspect partition assignments, current offset, log end offset, and lag per partition. Script names or binary paths may differ depending on how Kafka is installed.

## 12. Consumer design checklist

- [ ] Bootstrap brokers and advertised listeners are reachable from the consumer's runtime environment.
- [ ] Consumer uses the right `group.id` and subscribes to the right topics.
- [ ] Roles of the group coordinator and partition leader are understood.
- [ ] Assignment matches the partition count and consumer count.
- [ ] Offset reset is explicitly configured for new groups or invalid offsets.
- [ ] Offsets are committed after processing satisfies success criteria.
- [ ] Record processing is idempotent or has deduplication mechanisms.
- [ ] Processing time aligns with `max.poll.interval.ms` and heartbeats.
- [ ] Fetch size, poll batch, and memory are tuned for record sizes.
- [ ] Isolation level aligns with Kafka transaction usage.
- [ ] Lag, rebalances, fetch errors, and processing durations are monitored.
- [ ] A shutdown procedure exists to stop consumers and close resources cleanly.

The Kafka read flow is a coordination among cluster metadata, consumer group coordination, fetching from partition leaders, and checkpointing offsets at the group coordinator. Consumers do not read data through the controller or through a single central broker. Understanding each stage helps pinpoint where to inspect when encountering connection errors, rebalances, fetch issues, record processing errors, or offset commit failures.
