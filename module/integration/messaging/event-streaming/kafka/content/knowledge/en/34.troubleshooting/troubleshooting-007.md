# Consumer not receiving data due to group, offset, or isolation level

When a Kafka consumer receives no records, you need to pinpoint where data is missing along the pipeline: whether the topic has records, whether partitions are assigned to the consumer, which offset the group is reading from, and whether records are visible under the configured isolation level. An empty result from `poll()` only indicates that fetch returned no records; it does not prove the broker lost data or the producer failed to send.

This lesson focuses on three commonly misunderstood root-cause areas: consumer groups and partition assignment, committed offsets alongside `auto.offset.reset`, and `isolation.level` with Kafka transactions. The diagnostic workflow moves from basic evidence to configs and code, with Kafka CLI, Java Consumer, and Spring Kafka examples.

## 1. Seeing the full path of a record

A record only reaches the business handler when every key condition holds:

1. The producer wrote the record to the right cluster and topic.
2. The topic has partitions containing records, and partitions have active leaders.
3. The consumer connects to the right cluster and subscribes to the right topic or assigns the right partitions.
4. The consumer group assigns partitions to the current member.
5. The consumer has a valid read position that is not ahead of readable data.
6. The record is visible according to `isolation.level`.
7. The listener/application has not paused partitions, filtered out records, or errored before invoking the business handler.

Overview diagram:

```mermaid
flowchart TD
    A[Producer writes record] --> B[Topic / partition]
    B --> C{Consumer connected to right cluster?}
    C -- No --> X[Check bootstrap and advertised.listeners]
    C -- Yes --> D{Subscription / assignment valid?}
    D -- No --> Y[Check group, topic, and partitions]
    D -- Yes --> E{Valid offset exists?}
    E -- No --> F[auto.offset.reset or offset reset]
    E -- Yes --> G{Record within readable range?}
    G -- No --> H[Check LEO, LSO, and transactions]
    G -- Yes --> I{Partition paused?}
    I -- Yes --> J[Resume partition]
    I -- No --> K[Check poll, fetch, and listener]
    K --> L[Business handler]
```

Gather evidence before resetting offsets. An incorrect reset can cause consumers to reprocess old data or skip unprocessed records.

## 2. Distinguishing initial symptoms

| Symptom | What to inspect first |
|---|---|
| `poll()` always returns empty, assignment is empty | Consumer has not joined group, wrong subscription, topic pattern mismatch, or rebalance incomplete |
| Partitions assigned, yet no records returned | Offset is at log end, no new data in topic, partition paused, or `read_committed` blocked by LSO |
| Some consumers in group receive records while others get none | More members than partitions or uneven assignment |
| New group does not read historical data | `auto.offset.reset=latest` when no valid committed offset exists |
| Changing `group.id` causes consumer to miss history | New group has no offsets and starts from `latest` |
| CLI shows high lag while `read_committed` does not advance | Open transaction may exist, or consumer cannot fetch/process data |
| `poll()` throws `TopicAuthorizationException` or `GroupAuthorizationException` | Missing ACL permissions; typically clear in logs/exceptions, not just an empty poll |
| Consumer reads records yet listener does not process | Check deserializer, error handler, filter, pause/resume, and listener container |

Never draw conclusions from a single symptom. For example, zero lag can simply mean the consumer has caught up with all existing data; it is not an error if the producer has not written new records.

## 3. Checking producer and topic first

Before investigating the group, confirm the producer writes to the right cluster/topic. Dev and staging environments often share topic names while using different bootstrap servers.

List topics:

```bash
kafka-topics.sh --bootstrap-server kafka-1:9092 --list
```

Inspect partitions, leaders, and replicas:

```bash
kafka-topics.sh --bootstrap-server kafka-1:9092 --describe --topic orders
```

Reading the output:

- `PartitionCount` must align with consumer concurrency design.
- Each partition must have a valid leader.
- `Replicas` and `Isr` show replica placement and the in-sync replica set.
- If the topic does not exist, check topic name, permissions, and topic creation policy.
- If the topic has partitions yet no records, check the producer, routing keys, serializers, and target cluster.

Topic names are case-sensitive. A consumer subscribed to `Orders` will not read topic `orders`.

To verify records exist, run an independent inspection consumer with a new group ID and explicit offset policy. Never run a console consumer inside a production group: a debug member triggers a rebalance and, if it commits offsets, alters the application's checkpoint. `--from-beginning` only sets the starting point when the group has no valid offset; it does not overwrite existing committed offsets.

## 4. Checking consumer group and member state

Consumers using `subscribe()` join a consumer group via `group.id`. The group coordinator distributes partitions among members. In a classic consumer group, a partition is assigned to at most one member in that group at any time.

List groups:

```bash
kafka-consumer-groups.sh --bootstrap-server kafka-1:9092 --list
```

Inspect offsets and lag for a group:

```bash
kafka-consumer-groups.sh --bootstrap-server kafka-1:9092 --describe --group orders-service
```

Output typically includes these columns:

| Column | Meaning |
|---|---|
| `GROUP` | Consumer group |
| `TOPIC` | Topic read by the group |
| `PARTITION` | Partition |
| `CURRENT-OFFSET` | Group's committed offset |
| `LOG-END-OFFSET` | Log end offset reported by the tool |
| `LAG` | Offset gap as calculated by the tool |
| `CONSUMER-ID` | Member currently owning the partition |
| `HOST` | Member's host |
| `CLIENT-ID` | Client ID used for diagnostics |

If `CURRENT-OFFSET` is `-`, the group has no committed offset for that partition or no offset is available in the output. Without a committed offset, the client applies `auto.offset.reset`.

Inspect members and assignments:

```bash
kafka-consumer-groups.sh --bootstrap-server kafka-1:9092 --describe --group orders-service --members --verbose
```

Inspect group state:

```bash
kafka-consumer-groups.sh --bootstrap-server kafka-1:9092 --describe --group orders-service --state
```

Exact state names depend on version and query timing. States such as `Stable`, `PreparingRebalance`, or `CompletingRebalance` indicate whether the group is steady or undergoing membership changes.

### Reading assignments

- If a member owns no partitions, it will receive no records from the topic at this time.
- If a member owns partitions, correlate those partitions with offsets and data.
- If the group continuously rebalances, check member restarts, heartbeats, long record processing, network, and `max.poll.interval.ms`.
- If the group is missing from the list, the application may not have joined yet or the group has no stored offsets; inspect logs and runtime consumers.

## 5. More consumers than partitions

Suppose topic `orders` has 3 partitions and the application runs 5 consumers in the same group:

| Consumer | Illustrative assignment |
|---|---|
| consumer-1 | `orders-0` |
| consumer-2 | `orders-1` |
| consumer-3 | `orders-2` |
| consumer-4 | No partitions |
| consumer-5 | No partitions |

The last two consumers may be healthy yet receive no records because there are no partitions left to read. Scaling consumers beyond the partition count does not increase per-topic parallelism as desired.

Remediation:

- Reduce concurrency/replicas if consumers significantly outnumber partitions.
- Increase partitions if more parallelism is needed and you accept the trade-offs in ordering, key distribution, storage, and operations.
- Inspect actual assignments via `--members --verbose`, not just pod or thread counts.
- If every instance must receive all events, each logical application must use its own `group.id`. Members sharing a group split partitions among themselves.

Do not confuse `client.id` with `group.id`. `client.id` identifies a client in logs/metrics; `group.id` defines the group sharing partition assignments and committed offsets.

## 6. Checking subscribe, assign, and topic pattern APIs

There are two main ways to determine which partitions a consumer reads:

- `subscribe(...)`: the consumer joins a group and lets the group coordinator distribute partitions.
- `assign(...)`: the application manually specifies partitions; the consumer does not use group assignment to distribute partitions like `subscribe`.

Topic subscription example:

```java
consumer.subscribe(List.of("orders"));
```

Regex subscription example:

```java
consumer.subscribe(Pattern.compile("orders\\..*"));
```

When using regex, topic names must match the pattern. Check dots, hyphens, casing, and regex escaping.

Manual assignment example:

```java
consumer.assign(List.of(
    new TopicPartition("orders", 0),
    new TopicPartition("orders", 1)
));
```

Do not mix `subscribe()` and `assign()` in the same consumer control flow. With manual assignment, the application is responsible for distributing partitions, handling partition count changes, and managing offsets appropriately.

Right after calling `subscribe()`, assignments are generally not populated yet. The consumer must call `poll()` to enter the group protocol and receive assignments. Therefore, do not conclude `subscribe()` failed just because `assignment()` is empty before the first poll.

## 7. Checking committed offsets

An offset is the next position a consumer group will read in a partition, per Kafka's committed offset storage model. If a group committed offset 500, the next read normally begins at offset 500; records with lower offsets sit behind the group's checkpoint.

Three values must be distinguished:

- **Committed offset:** the checkpoint saved for the group.
- **Consumer position:** the next position the consumer instance will read in the current partition.
- **Log end offset (LEO):** the end boundary of the partition log at measurement time.

If committed offset equals log end offset, the consumer has caught up to available data. `poll()` returning empty until new records arrive is normal behavior.

If committed offset is below log end offset yet the consumer makes no progress, inspect assignment, pause state, fetch behavior, transaction visibility, and processing errors.

### auto.offset.reset does not reset already committed offsets

`auto.offset.reset` is only applied when the consumer finds no valid offset for a partition, for example:

- The group has never committed an offset.
- The committed offset is no longer valid because old data was deleted by retention.
- The offset falls outside the current log range.

It does not overwrite an existing valid committed offset just because you changed the property value.

Common values:

| Value | Behavior when reset is needed |
|---|---|
| `earliest` | Start from the earliest offset still retained in the partition |
| `latest` | Start from the current end of the log; read only new records written afterward |
| `none` | Throw an error if no valid offset exists instead of auto-resetting |

`latest` commonly surprises new groups: a topic may contain millions of historical records, yet the consumer starts at the log end and reads no history. Kafka did not delete the data.

## 8. Checking whether group.id changed

`group.id` defines the committed offset namespace. If an application changes from `orders-service-v1` to `orders-service-v2`, Kafka treats it as a different group.

Example configuration:

```properties
group.id=orders-service-v2
auto.offset.reset=latest
```

If `orders-service-v2` has no committed offset yet, it starts at the end of the log. Operators see data in the topic yet observe the consumer missing older records.

Check for unintentional group changes:

- Group name embeds profile/environment or dynamically generated suffixes.
- Spring property `spring.kafka.consumer.group-id` is overridden.
- Annotation `@KafkaListener(groupId = "...")` overrides the expected group ID.
- Multiple services accidentally share one group ID even though each needs independent delivery.
- Old and new deployments run concurrently with different group IDs.

Use distinct group IDs for each logical consumer application if each must receive all events. Share one group ID across instances of the same application if they should split partitions.

## 9. Checking offsets with Kafka CLI

Inspect group state:

```bash
kafka-consumer-groups.sh --bootstrap-server kafka-1:9092 --describe --group orders-service
```

If re-reading from the start is required, stop all consumer members in the group before resetting. Run a dry-run first:

```bash
kafka-consumer-groups.sh --bootstrap-server kafka-1:9092 \
  --group orders-service \
  --topic orders \
  --reset-offsets \
  --to-earliest \
  --dry-run
```

Review projected offsets carefully. Only if they match your intent should you execute:

```bash
kafka-consumer-groups.sh --bootstrap-server kafka-1:9092 \
  --group orders-service \
  --topic orders \
  --reset-offsets \
  --to-earliest \
  --execute
```

Common reset options:

| Option | Meaning |
|---|---|
| `--to-earliest` | Earliest retained offset |
| `--to-latest` | Log end offset |
| `--to-offset N` | Set an explicit offset |
| `--shift-by N` | Shift offset relatively |
| `--to-datetime ...` | Look up offset by timestamp if supported by version/tool |

Notes:

- The group must have no active members when resetting offsets via CLI.
- Use `--dry-run` to preview and record results.
- Resetting offsets does not delete records in the topic; it changes the group's checkpoint.
- Resetting to earliest may cause business logic to reprocess data, so verify idempotency and downstream impact.
- Resetting to latest skips all existing records.
- If old data was removed by retention, `earliest` is the earliest remaining offset, not necessarily offset `0`.

## 10. Checking seek, seekToBeginning, and seekToEnd

Applications can alter read position in code via:

- `seek(partition, offset)`: set an explicit position.
- `seekToBeginning(partitions)`: move to the earliest retained data of the partitions.
- `seekToEnd(partitions)`: move to the log end of the partitions.

Example:

```java
TopicPartition partition = new TopicPartition("orders", 0);

consumer.poll(Duration.ofMillis(500));

if (consumer.assignment().contains(partition)) {
    consumer.seekToBeginning(List.of(partition));
}
```

Seek operations update the consumer instance's position. If the application commits the new position, subsequent runs resume from that checkpoint. Therefore, inspect code for `seek` calls during startup, error handling, or rebalance callbacks.

`seekToEnd()` is often used to skip older records and read only new ones. If accidentally invoked in the startup path, the consumer appears to receive nothing until producers write fresh records.

## 11. Checking isolation.level

Kafka consumers support two key isolation levels:

| Value | Records the consumer can read |
|---|---|
| `read_uncommitted` | Reads normal records and transactional records even before commit; aborted records can also be seen |
| `read_committed` | Returns only committed transactional records and non-transactional records; records from aborted transactions are filtered out |

`read_uncommitted` is the default if unconfigured. `read_committed` is typically used when consumers must process only committed transaction outcomes, such as reading output from Kafka Streams with exactly-once processing.

Java configuration:

```java
props.put(
    ConsumerConfig.ISOLATION_LEVEL_CONFIG,
    "read_committed");
```

Spring Boot:

```properties
spring.kafka.consumer.properties.isolation.level=read_committed
```

### Common pitfall

A producer begins a transaction, writes record A, then writes record B. Before the transaction commits, a `read_committed` consumer does not return those records. Once the transaction commits, valid records become visible. If the transaction aborts, its records are filtered out of `read_committed` results.

A `read_uncommitted` consumer can see transactional records prior to commit as well as records from aborted transactions. Thus, two consumers reading the same topic can observe different record sets due to differing isolation levels.

Do not confuse `acks=all` with transaction commit. `acks=all` concerns replica acknowledgement when the producer writes; a record acknowledged inside a transaction remains invisible to `read_committed` consumers until the transaction commits.

## 12. Understanding Last Stable Offset (LSO)

For partitions with open transactions, Kafka maintains the Last Stable Offset (LSO) to mark the boundary up to which `read_committed` consumers may safely read.

Key concepts:

- **LEO (Log End Offset):** end boundary of the log, next position for appending records.
- **HW (High Watermark):** boundary of records replicated per Kafka's normal readability guarantee.
- **LSO (Last Stable Offset):** stable boundary for `read_committed`, never exceeding HW and bounded by the earliest incomplete transaction. You can think of LSO as the minimum of HW and the start offset of the first unstable transaction; when no transactions are open, LSO equals HW.

Neither isolation level reads past HW. `read_committed` adds the LSO boundary, so an open transaction can halt consumers ahead of HW.

Illustrative example:

```text
Offset:  100 101 102 103 104 105 106 107 108 109
         |   |   |   |   |   |   |   |   |   |
Record:  A   B   T1  C   D   E   T2  F   G   H
                         ^           ^
                    transaction T1 still open

Suppose transaction T1 starts at offset 102 and has not finished.
read_committed only reads offsets before LSO.
Records from T1's boundary onward are not yet stable to return.
```

In practice, LSO is an offset boundary maintained by the broker; the diagram above simply illustrates how an unfinished transaction can block reading subsequent records in the same partition. You cannot deduce exact LSO solely from a generic consumer lag figure.

If a `read_committed` consumer stalls while producers continue writing data, check for open or uncommitted/unaborted transactions. Once the transaction completes, LSO advances and the consumer resumes reading.

## 13. Diagnosing open or hung transactions

Check whether the producer uses:

- `transactional.id`.
- `initTransactions()`.
- `beginTransaction()`.
- `commitTransaction()` or `abortTransaction()`.

A producer that starts a transaction and never finishes it can block `read_committed` consumers at LSO. This typically happens when an application crashes mid-transaction, code forgets to commit/abort, transactions time out, or an old producer retains transaction state.

Investigation workflow:

1. Identify the partition where the consumer is stalled.
2. Compare committed offset, position, and available end offset.
3. Verify whether the consumer uses `read_committed` or `read_uncommitted`.
4. Identify transactional producers writing to that partition.
5. Read producer, transaction coordinator, and broker logs around the transaction start time.
6. Check whether the application always commits or aborts across every code branch.
7. Check transaction timeouts and producer fencing.
8. Restart or modify the producer only after understanding the transaction state and commit/abort behavior.

Never manually delete transaction state or tamper with log segments to advance LSO. Use Kafka's transaction protocol and proper operational runbooks; if a transaction cannot finish, manage producer identity/transaction lifecycle per cluster runbooks.

## 14. Example transactional producer and both consumer isolation levels

Illustrative transactional producer:

```java
producer.initTransactions();

producer.beginTransaction();
try {
    producer.send(new ProducerRecord<>("orders", "order-1", "created"));
    producer.send(new ProducerRecord<>("orders", "order-2", "paid"));

    // Records become visible to read_committed only after commit.
    producer.commitTransaction();
} catch (RuntimeException ex) {
    producer.abortTransaction();
    throw ex;
}
```

In real applications, also handle failures during `commitTransaction()`, fencing, and shutdown. Do not continue using a producer after a transaction error leaves its state invalid.

Consumer reading committed records:

```properties
group.id=orders-audit
enable.auto.commit=false
isolation.level=read_committed
auto.offset.reset=earliest
```

Consumer reading uncommitted records as well:

```properties
group.id=orders-debug
enable.auto.commit=false
isolation.level=read_uncommitted
auto.offset.reset=earliest
```

Separate group IDs let both consumers observe the same topic under different isolation levels without sharing committed offsets. Use `read_uncommitted` only when inspecting uncommitted records is required; never use it for business consumers that must filter out aborted data.

## 15. Checking whether partitions are paused

A consumer with valid assignments that fetches no records may have paused its partitions.

Java Consumer APIs:

- `pause(partitions)`: temporarily stop fetching from specified partitions.
- `resume(partitions)`: resume fetching.
- `paused()`: list currently paused partitions.

Example status log:

```java
Set<TopicPartition> assigned = consumer.assignment();
Set<TopicPartition> paused = consumer.paused();

System.out.println("assigned=" + assigned);
System.out.println("paused=" + paused);
```

If `assigned` contains partitions while `paused` contains all of them, the consumer receives no records from those partitions until resumed.

Find why partitions were paused:

- Backpressure or slow downstream processing.
- Application pauses when an internal queue fills up.
- Error handler or retry flow pauses partitions.
- Spring listener container called `pause()` or `pausePartition()`.
- Resume logic fails to execute after work finishes.

Ensure every pause code path has a clear resume condition, including on exceptions and shutdown.

## 16. Checking the poll loop and processing duration

Consumers must call `poll()` regularly to receive records, participate in the group protocol, and maintain membership. If business processing blocks the thread too long, the consumer can exceed `max.poll.interval.ms`, leave the group, and trigger a rebalance.

Example observation loop:

```java
while (running) {
    ConsumerRecords<String, String> records =
        consumer.poll(Duration.ofMillis(500));

    if (records.isEmpty()) {
        System.out.println(
            "No records. assignment=" + consumer.assignment()
                + ", paused=" + consumer.paused());
        continue;
    }

    for (ConsumerRecord<String, String> record : records) {
        process(record);
    }
}
```

Production code must add shutdown handling, exception handling, commit strategy, and proper logging. Never call `poll()` from multiple threads on the same `KafkaConsumer`; `KafkaConsumer` is not thread-safe.

If record processing is slow:

- Reduce `max.poll.records` to bound records per batch.
- Optimize business processing.
- Use a worker pool with explicit commit/ordering design.
- Consider pause/resume for backpressure.
- Tune `max.poll.interval.ms` based on measured processing times, not arbitrarily.
- Ensure the poll thread remains active and never commits offsets prior to completion if at-least-once is required.

## 17. Checking fetch configuration and low traffic

Several fetch settings affect when a consumer receives records:

| Config | Impact |
|---|---|
| `fetch.min.bytes` | Minimum bytes the broker tries to accumulate before returning a fetch response |
| `fetch.max.wait.ms` | Maximum time the broker waits to reach `fetch.min.bytes` before responding |
| `max.partition.fetch.bytes` | Fetch data limit per partition in a single request |
| `fetch.max.bytes` | Total fetch data limit in a single request |

Setting `fetch.min.bytes` too high in low-traffic workloads can make consumers wait longer even when a few records are ready. `fetch.max.wait.ms` caps wait time per broker/client protocol settings.

This is usually a latency issue, not the default explanation for a consumer never receiving data. Before changing configs, measure fetch rate, fetch latency, actual traffic, and record sizes.

Do not set fetch limits smaller than the largest batch the application must read without understanding Kafka's behavior and warnings. Brokers/clients have mechanisms to ensure progress when the first batch exceeds fetch limits; do not use fetch limits as a record filter.

## 18. Checking ACLs and connectivity

Consumers typically need permission to read the topic and use the corresponding consumer group. When permissions are missing, Kafka throws authorization exceptions rather than silently skipping records.

Common exceptions:

- `TopicAuthorizationException`: insufficient topic permissions.
- `GroupAuthorizationException`: insufficient group permissions.
- `ClusterAuthorizationException`: insufficient permissions for cluster-level operations.
- `AuthenticationException`: authentication failure.
- `TimeoutException` or network error: failed to receive metadata/fetch responses in time.

Admins can inspect topic/group ACLs via CLI:

```bash
kafka-acls.sh --bootstrap-server kafka-1:9092 --list --topic orders
kafka-acls.sh --bootstrap-server kafka-1:9092 --list --group orders-service
```

Syntax and authorization checks depend on the cluster's authorizer and security setup. Use an authorized admin account to inspect ACLs; never grant broader permissions than required just to silence exceptions.

If connectivity is unstable, check:

- Does `bootstrap.servers` point to the right cluster?
- Listener DNS and ports.
- Is `advertised.listeners` returned by brokers reachable from the consumer's network?
- TLS truststore/keystore and SASL mechanism/credentials.
- Network policies, firewalls, and routing between application and brokers.

Connectivity issues leave traces in logs such as metadata timeouts, disconnects, or authentication failures. Never alter offsets to fix network errors.

## 19. Checking deserialization errors and error handlers

A consumer may fetch records yet never invoke the business handler because deserialization failed or an error handler routed the record elsewhere.

Check:

- Do key/value deserializers match the data types and schemas?
- Are tombstone/null records handled?
- Did headers or schema versions change?
- Are `ErrorHandlingDeserializer` and `DefaultErrorHandler` configured?
- Was the record routed to a Dead Letter Topic (DLT)?
- Does the listener have a filter strategy dropping the record?
- Do logs show `SerializationException`, `DeserializationException`, or Schema Registry errors?

Some deserialization errors prevent the listener from receiving business objects even though the consumer fetched the record. Check container logs and DLT/record recovery paths, not just listener method invocation counts.

## 20. Spring Kafka: checking the listener container

With `@KafkaListener`, distinguish between the consumer client polling records and the listener method being invoked.

Example configuration:

```properties
spring.kafka.bootstrap-servers=kafka-1:9092
spring.kafka.consumer.group-id=orders-service
spring.kafka.consumer.auto-offset-reset=earliest
spring.kafka.consumer.enable-auto-commit=false
spring.kafka.consumer.properties.isolation.level=read_committed
```

Listener:

```java
@KafkaListener(
    topics = "orders",
    groupId = "orders-service",
    concurrency = "3"
)
public void consume(OrderEvent event) {
    orderService.handle(event);
}
```

Items to inspect:

- Do `spring.kafka.consumer.group-id` and `groupId` on the annotation match the expected group?
- Are `topics` or `topicPattern` exact?
- Does `concurrency` exceed the partition count?
- Does the listener container have `autoStartup=false` or remain unstarted?
- Is the container paused or stopped by lifecycle/error handlers?
- Do deserializers and message converters parse the payload properly?
- Are `DefaultErrorHandler`, retry topics, or DLTs diverting records off the main flow?
- Do profiles/environments override bootstrap, group ID, isolation level, or topics?

Use `KafkaListenerEndpointRegistry` to inspect containers by listener ID when needed. Log container status, assignments, and pause state in a controlled manner; avoid printing sensitive payloads to production logs.

## 21. Spring Kafka and group ID: annotations can override configuration

Example:

```properties
spring.kafka.consumer.group-id=orders-default
```

Yet the listener has:

```java
@KafkaListener(
    id = "orders-audit-listener",
    topics = "orders",
    groupId = "orders-audit"
)
public void audit(OrderEvent event) {
    // ...
}
```

The listener above uses group ID `orders-audit`. When checking with CLI, describe the actual running group. Inspecting only `orders-default` can falsely suggest the listener has no active members.

Keep group IDs explicit per logical consumer application. Never share one group ID across two independent listeners if both must receive every event; sharing a group splits partitions between them.

## 22. Checking consumer group rebalances

Rebalances occur when members join/leave a group, partitions change, or the coordinator must redistribute assignments.

Common causes:

- Pods/containers restarting repeatedly.
- Consumer processing a batch longer than `max.poll.interval.ms`.
- Heartbeats missing the coordinator due to GC pauses, CPU starvation, or network issues.
- Deployments scaling replicas up or down.
- Topic partition counts increasing.
- Duplicate static member IDs or old members not cleanly leaving the group.
- Differing member subscriptions.

Distinguish:

- `session.timeout.ms`: how long the coordinator waits for heartbeats before declaring a member lost.
- `heartbeat.interval.ms`: heartbeat cadence in the corresponding consumer group protocol.
- `max.poll.interval.ms`: maximum delay between polls before the consumer is considered stalled.

If a group continuously rebalances, consumers repeatedly lose assignments and cannot process steadily. Read consumer coordinator logs and group state, then locate restarting members or slow processing. Never merely raise timeouts to hide a hung handler.

## 23. Static membership and group.instance.id

Static membership assigns a consumer a stable `group.instance.id` to avoid unnecessary rebalances during brief member restarts under appropriate conditions.

If multiple instances share the same `group.instance.id`, the coordinator may fence old/new members and raise `FencedInstanceIdException`. Every static member in the same group needs a unique identity.

Check:

- Is the ID derived from a stable pod name/ordinal?
- Could two replicas accidentally receive the same hardcoded ID?
- When scaling or replacing pods, are identities updated properly?
- Are there fencing or member replacement logs?

Do not enable static membership unless uniqueness and lifecycle identity are guaranteed.

## 24. Analyzing lag without jumping to conclusions

Lag is generally understood as the difference between the group's committed offset and the end offset reported by the inspection tool. It is a useful indicator, yet does not explain every reason a consumer returns no records.

| Observation | Possible interpretation |
|---|---|
| `LAG=0`, partitions assigned | Consumer caught up to reported boundary; waiting for new records is normal |
| `LAG` growing steadily | Producer writes faster than consumer processes, consumer is paused, or not polling |
| High `LAG` yet empty `poll()` under `read_committed` | Check LSO and open transactions |
| `CURRENT-OFFSET` is `-` | Group has no committed offset; check reset policy |
| One partition has high lag, others are 0 | Key skew, partition hotspot, or uneven consumer processing |
| Group has no members | Application is not running, failed to join, or left the group |

Under `read_committed`, transactional data past LSO cannot be returned to consumers yet. Hence, never treat `LOG-END-OFFSET - CURRENT-OFFSET` as the exact count of immediately readable records. Cross-check transaction state and LSO progression.

## 25. Quick resolution decision table

| Confirmed situation | Resolution |
|---|---|
| Wrong or missing topic | Fix topic name/cluster and check producer |
| Missing leader or abnormal ISR | Investigate broker/replication before changing consumer |
| Empty assignment after multiple polls | Check group, subscription, regex, ACLs, and rebalances |
| Member has no partitions, consumers outnumber partitions | Reduce concurrency or redesign partition count |
| New group has offset `-`, reset policy is `latest` | Decide explicitly whether to replay history or read new records only |
| Committed offset equals log end | Wait for new producer records or inspect producer |
| Offset outside retained data | Determine replay policy and perform controlled offset reset |
| Consumer paused | Find pause trigger and ensure resume |
| `read_committed` stalled at LSO | Investigate uncommitted/unaborted producer transaction |
| Authorization exception | Fix ACLs/authentication using least privilege |
| Deserialization error | Fix Serde/schema or error recovery path |
| Continuous rebalances | Investigate restarts, poll interval, heartbeats, GC, and network |
| Listener not running despite consumer fetch | Inspect Spring container, filters, converters, and error handlers |

## 26. Ordered diagnostic workflow

Follow these steps sequentially to avoid mutating state before gathering evidence.

### Step 1: confirm cluster and topic

- Compare `bootstrap.servers` between producer and consumer.
- Verify the topic exists with the exact name.
- Check partitions, leaders, and ISR.
- Confirm the producer wrote records to the right topic/partitions.

### Step 2: confirm group and assignment

- Record the actual runtime `group.id`.
- Run `--describe --group` to inspect offsets/lag.
- Run `--members --verbose` to inspect partition assignments.
- Run `--state` to check whether the group is stable or rebalancing.
- Compare consumer count against partition count.

### Step 3: confirm offsets

- Determine whether the group already has committed offsets.
- Compare committed offset against position and end offset.
- Check `auto.offset.reset`.
- Search code for `seek`, `seekToBeginning`, or `seekToEnd`.
- Reset only after stopping the group, running dry-run, and confirming replay/skip impact.

### Step 4: confirm isolation level

- Read the effective `isolation.level`.
- If `read_committed`, inspect transactional producers.
- Verify transactions commit/abort and LSO advances.
- Never switch a business consumer to `read_uncommitted` just to reveal records if that violates data guarantees.

### Step 5: confirm poll and listener

- Log assignments, paused partitions, and poll results.
- Inspect exceptions, deserialization, error handlers, and DLTs.
- With Spring, check listener container lifecycle, concurrency, and filters.
- Compare processing time against `max.poll.interval.ms`.

### Step 6: change only after confirming root cause

- Fix group ID or topic subscription if misconfigured.
- Pick reset policy matching historical replay needs.
- Resume partitions if paused unintentionally.
- Complete/abort transactions through proper producer lifecycle.
- Fix ACLs or network issues.
- Perform controlled offset resets and record before/after checkpoints.

## 27. Logs and metrics to observe

In test/staging environments, enable enough logging detail to observe:

- Bootstrap servers and cluster ID (if logged by the app).
- Group ID and client ID.
- Subscription/topic pattern.
- Assigned partitions and rebalance callbacks.
- Committed offsets and positions during diagnostics.
- Pause/resume events.
- Fetch exceptions, authorization exceptions, and deserialization exceptions.
- Listener/container state and error handler paths.
- Producer transaction begin/commit/abort.

Useful consumer metrics include fetch rate/latency, records consumed rate/total, records lag, and commit latency. Exact metric/JMX MBean names depend on Kafka client version and metrics binders. Compare by client ID, group, topic/partition, and time to spot abnormal consumers or partitions.

Never log credentials, access tokens, sensitive payloads, or personal data for troubleshooting. Only enable protocol debug logging briefly and narrowly, as log volume can be massive.

## 28. Actions to avoid without evidence

- Do not reset offsets to earliest merely because the listener is not logging records.
- Do not reset to latest to "clear lag" without confirming data can be skipped.
- Do not change group IDs randomly in production; that creates a new group and can alter the starting offset.
- Do not switch `read_committed` to `read_uncommitted` if business logic requires reading only committed transactions.
- Do not add partitions just to make current consumers receive data when the cause is offsets or ACLs.
- Do not increase `max.poll.interval.ms` to mask a hung business handler.
- Do not delete topics or transaction state to unblock a consumer.
- Do not run multiple debug consumers in the production group unless you intend to alter assignments.
- Do not run `--execute` on offset resets before reviewing `--dry-run` output.

## 29. Real-world incident runbook example

**Scenario:** `orders-service` logs no processing of new orders. Producer reports successful sends; topic `orders` has 12 partitions.

1. Run `kafka-topics.sh --describe` to confirm topic, leaders, and ISR.
2. Run `kafka-consumer-groups.sh --describe --group orders-service`.
3. If `CURRENT-OFFSET` equals `LOG-END-OFFSET`, verify whether the producer wrote records after the measurement time.
4. If members lack assignments, run `--members --verbose` and compare concurrency against the 12 partitions.
5. If the group is new with no offsets, check `auto.offset.reset`. If `latest`, confirm with the business whether historical replay is needed before changing.
6. If assignments exist and the consumer uses `read_committed`, investigate open transactions and LSO.
7. If the consumer fetches yet the listener never runs, check deserializers, Spring containers, and DLTs.
8. Record root cause, before/after offsets, config changes, and verification results.

The runbook must conclude with evidence: a new test record is read, offsets advance, the listener processes cleanly, and the group returns to a stable state.

## 30. Prevention checklist

**Topic and cluster**

- [ ] Producer and consumer point to the right cluster.
- [ ] Topic name/pattern is exact.
- [ ] Partitions have healthy leaders and replica state.
- [ ] ACLs for topic and group are properly granted.

**Group and assignment**

- [ ] `group.id` is stable and matches the logical application.
- [ ] Consumer concurrency aligns with partition count.
- [ ] Assignments are observed after polling.
- [ ] No continuous rebalances.
- [ ] Unique static member IDs if used.

**Offsets**

- [ ] `auto.offset.reset` is explicitly chosen.
- [ ] Know whether the group already has committed offsets.
- [ ] No unintended `seek` calls.
- [ ] Dry-run procedure in place prior to resets.
- [ ] Idempotency/replay plan ready when re-reading data.

**Isolation and transactions**

- [ ] `isolation.level` matches the data contract.
- [ ] Producer transactions always commit or abort.
- [ ] Tooling/procedure ready to investigate open transactions and LSO.
- [ ] Do not confuse `acks=all` with transaction commit.

**Application**

- [ ] Poll loop executes regularly.
- [ ] Processing times stay within acceptable limits.
- [ ] Pause/resume logic is clearly paired.
- [ ] Deserializers, error handlers, and DLTs are monitored.
- [ ] Spring listener containers are started and not unintentionally paused.

## 31. Key takeaways

When a consumer receives no records, confirm the right cluster/topic first, then check group membership and partition assignment. Next, compare committed offset, consumer position, end offset, and `auto.offset.reset`. If the consumer uses `read_committed`, inspect open transactions and Last Stable Offset because records behind an unfinished transaction may not be returned yet.

`auto.offset.reset` applies only when no valid offset exists; it does not overwrite existing committed offsets. Having more consumers than partitions leaves excess members idle. Two applications needing all events must use distinct group IDs. `read_committed` protects business logic from aborted transactional records, so never relax isolation level just to make data appear.

Reset offsets, change group IDs, or alter isolation levels only after confirming the root cause and understanding the impact on replay, skipped data, and business correctness.

## References

- [Apache Kafka – Consumer Configs](https://kafka.apache.org/documentation/#consumerconfigs)
- [Apache Kafka – Consumer Groups](https://kafka.apache.org/documentation/#intro_consumers)
- [Apache Kafka – Design: Message Delivery Semantics](https://kafka.apache.org/documentation/#semantics)
- [Apache Kafka – Transactional Messaging](https://kafka.apache.org/documentation/#transactions)
- [Apache Kafka – Consumer API](https://kafka.apache.org/40/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html)
- [Spring for Apache Kafka – Reference](https://docs.spring.io/spring-kafka/reference/)
