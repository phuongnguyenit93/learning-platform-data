# Distinguishing Caches, Sources of Truth, and Work Queues

## 1. Three Frequently Confused Data Roles

An application may hold the same information in a database, a cache, and a message queue. All three contain bytes or objects, but they exist to solve three different problems:

- **Source of truth:** the authoritative location that determines the current business state. Data here must be protected by transactions, constraints, durability, backups, and clear update rules.
- **Cache:** a copy or computed result kept for faster access. A cache can expire, be evicted, or be cleared and rebuilt from the source of truth.
- **Work queue:** a place that holds work waiting to be processed or needing retry. An item is only considered complete under the contract when a worker processes it successfully and acknowledges/commits appropriately.

Properly distinguishing these three roles helps the application control heap, off-heap, disk, threads, connection pools, and background load. If a cache is used as the sole place to store work, eviction can lose work that needs to be done. If a queue is used as a cache, a consumer can remove an item that another caller still needs to read. If the source of truth is used to serve every read without a cache, the database may bear unnecessary load.

In the RUNTIME_RESOURCE_MANAGEMENT module, this lesson focuses on:
- Data authority and the lifecycle of each copy.
- Durability, freshness, consistency, and recoverability.
- Cache-aside, read-through, write-through, and invalidation.
- Queue lifecycle, acknowledgement, retry, ordering, and dead-letter.
- Outbox for coordinating database transactions with asynchronous work.
- Backpressure, memory bounds, and capacity planning.
- Metrics, failure modes, and testing.

## 2. Quick Comparison Table

| Attribute | Source of truth | Cache | Work queue |
|---|---|---|---|
| Purpose | Store authoritative state | Reduce latency and read load | Hand off work to be processed |
| Role of data | Original record | Copy or derived data | Pending command, event, or job |
| Can be deleted arbitrarily? | No | Usually yes, per policy | No unless completed or an equivalent durable copy exists |
| When full | Reject/throttle writes, scale with control | Evict, reject cache admission, or bypass | Backpressure, reject producer, or persist durably |
| On process crash | Recover per durability/backup | Can be rebuilt | Must recover unacked items if the queue requires durability |
| Access pattern | Query by key/index | Fast lookup by key | Consumer receives items via delivery mechanism |
| End of lifecycle | Retention/archive/delete per business rules | TTL, eviction, invalidation | Ack/commit, retry, or dead-letter |
| Dangerous mistake | Losing or corrupting original data | Stale data, memory leak, stampede | Losing work, duplicate processing, growing backlog |

A system can use Redis for both caching and queueing, but doing so does not merge the two roles into one. Data structures, persistence, eviction policies, consumer protocols, and failure handling must be chosen according to the desired semantics.

## 3. Source of Truth: Where Business State Is Decided

The source of truth is where the application relies to determine authoritative state. It is usually a relational database, but can also be a document store, object store, event log, or a specialized system.

Examples:
- Authoritative account balances reside in the ledger database.
- Completed file uploads reside in object storage along with their corresponding metadata.
- Order state resides in the business database.
- An immutable event history can be kept in a durable event log.

The source of truth must protect business invariants using transactions, unique constraints, foreign keys, version checks, conditional writes, or equivalent mechanisms. It also needs backups/restores and tested recovery procedures.

### 3.1. The source of truth does not have to be a single machine

A system may partition data or use multiple stores by bounded context. For each type of data, it must be clearly defined which system has authority to update and resolve conflicts.

If two databases both allow updates to the same fact without synchronization rules, the application has two decision sources and can develop split-brain at the business layer.

### 3.2. Do not treat read replicas as the source of truth

Read replicas, search indexes, materialized views, and analytics stores can serve fast reads, but typically have replication lag. They should not be used to decide transactions that require the latest state if the consistency contract does not allow it.

For example, checking a balance against a replica and then writing a debit on the primary can create a race. The final decision must be protected at the write-authoritative store.

### 3.3. Durability and backup are two different layers

A successful commit does not replace backups. Replication can copy accidental deletions or corruption as well. The source of truth needs backups, point-in-time recovery, or an appropriate recovery mechanism; restore capability must be tested, not just that the backup job ran successfully.

## 4. Cache: A Regenerable Copy

A cache stores read results, computed objects, or reference data to reduce access cost. A cache can live in the JVM heap, direct/off-heap memory, Redis, Memcached, or a CDN layer.

Examples:
- Infrequently changing profile information.
- Per-tenant configuration results.
- Product metadata.
- Popular query results.
- Tokenized responses or rendered content with a validity window.

Caches are typically optimized for lookup by key. They can use TTL, LRU/LFU, size limits, admission policies, or event-driven invalidation.

### 4.1. Cache misses must have a clear path

On a cache miss, the application reads from the source of truth or authoritative store, and may then populate the cache. If the source of truth is unavailable, there must be a policy: return an error, serve permitted stale data, or use a fallback.

Do not return fake default data just to avoid a cache miss if it could be interpreted as real business state.

### 4.2. A cache can be lost without losing truth

A true cache can be completely wiped and rebuilt from the source of truth. Rebuild time may affect latency and database load, but clearing the cache must not lose orders, payments, or unprocessed work.

If losing the cache loses unique business data, that data is not actually a cache; it needs the durability and ownership of a source of truth or a queue.

## 5. Work Queue: Holding Unfinished Work

A work queue holds jobs or messages for workers to process later. Items usually describe an action to perform or an event that occurred:
- Send a confirmation email.
- Generate a thumbnail.
- Sync data to another system.
- Process an uploaded file.
- Compute a background report.
- Deliver a webhook.
- Retry a transiently failed operation.

A queue can be an in-process in-memory queue, a durable broker, or a job table in a database. The key distinction is whether items survive a process/host crash.

### 5.1. In-memory queues vs. durable queues

An in-memory queue is fast and simple, but items can be lost on process restart or crash. It is suitable for best-effort work or when producers can regenerate the work.

A durable queue writes items to storage with appropriate persistence/replication so workers can resume after a crash. Durability is not free: it requires disk, network, replication, retention, and broker operations.

Choose based on the consequence of losing a job. Sending an email can be regenerated from business state in some systems; money transfer commands or mandatory data updates require durable mechanisms and duplicate control.

### 5.2. A queue is not final result storage

A queue typically holds items until acknowledged or retention expires. Business results should be written to the source of truth or a result store with its own contract. Do not expect a message disappearing after ack to serve as complete proof of business state.

### 5.3. Queues differ from event logs

A queue typically distributes work to a consumer or consumer group; after ack, an item can be removed from the queue. An event log typically retains a sequence of events within a retention window so multiple independent consumers can replay from their own offsets.

A platform may provide both queue and log semantics, but it must be clearly defined: can consumers replay, does ack delete the item, how does per-partition ordering work, and how long is retention.

## 6. Do Not Use a Cache as a Queue or a Queue as a Cache

Caches and queues differ in access semantics and completion conditions:

- Cache: multiple requests can read the same key; an entry can be evicted without consumer confirmation.
- Queue: items are delivered to consumers per protocol; workers must ack/commit or let items be retried.
- Cache freshness: cares about how up-to-date the data is.
- Queue completion: cares about whether the work has been durably processed.

If a cache key is used to record "need to send email", TTL expiration can lose the work. If a queue is used to store profiles for every request, a consumer may consume the item from the queue and subsequent requests will no longer see the data.

If queryable job status is needed, store job state in the source of truth; the queue only triggers the worker to process it. If fast read results are needed, cache those results separately.

## 7. Cache-Aside: A Common Read Pattern

In cache-aside, the application controls the cache itself:
1. Read the cache by key.
2. If hit, return the result.
3. If miss, read the source of truth.
4. Write the result to the cache with an appropriate TTL.
5. Return the result.

Example:

    Product product = cache.get(key);

    if (product == null) {
        product = repository.loadProduct(productId);
        if (product != null) {
            cache.put(key, product, ttl);
        }
    }

    return product;

This pattern is easy to apply, and the cache can be lost without affecting the source of truth. However, multiple requests missing the same key concurrently can query the database simultaneously, causing a cache stampede.

### 7.1. Preventing cache stampedes

Common techniques:
- Single-flight: only one request loads the key; other requests wait for the same result.
- Refresh-ahead: refresh before the TTL expires.
- TTL jitter: add random variance so many keys do not expire at the same time.
- Stale-while-revalidate: return stale data within an allowed window while refreshing in the background.
- Admission control: limit concurrent miss loads.

Do not serve stale data for data where the business requires strict freshness, such as authorization or balance decisions.

### 7.2. Cache penetration and negative caching

A non-existent key can repeatedly miss and hit the database. Negative caching stores a "does not exist" result for a short period to reduce repeated queries.

Negative caches must have a short TTL and be invalidated when a new record is created. Do not cache database errors or timeouts as if the record definitely does not exist.

## 8. Freshness, TTL, and Invalidation

TTL sets the duration an entry is considered valid per policy. TTL expiration does not necessarily free bytes immediately; the cache may lazy-expire on lookup or clean up periodically.

TTL is simple, but creates a stale window. If data changes immediately after the cache is populated, the stale entry may continue to be returned until TTL expires or it is invalidated.

### 8.1. Invalidate after write

A common strategy:
1. Commit the change to the source of truth.
2. Delete or update the related cache key.
3. Subsequent requests re-read the source of truth and populate the new cache entry.

Do not delete the cache before commit if the transaction can roll back, because another request could populate stale data into the cache right before the transaction commits.

### 8.2. Race between invalidation and cache fill

A race can occur:
1. Request A reads the old value from the DB.
2. Request B writes the new value and invalidates the cache.
3. Request A finishes slowly and writes the old value into the cache.

The cache now holds stale data even though invalidation ran. You can use a version/fencing token, versioned compare-and-set, per-key locking, or an appropriate read/write path design.

### 8.3. Cache invalidation via event/outbox

If invalidation events must be emitted after a database commit, write the event to an outbox in the same transaction as the primary data. A worker publishes the event after commit; consumers delete or update the cache.

The outbox avoids dual-write between the database and the broker: there is no case where the DB commits but the process crashes before publishing without leaving a record of what needs to be emitted. Consumers still must be idempotent because events can be delivered multiple times.

## 9. Write-Through, Write-Behind, and Consistency Boundaries

Cache write patterns have different semantics:

| Pattern | Sequence | Trade-offs |
|---|---|---|
| Cache-aside write | Write source of truth, then invalidate cache | Simple, has stale race to handle |
| Write-through | Write through cache layer; layer updates source of truth synchronously | Increases latency; requires two-step error handling |
| Write-behind | Write to cache first, update source of truth later | Fast, but risks data loss if cache is not durable or flush fails |
| Refresh-ahead | Reload before entry expires | Reduces misses, requires controlling refresh load |

Write-behind is only appropriate when clearly accepting a window where data has not yet been written to the source of truth and having durable log/flush/replay mechanisms. Do not use a volatile cache as the sole place holding critical transactions.

### 9.1. Cache does not replace transactions

If two fields must be updated atomically, transactions and constraints should be protected at the source of truth. The cache can be updated afterward, but should not be the sole arbiter of invariants.

### 9.2. Versioning helps detect stale data

Storing a version or updatedAt with the cache value can help reject overwrites by older versions. However, timestamps across multiple nodes can suffer clock skew; a monotonically increasing version from the source of truth usually has clearer semantics.

## 10. Queue Lifecycle: Enqueue, Deliver, Process, Acknowledge

A work item typically transitions through these states:

    CREATED
       |
       | enqueue/persist
       v
    READY
       |
       | deliver/claim
       v
    IN_FLIGHT
       |
       +---- processed successfully + ack ----> COMPLETED/REMOVED
       |
       +---- transient error -----------------> RETRY/READY
       |
       +---- unprocessable error -------------> DEAD_LETTER

With queue visibility timeouts or lease-based claims, an item can return to READY if a worker fails to ack before the deadline. A worker can crash after producing side effects but before acking, so the item may be redelivered.

Ack should only happen after the required results have been durably persisted. If ack happens before saving results and the process crashes, the queue thinks the work is complete while the results do not exist.

### 10.1. Ack after commit, but external side effects still need idempotency

If a worker updates a database and then acks the broker:
- DB commit succeeds, process crashes before ack: message is redelivered.
- Ack before DB commit: process crash can lose work.

Typically, choose DB commit before ack and make the handler idempotent to handle duplicate delivery. If the side effect is an external HTTP/email/other broker call, use an idempotency key or an outbox for the next step.

### 10.2. Visibility timeout is not maximum processing time

If a worker processes longer than the visibility timeout, the queue may redeliver the item while the first worker is still running. Visibility/lease can be extended while the process is healthy, or timeout can be set based on p99 processing time with heartbeats.

Do not set visibility timeout so long that hung jobs take too long for the queue to detect; nor set it so short that it causes duplicate storms.

## 11. Delivery Semantics, Retries, and Dead-Letter Queues

Queue systems typically provide one of these semantics:

- At-most-once: items may be lost, but are not redelivered by that mechanism.
- At-least-once: items are retried until acked or policy limits are reached; duplicates can occur.
- Exactly-once: usually only achieved within a specific transaction/protocol scope; external side effects still require idempotency.

In distributed applications, design handlers to be safe when receiving the same message again. Do not rely on the assumption that a message is delivered strictly once.

### 11.1. Bounded retries

Retries need:
- Classification of transient vs. permanent errors.
- Maximum retry count.
- Exponential backoff and jitter.
- Overall deadline.
- Per-dependency retry budget.
- Retry concurrency limits.
- Recording attempt count and failure reason.

Immediate retries can overload an already overloaded database or API even further. Do not hold threads, connections, or buffers during backoff if they can be released.

### 11.2. Dead-letter queue

After exceeding the retry policy or encountering a permanent error, a message can be moved to a dead-letter queue (DLQ). A DLQ isolates poison messages and enables controlled investigation/replay.

A DLQ is not an indefinite trash bin. It needs retention, alerts, triage procedures, data fixes, and replay. Before replaying, determine whether side effects already occurred and whether the handler is idempotent.

## 12. Ordering and Partitioning

A queue may guarantee global ordering, per-partition ordering, per-key ordering, or no ordering depending on the system.

If events for the same order/account require strict ordering, partition by aggregate key or use sequence/version numbers so consumers can detect out-of-order/late events. Global ordering usually limits parallelism and throughput.

If workers process in parallel, a later message can finish before an earlier one. Do not rely on enqueue order to infer side-effect order when consumer concurrency is high.

## 13. Idempotency: Handling Duplicates Without Duplicating Side Effects

At-least-once delivery can redeliver the same message. Workers should have a stable idempotency key, typically the message ID or business operation ID.

A database pattern:
1. Begin transaction.
2. Insert the message ID into a `processed_messages` table with a unique constraint.
3. If it already exists, skip business side effects and commit/ack.
4. If new, apply business changes.
5. Commit.
6. Ack the message.

The unique constraint ensures two workers receiving duplicates cannot both apply the side effects if the transaction is designed properly.

For side effects outside the database, send an idempotency key to an API that supports deduplication or write to an outbox. End-to-end exactly-once cannot be achieved simply by toggling a broker option.

## 14. Outbox and Distinguishing Source of Truth from Queue

A transactional outbox connects a database transaction to a queue without requiring distributed transactions:

    BEGIN;

    UPDATE orders
       SET status = 'PAYMENT_PENDING'
     WHERE order_id = ?;

    INSERT INTO outbox(event_id, aggregate_id, event_type, payload)
    VALUES (?, ?, 'PAYMENT_REQUESTED', ?);

    COMMIT;

A worker reads the outbox in batches, claims items via lock/lease or status, commits the claim, and then publishes to the broker. After publishing, it updates the status to delivered in a separate transaction.

The source of truth remains the database containing the order and outbox record. The broker holds the message copy for distribution. If duplicate publishing occurs because a worker crashed between publishing and marking delivered, consumers deduplicate by event ID.

### 14.1. The outbox also needs cleanup and retention

The outbox table can grow continuously. It needs:
- Indexes by status and creation time.
- Bounded batch claims.
- Retention for delivered events.
- Archiving or partitioning when needed.
- Backlog metrics and oldest event age.
- Payload limits, avoiding storing large blobs directly if object references can be stored instead.

Do not delete undelivered events just to reduce table size.

## 15. Backpressure and Capacity Limits

Queues absorb bursts, but do not create extra throughput. If producers generate work faster than workers process it over a sustained period, the backlog grows unbounded.

A bounded queue needs a policy when full:
- Block producers within a deadline.
- Reject enqueues and return a retryable error.
- Slow down producers via backpressure.
- Shed low-priority work.
- Spill to durable storage if the design permits.
- Increase worker concurrency within downstream dependency capacity.

Do not block event loops or critical request threads indefinitely when the queue is full. Backpressure must propagate upstream or produce a clear overload result.

### 15.1. Arrival rate vs. processing rate

If the arrival rate is 1,000 jobs/sec and workers complete 800 jobs/sec, the backlog grows by roughly 200 jobs/sec. Increasing queue capacity only extends the time before filling up; it does not fix a throughput imbalance.

Find why workers are slow: CPU, database, HTTP dependencies, file I/O, locks, large payloads, or excessive concurrency. You can scale workers if downstream still has capacity, or reduce producer/admission rate if dependencies are saturated.

### 15.2. Queue age matters more than queue depth alone

A depth of 10,000 jobs may be acceptable if workers process quickly; a depth of 100 can be severe if the oldest job has waited 30 minutes. Track oldest message age and processing latency alongside depth.

## 16. Memory Budgets for Caches and Queues

Both caches and queues can consume heap/off-heap/disk, but they are budgeted differently.

Cache budget:
- Maximum entry count or maximum weight/bytes.
- TTL and eviction policy.
- Key/value sizes.
- Object/map/metadata overhead.
- Number of cache regions and tenants.
- Heap or off-heap budget.
- Hit/miss ratio and churn rate.

Queue budget:
- Number of ready/in-flight items.
- Average and p99 message size.
- Number of copies/serialization buffers.
- Retry/DLQ retention.
- Consumer prefetch and batch size.
- Disk/replication budget if durable.
- Number of workers and downstream concurrency.

### 16.1. Memory estimation

For a cache:

    Cache memory ≈ entry count × (average key bytes + value bytes + metadata overhead)

For an in-memory queue:

    Queue memory ≈ queued items × (message bytes + object/queue overhead)

These are rough estimates; object headers, alignment, indexes, allocators, duplicate buffers, and serialization can make actual usage higher. Measure heap histograms, native memory, and RSS under representative load.

### 16.2. Cache eviction vs. queue overflow

When a cache is full, eviction can remove least-used entries; subsequent requests miss the cache and re-read the source of truth.

When a queue is full, dropping old or new items can lose unfinished work. Only drop if business policy allows it, such as best-effort telemetry or coalescing the latest state per key. For mandatory work, reject/backpressure or durable storage is a safer choice.

### 16.3. Do not cache large data without limits

A cache with a TTL but no size/weight limit can still grow very large under key churn or many tenants. TTL only limits entry age; it does not guarantee total entry count is capped at all times.

Set both TTL and maximum size/weight. For variable-sized values, use byte-based weight instead of entry counts alone.

## 17. Failure Modes and Handling

| Incident | Cache | Source of truth | Queue |
|---|---|---|---|
| Process restart | May be lost; rebuild | Recover from durable storage/replica/backup | In-memory may be lost; durable queue needs redelivery |
| Network partition | Miss/stale/unreachable | May lose read/write capability per topology | Producers/consumers may retry; backlog grows |
| Stale data | TTL/invalidation/version | Must protect transactions and write ordering | Messages may arrive late; need version/ordering |
| Overload | Evict/bypass or reject | Admission control and DB protection | Backpressure/reject/bounded retry |
| Corrupt entry/message | Delete or rebuild | Fix via controlled migration/repair | Retry then DLQ |
| Duplicate | Usually overwrite by key/version | Constraints and transactions | Idempotency/deduplication |

### 17.1. Cache outage

If a cache cluster goes down, all requests may hit the database creating a thundering herd. Use circuit breakers, bounded fallbacks, request coalescing, and admission control. Do not bypass the cache for unlimited requests if the database lacks capacity.

### 17.2. Queue outage

If the broker rejects enqueues, producers must retain work state in the source of truth or return an error for the caller to retry. With an outbox, events remain in the database and workers can publish them once the broker recovers.

Do not confirm request success if mandatory work has not been durably stored anywhere.

### 17.3. Source-of-truth outage

Caches can continue serving stale data if business rules allow, but there must be a clear freshness boundary. Do not let a cache become a temporary primary write store without a write-back log, conflict resolution, and recovery plan.

## 18. Security and Tenant Isolation

Cache keys must include all dimensions affecting access rights and content: tenant, locale, role/permission scope, version, or feature flags when applicable. If the key relies only on resource ID, a response filtered for tenant A's permissions could be returned to tenant B.

Do not cache secrets or sensitive data longer than policy allows. Encryption, access controls, short TTLs, explicit invalidation, and omitting payloads from logs may be required.

Queue messages also require authorization and validation. Do not trust a payload solely because it came from an internal broker; messages can be stale, malformed, or replayed. Avoid placing credentials in messages if secret references can be used instead.

## 19. Observing Caches, Sources, and Queues

Cache metrics:
- Hit/miss ratio per cache region.
- Entry count and estimated bytes.
- Eviction/expiration/invalidation rates.
- Load latency and backend fallback rate.
- Stampede/single-flight waiters.
- Stale response rate if measurable.
- Refresh failures and rebuild duration.

Source-of-truth metrics:
- Query/read/write latency.
- Transaction commits/rollbacks.
- Connection pool active/idle/pending.
- Replication lag.
- Storage usage, backup age, and restore tests.
- Errors/timeouts and lock contention.

Queue metrics:
- Ready depth and in-flight count.
- Oldest message age.
- Enqueue/dequeue/ack rates.
- Processing duration and failure rate.
- Retry count, attempt distribution, and DLQ depth.
- Redelivery/duplicate rate.
- Consumer lag and worker concurrency.
- Message bytes, retention, and disk usage.

### 19.1. Do not look only at hit ratio

A high cache hit ratio does not prove the cache is correct. The cache may be serving stale data or the wrong tenant. Check correctness, invalidation lag, and version mismatches.

Low queue depth does not prove work is being processed properly. Items may be acked prematurely or dead-lettered without monitoring. Track business outcomes and DLQs.

## 20. Testing Semantics and Recoverability

Important tests:

- Completely clear the cache and verify data is rebuilt from the source of truth.
- Concurrent cache misses on a hot key do not generate excessive queries.
- Update the source of truth then invalidate; test the race between fill and invalidate.
- Source outage: stale fallback works only on permitted endpoints.
- Queue consumer crashes before processing, between side effect and ack, and after commit but before ack.
- Duplicate delivery does not produce duplicate side effects.
- Retry policy stops at the threshold and routes poison messages to the DLQ.
- Broker outage: outbox retains events and publishes them after recovery.
- Queue full: producer backpressure/rejection within deadline.
- Cache full: eviction keeps memory under budget.
- Tenant key isolation does not return cross-tenant data.
- Process restart: distinguish an in-memory queue losing items from a durable queue redelivering.
- Restore source-of-truth backup and rebuild the cache from restored data.

Use fault injection or dedicated test brokers/databases to simulate crashes at critical boundaries. Testing only the happy path does not prove durability or idempotency.

## 21. Common Mistakes

1. Using a cache as the sole storage for business state.
2. Using TTL as a substitute for transactions or consistency contracts.
3. Using a queue as a key-value store for every read request.
4. Evicting unprocessed queue items without an allowed policy.
5. Acking a message before side effects are durably persisted.
6. Assuming at-least-once does not produce duplicates.
7. Retrying without limits and causing a retry storm.
8. Having no DLQ or not monitoring the DLQ.
9. Publishing an event after a DB commit via two independent commands and ignoring dual-write failures.
10. Invalidating cache before commit, causing the cache to reload stale data.
11. Cache stampede after many keys expire simultaneously.
12. Setting only a TTL without bounding maximum cache weight.
13. Looking only at queue depth while ignoring oldest message age.
14. Using read replicas for decisions requiring the latest state.
15. Letting large queue payloads consume unbounded heap or disk.
16. Omitting retries, in-flight items, and prefetch from the queue budget.
17. Not multiplying total cache/worker memory across replica counts.
18. Missing tenant or authorization scope in cache keys.

## 22. Design Checklist

Before choosing where to store data or work, confirm:

- Each data type has a clearly designated source of truth.
- Business invariants are protected at the source of truth.
- Caches hold only regenerable data or have a defined fallback.
- Caches have TTL, maximum size/weight, and an eviction policy.
- Freshness, stale-read, and invalidation contracts are explicitly documented.
- Cache misses/stampedes do not overload the database.
- Queues store actual jobs/events to process, not used as a cache substitute.
- Queue durability matches the consequence of losing an item.
- Ack occurs only after required results are durably written.
- Handlers are idempotent and have deduplication keys.
- Retries have backoff, jitter, deadlines, and max attempts.
- DLQs have retention, alerts, and replay procedures.
- Ordering/partition keys match business invariants.
- Outbox is used when atomicity between DB updates and event emission intent is required.
- Queue capacity, prefetch, worker concurrency, and producer rate are bounded.
- Caches and queues have separate memory/disk budgets.
- Metrics include hit/miss, eviction, queue age, retries, DLQs, and backend latency.
- Failure tests cover restarts, network outages, duplicates, and overload.
- Cache keys and message payloads respect tenant isolation and security policies.

Caches, sources of truth, and work queues may hold overlapping information, but they do not share the same authority or lifecycle. The source of truth protects business truth; caches accelerate reads with copies that can expire and be rebuilt; queues hold work until processed/acked under contract. By choosing the right role, setting appropriate durability and consistency, bounding capacity, and monitoring freshness/backlog, applications avoid stale data, lost jobs, memory growth, and cascading overload.
