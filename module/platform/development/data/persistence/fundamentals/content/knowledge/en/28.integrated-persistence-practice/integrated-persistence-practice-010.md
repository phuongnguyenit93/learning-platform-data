# Executing Migrations with Backfill and Compatibility Verification

A Java system currently stores a user's display name in **`profiles.display_name`**. The product team wants to switch to **`profiles.preferred_name`** to unify naming across APIs and data models. The change looks simple: add a column, copy the data, update code, drop the old column. Yet under rolling deployments, for some window **V1 continues reading/writing `display_name` while V2 already reads/writes `preferred_name`**. If an instance of V1 updates a name after the copy runs, the two columns drift apart. A seemingly successful deployment can lose updates, serve stale names, or render rollbacks broken.

This is an **Integrated Persistence Practice** lesson in the **DATA_PERSISTENCE_FUNDAMENTALS** module, applying schemas, SQL, transactions, locks, consistency, Java JDBC, testing, operations, and backups to solve a real data-evolution problem. The goal is not merely writing `ALTER TABLE`, but **guiding the system across multiple compatible versions, backfilling safely under live traffic, verifying data accuracy, and contracting only when conditions are met**.

Examples focus on **PostgreSQL, Spring JDBC, and Flyway**, with illustrative SQL scripts convertible into migration files inside a properly configured project. No script in this lesson executes automatically against production. Deployment stages V1–V4 and sample rows are hypothetical; every system must verify its PostgreSQL version, drivers, migration tools, privileges, load, and recovery plan before applying changes.

## 1. Learning Outcomes

After completing this lesson, learners can:

- Define a **compatibility contract** across application versions V1, V2, V3, V4 and schema phases.
- Design **expand → backfill → validate → contract** migrations without forcing simultaneous upgrades across all instances.
- Separate **schema migrations** (DDL), **data backfills** (batched DML), **application rollouts**, and **cleanup/contraction**.
- Protect data from **legacy writers operating after backfill**, using two-way synchronization during the compatibility window or an equivalent proven strategy.
- Implement and operate bounded-batch, short-transaction backfills using **`FOR UPDATE SKIP LOCKED`**, progress tracking, retries, and completion gates.
- Verify **old/new values match, zero `NULL`s remain, and both old and new read/write paths work**, even under concurrent updates.
- Apply **`NOT VALID` → `VALIDATE CONSTRAINT`** checks and evaluate when to enforce **`NOT NULL`**.
- Build Java/PostgreSQL tests on a real database catching rollout-order and rollback bugs.
- Prepare operational runbooks for observability, handling stalled migrations, throttling backfills, and retiring legacy column access.

## 2. Problem and Business Contract

Suppose a profile service exposes APIs:

~~~text
GET /profiles/{id}       -> current display name
PATCH /profiles/{id}     -> update display name
POST /profiles           -> create new profile
~~~

Before the change:

~~~sql
SELECT id, display_name
FROM public.profiles
WHERE tenant_id = ? AND id = ?;
~~~

Target state:

~~~sql
SELECT id, preferred_name
FROM public.profiles
WHERE tenant_id = ? AND id = ?;
~~~

In this example, **`preferred_name` carries the exact same business meaning as `display_name`**; only the storage contract and Java field name change. That deliberate choice keeps focus on migration mechanics rather than turning the exercise into name splitting or irreversible data transformations.

Mandatory invariants:

1. For every active profile, the name must be **non-`NULL`**.
2. While both columns coexist, committed changes must appear **consistently across both `display_name` and `preferred_name`** once backfill completes.
3. Every write query must enforce **`tenant_id`** and corresponding access rights.
4. A backfill run must never silently **overwrite a newer name** updated by a valid live request.
5. Rolling deployments must not require shutting down all legacy instances at once.
6. Never drop source data until sufficient evidence confirms apps and jobs no longer need it.

**Keeping two columns synchronized does not prevent lost updates between two users.** If two requests try to edit the same profile using stale reads, the system still needs version checks, locks, or business last-writer-wins rules. The migration itself simply guarantees no extra drift arises between the two representations of the same value.

## 3. Four Application Versions in One Migration

| Version | Read Path | Write Path | Schema Prerequisite |
| --- | --- | --- | --- |
| **V1 – legacy** | `display_name` | `display_name` | Old column exists |
| **V2 – transitional** | `COALESCE(preferred_name, display_name)` | `preferred_name` (trigger syncs old column) | Both columns + trigger |
| **V3 – intermediate target** | `preferred_name` | `preferred_name` | `preferred_name` backfilled/validated; old column still kept |
| **V4 – post-contract** | `preferred_name` | `preferred_name` | Old column safely dropped |

These versions need not correspond to monolithic releases; they represent **data-access contracts**. If repositories, batch jobs, and APIs issue different SQL statements, every single one must appear in the compatibility matrix.

While V1/V2 or V1/V3 coexist:

~~~text
V1 instance -- read/write display_name ---+
                                          |
                                          v
                                 PostgreSQL profiles
                            display_name | preferred_name
                                          ^
                                          |
V2/V3 instance -- read/write preferred_name

DB trigger keeps both columns synchronized within the same row transaction.
~~~

This is **one technical pattern for this migration**, not a blanket recommendation to use triggers for every change. Without a trigger, the team needs another proven mechanism—such as verifying **all old writers were retired before treating the new column as authoritative**, or phased dual-writes.

## 4. Preparing the Practice Environment

Components:

| Component | Role |
| --- | --- |
| **Test PostgreSQL** | Executes real DDL, triggers, transactions, and batched backfills |
| **pgJDBC** | JDBC SQL connectivity |
| **Spring JDBC** | Implements V1/V2/V3 repositories and API tests |
| **Flyway** | Tracks versioned schema migration history |
| **JUnit 5 + Testcontainers** | Runs simulated app versions against an isolated PostgreSQL instance |
| **HikariCP / DataSource** | Simulates connection pools and transaction boundaries |
| **Metrics/logs** | Monitors remaining `NULL` counts, errors, throughput, locks, and WAL |

This practice does not require every tool at once; plain JDBC with PostgreSQL and JUnit suffices to prove the logic. In production, **migration execution methods, DDL privileges, and release policies** must align with your actual infrastructure.

### 4.1. Baseline V1 Schema

~~~sql
CREATE TABLE public.profiles (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    display_name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX profiles_tenant_id_id
ON public.profiles(tenant_id, id);

INSERT INTO public.profiles(tenant_id, display_name)
VALUES
    (10, 'An'),
    (10, 'Bình'),
    (20, 'Chi');
~~~

This table is a teaching fixture; real systems need dedicated schemas, role privileges, baseline migrations, and workload-appropriate constraints/indexes. Names are synthetic. **Never run `CREATE TABLE` or `INSERT` straight against production** without an approved plan and authorization.

### 4.2. Initial State Verification Query

~~~sql
SELECT id, tenant_id, display_name
FROM public.profiles
ORDER BY id;
~~~

Expect three profiles across two tenants. **`preferred_name` does not exist yet**; any application version referencing it prior to the expand step will fail.

## 5. Preflight Before Running Schema Changes

Before running any migration, answer:

- How many Java V1 instances, workers, cron jobs, or admin scripts still read/write **`display_name`**?
- Are there any **`SELECT *`** queries mapped by column position or relying on fixed column lists?
- Do any **views, triggers, functions, stored procedures, CDC pipelines, reports, ETL jobs, or read replicas** depend on the column name?
- Are **restorable backups** and a recovery plan ready for DDL or data mistakes?
- How large is the table, is it partitioned, and what are current write rates and long-running transaction durations?
- Will the change affect **RPO, RTO, replication lag, WAL, or locking**?
- Does the Flyway user hold **`ALTER TABLE`, `CREATE FUNCTION`, and `CREATE TRIGGER`** privileges without excessive extra permissions?
- Do PostgreSQL versions across production, staging, and CI match the migration syntax?

Run controlled observations:

~~~sql
SELECT count(*) AS total_profiles
FROM public.profiles;

SELECT relname, n_live_tup, n_dead_tup
FROM pg_stat_user_tables
WHERE relname = 'profiles';
~~~

**`n_live_tup`/`n_dead_tup` are estimated statistics**, not replacements for exact `COUNT`s. Running `COUNT` on a massive table causes noticeable I/O; budget verification runs or use bounded sampling before full scans.

## 6. Overall Rollout Order

~~~text
P0: DB schema V1 + application V1
        |
        v
P1: EXPAND: add nullable preferred_name + sync trigger
        |   V1 continues working
        v
P2: Roll out V2 gradually: fallback reads, writes preferred_name
        |   V1 and V2 can run side by side
        v
P3: BACKFILL: update all legacy rows where preferred_name IS NULL
        |   bounded batches, commits, error/progress tracking
        v
P4: VALIDATE: 0 NULLs, 0 mismatches, constraints validated
        |
        v
P5: Deploy V3: read/write only preferred_name
        |   old column and trigger kept for rollback window
        v
P6: CONTRACT: confirm zero V1/V2/jobs reference old column
        |   drop trigger/function and display_name
        v
P7: V4 + operations/backups aligned with new schema
~~~

**Never lump all phases into one giant SQL migration or transaction.** P1 is a brief schema change; P3 may run for hours or days depending on workload; P4 verifies data; P6 is a breaking change requiring a dedicated approval gate.

## 7. EXPAND Phase: Adding the Column Without Breaking V1

An example Flyway file named **`V2__expand_profile_preferred_name.sql`**:

~~~sql
ALTER TABLE public.profiles
ADD COLUMN preferred_name TEXT;
~~~

This is an **additive** change: V1 keeps using `display_name` undisturbed. In PostgreSQL, adding a nullable column without a `DEFAULT` is typically a fast metadata operation, yet **`ALTER TABLE` still acquires a DDL lock** and can queue behind long-running transactions. Never assume it is always lock-free or instant.

Guidelines:

1. Set **`lock_timeout`** for DDL per deployment policy so blocked migrations fail cleanly.
2. Run a single migration coordinator; avoid multiple instances racing to apply DDL outside Flyway coordination.
3. On lock timeout, inspect blockers and retry per procedure; never kill random backends just because a migration waited.
4. Never apply **`NOT NULL`** when adding the column while legacy rows still lack values.
5. Never drop `display_name` or require V1 SQL changes in the same release.

Post-expand check:

~~~sql
SELECT id, display_name, preferred_name
FROM public.profiles
ORDER BY id;
~~~

On existing rows, **`preferred_name` is currently `NULL`**. That is expected until backfill completes; V2 relies on fallback logic in the meantime.

## 8. Stopping Legacy Writers from Causing Drift During Transition

Suppose you add the column and simply run:

~~~sql
UPDATE public.profiles
SET preferred_name = display_name
WHERE preferred_name IS NULL;
~~~

Moments later, a live V1 instance runs:

~~~sql
UPDATE public.profiles
SET display_name = 'New name from V1'
WHERE id = 1;
~~~

Without synchronization, `preferred_name` retains the **stale value**. V2 reading `preferred_name` serves outdated data even after the backfill reported **100%**.

Therefore, during rolling deployments where V1 still writes, **running backfill and switching reads to the new column is not enough**. One solution in this lesson is a **`BEFORE INSERT OR UPDATE` trigger** performing two-way synchronization inside the DB within the mutating transaction.

## 9. Two-Way Sync Trigger During the Transition Phase

A subsequent SQL migration, e.g. **`V3__sync_profile_names.sql`**:

~~~sql
CREATE OR REPLACE FUNCTION public.sync_profile_name_columns()
RETURNS trigger
LANGUAGE plpgsql
AS $fn$
BEGIN
    IF TG_OP = 'INSERT' THEN
        IF NEW.display_name IS NULL AND NEW.preferred_name IS NULL THEN
            RAISE EXCEPTION
                USING ERRCODE = '23514',
                      MESSAGE = 'profile name is required';
        ELSIF NEW.display_name IS NULL THEN
            NEW.display_name := NEW.preferred_name;
        ELSIF NEW.preferred_name IS NULL THEN
            NEW.preferred_name := NEW.display_name;
        ELSIF NEW.display_name IS DISTINCT FROM NEW.preferred_name THEN
            RAISE EXCEPTION
                USING ERRCODE = '23514',
                      MESSAGE = 'profile name columns disagree';
        END IF;
    ELSE
        IF NEW.display_name IS DISTINCT FROM OLD.display_name
           AND NEW.preferred_name IS DISTINCT FROM OLD.preferred_name THEN
            IF NEW.display_name IS DISTINCT FROM NEW.preferred_name THEN
                RAISE EXCEPTION
                    USING ERRCODE = '23514',
                          MESSAGE = 'conflicting profile name writes';
            END IF;
        ELSIF NEW.display_name IS DISTINCT FROM OLD.display_name THEN
            NEW.preferred_name := NEW.display_name;
        ELSIF NEW.preferred_name IS DISTINCT FROM OLD.preferred_name THEN
            NEW.display_name := NEW.preferred_name;
        ELSIF NEW.preferred_name IS NULL THEN
            -- Touching an un-backfilled legacy row: sync immediately on UPDATE.
            NEW.preferred_name := NEW.display_name;
        END IF;
    END IF;

    RETURN NEW;
END;
$fn$;

CREATE TRIGGER profiles_sync_name_columns
BEFORE INSERT OR UPDATE ON public.profiles
FOR EACH ROW
EXECUTE FUNCTION public.sync_profile_name_columns();
~~~

**This trigger is a teaching pattern for a semantics-preserving column rename**, not a universal template for arbitrary data migrations. It handles `INSERT` and `UPDATE` from both V1 and V2 and rejects any statement attempting to write two conflicting values simultaneously.

### 9.1. Case-by-Case Breakdown

| Operation | Expected Outcome |
| --- | --- |
| V1 `INSERT` setting only `display_name` | Trigger populates `preferred_name` before `display_name` `NOT NULL` check |
| V2 `INSERT` setting only `preferred_name` | Trigger populates `display_name` so V1 can still read it |
| V1 `UPDATE` changing only `display_name` | Trigger copies new value to `preferred_name` |
| V2 `UPDATE` changing only `preferred_name` | Trigger copies new value to `display_name` |
| `UPDATE` setting both columns to the same value | Accepted |
| `UPDATE` setting both columns to different values | Rejected with explicit error |
| Un-backfilled legacy row (`preferred_name IS NULL`) updated on unrelated column | Trigger fills `preferred_name` from `display_name` |
| Backfill copies `display_name` into `preferred_name` | Both values match; trigger preserves consistency |

**`IS DISTINCT FROM`** is essential because comparing **`NULL`** with `=` yields `UNKNOWN`. Using NULL-safe comparison ensures un-backfilled rows behave cleanly.

### 9.2. Limitations and Costs

- Triggers add write latency and complexity; measure timing, replication/WAL volume, and bulk-import behavior.
- Triggers **do not prevent last-writer-wins** across two users concurrently editing a name; add **version checks/optimistic locking** if concurrent overwrites must be rejected.
- Writers using `COPY`, bulk SQL, stored procedures, or elevated privileges need dedicated testing; **never disable triggers** during imports/backfills without an equivalent safeguard.
- Align string normalization, `NULL` rules, whitespace, and encoding; this example assumes identical type and meaning.
- Once migration finishes, remove the trigger **only after zero writers depend on the old column**, never prematurely just to save CPU.

## 10. SQL Smoke Tests Immediately After EXPAND

In a **dedicated test database**, run:

~~~sql
-- Create via V1 contract.
INSERT INTO public.profiles(tenant_id, display_name)
VALUES (10, 'Old API insert')
RETURNING id, display_name, preferred_name;

-- Create via V2 contract.
INSERT INTO public.profiles(tenant_id, preferred_name)
VALUES (10, 'New API insert')
RETURNING id, display_name, preferred_name;

-- Update like V1; trigger must sync both columns.
UPDATE public.profiles
SET display_name = 'Updated from legacy'
WHERE tenant_id = 10 AND display_name = 'Old API insert'
RETURNING id, display_name, preferred_name;

-- Update like V2; trigger must sync both columns.
UPDATE public.profiles
SET preferred_name = 'Updated from new'
WHERE tenant_id = 10 AND preferred_name = 'New API insert'
RETURNING id, display_name, preferred_name;
~~~

For every `RETURNING` statement, verify both columns match. This is a smoke test **on fixtures**, never production data. In production, rely on application checks and safe telemetry rather than inserting dummy rows into live user tables without cleanup.

Test conflicting writes:

~~~sql
-- Must fail on test data because the two values disagree.
INSERT INTO public.profiles(tenant_id, display_name, preferred_name)
VALUES (10, 'A', 'B');
~~~

After a PostgreSQL exception inside a transaction, always **`ROLLBACK`** (or roll back to a proper savepoint) before executing further SQL on that connection.

## 11. Java V1 Code: Legacy Column Contract

Minimal JDBC repository:

~~~java
import org.springframework.jdbc.core.JdbcTemplate;

public final class ProfileRepositoryV1 {
    private final JdbcTemplate jdbc;

    public ProfileRepositoryV1(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public String getName(long tenantId, long id) {
        return jdbc.queryForObject(
            """
            SELECT display_name
            FROM public.profiles
            WHERE tenant_id = ? AND id = ?
            """,
            String.class, tenantId, id);
    }

    public int rename(long tenantId, long id, String name) {
        return jdbc.update(
            """
            UPDATE public.profiles
            SET display_name = ?
            WHERE tenant_id = ? AND id = ?
            """,
            name, tenantId, id);
    }
}
~~~

V1 code is unaware of `preferred_name`, yet keeps working after EXPAND because the old column remains and the trigger syncs writes. **`tenantId` must come from authenticated/authorized context**, never blindly trusted from client headers. This snippet omits full validation, optimistic versioning, and not-found error mapping.

## 12. Java V2 Code: Fallback Reads, New-Column Writes

~~~java
import org.springframework.jdbc.core.JdbcTemplate;

public final class ProfileRepositoryV2 {
    private final JdbcTemplate jdbc;

    public ProfileRepositoryV2(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public String getName(long tenantId, long id) {
        return jdbc.queryForObject(
            """
            SELECT COALESCE(preferred_name, display_name)
            FROM public.profiles
            WHERE tenant_id = ? AND id = ?
            """,
            String.class, tenantId, id);
    }

    public int rename(long tenantId, long id, String newName) {
        return jdbc.update(
            """
            UPDATE public.profiles
            SET preferred_name = ?
            WHERE tenant_id = ? AND id = ?
            """,
            newName, tenantId, id);
    }
}
~~~

**`COALESCE`** ensures V2 reads un-backfilled legacy rows cleanly. When V2 writes `preferred_name`, the trigger updates `display_name` in the same transaction so V1 observes the change after commit.

When V2 inserts a new row:

~~~sql
INSERT INTO public.profiles(tenant_id, preferred_name)
VALUES (?, ?);
~~~

The `BEFORE INSERT` trigger must be active to populate **`display_name`**, because V1 schema still enforces **`display_name NOT NULL`**.

Notes:

- V2 **must deploy only after P1 adds the column and P1/P2 enables the trigger**. Querying `preferred_name` prior to DDL throws undefined-column errors.
- Fallback reads handle only un-backfilled rows; they do not synchronize writes from **active V1 writers**.
- If V2 uses JPA entity mappings, check **dynamic updates, dirty checking, and `INSERT` column lists** so the ORM never accidentally writes conflicting values to both columns.
- Keep HTTP response structures compatible for clients rather than changing HTTP contracts and DB columns simultaneously unless necessary.

## 13. Pairwise Compatibility Matrix

| Schema / App | V1 | V2 | V3 |
| --- | --- | --- | --- |
| S0: `display_name` only | **Pass** | **Fail**: missing `preferred_name` | **Fail** |
| S1: both columns + trigger, partial backfill | **Pass** | **Pass** via `COALESCE` + trigger | **Not ready**: contains `NULL`s |
| S2: both columns + trigger, backfill & validation done | **Pass** | **Pass** | **Pass** |
| S3: `preferred_name` only | **Fail** | **Fail** because V2 references `display_name` in `COALESCE` | **Pass** |

This matrix is a **contract to prove with tests**, not just a theoretical table. Specifically, V2 **still depends on the old column when reading**, so **never contract while any V2 instance remains running**, even if all rows are backfilled and V2 writes only the new column.

To avoid getting trapped during rollbacks, maintain an **observation window** before dropping the old column on every breaking change.

## 14. BACKFILL: Splitting Millions of Rows into Small Batches

Once the trigger is active and V2 can roll out, existing V1 rows still have `preferred_name IS NULL`. Backfill in batches:

~~~sql
WITH batch AS (
    SELECT id
    FROM public.profiles
    WHERE preferred_name IS NULL
    ORDER BY id
    LIMIT 500
    FOR UPDATE SKIP LOCKED
)
UPDATE public.profiles AS p
SET preferred_name = p.display_name
FROM batch
WHERE p.id = batch.id
  AND p.preferred_name IS NULL
RETURNING p.id;
~~~

Execute this inside **a short transaction**, then `COMMIT`. Repeat until no missing rows remain.

**Why `SKIP LOCKED`?**

- If a live request is currently updating a profile, backfill does not wait on its lock; it skips that row and picks it up in a later pass.
- Multiple backfill workers can avoid contending on the exact same rows when orchestration is properly designed.
- Updating the locked row reads **`display_name` at the moment of `UPDATE`**; combining the row lock with the trigger prevents overwriting an active update.

**`SKIP LOCKED` does not create a global snapshot and does not guarantee strict scan order.** It fits idempotent backfill jobs, never pagination APIs needing stable ordering or consistent snapshots.

### 14.1. Mistakes to Avoid

~~~sql
-- Never run across a huge table in one single transaction:
UPDATE public.profiles
SET preferred_name = display_name
WHERE preferred_name IS NULL;
~~~

One massive `UPDATE` holds huge numbers of row locks, floods WAL, spikes replication lag, consumes disk, and takes ages to roll back on failure. Measure row size and throughput in a comparable environment before picking batch sizes.

~~~sql
-- UNSAFE while legacy writers run without synchronization:
UPDATE public.profiles
SET preferred_name = display_name;
~~~

Never blindly overwrite rows that already have `preferred_name`. Filter **`WHERE preferred_name IS NULL`** so you never accidentally revert newer data or paper over conflicting states.

## 15. Java JDBC: Executing One Batch in a Transaction

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class ProfileBackfill {
    private final DataSource source;

    public ProfileBackfill(DataSource source) {
        this.source = source;
    }

    public int runOneBatch(int batchSize) throws SQLException {
        if (batchSize < 1 || batchSize > 1000) {
            throw new IllegalArgumentException("batchSize out of bounds");
        }

        String sql = """
            WITH batch AS (
                SELECT id FROM public.profiles
                WHERE preferred_name IS NULL
                ORDER BY id
                LIMIT ?
                FOR UPDATE SKIP LOCKED
            )
            UPDATE public.profiles AS p
            SET preferred_name = p.display_name
            FROM batch
            WHERE p.id = batch.id
              AND p.preferred_name IS NULL
            """;

        try (Connection connection = source.getConnection()) {
            connection.setAutoCommit(false);
            try {
                int updated;
                try (PreparedStatement st =
                             connection.prepareStatement(sql)) {
                    st.setInt(1, batchSize);
                    st.setQueryTimeout(20);
                    updated = st.executeUpdate();
                }
                connection.commit();
                return updated;
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
~~~

This class executes **a single batch**, not the whole scheduler. Real systems need worker limits, deadlines, observability, cancellation, progress tracking, and load-based throttling. **`setQueryTimeout`** is a per-JDBC-statement driver timeout, not an overall job deadline.

If `COMMIT` loses its response due to a network error, the caller may not know whether the batch committed. Because this operation **writes `preferred_name` only when `NULL`** and the trigger syncs updates, rerunning the batch is safe under this lab's rules; even so, always verify DB state rather than assuming every ETL step is automatically idempotent.

## 16. Orchestration and Backfill Completion Criteria

A worker can loop `runOneBatch(500)`, throttling down when PostgreSQL or replicas face load, while emitting metrics. However, **`updated = 0` alone does not prove completion**: if remaining `NULL` rows are currently locked by active transactions, `SKIP LOCKED` skips all of them.

A solid workflow:

1. Run batches, commit, and record **`rows_updated`, `elapsed_ms`, `retries`, `SQLSTATE`**.
2. When consecutive runs return 0, stop busy-looping and inspect the real backlog:

~~~sql
SELECT count(*) AS pending
FROM public.profiles
WHERE preferred_name IS NULL;
~~~

3. If rows remain, wait/backoff and retry or investigate long-held locks; do not mark complete.
4. Once `pending = 0`, check for **mismatches** between the columns and verify live V1/V2 traffic.
5. Maintain an **observation window** after hitting 0 to catch stray writers or trigger anomalies before tightening constraints.

Note that **full-table `COUNT`s** incur heavy I/O on large tables. Space them sensibly—avoid running `COUNT` after every 500-row batch. Track progress via job metrics continuously, reserving exact `COUNT` checks for scheduled validation gates.

## 17. Verifying Data Before Declaring Backfill Complete

A job reporting **`processed = total snapshot rows`** does not prove all rows stayed clean under concurrent writers. Write explicit verification queries:

~~~sql
SELECT
    count(*) AS total,
    count(*) FILTER (
        WHERE preferred_name IS NULL
    ) AS missing_new_name,
    count(*) FILTER (
        WHERE preferred_name IS DISTINCT FROM display_name
    ) AS mismatched_names
FROM public.profiles;
~~~

Once backfill and triggers work properly, expect:

~~~text
missing_new_name = 0
mismatched_names = 0
~~~

**`IS DISTINCT FROM`** catches single-sided `NULL`s that plain `=`/`<>` miss under SQL three-valued logic (`TRUE`/`FALSE`/`UNKNOWN`). Any mismatched row signals a bug to investigate rather than silently picking one column to mask it.

To inspect specific offending rows in a test DB or authorized investigation:

~~~sql
SELECT id, tenant_id, display_name, preferred_name
FROM public.profiles
WHERE preferred_name IS DISTINCT FROM display_name
ORDER BY id
LIMIT 100;
~~~

In production, user names are personal data. Expose row details only to authorized roles and never dump raw names into metrics, traces, or logs; metrics need only counts and trends, while diagnostic queries require proper access controls and retention.

### 17.1. Verify Behavior, Not Just Totals

Static data checks won't catch a dormant legacy writer waking up minutes later. Verify:

- **V1 `INSERT`** with `display_name` only: trigger populates `preferred_name`.
- **V2 `INSERT`** with `preferred_name` only: trigger populates `display_name`.
- **V1 `UPDATE` on an already-backfilled row**: `preferred_name` updates accordingly.
- **V2 `UPDATE`**: `display_name` updates accordingly.
- **Concurrent V1 and V2 `UPDATE` on the same row**: once both commit, both columns match.
- **Conflicting `UPDATE` setting differing values**: rejected by design.
- **`DELETE` and tenant-scoped reads**: no authorization bypass or data leak.
- **Post-deploy V1/V2 apps**: no undefined-column errors, unexpected `NULL`s, or severe query plan regressions.

**Two-column synchronization** differs from **business update ordering**. If V1 and V2 update the same field concurrently, the final value follows the DB commit order. To prevent overwriting another user's edits, add optimistic `version` checks or conflict workflows.

## 18. Tightening Data Constraints Safely

Only after backfill finishes and zero `NULL`s/mismatches are verified should you move from soft invariants to hard constraints. In PostgreSQL:

~~~sql
ALTER TABLE public.profiles
ADD CONSTRAINT profiles_preferred_name_present
CHECK (preferred_name IS NOT NULL) NOT VALID;

ALTER TABLE public.profiles
VALIDATE CONSTRAINT profiles_preferred_name_present;
~~~

**`NOT VALID`** adds the `CHECK` without immediately scanning all legacy rows, yet **still enforces the constraint on all new `INSERT`/`UPDATE`s**. If an un-backfilled row with `preferred_name IS NULL` has an unrelated column updated, our trigger populates `preferred_name` before the constraint executes; even so, finishing backfill first minimizes risk.

**`VALIDATE CONSTRAINT`** verifies existing rows. It scans the table and acquires appropriate locks, yet typically impacts live writes far less than DDL needing exclusive locks. Test your PostgreSQL version, duration, and live load; **never call it universally lock-free**.

Once validated and eligible, set the column `NOT NULL`:

~~~sql
ALTER TABLE public.profiles
ALTER COLUMN preferred_name SET NOT NULL;
~~~

On recent PostgreSQL versions, a validated `CHECK` proving `preferred_name IS NOT NULL` can allow `SET NOT NULL` to skip a full table scan; still, this step acquires a **DDL lock** and varies by version. Never assume it is always instantaneous on huge tables.

### 18.1. Enforcing Equality Across Both Representations

During the migration window, to have the DB reject any write causing drift after backfill:

~~~sql
ALTER TABLE public.profiles
ADD CONSTRAINT profiles_name_columns_equal
CHECK (preferred_name IS NOT DISTINCT FROM display_name) NOT VALID;

ALTER TABLE public.profiles
VALIDATE CONSTRAINT profiles_name_columns_equal;
~~~

This constraint documents the contract that both columns carry the same meaning. **The trigger performs synchronization**, while **`CHECK`** catches bugs if any path writes conflicting values or alters the trigger improperly.

Remember before adding this constraint: any special script or bulk import bypassing the trigger will have mismatched `UPDATE`/`INSERT`s rejected. **Fail-fast protects correctness**, provided your runbook and tests prevent deployment surprises.

## 19. V3: Switching Exclusively to the New Column After Validation

Once data is validated, V3 reads and writes only `preferred_name`:

~~~java
import org.springframework.jdbc.core.JdbcTemplate;

public final class ProfileRepositoryV3 {
    private final JdbcTemplate jdbc;

    public ProfileRepositoryV3(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public String getName(long tenantId, long id) {
        return jdbc.queryForObject(
            """
            SELECT preferred_name
            FROM public.profiles
            WHERE tenant_id = ? AND id = ?
            """,
            String.class, tenantId, id);
    }

    public int rename(long tenantId, long id, String newName) {
        return jdbc.update(
            """
            UPDATE public.profiles
            SET preferred_name = ?
            WHERE tenant_id = ? AND id = ?
            """,
            newName, tenantId, id);
    }
}
~~~

V3 **never references `display_name`** in any SQL statement. During rolling deployment across V1/V2/V3, the old column and trigger remain intact, so:

- V1 keeps reading/writing `display_name`.
- V2 keeps reading `COALESCE` and writing `preferred_name`.
- V3 reads/writes `preferred_name` exclusively.
- The trigger keeps both columns consistent until the transition ends.

**Never contract right when the first V3 pod starts.** Verify every instance, background job, task queue, batch tool, consumer, and rollback requirement is free of the old column. Any lingering V2 instance will break once `display_name` is dropped.

## 20. CONTRACT: Dropping the Old Column Only When Dependencies Are Gone

After an observation period and confirming all code paths use `preferred_name` exclusively, an illustrative contract migration:

~~~sql
BEGIN;

DROP TRIGGER profiles_sync_name_columns
ON public.profiles;

DROP FUNCTION public.sync_profile_name_columns();

ALTER TABLE public.profiles
DROP COLUMN display_name;

COMMIT;
~~~

If you added the equality `CHECK` constraint from section 18, drop that dependency before `DROP COLUMN`:

~~~sql
ALTER TABLE public.profiles
DROP CONSTRAINT IF EXISTS profiles_name_columns_equal;
~~~

**The exact contract order** must drop the equality `CHECK` **before** dropping `display_name` (in the same transaction if desired). Do not blindly copy the first block while forgetting active dependencies. A complete script when that constraint exists is:

~~~sql
BEGIN;

ALTER TABLE public.profiles
DROP CONSTRAINT IF EXISTS profiles_name_columns_equal;

DROP TRIGGER profiles_sync_name_columns ON public.profiles;
DROP FUNCTION public.sync_profile_name_columns();
ALTER TABLE public.profiles DROP COLUMN display_name;

COMMIT;
~~~

In production, inspect **views, functions, other triggers, indexes, grants, RLS policies, and downstream consumers** for references to `display_name`. Remaining dependencies either block `DROP COLUMN` or break consumers post-deploy. **Never use `CASCADE` blindly to wipe dependencies**; audit each object and owner explicitly.

Contract DDL can require strong locks. Schedule appropriately, set `lock_timeout`, watch blockers, and plan aborts if locks fail rather than causing an outage behind an old transaction.

### 20.1. Why Contraction Usually Has No Instant Rollback

Once `display_name` is dropped, V1 and V2 **can no longer run their SQL**. Rolling back application binaries to V1 or V2 immediately fails. Moreover, re-adding an empty `display_name` column does not magically restore its historical data, constraints, indexes, and behavior.

Hence contraction is a distinct release milestone: **closing the rollback window to legacy binaries**, backed by verified backups and proof no callers depend on the old schema.

## 21. Flyway: Separating Versioned Migrations from Operational Backfills

Illustrative file layout:

~~~text
db/migration/
  V1__create_profiles.sql
  V2__expand_profile_preferred_name.sql
  V3__sync_profile_names.sql
  V4__add_preferred_name_constraints.sql
  V5__contract_display_name.sql
~~~

**These are example filenames, not files to create in this repository.** Real projects often use timestamps or team-standard prefixes. Mind the gating order: **V4 must run only after backfill finishes**, and **V5 only after V3 is fully rolled out**. If applications auto-run all pending Flyway migrations on startup, bundling V4/V5 prematurely in the same artifact can execute them **before data/rollout gates pass**.

A clean rollout sequence:

1. Apply expand schema (V2, V3) via the migration coordinator.
2. Deploy V2 application.
3. Run a **separate checkpointed/monitored backfill job**—never embed millions of `UPDATE`s inside a default single-transaction Flyway script.
4. Once data validation passes, release V4 constraint migration.
5. Deploy V3 application fully, verify zero legacy dependencies, and close the V1/V2 rollback window.
6. Only then release V5 contraction.

Flyway records DDL migration history; it **does not prove backfill accuracy or that old app instances are gone**. Record progress and gate evidence externally via job metrics, change logs, or managed coordination tables.

**Never edit a versioned migration that has already executed** in an environment as a “quick fix.” Issue a new versioned migration per process and maintain valid checksum/history records; never tamper with production migration history directly.

## 22. Handling Backfill While Applications Keep Writing

Consider this sequence:

~~~text
T0: Row id=42, display_name='An', preferred_name=NULL.
T1: Backfill worker locks id=42.
T2: V1 wants to set display_name='New An', waits on row lock.
T3: Backfill sets preferred_name='An', COMMITs.
T4: V1 executes UPDATE display_name='New An'.
    Trigger in V1's transaction sets preferred_name='New An'.
T5: V1 COMMITs.

Final state: both columns = 'New An'.
~~~

If the order flips:

~~~text
T1: V1 updates display_name='New An' and trigger populates preferred_name.
T2: V1 COMMITs.
T3: Backfill worker queries WHERE preferred_name IS NULL.
    Row is no longer in the backfill set.
~~~

**Both schedules preserve the expected outcome** thanks to the trigger and `WHERE` predicate. Without the trigger, the first schedule could leave `preferred_name` stale after V1's update.

### 22.1. Never Backfill by Reading Old Rows into Java and Running Unconditional `UPDATE`s

An anti-pattern:

~~~text
SELECT id, display_name FROM profiles   (reads 10,000 rows)
... Java processes for 2 minutes ...
UPDATE profiles SET preferred_name = ? WHERE id = ?
~~~

Between `SELECT` and `UPDATE`, the user's name may have changed. Without version/state checks, Java writes **stale values** into `preferred_name`. In this practice, let the database **read `display_name` at `UPDATE` time while holding the row lock inside a short transaction**. If Java transformation is unavoidable, use version CAS or dedicated snapshot/reconciliation logic.

### 22.2. Never Disable Triggers to Speed Up Backfills

Disabling triggers breaks synchronization during concurrent V1/V2 writes and requires elevated privileges. Before sacrificing any safeguard for throughput, establish and test an equivalent concurrency-safe alternative. In zero-downtime migrations, **correctness comes first**.

## 23. JUnit 5 and Testcontainers: Compatibility Testing on Real DBs

Java test skeleton using PostgreSQL Testcontainers:

~~~java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class ProfileMigrationCompatibilityIT {
    @Container
    static PostgreSQLContainer<?> database =
            new PostgreSQLContainer<>("postgres:16")
                    .withDatabaseName("profile_migration")
                    .withUsername("test_user")
                    .withPassword("test_password");

    private Connection connect() throws Exception {
        return DriverManager.getConnection(
                database.getJdbcUrl(),
                database.getUsername(),
                database.getPassword());
    }

    @Test
    void oldWriterAndNewReaderSeeSameValue() throws Exception {
        // Fixture/bootstrap runs V1, V2, and V3 SQL migrations
        // before this test, e.g. via Flyway in @BeforeAll.
        try (Connection oldConnection = connect();
             Connection newConnection = connect()) {

            long id;
            try (PreparedStatement insert = oldConnection.prepareStatement(
                    """
                    INSERT INTO public.profiles(tenant_id, display_name)
                    VALUES (10, 'An') RETURNING id
                    """);
                 ResultSet rs = insert.executeQuery()) {
                assertTrue(rs.next());
                id = rs.getLong(1);
            }

            try (PreparedStatement rename = oldConnection.prepareStatement(
                    """
                    UPDATE public.profiles SET display_name = ?
                    WHERE tenant_id = ? AND id = ?
                    """)) {
                rename.setString(1, "An from V1");
                rename.setLong(2, 10L);
                rename.setLong(3, id);
                assertEquals(1, rename.executeUpdate());
            }

            try (PreparedStatement read = newConnection.prepareStatement(
                    """
                    SELECT display_name, preferred_name
                    FROM public.profiles
                    WHERE tenant_id = ? AND id = ?
                    """)) {
                read.setLong(1, 10L);
                read.setLong(2, id);
                try (ResultSet rs = read.executeQuery()) {
                    assertTrue(rs.next());
                    assertEquals("An from V1", rs.getString(1));
                    assertEquals("An from V1", rs.getString(2));
                }
            }
        }
    }
}
~~~

**This skeleton does not run standalone as-is**: supply Testcontainers/JUnit/pgJDBC dependencies, run Flyway migrations **before the test**, and isolate fixtures between tests. Do not run contract migration V5 inside this test, as it intentionally tests coexistence of old and new columns.

Testcontainers exercises **real PostgreSQL** instead of mocks or H2, yet does not reproduce production load, IAM, replication, disk I/O, or deployment topology. Pair CI integration tests with staging rehearsals.

## 24. Testing Two Concurrent Writers

A test should prove the invariant that **both columns always match after commit**, even when V1 and V2 update the same row concurrently:

~~~text
Fixture: id=42, display_name=preferred_name='Start'

Worker A:
  Independent Connection A
  UPDATE profiles SET display_name='Legacy write' WHERE id=42

Worker B:
  Independent Connection B
  UPDATE profiles SET preferred_name='New write' WHERE id=42

Coordinator:
  CountDownLatch or CyclicBarrier starts both workers together.
  Wait for both commits via Future.get(timeout).
  Read via fresh Connection C.

Assertion:
  display_name = preferred_name.
  Final value is in {'Legacy write', 'New write'}.
~~~

**Never hard-assert that Worker A or B must win** unless you explicitly control commit ordering. PostgreSQL serializes both row updates via row locks; the trigger keeps the paired column synchronized. When both users alter the same logical field concurrently, last-commit wins unless you add **version checks** or preconditions per business requirements.

Concurrency tests must also:

- Open **two independent connections**, ensuring a pool of at least size 2.
- Coordinate via **`CountDownLatch` with timeouts**, never `Thread.sleep`.
- Set statement/transaction timeouts for deadlock/failure safety.
- Use dedicated fixture IDs and **commit seed data before workers read**.
- Close threads, connections, and transactions in `finally` if assertions fail.
- Verify final state on a **fresh** connection, avoiding stale caches or snapshots.

## 25. Mandatory CI Matrix Before Release

| Test | Schema | App/Flow | Expected Outcome |
| --- | --- | --- | --- |
| T1 | S0 legacy | V1 | Create, read, update work |
| T2 | S1 expanded | V1 | No errors; trigger syncs new writes |
| T3 | S1 expanded, legacy `NULL` rows present | V2 | `COALESCE` reads work; updates stay synced |
| T4 | S1 expanded, active backfill | V1 + V2 | Zero drift under concurrent writes |
| T5 | S2 validated | V1 + V2 + V3 | All three read/write per contract |
| T6 | S2 validated | V3 | Zero references to `display_name` anywhere |
| T7 | S3 contracted | V3/V4 | Works using `preferred_name` only |
| T8 | S3 contracted | V1/V2 | **Expected incompatibility**; confirms rollback window closed |
| T9 | S1/S2 | Backfill crashes midway | Safe to resume; reaches `NULL=0`/`mismatch=0` |
| T10 | S1/S2 | Two competing writers | Columns stay consistent; version conflicts behave right if used |
| T11 | S1/S2 | `NULL` payload or conflicting two-column write | Constraint/trigger rejects per contract |
| T12 | S1/S2 | Legacy imports/batches/consumers | None bypass triggers or write wrong column |

**This matrix does not require running every version inside one JVM.** Older releases can run as separate containers/binaries against Flyway-staged schemas using real fixtures and API/DB assertions.

Keep four concerns distinct:

- **Compatibility tests**: does app version X work against schema stage Y?
- **Data correctness tests**: is stored data valid and synchronized?
- **Performance tests**: do query latency, locks, WAL, and throughput stay within bounds?
- **Operational tests**: does migration resume after crashes and throttle safely under DB load?

Before deploying, require evidence across **all four groups**, not just green compilation and a migration dry run.

## 26. Fault Injection and Backfill Resumability

A batched backfill must survive crashes cleanly. Test steps:

1. Seed 2,000 legacy rows before expand (`preferred_name` initially `NULL`).
2. Run schema expand and trigger.
3. Run **one batch of 500** and `COMMIT`.
4. Simulate worker crash or process restart.
5. Start a new worker and continue updating **`WHERE preferred_name IS NULL`**.
6. Once batches stop finding work, verify **`pending = 0`** and **`mismatch = 0`**.
7. Re-run the whole job once more; confirm no valid values are corrupted.

Additional faults to test:

| Fault Point | Expected Behavior |
| --- | --- |
| Worker crashes before `COMMIT` | Transaction rolls back; skipped rows get picked up on next run |
| Worker crashes after `COMMIT` before recording metrics | Safe to rerun job; metrics catch up |
| Connection lost on `COMMIT` response | Never guess; check DB and rerun idempotently |
| Row held under a long lock | `SKIP LOCKED` skips it; job revisits later without finishing early |
| Trigger throws error | Batch rolls back and logs `SQLSTATE`; never suppresses drift |
| Replica lag exceeds threshold | Backfill throttles/pauses rather than accelerating |
| Query hits `statement_timeout` | Batch rolls back, backs off, retries within budget |
| V1 instance updates post-backfill | Trigger updates `preferred_name`, leaving zero drift |
| V3 deployed before validation | Blocked by gate; if violated, locate `NULL` rows and roll back code |
| Contracted while V2 remains | Prevented by gate beforehand; never ignored |

Key rule: **a committed batch does not roll back when a subsequent batch fails**. That is why migration operations must be **idempotent** and progress-tracked rather than relying on one giant transaction wrapping millions of rows.

## 27. Resource Control When Backfilling Large Tables

Every batch imposes cost on PostgreSQL:

- `UPDATE` creates new MVCC row versions and generates **dead tuples**.
- WAL volume rises, replicas can lag, and backup/archive storage needs headroom.
- Indexes covering modified columns incur maintenance overhead depending on HOT updates and page fill.
- Transactions hold row locks until `COMMIT`; oversized batches increase contention.
- Autovacuum needs room to reclaim dead tuples; unrelated long transactions hinder cleanup.
- CPU, I/O, and backfill pool connections compete with live API traffic.

Initial tuning parameters **to test** (not fixed defaults):

~~~text
batch size:         100–500 rows, tuned to payload and I/O
workers:            start with 1, scale only if throughput/lag remain healthy
statement timeout:  calibrated to measured p99 batch time and operational deadline
sleep/backoff:      tuned to lock waits, WAL rate, and replica lag
pause thresholds:   pool pending, replica lag, WAL disk, error rate
~~~

Measure **rows/sec, batch p95/p99 latency, transaction duration, lock waits, WAL bytes, replica lag, dead tuples, and API latency**. Fast batches on a 1,000-row test never prove a 100-million-row production run has the same footprint.

**Size batches by both row count and row byte size.** For wide `TEXT`, `JSON`, or `BLOB` rows, 500 rows can hit far harder than our simple profile table.

## 28. PostgreSQL DDL Risks and Lock Boundaries

Schema statements needing explicit planning:

| Operation | Risk Profile | Control |
| --- | --- | --- |
| `ADD COLUMN` nullable | Can queue behind metadata/DDL locks | `lock_timeout`, brief run, preflight |
| `CREATE TRIGGER`/`FUNCTION` | Alters write path; can wait for locks | Immediate V1/V2 smoke tests post-migration |
| `ADD CHECK ... NOT VALID` | Begins enforcing on new writes | Run post-backfill/gate per plan |
| `VALIDATE CONSTRAINT` | Scans table, consumes I/O | Watch load/lag; rehearse in staging |
| `SET NOT NULL` | DDL lock; may scan depending on version | Verify validated `CHECK` and rollout plan |
| `DROP COLUMN` | Breaks compatibility with older apps | Only after full inventory and rollback window closure |
| `CREATE INDEX` | Affects writers; `CONCURRENTLY` has tx rules | Run as an independent migration when needed |

If the target state actually needs a new index on `preferred_name`, consider:

~~~sql
CREATE INDEX CONCURRENTLY profiles_preferred_name_idx
ON public.profiles(preferred_name);
~~~

**`CREATE INDEX CONCURRENTLY` cannot execute inside a standard PostgreSQL transaction block**. Many migration frameworks require flagging such migrations non-transactional; configure Flyway accordingly. The build still consumes resources and can leave an invalid index if it fails; monitor and clean up before retrying.

In this column-rename demo, no `WHERE` clause filters on `preferred_name`, so **no name-only index is needed by default**. Unnecessary indexes slow down both live writes and the backfill.

## 29. Phased Rollbacks Without Assuming Reversible DDL

| When Failure Strikes | What Can You Do? | Constraints |
| --- | --- | --- |
| After EXPAND, V1 still active | Leave unused new column; fix trigger or pause V2 rollout | Never reflexively wipe old data |
| V2 fails during partial rollout | Roll V2 back to V1 while keeping both columns + trigger | V1 needs old column and working trigger |
| Backfill stalls midway | Pause job, keep schema, fix cause, resume idempotently | Committed batches remain |
| Validation fails | Hold gate; locate `NULL`s/mismatches and root cause | Do not apply `NOT NULL` or deploy V3 until fixed |
| V3 fails before contract | Roll V3 back to V2 or V1 per matrix | Old column + trigger must still exist |
| After contract dropped `display_name` | **Cannot roll back directly to V1/V2** | Needs forward-fix or dedicated recovery plan |

Never run a table-wide **`UPDATE preferred_name = display_name`** to “roll back data” while new writers are active—you will overwrite valid updates. Before contraction, both columns stay synced via the trigger; the safest application rollback is **reverting binaries to V1 on the expanded schema**, not reversing the backfill data.

When a schema migration breaks something, prefer a **controlled roll-forward** if data and dependencies remain intact; reach for backup/PITR restores only after weighing all valid transactions committed after the restore target. Restoring an entire database rolls back unrelated business transactions too.

## 30. Compatibility Verification Is More Than HTTP 200

A `GET` returning `200` from a cache can mask database breakage. Verify:

- **Read-after-write**: V1 writes, V2/V3 read matching committed data on primary per contract.
- **Write-after-read**: V2 updates, V1 reads accurately while legacy window lasts.
- **Cross-tenant isolation**: tenant 10 cannot read or modify tenant 20 profiles.
- **`NULL`/empty/Unicode**: values satisfy constraints and never truncate accented Vietnamese characters.
- **Concurrency**: V1 and V2 update the same row concurrently without creating drift.
- **Schema rollback compatibility**: old binaries run cleanly on expanded schema before contraction.
- **ORM/JPA**: entity mappings (`@Column`, `@Version`), flush/clear behavior, and query caches drop legacy column references before contraction.
- **Prepared statement caches**: monitor and recycle pooled statement caches across rollouts.
- **CDC/ETL/reporting**: update downstream schema consumers per plan, not just Java APIs.
- **Replicas**: replica lag means replica reads alone cannot prove immediate post-write sync.

**Compatibility spans binary, schema, and data**, not just Java types versus SQL column types.

## 31. Progress Observability and Release Gates

Minimum dashboard:

| Phase | Signals | Gate Condition |
| --- | --- | --- |
| Expand | Applied migration version, DDL lock wait, errors | V1 stays healthy; trigger smoke tests PASS |
| V2 rollout | SQL errors, API p99, active app versions, mismatches | V1/V2 coexist cleanly without regressions |
| Backfill | Rows updated, batches/sec, pending count, failures | Steady progress without overloading DB |
| Validate | `NULL` count, mismatch count, constraint state | Zero defects and validation PASS |
| V3 rollout | V3 readiness, remaining V1/V2 pods, dependency audit | All paths exclusively use `preferred_name` |
| Contract | Zero legacy queries, approved rollback closure | Zero binaries/jobs/reports touch old column |
| Post-contract | DB errors, business metrics, backup restore proof | No missing-column errors; business stable |

Alert immediately when:

- **`preferred_name IS DISTINCT FROM display_name`** turns non-zero after reaching 0.
- Backfill stops making progress while `pending > 0`.
- Lock waits, WAL disk usage, or replica lag cross workload limits.
- Missing-column, constraint-violation, or timeout `SQLSTATE`s rise post-deploy.
- V1/V2 instances linger near the contract gate.

Instead of polling **`SELECT COUNT(*)`** every second on massive tables, drive alerts from job progress metrics, error events, and periodic reconciliation scans. For sensitive data, keep personal names and per-user tenant IDs out of logs and telemetry labels.

## 32. Verified Deployment Runbook

~~~text
CHANGE: rename profiles.display_name -> preferred_name
OWNER: migration team + SRE + application team
SCOPE: PostgreSQL primary, Java API, consumers, reports
PRECONDITION:
  Backup/restore plan rehearsed
  Schema/DB version verified
  Single migration coordinator
  V1 health/API baseline recorded

PHASE 1 - EXPAND
  Deploy ADD preferred_name + sync trigger
  Verify V1 INSERT/UPDATE/SELECT and zero mismatches
  If errors: halt V2 rollout, fix via new migration

PHASE 2 - V2
  Canary V2 -> rolling V2
  Verify V1/V2 coexistence, pool health, SQL errors
  Keep legacy column for rollback

PHASE 3 - BACKFILL
  Launch batch 100–500 job with bounded workers
  Monitor pending/rows per sec/WAL/lag/locks
  Pause if thresholds exceeded
  Run until pending = 0; run reconciliation

PHASE 4 - VALIDATE
  missing_new_name = 0
  mismatched_names = 0
  ADD CHECK NOT VALID, VALIDATE; SET NOT NULL once approved
  Record DB/app verification results

PHASE 5 - V3
  Deploy V3 referencing preferred_name only
  Monitor through rollback window
  Inventory: API, batch, analytics, CDC, legacy workers

PHASE 6 - CONTRACT (separate release decision)
  Confirm zero V1/V2 apps or legacy SQL remain
  Accept closing direct V1/V2 binary rollback
  Drop equality constraint, trigger/function, display_name
  Verify V3/V4 and backup/restore on target schema

CLOSE:
  Archive migration versions, metrics, errors, owners, timestamps
  Document lessons learned and completion sign-off
~~~

Every phase needs an **owner, approver, deadline, stop/rollback criteria, and authorized operator**. Advance phase by phase through explicit gates; never pack P1–P6 into one automated script with no pause to observe and halt.

## 33. Design Mistakes to Avoid

| Mistake | Risk | Better Approach |
| --- | --- | --- |
| Renaming column via `RENAME` alongside deploy | Breaks running V1 instances missing old column | Expand two columns and contract behind a gate |
| Running one copy `UPDATE` without sync | V1 writes post-backfill make `preferred_name` stale | Trigger or dual-write sync during compatibility window |
| Adding `NOT NULL` during EXPAND | Legacy rows lack values; migration/writes fail | Add nullable first, backfill, validate, then `NOT NULL` |
| V2 reads `preferred_name` without fallback | Un-backfilled legacy rows return `NULL` | `COALESCE` or backfill gate prior to V2 |
| Backfilling millions of rows in one transaction | Massive locks, WAL, and rollback overhead | Bounded batches, short commits, rate limiting |
| Stopping when `SKIP LOCKED` returns 0 rows | Remaining `NULL` rows may just be locked | Check `pending` separately and retry |
| Copying stale values in Java over minutes | Overwrites recent live updates | `UPDATE` in DB using row locks and fresh reads |
| Disabling triggers to speed up imports | V1/V2 writes diverge columns | Keep safeguards or use proven sync alternative |
| Testing only one app version | Misses rolling-deploy incompatibilities | Test V1/V2/V3 × schema matrix |
| Running `SELECT COUNT` after every batch | Unnecessary I/O on huge tables | Track job metrics + periodic reconciliation scans |
| Contracting while V2 still runs | `COALESCE` still references `display_name` | Audit all code paths before `DROP` |
| Editing checksums on already-applied Flyway scripts | Loses schema history integrity | Issue a new migration version per workflow |
| Trusting H2 tests for Postgres semantics | Different MVCC, locking, and DDL rules | Use real PostgreSQL via Testcontainers |
| Ignoring CDC/ETL/reporting | Downstream consumers break post-contract | Inventory all data dependencies |
| Rolling back to V1 after `DROP COLUMN` | V1 queries fail on missing `display_name` | Close rollback window intentionally before contract |
| Checking only HTTP `200` | Caches or unused paths hide broken queries | Test reads, writes, constraints, jobs, and DB invariants |

## 34. Practice Exercises and Self-Check Questions

### Exercise 1. Safe Ordering

You must add **`preferred_name`** to a 2-million-profile table receiving live V1 traffic. Should you deploy V2 before running `ADD COLUMN`?

**Hint:** No. Run EXPAND schema + trigger first, smoke-test V1, then deploy V2 with fallback reads.

### Exercise 2. Why Isn't Backfill Alone Enough?

After updating `preferred_name` on all rows, V1 still writes `display_name`. Give an example of a row going stale.

**Hint:** V1 renames a profile from A to B; without sync, `preferred_name` stays A and V2 serves stale data.

### Exercise 3. `NULL` in the New Column

Why avoid setting `preferred_name NOT NULL` immediately during `ADD COLUMN`?

**Hint:** Legacy rows lack values yet. Add nullable, backfill, validate, then tighten constraints.

### Exercise 4. Two-Way `INSERT`

V2 inserts only `preferred_name`, while `display_name` is still `NOT NULL`. How does compatibility with V1 hold?

**Hint:** The `BEFORE INSERT` trigger populates `display_name` before constraints run; verify in real transaction tests.

### Exercise 5. Concurrent `UPDATE`s

V1 and V2 update the same profile's name concurrently. What does the trigger guarantee, and what does it not?

**Hint:** Both columns match inside the transaction; it does not replace version checks for preventing business lost updates.

### Exercise 6. `SKIP LOCKED`

The backfill worker gets 0 rows, yet a verification query finds 12 rows with `preferred_name IS NULL`. Is backfill finished?

**Hint:** No. Those rows may be locked or held by active transactions; back off and retry without passing the gate.

### Exercise 7. Backfill Idempotency

A job commits 500 rows and crashes. Should you reset every row's `preferred_name` back to `NULL` to restart cleanly?

**Hint:** No. Process only remaining `NULL` rows, keep committed batches, and verify zero mismatches at the end.

### Exercise 8. `NOT VALID` Constraints

Does `CHECK preferred_name IS NOT NULL NOT VALID` allow a new `INSERT` with `preferred_name` set to `NULL`?

**Hint:** Not by default; `NOT VALID` skips scanning existing rows when added, yet still enforces the rule on all new `INSERT`/`UPDATE`s.

### Exercise 9. V2 After Contraction

V2 writes `preferred_name` and reads `COALESCE(preferred_name, display_name)`. Will it still run after `DROP display_name`?

**Hint:** No. V2's SQL still references the dropped column.

### Exercise 10. Application Snapshot Risk

A backfill selects 1,000 rows into Java, transforms them for 2 minutes, and writes `preferred_name` from those values. How can it break?

**Hint:** Users may have updated `display_name` in between; Java overwrites with stale reads. Prefer DB-side `UPDATE`s under row locks and conditions.

### Exercise 11. Rollbacks

V3 hits a bug before contraction while the trigger still syncs the old column. Can you roll back to V2? What about after contraction?

**Hint:** Before contraction, yes per the matrix; after dropping `display_name`, V2 cannot roll back directly.

### Exercise 12. Flyway and Backfills

Should you put a 100-million-row `UPDATE` and `DROP COLUMN` inside one Flyway startup migration?

**Hint:** No. Separate DDL, batched operational backfills, and gated contraction.

### Exercise 13. CI Matrix

A test running V3 against schema S3 passes. Does that prove rolling deployment of V1/V2/V3 on S2 is safe?

**Hint:** No. Test every active version-schema pair across reads, writes, and concurrency.

### Exercise 14. PostgreSQL Load

Backfill throughput rises, yet replica lag spikes and API p99 degrades. What should you do?

**Hint:** Pause/throttle the worker, reduce batch size/concurrency, and inspect WAL/I/O/locks. Never speed up blindly just watching percentage completion.

### Exercise 15. Security

A backfill job runs as superuser and logs every `display_name` for debugging. What are the problems?

**Hint:** Excessive privileges and PII leakage. Use least-privilege roles, log bounded counts/IDs cleanly, and enforce retention.

## 35. Migration Acceptance Checklist

1. **Goal:** confirmed both columns share meaning, or designed explicit loss-free transformations?
2. **Invariants:** `NULL`, mismatch, tenant scope, concurrency, and update ordering defined?
3. **Inventory:** all APIs, batches, consumers, reports, views, triggers, and CDC checked?
4. **Backups:** verified restorable backup and DDL/data-corruption recovery plan ready?
5. **EXPAND:** strictly backward-compatible additions; V1 smoke tests PASS?
6. **Sync:** mechanism in place preventing post-backfill V1 writes from leaving stale values?
7. **V2:** fallback reads and new writes active, referencing no unadded columns?
8. **Backfill:** bounded batches, short transactions, rate limits, metrics, pause/resume ready?
9. **Races:** tested old/new writers concurrently both during and after backfill?
10. **Progress:** never treating 0 rows under `SKIP LOCKED` as done without checking `pending`?
11. **Data checks:** `missing_new_name = 0`, `mismatched_names = 0`, sample discrepancies investigated?
12. **Constraints:** `CHECK NOT VALID`/`VALIDATE`, `NOT NULL`, and lock behavior planned?
13. **V3:** uses `preferred_name` exclusively, with no `COALESCE` fallback left anywhere?
14. **Contract:** zero V1/V2/jobs/legacy SQL left; legacy binary rollback window intentionally closed?
15. **Flyway:** migration history valid without running contraction prematurely?
16. **Performance:** DB locks, WAL, replication lag, bloat, autovacuum, and pools monitored?
17. **Testing:** real PostgreSQL, version × schema matrix, fault injection, concurrency, and correctness?
18. **Security:** least-privilege roles, tenant isolation, log redaction, auditing, and retention?
19. **Release gates:** explicit owners, thresholds, approvals, and stop/rollback decisions?
20. **Post-deploy:** V4 verified healthy, zero legacy-column queries, and new-schema backups verified?

## 36. Summary

**Executing a migration with backfill and compatibility verification** is a multi-phase rollout process, never a lone `ALTER TABLE` or `UPDATE`. In our **`display_name → preferred_name`** example, you must **EXPAND** so V1 stays functional, **synchronize old and new writes** across the rolling-deployment window, **BACKFILL** in short-transaction idempotent batches, **VALIDATE** data and constraints, deploy code using the new column exclusively, and only then **CONTRACT**.

The hardest bugs rarely hide in the initial copy SQL—they emerge in transition windows: V1 writing after backfill, workers crashing mid-batch, lagging replicas, V2 fallback reads, mismatched triggers/constraints, or premature contraction while old callers linger. Prove safety using a **compatibility matrix, real PostgreSQL tests, reconciliation queries, fault injection, and release gates**, keeping the rollback window open until ready for breaking changes. A migration succeeds only when **data is accurate, old and new applications honor contracts, failures recover cleanly, and operational load stays bounded**—not merely when a migration CLI reports success.
