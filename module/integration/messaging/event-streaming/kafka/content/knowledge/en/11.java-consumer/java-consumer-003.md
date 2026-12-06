# Subscribing by Topic List or Regular Expression

## Lesson Objectives

A Kafka consumer can subscribe to read a specific list of topics or subscribe using a regular expression to automatically receive topics whose names match a pattern. Both approaches use Kafka's consumer group management mechanism: the consumer joins a group, receives partition assignments through rebalancing, and reads data using `poll()`.

After this lesson, you will be able to:

- Use `subscribe(Collection<String>)` to subscribe to one or more topics by name.
- Use `subscribe(Pattern)` to subscribe to topics following a naming convention.
- Write Java regexes properly, especially for dots, hyphens, and topic prefixes.
- Understand how a consumer discovers new topics matching a pattern and why that can trigger a rebalance.
- Distinguish `subscribe()` from `assign()` and understand each approach's impact on the consumer group.
- Use `ConsumerRebalanceListener` to handle partition revocation and assignment.
- Safely update or cancel a subscription and check common configuration errors.

## 1. Subscriptions in Kafka Consumer

### 1.1. Subscription Describes the Topics to Read

In the Java Kafka client, `KafkaConsumer` can subscribe to topics using two primary APIs:

```java
consumer.subscribe(List.of("orders", "payments"));
```

or:

```java
consumer.subscribe(Pattern.compile("^orders\\..+$"));
```

In the first approach, the application specifies concrete topic names. In the second approach, the application provides a name-matching rule; the consumer subscribes to topics whose names match the pattern.

Calling `subscribe()` does not mean partitions are assigned immediately. The consumer must call `poll()` to participate in group coordination, send its subscription to the group coordinator, and receive its assignment. Therefore, an application that calls `subscribe()` and never calls `poll()` will not begin consuming records in the normal way.

### 1.2. Subscriptions Managed by a Consumer Group

When using `subscribe()`, the consumer participates in group management. Members in the same group share the partitions of the topics to which the group subscribes. The Kafka coordinator and partition assignor coordinate partition assignment; when membership or the set of topics changes, the group may rebalance.

For example, group `order-processors` subscribes to topic `orders` with six partitions and runs three consumers:

```text
Consumer group: order-processors

Topic orders
  P0  P1  P2  P3  P4  P5
   |   |   |   |   |   |
   v   v   v   v   v   v
  C1  C1  C2  C2  C3  C3
```

The diagram only illustrates one possible assignment. Actual assignments depend on the assignor, member count, partition count, and group state. Within a single group, a partition is assigned to at most one member at a time; different groups can read the same topic independently.

## 2. Subscribing by Topic List

### 2.1. `subscribe(Collection<String>)`

Use the overload accepting `Collection<String>` when the application knows the exact topics to read:

```java
import java.time.Duration;
import java.util.List;
import java.util.Properties;

import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.serialization.StringDeserializer;

Properties props = new Properties();
props.put("bootstrap.servers", "localhost:9092");
props.put("group.id", "order-service");
props.put("key.deserializer", StringDeserializer.class.getName());
props.put("value.deserializer", StringDeserializer.class.getName());

try (KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props)) {
    consumer.subscribe(List.of("orders", "payments"));

    while (true) {
        ConsumerRecords<String, String> records =
            consumer.poll(Duration.ofMillis(500));

        for (ConsumerRecord<String, String> record : records) {
            System.out.printf(
                "topic=%s partition=%d offset=%d key=%s value=%s%n",
                record.topic(), record.partition(), record.offset(),
                record.key(), record.value()
            );
        }
    }
}
```

Key points to note:

- `group.id` identifies the consumer group the consumer joins.
- Key and value deserializers must match the byte format written by the producer.
- `subscribe()` accepts topic names, not regexes.
- `poll()` is the main loop to receive records and keep group coordination active.
- The example uses an infinite loop to focus on the API; a real application needs proper shutdown procedures and exception handling.

### 2.2. Subscribing to Multiple Topics at Once

If topics belong to the same business domain and need to be processed by one consumer group, you can subscribe to them in a single collection:

```java
List<String> topics = List.of(
    "orders",
    "payments",
    "shipments"
);

consumer.subscribe(topics);
```

All partitions of the subscribed topics can be distributed across the consumer group. There is no global ordering guarantee across topics or partitions; if business logic requires ordering, define the ordering scope and use appropriate keys/partitions.

### 2.3. Calling `subscribe()` Again Replaces the Current Subscription

`subscribe()` sets a new subscription set. Do not assume calling it again with a new topic will automatically append that topic to the previous list.

For example, if you initially subscribed to `orders` and then call:

```java
consumer.subscribe(List.of("payments"));
```

the new subscription is `payments`; `orders` is no longer part of the subscribed set. If you want to add a topic while keeping existing topics, the application must maintain the topic set and pass the entire desired set again:

```java
Set<String> topics = new HashSet<>(List.of("orders", "payments"));
topics.add("shipments");

consumer.subscribe(topics);
```

Changing the subscription can trigger a group rebalance and change partition assignments. Do not update the subscription continuously on a per-record basis.

### 2.4. Overload with `ConsumerRebalanceListener`

You can pass a listener when subscribing:

```java
consumer.subscribe(
    List.of("orders", "payments"),
    new ConsumerRebalanceListener() {
        @Override
        public void onPartitionsRevoked(
                Collection<TopicPartition> partitions) {
            System.out.println("Revoked: " + partitions);
        }

        @Override
        public void onPartitionsAssigned(
                Collection<TopicPartition> partitions) {
            System.out.println("Assigned: " + partitions);
        }
    }
);
```

The listener is useful for saving processing progress, releasing partition-bound resources, or initializing state when partitions are assigned. Detailed handling is covered in the rebalance section below.

## 3. Subscribing by Regular Expression

### 3.1. `subscribe(Pattern)`

Use `Pattern` when topics are named following a convention and the application wants to receive all matching topics without listing every name:

```java
import java.util.regex.Pattern;

consumer.subscribe(Pattern.compile("^orders\\..+$"));
```

The pattern above matches names such as:

- `orders.created`
- `orders.cancelled`
- `orders.refunded`

It does not match `payments.created` or the name `orders` without a suffix. In regex, `.` is a wildcard for any character, so `\\.` in a Java string is used to match a literal dot in a topic name.

Kafka evaluates the pattern against topic names. Anchor regexes with `^` and `$` to clearly express the target name scope and avoid unintended overly broad patterns.

### 3.2. Common Pattern Examples

| Requirement | Java Regex | Matching Examples |
|---|---|---|
| All topics starting with `orders-` | `Pattern.compile("^orders-.*$")` | `orders-created`, `orders-v2` |
| Topics in the `orders` or `payments` domain | `Pattern.compile("^(orders|payments)\\..+$")` | `orders.created`, `payments.failed` |
| Topics with suffix `.events` | `Pattern.compile("^.+\\.events$")` | `orders.events`, `inventory.events` |
| Numerically versioned topics | `Pattern.compile("^orders-v[0-9]+$")` | `orders-v1`, `orders-v12` |

Example subscribing to both domains:

```java
Pattern topicPattern = Pattern.compile(
    "^(orders|payments)\\..+$"
);

consumer.subscribe(topicPattern);
```

Patterns reduce the need to update the topic list in the application when new topics following the convention are created. However, they can also cause the consumer to receive extra topics that the application team did not intend to process if the naming convention is not strict enough.

### 3.3. Patterns Are Evaluated Against Topic Metadata

The consumer needs to know the topic names in the cluster to determine which topics match the pattern. When metadata is refreshed, the client re-evaluates the set of matching topics. If a new topic is created and its name matches the pattern, the consumer can automatically add that topic to its subscription.

Example:

```text
Pattern: ^orders\\..+$

Initially metadata has:
  orders.created
  orders.cancelled

Current subscription:
  orders.created
  orders.cancelled

Later, administrator creates:
  orders.refunded

When consumer detects new metadata:
  orders.created
  orders.cancelled
  orders.refunded

Topic set changed -> consumer group may rebalance
```

Discovering a new topic does not necessarily happen at the exact moment the topic is created. It depends on the metadata refresh cycle, metadata requests, and client connection state. `metadata.max.age.ms` is a configuration related to periodic metadata refreshes; the client may also refresh earlier when needed.

A pattern subscription is not a topic creation command. It only describes how to select topic names from metadata visible to the client. Whether topics are created automatically is a separate matter depending on broker/client configuration and administrative actions.

### 3.4. Pattern Overload with Listener

You can combine a regex with a rebalance listener:

```java
Pattern pattern = Pattern.compile("^orders\\..+$");

consumer.subscribe(pattern, new ConsumerRebalanceListener() {
    @Override
    public void onPartitionsRevoked(Collection<TopicPartition> partitions) {
        saveProgressBeforeRevocation(partitions);
    }

    @Override
    public void onPartitionsAssigned(Collection<TopicPartition> partitions) {
        initializePartitionState(partitions);
    }
});
```

The functions in the example represent illustrative application-defined logic. The listener can also be used to log partition assignments, close per-partition resources, or restore processing state.

## 4. Writing Safe Regexes for Topic Naming Conventions

### 4.1. Use Clear Namespaces

A consistent topic naming convention makes patterns easy to bound:

```text
<domain>.<entity-or-event>.<version>

orders.created.v1
orders.cancelled.v1
payments.completed.v1
inventory.changed.v2
```

The order service's consumer can use:

```java
Pattern.compile("^orders\\..+\\.v[0-9]+$")
```

If the topic naming convention lacks clear namespaces, a broad regex may accidentally match another service's topics.

### 4.2. Avoid Overly Broad Regexes

Example:

```java
Pattern.compile(".*")
```

This pattern can match nearly every topic name visible to the client. That can cause the consumer to subscribe to unrelated topics, increase the number of distributed partitions, alter consumer load, and trigger rebalances whenever new topics appear.

You should:

- Restrict by explicit prefix/domain.
- Use alternation groups for allowed domains.
- Anchor the pattern with `^` and `$`.
- Verify the actual matched topic list in a test environment before deploying.
- Confirm that ACLs and deserializers match all topics that could possibly be matched.

### 4.3. Pay Attention to Escaping in Java Strings

Regexes are written inside Java string literals, so backslashes need double escaping across two syntax layers.

Example:

```java
// Intended regex: ^orders\..+$
Pattern p = Pattern.compile("^orders\\..+$");
```

Writing `"^orders\..+$"` may be an invalid Java string because `\.` is not a valid escape sequence in a Java string literal. When placing a raw regex in a configuration file or YAML, also check the escaping rules of the containing format.

## 5. Consumer Groups and Rebalances When the Topic Set Changes

### 5.1. Why Can Subscription Changes Cause a Rebalance?

The group coordinator needs to recompute assignments when a member joins/leaves the group or when the set of topics/partitions the group cares about changes. Situations that can trigger a rebalance include:

- A new consumer joins or an existing consumer leaves the group.
- A consumer fails to send heartbeats/polls on time and is considered inactive.
- The topic list subscription is modified.
- A pattern subscription discovers a new matching topic or the set of matching topics changes.
- The partition count or topic state changes.

During a rebalance, some partitions may be revoked from the current consumer and assigned to another member. The application must properly handle offsets and in-flight work to avoid skipping or duplicating processing.

### 5.2. `ConsumerRebalanceListener`

The listener has two commonly used callbacks:

- `onPartitionsRevoked`: called when partitions are about to be revoked during a normal rebalance. Applications typically commit safely processed progress and stop tasks tied to those partitions.
- `onPartitionsAssigned`: called after partitions are assigned to the consumer. The application can initialize state or restore relevant data.

Newer Kafka client versions also have an `onPartitionsLost` callback to notify that partition ownership was lost without a normal revocation process. Check the API version in use before implementing this callback.

Complete listener example with the two common callbacks:

```java
ConsumerRebalanceListener listener = new ConsumerRebalanceListener() {
    @Override
    public void onPartitionsRevoked(Collection<TopicPartition> partitions) {
        // Commit only completely processed offsets.
        consumer.commitSync(offsetsForCompletedRecords(partitions));
        stopPartitionWorkers(partitions);
    }

    @Override
    public void onPartitionsAssigned(Collection<TopicPartition> partitions) {
        initializePartitionWorkers(partitions);
    }
};

consumer.subscribe(List.of("orders", "payments"), listener);
```

`offsetsForCompletedRecords`, `stopPartitionWorkers`, and `initializePartitionWorkers` are application-implemented methods. Do not commit offsets higher than the contiguously completed position; if you commit past unfinished records, the new consumer may skip that work.

### 5.3. Callbacks Must Be Short and Safe

The rebalance listener is invoked on the consumer's control thread, usually tied to the `poll()` call. Do not run long-lived work, unbounded HTTP calls, or wait indefinitely on a worker inside the callback. Doing so can prolong the rebalance and destabilize the consumer group.

If the application processes records asynchronously, before a partition is revoked you must:

1. Stop accepting new work for that partition.
2. Wait for or gracefully cancel running tasks.
3. Determine the contiguously processed offset.
4. Commit offsets safely if ownership still holds and policy permits.
5. Release partition-bound state/resources.

A consumer can receive records again after a rebalance or crash. Therefore, business side effects should still be idempotent.

## 6. Updating and Canceling a Subscription

### 6.1. Updating the Topic List

When the application needs to add or remove a topic in a static list, rebuild the desired set and call `subscribe()` with the entire set:

```java
Set<String> topics = new HashSet<>(List.of("orders", "payments"));

// After runtime configuration changes:
topics.add("shipments");
topics.remove("payments");

consumer.subscribe(topics);
```

Updates should be coordinated from the consumer-owning thread. `KafkaConsumer` is not designed for multiple threads to call standard operations concurrently; only `wakeup()` is provided as a mechanism to wake up the consumer thread from another thread.

### 6.2. `unsubscribe()`

Call `unsubscribe()` to cancel the current subscription:

```java
consumer.unsubscribe();
```

After canceling, the consumer is no longer subscribed to topics/partitions via group-managed subscription. This operation may cause the group to rebalance and assign partitions to other members. If the application no longer needs the consumer, it is usually best to close it with `close()` to leave the group and release resources.

### 6.3. Checking Subscription and Assignment

The following two APIs serve two different purposes:

```java
Set<String> subscribedTopics = consumer.subscription();
Set<TopicPartition> assignedPartitions = consumer.assignment();
```

- `subscription()` indicates which topics the consumer has subscribed to.
- `assignment()` indicates which partitions are currently assigned to the consumer.

After `subscribe()` but before group coordination completes, `assignment()` may still be empty. Do not use `subscription()` to infer that the consumer already holds partitions or is actively reading data.

## 7. How Does `subscribe()` Differ from `assign()`?

`subscribe()` uses group management so Kafka coordinates dividing partitions among consumers. `assign()` directly sets the partitions a consumer will read:

```java
consumer.assign(List.of(
    new TopicPartition("orders", 0),
    new TopicPartition("orders", 1)
));
```

Comparison:

| Criterion | `subscribe()` | `assign()` |
|---|---|---|
| Input | Topic names or regex pattern | Specific list of `TopicPartition` |
| Partition distribution | Managed by group coordinator/assignor | Specified by the application itself |
| Automatic rebalance | Yes, per consumer group | No group-managed partition assignment |
| Discovering new topics via regex | Can automatically expand subscription | No; application must discover and assign manually |
| Best suited for | Typical consumer services, scaling members | Tools reading specific partitions, independent processing, or custom assignment management |

Do not mix `subscribe()` and `assign()` on the same consumer as two simultaneous mechanisms. Calling one API changes the consumer's subscription/assignment mode. If the application uses `assign()`, it is responsible for distributing partitions, handling ownership, and preventing two processes from reading/writing progress in an uncontrolled manner.

## 8. Consumer Configuration and Access Permissions

A consumer using `subscribe()` typically requires:

| Configuration | Role |
|---|---|
| `bootstrap.servers` | List of brokers to initiate connection and fetch metadata |
| `group.id` | Consumer group name |
| `key.deserializer` | Decodes key bytes |
| `value.deserializer` | Decodes value bytes |
| `auto.offset.reset` | Policy when the group has no offset or the offset is no longer valid |
| `enable.auto.commit` | Enables/disables automatic offset commit |
| `allow.auto.create.topics` | Allows consumer metadata requests to trigger auto topic creation where broker supports it |
| `metadata.max.age.ms` | Maximum interval for periodic metadata refresh |

With regex subscriptions, the consumer must be able to see metadata for matching topics. The principal also needs appropriate permissions to describe and read those topics, along with permission to use the consumer group. If a pattern matches a topic that the principal is not authorized to access, the consumer may encounter authorization errors or be unable to consume that topic. Specific ACL rules depend on the cluster's security mechanism and version.

Do not use a broad regex and then grant cluster-wide read permissions just to avoid errors. Design namespaces and ACLs around domain/service ownership.

## 9. Spring Kafka: Declaring a Topic List or Topic Pattern

In Spring Kafka, `@KafkaListener` can subscribe to topics by name list or by pattern:

```java
@KafkaListener(
    topics = {"orders", "payments"},
    groupId = "order-service"
)
public void consume(String payload) {
    process(payload);
}
```

With a pattern:

```java
@KafkaListener(
    topicPattern = "^(orders|payments)\\..+$",
    groupId = "order-service"
)
public void consume(String payload) {
    process(payload);
}
```

Spring Kafka builds the corresponding subscription for the listener container. Patterns are also subject to metadata refresh, topic naming conventions, and group rebalances just like the underlying Java client. Check the Spring Kafka version in use, as annotation attributes and container configuration options may vary by version.

## 10. Common Errors

| Error / Anti-Pattern | Cause | Solution |
|---|---|---|
| Using regex in `subscribe(Collection<String>)` | This overload expects concrete topic names | Use `subscribe(Pattern)` if regex is needed |
| Pattern `orders.*` does not match as expected | `.` in regex is a wildcard; `*` repeats the preceding character | Use `^orders\\..+$` to match prefix `orders.` |
| Calling `subscribe()` a second time loses old topics | The new call replaces the subscription set | Maintain and pass the entire desired topic set again |
| New topic does not appear immediately in pattern subscription | Client has not refreshed metadata or topic is not yet created/visible | Check metadata, broker connection, and refresh interval |
| Continuous group rebalances after new topics are created | Many new topics or overly broad subscription pattern changes the partition set | Narrow naming conventions and roll out topics intentionally |
| Consumer calls `subscribe()` but receives no records | Not polling yet, topic empty, offset at end, or deserializer/ACL error | Check poll loop, assignment, offsets, logs, and permissions |
| Using `assign()` and expecting the group to distribute partitions | `assign()` is manual assignment | Use `subscribe()` if group management is needed |
| Committing offsets higher than processed records | Parallel processing without tracking contiguously completed offsets | Commit only up to the contiguously processed successful position |
| Regex matches unintended topics | Pattern lacks namespace or is too broad | Anchor regex, inspect matched list and ACLs |

## 11. Subscription Checklist

Before deploying a consumer, verify:

- Is the topic list stable and known in advance? If yes, prefer an explicit list.
- Is automatic discovery of new topics by naming convention needed? If yes, use a narrow, controlled pattern.
- Has the regex been tested against valid and disallowed topic names?
- Are `group.id`, deserializers, and offset policy configured?
- Does the consumer call `poll()` regularly and handle shutdown properly?
- Is there a listener to save progress when partitions are revoked?
- Does the application handle duplicates after a rebalance/crash?
- Do ACLs allow the principal to describe/read matched topics and use the group?
- Has behavior been tested when new topics are created or topics are deleted?
- Have group-managed `subscribe()` and manual `assign()` been clearly distinguished?

## 12. Self-Check Questions

1. How do `subscribe(Collection<String>)` and `subscribe(Pattern)` differ in their input?
2. Why does calling `subscribe()` not mean partitions are assigned immediately?
3. In Java regex, why must you write `\\.` to match a dot in a topic name?
4. Which topics does pattern `^orders\\..+$` match and which does it not match?
5. Through what mechanism does a consumer discover a new topic matching a pattern?
6. Why can a new topic matching a regex trigger a rebalance?
7. Does calling `subscribe()` a second time automatically add topics to the previous list?
8. What should `onPartitionsRevoked` and `onPartitionsAssigned` be used for?
9. How does `subscription()` differ from `assignment()`?
10. Why should `subscribe()` and `assign()` not be mixed on the same consumer?
11. If a regex matches a topic that the principal does not have read permission for, what issue might the application encounter?
12. When should an explicit topic list be chosen instead of a regex pattern?

## Conclusion

`subscribe(Collection<String>)` is suitable when the application knows the exact topics to read; `subscribe(Pattern)` is suitable when topics follow a naming convention and the consumer needs to automatically pick up new matching topics. Both rely on group coordination, `poll()`, and rebalancing to distribute partitions. Regexes must be tightly scoped, listeners must handle revocation/assignment safely, and the application must distinguish subscription from assignment. The right choice allows consumers to scale while keeping topics, access permissions, and processing progress under control.
