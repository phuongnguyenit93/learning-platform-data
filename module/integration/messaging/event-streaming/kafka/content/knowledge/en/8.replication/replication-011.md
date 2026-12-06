# Testing broker failures to verify availability and durability

Replication allows Kafka to maintain copies of partitions across multiple brokers. When a broker fails, remaining synchronized replicas (ISR) can continue serving data and an eligible replica can be elected as the new leader. However, availability and durability depend on the replication factor, the number of replicas currently in the ISR, producer `acks`, `min.insync.replicas`, and leader election policy.

This lab sets up a topic with a replication factor of three, requiring at least two in-sync replicas for writes, and then stops follower and leader brokers one by one to observe how producers, consumers, and the controller behave. Learners inspect ISR before and after failures, measure outage duration, verify data after broker recovery, and analyze multi-replica loss scenarios.

The goal is to understand what is protected when one broker fails, when Kafka keeps accepting writes, when writes are rejected to protect durability, and why a test must separate broker data-plane failures from KRaft metadata quorum failures. Node-stopping actions must be executed only in a lab cluster containing test data.

## 1. Test topology and prerequisites

Use a Kafka cluster with at least three brokers. Each partition of the test topic will have three replicas, one on each distinct broker. To test broker data-plane impact in isolation, use three dedicated KRaft controllers alongside three brokers. That allows stopping two data brokers while keeping controller quorum majority intact.

If your lab uses three combined nodes (each node acting as both broker and controller), stopping one node still tests basic failover because the two remaining controller voters retain majority. Stopping two combined nodes causes the controller quorum to lose majority as well; observed behavior then reflects both control-plane and data-plane outages and cannot be attributed solely to broker replication. Document which topology you use in your lab report.

```mermaid
flowchart TB
    subgraph Controllers[KRaft controller quorum - 3 dedicated voters]
      C1[Controller 1]
      C2[Controller 2]
      C3[Controller 3]
      C1 <--> C2
      C2 <--> C3
      C1 <--> C3
    end
    subgraph Brokers[Kafka brokers - replication factor 3]
      B1[Broker 1]
      B2[Broker 2]
      B3[Broker 3]
    end
    C1 --> B1
    C2 --> B2
    C3 --> B3
    P[Producer] --> B1
    U[Consumer] --> B2
```

Prerequisites:

- A running KRaft Kafka cluster with three brokers and three controller voters (dedicated if testing loss of two brokers without losing controller quorum).
- Kafka CLI matching or compatible with the cluster version.
- A producer application and a consumer application or console tools.
- Permissions to stop/start containers or services in the lab environment.
- A dedicated topic for testing—never use a business topic.

Confirm all brokers and partitions are healthy before starting. With a single-broker lab, replication factor three cannot be verified. With only two brokers, three independent replicas cannot be placed.

## 2. Creating a topic with replication factor three

Create topic `broker-failure-lab` with six partitions, replication factor three, `min.insync.replicas=2`, and unclean leader election disabled on the topic:

```bash
kafka-topics.sh \
  --bootstrap-server broker-1:9092 \
  --create \
  --topic broker-failure-lab \
  --partitions 6 \
  --replication-factor 3 \
  --config min.insync.replicas=2 \
  --config unclean.leader.election.enable=false \
  --config cleanup.policy=delete \
  --config retention.ms=604800000
```

Six partitions allow observing multiple leaders and replica placements. With three brokers, each partition has one leader and two followers; Kafka distributes leaders across brokers per assignment state. Seven days of `retention.ms` suffices for a short lab, and `cleanup.policy=delete` preserves record history during testing.

Check leader, replicas, and ISR:

```bash
kafka-topics.sh \
  --bootstrap-server broker-1:9092 \
  --describe \
  --topic broker-failure-lab
```

An illustrative partition line looks like:

```text
Topic: broker-failure-lab  Partition: 0  Leader: 1  Replicas: 1,2,3  Isr: 1,2,3
```

IDs are illustrative. Record actual output for all partitions, especially which broker leads each partition. Initially, every partition must have all three replicas in the ISR before stopping any node.

`min.insync.replicas=2` is the minimum ISR threshold to accept writes from producers using `acks=all`. It does not raise the replication factor to three; it enforces a safety threshold on write operations. If only one replica is in sync, Kafka rejects `acks=all` writes rather than silently accepting lower durability.

## 3. Understanding producer and durability configurations

Three settings must be evaluated together:

| Setting | Value in lab | Meaning |
|---|---|---|
| `replication.factor` | `3` | Each partition has up to three copies assigned across three brokers |
| `min.insync.replicas` | `2` | Requires at least two replicas in ISR to accept writes with `acks=all` |
| Producer `acks` | `all` | Leader waits for confirmation from replicas currently in ISR before reporting write success |
| `unclean.leader.election.enable` | `false` | Do not elect an out-of-ISR replica as leader merely to restore availability |

`acks=all` does not mean waiting for every configured replica, including offline or out-of-ISR replicas. It waits for replicas currently in the ISR. `min.insync.replicas` enforces the minimum threshold before the leader accepts a write. If ISR drops below threshold, the producer may receive `NotEnoughReplicas`; if ISR drops while awaiting confirmation, it may receive `NotEnoughReplicasAfterAppend`.

To prevent retries from creating duplicates during request timeouts and resends, enable producer idempotence. Idempotence lets Kafka deduplicate retries within the same producer session under compatible configurations; it does not replace business-level idempotency across systems.

Example `application.yml` for Spring Kafka:

```yaml
spring:
  kafka:
    bootstrap-servers: broker-1:9092,broker-2:9092,broker-3:9092
    producer:
      acks: all
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.springframework.kafka.support.serializer.JsonSerializer
      properties:
        enable.idempotence: true
        delivery.timeout.ms: 120000
        request.timeout.ms: 30000
    consumer:
      bootstrap-servers: broker-1:9092,broker-2:9092,broker-3:9092
      group-id: broker-failure-audit
      auto-offset-reset: earliest
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.JsonDeserializer
      properties:
        spring.json.trusted.packages: com.example.kafkalab.event
        spring.json.value.default.type: com.example.kafkalab.event.ReplicationProbe
        spring.json.use.type.headers: false
```

Broker addresses must be reachable from where the application runs. In Docker networks, use service hostnames and internal listeners; for host-run applications, use advertised host endpoints reachable by clients. If bootstrap succeeds yet advertised listeners are unreachable, producers will still fail when connecting to partition leaders.

## 4. Sending identifiable data for verification

Each test record needs a unique `eventId` or `sequence` for post-failure reconciliation. Use keys to spread records across partitions, such as multiple distinct `probeId` values:

```java
package com.example.kafkalab.event;

import java.time.Instant;

public record ReplicationProbe(
        String eventId,
        String probeId,
        long sequence,
        Instant sentAt
) {
}
```

A Spring Kafka producer sends each record and logs metadata returned by the broker:

```java
package com.example.kafkalab.producer;

import com.example.kafkalab.event.ReplicationProbe;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Service;

import java.time.Instant;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

@Service
public class ReplicationProbePublisher {
    private static final Logger log =
            LoggerFactory.getLogger(ReplicationProbePublisher.class);
    private static final String TOPIC = "broker-failure-lab";

    private final KafkaTemplate<String, ReplicationProbe> kafkaTemplate;

    public ReplicationProbePublisher(
            KafkaTemplate<String, ReplicationProbe> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public void publishRange(String runId, int first, int count) throws Exception {
        for (int i = first; i < first + count; i++) {
            String probeId = "probe-" + (i % 12);
            String eventId = runId + "-" + i + "-" + UUID.randomUUID();
            var event = new ReplicationProbe(eventId, probeId, i, Instant.now());

            var result = kafkaTemplate.send(TOPIC, probeId, event)
                    .get(120, TimeUnit.SECONDS);
            var metadata = result.getRecordMetadata();

            log.info("runId={} eventId={} partition={} offset={}",
                    runId, eventId, metadata.partition(), metadata.offset());
        }
    }
}
```

Invoke `publishRange` for a baseline batch before injecting faults, then again while a broker is stopped, and after recovery. In this lab, awaiting each future pinpoints exactly which records succeeded or failed; for production throughput benchmarks, use bounded asynchronous sends and measure percentile latencies to avoid serial waiting skewing results.

Record `eventId`, partition, offset, and send timestamp. If a producer gets a timeout, do not assume the record was definitely not written: the request may have been appended while the acknowledgement was lost in transit. With an idempotent producer, retries within the same producer session curb duplicates; when verifying outcomes, cross-check `eventId` and understand the semantics of each error.

## 5. Checking baseline before stopping brokers

Before fault injection:

1. Run `kafka-topics.sh --describe` and verify each partition has a leader, three replicas, and all three brokers in the ISR.
2. Send a baseline batch, e.g., 100 records with unique `eventId` values.
3. Confirm producer acknowledgement and log partitions/offsets.
4. Run a consumer from the start of the topic or use a fresh test group to verify baseline records are readable.
5. Save send timestamps, success counts, errors, latencies, and consumer lag.

Check consumer via CLI:

```bash
kafka-console-consumer.sh \
  --bootstrap-server broker-1:9092 \
  --topic broker-failure-lab \
  --from-beginning \
  --property print.key=true \
  --property print.partition=true \
  --property print.offset=true
```

For large test topics, use a dedicated test group or audit app to avoid shifting offsets of business groups. The console consumer above can run in a separate terminal; stop it with `Ctrl+C` once enough data has been observed.

## 6. Test A: Stopping one follower broker

Pick a target partition and a broker appearing in its `Replicas` column that is not its `Leader`. One broker can simultaneously be a follower for one partition and leader for another; therefore, when stopping a broker, record every affected partition instead of assuming only follower replicas went down. Stop that broker via your lab manager. With Docker Compose:

```bash
docker compose stop kafka-2
```

Service name `kafka-2` is illustrative; substitute your actual service name. `stop` performs a controlled shutdown. To simulate a sudden crash, you can use `docker kill kafka-2` in the lab and document it as a hard failure.

While the follower broker is stopped:

1. Keep sending records with an `acks=all` producer and observe results.
2. Re-run `kafka-topics.sh --describe --topic broker-failure-lab` after the controller updates ISR.
3. Confirm partitions with a replica on the stopped broker drop to two ISR replicas, assuming the two remaining brokers are in sync.
4. Observe consumers continuing to fetch from current leaders.
5. Record retry counts, send errors, latencies, and lag.

With replication factor three and `min.insync.replicas=2`, writes can usually continue when one follower leaves the ISR because the remaining two replicas satisfy the threshold. Do not assume zero hiccups: ISR takes time to update, leader brokers may transiently return retriable errors, and if another replica is lagging or unreachable, producers can still fail.

Restart the follower:

```bash
docker compose start kafka-2
```

Wait for the broker to re-register, catch up its replicas, and reappear in the ISR. Monitor `--describe` until affected partitions return to three replicas in ISR. Never start the next fault injection while a broker is still recovering or ISRs remain unstable.

## 7. Test B: Stopping a broker serving as partition leader

Pick a broker currently serving as leader for at least one partition. Record partitions and leaders beforehand. Keep sending records while stopping the broker:

```bash
docker compose stop kafka-1
```

When the leader stops, the controller detects the lost broker and elects another ISR replica as the new leader. During election, producers may see timeouts or retriable errors; consumers may pause fetching that partition. Once the new leader is elected and metadata propagates, clients normally reconnect and resume.

Observe:

- Whether the partition's leader ID changed.
- Whether the newly elected leader belonged to the ISR before failure.
- How long until producers resume succeeding.
- Whether consumer fetches paused and how much lag increased.
- Which partitions were directly impacted; partitions led by other brokers should keep operating normally.

With two replicas left in the ISR and `min.insync.replicas=2`, producers can resume writing once the new leader stabilizes. A brief outage during failure detection, election, and metadata refresh is normal. Record the interval from the last successful pre-failure send to the first successful post-failover send to estimate recovery time.

Restart the old broker and wait for it to resynchronize. The returning broker may act as a follower rather than immediately reclaiming leadership. Kafka does not necessarily move leadership back automatically upon node recovery.

## 8. Test C: Losing two data brokers

Run this test only when an independent controller quorum retains majority, such as three dedicated controller voters and three data brokers. With three combined nodes, stopping two nodes removes both two brokers and controller majority; treat that as a separate control-plane test rather than isolating `min.insync.replicas` behavior.

First confirm all partitions have all three replicas in the ISR. Then stop two data brokers, leaving one broker up:

```bash
docker compose stop kafka-2 kafka-3
```

Outcomes to observe:

- Partition ISRs may drop to a single replica.
- With `min.insync.replicas=2` and producer `acks=all`, writes to partitions with only one ISR replica are rejected to protect durability.
- Producers may receive `NotEnoughReplicas` or `NotEnoughReplicasAfterAppend`, depending on failure timing and append/ack progress.
- Consumers can read from partitions if the surviving broker holds a valid leader and its endpoint is reachable; partitions needing election with no eligible replica remain offline.
- Metadata operations or partition failovers still depend on controller quorum and broker state.

Do not lower `min.insync.replicas` to one just to let producers succeed during this test. The purpose is to observe Kafka rejecting writes when synchronized copies drop below threshold. Changing the threshold constitutes a separate experiment with explicitly reduced durability.

Restart brokers one by one:

```bash
docker compose start kafka-2
```

Wait for broker 2 to catch up and rejoin the ISR before starting broker 3:

```bash
docker compose start kafka-3
```

Staggered restarts make replica catch-up easier to observe and avoid heavy simultaneous recovery load. Check each partition's ISR until everything stabilizes.

## 9. Test D: Comparing `acks=1` vs `acks=all`

To understand the availability vs. durability trade-off, rerun a controlled test on the same topic and broker failures while varying `acks`:

| Setting | When ISR has two replicas with min ISR = 2 | When ISR drops to one replica |
|---|---|---|
| `acks=all` | Can write when two replicas satisfy threshold | Rejected due to `min.insync.replicas=2` |
| `acks=1` | Leader acknowledges after local append; does not wait for followers | May be accepted by surviving leader despite ISR falling below the `acks=all` threshold |

`min.insync.replicas` is a guardrail for `acks=all` writes; do not treat it as an enforced floor for `acks=1`. With `acks=1`, a producer can receive confirmation immediately upon local leader append before followers replicate the record. If the leader subsequently fails before followers fetch it, acknowledged data can be lost when another replica is elected leader.

That is why `acks=all` combined with `min.insync.replicas` suits data requiring high durability. `acks=1` can lower latency at the expense of higher data loss risk on leader failure. `acks=0` waits for no broker confirmation and is unsuitable for verifying durability.

## 10. Unclean leader election and data loss risk

When no ISR replica can become leader, Kafka leaves the partition offline if `unclean.leader.election.enable=false`. This prioritizes consistency and durability: the broker refuses to elect an out-of-ISR replica merely to restore reads/writes.

If unclean leader election is enabled, Kafka can elect a non-ISR replica as leader when no ISR replica is available. That replica may lack records confirmed by the old leader but not yet copied. The cluster may resume faster, yet it risks losing data or producing an incomplete log history.

| Policy | Priority | Trade-off |
|---|---|---|
| Unclean election disabled | Durability and avoiding lagging replicas | Partition can stay offline if no ISR replica is available |
| Unclean election enabled | Restoring availability in certain scenarios | Records never received by the out-of-ISR replica can be lost |

Do not alter unclean election settings mid-test without documenting it. For durability labs, keep it `false` to observe Kafka accepting an offline partition rather than electing a potentially incomplete replica.

## 11. Verifying data after broker recovery

After all brokers are back online and ISRs stabilize:

1. Use `kafka-topics.sh --describe` to confirm leaders and ISRs across all partitions.
2. Use a dedicated audit consumer group to read from the beginning of the topic.
3. Collect all `eventId` values across baseline, broker-down, and recovery phases.
4. Compare successfully acknowledged `eventId`s from the producer against records read by the consumer.
5. Check for duplicates, missing events, and per-partition ordering.
6. Note records where the producer timed out that might still have been appended; never treat a timeout as proof of a missing record.

Command to re-read with a fresh audit group:

```bash
kafka-console-consumer.sh \
  --bootstrap-server broker-1:9092 \
  --topic broker-failure-lab \
  --group broker-failure-audit-run-02 \
  --from-beginning \
  --property print.key=true \
  --property print.partition=true \
  --property print.offset=true
```

Use a new group ID for each audit run if re-reading from the start. For a consumer group with existing committed offsets, `--from-beginning` does not rewind it; it applies only when the group lacks valid offsets. For exact checks, write consumed `eventId`s to a file or test database and reconcile programmatically.

Kafka durability must be evaluated against the producer contract. If a producer received a successful ack with `acks=all`, `min.insync.replicas=2`, and idempotence enabled, the record was confirmed under the existing replica conditions. If a producer timed out, append status is ambiguous to the application; check logs and `eventId`s rather than immediately calling it data loss.

## 12. Measuring availability and durability

Record each run in a consistent table:

| Metric | How to measure | Meaning |
|---|---|---|
| Failover time | From leader broker stop until producer writes stabilize | Interruption caused by leader election and metadata refresh |
| Producer success rate | Successfully acked records / total send attempts | Ability to continue accepting writes |
| Producer error rate | Errors by type / total sends | Separates timeouts, retriable errors, and min-ISR rejections |
| p95/p99 send latency | Time from send to ack | Latency impact during failover |
| ISR size | `kafka-topics.sh --describe` or broker metrics | Synchronized replica count per partition |
| Offline partitions | Cluster metadata/metrics | Partitions lacking an active leader |
| Consumer lag | `kafka-consumer-groups.sh --describe` | Consumer delay during and after the incident |
| Missing/duplicate events | Reconcile sent vs. consumed `eventId`s | Verifies durability and retry behavior |

Check consumer group lag:

```bash
kafka-consumer-groups.sh \
  --bootstrap-server broker-1:9092 \
  --describe \
  --group broker-failure-audit
```

A test run is valid only when you document initial state, stopped broker, start/end timestamps, producer configuration, before/after ISRs, and read-back verification. Never conclude a broker has caught up just because its container shows `running`; confirm replicas have rejoined the ISR.

## 13. Analyzing common scenarios

| Observation | Possible cause | Resolution |
|---|---|---|
| Follower stopped yet producer keeps succeeding | Two replicas remain in ISR, meeting `min.insync.replicas=2` | Expected outcome; monitor ISR and latency |
| Leader stopped causing brief producer timeouts | Controller detects failure, elects new leader, clients refresh metadata | Watch new leader and retries; measure recovery time |
| Producer receives `NotEnoughReplicas` | ISR fell below min ISR before append | Recover replicas or investigate why replicas left ISR |
| Producer receives `NotEnoughReplicasAfterAppend` | ISR changed after append while awaiting ack | Reconcile `eventId` and logs; do not immediately assume record loss |
| Partition offline after multiple broker failures | No ISR replica eligible for leader, unclean election disabled | Recover original replicas; avoid forcing lagging replica if durability matters |
| Broker running again yet ISR still incomplete | Replica catching up or hitting disk/network errors | Check broker logs, replication lag, and disk/network throughput |
| Consumer lag spikes during failover | Fetch paused or consumer retrying | Track lag until partition leader stabilizes |
| Duplicate records read back | Non-idempotent producer retries, duplicate consumer processing, or app-level resends | Enable idempotent producer and make consumers idempotent by `eventId` |
| Stopping two brokers breaks controller quorum | Lab uses combined mode | Separate dedicated controllers or record this as a combined control-plane and data-plane test |

## 14. Safety rules for testing

- Use only lab clusters and test topics; never stop production brokers for ad-hoc experiments.
- Record ISR and leader state before every node-stopping action.
- Inject one fault at a time and wait for the cluster to stabilize before moving on.
- Keep `min.insync.replicas` and `acks` fixed within a single comparison run.
- Do not lower min ISR to hide replica faults or force writes through during degraded durability.
- Do not enable unclean leader election during durability verification unless explicitly part of a separate test plan.
- Never delete volumes, format storage, or regenerate cluster IDs to work around a broker failing to start.
- Restore all brokers and confirm full ISRs before concluding the lab.
- Archive results, configs, and logs so scenarios remain reproducible.

## 15. Takeaways

| Concept | Key takeaway |
|---|---|
| Replication factor `3` | Three replicas assigned per partition across three brokers |
| ISR | Replicas currently keeping up with the leader and eligible for safe leader election |
| `acks=all` | Waits for confirmation from replicas currently in the ISR |
| `min.insync.replicas=2` | Rejects `acks=all` writes if ISR drops below two |
| Leader failover | An ISR replica can be elected as the new leader |
| Unclean leader election | Can restore availability at the risk of losing data |
| Controller quorum | Coordinates metadata and elections; keep distinct from partition data replication |

A single broker failure in a cluster with replication factor three generally does not stop writes if the remaining two replicas stay in the ISR and producers use `acks=all` with `min.insync.replicas=2`. When synchronized replicas drop below threshold, Kafka rejects writes to preserve durability. Testing must measure failover time, ISR, producer errors, consumer lag, and post-recovery read-back data to accurately evaluate cluster availability.
