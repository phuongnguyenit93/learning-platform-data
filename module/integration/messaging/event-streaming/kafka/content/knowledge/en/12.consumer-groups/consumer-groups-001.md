# `group.id` and the Independence Between Groups Reading the Same Topic

## Lesson Objectives

A Kafka consumer group allows multiple consumers to share the processing of a data stream. The `group.id` value identifies the logical group a consumer joins. Consumers using the same `group.id` coordinate partition assignment and share reading progress; consumers using different `group.id` values operate as independent groups, each with its own assignment and offsets.

After this lesson, you can:

- Explain the role of `group.id` in a consumer group.
- Distinguish multiple consumers in the same group from multiple independent groups reading the same topic.
- Describe how Kafka distributes partitions within a group and how each group tracks its own offsets.
- Understand where committed offsets are stored and the meaning of committing an offset.
- Choose a stable `group.id` so an application resumes from its previous progress after a restart.
- Use `auto.offset.reset` properly when a group does not yet have a valid offset.
- Design multiple independent processing pipelines—such as business projection, notifications, and analytics—reading the same topic.
- Identify issues caused by using the wrong `group.id`, unintentionally creating new groups, or letting group lag exceed retention.

## 1. What Is `group.id`?

### 1.1. Identifying a Logical Processing Group

`group.id` is the configuration property that identifies a consumer group. Consumers with the same `group.id` value join the same logical group and have partitions assigned to them by Kafka. For example:

```properties
bootstrap.servers=localhost:9092
group.id=order-projection
key.deserializer=org.apache.kafka.common.serialization.StringDeserializer
value.deserializer=org.apache.kafka.common.serialization.StringDeserializer
```

In this example, `order-projection` is the name of the processing group. When another instance starts with the same `group.id`, that instance joins the existing group and can take over a subset of partitions from other members.

`group.id` is not a consumer instance name, a topic name, or a message identifier. It represents a logical subscription with its own reading progress. The group name should remain stable throughout the lifecycle of the same processing application, unless you intentionally want to start an independent consumption progress.

### 1.2. Why Does Kafka Need a Group ID?

Kafka needs to know which consumers are coordinating with one another in order to:

- Distribute partitions among members of the same group.
- Track members joining, leaving, or losing connectivity.
- Coordinate rebalances when membership or subscriptions change.
- Store and restore the group's committed offsets per topic-partition.
- Monitor the progress and consumer lag of each group.

The group coordinator manages group operations. Each group has a coordinator responsible for coordinating membership and offset commits. Consumers in the group must use the same `group.id` to participate in this mechanism.

### 1.3. `group.id` Must Be Configured Consistently

If two instances of the same application need to share load, they must use the same `group.id` value. If they are accidentally configured differently, Kafka treats them as two separate groups; both may read all partitions of the topic and cause duplicate business-level processing.

Conversely, if two applications need to receive all events independently but share the same `group.id`, they will split the partitions between them. Each application will receive only part of the data stream instead of both receiving everything.

## 2. Same `group.id`: Partition Sharing and Load Balancing

### 2.1. Members of the Same Group Do Not Broadcast Every Record to Each Other

When multiple consumers subscribe to a topic using the same `group.id`, Kafka divides the partitions among the members. At any given time, a partition is assigned to at most one member in the group. Therefore, members in the same group share the work; each member does not receive a copy of every record from all partitions.

For example, topic `orders` has six partitions and group `order-service` has three consumers:

```text
Topic: orders
  P0   P1   P2   P3   P4   P5
   |    |    |    |    |    |
   v    v    v    v    v    v
  C1   C1   C2   C2   C3   C3

Group ID: order-service
```

The assignment above is just an example. A partition assignor may produce a different distribution. What matters is that each partition is assigned to only one member in the group at a time, while different partitions can be processed in parallel.

### 2.2. More Consumers Does Not Mean Infinite Parallelism

Maximum parallelism at the consumer group layer is bounded by the number of assignable partitions. For example, a topic with three partitions:

| Consumers in the same group | Typical outcome |
|---:|---|
| 1 | One consumer receives all three partitions |
| 2 | Two consumers split the three partitions |
| 3 | Each consumer can receive one partition |
| 5 | At most three consumers receive partitions; at least two consumers have no partitions |

Adding consumers beyond the partition count does not allow a single partition to be processed in parallel by multiple members of the same group. If higher parallelism is needed, consider the partition count, per-partition processing capacity, and ordering requirements before changing the topology.

### 2.3. Scaling Out by Keeping the Same Group ID

When deploying additional instances of the same service, keep the same `group.id` so the new instances join the existing group:

```text
Before scaling:
  group.id = order-projection
  Consumer A -> P0, P1, P2, P3

After scaling:
  group.id = order-projection
  Consumer A -> P0, P1
  Consumer B -> P2, P3
```

Kafka may perform a rebalance to transfer assignments. During a rebalance, consumption on some partitions may pause temporarily. The application must handle offsets, in-flight work, and idempotent side effects to avoid missing or duplicating processing.

If each instance uses a different `group.id`, they do not scale out by sharing load. Instead, each instance creates an independent group and may read the entire topic.

## 3. Different Group IDs: Each Group Reads Independently

### 3.1. One Topic Can Serve Multiple Applications

Kafka stores records in a topic. Multiple consumer groups can read the same topic independently without requiring the producer to send an extra copy for each application.

For example, topic `orders` is consumed by three applications:

```text
                         Topic: orders
                      P0   P1   P2   P3
                       |    |    |    |
          +------------+----+----+----+------------+
          |                         |              |
          v                         v              v
  Group: order-service     Group: notification   Group: analytics
  group.id=order-service   group.id=notification group.id=analytics
          |                         |              |
          v                         v              v
  Update orders            Send email/push       Aggregate reports
```

Each group can read all partitions of the topic according to its own internal assignment. Groups do not share partitions with one another. Group `order-service` reading a record does not revoke group `notification`'s ability to read that record.

### 3.2. Each Group Has Its Own Offsets

Committed offsets are tracked per combination of group, topic, and partition. You can picture the logical key as follows:

```text
(group.id, topic, partition) -> committed offset
```

For example, on the same topic `orders`, partition 0:

| Consumer group | Committed offset of P0 | Meaning |
|---|---:|---|
| `order-service` | 120 | The order processing group has committed next position 120 |
| `notification` | 95 | The notification group is at its own progress |
| `analytics` | 180 | The analytics group has read further ahead than the other two groups |

These numbers are illustrative only. One group committing offset 180 does not alter another group's offset of 120. One group can be reading quickly, another can be lagging, and a third can be paused without affecting the progress of the remaining groups.

### 3.3. Independent Progress, Shared Topic Data

Consumer groups are independent in assignment and offsets, but there is no separate physical copy of the topic per group. All groups read from the same data log stored by the brokers.

This has two consequences:

- Creating an additional consumer group does not require the producer to duplicate records into multiple topics just to serve each application.
- Topic retention still applies globally. If a segment is deleted, any group that has not yet read that data can no longer retrieve the deleted records from the topic.

Therefore, independent groups do not mean data is retained separately or indefinitely for each application. The retention period must be long enough for the slowest group and the system's replay requirements.

## 4. Example: Two Applications Reading the `orders` Topic

Suppose a sales system has two requirements:

- `order-projection` updates order status in the operational database.
- `order-analytics` reads events to aggregate reports.

Both applications need to receive all events independently, so they are configured with two different group IDs.

### 4.1. Business Group Configuration

```java
Properties orderProps = new Properties();
orderProps.put("bootstrap.servers", "localhost:9092");
orderProps.put("group.id", "order-projection");
orderProps.put("key.deserializer",
    "org.apache.kafka.common.serialization.StringDeserializer");
orderProps.put("value.deserializer",
    "org.apache.kafka.common.serialization.StringDeserializer");
orderProps.put("enable.auto.commit", "false");
```

### 4.2. Analytics Group Configuration

```java
Properties analyticsProps = new Properties();
analyticsProps.put("bootstrap.servers", "localhost:9092");
analyticsProps.put("group.id", "order-analytics");
analyticsProps.put("key.deserializer",
    "org.apache.kafka.common.serialization.StringDeserializer");
analyticsProps.put("value.deserializer",
    "org.apache.kafka.common.serialization.StringDeserializer");
analyticsProps.put("enable.auto.commit", "false");
```

Both configurations share the same bootstrap server and topic, but have different `group.id` values. Each application joins a separate consumer group, receives its own assignment, and commits its own offsets.

### 4.3. Creating Consumers and Subscribing to the Topic

```java
KafkaConsumer<String, String> orderConsumer =
    new KafkaConsumer<>(orderProps);
orderConsumer.subscribe(List.of("orders"));

KafkaConsumer<String, String> analyticsConsumer =
    new KafkaConsumer<>(analyticsProps);
analyticsConsumer.subscribe(List.of("orders"));
```

In real-world applications, the two consumers typically run in separate services/processes. If run in the same process for a demo, each consumer needs its own dedicated thread because `KafkaConsumer` is not thread-safe for normal operations.

### 4.4. Expected Result

If the topic contains records A, B, C, both groups can read A, B, C in offset order within each partition:

```text
Producer -> orders: A, B, C
                 |
          +------+------+
          |             |
          v             v
   order-projection  order-analytics
       A, B, C          A, B, C
```

If `order-projection` has committed past C while `order-analytics` has only committed past A, the two groups remain independent. The analytics group continues from its own progress.

## 5. How Offsets Are Stored and Restored per Group

### 5.1. An Offset Is a Read Position, Not a Data Copy

A consumer group stores committed offsets to remember the next position to read for each partition. A committed offset typically represents the **next offset to read**, not a business sequence number and not a copy of the record.

For example, a consumer successfully processes the record at offset 41 and commits offset 42. When the consumer restarts, the group can resume reading from offset 42 if that offset is still valid and present in the log.

### 5.2. `__consumer_offsets`

Kafka stores offset information and consumer group metadata in the internal topic `__consumer_offsets`. This internal topic is managed, partitioned, and replicated by Kafka according to cluster configuration.

An offset commit is bound to a group ID, topic, and partition. Therefore, two different groups can store two different reading positions for the same topic-partition.

Do not interact directly with `__consumer_offsets` as a business topic. Use the consumer API or Kafka administrative tools to inspect and adjust group offsets.

### 5.3. Automatic and Manual Offset Commits

With `enable.auto.commit=true`, the consumer can automatically commit offsets periodically at `auto.commit.interval.ms`. This is simple, but the application must understand that the commit time may not align exactly with when business side effects have completed.

With `enable.auto.commit=false`, the application commits explicitly:

```java
Properties props = new Properties();
props.put("bootstrap.servers", "localhost:9092");
props.put("group.id", "order-projection");
props.put("enable.auto.commit", "false");
```

After processing records successfully, the application can call `commitSync()` or `commitAsync()` according to the appropriate strategy. When processing batches or processing in parallel, only commit past the contiguous completed position; committing past an in-flight record may cause that record to be skipped after a restart.

Committing an offset does not delete records from the topic and does not affect the progress of other groups.

## 6. What Happens When Changing `group.id`?

### 6.1. A New Group ID Creates an Independent Progress

Suppose the application is currently using:

```properties
group.id=order-projection
```

And then changes it to:

```properties
group.id=order-projection-v2
```

Kafka treats this as a different group. The new group does not automatically inherit the committed offsets of `order-projection`. If there is no valid committed offset yet, the consumer applies `auto.offset.reset` to choose the starting position.

This can be useful when you want to:

- Run a new pipeline from the beginning to rebuild a projection.
- Test a new consumer without affecting the current group's progress.
- Split an application into an independent processing stream.

However, unintentionally changing the group ID can cause the consumer to re-read all data or start at the end of the log, depending on `auto.offset.reset`.

### 6.2. Keep the Group ID Across Restarts of the Same Application

If the application restarts and continues using the same `group.id`, it can resume from its saved committed offsets, provided the offsets remain valid and the corresponding data still exists within retention.

If every deployment generates a random `group.id`, Kafka sees new groups each time. Old groups may retain metadata/offsets until group retention expires; unnecessary groups can accumulate and complicate administration.

Rule of thumb: for the same logical subscription that needs to continue its progress, keep the group ID stable; for an independent logical subscription that needs its own progress, use a different group ID.

### 6.3. Do Not Reuse a Group ID from Another Environment

If staging and production accidentally use the same `group.id` against the same Kafka cluster, consumers in both environments can join the same group and split partitions between them. This causes one environment to miss data and can trigger unexpected rebalances.

Include the environment in the group name, for example:

```text
dev.order-projection
staging.order-projection
prod.order-projection
```

Even if each environment uses a separate cluster, including the environment in the name still makes logs, metrics, and ACLs easier to read.

## 7. `auto.offset.reset` When a Group Has No Valid Offset

When a new group does not yet have a committed offset for a partition, or the committed offset is no longer valid because it falls outside the current log, the consumer needs a policy to determine where to start. `auto.offset.reset` controls this case.

| Value | Behavior |
|---|---|
| `earliest` | Read from the earliest offset still available in the log |
| `latest` | Start from the current end of the log, skipping records older than the start position |
| `none` | Throw an error if no valid offset exists instead of automatically choosing a position |

Example:

```java
props.put("auto.offset.reset", "earliest");
```

`auto.offset.reset` is not applied on every consumer restart if the group already has valid committed offsets. It is only used when there is no valid offset to resume from.

Choose the policy based on your goal:

- Consumers rebuilding state or needing to process retained history: consider `earliest`.
- Consumers only interested in new events from startup and able to skip older data: consider `latest`.
- Systems requiring operators to make an explicit decision when offsets are missing: use `none` and handle the error intentionally.

Do not choose `latest` merely to avoid offset errors if the business logic cannot afford to skip records already present in the topic.

## 8. Consumer Group Usage Patterns in Production Systems

### 8.1. One Application, Multiple Instances, One Group

For example, the `inventory-projection` service runs four instances to process inventory events. All four instances use the same `group.id=inventory-projection`. Kafka distributes partitions across the four instances; if one instance stops, the group rebalances and remaining members can take over its partitions.

This pattern fits when instances are replicas of the same processing logic sharing the load.

### 8.2. Multiple Applications, Multiple Groups

For example, topic `payments` is consumed by:

| Application | Group ID | Purpose |
|---|---|---|
| Payment projection | `payment-projection` | Update payment status |
| Fraud detection | `fraud-detection` | Analyze suspicious transactions |
| Notification | `payment-notification` | Send notifications to customers |
| Data warehouse | `payment-warehouse` | Load data into the analytics system |

Each application can scale its consumer count independently without altering other groups' offsets. One lagging application does not slow down another through partition sharing; however, all applications still share broker resources, network, disk, and topic retention.

### 8.3. One Application Can Have Multiple Groups

A service can also run two independent processing streams on the same topic—for example, one stream building the current projection and another auditing data. When two streams need independent progress, they use two different consumer groups.

If two consumers are merely interchangeable instances sharing load for the same logic, they should share a single group. Do not create a new group for each thread if the goal is to increase throughput of a single pipeline.

## 9. Naming and Managing Group IDs

### 9.1. Naming Conventions

A group ID should help identify the environment, service, and processing purpose. For example:

```text
<environment>.<service>.<purpose>

prod.order-service.projection
prod.order-service.notification
prod.payment-service.fraud-detection
staging.order-service.projection
```

Conventions may vary across organizations, but a group ID should:

- Remain stable across restarts and deployments of the same pipeline.
- Distinguish applications that must read independently.
- Distinguish environments if they share a cluster.
- Avoid random names or names tied to a single pod/instance when instances are meant to share load.
- Have a clear owner and purpose to manage ACLs, metrics, and group lifecycle.

### 9.2. Group IDs and Access Control

Kafka authorization can control permissions on topics and consumer groups. A principal reading a topic typically needs appropriate permissions on the topic and permission to use the corresponding group. When changing `group.id`, the application may need ACLs for the new group.

Do not grant broader group permissions than necessary. If an application using a different group ID hits an authorization error, check the group ACL alongside the topic ACL instead of switching to another application's group ID.

### 9.3. Old Groups and Unused Offsets

When a pipeline stops running or changes its group ID, old group metadata may persist for some time. Kafka has a retention policy for committed offsets of inactive groups; the exact duration depends on broker configuration and version.

Before deleting or resetting a group's offsets, confirm that:

- No consumer instances are still using the group.
- No replay or recovery procedure depends on the current offsets.
- The application owner has approved changing the progress.
- Current offsets have been recorded in case rollback or investigation is needed.

## 10. Observing and Administering Consumer Groups

### 10.1. Listing Groups

Use the Kafka CLI to list groups in the cluster:

```bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --list
```

### 10.2. Inspecting the Status and Lag of a Group

```bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group order-projection
```

The output typically includes topic, partition, current offset, log end offset, lag, and member/host/client depending on the version, group state, and command invocation.

### 10.3. Comparing Two Groups on the Same Topic

Run `--describe` for each group to compare progress. If `order-projection` has 0 lag while `order-analytics` has 50,000 lag, the two groups are still operating independently; investigate the analytics processing capacity rather than changing the order projection's offsets.

Consumer lag indicates the gap between a group's progress and the log end offset, without by itself explaining the root cause. Also check produce rate, processing rate, rebalances, deserializer errors, business processing time, and remaining retention.

### 10.4. Group-Scoped Offset Resets

The Kafka CLI supports resetting offsets for a group, and this operation affects the progress of the specified group. Do not confuse resetting a group's offsets with deleting records from a topic.

For example, previewing a reset plan to the beginning of the log (stop the consumer group as required by the tool/version before executing):

```bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --group order-analytics \
  --topic orders \
  --reset-offsets \
  --to-earliest \
  --dry-run
```

Only remove `--dry-run` after verifying the topic/partitions and confirming the impact. Resetting the `order-analytics` group does not change the committed offsets of `order-projection`, but it can cause analytics to re-read many records and repeat side effects if the application is not idempotent.

## 11. Common Mistakes

| Mistake / Anti-pattern | Cause | Solution |
|---|---|---|
| Each instance creates a different `group.id` while processing the same pipeline | Instances become independent groups and redundantly read the entire stream | Use a single shared, stable group ID across instances of the same logic |
| Two independent applications share a group ID | Kafka splits partitions between the two applications | Assign a separate group ID for each logical subscription |
| Each deployment generates a new group ID | The group does not find old offsets and applies the reset policy | Keep the group ID stable across deployments |
| Staging and production share a group ID on the same cluster | Both environments join the same group and split partitions | Include the environment in the group ID or use separate clusters |
| Scaling consumers past the partition count without throughput gains | No more partitions left to assign | Measure bottlenecks and review the partition topology |
| Assuming independent groups each have their own copy of data | Groups share the topic log | Size retention to accommodate the slowest group |
| Using `latest` for a new group when history is required | Consumers start at the end of the log and skip old records | Choose `earliest` if retained data needs to be replayed |
| Resetting offsets on the wrong group | Another application's progress is altered | Verify the group ID and run `--dry-run` first |
| Not monitoring per-group lag | A group can fall behind until data expires from retention | Monitor lag, processing rate, and remaining retention time |

## 12. Consumer Group Design Checklist

Before deploying a consumer, answer these questions:

- Are the instances replicas of the same pipeline? If so, do they share the same `group.id`?
- Do applications need to receive all events independently? If so, does each application have its own group ID?
- Is the group ID stable across restarts and deployments?
- Does the group name distinguish the environment and processing purpose?
- Is the partition count sufficient for the desired parallelism within each group?
- Is `auto.offset.reset` appropriate when the group is new or offsets are no longer valid?
- Do offset commits occur after processing succeeds according to business requirements?
- Is topic retention sufficient for the highest-lag group and replay needs?
- Do ACLs allow the principal to read the topic and use the right group?
- Does your dashboard track lag, members, assignments, and rebalances per group?
- Does the offset reset procedure verify the group, topic, partitions, and plan before execution?

## 13. Self-Check Questions

1. What does `group.id` identify in a Kafka consumer?
2. Why do instances of the same application need to share a group ID when scaling out load?
3. If two consumers in the same group read a topic with four partitions, how does Kafka assign partitions?
4. Why does adding consumers beyond the partition count not increase parallelism infinitely?
5. Do two different groups reading the `orders` topic share partitions with each other?
6. Which components uniquely identify a committed offset?
7. Why can changing `group.id` cause a consumer to re-read data or start from the end of the log?
8. How do `auto.offset.reset=earliest` and `latest` differ when a group has no valid offset?
9. Why are independent groups still affected by shared topic retention?
10. What can happen if staging and production accidentally use the same group ID on one cluster?
11. Does resetting offsets for the analytics group change the offsets of the projection group?
12. Should you use a shared group ID or separate group IDs when deploying additional instances of the same pipeline?

## Conclusion

`group.id` identifies a consumer group and its own reading progress. Consumers in the same group share partitions to scale out; different groups can read the same topic independently, each with its own assignments and committed offsets. Keeping a stable group ID allows a pipeline to resume from previous progress after a restart, while creating a new group ID starts an independent consumption stream that requires choosing an initial offset policy. Clear group ID design enables multiple applications to consume an event stream without accidentally splitting load or disrupting each other's progress.
