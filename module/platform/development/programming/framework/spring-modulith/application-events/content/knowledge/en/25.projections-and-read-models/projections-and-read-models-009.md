# Projection Reconciliation

Projections and read models are updated from application events to serve fast queries. Because updates typically happen asynchronously, a read model can lag behind write data or experience drift due to duplicated event processing, out-of-order delivery, missed events, or changes to projection logic. **Projection reconciliation** is the process of verifying whether a read model still accurately reflects its authoritative data source according to defined business rules.

Reconciliation helps detect drift before users or downstream systems rely on incorrect data. The process must define the comparison source, when data is captured, acceptable discrepancy tolerances, and remediation methods. Comparing two tables at two different points in time can trigger false alerts; therefore, watermarks, snapshots, and event lag are essential parts of the design.

## 1. What is projection drift?

Projection drift is the state where a read model no longer matches the data it is supposed to represent. Drift can appear in a single record, an aggregate, a group of records, or the entire projection.

For example, the Orders module stores the authoritative order status in its write model. A projection serves an order status summary screen. When an OrderPaid event fails to be processed, the write model has transitioned to PAID while the read model still shows PENDING. This is a form of drift.

Common causes include:

- A listener failed and the publication remains incomplete.
- An event was redelivered to a non-idempotent handler, incrementing a total or counter twice.
- Events arrived out of order and the handler applied an older state after a newer state.
- A projection version had a bug or incorrect calculation formula.
- An event schema changed and the consumer failed to deserialize or upcast it properly.
- Data was modified directly in the write database without emitting the corresponding event.
- A migration or rebuild did not read all required data.
- The projection write succeeded but the checkpoint or offset was recorded inconsistently.
- A downstream cache or index was not updated after the projection database changed.

Not every difference is drift. A projection may be designed to contain only a subset of fields or a condensed status. Reconciliation must compare values with equivalent business meaning rather than requiring the read model to mirror the write model's structure.

## 2. Identifying authoritative sources

Before reconciling, determine which data source is authoritative for each attribute. Read models are generally query-serving copies; on conflict, never assume the projection itself is the source of truth.

| Source | Role in reconciliation | Considerations |
|---|---|---|
| Write model / aggregate database | Authoritative current-state source for live business state | May not retain history of past states |
| Event store or complete event log | Source for reconstructing state from event history | Requires retention, ordering, old schemas, and upcast rules |
| Retained Kafka topic | Can be used to cross-check or replay within retained records | Offsets and retention do not guarantee full history |
| Checkpointed snapshot | Point-in-time state source combined with post-checkpoint events | Must know exactly which events the snapshot already included |
| Current projection | Subject being audited | Never use the projection itself as the canonical baseline to prove it is right |

**Spring Modulith Event Publication Registry** tracks event publications to listeners and helps recover incomplete publications. The registry is not by default a complete event store. You cannot read only the registry to reconcile all historical business states unless the application stores event history separately.

For current-state projections, the write model is usually the right comparison source. For historical projections, you need a reconstructible event store, audit log, or archive. For data aggregated from multiple sources, each portion of the output may require its own reconciliation rule.

Document authoritative sources in operational runbooks. If one field has a different canonical source than the others, the rules must reflect that rather than picking one table across the board.

## 3. Choosing reconciliation scope and levels

You do not always need to scan the entire projection. Multiple levels can be organized:

| Level | Scope | Purpose |
|---|---|---|
| Quick check | Record counts, aggregates, checkpoints, and data age | Detect major anomalies at low cost |
| Partitioned reconciliation | One tenant, date, partition, or aggregate group | Isolate drift and bound load |
| Per-aggregate reconciliation | Compare individual order, account, or reservation states | Pinpoint specific mismatched records |
| Full reconciliation | Scan entire dataset against a consistent snapshot | Verify overall accuracy or post-migration correctness |

Aggregate checks can run frequently while detailed reconciliation runs on a schedule. When an alert fires, narrow down from the affected dataset group to specific records to find the root cause.

Predefine which fields are compared. For example, an OrderSummary projection may need to match order ID, status, total amount, currency, and aggregate version. Display fields like labels, descriptions, or formatted values can have their own comparison rules.

## 4. Handling eventual consistency and watermarks

In an event-driven system, the write model and projection do not necessarily update at the same instant. If reconciliation runs immediately after a write transaction commits, the event may not yet be processed by the listener. The comparison will report missing data even when the system is operating properly.

Define a watermark or cut-off point at which both sides can be compared fairly. A watermark represents a bound on processed data or a determinable position in the event stream.

Example:

~~~text
Write model commits event e101
          |
          v
Event publication recorded
          |
          v
Listener receives e101
          |
          v
Projection updated through e101
          |
          v
Projection checkpoint advances to e101
          |
          v
Reconciliation compares state at compatible watermark
~~~

For Kafka, the watermark can be offsets per partition. For a per-aggregate event store, it can be stream versions. For databases with snapshots, it can be a transaction snapshot or a point in time determined alongside checkpoints. Do not treat offsets from different partitions as a single global sequence.

A reconciliation workflow can:

1. Record the source watermark or checkpoint to verify.
2. Determine up to which watermark the projection has processed.
3. Wait for or flag lagging aggregates as pending.
4. Compare only the eligible portion of data.
5. Record the watermark and reconciliation timestamp so results can be reproduced later.

If a projection does not store per-aggregate or per-partition checkpoints, additional metadata may be needed to know which data has been processed. Incomplete publication status in the Event Publication Registry is useful for investigating failing listeners, but does not replace an aggregate checkpoint across the whole read model.

## 5. Comparing data by business key

Record-level reconciliation should use a stable key, such as order ID or account ID. Avoid joining data by display name, email, or mutable fields.

A comparison can be grouped into three categories:

- **Missing in projection:** the source has the record but the read model does not yet.
- **Extra in projection:** the read model has the record but the current source no longer does, or the record is out of projection scope.
- **Value mismatch:** keys match, but one or more attributes differ.

Example SQL comparing order statuses:

~~~sql
SELECT
    source.order_id,
    source.status AS source_status,
    projection.status AS projection_status,
    source.version AS source_version,
    projection.last_event_version AS projection_version
FROM orders AS source
LEFT JOIN order_summary_projection AS projection
    ON projection.order_id = source.order_id
WHERE projection.order_id IS NULL
   OR source.status <> projection.status
   OR source.version <> projection.last_event_version;
~~~

This is an illustrative query. Table names, version types, and null rules must be adjusted for your actual schema. To detect extra rows in the projection, add the reverse join or use a FULL OUTER JOIN if supported by the database.

For large tables, do not run an unbounded full scan during peak hours. Partition by key range or tenant, use proper indexes, bound batch sizes, and monitor query duration. If the two tables reside on separate systems, export checksums or key sets in batches and compare them in an orchestrating job.

## 6. Reconciling aggregated data

Projections often contain aggregated data, such as order counts by status, daily revenue totals, or inventory quantities per warehouse. Comparing individual records can be expensive; start with aggregate invariants.

Example:

~~~sql
SELECT
    status,
    COUNT(*) AS order_count,
    SUM(total_amount) AS total_amount
FROM order_summary_projection
GROUP BY status;
~~~

Results are compared against the corresponding aggregation from the authoritative source over the same time window and watermark.

Commonly useful invariants include:

- Total record counts grouped by status.
- Total monetary amounts by currency; never sum different currencies without conversion rules.
- Total quantities by warehouse or product.
- Min/max timestamps or versions.
- Count of records with null required fields.
- Distinct key counts and duplicate key counts.

Grouped checksums or hashes can help narrow down discrepancies quickly. However, a checksum only tells you two datasets likely differ; it does not tell you which record is wrong. When checksums diverge, subdivide the range or compare by key to pinpoint the mismatch.

Ensure aggregations on both sides follow identical rules for nulls, rounding, timezones, soft deletes, and cancelled statuses. If one side aggregates by UTC day and the other by local day, daily totals can diverge even when every individual event is accurate.

## 7. Classifying discrepancies before repairing

Do not automatically overwrite the projection as soon as a discrepancy is detected. First, classify the cause:

| Discrepancy type | Symptom | Investigation direction |
|---|---|---|
| Projection lag | Projection has lower version than source and events are still pending | Check consumer/listener lag, incomplete publications, and retries |
| Missing event | Source changed but projection lacks the corresponding update | Check publishing transaction, registry, transport, and offsets |
| Duplicate application | Counters or totals exceed the source | Check event IDs, idempotency, and redeliveries |
| Out-of-order event | Status or version rolled backward | Check keys, partitions, aggregate sequences, and handlers |
| Mapping/calculation bug | Many records wrong by the same formula | Check projection mapper and logic version |
| Schema incompatibility | A group of events failed to read or transform | Check serializer, consumer version, and upcasters |
| Out-of-band source mutation | Write model changed without emitting corresponding events | Check data update procedures and audit trails |
| Stale cache/index | Projection database is right but API or search returns old data | Check cache invalidation and downstream indexers |

A discrepancy caused solely by projection lag often resolves on its own once listeners finish processing. A discrepancy from a mapping bug requires fixing the logic and possibly rebuilding. A discrepancy from manual source edits requires fixing the source workflow and emitting an appropriate compensating event.

Record the discrepancy category, record count, watermark, and evidence before repairing. This helps distinguish new incidents from recurring drift caused by the same root problem.

## 8. Controlled projection repair

Three remediation approaches are common:

1. **Retry or resubmit:** fits when a publication is incomplete due to transient errors and the event remains valid.
2. **Reapply events or refresh a single aggregate:** fits when a reliable historical source exists and handlers can be re-run safely.
3. **Rebuild generation:** fits when projection logic changed, many records are wrong, or record-by-record repair cannot be done reliably.

Never update the write model backward just to make it match the projection. Read models are derived data; if a projection is wrong, repair the projection from the canonical source. If the canonical source is wrong, fix it through the proper business or data governance workflow and emit events/audits per policy.

Repairs must be idempotent and audited. Each repair should record:

- Reconciliation run ID.
- Projection name and generation.
- Affected aggregate/key.
- Before and after values.
- Source or event used for recomputation.
- Reason, timestamp, and executing person or job.
- Post-repair verification outcome.

For multi-record changes, create a new generation, rebuild, validate, and cut over instead of overwriting the live serving table in place. This allows rollback if repair results fail verification.

## 9. Designing a reconciliation job

A reconciliation job can be broken into stages:

~~~text
Schedule / manual trigger
          |
          v
Create reconciliation run
          |
          v
Choose scope and watermark
          |
          v
Read authoritative source
          |
          v
Compare with projection
          |
          v
Classify discrepancies
          |
          +---- No drift ----> Mark run successful
          |
          +---- Drift found --> Persist discrepancy report
                                    |
                                    v
                              Repair policy
                                    |
                                    v
                              Verify again
~~~

The job should persist state so it can resume or be investigated after a process stops. A run metadata table might look like:

~~~sql
CREATE TABLE projection_reconciliation_run (
    run_id VARCHAR(40) PRIMARY KEY,
    projection_name VARCHAR(100) NOT NULL,
    scope_key VARCHAR(200),
    source_watermark VARCHAR(300),
    projection_watermark VARCHAR(300),
    status VARCHAR(30) NOT NULL,
    mismatch_count BIGINT NOT NULL DEFAULT 0,
    started_at TIMESTAMP NOT NULL,
    completed_at TIMESTAMP
);
~~~

A separate discrepancy table can store mismatched keys, discrepancy type, values or checksums from both sides, and repair status. It is unnecessary to copy entire business payloads; store only enough data to investigate without duplicating sensitive information unnecessarily.

The job should include a **report-only** mode before enabling auto-repair. Initially, collect findings and verify comparison rules. Only after understanding discrepancy categories and safety levels should you enable automated repair for cases that can be handled safely.

## 10. Scheduled and on-demand reconciliation

Reconciliation can run on a schedule or be triggered by incidents:

- **Scheduled:** check the full dataset or partitions at fixed intervals to catch accumulating drift.
- **Event-triggered:** rerun reconciliation for an aggregate showing anomalies, e.g., after retries or when support reports bad data.
- **Post-deployment:** verify the projection after changing listeners, mappers, schemas, or calculations.
- **Post-rebuild/migration:** confirm the new generation matches the source and has reached the watermark.
- **Operational on-demand:** run report-only for a specific tenant or data group needing inspection.

Frequency depends on SLAs and cost. Projections backing balances or inventory may need more frequent reconciliation than an analytics dashboard that does not require immediate freshness. Do not schedule so aggressively that reconciliation queries compete for resources with core business workloads.

For large datasets, run incremental reconciliation over data changed since the last run, alongside less frequent full reconciliations to catch missed drift. Incremental checks require a reliable change-tracking source; relying solely on updatedAt can miss updates if clocks or precision are inconsistent.

## 11. Observability and alerting

Reconciliation is only valuable when outcomes are monitored and turned into action. Track:

| Metric | Meaning |
|---|---|
| Reconciliation run status | Rate of successful, failed, or interrupted runs |
| Records scanned | Volume of data inspected |
| Mismatch count/rate | Number and rate of discrepancies |
| Mismatch by category | Distribution across lag, missing, duplicate, out-of-order, or mapping |
| Oldest projection lag | Longest lag observed on the read model |
| Repair success rate | Rate of verified repairs |
| Reconciliation duration | Cost and runtime of reconciliation |
| Unresolved discrepancy age | How long an unhandled discrepancy has persisted |

Alerts should be based on business-meaningful thresholds. A single mismatch may be normal lag within the eventual consistency window; mismatches persisting past the watermark or growing rapidly over time require investigation. For critical projections, alert when runs fail to complete or data exceeds stale SLAs.

Logs should include run ID, projection name, generation, scope, watermark, key, discrepancy category, and repair ID. Never log full payloads or sensitive data.

## 12. Testing reconciliation

Tests must cover both matching scenarios and drift modes:

1. Create matching write model and projection; reconciliation reports zero mismatches.
2. Intentionally omit a projection record; job detects the missing projection row.
3. Insert an extra record; job detects the orphan row.
4. Change status or amount; job reports the exact differing fields.
5. Introduce projection lag ahead of the watermark; job marks pending or waits instead of immediately reporting false drift.
6. Redeliver the same event; idempotent handler and reconciliation show no doubled totals.
7. Deliver events out of order; version check detects or prevents state regression.
8. Run repair then re-reconcile; resolved mismatch disappears and audit trail is stored.
9. Simulate job stopping mid-batch; next run resumes or restarts safely per checkpoint.
10. Verify report-only mode makes no changes to projection or write-model data.

For monetary calculations, compare using published decimal and rounding rules. For timestamps, normalize timezones and precision before comparing. Avoid locale-formatted strings or exact floating-point equality checks when data is represented approximately.

## 13. Pre-production checklist

Before enabling a reconciliation job, confirm:

- The projection and every field have a clear authoritative data source.
- Reconciliation scope and frequency match SLAs and system load.
- Watermarks or snapshots ensure both sides are compared in compatible states.
- Comparison rules handle nulls, timezones, decimals, rounding, soft deletes, and versions properly.
- Discrepancies are classified before choosing retry, repair, or rebuild.
- Auto-repair is enabled only for proven safe and idempotent cases.
- Every repair has an audit trail, run ID, and re-verification capability.
- The job has checkpoints, batch limits, timeouts, and duplicate-run prevention.
- Metrics, alerts, dashboards, and discrepancy owners are defined.
- Report-only, rollback, and escalation procedures exist for discrepancies that cannot be repaired automatically.

Projection reconciliation is the quality control loop for event-updated read models. By comparing against the right sources, using compatible watermarks, classifying root causes, and performing audited repairs, an application can detect drift early without disturbing authoritative business data. Reconciliation results also provide the evidence needed to decide when to retry, repair individual projections, or rebuild an entire generation.

