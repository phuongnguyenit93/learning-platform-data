# Adding Partitions and Checking Change Preconditions

## Lesson Objectives

When throughput grows or consumers need more parallel processing capacity, administrators can increase the partition count of a Kafka topic using the Admin API. This operation creates new partitions and updates topic metadata. Before making the change, you need to check the current partition count, replication factor, broker capacity, replica assignment, ACL permissions, and the impact on application key ordering.

This lesson walks through using Kafka `AdminClient` to read topic metadata, verify preconditions, run validation-only checks, and invoke `createPartitions`. Learners also practice with Kafka CLI, integrate `AdminClient` into Spring Kafka, and plan safe changes for active consumer groups.

After this lesson, learners can:

- Explain how partition count affects parallelism and data distribution.
- Inspect topic metadata, partitions, leaders, replicas, and ISRs before making changes.
- Increase partitions with `AdminClient.createPartitions`.
- Use `validateOnly` to check a request without applying changes.
- Specify replica assignments for new partitions when needed.
- Evaluate broker capacity, replication factor, rack awareness, and ACLs.
- Understand the impact of increasing partitions on key mapping, ordering, consumer rebalances, and lag.
- Perform the change via Kafka CLI and integrate the operation in Spring.

## 1. Why increase the partition count?

A partition is the unit of storage and parallel processing in a Kafka topic. Each partition has its own log, its own offsets, and a leader broker serving read/write requests. A consumer group can distribute partitions across multiple consumers to scale parallel processing.

For example, topic `orders` has three partitions:

~~~text
orders-0
orders-1
orders-2
~~~

If the group has six consumers, at most three consumers can be assigned partitions; the remaining three consumers have no partitions to read. Increasing the topic to six partitions can allow all six consumers to work concurrently, provided workload and broker capacity are suitable.

~~~mermaid
flowchart TB
    subgraph BEFORE["Before increase: 3 partitions"]
        P0["orders-0"] --> C0["Consumer 0"]
        P1["orders-1"] --> C1["Consumer 1"]
        P2["orders-2"] --> C2["Consumer 2"]
        C3["Consumer 3<br/>idle"]
    end
    subgraph AFTER["After increase: 6 partitions"]
        Q0["orders-0"] --> D0["Consumer 0"]
        Q1["orders-1"] --> D1["Consumer 1"]
        Q2["orders-2"] --> D2["Consumer 2"]
        Q3["orders-3"] --> D3["Consumer 3"]
        Q4["orders-4"] --> D4["Consumer 4"]
        Q5["orders-5"] --> D5["Consumer 5"]
    end
~~~

Increasing partitions can help:

- Increase the number of parallel reader threads in a consumer group.
- Spread write load and data across more partition leaders.
- Reduce the data volume each individual partition handles in certain workloads.
- Support scaling application concurrency when consumers were previously constrained by partition count.

Increasing partitions does not automatically increase throughput. If the bottleneck lies in a database, network, serializer, broker disk, or consumer business logic, adding partitions may yield little improvement.

## 2. Things to understand before making changes

### 2.1. Partition count is the target total partition count

When a topic currently has six partitions and you want to increase it to ten, the value passed to the Admin API is the new total partition count `10`, not the number of partitions to add (`4`).

~~~text
Current partition count = 6
Target partition count  = 10
New partitions          = 4
~~~

Kafka creates partitions with subsequent IDs, such as partitions 6, 7, 8, and 9. Existing partitions keep their data and offsets unchanged.

### 2.2. Kafka only supports increasing partitions

You cannot decrease the partition count of an existing topic with `createPartitions`. If you need fewer partitions, the standard approach is to create a new topic with the desired partition count and migrate data, producers, and consumers according to a plan.

Do not delete the old topic before verifying that data, consumer groups, and applications have completely transitioned.

### 2.3. Increasing partitions does not move existing data

Records already stored in existing partitions are not automatically redistributed to new partitions. New partitions begin receiving records after metadata updates and producers run their partitioners with the updated partition count.

This means:

- Historical data stays in the original partitions.
- Consumer groups receive assignments that include the added partitions.
- New records may be distributed to the new partitions.
- Lag and throughput should be monitored after the change.

### 2.4. Partition count affects key mapping

For keyed records, the default partitioner typically hashes the serialized key combined with the partition count to select a partition. When the partition count changes, the same key can map to a different partition for subsequently sent records.

For example:

~~~text
Before: hash(order-42) -> partition 1 of 3 partitions
After:  hash(order-42) -> partition 5 of 6 partitions
~~~

This is an illustrative example; the actual partition depends on the serializer, partitioner, and client algorithm.

Kafka only guarantees record ordering within a single partition. If an older event for `order-42` resides in partition 1 and a new event with the same key goes to partition 5 after the partition increase, the two events may be processed independently by consumers and lose global per-key ordering.

If business logic requires strict per-key ordering across the entire data lifecycle, evaluate carefully before increasing partitions. Options include:

- Keeping the partition count unchanged for that topic.
- Creating a new topic version and performing a controlled migration.
- Using a custom partitioner with a stable mapping, though capacity and partition ranges must be designed upfront.
- Embedding a business sequence/version in events and enforcing ordering at the consumer.

Do not assume using the same key guarantees invariant ordering across partition count changes.

## 3. Preflight: checking preconditions before increasing partitions

Do not run `createPartitions` immediately upon seeing consumer lag. First identify the bottleneck and verify topic/cluster preconditions.

### 3.1. Inspecting topic metadata

Gather:

- Does the topic exist with the exact name?
- What is the current partition count?
- Does every partition have a valid leader?
- Does the replica assignment match the desired replication factor?
- Does the ISR have enough replicas to meet durability requirements?
- Are there any offline or under-replicated partitions?

Kafka CLI:

~~~bash
kafka-topics.sh --bootstrap-server localhost:9092 \
  --describe --topic orders
~~~

Example output:

~~~text
Topic: orders  PartitionCount: 6  ReplicationFactor: 3
Topic: orders  Partition: 0  Leader: 1  Replicas: 1,2,3  Isr: 1,2,3
Topic: orders  Partition: 1  Leader: 2  Replicas: 2,3,1  Isr: 2,3,1
...
~~~

If ISRs are incomplete or partitions are offline, resolve cluster health first. Adding partitions while brokers are missing replicas can increase metadata, disk, and replication pressure.

### 3.2. Checking broker capacity

Each new partition adds:

- Partition logs and segment files.
- Replicas across brokers according to the replication factor.
- File handles, metadata, and index overhead.
- Replication, recovery, and leader election work.
- Consumer assignments and offset state.

Estimate the number of new replicas:

~~~text
New partition replicas
  = (target partition count - current partition count)
    x replication factor
~~~

Example increasing from 6 to 12 partitions with replication factor 3:

~~~text
New partitions = 12 - 6 = 6
New replicas   = 6 x 3 = 18
~~~

This is the additional replica count across the entire cluster, not 18 replicas per broker. Check distribution across brokers, racks, disks, and networks.

### 3.3. Checking replication factor and min.insync.replicas

When increasing partitions without specifying custom replica assignments, Kafka generates assignments for the new partitions using the topic's replication factor. Ensure enough eligible brokers exist with sufficient capacity.

If the topic uses `min.insync.replicas=2` and replication factor 3, enough in-sync replicas are required so producers using `acks=all` can continue writing as expected. Adding partitions does not fix under-replicated ISR conditions.

Inspect topic configs:

~~~bash
kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type topics --entity-name orders --describe
~~~

### 3.4. Checking ACLs and administrative permissions

The principal running the Admin API needs appropriate permissions on the topic. Altering partitions requires `ALTER` permission on the topic; inspecting metadata typically requires `DESCRIBE`. Clusters with additional policies may require extra permissions per security configuration.

Do not use production accounts with broader permissions than needed. Perform changes using an administrative principal authorized through the proper workflow.

### 3.5. Checking application impact

Before increasing, verify:

- Which keys and partitioners do producers use?
- Do any consumers assume a fixed partition count?
- Can consumer groups rebalance and handle additional partitions?
- Do downstream systems have concurrency limits or connection pool limits?
- Are there per-key ordering requirements?
- Do batch jobs or connectors depend on the partition count?
- Do dashboards/alerts hard-code partition lists?

In particular, if an application stores partition numbers outside Kafka or manually assigns partitions, update the design accordingly.

## 4. Reading metadata and checking preconditions with AdminClient

Java `AdminClient` lets you administer topics via asynchronous APIs. Calls return result objects containing `KafkaFuture` so applications can wait or compose tasks.

### 4.1. Creating AdminClient

~~~java
import java.util.Properties;

import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.admin.AdminClientConfig;

public class AdminClientFactory {

    public static AdminClient create() {
        Properties props = new Properties();
        props.put(AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
        props.put(AdminClientConfig.CLIENT_ID_CONFIG, "topic-admin-tool");
        return AdminClient.create(props);
    }
}
~~~

In production, include TLS/SASL, credentials, request timeouts, and client IDs according to cluster operational standards. Do not hardcode passwords in source code.

### 4.2. Reading the current partition count

~~~java
import java.util.Collections;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.admin.TopicDescription;

public class TopicInspector {

    public static int partitionCount(AdminClient admin, String topic)
            throws Exception {
        TopicDescription description = admin
            .describeTopics(Collections.singleton(topic))
            .values()
            .get(topic)
            .get(15, TimeUnit.SECONDS);

        return description.partitions().size();
    }
}
~~~

`TopicDescription.partitions()` contains partition metadata. From each `TopicPartitionInfo`, you can read the partition ID, leader, replicas, and ISR to inspect topic health.

Example iterating over assignments:

~~~java
TopicDescription description = admin
    .describeTopics(Collections.singleton("orders"))
    .values()
    .get("orders")
    .get();

description.partitions().forEach(partition -> {
    System.out.printf(
        "partition=%d leader=%s replicas=%s isr=%s%n",
        partition.partition(),
        partition.leader(),
        partition.replicas(),
        partition.isr()
    );
});
~~~

In production code, set explicit timeouts on futures and handle exceptions when the topic does not exist or the principal lacks `DESCRIBE` permission.

### 4.3. Checking available brokers

~~~java
admin.describeCluster().nodes().get().forEach(node ->
    System.out.printf(
        "brokerId=%d host=%s port=%d rack=%s%n",
        node.id(),
        node.host(),
        node.port(),
        node.rack()
    )
);
~~~

The node list lets you inspect broker count and rack information if the cluster exposes rack metadata. Having enough brokers by count does not automatically mean sufficient capacity; verify disk, network, CPU, and replica placement.

## 5. Increasing partitions with AdminClient.createPartitions

The primary API is:

~~~java
admin.createPartitions(
    Map<String, NewPartitions> newPartitions,
    CreatePartitionsOptions options
);
~~~

`NewPartitions.increaseTo(targetCount)` takes the desired total partition count. `CreatePartitionsOptions` allows setting a timeout and `validateOnly`.

### 5.1. Check first, then increase

~~~java
import java.util.Collections;
import java.util.Map;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.admin.CreatePartitionsOptions;
import org.apache.kafka.clients.admin.NewPartitions;
import org.apache.kafka.clients.admin.TopicDescription;

public class PartitionManager {

    public static void increase(
            AdminClient admin,
            String topic,
            int targetCount) throws Exception {

        TopicDescription description = admin
            .describeTopics(Collections.singleton(topic))
            .values()
            .get(topic)
            .get(15, TimeUnit.SECONDS);

        int currentCount = description.partitions().size();

        if (targetCount <= currentCount) {
            throw new IllegalArgumentException(
                "Target partition count must be greater than current count"
            );
        }

        Map<String, NewPartitions> request = Collections.singletonMap(
            topic,
            NewPartitions.increaseTo(targetCount)
        );

        CreatePartitionsOptions options =
            new CreatePartitionsOptions().timeoutMs(30000);

        admin.createPartitions(request, options)
            .all()
            .get(35, TimeUnit.SECONDS);
    }
}
~~~

The snippet above checks the partition count before issuing the request. In real administrative applications, add checks for leader/ISR health, broker capacity, ACLs, and approvals before calling `increase`.

### 5.2. Validate-only before applying

`validateOnly(true)` asks the broker to validate the request without making changes:

~~~java
CreatePartitionsOptions validateOptions =
    new CreatePartitionsOptions()
        .timeoutMs(30000)
        .validateOnly(true);

admin.createPartitions(
    Collections.singletonMap(
        "orders",
        NewPartitions.increaseTo(12)
    ),
    validateOptions
).all().get(35, TimeUnit.SECONDS);
~~~

If validation succeeds, the request passed the checks performed by the broker at that moment. This is not a guarantee that the subsequent real execution will succeed: cluster state, permissions, quotas, or broker availability can change between the two calls.

`validateOnly` depends on the Kafka client and broker version supporting the corresponding field of the `CreatePartitions` API. On older brokers, the request may be rejected due to unsupported API versions; verify cluster compatibility before relying on this step.

After reviewing the result, send the request again with `validateOnly(false)` or default options to execute the change.

### 5.3. Increasing multiple topics in one request

The Admin API supports requesting partition increases for multiple topics:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.TimeUnit;

Map<String, NewPartitions> changes = new HashMap<>();
changes.put("orders", NewPartitions.increaseTo(12));
changes.put("payments", NewPartitions.increaseTo(9));

admin.createPartitions(changes)
    .all()
    .get(35, TimeUnit.SECONDS);
~~~

Results may succeed or fail independently per topic. If you need accurate per-topic auditing, inspect each future in `CreatePartitionsResult.values()` rather than checking only the aggregate result.

Avoid bundling too many large changes into a single request if you want to control blast radius. You can split them into batches and observe the cluster after each batch.

The preflight partition count read and the `createPartitions` request do not form a transaction that locks the topic across both steps. If another operator concurrently modifies the topic between steps, the request may fail or encounter an unexpected state. Maintain a single change coordination point and always verify metadata immediately before and after the operation.

## 6. Specifying replica assignments for new partitions

By default, Kafka generates replica assignments automatically based on brokers and the topic's replication factor. When you need to control placement, you can pass lists of broker IDs for the new partitions.

For example, a topic currently has 6 partitions, and you want to increase to 8 while specifying replicas for partitions 6 and 7:

~~~java
import java.util.List;

List<List<Integer>> assignments = List.of(
    List.of(1, 2, 3), // Partition 6: replicas on brokers 1, 2, 3
    List.of(2, 3, 1)  // Partition 7: replicas on brokers 2, 3, 1
);

NewPartitions newPartitions =
    NewPartitions.increaseTo(8, assignments);

admin.createPartitions(
    Collections.singletonMap("orders", newPartitions)
).all().get();
~~~

The assignment list has one element per new partition. Each element contains the broker IDs of the replicas; the first replica is typically the preferred leader in the assignment. The number of replicas in each list must match the topic's replication factor, and the broker IDs must be valid.

The example uses `List.of`, which requires Java 9 or later. On Java 8, construct lists using `Arrays.asList` or an equivalent collection.

When specifying assignments:

- Do not repeat a broker ID within the same partition.
- Do not specify non-existent brokers.
- Spread replicas across different racks/failure domains if the cluster uses rack awareness.
- Avoid concentrating new leaders or replicas onto an already overloaded broker.
- Consider disk, network, and current replica counts on each broker.

Creating partitions with replica assignments does not replace the reassignment workflow for existing partitions. To move replicas of existing partitions to other brokers, use a separate partition reassignment workflow.

## 7. Kafka CLI: increasing partitions via command

The Kafka CLI invokes the Admin API under the hood and is suitable for manual administrative tasks.

### 7.1. Checking current state

~~~bash
kafka-topics.sh --bootstrap-server localhost:9092 \
  --describe --topic orders
~~~

Record the partition count, replication factor, leaders, replicas, and ISRs.

### 7.2. Increasing from 6 to 12 partitions

~~~bash
kafka-topics.sh --bootstrap-server localhost:9092 \
  --alter --topic orders --partitions 12
~~~

The value `12` is the target total partition count. This command does not mean adding 12 partitions.

### 7.3. Verifying after the change

~~~bash
kafka-topics.sh --bootstrap-server localhost:9092 \
  --describe --topic orders
~~~

Confirm:

- Partition count equals the target value.
- New partitions have leaders.
- Replica assignments are appropriate.
- ISRs meet requirements.
- No partitions remain offline or under-replicated persistently.

CLI `--alter` does not provide the same `validate-only` experience as `AdminClient` options across all versions. If you need automated preflight validation, use `AdminClient` with `CreatePartitionsOptions.validateOnly(true)`.

## 8. What happens to producers after increasing partitions?

Producers fetch topic metadata from the cluster. Once metadata refreshes, the producer partitioner can select from the expanded set of partitions.

Points to note:

- Producers do not need to recreate `KafkaProducer` just because the partition count increased.
- Clients may take some time to refresh metadata.
- Keyed records may be mapped to different partitions after the change.
- Producers specifying partitions manually must verify that partition IDs remain valid.
- Custom partitioners must handle the new partition count.

If producers cache metadata for a long period or use custom partitioners, check metadata refresh timing and partition selection logic. Do not assume all producer instances see the new metadata at the exact same instant.

### 8.1. Producers sending unkeyed records

The default Kafka client partitioner may use sticky partitioning for unkeyed records to batch efficiently. After the partition count increases, batch distribution may change.

Without keys, the application has no per-aggregate ordering guarantee. If ordering is required, use a stable business key and design an appropriate partitioning strategy.

## 9. What happens to consumer groups?

When a topic gains new partitions, consumer groups must update their assignments so members can read those partitions. Depending on the assignor and protocol, the group may perform a rebalance or incremental reassignment.

After the change:

- New partitions may be assigned to existing or other consumers.
- Additional consumers can be used to increase concurrency.
- The consumer group may briefly pause part of its fetching during rebalance.
- New partitions have no prior committed offsets for the group.
- Consumers apply `auto.offset.reset` when no valid offset exists for a new partition.

If `auto.offset.reset=latest`, a consumer may start near the end of the new partition's log; if the new partition has no records yet, it starts waiting for new records. If `earliest`, the consumer reads from the earliest readable offset.

### 9.1. Consumer count larger than partition count

Within a consumer group, a single partition can be assigned to at most one consumer member at a time. The number of active consumers holding partitions cannot exceed the number of subscribed partitions.

Increasing partitions allows higher concurrency, but you must also ensure downstream systems have sufficient capacity. If a database connection pool only supports four workers and you scale consumers to twelve, the bottleneck may simply shift to the database.

### 9.2. Offsets of new partitions

New partitions have no historical records from the topic. Consumer groups have not committed offsets for those partitions. Clients will apply their reset policy when starting to read them.

Do not arbitrarily copy committed offsets from old partitions to new partitions. Offsets are per-partition positions, not topic-wide checkpoints.

## 10. Integrating partition increases in Spring

Spring Kafka provides `KafkaAdmin` to manage topics and configure `AdminClient`. `NewTopic` beans are helpful for declaring topics to create at startup; for existing topics needing operational partition increases, invoke `AdminClient` explicitly and check the current partition count.

### 10.1. Creating an AdminClient bean

~~~java
import org.apache.kafka.clients.admin.AdminClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.core.KafkaAdmin;

@Configuration
public class KafkaAdminClientConfiguration {

    @Bean(destroyMethod = "close")
    AdminClient adminClient(KafkaAdmin kafkaAdmin) {
        return AdminClient.create(kafkaAdmin.getConfigurationProperties());
    }
}
~~~

The bean shares a single `AdminClient` and closes it on Spring context shutdown. Do not create and close `AdminClient` per administrative request.

### 10.2. Partition increase service

~~~java
import java.util.Collections;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.admin.NewPartitions;
import org.springframework.stereotype.Service;

@Service
public class TopicPartitionService {

    private final AdminClient adminClient;

    public TopicPartitionService(AdminClient adminClient) {
        this.adminClient = adminClient;
    }

    public void increase(String topic, int targetCount) throws Exception {
        int currentCount = adminClient
            .describeTopics(Collections.singleton(topic))
            .values()
            .get(topic)
            .get(15, TimeUnit.SECONDS)
            .partitions()
            .size();

        if (targetCount <= currentCount) {
            throw new IllegalArgumentException(
                "Target must be greater than current partition count"
            );
        }

        adminClient.createPartitions(
            Collections.singletonMap(
                topic,
                NewPartitions.increaseTo(targetCount)
            )
        ).all().get(35, TimeUnit.SECONDS);
    }
}
~~~

In production, an administrative service must add caller authentication, topic allowlists, audit logging, target count limits, a validate-only workflow, and approval gates. Do not expose an HTTP endpoint allowing clients to arbitrarily increase partitions on any topic.

### 10.3. NewTopic bean is not a general-purpose resizer

`NewTopic` beans are typically used by Spring Kafka to create topics if they do not exist. Do not assume that changing partitions in a bean will always resize an existing topic as desired. For existing topics, read metadata and call `AdminClient.createPartitions` to perform an intentional change.

## 11. Common errors when increasing partitions

| Error / symptom | Possible cause | Resolution |
|---|---|---|
| Target count not greater than current | Passed the number of partitions to add instead of the total target | Read current count and pass a larger target |
| Topic does not exist | Wrong name or topic not created yet | Check metadata and environment |
| Topic authorization failed | Principal lacks `ALTER`/`DESCRIBE` permission | Grant properly scoped ACLs |
| Invalid replica assignment | Invalid broker ID, wrong replica count, or duplicate broker | Check assignment and replication factor |
| Timeout during `createPartitions` | Slow controller/broker or overloaded cluster | Check controller, request latency, and broker health |
| New partition has no leader | Broker/replica assignment issue | Check broker availability, leader election, and ISR |
| Consumer lag increases after change | Rebalance, consumers not yet reading new partitions, or downstream bottleneck | Check assignments, reset policy, and throughput |
| Key ordering changes | Key mapping changed when partition count changed | Use sequence/version, migration, or a stable partitioning strategy |
| Added partitions but throughput did not improve | Bottleneck in downstream systems or broker resources | Measure CPU, disk, network, batching, DB, and consumer processing |

Specific exceptions depend on Kafka client/broker versions. Inspect the `KafkaFuture` cause chain and distinguish request errors from application wait timeouts on the `Future`.

## 12. Safe change workflow

A practical workflow:

1. Identify the goal and reason for increasing partitions using metrics.
2. Record the current partition count, replication factor, assignments, and ISRs.
3. Check key ordering, custom partitioners, and consumer assumptions.
4. Estimate new replica counts and additional broker load.
5. Check ACLs, quotas, controller health, and broker capacity.
6. Run `AdminClient` `validateOnly` or review commands in a change plan.
7. Execute the change in controlled per-topic/batch steps.
8. Re-read metadata and verify leaders/replicas/ISRs.
9. Monitor consumer rebalances, lag, producer distribution, and downstream latency.
10. Document results and update operational runbooks.

If issues are discovered after increasing, you cannot decrease the partition count to roll back directly. You can pause producers/consumers, adjust consumers/partitioners, or migrate to a new topic according to a plan. Therefore, evaluate key ordering and capacity before executing.

## 13. Hands-on exercises

### Exercise 1: Checking metadata with AdminClient

1. Create topic `orders-lab` with three partitions and a replication factor suited to your lab cluster.
2. Write an `AdminClient` program to read `TopicDescription`.
3. Print partition ID, leader, replicas, and ISR.
4. Check the broker count using `describeCluster`.
5. Record the current partition count.

### Exercise 2: Validate-only and increasing partitions

1. Use `AdminClient` to request increasing `orders-lab` from 3 to 6 partitions.
2. Call it with `validateOnly(true)`.
3. Verify the partition count is still 3.
4. Call it again with validate-only disabled.
5. Read metadata and verify there are six partitions.

### Exercise 3: Observing key mapping and ordering

1. Send multiple records with the same key `order-42` while the topic has three partitions.
2. Record the partition and offset of each record.
3. Increase the partition count to six.
4. Send more records with the same key.
5. Compare partitions before/after and explain the impact on ordering.

### Exercise 4: Observing consumer rebalance

1. Run a consumer group with two members reading a three-partition topic.
2. Observe assignments using the Kafka CLI.
3. Increase the topic to six partitions.
4. Observe the rebalance and new assignments.
5. Check committed offsets and lag on the new partitions.

### Exercise 5: Replica assignment

1. Use a lab cluster with at least three brokers.
2. Increase the topic using `NewPartitions.increaseTo(target, assignments)`.
3. Specify broker IDs for each new partition.
4. Verify leaders, replicas, and ISRs after creation.
5. Compare against Kafka's auto-generated assignment.

## 14. Self-check questions

1. Why can increasing partitions increase consumer concurrency?
2. Does `NewPartitions.increaseTo()` accept the number of new partitions or the target total partition count?
3. Why cannot partition counts be reduced via the Admin API?
4. Does increasing partitions move old records to the new partitions?
5. Why can the same key map to a different partition after increasing partitions?
6. What is the impact of changing partition count on ordering?
7. What does `validateOnly(true)` check and what does it not guarantee?
8. When specifying replica assignments, what conditions must the broker IDs in each list satisfy?
9. How do consumer groups handle new partitions and their initial offsets?
10. Why should you check downstream capacity before increasing concurrency?
11. How does a `NewTopic` bean differ from calling `createPartitions` on an existing topic?
12. If you need to roll back to the old partition count, can it be done directly?

Increasing partitions is a structural topic change that affects producers, consumer groups, key mapping, and cluster resources. Using `AdminClient` to read metadata, validate requests, and verify after the change helps administrators control risk before scaling parallel processing capacity.
