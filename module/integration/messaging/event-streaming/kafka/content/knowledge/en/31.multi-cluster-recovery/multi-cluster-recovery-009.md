# Ordering, Duplicates, and Key Conflicts Across Multiple Clusters

When a Kafka system spans multiple clusters, data can be written in multiple places, replicated asynchronously, consumers can move regions during failover, and the same business action can appear multiple times on the target cluster. Three issues requiring explicit design are event **ordering**, handling **duplicates**, and **key conflicts** on concurrent updates.

Kafka guarantees ordering within one partition of one cluster. Kafka does not create a global order across multiple partitions or across independent clusters. MirrorMaker 2 (MM2) copies records and supports checkpoint/offset syncing for multi-cluster scenarios, yet asynchronous replication is not a synchronous distributed transaction and does not eliminate all duplicates. If both clusters write to the same logical key, applications need rules governing writers, versions, and how data is merged.

## 1. Three Distinct Problems to Separate

| Problem | Question | Primary Mitigation |
|---|---|---|
| Ordering | Which event must be processed first? | Partition key, aggregate version, single-writer, or sequencing |
| Duplicate | Can the same event be processed multiple times? | Stable event ID, idempotent consumer, inbox/deduplication |
| Conflict | Given two different updates for the same key, which wins or how are they merged? | Writer ownership, fencing epoch, version check, merge policy |

The three problems are related but do not replace one another. Deduplication eliminates re-applying the same event ID; it does not decide how two distinct event IDs for the same aggregate should be ordered. Ordering preserves sequence within one stream; it does not resolve two independent writers concurrently updating a key. Conflict resolution requires explicit business semantics.

## 2. Scope of Ordering Guaranteed by Kafka

Within a topic-partition, Kafka assigns monotonically increasing offsets to appended records. Consumers read a partition in offset order. This is the fundamental ordering boundary.

~~~mermaid
flowchart LR
    subgraph P0[orders.events - partition 0]
        A[offset 10] --> B[offset 11] --> C[offset 12]
    end
    subgraph P1[orders.events - partition 1]
        D[offset 7] --> E[offset 8] --> F[offset 9]
    end
~~~

Kafka defines no before/after relationship between offset 12 in partition 0 and offset 7 in partition 1. Two partitions can be consumed in parallel and finish in different orders.

| Scope | Ordered? | Notes |
|---|---|---|
| Single partition | Yes, by log offset | Append order within the partition |
| Multiple partitions in same topic | No total order | Consumers may process in parallel |
| Two different topics | No total order | Do not infer order from timestamps alone |
| Two independent clusters | No global order | Each cluster has separate logs and offsets |
| Two producers writing one partition | Has append order, unaware of business causal order | Broker append order may differ from desired business order |

If the business requires ordering per order, account, or aggregate, place events for the same aggregate into the same partition and carry version/sequence inside the events. If system-wide total order is required, there must be a single sequencer or writer; adding partitions or clusters never creates total order.

## 3. Keys Determine Partitions and Per-Aggregate Ordering

Producers typically select partitions from the record key. With the default partitioner, the key is serialized to bytes and hashed to choose a partition. Events sharing a key usually land in the same partition while the topic, partition count, and partitioner remain unchanged.

Example:

~~~java
ProducerRecord<String, OrderEvent> record =
    new ProducerRecord<>(
        "orders.events",
        event.orderId(),
        event
    );
~~~

If the key is `orderId`, events for the same order can be read in offset order within the same partition. Do not use a trace ID or random UUID as the key when per-order ordering is needed.

### Conditions for Meaningful Key-Based Ordering

- All producers use the same key serialization rule.
- All producers use compatible partitioning strategies.
- Partition count does not change arbitrarily during an aggregate's lifetime.
- Events for the same aggregate are not emitted concurrently by uncoordinated writers.
- Consumers process records in strict order or use version guards when concurrency exists.

Increasing partition count can cause keys to hash to different partitions for new records. Earlier events of an aggregate remain in the old partition while newer events land elsewhere; Kafka has no mechanism to stitch ordering across two partitions. If scaling partitions is necessary, consider creating a new topic, controlled migration, or a partitioner with stable mapping.

## 4. Producer Retries and Ordering Within One Cluster

Producers can retry upon transient network or broker errors. An idempotent producer uses a producer ID and sequence numbers so brokers detect retries within a producer session/protocol scope.

Configuration example:

~~~properties
acks=all
enable.idempotence=true
retries=2147483647
~~~

Exact values and constraints depend on the Kafka client version. With an idempotent producer, maintain compatible settings required by the client; do not set `max.in.flight` or `retries` contrary to your client version's contract.

Idempotence prevents duplicates caused by protocol retries of the same producer. It does not eliminate:

- An application resending the same event from a different producer instance/session.
- Two services emitting the same business event.
- Consumers reprocessing after a crash.
- MM2 re-replicating records after restarts or replays.
- An event published to two independent clusters.

An idempotent producer also does not establish business ordering between two independent producers. If producer A creates `OrderCreated` and producer B creates `OrderPaid`, a business mechanism must enforce valid event versions or state transitions.

## 5. Multi-Cluster Topologies: Active-Passive and Active-Active

### Active-Passive

One cluster is the primary write destination (`primary`); the other cluster receives replication and is used during failover.

~~~mermaid
flowchart LR
    A[Applications] --> P[(Primary Kafka)]
    P -->|MM2 asynchronous replication| D[(DR Kafka)]
    D -->|Failover after fencing primary| C[Consumers in DR]
~~~

The advantage is a single authoritative write source at a time, reducing key conflicts and simplifying ordering. The disadvantage is replication lag; when primary fails, unreplicated data may be absent on DR.

### Active-Active

Both clusters accept writes from applications in their own regions and replicate data reciprocally or through an aggregation layer.

~~~mermaid
flowchart LR
    A[Region A apps] --> KA[(Kafka A)]
    B[Region B apps] --> KB[(Kafka B)]
    KA -->|Replicate| KB
    KB -->|Replicate| KA
    KB --> CA[Region B consumers]
    KA --> CB[Region A consumers]
~~~

Active-active lowers write latency near applications, but introduces split-brain, duplicate, and conflict challenges. If both regions write the same aggregate, local offsets and timestamps are insufficient to pick the right update.

### Choosing Topology by Semantics

| Requirement | Commonly Suitable Model |
|---|---|
| Single write source, DR standby | Active-passive |
| Each tenant/aggregate has a home region | Sharded active-active, single-writer per key |
| Multiple regions concurrently update same entity | Active-active with explicit version/merge semantics |
| Isolation and low RPO needed | Separate clusters with replication and failover orchestration |
| Global total order required | Single sequencer/writer authority; do not rely solely on MM2 |

Do not choose active-active merely because you have two clusters. Without business conflict-resolution rules, active-passive is far easier to operate and verify.

## 6. MirrorMaker 2 and Replication Flows

MirrorMaker 2 is built on Kafka Connect and comprises three main connectors:

- `MirrorSourceConnector`: reads records from the source cluster and writes them to the target cluster.
- `MirrorCheckpointConnector`: emits checkpoints mapping consumer group offsets between source and target.
- `MirrorHeartbeatConnector`: emits heartbeats to monitor connectivity and the replication path.

MM2 copies records asynchronously. Source offsets and target offsets do not necessarily match; the target may hold locally written records, other replicated records, or independent history.

Conceptual configuration example:

~~~properties
clusters = primary, dr

primary.bootstrap.servers = kafka-primary-1:9092,kafka-primary-2:9092
dr.bootstrap.servers = kafka-dr-1:9092,kafka-dr-2:9092

primary->dr.enabled = true
primary->dr.topics = orders[.]events|payments[.]events

replication.factor = 3
replication.policy.class = org.apache.kafka.connect.mirror.DefaultReplicationPolicy

primary->dr.emit.checkpoints.enabled = true
primary->dr.emit.heartbeats.enabled = true
~~~

This is an illustrative configuration; connector properties, internal topic replication factors, security, and naming must align with your deployed Kafka/MM2 version. Topic regexes can replace name lists; review regexes carefully to avoid replicating internal or out-of-scope topics.

### Replication Is Not Synchronous Commit

A producer receiving an ACK from primary does not mean the record has been written in DR. MM2 needs time to read the source, pass through Connect, and produce to the target. Within the lag window, failing over to DR can lose unreplicated records.

Actual RPO depends on:

- Replication latency and backlog.
- Source/target throughput.
- Network bandwidth and packet loss.
- Connect task availability/restarts.
- Target broker capacity, ISR, and disk.
- Topic filtering and serialization/ACL errors.

Measure replication lag per partition and record age; do not rely solely on `RUNNING` connector state.

### Ordering When Replicating a Source Partition

When MM2 reads records from one source partition in order and writes them sequentially to the corresponding target partition, relative order within that source partition stream can be preserved. This does not create global order across source partitions, nor does it order local records written directly by producers to the target interleaved with mirrored records.

If the target topic has an incompatible partition count or mapping, or an aggregation tier redistributes records, never assume the same aggregate remains on the same partition. For workloads requiring ordering, verify which target partition each source partition maps to, maintain compatible partition topologies, and test ordering after replication.

## 7. Remote Topic Naming and Avoiding Replication Loops

MM2's `DefaultReplicationPolicy` typically prepends the source alias to target topic names, for example:

~~~text
Source cluster primary:
  orders.events

Target cluster dr:
  primary.orders.events
~~~

Remote topic names identify origin and help avoid replication loops. In bidirectional topologies, do not arbitrarily replace it with `IdentityReplicationPolicy` or strip prefixes so all clusters write to one topic; you must explicitly design loop prevention and topic ownership.

If you want to merge data from multiple clusters into one logical topic, build a dedicated aggregation/bridge stage. That merge layer must define origin, event ID, key, version, and conflict policy—not just rename topics.

Do not replicate all topics blindly. Internal topics, checkpoint topics, heartbeat topics, offset-sync topics, and operational topics have specific semantics. Include/exclude configs must be reviewed.

## 8. Source Offsets, Target Offsets, and Checkpoints

An offset is a position within a partition of one cluster. Offset 500 on source does not mean the matching record sits at offset 500 on target.

MM2 emits `offset-sync` records mapping source offsets to target offsets and `checkpoints` representing consumer group progress. These mappings are used when migrating consumers to another cluster.

~~~mermaid
flowchart TD
    A[Source topic partition offset] --> B[MM2 replication]
    B --> C[Target topic partition offset]
    A --> D[Offset-sync mapping]
    D --> E[Checkpoint for consumer group]
    E --> F[Translate/reset target group offset]
~~~

Key takeaways:

- Never copy a source committed offset to the target as a raw integer assuming it is right.
- Checkpoints are emitted periodically; they may not immediately reflect the latest state.
- Mappings depend on replicated records and offset-sync history.
- Consumer groups must migrate using a workflow suited to your MM2 version.
- If checkpoints are missing or stale, choose replay/skip per RPO and business policy.

Before failover, save current committed offsets and inspect checkpoint age. When using `sync.group.offsets.enabled`, confirm connectors have permissions and target groups meet version-specific sync conditions; never enable bidirectional offset sync without an ownership plan.

## 9. Why Do Duplicates Appear Across Multiple Clusters?

Duplicates can arise at multiple boundaries:

1. A producer sends a record and loses the response; retries or application resends occur.
2. A consumer completes side effects yet crashes before committing offsets.
3. MM2 writes to the target before recording source progress; after restart, records can be re-replicated.
4. Failover occurs while source and target both receive events during transition.
5. Both clusters emit the same logical event with the same event ID.
6. Replay/backfill resends previously processed records.

~~~mermaid
sequenceDiagram
    participant S as Source Kafka
    participant M as MirrorMaker 2
    participant T as Target Kafka
    M->>S: Fetch source record R
    M->>T: Produce R
    T-->>M: ACK
    Note over M: Connector restart before source progress is recorded
    M->>S: Fetch R again
    M->>T: Produce R again
    T-->>M: ACK
    Note over T: Target may contain duplicate logical event
~~~

This is the duplicate window in an at-least-once model. Treat the replication path as at-least-once unless you have configured, verified, and tested `exactly-once source` semantics supported by your exact connector/version. Do not treat `RUNNING` connectors or producer idempotence as proof that the entire pipeline cannot produce duplicates.

## 10. Distinguishing Idempotence Layers

| Mechanism | What Does It Protect Against? | What Does It NOT Protect Against? |
|---|---|---|
| Idempotent producer | Producer protocol retries within producer identity/sequence scope | Duplicates from app resends, consumer replays, or dual clusters |
| Kafka transactions | Atomic consume-transform-produce and offset commits in supported single-cluster transactions | Atomic commits with external databases or cross-cluster transactions |
| Stable event ID | Identifying the same logical event across retries/replication/replay | Preventing duplicates unless consumers store/check IDs |
| Idempotent consumer/inbox | Avoiding re-applying side effects for already-processed events | Resolving different event IDs conflicting on the same aggregate |
| Aggregate version | Detecting stale/out-of-order updates | Choosing a writer when two regions generate the same valid version |

Kafka exactly-once semantics are useful inside Kafka-to-Kafka pipelines with proper transactions and `read_committed` consumers. They do not turn an entire system spanning databases, HTTP services, and two clusters into one distributed transaction.

## 11. Event IDs Must Remain Stable Across Replication and Retries

Every logical event should receive an event ID generated once at origin and preserved through retries, outbox, replication, and replays.

An event envelope might look like:

~~~java
public record EventEnvelope<T>(
    String eventId,
    String aggregateId,
    long aggregateVersion,
    String originCluster,
    long writerEpoch,
    Instant occurredAt,
    String eventType,
    int schemaVersion,
    T payload
) {}
~~~

Fields explained:

- `eventId`: logical event identifier, unchanged across retries/replication.
- `aggregateId`: business key requiring ordering.
- `aggregateVersion`: monotonically increasing version per aggregate.
- `originCluster`: cluster that originally emitted the event.
- `writerEpoch`: writer fencing generation if applicable.
- `occurredAt`: business timestamp, metadata only; never treat as absolute order.
- `eventType`/`schemaVersion`: contract and compatibility.

You can store source topic/partition/offset in metadata during replication for investigation, but source coordinates do not replace `eventId`. The same event may be republished at a different offset; `eventId` still identifies the same logical event.

Never generate a new event ID on each retry. If every retry gets a new ID, consumers cannot recognize duplicates of the same business action.

## 12. Idempotent Consumers Using an Inbox

When consumers write to a database, a common pattern stores `eventId` in an inbox table with a unique constraint inside the same transaction as the business mutation.

~~~sql
CREATE TABLE processed_events (
    event_id VARCHAR(100) PRIMARY KEY,
    aggregate_id VARCHAR(100) NOT NULL,
    aggregate_version BIGINT NOT NULL,
    origin_cluster VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL
);
~~~

With PostgreSQL:

~~~sql
INSERT INTO processed_events (
    event_id,
    aggregate_id,
    aggregate_version,
    origin_cluster,
    processed_at
)
VALUES (
    :event_id,
    :aggregate_id,
    :aggregate_version,
    :origin_cluster,
    CURRENT_TIMESTAMP
)
ON CONFLICT (event_id) DO NOTHING;
~~~

Inside the same database transaction:

1. Insert the event ID into the inbox.
2. If the insert creates no new row, the event was already processed; skip duplicate side effects.
3. If the insert succeeds, check `aggregateVersion`.
4. Apply the business change.
5. Commit the database transaction.
6. Only then commit the Kafka offset or ACK per the consumer mechanism.

If the process crashes after the DB commit but before the offset commit, the record is redelivered; the inbox unique constraint prevents side effects from applying again. If you commit Kafka offsets before the DB transaction, a crash can lose side effects because the broker already recorded progress.

If the same `eventId` arrives with a different payload hash, do not silently ignore it. Record an integrity conflict and route it for investigation.

## 13. Aggregate Versions to Detect Out-of-Order Events

Event IDs handle duplicates; aggregate versions handle per-entity ordering. For example, an order emits:

~~~text
OrderCreated  version=1
OrderPaid     version=2
OrderShipped  version=3
~~~

The consumer can store the current version and accept only valid transitions:

~~~sql
UPDATE orders
SET status = :new_status,
    version = :incoming_version
WHERE order_id = :order_id
  AND version = :incoming_version - 1;
~~~

If the update affects zero rows, the event may be duplicate, stale, or missing a prior version. Distinguish:

- Incoming version less than or equal to current version: duplicate/stale event; check event ID and history.
- Incoming version greater than `current version + 1`: missing prior event; wait/retry/reconcile.
- Two distinct events sharing the same aggregate version: conflict or producer bug; quarantine for investigation.

Do not rely solely on timestamps to decide which event is newer. Clocks across clusters/hosts can drift; timestamps may reflect send time rather than business commit order.

## 14. Ordering When Consumers Process in Parallel

Kafka preserves fetch order per partition, yet an application can break ordering if it dispatches individual records across multiple threads and lets them finish in arbitrary order.

For instance, a partition holds versions 1, 2, 3, but an executor finishes 2, 3, 1. Without a version guard on side effects, state can regress backward.

Options:

- Process sequentially per partition.
- Use a keyed executor so the same aggregate always enters the same worker lane.
- Use aggregate versions and compare-and-set in the database.
- Use bounded concurrency while serializing side effects by key.
- Commit offsets only after preceding records in the partition finish per exact semantics.

Never commit offsets past records that have not completed successfully when safe replay matters. With asynchronous listeners, understand framework acknowledgment and commit semantics; a listener returning does not necessarily mean background tasks finished.

## 15. Key Conflicts When Two Clusters Write Concurrently

Suppose clusters A and B both have topic `orders.events` and both receive updates for `order-42`:

~~~text
Cluster A:
  order-42, version=12, status=PAID

Cluster B:
  order-42, version=12, status=CANCELLED
~~~

Two events share a key yet carry different payloads. Kafka cannot know which business outcome is valid. If the two streams are merged, append order on the target reflects only network arrival order, not causality or business decisions.

Common causes:

- Both regions handle the same command due to retried requests.
- A network split leaves both regions accepting writes.
- Failover happened without fencing the old primary.
- Both writers generate the next version from the same state snapshot.
- Bidirectional replication loops or reprocesses events.

The best solution is minimizing how many writers can update the same aggregate. When impossible, establish a conflict-resolution policy approved by the domain owner.

## 16. Strategy 1: Single-Writer per Key or Shard

Each aggregate/key has a single owning cluster or writer authority at a time. Other regions can read copies, but never write that key directly.

Example:

~~~text
hash(aggregateId) -> ownership shard
shard 0..4999    -> cluster A
shard 5000..9999 -> cluster B
~~~

Advantages:

- Straightforward ordering.
- Few conflicts requiring merges.
- Consumers can enforce sequential aggregate versions.

Disadvantages:

- Requires routing/ownership metadata.
- Failover requires transferring ownership and fencing old writers.
- One region losing connectivity can temporarily block writes for some keys.

Single-writer does not necessarily mean one cluster for the entire system; ownership can be partitioned by tenant or aggregate shard.

## 17. Strategy 2: Fencing Epochs and Writer Leases

During failover, a dangerous hazard is the old primary recovering and continuing to write after DR became the new primary. That is split-brain.

A writer lease can issue monotonically increasing epochs:

~~~text
Cluster A owns order-42 at epoch 7
Failover grants cluster B epoch 8
Cluster A resumes with epoch 7 -> reject
Cluster B writes with epoch 8 -> accept
~~~

Consumers/state stores verify the epoch and reject stale writer epochs. Epochs must be issued by a consistent external authority across both clusters or a consensus-backed ownership mechanism; never let each cluster increment epochs independently.

Kafka `transactional.id` and producer fencing protect producer identity within one Kafka cluster. They do not automatically fence producers in another cluster. Cross-cluster fencing requires an ownership/lease coordinator plus validation at state stores or downstream systems.

## 18. Strategy 3: Version Checks and Compare-and-Set

When state lives in a database, use optimistic concurrency:

~~~sql
UPDATE account_balance
SET balance = :new_balance,
    version = :incoming_version
WHERE account_id = :account_id
  AND version = :expected_previous_version;
~~~

Only an update matching the expected version succeeds. Out-of-order or conflicting same-version events will not overwrite current state.

When an update fails:

1. Read the current version.
2. Compare event version and event ID.
3. Classify as duplicate, stale event, gap, or true conflict.
4. Wait/retry if a preceding version is missing.
5. Quarantine if two distinct events share the same version.
6. Log a conflict record and alert the owner if a business decision is required.

Version checks require authoritatively issued versions. If two clusters independently generate version 13 from version 12, database compare-and-set guarantees only that one update wins; it does not decide which event was right. You still need single-writer, epochs, or merge rules.

## 19. Strategy 4: Last-Write-Wins and Timestamp Limits

Last-write-wins (LWW) picks the update with the higher timestamp. This is simple, yet dangerous when regional clocks skew or clients self-report timestamps.

Example:

~~~text
Region A clock is 4 seconds ahead:
  status=PAID, occurredAt=10:00:04

Region B:
  status=CANCELLED, occurredAt=10:00:02
~~~

Picking the largest timestamp makes `PAID` win even though `CANCELLED` may have occurred later in real causal order. Timestamps do not prove causality.

If the domain accepts LWW:

- Use timestamps from controlled sources.
- Define a deterministic tie-breaker such as writer ID.
- Monitor clock skew.
- Never use LWW for non-commutative state transitions like payment/cancellation without explicit business rules.
- Retain conflict history for auditing.

Versions/epochs or domain merges are usually safer than wall-clock timestamps.

## 20. Strategy 5: CRDTs or Domain Merges

Some data can merge mathematically rather than picking one winner. Examples:

- G-counter for grow-only counters.
- OR-set for add/remove sets with metadata.
- Certain map/register structures with deterministic merge rules.

Kafka does not natively provide CRDTs for application keys. Applications must define state, merge operations, causal metadata, and serialization. Not all domains fit:

| Data | Possible Merge | Caution Needed |
|---|---|---|
| View count | Add deltas per source | Duplicate deltas must be deduplicated |
| Set membership | OR-set or observed-remove set | Tombstone/metadata growth |
| Like counter | G-counter/PN-counter | Needs event identity and replica identity |
| Account balance | Rarely safe to add arbitrarily | Requires ledgers and business invariants |
| Order status | Domain state machine | `PAID`/`CANCELLED` can conflict |

If a merge lacks proper associativity, commutativity, and idempotency, results can depend on event arrival order and fail to converge.

## 21. Compacted Topics and Key Conflicts

In a compacted topic, Kafka retains the latest state per key in each partition according to partition log order. Compaction is unaware of business versions and does not merge state across clusters.

If two clusters emit key `order-42`:

~~~text
Cluster A: key=order-42, version=12, status=PAID
Cluster B: key=order-42, version=13, status=CANCELLED
~~~

If the records land in the same target partition in order version 13 followed by version 12, compaction can keep version 12 as the log's final record. Kafka does not know version 13 is semantically newer.

Therefore:

- Validate versions before writing to state topics.
- Use one writer authority per key whenever possible.
- If merging multiple sources, merge inside a processor/service with a conflict policy.
- Keep separate event history if auditing/rebuilding is required.
- Treat tombstones as versioned/epoched state transitions, not merely null values.

Never use compacted topics as a distributed conflict resolution mechanism.

## 22. Avoiding Replication Loops and Double Processing

In active-active, distinguish local topics from remote topics. `DefaultReplicationPolicy` prepends the cluster alias to remote topics; flow configs and topic filters must prevent remote topics from replicating back as new sources.

Principles:

- Keep cluster aliases stable and recognizable.
- Replicate only selected topics.
- Keep remote topic prefixes when using default policy.
- Never flatten two streams into one same-named topic without an aggregation layer.
- Never replicate MM2/Connect internal topics as business data.
- Stamp `originCluster` and `eventId` in event metadata.
- Track how many times an event appears on each cluster.

If converting remote topics into local topics is needed, do so through a controlled pipeline guaranteed not to trigger reverse replication loops.

## 23. Failover: Switching Writers and Consumers to DR

Failover must address producer ownership, consumer offsets, and unreplicated data—not just swap bootstrap servers.

~~~mermaid
flowchart TD
    A[Primary incident] --> B[Declare failover and choose authority]
    B --> C[Fence or stop old writers]
    C --> D[Measure replication lag / RPO]
    D --> E[Verify target topic, ISR and checkpoints]
    E --> F[Translate consumer offsets]
    F --> G[Start DR consumers with idempotency]
    G --> H[Route producers to DR]
    H --> I[Monitor duplicate, version and lag]
~~~

Procedure:

1. Declare the incident and identify who is authorized to approve failover.
2. Designate the authoritative cluster for the DR phase.
3. Fence the old primary: stop producers, revoke routing/credentials, or invalidate writers by ownership epoch.
4. Measure replication lag and determine actual RPO; document potentially missing data windows.
5. Verify target topics/partitions, ISR, leaders, and MM2 connector health.
6. Check checkpoint/offset-sync age for each consumer group.
7. Translate/reset consumer offsets per checkpoints; never copy raw source offset numbers directly.
8. Start DR consumers with inbox/deduplication and version guards.
9. Route producers to DR only after old writers are fenced.
10. Monitor duplicates, aggregate version gaps, conflicts, consumer lag, and replication.

If checkpoints are missing or stale, deciding between replaying from an earlier safe position or accepting skips must rest on business rules and RPO. Replay can create duplicates; skipping can lose processing. Never pick `latest` merely to reduce lag.

## 24. Failback and Reconciliation

Failback to the original cluster is also a migration, not a simple DNS flip. While DR ran, new data may exist only on DR or may have reverse-replicated.

Procedure:

1. Designate the authoritative cluster during failback.
2. Confirm the old cluster is healthy and adequately provisioned.
3. Establish a controlled replication direction; avoid bidirectional setups lacking loop prevention.
4. Fence writers at the cutover point and confirm no dual writers exist.
5. Wait for replication catch-up within the target RPO.
6. Reconcile event IDs, aggregate versions, and conflict records.
7. Translate consumer offsets using fresh checkpoints.
8. Switch consumers/producers in the order specified by the runbook.
9. Monitor duplicates, stale events, version gaps, and lag after cutover.
10. Decommission failback replication/DR resources only when owners confirm completion.

### What Must Reconciliation Compare?

- Stable event IDs and payload hashes.
- Origin cluster and source topic/partition/offset.
- Aggregate ID and aggregate version.
- Writer epoch/ownership token.
- Event type and schema version.
- Current state in databases/domain stores.
- Missing events, duplicate events, and conflicting-version events.

Offsets are not global event identities. Two clusters can assign different offsets to the same event; reconciliation should rely on event IDs/versions and source metadata.

## 25. Monitoring Multi-Cluster Correctness

Monitoring connector availability alone is insufficient. You need metrics reflecting data correctness and lag:

| Metric/Signal | Purpose |
|---|---|
| Replication record lag per topic-partition | Know how many source records have not yet reached target |
| Replication latency / oldest event age | Measure DR delay and approximate RPO |
| Heartbeat age | Detect broken replication paths or cluster connectivity |
| Checkpoint age | Know when offset translation may be stale |
| Source/target partition count mismatch | Detect incompatible partition mappings |
| Duplicate event ID rate | Measure duplicates after replication/replay |
| Inbox dedup hit rate | Know how many duplicate events consumers skipped |
| Aggregate version gap/regression | Detect out-of-order or stale events |
| Writer epoch rejection | Detect stale writers or split-brain |
| Conflict queue size/age | Track conflicts requiring resolution |
| Target URP/offline partitions | Verify DR cluster can serve during failover |
| Consumer lag per group/partition | Track processing capacity on target cluster |

Define SLOs for RPO, RTO, replication lag, and reconciliation time. RPO must be measured from unreplicated data at failover time, not merely from connector status.

## 26. Hands-On Exercise: Duplicates, Ordering, and Failover

Create two lab Kafka clusters A and B, configure topic `orders.events`, and set up MM2 replication:

1. Send events for `order-42` with fixed event IDs and aggregate versions 1, 2, 3 to cluster A.
2. Replicate to cluster B and compare source/target offsets.
3. Inspect remote topic naming and checkpoint/offset-sync topics.
4. Create consumer B using an inbox table; replay the same records and verify side effects apply only once.
5. Stop/restart connectors in the lab at various points; observe duplicates.
6. Send the same aggregate key from both clusters with competing versions; observe conflicts.
7. Test a version guard to reject stale events and detect version gaps.
8. Test writer epochs: stale writer epoch rejected after ownership transfer.
9. Simulate failover, fence writer A, and move consumers/producers to B.
10. Simulate failback, reconcile event IDs/versions, and translate consumer offsets.
11. Test a compacted topic with two updates for the same key arriving out of order; verify Kafka compaction does not resolve business conflicts.
12. Measure replication lag, checkpoint age, duplicate rate, and recovery time.

Stop connectors, inject duplicates, and simulate split-brain strictly in lab environments. Never intentionally spawn two production writers for the same key to test conflicts.

## 27. Production Checklist

- Choose active-passive, sharded active-active, or merged active-active based on business needs.
- Define writer authority for each aggregate/key.
- Use stable event IDs across producers, outbox, retries, MM2, and replays.
- Use aggregate versions/sequences to detect stale events or gaps.
- Use idempotent consumers/inboxes for side effects outside Kafka.
- Key Kafka records by the aggregate requiring ordering.
- Never assume ordering across partitions or clusters.
- Keep partition counts/partitioner mappings compatible when same-key routing is required.
- Use MM2 checkpoints/offset translation instead of arithmetically copying offsets.
- Measure replication lag, checkpoint age, and RPO.
- Preserve remote topic naming/replication policies to prevent loops.
- Never treat MM2 replication as synchronous or cross-cluster exactly-once.
- Fence old writers before activating DR writers.
- Use writer epochs/leases or ownership controls to prevent split-brain.
- Define conflict policy: reject, single-writer, version check, controlled LWW, or CRDT/domain merge.
- Never rely on wall-clock timestamps alone to decide latest state.
- Never use compaction as a conflict resolver.
- Maintain failover, failback, and reconciliation runbooks.
- Monitor duplicates, version gaps, conflict queues, and target replica health.
- Periodically test RPO/RTO and replay in a lab.

## 28. Common Misconceptions

- **Kafka guarantees topic-wide ordering:** ordering is guaranteed only within each partition.
- **Same key always stays ordered across two clusters:** each cluster has its own log; you need ownership/version/merge policies.
- **MM2 is synchronous replication:** MM2 is asynchronous and incurs replication lag.
- **Source offset equals target offset:** offsets belong to each cluster's separate partition logs; use checkpoints/translation.
- **Idempotent producers eliminate all duplicates:** they handle producer protocol retries, not replays/consumers/multi-cluster.
- **Kafka transactions are distributed transactions:** Kafka transactions do not automatically span databases and other clusters.
- **Larger timestamp means newer event:** clock skew and causal order can make that conclusion wrong.
- **Compaction keeps the highest business version:** compaction keeps the final record in partition log order, unaware of business versions.
- **Increasing partitions does not affect ordering:** keys may hash to different partitions after the change.
- **Failover only requires changing bootstrap servers:** you must fence writers, translate offsets, evaluate RPO, and enable idempotency.
- **Connector RUNNING means data is in sync:** you must measure record lag/checkpoint age and check target records.
- **Active-active needs no conflict resolution:** two writers can create incompatible updates for the same key.

In multi-cluster Kafka, ordering holds only within per-cluster partition boundaries; replication does not create global order and can introduce duplicates across restart/replay windows. Sound design requires stable event IDs, aggregate versions, idempotent consumers, ownership/fencing, and domain-appropriate conflict policies. MM2 checkpoints aid offset migration, yet do not replace reconciliation. Failover/failback must fence writers, measure RPO, translate offsets, and verify events/versions before considering cutover complete.
