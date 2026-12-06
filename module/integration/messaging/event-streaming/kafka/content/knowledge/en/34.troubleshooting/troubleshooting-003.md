# Missing topics, stale metadata, and unavailable leaders

When a producer fails to send records or a consumer fails to read data, a common set of causes is that the topic does not exist yet, the client is using stale metadata, or the partition does not yet have an available leader. These three situations have similar symptoms but different fixes. Recreating the topic or restarting brokers immediately upon seeing an error can mask the true root cause, or even make the situation worse.

The diagnostic workflow should follow this order: **confirm the right cluster and topic name → confirm the topic/partition exists → check leader and replica state → check metadata and the broker addresses the client is using → check permissions and retry configuration**.

## 1. Distinguishing the three issue categories

| Issue category | Common symptoms | First question |
|---|---|---|
| Missing topic/partition | `UNKNOWN_TOPIC_OR_PARTITION`, `UnknownTopicOrPartitionException`, topic does not appear in list | Was the topic created on the right cluster with the exact name? |
| Stale or inconsistent metadata | `NOT_LEADER_OR_FOLLOWER`, client keeps sending to old broker, error appears after reassignment/restart | Has the client received fresh metadata and can it connect to the advertised broker? |
| Unavailable leader | `LEADER_NOT_AVAILABLE`, partition unavailable, leader is `-1`/none | Can the controller elect a leader from an eligible replica? |

Some errors can appear during transitions. For example, right after topic creation, metadata may not have propagated to every broker or leader election may not have completed; `UNKNOWN_TOPIC_OR_PARTITION` or `LEADER_NOT_AVAILABLE` may only be transient. If the error persists, verify cluster state instead of increasing retries indefinitely.

## 2. Understanding key error codes

| Kafka error | Meaning | Resolution approach |
|---|---|---|
| `UNKNOWN_TOPIC_OR_PARTITION` | Broker does not recognize the topic/partition in the request | Check name, cluster, topic creation, deletion/recreation, and metadata |
| `LEADER_NOT_AVAILABLE` | Partition currently has no leader to serve requests | Check leader election, controller, replicas, and broker availability |
| `NOT_LEADER_OR_FOLLOWER` | Receiving broker is no longer a valid leader/follower for that partition | Client needs fresh metadata; check leader movement and advertised listener |
| `BROKER_NOT_AVAILABLE` | Referenced broker is unavailable | Check process, network, listener, and broker registration |
| `TOPIC_AUTHORIZATION_FAILED` | Principal lacks permission to operate on the topic | Check ACL/principal; do not treat as a missing topic |
| `INVALID_TOPIC_EXCEPTION` | Topic name or topic request is invalid | Check characters, length, and naming conventions |
| `NOT_ENOUGH_REPLICAS` | ISR is below `min.insync.replicas` threshold for writes requiring that durability | Restore replicas/ISR; do not confuse with missing leader |
| `NOT_ENOUGH_REPLICAS_AFTER_APPEND` | Replicas failed to meet condition after append | Check ISR, replication, and durability policy |
| `REQUEST_TIMED_OUT` / network timeout | Request did not complete within the wait window | Check broker load, network, request latency, and timeouts |

`TOPIC_AUTHORIZATION_FAILED` differs from `UNKNOWN_TOPIC_OR_PARTITION`. If the principal lacks permissions, fix the ACL or identity. Do not create another topic with the same name just to work around an authorization error.

`NOT_ENOUGH_REPLICAS` also differs from `LEADER_NOT_AVAILABLE`: the partition may still have a leader, but the number of replicas in the ISR is insufficient to accept `acks=all` writes according to `min.insync.replicas`.

## 3. Confirming the client is connecting to the right cluster

An easily overlooked mistake is that the producer, consumer, or CLI is pointing to the wrong `bootstrap.servers`. Two clusters can both have a topic named `orders` while having completely different data, partition counts, and ACLs.

Check:

- The `bootstrap.servers` value actually loaded by the application after resolving environments, profiles, and secrets.
- The TLS/SASL configuration and principal being used.
- DNS/IP of the bootstrap brokers and the `advertised.listeners` returned by brokers in metadata.
- The Cluster ID to distinguish environments if you have permission to query it.
- That the topic was created in the right environment: local, dev, staging, production, or DR.

Example checking the cluster ID:

```bash
bin/kafka-cluster.sh cluster-id \
  --bootstrap-server broker-1.internal:9092
```

If the CLI command uses a different endpoint than the application, CLI results do not prove the application sees the same cluster. Compare the runtime configuration of the process, not just properties files on disk.

## 4. Verifying the topic actually exists

List topics on the right cluster:

```bash
bin/kafka-topics.sh \
  --bootstrap-server broker-1.internal:9092 \
  --list
```

Describe a specific topic:

```bash
bin/kafka-topics.sh \
  --bootstrap-server broker-1.internal:9092 \
  --describe \
  --topic orders
```

Check unavailable partitions and under-replicated partitions:

```bash
bin/kafka-topics.sh \
  --bootstrap-server broker-1.internal:9092 \
  --describe --unavailable-partitions

bin/kafka-topics.sh \
  --bootstrap-server broker-1.internal:9092 \
  --describe --under-replicated-partitions
```

If the topic is missing from `--list`:

1. Check spelling, dots/hyphens, letter case, and environment suffixes.
2. Check that the command points to the right cluster.
3. Check whether the topic was created successfully and whether it was deleted recently.
4. Check whether the principal has the required `DESCRIBE`/`CREATE` permissions.
5. Check whether auto topic creation is enabled; do not rely on it as a production provisioning mechanism.

Note: the ability to list/describe topics depends on ACLs and authorizer configuration. When CLI output is unclear, use an operations principal with appropriate permissions to verify and inspect authorization logs. Do not conclude a topic definitely does not exist solely from a denied query.

## 5. Creating topics explicitly instead of relying on auto-create

In production, topics should be managed via provisioning or `AdminClient` with approved partition counts, replication factors, and configs. Auto topic creation can create topics with the wrong partitions/RF/configs based on broker defaults; a typo in a topic name can also accidentally create a junk topic.

Example creating a topic via CLI:

```bash
bin/kafka-topics.sh \
  --bootstrap-server broker-1.internal:9092 \
  --create \
  --topic orders \
  --partitions 12 \
  --replication-factor 3 \
  --config min.insync.replicas=2 \
  --config cleanup.policy=delete
```

Only run the create command after confirming the topic does not exist and the configuration above matches environment policy. If fewer than three brokers are available, a replication factor of 3 cannot be satisfied.

In a Java application, topics can be created via `AdminClient`:

```java
Properties adminProps = new Properties();
adminProps.put(AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG, bootstrapServers);

try (AdminClient admin = AdminClient.create(adminProps)) {
    NewTopic topic = new NewTopic("orders", 12, (short) 3)
            .configs(Map.of(
                    "min.insync.replicas", "2",
                    "cleanup.policy", "delete"));

    admin.createTopics(List.of(topic))
            .all()
            .get(30, TimeUnit.SECONDS);
}
```

If the topic already exists, `createTopics` may return `TopicExistsException`. This is a state that should be handled intentionally: describe the topic and confirm the current partition count and configs are right. Do not catch all exceptions and ignore them.

For consumers, `allow.auto.create.topics` and broker `auto.create.topics.enable` can affect whether a non-existent topic is auto-created during metadata requests. Control this explicitly in production; topic provisioning should have a clear owner.

## 6. Distinguishing a missing topic from a newly created but not-yet-ready topic

After `CreateTopics` returns success, metadata propagation, assignment, and leader election may still take time to complete. Producers/consumers starting immediately may encounter transient errors.

A topic is considered ready for workload when:

- The topic appears in metadata on the right cluster.
- The partition count matches expectations.
- Every partition has a valid leader.
- Replica assignment and ISR meet the workload's requirements.
- Clients can connect to the brokers advertised in metadata.

Do not only check whether the topic exists. A topic can exist while one or more partitions have no leader yet; producers can only write to partitions with an available leader.

### Waiting for leaders with AdminClient

Example of a polling helper with a deadline. It only treats `UNKNOWN_TOPIC_OR_PARTITION` as transient during the wait window; other authorization or configuration errors must be thrown for investigation.

```java
static TopicDescription awaitTopicLeaders(
        Admin admin,
        String topicName,
        int expectedPartitions,
        Duration timeout) throws Exception {

    long deadline = System.nanoTime() + timeout.toNanos();

    while (System.nanoTime() < deadline) {
        try {
            TopicDescription description = admin
                    .describeTopics(List.of(topicName))
                    .allTopicNames()
                    .get(5, TimeUnit.SECONDS)
                    .get(topicName);

            if (description != null
                    && description.partitions().size() == expectedPartitions
                    && description.partitions().stream().allMatch(partition ->
                            partition.leader() != null && !partition.leader().isEmpty())) {
                return description;
            }
        } catch (ExecutionException exception) {
            if (!(exception.getCause() instanceof UnknownTopicOrPartitionException)) {
                throw exception;
            }
        }

        Thread.sleep(200);
    }

    throw new TimeoutException("Topic leaders not ready before deadline: " + topicName);
}
```

This is an illustrative Java example; import the corresponding Kafka and Java classes. In environments with short request timeouts, adjust each `get()` wait duration so it does not overshoot the overall deadline too much. If the topic does not appear before the deadline, inspect provisioning and the cluster instead of continuously increasing the timeout.

## 7. Diagnosing `LEADER_NOT_AVAILABLE`

`LEADER_NOT_AVAILABLE` indicates that a partition does not currently have a leader capable of serving requests. It commonly appears in these situations:

- The topic/partition was just created and leader election has not completed yet.
- A broker is restarting or has just left the cluster.
- The controller is electing a leader or updating metadata.
- No eligible replica remains in the ISR to elect a leader under the current policy.
- The partition is offline due to a disk/log directory error or a replica failing to start.
- The KRaft controller quorum lost majority or metadata propagation is disrupted.

Inspect the specific partition:

```bash
bin/kafka-topics.sh \
  --bootstrap-server broker-1.internal:9092 \
  --describe --topic orders
```

The output contains `Leader`, `Replicas`, and `Isr` fields. If `Leader: -1`, the partition has no leader. Compare replicas and ISR:

- Replica is in ISR and broker is online: investigate controller election/metadata updates.
- Replica is assigned but not in ISR: investigate replica fetch, disk, network, and broker logs.
- No available replica: the partition may be offline; restore the broker/replica or follow an approved recovery procedure.

An under-replicated partition can still have a leader and serve reads/writes. `UnderReplicatedPartitions > 0` does not mean `Leader: -1`. Conversely, an offline partition is a much more severe availability issue.

## 8. Checking the controller and metadata quorum

### KRaft cluster

With KRaft, inspect the controller quorum:

```bash
bin/kafka-metadata-quorum.sh \
  --bootstrap-server broker-1.internal:9092 \
  describe --status

bin/kafka-metadata-quorum.sh \
  --bootstrap-server broker-1.internal:9092 \
  describe --replication
```

Check:

- Is there a valid controller leader?
- Do current voters have a majority?
- Is the high watermark advancing?
- Is there significant lag in the follower metadata log?
- Do controller logs show election, storage, or network errors?

If the quorum loses majority, metadata operations and leader coordination can be impacted. Restore controller voters/quorum before attempting to create topics or force leader elections.

### ZooKeeper mode cluster

With older Kafka still using ZooKeeper, check the active controller broker, ZooKeeper ensemble connectivity, and election/controller logs. Use the procedure appropriate for that version; do not run `kafka-metadata-quorum.sh` against a ZooKeeper mode cluster.

## 9. Diagnosing `NOT_LEADER_OR_FOLLOWER` and stale metadata

This error usually appears when a client sends a request to a broker based on stale metadata after leadership or replica assignment has changed.

Common situations:

- The partition leader recently moved due to a broker restart or failure.
- Partition reassignment recently completed or is in progress.
- The controller updated metadata, but the client has not refreshed yet.
- The client can reach the bootstrap broker, but cannot reach the leader broker address in metadata.
- `advertised.listeners` returns a hostname/IP/port unreachable from the client network.
- DNS, a load balancer, or a firewall routes the client to the wrong endpoint.

Standard Kafka producers and consumers have metadata refresh and retry mechanisms for many transient errors. If the error appears briefly after leader movement and disappears, that may be normal behavior. If it repeats persistently:

1. Check the current leader with `kafka-topics --describe`.
2. Identify the broker the client is connecting to and the leader broker advertised in metadata.
3. Check `advertised.listeners` on the leader broker.
4. From the exact host/container running the client, test DNS, TCP, and TLS to the advertised endpoint.
5. Check broker/controller logs and reassignment status.
6. Only then consider metadata refresh/reconnect or restarting the client.

Bootstrap servers are only an entry point for the client to fetch metadata. The client then connects directly to the brokers advertised in metadata. Therefore, a working bootstrap port does not prove all broker endpoints are reachable.

## 10. How producers manifest these errors

A producer needs metadata to know the partition leader before sending records. When a topic or leader is not ready, the application may encounter:

- `send()` waiting for metadata or buffer space up to `max.block.ms`.
- Future/callback completing with retriable errors such as leader unavailable or not leader.
- Request timeout/network exception if the broker does not respond.
- Callback succeeding after the client refreshes metadata and retries successfully.

Producers must distinguish transient errors from permanent configuration errors. Do not retry indefinitely on a misspelled topic name, authorization failure, or invalid topic.

### Producer configs to review

| Config | Impact |
|---|---|
| `bootstrap.servers` | Initial endpoints for fetching metadata |
| `max.block.ms` | Maximum time `send()`/`partitionsFor()` can wait for metadata or buffer space |
| `request.timeout.ms` | Time to wait for a request response |
| `delivery.timeout.ms` | Total delivery time limit, including retries and awaiting acknowledgement |
| `retry.backoff.ms` / `retry.backoff.max.ms` | Pause interval between retries |
| `metadata.max.age.ms` | Maximum interval before the client proactively refreshes metadata periodically |
| `acks` | Broker acknowledgement condition |

Do not increase all timeouts to huge values to hide a partition without a leader. First find the cause of the unavailable leader. With an idempotent producer, keep compatible settings and do not write your own loop resending an event as a new record if you lack an event ID/deduplication.

## 11. How consumers manifest these errors

A consumer may subscribe successfully yet receive no records because:

- The topic does not exist yet or the subscription pattern does not match.
- The partition has no leader or the leader broker is unreachable.
- The consumer group has not finished joining/rebalancing.
- The consumer is assigned partitions, but the offset is at the end of the log (`latest`).
- The group already has committed offsets, so `auto.offset.reset` does not apply.
- ACLs do not allow `DESCRIBE` or `READ`.

Inspect the group:

```bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server broker-1.internal:9092 \
  --describe --group order-service
```

Compare `CURRENT-OFFSET`, `LOG-END-OFFSET`, `LAG`, and partition assignment. If the topic was just created, verify that partitions have leaders before concluding the consumer is stuck.

With `auto.offset.reset=earliest`, a consumer only starts from earliest when the group has no valid committed offset. Changing from `latest` to `earliest` does not automatically rewind a group that already has offsets. For testing/replay, use a separate group ID or reset offsets via a controlled procedure.

## 12. Checking advertised listeners from the client network

A common cause of stale-metadata-like errors is that the broker returns a leader address unreachable from the client. For example, the broker advertises `broker-2.internal:9092`, but the application container can only resolve a different DNS name.

Check broker config:

```properties
listeners=INTERNAL://0.0.0.0:9092
advertised.listeners=INTERNAL://broker-2.internal:9092
listener.security.protocol.map=INTERNAL:SASL_SSL
inter.broker.listener.name=INTERNAL
```

From the application host/container, check:

```bash
getent hosts broker-2.internal
nc -vz broker-2.internal 9092
```

On Windows you can use:

```powershell
Resolve-DnsName broker-2.internal
Test-NetConnection broker-2.internal -Port 9092
```

If DNS/TCP fails, check routing, firewalls, service discovery, NAT, and listener mapping. For TLS, verify the certificate SAN matches the advertised hostname and check the client's truststore. Do not change `advertised.listeners` to `localhost` if clients run on a different host/container.

## 13. Handling a topic that was recently deleted and recreated

Deleting and recreating a topic with the same name can cause confusion:

- The new topic has a different topic ID than the old topic.
- Partition count, replica assignment, or configs may differ.
- Clients may still hold cached metadata for the old topic/partitions for a period of time.
- Consumer groups still have committed offsets tied to topic-partition identity/name semantics; reusing a name can cause tests/applications to misread the starting position.

If a topic was recently recreated:

1. Confirm the new topic was created on the right cluster.
2. Describe partition count, leader, replicas, and configs.
3. Wait for metadata and leaders to stabilize.
4. Check whether group offsets need resetting or whether a new group must be used.
5. Verify producers/consumers are accessing the new topic properly.

In tests, prefer unique topic names per run instead of repeatedly deleting and recreating the same name. In production, do not delete/recreate a topic to "refresh metadata" without evaluating the impact on retention, offsets, and consumer state.

## 14. Bounded retries and backoff

Leader election errors right after a broker restart can be transient. Standard Kafka clients automatically refresh metadata and retry many retriable errors. Applications should only add business-layer retries when needed for higher-level operations, with clear bounds.

A safe retry policy typically includes:

- Only retrying transient/retriable errors.
- Exponential backoff with jitter to avoid many clients retrying simultaneously.
- An overall deadline and maximum attempt count.
- Never retrying authorization, invalid topic, or permanent configuration errors.
- Logging topic, partition, broker, error code, and attempt number.
- Routing failures to an appropriate handling/alerting flow after exhausting retries rather than ignoring them.

Pseudocode example:

```java
for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
        sendOrRead();
        return;
    } catch (RetriableException error) {
        if (attempt == maxAttempts || deadlineExceeded()) {
            throw error;
        }
        sleep(backoffWithJitter(attempt));
    }
}
```

This is pseudocode for application-level operations; do not wrap every `KafkaException` in the same retry loop. If a producer already sent a record and the client timed out before receiving the acknowledgement, resending it as a new event can create duplicates. Use an idempotent producer for protocol retries and an event ID/idempotent consumer for business-layer retries.

## 15. Symptom-driven diagnostic workflow

| Symptom | First check | Next step |
|---|---|---|
| `UnknownTopicOrPartitionException` at startup | Cluster endpoint and topic name | Provision topic, check ACLs, wait for metadata if topic was just created |
| Persistent `LEADER_NOT_AVAILABLE` | `Leader: -1`, unavailable partitions | Check controller, brokers, ISR, and election logs |
| `NOT_LEADER_OR_FOLLOWER` after restart | Current leader and client metadata | Check advertised listener/DNS/network, allow client to refresh metadata |
| Producer `send()` timeout | `max.block.ms`, callback error, broker request latency | Check metadata, buffer pressure, and leader endpoint |
| Consumer subscribed but gets no records | Topic/partition, group assignment, offsets | Check `earliest/latest`, committed offset, ACLs, and lag |
| `NOT_ENOUGH_REPLICAS` | ISR count and `min.insync.replicas` | Restore follower replication, do not arbitrarily force a new leader |
| Topic has leader, but one broker is unreachable | Advertised endpoint from client network | Fix DNS, listener, firewall, or TLS |
| Only some partitions fail | Partition-specific leader/replica state | Compare log directories and the broker holding that replica |

## 16. Firefighting actions to avoid

- Do not create a new topic with a similar name just to bypass `UNKNOWN_TOPIC_OR_PARTITION` before confirming typos/cluster.
- Do not enable auto topic creation in production to mask provisioning gaps.
- Do not restart all brokers when only one partition is moving leadership.
- Do not enable `unclean.leader.election.enable` just to give a partition a leader without accepting the risk of data loss.
- Do not delete log directories or format storage to fix stale metadata.
- Do not reset consumer group offsets without identifying the exact group, topic, and partitions to reset.
- Do not retry indefinitely on authorization or invalid topic errors.
- Do not raise timeouts to minutes/hours without deadlines and alerts.
- Do not treat an under-replicated partition as an offline partition; distinguish replica lag from having no leader.

Unclean leader election can pick an out-of-ISR replica and lose records previously acknowledged by the old leader that were not yet replicated. This is an availability-versus-durability tradeoff and must only be performed under an approved recovery plan.

## 17. Incident handling checklist

- [ ] Confirm `bootstrap.servers`, cluster ID, and application principal.
- [ ] Verify topic name and partitions on the right cluster.
- [ ] Check ACLs/authorization before concluding a topic is missing.
- [ ] Describe topic, leader, replicas, and ISR.
- [ ] Distinguish unavailable partitions from under-replicated partitions.
- [ ] For KRaft, check controller quorum leader, majority, and metadata replication.
- [ ] For ZooKeeper mode, check active controller and ZooKeeper connectivity.
- [ ] Test advertised listeners, DNS, TCP, and TLS from the actual client host/container.
- [ ] Inspect broker/controller logs at the time of the error.
- [ ] Check consumer group assignment and committed offsets if the consumer is not reading.
- [ ] Only retry transient errors with backoff and a deadline.
- [ ] Do not reset offsets, delete topics, or enable unclean election without a data impact assessment.
- [ ] After recovery, verify producer acks, consumer progress, ISR, and error rates return to baseline.

## References

- [Apache Kafka Protocol — Error Codes](https://kafka.apache.org/protocol)
- [Apache Kafka Admin API](https://kafka.apache.org/documentation/#adminapi)
- [Apache Kafka Producer Configs](https://kafka.apache.org/documentation/#producerconfigs)
- [Apache Kafka Consumer Configs](https://kafka.apache.org/documentation/#consumerconfigs)
- [Apache Kafka Operations — Basic Kafka Operations](https://kafka.apache.org/documentation/#basic_ops)
- [Apache Kafka KRaft Operations](https://kafka.apache.org/documentation/#kraft)

When encountering missing topics, stale metadata, or unavailable leaders, verify layer by layer: cluster and topic name, topic/partition metadata, leader/ISR/controller, and then client cache and network endpoints. `UNKNOWN_TOPIC_OR_PARTITION`, `NOT_LEADER_OR_FOLLOWER`, and `LEADER_NOT_AVAILABLE` can appear during transitions, but they do not share the same fix. Provisioning topics explicitly, waiting for leaders with a deadline, checking advertised listeners, and retrying only transient errors will help recover the root cause without losing data or masking configuration bugs.
