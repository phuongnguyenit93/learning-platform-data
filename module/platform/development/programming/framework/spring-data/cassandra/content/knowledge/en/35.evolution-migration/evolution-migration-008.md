# Deploying Schemas Compatible with Multiple Application Versions

In systems using **Spring Data Cassandra**, a deployment rarely replaces every application instance simultaneously. During rolling deployments, blue-green deployments, or canary releases, **old and new versions connect to Apache Cassandra concurrently**. If the new version drops or renames a column immediately, the old version can fail with CQL errors. If the new version reads a newly created table before the old version writes to it, data can go missing even while requests return success.

This lesson belongs to the **Evolution and Migration** chapter of the `SPRING_DATA_CASSANDRA` module. Its goal is deploying schema changes safely when applications use **entity mapping**, `CassandraRepository`, `CassandraTemplate`, and CQL—while preserving distributed data modeling fundamentals: **query-driven tables, partition keys, consistency levels, paging, and performance**.

After this lesson, you will be able to:

- Identify which schema changes can be deployed backward-compatibly and which require a new table.
- Execute the **expand -> migrate -> switch -> contract** workflow while multiple application versions coexist.
- Coordinate schema migrations, code rollouts, historical data, dual-writes, and backfills without assuming Cassandra supports cross-table transactions.
- Test multi-version compatibility, monitor progress, and design viable rollback strategies.

## 1. Compatibility Must Cover Reads, Writes, and Historical Data

"Compatible schema" does not merely mean **CQL still parses**. For every release, verify three dimensions:

1. **Structural compatibility:** queries, prepared statements, and entity mappings of both versions continue executing against the deployed schema.
2. **Data compatibility:** the new version tolerates old data (`null` in newly added columns, legacy enums, missing values); the old version does not break when data is written by the new version.
3. **Write-path compatibility:** new data created or updated by either version remains visible to the corresponding read paths, even while only part of traffic has switched versions.

For example, suppose a service currently uses:

```sql
CREATE TABLE orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    status text,
    created_at timestamp
);
```

Version `v1` reads `order_id`, `customer_id`, `status`, and `created_at`. Version `v2` wants to add `customer_segment` for the UI. Adding a column is structurally simple, yet values for the new column **do not appear automatically** in existing rows, and `v1` may continue inserting rows without `customer_segment`.

### 1.1. Compatibility Matrix to Verify

| Deployment State | App v1 | App v2 | Must Guarantee |
| --- | --- | --- | --- |
| Old schema, v1 only | Running | Not running | Stable baseline |
| **Expanded** schema, still v1 only | Running | Not running | Schema change does not break v1 queries |
| Expanded schema, v1 and v2 coexisting | Running | Running | v2 tolerates old rows missing data; both read/write within scope |
| Expanded schema, 100% traffic on v2 | Ready to roll back if needed | Running | Data and metrics satisfy cutover criteria |
| **Contracted** schema | May no longer be compatible | Running | Zero v1 instances, legacy jobs, consumers, or rollback needs relying on removed items |

**Principle:** during a rolling deployment, the schema must serve both **N** and **N+1** throughout their coexistence window. If the release team needs rollback capability to N, the compatibility window must extend beyond the rollout duration itself.

## 2. Cassandra Characteristics Dictate the Migration Strategy

Unlike many relational databases, Cassandra prioritizes **query-driven table design**; a new use case sometimes requires a **new table** rather than an index or JOIN. These constraints shape how you evolve schemas:

| Change Needed | Feasibility | Typical Safe Approach |
| --- | --- | --- |
| Add regular column `text`, `int`, `timestamp`, etc. | `ALTER TABLE ... ADD` possible | Expand first, deploy `null`-tolerant code |
| Add/change query from a different partition | Cannot mutate existing primary key for new queries | Create a new query-driven table, backfill, and switch gradually |
| Change partition key or clustering key | Cannot be treated as a regular column change | Create another table with the new primary key |
| Rename/drop column still used by old app | Breaking change to legacy contract | Transition phase first, then contract |
| Change to incompatible data type | `ALTER TYPE` capabilities are heavily limited and vary by type/version | New column/new table, transform data via application |
| Change enum/status representation | May not need schema change | Release readers understanding both formats before writers emit the new format |
| Change TTL or retention | Impacts data lifecycle and tombstones | Inspect historical data, expiry, and backfill plan |

**Never treat the current table's primary key as a mutable entity property.** To query by `customer_id` instead of `order_id`, design `orders_by_customer` with the right partition key and a separate synchronization plan.

Cassandra stores data distributed across replicas, uses write timestamps for conflict resolution, and relies on tombstones/TTLs. When migrations generate new mutations, account for **deleted rows, expired rows, and concurrent writes**; matching row counts alone do not prove matching contents.

## 3. The Expand -> Migrate -> Switch -> Contract Workflow

```mermaid
flowchart LR
    A[Schema and app v1] --> B[Expand: add column / create new table]
    B --> C[Deploy code reading old + new]
    C --> D[Migrate writes and controlled backfill]
    D --> E[Reconcile and switch reads]
    E --> F[Monitor, maintain rollback window]
    F --> G[Contract once old dependencies vanish]
```

These are **logical phases**, not necessarily four separate code releases. A minor change adding an optional column may skip backfill; a key change or query-driven table migration usually spans multiple releases and an independent data-movement job.

### Phase A — Expand Before Running New Code

- Run DDL migrations intentionally.
- Wait for nodes to receive the schema and confirm **schema agreement** via driver/ops tooling.
- Confirm old queries and mappings continue operating as before.
- Only then enable features requiring the new column/table.

### Phase B — Make Readers and Writers Compatible

- New readers accept legacy rows missing the new column or formatted in the old representation.
- New writers emit new values/formats only once readers on all active versions can parse them.
- When changing tables, synchronize live updates occurring during transition; a single-pass backfill does not capture concurrent writes.

### Phase C — Switch and Reconcile

- Enable the new read path behind a feature flag/canary; optionally compare outputs against the old path on a suitable sample.
- Monitor errors, missing-data rate, latency, retries, cluster load, and sync lag.
- Define **advancement criteria** and rollback checkpoints before shifting 100% of traffic.

### Phase D — Contract After the Rollback Window

Drop legacy columns/tables/queries only after confirming all APIs, services, scheduled jobs, consumers, batch tools, and rollback-eligible versions no longer depend on them. Make contraction a **separate release** whenever possible; never combine dropping columns with the initial rollout of new code.

## 4. Example: Backward-Compatible Column Addition Across Two Versions

Suppose `v2` needs to display the customer segment on each order.

### 4.1. Step 1: Expand Schema

```sql
ALTER TABLE orders_by_id ADD customer_segment text;
```

Old rows read `customer_segment` as `null` because no cell exists yet. `v1` queries selecting only old columns continue working. If `v1` uses `SELECT *`, test how adding a column interacts with its actual converters/mappers; never assume every serialization layer ignores unknown columns.

### 4.2. Step 2: New Reader Tolerates Legacy Data

`v2` entity:

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.annotation.Id;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderRecord {
    @Id
    private UUID orderId;

    @Column("customer_id")
    private UUID customerId;

    private String status;

    @Column("created_at")
    private Instant createdAt;

    @Column("customer_segment")
    private String customerSegment; // May be null for legacy rows.

    // Corresponding constructors, getters, and setters.
}
```

`OrderRecord` illustrates mapping; your project's naming strategy, converters, and constructors must match the running Spring Data version. In the service layer, never assume the new field is always present:

```java
public String segmentForDisplay(OrderRecord order) {
    return order.getCustomerSegment() == null
        ? "UNCLASSIFIED"
        : order.getCustomerSegment();
}
```

`"UNCLASSIFIED"` is an illustrative **display** value. If business rules require a real segment, never treat a fallback as authoritative data and silently write it back to Cassandra.

### 4.3. Step 3: Only the New Writer Sets the New Column When Needed

Targeted update using the Driver:

```java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

PreparedStatement updateSegment = session.prepare(
    "UPDATE orders_by_id " +
    "SET customer_segment = ? " +
    "WHERE order_id = ?");

session.execute(updateSegment.bind(segment, orderId));
```

Targeted updates reduce the risk of overwriting other columns. With `CassandraRepository.save(...)`, inspect the **exact** CQL generated by Spring Data for your API, entity, and version: if an object from an older model carries `null` properties, saving the whole entity may behave differently from updating a single column. Never assume `null` means `UNSET` or automatically protects newer columns.

### 4.4. Step 4: Fulfill the Data Contract

If the UI only shows segments when present, `customer_segment` can stay optional. If every order must have a segment, **backfill** legacy rows, enforce new writers, and verify zero missing rows remain before removing the code fallback. Cassandra does not enforce `NOT NULL` constraints on regular columns like many RDBMSs; the contract must be verified across data and application logic.

## 5. When a New Query Demands a New Table

New requirement: fetch recent orders by `tenant_id` and `customer_id`, ordered by time. Do not query `orders_by_id` by `customer_id` with `ALLOW FILTERING` to bypass partition key constraints.

A better-suited table:

```sql
CREATE TABLE orders_by_customer_v2 (
    tenant_id uuid,
    customer_id uuid,
    created_at timestamp,
    order_id uuid,
    status text,
    PRIMARY KEY ((tenant_id, customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

Example query:

```sql
SELECT order_id, status, created_at
FROM orders_by_customer_v2
WHERE tenant_id = ? AND customer_id = ?
LIMIT ?;
```

This sample schema creates one partition per tenant/customer pair with clustering order. If orders per customer can grow huge, evaluate adding a **monthly/quarterly bucket** and corresponding queries to prevent oversized partitions. Primary keys and CQL must then be adjusted; never ship the sample above to production without checking real data distributions.

### 5.1. The Two-Table Problem Without Default Cross-Table Transactions

Suppose the system previously wrote only to `orders_by_id`. During transition, the new version must update both the old and new tables:

```mermaid
sequenceDiagram
    participant API as Spring Service
    participant Old as orders_by_id
    participant New as orders_by_customer_v2
    API->>Old: Write order status
    Old-->>API: OK
    API->>New: Write new query projection
    New--xAPI: Timeout / failure
    Note over Old,New: Both tables can diverge
```

Two calls via `CassandraTemplate`/`CqlSession` do not form an atomic transaction across two tables. A Cassandra logged batch **is not equivalent to a SQL transaction** with rollback and global isolation; never rely on it as proof that reads across two tables are always instantaneously synced. LWT is not a general cross-table/cross-partition transaction mechanism either.

Therefore, when migrating to a new table, specify how you will **guarantee eventual convergence and handle missed writes**:

- Emit change events to a durable stream (if architecture provides one), with consumers updating `orders_by_customer_v2` via proper deduplication/replay.
- Or dual-write with error recording and **reconciliation** to detect and repair divergent rows.
- Backfill historical data and continue capturing changes occurring during backfill via watermarks or a replayable change log.

**Enabling dual-write only in the new version is not enough** if `v1` instances still write to the old table. During the overlap window, writes emitted by `v1` must be handled by an independent sync mechanism, or read cutover must wait until all old writers upgrade and a final backfill/reconciliation pass completes.

### 5.2. Table-Migration Process Without Losing Writes During Transition

A practical flow when a reliable replayable change stream exists:

1. **Create the new table** and deploy producers/consumers or checkpointed change capture from the source table.
2. **Enable writing the new projection** for all mutations, including those from older writers via an independent event channel.
3. **Backfill historical data** via managed cursors/token ranges/key lists without reckless full-table scans on a loaded cluster.
4. **Replay changes emitted during backfill** and reconcile so the projection catches up with the source.
5. **Canary the new read path**, comparing against the source and watching lag, errors, and discrepancies.
6. **Switch reads** once data quality thresholds pass; keep maintaining the old path during the rollback window.
7. **Stop old writes and drop the old table** only once all consumers, batch jobs, and rollback needs are gone.

Without a change stream, explicitly design a **freeze-writers** phase, dual-read/fallback, or repeated checkpointed backfill passes; never assume one snapshot "copied = up to date" under live write traffic.

## 6. Safe Backfill: Idempotency, Timestamps, TTL, and Deletes

Backfilling is a **separate operational task**, not something to run automatically across millions of rows during Spring Boot startup. Jobs typically need checkpoint resumption, progress logging, bounded concurrency, and graceful shutdown.

### 6.1. Idempotency Is the First Requirement

Every target row needs a **deterministic key**. If a job re-runs the same record, it must not create extra rows or duplicate side effects outside Cassandra. Example CQL:

```sql
INSERT INTO orders_by_customer_v2 (
    tenant_id, customer_id, created_at, order_id, status
) VALUES (?, ?, ?, ?, ?);
```

With identical primary keys and payload, this acts as an **upsert**. Yet "not creating extra rows" alone is insufficient for correctness: if source status changed from `CREATED` to `CANCELLED` mid-backfill, upserting old data can overwrite the newer projection depending on **write timestamps**. Clear update-ordering and version-comparison rules are mandatory.

### 6.2. Concurrent Writes Can Regress Data

```mermaid
sequenceDiagram
    participant Job as Backfill
    participant App as App writer
    participant Target as Target table
    Job->>Job: Read snapshot status=CREATED
    App->>Target: Write status=PAID
    Job->>Target: Overwrite status=CREATED
    Note over Target: Without order protection, state can regress
```

Solutions depend on the domain: use a **stable source version/event sequence** ensuring consumers apply events in order per key, or write projections conditionally and reconcile results. When choosing custom timestamps, understand Cassandra's **last-write-wins** rules and never equate business timestamps with `WRITETIME(column)`. Equal timestamps, per-cell updates, and deletes must be evaluated explicitly.

Never set `USING TIMESTAMP` arbitrarily to the job's wall-clock execution time: that lets backfill beat fresher updates. Conversely, blindly picking overly old timestamps can prevent intended updates from taking effect.

### 6.3. TTL and Tombstones Can Resurrect Data

If the source table uses `USING TTL` or `default_time_to_live`, reading live rows and writing them to the new table with a full TTL **resets their lifetime**. Omitting TTL lets data that should expire live forever. Conversely, backfills skipping deleted/expired rows may fail to remove rows in the new table if they were written in an earlier pass.

Example:

```sql
SELECT status, TTL(status) AS remaining_ttl,
       WRITETIME(status) AS written_at
FROM orders_by_id
WHERE order_id = ?;
```

`TTL()` and `WRITETIME()` help inspect live **regular cells**, yet do not automatically solve deleted rows, columns with differing TTLs, or concurrent mutation conflicts. Your migration plan must clarify:

- Preserve the **original expiration time** or apply a **new retention policy**?
- Which columns carry TTLs and which live longer?
- How are **deletions** propagated and data resurrection prevented while both tables run?
- Is a separate **delete event/tombstone** stream needed so the target projection knows to delete?
- Have `gc_grace_seconds`, replica outage windows, and repair schedules been accounted for per cluster policy?

Never assume `SELECT` returning live rows gives a complete migration snapshot: deleted rows disappear from query results yet remain critical so the target does not retain stale data.

### 6.4. Never Turn Backfill Into a Disruptive Full Scan

Cassandra is optimized for **partition-key** queries. Sequentially scanning an entire source table with unkeyed CQL is not a safe default path. For large datasets, use tooling fit for your cluster/version and ops stack: key lists from an event source or existing index, controlled token-range scans, or dedicated checkpointed pipelines.

Jobs should track **rows scanned, rows written, errors, retries, lag, checkpoint age, and p95/p99 latency**, enforce concurrency/rate caps, and pause when the cluster saturates. Page size only bounds paging within one query; **it does not reduce total rows** the job reads.

## 7. Spring Data Cassandra While Multiple Models Coexist

When two schema versions exist, **not every entity has to change simultaneously**. Two models serving two query-driven tables can coexist in the same service:

```java
import java.util.UUID;
import org.springframework.data.annotation.Id;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderById {
    @Id
    private UUID orderId;
    private String status;
    // Fields, constructors/getters/setters per project mapping.
}
```

```java
import org.springframework.data.cassandra.core.mapping.Table;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;

@Table("orders_by_customer_v2")
public class OrderByCustomer {
    @PrimaryKey
    private OrderByCustomerKey key;
    private String status;
    // OrderByCustomerKey maps tenant_id, customer_id,
    // created_at, order_id in exact CQL primary key order.
}
```

For composite keys, `OrderByCustomerKey` must be declared and mapped properly using `@PrimaryKeyClass`/`@PrimaryKeyColumn` with compatible Java/CQL types. This snippet intentionally focuses on **model and table scope**; composite-key mapping must be tested separately during implementation.

When switching the read path:

```java
public OrderView getOrder(OrderLookupContext context) {
    if (featureFlags.readFromNewProjection()) {
        return newProjectionReader.getOrder(
            context.tenantId(), context.customerId(),
            context.createdAt(), context.orderId());
    }
    return legacyOrderReader.getOrder(context.orderId());
}
```

This illustrates a **feature-flag switch**, not a complete implementation: `OrderLookupContext` is an application-constructed, authorization-checked context holding the key components needed to read the new projection. `orders_by_customer_v2` is designed for queries by `tenantId`/`customerId` and clustering keys. If an API only receives `orderId`, `orders_by_id` or a pre-designed lookup path is still required. Feature flags **do not eliminate Cassandra's query constraints**.

With `CassandraTemplate` and repositories:

- Bind `@Table` accurately to old/new tables; avoid renaming the table on an active entity and deploying while old code still runs.
- Never assume `save()` acts like a patch: inspect generated CQL and `null`/`UNSET` behavior.
- Keep old queries valid during overlap; check fixed `@Query` clauses, selected columns, and prepared statement caches.
- Never let hundreds of instances independently execute DDL migration scripts at startup.
- Decouple API DTOs/converters from storage entities to support multiple data formats cleanly.

## 8. DDL, Schema Agreement, and Release Coordination

### 8.1. DDL Migrations Need a Coordinator

A typical release pipeline:

```mermaid
flowchart TD
    A[Review CQL migration and v1/v2 compatibility] --> B[Run DDL via privileged migration job]
    B --> C[Verify schema agreement across relevant nodes/DCs]
    C --> D[Smoke test v1 queries]
    D --> E[Deploy v2 app with safe flags]
    E --> F[Canary and monitor metrics]
    F --> G[Migrate data / switch reads after reconciliation]
    G --> H[Maintain rollback window]
    H --> I[Contract in a separate release]
```

In Cassandra, schema changes propagate across the cluster and can take time for nodes to agree on the schema version. Never infer from a single successful `ALTER TABLE` that **every node in every DC is immediately ready**. Migration pipelines should check schema agreement and account for unreachable nodes per cluster administration practices. Re-reading metadata or smoke-testing schema against one node does not guarantee cluster-wide convergence.

### 8.2. Never Auto-Drop and Recreate Tables

Never execute `DROP TABLE`/`CREATE TABLE` to "sync the entity model" in production. Schema evolution requires:

1. Reviewed, versioned CQL migrations in a migration-management pipeline.
2. **Apply-once, state-checked** execution and drift detection rather than arbitrary schema overwrites.
3. Separate DDL privileges for the migration account; runtime apps only get needed read/write permissions.
4. DDL testing against the **exact supported Cassandra/Driver line**.
5. Clear separation between **application** rollback and **data** recovery plans.

`CREATE TABLE IF NOT EXISTS` prevents "table already exists" errors, yet does not verify the existing table has the **expected primary key, columns, and options**. Inspect the actual schema definition; "succeeded" does not guarantee the schema is right.

### 8.3. Risks of Drop and Rename

`ALTER TABLE ... DROP column` can break both older apps and cached prepared statements if they still reference that column. Cassandra also retains schema history and timestamp/tombstone characteristics when dropping, re-adding columns, or reusing a name with a different type; never treat drop/re-add as an easy rollback path. When data semantics change, **new clearly named columns/tables** are far safer to manage than reusing old names.

If a data migration spans multiple datacenters, confirm all DCs received the schema and read/write paths work at target consistency levels; raising consistency levels does not automatically fix drift between two **logical tables**.

## 9. Rollback and Feature Flags: Keep the Return Path Clear

Application rollback is easiest when schema changes are purely **additive** and leave old data intact:

| Stage | What to Do on Failure? | Limitations |
| --- | --- | --- |
| Only `ADD COLUMN`/`CREATE TABLE` done | Turn off flag, keep app v1, check schema | Unused columns/tables can safely sit until next release |
| v2 started writing new column | Disable new feature, confirm v1 mapping intact | New values in the column may be ignored by v1, yet old paths must not break |
| Dual-writing/backfilling to new table | Stop job/consumer or disable new reads; keep source table | Must drain/reconcile pending events and verify data accuracy |
| 100% reads switched to new table | Revert to old read path **only if** it stayed updated and complete | If old writes stopped, rollback can return missing data |
| Old column/table already dropped | Rollback to v1 may be impossible | Requires forward-fix migration or data restore, not merely redeploying an old JAR |

Design feature flags at the **tenant/workload/query unit**, avoiding arbitrarily splitting actions that share a source of truth. Separate flags like `dualWriteEnabled`, `readFromV2`, and `backfillEnabled` work well when valid state combinations and toggle permissions are well-defined; a state of "write v2 only while reading v1" breaks business consistency unless reverse sync exists.

Most importantly: **never claim "rollback-ready" just because you can redeploy an old JAR**. Prove that schemas, data, queries, and workers remain compatible with older code across every transition step.

## 10. Testing Multi-Version Coexistence

Unit tests for converters or services help, yet verifying Cassandra schemas requires **integration tests against real Cassandra**, such as Testcontainers or a test cluster matching your production version.

### 10.1. Testing Expanded Schemas

A rollout verification test can run through:

1. Create v1 schema; execute CRUD and queries using v1 DAO/repository.
2. Execute `ALTER TABLE ... ADD customer_segment text` via migration.
3. Re-read the same row with app v1: v1 queries still succeed and legacy data stays intact.
4. Run reader v2: old rows have `customer_segment == null` and DTO fallback works cleanly.
5. Write rows with the new column via v2; verify v1 still reads old fields.
6. Simulate v1 continuing writes during overlap; verify whether v1 updates erase the new field.

Step 6 is critical: if v1 saves whole entities causing `null` writes to an unknown column or disturbing other cells, catch it before deployment. Exact behavior depends on v1's real queries; never guess purely from annotations.

### 10.2. Testing Migration to a New Table

| Test Case | Expectation |
| --- | --- |
| Re-running backfill on same batch | No duplicate rows beyond key; newer version state never regresses |
| Old writer active during backfill | Target projection eventually reflects changes with zero drops |
| Source updated after job snapshot | Newer state wins over stale state per chosen ordering rule |
| Record deletion or TTL expiration | Target stops serving deleted/expired data within policy |
| Disconnect between two writes | Reconciliation/replay detects and repairs missing record |
| Routing traffic to new table | p95/p99, error rates, and data parity within acceptance thresholds |
| Turning off flag to revert to v1 | Old data path remains complete and old queries succeed |
| Prepared statement cache post-DDL | Queries re-prepare/continue operating per Driver and schema version |
| Concurrent v1/v2 instances | Zero queries referencing nonexistent or dropped columns/tables |
| Old paging state across new deploy | App handles legacy cursor versions cleanly without applying to new query shapes |

For **paging states**, remember pagination tokens belong to a specific query and state; when changing tables, predicates, sort orders, or page sizes, never reuse tokens from the old path blindly. Cursor-based APIs should version and validate tokens by query shape/tenant to prevent wrong results or access leaks.

### 10.3. Example Verifying Existing Rows Do Not Vanish

```java
// Assumes test has a CqlSession and orders_by_id schema already exists.
UUID id = UUID.randomUUID();
session.execute(SimpleStatement.newInstance(
    "INSERT INTO orders_by_id (order_id, customer_id, status) " +
    "VALUES (?, ?, ?)", id, customerId, "CREATED"));

// Run ADD COLUMN migration before v2 verification.
Row afterExpand = session.execute(SimpleStatement.newInstance(
    "SELECT status, customer_segment FROM orders_by_id " +
    "WHERE order_id = ?", id)).one();

assertNotNull(afterExpand);
assertEquals("CREATED", afterExpand.getString("status"));
assertTrue(afterExpand.isNull("customer_segment"));
```

This snippet is **abbreviated**, omitting keyspace/schema creation, JUnit/Testcontainers setup, and imports. Real tests must execute the migration, verify schema agreement, and exercise APIs of both versions under test.

## 11. Observing Migration Progress and Phase Gates

Never mark a migration complete solely because the job finished its batches. Dashboards should cover **progress**, **data accuracy**, and **operational impact**:

| Signal | Meaning | When Abnormal |
| --- | --- | --- |
| `rows_scanned`, `rows_written`, `checkpoint_age` | Backfill progress | Job stalled, scan too slow, checkpoint errors |
| `projection_lag_seconds` or replay lag | Delay between source change and new table | Do not switch reads if lag exceeds contract |
| `mismatch_rate` across sampled/reconciled partitions | Data drift between source and target | Halt switch; inspect mapping/timestamps/deletes |
| `write_failures`, `retries`, `dead_letter_count` | Data transfer errors | Fix root cause and re-run safely |
| CQL and API p95/p99, client timeouts, overloaded | Impact on user traffic | Reduce job rate/concurrency |
| In-flight pool, available streams, Cassandra CPU/GC/disk | System pressure | Throttle tasks, inspect hot partitions |
| Active v1/v2 instance counts, old consumers/jobs | Version coexistence level | Do not contract while dependencies remain |

Metrics should carry **low-cardinality** tags like `migration_name`, `phase`, `version`, and `outcome`; never attach partition keys, order IDs, or PII as metric labels. During reconciliation, beyond row counts, verify critical cases: **statuses**, keys, sort order, TTLs, deletes, and concurrent writes. Denormalized tables may have **intentional lag**; set thresholds per business SLOs rather than demanding instant cross-table equality.

### 11.1. Pre-Cutover Gate

Before enabling `readFromV2` for 100% of traffic, confirm:

1. New schema is deployed and verified stable across relevant nodes/DCs.
2. Every active legacy writer is covered by the sync channel, or stopped with a final catch-up completed.
3. Backfill reached expected checkpoints; replay lag, mismatches, and errors are within agreed limits.
4. New readers meet latency, error rate, paging, and load SLOs.
5. Flag-off/rollback works safely against live data with a designated owner.
6. Downstream API clients and batch/consumer jobs have been compatibility-tested.

Record gate verification explicitly in the release runbook rather than marking "OK" just because traffic looks normal.

## 12. Sample Deployment Runbook

Suppose you are adding a new projection `orders_by_customer_v2` alongside `orders_by_id`. A typical rollout schedule:

| Wave | Change | Gate to Advance |
| --- | --- | --- |
| **R0 – Baseline** | Document schema, app versions, query paths, traffic, consistency levels, and SLOs | Full inventory of current readers/writers |
| **R1 – Expand** | Create new table and change-capture path; verify schema agreement | Legacy app remains healthy |
| **R2 – Write compatibility** | Deploy code/pipeline updating new projection with safe retries | Changes from all writers are replayable |
| **R3 – Backfill** | Run batched/checkpointed job, reconcile data, monitor load | Lag/mismatch thresholds met |
| **R4 – Read canary** | Route a small tenant/traffic cohort to the new query | Errors, latency, and accuracy within SLO |
| **R5 – Read switch** | Shift remaining traffic, keeping old path as fallback | Rollback proven with live data |
| **R6 – Contract** | After rollback window, remove old code/DDL in a separate migration | Zero remaining dependent services, jobs, or app versions |

For **purely optional column additions** without query changes, simplify the steps: expand first, deploy `null`-tolerant readers, enable new-column writers, then backfill if business rules require it. No new table or dual-write is needed when access paths and primary keys stay unchanged.

## 13. Typical Pitfalls to Avoid

| Anti-Pattern | Consequence | Alternative |
| --- | --- | --- |
| Renaming/dropping column in same release as new code | Running v1 instances fail CQL/mapping | Expand/contract across multiple releases |
| Letting v2 read new table while v1 still writes only old table | Missing data written by v1 | Capture changes from all writers and replay/backfill |
| Running one backfill pass and assuming data is synced | Misses concurrent writes | Watermarks, change logs, and catch-up/reconciliation |
| Upserting old snapshot after newer updates | State regresses backward | Consistent version/ordering rules |
| Copying TTL rows while ignoring expiry/deletes | Extends retention improperly or resurrects deleted rows | TTL/delete policy and reconciliation |
| Unbounded full-table scans from many instances | Cluster overload, production timeouts | Dedicated job, checkpoints, rate limits, and scan plan |
| Treating logged batches as global SQL transactions | Cross-table reads diverge; no cross-table rollback | Eventual-consistency design and drift repair |
| Running DDL from every Spring Boot instance | Race conditions, unclear privileges and state | Single-owner migration pipeline |
| Using `ALLOW FILTERING` instead of a new table | Queries scan heavily, p99 degrades | Query/partition-key-driven table design |
| Rolling back binary after stopping old-table updates | Old code reads incomplete data | Maintain source data or sync channel during rollback window |
| Checking only row counts to validate backfill | Misses wrong statuses, TTL/deletes, or wrong keys | Content and semantic reconciliation |
| Applying old query's paging state to new query | Broken results or wrong pages | Versioned cursors validated per query shape |

## 14. Self-Check Questions

1. Why is running `ALTER TABLE ... ADD customer_segment` before deploying `v2` much easier to keep compatible than `DROP`ping an old column?
2. When `v1` and `v2` serve requests concurrently, what compatibility dimensions must be tested beyond "queries still parse"?
3. When changing the partition key from `order_id` to `(tenant_id, customer_id)`, why is a new table normally required?
4. Why can a completed backfill still miss data if legacy writers are still active?
5. Why do two `save()`/`execute()` calls across two tables not guarantee instantaneously synchronized reads?
6. If a backfill job writes an old status to the target after a newer update event, what must be controlled so status does not regress?
7. How must TTLs and deletions be handled so retention is not extended and deleted rows do not reappear?
8. How does verifying schema agreement differ from seeing a single `ALTER TABLE` command return success?
9. Why can rolling back an old JAR become dangerous once the system stops writing to the old table?
10. Before contracting, which schema consumers must be verified beyond HTTP serving instances?
11. When query shapes or tables change, why should legacy paging tokens not be reused verbatim?
12. For purely optional column additions, which steps of a table-migration runbook can be skipped?

**Key takeaway:** Safe Cassandra schema deployment is a **multi-stage read/write contract evolution**, not a single `ALTER TABLE`. Expand so both versions coexist, migrate data safely, switch reads after reconciliation, hold a rollback window, and contract only once dependencies vanish. With Spring Data Cassandra, verify both each version's mapping/CQL and distributed semantics: partition keys, timestamps, TTLs, consistency levels, paging, and concurrent updates.
