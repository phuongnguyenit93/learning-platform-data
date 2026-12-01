# Designing Summary Tables or Derived Data with Explicit Update Contracts

In the **Data Modeling** chapter of the **DATABASE_PERFORMANCE** module, summary tables and derived data organize information in shapes tailored to frequent read paths. An application might otherwise have to join multiple tables, recompute balances, count statuses, or merge customer details into every order on each render. Pre-storing computed results can reduce read counts, joins, and computation cost. However, derived data is only helpful when the system knows clearly which data is the source of truth, by what rules results are computed, and how they are updated when the source changes.

Designing a derived table must therefore start with an update contract. This contract defines the grain of each row, identifying keys, data sources, events that change the result, handling of inserts/updates/deletes, consistency level, acceptable lag, deduplication, recovery, and reconciliation. Without these rules, a derived table quickly turns into a stale or inaccurate copy that nobody trusts.

## 1. Distinguishing Source Data from Derived Data

**Source data** (*source of truth*) is the authoritative data recorded by business operations. **Derived data** is a result computed from one or more sources to serve a specific read access pattern.

For example, a sales system might have:

| Data | Role | Example |
|---|---|---|
| `orders` | Authoritative source for orders | Order ID, customer, status, creation timestamp |
| `order_items` | Authoritative source for line items | Product, quantity, unit price, discount |
| `payments` | Authoritative source for payments | Amount, method, payment status |
| `order_read_model` | Derived data for order screens | Customer name, total amount, display status |
| `daily_store_summary` | Aggregated data for reporting | Daily revenue per store |
| `search_document` | Derived data for search | Normalized text and filter fields |

When a customer changes their name, `customers.name` may be the authoritative source; the name copied into `order_read_model` is derived data. When a line item is added to an order, the displayed total in the projection must update according to pricing rules. If a payment is refunded, the paid total must reflect the refund event.

Avoid treating multiple tables as authoritative sources for the same attribute. If both the orders table and a summary table allow direct edits to the total amount, the system will have no authoritative truth when discrepancies arise.

## 2. When Should You Create a Summary Table or Projection?

Derived data is appropriate when a read path has high frequency, high computational cost, or needs a different shape from the write model. Common cases include:

- List screens needing status, customer name, total amount, and item count in a single read.
- Dashboards continuously aggregating revenue, transaction counts, or entity counts over time.
- Detail pages requiring a pre-assembled document combining data from multiple tables.
- Search filters needing normalized fields or specialized indexes.
- Balances or inventory counts needing fast reads while mutation history is stored separately.

Before creating the table, measure the current read path. Record call frequency, elapsed time, CPU, logical reads, join count, intermediate row counts, and p95/p99 latency. If the current query is already fast enough or rarely called, adding a projection may only add complexity.

### 2.1. Forms of Derived Data

| Form | Contents | Common Update Mechanism |
|---|---|---|
| Summary table | Metrics aggregated at a defined grain | Batch, CDC, events, or synchronous transaction |
| Read model / projection | Data shaped optimally for a screen or API | Synchronous transaction or asynchronous consumer |
| Materialized view | Query result stored by the database | Full or incremental refresh depending on DBMS |
| Counter | Maintained count or accumulated value | Delta on source change, with reconciliation |
| Search document | Joined and normalized content for search | Events, CDC, or sync pipeline |
| Cache | Temporary copy to reduce source hits | TTL, invalidation, or event-driven updates |

These forms can be combined, yet they do not share identical semantics. A cache can be evicted and rebuilt; a balance table or read model may be a critical part of the user-serving path and require stricter recovery procedures.

## 3. Defining Grain, Keys, and Data Rules

Grain describes what a single row represents. Write one clear sentence before creating the schema. For example:

> One row in `order_read_model` represents the latest display state of exactly one order.

Or:

> One row in `daily_store_summary` represents the revenue of one store on one business date in one currency.

The grain dictates the primary key, retained dimensions, and aggregation rules. If the grain is ambiguous, data can be double-counted or fail to update cleanly when an attribute changes.

### 3.1. Choosing Stable Keys

- Per-order projections typically use `order_id` as the key.
- Daily/store/currency summaries use the composite `(business_date, store_id, currency_code)`.
- Per-tenant/status counters use `(tenant_id, status)`.
- Entity-versioned projections may also store `source_version` to detect stale events.

The key must match the exact grain and carry a unique constraint so the database enforces uniqueness. Do not rely on `SELECT` before `INSERT` as a uniqueness mechanism, because two concurrent transactions can both observe no existing row and both insert.

### 3.2. Defining Derived Metrics and Attributes

For each derived field, specify explicitly:

- Calculation formula and source fields.
- Rules for `NULL`, rounding, currency, time zones, and qualifying statuses.
- Whether the metric is additive across dimensions.
- When source data is edited or deleted, whether the result is replaced, adjusted by delta, or recomputed.
- What value is valid when source fields are missing or events arrive late.

For instance, `paid_total` might be the sum of settled payments minus settled refunds. It does not necessarily equal `orders.total_amount`, because an order may be underpaid, paid in installments, or partially refunded.

### 3.3. Storing Provenance and Update Timestamps

Columns such as `source_version`, `refreshed_at`, `last_event_id`, or `source_watermark` help answer where and how recently a projection was updated. They also support stale-data detection, pipeline replays, and reconciliation.

Do not use a bare timestamp in place of a version if the system can receive events out of order. Timestamps from different hosts can experience clock skew; a monotonically increasing per-aggregate version or source-assigned sequence is much more reliable for determining change order.

## 4. Choosing an Appropriate Update Mechanism

Four common mechanism categories exist. Choose based on freshness requirements, ability to update in the same transaction, write overhead, and operational complexity.

| Mechanism | Characteristics | Suitable When |
|---|---|---|
| Synchronous update in transaction | Source and projection commit together | Same database, short logic, immediate consistency needed |
| Transactional outbox and consumer | Write source and event in one transaction; projection updates later | Asynchronous processing needed or multiple downstream systems |
| CDC from transaction log | Reads committed changes from database log | Syncing multiple tables or systems with minimal app changes |
| Periodic batch / recomputation | Recomputes on a schedule or time window | Reports tolerate lag and suit batch processing |

No single mechanism fits all data. You can update a small counter synchronously in a transaction while updating a search document asynchronously via an outbox. A reporting summary table might rebuild daily, while an order read model updates in near real time.

## 5. Synchronous Updates in the Same Transaction

If source data and projection live in the same database and update logic is simple, both can be written in one transaction. When the transaction commits, both take effect; when it rolls back, both are reverted.

For example, a source table records balance ledger entries and a projection table holds current balances:

```sql
CREATE TABLE account_ledger (
    entry_id       bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id       uuid NOT NULL UNIQUE,
    account_id     bigint NOT NULL,
    amount_delta   numeric(20, 2) NOT NULL,
    created_at     timestamptz NOT NULL
);

CREATE TABLE account_balance_projection (
    account_id     bigint PRIMARY KEY,
    balance        numeric(20, 2) NOT NULL,
    updated_at     timestamptz NOT NULL
);
```

When recording a movement, you can insert the ledger entry and update the projection only if `event_id` is new:

```sql
BEGIN;

WITH inserted_entry AS (
    INSERT INTO account_ledger (
        event_id, account_id, amount_delta, created_at
    )
    VALUES (
        :event_id, :account_id, :amount_delta, clock_timestamp()
    )
    ON CONFLICT (event_id) DO NOTHING
    RETURNING account_id, amount_delta
)
INSERT INTO account_balance_projection (
    account_id, balance, updated_at
)
SELECT account_id, amount_delta, clock_timestamp()
FROM inserted_entry
ON CONFLICT (account_id)
DO UPDATE SET
    balance = account_balance_projection.balance + EXCLUDED.balance,
    updated_at = EXCLUDED.updated_at;

COMMIT;
```

This example uses PostgreSQL syntax. The unique constraint on `event_id` prevents double-counting the same movement on application retries. The CTE returns only the newly inserted row; if the event already existed, the projection is not incremented again. Ledger and projection share the same transaction, preventing a state where the ledger commits while the projection misses the update due to a mid-step failure.

This is an illustrative example of a derived balance; real financial systems also require currency rules, limit checks, posting order, account locking, reconciliation, and authorization controls. Do not use simple blind addition if business rules require non-negative balance checks or multiple posting types.

### 5.1. Advantages and Limitations

The advantage is read-your-writes consistency right after commit and relatively straightforward recovery logic. In exchange, transactions last longer, write more data, and can create contention if many transactions update the same projection row.

Never make network calls, send emails, or publish messages to an external broker inside a database transaction and assume both systems commit atomically. A database transaction does not guarantee atomicity with external services. Use an outbox or a purpose-built distributed protocol.

## 6. Transactional Outbox for Asynchronous Updates

When a projection lives in another database, search engine, or distributed cache, the application typically needs to emit an event after source data commits. If you write the source first and publish the message afterward, the process can crash between steps: data commits while the message is lost. If you publish first and the source transaction rolls back, consumers may process a change that was never committed.

The transactional outbox closes this gap by writing the source change and an outbox record in the same transaction.

```sql
CREATE TABLE outbox_events (
    event_id          uuid PRIMARY KEY,
    aggregate_type    text NOT NULL,
    aggregate_id      text NOT NULL,
    aggregate_version bigint NOT NULL,
    event_type        text NOT NULL,
    payload           jsonb NOT NULL,
    created_at        timestamptz NOT NULL,
    published_at      timestamptz
);
```

Business transaction:

```sql
BEGIN;

UPDATE orders
SET status = 'COMPLETED',
    version = version + 1,
    updated_at = clock_timestamp()
WHERE order_id = :order_id;

INSERT INTO outbox_events (
    event_id, aggregate_type, aggregate_id, aggregate_version,
    event_type, payload, created_at
)
VALUES (
    :event_id, 'order', :order_id, :new_version,
    'OrderCompleted', :payload::jsonb, clock_timestamp()
);

COMMIT;
```

A background worker reads the outbox and publishes to the broker. If the worker publishes successfully but crashes before marking `published_at`, the event may be sent again. Thus, a properly operated outbox avoids losing committed events, yet consumers must still accept at-least-once delivery and process idempotently.

### 6.1. Consumer Deduplication

The consumer can record processed event IDs in the same transaction as the projection update:

```sql
CREATE TABLE processed_events (
    event_id     uuid PRIMARY KEY,
    processed_at timestamptz NOT NULL
);
```

General processing pattern:

1. Start a transaction in the projection database.
2. Insert `event_id` into `processed_events` protected by a unique constraint.
3. Update the projection only if the insert succeeded.
4. Commit both operations together.
5. Acknowledge the message to the broker only after the transaction commits.

If the message is redelivered, the unique constraint detects the already-processed event and the consumer skips reapplying the change. If the transaction rolls back, both the processed marker and the projection roll back together so the message can be retried.

### 6.2. Handling Out-of-Order Events

Deduplication alone does not solve out-of-order events. For example, `OrderCompleted` version 5 might arrive after `OrderCancelled` version 6; if version 5 overwrites version 6, the projection regresses to a stale state.

For events carrying the full new state, apply updates only when `incoming_version > source_version`:

```sql
UPDATE order_read_model
SET status = :status,
    total_amount = :total_amount,
    source_version = :incoming_version,
    refreshed_at = clock_timestamp()
WHERE order_id = :order_id
  AND source_version < :incoming_version;
```

If events carry only deltas such as `+10` or `-5`, you cannot simply discard older versions without checking for gaps, because an unapplied delta could be lost. In that case, enforce per-aggregate sequential ordering, verify the next expected version, or buffer and sort missing events before applying.

## 7. CDC from the Transaction Log

Change Data Capture (CDC) reads committed changes from the database's transaction log or capture mechanism and streams them to consumers. CDC is useful when synchronizing multiple tables or building projections without adding publishing logic to every application write path.

A CDC pipeline typically includes:

1. Source database and corresponding log/LSN/binlog/SCN position.
2. Connector reading inserts, updates, deletes, and transaction metadata.
3. Broker or intermediate event storage.
4. Consumer mapping changes into projections.
5. Checkpoint storing the processed position and a replay mechanism.

CDC may emit before-images, after-images, or only a subset of columns depending on configuration and DBMS. Consumers must understand the payload semantics. If only after-images are received, computing a delta for a running aggregate may require reading the previous state from the projection or retaining the prior record.

CDC does not inherently understand business intent. A status change on an `orders` row might need to update counters, search documents, inventory, or summary tables according to different rules. Build a controlled transformation layer, handle schema evolution, and preserve transaction/aggregate ordering where needed.

## 8. Batching and Scoped Recomputation

Batching fits when data can lag on a schedule or changes concentrate by day/period. You can recompute the entire summary or only a targeted scope such as the latest day, current partition, or modified tenants.

For example, `daily_order_summary` recomputed for a single date:

```sql
BEGIN;

DELETE FROM daily_order_summary
WHERE business_date = :business_date;

INSERT INTO daily_order_summary (
    business_date, tenant_id, order_count, net_amount, refreshed_at
)
SELECT created_at::date,
       tenant_id,
       COUNT(*),
       SUM(net_amount),
       clock_timestamp()
FROM orders
WHERE status = 'COMPLETED'
  AND created_at >= :day_start
  AND created_at <  :next_day_start
GROUP BY created_at::date, tenant_id;

COMMIT;
```

This PostgreSQL example atomically recomputes a single-day scope in one transaction. On large tables, deleting and inserting in one transaction can generate heavy WAL volume, hold locks too long, or impact read queries. You can load into a staging table and publish via partition exchange, table swap, or an engine-appropriate mechanism.

### 8.1. Choosing the Recomputation Scope

- **Full table:** simple and easy to reconcile, but costly when the source is large.
- **Single partition:** fits data partitioned by time or tenant.
- **Recent sliding window:** captures late-arriving transactions over the last few days.
- **Changed keys only:** saves work, though you must know every affected key and update both old and new keys when a row changes dimensions.

If an order moves from day 10 to day 11, both day 10 and day 11 buckets must be recomputed. Recomputing only the new bucket leaves the old total stale.

### 8.2. Watermarks

A watermark represents the source position or timestamp processed so far. It can be an LSN, sequence, batch ID, or timestamp. A watermark must advance only after all changes prior to that position have been durably applied.

A bare timestamp can be unsafe when multiple rows share the same timestamp, clocks skew, or older records are edited. If using `updated_at`, include a deterministic tie-breaker, overlapping lookback windows, and deduplication. With CDC, prefer checkpointing by the log position supplied by the connector.

## 9. Handling Inserts, Updates, Deletes, and Dimension Changes

A complete update contract must specify the delta for every change type.

| Source Change | Impact on Derived Data | Common Handling |
|---|---|---|
| Insert | Add row or increment metric at corresponding grain | Insert projection or add delta |
| Update to attribute not used in projection | No projection change needed | Ignore event or update metadata only if needed |
| Update to copied attribute | Replace old value with new value | Upsert new state by version |
| Update to dimension / grain | Move contribution from old key to new key | Subtract from old bucket, add to new bucket |
| Delete | Remove projection or reverse contribution | Delete/soft delete or negative delta |
| Cancellation / refund | Change status or metric | Record adjustment event; do not blindly re-add totals |

For total revenue, updating from 100 to 120 requires a `+20` delta if the old value is known. Without a before-image, the consumer can read the old value from the projection and compute the difference, provided sequential per-key processing and deduplication are guaranteed.

For projections storing the full latest state, overwriting derived fields from the latest versioned snapshot is usually safer than applying non-idempotent deltas.

## 10. Consistency Levels and Data Freshness

Derived data can be updated synchronously or asynchronously. Choose the consistency level based on required application behavior.

| Service Level | Characteristics | Suitable Examples |
|---|---|---|
| Synchronous in transaction | Projection consistent immediately after source commit in same database | Balances read immediately after write, quota-enforcing counters |
| Near real-time | Events processed after commit with small, measurable lag | Search documents, order tracking screens |
| Batched | Projection updated on a schedule or window | Daily reports, historical analytics |
| Approximate / cached | Tolerates staleness within TTL or slight error | Large-scale dashboards, trend metrics |

### 10.1. Publishing Freshness Metadata

Asynchronous projections should store `refreshed_at`, `source_version`, or a watermark. APIs can return metadata like `data_as_of` so clients know how current the data is. Do not market data as "real-time" if the pipeline lags by minutes or has unprocessed backlogs.

### 10.2. Reading Source and Projection in the Same Flow

If an API reads order metadata from the source table while reading the total from a projection, the two parts may reflect different versions. Decide whether this transient skew is acceptable. You can return both source and projection versions to detect drift, wait for the projection to catch up, or fall back to the source for strongly consistent flows.

### 10.3. Avoiding Long-Running Source Transactions

Never keep a source transaction open waiting for an asynchronous consumer. Long transactions extend lock hold times, retain old MVCC row versions, and strain logs. Commit the source alongside the outbox, then let consumers update projections independently.

## 11. Concurrency Handling and Hotspots

Multiple transactions may update the same counter or summary row concurrently. Without locking or atomic updates, read-modify-write sequences can lose updates.

Unsafe concurrency example:

1. Transaction A reads `counter = 10`.
2. Transaction B also reads `counter = 10`.
3. A writes `11`.
4. B writes `11`.

The true total should be `12`, yet the database ends up with `11`. Use atomic updates such as `SET counter = counter + 1`, locked upserts, row locks, or optimistic concurrency with version checks.

### 11.1. Locks and Update Ordering

When a transaction must update multiple summary rows, acquire locks in a deterministic order to minimize deadlock risk. Keep transactions short and avoid external I/O while holding locks. Use bounded retries for deadlocks or serialization failures, relying on idempotency for safety.

### 11.2. Hot Keys

A single tenant or product with overwhelming update volume can turn one counter row into a hotspot. Mitigations include:

- Sharding the counter into buckets by shard key or time slice and summing on read.
- Coalescing multiple events into a single batched update.
- Updating asynchronously if business rules tolerate lag.
- Separating read and write workloads onto dedicated projections.

Counter sharding increases read and reconciliation costs. Measure lock waits, update latency, and throughput before adopting it.

### 11.3. Versions and Optimistic Concurrency

For projections holding the latest state, `source_version` can prevent stale events from overwriting newer ones. If an update fails due to a version mismatch, the consumer must distinguish an already-obsolete event, a missing preceding event, and a conflict requiring retry. Never silently ignore a version gap when events are non-replaceable deltas.

## 12. Safe Rebuilds and Backfills

Projections must be rebuildable from the source. Rebuilds must avoid gaps between the snapshot data and changes occurring while copying.

A rollout process for a new projection might include:

1. Determine the starting CDC position or event sequence.
2. Take a consistent source snapshot at that exact position if supported by the system.
3. Load the snapshot into the new or staging projection table.
4. Replay changes occurring after the snapshot position in required order.
5. Reconcile row counts, monetary totals, statuses, and versions across data groups.
6. Wait for the consumer to catch up to the watermark and verify backlog is zero or within bounds.
7. Cut read traffic over to the new projection with a rollback path ready.
8. Retain the old projection during a validation window and drop it only after sufficient verification.

If the snapshot and log position are not cleanly aligned, changes occurring during backfill can be missed or double-applied. Use connector-supported consistent snapshot/CDC mechanisms; never stitch together approximate timestamps and assume zero gaps.

### 12.1. Versioned Rebuilds

You can add a `projection_version` or create a new table for a new schema/logic version. Populate and validate the new table before switching the application. This reduces the risk of mutating a live user-facing projection in place and lets you revert to the prior version if results fall short.

### 12.2. Reconciliation

Reconciliation must compare at the projection's grain and business rules, not just grand system-wide totals. For example, in a daily/store revenue summary, compare each `(business_date, store_id, currency_code)` key to pinpoint drifting groups. For an order read model, verify versions, statuses, and key fields across a sample or the full dataset depending on scale.

## 13. Indexing and Storage Design for Projections

Projections are optimized for known read queries. Choose indexes based on filter predicates, sort orders, and grain:

- Place a primary/unique constraint matching the grain to prevent duplicate rows.
- Index common filters; equality columns normally precede range columns in composite indexes when suited to the workload.
- Include only needed columns in covering indexes; avoid overly wide indexes.
- Partition by time when pruning, retention, or periodic rebuilds are required.
- Pick data types with adequate precision matching the value domain.
- Store `source_version`, `refreshed_at`, and processing state when helpful for operations.

Do not copy every source column into a projection out of habit. Every extra column increases storage, write cost, and synchronization risk. Store only fields needed by the target read path or required to compute updates.

## 14. Monitoring Update Operations

A projection that reads fast yet continuously lags or drifts is not a good solution. Monitor both read speed and update pipeline health.

| Category | Metrics to Track | Meaning |
|---|---|---|
| Freshness | `now - refreshed_at`, source watermark lag | How far behind the projection is |
| Backlog | Pending event/batch count and oldest event age | Whether consumers keep pace with the source |
| Throughput | Events/second, rows/second, batch duration | Change-processing capacity |
| Errors | Retries, dead-letter count, schema mismatches, parse failures | Rate of unapplied changes |
| Idempotency | Duplicate events, duplicate-key hits, replay counts | Whether deduplication is working |
| Consistency | Source-vs-projection diffs, version gaps | Whether derived data is accurate |
| Resources | CPU, I/O, log volume, lock waits, memory, storage | Cost of maintaining the projection |
| Reads | p95/p99 latency, logical reads, cache hits, timeouts | Whether the projection improves read paths |

Set SLO-based alerts—for instance, watermark lag exceeding threshold, steadily growing backlog, projection version trailing source for too long, or reconciliation detecting drift. Maintain dedicated dashboards for both the pipeline and the query path.

## 15. Example: Choosing a Model for an Order List Screen

A list screen needs to show order ID, customer name, payment status, total amount, and update timestamp. Authoritative data resides in `orders`, `customers`, `order_items`, and `payments`. Joining and aggregating all these tables on every request can become costly when the list endpoint is called heavily.

A read model could look like:

```sql
CREATE TABLE order_read_model (
    order_id          bigint PRIMARY KEY,
    customer_name     text NOT NULL,
    order_status      text NOT NULL,
    payment_status    text NOT NULL,
    item_count        integer NOT NULL,
    order_total       numeric(20, 2) NOT NULL,
    paid_total        numeric(20, 2) NOT NULL,
    source_version    bigint NOT NULL,
    refreshed_at      timestamptz NOT NULL
);

CREATE INDEX ix_order_read_model_status_updated
ON order_read_model (order_status, refreshed_at DESC, order_id DESC);
```

If all source tables share the same database and immediate updates are required, the business transaction can update the read model synchronously. If data flows to a search engine or separate database, write to an outbox in the source transaction and let a consumer build the document.

When a customer changes their name, decide whether past orders on the screen should show the current name or the name at order placement. These are two different semantics:

- **Current name:** a customer-rename event must update all related order projections, potentially causing large fan-out.
- **Name at order placement:** store a name snapshot in the order source at creation time; profile edits leave past orders untouched.

This is a data modeling decision, not merely a performance decision. If historical names are required, never let the projection pull the current name from the customers table and label it as the transaction-time name.

When a line item is added to an order, `order_total` must be recomputed or updated by delta according to tax/discount rules. On partial payments, `paid_total` increases by settled payments. On refunds, `paid_total` or `refunded_total` changes according to explicit definitions. Consumers need versions and event IDs to prevent stale or duplicate events from corrupting the projection.

## 16. Common Mistakes

- **Failing to define the authoritative source:** multiple tables get modified and none is clearly authoritative.
- **Failing to define the grain:** rows are double-counted or unique keys remain unclear.
- **Handling only inserts:** updates, deletes, cancellations, refunds, and dimension changes are overlooked.
- **Publishing messages after commit without an outbox:** the process can crash after source commit before emitting the event.
- **Assuming brokers deliver messages exactly once:** consumers must still handle retries and duplicate deliveries.
- **Deduplicating without handling out-of-order delivery:** stale events can overwrite newer states.
- **Using timestamps as versions:** clock skew or identical timestamps can break ordering.
- **Applying non-idempotent delta additions:** retries can add values multiple times.
- **Updating counters with unlocked read-modify-write:** concurrent transactions can lose updates.
- **Lacking rebuild/backfill procedures:** corrupted projections cannot be reliably reconstructed.
- **Cutting traffic over before consumers catch up:** users read incomplete projections.
- **Measuring only read speed:** ignoring backlog, freshness, write overhead, and reconciliation.
- **Copying too many columns:** projections become wide, expensive, and hard to keep in sync.

## 17. Design and Implementation Process

1. **Measure the current read path:** identify expensive queries, frequency, row counts, joins, CPU, I/O, and latency targets.
2. **Select target read paths:** list views, detail views, search, counters, or reports.
3. **Identify authoritative sources:** list authoritative tables/streams and write ownership.
4. **Define grain and keys:** state what one row represents and how uniqueness is enforced.
5. **Define derived fields:** formulas, `NULL`s, currencies, time zones, statuses, and historical rules.
6. **Choose update mechanisms:** synchronous, outbox, CDC, batch, or hybrid.
7. **Design idempotency and ordering:** event IDs, versions, checkpoints, retries, and dead-letter handling.
8. **Handle all mutation types:** inserts, updates, deletes, grain shifts, and late-arriving data.
9. **Design rebuild/backfill:** snapshots, CDC positions, staging, replay, reconciliation, and cutover.
10. **Create constraints and indexes:** protect grain and support read queries.
11. **Benchmark mixed workloads:** measure reads, writes, backlog, freshness, CPU, I/O, locks, and storage.
12. **Roll out carefully:** run in parallel, compare outputs, shift traffic incrementally, and keep rollback ready.
13. **Operate continuously:** alert on lag, errors, version gaps, drift, and rebuild readiness.

## 18. Derived Data Update Contract Checklist

- [ ] Authoritative sources and data owners are clearly identified.
- [ ] Grain, primary keys, and unique constraints are documented.
- [ ] Formulas and semantics of every derived field are defined.
- [ ] Synchronous vs. asynchronous update mode and acceptable lag are decided.
- [ ] Appropriate transaction, outbox, CDC, or batch mechanism is chosen.
- [ ] Event IDs / batch IDs are in place for deduplication.
- [ ] Versions or ordering mechanisms handle out-of-order events.
- [ ] Inserts, updates, deletes, bucket shifts, and late data are handled.
- [ ] Counter/projection updates are protected against lost updates under concurrency.
- [ ] Checkpoints, retries, dead-letter queues, and replay workflows exist.
- [ ] Snapshot/backfill/rebuild procedures and source reconciliation are in place.
- [ ] Data freshness metadata and API consistency guarantees are defined.
- [ ] Read latency, write throughput, pipeline lag, backlog, and resource costs are measured.
- [ ] Rollback or fallback to source reads is ready if the projection drifts.

Summary tables and derived data reduce work on the read path by storing results at the right grain. Those benefits hold up over time only when the system clearly defines authoritative sources, calculation rules, update mechanisms, idempotency, event ordering, rebuild procedures, and reconciliation. Treat the update contract as a core part of the data model from day one; then projections can serve fast queries while staying accurate throughout the data lifecycle.
