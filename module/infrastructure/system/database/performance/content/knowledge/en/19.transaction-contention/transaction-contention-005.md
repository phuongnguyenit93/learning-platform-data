# Frequently Updated Keys, Shared Counters, and Write Throughput Limits

A system can read millions of records per minute yet remain bottlenecked by a single row updated continuously. Common examples include a view counter, a shared sequence number, inventory quantity for one SKU, a task state, an account balance, or a summary row storing an event count. When many transactions write to the same key, they must coordinate to preserve correctness. Transactions may queue for locks, wait on latches protecting storage structures, or contend on index pages and the transaction log.

A row or index region receiving concentrated writes is often called a **hot spot**. A hot spot can stall write throughput even when overall CPU has not peaked. Adding connections or workers sometimes merely lengthens the queue, raising wait times and p95/p99 latency without increasing completed transactions.

In the **DATABASE_PERFORMANCE** module, you need to identify heavily updated keys, distinguish lock contention from latch/page contention, understand why shared counters impose a serialization limit, and choose appropriate ways to distribute or batch writes. The goal is to uphold business rules while shortening contention windows and measurably increasing write throughput.

## 1. Hot Rows and Serialization Limits

Suppose every request increments an aggregate counter in the same row:

```sql
UPDATE system_counter
SET counter_value = counter_value + 1
WHERE counter_name = 'page_views';
```

The update must ensure two transactions do not overwrite each other's changes. The database generally locks the row or corresponding key during the update and holds the lock as required by transaction semantics. If many sessions update this exact row simultaneously, they must wait in turn under controlled ordering.

A single row can become a *serialization point*: even when transactions come from different users or application servers, they must take turns updating the same resource. Adding workers can increase the number of waiting transactions, but cannot make that single row process writes with unbounded parallelism.

### Hot Inventory Row Example

A best-selling product has a single inventory row:

```sql
UPDATE inventory
SET available_quantity = available_quantity - :quantity
WHERE product_id = :product_id
  AND available_quantity >= :quantity;
```

Keeping the check and update in the same statement avoids reading the quantity and writing back a stale value. Still, all purchase requests for the same `product_id` contend on that inventory row. This serialization may be a necessary limit to avoid overselling available stock.

### Signs of a Hot Row

- Many transactions waiting on the same lock or the same row.
- A very short `UPDATE` statement experiencing high wait times before completing.
- Throughput plateaus as workers increase, while latency and waiting session counts climb.
- A small set of keys, tenants, accounts, SKUs, or counters absorbs most write operations.
- CPU is not saturated, yet transaction duration, lock waits, or wait events spike.
- Frequent retries, deadlocks, or timeouts clustered around one object.

Not every slow transaction is caused by a hot row. Slow I/O, log flushes, triggers, foreign keys, index maintenance, network delays, or transactions holding locks too long can also create queues. Observe the exact contended resource.

## 2. Distinguishing Lock Contention, Latch Contention, and Index Page Contention

These three forms of contention are related but not identical.

| Contention type | What it protects | Common symptoms | Investigation direction |
|---|---|---|---|
| Lock contention | Logical data and concurrency rules between transactions | Transactions waiting on row/key/page/table locks, blocking chains | Identify blockers, statements, lock hold durations, and hot keys |
| Latch contention | Internal memory structures requiring brief safe updates | Waits on latches or buffer/page structures | Identify hot pages/structures, write patterns, and access distribution |
| Index/page contention | Writes concentrated on the same index page or region; may manifest as latch waits or lock waits depending on engine | Trailing leaf page of sequential index, page splits, or insert hotspots | Inspect index keys, insert ordering, partitioning, and specific waits |

**Locks** are typically tied to transactions and held for a duration to protect logical consistency. **Latches** are short-lived synchronization mechanisms protecting in-memory structures such as pages in the buffer pool. Latches do not replace transaction locks and are generally not controlled directly by user SQL.

A hot row can cause lock contention. A monotonically increasing key can concentrate inserts onto the trailing page of a B-tree, causing page/latch contention even though every newly inserted row is distinct. These two situations require different remedies: distributing row keys can relieve a row lock hotspot; changing key generation or index organization can relieve page contention.

### Why Can a Short Transaction Still Wait Long?

An update taking only a few milliseconds in isolation can wait hundreds of milliseconds when many sessions update the same row concurrently. Observed execution time includes time spent waiting to acquire access, processing time, and commit time. Looking only at SQL CPU time can miss the real cause.

## 3. Shared Counters and Atomic Updates

### Avoid Read-Then-Write with Stale Values

The following pattern risks lost updates without appropriate locking or concurrency control:

```sql
SELECT counter_value
FROM system_counter
WHERE counter_name = 'page_views';

-- Application adds 1 and sends the new value.
UPDATE system_counter
SET counter_value = :old_value_plus_one
WHERE counter_name = 'page_views';
```

Two sessions can both read `100` and both write `101`; one increment is lost. This is a lost update if the transaction and isolation level fail to prevent it.

For counters, use an atomic database-side update:

```sql
UPDATE system_counter
SET counter_value = counter_value + 1
WHERE counter_name = 'page_views';
```

Some DBMSs support returning the new value via `RETURNING`, `OUTPUT`, or an equivalent mechanism. Atomic updates close the read-then-write gap in the application, but do not remove contention: transactions still must update the same row.

### Incrementing by Multiple Units at Once

If the application already aggregates event counts, it can increment the counter in batches:

```sql
UPDATE system_counter
SET counter_value = counter_value + :delta
WHERE counter_name = 'page_views';
```

Instead of sending 100 single-unit updates, the application sends one update adding 100 units. This reduces round trips, commits, and lock acquisitions. It suits summary metrics that can tolerate update delay or have a reliable aggregation layer.

If each increment must be acknowledged immediately with individual business semantics, batching can change behavior or lose data if a worker crashes. Design durable buffers, idempotent retries, and reconciliation.

### Controlled Use of UPSERT

When counters are created dynamically by key, upsert mechanisms can insert a row if missing or increment it if present. Syntax differs across PostgreSQL (`ON CONFLICT`), MySQL (`ON DUPLICATE KEY UPDATE`), SQL Server (`UPDATE`/`INSERT` with transactions or appropriate safe patterns), and Oracle (`MERGE` or equivalent). Regardless of syntax, concurrent sessions updating the same key still contend.

Never use `SELECT MAX(id) + 1` to generate sequence numbers under concurrent workloads. Multiple transactions can read the same maximum value and generate duplicate IDs. Use identity columns, sequences, or the DBMS's dedicated key allocation mechanisms.

## 4. Striped or Sharded Counters

If a single counter becomes a hotspot, split it into multiple buckets. Each worker or a distribution function picks one bucket to update. When the total is needed, the system sums across buckets.

Example schema:

```sql
CREATE TABLE counter_bucket (
    counter_name VARCHAR(100) NOT NULL,
    bucket_id    INTEGER NOT NULL,
    counter_value BIGINT NOT NULL,
    PRIMARY KEY (counter_name, bucket_id)
);
```

A write selects one bucket:

```sql
UPDATE counter_bucket
SET counter_value = counter_value + :delta
WHERE counter_name = :counter_name
  AND bucket_id = :bucket_id;
```

Reading the total:

```sql
SELECT SUM(counter_value) AS total_value
FROM counter_bucket
WHERE counter_name = :counter_name;
```

With 64 buckets and relatively even write distribution, updates can proceed across independent rows rather than contending on one row. Actual improvement depends on load distribution, bucket count, indexes, engine, and how totals are read.

### How to Choose a Bucket?

- **By worker/shard:** each worker has a stable bucket; easy to distribute, though worker and bucket lifecycles must be managed.
- **By tenant or business group:** works well when load naturally distributes across tenants; very large tenants can still create hot buckets.
- **By hash of event/key:** distributes evenly if keys have sufficient cardinality; ensure retries of the same operation hit the same target bucket.
- **By time:** time-window buckets help querying and retention, though the current window still becomes a hot bucket if all writes land in one bucket.

Do not pick buckets randomly if idempotency or duplicate prevention is needed without a distinct event ID. A retried event landing in a different bucket could be double-counted. Attach an event ID or idempotency key and define a deterministic bucketing rule.

### Trade-offs of Sharding Counters

| Benefits | Costs and limitations |
|---|---|
| Fewer transactions writing to the same row | More rows and bucket-management logic |
| Can increase write throughput | Reading totals requires aggregating multiple buckets |
| Reduces hot rows under even distribution | Skewed buckets can still become hot |
| Enables batched updates per group | Requires handling retries, rollovers, and reconciliation |
| Scales across tenants/workers | Higher operational and observability complexity |

Striped counters suit view counts, event totals, metrics, and summary counters. They do not automatically fit account balances, exact inventory, or quota limits requiring atomic checks against a single value. For threshold-enforced data, sharding must be paired with a quota-allocation model proven correct.

## 5. Choosing Models for Data Requiring Strict Correctness

Not every hot row can be sharded. Some business rules require a single atomic decision point.

### Account Balances

Two concurrent withdrawals from one account must preserve non-negative balance and prevent lost updates. One approach is a conditional update:

```sql
UPDATE account_balance
SET balance = balance - :amount
WHERE account_id = :account_id
  AND balance >= :amount;
```

The application checks affected row count. If one row is updated, the withdrawal succeeds; otherwise, balance is insufficient or the account does not exist. Also handle account status, currency, limits, and ledger entries within the same transaction.

This remains a hot row if a single account receives heavy concurrent traffic. Options such as per-account queues, key-partitioned sequential processing, concurrency limits, or an append-only ledger model may be preferable to forcing one balance across independent rows.

### Inventory and Quotas

For inventory, quantities can be allocated across warehouses, regions, or reservation pools if business rules allow. For example, instead of one global inventory row for all requests, sellable stock can be split across fulfillment centers. However, you need workflows to rebalance stock between pools and ensure total allocations never exceed real inventory.

For quotas, pre-allocate slices of quota to each worker or partition. Each worker consumes locally and periodically requests replenishment. This reduces updates to the global counter, though unused quota can remain stranded on a worker. Define drift bounds, crash recovery behavior, and reclamation mechanisms.

### Ledgers or Event Logs

If full history is required, storing immutable append-only debit/credit events and deriving balances or read views can be an option. Appending usually distributes better than updating one summary row, though reading real-time balances requires projections or snapshots and may introduce lag. For financial systems, ledgers must enforce immutability rules, idempotency keys, processing order, and strict reconciliation.

## 6. Hot Spots on Indexes and Monotonically Increasing Keys

Write contention does not come solely from one logical row. A B-tree index on a sequentially increasing key such as an identity or timestamp can send many concurrent inserts to the rightmost leaf page. Distinct rows can still contend on the same physical page.

Example:

```sql
CREATE TABLE event_log (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    created_at TIMESTAMP NOT NULL
);
```

At very high insert rates, the trailing page of the primary key index can receive concentrated writes. Some engines include optimizations for sequential inserts; in other cases, latch/page waits can emerge.

### Directions to Reduce Page Contention

- Evaluate which indexes are genuinely needed; every secondary index adds write work.
- Partition or distribute keys by tenant/shard if the data model allows.
- Review index design and fill factor/page split behavior per DBMS after measurement.
- For append-only workloads, consider time-based partitioning to bound maintenance and query scope.
- Use batch inserts or bulk loads where appropriate to reduce per-row overhead.
- Check sequence/identity caching and allocation settings rather than generating IDs via queries.

Do not mechanically replace sequential keys with random UUIDs. Random keys can relieve trailing-page concentration but increase fragmentation, page splits, index size, and random I/O. Consider time-ordered IDs or shard-prefixed keys if compatible with global requirements and the DBMS.

### Sequences Are Not Business Counters

Sequences/identities are well suited for issuing unique IDs, but generally do not guarantee gapless sequences. Rollbacks, caches, process crashes, or allocation mechanisms can skip issued values. If regulations require gapless invoice numbers, design a dedicated mechanism with locking and transaction controls; do not assume sequences provide gapless numbering automatically.

## 7. Shortening Lock Hold Times

Even when a hot row must be updated, you can shorten the time each transaction holds resources by tightening the critical section.

- Never call external APIs, send emails, or wait on users inside a lock-holding transaction.
- Perform non-database calculations before opening the transaction.
- Read and update only necessary rows; avoid broad queries before writing.
- Commit promptly once atomic changes complete.
- Avoid long transactions for bulk processing when safe batching is possible.
- Maintain consistent lock acquisition order across code paths to reduce deadlock risk.
- Configure reasonable timeouts and handle lock wait errors in the application.

Bad example:

```text
BEGIN TRANSACTION
  lock inventory row
  call payment service over network
  wait several seconds for response
  update order
COMMIT
```

During the network call, the lock can remain held. A better design separates external steps outside the transaction, then uses a short transaction to confirm database state changes; if coordinating multiple systems, use a state machine, outbox, or saga with explicit states.

However, do not split a transaction in a way that breaks required business atomicity. For balance or inventory updates, the decision check and write must reside in the same appropriate concurrency unit.

## 8. Batching, Event Aggregation, and Asynchronous Updates

### Batch Updates

Combining multiple changes into one statement reduces round trips, parse/execute overhead, and commits. Example:

```sql
UPDATE counter_bucket
SET counter_value = counter_value + :delta
WHERE counter_name = :name
  AND bucket_id = :bucket;
```

A larger batch reduces lock acquisitions, but can hold locks longer, generate larger log records, and delay other transactions. Test multiple batch sizes and measure throughput, latency, log bytes, lock duration, and replication lag.

### In-Memory Event Aggregation

Applications can accumulate increments over a brief window and flush `delta` once. If data is purely statistical and tolerates eventual consistency, this reduces database load. However, in-memory buffers can be lost on process crashes.

For events that must not be lost, use a durable queue, event log, or outbox. Workers read in batches, apply idempotent writes, and acknowledge messages after the transaction commits. Include retries, dead-letter handling, replay, and event count reconciliation.

### Asynchronous Projections

A system can store immutable source events and update summary tables asynchronously via a stream. Summary tables serve fast reads while lagging behind source events. Define freshness SLAs, late-arriving event handling, event ordering, and projection rebuild capabilities.

Do not rely on eventual consistency for decisions requiring immediate accuracy, such as approving transactions against credit limits, unless allocation or reservation mechanisms enforce limits.

## 9. DBMS-Specific Mechanisms

Wait names and internal implementations differ, yet the principles of identifying hot rows, shortening lock holds, and distributing load apply across engines.

### PostgreSQL

PostgreSQL uses row-level locks for most update operations and MVCC so readers do not necessarily block writers the way some other engines do. Concurrent transactions updating the same row must still serialize; later sessions may wait for earlier transactions to finish. Investigate using `pg_stat_activity`, `pg_locks`, wait events, and blocking queries.

Example incrementing a counter and returning the new value:

```sql
UPDATE system_counter
SET counter_value = counter_value + 1
WHERE counter_name = 'page_views'
RETURNING counter_value;
```

PostgreSQL sequences can use caching to reduce synchronization overhead when issuing values. Sequences do not guarantee gapless numbering, and issued values are not rolled back on transaction abort. For hot updates, inspect dead tuples, vacuum, HOT update eligibility, `fillfactor`, and whether indexes reference modified columns. Updating an indexed column can reduce HOT update eligibility.

### SQL Server

SQL Server uses a lock manager for transaction locks and latches for in-memory structures. Commonly inspected waits include `LCK_M_*` for locks, `PAGELATCH_*` for in-memory page latches, and `PAGEIOLATCH_*` for page I/O waits; read the exact wait type and associated resource. `PAGELATCH_EX` on a trailing index page can suggest insert page contention, though you must pinpoint the specific object/index/page.

Use Query Store, actual execution plans, `sys.dm_exec_requests`, `sys.dm_tran_locks`, and related DMVs to identify blockers, waits, and statements. Do not enable heavy traces or prolonged data collection without evaluating overhead.

Sequences support `CACHE` and allocation options; caching reduces number-generation overhead without creating gapless ranges. For sequential-insert tables, inspect latch waits, page splits, index design, and version-appropriate options before switching to random keys.

### MySQL/InnoDB

InnoDB uses record locks, gap/next-key locks, and internal latching mechanisms. Contention can come from updating the same record, range locking at higher isolation levels, or inserts concentrated on an index region. Inspect `performance_schema`, `sys` schema, and `SHOW ENGINE INNODB STATUS` to find waiting transactions, deadlocks, and lock waits.

InnoDB provides different `AUTO_INCREMENT` locking modes depending on version and configuration. For concurrent inserts, examine `innodb_autoinc_lock_mode` and insert statement characteristics. Changing the mode affects concurrency and ID order reproducibility for certain insert forms; check documentation for your exact version and replication mode.

### Oracle Database

Oracle uses row locks and internal synchronization mechanisms. Multiple sessions updating the same row can wait on a TX enqueue; block structure contention can surface as waits such as `buffer busy waits` or related events depending on version and workload. Use AWR/ASH (if licensed), `V$SESSION`, `V$LOCK`, `V$SQL`, and `DBMS_XPLAN` to pinpoint waiting sessions and target objects.

Sequences with `CACHE` generally reduce synchronization cost under high concurrency. `NOCACHE` increases synchronization overhead and should not be used merely to chase gapless sequences; sequences are still not gapless. For hot blocks, determine whether the block is a data block, index leaf block, segment header, or another structure before changing design.

## 10. Systematic Hot Spot Diagnosis

An effective investigation ties waits to specific SQL statements, locks, and objects.

1. **Confirm symptoms:** has write throughput stalled, which operations show rising p95/p99, and are timeouts/deadlocks increasing?
2. **Identify primary waits:** lock waits, latch waits, I/O, log flush, CPU, or network? What share of execution time is spent waiting?
3. **Locate blockers or hot resources:** which transactions hold locks long, and which rows/indexes/pages receive concentrated writes?
4. **Map to query fingerprints:** which statements update the object, at what frequency, and with which parameters?
5. **Measure key distribution:** does a single key account for most writes, or is load evenly distributed?
6. **Inspect transactions:** are there network calls, long processing, or multi-table updates before commit?
7. **Inspect indexes:** must many indexes be updated, does a sequential index have a hot trailing page, page splits, or range locks?
8. **Form hypotheses:** shorten transactions, batch writes, striped counters, sequence caching, index changes, or key-partitioned queues?
9. **Test under control:** keep data and workload fixed, changing one variable at a time.
10. **Re-measure and verify correctness:** throughput, latency, waits, retries, lost updates, duplicates, and business invariants.

### Metrics to Track

| Metric | Interpretation |
|---|---|
| Transactions/second | Actual completed commits, not submitted request rate |
| Lock wait time and blocked sessions | Severity of lock waiting and number of impacted sessions |
| Latch/page waits | Contention on storage structures or buffer pages |
| p50/p95/p99 | Latency distribution, especially tail latency as queues grow |
| Deadlock/timeout/retry rate | Coordination cost and errors under concurrent load |
| Log bytes/flush latency | Log write and commit durability limits |
| CPU, IOPS, storage latency | Distinguishes hardware resource bottlenecks from serialization points |
| Hot-key distribution | Share of operations hitting specific keys |

Measure throughput by successful committed transactions. A system might receive 10,000 requests/sec while committing only 2,000 transactions/sec; the remainder waiting or retrying does not represent completed capacity.

## 11. Designing Load Tests for Hot Rows

Single-client tests cannot expose contention. Scale worker concurrency upward and inspect the throughput/latency curve.

A test scenario should include:

- A group of workers updating the same key to intentionally create a hot row.
- A control group of workers updating distributed keys.
- Increasing concurrency levels, e.g., 1, 4, 8, 16, 32, 64 workers depending on environment capacity.
- Equal operation counts and durability settings for fair comparison.
- Measurements of transaction duration, waits, commit throughput, p95/p99, and errors.
- Separate warm-up and steady-state measurement phases; isolate cold-cache effects.
- Final sum/value checks to detect lost updates or double counting.

If throughput climbs to a plateau and flattens while p99 and lock waits keep climbing, a serialized resource is limiting the system. If throughput flattens at 100% CPU, CPU rather than the hot row may be the limit. If log flushes dominate time, adding buckets may not overcome commit log limits.

## 12. Choosing Remedies by Data Type

| Data type | Common issue | Remedies to evaluate |
|---|---|---|
| Statistical counters | Repeated increments on one row | Striped counters, delta batching, event logs and async projections |
| Page views or metrics | Very high write rate, small delay acceptable | Durable buffers, batch flushes, worker/time buckets |
| Inventory | Many purchase requests for the same SKU | Atomic conditional updates, reservations, warehouse/pool allocation if business rules allow |
| Account balances | Must enforce balance and transaction order | Short transactions, per-account serialization, ledgers, and idempotency controls |
| ID numbers | Many sessions requesting IDs | Identity/sequence cache, ID range allocation; never use MAX+1 |
| Task status | Many workers updating task states | Batch claiming, leased locks, optimistic versioning, and key-partitioned queues |
| Sequential index inserts | Heavy inserts into trailing page | Latch/page analysis, index design, partitioning, or appropriate key distribution |

Never choose a remedy based on speed alone. Preserve invariants such as no overselling inventory, no double-posting ledger entries, no dropped events, and no duplicate IDs.

## 13. Common Mistakes

1. **Adding connections to fix bottlenecks:** can simply lengthen lock queues.
2. **Reading and updating counters in application code:** risks lost updates without proper concurrency control.
3. **Assuming atomic UPDATE eliminates contention:** it guarantees correct arithmetic, yet concurrent sessions still serialize on the same row.
4. **Sharding counters while reading sums constantly:** aggregation cost can shift the bottleneck onto the read path.
5. **Picking random buckets without idempotency:** retries can double-count an event across different buckets.
6. **Sharding globally constrained data without allocation controls:** can cause overselling or quota breaches.
7. **Switching to random UUIDs blindly to avoid trailing pages:** can increase page splits and random I/O.
8. **Holding transactions open during external service calls:** extends lock hold duration.
9. **Overly large batches:** reduces round trips but increases lock duration, log volume, and rollback time.
10. **Expecting gapless numbering from sequences:** sequences/identities generally do not guarantee gap-free ranges.
11. **Checking only CPU:** lock/latch waits or log flushes can cap throughput while CPU remains low.
12. **Skipping correctness checks after tuning:** higher throughput accompanied by lost updates, double counts, or invariant violations is a failure.

## 14. Pre-Deployment Checklist

- [ ] Confirmed hot rows, hot keys, or hot indexes/pages with observed metrics.
- [ ] Distinguished lock waits from latch/page waits, I/O, and log flushes.
- [ ] Verified the specific SQL statements, transactions, and keys causing contention.
- [ ] Checked for read-modify-write patterns risking lost updates.
- [ ] Shortened transactions and removed external waits from critical sections.
- [ ] Selected atomic updates, batching, striped counters, queues, or sequences matching invariants.
- [ ] Implemented idempotency and safe retries when aggregating or distributing events.
- [ ] Evaluated index maintenance, page splits, cache effects, and extra write overhead.
- [ ] Tested across multiple concurrency levels with both hot-key and distributed-key groups.
- [ ] Measured commit throughput, p95/p99, waits, logs, CPU, and I/O before and after.
- [ ] Verified final totals, zero lost/duplicated updates, and all business invariants.
- [ ] Prepared a rollback or load-shedding plan if contention worsens post-deployment.

Frequently updated keys and shared counters can become serialization points that limit write throughput even when the rest of the database is unsaturated. Identify the exact contention type, shorten lock hold times, and choose an appropriate write distribution strategy: batching or striped counters for summary metrics, atomic updates and reservations for inventory, key-based serialization or ledgers for strict invariants, and sequence caching for ID generation. Every change must be tested under concurrent load, measuring committed transactions and tail latency while verifying zero lost updates, zero duplicates, and full adherence to business rules.
