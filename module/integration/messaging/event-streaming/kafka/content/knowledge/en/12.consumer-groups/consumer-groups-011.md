# Scaling Consumer Group Membership by Load and Avoiding Over-Scaling

## Objectives

A consumer group allows multiple consumers to share partitions and process an event stream in parallel. When record volume rises, adding consumers can help reduce lag; when load drops, removing consumers saves CPU, memory, and connections. However, adding members does not make Kafka process infinitely faster. Partition count, individual consumer processing speed, brokers, network, and downstream systems all impose limits on scalability.

After this lesson, you can:

- Explain how Kafka distributes partitions to members when consumer counts change.
- Estimate useful consumer counts based on partition count and processing capacity.
- Distinguish scaling out consumers from increasing partitions or creating a new consumer group.
- Use consumer lag, ingress/egress rates, and system resources to drive scaling decisions.
- Design scale-out and scale-in thresholds with stabilization windows and cooldowns to avoid oscillation.
- Identify when the bottleneck lies in partitions, brokers, consumers, or downstream systems.
- Scale Spring Kafka and Kubernetes deployments up and down in a controlled way.

## 1. How a Consumer Group Scales by Sharing Partitions

Kafka distributes subscribed topic partitions across members within the same consumer group. At any given time, each partition is assigned to at most one member in the group. A member can receive multiple partitions; if there are more members than assignable partitions, some members will have no partitions to process.

For example, topic `orders` has six partitions:

| Member count | Illustrative distribution | Outcome |
|---:|---|---|
| 1 | Member A receives P0–P5 | One consumer handles all partitions |
| 2 | A receives P0–P2, B receives P3–P5 | Two members share the load |
| 3 | Each member receives two partitions | Additional parallelism |
| 6 | Each member receives one partition | Reaches maximum of six members with partitions |
| 8 | Six members have partitions, two members idle | Adding two more members does not increase read parallelism for this topic |

```mermaid
flowchart TB
    T[Topic orders: 6 partitions]
    subgraph G1[1 consumer]
        A1[Member A: P0 P1 P2 P3 P4 P5]
    end
    subgraph G3[3 consumers]
        B1[Member A: P0 P1]
        B2[Member B: P2 P3]
        B3[Member C: P4 P5]
    end
    subgraph G8[8 consumers]
        C1[Members A-F: one partition each]
        C2[Members G-H: idle]
    end
    T --> G1
    T --> G3
    T --> G8
```

For a topic with `P` partitions and a group with `N` members, the number of members that can receive at least one partition cannot exceed `min(N, P)`. This is the partition-level parallelism bound for that topic, not a recommendation to always set `N=P`. One consumer can process multiple partitions; the right member count also depends on CPU, memory, I/O, processing duration, and operational requirements.

If a group subscribes to multiple topics, consider the total number of subscribed partitions and actual assignments across all topics. A consumer with no partitions from topic A may still receive partitions from topic B.

## 2. Scale-Out, Scale-In, and Rebalances

When a member with the same `group.id` is added, the Kafka group coordinator admits the new member and triggers a rebalance to redistribute partitions. When a member leaves the group, the coordinator must also reassign that member's partitions to remaining members.

```mermaid
sequenceDiagram
    participant A as Consumer A
    participant B as New Consumer B
    participant C as Group coordinator
    participant K as Kafka brokers
    A->>C: In group orders-service
    B->>C: Join group with same group.id
    C->>A: Start rebalance
    C->>B: Join rebalance
    A->>C: Sync new assignment
    B->>C: Sync new assignment
    C-->>A: New assignment
    C-->>B: New assignment
    A->>K: Resume polling assigned partitions
    B->>K: Begin polling newly assigned partitions
```

During a rebalance, processing on some partitions may pause temporarily. Consequently, scaling out does not create instantaneous extra capacity the moment a replica starts. The application needs time for the member to join, finish assignment, and begin consuming.

### 2.1. Scale-Out

Scale-out means increasing the number of consumer members in the same group. All instances must share the same `group.id` to split partitions. After rebalancing, partitions are redistributed according to the negotiated assignor.

For example, a topic has 12 partitions and a group has three members. Scaling to six members reduces partitions per member from roughly four to roughly two, increasing parallelism if each member was previously near its processing limit.

### 2.2. Scale-In

Scale-in means reducing the number of members. Stopped members should leave the group cleanly so Kafka hands partitions over to remaining members. If a process is killed abruptly, the group detects the lost member via heartbeats/session timeout and triggers a rebalance afterward.

Before stopping a member, the application should:

1. Stop accepting new work or stop dispatching new records per the application lifecycle.
2. Complete or safely wind down in-flight records within the allowed shutdown window.
3. Commit successfully processed offsets according to the consumer's commit policy.
4. Close the consumer to leave the group cleanly.
5. Let remaining members take over the reassigned partitions.

If in-flight work cannot finish before shutdown, do not commit offsets for incomplete records. Those records may be re-read; consumers must be idempotent to prevent duplicate side effects.

### 2.3. Rebalances Have a Cost

Changing the member count typically triggers a group rebalance. If scaling up and down continuously, the system spends significant time shifting partitions instead of processing records. For rapidly fluctuating workloads, an autoscaler needs stabilization thresholds, observation windows, and cooldowns to avoid thrashing.

Cooperative assignment can reduce how many partitions must be revoked during a rebalance compared to eager assignment, yet it does not eliminate all rebalance overhead. Consider `CooperativeStickyAssignor` if your Kafka client version and all members in the group support compatible configurations.

## 3. Scaling Limits Imposed by Partitions

Partitions are the fundamental unit of parallelism for a consumer group. If a topic only has four partitions, scaling a group to ten consumers does not create ten independent reading streams for that topic. At most four members receive partitions; the rest sit idle.

| Scenario | Should you add consumers? | Action |
|---|---|---|
| 12 partitions, 2 consumers both at high CPU with rising lag | Possibly | Scale out incrementally, monitor throughput after rebalance |
| 6 partitions, 6 consumers yet lag keeps rising | Adding consumers usually does not help | Inspect per-partition processing, brokers, key skew, and downstream |
| 6 partitions, 10 consumers, 4 idle members | No | Reduce members or expand partitions if workload and ordering allow |
| 1 partition has high lag, others near 0 | Adding members probably will not help | Check for hot keys/partitions; review key distribution and partition design |
| Broker fetch/network already saturated | Adding consumers can make it worse | Optimize brokers/network, batching, compression, or expand cluster |

### 3.1. When Do You Need to Increase Partitions?

If the current partition count is lower than required parallelism, you can consider expanding partitions. This is a topic-level change, distinct from adding consumers. Increasing partitions has consequences:

- Kafka does not automatically move existing records to new partitions; existing data stays in the original partitions.
- With the default key-based partitioner, changing partition count can map keys to different partitions. Events with the same key written before and after the change can end up in different partitions, affecting per-aggregate ordering.
- Adding partitions increases metadata, log files, replica traffic, and broker overhead.
- Partition counts should be planned around throughput, maximum consumer count, retention, replication, and infrastructure limits.

Do not expand partitions just to fix a consumer slowed down by a downstream database or HTTP service. Locate the bottleneck before changing topic topology.

## 4. Do Not Confuse Scaling Out with Creating a New Group

Instances must share the same `group.id` to split partitions. If each application replica uses a different group ID, Kafka treats them as independent consumer groups. Each group receives the entire topic stream under its own assignment.

| Change | Kafka behavior | Common purpose |
|---|---|---|
| Increase instances, keep same `group.id` | Instances split partitions within one group | Scaling out a single processing application |
| Increase instances, each with different `group.id` | Each group reads the entire topic independently | Multiple applications/projections each needing all events |
| Increase listener concurrency while keeping group ID | Creates additional consumer members in the group | Increasing parallelism inside a single application instance |
| Increase partition count | Increases the number of distributable units | Raising the topic's parallelism limit, with ordering and operational effects |

For example, three pods using `group.id=orders-projection` share partitions. If pod 1 uses `orders-projection-1`, pod 2 uses `orders-projection-2`, and pod 3 uses `orders-projection-3`, each pod receives the entire stream and can produce triple side effects. This is usually a configuration mistake when the intent was to scale out.

## 5. Measure Load Before Deciding Consumer Count

Do not scale based solely on CPU or a single point-in-time lag figure. Monitor ingress record rate, processing rate, per-partition lag, oldest record age, and dependency capacity together.

### 5.1. Key Metrics

| Metric | Meaning | Used to decide |
|---|---|---|
| Consumer lag per partition | Distance between log end offset and committed offset | Identify which partitions are falling behind |
| Lag growth rate | Whether lag is growing or shrinking over time | Determine whether consumers keep up with producer rate |
| Oldest record age | Age of the oldest unprocessed record | Evaluate business latency SLA compliance |
| Records consumed rate | Rate at which consumers receive/process records | Compare processing capacity against ingress rate |
| Processing latency | Time to process a record/batch | Detect slow consumers or downstream bottlenecks |
| CPU and heap | Consumer resource utilization | Check whether headroom remains for in-instance scaling |
| GC pauses | JVM pause duration for garbage collection | Spot memory pressure |
| Fetch/request latency | Latency fetching data from brokers | Isolate Kafka/network bottlenecks |
| Rebalance count/duration | Frequency and duration of rebalances | Detect scaling oscillation or unstable members |
| Downstream latency/errors | Latency and error rate of target databases/APIs | Avoid scaling consumers into an overloaded dependency |

Observe lag per partition. A large aggregate lag can hide a single hot partition while other partitions sit nearly empty. Conversely, a brief lag spike during a rebalance does not necessarily mean you should scale immediately.

### 5.2. Measuring Single-Consumer Processing Capacity

Benchmark under production-like conditions: realistic record sizes, actual business logic, matching partition counts, and realistic downstream systems. Let:

- \(\lambda\): incoming record rate to the group (records/second).
- \(\mu\): sustainable processing capacity of one consumer member (records/second) under load testing.
- \(\rho\): target utilization, less than 1 to preserve headroom.
- \(N\): estimated number of required members based on load.

Initial estimate:

\[
N_{required} = \left\lceil \frac{\lambda}{\rho \times \mu} \right\rceil
\]

For example, the system receives 4,000 records/second. One member sustainably processes 1,000 records/second. Choose a target utilization of 70%:

\[
N_{required} = \left\lceil \frac{4000}{0.7 \times 1000} \right\rceil = 6
\]

If the topic has 12 partitions and downstream systems have enough capacity, six members is a reasonable starting point to test. If the topic only has four partitions, scaling to six cannot give six members partitions of that topic; revisit partitioning or reduce ingress rate.

This is only an approximate model. Actual capacity depends on partition distribution, record size, batching, key skew, internal worker counts, and downstream speed. When one partition is hot, idle capacity on other members does not automatically relieve that partition's bottleneck.

### 5.3. Identifying the Bottleneck Before Scaling

| Signal | Likely bottleneck | Appropriate action |
|---|---|---|
| High consumer CPU, high processing latency, lag rising across many partitions | Application processing | Scale out within partition limits; optimize code and batching |
| Low CPU yet high fetch latency, lag across many partitions | Broker/network or fetch config | Check broker request queues, network, disk, and replication |
| One partition has huge lag, others are idle | Hot partition/key skew | Inspect keys, data distribution, and partition design |
| Fast consumer yet saturated database connection pool | Downstream database | Increase/tune database capacity or cap concurrency |
| Lag rises during continuous rebalances | Unstable group membership | Fix autoscaling thresholds, shutdown handling, and timeouts |
| Heap/GC spikes as members scale | Large per-instance footprint or oversized batches | Shrink batches/in-flight work, adjust memory sensibly, optimize payloads |

Do not scale out when the database is already overloaded or API rate limits are hit. Adding consumers in that situation only increases concurrent requests, slows downstream further, and drives lag even higher.

## 6. Autoscaling Policy with Hysteresis

An autoscaler should react to load trends over a time window, not a single metric sample. Use distinct scale-out and scale-in thresholds to prevent oscillating around the same point.

Illustrative policy example:

| Condition | Action |
|---|---|
| Lag climbs steadily for 5 minutes and oldest record age breaches SLO; consumer CPU has headroom; downstream is healthy | Add 1–2 members |
| Lag is stable or draining, processing latency within SLO | Hold current member count |
| Lag stays low for 15 minutes, low CPU, and queues not growing | Remove 1 member |
| Just completed a scaling action | Wait for cooldown before next scaling decision |
| Member count reached useful partition limit | Do not add members; diagnose partitions/brokers/downstream |
| Downstream errors/latency breach threshold | Halt scale-out or reduce concurrency to protect dependencies |

The 5/15-minute windows and member steps are examples. Tune them to match your load volatility and cluster rebalance duration.

### 6.1. Incremental Scale-Out

Add a modest number of members, wait for the rebalance to finish, and re-measure throughput/lag. If throughput does not rise correspondingly, stop scaling up and inspect bottlenecks. Multiplying replicas abruptly can cause large rebalances, burst connections, and overwhelm brokers or downstream services.

### 6.2. Cautious Scale-In

Scale in more slowly than scaling out to avoid stopping members mid-batch on long-running partitions. Verify low lag, no overdue tasks, and clean graceful shutdown. If the workload experiences periodic bursts, set minimum replicas high enough to absorb bursts and avoid slow cold starts.

### 6.3. Upper and Lower Bounds

Configure:

- Minimum members to sustain baseline processing and availability requirements.
- Maximum members not exceeding useful partition demand while fitting CPU, memory, broker connections, and downstream capacity.
- Cooldown after scale-out/scale-in.
- Rate limits on member additions/removals over a time window.
- Missing-metrics behavior: hold a safe state or use a tested fallback; never default to scaling unboundedly.

## 7. Spring Kafka: Concurrency and Application Instance Count

Spring Kafka can increase consumers through listener container `concurrency`. When deploying multiple application instances (such as multiple pods), total consumer members equal the product of instance count and per-instance concurrency, assuming each listener container uses that configuration.

\[
N_{members} = N_{instances} \times concurrency
\]

For example, three pods each with `concurrency=2` create six total consumer members in the group.

```yaml
spring:
  kafka:
    consumer:
      bootstrap-servers: localhost:9092,localhost:9093,localhost:9094
      group-id: orders-projection
      enable-auto-commit: false
      auto-offset-reset: earliest
    listener:
      concurrency: 2
      ack-mode: record
```

Listener:

```java
@KafkaListener(
        topics = "orders",
        groupId = "orders-projection",
        concurrency = "${app.kafka.listener-concurrency:2}"
)
public void onOrder(ConsumerRecord<String, String> record) {
    orderProjection.apply(record.key(), record.value());
}
```

If the application runs three pods and `app.kafka.listener-concurrency=2`, the group has six members. Scaling the Kubernetes deployment to five pods raises total members to ten. If the topic only has six partitions, at most six members receive partitions; the remaining members sit idle.

Choose one scaling axis or coordinate both deliberately:

- Increase pod count for extra CPU/memory and failure isolation.
- Increase `concurrency` to create more consumer threads per pod.

Raising both simultaneously can multiply member count faster than expected. Calculate total members before changing deployment settings.

## 8. Kubernetes and Graceful Scale-In

When the autoscaler scales pods down, Kubernetes sends `SIGTERM` and waits `terminationGracePeriodSeconds` before force-killing. Consumers need time to stop accepting new work, finish in-flight records, and close Kafka consumers.

Abbreviated deployment configuration example:

```yaml
spec:
  replicas: 3
  template:
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: orders-consumer
          image: example/orders-consumer:1.0.0
          env:
            - name: SPRING_KAFKA_CONSUMER_GROUP_ID
              value: orders-projection
            - name: SPRING_KAFKA_LISTENER_CONCURRENCY
              value: "2"
```

`replicas=3` and concurrency of two create six members. A 60-second grace period is an example; it must cover real shutdown needs without holding pods unnecessarily long.

With Spring Kafka, configure container shutdown timeouts and in-flight listener handling appropriately for your version. The application must close its context cleanly along its lifecycle so the listener container stops polling and commits per `AckMode`. Do not rely on Kubernetes alone to ensure offsets are committed.

### 8.1. Does Static Membership Fit Autoscaling?

`group.instance.id` enables static membership for consumers. If a member restarts briefly with the same instance ID within the session window, Kafka can avoid unnecessary rebalances. However:

- Each member must have a unique `group.instance.id` within the group.
- IDs must stay stable for the same logical instance; never share one ID across multiple concurrent pods.
- If pod autoscaling creates a new instance with a new ID, it is still a new member and the group must rebalance.
- Static membership can delay detecting a disappeared member in some cases; weigh session timeout and shutdown duration.

Never enable static membership by assigning the same fixed value to every replica. With Kubernetes StatefulSets, ordinals can yield stable IDs per pod, yet replica count changes and instance lifecycles still require careful handling.

## 9. Hands-On: Scaling Consumers by Load

This lab uses topic `orders` with six partitions and a consumer group `orders-lab`. You can run the Java/Spring Boot consumer locally or across multiple containers. Every instance must use the same `group.id`.

### 9.1. Verify Partition Count

```bash
bin/kafka-topics.sh --bootstrap-server localhost:9092 \
  --describe --topic orders
```

Record the partition count and broker leaders. For this lab, assume the topic has six partitions.

### 9.2. Run One Consumer Member

Start one application instance with:

```properties
spring.kafka.consumer.group-id=orders-lab
spring.kafka.listener.concurrency=1
```

Produce records steadily to the topic and inspect lag:

```bash
bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --describe --group orders-lab
```

Record records consumed rate, per-partition lag, CPU, and processing duration.

### 9.3. Scale Up to Three, Then Six Members

Start additional instances with the same group ID—first reaching total concurrency of three, then six. After each change:

1. Wait for rebalancing to complete.
2. Inspect assignments with:

```bash
bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --describe --group orders-lab --members --verbose
```

3. Record partitions per member, lag, throughput, processing latency, and CPU.
4. Compare how quickly the system catches up once producer load stabilizes.

### 9.4. Scale Past Six Members

Increase total members to eight. Observe that because the topic only has six partitions, at most six members receive partitions; the remaining two receive no assignment from this topic. If the group subscribes to additional topics, check overall assignments before concluding a member is idle.

Scale back down to three or one member. Observe the rebalance, temporary lag bump, and remaining members' ability to handle load. Test graceful shutdown and compare it against killing a process abruptly in the lab environment.

### 9.5. Results Table

| Total members | Expected active members | Avg partitions/member | Throughput | Stabilized lag | Notes |
|---:|---:|---:|---:|---:|---|
| 1 | 1 | 6 | Measure live | Measure live | Baseline |
| 3 | 3 | 2 | Measure live | Measure live | Scale-out |
| 6 | Up to 6 | 1 | Measure live | Measure live | Max members with partitions |
| 8 | Up to 6 | Some members idle | Measure live | Measure live | Check overscaling |

Do not fill in fabricated throughput numbers. The goal is observing the point where adding members no longer yields meaningful throughput gains, or degrades latency/lag due to broker/downstream overload.

## 10. Monitoring Consumer Groups with CLI and Metrics

List groups:

```bash
bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 --list
```

Inspect status and lag:

```bash
bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --describe --group orders-projection
```

Inspect members and partition assignments:

```bash
bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --describe --group orders-projection --members --verbose
```

Inspect group state:

```bash
bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --describe --group orders-projection --state
```

A dashboard should include at minimum:

- Total lag and max per-partition lag.
- Oldest record age or consumer processing delay.
- Records consumed rate and producer incoming rate.
- Member count, assigned partition count, and idle members.
- Rebalance count/duration.
- CPU, memory, GC, and queue depth per instance.
- Downstream request rate, latency, error rate, and connection pool usage.

Lag is an important indicator, not the entire SLA. If a consumer commits offsets before side effects finish, Kafka lag may read low while business work remains backed up. With worker pools or async processing, also track in-flight tasks and oldest pending task age.

## 11. Common Scaling Mistakes

| Symptom | Cause | Solution |
|---|---|---|
| Adding consumers does not boost throughput | Hit partition limit or bottleneck is downstream | Check assignments, per-partition lag, processing latency, and downstream |
| Some consumers remain idle | More members than subscribed partitions | Reduce members or plan partition expansion if appropriate |
| Lag spikes sharply after every scale event | Frequent rebalances or slow startup | Increase cooldown, scale incrementally, check assignor and readiness |
| Unintended creation of multiple group IDs | Each pod has a separate group ID | Use one stable group ID across instances of the same application |
| Database overloaded after scale-out | More consumers raised DB concurrency | Cap connections/concurrency, apply backpressure, and scale downstream |
| One partition stays permanently high-lag | Hot key or skewed data | Analyze key distribution and redesign partition strategy if needed |
| Scale-in causes duplicate processing | Pod stopped before committing or non-idempotent side effects | Graceful shutdown, proper commits, and deduplication |
| Prolonged rebalances | High member churn, slow revoke handling, or unstable broker/network | Inspect rebalance logs, callbacks, and cooperative assignors |
| Autoscaler oscillates continuously | Single threshold without window/cooldown | Add hysteresis, stabilization windows, and scale rate limits |
| Increasing partitions alters ordering | Keys map onto new partitions | Evaluate per-aggregate ordering and plan data migration |

## 12. Checklist Before Enabling Autoscaling

- [ ] Replicas of the same application share a common `group.id`.
- [ ] Subscribed partition count and useful member cap are known.
- [ ] Sustainable single-consumer throughput has been benchmarked under production-like load.
- [ ] Per-partition lag, lag growth, and oldest record age are monitored.
- [ ] CPU, memory, GC, processing latency, and downstream saturation metrics exist.
- [ ] Scale-out triggers only on sustained lag growth while downstream has headroom.
- [ ] Scale-in has a lower threshold than scale-out, a stabilization window, and a cooldown.
- [ ] Maximum replicas never exceed useful partition limits or downstream capacity.
- [ ] Graceful shutdown, safe offset commits, and rebalance handling are tested.
- [ ] `group.instance.id` is used only when unique, stable per-member identifiers exist.
- [ ] Replica change rate limits prevent continuous rebalancing.
- [ ] Behavior when metrics are missing or the autoscaler cannot reach Kafka is tested.

## 13. Self-Check Questions

1. Why can a six-partition topic not leverage ten consumer members in the same group for ten parallel streams?
2. How does scaling out consumers differ from increasing partitions?
3. Why must replicas of the same application share the same `group.id`?
4. What happens when each pod generates its own group ID?
5. Which metrics help distinguish under-provisioned consumers from an overloaded downstream system?
6. Why is aggregate lag insufficient to detect a single hot partition?
7. What issues do hysteresis and cooldowns prevent during autoscaling?
8. With Spring Kafka running three pods and concurrency of two, what is the total number of consumer members?
9. Why can increasing partitions affect per-key ordering?
10. During scale-in, what must the application do with in-flight records and committed offsets?

## References

- [Apache Kafka — Consumer Configurations](https://kafka.apache.org/documentation/#consumerconfigs): group ID, partition assignment, polling, and consumer settings.
- [Apache Kafka — Consumer Group Protocol](https://kafka.apache.org/documentation/#intro_consumers): consumer groups, members, partition assignment, and rebalancing.
- [Apache Kafka — Monitoring](https://kafka.apache.org/documentation/#monitoring): broker and client metrics for tracking load, requests, and consumers.
- [Spring for Apache Kafka — Message Listener Containers](https://docs.spring.io/spring-kafka/reference/kafka/receiving-messages/message-listener-container.html): listener concurrency, container lifecycle, and consumer management.
- [Kubernetes — Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/): scaling pod counts by metrics and autoscaling behavior.

> Adding consumers only helps when partitions remain to distribute and downstream components have remaining capacity. Scale based on sustained lag and measured processing capacity, keep the same `group.id`, and rate-limit membership changes so rebalances do not become the bottleneck.
# Scaling Consumer Group Membership by Load and Avoiding Over-Scaling

A consumer group lets multiple consumers split the work of reading topic partitions. When load rises, you can add consumers to increase parallel processing capacity; when load drops, you can reduce consumers to save resources. However, adding members does not always make the system faster.

In a standard consumer group, each partition is assigned to at most one consumer at a time. Consequently, partition count sets an upper bound on how many consumers can genuinely process data in parallel. Meanwhile, downstream databases, APIs, thread pools, CPU, and networks impose their own limits. Scaling consumers past those limits can increase rebalances, retries, and downstream errors without raising throughput.

This lesson explains how to size consumer counts for load, measure real capacity, design autoscaling, reduce rebalance impact, and avoid scaling beyond partition counts or overall system processing capacity.

## 1. How Does a Consumer Group Share Load?

Consumers sharing the same `group.id` belong to one consumer group. Kafka assigns partitions of subscribed topics to consumer members. In a standard consumer group, a partition is owned by only one member at a time; multiple distinct consumer groups can still read the same partitions independently.

For example, topic `orders` has 6 partitions and group `orders-processor` has 3 consumers:

| Consumer | Assigned partitions |
|---|---|
| Consumer A | orders-0, orders-1 |
| Consumer B | orders-2, orders-3 |
| Consumer C | orders-4, orders-5 |

If the group scales to 6 consumers, each consumer can receive one partition. If scaled to 8 consumers, at least 2 consumers have no partitions to read.

~~~mermaid
flowchart TD
    T["Topic orders: 6 partitions"] --> G["Consumer group orders-processor"]
    G --> A["Consumer A: P0, P1"]
    G --> B["Consumer B: P2, P3"]
    G --> C["Consumer C: P4, P5"]
~~~

Kafka computes assignments on group joins, leaves, or partition count changes. Reassignment is called a **rebalance**.

### 1.1. Parallelism Limit Imposed by Partition Count

For a group reading a single topic with P partitions:

\[
N_{\text{active}} \leq \min(N_{\text{consumer}}, P)
\]

For a group subscribed to multiple topics, the upper bound is based on the total partitions the group is eligible to read:

\[
N_{\text{active}} \leq \min(N_{\text{consumer}}, P_{\text{total}})
\]

This is a theoretical upper bound. Assignment strategies, subscriptions, and partition distributions can result in unequal partition counts across members.

Example:

| Partition count | Consumer count | Consumers with partitions | Idle consumers |
|---:|---:|---:|---:|
| 6 | 2 | 2 | 0 |
| 6 | 3 | 3 | 0 |
| 6 | 6 | 6 | 0 |
| 6 | 8 | Up to 6 | At least 2 |
| 6 | 12 | Up to 6 | At least 6 |

Scaling consumers from 3 to 6 can boost parallelism. Scaling from 6 to 12 does not increase parallelism for this topic because only 6 partitions exist.

Excess consumers still participate in group membership and can increase group management overhead. Do not create more members than partitions expecting higher throughput.

### 1.2. Partitions Also Bound Scaling for a Single Key

If a producer uses keys to keep events for the same entity in the same partition, those events are processed in order within that partition. Kafka does not split a single partition across multiple consumers in the same group just to speed up processing that key.

If one partition receives far more events than others, one consumer can run hot while others sit idle. Adding consumers does not split a hot partition. Review your keys, data distribution, business logic, or partition design if ordering constraints allow.

## 2. Sizing Processing Capacity Before Scaling

The right consumer count depends on incoming event rate, single-consumer capacity, and downstream service limits.

Let:

- \(\lambda\): incoming event rate, in records/second.
- \(\mu\): sustainable processing capacity of one consumer, in records/second.
- \(P\): number of partitions read by the group.
- \(U\): target utilization per consumer, less than 1 to preserve headroom.

Initial estimate:

\[
N_{\text{need}} =
\left\lceil \frac{\lambda}{\mu \times U} \right\rceil
\]

Deployable consumer count must also be capped by partition count and downstream capacity:

\[
N_{\text{target}} =
\min(N_{\text{need}}, P, N_{\text{downstream-safe}})
\]

These formulas are estimates only. Actual capacity depends on record sizes, partition skew, batching, I/O duration, CPU, retries, commits, and rebalance overhead.

### 2.1. Estimation Example

Suppose:

- Ingress rate is 1,800 records/second.
- One consumer sustainably processes 400 records/second.
- Target utilization is 75%.
- The topic has 12 partitions.
- The database handles at most 6 concurrent writers.

Target capacity per consumer:

\[
400 \times 0.75 = 300 \text{ records/second}
\]

Consumers needed for load:

\[
\left\lceil \frac{1800}{300} \right\rceil = 6
\]

The partition cap is 12 and the downstream cap is 6, so 6 consumers is a sensible starting point for benchmarking.

Adding a 7th consumer can push concurrent database writers past the verified limit. Throughput does not necessarily rise; instead, connection wait times, lock contention, and latency can worsen.

### 2.2. Measuring Capacity Under Realistic Load

Never treat a small microbenchmark as production capacity. Measure using:

- Record sizes and large-record ratios close to real data.
- Partition counts and key distributions matching deployment.
- The same serializers/deserializers, compression, and business logic.
- The same databases, HTTP services, caches, and connection pool settings.
- The same retry, commit, and acknowledgment rates.
- Long enough test runs to observe GC, caches, connection pools, and consumer lag.

Measure both throughput and latency. A configuration handling more records while spiking p99 latency or error rates may not be a healthy configuration.

## 3. When Should You Increase Consumer Count?

Do not scale solely on high CPU or a brief lag bump. Verify whether the consumer group actually lacks processing capacity or is blocked elsewhere.

Signals to observe together:

| Signal | Sign of too few consumers | What to rule out |
|---|---|---|
| Consumer group lag | Lag rises continuously over a sustained window | Sudden producer traffic spike or paused consumer |
| Per-partition lag | Many partitions climbing together | Single hot partition or key skew |
| Processing rate | Aggregate processing rate below ingress rate | Slow downstream or errors causing retries |
| Consumer CPU | Consistently high CPU | GC pressure, serialization, or inefficient code |
| `poll-idle-ratio-avg` | Low; app spends most time processing | Consumer may be CPU-bound or downstream-blocked |
| Downstream latency | Database/API still has headroom | Connection pools, quotas, locks, or rate limits |
| Assigned partitions | Each consumer holds multiple partitions | Group has already hit the partition limit |

If lag climbs while consumer CPU is low and database latency is high, adding consumers can overload the database further. If lag climbs across most partitions, consumers are busy, and downstream still has headroom, adding members can help.

### 3.1. Distinguishing Load-Driven Lag from Failure-Driven Lag

A consumer can fall behind because:

- The database lost connectivity.
- An HTTP service returns errors or throttles requests.
- A specific record type takes unusually long to process.
- The consumer retries the same record repeatedly.
- The consumer rebalances repeatedly.
- `max.poll.interval.ms` is exceeded.
- Partition leaders or brokers have issues.

An autoscaler watching only lag may add consumers when the root cause is a failing downstream service. Combine lag, processing rate, error rate, retry rate, poll intervals, and downstream health.

## 4. Designing Lag- and Capacity-Driven Autoscaling

Consumer group autoscaling commonly uses lag as a primary signal, combined with lag trend and resource utilization.

### 4.1. Track Both Lag Level and Lag Trend

A high lag value might be an old backlog draining quickly. Conversely, a small current lag climbing steadily can signal an impending SLA breach.

Track:

- Total group lag.
- Maximum per-partition lag.
- Rate of lag growth/drain over time.
- Rate of records consumed and successfully processed.
- Rate of records produced into the topic.
- Estimated time to drain the backlog.
- Processing latency p95/p99 and downstream errors.

If total processing rate is C and incoming record rate is \(\lambda\), when \(C > \lambda\), estimated time to drain backlog L is:

\[
T_{\text{drain}} \approx \frac{L}{C - \lambda}
\]

If \(C \leq \lambda\), the backlog cannot drain sustainably in the current state. You must add capacity, reduce ingress, or fix the bottleneck.

### 4.2. Scale-Up and Scale-Down Rules

A practical policy should define:

- **Minimum replicas:** minimum consumers to sustain baseline work and availability.
- **Maximum replicas:** never exceed useful partitions and downstream limits.
- **Scale-up threshold:** lag or lag growth exceeds threshold over a sustained window.
- **Scale-down threshold:** low lag, steady processing rate, and spare capacity for a sufficiently long period.
- **Cooldown/stabilization window:** wait for rebalances and load to settle before the next change.
- **Scale step limit:** cap how many members are added or removed at once to avoid sweeping assignment churn.

Illustrative policy example for a 12-partition topic:

| Condition | Action |
|---|---|
| Low lag, consumers below 50% capacity for 15 minutes | Remove 1 consumer if still above minimum |
| Lag rising steadily for 5 minutes, high CPU, and downstream has headroom | Add 1 or 2 consumers |
| Lag rising while database latency/errors climb | Hold consumer count; resolve downstream bottleneck |
| Consumer count already equals 12 | Do not scale consumers past partition limit |
| Group is currently rebalancing | Wait for group to stabilize before evaluating next scale |

These thresholds are examples only. Derive thresholds from SLAs, benchmarks, backlog sizes, and actual recovery times.

### 4.3. Hysteresis to Prevent Scaling Oscillation

If you scale up at lag 10,000 and scale down immediately at lag 9,900, the system can oscillate continuously. Each change can trigger a rebalance and temporarily depress throughput.

Use two separate thresholds:

- Scale up only when lag exceeds a high threshold for a sustained window.
- Scale down only when lag drops below a low threshold for a longer window.
- Add a cooldown after every replica change.
- Maintain a minimum floor to avoid flapping consumers during oscillating load.

~~~mermaid
flowchart TD
    A["Collect lag, processing rate, CPU, and downstream health"] --> B{"Group rebalancing?"}
    B -->|Yes| C["Wait for group to stabilize"]
    C --> A
    B -->|No| D{"Lag rising steadily and consumers busy?"}
    D -->|Yes| E{"Partitions and downstream capacity available?"}
    E -->|Yes| F["Bounded scale up"]
    E -->|No| G["Optimize bottleneck or expand partitions if appropriate"]
    D -->|No| H{"Lag persistently low with headroom?"}
    H -->|Yes| I["Stepwise scale down"]
    H -->|No| J["Keep current member count"]
    F --> K["Cooldown and re-measure"]
    I --> K
    G --> K
    J --> K
    K --> A
~~~

## 5. Why Can Scaling Consumers Cause Rebalances?

When a consumer joins or leaves a group, Kafka must reassign partitions. Under the classic protocol, traditional rebalancing can create a pause while consumers stop processing to complete assignment.

A scaling event can trigger:

1. A new consumer starts and joins the group.
2. The group coordinator detects the membership change.
3. Members coordinate to compute the new assignment.
4. Some partitions are revoked and moved to other members.
5. The new consumer receives partitions and begins fetching.
6. The consumer warms required state or caches and resumes processing.

During this transition, throughput may dip. If an autoscaler adds and removes members continuously, rebalance overhead can outweigh the benefit of extra consumers.

### 5.1. Choosing an Assignment Strategy

Under the classic group protocol, Kafka 4.4 supports common strategies:

| Strategy | Characteristics | When to consider |
|---|---|---|
| `RangeAssignor` | Splits partitions per topic in contiguous ranges | Simple; can produce uneven totals across multiple topics |
| `RoundRobinAssignor` | Distributes in round-robin across subscribed partitions | Can distribute more evenly across multiple topics |
| `StickyAssignor` | Preserves prior assignments while rebalancing | Reduces unnecessary partition movement |
| `CooperativeStickyAssignor` | Sticky assignment with cooperative rebalancing, revoking partitions incrementally | Reduces group-wide pauses during membership changes |

Kafka 4.4 declares [`RangeAssignor`, `CooperativeStickyAssignor`] by default; `RangeAssignor` appears first, so it is chosen in the default setup. Under the classic protocol, you can move to cooperative sticky by configuring compatible strategies across all consumer members and following an upgrade rollout plan.

Example:

~~~properties
partition.assignment.strategy=org.apache.kafka.clients.consumer.CooperativeStickyAssignor
~~~

Never mix incompatible strategies in the same deployment step. Test assignments and rebalances in staging before rolling out to production.

## 6. The New Consumer Rebalance Protocol in Kafka 4.4

Kafka 4.0 promoted the Next Generation Consumer Rebalance Protocol (KIP-848) to GA. The new protocol is incremental by design and avoids a global synchronization barrier like the classic protocol, cutting rebalance duration for large groups.

However, in Kafka 4.4, the Java consumer still defaults to `group.protocol=classic`. To use the new protocol, clients must opt in explicitly:

~~~properties
group.protocol=consumer
~~~

When using `group.protocol=consumer`:

- Assignment is coordinated on the broker side.
- Brokers provide default assignors such as `uniform` and `range`; `uniform` is the default choice in standard broker configs.
- Clients can select a server-side assignor via `group.remote.assignor`.
- Heartbeat interval and session timeout are managed on the broker via `group.consumer.heartbeat.interval.ms` and `group.consumer.session.timeout.ms`.
- Client settings `heartbeat.interval.ms`, `session.timeout.ms`, and `partition.assignment.strategy` no longer apply.
- Group upgrades require checking broker/client compatibility and protocol migration steps.

Example selecting a server-side assignor:

~~~properties
group.protocol=consumer
group.remote.assignor=uniform
~~~

The new protocol does not remove partition limits, downstream limits, or the need for sound autoscaling design. It improves membership coordination and assignment mechanics.

Do not enable the new protocol simply by copying configs into an older application. Verify broker version, client version, assignors, and a rolling upgrade plan before switching.

## 7. Static Membership Reduces Rebalances on Short Restarts

By default, consumers join a group as dynamic members. When a process stops and restarts, the group may treat it as a member leaving and a new member joining, triggering a rebalance.

Static membership uses `group.instance.id` to stably identify a consumer instance:

~~~properties
group.id=orders-processor
group.instance.id=orders-processor-0
~~~

Kafka allows only one member with the same `group.instance.id` in a group at a time. You can pair static membership with a longer session timeout to avoid rebalances during brief restarts or short network blips.

Notes:

- Every instance must have a unique ID that stays stable across restarts.
- Never share the same ID across two concurrently running replicas.
- If an ID is generated randomly on every startup, static membership has no effect.
- A long session timeout can delay detecting genuine failures when an instance truly dies.
- Static membership does not address frequent member additions/removals driven by an autoscaler.

Static membership suits workloads with fairly stable replica counts and brief restarts. For autoscaling that changes member count frequently, weigh the cost and complexity before enabling it.

## 8. Avoiding Scaling Past Downstream Capacity

Kafka can distribute partitions across many consumers, yet each consumer typically calls one or more downstream services:

- Database connection pools.
- REST/gRPC services.
- Caches or search engines.
- Object storage.
- Business processing thread pools.
- Email, payment, or notification systems.

If each consumer opens 10 database connections and the group has 20 consumers, the application can open up to 200 concurrent connections. If the database only supports 80 connections for this workload, adding consumers can make the system slower.

### 8.1. Calculating Downstream Concurrency

Suppose:

- The database has 100 connections allocated to this service.
- 20 connections must be reserved for administration and other workloads.
- Each consumer uses at most 4 concurrent connections.

Consumer limit from the connection pool:

\[
N_{\text{db}} =
\left\lfloor \frac{100 - 20}{4} \right\rfloor = 20
\]

Even if the topic has 32 partitions, the partition cap is 32 yet the database cap is only 20. Do not scale consumers past 20 if each consumer genuinely uses up to 4 connections.

If a consumer can issue multiple parallel requests, calculate total concurrency across worker pools and replicas, not just Kafka consumer count.

### 8.2. Scaling Consumers Cannot Fix Every Bottleneck

| Bottleneck | Symptoms | Remediation |
|---|---|---|
| Consumer CPU | High CPU, high processing time | Optimize code, serializers, batching, and allocations; then add consumers if partitions remain |
| Database | Connection waits, locks, rising query latency | Optimize queries/indexes, batch writes, tune pools, and cap concurrency |
| HTTP downstream | 429/5xx responses, rising latency and retries | Rate limit, backoff, circuit breakers, or scale the downstream service |
| Single hot partition | Lag on one partition far exceeds others | Inspect key skew, data partitioning, and sequential processing capacity |
| Kafka broker/network | High fetch latency, throttling, or network saturation | Check brokers, quotas, network, and leader distribution |
| Continuous rebalances | Climbing rebalance rate, assigned partitions shifting often | Reduce scale oscillation, fix slow polls, and pick an appropriate protocol/assignor |

## 9. Tuning Records per Poll and Processing Time

Increasing consumer count is not the only way to raise throughput. You can tune how many records each poll returns and how the application processes them.

### 9.1. `max.poll.records`

`max.poll.records` caps the maximum number of records returned by a single `poll()` call. The Kafka 4.4 default is 500.

Lower this value when:

- Each record takes a long time to process.
- Large batches cause `max.poll.interval.ms` to be exceeded.
- Memory consumption or processing latency spikes.

Increase this value when:

- Batch processing is efficient.
- Consumers have ample CPU and memory.
- Full-batch processing stays safely within the poll interval.

This setting does not change partition counts and does not directly add parallel consumers. It adjusts the batch size handed to the application.

### 9.2. `max.poll.interval.ms`

`max.poll.interval.ms` caps the interval between two `poll()` calls when using consumer group management. The Kafka 4.4 default is 300,000 ms.

If batch processing exceeds this limit, the consumer can be considered stalled and the group reassigns its partitions. When scaling or handling heavy loads, account for:

- Maximum records per batch.
- p95/p99 processing time per record.
- Downstream call durations.
- Retry durations.
- Commit and rebalance callback durations.

Do not raise `max.poll.interval.ms` arbitrarily to hide a hung consumer. For long-running work, reduce batch sizes, use a bounded worker pool, and keep polling safely by design.

## 10. Expanding Partitions When Consumers Hit the Limit

If a group already has one consumer per partition and lag keeps rising, adding more consumers creates no additional parallelism. You may need to increase the partition count, which is an architectural decision rather than an instant autoscaling operation.

Before expanding partitions, consider:

- Total partitions and replicas increase metadata, log files, and broker overhead.
- New partitions can change how hashed keys map to partitions.
- Older and newer events for the same key can land in different partitions after expansion.
- Kafka does not guarantee global ordering across partitions.
- Partition counts must match throughput, retention, replication, and broker capacity.
- Expanding partitions will not help if the bottleneck is a downstream database or API.

If per-key ordering is a business requirement, evaluate the impact of partition expansion before making changes. You may need versioned routing, key redesign, or a dedicated migration plan.

### 10.1. Watch Out for `auto.offset.reset=latest`

When expanding partitions, consumer groups may take a moment to discover new partitions. With `auto.offset.reset=latest`, consumers lacking committed offsets for a newly added partition may start at the log end and skip records produced before the consumer discovered that partition.

Kafka 4.4 recommends considering `by_duration:<duration>` to cover the discovery window. Under the classic protocol, the window must account for `metadata.max.age.ms` and rebalance duration; under the new consumer protocol, partitions are pushed in heartbeats, so the window can be shorter.

Never change `auto.offset.reset` on groups that already have valid committed offsets expecting it to reset the whole group. This policy only applies when no offset exists or the offset is no longer valid.

## 11. Spring Kafka: Concurrency and Replica Count

Spring Kafka can spawn multiple child consumers from a listener container via concurrency.

Example:

~~~java
@Bean
ConcurrentKafkaListenerContainerFactory<String, String>
kafkaListenerContainerFactory(
        ConsumerFactory<String, String> consumerFactory) {

    var factory =
            new ConcurrentKafkaListenerContainerFactory<String, String>();

    factory.setConsumerFactory(consumerFactory);
    factory.setConcurrency(3);

    return factory;
}
~~~

Or specify concurrency on the listener:

~~~java
@KafkaListener(
    topics = "orders",
    groupId = "orders-processor",
    concurrency = "3"
)
public void consume(String payload) {
    process(payload);
}
~~~

If 4 pods run with concurrency 3 each, the group has 12 total consumer members. On an 8-partition topic, at most 8 members receive partitions; the remaining 4 have nothing to read.

When autoscaling pods, calculate total consumers:

\[
N_{\text{group}} =
N_{\text{pod}} \times N_{\text{concurrency per pod}}
\]

Example with a 12-partition topic and concurrency 2 per pod:

| Pod count | Consumers in group | Max consumers with partitions |
|---:|---:|---:|
| 2 | 4 | 4 |
| 3 | 6 | 6 |
| 4 | 8 | 8 |
| 6 | 12 | 12 |
| 8 | 16 | 12 |

Size concurrency to partition counts and per-pod capacity. Never raise pod replicas and concurrency simultaneously without calculating total group membership.

In Spring Kafka, the container manages child consumer lifecycles and rebalances. Do not manually instantiate another `KafkaConsumer` inside a listener for the same group without an explicit assignment design.

## 12. Scaling Down Safely

Scaling down also triggers a rebalance because consumers leave the group and partitions are reassigned. Before stopping an instance:

1. Stop accepting new work if possible.
2. Wait for in-flight records to finish within the shutdown timeout.
3. Commit offsets safely based on actual progress.
4. Close the consumer properly to leave the group.
5. Let remaining members take over transferred partitions.
6. Monitor lag and rebalances once the group stabilizes.

Killing the process immediately forces the group to wait for disconnect detection and then rebalance. If the application processes long-running records, configure graceful shutdown with bounded wait times so deployments do not hang.

Stepwise scale-down is usually easier to control than removing many members at once. After each reduction, re-measure throughput and lag before the next step.

## 13. Observing Consumer Groups with Tools and Metrics

### 13.1. Viewing Members and Partition Assignments

Run:

~~~bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --group orders-processor \
  --describe \
  --members \
  --verbose
~~~

This displays members and partition assignments, helping verify:

- Whether any consumer has zero assigned partitions.
- Whether partitions are concentrated on certain members.
- Whether actual member count matches expected pod/concurrency count.
- Whether assignments keep shifting after scaling actions.

Inspect per-partition lag:

~~~bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --group orders-processor \
  --describe
~~~

### 13.2. Metrics to Monitor

| Metric | Meaning |
|---|---|
| `assigned-partitions` | Number of partitions currently assigned to the consumer |
| `rebalance-total` | Total rebalances the consumer has participated in |
| `rebalance-rate-per-hour` | Rebalance frequency |
| `rebalance-latency-avg` / `rebalance-latency-max` | Rebalance duration |
| `records-consumed-rate` | Rate of records consumed |
| `records-lag-max` | Highest per-partition lag on the consumer |
| `time-between-poll-max` | Maximum interval between poll calls |
| `poll-idle-ratio-avg` | Fraction of time the consumer spends idling in poll rather than processing records |
| `fetch-latency-avg` | Fetch request latency |
| `commit-latency-avg` | Offset commit latency |

Note: the Java consumer's `records-lag-max` is based on current position, not committed offset. When autoscaling on consumer group backlog, use group lag from group management tools or an appropriate exporter; do not treat a client-side consumer lag metric as committed group lag.

Also monitor CPU, memory, GC, network, thread pools, connection pools, database latency, HTTP error rates, and downstream queues.

### 13.3. Recognizing Ineffective Scaling

If consumer count increases yet:

- `records-consumed-rate` stays nearly flat.
- `assigned-partitions` does not rise or many members show 0.
- Lag keeps climbing.
- Rebalance rate and latency increase.
- Database/API latency or error rates increase.

then stop scaling and locate the bottleneck. Never keep adding replicas merely because the autoscaler still has headroom to scale up.

## 14. Example Policy Design for the `orders` Topic

Suppose:

- Topic `orders` has 12 partitions.
- Consumers run business logic and write to a database.
- Each consumer sustainably handles about 300 records/second at target utilization.
- The database supports at most 8 concurrent consumers.
- Ingress rate fluctuates from 600 to 1,800 records/second.

An initial policy:

| Property | Example value |
|---|---:|
| Minimum consumers | 2 |
| Maximum consumers | 8 |
| Partition count | 12 |
| Consumer target utilization | 70–75% |
| Scale-up | Sustained lag growth and CPU/processing time show busy consumers |
| Scale-down | Lag stably low, downstream has sustained headroom |
| Scale step | Add/remove 1–2 members per step |
| Cooldown | Wait for group stabilization and observe after each change |

At 600 records/second, two consumers may suffice if each hits 300 records/second under real conditions. When load rises to 1,800 records/second, 6–8 consumers may be needed depending on headroom and measured throughput.

Do not scale to 12 simply because the topic has 12 partitions. The database currently supports only 8 consumers; the extra 4 partitions can queue temporarily in backlog, yet the system must not overload the database trying to drain everything instantly.

If load keeps growing and 8 consumers saturate, benchmark the database again, optimize batch writes, or scale downstream capacity before raising members past the verified limit.

## 15. Common Consumer Group Scaling Mistakes

| Symptom | Possible cause | Remediation |
|---|---|---|
| Adding consumers does not increase throughput | Consumer count already equals partition count | Expand partitions if architecture permits or optimize per-partition processing |
| Many consumers receive no partitions | Member count exceeds total assignable partitions | Reduce replicas or adjust concurrency |
| Lag climbs despite high consumer count | Downstream bottleneck or hot partition | Check DB/API, key skew, and per-partition lag |
| Continuous rebalances during autoscaling | Oscillating scale thresholds or frequent member restarts | Use hysteresis, cooldowns, and graceful shutdown |
| Consumers lose assignments after slow processing | Exceeded `max.poll.interval.ms` | Shrink batches, optimize processing, or decouple worker/poll threads safely |
| One consumer overloaded while another sits idle | Unbalanced assignment or skewed partition traffic | Check assignor, partition skew, and key design |
| Database connection exhaustion | Total concurrency exceeds connection pool | Cap consumers and workers to database capacity |
| Scale-down causes duplicate record processing | Instance stopped before safe commit | Graceful shutdown, checkpoint commits, and idempotent handlers |
| Expanding partitions drops new records at consumers | New partitions lack committed offsets and reset to latest | Use a suitable reset strategy such as by_duration and test the discovery window |

## 16. Scaling Rollout Procedure

1. **Measure ingress load:** capture records/second, bytes/second, peaks, p95/p99, and backlog trends.
2. **Benchmark consumer capacity:** test individual consumers with real logic and downstream systems.
3. **Measure downstream limits:** connection pools, request quotas, latency, throughput, and error rates.
4. **Inspect partition count:** determine maximum parallelism and check for hot partitions.
5. **Select assignment strategy:** evaluate Range, RoundRobin, Sticky, or CooperativeSticky for the classic protocol; evaluate the new consumer protocol where broker/client support exists.
6. **Set min/max replicas:** bound by partitions and downstream capacity.
7. **Design autoscaling:** use lag, lag growth, processing rate, CPU, and downstream health; configure hysteresis, cooldowns, and scale steps.
8. **Test scale-up:** add one member and observe assignments, rebalances, throughput, and lag.
9. **Test scale-down:** stop gracefully and verify commits, duplicates, and rebalances.
10. **Test failure scenarios:** kill a consumer, slow down the database, and induce partition skew.
11. **Monitor post-rollout:** verify throughput increases while latency, errors, and rebalances remain within SLOs.
12. **Document limits:** record partition count, max consumers, concurrency/pod, and benchmarked downstream capacity.

### Pre-Production Checklist

- [ ] Consumer count does not exceed useful group partitions.
- [ ] Per-consumer throughput is benchmarked with realistic data.
- [ ] Database/API limits and connection pools are measured.
- [ ] Autoscaler monitors lag, lag growth, and processing rate.
- [ ] Min/max replicas, hysteresis, cooldowns, and scale step limits are configured.
- [ ] Assignment strategy and rebalance impact are verified.
- [ ] Classic versus consumer group protocol behavior in Kafka 4.4 is understood.
- [ ] If using static membership, `group.instance.id` is unique and stable.
- [ ] `max.poll.records` and `max.poll.interval.ms` align with processing durations.
- [ ] Scale-down uses graceful shutdown and safe offset commits.
- [ ] Partition skew and downstream throttling have been tested.
- [ ] Ordering and `auto.offset.reset` have been evaluated prior to partition expansion.
- [ ] Metrics exist for assigned partitions, lag, processing rate, and rebalances.
- [ ] Action plan is defined for when consumers hit maximum yet lag keeps rising.

## 17. References

- [Apache Kafka 4.4 – KafkaConsumer Javadoc](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html)
- [Apache Kafka 4.4 – Consumer and Share Consumer Configs](https://kafka.apache.org/44/configuration/consumer-configs/)
- [Apache Kafka 4.4 – Consumer Rebalance Protocol](https://kafka.apache.org/44/operations/consumer-rebalance-protocol/)
- [Apache Kafka 4.4 – Group Configs](https://kafka.apache.org/44/configuration/group-configs/)
- [Apache Kafka 4.4 – Monitoring](https://kafka.apache.org/44/operations/monitoring/)
- [Spring Kafka – Listener Container Concurrency](https://docs.spring.io/spring-kafka/reference/kafka/receiving-messages/message-listener-container.html)

Effective consumer group scaling requires balancing partition count, consumer capacity, and downstream headroom. Scale on sustained lag backed by evidence of processing saturation, cap members by partitions, and preserve group stability with the right assignment strategy, cooldowns, and graceful shutdown procedures.
