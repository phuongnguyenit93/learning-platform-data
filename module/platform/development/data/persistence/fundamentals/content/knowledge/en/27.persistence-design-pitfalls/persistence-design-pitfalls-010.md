# Changing Schemas Without Accounting for Multiple Application Versions

## Learning Objectives

After this lesson, learners can:

- Explain why a **successful schema migration run** does not guarantee a persistence system is safely deployed.
- Identify every application version, worker, consumer, job, and reader tool that can concurrently access one schema during rolling deployments, canaries, blue-green cutovers, and rollbacks.
- Build an **application–schema compatibility matrix**, distinguishing backward-compatible, forward-compatible, and contract-breaking changes.
- Execute the **expand -> migrate/backfill -> switch -> contract** strategy without dropping legacy contracts while clients still depend on them.
- Analyze PostgreSQL/Java examples for column renames, new constraints, type changes, index builds, and semantic data shifts; spot races between backfills and writers.
- Design rollouts, feature flags, multi-version tests, reconciliation, and data-grounded rollback/roll-forward plans.
- Preserve transactional guarantees, access controls, durability, and observability throughout schema evolution.

## 1. Classic Mistake: Database at New Version While Old Apps Still Run

A Java customer-management application uses a PostgreSQL table:

```sql
CREATE TABLE customer (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    full_name TEXT NOT NULL
);
```

Application **v1** executes:

```sql
SELECT id, full_name
FROM customer
WHERE tenant_id = ? AND id = ?;
```

The team wants to standardize on `display_name` and runs:

```sql
-- CONTRACT-BREAKING CHANGE: never run directly while v1 still runs.
ALTER TABLE customer RENAME COLUMN full_name TO display_name;
```

The database migration **succeeds**. Yet remaining v1 instances immediately return PostgreSQL error `42703` (undefined column), because their SQL/JPA still references `full_name`. If v2 rolls out pod-by-pod while v1 still serves traffic, errors hit only a fraction of traffic—hard to reproduce in environments running only the new version.

The same breaks if you:

- Drop an old column before every worker stops using it;
- Change a column's type or meaning while old consumers interpret it under prior rules;
- Add `NOT NULL` before old code knows how to populate the new field;
- Enable unique/FK constraints before legacy data is cleaned and old writers comply;
- Remove enum values or shift statuses an old client still produces;
- Start new code before a mandatory table/column/index exists;
- Roll back the application after the schema or data evolved in ways old code cannot read.

**Principle:** compatibility must be verified across **every version pair that can coexist during rollout**, not only comparing `app-v2` against `schema-v2` once deployment finishes.

### Connection to Durable Data Storage Fundamentals

This topic sits in the **Design Pitfalls** chapter of `DATA_PERSISTENCE_FUNDAMENTALS`. Schema evolution directly affects Java persistence boundaries, transactional consistency, indexes and query plans, DDL locking, security, recovery, backups, and deployment reliability. A syntactically valid migration can still cause downtime or break business invariants when **version and data lifecycles** are ignored.

## 2. What Counts as "Multiple Application Versions"?

HTTP pods are far from the only database clients:

| Component | Why Old Versions Can Still Exist | Risk With New Schema |
| --- | --- | --- |
| Java HTTP APIs v1/v2 | Rolling updates, canary, blue-green, autoscaling | Partial request failures or divergent read/write semantics |
| Background workers | Queue backlogs, long-lived jobs, independently deployed services | Old workers keep writing dropped fields or old enums |
| Scheduled/batch jobs | Nightly runs, old images, paused-then-resumed jobs | Jobs break only when scheduled window triggers |
| Message consumers/CDC | Old events queued in brokers; lagging offsets | Consumers misinterpret schemas or event payloads |
| Reporting, BI, ETL | Hard-coded SQL, views/materialized views outside repo | Reports miss columns or miscount data |
| Admin scripts/ops tools | Emergency runs of older scripts | Corrupt data or fail to execute |
| Mobile/offline clients | Clients submit payloads per legacy API contracts | New app must translate payloads old clients still send |
| Read replicas / DR | Replication lag, restoring older backups | Queries/schemas/versions fall out of sync |
| Hibernate/JPA & JDBC mappings | Multiple container images live simultaneously | Entity/SQL mappings disagree with database |

Even a client **without direct DB access** affects migrations: for example, older mobile apps sending `name` while the new HTTP API expects mandatory `displayName`. API contracts and DB schemas are distinct boundaries, yet changing one can break the other.

### 2.1. Common Deployment Topologies

- **Rolling deployment:** v1 and v2 pods serve side-by-side. Sometimes rollbacks revert to v1 after v2 already wrote new data.
- **Canary:** 1% traffic hits v2 while 99% hits v1; both touch shared data. State written by v2 can subsequently be read by v1.
- **Blue-green:** blue and green app pools share one database; flipping routing does not instantly drain in-flight blue jobs or connections.
- **Multi-region:** one region may deploy later; shared schemas or replicated streams see updates at staggered times.
- **Long-running batches / queues:** old versions can remain active well beyond the API rollout window.

Therefore, "all new pods report healthy" **does not prove** "no old writers remain". Inspect workers, jobs, queues, and live connections.

## 3. Compatibility Matrix: Questions to Answer Before Migrating

Define:

- `A1`: current Java code, knowing only the old schema.
- `A2`: transitional code, understanding both old and expanded schemas.
- `A3`: code using the new read contract while preserving rollback safety.
- `S1`: old schema.
- `S2`: expanded schema, containing both old and new fields.
- `S3`: contracted schema, with old fields removed.

### 3.1. Illustrative Compatibility Table

| Application | S1: only `full_name` | S2: both columns | S3: only `display_name` |
| --- | --- | --- | --- |
| **A1** reads/writes `full_name` | Works | Works if no new constraint blocks legacy writes | **Fails** |
| **A2** reads legacy, writes both | Only if code falls back per schema; normally **no** | Works per plan | **Fails** if still writing legacy |
| **A3** reads new, writes both for rollback safety | Fails | Works once data is backfilled/converged | Fails if still writing legacy |
| **A4** reads/writes new field only | Fails | Works | Works |

This matrix reflects a **specific example's design contract**, not a rigid law for all migrations. What matters is identifying **which pairs can actually meet** and testing them; incompatible pairs must be prevented via deployment order and gates.

### 3.2. Three Compatibility Types to Distinguish

1. **Old app on new schema (backward-compatible schema):** v1 code continues working after the DB adds new columns/indexes. Usually prerequisite one for rolling deployments.
2. **New app on old schema (forward-compatible application):** can v2 run if the migration has not finished or rollout order inverted? Not every design must support this pair, yet if not, enforce a strict "schema before code" gate.
3. **Bidirectional read/write data compatibility:** does v1 accurately read data written by v2 and vice versa? Valid SQL does not ensure accurate values when **data semantics** shifted.

Adding a column might leave old apps running, yet a row written by v2 with status `ARCHIVED` can make v1 throw in a `switch` or enum mapper. That is a **semantic compatibility** bug, not a missing column.

### 3.3. Compatibility Dimensions to Prove

| Dimension | Verification |
| --- | --- |
| Reads | Do queries/JPA still select cleanly? Are nulls/new values handled accurately? |
| Writes | Do inserts/updates from old versions violate new `NOT NULL`/checks/FKs? |
| Transactions | Can old writers break invariants during the transition? |
| Security | Do RLS/`GRANT`/defaults let old versions accidentally leak or lose access? |
| Events | Can old outbox/CDC/consumers parse new payloads/fields? |
| Rollback | Can old code read/write accurately after new code committed data? |
| Performance | Do DDL, backfills, indexes, and dual writes affect locks/WAL/CPU/pools? |
| Recovery | Do older-schema backups/DR restores have valid upgrade paths and compatible apps? |

## 4. Expand -> Migrate -> Switch -> Contract Strategy

Instead of an all-or-nothing deploy switching schema and code together, divide into **compatible phases**:

```mermaid
flowchart TD
    S1[Schema S1: legacy contract] --> E[EXPAND: add new structures, keep old ones]
    E --> A2[Deploy transitional app: read legacy / write both fields]
    A2 --> R[Drain all legacy writers from system]
    R --> B[Backfill + validate, handle races and bad data]
    B --> A3[SWITCH: app reads new, still writes legacy for rollback]
    A3 --> G{Passed canary, metrics, and rollback window?}
    G -->|No| H[Roll back app to version compatible with expanded schema]
    G -->|Yes| A4[Deploy app reading/writing new only]
    A4 --> Q[Wait for old clients to vanish, reconcile]
    Q --> C[CONTRACT: drop legacy fields when safe]
```

### 4.1. EXPAND: Add New Capabilities Only

For example, add nullable columns, new tables, new indexes, or unvalidated constraints. Goal: **old apps can still write and read**. Never add `NOT NULL` if old writers lack a path to supply valid values.

**Adding columns is not automatically harmless:** complex defaults can make DDL heavy; `SELECT *`, positional ORM mappings, triggers, or automatic serialization can still break. On PostgreSQL, check version, DDL type, and actual locking rather than assuming every `ADD COLUMN` is zero-downtime.

### 4.2. MIGRATE: Transition Applications and Data in Order

Roll out transitional apps first, then backfill in idempotent batches while tracking progress. While old writers still edit legacy fields, new data can **drift after backfill**. Therefore use synchronization (dual-writes/triggers/CDC or verified draining of old writers) and a gate confirming convergence.

Never run a single table-wide `UPDATE` on large tables without evaluating locks, WAL, replication lag, and retries. An interrupted backfill must resume safely.

### 4.3. SWITCH: Read From the New Structure Once Verified

Flip read paths/feature flags **after backfill and reconciliation**, progressively via canaries. If you might need to roll back to the transitional version, keep dual-writing legacy fields during that window. Switching reads before legacy data is completely migrated silently serves nulls or stale values without throwing SQL errors.

### 4.4. CONTRACT: Drop the Legacy Contract Later

Drop or rename legacy columns only when:

- No applications, workers, jobs, reports, or scripts still rely on them;
- The rollback window for old code has closed;
- Data convergence/invariants have been verified;
- Backups/DR and deployment schedules align with the contracted schema;
- DDL locks and failure plans are accounted for;
- Business and operations owners approve per risk level.

**Contract is a separate deployment**, never automatically triggered the instant v2 hits 100% traffic. Remember that queued consumers and batch jobs may still process pre-rollout work.

## 5. End-to-End Example: Renaming `customer.full_name` to `display_name`

Assume PostgreSQL holds millions of customers, v1 JVMs are live during rolling deployment, and names can be updated mid-rollout. Final goal: keep business values unchanged while renaming the persistence attribute.

### 5.1. Step 0 — Inventory Owners, Data, and Writers

Before touching the schema, inventory:

- Which versions of APIs create/update customers;
- Workers updating customers and scheduled batch scripts;
- Which JPA entities, native queries, SQL views, reports, and consumers read `full_name`;
- Which prior application version rollbacks must target;
- Data quality: are there nulls/anomalies in `full_name` despite `NOT NULL`?
- `GRANT`s/RLS policies, cache keys, event payloads, audits, and search indexes.

Define the transition invariant: **every customer at any commit always has a valid display name, and every active app version sees values matching its contract**. Two columns may coexist temporarily, yet must never silently diverge once reads switch.

### 5.2. Step 1 — EXPAND Adds Only the New Column

```sql
-- Schema S2. New column is nullable so v1 writers can still INSERT.
ALTER TABLE customer
ADD COLUMN display_name TEXT;
```

Do not rename or drop `full_name` here. Do not add `display_name TEXT NOT NULL` because v1 does not supply it. Inspect locks, duration, and migration history; even a brief `ALTER TABLE` takes metadata/DDL locks and can queue behind long-running transactions.

Before routing traffic to the new app, confirm S2 exists on the right primary, every DB/shard v2 accesses has migrated, and DB roles hold grants on the new column.

### 5.3. Step 2 — A2: Read Legacy, Dual-Write Both Columns

This is the **transitional version**. Because A1 can still update `full_name`, A2 **does not read `display_name` as authoritative yet**. A2 reads legacy, yet when modifying data, writes identical values to both columns **in one local SQL/transaction**.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;
import java.util.UUID;
import javax.sql.DataSource;

public final class CustomerNameWriterV2 {
    private final DataSource dataSource;

    public CustomerNameWriterV2(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void rename(UUID tenantId, UUID customerId, String newName)
            throws SQLException {
        if (tenantId == null || customerId == null
                || newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Invalid customer name");
        }

        String sql = """
                UPDATE customer
                SET full_name = ?, display_name = ?
                WHERE tenant_id = ? AND id = ?
                """;
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, newName);
            statement.setString(2, newName);
            statement.setObject(3, tenantId);
            statement.setObject(4, customerId);

            if (statement.executeUpdate() != 1) {
                throw new IllegalStateException("Customer not found or denied");
            }
        }
    }
}
```

Simplified example: a single `UPDATE` runs atomically per PostgreSQL transaction, with standard DataSource autocommit. If the operation also updates audits/outboxes or other tables, wrap in **one shared transaction** with proper rollback. `tenantId` must come from a verified authorization context; this snippet omits full authz, optimistic versions, and auditing.

**All other write paths must follow the contract.** In particular, A2's `INSERT` paths must populate both `full_name` and `display_name` identically—do not fix `UPDATE` alone. With JPA, audit mappings and lifecycle hooks so no write path slips through.

While A1 and A2 coexist:

- A1 writes **only** `full_name`;
- A2 writes **both** and reads `full_name`;
- `display_name` can be null or stale immediately after an A1 update;
- Never switch readers to the new column merely because A2 started dual-writing.

### 5.4. Step 3 — Drain All A1 Writers, Then Backfill

Gate preconditions:

1. A1 HTTP pods stopped receiving traffic and drained/finished in-flight transactions;
2. Old workers, schedulers, long jobs, and legacy tools stopped or upgraded to A2;
3. Confirmed via deployment inventory, app-version logs/metrics, and connection/routing state;
4. If external non-API writers exist, dedicated sync/fencing exists—never rely on "probably none left."

Then run an **idempotent batched backfill**, for example:

```sql
-- PostgreSQL illustration: invoke repeatedly in small transactions.
-- Appropriate once legacy-only full_name writers are gone.
WITH batch AS (
    SELECT id
    FROM customer
    WHERE display_name IS DISTINCT FROM full_name
    ORDER BY id
    LIMIT 500
    FOR UPDATE SKIP LOCKED
)
UPDATE customer AS c
SET display_name = c.full_name
FROM batch AS b
WHERE c.id = b.id;
```

Repeat until scans find zero differing rows. `IS DISTINCT FROM` handles null differences; `SKIP LOCKED` lets concurrent backfill workers skip locked rows, yet one batch finding zero rows **does not prove** full table convergence if rows were temporarily locked or handled by sibling workers. After legacy writers stop, run a controlled **final reconciliation** rather than trusting one `UPDATE 0`.

Verification queries:

```sql
SELECT count(*) AS remaining_mismatches
FROM customer
WHERE display_name IS DISTINCT FROM full_name;

SELECT count(*) AS missing_display_name
FROM customer
WHERE display_name IS NULL;
```

Expected before switching: both equal **0** per the assumed invariant. On huge tables, full-table scans incur heavy I/O; execute per operational plan, optionally chunking/checkpointing before final approved verification.

### 5.5. Races Between Backfills and Writers

Two common mistakes:

**Mistake 1 — One-shot backfill while A1 still runs:**

```text
10:00 Backfill copies full_name="Lan" to display_name="Lan".
10:01 An A1 pod updates full_name="Linh", leaving display_name untouched.
10:02 A3 reads display_name="Lan" and serves stale data.
```

**Mistake 2 — Dual-writing via two separate transactions:**

```text
Transaction 1: UPDATE full_name ...; COMMIT.
Process dies before Transaction 2.
Transaction 2: UPDATE display_name ...; (never runs)
```

Keeping both columns synced requires writing inside **one transaction** or reliable drift repair with explicit versioning. DB triggers can sync legacy writes during transition, yet triggers introduce update-ordering, recursion, performance, privilege, and bidirectional-overwrite hazards. Never allow two writers to overwrite in opposite directions without defining **field authority**.

In this example, the clean strategy is: **`full_name` is authoritative until every A1 exits and backfill completes; after that gate, A2/A3 write both identically; only then does A3 begin reading `display_name`**.

### 5.6. Step 4 — Add Invariant on New Column Only After Old Writers Exit

PostgreSQL supports `CHECK ... NOT VALID` followed by `VALIDATE CONSTRAINT` to decouple enforcing the constraint on new writes from scanning historical rows:

```sql
-- Only after no writer populates full_name alone.
ALTER TABLE customer
ADD CONSTRAINT customer_display_name_present
CHECK (display_name IS NOT NULL) NOT VALID;

-- Run after backfill finishes. May take time scanning existing data.
ALTER TABLE customer
VALIDATE CONSTRAINT customer_display_name_present;
```

**Important:** `NOT VALID` does not skip checking newly inserted or updated rows after the constraint is added. In PostgreSQL, such `CHECK` constraints enforce immediately on new writes; only verifying existing historical rows is deferred. Enabling it too early causes old versions inserting without the new column to fail.

Once `CHECK` is valid, you can consider `ALTER COLUMN display_name SET NOT NULL` per your PostgreSQL version's support. Newer versions can leverage the validated `CHECK` constraint to avoid rescanning the entire table; **still verify DDL locks and measure timings**. Never assume every `SET NOT NULL` on large tables is instant and downtime-free.

### 5.7. Step 5 — A3 Reads New, Keeps Dual-Writing During Rollback Window

A3 begins reading:

```sql
SELECT id, display_name
FROM customer
WHERE tenant_id = ? AND id = ?;
```

A2 and A3 both write **both columns in one transaction**, so A2 (reading legacy) and A3 (reading new) see identical values when all writers honor the contract. During this phase, rolling back A3 to A2 requires **no schema rollback**, because S2 retains both columns and legacy data remains current.

If A3 ever sees null or mismatch after the gate, emit alerts and fix the divergence rather than quietly falling back to `COALESCE(display_name, full_name)` forever. Unbounded fallbacks hide sync bugs and trick teams into thinking migration completed while sources drift apart.

### 5.8. Step 6 — A4 Uses New Only; Then CONTRACT

Once the rollback window to A2/A3 closes and clients reading `full_name` are retired:

1. Deploy A4 reading/writing only `display_name`. While A3 and A4 coexist, both read new; A3 still dual-writes legacy without affecting reads.
2. Confirm no A2, A3, or legacy writer/report still relies on `full_name`.
3. Hold a gate over representative traffic/time and reconcile applications/queries.
4. Execute a **separate migration** dropping `full_name`:

```sql
-- CONTRACT: only after no consumers or rollbacks need the old column.
ALTER TABLE customer DROP COLUMN full_name;
```

`DROP COLUMN` is **harder to roll back** than adding a column: older A2/A3 apps break if redeployed, and legacy data is immediately gone from the schema. PostgreSQL may not immediately reclaim physical disk space on drop depending on storage/vacuuming; do not expect instant file-size shrinkage.

### 5.9. Final Gate Matrix for This Example

| Stage | Schema | Allowed Writers | Allowed Readers | Key Preconditions |
| --- | --- | --- | --- | --- |
| Pre-deploy | S1 | A1 | A1 | Legacy column exists |
| Post-expand | S2 | A1, A2 | A1, A2 reading legacy | New column nullable, no `NOT NULL` yet |
| Post-A1-drain/backfill | S2 | A2 | A2 reading legacy | Mismatches = 0, zero old writers |
| Canary A3 | S2 | A2, A3 dual-write | A2 legacy, A3 new | New constraint validated, monitor convergence |
| Post-read-switch | S2 | A3, A4 | A3, A4 new | No rollback to A2 needed |
| Post-contract | S3 | A4 | A4 | Zero old clients, backups/DR prepared |

Never treat this table as a rigid recipe for every system. If an external service cannot exit A1 early, add reliable legacy->new sync (triggers/CDC with monotonic version rules) or **delay switching reads**. The core idea is **evidence-based gates**, never guessing "rollout looks done".

## 6. Seemingly Simple DDL Operations That Break Multiple Versions

Not every breaking schema change is a column rename. Changes that look like "just tightening integrity" can break old writers.

### 6.1. Adding a Mandatory Column Too Early

Suppose `purchase_order` has only `customer_id` and `total_amount`. The new app adds `currency_code`. Directly adding `NOT NULL` without a valid default:

```sql
-- Do not apply blindly with existing data and legacy writers.
ALTER TABLE purchase_order
ADD COLUMN currency_code TEXT NOT NULL;
```

fails on populated tables and blocks legacy app inserts lacking `currency_code`. Phased approach:

1. Add **nullable** `currency_code TEXT`; old rows stay structurally valid.
2. Deploy new app writing currency from the **authoritative business source**.
3. Confirm old writers upgraded or use semantically valid adapters/defaults.
4. Backfill currency for legacy rows from reliable records—never blindly fill `'USD'` for multi-currency history.
5. Reconcile data, add/validate `CHECK (currency_code IS NOT NULL) NOT VALID`, or apply `NOT NULL` per PostgreSQL version.
6. Remove fallbacks and contract legacy handling only once all consumers understand currency.

**Defaults are valid only when business-accurate.** `DEFAULT 'VND'` satisfies SQL while corrupting international transaction amounts. When a new field's value depends on history, determine it truthfully, handle uncertain cases explicitly, or retain an explicit `UNKNOWN` rule.

### 6.2. Changing Data Types In-Place

A migration like:

```sql
-- Risky proposal with concurrent code paths and large tables.
ALTER TABLE purchase_order
ALTER COLUMN total_amount TYPE BIGINT
USING total_amount::bigint;
```

breaks contracts if v1 maps `NUMERIC` to `BigDecimal` in major units while v2 treats `BIGINT` as minor units. Casting can also **truncate decimals** or fail on uncastable values. Even if SQL succeeds, amounts silently shift by 100×.

Safer approach: add a new column `amount_minor_units BIGINT`, build domain converters honoring **currency/scale/rounding rules**, dual-write consistently, backfill/reconcile per currency, then switch readers and contract in separate phases. When two columns represent **different units**, never copy raw numbers blindly.

### 6.3. Adding Unique Constraints Over Existing Data

Suppose email must be unique per tenant. Before adding uniqueness:

- Define email normalization: case sensitivity, whitespace, Unicode, `NULL`, product rules;
- Locate and resolve **existing duplicates** per business decision;
- Confirm v1 can no longer insert valid duplicates under the old contract;
- Plan lock/index-build overhead, retries, WAL, and replication impact;
- Coordinate deploy order for conflict-handling code.

PostgreSQL example (candidate after data audit):

```sql
-- Run outside a transaction block in PostgreSQL.
CREATE UNIQUE INDEX CONCURRENTLY idx_customer_tenant_email
ON customer (tenant_id, email);
```

`CREATE INDEX CONCURRENTLY` reduces write blocking compared to regular index builds, yet **is neither free nor lockless**. It cannot run inside an explicit transaction block; on failure, PostgreSQL leaves an **INVALID index** requiring inspection and cleanup. Building a unique index can hit duplicates from live writers, and uniqueness enforcement can start affecting writes before the build finishes.

Do not write `UNIQUE NOT VALID` assuming PostgreSQL defers unique checks like CHECK/FK: **the `NOT VALID` pattern for CHECK/FK does not apply directly to UNIQUE in the same way**. If you need a table constraint rather than a standalone index, check requirements for `ALTER TABLE ... ADD CONSTRAINT ... UNIQUE USING INDEX ...` on your PostgreSQL version.

### 6.4. Adding Foreign Keys

An older v1 worker wrote `order_item` before creating `purchase_order`, cleaning up via batch later. Adding a strict FK immediately breaks the old worker.

PostgreSQL example:

```sql
-- Only after defining relationship and writer policies.
ALTER TABLE order_item
ADD CONSTRAINT order_item_order_fk
FOREIGN KEY (order_id)
REFERENCES purchase_order (id)
NOT VALID;

-- After cleaning up invalid historical rows:
ALTER TABLE order_item
VALIDATE CONSTRAINT order_item_order_fk;
```

`NOT VALID` defers checking existing rows, yet **new writes must immediately satisfy the FK**. If v1 still creates temporary orphan rows, adding the FK breaks v1. Fix workflows/transactions first rather than relying on unvalidated status.

### 6.5. Modifying or Removing Enum Values

If v2 writes status `ON_HOLD` while v1 has:

```java
enum OrderState {
    CREATED, PAID, CANCELLED
}

// V1 may throw when reading "ON_HOLD" from the database.
OrderState state = OrderState.valueOf(rawStatus);
```

then **adding a new value** breaks **v1 read paths**, even with zero DDL changes. Deploy tolerant readers/defined fallback handling before producers emit new values. Never map unknown statuses into `PAID` or `CANCELLED` just to silence exceptions—that corrupts financial flows.

With PostgreSQL enum types, `ALTER TYPE ... ADD VALUE` transaction and rollback rules vary by version. Check your engine and migration tool documentation; never assume `DROP TYPE` or removing enum values cleanly undoes persisted rows.

### 6.6. Changing Defaults, Constraints, or Column Meanings

Changing `DEFAULT false` to `DEFAULT true` makes legacy v1 `INSERT`s omitting that column silently create records with reversed meaning and **zero SQL errors**. That is silent business data corruption. Likewise:

- Switching amounts from tax-exclusive to tax-inclusive;
- Shifting timestamps from local time to UTC within the same column type;
- Reinterpreting a `status` from "processing" to "confirmed";
- Changing an identifier from tenant-unique to globally unique;
- Sharding a table with new routing rules;
- Changing default query or reporting view filters.

**Structural compatibility is insufficient**; test the **meaning of data written across every version**. A migration with zero SQL errors can be far more dangerous than `42703` because it corrupts silently.

## 7. Locking and Migration Performance Are Also Part of Compatibility

In PostgreSQL, many `ALTER TABLE` statements need strong locks to alter metadata or scan data. A DDL command waiting behind one long transaction makes subsequent queries **queue behind it**; whole-app latency spikes from a single SQL statement.

### 7.1. Never Equate "Online Migration" With "Zero Impact"

| Operation | Operational Risk | Preparation |
| --- | --- | --- |
| `ADD COLUMN` | DDL lock, breaks positional ORM/inserts | Test on target PostgreSQL version and representative table |
| `SET DEFAULT` / complex defaults | Legacy-row handling and rewrite/lock cost vary by version/expression | Verify semantics, check rewrites/locks |
| `ALTER COLUMN TYPE` | Can rewrite table, hold long locks, spike WAL | Prefer new column + backfill when needed |
| `CREATE INDEX CONCURRENTLY` | Waits on transactions/snapshots, adds I/O, can leave `INVALID` | Run outside transactions, monitor progress and failure cleanup |
| `VALIDATE CONSTRAINT` | Scans table with I/O contention, still holds locks | Schedule appropriately, monitor, phase carefully |
| `DROP COLUMN` | DDL lock and severs legacy contract | Run after client/rollback gates, with stop conditions |
| Multi-million-row backfill | WAL spikes, replica lag, row locks, dead tuples | Batch, throttle, checkpoint, enforce idempotency |

In modern PostgreSQL, adding a column with a non-volatile default can avoid table rewrites in many cases; **this depends on version and expression**, so never treat every `ADD COLUMN DEFAULT` as free. Measure realistically, especially on large tables or alongside long transactions.

### 7.2. Bounding DDL Lock Wait Time

Well-prepared migrations set `lock_timeout` and `statement_timeout` to **fail safely** rather than blocking traffic indefinitely:

```sql
-- Illustrative in a test environment / managed migration step.
BEGIN;
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '30s';

ALTER TABLE customer
ADD COLUMN migration_batch_id BIGINT;

COMMIT;
```

This illustrates timeout guards only, **not proposing adding this column** to the rename scenario. Upon timeout, the transaction aborts and must roll back cleanly per tooling; never loop retries endlessly. Tune timeouts per SLOs, traffic, and DBMS behavior.

**Note:** `CREATE INDEX CONCURRENTLY` cannot sit inside `BEGIN ... COMMIT` like above. Runners such as Flyway/Liquibase wrap migrations in transactions by default depending on script type/DBMS; explicitly configure **non-transactional migration** per your tool version when creating concurrent indexes.

### 7.3. Large Backfills Must Be Measured and Throttled

During backfills, monitor:

- Rows processed, remaining, and mismatched;
- Transaction duration, lock waits, deadlocks, and retries;
- WAL bytes, I/O read/write, replica replay/apply lag;
- HikariCP acquire/usage times, Java worker and PostgreSQL CPU;
- p95/p99 impact on live read/write endpoints;
- Cursor/checkpoint progress and post-crash resumability.

Never run a multi-million-row backfill as **one giant transaction** when batching is possible; it holds row locks, spikes WAL, blocks VACUUM, and hurts replica reads. With parallel workers, define key partitioning/claiming, idempotency, and final convergence verification.

### 7.4. Migrations Must Not Clobber Business Transactions

DDL and backfills run concurrently with order creation/renames, so define:

1. Which column is the **source of truth** in each phase?
2. Do old and new writers mutate the same fields?
3. Under concurrent writes, what are commit/locking order and version checks?
4. Could a backfill apply a value read **before** a fresh update and overwrite the newer value?
5. Are optimistic locking, row locks, compare-and-set, or triggers needed to prevent lost updates?

Running `UPDATE ... SET new_column = old_column` in the DB does not fix races if writers update two columns out of sync or CDC events arrive out of order. **Convergence** is part of the migration contract, not an optional afterthought.

## 8. Coordinating Java, JPA, and Migration Runners Across Versions

### 8.1. Flyway/Liquibase Execute Migrations; They Do Not Know the Full App Contract

Flyway or Liquibase tracks migration history and ordering. That is necessary yet **insufficient** to verify:

- Is App A1 compatible with schema S2?
- Could any v1 writer still insert rows lacking the new column?
- Has data been backfilled for huge tenants?
- Can v1 consumers parse new event payloads?
- If rolling back A3 -> A2, can legacy code still read newly written data?

**Never equate a successful migration run with permission to deploy arbitrary new code.** Schema history is one piece of evidence; version gates and data gates must be verified separately.

### 8.2. Controlled Deployment Sequence

Illustrative pipeline:

```mermaid
sequenceDiagram
    participant CI as Deploy pipeline
    participant DB as PostgreSQL
    participant Old as App A1
    participant New as App A2/A3
    participant Backfill as Backfill worker
    CI->>DB: EXPAND migration S1 -> S2
    DB-->>CI: Migration history + schema check
    CI->>Old: Keep serving on S2
    CI->>New: Roll out A2 reading legacy / dual-writing
    CI->>Old: Drain/stop all A1 writers
    CI->>Backfill: Copy + reconcile data
    Backfill-->>CI: Mismatch count = 0, job stopped
    CI->>New: A3 reads new / dual-writes
    CI->>New: Canary, verify errors and invariants
    CI->>New: A4 new-only once A2 rollback window ends
    CI->>DB: CONTRACT drop legacy when zero consumers remain
```

In Spring Boot applications:

- Letting every pod run Flyway on startup makes pods contend on migration locks, slow startup, or fail on long migrations. Prefer a **pipeline-coordinated migration step** where appropriate; while not mandatory for every setup, DDL ownership must be clear.
- Never let Hibernate `ddl-auto=update` infer and mutate production schemas outside reviewed, rollback-planned migrations. `validate` mode can help catch mapping mismatches at appropriate stages, yet `validate` never proves data compatibility.
- Migrations running `CREATE INDEX CONCURRENTLY` may need non-transactional runner configuration. Exact flags/metadata vary by Flyway/Liquibase version; verify against your deployed tool's docs.
- Never start A3 depending on new columns before S2 is confirmed across every DB/shard A3 can reach.

### 8.3. Checking Schema Version Without Misusing Version Numbers

Migration versions tracked in a history table can drive **pipeline or readiness gates** for app versions requiring S2+.

However, checking `schema_version >= 12` does not prove:

- New columns are properly backfilled;
- Replicas and routers do not point to older schemas;
- All v1 workers have exited;
- Events/DTOs have been upgraded;
- Migrations ran in the right order without missing dependent data;
- Rolling back to the prior Java binary remains safe.

**Schema version is a necessary deployment precondition, not complete proof of a safe migration.**

### 8.4. JPA Entities and Native Queries Fail Differently

A v1 entity:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.util.UUID;

@Entity
@Table(name = "customer")
class CustomerEntityV1 {
    @Id
    UUID id;

    @Column(name = "full_name", nullable = false)
    String fullName;
}
```

If `full_name` is dropped, reading the entity generates SQL still selecting the dropped column and crashes. `@Column(nullable=false)` in the mapping also never substitutes for controlled migrations or historical data validation.

For transitional releases, audit:

- Native SQL, projections, JPQL/HQL, Criteria queries, triggers, and stored procedures;
- Every `INSERT` and `UPDATE`—not only common read paths;
- DBA scripts, reports, and test fixtures referencing column names;
- Entity-to-JSON serialization (avoid exposing persistence entities directly on APIs);
- `equals()`, lifecycle callbacks, optimistic locking (`@Version`), and batch updates if they affect write paths.

**Never enable automatic Hibernate schema updates in production** to "auto-fix mappings" while v1/v2 coexist. The first pod up can alter/drop structures that sibling pods still depend on.

### 8.5. Separating Data Backfills From Short DDL

Pure DDL migrations are quick to deploy. Backfilling tens of millions of rows is a **long-running job**, needing:

- Job IDs, cursors/checkpoints, per-batch status, retry policies;
- Throttling so business transactions are not starved;
- Idempotent updates with guards against overwriting newer writes;
- Pause/resume controls and metrics;
- Final reconciliation signed off by an owner.

Never stuff multi-hour backfills into startup migration transactions blocking all pods. Separating schema prep, app rollout, backfill, and data gates is sound practice at scale.

## 9. Transforming Data While Multiple Writers and Consumers Run Concurrently

### 9.1. Dual-Writing Inside One Database vs. Across Two Systems

Updating two columns in the same `customer` table via one `UPDATE` inside **one PostgreSQL transaction** is locally atomic. Yet writing PostgreSQL plus a search index or external DB:

```text
COMMIT customer in PostgreSQL
HTTP call to search service
Search update fails
```

has zero default atomicity across systems. For read models, use outbox/CDC with idempotency, versioning, and reconciliation; never call two separate writes a "dual-write transaction" just because they sit in one Spring `@Transactional` method.

### 9.2. Versions Prevent Stale Data Overwriting Newer Data

A monotonically increasing `row_version` at the source lets consumers/backfills identify which update is newer. If `CustomerChanged(id, version=8)` arrives before `CustomerChanged(id, version=7)`, projections must **reject version 7** rather than reverting version 8.

However:

- Per-aggregate `version` is not a global cross-table timestamp;
- Do not compare versions across independent shards without a shared ordering domain;
- Events can replay after crashes, so consumers must be idempotent;
- Deletes require tombstones/generations so stale refreshes never resurrect deleted rows;
- Event version and payload schema version are **two distinct concepts**.

When a migration changes a field's meaning, define source of truth, conversion mappings, and recovery paths. Copying by `updated_at` fails when clocks skew or update times differ from commit order.

### 9.3. Event Payload Transition Protocol

Suppose legacy consumers expect:

```json
{
  "eventType": "CustomerRenamed",
  "eventVersion": 1,
  "customerId": "11111111-1111-1111-1111-111111111111",
  "fullName": "An"
}
```

New producers want `displayName`. Do not drop `fullName` while v1 consumers still read it. A transitional phase can send both fields or publish version 2 under a **versioned event contract** that legacy consumers are not forced to parse:

```json
{
  "eventType": "CustomerRenamed",
  "eventVersion": 2,
  "customerId": "11111111-1111-1111-1111-111111111111",
  "fullName": "An",
  "displayName": "An"
}
```

Note that adding fields is safe only if old consumers **ignore unknown fields**, or version routing/adapters translate. Strict schema/deserializer consumers reject unknown fields. **Never assume JSON is automatically backward-compatible.**

If v1 consumers cannot tolerate `eventVersion=2`, keep emitting v1 or run a tested v2 stream/adapter. When replaying months-old events, new consumers must also decode historical payloads or use dedicated migration/replay adapters.

### 9.4. Caches and Replicas May Retain Old Schema Semantics

Even after DB backfill completes, Redis, local caches, search indexes, and materialized views can hold snapshots under the old contract. If v1 and v2 share cache keys/serializers with shifted value meanings, new apps mis-deserialize or confuse versions.

Mitigations:

- Versioned cache key namespaces with clear semantics;
- Schema versions embedded in cached payloads with compatible decoders;
- Coordinated invalidation/rebuilds guarding against cache stampedes;
- TTLs as safety nets **never replacing** version checks;
- Never decide transactional mutations from stale read models.

Switch read paths to new caches/indexes only after verified snapshots exist. Schema changes never justify bypassing read-your-writes contracts or tenant access checks.

## 10. Rollback Scenarios: Rolling Back Code Does Not Roll Back Data

### 10.1. Rollback Forms to Distinguish

| What Needs Reverting? | How? | Limitations |
| --- | --- | --- |
| Turn off new read path only | Controlled feature flag; revert to reading legacy | Safe only while legacy remains fully updated |
| Roll back A3 to A2 | Redeploy transitional app while S2 holds both columns | Unsafe once A4 writes new-only leaving legacy stale |
| Roll back A4 to A3 | Possible if A3 reads new and schema keeps new column | Verify event/cache/transaction differences |
| Roll back schema S2 to S1 | Usually unsuitable while A2/A3 run | Apps needing new column crash; loses new data |
| Roll back schema S3 to S2 | Re-adding dropped column yields empty values, not old contents | Requires reconstructing data and reconciliation if unavoidable |
| Full DB PITR | Restore to pre-change point | Can lose **all valid transactions after target**; requires cross-system reconciliation |

**Prefer rolling back application binaries within compatible schemas**, or rolling forward once data already shifted to the new structure. Running `DROP COLUMN` and "rolling back" with `ADD COLUMN` creates empty columns without restoring lost data.

### 10.2. Feature Flags Do Not Replace Data Contracts

A `readDisplayName=true` flag can enable A3 reads and turn off if canary degrades. Yet flags support rollback only if:

- All allowed writers still keep `full_name` current;
- No new values/enums exist that A2 cannot parse;
- Legacy snapshots/caches/secondary indexes remain accurate;
- Flag updates reach instances consistently per policy without one stale pod behaving dangerously differently;
- Flag controls are permissioned and audited.

Never toss schema variants behind feature flags assuming instant safety; **data compatibility** determines whether rollback works.

### 10.3. "Auto-Rollback on Error" Can Corrupt Data

A pipeline detecting p99 spikes and auto-redeploying v1 after v2 wrote new-format data into the same schema can cause read failures or silent data loss. Pipelines must track the **lowest rollback-compatible app version** per migration phase. Once past the point of no return for A2, lock out older rollbacks and fix forward via A3/A4 compatible with new data.

In finance, inventory, or authorization, reverting data to old points risks duplicate writes, lost transactions, or reopening revoked permissions. Backups are disaster recovery tools, **not safe release undo buttons**.

## 11. Multiple Databases, Shards, and Disaster Recovery Complicate the Matrix

In a single PostgreSQL cluster, A1 and A2 share one primary on S2. Across multiple databases/shards, each shard can sit on a **different schema version** mid-migration.

### 11.1. Never Equate "Migration Ran" With "Every Shard Updated"

Suppose a router directs:

```text
tenant A -> shard-1 (S2)
tenant B -> shard-2 (S1, migration waiting on lock)
tenant C -> shard-3 (S2)
```

Rolling out A2 as soon as shard-1 finishes causes tenant B requests running `UPDATE ... SET display_name = ?` against shard-2 to fail with `42703`. A deploy step marked **green** after one DB succeeds does not guarantee compatibility across all shards.

Define a **minimum schema level** per app version and route only to compliant shards; or wait until **all shards** pass before rollout when apps do not support mixed schemas. With thousands of shards, migrate tenants by cohort while making routers version-aware to keep incompatible writers off older shards.

### 11.2. Replication Lag and Read Replicas

Altering structures on primary and reading replicas introduces replication-type nuances:

- With physical replication, WAL replays in order, yet replicas can lag or long standby queries can cancel due to conflicts.
- With logical replication/CDC, propagating DDL and schema mappings **is not automatically identical** to physical replicas; consumers may need coordinated upgrades.
- Replica-reading apps must not assume S2 is ready solely because primary committed the migration before replication applies it.

When read-your-writes is required, route to primary or check commit positions; never use fixed sleeps as proof replicas caught up on DDL or data.

### 11.3. Backup/Restore Can Revert Schemas to Older Versions

A PITR restore to before `display_name` was added returns to S1. Booting A3/A4 straight onto it fails immediately. DR plans must know:

- Which backup timestamp contains which schema;
- Which Java version can connect safely;
- Which migrations can reapply in order post-restore;
- Whether new data needs rebuilding/backfilling;
- Whether business commits occurring after PITR were reconciled.

**Never blindly run all migrations upon restore** before auditing data and RPO: an older backup can lack externally confirmed transactions. Financial/outbox/cache reconciliation matters just as much as the app starting cleanly.

### 11.4. Privilege and RLS Changes Also Break Old Versions

If a new schema splits `customer_private` and revokes `SELECT` on legacy columns, A1 gets permission denied instead of undefined column. Altering roles, Row-Level Security policies, or views is also an **application-contract migration**.

Urgent security fixes may require **failing closed** immediately upon vulnerability; safety may demand halting old versions instead of preserving compatibility. Execute that explicitly (drain traffic, revoke roles, deploy patch) rather than silently breaking old apps and hoping retries sort it out.

## 12. Testing the App–Schema Matrix Before Rollout

Never test only A3 against S2; test the **actual coexisting version pairs** and data passed between them.

### 12.1. Minimum Test Matrix

| Test | Schema | App/Writers | What to Verify |
| --- | --- | --- | --- |
| V1 reads data | Expanded S2 | A1 | Legacy SQL works; not blocked by new constraints |
| V1 writes/edits | Expanded S2 | A1 | Legacy INSERT/UPDATE succeed within latency bounds |
| V2 writes/edits | S2 | A2 | Both columns updated in **same transaction** |
| V1 & V2 edit same row | S2 | A1 + A2 | Legacy source of truth holds; new reads stay off |
| Backfill interrupted mid-run | S2 | A2 | Resumes idempotently without clobbering new updates |
| V3 reads new | Backfilled S2 | A2 + A3 | Zero nulls/mismatches; canary reads accurately |
| Rollback A3 -> A2 | S2 | A2 | Legacy data stays current; transactions succeed |
| V4 new-only | S2 | A3 + A4 | Zero consumers still need legacy reads |
| Post-contract | S3 | A4 | No SQL/JPA/jobs touch dropped column |
| Restore legacy backup | S1 or S2 | Matching app | DR has clear migration order and reconciliation |

Across multiple tenants/shards, cover representative **data regions and schema versions**. Run all tests under real app DB roles/tenant isolation, never superuser alone.

### 12.2. Contract Testing via JDBC

Post-EXPAND, run an integration test executing v1 SQL against S2:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.util.UUID;
import javax.sql.DataSource;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

// Assumes test fixture provides an S2 schema DataSource and
// a fixed synthetic customer record.
@SpringBootTest
class LegacySchemaCompatibilityTest {
    @Autowired
    private DataSource testDataSource;

    @Test
    void oldReaderMustStillWorkOnExpandedSchema() throws Exception {
        UUID tenantId =
                UUID.fromString("11111111-1111-1111-1111-111111111111");
        UUID customerId =
                UUID.fromString("22222222-2222-2222-2222-222222222222");

        try (Connection connection = testDataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement("""
                     SELECT full_name FROM customer
                     WHERE tenant_id = ? AND id = ?
                     """)) {
            statement.setObject(1, tenantId);
            statement.setObject(2, customerId);
            try (ResultSet rows = statement.executeQuery()) {
                assertEquals(true, rows.next());
                assertEquals("An", rows.getString("full_name"));
            }
        }
    }
}
```

`testDataSource` is injected by Spring Boot's test context; this shows **what behavior to assert**, not a standalone runnable class without S2 setup and fixtures. Real tests use test profiles/Testcontainers with synthetic data, never production DBs. Test more than `SELECT`: execute legacy `INSERT`/`UPDATE` confirming constraints/triggers do not block them.

### 12.3. Testing Races Between Writers and Backfills

Run two independent transactions with barriers/latches:

1. T1 (A2) updates `full_name` and `display_name` for a customer.
2. T2 (backfill) attempts fixing the same row based on mismatch predicates.
3. Exercise varying commit interleavings.
4. Verify both columns converge without losing the newer update.
5. Repeat with network errors, deadlocks, worker restarts, and batch retries.

Avoid `Thread.sleep` hoping to hit races; use deterministic synchronization, real transactions, and explicit assertions. In PostgreSQL, observe locking and isolation across **two connections**, as one connection cannot simulate contention.

### 12.4. Testing Historical Data and Edge Cases

Mandatory cases for schema/type changes:

- Very old and brand-new records, null/empty/Unicode, extreme string lengths;
- Differing currency scales, negatives/limits, rounding/overflow;
- Case/whitespace duplicate identifiers before unique constraints;
- Timestamps across timezones/DST, malformed legacy strings;
- Unknown/retired enum values, in-flight `PENDING` rows;
- Replaying v1 event payloads after v2 consumers go live;
- Caches holding old schema versions read by new app versions;
- Mid-flight transaction failures when dual-writing multiple tables.

A type conversion can succeed on 99% of rows and fail on the last 1%; before enforcing `NOT NULL` or switching readers, report unconvertible rows and agree on business handling.

### 12.5. Testing Deployment and Rollback, Not Just Source Code

Rehearse the full lifecycle:

```text
S1 + A1
 -> EXPAND S2 (A1 keeps serving)
 -> Roll out A2 at 10% traffic
 -> Generate concurrent writes from A1 and A2
 -> Upgrade all writers to A2
 -> Run backfill with pause/restart
 -> Verify mismatch = 0
 -> Canary A3 reading new
 -> Roll back A3 to A2
 -> Roll out A3 again
 -> Close rollback window, deploy A4
 -> Contract S3 only once all old clients exit
```

Collect DB, application, and queue metrics at every step, not just deployment-success banners. On failure, halt at a safe phase; never rush contract drops "to clean up" while anomalies persist.

## 13. Observability and Gates During Schema Evolution

### 13.1. Signals to Watch

| Group | Signal / Metric | Risk |
| --- | --- | --- |
| SQL errors | `42703`, `23502`, `23505`, `23503` counts by operation/version | Incompatible code, new constraints blocking writes |
| Deploy inventory | Pod/worker/job counts by artifact version and active state | Old writers still live |
| Data convergence | Mismatch/null counts per bucket, version conflicts | Incomplete backfill or silent drift |
| Migration | Schema version per shard, DDL lock times, index `VALID`/`INVALID` | Stuck migrations, schema drift across shards |
| Backfill | Rows/s, cursor, retries, batch failures, remaining | Not ready to switch readers |
| PostgreSQL | Lock waits, deadlocks, WAL bytes, replica lag, I/O, transaction age | Migration degrading workload |
| Java | Hikari active/pending, JDBC timeouts, endpoint p95/p99 | Pool starvation or DDL-induced slowdowns |
| Consumers | Outbox backlog, event version errors, DLQ, replay mismatches | Non-HTTP readers/workers incompatible |
| Business | Duplicate orders, balance/stock drift, rejected requests | Valid SQL producing wrong business outcomes |

If SQL errors stay flat while `display_name` diverges from `full_name`, the migration still **failed**. Monitor **visible errors** and **data correctness** simultaneously.

### 13.2. PostgreSQL Investigative Queries

Read operational metadata without logging raw SQL/PII:

```sql
-- Inspect transactions that may hold locks or block DDL.
SELECT
    pid, state, wait_event_type, wait_event,
    now() - xact_start AS transaction_age,
    pg_blocking_pids(pid) AS blockers
FROM pg_stat_activity
WHERE datname = current_database()
  AND backend_type = 'client backend'
ORDER BY xact_start NULLS LAST;
```

During concurrent index creation on supporting PostgreSQL versions:

```sql
SELECT
    pid, command, phase, blocks_done, blocks_total
FROM pg_stat_progress_create_index;
```

On busy or constrained systems, weigh observability overhead and DB privileges rather than dumping raw `pg_stat_activity.query` or bind parameters into alerts. Keep metric labels bounded (`operation`, `version_family`, `outcome`); never tag metrics with per-record emails or IDs.

### 13.3. Sample Deployment Gates

| Gate | PASS Evidence | On FAIL |
| --- | --- | --- |
| G0 — Inventory | All readers/writers, schemas, and rollback owners listed | Do not start breaking DDL |
| G1 — Expand | S2 live across all target shards/endpoints; A1 works | Keep A1, fix migration |
| G2 — Transitional writer | A2 dual-writes cleanly, no error spike, side effects valid | Roll back A2, keep S2 |
| G3 — Drain legacy | Zero A1 writers; old queues/jobs drained or paused | Do not switch readers to new column |
| G4 — Convergence | Backfill PASS, mismatches = 0, constraints/versions verified | Resume backfill, fix races/data |
| G5 — Switch reads | A3 canary reads cleanly, errors/latency within SLO | Disable flag / roll back to A2 while safe |
| G6 — Contract | Zero clients/rollbacks need legacy; migration approved | Keep expanded schema; do not drop |

Every gate needs an owner, timing, tenant/shard scope, SQL/test report, and **stop condition**. Never let a pipeline drop columns automatically right after `kubectl rollout status` or health checks pass; readiness probes verify neither data convergence nor non-HTTP clients.

## 14. Real-World Scenario: Successful Migration Yet 30% Request Failure

### 14.1. Context

System setup:

- PostgreSQL primary, two read replicas;
- Spring Boot v1 running across 10 pods;
- 3 workers consuming `CustomerChanged`, plus a nightly customer import batch;
- HikariCP with long-held connections during requests;
- A Flyway pipeline rolling out 2 pods at a time;
- Dashboards for p95 latency and error rates, lacking per-schema-version breakdown.

The team runs `RENAME COLUMN full_name TO display_name` and then rolls out v2. Initially v2 works and migration reports `Success`. Yet the remaining 8 v1 pods keep querying `SELECT full_name` and fail with `42703`. A v1 worker also fails creating customers; retries kick in, queue backlogs spike, and users see intermittent failures.

### 14.2. Illustrative Timeline

```text
09:00  CI runs ALTER TABLE RENAME ... -> Success.
09:01  2 new v2 pods ready; 8 v1 pods still active.
09:02  V1 SELECT full_name -> SQLSTATE 42703.
09:03  Error rate hits 30%; Hikari pending climbs from retries.
09:05  V1 worker re-queues failing events; broker backlog grows.
09:07  Team considers rolling v2 back to v1 -> even more pods hit missing column.
09:10  Incident commander halts rollout, evaluates compatible recovery.
```

**First mistake:** running breaking DDL while v1 stayed live. **Second mistake:** proposing an app rollback to v1 after the schema already broke compatibility. **Third mistake:** trusting health checks and migration status without checking live traffic/SQL errors.

### 14.3. Safe Incident Response

Appropriate response flow:

1. Halt further rollouts/DDL and throttle unbounded retries to curb load amplification.
2. Inspect actual schema, active app versions, failing SQL paths, and impacted writers.
3. Protect data: avoid flipping column names back and forth once v2 may have written under the new contract.
4. Prefer **rolling forward** quickly to code compatible with the current schema, or introduce a carefully vetted compatibility layer; never assume Flyway's `ROLLBACK` restores the whole system.
5. If reverting the schema is unavoidable, account for new commits, events, caches, permissions, and rollback windows; audited repair may be needed.
6. Once compatible reads/writes recover, audit error rates, outbox/worker backlogs, and retried requests.
7. Fix the pipeline: enforce A1-on-S2 checks and old-writer drain gates before contract changes.

No single "firefighting command" fits every incident. Re-running `ALTER TABLE ... RENAME` backward helps v1 while immediately breaking v2. If both handle writes, oscillating schema names spreads corruption. Pick one **explicit forward transition contract**, align traffic/workers, and act on live state.

### 14.4. Right Sequence for the Next Release

Instead of direct `RENAME`:

```text
R0. Inventory A1, batches, workers, reporting; build compatibility matrix.
R1. Add nullable display_name, keep full_name -> S2.
R2. Canary A2: read full_name, dual-write full_name/display_name.
R3. Roll out A2 everywhere; drain A1 including jobs and consumers.
R4. Backfill in batches; prove mismatch=0.
R5. New CHECK/validation; canary A3 reading display_name.
R6. Keep dual-writing through rollback window; monitor data drift.
R7. Roll out A4 new-only; close A2 rollback eligibility.
R8. Once zero legacy dependencies remain, DROP full_name in a separate release.
```

This avoids prolonged full-system downtime when steps are supported properly, yet **never promises absolute zero downtime**: DDL locks, disconnects, backfill load, and failures still demand testing.

## 15. Anti-Patterns and How to Spot Them in Code Reviews

| Anti-Pattern | PR / Runbook Signal | How to Fix |
| --- | --- | --- |
| **Immediate rename/drop** | `ALTER TABLE ... RENAME/DROP` in same release as new mapping | Add new, transition, backfill, contract later |
| **Unowned startup migrations** | Every pod runs long DDL on boot | Coordinated pipeline owner/lock, schema-level readiness |
| **Premature `NOT NULL`** | Required column added while old writers omit it | Nullable first, update writers, backfill, validate |
| **One-shot backfill with live old writers** | No drain/fencing gate | Reliable sync or delay switching reads |
| **Dual-write across two transactions** | `UPDATE old`, commit, then `UPDATE new` | Single transaction/SQL, idempotency as needed |
| **Permanent silent fallback** | `COALESCE(new, old)` without deadline/metrics | Convergence gate, mismatch metrics, retire fallback |
| **Semantics-altering default** | New `DEFAULT` assumed "non-breaking" | Compare semantics and rows created by old writers |
| **New enum without compatible readers** | Producer writes new state before consumers deploy | Reader tolerance / versioned contract first |
| **Lock-blind DDL** | No timeouts, load measurements, or retry plans | Measure locks/WAL, batch, concurrent indexes when suitable |
| **Schema version as data gate** | "Flyway passed, flip v3 on" | Data reconciliation, verify old writers gone, metrics |
| **Blind code rollback despite data changes** | Rolling back to v1 post-contract | Track lowest rollback-compatible version |
| **Forgetting workers/BI/CDC** | Checking HTTP pods only | Inventory all clients, replays, and long jobs |
| **Dropping before backup/DR readiness** | Untested restores with new schema/versions | DR drills, rehearsals, roll-forward plans |
| **Logging raw SQL/PII for migration debug** | Full production Hibernate bind TRACE enabled | Log error codes/operations, fingerprints, query metrics |

### How to Review a High-Risk Migration

Before approving the PR, require the author to answer **with evidence or test scenarios**:

- What is the lowest application version still allowed against the new schema?
- Which Java versions deploy **before and after** each DDL?
- Which v1 writes will keep occurring during rollout?
- Which legacy rows might remain unbackfilled, and how are they identified?
- Do any events, caches, consumers, or reports use the old field/enum?
- What happens if a pod dies mid-backfill or commits after a client timeout?
- Which app version can we roll back to **after v2 writes new data**?
- When does the legacy column drop, who signs the gate, and based on which metrics?

If the author answers only "the migration ran fine on my laptop", there is nowhere near enough evidence to call it safe in multi-version production.

## 16. Practice Exercises and Self-Check Questions

**Question 1 — Column rename.** PostgreSQL ran `ALTER TABLE customer RENAME COLUMN full_name TO display_name` cleanly during a rolling deployment, yet 20% of v1 requests fail with `42703`. Why did a successful schema migration cause errors? How do you prevent it?

**Question 2 — Nullable first or `NOT NULL` first?** You want to add `currency_code` to `purchase_order` with historical rows while some old writers omit it. Should you immediately add `currency_code TEXT NOT NULL`? Give the alternative sequence.

**Question 3 — V1 and V2 both writing.** A1 writes only `full_name`; A2 writes `full_name` and `display_name`. Backfill runs while A1 stays live. Why must A3 not read `display_name` yet?

**Question 4 — Interrupted backfill.** After processing 30% of the table, the backfill worker crashes and restarts. What properties prevent corrupting data or starting over from zero?

**Question 5 — Safe dual-write.** Two columns in the same table update via **two SQL statements in two separate transactions**. Is that atomic? How do you fix it?

**Question 6 — Unique index.** A team wants to add a unique index while duplicates exist and old writers can still generate new ones. Where can it fail? Does `CREATE INDEX CONCURRENTLY` fix it automatically?

**Question 7 — `NOT VALID`.** PostgreSQL offers `CHECK ... NOT VALID`. If added before v1 stops inserting without the new column, can v1 still write safely? Explain `NOT VALID`.

**Question 8 — New enum.** The DB column stays unchanged, yet v2 starts writing `ON_HOLD`. V1 uses `OrderState.valueOf(raw)` with only `CREATED/PAID/CANCELLED`. What fails? How should rollout order change?

**Question 9 — Feature flags.** A3 starts reading `display_name`. Later A4 switches to new-only writes, leaving `full_name` stale on some rows. Can you safely toggle the flag back to A2 reading legacy without checking?

**Question 10 — Multi-shard system.** S2 applied on 7 of 10 shards. A2 requiring the new column rolls out to 100% of JVMs. What happens to tenants on the three unmigrated shards? What gate is needed?

**Question 11 — Changing currency units.** v1 stores `NUMERIC` major units; v2 uses `BIGINT` minor units. Why is `CAST numeric AS bigint` insufficient? What must be verified?

**Question 12 — Legacy consumers.** Producer v2 sends JSON events adding `displayName`, while consumer v1 uses a strict decoder. Is adding a field always backward-compatible?

**Question 13 — Migration tooling.** Flyway reports migration 15 succeeded, yet A3 reads nulls in `display_name`. Did the tool fail, or what evidence did the process miss?

**Question 14 — Data recovery.** App A4 uses only the new column, while DR restores a backup taken before `ADD COLUMN`. Is booting A4 right after PostgreSQL starts safe? What must be prepared?

**Question 15 — Locks.** DDL on a large table took 200 ms idle, yet production p99 spikes when the migration waits behind a long transaction. What should you observe, and how does `lock_timeout` help?

**Question 16 — New constraint and old data.** Before adding an FK, many historical `order_item` rows lacked valid order headers. Can you add the FK `NOT VALID` and treat the system as fully protected?

**Question 17 — Valid SQL, wrong data.** A migration flips `DEFAULT active` from false to true. V1 writers omit `active`. Why can this cause a business incident even though every API returns 200?

**Question 18 — Contract.** A4 API pods are at 100%, yet a monthly first-of-month batch still uses `full_name`. Can you drop the old column immediately? Which client sources must you check?

### Answer Hints

1. **DDL verifies only schema**, not that all v1 instances stopped using the column. Use expand/migrate/switch/contract, keeping legacy until old writers/readers drain and pass checks.
2. Never add `NOT NULL` before old writers supply values. Add nullable, upgrade writers, backfill from business sources, verify, validate constraints, then tighten when safe.
3. A1 can update `full_name` after backfill, leaving `display_name` stale. Switch only after A1 exits or reliable legacy->new sync and reconciliation pass.
4. Small batches, idempotency, checkpoints/cursors, retry/backoff, lost-update guards, final verification, and segment-level re-runnability.
5. **No.** Two transactions leave a partial-commit window. Within the same PostgreSQL DB, use one `UPDATE` setting both columns or one transaction wrapping both statements.
6. Pre-existing or newly added duplicates can fail unique index builds, even leaving `INVALID` indexes. `CONCURRENTLY` mainly lowers blocking per PostgreSQL mechanics; **it neither resolves duplicate data** nor removes the need to fix writers.
7. Not safely. `NOT VALID` defers scanning existing rows only; the constraint still enforces on new inserts/updates, which can block v1 writers.
8. V1 can throw `IllegalArgumentException` or mapper errors on unknown states. Deploy readers tolerant of new enums/events before producers emit them.
9. **No.** Once A4 writes new-only, legacy drifts stale and A2 reads outdated values. Roll back only to versions reading new, or sync/repair and verify first.
10. A2 hits `42703` on the three S1 shards. Gate per shard/tenant schema version or ensure all shards reach S2 before rolling out.
11. Scales/currencies/rounding differ, and casting truncates decimals. Add a new field, convert per currency rules, dual-write, reconcile, and test overflow and rollbacks.
12. **Not necessarily.** Strict decoders reject unknown fields or bumped `eventVersion`. Run contract tests with old consumers or use version routing/adapters.
13. The tool did its job. Missing steps are backfill, draining old writers, and data reconciliation gates; schema version alone never proves non-null data.
14. **No.** The schema lacks the field. Maintain app–backup compatibility, versioned migration/recovery plans, backfills, and commit/RPO reconciliation before opening traffic.
15. Watch `pg_stat_activity`, lock waits, transaction age, p95/p99, WAL/IO, and migration phases. `lock_timeout` bounds lock wait time yet does not remove the need for safe DDL design.
16. Not yet. Legacy rows remain invalid until cleaned and `VALIDATE CONSTRAINT` succeeds; new writers enforce FK immediately upon addition.
17. Defaults apply to `INSERT`s omitting the column; old writers create unintended active rows. Inspect data semantics, not just SQL success.
18. **No.** The batch is still a legacy client. Audit HTTP, workers, crons, BI, CDC, reports, scripts, DR/rollback, and drop only once zero dependencies remain.

## 17. Checklist for Reviewing Schema Migrations in Multi-Version Systems

- [ ] Define both old and new **application/data contracts**, not just the DDL text.
- [ ] Inventory every HTTP pod, worker, scheduler, batch, consumer, BI tool, script, and offline client that could run old versions.
- [ ] Map the app–schema matrix across rollouts, canaries, rollbacks, shards/regions, and DR.
- [ ] Enforce explicit ordering: **expand first, transition writers/readers, reconcile data, contract later**.
- [ ] Never rename/drop legacy fields while any client or rollback path needs them.
- [ ] Never add new `NOT NULL`/FK/unique constraints before old writers and historical data satisfy invariants.
- [ ] For new fields, distinguish business-accurate defaults from defaults merely making SQL run.
- [ ] Separate structural compatibility from data semantics: currencies, timestamps, enums, tenant scopes, statuses, permissions.
- [ ] Dual-write coexisting DB columns inside one transaction; across systems, use appropriate outbox/CDC/reconciliation.
- [ ] Define the source of truth per phase and guard against backfills/stale CDC overwriting newer updates.
- [ ] Backfill in batches with idempotent retries, checkpoints, throttling, mismatch tracking, and final convergence checks.
- [ ] Run `CREATE INDEX CONCURRENTLY` outside transactions where PostgreSQL requires; plan handling for `INVALID` indexes and duplicates.
- [ ] Check locks, WAL, I/O, replica lag, p95/p99, and pools while running DDL/backfills under representative load.
- [ ] Never let ORMs auto-alter production schemas outside reviewed/owned migration pipelines.
- [ ] Test v1 on new schema, v2 on matching schema, mixed writers, rollbacks, restores, and legacy events.
- [ ] Check security: DB roles, `GRANT`/RLS, tenant isolation, and ensuring logs/traces leak zero data.
- [ ] Track the **lowest rollback-compatible app version** after each phase; never blindly roll back after schema/data diverged.
- [ ] Verify schema versions across all shards/replicas/regions before routing new app versions.
- [ ] Never treat `migration success` or HTTP readiness as substitutes for data convergence/invariant/business checks.
- [ ] Establish gates G0–G6 with owners, evidence, stop conditions, and roll-forward/repair plans.
- [ ] Keep contract migrations as separate releases after rollback windows close and old consumers exit.
- [ ] Produce a post-rollout report: versions, errors, remaining drift, durations, impact, and cleanup items.

**Remember:** Database schemas do not evolve in a world with only one application binary. In Java rolling/canary deployments or environments with workers, consumers, reports, and DR, multiple versions concurrently read and write one PostgreSQL schema. **The biggest design pitfall is treating a successful SQL migration as proof of application compatibility and data correctness.** Preserve legacy contracts long enough, transition through expand–sync–verify–contract phases, and drop compatibility only once backed by evidence that no version still depends on it.
