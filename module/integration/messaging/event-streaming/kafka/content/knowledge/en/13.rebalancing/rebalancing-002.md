# Eager Rebalance and Cooperative Rebalance

When consumer group members change, subscriptions change, or a topic gains partitions, Kafka needs to redistribute partitions among active consumers. This process is called a **rebalance**. Rebalancing helps the group continue reading data with proper ownership, but it can pause consumer processing, increase latency, and create load on downstream services.

In the classic consumer group protocol, two common ways of handing over partitions are **eager rebalance** and **cooperative rebalance**. Eager revokes all current assignments before assigning new ones. Cooperative revokes only the partitions that actually need to change owners, thereby reducing the scope of disruption. `CooperativeStickyAssignor` is a popular strategy that combines the cooperative protocol with the goal of keeping assignments stable.

## 1. What Problem Does Rebalancing Solve?

Suppose topic `orders.events` has six partitions and group `payment-service` is running three consumers:

| Member | Current Assignment |
|---|---|
| Consumer A | 0, 1 |
| Consumer B | 2, 3 |
| Consumer C | 4, 5 |

When Consumer C stops, partitions 4 and 5 must be assigned to the remaining members. When Consumer D joins, the group gains a member and can redistribute partitions to increase parallel processing capacity.

Kafka must ensure that a partition is not simultaneously owned by two members in the same group under the assignment protocol. Therefore, before a partition moves to a new member, the old member must relinquish ownership. Rebalancing coordinates that revocation and assignment process.

Common causes that trigger a rebalance:

- A new consumer joins the group or a consumer intentionally leaves the group.
- A consumer fails to send heartbeats or exceeds its timeout.
- A consumer fails to call `poll()` in time and exceeds `max.poll.interval.ms` in the classic protocol.
- A member's topic subscription changes.
- Partitions are added to a topic.
- The coordinator changes or the group needs to recover state after an error.

Rebalancing is not an error. Frequent unexpected rebalances are a sign that needs investigation, as they can lower throughput and increase consumer lag.

## 2. Eager Rebalance: Revoke Everything Then Reassign

With eager rebalance, when a group needs to change assignments, members revoke all of their current partitions. After the group completes the synchronization step and computes new assignments, partitions are reassigned to the corresponding members.

Suppose there are initially three consumers:

| Member | Before Rebalance |
|---|---|
| A | 0, 1 |
| B | 2, 3 |
| C | 4, 5 |

Consumer D joins. A balanced new assignment might be:

| Member | After Rebalance |
|---|---|
| A | 0, 1 |
| B | 2, 3 |
| C | 4 |
| D | 5 |

Even though A and B retain the exact same partitions after calculation, under the eager protocol they must still revoke their old assignments before receiving the new ones. Thus, the group may pause consumption across a much broader scope than the partitions that actually changed.

```mermaid
sequenceDiagram
    participant A as Consumer A
    participant B as Consumer B
    participant C as Consumer C
    participant D as New Consumer D
    participant G as Group coordinator
    A->>G: Join / heartbeat
    B->>G: Join / heartbeat
    C->>G: Join / heartbeat
    D->>G: JoinGroup
    G-->>A: Revoke entire assignment
    G-->>B: Revoke entire assignment
    G-->>C: Revoke entire assignment
    Note over A,C: Group waits for members to finish revocation
    A->>G: SyncGroup
    B->>G: SyncGroup
    C->>G: SyncGroup
    D->>G: SyncGroup
    G-->>A: New assignment
    G-->>B: New assignment
    G-->>C: New assignment
    G-->>D: New assignment
```

### Pros and Cons

| Aspect | Eager Rebalance |
|---|---|
| Revocation behavior | Revokes all partitions currently assigned in the group |
| Simplicity | Easy to reason about, broad historical support |
| Disruption duration | Can be high because unchanged partitions are also revoked |
| Local state | Consumers may need to flush/reinitialize more state |
| Suitability | Small groups, workloads less sensitive to stop-the-world pauses, or legacy systems needing compatibility |

Eager does not mean Kafka loses records. If the application commits offsets properly and processes idempotently, the group can resume from saved progress. However, if a consumer stops after completing a side effect but before committing the offset, records may be redelivered; rebalancing does not automatically resolve business duplicates.

## 3. Cooperative Rebalance: Revoke Only Partitions That Need to Move

Cooperative rebalance uses an incremental revocation mechanism (incremental cooperative assignment). When assignments change, the assignor tries to keep partitions still belonging to old members and revokes only partitions that need to move to other members.

Using the same example of three consumers A, B, C owning six partitions when Consumer D joins, the desired final assignment is:

| Member | Final Assignment |
|---|---|
| A | 0, 1 |
| B | 2, 3 |
| C | 4 |
| D | 5 |

Only partition 5 needs to move from C to D. In the first round, C is asked to revoke partition 5; A and B can keep 0–3, and C continues holding partition 4. Once partition 5 has been relinquished, the group completes the next round to assign that partition to D.

```mermaid
flowchart TD
    A[Current assignment\nA: 0,1 | B: 2,3 | C: 4,5] --> B[Consumer D joins]
    B --> C[Assignor computes target assignment]
    C --> D[Revoke partition 5 from C]
    D --> E[Partitions 0-4 stay with old owners]
    E --> F[Group runs next sync round]
    F --> G[Assign partition 5 to D]
    G --> H[Stable assignment\nA: 0,1 | B: 2,3 | C: 4 | D: 5]
```

Cooperative rebalance may require multiple rounds to complete a single assignment change. A partition must be revoked from its old owner before being assigned to a new owner; Kafka does not allow two members to own the same partition in the same group just to shorten the process.

### Pros and Limitations

| Aspect | Cooperative Rebalance |
|---|---|
| Revocation behavior | Only revokes partitions that need to change owners |
| Unchanged partitions | Can continue being held and processed by current members |
| Disruption duration | Typically reduced compared to eager when only part of the assignment changes |
| Number of rounds | May require multiple rounds to hand over partitions |
| Application complexity | Must handle partial revocation properly without assuming all partitions are revoked |
| Suitability | Large groups, stateful consumers, or workloads sensitive to rebalance pauses |

Cooperative does not eliminate rebalances and does not guarantee zero downtime. Consumers still must coordinate with the coordinator, handle partition revoke/lost callbacks, and tolerate the time it takes for the group to converge.

## 4. How Do Eager and Cooperative Differ?

| Criterion | Eager | Cooperative |
|---|---|---|
| Revocation scope | Entire assignment of members in the group | Only partitions that need to move |
| Unchanged partitions | Also revoked and reassigned | Can remain with previous owners |
| Convergence | Usually completes in one assignment sync round | May require multiple rounds |
| Consumption disruption | Broader scope | Typically narrower |
| Revoke callback | Usually receives all assigned partitions | Receives the subset of partitions actually revoked in that round |
| Compatibility requirements | Uses eager assignor/protocol | Members must support cooperative protocol and compatible config |
| Assignor examples | `RangeAssignor`, `RoundRobinAssignor`, `StickyAssignor` in eager mode | `CooperativeStickyAssignor` |

`StickyAssignor` and `CooperativeStickyAssignor` share the goal of minimizing partition movement, but they differ in protocol. Sticky assignor keeps assignments stable during an eager rebalance; `CooperativeStickyAssignor` adds incremental revocation.

## 5. Role of Assignors and Group Protocols

In the classic protocol, a consumer group uses a group coordinator to manage membership and rebalances. One member is elected as the group leader; this member runs the partition assignor to compute assignments based on the consumers' subscriptions.

The assignor decides which partitions belong to which members. The rebalance protocol decides how assignments are revoked and reassigned:

- Eager assignors require revoking the entire assignment before receiving a new one.
- Cooperative assignors allow incremental assignment and revoke only the partitions that need to move.

`CooperativeStickyAssignor` is a common choice for enabling cooperative rebalance on Java consumers using the classic protocol. You cannot configure only one member to use cooperative while the remaining members use an incompatible eager assignor and expect the group to operate stably.

Kafka introduces a new consumer group protocol in newer versions, moving some assignment responsibilities to the broker. How assignors are configured and how rebalances run in the new protocol differ from classic. When using `group.protocol=consumer`, check the documentation for your specific broker/client version and configure the server-side assignor; do not blindly apply `partition.assignment.strategy` examples from the classic protocol.

## 6. ConsumerRebalanceListener: Handling Revoke and Assign Safely

The Java Kafka Consumer provides `ConsumerRebalanceListener` so applications can react when partitions are revoked or assigned. Main callbacks:

| Callback | Meaning | Suitable Tasks |
|---|---|---|
| `onPartitionsRevoked` | Partitions are about to be relinquished in a controlled rebalance | Stop accepting new work for those partitions, finish work safely, commit processed offsets, flush state |
| `onPartitionsAssigned` | New partitions are assigned to the consumer | Restore state, prepare resources, and resume from the appropriate offset |
| `onPartitionsLost` | Consumer has lost ownership with no time for a graceful handover | Stop processing, clean up local state; avoid committing as if ownership were still held |

In eager rebalance, `onPartitionsRevoked` typically receives the entire old assignment. In cooperative rebalance, the callback only receives the set of partitions revoked in the current round; remaining partitions may still belong to the consumer. Therefore, do not wipe all consumer state on every callback if other partitions are still held.

Java Consumer example:

```java
import java.time.Duration;
import java.util.Collection;
import java.util.Map;

import org.apache.kafka.clients.consumer.ConsumerRebalanceListener;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.clients.consumer.OffsetAndMetadata;
import org.apache.kafka.common.TopicPartition;

KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props);

consumer.subscribe(List.of("orders.events"), new ConsumerRebalanceListener() {
    @Override
    public void onPartitionsRevoked(Collection<TopicPartition> partitions) {
        // Only retrieve completed offsets for partitions about to be revoked.
        Map<TopicPartition, OffsetAndMetadata> offsets =
            processingState.completedOffsets(partitions);

        if (!offsets.isEmpty()) {
            consumer.commitSync(offsets, Duration.ofSeconds(5));
        }

        processingState.flushAndPause(partitions);
    }

    @Override
    public void onPartitionsAssigned(Collection<TopicPartition> partitions) {
        processingState.restore(partitions);
    }

    @Override
    public void onPartitionsLost(Collection<TopicPartition> partitions) {
        // Ownership is lost; do not commit offsets in this callback.
        processingState.discard(partitions);
    }
});
```

`processingState` is an application-implemented class, not a Kafka API. This snippet illustrates the concept; in a real application, ensure you only commit offsets of records completed in safe order, and only manipulate state belonging to the partitions passed into the callback.

### Key Rules When Handling Revocation

1. Stop dispatching new work for partitions about to be revoked.
2. Wait for or safely cancel in-flight tasks according to application policy.
3. Commit offsets only for completed work; do not commit past still-running records.
4. Flush state or checkpoints before yielding ownership if the application maintains local state.
5. Delete or release state only for partitions that were actually revoked/lost.

If processing asynchronously with a worker pool, the poll thread must track progress separately per partition. Do not commit an offset higher than an unfinished record just because a later record finished first; otherwise, after a rebalance, the unfinished record could be skipped.

## 7. Configuring CooperativeStickyAssignor in Java

For the Kafka Java Consumer classic protocol, you can configure:

```java
Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
          "localhost:9092");
props.put(ConsumerConfig.GROUP_ID_CONFIG,
          "payment-service");
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
          StringDeserializer.class.getName());
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
          StringDeserializer.class.getName());
props.put(ConsumerConfig.PARTITION_ASSIGNMENT_STRATEGY_CONFIG,
          CooperativeStickyAssignor.class.getName());

KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props);
consumer.subscribe(List.of("orders.events"));
```

Members of the same group must have compatible assignor configurations. If a member does not support the cooperative protocol yet or still uses an incompatible eager assignor, the group may fail to rebalance as intended.

### Spring Boot Configuration

With Spring Boot and Spring Kafka using the classic consumer protocol, the corresponding configuration is:

```yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    consumer:
      group-id: payment-service
      properties:
        partition.assignment.strategy: org.apache.kafka.clients.consumer.CooperativeStickyAssignor
```

The Spring Kafka listener container manages subscriptions and rebalance callbacks internally. If you need partition-level state cleanup or checkpointing logic, you can configure a `ConsumerAwareRebalanceListener` on the container factory:

```java
factory.getContainerProperties().setConsumerRebalanceListener(
    new ConsumerAwareRebalanceListener() {
        @Override
        public void onPartitionsRevokedBeforeCommit(
                Consumer<?, ?> consumer,
                Collection<TopicPartition> partitions) {
            stateStore.flush(partitions);
        }

        @Override
        public void onPartitionsAssigned(
                Consumer<?, ?> consumer,
                Collection<TopicPartition> partitions) {
            stateStore.restore(partitions);
        }
    }
);
```

Specific callback names and APIs depend on the Spring Kafka version. Check the Javadoc for your project's version; do not register multiple listeners that overwrite each other if the container factory already has necessary rebalance logic.

## 8. Migrating from Eager to Cooperative

Do not arbitrarily switch the assignor on one member while leaving other members on the old configuration. When a group is active, members need to agree on a protocol and may require a multi-stage rolling migration.

A general safe rollout plan:

1. Verify that the brokers and all Kafka clients support the cooperative assignor.
2. Check whether the group has any members using incompatible libraries or configurations.
3. Plan rolling restarts so members transition to compatible configurations according to the migration guide of your Kafka version.
4. Observe rebalances, assignments, consumer lag, and join/sync errors in each wave.
5. Once all members are stably running the cooperative configuration, remove the legacy eager configuration if required by the migration path.
6. Re-verify behavior when adding/removing members and when a broker/coordinator fails.

Kafka has supported phased transitions by declaring both the legacy eager assignor and the new cooperative assignor in the strategy list, then removing the eager assignor after all members are upgraded. Exact steps depend on client version; follow the migration guide for your deployed release instead of copying a single configuration across all versions.

## 9. Impact of Rebalances on Offsets and Business Logic

Rebalancing changes partition ownership; it does not delete data, nor does it guarantee that application side effects occur only once. There are two common failure windows:

- A consumer updates the database without committing the offset and then loses the partition: the new member may re-read the record and repeat the side effect.
- A consumer commits the offset before business processing finishes and then loses the partition: the new member resumes after the committed offset, causing the unprocessed record to be skipped.

Therefore, commit offsets after successful processing and design idempotent consumers. For databases, you can record an inbox event ID and perform business updates in the same transaction. For stateful processors, flush checkpoints before yielding partitions and restore state upon receiving an assignment.

Cooperative rebalance narrows the scope of paused partitions, but does not replace proper commits, inbox/deduplication, or transactions. Those guarantees belong at the data-processing layer.

## 10. Observing and Diagnosing Rebalances

Use the Kafka CLI to inspect group members, assignments, offsets, and lag:

```bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group payment-service \
  --members \
  --verbose
```

Metrics and logs to monitor:

| Signal | What to Observe |
|---|---|
| Rebalance rate | Whether the group rebalances continuously or only during deploys/scaling |
| Rebalance latency | How long it takes for the group to return to a stable state |
| Partitions revoked/assigned | How many partitions change owners each time |
| Consumer lag | Whether lag spikes sharply during rebalance windows |
| `JoinGroup` / `SyncGroup` errors | Whether members hit protocol errors, timeouts, or incompatible configs |
| Heartbeat/session timeout | Whether members lose contact with the coordinator |
| `max.poll.interval.ms` | Whether processing time between polls exceeds the limit |
| Consumer restarts | Whether containers or JVMs are crashing/restarting continuously |

### Common Scenarios

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Continuous rebalances | Slow consumer processing, slow polling, downstream bottleneck | Measure processing times, shrink batches, or offload to a worker pool with backpressure |
| Eager rebalance causes heavy lag spikes | All partitions revoked on every group change | Evaluate cooperative assignor and optimize deploy/scale frequency |
| Cooperative rebalance drags across many rounds | Partitions not revoked properly or members failing to converge | Check revoke callbacks, member health, and assignor compatibility |
| Member evicted while processing large batches | `max.poll.interval.ms` exceeded | Tune batch/time budgets or process asynchronously with control |
| Partition reassigned but state is missing | State not flushed or restored in the proper callbacks | Add per-topic-partition checkpointing and state recovery |
| `INCONSISTENT_GROUP_PROTOCOL` or join/sync failures | Members using incompatible protocols/assignors | Align configs and client versions via a rolling migration plan |

Do not immediately increase `session.timeout.ms` or `max.poll.interval.ms` upon seeing a rebalance. First determine whether members left due to heartbeats, poll timeouts, application errors, or deployments. Increasing timeouts can reduce false rebalances from jitter, but it also slows down detection of dead consumers.

## 11. Lab Exercise: Comparing Eager and Cooperative

Run Kafka locally with topic `orders.events` having six partitions and group `payment-service` consisting of three consumers.

1. Configure `RangeAssignor` or `RoundRobinAssignor`, start three consumers, and record the assignments.
2. Add a fourth consumer; observe revoke/assign logs and how long the group pauses reading.
3. Restart the group in the lab with `CooperativeStickyAssignor` on all members.
4. Add the fourth consumer again and record the exact set of partitions revoked in each round.
5. Compare the number of partitions changing owners, rebalance duration, and consumer lag between the two approaches.
6. Pause an active consumer mid-processing to verify `onPartitionsRevoked` and offset commits.
7. Simulate sudden loss of ownership on a consumer to verify `onPartitionsLost` and handling of redelivered records.
8. Verify consumer idempotency to confirm events can be redelivered without creating duplicate side effects.

Only stop consumers or simulate failures in a lab environment. Do not switch assignors or force rebalances in production without a rollout and monitoring plan.

## 12. Common Misconceptions

- **Assuming cooperative has no rebalances:** cooperative still rebalances, but revokes only partitions that need to move.
- **Assuming cooperative always finishes in one round:** multiple rounds may be needed for old owners to relinquish partitions before new owners receive them.
- **Equating `StickyAssignor` with `CooperativeStickyAssignor`:** Sticky keeps assignments stable; CooperativeSticky adds incremental revocation.
- **Assuming eager revokes only changed partitions:** the eager protocol revokes the entire assignment before reassigning.
- **Clearing all state in every `onPartitionsRevoked`:** with cooperative rebalance, a consumer may still keep other partitions.
- **Continuing to process partitions after revocation:** this can cause concurrent processing or out-of-ownership side effects.
- **Committing all offsets in the revoke callback:** only commit completed offsets for partitions being yielded; do not commit past unfinished work.
- **Assuming cooperative eliminates duplicates:** records can still be redelivered if offsets are uncommitted or side effects are non-atomic.
- **Upgrading only one member to cooperative:** members must be compatible in protocol and assignor.
- **Increasing timeouts to fix every rebalance:** you must find root causes such as slow polls, GC pauses, downstream latency, or network errors.

Eager rebalance is simple but revokes entire assignments, which can cause broad disruption when a group changes. Cooperative rebalance reduces disruption by transferring only necessary partitions and can complete across multiple rounds. Whichever method you choose, consumers must still handle revoke/assign properly, commit offsets safely, manage per-partition state, and ensure business operations are idempotent when records are redelivered.
