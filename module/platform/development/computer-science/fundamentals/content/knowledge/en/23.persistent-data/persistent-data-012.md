# Schema Evolution, Data Compatibility, and Safe Data Migrations

> **Chapter:** Persistent Data  
> **Module:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting concepts to programs, operating systems, networks, databases, and real-world problems.

An application already stores millions of customer records in a `users.display_name` column. The engineering team wants to rename it to `users.public_name` to match domain terminology. One seemingly simple approach is:

~~~sql
ALTER TABLE users RENAME COLUMN display_name TO public_name;
~~~

During deployment, however, **server A may already run new code** while **server B still runs old code**. Server B querying `display_name` fails immediately once the column is renamed. An un-upgraded queue worker might write under the old field name; a read replica or exported dataset might still reflect the older shape. **A syntactically successful schema change does not mean the application keeps working properly.**

A cautious approach moves through phases: **expand the schema → update application versions to tolerate multiple versions → migrate and verify data → switch read/write paths → contract the schema only once nothing depends on the old version**. In engineering practice, common terms are *schema evolution*, *backward/forward compatibility*, *database migration*, *backfill*, and *expand–migrate–contract*.

**Learning Objectives**

After this lesson, learners can:

- Distinguish **physical schema, logical schema, application contracts**, and stored data state.
- Explain **backward compatibility, forward compatibility, and compatibility across overlapping running versions**.
- Classify changes as typically safe, conditional, or breaking.
- Plan **expand–migrate–contract** workflows for renames, new columns, type changes, constraints, and table splits.
- Design **batched backfills, crash resumption, concurrent-write handling, and idempotency**.
- State boundaries around DDL/DML transactions, locks, MVCC, replication lag, and backups.
- Understand why **rollback** cannot automatically undo newly written data; distinguish code rollback, schema rollback, and roll-forward.
- Apply similar principles to **APIs, file formats, events, message queues, caches, search indexes, and distributed systems**.
- Specify tests, telemetry, and **go/no-go** criteria before dropping legacy fields.

## 1. What Is a Schema and Why Must Changes Be Managed?

A **schema** describes the structure and constraints of data. In relational databases, schemas typically comprise **tables, columns, types, keys, indexes, constraints, and relationships**. In JSON files or messages, a schema specifies **field names, types, required properties, defaults, and compatibility rules**.

Example table schema:

~~~sql
CREATE TABLE users (
    id           BIGINT PRIMARY KEY,
    display_name TEXT NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL
);
~~~

This is a **PostgreSQL** example because it uses `TIMESTAMPTZ`, not SQL guaranteed to execute verbatim on every DBMS. The lesson does not require running snippets against a live database; treat them as examples for reasoning.

One row:

~~~text
id = 101
display_name = "Minh"
created_at = 2026-01-15T03:00:00Z
~~~

Schemas also carry **business meaning**: can `display_name` be an empty string, does changing a name emit an event, must names be unique? Many critical rules **are not captured completely** by `TEXT` and `NOT NULL`.

### 1.1. Layers of Data Contracts

| Layer | Examples | Dependents |
| --- | --- | --- |
| **Physical / storage** | Column types, indexes, partitions, on-disk encoding | Database engine, backup/replication |
| **Logical** | User has an ID and a display name | Applications, business rules |
| **API / message** | JSON field `displayName` | Clients, consumers, external partners |
| **Historical events** | Event `UserCreated` version 1 | Event processors and replay jobs |
| **Derived / caches** | Search indexes, data warehouses, Redis keys | Workers, reports, cache services |

Changing one column can ripple across **multiple layers at once**. The gap between "DDL migration finished" and "system fully migrated" lives in these **still-active contracts**.

### 1.2. Persistent Data Outlives Any Single Deployment

An application deployment lasts days or weeks; database records, backups, event logs, and exports can persist for years. Data written by **older software** must remain readable/interpretable by **newer software**, or undergo controlled migration.

~~~text
App v1 --writes--> Format v1 data
App v2 --reads---> ? Understands v1 data?
App v3 --reads---> ? Understands historical records?
~~~

That is why schema evolution is more than code edits: it manages **continuity of data meaning across time**.

## 2. "Structural Change" and "Semantic Change" Are Different

A change might be:

- **Adding a column:** `users.locale`.
- **Renaming a column:** `display_name` → `public_name`.
- **Changing a type:** `price` from `FLOAT` to integer minor currency units.
- **Tightening a constraint:** requiring non-null `email`.
- **Splitting a table:** moving shipping addresses out of `users` into `shipping_addresses`.
- **Merging tables:** unifying two account types.
- **Changing semantics:** `amount` used to mean USD, and now depends on each row's `currency`.

Renaming looks purely syntactic yet **breaks legacy queries**. Changing semantics while keeping the same name and type is even riskier: legacy code **runs without errors yet computes wrong answers**.

### 2.1. Dangerous Example: Currency Units

~~~text
v1: amount = 1000 means 1000 VND.
v2: amount = 1000 means 1000 cents of another currency.
~~~

Without an explicit **currency/unit/version**, historical rows are misinterpreted silently without any DB error. This is a **semantic compatibility** failure that `ALTER COLUMN TYPE` alone cannot fix.

### 2.2. `NULL` Does Not Mean Just One Kind of "Missing"

Suppose you add `birth_date DATE NULL`. A row carrying `NULL` could mean:

- Birth date unknown.
- User has not entered it yet.
- Withheld due to privacy rules.
- Pending backfill.
- Not applicable to that entity type.

Collapsing all cases into one `NULL` prevents new logic from telling them apart. Clarify the **semantics of missing values** before imposing `NOT NULL` or assigning defaults.

### 2.3. Business Invariants

For example:

\[
\text{remainingStock} \ge 0,
\qquad
\text{paidAmount} \ge 0,
\qquad
\text{userID is unique}.
\]

Data migrations must preserve relevant invariants. Matching **before-and-after row counts** alone does not prove money totals, ownership, or foreign-key links stayed intact.

## 3. Why Live Schema Changes Differ from Editing Files Offline

Suppose 100 instances are running:

~~~text
         Rolling Deploy
               |
     +---------+---------+
     |                   |
App v1 (70 instances)  App v2 (30 instances)
     |                   |
     +---------+---------+
               |
        Shared Database
~~~

For a window, **both v1 and v2 run concurrently**. Furthermore:

- Scheduled batch jobs run older code.
- Consumers process yesterday's queued events.
- Mobile clients lag behind on upgrades.
- Reporting scripts execute direct SQL queries.
- Caches and backups retain old representations.

### 3.1. Version Skew

**Version skew** occurs when active components run **incompatible versions simultaneously**. Zero-downtime deployments must verify **every version combination that can coexist** during rollout—not merely "v1 against DB v1" and "v2 against DB v2."

### 3.2. An Atomic DB Migration Can Still Break the System

A database may commit DDL atomically with consistent metadata. Yet if legacy instances still query the dropped column, requests fail **the instant DDL commits**. **Intra-DB** atomicity never guarantees **inter-version application** compatibility.

### 3.3. Define the *Scope of Safety*

A migration earns the label "safe" only after answering:

1. Which apps and consumers remain active during migration?
2. How much downtime is acceptable, or is a maintenance window permitted?
3. How many rows/bytes exist, and what is the write rate?
4. Do replicas, read-only queries, CDC, warehouses, or backups depend on it?
5. Can we **roll back application code** after new-format writes begin?
6. Who verifies **business correctness** beyond error-free DDL execution?

## 4. Backward, Forward, and Full Compatibility

"Backward" and "forward" are easily swapped unless **reader vs. writer perspective** is explicit. In this lesson, we use clear conventions:

- **Backward compatibility:** **newer reader/software** reads data produced by **older writer/software**.
- **Forward compatibility:** **older reader/software** reads data produced by **newer writer/software** within stated rules.
- **Full compatibility:** satisfies both directions across the relevant version window.

~~~text
Backward:
    Writer v1 --> Data v1 --> Reader v2 [OK]

Forward:
    Writer v2 --> Data v2 --> Reader v1 [OK]
~~~

**Note:** schema registries and teams sometimes invert reader/writer framing or distinguish transitive vs. direct checks. Always verify a tool's exact definition rather than guessing from a "BACKWARD" label.

### 4.1. Compatibility Matrix

| Producer | Consumer | Verification Question |
| --- | --- | --- |
| v1 | v1 | Legacy contract internally consistent? |
| v1 | v2 | **Backward:** does new consumer parse old data? |
| v2 | v1 | **Forward:** does old consumer parse new data? |
| v2 | v2 | New contract internally consistent? |

During rolling upgrades, both **v1→v2** and **v2→v1** arise when producers and consumers upgrade at different times. Verify real pairs rather than assuming all four hold automatically.

### 4.2. Encountering New Fields: Ignore or Fail?

Old payload:

~~~json
{"id": 42, "name": "Lan"}
~~~

New payload:

~~~json
{"id": 42, "name": "Lan", "locale": "vi"}
~~~

Older consumers are **forward-compatible only** if their contract instructs decoders to **ignore unknown fields** and keep old fields meaningful. If old decoders **reject unknown fields strictly**, adding `locale` breaks them. **JSON itself does not force applications to ignore unknown fields.**

### 4.3. Required Fields and Defaults

If schema v2 requires `country: string` missing from old records, newer readers need an explicit **default or conversion rule**. Yet setting `country = "VN"` on every historical row is wrong for multi-country data.

"Has a technical default" does not mean "has a valid business default."

### 4.4. Conditional Type Widening

Widening 32-bit integers to 64-bit lets new readers handle old values safely, yet older readers parsing values **exceeding 32-bit limits** fail. Likewise:

- Changing numbers to strings breaks strict numeric parsers.
- Switching timestamps from seconds to milliseconds under the same name corrupts units.
- Converting `FLOAT` to `DECIMAL` requires clear rounding rules and auditing historical values.

**Compatibility depends on actual values, wire decoders, and domain meaning**—not merely whether "the new type is wider."

## 5. Risk Classification of Common Changes

| Change | Typical Risk | Risk Mitigation Conditions |
| --- | --- | --- |
| Add nullable column unused by apps yet | Usually low compatibility risk | Verify DB engine/version DDL locking/metadata behavior |
| Add optional message field | Can be low | Old consumers ignore unknown fields per schema |
| Add column with default | Varies by DB/version/size | Check whether table scan/rewrite or lock occurs |
| Add `NOT NULL` | Fails if legacy rows hold `NULL` | Backfill + verify + validate constraint |
| Rename column | Breaks older code | Expand–contract or contracted view/alias |
| Drop column | Breaks active readers/writers | Prove zero dependencies remain |
| Change column type | Data loss / long locks | Conversion checks, shadow column, backfill |
| Change primary key | High FK and external risk | ID mapping, dual IDs, relation migration |
| Split / merge tables | Performance and consistency risk | Overlapping dual state, relation verification |
| Change field meaning keeping name | Silent corruption risk | Version/rename, transform, and reconcile |
| Change message format | Breaks offline/lagging consumers | Versioning, compatibility tests, replay |
| Add index | Heavy I/O and locks | Use online/concurrent index creation where supported |

Never assume "`ALTER ADD COLUMN` is always free"; some engines handle metadata-only adds in certain versions while other edits **scan/rewrite tables or acquire exclusive locks**. Verify **engine, version, change kind, isolation, and traffic load**.

## 6. Running Example: Renaming `display_name` to `public_name`

Assume PostgreSQL table:

~~~sql
CREATE TABLE users (
    id           BIGINT PRIMARY KEY,
    display_name TEXT NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL
);
~~~

Rules:

1. `display_name` starts as the **authoritative source**.
2. Existing data always holds non-`NULL` valid names per prior contract.
3. Multiple app versions run concurrently.
4. We want to migrate to `public_name` **without dropping any concurrent rename**.

### 6.1. Do Not Rename Directly In-Place

~~~sql
ALTER TABLE users
    RENAME COLUMN display_name TO public_name;
~~~

Right after this command, legacy apps running `SELECT display_name FROM users` fail immediately. Transactional DDL does not teach legacy app binaries the new column name.

### 6.2. Transitional Phase Design

~~~text
Phase A: DB has display_name
         App v1 reads/writes display_name

Phase B: DB has display_name and public_name
         Bridge app reads/writes per contract

Phase C: Both columns reconciled
         New app reads/writes public_name; legacy paths drain out

Phase D: Zero legacy consumers remain
         Drop display_name once criteria pass
~~~

The hard part is not **rename syntax**, but **knowing when the new column becomes authoritative** amidst concurrent writes.

## 7. The Expand–Migrate–Contract Pattern

This is an overlapping rollout strategy, not three fixed SQL statements:

1. **Expand:** extend structure so **both old and new code** have valid targets.
2. **Migrate:** backfill/convert data and shift behavior while verifying parity.
3. **Contract:** remove old structures **only after zero dependencies remain**.

~~~text
Time ------------------------------------------------------->

DB:    [old column] [old + new column] [old + new] [new only]
App:   [v1 only]    [v1 + bridge v2]   [v2 only]   [v3]
Read:  [old]        [old while mixed]  [new]       [new]
Write: [old]        [old / both]       [both/new]  [new]
                         ^                 ^           ^
                      expand            validate     contract
~~~

**Important:** this timeline is *conditional*. If `App v1` still writes **only the old column**, letting `App v2` read **preferring the new column** before synchronization completes exposes **stale new-column values**. Never apply "read-new-first dual reads" blindly.

### 7.1. Three Coupled Migration Tracks

- **Schema migration:** modifying structures, constraints, and indexes.
- **Data migration / backfill:** transforming/copying stored historical data.
- **Application migration:** shifting code, read/write paths, APIs, and consumers.

These require **coordinated sequencing**. Rarely does a single DDL/DML script handle all three safely.

### 7.2. Rollouts Separate from Rollbacks

A rollout may support **rolling back to App v1** during Phase B, yet stop supporting v1 once contracted. Define the **rollback window** upfront: which fields and invariants must stay intact so older binaries still work?

### 7.3. Decision Gates

Every step specifies:

- **Preconditions:** current schema, app versions, and data state?
- **Action:** DDL, deploy, backfill, feature-flag flip, or drop.
- **Postconditions:** metrics, SQL reconciliation, and old/new app health.
- **Failure plan:** pause, retry, code rollback, or roll-forward.

Never drop legacy data solely because "the new deploy turned green."

## 8. Expand Step: Adding Structures Without Breaking Old Code

In PostgreSQL:

~~~sql
ALTER TABLE users
    ADD COLUMN public_name TEXT;
~~~

State now looks like:

~~~text
users:
id | display_name | public_name
---+--------------+------------
 1 | Minh         | NULL
 2 | Lan          | NULL
~~~

App v1 still sees `display_name`; legacy rows hold `NULL` in `public_name`. Adding a nullable column is typically **name-compatible**, though DDL can still take metadata locks—verify against engine locks and load.

### 8.1. Bridge Application Rules

While **v1 writers remain active**, keep one clear authoritative source. A clean rule set:

- **Until all v1 writers stop:** `display_name` remains authoritative for reads.
- **App v2 writes:** update **both columns in the same transaction**.
- **Backfill:** copy old column into new column without clobbering newer edits.
- **After v1 writers drain:** run **final reconciliation** verifying parity before switching reads.

This avoids returning stale `public_name` values while v1 still updates `display_name` alone.

### 8.2. Writing Both Columns in One SQL Statement

~~~sql
UPDATE users
SET display_name = 'Ngoc',
    public_name  = 'Ngoc'
WHERE id = 101;
~~~

Updating both inside one SQL statement in a PostgreSQL transaction keeps them atomic per DB isolation, far safer than **two separate non-transactional updates**. Still verify **concurrency conditions** and versioning when concurrent writers update the same row.

### 8.3. Avoid Bundling Semantic Changes Unless Unavoidable

If `public_name` also normalizes Unicode, strips accents, or concatenates fields, that introduces a **semantic transform**. Separate **column renaming** from **value normalization**, or establish crystal-clear reconciliation formulas so bugs do not blur together.

### 8.4. Reading the Old Column During Mixed Writers

~~~python
def render_profile(row: dict) -> str:
    # While legacy v1 writers still exist, display_name stays authoritative.
    return row["display_name"]
~~~

This illustrates field-selection policy. Ahead of reader cutover, you can run **shadow comparisons** between `display_name` and `public_name` to monitor divergence without serving unverified new values to users.

## 9. Backfill: Migrating Historical Data in Batches

**Backfilling** populates or transforms existing stored rows to conform to the new schema. Small tables may update in one guarded statement; multi-hundred-million-row tables updated in one transaction risk **long locks, write amplification, huge WAL logs, replication lag, and painful crash recovery**.

### 9.1. A Naive Copy Statement

~~~sql
UPDATE users
SET public_name = display_name
WHERE public_name IS NULL;
~~~

This is **rarely sufficient** in production: on huge tables it hits resource limits; if anything wrote an outdated non-`NULL` `public_name` conflicting with `display_name`, skipping non-null rows leaves **silent divergence**. Know the authoritative source and concurrency profile.

### 9.2. Keeping the Source Authoritative During Batches

With `display_name` authoritative until cutover, a PostgreSQL batched update pattern:

~~~sql
BEGIN;

WITH batch AS (
    SELECT id
    FROM users
    WHERE public_name IS DISTINCT FROM display_name
    ORDER BY id
    LIMIT 500
    FOR UPDATE SKIP LOCKED
)
UPDATE users AS u
SET public_name = u.display_name
FROM batch
WHERE u.id = batch.id
RETURNING u.id;

COMMIT;
~~~

Key points:

- `IS DISTINCT FROM` handles **`NULL`-aware comparison**, unlike `<>` which evaluates to `UNKNOWN` on `NULL`s.
- `LIMIT 500` caps batch footprint per transaction.
- `FOR UPDATE SKIP LOCKED` **skips rows currently locked** by live app writers instead of blocking the entire batch.
- `RETURNING` reports rows actually updated.
- Loop **across separate transactions** until scanning and reconciling complete.

This snippet targets PostgreSQL under matching schema assumptions—it is **not universally portable SQL**. Before running in production, inspect supporting indexes, locks, telemetry, and load limits.

### 9.3. Nuances of `SKIP LOCKED` and Completion Criteria

Receiving **0 rows** from one `SKIP LOCKED` batch does not guarantee full table parity: remaining mismatched rows might simply be **temporarily locked**. Conclude completion only via a **final verification scan** after legacy writers drain, confirming zero mismatches.

### 9.4. Legacy Writers Can Reintroduce Drift

~~~text
T1 Backfill: public_name <- "Minh"
T2 App v1:   display_name <- "Minh Anh" (does not update public_name)

Result:      display_name="Minh Anh", public_name="Minh"
~~~

Therefore, running backfill once is insufficient while v1 writers remain live. Sequence steps as:

1. Keep reads on the old column while v1 writers exist.
2. Upgrade all writers to dual-write or a unified protocol.
3. Drain and confirm zero v1 writers/queues remain.
4. **Reconcile** all lingering mismatches afterward.
5. Flip reads to `public_name` only once parity is verified.

### 9.5. Concurrent Backfill Alongside New Bridge Writers

When v2 writers update **both columns atomically**, `UPDATE ... SET public_name = display_name` under row locking preserves row consistency as long as all writers follow the contract. If rogue writers update only the new column or transforms differ, add explicit **version checks / CAS / conflict resolution**.

Never assume arbitrary concurrent backfills are safe without analyzing **locking, write domains, and transform laws**.

### 9.6. Throttling, Pausing, and Resuming

Production backfills must support:

- Bounded batch sizes.
- Tracking batch timing, rows/sec, and WAL growth.
- Pausing automatically when DB latency or replication lag spikes.
- Resuming after crashes **without double-counting or dropping rows**.
- Checkpointing or safely re-verifying target state.

Maximizing raw backfill speed is the wrong goal if it degrades live customer traffic.

## 10. Backfills Must Be Idempotent, Stateful, and Verifiable

An **idempotent** operation produces the same observable final state when executed multiple times as when executed once, under stated preconditions.

### 10.1. Idempotent Example

~~~sql
UPDATE users
SET public_name = display_name
WHERE public_name IS DISTINCT FROM display_name;
~~~

While `display_name` remains stable, repeating this once synced changes nothing further. Note it still scans/costs resources and may fire **triggers or audit hooks** when rows actually update—verify **system-wide idempotency**, not just column values.

### 10.2. Non-Idempotent Anti-Example

~~~sql
UPDATE users
SET login_count = login_count + 1;
~~~

Re-running adds `1` again per pass! Applying unkeyed "+1" mutations during migrations invites **double application**. Accumulating from historical events requires **processed-event tracking, unique keys, or safe replay protocols**.

### 10.3. Mid-Run Crashes and Resumption

Suppose a runner runs 100 batches and crashes after batch 67. Committed batches persist in the DB per durability rules; on restart, the runner must inspect **durable progress**, never relying on a volatile RAM counter.

Store durable **checkpoints** paired with **keyset pagination**. Watch the gap:

- Writing the checkpoint **before** batch commit risks skipping rows.
- Writing the checkpoint **after** batch commit in a second transaction risks replaying that batch if a crash hits in between.
- Therefore, either commit checkpoint and data update **atomically in one transaction**, or ensure migration logic is **idempotent on retry**.

### 10.4. Keyset Pagination

With an ordered primary key:

~~~sql
SELECT id, display_name
FROM users
WHERE id > :last_processed_id
ORDER BY id
LIMIT 500;
~~~

This is an **illustrative parameterized query**, not a literal script. Analyze concurrency effects on keyset scans:

- If a v1 writer updates `id < last_processed_id` after the scan passed it, a single forward keyset pass **misses that late edit**.
- Newly inserted IDs above the cursor may or may not be seen depending on scan bounds.
- Non-monotonic or mutable IDs break simple keyset checkpoints.

Always follow keyset scans with **final invariant reconciliation**, rather than stopping at "cursor reached max ID."

### 10.5. Monitoring Beyond Row Counts

Track metrics like:

~~~text
backfill_rows_processed_total
backfill_rows_mismatched
backfill_batch_duration_ms
backfill_retries_total
database_replica_lag_seconds
database_lock_wait_ms
backfill_error_categories
~~~

Seeing "10 million rows processed" proves **nothing** about parity if legacy writers continued mutating old values behind the scan. **Post-drain mismatch counts** matter far more than rows touched.

## 11. Switching Readers and Writers to the New Column

After expand and backfill, govern behavior shifts with **app versions or feature flags** backed by clear gates.

### 11.1. The Bridge Phase

~~~text
App v1:
  READ  display_name
  WRITE display_name

App v2 (bridge):
  READ  display_name
  WRITE display_name + public_name (in same transaction)
~~~

While any App v1 runs, `public_name` cannot be trusted as 100% fresh because v1 updates only `display_name`. Keeping **reads on the old column** protects freshness during mixed deployments.

### 11.2. Draining Legacy Writers

Before advancing:

- Confirm every API server, background worker, cron script, consumer, and ad-hoc tool upgraded or stopped legacy writes.
- Wait out **long-running connections/transactions** running old logic.
- Ensure stale queued jobs cannot replay single-column legacy writes.
- Audit queries touching the legacy column where telemetry exists.

Never assume a green deploy dashboard means **every writer process stopped touching the old column**.

### 11.3. Reconciling Against the Authoritative Source

Once all v1 writers are gone and all active writers sync both columns:

~~~sql
SELECT count(*) AS mismatched
FROM users
WHERE public_name IS DISTINCT FROM display_name;
~~~

If mismatches exist, backfill/reconcile remaining outliers and inspect why they occurred. Only when **mismatches hit zero** under compliant writers should reads switch to `public_name`.

### 11.4. Switching Readers

~~~text
App v3:
  READ  public_name
  WRITE display_name + public_name (compatibility window)
~~~

Maintaining **dual-write** temporarily keeps code rollback to the bridge version viable within the rollback window. Decide **when dual-writes end** upfront rather than leaving dual-writes around forever.

### 11.5. Distinguishing Reader Rollback from Schema Rollback

If switching reads to `public_name` exposes a display bug, flipping a flag back to `display_name` works cleanly **only while dual-writes keep `display_name` accurate**. Once `display_name` is dropped, rolling back to legacy binaries referencing it **is no longer possible via a simple toggle**.

### 11.6. Two Meanings of "Dual Read"

Teams use *dual read* to mean two distinct things:

- **Fallback:** read `new` if non-null, else read `old`.
- **Shadow compare:** read **both `old` and `new`**, serve from the designated authoritative column, and **log mismatch metrics**.

Naive `new-first` fallback **serves stale values** if legacy writers are still active. Shadow compare with an explicit authoritative source is far safer during verification.

## 12. Contract Step: Shrinking Only When Zero Dependencies Remain

Once new code requires only `public_name`, zero external tools read/write `display_name`, and the rollback window closes:

~~~sql
ALTER TABLE users
    DROP COLUMN display_name;
~~~

**This is a breaking step**—never bundle it into the initial release that adds `public_name`.

### 12.1. Pre-Drop Checklist

1. Zero active app instances reference the old column.
2. Background jobs, reports, ETL, CDC, views, triggers, and stored procedures have been audited and migrated.
3. No legacy **write path** or active rollback target still needs the column.
4. Backfill, reconciliation, and indexes pass verification cleanly.
5. If adding `NOT NULL`, all rows conform and constraints are enforced.
6. Backups and restore drills are verified.
7. DDL lock impact and execution window are approved.

### 12.2. Why Dropping Requires Its Own Careful Step

Dropping a column can:

- Break uninventoried reports or scripts.
- Eliminate easy application code rollbacks.
- Affect replication, logical decoding, or downstream schema consumers.
- Trigger engine-specific locks, metadata rewrites, or deferred space reclamation.

Many engines do not shrink disk files immediately upon metadata drop; reclaiming space may need vacuuming or table maintenance. Never assume "dropping a column immediately frees disk space."

### 12.3. Post-Contract Steady State

After dropping:

~~~text
App v4:
  READ  public_name
  WRITE public_name

DB:
  public_name TEXT NOT NULL
  display_name removed
~~~

App v1 is permanently retired. Recovery shifts from **reverting to legacy code** to **rolling forward fixes** or executing approved data restores.

## 13. Data Type Changes: Handle Conversions Carefully

Suppose an older table stores `price_float DOUBLE PRECISION`, and the team migrates to `price_minor BIGINT` (integer minor currency units). Blind casting risks precision loss or unit errors.

### 13.1. Avoid Unguarded Binary Floats for Currency

Binary floating-point numbers cannot represent decimal fractions like `0.1` cleanly. Migrating legacy `FLOAT` columns requires:

- Determining **currency and decimal exponent** per currency.
- Defining explicit, approved rounding rules.
- Checking value bounds and overflow limits.
- Inspecting historical malformed values.
- Reconciling totals against invoices/statements post-conversion.

Never assume every currency uses **two** decimal places.

### 13.2. Shadow Columns

~~~sql
ALTER TABLE prices
    ADD COLUMN amount_minor BIGINT;
~~~

Backfill through a **well-specified conversion pipeline**:

~~~text
old price_float + currency
        |
        v
validate -> convert with documented rounding
        |
        v
amount_minor
~~~

If currency was omitted or source floats drifted historically, conversion may require **external lookup tables or manual review**—never multiply blindly by 100 and declare exactness.

### 13.3. Simple Renames vs. Semantic Type Conversions

Renaming `display_name` → `public_name` uses an **identity copy**. Converting `price_float` → `amount_minor` applies a **semantic mapping** that may not be invertible.

Lossy/irreversible conversions make **rollbacks vastly harder** than simple column renames.

### 13.4. Migrating Unstructured Text to Structured JSON

Suppose `shipping_address TEXT` stored single-line addresses, and the new schema wants:

~~~json
{
  "street": "12 Duong A",
  "ward": "Phuong B",
  "city": "Thanh pho C",
  "country": "VN"
}
~~~

No simple heuristic splits **arbitrary historical free-text addresses** cleanly into `street`/`ward`/`city`. Preserve **`raw_address`**, flag ambiguous rows as `NEEDS_REVIEW`, or permit optional structured fields rather than fabricating guessed components.

## 14. Data Constraints: `NOT NULL`, `CHECK`, and `UNIQUE`

Constraints anchor invariants in the DB, yet enforcing them requires checking **historical rows** and **live writers** first.

### 14.1. Promoting a Nullable Column to `NOT NULL`

Proper order:

~~~text
1. Add nullable column.
2. Deploy writers always populating valid values.
3. Backfill and reconcile historical rows.
4. Verify zero NULLs or invalid records remain.
5. Add / validate constraint per DB engine mechanics.
6. Monitor write errors and query behavior.
~~~

Check first:

~~~sql
SELECT count(*) AS missing_names
FROM users
WHERE public_name IS NULL;
~~~

Once count equals `0` and all writers populate `public_name`:

~~~sql
ALTER TABLE users
    ALTER COLUMN public_name SET NOT NULL;
~~~

In PostgreSQL, **lock and full-table scan behavior depends on engine version and existing check constraints**. Never assume it is lock-free on giant tables without checking your DB version's rules.

### 14.2. `CHECK` Constraints

Preventing negative inventory:

~~~sql
ALTER TABLE inventory
    ADD CONSTRAINT remaining_nonnegative
    CHECK (remaining >= 0);
~~~

Remember that in three-valued SQL logic, `CHECK (remaining >= 0)` evaluates to `UNKNOWN` when `remaining` is `NULL`, which **`CHECK` allows**! Require both **`NOT NULL` and `CHECK`** if nulls must be rejected too.

### 14.3. `NOT VALID` and `VALIDATE CONSTRAINT` in PostgreSQL

For supported constraint types, PostgreSQL lets you separate **enforcing on new writes** from **scanning historical rows** via `NOT VALID` then `VALIDATE CONSTRAINT`:

~~~sql
ALTER TABLE inventory
  ADD CONSTRAINT remaining_nonnegative
  CHECK (remaining >= 0) NOT VALID;

ALTER TABLE inventory
  VALIDATE CONSTRAINT remaining_nonnegative;
~~~

Never copy this syntax blindly across **all constraint types**, PostgreSQL versions, or other DBMSs. Check scan cost, lock levels, and transaction rules.

### 14.4. `UNIQUE` Constraints and Duplicate Data

Adding `UNIQUE (email_normalized)` fails if existing rows hold **duplicate normalized emails**. Deduplication requires explicit **survivor rules, foreign-key re-pointing, user consent/ownership checks, and auditing**. Randomly deleting duplicates breaks business correctness.

## 15. Adding Indexes on Large Tables

Indexes accelerate queries while costing **I/O, CPU, disk footprint, and future write maintenance**.

### 15.1. Standard Index Builds

~~~sql
CREATE INDEX idx_orders_created_at
ON orders (created_at);
~~~

Standard builds can block concurrent writes depending on the DBMS. Read engine lock docs before running against huge live tables.

### 15.2. `CREATE INDEX CONCURRENTLY` in PostgreSQL

PostgreSQL provides concurrent index creation to **avoid blocking regular DML writes** in most scenarios:

~~~sql
CREATE INDEX CONCURRENTLY idx_orders_created_at
ON orders (created_at);
~~~

Keep in mind:

- It cannot execute inside an **explicit transaction block** in PostgreSQL.
- It takes **longer** and consumes real I/O/CPU—it is not "zero-impact on production."
- Failures leave behind an **`INVALID` index** needing cleanup.
- Check PostgreSQL version constraints and migration-tool compatibility.

### 15.3. Index Before or After Backfill?

There is no single optimal order. Indexes can speed up backfill/validation queries while slowing every batch `UPDATE` due to index maintenance. Decide from **selectivity, row counts, scan paths, I/O headroom, and maintenance windows**.

### 15.4. Unique Indexes Do Not Validate Business Truth

Uniqueness proves only **no two non-null entries collide under index rules**. It never proves an email actually exists, belongs to that user, or is non-null when nullable. Separate **structural uniqueness** from **domain validation**.

## 16. Foreign Keys, Primary Key Migrations, and Relationships

Changing identifiers spans multiple tables and systems:

~~~text
users.id
   ^
   |
orders.user_id  (foreign key)
   ^
   |
payments.order_id -> orders.id
~~~

Migrating `users.id` from integer to UUID touches **every foreign key, API contract, event schema, cache key, and external reference**.

### 16.1. Dual-Identifier Transitional Model

~~~text
users:
  id_legacy BIGINT
  id_uuid   UUID

orders:
  user_id_legacy BIGINT
  user_id_uuid   UUID (transitional)
~~~

Generate a **one-to-one mapping**, backfill references, index and constrain the new foreign keys, migrate readers/writers, and drop legacy IDs only when retired everywhere. Resolve any historical **mapping ambiguities** upfront.

### 16.2. Referential Integrity

When backfilling `orders.user_id_uuid`, verify not only that the column is non-`NULL`, but also that **the target UUID actually exists** in `users` and corresponds to the right legacy user. Use FKs/validation or sufficiently strong reconciliation checks, not merely matching row counts.

### 16.3. Splitting Tables Into One-to-Many Relationships

Extracting `users.shipping_address` into a multi-address `addresses` table:

~~~text
Before:
users(id, shipping_address)

After:
users(id)
addresses(id, user_id, address_text, is_default)
~~~

This changes **cardinality** (single scalar to one-to-many), not just table placement. Specify **default selection, ordering, user deletion cascades, concurrent adds, and enforcing at most one default address per user**.

## 17. Data Transformations: Lossiness, Determinism, and Reversibility

Not all transforms have clean inverses.

### 17.1. Case Normalization

~~~text
Input:  "ABC", "Abc", "abc"
Output: "abc", "abc", "abc"
~~~

Once lowercased, original casing is gone unless preserved separately. When using emails/usernames for **identifiers or uniqueness**, inspect locale/Unicode case folding and domain rules rather than calling `lower()` blindly.

### 17.2. Splitting and Joining Names

Concatenating `first_name + " " + last_name` drops boundaries if names themselves contain spaces. Splitting `full_name` on the first space fails on multi-word family/given names worldwide. Retain **original raw fields and review flags** rather than guessing splits.

### 17.3. Timestamps and Timezones

Naive timestamps like `2026-11-29 09:00` lack timezone context; converting to UTC requires knowing **original timezone and DST rules**, never assuming 09:00 meant 09:00 UTC. Scheduling applications also distinguish **UTC instants** from **local wall time + IANA zone**.

### 17.4. Routing Invalid Data Deliberately

Classify rows explicitly during backfill:

~~~text
VALID             -> convert and write target
MISSING_CONTEXT   -> keep raw, await enrichment
AMBIGUOUS         -> send to review queue
INVALID           -> log error and recovery path
REQUIRES_APPROVAL -> escalate for business decision
~~~

Never assign arbitrary default placeholders across broken records and declare **100% migration success**.

### 17.5. Treat Conversion as a Typed Contract

Conceptually:

\[
f: D_{\text{old}} \rightarrow D_{\text{new}} \cup \{\text{NeedsReview}, \text{Error}\}.
\]

The goal is not cramming every weird input into `D_new`—it is **preserving meaning, isolating unconvertible edge cases, and never discarding raw source inputs prematurely**.

## 18. Building a Pauseable, Resumable Migration Runner

Reliable backfill runners share five traits:

1. **Avoid one giant transaction** when data volume makes locking/WAL dangerous.
2. **Surface errors explicitly**—never swallow connection or conversion failures.
3. **Stay idempotent on re-run** per the conversion contract.
4. **Throttle rate** and halt when production health degrades.
5. **Verify source and target parity** before flipping read paths.

### 18.1. Python Reference Pattern Using `psycopg` 3 and PostgreSQL

This **illustrative pattern** assumes `psycopg` v3 is installed. It was **not executed here**, must not hit live production directly, and requires expansion/testing for real deployments.

~~~python
import time
import psycopg

SQL_BATCH = """
WITH batch AS (
    SELECT id
    FROM users
    WHERE public_name IS DISTINCT FROM display_name
    ORDER BY id
    LIMIT %s
    FOR UPDATE SKIP LOCKED
)
UPDATE users AS u
SET public_name = u.display_name
FROM batch
WHERE u.id = batch.id
RETURNING u.id
"""


def migrate_pass(dsn: str, batch_size: int = 500) -> int:
    if not 1 <= batch_size <= 5000:
        raise ValueError("batch_size is outside approved range")

    total_updated = 0
    with psycopg.connect(dsn, autocommit=True) as conn:
        while True:
            # Each batch runs inside its own explicit transaction boundary.
            with conn.transaction():
                with conn.cursor() as cur:
                    cur.execute(SQL_BATCH, (batch_size,))
                    updated_ids = [row[0] for row in cur.fetchall()]

            total_updated += len(updated_ids)
            if not updated_ids:
                break

            print(f"Updated this batch: {len(updated_ids)}")
            time.sleep(0.05)  # Illustrative throttle.

    return total_updated
~~~

**Notes:**

- `autocommit=True` paired with `with conn.transaction()` scopes **explicit per-batch transactions** in `psycopg` 3; failed batches roll back cleanly.
- Each pass updates at most `batch_size` mismatched rows and reads back `RETURNING` IDs.
- `time.sleep` merely demonstrates pacing—not adaptive load throttling.
- Getting `0` rows stops only the **current pass**, not proving global completion while locks or v1 writers remain.

### 18.2. Why This Sample Is Not Yet Production-Ready

It omits:

- Clean **pause/cancel** signals and total runtime budgets.
- Lock/statement timeouts and classified connection retries.
- Metrics, audit logging, and persistent checkpoints if needed.
- Dry-run verification, feature flags, and rollout approvals.
- Checks verifying legacy writers drained prior to cutover.
- Trigger, FK, CDC, and replication-lag guards.
- Explicit preservation of auxiliary metadata.

Running fine on small test fixtures does **not certify arbitrary production tables**.

### 18.3. Active Load Guardrails

Automated throttles should enforce:

~~~text
If p95 query latency > threshold:
    pause / sleep backfill

If replica lag > threshold:
    shrink batch size or pause

If data conversion errors > threshold:
    halt and investigate; never ignore silently
~~~

Pick concrete thresholds from **your system's SLOs and capacity**, never arbitrary copy-pasted constants.

## 19. Transactions, Locks, and MVCC During Migrations

Live migrations share tables with live traffic, requiring clarity on **atomicity, isolation, and availability**.

### 19.1. Single-Batch Transactions

~~~sql
BEGIN;

UPDATE users
SET public_name = display_name
WHERE id BETWEEN 1001 AND 1500
  AND public_name IS DISTINCT FROM display_name;

COMMIT;
~~~

In PostgreSQL, a batch failing pre-commit rolls back cleanly—yet the **multi-batch job as a whole is not one atomic transaction**.

### 19.2. Partial Progress Across Batches

If batches 1–10 commit and batch 11 fails:

~~~text
Batch  1 [OK]
Batch  2 [OK]
...
Batch 10 [OK]
Batch 11 [FAIL]
~~~

The DB sits in a **partially migrated state**. Application code must tolerate **mixed old/new data**, or run inside a controlled maintenance window blocking readers/writers.

### 19.3. Long Transactions

Massive transactions:

- Pin locks for long durations.
- Pin unreclaimed MVCC row versions.
- Spike WAL/redo/undo growth.
- Drive replication lag upward.
- Incur huge rollback overhead if aborted.

Smaller batches smooth resource spikes, while tiny batches add per-commit/network overhead. **Measure batch size under real load** instead of guessing magic numbers.

### 19.4. Isolation Levels

`READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` differ across DBs. During concurrent backfills:

- Under `READ COMMITTED`, statements see evolving snapshots, re-evaluating predicates on write locks per engine rules.
- `SERIALIZABLE` may abort conflicting backfill batches with serialization errors.

Picking a strong isolation level alone cannot replace a sound algorithm: one consistent snapshot scan still **misses writes committed after the snapshot started** unless paired with delta capture or writer drain + reconciliation.

### 19.5. DDL Transactions

PostgreSQL runs most DDL **transactionally**; many other DBMSs trigger **implicit commits** around DDL. Even in PostgreSQL, `CREATE INDEX CONCURRENTLY` cannot sit inside an explicit transaction block.

Never design rollback scripts assuming every DB rolls back `ALTER TABLE` and `CREATE INDEX` uniformly.

### 19.6. Lock Contention and Deadlocks

When backfill batches and live traffic lock rows in **opposing orders**:

~~~text
Migration holds lock on A, waits for B.
Application holds lock on B, waits for A.
~~~

The DB aborts one transaction. Keep batches small, enforce canonical lock ordering (e.g., `ORDER BY id`), and retry idempotent batches safely within bounds.

### 19.7. MVCC Still Costs Storage and I/O

MVCC lets readers avoid blocking behind writers, yet updating 1 billion rows still generates **new tuple versions, WAL traffic, and vacuum pressure**. Never treat MVCC as "free online rewrites."

## 20. Post-Migration Verification: Matching Row Counts Are Not Enough

A script reporting "100% rows updated" can still corrupt values:

~~~text
Row A: amount 10.50 -> 1050  (right if cents)
Row B: amount 10.50 -> 10    (truncated!)
Row C: amount missing -> 0   (fabricated!)
~~~

### 20.1. Verification Layers

| Layer | Question | Technique |
| --- | --- | --- |
| **Completeness** | Any rows missed? | Counts by status, `NULL`/mismatch scans |
| **Type / range** | New values within domain bounds? | Check constraints, min/max assertions |
| **Semantic parity** | Meaning preserved? | Re-evaluate conversion law against source |
| **Referential integrity** | Foreign keys valid? | FK constraints / `LEFT JOIN ... IS NULL` |
| **Uniqueness** | Duplicates introduced? | `UNIQUE` checks / grouping scans |
| **Performance** | Queries remain fast? | `EXPLAIN`, latency, index verification |
| **Compatibility** | Old and new apps work? | Contract and integration tests |
| **Recoverability** | Can we recover on failure? | Isolated restore rehearsal |

### 20.2. Source-to-Target Parity Checks

For meaning-preserving renames:

~~~sql
SELECT count(*) AS mismatched
FROM users
WHERE public_name IS DISTINCT FROM display_name;
~~~

`mismatched = 0` at one snapshot confirms parity **at that instant**. Sustained parity requires proving **all active writers uphold the invariant going forward**.

### 20.3. Verifying Conversion Functions

For deterministic transform `f`:

\[
\forall r \in D_{\text{valid}}:\quad \text{new}(r) = f(\text{old}(r)).
\]

Invalid legacy inputs must be **counted and routed explicitly**—never papered over with `COALESCE(..., 0)` where `0` alters domain meaning.

### 20.4. Catching Orphaned Relationships

After migrating `orders.user_id` to UUID, run an anti-join check:

~~~sql
SELECT count(*) AS orphan_count
FROM orders AS o
LEFT JOIN users AS u
  ON o.user_id_uuid = u.id_uuid
WHERE u.id_uuid IS NULL;
~~~

Unbackfilled rows surface cleanly here; if deleted users or guest orders are allowed legitimately, categorize expected exceptions separately.

### 20.5. Sampling vs. Full Checksums

Random sampling spots formatting bugs quickly, yet **clean samples never prove 100% parity**. Whole-table hashes help verify **exact byte copies**, whereas representation transforms must hash a **canonical semantic form**.

### 20.6. Counts and Totals

For financial migrations, compare:

~~~text
count(valid orders)
sum(amount) grouped by currency
sum(refund) grouped by currency
count(duplicate IDs)
count(missing references)
~~~

Never add **mixed currencies** together, and verify per-row rounding error bounds so canceling +/- errors do not hide in an aggregate sum.

### 20.7. Dual-Read / Shadow Comparison

During verification windows, apps can:

1. Serve responses strictly from the **authoritative source**.
2. Read the new column/structure in shadow mode.
3. Emit mismatch counters categorized by discrepancy type.
4. Keep shadow paths strictly read-only with zero business side effects.

Keep an eye on **extra DB read load** and avoid leaking PII inside mismatch telemetry.

## 21. Backups, Snapshots, and Recoverability

Destructive migrations demand solid data-protection plans. Saying "we have backups" proves nothing until **restorability and clean recovery targets are verified**.

### 21.1. Three Distinct Concepts

- **Backup:** managed copy kept for recovery under retention policies.
- **Snapshot:** point-in-time state image within storage/DB consistency bounds.
- **Point-in-time recovery (PITR):** restoring a base backup and replaying logs to an exact timestamp or LSN.

Raw disk snapshots **never automatically guarantee logical DB consistency** without database-level coordination.

### 21.2. Test Your Restore Path

1. Define RPO (**maximum tolerable data loss**) and RTO (**target restore duration**).
2. Capture compliant backups.
3. Restore into an **isolated test environment**.
4. Verify schemas, data, decryption keys, roles, and queries.
5. Time the restore against your target RTO.

A backup is worthless if decryption keys, archived WAL segments, or vault permissions are missing.

### 21.3. Full Restore Erases Valid Post-Snapshot Writes

Suppose a backup ran at 10:00 and a bad migration struck at 11:00. Rewinding the whole production DB to 10:00 **wipes legitimate orders created between 10:00 and 11:00**.

Hence **rolling back schema** differs sharply from **restoring historical state**. Weigh **roll-forward fixes**, PITR side restores + selective merges, or preserving shadow tables.

### 21.4. Backups Do Not Excuse Poor Migration Design

Even with spotless backups, incompatible app versions still clash live, and restores cannot fix broken migration logic cleanly. **Backups are a last-resort safety net**, never an excuse to skip expand–contract and testing.

## 22. Rollback, Roll-Forward, and Post-Failure Recovery

"Rollback" carries four distinct meanings:

1. **Transaction rollback:** DB discards uncommitted changes.
2. **Code rollback:** redeploying older application binaries.
3. **Schema rollback:** reverting DDL structure.
4. **Data restore:** rewinding database data via backups/logs.

Each carries different **prerequisites and blast radii**.

### 22.1. Irreversible Migrations

Suppose v2 drops `raw_address` after parsing fields lossily. Simply re-running `ADD COLUMN raw_address TEXT` in a "down migration" leaves the historical strings **permanently gone**.

~~~text
old raw string -> parsed fields
                (some source detail discarded)

Re-adding raw_string != restoring raw values.
~~~

A syntactically clean **down migration** can still fail to restore data integrity.

### 22.2. Reversible vs. Irreversible Changes

| Change Kind | Example | Rollback Viability |
| --- | --- | --- |
| Adding unused nullable column | `ADD COLUMN debug_note` | Can drop if zero valuable writes arrived |
| Bridged column rename | `display_name` → `public_name` | Easy code rollback while dual-writes & old column remain |
| Lossy truncation/cast | Decimal → integer | Cannot reconstruct lost fractions from new values |
| Lossy canonicalization | Lowercasing mixed-case inputs | Cannot restore original casing once overwritten |
| Row deduplication | Merging duplicate rows | Needs saved archive/mapping to revert |
| External ID replacement | Integer → UUID | Requires persistent bidirectional maps & coordination |

### 22.3. Roll-Forward

**Roll-forward** fixes bugs by moving forward to a **clean new valid state**—repairing conversion code, re-reconciling wrong rows from preserved source data, or shipping compatible fixes—rather than trying to unwind live traffic backward.

Once new valid writes depend on new structures, roll-forward is often the only viable option.

### 22.4. Stop-the-World Can Be the Smartest Choice

Not every migration requires zero downtime. For smaller systems or high-stakes structural overhauls with an approved maintenance window:

~~~text
Announce maintenance
  -> Pause writers
  -> Capture verified backup / restore point
  -> Run migration and validate parity
  -> Deploy upgraded services together
  -> Re-open traffic
~~~

Planned **short downtime** eliminates version skew and concurrent write races. Zero downtime is a trade-off, not a universal mandate—weigh **risk, cost, and business SLAs**.

## 23. Migration Files, Version History, and CI/CD

Team projects track schema edits as ordered **migration files**:

~~~text
001_create_users
002_add_public_name
003_add_public_name_constraint
004_drop_display_name
~~~

Sequence numbers/timestamps dictate **application order**, never guaranteeing safety or cross-service dependency alignment by themselves.

### 23.1. Migration History

Migration runners store a **schema_migrations history table** tracking applied versions, checksums, and timestamps. During deployment:

- Pending migrations run in order.
- Already-applied files are skipped or checksum-checked.
- Editing an already-applied migration file causes **environment drift** and checksum mismatches.

Standard rule: **never edit migrations already applied to shared environments**; append a new corrective migration instead.

### 23.2. Separate Incompatible Phases Across Releases

Never bundle **dropping a column** into the same release introducing new code if rolling deployments overlap. Split releases clearly:

~~~text
Release 1: Add nullable column.
Release 2: Bridge code writes both columns.
Job:       Backfill and reconcile.
Release 3: Read new column; keep dual-writes for rollback window.
Release 4: Stop old writes; add strict constraints.
Release 5: Drop legacy column once zero dependencies remain.
~~~

Spacing between releases (hours, days, or weeks) matches risk tolerance and deploy cadence.

### 23.3. Migration Code Review Checklist

Good reviews inspect beyond SQL syntax:

- Will the statement scan or rewrite the whole table?
- Which lock mode does DDL acquire, and how long might it wait?
- Are defaults, nullability, and legacy code compatibility preserved?
- Is the backfill resumable, throttled, and idempotent?
- Are semantic reconciliation checks written?
- Is there a plan for partial failures, replica lag, and rollbacks?

### 23.4. CI Testing Against Historical Schemas

Test upgrade paths continuously:

~~~text
Initialize DB at schema v1
    |
    v
Seed realistic v1 fixtures (edge cases included)
    |
    v
Apply migrations v2 -> v3
    |
    v
Run v2 / v3 compatibility test suites
    |
    v
Verify invariants and query plans
~~~

Spinning up CI databases solely from the **latest clean schema** completely misses bugs triggered only when upgrading real legacy rows.

## 24. Replication, CDC, and Derived Stores

Live ecosystems include **read replicas, Change Data Capture (CDC), search indexes, and data warehouses**. Schema changes ripple through these downstream pipelines with real lag.

### 24.1. Replica Lag

Backfilling millions of rows generates heavy WAL/binlog volume that can push read replicas seconds or minutes behind. Reading newly migrated columns off a lagging replica immediately after primary commits can return **stale values**.

Never validate migration readiness against a lagging replica; check **replication lag and read routing**.

### 24.2. Change Data Capture (CDC)

CDC streams DB mutations outward:

~~~text
Primary DB -> WAL/binlog -> CDC connector -> Event stream -> Search index
~~~

Connectors and consumers assuming `display_name` always exists crash or drop fields when columns rename or vanish. Coordinate carefully:

- Audit downstream event/schema compatibility.
- Migrate consumers ahead of dropping source columns.
- Monitor connector lag and decode errors.
- Handle historical events retained in streams or archives.

### 24.3. The Dual-Write Problem Across Systems

Suppose application code executes:

~~~text
1. UPDATE database.
2. Publish event to message broker.
~~~

Crashing between step 1 and step 2 leaves the DB updated with a **missing event**. Publishing first and failing step 1 leaves a **phantom event**. Two separate systems lack a single shared commit boundary.

### 24.4. Transactional Outbox

Write **business mutations and an outbox row inside one DB transaction**, then let a worker relay outbox events to the broker:

~~~text
DB transaction:
  UPDATE orders
  INSERT outbox_event
  COMMIT
          |
          v
Outbox publisher -> Broker -> Consumers
~~~

This prevents losing publish intent across DB crashes, while still requiring **consumer deduplication/idempotency, ordering checks, and outbox cleanup** when relays crash between publishing and marking sent.

### 24.5. Search Indexes Are Derived State

Renaming `category_name` to `category_id` requires **reindexing** search clusters. Changing DB columns never updates pre-indexed search documents automatically.

Build **`search-index-v2`**, backfill/stream live delta edits via CDC/outbox, compare query parity, flip the read alias cleanly, and retire `search-index-v1` afterward.

## 25. Evolving Event and Message Schemas

Queues and event logs decouple producers and consumers across time. Consumers deployed months later may replay **years-old historical events**.

~~~text
Producer v1 --- UserCreated V1 --+
                                 +--> Broker / Event log --> Consumer v3
Producer v2 --- UserCreated V2 --+
~~~

This evolution lives **outside relational tables**, untouched by `ALTER TABLE`.

### 25.1. Explicitly Versioned Events

~~~json
{
  "event_id": "evt-1001",
  "event_type": "UserCreated",
  "schema_version": 1,
  "payload": {
    "user_id": "u-42",
    "display_name": "Lan"
  }
}
~~~

Newer schema:

~~~json
{
  "event_id": "evt-1002",
  "event_type": "UserCreated",
  "schema_version": 2,
  "payload": {
    "user_id": "u-43",
    "display_name": "Minh",
    "locale": "vi"
  }
}
~~~

If `locale` is optional and Consumer v1 **ignores unknown fields**, it decodes v2 safely. If Consumer v1 enables strict schema validation rejecting unknown properties, **forward compatibility fails**.

### 25.2. Adding Required Fields

If v3 requires `tenant_id`, Consumer v3 replaying v1/v2 events lacking `tenant_id` must:

- Apply a **documented, valid domain default** if one genuinely exists.
- Enrich from trusted historical metadata.
- Provide version-aware adapters.
- Or route unresolvable events to a **manual review state**.

Never stamp an arbitrary default tenant onto old events just to silence parser exceptions.

### 25.3. Schema Registries

A **schema registry** versions schemas and validates compatibility rules per subject. Keep limits in mind:

- Confirm **BACKWARD/FORWARD/FULL** semantics against exact registry docs.
- Distinguish **transitive** checks across all history vs. adjacent-version checks.
- Type compatibility never catches **semantic shifts** under unchanged field types.
- Consumers still carry bugs handling optional/nullable fields.

A schema registry is **a guardrail**, not proof that production consumers work bug-free.

### 25.4. Avro, Protobuf, JSON Schema, and Binary Formats

| Format | Key Characteristics | Evolution Pitfalls |
| --- | --- | --- |
| **JSON + JSON Schema** | Self-describing field names; optional schema validation | Strict `additionalProperties`, new `required` fields, type shifts |
| **Apache Avro** | Writer/reader schema resolution rules | Defaults, unions, aliases, evolution constraints |
| **Protocol Buffers** | Wire identity tied to **field numbers (tags)** | Reusing deleted tag numbers, changing wire types, unknown enums, presence |
| **Custom binary formats** | Highly compact custom protocols | Breaking decoders unless explicit versioning/length framing built in |

**Never transfer JSON intuitions blindly to Protobuf or Avro.** In Protobuf, **field numbers** anchor compatibility; renaming a field in `.proto` is wire-compatible, whereas changing its tag number breaks decoding. Always **`reserve` removed field numbers and names** so old bytes are never decoded as unrelated future fields.

### 25.5. Enums and Unknown Values

Initial enum:

~~~text
OrderStatus = PENDING | PAID
~~~

Later adding `PARTIALLY_REFUNDED` may hit older consumers configured to:

- Fail deserialization immediately.
- Fall back silently to a default like `PAID` (very dangerous!).
- Handle an explicit **`UNKNOWN`** branch safely.

Never default unrecognized financial statuses to `PAID`—fail closed or hold safely when state is unknown.

### 25.6. Historical Adapter Pattern

~~~python
def normalize_user_created(event: dict) -> dict:
    version = event["schema_version"]
    payload = event["payload"]

    if version == 1:
        return {
            "user_id": payload["user_id"],
            "display_name": payload["display_name"],
            "locale": None,  # Do not fabricate missing locale.
        }
    if version == 2:
        return {
            "user_id": payload["user_id"],
            "display_name": payload["display_name"],
            "locale": payload.get("locale"),
        }
    raise ValueError(f"Unsupported schema version: {version}")
~~~

Production adapters must also validate field types and handle missing/malformed inputs. Raising cleanly on unsupported versions beats silent misinterpretation.

### 25.7. Event Schema Version vs. Event Identity

Never confuse `schema_version = 2` with `event_id` or `aggregate_version`:

- `schema_version`: governs **how to decode the payload**.
- `event_id`: uniquely identifies a **single event occurrence** for deduplication.
- `aggregate_version`: tracks the **mutation sequence of an entity**.

An event emitted at `aggregate_version = 300` can still use `schema_version = 2`. Mixing them causes replay and concurrency bugs.

### 25.8. Event Replay Needs Legacy Decoders

If logs retain 5 years of events, rebuilding projections with Consumer v5 requires keeping **adapters for every historical event version still in retention**, or running verified event upcasters. Deleting v1 decoders simply because Producer v1 retired breaks **recovery and auditing**.

## 26. API Compatibility and Slow-Upgrading Clients

Mobile apps stay outdated for months, and external integrations rely on published APIs—creating **long-lived version skew**.

### 26.1. Adding Fields to Responses

Response v1:

~~~json
{"id": 42, "name": "Lan"}
~~~

Response v2:

~~~json
{"id": 42, "name": "Lan", "avatar_url": null}
~~~

Old clients stay compatible only if **ignoring extra fields** and tolerating `null` properly. Strict schema-generated clients may crash until updated.

### 26.2. Renaming Output Fields Breaks Existing Clients

Never flip suddenly:

~~~text
GET /users/42 response:
  {"name": "Lan"}  ->  {"public_name": "Lan"}
~~~

while clients read `name`. Instead:

1. Keep `name` intact temporarily.
2. Add and document `public_name`.
3. Measure active clients reading `name`.
4. Introduce an API version or formal deprecation notice.
5. Remove `name` only after the deprecation period closes.

### 26.3. Versioned URLs Do Not Solve Compatibility Automatically

Serving `/v1/users` alongside `/v2/users` separates namespaces cleanly, yet **both paths still require maintaining code, schemas, and data parity** under SLAs. A `v2` path prefix never updates lagging mobile clients by itself.

### 26.4. Formal Deprecation

Clean deprecation defines:

- Announcement date of the new API/field.
- Overlap support window.
- Migration docs and payload examples.
- Partner/consumer communication channels.
- Sunset date and removal conditions.

Never drop endpoints just because **internal teams upgraded** when external contracts remain active.

### 26.5. Enum Semantic Compatibility

Adding `REVERSED` to an order status enum can break old clients whose `switch` statement expects only `PAID` or `FAILED`—even though JSON parsing succeeded. **Error-free parsing never proves safe business behavior.**

## 27. File Formats and Off-Database Storage

Schema evolution spans CSV, JSON, Parquet, Avro, backups, configs, and partner feeds.

### 27.1. CSV and Column Headers

v1:

~~~csv
id,name,email
101,Lan,lan@example.test
~~~

v2:

~~~csv
id,public_name,email
101,Lan,lan@example.test
~~~

Header-based readers break if `name` changes to `public_name`; **positional readers** (expecting column 2) break catastrophically if a new column is inserted upfront! Because CSV lacks strong type enforcement, enforce explicit **producer–consumer file contracts**.

### 27.2. Long-Lived Config / State JSON Files

New software reads an old config file:

~~~json
{"retry_count": 3}
~~~

New schema adds `timeout_ms`. Loaders must apply an **explicit, safe default** or prompt clearly—never defaulting `timeout_ms = 0` if `0` means "wait forever" and alters safety semantics.

### 27.3. Columnar Formats and Partition Evolution

Data lakes often hold partitions written under successive schemas:

~~~text
data/year=2024/part-001.parquet  (schema v1)
data/year=2025/part-010.parquet  (schema v2)
data/year=2026/part-020.parquet  (schema v3)
~~~

Query engines offer scoped **schema evolution/merging**, yet arbitrary renames and type changes can still break queries. Inspect **column IDs, field names, partition layouts, and catalog metadata** for your exact table format.

### 27.4. Version Headers in Binary Files

Binary formats commonly carry:

~~~text
MAGIC | FORMAT_VERSION | LENGTH | PAYLOAD | CHECKSUM
~~~

`FORMAT_VERSION` selects the right decoder; `LENGTH` frames records; `CHECKSUM` detects accidental corruption. **Checksums do not authenticate origin or stop intentional tampering**—use cryptographic authentication if untrusted inputs apply.

### 27.5. Export/Import Round-Trips

Exporting a valid v2 file means little if partner v1 importers choke on it. Build **compatibility fixtures and round-trip tests** covering Unicode, `NULL`s, delimiters, numbers, encodings, timezones, column orders, and format versions.

## 28. Caches, Search Indexes, and Analytics Under Schema Changes

Derived stores maintain independent lifecycles:

~~~text
Database v2
   |-- App cache (may still hold v1 objects)
   |-- Search index (may still hold v1 fields)
   |-- Warehouse tables (slower ETL lag)
   |-- CDN / API caches (v1 JSON responses)
   +-- Offline mobile data (v1 for months)
~~~

### 28.1. Cache Keys and Versioning

If Redis caches:

~~~json
{"id": 101, "display_name": "Lan"}
~~~

while new app binaries expect `public_name`, reading warm caches fails even after DB cutover. Mitigate via:

- **Versioned cache keys**, e.g., `user:101:v2`.
- Adapters decoding both v1 and v2 payloads.
- Controlled key invalidation.
- Bounded TTLs scoping overlap windows.

Avoid unthrottled cache flushes that trigger **cache stampedes** slamming the DB.

### 28.2. Search Index Migration

Standard workflow:

~~~text
Build search-index-v2
    |
    v
Backfill / stream live updates
    |
    v
Compare counts and representative query results
    |
    v
Switch read alias to v2
    |
    v
Retire search-index-v1 later
~~~

While reindexing, ensure ongoing DB writes **stream continuously** into `v2` via CDC or delta replay so cutover drops no recent updates.

### 28.3. Analytics and Metric Definitions

Splitting `status` from `PENDING`/`PAID` into `NEW`/`APPROVED`/`SETTLED` alters what **"paid revenue"** means on executive dashboards. Don't merely rename ETL columns—realign **metric formulas**, historical mappings, and cutover dates clearly.

### 28.4. Schema Drift

**Schema drift** is divergence between documented expected schemas and live production structures, caused by hotfixes, half-failed migrations, ad-hoc columns, or unmigrated legacy data.

Detect drift proactively via **schema snapshots, migration history audits, contract tests, and live schema diffing**—never assume staging matches production automatically.

## 29. Security, Privacy, and Sensitive Data During Migrations

Migrations touch massive slices of user data, financial history, and PII under elevated permissions. Treat them as **high-privilege operations**, never casual ad-hoc scripts.

### 29.1. Principle of Least Privilege

Run migrations using scoped accounts granted **only required privileges** for that job. Never embed production credentials inside source code, `.sql` files, or logs; retrieve secrets via approved vault/config mechanisms.

### 29.2. Keep Sensitive Data Out of Progress Logs

Never log millions of lines like:

~~~text
user_id=101 email=... phone=... raw_address=...
~~~

just to report progress. Log **aggregate counts, error categories, correlation IDs, and anonymized/hashed IDs**; restrict and expire any sample error records containing PII.

### 29.3. Pseudonymization and Key Rotation

Migrating encryption schemes requires:

- Separate key management for old and new keys.
- Tracking algorithm/format version per ciphertext.
- Verifying decryption across historical records.
- Safe key rotation/rollback procedures preserving readability.
- Confirming old keys remain accessible for restoring older backups.

**Never delete old decryption keys immediately when writers switch to new keys** while unmigrated records, events, or backups still rely on them.

### 29.4. Privacy Deletion Compliance

Backfilling PII into new tables or search indexes creates **extra PII copies**. When processing user erasure requests, audit **target tables, staging tables, caches, search indexes, data lakes, and logs**—not only the legacy table.

For immutable backups or compliance holds, document legal exceptions honestly rather than promising "instant deletion from all backups everywhere" if infrastructure doesn't support it.

### 29.5. Auditing Migrations

Every migration audit trail should capture:

- Who approved the change?
- Which exact script version ran?
- Scope, target dataset, timestamps, and rows migrated?
- Any unhandled exceptions or quarantined rows?
- Pre- and post-validation results?

Protect audit logs against tampering and avoid storing unnecessary secrets inside them.

## 30. Observability, SLOs, and Kill Switches in Live Migrations

A safe migration watches live telemetry to catch user impact or data drift immediately.

| Domain | Metrics / Checks | Action on Degradation |
| --- | --- | --- |
| Database | CPU, IOPS, WAL/binlog, lock waits, replica lag | Throttle or pause; inspect engine waits |
| Application | P95/P99 latency, error rate, timeouts | Pause batches; inspect query plans/locks |
| Data parity | Mismatched rows, illegal `NULL`s, orphan FKs | Halt cutover; reconcile and investigate |
| Backfill | Batch latency, retries, rows/sec, error breakdown | Shrink batches / pause and debug |
| Consumers | Decode errors, DLQ volume, consumer lag | Halt breaking schema rollouts |
| Cache / search | Rebuild lag, cache miss storms, query divergence | Pause alias switch; continue replay |
| Recovery | Backup health, restore drills, RPO/RTO | Do not contract before readiness passes |

### 30.1. Observation Stability Windows

Observing `mismatch = 0` at one instant proves little if an idle v1 cron wakes up tonight. Wait through an **observation stability window** confirming zero legacy-path requests and zero fresh drift before running `Contract`.

### 30.2. Go/No-Go Gate

Sample cutover gate:

~~~text
GO if:
  - all writers run compatible releases;
  - mismatched_rows = 0 under reliable verification;
  - outlier rows resolved or formally signed off;
  - p95 latency and error rates stay within SLO;
  - replica/CDC lag sits below threshold;
  - backups and restore readiness verified;
  - operations confirms ability to pause or revert read flags.

If any critical condition fails -> NO-GO.
~~~

Derive numeric limits from **your SLOs and workload measurements**, never invented organization-wide boilerplate numbers.

### 30.3. Canary Migrations

Pilot conversions on a **representative subset** first (one shard or a small percentage of IDs):

1. Check real edge cases in live production distributions.
2. Measure locking and write amplification.
3. Verify parity and error classification.
4. Test pausing and cleanly resuming.
5. Scale batch scope gradually once proven.

Canaries shrink blast radius without guaranteeing zero surprises—rare edge cases may live in later shards.

## 31. Testing Migrations: Beyond Error-Free SQL

Tests must exercise **realistic edge inputs, historical upgrades, and overlapping version pairs**.

### 31.1. Test Categories

| Test Type | What It Verifies | Examples |
| --- | --- | --- |
| **Conversion unit tests** | Pure conversion logic accuracy | Currency scaling, timezone mapping |
| **Schema tests** | DDL transforms v1 cleanly to v2 | Columns, constraints, indexes exist |
| **Compatibility tests** | Cross-version producer/consumer pairs | v1 event → v2 decoder |
| **Backfill integration** | Real historical seed converts cleanly | Seed v1, run batches, reconcile |
| **Concurrency tests** | Concurrent writes aren't overwritten | Rename user during live backfill |
| **Crash/resume tests** | Interrupted runners resume idempotently | Kill after batch 5, verify final state |
| **Performance tests** | Locks, latency, and lag stay bounded | Representative volume + live R/W load |
| **Recovery drills** | Restore and roll-forward succeed | Isolated restore verification |
| **Security tests** | Zero PII leaks; scoped IAM holds | Log audit & vault role checks |

### 31.2. Upgrade From Legacy Schemas, Never Only Fresh Init

Test pipelines should run:

~~~text
Create DB at schema v1
  -> Seed v1 fixtures with historical edge cases
  -> Apply expand migration
  -> Run bridge app code
  -> Run batched backfill
  -> Verify data parity
  -> Cut readers over to new schema
  -> Test contract drop (in test env)
~~~

### 31.3. Fixture Edge Cases

For user names, include:

- Multi-accent Unicode strings (e.g., Vietnamese diacritics).
- Empty strings (if allowed historically).
- Maximum-length strings.
- Whitespace variations and emojis.
- Rows updated mid-backfill.
- Rows deleted or inserted mid-scan.
- Distinct IDs sharing duplicate names.

For addresses, money, or dates, include **`NULL`s, rounding edge cases, overflow bounds, DST transitions, missing currencies, and malformed historical rows**.

### 31.4. Property-Based Conversion Testing

State universal conversion properties:

\[
\forall x \in D_{\text{valid}}:\quad \text{validate}(f(x)) = \mathrm{true}.
\]

For explicitly reversible encodings:

\[
\text{decode}(\text{encode}(x)) = x
\]

across documented domains. Never demand strict byte-level round-trips for **lossy normalizations** or semantically equivalent representations—match assertions to the true contract.

### 31.5. Interleaving Tests

Force hazardous concurrency explicitly:

~~~text
T1: backfill reads old value = "Lan"
T2: app updates value = "Lan Anh"
T1: attempts to write new column
~~~

If migration code writes stale reads back without locks or guards, it **overwrites `"Lan Anh"`**. Test interleaved schedules systematically instead of running one sequential happy-path test.

### 31.6. Crash Injection on Arbitrary Batches

1. Run batches 1–5.
2. Simulate process crash/abort right before batch 6 commits (or right between commit and checkpoint).
3. Restart runner.
4. Confirm zero skipped rows and zero double-applied side effects.
5. Verify checkpoints and target parity.

### 31.7. Contract Tests with Legacy Consumers

Keep golden fixtures across versions:

~~~text
Event v1 -> Decoder v1
Event v1 -> Decoder v2
Event v2 -> Decoder v1 (if forward compatibility needed)
Event v2 -> Decoder v2
~~~

Testing solely `v2 -> v2` leaves historical replay and rolling deploys unverified.

### 31.8. Never Run Destructive Tests on Live Production

Test locks, lag, and restores in **isolated test environments seeded with anonymized representative datasets**. Even read-only dry runs against real data must obey **least privilege and privacy rules**—never dump production PII onto personal laptops.

## 32. Case Study: Migrating 50 Million Active Accounts

**Hypothetical scenario:** a live service has 50 million `users` rows, 30 API servers, 5 event workers, and one read replica under continuous traffic. Goal: migrate `display_name` to `public_name` while **preserving exact meaning and values**.

### 32.1. Dependency Inventory

Before running DDL, map every consumer:

~~~text
users.display_name
   |-- API GET /users/:id
   |-- API PUT /users/:id
   |-- Notification worker
   |-- UserCreated event
   |-- Search index
   |-- Data warehouse
   +-- Redis user-profile cache
~~~

Each moves on its own lifecycle. Never drop the column merely because the primary HTTP endpoint switched to `public_name`.

### 32.2. Release A — Expand

After verifying DDL behavior in staging:

~~~sql
ALTER TABLE users ADD COLUMN public_name TEXT;
~~~

Legacy apps continue reading/writing `display_name`. Watch locks and query latencies during execution; keep reading `public_name` disabled.

### 32.3. Release B — Bridge Writes

Upgrade writers so every write path updates **both `display_name` and `public_name` inside one transaction**. Keep **reads on `display_name`** while any v1 API/worker runs.

During rolling deploy, never break v1 clients expecting `display_name` or emit incompatible events.

### 32.4. Job — Batched Backfill from Authoritative Source

After canarying on a small batch range, run throttled loops:

~~~text
Batch N:
  SELECT bounded mismatched rows
  UPDATE new column from old column
  COMMIT
  record errors, lag, p95, rows/sec
  throttle/pause if thresholds breached
~~~

While v1 writers remain live, mismatches can **re-appear** after passes—do not treat a transient zero count as cutover clearance.

### 32.5. Release C — Drain Legacy Writers and Final Reconcile

Confirm:

- Zero v1 API instances remain.
- Zero v1 workers or retry queues execute legacy-only writes.
- Crons, manual tools, and ETL writers migrated.
- Pre-upgrade long transactions finished.

Then run final reconciliation queries. Investigate every remaining mismatch rather than dismissing outliers as noise.

### 32.6. Release D — Reader Cutover

Flip app reads to `public_name`, keeping **dual-writes enabled** throughout the rollback window. Run **shadow comparisons** against `display_name` on an approved sample percentage while checking query plans and latency.

If a read bug surfaces while `display_name` stays synced, **flip the read flag back**. If bad conversion logic mutated data, flipping flags alone won't fix corrupted state—repair the data too.

### 32.7. Search, Caches, and Downstream Consumers

- Build search index v2 using `public_name`, verify counts/queries, stream live deltas, then swap alias.
- Use versioned cache keys or controlled invalidation so v1 and v2 payloads never clash.
- Evolve event schemas per compatibility rules while preserving v1 replay adapters.
- Plan warehouse schema alignment and dashboard metric verification.
- Verify read replicas caught up before trusting replica-routed validation queries.

### 32.8. Release E — Contract

Once **zero dependencies remain and the code rollback window expires**, apply final constraints (e.g., `NOT NULL`) and drop `display_name` in a monitored release, accepting that reverting to v1 binaries is now retired.

### 32.9. Phase State Summary Table

| Phase | DB Columns | Authoritative Read | Writer | Code Rollback Possible? |
| --- | --- | --- | --- | --- |
| Initial | Old | Old | Old | Yes |
| Expand | Old + New nullable | Old | Old | Yes |
| Bridge / mixed | Old + New | Old | Old or Both | Yes, if supported |
| Post-drain + reconcile | Old + New synced | Old → New | Both | Usually yes while dual-writing |
| New steady | Old + New | New | Both → New per plan | Progressively narrowed |
| Contract | New only | New | New | Not for Old-dependent code |

### 32.10. Failure Playbook

| Scenario | Priority Response |
| --- | --- |
| Expand DDL blocks on locks | Cancel cleanly per lock timeout; inspect blockers instead of forcing blindly |
| Backfill drives replica lag | Throttle or pause batches; never raise batch size blindly |
| Conversion bugs appear on subset | Quarantine and fix transform; do not declare new column authoritative |
| Legacy writers still active | Hold reader cutover; keep old column authoritative |
| Read-new errors post-cutover | Revert read flag while dual-writes remain clean; investigate |
| Search index lags behind | Hold alias swap; continue delta sync |
| Dropped column yet old binary redeployed | Halt incompatible deploy; roll forward or execute approved recovery |

### 32.11. Why Is This Safer Than One `RENAME COLUMN`?

It decouples **physical schema edits** from **application rollout timelines**, accommodates overlapping software versions safely, protects concurrent writes during backfill, surfaces errors ahead of destructive drops, and avoids leaning on restores to bail out avoidable outages.

## 33. Runbook: Before, During, and After a Migration

A runbook is an **executable operational playbook with checks and decision gates**, not a bare list of SQL statements.

### 33.1. Before Migration

- [ ] Name **technical and business data owners**.
- [ ] Document goal, old/new fields, semantics, and authoritative source.
- [ ] Inventory all apps, workers, replicas, CDC, caches, search, APIs, and partners.
- [ ] Build compatibility matrix across coexisting versions.
- [ ] Verify DB engine/version DDL locking and rewrite rules.
- [ ] Peer-review migration SQL and data conversion scripts.
- [ ] Define batch sizes, retry budgets, throttles, and halt thresholds.
- [ ] Run historical/edge-case fixture tests and crash-resume tests.
- [ ] Rehearse backups/restores and confirm RPO/RTO alignment.
- [ ] Brief on-call responders and approve go/no-go criteria.

### 33.2. During Migration

- [ ] Deploy Expand changes before code referencing new structures.
- [ ] Monitor query latency, locks, WAL/undo growth, and replica lag.
- [ ] Throttle backfills within approved resource limits.
- [ ] Track and quarantine bad rows transparently—never hide errors.
- [ ] Keep jobs pauseable with short bounded transactions.
- [ ] Never run Contract drops while legacy writers/consumers remain.
- [ ] Separate broker publishing from DB transactions via outbox patterns.
- [ ] Redact secrets and unapproved PII from progress logs.

### 33.3. After Migration

- [ ] Reconcile data against invariants and conversion rules.
- [ ] Verify error rates, latency, and replication/CDC/search lag.
- [ ] Test both new and still-supported legacy APIs/consumers.
- [ ] Monitor stability across the rollback window before deprecating old paths.
- [ ] Track temporary columns/tables/keys scheduled for cleanup post-contract.
- [ ] Drop legacy schemas only after sign-off and verified backups.
- [ ] Update schema docs, contracts, runbooks, and ownership records.

### 33.4. Decision Authority

Migrations affecting financial invariants or PII require clear sign-off across **engineering leads, product/data owners, and security/operations**. Automated scripts must never unilaterally decide to **drop data, take downtime, or accept lossy conversions**.

## 34. Dangerous Misconceptions

| Misconception | Why It Fails | Accurate Understanding |
| --- | --- | --- |
| "Migration ran without errors, so data is valid." | Can corrupt meaning silently | Verify invariants and reconcile semantics |
| "Renaming a column is just changing a label." | Old apps and consumers still query old names | Handle version skew carefully |
| "Atomic DDL makes rolling deploys safe." | DB and app lifecycles diverge | Use expand–contract |
| "Adding a nullable column is always free." | Engines/versions can take locks or scan | Check engine, version, and load |
| "Add `NOT NULL` first, backfill later." | Legacy rows contain `NULL` | Backfill and verify before tightening |
| "`CHECK x >= 0` blocks `NULL` automatically." | SQL `CHECK` allows `UNKNOWN` | Pair with `NOT NULL` |
| "All SQL DDL statements roll back safely." | Implicit commits vary by DBMS and DDL | Test exact DDL on target engine |
| "Running backfill once is enough." | Legacy writers keep re-introducing drift | Drain old writers + final reconcile |
| "Batch `SKIP LOCKED` returning 0 means done." | Locked rows may simply be skipped | Run global verification post-quiescence |
| "In-memory checkpoints suffice." | Crashes wipe RAM progress | Persist checkpoints + keep idempotent |
| "Scanning past max primary key proves parity." | Legacy writers mutate earlier IDs | Run final mismatch checks |
| "Copying to a new column is always reversible." | Normalizing/rounding discards detail | Retain raw source / clear transforms |
| "`NULL` means one state everywhere." | Unknown vs. N/A vs. unmigrated | Define missing-state semantics |
| "Having a default keeps history accurate." | Arbitrary defaults fabricate facts | Validate business correctness |
| "Matching row counts prove intact relations." | FKs, totals, and mappings can break | Audit integrity and semantic sums |
| "Matching checksums always apply after edits." | Repacked formats change raw bytes | Compare canonical semantic forms |
| "MVCC makes large backfills free of I/O." | New tuple versions spike WAL and vacuum | Measure and throttle batches |
| "`INDEX CONCURRENTLY` has zero prod impact." | Consumes CPU/I/O and leaves invalid indexes on failure | Monitor load and verify index state |
| "Rolling back code rolls back data." | Old binaries can't parse incompatible new data | Plan multi-layer rollbacks |
| "Re-adding a dropped column restores values." | Metadata edits don't resurrect deleted bytes | Rely on verified backups / snapshots |
| "Backups restore without losing any writes." | Point-in-time rewinds lose subsequent commits | Plan RPO/PITR and merge strategies |
| "Deployed v2 means zero v1 writers remain." | Stale workers, crons, and long TXs linger | Inventory and drain actively |
| "Caches notice DB schema edits automatically." | Caches keep serving stale v1 JSON | Version cache keys / migrate safely |
| "Search indexes auto-update after DDL." | Index mappings/docs have separate lifecycles | Reindex and swap aliases explicitly |
| "Exactly-once brokers guarantee once-only effects." | Delivery bounds don't cover external handlers | Keep consumers idempotent end-to-end |
| "Protobuf field names define the wire contract." | Field numbers/tags govern wire decoding | Preserve and reserve tag numbers |
| "Adding fields to JSON never breaks clients." | Strict decoders reject unknown fields | Enforce consumer contract tests |
| "Producer v1 stopped, so drop decoder v1." | Historical replays still emit v1 payloads | Keep legacy adapters during retention |
| "Prefix `/v2/` fixes compatibility automatically." | Old mobile/partner clients stay on `/v1/` | Manage full multi-version lifecycles |
| "Naive timestamps always mean UTC." | Missing timezone metadata leaves ambiguity | Capture source zones and rules |
| "Migrations never expand PII exposure." | Target tables, search, caches, and logs copy PII | Update privacy inventory and cleanup |
| "`processed_rows == total_rows` means finished." | Mismatches, skips, and live mutations exist | Monitor true parity invariants |
| "Zero downtime is mandatory for every migration." | Planned downtime may avoid risky complexity | Balance SLOs, risk, and simplicity |

## 35. Applied Exercises

The exercises below use the chapter's general model. Where SQL appears, **assume PostgreSQL** unless specified otherwise. Never test against live production databases lacking isolated test setups, backups, and authorization.

**Exercise 1 — Schema vs. Data.** Distinguish table schema `users(id, display_name)` from an individual row. Why can changing schema break an application without deleting a single row?

**Exercise 2 — Structural vs. Semantic Change.** How does renaming `price_cents` to `amount_minor` with identical units differ from changing `amount` from VND to USD while keeping the column name? Which causes subtler silent failures?

**Exercise 3 — Backward Compatibility.** Under this lesson's convention, a v2 consumer reading events emitted by a v1 producer demonstrates which compatibility type?

**Exercise 4 — Forward Compatibility.** A v1 consumer safely decoding events emitted by a v2 producer demonstrates which compatibility type?

**Exercise 5 — Version Matrix.** Why isn't testing `producer v2 -> consumer v2` sufficient for rolling deploys? Name the two mixed pairs to check.

**Exercise 6 — JSON and Unknown Fields.** v2 adds optional `locale`, yet v1's strict decoder rejects unknown fields. Is this change forward-compatible for `v2 -> v1`?

**Exercise 7 — Required Fields and Defaults.** A new event requires `country`, missing from old events. Why is defaulting every historical event to `"VN"` potentially wrong?

**Exercise 8 — Numeric Widening.** Reader v1 handles only 32-bit integers while Writer v2 writes 64-bit integers. If v2 writes values exceeding 32-bit bounds, does forward compatibility still hold?

**Exercise 9 — Version Skew.** When rolling 30 API servers from v1 to v2, why can running `ALTER TABLE ... RENAME COLUMN` right after the first server hits v2 break traffic?

**Exercise 10 — Expand–Migrate–Contract.** State the exact order and goal of each of the three phases.

**Exercise 11 — Expand.** Renaming `users.display_name TEXT NOT NULL` to `public_name`: why is adding `public_name TEXT NULL` usually safer as step one than renaming directly?

**Exercise 12 — Legacy Writers.** App v1 writes only `display_name`; App v2 already ran backfill into `public_name`. If v1 updates a name post-backfill, why can reading `public_name` first serve stale data?

**Exercise 13 — Dual-Write.** When `display_name` and `public_name` carry identical meaning, why should bridge apps update both **inside the same transaction** rather than in two separate calls?

**Exercise 14 — Reconciliation.** Write a PostgreSQL query counting rows where `public_name` differs from `display_name`, including cases where one side is `NULL`.

**Exercise 15 — `IS DISTINCT FROM`.** Compare `a <> b` vs. `a IS DISTINCT FROM b` when `a = NULL` and `b = 'Lan'`.

**Exercise 16 — Cutover Readiness.** List at least four preconditions to verify before switching readers onto the new column.

**Exercise 17 — Contract.** Why shouldn't you drop `display_name` immediately once new API servers deploy, without auditing workers, reports, and CDC consumers?

**Exercise 18 — DDL Locks.** Is "adding a nullable column is always free and lockless" true across all DBMS engines and versions? What must you check?

**Exercise 19 — Bulk Backfills.** Why can updating 100 million rows in one `UPDATE` be far riskier than 1,000 paced small transactions? Give at least three reasons.

**Exercise 20 — `SKIP LOCKED`.** A batch using `FOR UPDATE SKIP LOCKED` returns 0 rows. Can you safely conclude backfill is finished? Why?

**Exercise 21 — Checkpointing.** A job commits batch 50 and crashes before saving checkpoint 50. On restarting from batch 50, what property keeps data uncorrupted?

**Exercise 22 — Non-Idempotent Mutations.** Why can't `UPDATE users SET login_count = login_count + 1` be re-executed unconditionally like copying a column?

**Exercise 23 — Keyset Scans.** If a keyset backfill passed `id = 1000` and App v1 updates row `id = 800`, why doesn't scanning `id > 1000` prove reconciliation is complete?

**Exercise 24 — `NULL` vs. Fake Sentinels.** When legacy address text lacks ward details, why is setting `ward = "Unknown Ward"` like a real place name risky? Suggest a cleaner model.

**Exercise 25 — `CHECK` and `NULL`.** In PostgreSQL, does `CHECK (remaining >= 0)` reject `remaining = NULL` on its own? What else is needed?

**Exercise 26 — `UNIQUE`.** Adding `UNIQUE (email_normalized)` hits two user rows normalizing to the same email. Why must you never delete one arbitrarily?

**Exercise 27 — Concurrent Indexes.** Why isn't `CREATE INDEX CONCURRENTLY` a zero-resource operation? In PostgreSQL, can it run inside an explicit transaction block like ordinary DDL?

**Exercise 28 — Primary Key Changes.** When migrating `users.id` from integer to UUID, what components outside the `users` table must also migrate?

**Exercise 29 — Referential Integrity.** Both `orders.user_id_legacy` and `orders.user_id_uuid` are non-`NULL`. Why must you still verify mappings point to matching users?

**Exercise 30 — Currency Conversion.** Legacy data stores `amount = 10.5` without a currency column. Can you multiply by 100 and assume every row represents exact cents?

**Exercise 31 — Timestamps.** Legacy data records `2026-11-29 09:00` with no timezone. Can you assume it means 09:00 UTC? What context is needed?

**Exercise 32 — MVCC Overhead.** Does MVCC make backfilling 100 million rows free of WAL/undo, CPU, and vacuum pressure? Why?

**Exercise 33 — DDL Transactions.** Why shouldn't rollback plans assume every database rolls back `ALTER TABLE` and `CREATE INDEX` identically?

**Exercise 34 — Verification.** Equal row counts before and after migration—does that prove amounts, foreign keys, and mappings are intact? List three extra checks.

**Exercise 35 — Snapshot Consistency.** A mismatch query reads `0` at one timestamp while v1 writers stay live. Can you proceed to `Contract`? Explain.

**Exercise 36 — Restores.** Backup at 10:00, failed migration at 11:00, with 10,000 valid new orders placed in between. What risk comes from rewinding the whole DB to 10:00?

**Exercise 37 — Code Rollbacks.** After dropping `display_name`, can you roll back to App v1 querying `display_name` without altering schemas? Why?

**Exercise 38 — Roll-Forward.** Give an example showing why fixing a conversion bug and moving forward from committed state beats restoring the entire DB to an old snapshot.

**Exercise 39 — Migration History.** Why shouldn't you modify an already-applied shared migration file instead of adding a new migration?

**Exercise 40 — Consumer Replay.** Producer v1 turned off, yet event logs retain v1 messages. Can Consumer v3 safely delete its v1 decoder right away?

**Exercise 41 — Schema Registries.** Why isn't a registry's `"BACKWARD"` tag enough proof that every consumer and producer version stays compatible? What else must you check?

**Exercise 42 — Protobuf Tags.** Why is reusing a deleted Protobuf field number for an unrelated field hazardous?

**Exercise 43 — Event Identity Fields.** Distinguish `schema_version`, `event_id`, and `aggregate_version` in an event message.

**Exercise 44 — API Compatibility.** `GET /users` v2 renames `name` to `public_name` while old mobile clients still read `name`. Describe a non-breaking rollout.

**Exercise 45 — CSV Positional Readers.** A consumer reads CSV columns by position. The producer inserts a new column at index 0 without bumping contracts. What goes wrong?

**Exercise 46 — Caches.** The DB migrated to `public_name`, yet Redis caches JSON containing `display_name`. Name two ways to prevent stale cache bugs.

**Exercise 47 — CDC / Outbox.** What breaks if an app commits DB edits and crashes before publishing its event? How does a transactional outbox help, and what limit remains?

**Exercise 48 — Privacy.** A migration copies PII to a new table and search index. Why is deleting PII only from the legacy table insufficient to prove complete erasure?

**Exercise 49 — Throughput and Time.** A backfill covers 2,400,000 rows averaging 800 rows/sec without pauses. Compute the ideal duration, and explain why it is not a guaranteed ETA.

**Exercise 50 — End-to-End Design.** A service with 50M users and rolling deploys needs `display_name` migrated to `public_name` with zero traffic stoppage. Design the full plan covering **expand, bridge, batched backfill, concurrent-writer drain, final reconciliation, reader cutover, rollback window, contract, caches/CDC, backups, and observability**. List three **NO-GO** criteria.

## 36. Explained Answers

These solutions emphasize **conditions and guarantee boundaries**. Answers valid for PostgreSQL or one specific decoder configuration **do not automatically apply** across all engines and runtimes.

### 36.1. Schemas and Compatibility (Exercises 1–10)

1. A **schema** defines structure and constraints; a **row** stores concrete values following that structure. Renaming or altering columns breaks existing queries, ORMs, reports, and consumers tied to the **old contract**, even with zero deleted rows.
2. Renaming with identical units alters **field identifiers**, whereas changing VND to USD under the same column name causes **silent misinterpretation**, demanding exchange rates, timestamps, and currency codes. Semantic changes without contract changes cause subtler damage than "column not found" errors.
3. **Backward compatibility** under this lesson's convention: **new reader v2** parses data emitted by **old writer v1**.
4. **Forward compatibility**: **old reader v1** parses data emitted by **new writer v2** within contract bounds.
5. Rolling deploys create **overlapping versions**, so check **writer v1 → reader v2** and **writer v2 → reader v1** whenever both directions can occur. Testing solely v2 → v2 misses lagging consumers and historical replays.
6. **No.** Strict v1 decoders reject unknown `locale` fields, breaking **`v2 -> v1`**. First deploy tolerant consumers ignoring unknown properties, or adopt explicit separate versions.
7. Historical users may belong outside Vietnam; hardcoding `"VN"` **fabricates business facts**. Use grounded defaults, trusted metadata enrichment, missing-value adapters, or review flags.
8. **Not guaranteed.** Values outside 32-bit bounds overflow, fail parsing, or misdecode in v1 readers. Widening aids backward compatibility (`v1 -> v2`), yet **never guarantees forward compatibility (`v2 -> v1`)**.
9. Active v1 instances still select `display_name`. Removing the old name via rename breaks v1 queries **immediately** upon DDL commit. **Expand first**, upgrade apps incompatibly-free, and rename/contract last.
10. **Expand:** add new structures without breaking old code. **Migrate:** move data and read/write paths safely under mixed versions. **Contract:** remove legacy structures only after all dependencies and rollback needs expire.

### 36.2. Backfills, Transactions, and Constraints (Exercises 11–27)

11. Adding `public_name TEXT NULL` keeps `display_name` intact for legacy code while letting bridge apps dual-write and backfills run incrementally. Renaming drops the legacy name beneath live code. Still verify DDL **locks and engine version rules**.
12. App v1 can update `display_name` from `"Minh"` to `"Minh Anh"` **after** backfill copied `"Minh"` to `public_name`. Preferring `public_name` early would serve **stale names**; keep reads on `display_name` until v1 writers drain or synchronize differently.
13. Two independent calls can succeed on one and fail on the other, causing divergence. Updating both in **one DB transaction** unifies their commit boundary (while still managing concurrent writes via isolation/versioning).
14. Query:

    ~~~sql
    SELECT count(*) AS mismatched
    FROM users
    WHERE public_name IS DISTINCT FROM display_name;
    ~~~

    `IS DISTINCT FROM` handles `NULL`-aware comparisons cleanly.
15. With `a = NULL` and `b = 'Lan'`, `a <> b` yields **`UNKNOWN` / `NULL`** in three-valued SQL logic, whereas `a IS DISTINCT FROM b` yields **`TRUE`**, counting the mismatch accurately.
16. Required conditions: **zero v1 writers remain**, stale queues won't replay single-column edits, old long transactions finished, **final reconciliation shows zero mismatches**, active writers preserve parity, schema/API/consumer tests pass, and SLO/replica lag remain healthy.
17. Workers, reports, and CDC pipelines may still consume `display_name`; dropping breaks them or historical replays. **Audit dependencies, migrate consumers, observe a stable window, and close the rollback period** first.
18. **No.** Depending on DBMS, version, and defaults, DDL may acquire metadata/table locks, scan/rewrite tables, or stall replication. Check **lock modes, wait timeouts, rewrites, table size, and transactional DDL rules**.
19. Giant `UPDATE`s hold **long locks**, inflate **WAL/undo and MVCC bloat**, spike **replica lag**, carry huge rollback cost, and degrade live traffic. Small batches commit incrementally, pace load, and resume safely.
20. **No.** `SKIP LOCKED` skips busy rows, so returning 0 can mean **every remaining mismatched row was locked**. Verify globally only after writers stabilize.
21. Backfills must be **idempotent** on retry or commit checkpoints atomically inside the same batch transaction. Re-copying an idempotent value stays safe, unlike non-idempotent increments.
22. Re-running `login_count = login_count + 1` adds another `1`, violating idempotency unless guarded by **event IDs, dedup keys, or processed markers**.
23. Forward keyset scans stop re-checking `id <= 1000`, missing late edits from v1 writers. Always follow with **legacy-writer drain and final mismatch reconciliation** (or CDC delta capture).
24. `"Unknown Ward"` masquerades as a **valid address string**. Model explicit `NULL`/sentinel metadata, keep `raw_address`, and mark `NEEDS_REVIEW`.
25. **No.** `CHECK (remaining >= 0)` permits `NULL` because `UNKNOWN` passes SQL `CHECK` checks. Pair **`NOT NULL`** with `CHECK (remaining >= 0)`.
26. Merging/deleting arbitrary user records destroys **orders, ownership, history, and foreign keys**. Establish business-approved deduplication rules, migrate references cleanly, audit merges, and validate before adding `UNIQUE`.
27. **Not free.** Concurrent index builds use CPU/I/O, wait out older transactions, and leave **`INVALID` indexes** on failure. In PostgreSQL, `CREATE INDEX CONCURRENTLY` **cannot execute inside an explicit transaction block**.

### 36.3. Relationships and Recovery (Exercises 28–39)

28. Update **foreign keys (`orders`, `payments`), user-ID events, API/mobile clients, cache keys, indexes, warehouses, authorization rules, backups, and external integrations**. Maintain `legacy_id -> uuid` maps, backfill and verify FKs, and hold dual IDs during overlap.
29. Two non-`NULL` columns can still point to **wrongly matched users** from mapping bugs. Join across verified ID maps, check orphans, validate ownership invariants, and enforce FKs.
30. **No.** `amount = 10.5` lacks currency and minor-unit metadata; different currencies scale by different powers of 10. Require **currency, exponent, and rounding laws** from trusted sources, quarantining unconvertible rows.
31. **No.** Naive local timestamps can come from arbitrary zones with DST gaps or overlaps. Obtain **authoritative source zones and domain rules** before converting to UTC instants.
32. **No.** MVCC maintains isolation via row versions, yet 100M `UPDATE`s still hammer CPU/I/O, WAL/undo, storage growth, and autovacuum/GC. Batch, throttle, and monitor replica lag.
33. Engines and versions differ on **transactional DDL, implicit commits, and locks**—even PostgreSQL excludes `CREATE INDEX CONCURRENTLY` from transaction blocks. Test rollback plans against exact target DDL and engines.
34. **No.** Verify **transformed values against conversion rules `f`**, **FK/orphan counts**, **unique/duplicate keys**, and **`NULL`/exception categories**. Reconcile financial totals per currency alongside row checks.
35. **Not ready.** A v1 writer can mutate `display_name` right after the mismatch query, creating fresh drift. **Drain all v1 writers**, ensure compliant dual-writes, reconcile cleanly, and verify across an observation window first.
36. Rewinding to 10:00 **erases 10,000 legitimate post-10:00 orders** and creates reconciliation drift with external payments/events already fired. Evaluate RPO, PITR side recovery + merging, or roll-forward fixes first.
37. **No.** App v1 queries `display_name`, failing immediately once dropped. Safe code rollback requires keeping compatibility layers alive or restoring both schema and historical data deliberately.
38. Example: 9M rows converted cleanly while 10k rows hit a rounding bug. Keeping preserved source data and checkpoints lets you **patch the formula, reconcile only those 10k rows, and verify**—preserving millions of fresh valid transactions rather than rewinding everything.
39. Migration runners checksum applied files. Editing historical scripts creates **checksum mismatches and environment drift** where staging and production diverge silently. Always add a fresh forward migration.

### 36.4. APIs, Events, Caches, and Operations (Exercises 40–49)

40. **No.** Retained v1 events remain replayable; Consumer v3 still needs **v1 adapters/decoders** or verified event upgraders. Retiring Producer v1 never erases stored historical events.
41. Inspect **reader/writer directionality**, **transitive vs. single-step checks**, default/optional/union rules, and actual consumer strictness. Registries check syntax compatibility, not full domain semantics.
42. Protobuf **field numbers identify fields on the wire**. Reusing an old tag number makes decoders parse historical bytes as the brand-new unrelated field—corrupting data or breaking decoding. Always **`reserve`** removed tags/names.
43. `schema_version` selects the **payload decoder**; `event_id` identifies a **specific event** for deduplication; `aggregate_version` tracks **entity update order**. Keep all three distinct.
44. Keep `name` intact alongside **`public_name`** (or introduce `/v2`), deprecate `name` with clear timelines, track remaining v1 clients, test tolerant vs. strict parsers, and drop `name` only post-sunset.
45. Positional readers shift every column—reading the new column as `id` and `id` as `name` with **silent corruption**. Switch to versioned headers, header-based parsing, and contract tests.
46. Use **versioned cache keys** (e.g., `user:101:v2`) or **dual-schema cache adapters** paired with staged invalidation/TTLs—avoiding sudden mass purges that trigger cache stampedes.
47. **DB commits yet the event disappears**, starving search indexes and consumers. A transactional outbox commits **domain rows + outbox rows atomically**; relays can still crash post-publish and redeliver, so keep consumers idempotent.
48. PII lingers in **new tables, search indexes, caches, logs, exports, temp tables, and backups**. Maintain a full data inventory and per-store deletion/retention plans rather than deleting solely from the legacy table.
49. Ideal duration = \(2{,}400{,}000 / 800 = 3{,}000\) s = **50 minutes** ignoring pauses. Real runtimes depend on **locks, retries, throttling, replica lag, skewed row sizes, validation, network, and concurrent load**—treat 50m only as a baseline estimate.

### 36.5. Comprehensive Design (Exercise 50)

50. A thorough plan:

    **Step 1 — Inventory:** confirm DB version/locks, authoritative column, APIs/workers/crons/CDC, caches/search, historical fixtures, and rollback constraints.

    **Step 2 — Expand:** add `public_name TEXT NULL`; watch locks/latency while keeping reads untouched.

    **Step 3 — Bridge:** deploy code reading `display_name` and writing **both `display_name` and `public_name` in one transaction** while overlapping v1 traffic rolls cleanly.

    **Step 4 — Batched Backfill:** idempotently copy/reconcile in small paced transactions throttled by p95 latency and replica lag, with quarantining and crash resumption.

    **Step 5 — Drain Legacy Writers:** stop v1 APIs, old workers/queues, long transactions, and rogue scripts; never mistake mid-rollout zero mismatches for finished while v1 writers run.

    **Step 6 — Final Reconciliation:** run `public_name IS DISTINCT FROM display_name` post-drain, fix any residual mismatches, and confirm active dual-writers preserve parity.

    **Step 7 — Reader Cutover:** enable reading `public_name` behind a flag, preserve dual-writes across the rollback window, shadow compare parity, and validate query plans.

    **Step 8 — Derived Systems:** upgrade event consumers keeping v1 replay adapters, version/invalidate caches, reindex search into v2 + swap alias, and monitor CDC lag.

    **Step 9 — Safeguards:** test isolated restores, specify RPO/RTO, and keep roll-forward fixes ready.

    **Step 10 — Contract:** once zero dependencies remain and rollback windows expire, tighten constraints and drop `display_name` in its own monitored release.

    **Observability:** row mismatches, error rates, p95/p99 latency, lock waits, WAL/replica lag, backfill throughput, cache/consumer errors, and API shadow parity.

    **Three NO-GO gates:** (a) active v1 writers or incompatible legacy consumers remain; (b) unresolved data mismatches or unapproved anomalies exist; (c) latency/replica lag breach SLOs or verified backups/restores aren't ready (also block Contract if rollback requires the legacy column).

## 37. Self-Assessment Checklist and Conclusion

- [ ] I distinguish **schema, record, contracts, and business invariants**.
- [ ] I understand why stored historical data **outlives any single app version**.
- [ ] I separate **structural changes** from **semantic changes**.
- [ ] I explain **backward** (new reader, old data) and **forward** (old reader, new data) compatibility consistently.
- [ ] I analyze **version skew** across rolling deployments.
- [ ] I know adding JSON fields breaks **strict decoders** rejecting unknown properties.
- [ ] I recognize when **type widening, required fields, defaults, or new enums** break compatibility.
- [ ] I classify risks across **nullable adds, renames, drops, type shifts, constraints, indexes, and FKs**.
- [ ] I can plan **expand–migrate–contract** across multiple staged releases.
- [ ] I know why **reading a new column early while old writers only touch the old column** serves stale values without sync guarantees.
- [ ] I understand **in-transaction dual-writes** help atomicity without replacing concurrency control.
- [ ] I design batched backfills with **throttling, idempotency, and crash resumption**.
- [ ] I know `SKIP LOCKED` returning `0` rows does not guarantee zero work left.
- [ ] I distinguish **row counts, mismatch counts, and semantic verification**.
- [ ] I use `IS DISTINCT FROM` for `NULL`-safe equality checks.
- [ ] I pair **`NOT NULL` and `CHECK`** knowing their separate SQL roles.
- [ ] I plan domain-safe deduplication ahead of adding `UNIQUE` constraints.
- [ ] I account for **locks, I/O, and transaction rules** on large indexes and DDL.
- [ ] I plan FK migrations, dual-ID maps, and cardinality shifts when splitting/merging tables.
- [ ] I recognize lossy/irreversible conversions across currency, timestamps, and addresses.
- [ ] I never treat **MVCC** as free large-scale backfilling.
- [ ] I plan for **partially migrated state** when multi-batch jobs abort mid-run.
- [ ] I test **completeness, ranges, semantics, FKs, uniqueness, and performance**.
- [ ] I distinguish **transaction rollback, code rollback, schema rollback, and data restore**.
- [ ] I know full restores rewind past and **lose valid post-snapshot commits**.
- [ ] I plan **restore drills, PITR, and RPO/RTO**.
- [ ] I know when **roll-forward** beats naive down migrations.
- [ ] I protect migration histories with checksums and never mutate shared applied scripts.
- [ ] I test migrations by upgrading **populated legacy v1 schemas**, not only clean latest setups.
- [ ] I test **concurrent writes, crash/resume, and rollback windows**.
- [ ] I track downstream dependencies across **replica lag, CDC, outboxes, and search indexes**.
- [ ] I keep **legacy event decoders/adapters** across event retention horizons.
- [ ] I distinguish `schema_version`, `event_id`, and `aggregate_version`.
- [ ] I respect format-specific rules across Protobuf tag numbers, Avro schemas, and strict JSON.
- [ ] I account for lagging API and mobile client upgrade cycles.
- [ ] I treat CSV, Parquet, and JSON exports as **versioned data contracts**.
- [ ] I version cache keys and coordinate index migrations cleanly.
- [ ] I track PII copies across new tables, caches, search indexes, logs, and backups.
- [ ] I keep sensitive data out of progress logs.
- [ ] I define **go/no-go gates**, metrics, and halt conditions for production rollouts.
- [ ] I prioritize correctness and risk control over **running migrations as fast as possible**.

**Core takeaway:** safe schema evolution is far more than running one `ALTER TABLE`—it means **preserving accurate reads and writes while data, applications, and derived systems coexist across versions**. **Expand–migrate–contract** cuts risk by adding structures compatibly first, verifying backfills, managing mixed writers/readers explicitly, and dropping old paths only when all dependencies vanish. Backfills require **idempotency, bounded transactions, pause/resume safety, and semantic reconciliation**, integrated cleanly with **backups, rollbacks, CDC, APIs, events, caches, and privacy controls** to protect **the right data, for the right people, at the right time**.
