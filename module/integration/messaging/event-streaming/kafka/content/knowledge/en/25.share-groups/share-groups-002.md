# Distinguishing Share Groups from Partition-Based Consumer Groups

A traditional consumer group distributes **partitions** among consumer members: within the same group, at any given time, a partition is owned by at most one consumer. A share group distributes processing rights at the **record** level: multiple share consumers can read from the same partition concurrently, while each delivered record has its acquire/acknowledge state tracked by the broker to avoid delivering the same record to multiple consumers simultaneously.

This difference makes the two models suited to different workloads. Consumer groups are ideal for per-partition processing, preserving record order within a partition, and building stateful stream processing. Share groups fit a model where multiple workers process independent records, need per-record work distribution, and require mechanisms to confirm or release records for retry.

## 1. Traditional Consumer Groups Distribute by Partition

In a standard consumer group, consumers sharing the same `group.id` coordinate to read topics. The group coordinator and partition assignor allocate partitions across members.

Key rules:

- A partition is assigned to at most one consumer member in the same group at a time.
- One consumer can receive multiple partitions if there are fewer consumers than partitions.
- If there are more consumers than subscribed partitions, some consumers will have no partitions to read.
- When members join/leave the group or subscription metadata changes, the group may rebalance and reassign partitions.
- Consumers save progress via a committed offset per topic-partition.

Example of a topic `orders` with 4 partitions:

~~~text
Consumer group: order-processors

orders-0  ─────> Consumer A
orders-1  ─────> Consumer B
orders-2  ─────> Consumer C
orders-3  ─────> Consumer D
~~~

With 4 consumers, each consumer can receive one partition. If scaled up to 6 consumers, at most 4 consumers hold partitions in the group; the remaining two sit idle. With only 2 consumers, each can receive two partitions.

The unit of distribution is the partition, not individual records. Consumer A processes records from `orders-0` in the offset order provided by the partition. This forms the foundation for in-partition ordering, although an application can still scramble completion order if it dispatches async processing and commits offsets improperly.

### Consumer Group Offset Progress

A consumer group commits the next offset to read for each partition. For instance, a committed offset of 105 means the group has confirmed progress up to before offset 105, and the next read can start from 105.

Offset commit tracks progress at the partition level. If an application processes multiple records concurrently within the same partition, it must not commit past an unfinished record; otherwise, upon restart, the consumer could skip that record. With sequential processing, the consumer typically finishes a record before committing the corresponding offset.

## 2. Share Groups Distribute by Record

A share group is a different coordinated consumer model from traditional consumer groups. Share consumers belonging to the same share group can read records from the same partition concurrently. The broker manages record delivery state and locks records handed out to a consumer, then receives processing acknowledgements.

Key characteristics:

- Multiple consumers in the same share group can receive records from a single partition concurrently.
- An acquired record retains processing ownership for the receiving consumer for the duration of the lock; other consumers do not simultaneously receive the same locked record.
- Consumers confirm processed records, release records to allow retries, or reject records according to API semantics.
- If a consumer disappears or fails to acknowledge before the lock expires, the record can be redelivered.
- The broker tracks individual record state within the share group rather than relying solely on a single sequential committed offset per partition like classic consumer groups.

Using the same `orders` topic with 4 partitions, but with 6 share consumers:

~~~text
Share group: order-workers

orders-0 ──┬──> Share consumer A receives record offset 10
           ├──> Share consumer B receives record offset 11
           └──> Share consumer C receives record offset 12

orders-1 ─────> Share consumer D receives record offset 7
orders-2 ─────> Share consumer E receives record offset 21
orders-3 ─────> Share consumer F receives record offset 4
~~~

This diagram only illustrates that multiple consumers can process different records from the same partition. How the broker selects specific records and consumers also depends on available records, locks, acquisition limits, group state, and the implementation version.

Crucially: the share group does not exclusively assign `orders-0` to A. B and C can still process other records from that partition. However, the same locked record is never delivered concurrently to multiple consumers in the group.

## 3. Direct Comparison by Distribution Unit

| Criterion | Consumer group | Share group |
|---|---|---|
| Distribution unit | Partition | Record |
| Partition ownership | One consumer member in the group at a time | Not exclusive to one consumer; multiple members can read the same partition |
| Record ownership | Follows the consumer owning the partition | Broker acquires/locks the record for a single consumer |
| Progress | Committed offset per topic-partition | Per-record acknowledgement state within the share group |
| Processing confirmation | Commit offset | Acknowledge record |
| Retrying a single record | Application typically manages via pause/seek/retry topics or custom logic | Can release the record or let the lock expire for redelivery |
| Ordering | Read order within the partition; application must avoid concurrent processing that breaks completion order | Multiple consumers process records from the same partition; do not rely on business completion order |
| Parallelism beyond partition count | Cannot have multiple active consumers reading one partition in the same group | Multiple share consumers can process a partition concurrently at the record level |
| Best suited for | Stream processing, key-based processing, stateful aggregation/joins | Work queues, background workers, and independent record processing |

Consumer groups and share groups are two distinct group/protocol types with different semantics. You cannot simply change a `group.id` value in a traditional consumer application and expect offset commits and partition assignments to behave like a share group; you need a client API, broker, and configuration that support share consumption.

## 4. Record Lifecycle in a Share Group: Acquire and Acknowledge

The broker needs to know which records are currently in-flight, which are completed, and which need redelivery. At a conceptual level, the lifecycle looks like this:

~~~mermaid
stateDiagram-v2
    [*] --> Available
    Available --> Acquired: Consumer receives record
    Acquired --> Acknowledged: ACCEPT
    Acquired --> Available: RELEASE
    Acquired --> Available: Lock expired / consumer disconnected
    Acquired --> Rejected: REJECT
    Acknowledged --> [*]
    Rejected --> [*]
~~~

Internal state names and exact transition details depend on the Kafka version. This diagram focuses on the semantics observable via the API:

- **Acquire:** the broker delivers a record to a share consumer and holds a lock while the consumer processes it.
- **Accept:** the consumer confirms successful processing; the broker marks the record complete within the share group.
- **Release:** the consumer releases the record, typically due to a temporary error; the record can be redelivered to another consumer.
- **Reject:** the consumer rejects the record; this is a terminal failure decision not to continue normal retries. Verify the specific API/version semantics and handle DLQ routing yourself if you want to retain failed records.
- **Lock timeout:** if the consumer does not acknowledge on time, the record can return to a state eligible for redelivery.

The Share API provides acknowledgement types such as `ACCEPT`, `RELEASE`, and `REJECT`. Check the documentation for your exact client/broker version to confirm detailed behavior, lock limits, delivery counts, and handling of rejected records.

## 5. Example: Success, Retry, and Unrecoverable Errors

Suppose a worker processes invoice-sending events:

1. Receive the record and acquire the lock.
2. Check the event ID, execute idempotent business logic, and persist the result.
3. On success, acknowledge `ACCEPT`.
4. If the database is temporarily unavailable, acknowledge `RELEASE` so the record can be redelivered.
5. If the payload is permanently invalid, record the error details into a DLQ via a controlled flow and then acknowledge `REJECT`.

Pseudocode:

~~~java
for (ShareRecord record : shareConsumer.poll(timeout)) {
    try {
        processIdempotently(record);
        shareConsumer.acknowledge(record, ACCEPT);
    } catch (TransientProcessingException e) {
        shareConsumer.acknowledge(record, RELEASE);
    } catch (PermanentDataException e) {
        publishToDeadLetterTopicIdempotently(record, e);
        shareConsumer.acknowledge(record, REJECT);
    }
}
~~~

This is pseudocode illustrating the processing flow, not directly compilable Java. Class names, poll syntax, and acknowledge signatures must match the Share Consumer API of the Kafka version in use.

Do not acknowledge `ACCEPT` before critical side effects are durable. If you acknowledge first and processing fails afterward, the broker may consider the record complete and not redeliver it. Conversely, if the side effect succeeds but the consumer crashes before acknowledging, the record may be redelivered. Therefore, consumers still need an idempotency key or unique constraint in the target system.

### Delivery Count and Poison Records

Share groups can track how many times a record has been delivered. The delivery count helps identify records that fail repeatedly and supports poison record handling policies. Thresholds, counter increment behavior, and actions upon exceeding the limit depend on broker configuration and version.

Do not assume share groups automatically create a DLQ. The application should design for:

- Transient errors: release to retry, with appropriate limits and backoff.
- Permanent errors: write to a DLQ or quarantine before rejecting.
- Retry exhaustion: alert, route into an error-handling flow, and avoid infinite loops.
- Redelivered records: ensure side effects are idempotent by event ID.

## 6. Ordering: The Most Important Difference When Choosing a Model

A consumer group preserves partition ownership for a single member, allowing the consumer to read records in partition offset order. If an event's key maps deterministically to the same partition, the application can rely on that ordering to process state by key.

A share group allows multiple consumers to process different records from the same partition. For example, record offset 100 is delivered to A and offset 101 to B. B may finish and acknowledge before A. If both records relate to the same order or account, side effects can occur out of business order.

Therefore:

- Do not use a share group if you need to guarantee that a given key is always processed sequentially without extra synchronization mechanisms.
- If using a share group for related records, design business locks, optimistic concurrency/version checks, or per-entity serialization at the processing layer.
- If you simply need independent records to finish quickly, a share group can utilize multiple workers better.

A consumer group also does not automatically guarantee side effects complete in order if the application dispatches multiple records from one partition for asynchronous processing. Ordering in Kafka is log order; the application must preserve processing/commit order if required by business logic.

## 7. Scaling Consumer Count and Throughput Limits

With a traditional consumer group, the number of active consumers able to read a topic in a group is capped by the number of assigned partitions. Adding consumers beyond the partition count adds no parallelism for that topic.

With a share group, multiple consumers can share records within the same partition, so the consumer count is not strictly tied one-to-one with partitions. This helps when records take a long time to process and are independent. However, adding consumers indefinitely does not increase throughput infinitely.

Remaining bottlenecks include:

- Read throughput from brokers and topic partition count.
- Number of records the broker allows to be acquired/in-flight within the share group.
- Lock duration, acknowledgement latency, and redelivery frequency.
- CPU, connection pools, and downstream databases/APIs.
- Record size, batch/fetch behavior, and network.
- Share group coordinator/state management and version-specific broker limits.

Example with 4 partitions and 12 workers:

| Model | Result |
|---|---|
| Consumer group | At most 4 active consumers for this topic in the group; remaining consumers hold no partitions |
| Share group | Multiple workers can concurrently process records from the 4 partitions; throughput still depends on record availability, brokers, and downstream systems |

Benchmark using data with production-like key distribution and processing times. Measure throughput, p95/p99 latency, redeliveries, lock expiry, in-flight record counts, and downstream load before scaling up workers.

## 8. Rebalancing and Consumer Failures

### Consumer Group

When a consumer joins or leaves a group, the coordinator may trigger a rebalance. Partitions are revoked from old consumers and assigned to new ones. Consumers must stop processing safely, commit appropriate offsets, and release partition-bound resources. During a rebalance, throughput may drop or pause.

### Share Group

A share group also manages membership and consumer state, but record distribution does not rely on giving one member exclusive ownership of an entire partition. Acquired records have their own individual state/locks. If a consumer dies or fails to acknowledge, records can be redelivered when locks expire or via broker recovery mechanisms.

Applications must handle these scenarios:

- Worker dies after receiving a record but before side effects complete.
- Worker completes side effects but dies before acknowledging.
- Lock expires while processing is still running.
- Record is redelivered while the previous attempt may still be executing side effects.
- Multiple records related to the same entity are processed concurrently.

Set processing timeouts appropriate to the lock duration and design idempotent side effects. If work can exceed the lock timeout, adopt a supported API strategy for renewing or bounding execution time; never assume locks extend indefinitely.

## 9. Offset Commits and Record Acknowledgements Are Not the Same

| Question | Consumer group | Share group |
|---|---|---|
| How is progress marked? | Commit the next offset for each partition | Acknowledge each record's individual state |
| Can one record be confirmed while an earlier record is unfinished? | Application can read/process in parallel, but offset commits must avoid skipping gaps | Yes; records are acknowledged independently |
| Retrying a failed record | Usually requires seek/pause, retry topics, or application logic | Can release the record for broker redelivery |
| After restart | Resumes from committed offset or offset reset policy | Broker relies on share group record states and unacknowledged records |

Suppose a consumer group reads partition offsets 10, 11, 12. If 10 and 12 finish while 11 is still pending, committing offset 13 could cause 11 to be skipped after a restart. The application must track contiguous completion before committing.

In a share group, records 10 and 12 can be acknowledged independently of record 11. This fits record-level work distribution well, provided the application accepts completion out of offset order.

Do not use consumer group committed-offset inspection tools to judge the full processing progress of a share group. Share groups maintain their own delivery/acknowledgement state; monitoring tools must support share groups for the running Kafka version.

## 10. When Should You Choose a Consumer Group?

Choose a consumer group when:

- Per-partition ordering or stable key-partitioned ordering is required.
- Stateful processing such as aggregations, joins, windows, KTables, or Kafka Streams is used.
- You want each partition to have a single consumer owner within the group.
- The application relies on committed offsets for resume/replay.
- You want to use the traditional consumer group ecosystem, frameworks, and standard monitoring tools.

Examples:

- Order events processed by `orderId`, requiring ordered state transitions.
- Payment ledgers requiring sequential appends per account partition.
- Kafka Streams applications building stateful aggregations or joins.
- Projection consumers needing sequential per-key record processing.

## 11. When Should You Choose a Share Group?

Choose a share group when:

- Records are relatively independent and strict ordering among records in the same partition is not required.
- Multiple workers need to share work at the record level instead of waiting on partition assignment.
- Processing time varies per record and flexible load distribution is needed.
- You want the broker to manage record acquisition, acknowledgement, and redelivery.
- Side effects can be made idempotent and redelivered records can be handled safely.

Examples:

- Workers generating thumbnails for independent images.
- Batch processing of independent record checks.
- Sending notifications for events that do not require per-entity ordering.
- Background tasks processing individual records with per-record retries and no sequential per-partition state.

A share group is not a default replacement for consumer groups. If the data requires per-key ordering, joins/stateful processing, or uses consumer frameworks without share API support, consumer groups remain the better choice.

## 12. Decision Matrix

| Requirement | Consumer group | Share group |
|---|---|---|
| One consumer owns a partition at a time | Yes | No |
| Multiple consumers process one partition concurrently | Not within the same group | Yes, at the record level |
| Natural per-partition ordering | Better suited | Should not be assumed |
| Independent per-record acknowledgement | Not the primary offset model | Yes |
| Release a single record for retry | Requires application retry logic | Has release semantics |
| Active workers exceeding partition count | Does not increase partition parallelism | Possible |
| Stateful stream processing | Suitable | Usually unsuitable |
| Work queue with independent records | Usable, but requires partitioning | Suitable when broker/client support it |
| Existing consumer tools/frameworks | Broad support | Check share API support |

## 13. Version Conditions and Compatibility

Share groups are a newer feature than traditional consumer groups. Before deploying, verify:

1. The Kafka broker version supports share groups and the feature is enabled per release requirements.
2. The Kafka client version provides a compatible Share Consumer API.
3. Brokers, clients, and integration libraries (Spring/frameworks) share compatible support.
4. Admin tools, monitoring, ACLs, and quotas understand share groups.
5. Production environments have proper configuration for share group coordinator/state and in-flight record limits.

Support status, broker configs, APIs, and stability levels can differ across Kafka versions. Do not copy properties or code samples from another release without checking documentation for the exact broker/client version. Specifically, do not assume standard Kafka client consumers or Spring Kafka listener containers automatically switch to share semantics.

## 14. Migrating from a Consumer Group to a Share Group

Do not treat migration as merely changing a group ID. Re-evaluate the semantics:

1. Determine whether current ordering is a business requirement.
2. Verify whether side effects are idempotent upon record redelivery.
3. Transition from offset commits to per-record acknowledge/release/reject.
4. Design timeout/lock, retry, delivery count, and DLQ policies.
5. Confirm broker/client/framework support for share groups.
6. Test in parallel in a staging environment with matching data distributions.
7. Reconcile processed records and pending records before cutting over production traffic.

A consumer group and a share group can read the same topic concurrently as two independent groups, maintaining separate progress. If running in parallel for testing, each group can trigger its own side effects; use a test destination or block side effects to avoid duplicate business processing.

## 15. Monitoring and Troubleshooting

For consumer groups, monitor:

- Partition assignments per member.
- Committed offsets and consumer lag per partition.
- Rebalance count/time, poll interval, and commit latency.
- Processing latency and record errors.

For share groups, add:

- Number of acquired and in-flight records.
- Acknowledgement rates broken down by ACCEPT/RELEASE/REJECT.
- Redelivery counts and delivery count distribution.
- Lock timeouts/expired acquisitions.
- Time from acquire to acknowledgement.
- Number of rejected or DLQ-routed records.
- Throughput per share consumer and load skew across workers.

Metric names and reporting tools vary by Kafka release. Verify actual metrics on the deployed version rather than assuming all consumer group tools display share group state.

| Symptom | Possible cause | Resolution |
|---|---|---|
| Consumer group has idle members | Member count exceeds partition count | Reduce members or increase partitions if appropriate |
| Share group redeliveries increase | Worker crashes, processing exceeds lock timeout, or missing acknowledgements | Check processing duration, locks, and downstream errors |
| Duplicate side effects | Worker succeeded but died before acknowledging | Use event IDs/unique constraints and idempotent processing |
| Uneven load across share workers | Varying processing times, acquisition limits, or broker load | Monitor per-consumer in-flight counts and latency |
| Related records complete out of order | Multiple consumers processing the same partition | Switch to a consumer group or add per-entity serialization |
| High record rejection rate | Permanently invalid payloads or wrong validation rules | Check DLQ, contract, and reject rules |

## 16. Common Misconceptions

- **"A share group is a consumer group with multiple consumers on one partition."** Share groups use record acquisition/acknowledgement; consumer groups use partition assignment and offset commits.
- **"A single record can be processed by two share consumers at the same time."** An acquired record is locked for the receiving consumer; duplicates can arise during redelivery after a release/timeout, not concurrent ownership of the same acquisition.
- **"Share groups preserve ordering just like consumer groups."** Multiple consumers can process different offsets of the same partition and finish out of order.
- **"Share groups do not need idempotency."** Records can be redelivered if a worker fails or a lock expires.
- **"Adding consumer group members beyond partition count always increases throughput."** In traditional consumer groups, excess members get no partitions; share groups enable record sharing within the same partition.
- **"Share groups automatically create a DLQ."** DLQs and poison record handling processes still need to be designed.
- **"Changing the group ID completes the migration."** You must change the client API, acknowledgements, retries, and verify version support.
- **"Share groups fit every workload."** Workloads needing ordering, stateful processing, or frameworks lacking share API support should continue using consumer groups.

## 17. Production Checklist

- [ ] Determined whether the workload needs partition ownership or record-level work sharing.
- [ ] Evaluated per-partition/key ordering and stateful processing requirements.
- [ ] Verified broker and client versions support share groups; checked features/configs.
- [ ] Verified Share consumer API is supported by the framework/runtime or via a tested adapter.
- [ ] Record processing uses an idempotency key and tolerates redelivery.
- [ ] ACCEPT is sent only after critical side effects are durable.
- [ ] RELEASE has appropriate retry/backoff and limits.
- [ ] REJECT has a quarantine/DLQ and audit process.
- [ ] Lock timeout matches processing latency; lock expiry alerting is configured.
- [ ] Monitoring covers acquire, in-flight, acknowledgement, redelivery, and delivery counts.
- [ ] Tested worker crashes before/after side effects and before/after acknowledgement.
- [ ] Tested slow records, poison records, and downstream outages.
- [ ] Avoided using share groups for data needing per-entity ordering without additional serialization.
- [ ] Established migration, replay, rollback, and reconciliation plans.

A consumer group distributes partitions among consumer members and tracks progress via per-partition committed offsets. A share group allows multiple consumers to process a partition concurrently at the record level, using acquire/lock and acknowledgements to track success, retry, or rejection per record. Choose the model based on ordering requirements and business error-handling needs: partition-oriented stream processing typically fits consumer groups, while record-oriented work distribution fits share groups once brokers, clients, and the ecosystem support them.
