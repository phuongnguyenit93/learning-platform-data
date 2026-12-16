# Impact of Caches, Queues, and Persisted State

Caches, queues, and persisted state help systems process faster, decouple components, and resume work after a process or dependency fails. However, each mechanism introduces its own form of state that must be managed. A cache can serve stale data; a queue can hold events too long, redeliver messages, or lose events if acknowledged at the wrong moment; persisted state can fall out of sync with side effects that already occurred in another system.

In reliability testing, it is insufficient to confirm an API still responds. You need to know which data is authoritative, which data is merely a copy, what work has been durably stored, when an operation is considered complete, and how the system converges after recovery. These questions are especially critical when testing dependency failures, overload, failover, and RTO/RPO recovery.

This lesson explains how caches, queues, and persisted state affect end-to-end behavior; how to design test scenarios for freshness, consistency, durability, and replayability; and what evidence to collect before, during, and after incidents.

## 1. Three Common Forms of State in Distributed Systems

| Mechanism | Primary role | Reliability risks |
|---|---|---|
| Cache | Hold copies to cut latency or load on the data source | Stale data, broken invalidation, cache stampede, cache loss overloading source |
| Queue | Store work or events for asynchronous processing | Lost messages, duplicate delivery, out-of-order arrival, growing backlog, poison messages |
| Persisted state | Hold business data, checkpoints, offsets, sessions, or progress | Indeterminate commits, drift between replicas, wrong recovery point, duplicate writes |

The three mechanisms can combine. For example, an order is committed to the database, an event is written to an outbox, a worker reads the event from a queue and updates a lookup page cache. If the worker stops between updating the cache and acknowledging the message, the event may be redelivered. If the consumer is not idempotent, a side effect may occur twice. If the cache is not refreshed, users may still see old status even though the database is right.

To evaluate the full flow, distinguish:

- **Source of truth:** the place defining authoritative business state.
- **Replicas or derived data:** caches, read replicas, search indexes, projections, or materialized summaries.
- **Incomplete work:** pending messages, in-flight messages, retries, or dead-letter items.
- **Progress checkpoints:** offsets, cursors, watermarks, or last-processed markers.

Never treat a cache or queue as the source of truth unless the architecture designates it so. Nor assume a sent message equals completed business work; you must know when the consumer processed and committed the side effect.

## 2. How Caches Affect Freshness and Correctness

A cache stores copies of data closer to readers to cut query times and load on the primary source. When source data changes, the cache must be updated or expired under a defined policy.

### 2.1. Common Caching Strategies

| Strategy | Processing flow | What to test |
|---|---|---|
| Cache-aside | App reads cache; on miss, reads source and writes back to cache | Cache misses, write race conditions, invalidation |
| Read-through | Cache automatically loads data from source on miss | Load failures, timeouts, cache stampede |
| Write-through | Writes go through cache and update source synchronously | Write ordering, one-sided failures, atomicity |
| Write-behind / write-back | Writes to cache first; source updated later | Data loss on cache failure, write backlog, update ordering |
| Refresh-ahead | Refreshes entries before expiration | Refresh load, bad data, refresh failures |

Each strategy carries a different contract for when data is considered durable. With write-behind, a successful write response may only confirm acceptance into the cache or buffer; clarify whether that data is durably persisted. If the cache is lost before flushing to the source, changes can vanish.

### 2.2. TTL and Staleness Bounds

TTL (time to live) specifies how long a cache entry is considered valid. A TTL that is too long can expose users to stale data; a TTL that is too short can raise cache misses and source load.

For each data type, define:

- TTL or expiration rules.
- Maximum staleness permitted by business logic.
- Which operations may use stale data.
- Behavior when cache expires while the primary source is unavailable.
- How data age is measured and last-updated time is determined.

For example, a product showcase page may tolerate descriptions a few minutes old. Prices used for checkout totals or inventory counts used to confirm orders may require fresher data verified against the authoritative source. A single global TTL policy rarely matches real business risk.

### 2.3. Cache Invalidation

Invalidation removes or supersedes a cache entry after source data changes. Common errors include:

- Source write succeeds without deleting or updating the cache.
- Deleting cache before the source transaction commits, followed by a read loading old data back into cache.
- A slow refresh overwriting a newer value with stale data.
- Invalidation events lost or arriving out of order.
- Multiple instances holding local caches where only one instance receives the invalidation signal.

One way to test is writing data version N, reading to populate the cache, updating the source to version N+1, and verifying all read paths honor published staleness limits. Test local caches, distributed caches, and read replicas if all participate.

### 2.4. Cache Stampede and Cache Loss

When a cache key expires or the cache is lost, many requests may query the primary source concurrently. This phenomenon is called a cache stampede. The primary source can overload right as the system is recovering.

Common mitigations include request coalescing, refresh locking, TTL jitter, concurrency limits, and serving stale data within a grace window. Testing must verify:

- Are concurrent refreshes for the same key bounded?
- Can the primary source withstand sudden miss load?
- Do waiting requests have deadlines and timeouts?
- Does a failed refresh wipe out valid existing cache data?
- After the cache recovers, do latency and source load stabilize?

## 3. How Queues Affect Durability and Completion Time

Queues decouple senders from receivers, absorbing load bursts and enabling retries when consumers are temporarily down. For a queue to boost reliability, understand when messages are durably stored, acknowledged, redelivered, and removed.

### 3.1. Message Lifecycle

~~~mermaid
flowchart LR
    P[Producer creates message] --> Q[Broker stores message]
    Q --> C[Consumer receives message]
    C --> S[Execute side effect]
    S --> K[Commit state]
    K --> A[Ack message]
~~~

The order between committing side effects and acking is critical:

- If acking happens before the side effect commits, the consumer may crash after acking and the message will not be redelivered even though work is unfinished.
- If the side effect commits before acking, the consumer may crash between steps and receive the message again, causing duplicate processing.

Thus, systems typically require idempotent consumers, supported coordinated transactions, or a mechanism tracking processed records. Never assume every queue system provides end-to-end exactly-once semantics for side effects outside the broker.

### 3.2. Delivery Semantics

| Delivery type | Meaning | Consumer requirement |
|---|---|---|
| At-most-once | Messages may be lost but are not redelivered by this mechanism | Use only when message loss is acceptable |
| At-least-once | Messages are redelivered until acknowledged per policy | Must tolerate duplicate processing |
| Exactly-once within supported scope | System guarantees single effect inside a specific transaction boundary | Must understand exact scope and parts outside the boundary |

At-least-once is commonly chosen to avoid losing work, yet it demands idempotency. A message can be redelivered after timeouts, dropped connections, or consumer restarts. If a consumer sends emails, creates invoices, or updates balances, define business keys to prevent duplicate effects.

### 3.3. Ordering and Partitioning

Some business flows require event ordering—for example, order status must move from created to paid before fulfilled. If messages run concurrently or retry, an older event may arrive after a newer one.

Specify:

- Whether ordering is guaranteed per partition, per key, or globally across the queue.
- How partition keys are chosen so events for the same entity stay ordered.
- How consumers handle receiving an older version or sequence number.
- How sequence gaps or missing events are detected.
- Whether retrying one message blocks subsequent messages.

Never rely on accidental arrival order when the queue contract does not guarantee it.

## 4. Backlog, Throughput, and Queue Drain Time

Backlog is work that has been created but not yet completed. Queue length is only one signal; oldest message age and end-to-end completion time often matter far more to the business.

Track at least:

- Message ingress rate.
- Message processing and commit rate (completion rate).
- Pending and in-flight message counts.
- Oldest message age and wait-time percentiles.
- Retry counts and dead-letter queue entries.
- Processing success rate and duplicate side-effect count.

If ingress is 120 messages/second while consumers process only 100 messages/second, backlog grows by roughly 20 messages/second in steady state. Once producers ease up, consumers need spare capacity to drain the backlog. If processing rate afterward is 200 messages/second while 100 new messages/second still arrive, net drain rate is 100 messages/second.

With a 60,000-message backlog and 100 messages/second net drain rate, theoretical drain time is around 600 seconds, excluding retries, load distribution, and other constraints. This is only an estimate; testing must measure actual drain time and confirm it meets business targets.

A queue can look short yet still breach SLOs if old messages are stuck. Conversely, a large backlog after a burst may be acceptable if message age and drain time stay within limits. Therefore, do not base criteria solely on queue depth.

## 5. Persisted State and Recovery Points

Persisted state can be business records, workflow state, sessions, checkpoints, consumer offsets, snapshots, or orchestration metadata. It indicates how far the system has progressed and where to resume after a restart or failover.

Key questions:

- Where is state stored, and is it the source of truth?
- Is state durably persisted before returning a success response?
- Are state and side effects committed together?
- Are there versions, sequences, or timestamps to reject stale writes?
- When are snapshots/checkpoints taken, and what data do they cover?
- Upon recovery, can the system replay safely from a checkpoint?

### 5.1. Commit and Response

A common failure happens when a database commits successfully, yet the commit response is lost. The client sees a timeout while data is already saved. If the client retries without an idempotency key, the system may create a duplicate record.

Conversely, if the client receives a success response before data is durably persisted, an immediate crash can lose confirmed changes. Therefore, success response contracts must tie cleanly to meaningful commit points.

### 5.2. Checkpoints and Replay

Checkpoints save processed progress so systems do not restart from scratch. In stream processing, a checkpoint may include offsets, window state, watermarks, and state stores. On restart, the system must restore a consistent set of state.

If an offset commits before processing results are saved, messages can be skipped after recovery. If results are saved before the offset commits, messages may be replayed. Consumers need idempotency or transactions spanning state updates and offsets if the platform supports them.

Replay can rebuild derived data from event logs, yet is safe only when:

- Source events are retained long enough without gaps.
- Processing is deterministic or includes rules for schema/version changes.
- External side effects are guarded so emails or charges are not re-executed.
- Start points, scopes, and progress can be selected and tracked.
- Post-replay results are reconciled against the source of truth.

### 5.3. Snapshots and Backups

Snapshots capture point-in-time state; backups support recovery after data loss or system corruption. Determine whether snapshots are consistent with logs, transactions, and checkpoints. A snapshot capturing only the database without matching queue offsets can cause the system to replay or skip events after recovery.

Recovery tests must measure:

- Latest recoverable data point.
- Potential data loss window compared to RPO.
- Time from incident start until feature restoration per RTO.
- Number of events requiring replay and convergence duration.
- Integrity across databases, queues, caches, and projections.

## 6. Synchronizing State Across Databases, Queues, and Caches

A single business transaction may update a database, emit an event, and refresh a cache. If the three actions do not share one transaction, a failure between steps can leave divergent state.

Example:

1. The order is written to the database.
2. The app sends an `OrderCreated` event to the broker.
3. The order status cache is refreshed.

If the app stops after step 1 and before step 2, the order exists yet consumers never learn to update projections. If the event is sent before the database commits and the commit later fails, consumers may process a nonexistent order. If the cache updates before commit, users may read unconfirmed state.

### 6.1. Transactional Outbox

The transactional outbox pattern closes the gap between business writes and event emission by storing business changes and an outbox record inside a single database transaction. A separate publisher reads the outbox and sends events to the broker.

~~~mermaid
flowchart TD
    A[Business request] --> T[Database transaction]
    T --> D[(Business record)]
    T --> O[(Outbox event)]
    O --> P[Outbox publisher]
    P --> Q[Message broker]
    Q --> C[Consumer]
    C --> I[(Inbox / processed IDs)]
    C --> S[(Projection or side effect)]
~~~

Outbox reduces lost-event risk if the app stops between commit and publish. However, the publisher may still send the same event multiple times if the broker accepted the message before the publisher marked the outbox entry as sent. Consumers still need idempotency or an inbox to detect duplicate events.

### 6.2. Inbox and Deduplication

An inbox or processed-IDs table records already-handled event IDs. When a consumer receives a message, it checks the ID; if already processed, it skips re-executing the side effect. Writing the processed ID and executing the side effect should sit within the same guaranteeable transaction boundary.

If the side effect lives in an external system, a local transaction alone cannot guarantee atomicity with that system. You need idempotency keys on the external API, status query workflows, or post-failure reconciliation.

### 6.3. Event-Driven Cache Invalidation

A consumer can receive update events and evict caches. If events arrive late or out of order, the cache can be wiped or overwritten with an older version. Use source version numbers, sequences, or timestamps to reject version downgrades.

Testing must simulate duplicate events, out-of-order events, consumer stops before/after invalidation, and slow cache refreshes. Afterward, verify that the cache converges to the authoritative source version.

## 7. Failure Patterns to Test

| Component | Fault or scenario | Risk | Result to verify |
|---|---|---|---|
| Cache | Cache loss or simultaneous expiration of all keys | Cache stampede, primary source overload | Concurrency limits, source load, and latency |
| Cache | Lost invalidation | Prolonged stale data | Data age, version, and refresh capability |
| Cache | Old refresh finishes after new refresh | Newer value overwritten | Version guard or rule rejecting backward writes |
| Queue | Broker temporarily stops accepting messages | Producer failures or unsaved work | Durability, producer retries, and business state |
| Queue | Consumer stops after side effect before ack | Message redelivered | Idempotency, side-effect count, and final outcome |
| Queue | Consumer slower than producer | Growing backlog | Queue age, throughput, and drain time |
| Queue | Poison message always fails | Partition blocked or infinite retries | Retry limits, dead-letter, and alerts |
| State | Commit succeeds but response lost | Client resends operation | Idempotency and status lookup |
| State | Offset commits before state update | Message skipped on restart | Checkpoint consistency and reconciliation |
| State | Snapshot and queue offset misaligned | Replayed or missed events | Recovery point, replay, and convergence |
| Combined | Stale cache during queue backlog | Slow projection and cache keeps serving old data | Freshness, event age, and post-recovery invalidation |

## 8. Designing Cache Test Scenarios

A cache scenario should specify keys, source data, TTL, invalidation policy, allowed staleness, and fallback paths.

### 8.1. Testing Cache-Aside

1. Write data version N to the source of truth.
2. Read via the application to populate the cache.
3. Update the source to version N+1.
4. Trigger invalidation or wait for TTL per policy.
5. Read again across instances and check returned versions.
6. Disconnect the cache and measure load, latency, and correctness when falling back to the source.

Pass criteria must specify maximum time for fresh data to appear and which operations forbid reading stale data. If the architecture allows eventual consistency, measure convergence time instead of demanding instantaneous updates on every replica.

### 8.2. Testing Cache Stampede

1. Pick a high-traffic key in test data.
2. Expire or delete the key within bounded scope.
3. Send concurrent requests reading that key.
4. Measure reload counts against the source, concurrency, and latency.
5. Check request coalescing, refresh locking, or stale-while-revalidate.
6. After the test, verify primary source and cache return to steady state.

Do not measure only the first request's response time. Check total source queries, saturation levels, and impact on other keys.

### 8.3. Testing Stale Data

Create source updates with monotonically increasing versions. Deliver invalidation events late or out of order, then read across multiple instances. Verify the system never regresses versions and staleness never exceeds published bounds. Save source version, cache version, timestamps, and refresh traces.

## 9. Designing Queue Test Scenarios

### 9.1. Testing Producer Message Durability

Create messages with unique IDs and record producer responses. Interrupt the broker or connection at different moments: before broker acceptance, after broker acceptance yet before producer receives ack, and after ack. Post-recovery, reconcile message IDs in the broker or consumer output against the list confirmed by the producer.

The key is defining the ack contract. If the producer receives a success acknowledgment, the message must meet committed durability guarantees. If send outcome is indeterminate, the producer must retry safely using a stable ID for duplicate detection.

### 9.2. Testing Consumers and Redelivery

Create test messages, let the consumer execute an observable side effect, then stop the consumer before or after ack. Restart and verify:

- Is the message redelivered per delivery semantics?
- Does the consumer recognize the already-processed ID?
- Does the side effect happen only once per business contract?
- Do offsets or acks accurately reflect commit status?

### 9.3. Testing Backlog and Recovery

Pause consumers while producers keep sending a bounded volume of messages. Monitor queue depth, event age, and storage limits. Resume consumers, measure processing rate, and measure backlog drain time. Verify no lost messages, no infinite processing loops, and proper handling of expired messages per policy.

### 9.4. Testing Poison Messages and Dead-Letter Queues

An unprocessable message due to bad schema, missing fields, or business errors can retry endlessly. Verify retry limits, backoff, dead-letter queues, alerts, and workflows to fix data and replay. A dead-letter queue is not a storage bin to forget; it requires an owner, handling SLA, and evidence that messages are recovered or discarded by controlled decision.

## 10. Designing Persisted State Test Scenarios

### 10.1. Indeterminate Commits

Create a transaction writing a record with a unique ID. Simulate connection loss after database commit yet before the client receives the response. Resend the same idempotency key and verify only one business effect occurs. Also verify how the API returns final state and how operators look up the transaction.

### 10.2. Restarts at Processing Boundaries

For workers or stream processors, stop the process at key points:

- Before reading a message.
- After reading yet before processing.
- After side effect yet before committing checkpoint.
- After checkpoint yet before acking or confirming offset, if such a gap exists in the architecture.

After restart, verify messages are reprocessed or resumed per contract; nothing is skipped and no duplicate side effects occur.

### 10.3. Snapshots and Recovery

1. Write a dataset and events with increasing sequence numbers.
2. Create a snapshot/checkpoint per procedure.
3. Continue making changes and record confirmed IDs.
4. Simulate state loss or restore into a test environment.
5. Restore the snapshot along with needed logs/offsets.
6. Replay from the chosen point.
7. Reconcile final data against the source of truth and confirmed event list.

Measure time until the feature actually works against RTO. Identify the latest data point and potential change loss against RPO. If queues and databases restore from different points, verify no events are missed or duplicated across the overlap window.

## 11. Verifying Consistency Across Cache, Queue, and State

A system can return different data depending on the read path. For example, the database holds order status `paid`, the read-model projection still shows `pending`, and the cache holds `created`. If the design permits eventual consistency, intermediate states may be acceptable within a time window; however, the system must converge and must not trigger wrong side effects.

Define invariants:

- Each event ID creates at most one business effect.
- Projection version must never decrease relative to already-processed versions.
- Cache must not hold stale state past the staleness limit.
- Every business change needing an event must have a matching outbox record.
- Offsets/checkpoints must not advance past messages whose side effects have not committed.
- After replay, derived state matches source data under transformation rules.

A reconciliation procedure can:

1. Pick test entities with unique IDs.
2. Record source state and sequence/version before the test.
3. Induce updates, retries, faults, and restarts.
4. Collect database, queue, checkpoint, projection, and cache states.
5. Compare each version, event ID, and side effect.
6. Wait within the defined convergence window and reconcile again.
7. Document any remaining discrepancies and their causes.

Avoid comparing replicas at arbitrary instants if the system promises eventual consistency. Measure convergence time and verify final state violates no invariants.

## 12. SLIs/SLOs for Caches, Queues, and State

Metrics must reflect key properties of each mechanism and end-to-end outcomes:

| Component | Suggested SLIs | Interpretation |
|---|---|---|
| Cache | Rate of reads within staleness bounds; cache hit ratio; latency | High hit ratio does not prove data correctness; measure freshness |
| Queue | Rate of messages completed on time; oldest message age; dead-letter rate | Queue depth must pair with processing rate and event age |
| Consumer | Valid side-effect rate; safely deduplicated duplicate rate | Distinguish delivery count from business effect count |
| State store | Confirmed commit rate; reconciliation error count; replication lag | Identify commit point and source of truth |
| Recovery | Feature restoration time; lost data; convergence time | Measure against RTO/RPO and check real data |

Illustrative target examples:

- 99% of cache updates reflect the source version within 30 seconds.
- 99% of notification messages are processed within 2 minutes.
- Zero duplicate payment side effects after consumer restarts.
- Test backlog drains within 10 minutes after consumer recovery.
- Database and projections converge by sequence within defined bounds.

Thresholds must reflect business requirements and realistic load. Never use cache hit ratio as the sole quality metric for a cache; a cache can hit 99% yet serve wrong data. Never use queue depth as the sole metric for a queue; a queue may look small while messages have already expired.

## 13. End-to-End Example: Order Status Updates

Suppose checkout writes an order to the database. In the same transaction, the system writes an outbox event. A publisher sends the event to a broker. A consumer updates the read model and emits notifications. A lookup API reads from a cache sitting in front of the read model.

~~~mermaid
flowchart LR
    A[Checkout] --> DB[(Order DB)]
    DB --> O[(Outbox)]
    O --> P[Publisher]
    P --> Q[Queue]
    Q --> C[Consumer]
    C --> R[(Read model)]
    R --> K[Cache]
    C --> N[Notification]
    U[Lookup API] --> K
~~~

### 13.1. Publisher Stops After Broker Receives Message

The broker accepted the event, yet the publisher did not mark the outbox record as sent. When the publisher restarts, the event may be resent. Consumers must deduplicate by event ID so the read model increments its version only once and notifications are not sent twice outside contract.

### 13.2. Consumer Stops After Updating Read Model

The read model was updated, yet the consumer did not ack. The broker redelivers the message. The consumer must recognize the processed event or execute an idempotent update. Check both delivery count and version-change count; the two numbers may differ, yet business side effects must not repeat.

### 13.3. Cache Misses Invalidation

The read model advanced to a new version, yet the cache still returns an old version. Measure data age and convergence time. If the staleness limit is exceeded, the API must follow defined behavior, such as reading a fresher source or noting data is updating. Once invalidation replays, verify the cache does not regress versions.

### 13.4. Recovering from Snapshot

Restoring the database, outbox, queue offsets, and read model requires a consistent checkpoint strategy. If the read model restores older than consumer offsets, the system may skip needed events. If offsets are older than the read model, events may be replayed. Controlled replay, version reconciliation, and verification that notifications or external side effects do not replay unintentionally are required.

## 14. Evidence to Retain in Tests

A trustworthy report must store:

- Application versions, cache/queue/state store configurations, and test environment.
- Entity, request, transaction, and event IDs used in testing.
- Source, ingestion, and processing timestamps; fault start/end markers.
- Cache keys or versions, TTLs, invalidations, and read results.
- Producer acks, broker metadata, delivery counts, consumer offsets, and commit states.
- Queue depth, event age, ingress/egress rates, retries, and dead-letters.
- Snapshots/checkpoints, backup timestamps, sequences, and restored data.
- Traces, logs with correlation IDs, and metrics before/during/after incidents.
- Reconciliation outcomes, missing/duplicate record counts, and convergence times.
- Feature recovery duration and RTO/RPO measurements.

Save raw data or reproducible queries, not just dashboard screenshots. Tie every conclusion to a pre-defined criterion. If the test environment cannot simulate production broker or storage durability accurately, document the limitation and do not extrapolate results to production.

## 15. Test Design Checklist

- [ ] Source of truth and derived copies have been identified.
- [ ] Cache TTLs, staleness limits, invalidation, and fallbacks are documented.
- [ ] Cache stampedes and source load on cache loss have been tested.
- [ ] Queues have clear delivery semantics, ack points, retry limits, and dead-letter policies.
- [ ] Consumers tolerate duplicate message deliveries and have idempotency/deduplication.
- [ ] Event ordering, partition keys, and versions match business needs.
- [ ] Backlogs are measured by length, message age, and drain rate.
- [ ] State commits, checkpoints, offsets, and side effects have consistent boundaries.
- [ ] Snapshots/backups can restore alongside matching logs or offsets.
- [ ] Replay neither loses nor duplicates external side effects.
- [ ] Caches, queues, projections, and sources of truth converge after recovery.
- [ ] SLIs/SLOs appropriately measure freshness, completion, duplicates, durability, and recovery.
- [ ] Data reconciliation and evidence exist to verify RTO/RPO.

Caches, queues, and persisted state allow systems to keep serving when a component slows down or pauses, yet they also create copies, progress markers, and queued work that must stay synchronized. Reliability testing must prove that data does not grow staler than allowed, messages are neither lost nor produce duplicate effects, checkpoints accurately reflect committed work, and the system converges after recovery. Only by verifying both behavior during faults and the final state can a team gather complete evidence of a business flow's reliability.
