# Assessing Rollbackability for Irreversible Changes

A Java application release can be deployed and reverted to an old build in minutes, yet its data **does not necessarily revert to the same state**. If a migration dropped a column, merged multiple statuses into one, rounded monetary amounts, altered identifiers, or bulk-deleted records, a `ROLLBACK` statement or a `DOWN` script may not restore the original information. Even when data remains intact, the system still may not be able to run the old application because schemas, protocols, or new constraints have changed.

This lesson belongs to the **Data Evolution** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module builds understanding of durable storage in applications, from choosing data models, schemas, queries, and indexes to transactions, isolation, and concurrency control; learners design Java persistence boundaries, handle connection failures, evolve schemas, enforce security, manage backups, and tune performance. Here the goal is knowing how to **assess rollbackability before making changes**, identify information unrecoverable via inverse transformations, and design backup/restore or *roll-forward* strategies alongside verifiable decision gates.

Examples use PostgreSQL, JDBC/Spring, and migration tools conceptually. Transaction contracts, DDL, backups, locks, and recovery capabilities depend on the DBMS, version, hardware, and actual configuration. A workflow is *viable* only when its deployment environment's assumptions hold and have been tested.

## 1. "Rolling Back" Actually Means Many Different Things

In a deployment meeting, saying "if it fails, roll back" is usually too vague. Separate at least five distinct operations:

| Operation Called Rollback | What It Actually Does | Limitations |
|---|---|---|
| **Database transaction rollback** | Undoes uncommitted writes of one transaction | Cannot undo prior commits; cannot recall sent emails, HTTP calls, or emitted events |
| **Application rollback** | Runs the old Java/API binary again | Old build may not understand new schemas, enum values, or payloads |
| **Schema down migration** | Executes DDL to revert schema shape | May restore column names **without restoring original values** |
| **Data restore / PITR** | Recovers data from backups or a prior timestamp | May lose valid writes occurring after the restore point if restoring the whole DB |
| **Business compensation** | Performs compensating business actions (refund, release hold, reversal entry) | Not a physical reversal; can fail, takes time, and must be audited |

In PostgreSQL, `ROLLBACK` can undo `UPDATE`, `DELETE`, and `ALTER TABLE` within **the same uncommitted transaction**, under transactional DDL semantics. However, once a migration commits and applications write new data, another transaction **cannot simply call `ROLLBACK` to turn back time**. Certain operations such as `CREATE INDEX CONCURRENTLY` also cannot run inside a transaction block; handle them separately per tool and PostgreSQL version.

State explicitly in the plan: "**Application** rollback to V1 stays valid until milestone X"; "**Schema** rollback is permitted only before the contract step"; or "Past milestone Y, only **roll forward** and selective recovery apply". Never attach a blanket `reversible = true` label to an entire change.

## 2. What Makes a Change Irreversible?

A transformation (f) from old data to new data is **losslessly** reversible if there exists (g) such that (g(f(x))=x) for **every valid value** in the business domain. When multiple old values map to one new value, the new data lacks information to uniquely infer the old data.

For instance, collapsing delivery statuses `{SHIPPED_BY_AIR, SHIPPED_BY_ROAD}` into `SHIPPED` loses the shipping method:

```text
SHIPPED_BY_AIR  ─┐
                 ├──> SHIPPED
SHIPPED_BY_ROAD ─┘

Knowing only SHIPPED cannot tell whether it was previously AIR or ROAD.
```

Distinguish **information reversibility** from **operational rollbackability**:

- Changing `INTEGER` to `BIGINT` preserves every numeric value and has an inverse over the **`INTEGER` domain**. Yet once deployed, the new app may write values exceeding `INTEGER` range; converting back is then unsafe. DDL may also take heavy locks/time.
- Renaming `customer_name` to `display_name` preserves data values, yet renaming immediately during a rolling deployment breaks old apps referencing the old name. The schema transform may be reversible, yet **compatibility windows are not guaranteed**.
- A committed `DELETE` of a row can be recovered from backups or reliable audit logs, yet cannot be inferred solely from the current table. Once backups expire, recovery from remaining sources is impossible.
- Hashing a secret with a one-way function or erasing identifying data under privacy laws may be intentionally designed to be **non-reconstructible**, and restoring erased information must not be assumed permissible.

Thus assessments must examine **the transformation, post-change data domain, where original data remains, commit timing, and whether external systems already consumed the change**.

## 3. Classifying Change Risk Before Writing Migrations

| Change Category | Examples | Reversibility | What Must Be Proven |
|---|---|---|---|
| **Purely additive** | Add nullable column, add new table | Usually easy to remove new structure | No code depends on it; no valuable new data is erased |
| **Metadata change** | Rename column/table | Can rename back | All apps/consumers understand the active name at each stage |
| **Lossless conversion** | `INTEGER` → `BIGINT` | Conditional | New values fit old range; semantics unchanged; safe DDL |
| **Lossy conversion** | `NUMERIC(18,4)` → `NUMERIC(18,2)`; merge enums | Cannot self-invert from new value | Source/detailed mapping retained and recovery authorized |
| **Destructive structure/data** | Drop column, delete rows, drop table | Cannot reconstruct from current schema | Trusted data copy, restore plan, and retention period |
| **Identity/relation change** | Change PK, merge customers, split table | Very difficult, conditional | Complete old↔new mapping; FKs/consumers/events traceable |
| **Distributed change** | Change shard key, migrate tenant data | System-state dependent | Routing ownership, fencing, log catch-up, cutover procedure |
| **External side effects** | Notifications, payments, external object deletes | Not auto-undone by DB | API idempotency, evidence, compensation, reconciliation |

Never judge solely by SQL command names. An `UPDATE` can destroy more information than `ALTER TABLE`, such as `UPDATE customers SET birth_date = NULL` or `UPDATE payments SET amount = round(amount, 0)`. Conversely, a `DROP COLUMN` can be **deferred** in expand–migrate–contract to avoid making a change irreversible too early.

### 3.1. Red Flags Requiring Warnings Before Deployment

- **Many-to-one** mappings: multiple old statuses, currencies, or IDs collapsed into one value.
- **Narrowing casts**: reducing precision/scale, `BIGINT` → `INTEGER`, truncating lengths, or altering timestamp/time-zone interpretation.
- **Deletions**: `DROP`, `TRUNCATE`, `DELETE`, or cleaning data by overwriting original values.
- **All-row updates** or large table rewrites: prolonged locks, WAL spikes, replica lag, and hard rollbacks once new writes land.
- **Contract changes**: old apps or consumers cannot parse new enums, event schemas, IDs, or data types.
- **Multi-system span**: databases, caches, search indexes, brokers, or external services holding divergent transition states.
- **Restricted data retention**: keeping rollback copies may violate security, retention, or deletion policies.

## 4. Assessing via Timelines and Rollback Windows

A change may be safe to reverse at T1 yet unsafe by T3. Example:

```mermaid
flowchart TD
    A[V1 uses old status] --> B[Expand: add status_new, keep status_old]
    B --> C[V2 dual-writes, still understands old values]
    C --> D[Backfill + reconciliation]
    D --> E[V3 switches reads to status_new]
    E --> F[V3 starts producing statuses only new type can express]
    F --> G[Contract: drop status_old]
    B -.-> R1[Can revert to V1 while V1 understands schema]
    D -.-> R2[Can revert to V2 if old stays fully written]
    F -.-> R3[Reverting to V1 risks losing meaning of new data]
    G -.-> R4[Old column gone; needs roll forward / selective restore]
```

Mark the **point of no safe return** not merely at column drop, but also when the app begins creating **data unrepresentable by the old version**. For example, V3 allows `PARTIALLY_REFUNDED`, while V1 only has `PAID` and `REFUNDED`. Even while the old column exists, without a business-valid equivalent representation V1 cannot process it properly.

Decision matrix across a rolling deployment schedule:

| Milestone | Schema | Data Being Written | App V1 Rollback? | Schema Rollback? |
|---|---|---|---|---|
| M0 | Old schema only | Old representation only | Yes per initial baseline | Nothing changed |
| M1 expand | Old + new | Old app still writes old | Usually yes if DDL compatible | Can drop new parts **if not yet sole data source** |
| M2 backfill | Old + new | Dual-write keeps old complete | Conditional; verify new writes fit old domain | Only after confirming all new writes are recoverable |
| M3 cutover | Old + new | App starts using new semantics | **Likely no** if unrepresentable values exist | Dropping new parts can lose valuable data |
| M4 contract | New schema only | No old writes | Not directly | Only restore/roll-forward per evidence-backed plan |

A **rollback window** must be defined by observable conditions, not just "within 30 minutes". If within 5 minutes values incompatible with V1 are written, V1 rollback may already be unsafe before the clock expires.

## 5. Example 1: Merging Statuses and Losing Source Detail

A shipping system originally stores transport method in `shipments.status_code`:

```sql
CREATE TABLE shipments (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    status_code TEXT NOT NULL CHECK (
        status_code IN (
            'CREATED', 'SHIPPED_BY_AIR', 'SHIPPED_BY_ROAD', 'DELIVERED'
        )
    )
);

INSERT INTO shipments(status_code) VALUES
('SHIPPED_BY_AIR'), ('SHIPPED_BY_ROAD'), ('DELIVERED');
```

The product team wants to simplify statuses to `CREATED`, `SHIPPED`, `DELIVERED`. You can add a new column and backfill:

```sql
ALTER TABLE shipments ADD COLUMN status_group TEXT;

UPDATE shipments
SET status_group = CASE status_code
    WHEN 'SHIPPED_BY_AIR'  THEN 'SHIPPED'
    WHEN 'SHIPPED_BY_ROAD' THEN 'SHIPPED'
    ELSE status_code
END;
```

At this point, **transport method information is not lost yet** because `status_code` retains original values. If `status_code` stays preserved across new writes, V2 readers can switch between representations and reconcile.

Mistakes happen if the following is treated as a complete inverse:

```sql
-- This is NOT a valid inverse of the merge above:
UPDATE shipments
SET status_code = CASE status_group
    WHEN 'SHIPPED' THEN 'SHIPPED_BY_ROAD'
    ELSE status_group
END;
```

Rows that were `SHIPPED_BY_AIR` get overwritten as `SHIPPED_BY_ROAD`. The SQL runs cleanly yet **alters business truth**. Inserting a default value is not data recovery.

### 5.1. Information-Preservation Conditions for Rollback

Before contracting, answer:

1. **Is the old column still stored?** Keep `status_code` or an original-data table with explicit IDs and versions.
2. **Do post-backfill updates maintain the original source?** A snapshot taken at T0 cannot recover valid changes after T0 if only the merged data was kept.
3. **Are there statuses understood only by the new version?** If V3 allows `RETURNED_TO_SENDER` unsupported by V1, the old status cannot be auto-inferred.
4. **Is the old column authoritative or a mirror?** Specify conflict policy when columns disagree and prevent divergent writers.
5. **Have external systems consumed the new type?** Search indexes, event streams, and API clients may need separate update plans.

While V1/V2 coexist, one approach has **V2 read/write `status_code` as authoritative**, while writing `status_group` in preparation for cutover. Once V1 exits, run final backfill, verify, and switch V3 to `status_group` only after confirming narrowing the domain is acceptable. To keep V1 rollback viable longer, **preserve granular details** (e.g., a `shipping_method` attribute) for new edits; if the business decides to stop storing details, clearly state V1 rollbacks lose reconstruction ability for those values.

### 5.2. Verify Data Before Dropping

```sql
SELECT count(*) AS mismatched
FROM shipments
WHERE status_group IS DISTINCT FROM CASE status_code
    WHEN 'SHIPPED_BY_AIR'  THEN 'SHIPPED'
    WHEN 'SHIPPED_BY_ROAD' THEN 'SHIPPED'
    ELSE status_code
END;

SELECT status_code, status_group, count(*) AS rows
FROM shipments
GROUP BY status_code, status_group
ORDER BY status_code, status_group;
```

`mismatched = 0` proves **both representations match the current rule**, not that the transformation became invertible. Nor does it guarantee old consumers or app versions work with new statuses. Before dropping `status_code`, explicitly document **which capabilities cannot roll back** and verify restore/roll-forward evidence.

## 6. Example 2: Reducing Monetary Precision Cannot Self-Recover

Suppose `amount NUMERIC(18,4)` stores values like `12.3456`, yet the new schema wants `amount_cents BIGINT` representing **two decimal places**. If the new policy permits rounding:

```text
old amount         rounded amount_cents
12.3449       ->   1234
12.3451       ->   1235
12.3456       ->   1235
```

From `1235`, you cannot determine whether the original was `12.3451`, `12.3456`, or another value. This is **information loss**, not a data bug fixable by a reverse `ALTER TABLE`.

### 6.1. Measure Information Loss Before Migration

For a system pinned to one currency with two minor-unit decimals, check whether all old values **are already exact at 2 decimal places**:

```sql
-- Example table: charges(id BIGINT PK, amount NUMERIC(18,4) NOT NULL)
SELECT count(*) AS non_exact_rows
FROM charges
WHERE (amount * 100) <> trunc(amount * 100);

SELECT id, amount, amount * 100 AS expected_minor_units
FROM charges
WHERE (amount * 100) <> trunc(amount * 100)
ORDER BY id
LIMIT 100;
```

If `non_exact_rows > 0`, converting to cents loses precision. Decide whether to **forbid the type change, obtain business approval for an audited rounding policy, or preserve original values in a separate structure**. For financial data, rounding is a business/legal decision, never an implicit Java default.

Once data is proven exact in minor units, also check **target type bounds** before casting:

```sql
SELECT count(*) AS outside_bigint_range
FROM charges
WHERE amount * 100 >  9223372036854775807::NUMERIC
   OR amount * 100 < -9223372036854775808::NUMERIC;
```

Only when both non-exact and out-of-range counts equal **0** can `amount * 100` be represented as `BIGINT` without arithmetic information loss on the checked dataset. If `NULL` is permitted, check `NULL` counts and replacement rules separately; this example assumes `amount NOT NULL`. Across multiple currencies with differing decimal digits, replace `* 100` with rules driven by verified currency metadata.

### 6.2. Pattern Keeping Both Representations in Java

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

public final class MoneyMigration {
    private MoneyMigration() {}

    // Only for a currency domain using exactly 2 decimal places.
    public static long toCentsLosslessly(BigDecimal amount) {
        if (amount == null) {
            throw new IllegalArgumentException("Amount is required");
        }
        BigDecimal exact = amount.setScale(2, RoundingMode.UNNECESSARY);
        return exact.movePointRight(2).longValueExact();
    }
}
```

`RoundingMode.UNNECESSARY` and `longValueExact()` reject values requiring rounding or overflowing `long`, instead of silently losing information. When rounding is **intentional**, do not name the API *lossless*; build a dedicated conversion step under an approved policy, record reconciliation diffs/totals, and account for ledger impact. Never use `double` multiplied by 100 for exact money.

### 6.3. How Long Must Original Data Be Retained?

If the new app creates data **unrepresentable by the old version**, there are two practical choices: block creating such values until the rollback window ends, or **close the rollback window** and rely on roll-forward/selective recovery. An original column helps only if it continues receiving accurate updates for rows changed post-cutover. Keeping `amount_old` from pre-cutover while afterward updating only `amount_cents` **does not guarantee** post-cutover data recovery.

## 7. Data Loss from Deletion and Real Recovery Options

`DROP COLUMN`, `DROP TABLE`, `DELETE`, or `TRUNCATE` can make original data inaccessible in the current schema. An `ALTER TABLE ADD COLUMN name TEXT` recreates the **structure** of a dropped column, yet **does not restore** prior values.

```sql
-- Direct change without copying values before deletion:
ALTER TABLE customers DROP COLUMN legacy_reference;

-- Recreates only structure, not data:
ALTER TABLE customers ADD COLUMN legacy_reference TEXT;
```

Once deletion **has committed**, recovery cannot rely on promising "just run the DOWN migration". Recovery may require:

- **Old source tables temporarily retained** in the same DB under security policies, if kept updated or snapshotted cleanly.
- **Restore-tested backups/PITR**, restored into an isolated database to extract needed values.
- **Complete, trustworthy audit/event logs** capable of deterministically rebuilding state in order without missing events and with stable IDs.
- **Versioned migration mappings**, especially when changing keys or merging records.
- **Roll-forward procedures** when reverting to old forms is unsafe for newer transactions.

### 7.1. Why One Pre-Migration Backup Is Not Enough in Every Case

Suppose a backup runs at 10:00, a migration drops a column at 10:10, and the app accepts 1,000 new orders between 10:10 and 10:15. Restoring the whole DB to 10:00 recovers the old column, **yet loses 1,000 valid orders** without a suitable replay/merge mechanism.

```text
10:00    Backup/PITR checkpoint
10:10    Schema migration committed
10:11    New Order A committed
10:12    New Order B committed
10:15    Migration defect discovered

Full DB restore to 10:00:
  + Recovers old data from before migration
  - Does not automatically retain Order A and Order B
```

Hence **RPO** (acceptable data loss) and **RTO** (recovery time) must be set jointly with the business, not solely by DBAs. In multi-tenant systems or databases with unrelated tables, full restores carry massive blast radius. One approach restores PITR to an appropriate timestamp **on an isolated temporary instance**, extracts old data by keys, and merges/reconciles with the live database; this demands time, storage, privileges, and conflict policies for rows edited meanwhile.

### 7.2. PITR Does Not Mean "Undo One Migration, Keep Everything Else"

Point-in-time recovery replays WAL/backups up to **a specific timestamp** per system capabilities and configuration. It is not a SQL command that selectively undoes one `ALTER TABLE` while keeping all subsequent commits. Selective recovery requires **key/version-based merge workflows**, foreign key validation, and reconciling valid updates occurring between the snapshot and present.

For example, a customer ID in the backup has `customer_name = 'An'`, while the user has since updated it to `'Anh'`. Copying entire rows from backup into production **overwrites newer updates**, even while recovering the dropped column. Identify exactly which fields need restoring, which current record is authoritative, and how conflicts resolve.

## 8. Assessing Rollback via Risk Profiles Before Running

Instead of just asking "does the migration have a `DOWN` script?", build a **rollbackability profile** for each change. Example:

| Assessment Field | Illustrative Answer |
|---|---|
| What change will occur? | Granular `shipments.status_code` → simplified `status_group` |
| Type of information loss? | Many-to-one mapping; `SHIPPED` no longer indicates AIR/ROAD |
| What original data source remains? | Old column kept during expand; restore-tested backup |
| How long does V1 stay active? | V1 keeps reading/writing `status_code` until cutover milestone |
| When is V1 rollback impossible? | Once V3 writes new unrepresentable statuses or stops maintaining old column |
| Risk to post-migration transactions? | Full DB restore may wipe newer orders |
| Risk mitigations? | Authoritative dual-write, idempotent backfill, reconciliation, deferred DROP |
| Plan past point of no return? | Roll forward; selective old-column recovery from trusted source if authorized |
| Tested evidence? | Restore drill, V1↔V2 tests, mid-step failure tests, mismatch queries |
| Go/no-go decision owner? | Authorized data owner, business owner, and operations lead |

### 8.1. Recovery Option Selection Matrix

| Actual State After Incident | Preferred Option | Why |
|---|---|---|
| Mutating transaction uncommitted | Transaction `ROLLBACK` | Undoes all writes in transaction scope if DB is reachable and contract holds |
| Expanded, readers not switched and no exclusive new data | Run V1 again, keep unused added column; clean up later | Lower risk than emergency `DOWN` DDL |
| Backfilled, old column still fully synced | Switch readers back to old column and fix V2; delay contract | Avoids full DB restore; still verify compatibility |
| Readers switched, new data unrepresentable in V1 | **Roll forward** or approved semantic adapter | V1 cannot handle all new values properly |
| Original info deleted, trusted backup exists | Selective restore into isolated environment and merge | Minimizes loss of valid post-backup commits |
| Original info deleted, no lawful recovery source | Record data loss, handle operationally, and roll forward | Never fabricate values; assess impact and disclosure obligations |
| External systems already felt side effects | Compensation/reconciliation | Database rollback cannot recall HTTP calls, emails, or payments |

For each option, define an **entry condition**, **success condition**, and **abort condition**. For example, "revert to V2" is valid only while the old column exists and reflects all valid post-cutover edits. "Roll forward" is valid only when new data can be fixed without breaking business invariants or retention rules.

### 8.2. Assessing Impact Along Three Axes

- **Information destructiveness:** is the transform one-to-one, many-to-one, or deleting data? Does a source remain for exact inversion?
- **Dependency blast radius:** how many services, shards, replicas, consumers, APIs/clients, and batches already use the new schema or semantics?
- **Recovery cost:** downtime, RPO/RTO, restore volume, WAL, rows requiring merge, reconciliation effort, and business completion time?

A tiny metadata change can be severe if it breaks hundreds of consumers; a lossy data change can be acceptable if the business **deliberately retires that detail** under an approved policy and no old-app rollback path remains. Risk ratings must reflect **real impact**, not just SQL statement counts.

## 9. Designing Rollouts with Explicit Stop Gates

Never force deletions or lossy casts into the same release that introduces a new column. A plan might follow:

```text
Phase 0  Data profiling + consumer inventory + restore drill
   |
Phase 1  EXPAND: add new columns/tables, delete no old data
   |
Phase 2  DUAL SUPPORT: V2 reads/writes compatibly per authoritative source
   |
Phase 3  MIGRATE: batched backfill, metrics, rerunnable
   |
Phase 4  VERIFY: row-by-row checks, constraints, new write paths
   |
Phase 5  CUTOVER: switch reads to new schema, keep old source while rollbackable
   |
        [GO/NO-GO: is rollback still safe?]
   |
Phase 6  CONTRACT: retire old schema support after compatibility window
   |
Phase 7  DELETE: purge old data per policy and approved evidence
```

`CONTRACT` or `DELETE` can be **separate releases**, not forced right after V3 goes live. Retaining old structures briefly **does not mean keeping them forever**: sensitive data, storage cost, replication, and retention must be evaluated.

### 9.1. Feature Flags and Version Gating

For features introducing data incompatible with V1, place a **feature flag** on generating those new writes:

1. Expand schema and deploy compatible V2 across all writers.
2. Backfill, validate, monitor query errors and replication lag.
3. Switch readers to the new schema while **still blocking new values outside V1's domain**.
4. Once ready and approved, enable the feature flag for new values; **this may mark the end of V1 rollbackability**.
5. Monitor impact, keep roll-forward/compensation plans ready, and contract only afterward.

Feature flags do not automatically revert written data. When turned off, rows already holding V1-unreadable statuses **remain in the DB**. Define who owns toggling flags, how instances sync them, and write guards if old app versions still run.

### 9.2. PostgreSQL Guardrails for Heavy Migrations

For DDL requiring table locks, set appropriate timeouts to avoid waiting indefinitely:

```sql
BEGIN;
SET LOCAL lock_timeout = '2s';
SET LOCAL statement_timeout = '15s';

-- Illustrates an expand step only, not destructive deletion.
ALTER TABLE shipments ADD COLUMN IF NOT EXISTS migration_version INTEGER;

COMMIT;
```

`IF NOT EXISTS` only avoids errors if the column name already exists; **it does not verify type, default, or invariants of an existing column**. Inspect actual structure before proceeding if a prior migration stopped partway. `lock_timeout` and `statement_timeout` bound certain risk windows, yet are not rollback strategies. For steps like `CREATE INDEX CONCURRENTLY`, transaction requirements differ; never copy the `BEGIN` block above verbatim into operations forbidden inside transaction blocks.

### 9.3. Batching for Stop-and-Resume Capability

Large backfills need short transactions and resume/idempotency support. On `shipments`, update only rows where the new column differs from the transform:

```sql
WITH batch AS (
    SELECT id
    FROM shipments
    WHERE status_group IS DISTINCT FROM CASE status_code
        WHEN 'SHIPPED_BY_AIR'  THEN 'SHIPPED'
        WHEN 'SHIPPED_BY_ROAD' THEN 'SHIPPED'
        ELSE status_code
    END
    ORDER BY id
    LIMIT 500
    FOR UPDATE SKIP LOCKED
)
UPDATE shipments AS s
SET status_group = CASE s.status_code
    WHEN 'SHIPPED_BY_AIR'  THEN 'SHIPPED'
    WHEN 'SHIPPED_BY_ROAD' THEN 'SHIPPED'
    ELSE s.status_code
END
FROM batch AS b
WHERE s.id = b.id
RETURNING s.id;
```

The statement is rerunnable; each batch commits individually and avoids cumulative math like `SET amount = amount * 100`. However, `SKIP LOCKED` **can skip locked rows**. When a pass returns zero rows, run full verification at an appropriate time and handle skipped rows rather than concluding everything matches from the last batch alone. Keeping the old column authoritative during sync must also accompany old-writer controls so new values never become stale.

## 10. Migration Tools and the Real Meaning of `DOWN`

Flyway, Liquibase, or custom migration tooling can store version history, orchestrate DDL order, and prevent duplicate script runs. Yet **migration tools cannot reconstruct lost information without another data source**.

For example, a change might be written as two scripts:

```sql
-- UP (structural illustration)
ALTER TABLE shipments ADD COLUMN status_group TEXT;

-- DOWN (restores schema shape only, does NOT reconstruct business data)
ALTER TABLE shipments DROP COLUMN IF EXISTS status_group;
```

This `DOWN` makes sense only while `status_code` still exists and holds accurate data. If V3 wrote exclusively to `status_group`, dropping it **destroys post-cutover edits**. Seeing an `UP/DOWN` pair alone does not prove rollbackability. Likewise, if `UP` was `DROP COLUMN status_code`, a `DOWN` doing `ADD COLUMN status_code TEXT` creates an empty column without restoring original values.

With **Flyway**, do not assume every edition and distribution includes automated undo migrations or auto-generated inverses. With **Liquibase**, changelog rollbacks may be limited or require manual definitions depending on change types. Even when a tool has rollback features, test against data **generated post-migration**, not solely on an empty database.

### 10.1. Non-Destructive Migration Design Across Releases

| Release | Schema Action | App Action | Evidence Before Advancing |
|---|---|---|---|
| R1 | Add nullable new column | V1 keeps running | Test V1 against expanded schema |
| R2 | Do not drop old column | V2 dual-writes/reads canonical source | Zero old writers leaving drift |
| Job | Idempotent batched backfill | V2 stays compatible | Mismatch=0 and invariant checks pass |
| R3 | Keep old+new schema | V3 switches reads, gates new-only semantics if rollback still needed | Reader/rollback integration tests, error monitoring |
| R4 | Add appropriate constraints | Enable new semantics once approved | Decision closing V1 rollback and roll-forward readiness |
| R5 | Drop old column/constraints per policy | Only V4 uses new schema | Zero old dependencies, backup/restore verified |

With **multiple shards or tenant databases**, track migration versions per shard. Never deploy code requiring the R4 schema to a shard still on R1 and guess transactions stay safe. Schema versions, routing, and rollbackability must be verified across the entire affected data scope.

## 11. External Non-Database Dependencies Can Also Be Irreversible

Table rows are not the only state affected. Schema changes frequently involve **APIs, events, search indexes, caches, and external side effects**:

- **Emitted events:** consumers may already have processed `OrderCompletedV2`. Reverting the DB to V1 does not recall emitted events or undo writes consumers committed to their own DBs.
- **Search and reporting:** search indexes/warehouses received new-schema payloads. Reverting to the old app may emit incompatible payloads; plan rebuild/reindex or schema adapters.
- **Payments:** new migration states might trigger charges or refunds. Database rollback cannot undo a provider-confirmed monetary transaction.
- **Files/object storage:** deleting or overwriting objects may be unrecoverable without versioning/retention or suitable backups.
- **Caches:** caches may contain serialized objects of the new version; old apps fail deserialization or misread values. Use versioning, TTLs, or explicit invalidation.

Suppose V3 emits events with enum `PARTIALLY_REFUNDED` while Consumer V1 knows only `PAID` and `REFUNDED`. When rolling the producer back to V1, old events in the broker **do not convert back to V1 format**. Maintain **backward/forward compatibility** contracts for events, schema registries where applicable, and replay/dedup capabilities.

### 11.1. Idempotency and Outbox When Migration Emits Events

If data conversion both updates rows and publishes messages, the following has dual-write risk:

```text
UPDATE database -> COMMIT succeeds
process crashes
publish MigrationCompleted -> never executed
```

Use a **transactional outbox** to record row updates and event intent **in the same local DB transaction**; a dispatcher publishes afterward and consumers deduplicate via `event_id`. This typically provides **at-least-once** delivery, so events may arrive multiple times. It does not make lossy transforms reversible, yet enables workflow recovery when processes crash mid-step.

If `COMMIT` outcome is unknown due to connection loss, reconcile using a stable `operation_id` or migration batch ID from an **authoritative source** before retrying writes. Never deduce from a JDBC exception that a transaction definitely rolled back; never reissue non-idempotent commands with a brand-new ID.

### 11.2. Compensation Differs from Erasing Traces

A process that sent a notification can send a correction notice. A payment can be refunded/voided per provider contract. Data fed into a predictive model can trigger reprocessing. This is **compensation**: a new audited business action, not bit-exact restoration of prior state.

Not every effect is compensable: read emails cannot be unread; shipped goods incur return shipping; leaked sensitive data cannot be "unread". When assessing rollbackability, explicitly state **irreversible consequences** and who owns handling them.

## 12. Security, Retention, and Authorization to Recover Data

Retaining old data copies for rollback can be helpful, yet is not always lawful. Security and privacy obligations can **forbid reconstructing or extending retention** of certain data:

- **Lawful deletion requests:** never reintroduce previously deleted data into production via restore without reapplying policy-mandated deletions.
- **Retention:** backup/archive tables containing old columns must enforce deletion schedules, access controls, and audits matching their sensitivity.
- **Secrets/keys:** hashed secrets, rotated tokens, or destroyed encryption keys may be intentionally unrecoverable; never attempt unauthorized reconstruction.
- **Encryption:** backups require key management strategies; encrypted copies become unrecoverable if keys are lost, while copying keys carelessly widens breach risk.
- **Data residency:** restoring production backups to a test environment in another region may breach residency rules. Check rules before spinning up temporary extraction instances.

**Technical ability to recover** and **legal/policy permission to recover** are two independent questions. If source data was purged for legal obligations or user privacy, the right plan may be **accepting inability to roll back to deleted data**, rather than secretly retaining copies for future restoration. Coordinate with security/compliance owners and document decisions.

## 13. Test Recovery, Not Just Migration Success

A test proving only that `UP` finishes on a small DB misses the hardest part: **once work committed and new writes landed, does the recovery plan still hold?**

| Scenario | How to Test | Invariant to Confirm |
|---|---|---|
| Rollback before commit | Throw exception mid-mutating transaction | DB persists zero uncommitted writes; resources released |
| V1 on expanded schema | Apply column-adding schema, keep V1 | V1 SQL/ORM/API unbroken |
| V1/V2 running concurrently | V1 writes old, V2 writes both, control order via latches | V2 never reads stale new values; no divergent writes |
| Backfill stopped mid-batch | Fault injection after several committed batches | Resumable; never converts twice or skips IDs |
| Batch skips locked rows | Hold lock on another connection during `SKIP LOCKED` | Final verification catches skipped rows |
| Rounding type conversion | Fixtures `12.3449`, `12.3451`, overflow values | System rejects when lossless required; never silently rounds |
| Many-to-one enum merge | Seed both AIR/ROAD then convert to `SHIPPED` | Verify no inverse exists that guesses AIR/ROAD |
| New app writes V1-unknown values | Enable flag, create new enum, try V1 rollback | Checks/gates block incompatible rollback |
| Pre-backup with post-migration writes | Restore to temporary instance, compare with live DB | Strategy exists to retain/merge valid post-backup commits |
| Column `DROP` post-contract | Run `DOWN` recreating column | Test shows new column is empty; never treated as data restore |
| Consumer processes V2 event then app reverts to V1 | Send new-version event via test broker | Consumer has proper compatibility/replay/dedup |
| Connection loss at commit | Create controlled ambiguous outcome | Reconciles by operation ID; zero duplicate writes |
| DDL blocked by long transaction | Hold transaction A, run DDL B with `lock_timeout` | Migration stops cleanly without prolonged outage |

In recovery tests, do not check row counts alone. Reconcile **every meaningful field**, primary/foreign keys, unique constraints, versions, commit timestamps, and external side effects. With `@Transactional` on Spring tests, note the framework can auto-rollback test transactions at test end, **hiding failures occurring only on real commits**. Recovery tests must verify state over an independent transaction/connection after business boundaries complete.

### 13.1. RPO/RTO Restore Rehearsal

A trustworthy rehearsal executes the full procedure:

1. Take a starting backup/PITR in an authorized environment; verify backup file integrity and decryption keys.
2. Restore to an **isolated temporary instance**, never overwriting production during testing.
3. Verify schemas, row counts, appropriate checksums/hashes, sample rows, and business invariants.
4. Simulate **valid post-backup writes**; run an approved merge/replay plan and verify newer edits are not overwritten.
5. Measure actual time from detection to service recovery (RTO) and missing/unreconciled data volume (RPO).
6. Document steps, required permissions, tooling, and failure modes; update runbooks before authorizing destructive migrations.

**Having backups without testing restores** is insufficient evidence for dropping valuable data. If RPO/RTO fails targets or post-backup writes cannot merge without breaking invariants, revise the deployment plan before releasing the contract phase.

## 14. Go/No-Go Checklist for Irreversible Changes

Before executing any step that may lose information, owners must confirm:

1. **What information is lost?** Are there many-to-one mappings, rounding, narrowing casts, row/column drops, or irreproducible IDs?
2. **Which authoritative source of original data remains?** Do old tables, audit logs, snapshots, or backups/PITR actually retain all values needed for recovery?
3. **Do post-cutover writers write only the new schema?** If so, do old columns/backups still reflect newer edits?
4. **Are there values old apps cannot understand?** At which milestone is generating them enabled, and who signs off closing rollbackability?
5. **How many systems received new data?** Do APIs, events, jobs, BI, search, caches, and external systems need adapters/reindexing/compensation?
6. **Have data invariants been measured?** Mismatch=0, valid formats/ranges, PK/FK/unique intact, and zero precision loss where lossless is required?
7. **Have old writers/consumers stopped?** Is there proof across deployments, queues, crons, and external integrations rather than checking main pods alone?
8. **Does DDL meet lock, WAL, disk, and replica-lag thresholds?** Are timeouts, batching, scheduling, and pause switches ready?
9. **Does the rollback-vs-roll-forward runbook have clear conditions?** Who decides, based on which metrics, within what timeframe?
10. **Have backups/PITR been restore-tested and merged with new writes?** Do RPO/RTO meet committed targets?
11. **Are rollback copies lawful and secure?** Are retention, access controls, encryption, and re-applying deletion requests addressed?
12. **Have failure windows been tested?** Ambiguous commits, post-backup writes, app rollbacks after new enums, duplicate/out-of-order events, and failed recovery paths?

If any critical answer remains **unknown**, the safer choice is usually **deferring the destructive step**: keep the expanded schema, narrow the release scope, or temporarily disable incompatible data generation, then add verification. Never let release pressure excuse assuming lost data can be reconstructed later.

## 15. Comprehensive Scenario: Changing a Shipping Status System

An enterprise is migrating from `SHIPPED_BY_AIR/ROAD` to `SHIPPED` and adding `RETURNED_TO_SENDER`. The development team plans a single migration: create `status_group`, backfill, drop `status_code`, deploy V3. Staging passes and CI turns green. Yet in production an hourly V1 job still reads `status_code` and a V2 consumer starts writing `RETURNED_TO_SENDER`. After release, rolling back to V1 hits both SQL errors from the dropped column and inability to represent the new status.

Proper pre-deployment assessment reshapes the plan:

- **Release A:** add the new column and verify V1 runs; keep the original column.
- **Release B:** V2 maintains the old representation with clear mapping; inventory and upgrade the V1 job; block emitting V3-only statuses.
- **Backfill:** run idempotent batches with `mismatched=0` reconciliation, metrics, and checks on concurrent edits.
- **Release C:** V3 reads new, yet enables `RETURNED_TO_SENDER` only once **ending V1 rollbackability** is agreed or an approved adapter exists. Keep the old column until genuinely ready to contract.
- **Release D:** drop the old column once all writers/readers/jobs/consumers migrated, restores are rehearsed, granular detail retention is no longer required, and roll-forward/reconciliation plans are set.

If V3 hits a bug after writing `RETURNED_TO_SENDER`, the default fix is **not** rolling back V1 and arbitrarily turning the new status into `SHIPPED`. Depending on the bug, ship a V3 patch, gate writing the new status, fix migration/DTOs, or run a business-approved data conversion workflow. If recovering granular `status_code` is needed, only rows with trusted original sources (kept-updated columns, full audits, or compatible restores) can be accurately restored.

## 16. Core Principles to Remember

- **Application rollback, transaction rollback, `DOWN` migrations, restores, and compensation are distinct operations.** Always specify type and scope.
- **Syntactically inverse SQL does not prove data is invertible.** Merging, rounding, deleting, or hashing can destroy source information.
- **The point of no safe rollback can arrive before dropping a column.** Writing new data incomprehensible to V1 already makes V1 rollback unsafe.
- **Expand–migrate–contract defers the destructive point**, aiding verification and lowering risk; it does not preserve rollback forever once writers stop maintaining the old representation.
- **Backups/PITR need restore rehearsals**, and restoring the whole DB to the past can lose valid recent transactions. When needed, restore to an isolated environment and merge cleanly.
- **Rollback does not undo external side effects.** For events, payments, and distributed work, use idempotency, outboxes, reconciliation, and compensation.
- **Recovery must respect security and retention.** Technical feasibility does not grant permission to retain or reconstruct data required to be erased.
- **Before destructive steps, require go/no-go evidence and runbooks**: data invariants, rollback windows, decision owners, lock/load bounds, and success criteria.

**Conclusion:** When evolving data in Java and PostgreSQL, the key question is not "can we write a rollback command?" but **"across which real system states can we accurately recover data and business behavior?"**. Irreversible changes must be identified upfront, deferred behind compatible phases when needed, verified on real data, and paired with rehearsed recovery or roll-forward plans. That is the foundation for making responsible deployment decisions without gambling away an application's persistent data.
