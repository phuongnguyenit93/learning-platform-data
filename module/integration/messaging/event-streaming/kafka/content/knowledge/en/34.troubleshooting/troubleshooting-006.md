# NotEnoughReplicas and insufficient ISR

When a producer writes data with full acknowledgement mode, Kafka only accepts the record if the number of in-sync replicas satisfies the topic's safety threshold. If the replica count in the ISR drops below this threshold, the producer can receive `NotEnoughReplicas` or `NotEnoughReplicasAfterAppend`. This usually signals that the Kafka cluster has lost replicas, replicas are lagging behind, or durability settings do not match the number of active brokers.

This lesson belongs to the **Troubleshooting** chapter of the **KAFKA** module. It covers reading ISR state, distinguishing insufficient replicas from missing leaders, identifying broker and network causes, safely restoring replication, and configuring Java/Spring Kafka producers so applications react properly during cluster degradation.

After this lesson, learners can:

- Explain the relationship between replication factor, ISR, `acks`, and `min.insync.replicas`.
- Recognize when Kafka returns `NotEnoughReplicas` and `NotEnoughReplicasAfterAppend`.
- Use CLI tools and metrics to locate partitions with low ISR or out-of-sync replicas.
- Identify causes across brokers, disks, network, load, or configuration.
- Restore replicas and re-verify durability before returning the system to normal operation.
- Design producer retries, timeouts, and error handling without losing or duplicating business side effects.

## 1. What is ISR and why can it fall short?

A partition has one leader and zero or more follower replicas. Producers send records to the leader. Followers pull data from the leader via replication and update the partition log on their own brokers.

ISR (in-sync replicas) is the set of replicas keeping up with the leader well enough to be considered synchronized. This set includes the leader. ISR can change over time: a slow or disconnected follower can be removed from the ISR; once it catches up again, it can be re-added.

Example topic with replication factor 3:

| Replica | Broker | Status |
|---|---:|---|
| Leader | 1 | In ISR |
| Follower | 2 | In ISR |
| Follower | 3 | Out of ISR, catching up |

In this example, the ISR has 2 replicas even though the partition has 3 configured replicas. Kafka does not consider out-of-ISR followers eligible for `acks=all` write acknowledgements.

### Related configurations

| Config | Scope | Meaning |
|---|---|---|
| `replication.factor` | Topic | Number of replicas allocated per partition |
| `min.insync.replicas` | Topic or broker default | Minimum number of replicas required in ISR to accept `acks=all` writes |
| `acks` | Producer | Acknowledgement level requested by the producer from the broker |
| `enable.idempotence` | Producer | Prevents duplicate records from producer retries and preserves ordering under configuration constraints |
| `replica.lag.time.max.ms` | Broker | Duration a follower may fail to fetch or catch up with the leader before being removed from ISR |
| `unclean.leader.election.enable` | Broker | Whether to allow electing an out-of-ISR replica as leader when no ISR leader is available |

Replication factor is the configured replica count, whereas ISR is the currently synchronized replica count. These two numbers do not have to match.

### acks and min.insync.replicas

Producers can select acknowledgement levels:

- `acks=0`: producer does not wait for broker acknowledgement. The application has no reliable confirmation that the broker wrote the message.
- `acks=1`: leader acknowledges after writing to its local log. Followers may not have received the record when the producer receives acknowledgement.
- `acks=all` (or `acks=-1`): leader waits for replicas currently in the ISR to acknowledge via replication before returning success.

`min.insync.replicas` sets the minimum ISR count when producers use `acks=all`. This config does not enforce an equivalent guarantee for `acks=1` or `acks=0` producers.

Suppose a topic has replication factor 3 and `min.insync.replicas` 2:

- ISR has 3 replicas: `acks=all` writes are accepted.
- ISR has 2 replicas: writes are still accepted; both replicas in the ISR must participate in acknowledgement.
- ISR drops to 1 replica: `acks=all` writes are rejected because the minimum threshold is not met.

Thus, `min.insync.replicas` is a write durability guardrail. It neither creates extra replicas nor recovers failed followers.

### Two NotEnoughReplicas errors

Kafka distinguishes two scenarios:

| Error | Meaning | Interpretation |
|---|---|---|
| `NotEnoughReplicasException` | ISR count is below `min.insync.replicas` when the broker validates the write request | The record was rejected before appending under this validation check |
| `NotEnoughReplicasAfterAppendException` | The record was appended, but eligible ISR dropped below the threshold before acknowledgement completed | Do not treat this error response as definitive proof that the record does not exist on the leader |

For the after-append error, exercise caution with business-layer retries. The producer can receive an error even though the leader already wrote the record. If the application resends with a new event id or executes side effects before verifying, the system may create duplicate records or business transactions. Use an idempotent producer and stable event ids; consumers or target stores still need deduplication when required by contract.

## 2. Recognizing symptoms and isolating scope

Insufficient ISR issues typically surface at the producer first:

- Producer returns `NotEnoughReplicasException` or `NotEnoughReplicasAfterAppendException`.
- Spring Kafka wraps producer errors in `KafkaProducerException` or a send exception corresponding to the library version.
- Send success rate drops, retries climb, and send wait times lengthen.
- Consumers may slow down because producers can no longer write new data; rising consumer lag may be a symptom, not necessarily the cause.
- `UnderMinIsrPartitionCount` increases or ISR shrinks appear repeatedly.

Distinguishing from similar errors:

| Symptom | What to check |
|---|---|
| `NotEnoughReplicas` | ISR is smaller than `min.insync.replicas` |
| `NotEnoughReplicasAfterAppend` | ISR dropped below threshold after the record was appended |
| `NotLeaderOrFollower` | Producer or client sent request to a broker that is no longer a valid leader or not a replica of the partition |
| `LeaderNotAvailable` | Partition currently has no available leader |
| `TimeoutException` | May be caused by broker, network, request queue, or slow replication; cross-check logs and metrics for root cause |

`NotEnoughReplicas` is a write-side error. If consumers report read errors or high lag, inspect leader state, fetches, rebalances, and processing speed separately; do not conclude consumers caused insufficient ISR solely from lag.

## 3. Step-by-step diagnostic workflow

### Step 1: Identify affected topics and partitions

From application logs, extract the topic, partition, error timestamp, and root exception. If the producer writes to multiple topics, group errors by topic and partition to determine whether the issue is localized to one partition, one broker, or cluster-wide.

Describe the topic:

    kafka-topics.sh \
      --bootstrap-server kafka-1:9092 \
      --describe \
      --topic orders

Output shows leader, replicas, and ISR per partition. Example:

    Topic: orders  Partition: 4  Leader: 1
    Replicas: 1,2,3  Isr: 1,2

This partition has replication factor 3 but only 2 replicas in the ISR. If `min.insync.replicas` is 2, writes can still succeed. If one more follower leaves the ISR, `acks=all` writes will be rejected.

If leader shows `-1` or the partition has no leader, treat it as a leader/offline partition incident first. Causes and recovery procedures differ from when a leader is active yet ISR is insufficient.

### Step 2: Read effective topic configuration

Check topic configuration, especially `min.insync.replicas`:

    kafka-configs.sh \
      --bootstrap-server kafka-1:9092 \
      --entity-type topics \
      --entity-name orders \
      --describe

If the topic has no override, the effective value may come from the broker default. Check applied broker configs via admin tools and cluster deployment configs. Do not infer effective values solely from one broker's config file; brokers may have differing or dynamic configs.

Compare three facts:

1. Topic replication factor.
2. Current replica count in the failing partition's ISR.
3. Effective `min.insync.replicas` at the time of the error.

If `min.insync.replicas` exceeds the replication factor, the topic can never satisfy `acks=all` writes. If min ISR equals the replication factor, a single replica leaving ISR blocks writes. Confirm whether this is an intentional durability requirement or an overly strict setting relative to operational capacity.

### Step 3: Inspect brokers holding out-of-ISR replicas

Compare the `Replicas` list with `Isr` to identify brokers whose followers are lagging. Check:

- Is the broker running and still connected to the cluster?
- Do broker logs show disk errors, offline log directories, permission issues, or I/O errors?
- Is disk space sufficient; is any partition near full or mounted read-only?
- Is the network between leader and follower experiencing packet loss, high latency, or bandwidth limits?
- Are CPU, garbage collection, page cache, or request loads preventing the broker from fetching in time?
- Do logs show auth, TLS, DNS, or inter-broker connection errors?

If a broker is stopped, restore the process and confirm it rejoins the cluster. If the broker is running yet followers cannot catch up, inspect replication/fetcher logs and resources on both leader and follower. An overloaded leader can also slow follower fetches.

### Step 4: Inspect metrics and trends

Monitor common broker metrics:

| Metric | What to watch for |
|---|---|
| `UnderReplicatedPartitions` | Partitions with lagging or out-of-sync replicas |
| `UnderMinIsrPartitionCount` | Partitions with ISR below `min.insync.replicas` |
| `IsrShrinksPerSec` | Continuous ISR shrinks suggest slow or disconnected followers |
| `IsrExpandsPerSec` | Replicas catching up and rejoining ISR |
| `OfflinePartitionsCount` | Partitions with no available leader |
| `RequestHandlerAvgIdlePercent` | Broker may lack request-handling capacity if idle stays low |
| `NetworkProcessorAvgIdlePercent` | Network processor may be overloaded if idle stays low |

Metrics should be viewed per broker, per topic/partition if supported, and over time. A brief ISR shrink followed by expand can be transient oscillation; persistent ISR shrinks on the same broker usually point to ongoing resource or connectivity failures.

Exact metric names and how they are exposed may vary across Kafka versions or monitoring stacks. Check your deployed JMX MBeans and dashboards instead of assuming all releases share identical metric names.

### Step 5: Check metadata quorum if using KRaft

In KRaft, the controller quorum manages metadata and cluster state; partition ISR is data replication state across brokers. These are two distinct layers.

If brokers lose connectivity to the controller or the metadata quorum is unstable, metadata operations and leader coordination can be impacted. Inspect controller quorum health alongside broker logs. Do not treat a healthy controller quorum as proof that all partitions have sufficient ISR; conversely, do not treat one partition lacking ISR as proof the KRaft quorum failed.

## 4. Common causes and remediation

| Cause | Symptoms | Remediation |
|---|---|---|
| Broker stopped or restarting repeatedly | Replicas on that broker leave ISR; multiple partitions affected | Restore broker, inspect logs and restart cause |
| Full disk or slow I/O | Log directory errors, slow fetches, multiple replicas on same disk affected | Free or expand disk space per ops procedure; replace failing hardware |
| Unstable broker network | Repeated ISR shrink/expand, connection errors or fetch timeouts | Check DNS, routing, firewalls, packet loss, bandwidth, and latency |
| Overloaded leader | Multiple followers of the same leader lag, request latency rises | Reduce load, add capacity, rebalance partitions if needed |
| Overloaded follower | Only replicas on one broker lag across many partitions | Investigate CPU, GC, disk, network, and partition count on that broker |
| Long-running reassignment | New replicas have not caught up, ISR short during move | Monitor reassignment, ensure destination brokers have sufficient resources and network |
| Min ISR set too high | Stable ISR is lower than configured threshold | Adjust threshold after evaluating durability needs and risk |
| Low replication factor | Few copies; losing one broker affects many partitions | Plan replication factor increase and spread replicas across brokers/racks |

Do not lower `min.insync.replicas` immediately upon seeing errors. Changing it can allow writes to proceed while reducing data protection. Before adjusting, evaluate remaining replica count, replication factor, data criticality, and tolerance for data loss risk.

### Recovering followers

Once the broker and resources stabilize:

1. Confirm the broker joins the cluster and replica log directories are online.
2. Check the current leader and the follower needing to catch up.
3. Watch replication/fetcher logs to confirm the follower is pulling data.
4. Monitor ISR shrink/expand and topic descriptions until the follower rejoins ISR.
5. Verify `UnderReplicatedPartitions` and `UnderMinIsrPartitionCount` drop to expected levels.
6. Send a controlled test message and confirm the producer succeeds with expected `acks`.

If replicas must be moved, use a planned partition reassignment procedure. Evaluate disk space, rack awareness, network load, and sync progress before moving to the next step. Never manually delete replica log directories to force Kafka to rebuild data; that can destroy copies needed for recovery.

### When to change min.insync.replicas?

Only consider lowering the threshold when the organization explicitly accepts reducing acknowledging replica count. For example, replication factor 3 and min ISR 2 typically allow writes to continue when one replica leaves ISR. Lowering min ISR to 1 allows writes when only the leader remains in ISR, meaning the producer gets acknowledgement without any synchronized follower copy participating.

If you decide to change it, do so in a controlled way:

- Record the current value and rationale for change.
- Scope the change to the specific affected topics; avoid changing cluster-wide defaults if only one topic is impacted.
- Confirm producers still use `acks=all` if the intent is to rely on the min ISR threshold.
- Monitor ISR count, replica recovery, and producer errors.
- Restore the original threshold once the root cause is resolved if lowering it was temporary.

Do not enable unclean leader election merely to restore a partition leader faster. Electing an out-of-ISR replica can lose previously acknowledged records. Use it only when recovery policy explicitly accepts trading durability for availability and operators understand the consequences.

## 5. Java and Spring Kafka producer configuration

For critical data, a common configuration is replication factor 3, `min.insync.replicas` 2, and producer `acks=all`. This allows writes when at least two replicas are in the ISR and rejects writes when ISR drops to one.

Example topic creation:

    kafka-topics.sh \
      --bootstrap-server kafka-1:9092 \
      --create \
      --topic orders \
      --partitions 12 \
      --replication-factor 3 \
      --config min.insync.replicas=2

For existing topics, check current config before updating. Topic configs can be altered using `kafka-configs`:

    kafka-configs.sh \
      --bootstrap-server kafka-1:9092 \
      --entity-type topics \
      --entity-name orders \
      --alter \
      --add-config min.insync.replicas=2

This is an example config; choose partition count, replication factor, and min ISR based on broker count, throughput needs, rack layout, and actual recovery goals.

### Java Producer

    Properties props = new Properties();
    props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, bootstrapServers);
    props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName());
    props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName());
    props.put(ProducerConfig.ACKS_CONFIG, "all");
    props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true);
    props.put(ProducerConfig.DELIVERY_TIMEOUT_MS_CONFIG, 120000);
    props.put(ProducerConfig.REQUEST_TIMEOUT_MS_CONFIG, 30000);

    KafkaProducer<String, String> producer = new KafkaProducer<>(props);

Idempotence helps the producer handle retries more safely within a producer session and Kafka-supported config constraints. It does not replace business idempotency, does not prevent duplicates if the application creates a brand-new event to resend after a process restart, and does not turn a Kafka write plus a database update into a distributed transaction.

Choose `delivery.timeout.ms` and `request.timeout.ms` based on latency, retry duration, and application SLAs. Too short a timeout can cause producer errors while brokers are recovering; too long delays error propagation and holds requests longer. Do not blindly raise timeouts when the root cause is lost replicas or brokers lacking ISR.

### Spring Kafka

In Spring Boot, producer configs can be declared in `application.yml`:

    spring:
      kafka:
        producer:
          acks: all
          properties:
            enable.idempotence: true
            delivery.timeout.ms: 120000
            request.timeout.ms: 30000

When sending with `KafkaTemplate`, handle errors from the future or callback. Do not merely log and ignore the send result:

    kafkaTemplate.send("orders", orderId, event)
        .whenComplete((result, error) -> {
            if (error != null) {
                // Record topic, key, eventId, and root cause.
                // Route to controlled retry or notify caller.
                handleSendFailure(event, error);
                return;
            }

            // Optionally record partition and offset for tracing.
            RecordMetadata metadata = result.getRecordMetadata();
            recordPublishSuccess(event.eventId(),
                    metadata.partition(), metadata.offset());
        });

Return types and callback APIs can vary across Spring Kafka versions; what matters is observing asynchronous completion and never treating a `send()` call as proof the broker acknowledged the message.

### Application-level retries

Never retry indefinitely in a tight loop. Use bounded retries with exponential backoff and jitter to avoid many producers slamming a recovering cluster simultaneously. Once retries are exhausted, route failures to an appropriate mechanism such as an outbox, dedicated retry queue, or pending state.

For after-append errors, the write outcome may be ambiguous from the application's perspective. Reuse the same event id across attempts and design consumers/target storage to deduplicate. If using a transactional producer, distinguish retriable errors, errors requiring transaction re-initialization, and fatal errors requiring stopping the stream; follow the client's transaction state rules.

## 6. Incident response runbook

When `NotEnoughReplicas` or `UnderMinIsrPartitionCount` alerts trigger, follow this sequence:

1. **Isolate:** extract topic, partition, leader, replicas, ISR, and failure timestamp from producer logs.
2. **Read config:** confirm replication factor, effective `min.insync.replicas`, and producer `acks`.
3. **Identify failing broker:** inspect brokers holding out-of-ISR replicas, checking logs, disk space, I/O, CPU, and network.
4. **Classify:** determine whether the partition still has a leader or is offline; inspect KRaft quorum separately if the cluster has metadata issues.
5. **Fix root cause:** stabilize the broker, resources, or connectivity; watch followers catch up and rejoin ISR.
6. **Verify:** confirm ISR meets the threshold, under-min-ISR metrics drop, test producer sends succeed, and consumers keep progressing.
7. **Close incident:** document timestamps, affected partitions, root cause, config changes, and preventive actions.

During an active incident, avoid simultaneously changing replication factor, min ISR, leader election, and reassignment. Changing too many variables at once obscures root causes and increases data loss risk.

## 7. Practice scenarios

Suppose topic `orders` has replication factor 3 and `min.insync.replicas` 2, and producers use `acks=all`.

**Scenario A: one follower stops.** ISR drops from 3 to 2. Producers can still write because ISR meets the threshold. The system must alert because redundancy has shrunk; if one more replica leaves ISR, writes will be rejected.

**Scenario B: two followers are out of ISR.** Only the leader remains in ISR. Producers receive `NotEnoughReplicasException` when the broker checks write preconditions. Restore the brokers/followers and wait for them to catch up before declaring the incident resolved.

**Scenario C: ISR drops mid-write.** The broker may return `NotEnoughReplicasAfterAppendException`. Investigate partition state at the exact write timestamp; when retrying at the business level, reuse a stable event id because the record may already be appended on the leader.

**Scenario D: partition has no leader.** Producers typically receive leader or related metadata errors. Check which replicas can be elected leader per election policy and broker state. Do not handle this merely by lowering `min.insync.replicas`, as min ISR does not create a leader.

## 8. Prevention checklist

- [ ] Replication factor matches broker count and data durability requirements.
- [ ] `min.insync.replicas` does not exceed replication factor and has clear operational intent.
- [ ] Producers of critical data use `acks=all`.
- [ ] Idempotence is enabled and compatible with the Kafka client version in use.
- [ ] Brokers have sufficient disk space, CPU, network, and I/O for replication.
- [ ] Replicas are spread across racks or failure zones per cluster design.
- [ ] Alerts exist for `UnderReplicatedPartitions`, `UnderMinIsrPartitionCount`, ISR shrinks, and offline partitions.
- [ ] Broker and producer logs include topic, partition, broker id, and event id for investigation.
- [ ] Retries are bounded with backoff and business-layer deduplication.
- [ ] Runbooks distinguish insufficient ISR, missing leader, and metadata quorum errors.
- [ ] Reassignment and broker recovery procedures have been rehearsed.

By understanding the relationship between ISR and `min.insync.replicas`, operations teams can pinpoint why Kafka rejects writes, choose the right recovery path, and preserve data durability goals. The objective is not merely making producer errors vanish, but bringing replicas back into sync and proving the cluster satisfies its configured acknowledgement policy.
