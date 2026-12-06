# Testing Broker Failures with acks and min.insync.replicas Configurations

In Kafka, a producer can receive acknowledgement after the leader writes a record, or wait for all replicas currently in the ISR to acknowledge. The acknowledgement level is controlled by `acks`; the minimum number of replicas required when the producer requests full acknowledgement is controlled by `min.insync.replicas`. Combining these two settings determines whether the write path favors availability or data durability when brokers fail.

This hands-on lab sets up a topic with three replicas, sends data while the cluster is healthy, stops a follower broker, observes the ISR shrink, and tests writes with both `acks=all` and `acks=1`. Afterward, it adjusts the `min.insync.replicas` threshold to show why `replication.factor=3` with `min.insync.replicas=2` typically allows writes to continue when one replica is lost.

## 1. Objectives and Expected Outcomes

After completing this lab, you will be able to:

- Create a topic with replication factor 3 and inspect its leader, replicas, and ISR.
- Explain `acks=0`, `acks=1`, and `acks=all` from the producer's perspective.
- Demonstrate that `min.insync.replicas` is enforced on write requests using `acks=all`.
- Simulate stopping a follower broker and observe the ISR shrink from three to two.
- Compare write outcomes when `min.insync.replicas=3` versus when it is set to 2.
- Recover the broker, confirm the replica rejoins the ISR, and verify the written data.

Expected results in the main scenario:

| Cluster state | `min.insync.replicas` | Producer `acks=all` | Producer `acks=1` |
| --- | ---: | --- | --- |
| All three replicas in ISR | 3 | Succeeds | Succeeds |
| One follower stopped, ISR drops to 2 | 3 | Rejected because ISR is below threshold | Can succeed because the leader recorded the write |
| One follower stopped, ISR drops to 2 | 2 | Succeeds after the two replicas in ISR acknowledge | Succeeds |

This lab runs in a test environment. Do not stop brokers or alter ISR thresholds on a production cluster to reproduce this exercise.

## 2. Understanding the Configurations Before Practicing

### 2.1. Producer `acks`

| Value | What the producer waits for | Risks and usage |
| --- | --- | --- |
| `0` | Does not wait for broker acknowledgement. The producer has no reliable confirmation that the broker wrote the record. | Low latency, but data can be lost without the producer knowing; unsuitable when delivery guarantees are required. |
| `1` | Waits for the leader to write the record to its local log and acknowledge. | If the leader fails before followers replicate the record, the record can be lost when a new leader is elected. |
| `all` or `-1` | Waits for all replicas currently in the ISR to acknowledge the record. | Increases data durability; writes can fail if ISR falls below `min.insync.replicas`. |

`acks=all` does not mean waiting for every replica declared in the replication factor regardless of state. It waits for the replicas currently in the ISR. A replica that has dropped out of the ISR does not participate in the acknowledgement condition at that moment.

### 2.2. `min.insync.replicas`

`min.insync.replicas` sets the minimum number of replicas that must be in the ISR for the broker to accept a write using `acks=all`. If the ISR falls below this threshold, the broker rejects the write. This setting does not force producers to use `acks=all`; with `acks=1`, the leader can still acknowledge even if the ISR is below the threshold.

A common pairing is replication factor 3 with `min.insync.replicas=2`. When one replica stops, the remaining two replicas can still form an ISR meeting the threshold so writes with `acks=all` continue. If the remaining replicas cannot meet the threshold, writes are rejected to protect the chosen durability guarantee.

### 2.3. Idempotence and Retries

An idempotent producer requires `acks=all`, retries greater than 0, and `max.in.flight.requests.per.connection` within the limit Kafka supports for idempotence (at most 5). Modern Kafka clients automatically configure compatible defaults when idempotence is enabled unless the application overrides them with conflicting values.

In the `acks=1` comparison, the example disables idempotence because `acks=1` is incompatible with idempotence. That is an experimental producer solely for observing acknowledgement differences, not a recommended configuration for critical data streams.

## 3. Environment Setup

### 3.1. Prerequisites

- A test Kafka cluster with at least three brokers.
- Ability to create a test topic with replication factor 3.
- Permissions to create topics, inspect topic configs, and view partition metadata.
- Permissions to stop and start a broker in the lab environment.
- Kafka CLI compatible with the cluster version, plus Java and the Kafka client library.

If the cluster uses KRaft with three combined broker/controller nodes, stop only one node in this lab. The remaining two controllers still maintain the 2/3 quorum majority. Do not stop two nodes simultaneously in this lab because the controller quorum can lose majority, making replication and recovery observation more complex.

A single standalone Kafka container or the default Testcontainers `KafkaContainer` is not enough to practice replication factor 3. Use a three-broker cluster or the provided lab environment. In the commands below, replace `localhost:9092` with your cluster's bootstrap servers and adjust service/container names to match your environment.

Set variables used in examples:

```bash
export BOOTSTRAP_SERVERS=localhost:9092
export TOPIC=acks-min-isr-lab
```

In PowerShell you can use:

```powershell
$env:BOOTSTRAP_SERVERS = "localhost:9092"
$env:TOPIC = "acks-min-isr-lab"
```

The CLI commands below use `localhost:9092` and `acks-min-isr-lab` directly for easy copy-pasting. If the cluster requires TLS or SASL, add `--command-config` pointing to the appropriate client configuration file for admin and consumer commands.

### 3.2. Verify the Cluster Has Enough Brokers

```bash
kafka-broker-api-versions.sh --bootstrap-server localhost:9092
```

This command displays reachable brokers. Verify there are three distinct broker IDs and all three are active before creating the topic. If using KRaft, you can inspect metadata quorum status:

```bash
kafka-metadata-quorum.sh --bootstrap-server localhost:9092 describe --status
```

Note down each broker ID along with its corresponding address and service/container name. Do not infer broker IDs from container order.

## 4. Create a Three-Replica Topic

Create a topic with one partition and three replicas. Set `min.insync.replicas=3` so you can clearly observe the impact when one replica leaves the ISR:

```bash
kafka-topics.sh --bootstrap-server localhost:9092 \
  --create \
  --topic acks-min-isr-lab \
  --partitions 1 \
  --replication-factor 3 \
  --config min.insync.replicas=3
```

Inspect replica distribution:

```bash
kafka-topics.sh --bootstrap-server localhost:9092 \
  --describe \
  --topic acks-min-isr-lab
```

Example output when the cluster is healthy:

```text
Topic: acks-min-isr-lab  Partition: 0  Leader: 1
Replicas: 1,2,3  Isr: 1,2,3
```

Actual output may have different broker IDs. Record the leader broker and the two followers. In this lab, only stop one follower so the leader remains active and the controller quorum maintains majority.

If the topic already exists, the `--create` command will report an error. Use a new topic or inspect the existing topic before proceeding; do not delete topics containing data that needs to be kept.

## 5. Create a Java Producer to Test `acks`

The following code uses the Kafka Java client to send a record and wait for the result. With `acks=all`, idempotence is enabled; with `acks=1`, idempotence is disabled so the configuration is valid.

```java
import java.util.Properties;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.producer.RecordMetadata;
import org.apache.kafka.common.serialization.StringSerializer;

public final class AcksLabProducer {
    private static final String TOPIC = "acks-min-isr-lab";
    private static final String BOOTSTRAP = "localhost:9092";

    public static void send(String acks, String messageId) throws Exception {
        boolean idempotence = "all".equals(acks);

        Properties props = new Properties();
        props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, BOOTSTRAP);
        props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName());
        props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName());
        props.put(ProducerConfig.ACKS_CONFIG, acks);
        props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG,
            Boolean.toString(idempotence));
        props.put(ProducerConfig.REQUEST_TIMEOUT_MS_CONFIG, 3_000);
        props.put(ProducerConfig.DELIVERY_TIMEOUT_MS_CONFIG, 15_000);

        if (idempotence) {
            props.put(ProducerConfig.RETRIES_CONFIG, Integer.MAX_VALUE);
            props.put(ProducerConfig.MAX_IN_FLIGHT_REQUESTS_PER_CONNECTION, 5);
        } else {
            props.put(ProducerConfig.RETRIES_CONFIG, 0);
        }

        try (KafkaProducer<String, String> producer = new KafkaProducer<>(props)) {
            ProducerRecord<String, String> record = new ProducerRecord<>(
                TOPIC,
                messageId,
                "event-" + messageId
            );

            try {
                RecordMetadata metadata = producer.send(record)
                    .get(20, TimeUnit.SECONDS);
                System.out.printf(
                    "ACK OK: topic=%s partition=%d offset=%d acks=%s%n",
                    metadata.topic(), metadata.partition(), metadata.offset(), acks
                );
            } catch (ExecutionException ex) {
                Throwable cause = ex.getCause() == null ? ex : ex.getCause();
                System.err.printf(
                    "ACK FAILED: acks=%s cause=%s message=%s%n",
                    acks,
                    cause.getClass().getSimpleName(),
                    cause.getMessage()
                );
                throw ex;
            }
        }
    }
}
```

`delivery.timeout.ms` bounds the total time the client attempts to deliver a record, including waiting for acknowledgement and retries. When the broker cannot satisfy `min.insync.replicas`, the final error may be wrapped or terminate as a timeout after retries. Inspect the cause chain and broker logs; the exact exception name observed may depend on when the ISR changed and the Kafka version.

Run `AcksLabProducer.send("all", "baseline-001")` while all three replicas are in the ISR. Then run `AcksLabProducer.send("1", "baseline-002")`. Both sends should succeed in the healthy state. Record the returned partition and offset.

In Spring Boot, an equivalent producer configuration for regular flows can be declared as:

```yaml
spring:
  kafka:
    producer:
      acks: all
      properties:
        enable.idempotence: true
        max.in.flight.requests.per.connection: 5
```

`min.insync.replicas` is a broker/topic configuration, not a producer property. Set it using Kafka CLI, AdminClient, or topic management workflows.

## 6. Experiment A — Stop a Follower When Min ISR Equals 3

### Step 1: Identify the Follower to Stop

Run the describe command again:

```bash
kafka-topics.sh --bootstrap-server localhost:9092 \
  --describe --topic acks-min-isr-lab
```

From the `Replicas` list, identify a broker acting as a follower (a broker whose ID differs from `Leader`). Note down that follower's container/service name. Do not stop the leader in the first experiment.

### Step 2: Stop Exactly One Follower

For example, with Docker Compose, if the follower is service `broker-2`:

```bash
docker compose stop broker-2
```

If your environment uses container names directly:

```bash
docker stop kafka-broker-2
```

Replace the name with the actual follower identified in the previous step. Do not run both commands if they refer to two different brokers.

### Step 3: Wait for ISR to Shrink to Two

Run the following command repeatedly until the follower leaves the ISR:

```bash
kafka-topics.sh --bootstrap-server localhost:9092 \
  --describe --topic acks-min-isr-lab
```

Example:

```text
Topic: acks-min-isr-lab  Partition: 0  Leader: 1
Replicas: 1,2,3  Isr: 1,3
```

The leader is still running, but the ISR now contains only two replicas while `min.insync.replicas=3`. Wait until the ISR state reflects the stopped broker; do not rely on a fixed sleep duration to assume the broker has left the ISR.

### Step 4: Send with `acks=all`

Run:

```java
AcksLabProducer.send("all", "min-isr-3-all-001");
```

The expected result is that the write fails because the number of replicas in the ISR is less than 3. The broker may return `NOT_ENOUGH_REPLICAS`; if the producer retries until `delivery.timeout.ms` expires, the application may see a timeout with a related cause. Record the exception, send duration, and broker logs.

Point to confirm: the producer did not receive a successful acknowledgement. Do not equate a failed send with certainty that no record was written in every failure scenario; when handling errors after a timeout, applications need idempotency or status checks using an event ID before resending.

### Step 5: Send with `acks=1`

Run:

```java
AcksLabProducer.send("1", "min-isr-3-leader-ack-001");
```

The expected result is that the leader can acknowledge the write even though the ISR is below `min.insync.replicas=3`. This is the core distinction: `min.insync.replicas` protects writes using `acks=all`; it does not force `acks=1` to wait for followers.

A record acknowledged with `acks=1` risks being lost if the leader fails before followers replicate the record. This lab only observes acknowledgement while the leader remains alive; there is no need to intentionally induce an extra failure to cause data loss.

## 7. Experiment B — Min ISR of 2 Allows Writes When One Replica Is Lost

Restore the follower before changing the configuration:

In the commands below, replace `broker-2` or `kafka-broker-2` with the exact follower service/container you stopped in Experiment A.

```bash
docker compose start broker-2
```

Or using the container name:

```bash
docker start kafka-broker-2
```

Wait until `Isr` contains all three brokers again. Then alter the topic configuration to 2:

```bash
kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type topics \
  --entity-name acks-min-isr-lab \
  --alter \
  --add-config min.insync.replicas=2
```

Verify the configuration:

```bash
kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type topics \
  --entity-name acks-min-isr-lab \
  --describe
```

Stop the same follower again as in Experiment A, wait for the ISR to drop to two, and then send:

```java
AcksLabProducer.send("all", "min-isr-2-all-001");
```

This time the write should succeed after the two replicas in the ISR acknowledge. This is the common pattern with replication factor 3 and `min.insync.replicas=2`: the cluster can continue accepting writes when one replica is lost, while still requiring both the leader and at least one follower to acknowledge.

Restore the follower and wait for the ISR to return to three before ending the lab.

## 8. Re-read Data and Cross-Check Results

Read the sent records:

```bash
kafka-console-consumer.sh --bootstrap-server localhost:9092 \
  --topic acks-min-isr-lab \
  --from-beginning \
  --property print.key=true \
  --property key.separator=:
```

The consumer runs continuously; press `Ctrl+C` after observing the records to compare.

Check for the keys `baseline-001`, `baseline-002`, `min-isr-3-leader-ack-001`, and `min-isr-2-all-001`. The key from the rejected `acks=all` attempt in Experiment A typically will not appear, but always verify actual data before concluding because timeouts can happen after the broker appends a record while the client fails to receive the acknowledgement.

Record the results in the table:

| Attempt | ISR | Min ISR | Acks | Outcome | Offset if succeeded |
| --- | ---: | ---: | --- | --- | --- |
| Baseline | 3 | 3 | all |  |  |
| Baseline | 3 | 3 | 1 |  |  |
| One follower stopped | 2 | 3 | all |  |  |
| One follower stopped | 2 | 3 | 1 |  |  |
| One follower stopped | 2 | 2 | all |  |  |

## 9. Observing Brokers and Producers During Failure

While the follower is stopped, observe:

- The partition's `Isr` and current leader via `kafka-topics.sh --describe`.
- Counts of offline partitions and under-replicated partitions.
- ISR shrink/expand rate and replica lag on brokers.
- Producer request latency, retry rate, error rate, and delivery timeouts.
- Broker logs when receiving Produce requests, especially errors about insufficient replicas in the ISR.

Useful broker metrics include `UnderReplicatedPartitions`, `OfflinePartitionsCount`, `IsrShrinksPerSec`, and `IsrExpandsPerSec`. Exact metric names and export formats depend on version, JMX reporter, and monitoring system. Read metrics alongside logs and partition states; a single number alone is not sufficient to pinpoint the root cause.

If the ISR does not recover after restarting the broker, inspect broker logs, inter-broker connectivity, log directories, replica states, and catch-up progress against the leader. Do not lower `min.insync.replicas` or enable unclean leader election solely to silence alerts. First determine why the replica cannot synchronize.

## 10. Clean Up and Restore Lab State

1. Ensure all brokers have been started.
2. Wait until the topic has all three replicas in the ISR.
3. Reset `min.insync.replicas=2` if keeping the topic for subsequent labs, or delete the lab topic after confirming no data needs to be retained.
4. Verify no containers remain unexpectedly stopped.

Reset the topic config to 2:

```bash
kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type topics \
  --entity-name acks-min-isr-lab \
  --alter \
  --add-config min.insync.replicas=2
```

If you need to delete the test topic:

```bash
kafka-topics.sh --bootstrap-server localhost:9092 \
  --delete --topic acks-min-isr-lab
```

Delete only the topic created by this lab. Do not run the delete command if the topic is shared or contains other data.

## 11. Analyzing Common Failure Scenarios

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Cannot create topic with replication factor 3 | Cluster has fewer than three brokers or brokers are not ready | Check broker API versions and cluster metadata. |
| ISR does not shrink immediately when stopping a broker | Broker has not exceeded replica lag detection threshold or another connectivity issue exists | Watch describe output and logs until state stabilizes. |
| `acks=all` still succeeds when a follower stops | Min ISR is 2 or lower; remaining ISR still satisfies the threshold | Read effective topic config and count brokers in ISR. |
| `acks=all` fails despite expected replica count | Replica is not actually in ISR, topic override differs from expectation, or another broker error occurred | Inspect `Isr`, leader, topic config, and broker logs. |
| `acks=1` fails | Leader unavailable, metadata/network error, or request rejected for another reason | Check leader election, connectivity, and root exception. |
| Producer receives timeout instead of `NotEnoughReplicasException` | Client retried a retriable error until delivery timeout elapsed | Inspect cause chain, broker logs, and delivery timeout config. |
| Idempotent producer fails to start with `acks=1` | Idempotence requires `acks=all` | Re-enable `acks=all` or disable idempotence for the experimental producer. |
| Broker started but ISR does not recover | Replica cannot catch up, log directory error, or inter-broker networking issue | Check broker logs, replica lag, disk, and network. |

## 12. Extended Exercises

**Exercise 1 — Test `min.insync.replicas=2`:** Keep replication factor 3, stop one follower, and demonstrate that `acks=all` still succeeds when ISR has two replicas. Explain why the result differs from min ISR equal to 3.

**Exercise 2 — Simulate leader failure:** Restore all three brokers, identify the leader, then stop the leader in the lab environment. Observe new leader election, producer retry duration, and write outcome with `acks=all`. Do not stop an additional broker when the cluster uses three combined controllers.

**Exercise 3 — Compare `acks=0`:** Send several records with `acks=0` and note that the producer lacks reliable acknowledgement metadata. Explain why the return of the send call cannot be used as proof that the broker wrote the data.

**Exercise 4 — Inspect idempotence:** Send repeatedly with `acks=all`, idempotence enabled, and retries during a follower restart. Check event IDs in the topic to inspect application-level duplicates; distinguish producer idempotence from downstream business idempotency.

**Exercise 5 — Design a production configuration:** Propose replication factor, min ISR, acks, retries, delivery timeout, and metric alerts for an orders topic. Explain the minimum remaining replicas when one broker or one failure zone goes down.

## 13. Completion Checklist

- [ ] Cluster has three brokers and topic has replication factor 3.
- [ ] Confirmed initial state has three replicas in the ISR.
- [ ] Baseline producer writes with `acks=all` and `acks=1` both succeeded.
- [ ] Stopped exactly one follower and observed ISR shrink to two.
- [ ] With min ISR set to 3, observed `acks=all` fail while `acks=1` could succeed.
- [ ] Restored the follower, set min ISR to 2, and observed `acks=all` succeed when ISR had two replicas.
- [ ] Restarted the broker and confirmed ISR returned to three.
- [ ] Re-read data, cross-checked keys/offsets, and recorded exceptions.
- [ ] Explained the durability risk of `acks=1` and the role of idempotence.

## 14. Completion Criteria

Learners complete this lab when they can independently create a three-replica topic, simulate stopping a follower, observe the ISR, and accurately predict write outcomes for each `acks`/`min.insync.replicas` pair. Learners must also recover the broker, verify the data, and explain how to choose replication factor, min ISR, and acknowledgements to balance write availability against data durability.
