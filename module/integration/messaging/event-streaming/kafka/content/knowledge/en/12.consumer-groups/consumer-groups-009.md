# Range, RoundRobin, Sticky, and CooperativeSticky Assignors

In the **KAFKA** module, learners build event streaming systems with Apache Kafka, understanding topics, partitions, offsets, producers, consumer groups, replication, and KRaft; implement Java/Spring Kafka event flows handling retries, ordering, and transactions; integrate Kafka Connect/Streams; and monitor, tune, and recover clusters. This lesson compares four common partition assignors: **RangeAssignor**, **RoundRobinAssignor**, **StickyAssignor**, and **CooperativeStickyAssignor**.

The partition assignor determines how topic partitions are distributed among consumers in the same group. Choosing an assignor affects load balance, how many partitions must move when group membership changes, and how long consumers pause during a rebalance. The four assignors serve different goals: Range assigns contiguous partition ranges per topic; RoundRobin alternates across the partition list; Sticky prioritizes preserving prior assignments; and CooperativeSticky combines that stability with incremental rebalancing.

## 1. Learning Objectives

After this lesson, you can:

- Explain the role of a partition assignor in a consumer group.
- Describe how RangeAssignor splits partitions into contiguous ranges per topic.
- Describe how RoundRobinAssignor distributes partitions in round-robin order across consumers subscribed to each topic.
- Explain how StickyAssignor balances assignments while minimizing partition movements when group membership changes.
- Distinguish StickyAssignor from CooperativeStickyAssignor in rebalance protocol behavior.
- Predict the impact when consumers join, leave, or change subscriptions.
- Configure assignors in Java Kafka Consumer and Spring Kafka.
- Plan a safe migration from eager to cooperative rebalancing.
- Recognize assignor limitations when partition counts, subscriptions, or business loads are uneven.

## 2. What Does a Partition Assignor Do?

A topic is divided into partitions. Within a consumer group, Kafka distributes those partitions among member consumers. The partition assignor is the algorithm that decides which consumer receives which partitions.

For example, topic **orders** has six partitions and a consumer group has three members:

~~~text
Topic orders:
  orders-0
  orders-1
  orders-2
  orders-3
  orders-4
  orders-5

Consumer group:
  Consumer A
  Consumer B
  Consumer C
~~~

One possible assignment is:

~~~text
Consumer A -> orders-0, orders-3
Consumer B -> orders-1, orders-4
Consumer C -> orders-2, orders-5
~~~

An assignor operates within the scope of a single consumer group. Two different groups maintain independent assignments and offsets even when reading the same topic.

### 2.1. Factors Affecting Assignment

The assignor must consider:

- The list of topics each consumer subscribes to.
- The list of partitions for those topics.
- The number of consumers currently in the group.
- Group metadata and previous assignments, if the algorithm uses stickiness.
- The rebalance protocol supported by the members.

Not all consumers necessarily subscribe to the exact same set of topics. When subscriptions differ, the assignor can only assign a topic's partitions to consumers subscribed to that topic.

### 2.2. Balanced Partition Counts Do Not Mean Balanced Processing Load

An assignor may give each consumer two partitions, yet record volume and processing cost per partition can vary dramatically.

Example:

| Partition | Hypothetical throughput |
|---|---:|
| orders-0 | 1,000 records/s |
| orders-1 | 100 records/s |
| orders-2 | 900 records/s |
| orders-3 | 80 records/s |

If Consumer A receives orders-0 and orders-1 while Consumer B receives orders-2 and orders-3, each consumer has two partitions, yet their throughputs are 1,100 and 980 records/s respectively. In other cases, the skew can be far greater.

Assignors primarily balance by partition count and subscriptions; they do not automatically measure CPU or business processing duration to equalize load precisely. Monitor consumer lag, throughput, and processing time per partition.

## 3. Eager vs. Cooperative Rebalancing

Before comparing the four assignors, you must understand the two rebalance styles.

### 3.1. Eager Rebalance

With an eager rebalance, consumers in the group revoke all currently owned partitions before the new assignment is applied. Then the assignor computes the new assignment and partitions are redistributed.

~~~text
Before rebalance:
  A -> P0, P1
  B -> P2, P3

Group membership changes.

Eager rebalance:
  A -> revokes P0, P1
  B -> revokes P2, P3
  All members participate in rebalance

After rebalance:
  A -> P0, P2
  B -> P1, P3
~~~

Even partitions that remain assigned to the same consumer can be revoked and reassigned. During this interval, consumers pause record processing.

RangeAssignor, RoundRobinAssignor, and StickyAssignor use eager rebalancing in typical classic consumer group protocol configurations.

### 3.2. Cooperative (Incremental) Rebalance

Cooperative rebalancing revokes only the partitions that need to move to another consumer. Consumers can keep processing retained partitions while redistribution takes place.

~~~text
Before rebalance:
  A -> P0, P1
  B -> P2, P3

Consumer C joins.

Cooperative rebalance:
  A keeps P0, P1
  B keeps P2
  B revokes P3
  C receives P3 after the partition is released

After rebalance:
  A -> P0, P1
  B -> P2
  C -> P3
~~~

For some membership changes, the cooperative process may take multiple rebalance rounds: the first round identifies partitions that must move and asks current owners to revoke them; a subsequent round assigns the freed partitions to the new owners.

Cooperative rebalancing narrows the disruption window, though it does not completely eliminate rebalances, duplicates, or safe offset commit requirements. Applications must still handle revoke/assign callbacks and idempotency.

## 4. RangeAssignor

**RangeAssignor** splits partitions into contiguous ranges per consumer. The algorithm runs separately for each topic based on the sorted list of partitions and consumers subscribed to that topic.

Suppose topic **orders** has 7 partitions and a group has 3 consumers all subscribed to the topic:

~~~text
Partitions:
  orders-0, orders-1, orders-2, orders-3,
  orders-4, orders-5, orders-6

Consumers:
  A, B, C
~~~

Range distribution:

- Each consumer receives at least 2 partitions.
- With 1 remainder partition, the first consumer receives one extra partition.
- Partitions are assigned in contiguous ranges.

Result:

~~~text
Consumer A -> orders-0, orders-1, orders-2
Consumer B -> orders-3, orders-4
Consumer C -> orders-5, orders-6
~~~

### 4.1. Calculating Partition Counts

For a topic with:

- P partitions.
- C consumers subscribed to that topic.
- q = floor(P / C).
- r = P mod C.

Each consumer receives q partitions; the first r consumers receive one extra partition. Partitions are split into contiguous ranges in consumer order.

Example P=10, C=3:

- q=3.
- r=1.
- Consumer A receives 4 partitions.
- Consumers B and C each receive 3 partitions.

### 4.2. Range Across Multiple Topics Can Cause Overall Skew

An important detail is that RangeAssignor runs independently per topic. Every topic restarts distribution from the first consumer.

Suppose there are two topics with 3 partitions each and two consumers subscribed to both topics:

~~~text
Topic orders:
  A -> orders-0, orders-1
  B -> orders-2

Topic payments:
  A -> payments-0, payments-1
  B -> payments-2

Total:
  A -> 4 partitions
  B -> 2 partitions
~~~

Each topic is split fairly evenly, yet Consumer A receives twice as many partitions overall as Consumer B. This is a well-known drawback when multiple topics have small partition counts and identical subscriptions.

### 4.3. When to Use RangeAssignor?

RangeAssignor fits when:

- You want consumers to receive contiguous partition ranges.
- The application processes by partition order and wants predictable, easy-to-inspect assignments.
- The group typically reads a single topic or topics with relatively even partition counts and subscriptions.
- Assignment churn during rebalances is not a primary concern.

Be cautious when a group reads many topics with small partition counts, because per-topic allocation can skew the overall distribution.

## 5. RoundRobinAssignor

**RoundRobinAssignor** sorts all topic-partitions and distributes them in round-robin order across the list of consumers. A consumer only receives partitions for topics it subscribes to.

When all consumers subscribe to the same set of topics, RoundRobin generally yields a more even partition count across multiple topics than Range.

Example with two topics of three partitions each and two consumers subscribed to both topics:

~~~text
Sorted partition list:
  orders-0
  orders-1
  orders-2
  payments-0
  payments-1
  payments-2

Round-robin distribution:
  A -> orders-0, orders-2, payments-1
  B -> orders-1, payments-0, payments-2
~~~

Each consumer receives three partitions.

### 5.1. Heterogeneous Subscriptions

If consumers have different subscriptions, RoundRobin assigns each partition only to members subscribed to that topic.

Example:

- Consumer A subscribes to orders and payments.
- Consumer B subscribes only to orders.
- Consumer C subscribes to payments.

Partitions of orders are distributed only between A and B; partitions of payments are distributed only between A and C. The resulting total partition counts may be uneven because the eligible consumer sets differ.

### 5.2. Advantages and Limitations

Advantages:

- Easy to understand and predict when consumers share the same subscription.
- Overall distribution across multiple topics is usually more balanced than Range.
- Avoids concentrating all extra partitions from every topic onto the first consumer.

Limitations:

- Does not prioritize preserving prior assignments when membership changes.
- Eager rebalancing revokes all partitions before reassigning.
- When a consumer joins or leaves, more partitions may change owners than strictly necessary.
- With heterogeneous subscriptions, per-consumer partition counts can still skew.

### 5.3. When to Use RoundRobinAssignor?

RoundRobin fits when:

- Consumers generally subscribe to the same set of topics.
- You want even partition distribution across multiple topics.
- You want an alternating, easy-to-follow assignment.
- Assignment stability and minimizing partition movement are not top priorities.

If group membership changes frequently or rebalances cause noticeable disruption, Sticky or CooperativeSticky may be a better fit.

## 6. StickyAssignor

**StickyAssignor** has two goals:

1. Balance partitions across consumers within subscription constraints.
2. Preserve prior assignments as much as possible to minimize partitions moved when the group changes.

The second property is called **stickiness**.

Suppose a topic initially has 6 partitions and the group has two consumers:

~~~text
Initial:
  A -> P0, P1, P2
  B -> P3, P4, P5
~~~

Consumer C joins. The group needs to redistribute across three consumers, ideally giving each two partitions.

An illustrative assignment could be:

~~~text
After C joins:
  A -> P0, P1
  B -> P3, P4
  C -> P2, P5
~~~

Only two partitions, P2 and P5, move to C; the rest keep their previous owners. Exact assignments depend on subscriptions, metadata, and group state, yet StickyAssignor's goal is minimizing movement while maintaining a valid balance.

### 6.1. Why Does Reducing Partition Movement Matter?

Whenever a partition changes owner, the application may have to:

- Stop processing the old partition.
- Commit offsets and finish in-flight work.
- Close or migrate local state.
- Rebuild caches or state stores on the new consumer.
- Restart partition-bound tasks.
- Accept potential re-reading of uncommitted records.

For consumers with large local state or warm-up costs, moving partitions can be expensive in time and resources. StickyAssignor reduces partition movement to limit these costs.

### 6.2. StickyAssignor Still Uses Eager Rebalance

A common misconception: StickyAssignor preserves assignments, yet it still uses eager rebalancing in the classic consumer group protocol.

That means:

- The algorithm tries to keep partitions on their previous consumers.
- However, when a rebalance begins, members still revoke all partitions under the eager flow.
- Then the new assignment is applied.

Therefore, stickiness reduces ownership transfers but does not eliminate the stop-the-world pause and group-wide redistribution phase.

### 6.3. When to Use StickyAssignor?

StickyAssignor fits when:

- You want balanced partitions with reduced movement.
- Consumers maintain local state or expensive-to-warm caches.
- Membership changes occur and you want to limit ownership churn.
- Eager rebalancing is acceptable.

If you want both assignment stickiness and partial partition revocation during rebalances, look at CooperativeStickyAssignor.

## 7. CooperativeStickyAssignor

**CooperativeStickyAssignor** combines two traits:

- The balance and assignment stickiness of StickyAssignor.
- Cooperative/incremental rebalancing, revoking only the partitions that must move.

This lets consumers keep processing non-moving partitions while the group adjusts assignments.

Initial example:

~~~text
A -> P0, P1, P2
B -> P3, P4, P5
~~~

Consumer C joins. The target assignment gives each consumer two partitions:

~~~text
Target:
  A -> P0, P1
  B -> P3, P4
  C -> P2, P5
~~~

During cooperative rebalancing:

1. The assignor determines that P2 and P5 need to move to C.
2. A and B retain the partitions that do not need to move.
3. A revokes P2 and B revokes P5.
4. Once those partitions are released, a follow-up rebalance round assigns P2 and P5 to C.
5. Partitions P0, P1, P3, and P4 continue being processed by their existing owners.

This example illustrates the goal of cooperative assignment; actual round counts and assignments depend on group state, subscriptions, and client version.

### 7.1. Advantages

- Avoids forcing every member to revoke all partitions when only a few partitions need to move.
- Shortens interruption windows when group membership changes.
- Combines load balance with minimized partition movement.
- Suits systems with many partitions or stateful consumers.

### 7.2. Limitations and Requirements

CooperativeStickyAssignor does not mean rebalances are completely disruption-free:

- Partitions that must move still have to be revoked by their previous owners before being assigned to new owners.
- The transition may take multiple rebalance rounds.
- Applications must still implement onPartitionsRevoked, onPartitionsAssigned, and partition lost handling.
- In-flight work on revoked partitions must be stopped or safely completed.
- All members in the group must support a compatible assignor and protocol.

Cooperative rebalancing does not by itself guarantee exactly-once processing or prevent duplicates. If a record produced side effects before its offset was committed, the new consumer can still re-read it. Idempotency remains necessary.

### 7.3. When to Use CooperativeStickyAssignor?

Appropriate when:

- A group has many consumers or many partitions.
- Consumers frequently scale up/down or undergo rolling restarts.
- Partition movement is expensive due to local state or warm-up.
- You want to minimize group-wide pauses during rebalances.
- You can deploy consistent client versions and follow an assignor migration strategy.

This is often a strong candidate for production workloads that need to minimize rebalance disruption, provided you test it against your actual subscriptions and application lifecycle.

## 8. Comparing the Four Assignors

| Criterion | Range | RoundRobin | Sticky | CooperativeSticky |
|---|---|---|---|---|
| Distribution method | Contiguous ranges per topic | Round-robin across topic-partition list | Balanced while keeping prior assignments | Balanced, keeps prior assignments, transfers incrementally |
| Balance across multiple topics with same subscription | Can skew overall | Usually better | Aims for overall balance | Aims for overall balance |
| Minimizes partition movement | Not primary goal | Not primary goal | Yes | Yes |
| Rebalance protocol | Eager | Eager | Eager | Cooperative |
| Revokes all partitions on rebalance | Yes | Yes | Yes | No; revokes only partitions that must move |
| May require multiple rebalance rounds | Per eager flow | Per eager flow | Per eager flow | Possibly |
| Preserving local state | Not specifically optimized for this | Not specifically optimized for this | Better thanks to stickiness | Better with less interruption |
| Best suited for | Contiguous partition ranges, simple subscriptions | Multiple topics, uniform subscriptions | Reducing movement | Reducing movement and rebalance disruption |

There is no single best assignor for every system. Choose based on subscriptions, topic/partition counts, membership churn, local state, and revoke/assign handling duration.

## 9. Configuring an Assignor in Java Kafka Consumer

The classic consumer group protocol uses **partition.assignment.strategy** to configure the assignor. The value can be one or more class names.

### 9.1. Configuring RangeAssignor

~~~java
Properties props = new Properties();

props.put(
    ConsumerConfig.PARTITION_ASSIGNMENT_STRATEGY_CONFIG,
    List.of(
        "org.apache.kafka.clients.consumer.RangeAssignor"
    )
);
~~~

### 9.2. Configuring RoundRobinAssignor

~~~java
props.put(
    ConsumerConfig.PARTITION_ASSIGNMENT_STRATEGY_CONFIG,
    List.of(
        "org.apache.kafka.clients.consumer.RoundRobinAssignor"
    )
);
~~~

### 9.3. Configuring StickyAssignor

~~~java
props.put(
    ConsumerConfig.PARTITION_ASSIGNMENT_STRATEGY_CONFIG,
    List.of(
        "org.apache.kafka.clients.consumer.StickyAssignor"
    )
);
~~~

### 9.4. Configuring CooperativeStickyAssignor

~~~java
props.put(
    ConsumerConfig.PARTITION_ASSIGNMENT_STRATEGY_CONFIG,
    List.of(
        "org.apache.kafka.clients.consumer.CooperativeStickyAssignor"
    )
);
~~~

Ensure consumers in the same group have compatible configurations and the assignor class exists in the running Kafka client. If members share no common assignor, the group may fail to complete joining.

### 9.5. Configuring Multiple Assignors

The classic consumer group protocol allows configuring a list of assignors. The group picks a mutually compatible strategy according to protocol rules; order in the list matters during selection.

Example:

~~~java
props.put(
    ConsumerConfig.PARTITION_ASSIGNMENT_STRATEGY_CONFIG,
    List.of(
        "org.apache.kafka.clients.consumer.RangeAssignor",
        "org.apache.kafka.clients.consumer.CooperativeStickyAssignor"
    )
);
~~~

The list above is useful during a migration because clients can advertise both the old and new assignors. When RangeAssignor is listed first and all members support it, the group continues using Range until the common preference changes.

Do not interpret this list as Kafka running both algorithms simultaneously in a single assignment.

## 10. Safely Migrating from Eager to CooperativeSticky

Changing the assignor on a single member at once can leave the group without a common strategy across remaining members. Roll out in phases.

### Phase 1: Upgrade Clients

Ensure all consumer instances run a Kafka client version that supports CooperativeStickyAssignor. If older clients lack this class, upgrade the library before configuring the assignor.

### Phase 2: Have All Members Support Both Assignors

Deploy a compatible configuration:

~~~properties
partition.assignment.strategy=org.apache.kafka.clients.consumer.RangeAssignor,org.apache.kafka.clients.consumer.CooperativeStickyAssignor
~~~

While all members support CooperativeSticky yet Range still comes first in the shared list, the group can continue using Range. This phase rolls out support without creating members lacking a common protocol.

### Phase 3: Switch to CooperativeSticky

Once every member supports CooperativeSticky, update the configuration to leave only:

~~~properties
partition.assignment.strategy=org.apache.kafka.clients.consumer.CooperativeStickyAssignor
~~~

As members roll onto the new config one by one, the common strategy transitions to CooperativeSticky because remaining members still support it via the two-assignor list.

### Phase 4: Verify

- Verify the group is using the expected assignor.
- Monitor rebalance counts and rebalance duration.
- Observe partition revoke/assign callbacks.
- Check consumer lag and duplicate processing.
- Verify the application does not continue processing partitions after revocation.
- Confirm every member is running the final configuration.

During rollout, ensure no older instance lacking CooperativeSticky support rejoins the group. Test in staging first and keep a rollback plan ready.

## 11. Notes on Classic vs. New Consumer Group Protocol

The assignor configurations above describe the **classic consumer group protocol**, where clients join the group and use **partition.assignment.strategy** to negotiate an assignor.

Newer Kafka versions add a new consumer group protocol selected via **group.protocol=consumer**. In this protocol, some coordination and assignment responsibilities shift to the broker; remote assignor selection and broker-supported assignors can differ from the classic protocol.

Therefore:

- If using the classic protocol, check partition.assignment.strategy on each consumer.
- If using the new consumer protocol, check group.protocol, group.remote.assignor, and broker-supported assignors for your version.
- Do not assume client-side Range/Sticky class settings produce the same effect once a group moves to the new protocol.
- Check the documentation for your exact Kafka broker and client versions before switching protocols.

The new protocol uses cooperative rebalancing by design. Partition distribution algorithm selection still needs to be configured and verified for your deployment version.

## 12. Observing Assignments and Rebalances

### 12.1. Using the Kafka CLI

List consumer groups:

~~~bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --list
~~~

Inspect group members and assignments (CLI options may vary by version):

~~~bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group orders-service \
  --members \
  --verbose
~~~

On Windows PowerShell, use the corresponding scripts under **bin\windows**.

The output helps inspect members, client IDs, hosts, and partition assignments. To identify which assignor is active, inspect the group description via AdminClient or consumer logs/metrics and cross-check actual configurations.

### 12.2. Using AdminClient

Java AdminClient can describe a consumer group and retrieve the partition assignor along with member assignments:

~~~java
import org.apache.kafka.clients.admin.Admin;
import org.apache.kafka.clients.admin.ConsumerGroupDescription;

ConsumerGroupDescription description =
    admin.describeConsumerGroups(
        List.of("orders-service")
    ).all().get().get("orders-service");

System.out.println(
    "assignor=" + description.partitionAssignor()
);

description.members().forEach(member -> {
    System.out.println(
        "member=" + member.consumerId()
        + ", clientId=" + member.clientId()
        + ", host=" + member.host()
        + ", assignment=" + member.assignment().topicPartitions()
    );
});
~~~

The returned assignor name depends on the protocol and client/broker versions. With the new protocol, a remote assignor may be used or assignment details may be managed differently.

### 12.3. Monitoring Metrics and Logs

Signals to monitor:

- Rebalance count over a time window.
- Rebalance duration.
- Number of partitions revoked and assigned.
- Consumer lag per partition.
- Record and batch processing durations.
- Member count in the group.
- Partition count per consumer.
- Commit, heartbeat, or group coordination errors.
- Local state recovery time after receiving partitions.

Sticky or CooperativeSticky can reduce partition movement, yet if rebalances keep occurring continuously, investigate membership changes, poll intervals, crashes, networking, and rollouts.

## 13. Choosing an Assignor by Scenario

| Scenario | Assignor to try first | Reason |
|---|---|---|
| Single topic, want consumers to receive contiguous partition ranges | RangeAssignor | Range distribution is straightforward to inspect. |
| Multiple topics, all consumers share the same subscription | RoundRobinAssignor | Alternates across the combined partition list. |
| Consumers hold local state and need minimal ownership transfers | StickyAssignor | Preserves prior assignments as much as possible in eager rebalance. |
| Group scales up/down often and needs minimal pause time | CooperativeStickyAssignor | Shrinks the scope of revoked partitions and transfers incrementally. |
| Consumers have differing subscriptions | Benchmark Range, RoundRobin, and Sticky | Outcome depends on eligible members per topic. |
| Partitions have heavily skewed throughput | Combine assignor choice with load analysis | Assignors do not balance by CPU or record rate. |

Never choose an assignor based solely on partition count. Consider rebalance frequency, local state, subscriptions, throughput, and business ordering requirements.

## 14. Common Issues

| Symptom | Possible cause | Remediation |
|---|---|---|
| Group fails to join after changing assignor | Members share no common assignor or older client lacks the new class. | Align Kafka clients and roll out migration in phases. |
| CooperativeSticky is not selected | Shared assignor list still prioritizes an eager assignor listed earlier. | Inspect partition.assignment.strategy across all members. |
| Rebalance still revokes all partitions | Group still uses an eager assignor or a member lacks cooperative support. | Verify active assignor/protocol and complete rollout. |
| Range distribution is skewed across multiple topics | Range partitions each topic independently. | Try RoundRobin or Sticky for matching subscriptions. |
| RoundRobin still shows uneven partition counts | Consumers have different subscriptions. | Check which topics each member subscribes to and eligible partitions. |
| Sticky preserves partitions yet consumers still pause on rebalance | StickyAssignor still uses eager protocol. | Use CooperativeSticky for incremental rebalancing. |
| Many partitions move after rolling restarts | Member IDs change or group membership is unstable. | Consider static membership, group.instance.id, and CooperativeSticky. |
| Consumer processes duplicates after revocation | Side effects finished before offset commit. | Enforce idempotency and commit safely inside revoke callbacks. |

## 15. Hands-On Exercises

### Exercise 1: Comparing Range and RoundRobin

Create two topics:

- orders: 6 partitions.
- payments: 6 partitions.

Run two consumers in the same group, both subscribed to both topics.

1. Configure RangeAssignor.
2. Record each consumer's assignment.
3. Switch to RoundRobinAssignor.
4. Record the assignments.
5. Compare the total partitions assigned to each consumer.
6. Explain why Range can split evenly per topic while skewing overall.

### Exercise 2: Observing Sticky When a Consumer Joins

1. Create a topic with 6 partitions.
2. Run two consumers in the same group with StickyAssignor.
3. Record the initial assignment.
4. Start a third consumer.
5. Record which partitions changed owners.
6. Compare the number of moved partitions against a test with Range or RoundRobin.

Exact results may vary by member ID and metadata; focus on measuring how many partitions are retained versus moved.

### Exercise 3: Observing CooperativeSticky

1. Ensure all consumers use a client supporting CooperativeStickyAssignor.
2. Deploy the compatible configuration across the group.
3. Switch the group to use only CooperativeStickyAssignor.
4. Enable logging for ConsumerRebalanceListener.
5. Start an additional consumer or stop one consumer.
6. Record which partitions are revoked and which are retained.
7. Observe whether the transition takes multiple rebalance rounds.
8. Compare disruption duration against an eager assignor.

### Exercise 4: Heterogeneous Subscriptions

1. Consumer A subscribes to orders and payments.
2. Consumer B subscribes only to orders.
3. Consumer C subscribes only to payments.
4. Test Range and RoundRobin.
5. Record the assignments and partition counts per member.
6. Explain why you cannot simply divide total partitions by total consumers to predict assignments.

## 16. Self-Check Questions

1. What does a partition assignor decide in a consumer group?
2. Over what scope does RangeAssignor partition?
3. Why can Range produce skewed overall assignments when a group reads multiple topics?
4. How does RoundRobinAssignor distribute partitions?
5. How do heterogeneous subscriptions affect RoundRobin?
6. Which two goals does StickyAssignor optimize?
7. Does StickyAssignor use cooperative rebalancing?
8. How does CooperativeStickyAssignor differ from StickyAssignor?
9. Why can cooperative rebalancing require multiple rounds?
10. Why can partition movement be costly for consumers with local state?
11. How do you migrate from eager to CooperativeSticky without leaving the group without a common assignor?
12. Which protocol does partition.assignment.strategy apply to?
13. When using the new consumer group protocol, which configurations must you check?
14. Why does an equal partition count not guarantee equal throughput?
15. When partitions are revoked from a consumer, how must the application protect offsets and side effects?

## Conclusion

RangeAssignor divides partitions into contiguous ranges per topic. RoundRobinAssignor distributes across the topic-partition list in round-robin order and usually balances better when consumers share identical subscriptions. StickyAssignor balances while preserving prior assignments to reduce partition movement, though it still uses eager rebalancing. CooperativeStickyAssignor keeps non-moving partitions and revokes only what is necessary, shrinking the disruption window.

Choosing an assignor depends on topic/partition counts, subscriptions, membership churn, local state, and recovery time requirements. For production workloads with frequent scaling or rolling restarts, CooperativeSticky is worth evaluating after aligning client versions and testing migration. Regardless of assignor, applications must still handle rebalance callbacks, safe offset commits, idempotency, and business ordering.

## Key Terms to Remember

| Term | Meaning |
|---|---|
| Partition assignor | Algorithm distributing partitions across consumers in a group. |
| RangeAssignor | Splits partitions into contiguous ranges per topic. |
| RoundRobinAssignor | Distributes topic-partitions in round-robin order across eligible consumers. |
| StickyAssignor | Balances assignments while minimizing partition movement, using eager rebalance. |
| CooperativeStickyAssignor | Sticky assignment combined with cooperative/incremental rebalancing. |
| Eager rebalance | Rebalance that revokes all existing partitions before applying the new assignment. |
| Cooperative rebalance | Rebalance that revokes only partitions that must change owners. |
| Partition movement | Transferring a partition from one consumer to another. |
| Subscription | Set of topics a consumer subscribes to read. |
| ConsumerRebalanceListener | Callback handling partition revocation, assignment, and related lifecycle events. |
| partition.assignment.strategy | Assignor configuration for the classic consumer group protocol. |
| group.remote.assignor | Configuration selecting a remote assignor in the new consumer group protocol, depending on Kafka version. |
