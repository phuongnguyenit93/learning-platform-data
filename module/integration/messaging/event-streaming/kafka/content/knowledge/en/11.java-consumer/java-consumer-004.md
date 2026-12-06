# Direct `assign` and Differences from Joining a Consumer Group

## Two Ways a Consumer Receives Partitions

The Kafka Java Consumer has two ways to determine which partitions it will read. The application can subscribe to topics with `subscribe()` to participate in consumer group management, or specify exact partitions with `assign()`. Both approaches use `poll()` to fetch records, but partition assignment control, scaling behavior, and operational responsibilities differ significantly.

- **`subscribe()`**: the consumer subscribes to topics with a `group.id`. The group coordinator and partition assignor coordinate dividing partitions among members in the same group. When members or partitions change, the group may rebalance.
- **`assign()`**: the application directly specifies the list of `TopicPartition`s for the consumer. The consumer does not participate in group membership for Kafka to automatically distribute partitions; the application is responsible for deciding who reads which partition and updating assignments when the topology changes.

`assign()` fits pipelines that need explicit control, read partitions according to fixed configuration, or integrate with an external orchestrator. `subscribe()` is generally better when you want to add or remove instances and let Kafka automatically load-balance within the consumer group.

In the KAFKA module, understanding this difference helps implement Java/Spring Kafka consumers properly, controlling offsets, ordering, retries, and scalability in event streaming.

## 1. How Does a Consumer Group Work with `subscribe()`?

### 1.1 Group Coordinator Assigns Partitions

Consumers using the same `group.id` form a consumer group. Each consumer subscribes to the topics to read. The group coordinator coordinates group membership and rebalancing; the partition assignor determines which partitions are assigned to which members.

Within a single consumer group, a partition is assigned to at most one consumer member at a time. Multiple different consumer groups can still independently read the same topic.

```mermaid
flowchart TB
    T[Topic orders: P0, P1, P2, P3]
    T --> G[Consumer Group: order-workers]
    G --> C1[Consumer 1: P0, P1]
    G --> C2[Consumer 2: P2]
    G --> C3[Consumer 3: P3]
```

When a new consumer joins, a consumer leaves the group, or the topic's partition count changes, Kafka may run a rebalance to reassign partitions. Rebalancing helps the group adapt to membership changes, though during the transition it can slow down or pause processing depending on the assignor and rebalance protocol.

### 1.2 Subscribing to Topics with `subscribe()`

Example of a consumer subscribing to topic `orders`:

```java
Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ConsumerConfig.GROUP_ID_CONFIG, "order-workers");
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");

KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props);
consumer.subscribe(List.of("orders"));

try {
    while (true) {
        ConsumerRecords<String, String> records =
                consumer.poll(Duration.ofMillis(500));

        for (ConsumerRecord<String, String> record : records) {
            processOrder(record);
        }

        if (!records.isEmpty()) {
            consumer.commitSync();
        }
    }
} finally {
    consumer.close();
}
```

`subscribe()` declares the intent to read topics; partition assignment takes place via the group protocol and may require `poll()` calls to complete joining the group. The application should not assume that immediately after `subscribe()`, `assignment()` already contains all partitions.

## 2. `assign()` Directly Specifies Partitions

### 2.1 Creating `TopicPartition`s and Assigning Them to the Consumer

A `TopicPartition` consists of a topic name and a partition number. The application builds a list of partitions to read and calls `assign()`:

```java
String topic = "orders";
TopicPartition partition0 = new TopicPartition(topic, 0);
TopicPartition partition1 = new TopicPartition(topic, 1);

consumer.assign(List.of(partition0, partition1));
```

This consumer will read the exact two specified partitions. Kafka does not automatically pick other partitions for the consumer, nor does it automatically move partitions to another instance when the consumer stops.

A complete example with manual assignment:

```java
Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ConsumerConfig.GROUP_ID_CONFIG, "orders-manual-readers");
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");

KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props);
TopicPartition partition = new TopicPartition("orders", 0);
consumer.assign(List.of(partition));

try {
    while (true) {
        ConsumerRecords<String, String> records =
                consumer.poll(Duration.ofMillis(500));

        for (ConsumerRecord<String, String> record : records) {
            processOrder(record);
        }

        if (!records.isEmpty()) {
            consumer.commitSync();
        }
    }
} finally {
    consumer.close();
}
```

The example uses `group.id` to store the consumer's offsets in a stable group namespace. `group.id` does not cause Kafka to automatically assign partitions to a consumer using `assign()`; partition assignment remains up to the application.

### 2.2 `assign()` Does Not Trigger Group Rebalancing

When using `assign()`, the consumer does not participate in the group membership protocol to receive partitions from the group coordinator. Therefore:

- Kafka does not automatically balance partitions across consumers using manual assignment.
- A newly started consumer does not automatically take over partitions from a stopped consumer.
- Changes in a topic's partition count do not automatically update the `TopicPartition` list assigned by the application.
- The application must manage ownership, distribute assignments, and handle handoffs when instances change.

This provides finer-grained control, but shifts coordination responsibility from Kafka to the application or an external management system.

### 2.3 Do Not Mix `subscribe()` and `assign()` on the Same Consumer

`subscribe()` and `assign()` are two distinct modes for determining partition assignment. Choose one mode per consumer. Calling `subscribe()` after manual assignment alters subscription state; calling `assign()` after subscribing switches to explicit assignment. Do not alternate between the two APIs as if they were additive filters.

If you need to switch modes, treat it as an intentional state transition, handling offsets and ownership before switching. In typical designs, a consumer instance should maintain one clear mode throughout its lifecycle.

## 3. Comparing `assign()` and `subscribe()`

| Aspect | `subscribe()` | `assign()` |
|---|---|---|
| How partitions are received | Assigned by group coordinator/assignor | Application specifies `TopicPartition`s |
| Joins group membership | Yes | Does not join group protocol for partition assignment |
| Automatic rebalance | Yes | No |
| Scaling instances | Group automatically reassigns when membership changes | Application/external system must update assignments |
| Handling dead consumer | Group can hand partitions to remaining members | External system needed to detect and reassign partitions |
| Discovering new partitions | Topic subscription managed by group; rebalance can update assignment | Application must refresh metadata and call `assign()` again |
| Control | Less granular, simpler operations | Exact control over partitions and when they are assigned |
| Risk of duplicate partitions across instances | Group protocol prevents assigning the same partition to two members in the same group | Can occur if the application assigns overlapping partitions |
| Suitable use cases | Worker pools, horizontally scaled services, standard consumers | Reading fixed partitions, specialized processing, self-managed orchestration |

Important point: `group.id` can still be used to store/commit offsets with manual assignment, but it does not turn `assign()` into group-managed assignment. Offsets are stored per group ID and partition; partition ownership remains under the application's control.

## 4. Managing Offsets When Using Manual Assignment

### 4.1 Offsets Are Still Stored by Group ID

When a consumer has a `group.id`, committed offsets are stored by the pair of group ID and topic-partition. A consumer using `assign()` can resume from the partition's committed offset if it does not seek elsewhere and the reset policy is configured appropriately.

`auto.offset.reset` applies only when the group has no valid offset for the partition or the current offset is no longer in the log. For example, `earliest` requests starting from the earliest retained offset; `latest` starts from the end of the log at the time a reset is needed. It does not overwrite a valid committed offset.

### 4.2 Committing After Successful Processing

With manual assignment, the application still needs to decide when to commit. A simple pattern is to disable auto commit, process the entire batch returned by `poll()`, and then call `commitSync()`:

```java
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);

ConsumerRecords<String, String> records =
        consumer.poll(Duration.ofMillis(500));

for (ConsumerRecord<String, String> record : records) {
    processOrder(record); // Returns only when business processing succeeds
}

if (!records.isEmpty()) {
    consumer.commitSync();
}
```

If `processOrder()` throws an error mid-batch, do not blindly commit the entire polled position. Determine which records succeeded and which did not, and commit safe offsets per partition. If a database side effect succeeded but the offset commit failed, the record may be read again; handlers should be idempotent.

### 4.3 Committing Specific Offsets

The committed offset is the next position the consumer wants to read. If the last successfully processed record is at offset 41, the offset to commit is 42:

```java
Map<TopicPartition, OffsetAndMetadata> offsets = new HashMap<>();
offsets.put(partition, new OffsetAndMetadata(lastProcessedOffset + 1));
consumer.commitSync(offsets);
```

When processing multiple records in parallel within the same partition, only commit the highest offset of a contiguous sequence that has completed successfully. If offset 42 is not done yet while offset 43 is done, committing 44 could cause a subsequent startup to skip record 42. Thus, offset management must follow business completion order, not just record arrival order.

### 4.4 Using Seek to Control the Reading Position

Manual assignment often pairs with `seek()` when replaying or starting at a specific position:

```java
consumer.assign(List.of(partition));
consumer.seek(partition, 100L);
```

This sets the reading position to offset 100 of the partition. `seekToBeginning()` and `seekToEnd()` can position the consumer at the beginning or end of the currently available log. Seeking does not delete committed offsets; it changes the reading position in the current consumer. If committed afterward, the new offset becomes the saved progress for the group ID.

Before seeking back to an old offset, check retention. If the offset has already been deleted due to retention, the broker may raise an out-of-range error and the consumer must handle it according to the appropriate reset policy.

## 5. Distributing Partitions Across Multiple Consumers Using `assign()`

### 5.1 The Application Must Divide Partitions Itself

Suppose topic `orders` has 6 partitions and there are 3 instances. A manual assignment plan might be:

| Instance | Assigned Partitions |
|---|---|
| consumer-1 | 0, 1 |
| consumer-2 | 2, 3 |
| consumer-3 | 4, 5 |

This plan must be stored in configuration or generated by an external orchestrator. If all three instances call `assign()` with partitions 0 through 5, all three will read the entire dataset. Kafka does not detect or prevent overlapping assignments the way the group coordinator does.

### 5.2 Using Metadata to Discover Partitions

A consumer can call `partitionsFor(topic)` to retrieve current partition metadata:

```java
List<PartitionInfo> metadata = consumer.partitionsFor("orders");

List<TopicPartition> partitions = metadata.stream()
        .map(info -> new TopicPartition(info.topic(), info.partition()))
        .toList();

consumer.assign(partitions);
```

The code above assigns all partitions of the topic to one consumer. If running across multiple instances, each instance must filter the list according to its own partitioning rule. Do not run that exact snippet across every instance in a worker cluster unless you want all of them to read duplicate data.

### 5.3 Example: Dividing Partitions by Instance Index

With a fixed number of instances, partitions can be divided using `instanceIndex` and `instanceCount`:

```java
List<TopicPartition> owned = metadata.stream()
        .filter(info -> info.partition() % instanceCount == instanceIndex)
        .map(info -> new TopicPartition(info.topic(), info.partition()))
        .toList();

consumer.assign(owned);
```

For example, with 6 partitions and 3 instances: instance 0 gets 0, 3; instance 1 gets 1, 4; instance 2 gets 2, 5. This is only an illustrative split. When `instanceCount` changes, most partitions may change owners; the application must coordinate stopping processing, committing offsets, and safely handing off ownership.

A simple modulo split does not balance throughput if partitions have uneven traffic. For skewed workloads, the orchestrator can use weights or a more stable mapping, while still ensuring each partition has only one active owner at a time if business logic requires single-owner processing.

## 6. Handling Consumer Restarts and Ownership

Because Kafka does not manage assignments for consumers using `assign()`, the application needs a clear ownership workflow:

1. The orchestrator decides which instance owns each partition.
2. The owner instance creates a consumer and calls `assign()` with its assigned partition list.
3. The consumer reads records, processes them sequentially per partition, and commits offsets after completion.
4. When the instance needs to stop, it stops taking new work, finishes or cancels running work per policy, and commits offsets safely.
5. The orchestrator transfers ownership to another instance.
6. The new instance assigns the partitions and resumes from the committed offsets.

If the old instance keeps running after its lease/ownership expires, two instances can read the same partition simultaneously. This is application-level split-brain. Kafka manual assignment does not provide general ownership fencing across multiple independent consumers in the same group. The orchestration system needs leases, fencing tokens, or a lock/epoch mechanism at the target system if only one owner is allowed to produce side effects.

In particular, committing offsets under the same group ID is not an exclusive lock. Two consumers manually assigned the same partition can both read and commit; the later commit can overwrite earlier progress. Ensure assignments do not overlap and owner handoffs are controlled.

## 7. When Should You Choose `assign()`?

### 7.1 Suitable Cases

- An application only needs to read a fixed partition for inspection, backfill, or data replay.
- A pipeline has its own orchestrator that already determines the owner of each partition.
- Specific partitions must be assigned by shard, tenant, or special processing boundary.
- An administrative job needs to read a clear range of partitions and does not need group rebalancing.
- The application wants exact control over partitions and seek positions in a specialized workflow.

### 7.2 Cases Where `subscribe()` Should Be Used

- Multiple instances process a topic together and need automatic load balancing when scaling.
- Services run on Kubernetes where replica counts change frequently.
- You want Kafka to manage group membership, partition assignment, and rebalancing.
- You want to reduce custom orchestration and ownership logic in the application.

`assign()` is not inherently faster than `subscribe()`. It skips group assignment/rebalancing, but the application must solve discovery, ownership, failover, and scaling itself. Total operational cost can be higher if the system does not genuinely need manual control.

## 8. Using Manual Assignment in Spring Kafka

With Spring Kafka, a listener can be configured to subscribe to topics and participate in group management, or specify partitions directly.

A listener using group management typically declares topics and a group ID:

```java
@KafkaListener(topics = "orders", groupId = "order-workers")
public void listen(OrderEvent event) {
    processOrder(event);
}
```

A listener explicitly specifying partitions using `topicPartitions`:

```java
@KafkaListener(
    groupId = "orders-manual-readers",
    topicPartitions = @TopicPartition(
        topic = "orders",
        partitions = {"0", "1"}
    )
)
public void listenAssigned(OrderEvent event) {
    processOrder(event);
}
```

When using `topicPartitions`, Spring Kafka creates the container with explicit assignments instead of letting the group assignor divide partitions as with a `topics` listener. `groupId` can still be used for offset management. If running multiple instances, ensure each instance's partition configuration does not unintentionally overlap.

With manual assignment and `concurrency` greater than the number of assigned partitions, some child containers may have no partitions to read. Calculate the partitions per listener container and verify how Spring Kafka distributes assignments in the version you are using.

## 9. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking `assign()` automatically balances partitions | New instances do not receive partitions from old instances | Manage ownership yourself or switch to `subscribe()` |
| All instances assign the same list | Multiple instances read duplicate records | Split partitions clearly and verify actual assignments |
| Using the same `group.id` with overlapping partition assignments | Offset commits can conflict, causing duplicate side effects | One owner per partition and fencing mechanisms if needed |
| Scaling up instances without updating assignments | New instances sit idle or old owners stay overloaded | Update mapping and hand off partitions |
| Topic adds partitions but assign list stays unchanged | New partitions are never read | Refresh metadata and update assignments |
| Committing before processing succeeds | Records may be skipped after restart | Commit after processing and design for idempotency |
| Committing an offset higher than unfinished records | Unprocessed records are skipped | Commit only the offset of a contiguously completed processing sequence |
| Seeking to an offset past retention | Consumer hits offset out-of-range | Check earliest/latest and replay policy |
| Mixing `subscribe()` and `assign()` arbitrarily | Subscription/assignment state gets overwritten | Pick one clear mode for the consumer lifecycle |

## 10. Checklist Before Moving Manual Assignment to Production

- The list of partitions assigned to each instance has a clear source of truth.
- No two instances unintentionally own the same partition.
- There is a mechanism to detect dead instances and transfer ownership.
- There is a graceful shutdown, offset commit, and partition handoff procedure.
- Auto commit is disabled if offsets need to be controlled by processing outcomes.
- Consumer processes sequentially per partition or manages contiguous completed offsets when running asynchronously.
- Side effects have idempotency or fencing when there is a risk of two owners running simultaneously.
- A plan exists for when topic partitions increase or instance counts change.
- Assignments, offset commits, lag, poll errors, and processing durations are monitored.
- Restarts, network partitions, and scenarios where an old instance has not stopped before a new owner receives the partition are tested.

## Conclusion

`subscribe()` subscribes to topics and joins a consumer group so Kafka automatically manages membership, partition assignment, and rebalancing. `assign()` directly specifies `TopicPartition`s; it does not participate in the group protocol for assignment, does not automatically rebalance when instances change, and does not prevent two manually assigned consumers from reading overlapping partitions.

`group.id` can still serve as an offset storage namespace when calling `assign()`, but it is not a lock or ownership mechanism. If you choose manual assignment, the application must split partitions, detect failures, hand off ownership, update when topics change, and commit offsets safely. For typical horizontally scaled worker pools, `subscribe()` is usually simpler; use `assign()` when you have clear requirements for partition control and an orchestration design to match.
