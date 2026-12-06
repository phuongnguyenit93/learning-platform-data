# Compatible Reads and Writes During the Transition Phase

When changing data structures or how an application stores information, old and new versions often have to run concurrently for a period. Rolling updates replace instances gradually; mobile apps may not update immediately; workers may still be processing old messages; scheduled jobs may run after the release finishes. During that window, multiple versions may read from and write to the same data source.

If the new version can only read the new structure while legacy data is not yet converted, requests can fail. If the old version cannot understand data newly written by the new version, code rollbacks can also fail. If both versions write to the same field using different rules, data can be overwritten or semantically corrupted even though all requests return success.

**Compatible reads** refer to an application version's ability to read and correctly interpret data in both old and new forms during the transition phase. **Compatible writes** refer to an application version's ability to write data in a manner that remaining active versions and related consumers can still understand and process safely.

## 1. Why Must Compatible Reads and Writes Be Maintained?

A deployment rarely replaces all components at once. For instance, when upgrading `orders-api` from version `2.4` to `2.5`, some `2.4` replicas may still be serving traffic while `2.5` replicas start receiving requests. Both access the database. Queue workers might be deployed through a separate pipeline and not upgraded yet.

Transition-phase compatibility enables:

- **Continuous rollouts:** replace instances incrementally without halting the entire system.
- **Conditional rollbacks:** the old version can still read data created during the transition window.
- **Safe backfills:** data is converted incrementally while the application continues operating.
- **Independent consumers:** APIs, workers, reports, and integrations can upgrade in an appropriate order.
- **Reduced downtime:** no need to lock all reads and writes just to change schemas.
- **Early defect detection:** old and new read outputs can be compared before switching over completely.

Compatibility does not mean two versions must behave identically forever. It establishes a time-bounded transition contract, after which old structures are removed once confirming no consumers depend on them.

## 2. Distinguishing Read Compatibility and Write Compatibility

Reads and writes are two distinct directions and must be checked separately. A version may read both forms of data while writing only the new form; or it may write both forms while reading only the old form. Each choice affects deployment ordering differently.

| Capability | Question to Answer | Example |
|---|---|---|
| Read compatibility | Does code read both old and new records accurately? | New version reads old `full_name` or new `first_name`/`last_name` |
| Write compatibility | Can written data still be understood by other versions? | New version keeps updating `full_name` while old version is still running |
| Data conversion | Can old records convert to the new form without losing meaning? | Backfill splits full name into first and last names per approved rules |
| Rollback compatibility | Can the old version read data written by the new version? | Old column continues to be maintained until the rollback window ends |
| Consumer compatibility | Do workers, reports, and integrations understand both forms? | New consumers read old messages; old consumers ignore new fields |

A change that is only read-compatible but not write-compatible can fail after the very first data update. Conversely, writing both old and new forms without controlling the source of truth can produce two diverging values. Therefore, specify exactly which version reads which field, writes which field, and during which phase.

## 3. The Expand-and-Contract Pattern

Expand-and-contract is a way to split a breaking change into small steps so old and new applications operate together during the transition window.

Main phases:

1. **Expand:** add the new structure without breaking the old version, such as adding nullable columns or new tables.
2. **Deploy compatibility code:** release code able to read both old and new structures while keeping writes compatible.
3. **Backfill:** convert existing data to the new structure in checkpointed batches.
4. **Switch reads/writes:** gradually shift read and write paths to the new structure after data is verified.
5. **Observe:** monitor consumers, errors, data drift, and the required rollback duration.
6. **Contract:** remove the old structure once all consumers have moved and reverting to versions relying on it is no longer required.

```mermaid
flowchart TD
    A[Old schema and old app] --> B[Expand: add new schema]
    B --> C[Deploy compatible read/write code]
    C --> D[Backfill old data]
    D --> E[Validate and reconcile]
    E --> F[Switch read/write paths to new]
    F --> G[Monitor consumers and rollback window]
    G --> H[Contract: remove old structure]
```

Separating `contract` into its own change is critical. Bundling old column removal into the same release as new code can make rollback impossible. Once the new structure is live in production, wait for evidence that all old versions have left the system before removing transition structures.

## 4. Schema Change Example: From `full_name` to Two Name Fields

Suppose the `customers` table currently has a `full_name` column. The new version wants to store `first_name` and `last_name` separately to support search, display, and data normalization.

Initial schema:

```sql
CREATE TABLE customers (
  id BIGINT PRIMARY KEY,
  full_name VARCHAR(200) NOT NULL
);
```

Expanded schema:

```sql
ALTER TABLE customers
  ADD COLUMN first_name VARCHAR(100),
  ADD COLUMN last_name VARCHAR(100);
```

In the expand step, `full_name` is preserved. The old version continues reading and writing `full_name`; the new version can read old data if the two new columns lack values. Define name-splitting rules before backfilling because names may have multiple parts, prefixes, suffixes, or varying formats.

A compatible plan might be:

- The new version reads `first_name` and `last_name` when populated; otherwise, it uses `full_name` via a rule-based conversion function.
- While the old version is still running, the new version's write path keeps maintaining `full_name` or updates all three fields under a consistent rule.
- Backfill old records in batches and persist checkpoints.
- Once data is verified, switch all read paths to the two new columns.
- Wait for the rollback window to close and confirm no consumers read `full_name`.
- Drop `full_name` in a separate migration.

If `full_name` cannot be split accurately into two fields, decide how to handle ambiguous records, such as keeping original data intact or requiring a separate cleanup workflow. Do not guess and overwrite original data with uncertain splits.

## 5. Designing Compatible Read Paths

During transition, read code must handle un-backfilled records, backfilled records, and new records created during rollout. A common pattern prefers the new structure if data is present, falling back to the old structure otherwise.

Conceptual logic example:

```text
function getCustomerName(customer):
    if customer.first_name and customer.last_name:
        return join(customer.first_name, customer.last_name)
    return customer.full_name
```

Read paths should watch for:

- Distinguishing `NULL`, empty strings, and un-backfilled values.
- Not assuming all new records have the new structure while old versions are still writing.
- Emitting metrics counting fallbacks to the old field.
- Not letting fallbacks mask broken data or stalled backfills indefinitely.
- Preserving API sorting, pagination, filtering, and semantics during transition.
- Checking reporting queries, exports, and batch jobs—not only primary API requests.

Fallbacks should be treated as temporary, observable mechanisms. If fallback read rates do not decline as planned, investigate legacy consumers or unmigrated records instead of leaving fallbacks indefinitely.

## 6. Designing Compatible Write Paths

Write paths are usually harder than read paths because a single operation may update multiple fields or multiple systems. Three common patterns exist:

### Write Only the Old Structure Initially

After adding the new schema, the application still writes the old field. New read code can read both old and new. Backfill converts legacy data, and only then do writers shift to the new structure. This is simple when new data does not need to populate the new schema immediately.

### Dual-Write

The application updates both old and new structures within the same flow. This lets old and new versions both read data, but introduces the risk of inconsistent writes if one side succeeds while the other fails.

### Write Only the New Structure After All Old Writers Are Gone

Once all old instances and consumers have left the system, writers can switch exclusively to the new structure. Verify no jobs, operational scripts, or external integrations still write directly to the old structure.

Do not treat dual-write as the default solution. Whenever you can rely on one source of truth plus a checkpointed backfill, it is usually easier to control than maintaining two copies that can diverge.

## 7. Risks of Dual-Write and Keeping Data Consistent

Dual-writes can happen inside one database transaction if both fields/tables sit within the same transaction and database. When writing across two different systems, such as a database and a message broker, you cannot assume both writes will succeed together.

Scenarios to handle:

- Writing the new field succeeds while writing the old field fails.
- Writing to the database succeeds while publishing the event fails.
- Request retries after timeout when the first attempt already committed.
- Two versions concurrently updating the same record using different rules.
- Backfill overwriting a newer value just updated by a request.
- Job re-runs creating duplicate data.

Mitigation measures:

- Use transactions when changes belong to the same database and suitable transaction boundaries.
- Use transactional outbox or CDC to emit events tied to committed changes.
- Attach idempotency keys or operation IDs to identify duplicate processing.
- Use optimistic locking/version columns to detect concurrent overwrites.
- Define a single source of truth for each phase.
- Run reconciliation jobs to detect and fix divergence under approved rules.
- Track metrics for single-sided write failures and mismatched records.

If two fields are synchronized by the application, designate which field is authoritative. Do not allow one version to write field A and another to write field B without conflict resolution rules.

## 8. Backfilling While the System Still Accepts New Writes

Backfill converts existing data to the new structure. In large systems, backfills usually run in batches to limit load and support recovery after errors.

A well-designed backfill job needs:

- **Defined scope:** target tables, partitions, tenants, or key ranges.
- **Checkpointing:** persisting completed positions to resume without re-scanning everything.
- **Idempotency:** re-running a batch does not produce wrong results or duplicates.
- **Load limits:** batch size, concurrency, rate limits, and pauses suitable for production workloads.
- **New record handling:** records created during backfill must be converted by compatible writers or caught up via reconciliation.
- **Concurrent update protection:** backfill must not overwrite newer updates from user requests.
- **Progress tracking:** counts processed, remaining, failed, retried, throughput, and ETA.
- **Reconciliation:** comparing counts, checksums, aggregates, and business invariants.

For instance, a backfill scans in ascending `id` order. If a user updates a record after the batch reads it but before the batch writes its result, the job can overwrite the newer value. Update conditions checking `updated_at`/version observed at read time, suitable transactions, or updating only when the target field is `NULL` can help. Exact mechanics depend on the data model and business semantics.

Do not run a full-table `UPDATE` during peak hours without assessing locks, WAL/transaction logs, replication lag, and impact on production queries. Bounded, observable batching lowers risk.

## 9. Dual-Read and Result Comparison

In some migrations, the application reads both the old and new sources to compare results before switching the primary source. This is commonly called dual-read or shadow read.

A typical flow:

1. Read the old source to serve the request response.
2. Read the new source in a side-effect-free manner.
3. Normalize both results to a common representation.
4. Compare values and record controlled metrics or discrepancy logs.
5. Do not let the new source affect user responses until confidence is sufficient.
6. Once mismatch rates fall within thresholds, promote the new source to primary.

Dual-reads can double load on databases or downstream services. Cap request sampling rates, timeouts, and concurrency, and scrub sensitive data from comparison logs. Avoid logging entire payloads just to debug mismatches.

When two sources are eventually consistent, brief discrepancies may be normal. Define synchronization windows and comparison criteria so transient lag is not mistaken for errors.

## 10. Backfill, CDC, and Catching Up on New Changes

When data changes continuously, taking a snapshot and backfilling once can miss updates made after the snapshot timestamp. Backfills can be paired with Change Data Capture (CDC) or transaction logs to catch up on new changes.

A conceptual implementation:

1. Record the starting position in the transaction log or CDC stream.
2. Run snapshot backfill in batches.
3. Collect changes occurring after the starting position.
4. Apply CDC changes to the new structure in proper order and semantics.
5. Reconcile data between old and new sources.
6. Wait for replication lag or backlog to drop within acceptable thresholds.
7. Switch reads/writes to the new source once verified.

CDC must handle ordering, duplicate events, deletes/tombstones, schema evolution, and restarts from offsets/checkpoints. Never assume an event stream arrives exactly once or without delay. Consumers must be idempotent and replayable.

If CDC is not used, dual-write during transition or a final reconciliation pass can be used. The choice depends on database capabilities, write volume, and consistency requirements.

## 11. Compatibility Across APIs, Events, and Background Jobs

Data changes do not affect database schemas alone. API responses, event payloads, cache entries, file exports, and background jobs may all hold legacy data representations.

- **APIs:** new servers should continue accepting old requests; new responses should not remove fields clients still use before the deprecation window ends.
- **Events:** new consumers read old messages; producers emit new fields or enums only after old consumers are updated or have fallbacks.
- **Background jobs:** old jobs may run after rollout; inventory schedulers and ensure jobs read/write compatibly.
- **Caches:** if serialization formats change, use versioned key namespaces and old-cache expiration strategies.
- **Search indexes:** mapping updates or reindexing require dual indexes, alias switches, and rollback paths to old indexes if needed.
- **Files/exports:** consumers may store files long-term; include format versions, headers, or schema metadata to distinguish them.
- **Data warehouses/reports:** queries and ETL pipelines may depend on old column names longer than online applications; include them in the consumer inventory.

A database change is complete only when related consumers have migrated—not simply when the main API starts using the new schema.

## 12. Consistency, Write Ordering, and Conflict Resolution

During transition, multiple versions may update the same record. Rules are needed to avoid mutual overwrites.

Common mechanisms:

- **Optimistic concurrency:** each record carries a version or `updated_at`; updates succeed only if the read version is still current.
- **Pessimistic locking:** lock records or data ranges inside transactions; evaluate contention and deadlocks.
- **Idempotency:** the same operation ID does not produce multiple effects on retries.
- **Deterministic transformations:** identical inputs and rule versions yield identical outputs, enabling safe backfill re-runs.
- **Conflict resolution:** clearly state which source wins when two values differ—e.g., by version, reliable timestamp, or business owner.
- **Reconciliation:** detect and repair mismatches in batches with auditing and bounded blast radius.

Do not rely on bare timestamps if clocks across writers are skewed or lack precision. For critical data, version counters or transaction sequences are more reliable. Conflict rules must reflect business logic; "last write wins" is not always right.

## 13. Checking Compatibility and Reconciling Before Switching Primary Sources

Before switching read or write paths, gather evidence that the new data matches the old data per defined criteria.

Common checks:

1. **Row count:** record counts per table, partition, or tenant.
2. **Null/missing rate:** counts of missing, null, or unconvertible fields.
3. **Uniqueness:** primary keys, natural keys, and unique constraints.
4. **Referential integrity:** foreign keys and inter-table links.
5. **Aggregates:** monetary totals, order counts, status counts by group, and key summaries.
6. **Checksums/hashes:** compare canonicalized data by partition where appropriate.
7. **Business invariants:** valid statuses, timestamps, units, subtotals, and domain rules.
8. **Read comparison:** run shadow reads and measure mismatches by category.
9. **Performance:** latency, query plans, index usage, locks, and replication lag.
10. **Consumer validation:** verify APIs, workers, reports, exports, and scheduled jobs.

Do not switch primary sources solely because row counts match. Two datasets can have equal row counts while holding wrong values or broken relationships. Pick business-meaningful invariants and define acceptable mismatch tolerances, if any.

## 14. Rollback After New Data Has Been Written

Application rollback and data rollback are separate decisions. Redeploying the old image does not guarantee data written in the new format can be read properly.

Before rolling out, answer:

- Can the old version read all new data that might be written during the rollback window?
- Are old fields/tables kept synchronized long enough?
- If dual-writes diverge, how is the right copy identified and restored?
- Is the backfill reversible, or is a roll-forward migration required?
- Do backups/snapshots exist and have restores been tested?
- Were events/messages emitted that old consumers cannot understand?
- Are there external side effects requiring compensation?

If new data remains compatible with the old version, code rollback is viable within verified bounds. Otherwise, the safe choice may be roll-forward: keep the new schema and deploy a compatible fix instead of forcing old code to run. For lossy conversions, restores or compensating workflows may be required, weighing valid data created after the backup timestamp.

## 15. Example: Migrating Order Data to a New Structure

Suppose the system currently stores shipping addresses in a single `shipping_address` column. The new version wants to split it into `street`, `district`, `city`, and `postal_code` to support shipping fee calculations.

A migration plan might look like:

1. Add the new columns as nullable; keep `shipping_address`.
2. Release a new API able to read structured addresses when present, falling back to the legacy string otherwise.
3. While old versions still run, new writers keep updating the old field in a format old versions understand, while also populating the new fields per approved rules.
4. Run a batched backfill, parsing addresses with clear rules and flagging records that cannot be split cleanly.
5. Use shadow reads to compare reconstructed addresses from the new columns against the original strings, recording mismatches by category.
6. Fix bad data or route ambiguous records to manual review; never guess uncertain addresses.
7. Switch shipping fee calculation to read the new structure once quality gates pass.
8. Audit workers, reports, and partners still using the legacy string; wait for the rollback window to expire.
9. Stop writing and drop `shipping_address` in a separate migration once no consumers depend on it.

If the new version writes structured addresses while the old version understands only the legacy string, maintaining the old field during transition allows rollback. If new data cannot be mapped back to the legacy string without losing information, keep a shorter rollback window or opt for roll-forward or a controlled maintenance window.

## 16. Compatible Reads and Writes Checklist

Before starting a data transition, confirm:

- [ ] Coexisting application versions, writers, readers, jobs, and consumers are identified.
- [ ] Old structures, new structures, and field semantics are clearly documented.
- [ ] Confirmed that the new version can read both old and new data.
- [ ] Confirmed whether the old version can read data written by the new version during the rollback window.
- [ ] Source of truth for each field in each phase is chosen.
- [ ] Need for dual-write, dual-read, CDC, or adapters is determined.
- [ ] Nulls, defaults, errored records, and unconvertible data are handled.
- [ ] Backfill uses batching, checkpointing, idempotency, rate limiting, and concurrent-update protection.
- [ ] Metrics track progress, mismatches, fallback reads, and write failures.
- [ ] Row counts, relationships, aggregates, and business invariants are reconciled.
- [ ] APIs, messages, caches, reports, and scheduled jobs are checked.
- [ ] Criteria for switching read/write sources and aborting are defined.
- [ ] Appropriate rollback, roll-forward, restore, or compensation plans are established.
- [ ] Contract/removal of old structures happens only after all consumers have moved and the rollback window ends.

## 17. Common Mistakes

- **Making new code read only the new schema:** misses un-backfilled legacy rows and records created during rollout.
- **Preserving read compatibility without write compatibility:** the old version may fail to understand newly written data.
- **Dual-write without a source of truth:** two fields diverge with no way to know which value is right.
- **Backfill without checkpoints:** failed jobs restart from scratch, spiking load and overwrite risk.
- **Backfill overwriting new requests:** user updates are replaced with values computed from stale snapshots.
- **Switching read paths before reconciliation:** conversion bugs surface only after new data becomes primary.
- **Ignoring consumers outside the API:** reports, ETL pipelines, or cron jobs may still read old structures.
- **Dropping the old schema in the same release as code:** application rollback ceases to be compatible.
- **Assuming equal row counts prove data correctness:** values and business relationships can still be wrong.
- **Ignoring backlogs and CDC:** legacy messages or recent changes can be missed.
- **Keeping fallbacks indefinitely:** data errors or legacy consumers go undetected and old structures never get cleaned up.

Compatible reads and writes form the foundation for evolving data without forcing the entire system offline at once. Expand the schema first, release code that understands both forms, migrate data with checkpoints, reconcile before promoting the new source, and drop old structures only once all consumers have moved on. Each phase requires a clear source of truth, metrics, and abort criteria so rollouts, rollbacks, and data recovery all rest on verifiable state.
