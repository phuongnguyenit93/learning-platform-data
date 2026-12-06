# Compatibility When Multiple Application Versions Run Concurrently

When deploying a new version of a Java service via rolling deployment, old and new instances may serve requests concurrently for minutes or even longer. During that window, both versions access **the same database**, yet do not necessarily share expectations about column names, enum values, constraints, event formats, or write behavior. A schema change that passes in test environments can still take down production if it breaks the running version.

This lesson belongs to the **Data Evolution** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Learners design Java persistence layers from data modeling, schemas, queries, indexes, and transactions through isolation, connection error handling, security, backups, and performance. This topic focuses on **compatibility contracts across multiple application versions sharing data**, using PostgreSQL, JDBC, JPA/Hibernate, and migration workflows as examples. SQL statements and rollout sequences must be verified against actual DBMS and deployment tool versions before production use.

## 1. Learning Objectives

After this lesson, learners can:

- Explain why **rolling deployments, blue-green deployments, canary releases, rollbacks, and slow consumers** create windows where multiple versions coexist.
- Distinguish **read compatibility, write compatibility, schema compatibility, and data-semantic compatibility**.
- Design an **expand → migrate/backfill → switch → contract** roadmap instead of breaking contracts in a single deploy.
- Build a **compatibility matrix** across old/new applications, schemas, and data, including rollback cases.
- Identify risks of **column renames, `NOT NULL`, enums, defaults, dual-writes, bulk updates, caches, events, and APIs**.
- Implement field renaming in SQL and Java with explicit read/write stages.
- Organize batched data migrations, manage concurrency, track progress, and set safe phase-closing criteria.
- Test multiple versions concurrently and recognize when **rolling back by redeploying the old binary is no longer possible**.

## 2. Why Can Multiple Versions Access One Database Simultaneously?

Picture a system with four API instances sharing PostgreSQL:

~~~text
Load balancer
  |
  +-- API A: version 1.8  ----+
  +-- API B: version 1.8  ----+--> PostgreSQL primary
  +-- API C: version 1.9  ----+        |
  +-- API D: version 1.9  ----+        +--> replica/cache/consumers
~~~

During deployment, version 1.8 can still read and write while 1.9 is running. Rolling deployments are not the only source of overlap:

- **Canary:** a small share of requests routes to the new version while most stay on the old version.
- **Blue-green:** two application clusters may operate concurrently during testing/traffic shifting.
- **Slow scale-down or shutdown:** old instances finish in-flight requests, transactions, or jobs.
- **Rollback:** an old binary is restored after the schema has already changed.
- **Workers/consumers:** batches, scheduled jobs, message consumers, or BI tools may deploy slower than APIs.
- **Mobile/offline clients:** API or event contracts can remain active far longer than one backend release cycle.

Therefore, **"new code deployed" does not mean all read/write paths use the new contract**. Identify precisely which parties still depend on old data.

## 3. Defining Compatibility at the Right Scope

A safely evolving system must answer two directions:

1. **Does the old application continue operating against the new schema/data?**
2. **Does the new application work while data is still produced by the old application?**

| Compatibility Type | Verification Question | Failure Example |
| --- | --- | --- |
| **Schema read** | Does old SQL still find expected tables/columns/types? | `DROP COLUMN` while old binaries still `SELECT` that column |
| **Schema write** | Do old `INSERT`/`UPDATE`s satisfy new constraints and defaults? | Adding `NOT NULL` without default while old `INSERT` omits it |
| **Data format** | Can new code read data created by old code, and vice versa? | Changing JSON from string to object when old consumers only parse strings |
| **Semantics** | Do new values carry meanings old code handles accurately? | Adding an order status unknown to an old Java enum |
| **Transactions & concurrency** | Do concurrent writes from two versions violate invariants? | One version dual-writes while the other updates one column, causing divergence |
| **Caches/events** | Do caches, projections, and old consumers understand new data? | New event removes a field required by old consumers |
| **Rollback** | Can we revert to the old build without losing or misreading new data? | New build writes values unrepresentable in the old schema |

**Changes that cause zero SQL errors are not guaranteed business-compatible.** For instance, old code receives a new status **UNKNOWN** and silently treats the order as completed: the app stays up yet produces wrong results. Compatibility must be verified at the **behavioral** layer too.

## 4. The Version Matrix Is Part of the Deployment Plan

Never test only "new code + new schema". During rolling deployment, at least these pairs can exist:

| Application Version | Unmigrated Schema | Expanded Schema | Contracted Schema (Old Removed) |
| --- | --- | --- | --- |
| **N-1 (old)** | Usually works | **Must work** during overlap | Can fail; must not contract while N-1 remains |
| **N (transitional)** | Depends on features used | Must work | Safe only if old parts are no longer accessed |
| **N+1 (target)** | Usually not guaranteed | Can work behind feature switches | Works once data is properly converted |

A real matrix should go deeper than three columns. Also check:

- **Old build reading data written by new build.**
- **New build reading data written by old build.**
- **Both builds writing the same row under concurrent load.**
- **Rolling back code without rolling back schema.**
- **Unprocessed data in replicas, caches, jobs, and events.**

A helpful deployment rule: **every intermediate state permitted to appear in production must be verified**. Reject plans that work only if every service flips version within the same millisecond.

## 5. The Expand – Migrate – Contract Workflow

This schema evolution pattern preserves compatibility while binaries coexist:

~~~text
Stage 0: Old schema and old app
        |
        v
EXPAND: Add new structure, keep old structure intact
        |
        v
DEPLOY: Transitional app reads/writes under old and new contracts
        |
        v
MIGRATE: Convert existing data, check discrepancies
        |
        v
SWITCH: Read/write new data only after all old writers stop
        |
        v
CONTRACT: Remove old structure once zero consumers use it
~~~

Three key points:

**Expand** favors additive, compatible changes such as nullable columns or new tables. This is not the time to drop old columns.

**Migrate** may involve updating how apps write data, backfilling old rows, and reconciling. Never assume a fast SQL migration solves everything while old writers keep mutating data.

**Contract** runs only with proof that all binaries, jobs, reports, caches/projections, and accepted rollback paths stopped using the old contract. Deletion is where things easily become **non-rollbackable via old binaries**.

Depending on scale, one logical change may span multiple app releases and DB migrations. That is intentional design, not a failure to "clean the schema" in a single sprint.

## 6. Running Example: Renaming a Column Without Downtime

Suppose **customer_profiles** has **display_name**. The product team wants the new data-layer name **public_name**. Both APIs and workers run old versions.

Initial schema:

~~~sql
CREATE TABLE customer_profiles (
    tenant_id    BIGINT NOT NULL,
    customer_id  BIGINT NOT NULL,
    display_name TEXT NOT NULL,
    version      BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, customer_id)
);
~~~

Old version **V1**:

~~~sql
-- Read:
SELECT display_name
FROM customer_profiles
WHERE tenant_id = ? AND customer_id = ?;

-- Write:
UPDATE customer_profiles
SET display_name = ?,
    version = version + 1
WHERE tenant_id = ? AND customer_id = ?
  AND version = ?;
~~~

**Do not immediately run `RENAME COLUMN` and deploy V2.** Once PostgreSQL renames it, any running V1 instance selecting/updating **display_name** fails requests.

A compatible rollout using application versions:

| Application | Reads Which Field? | Writes Which Field? | Purpose |
| --- | --- | --- | --- |
| **V1 (legacy)** | `display_name` | `display_name` | Existing running behavior |
| **V2 (transitional)** | `display_name` | **both columns in same UPDATE/INSERT** | Coexists with V1, preserves old read source |
| **V3 (read-switched)** | `public_name` | **both columns** | Coexists with V2 after V1 stops and reconciliation passes |
| **V4 (new)** | `public_name` | `public_name` | Coexists with V3 after old-column constraints are safely relaxed |

**Note:** The table assumes name updates are guarded via **version** or suitable conflict rules. While V1 remains, **`display_name` is the canonical read source**; switch reads to **public_name** only after V1 stops writing and data is fully synced.

## 7. Expand: Add the Column Without Breaking V1

First migration:

~~~sql
ALTER TABLE customer_profiles
ADD COLUMN public_name TEXT;
~~~

At this point:

- **display_name** stays intact with its type and constraints.
- **public_name** permits `NULL` so V1 `INSERT`s omitting the new column stay valid.
- V1 keeps reading/writing **display_name**.
- V2 can start using **public_name** once the migration finishes and the compatible app deploys.

**Do not start with:**

~~~sql
-- UNSAFE example while V1 still runs:
ALTER TABLE customer_profiles RENAME COLUMN display_name TO public_name;
~~~

Or:

~~~sql
-- Breaks V1 INSERTs if no default exists and old writers omit the column:
ALTER TABLE customer_profiles ADD COLUMN public_name TEXT NOT NULL;
~~~

Adding a nullable column in PostgreSQL is typically cheaper than migrating all data, yet **`ALTER TABLE` still acquires schema locks** and can block behind long transactions. Measure lock duration, set sensible lock timeouts, and test on adequately sized datasets. "Additive" means **contract-compatible**, not **zero operational risk**.

### 7.1. Minimum Deployment Order

~~~text
1. Verify all V1 builds still run after ADD COLUMN.
2. Execute expand migration successfully.
3. Only afterward deploy V2 that starts writing public_name.
4. Let V1 and V2 coexist during rolling/canary rollout.
~~~

Deploying V2 ahead of the migration causes V2's SQL referencing the missing column to fail. Enforce ordering automatically in the pipeline rather than relying on deployer memory.

## 8. V2: Write Both, Still Read the Old Column

To coexist with V1, V2 **dual-writes the same row**:

~~~sql
UPDATE customer_profiles
SET display_name = :newName,
    public_name = :newName,
    version = version + 1
WHERE tenant_id = :tenantId
  AND customer_id = :customerId
  AND version = :expectedVersion
RETURNING version;
~~~

Here **:name** parameters illustrate framework named-parameter syntax; plain JDBC uses **?**. Both columns update in **one UPDATE statement** inside one transaction; if the transaction rolls back, both changes roll back.

When V2 reads:

~~~sql
SELECT display_name, version
FROM customer_profiles
WHERE tenant_id = :tenantId AND customer_id = :customerId;
~~~

**Why doesn't V2 read `public_name` yet?** Because V1 can still update **display_name** without updating the new column. During overlap, `public_name` can be stale or `NULL`. Reading the new field too early returns wrong data even when all SQL succeeds.

### 8.1. Spring `JdbcTemplate` Example in V2

~~~java
import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class ProfileNameRepositoryV2 {
    private final JdbcTemplate jdbc;

    public ProfileNameRepositoryV2(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public record NameVersion(String name, long version) {}

    public NameVersion read(long tenantId, long customerId) {
        return jdbc.queryForObject(
            """
            SELECT display_name, version
            FROM customer_profiles
            WHERE tenant_id = ? AND customer_id = ?
            """,
            (rs, row) -> new NameVersion(
                rs.getString("display_name"),
                rs.getLong("version")),
            tenantId, customerId);
    }

    public long rename(long tenantId, long customerId,
                       String newName, long expectedVersion) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Invalid name");
        }
        List<Long> updated = jdbc.query(
            """
            UPDATE customer_profiles
            SET display_name = ?,
                public_name = ?,
                version = version + 1
            WHERE tenant_id = ? AND customer_id = ?
              AND version = ?
            RETURNING version
            """,
            (rs, row) -> rs.getLong(1),
            newName, newName, tenantId, customerId, expectedVersion);

        if (updated.size() != 1) {
            throw new IllegalStateException(
                "Record missing or concurrent update occurred");
        }
        return updated.get(0);
    }
}
~~~

This example assumes **PostgreSQL** (due to `RETURNING`) and a properly configured DataSource/transaction manager. **`jdbc.query(...)`** on `UPDATE RETURNING` returns one row on success; in multi-step services, place this call inside the **use-case-encompassing transaction**, never treating the `RETURNING` value as already committed.

V1 must also handle concurrency properly. When both versions use **version**, a writer acting on a stale read is rejected or forced to re-read instead of silently overwriting. **Dual-write does not automatically prevent lost updates or business conflicts**.

## 9. Race When V1 and V2 Write Concurrently

Suppose after V2 writes `"Binh"`, an old V1 receives a request changing it to `"Minh"`:

~~~text
V2: UPDATE display_name='Binh', public_name='Binh'
V2: COMMIT

V1: UPDATE display_name='Minh'   (unaware of public_name)
V1: COMMIT

State:
  display_name = 'Minh'
  public_name  = 'Binh'
~~~

The two columns **diverge** without any SQL failing. If V2 reads **`COALESCE(public_name, display_name)`**, it returns `"Binh"`—wrong compared to the canonical state V1 just wrote.

Thus during V1 + V2 overlap:

1. **Read `display_name`**; do not prefer the new column yet.
2. V2 writes both columns to reduce later conversion volume.
3. Preliminary background backfills may run, yet **never declare conversion finished** while V1 can write.
4. Switch read sources only after all V1 instances and legacy write paths stop, then **reconcile** one last time.

If business needs force V2 to read the new field immediately while V1 still runs, a design with real coordination is needed—such as triggers ensuring old UPDATEs also update the new column, or a shared write service. **Triggers can help, yet demand testing for ordering, recursion, permissions, performance, and rollback**; never assume app dual-write alone suffices.

## 10. Batched Backfill: Converting Existing Data

After expand, historical rows have `public_name = NULL`. Updating the whole table in one statement can cause giant transactions, lock waits, WAL, replication lag, and bloat:

~~~sql
-- Suitable only when data is small / impact is verified:
UPDATE customer_profiles
SET public_name = display_name
WHERE public_name IS NULL;
~~~

On large tables, **batch**, observe load, and commit between batches. Example PostgreSQL batch:

~~~sql
WITH batch AS (
    SELECT tenant_id, customer_id
    FROM customer_profiles
    WHERE public_name IS DISTINCT FROM display_name
    ORDER BY tenant_id, customer_id
    LIMIT 500
    FOR UPDATE SKIP LOCKED
)
UPDATE customer_profiles AS p
SET public_name = p.display_name
FROM batch AS b
WHERE p.tenant_id = b.tenant_id
  AND p.customer_id = b.customer_id;
~~~

A worker runs this in short transactions, commits per batch, throttles rate, and stops when zero rows need updating. **`SKIP LOCKED`** avoids waiting on rows locked by other transactions; it does not automatically guarantee all rows were processed. Loop, count updated rows, and run a final reconciliation scan.

Technical notes:

- **`ORDER BY + LIMIT`** may need matching indexes/scan ordering. The primary key here is **`(tenant_id, customer_id)`**.
- **`IS DISTINCT FROM`** handles `NULL`, safer than **`<>`** when columns may be `NULL`.
- Each UPDATE still generates WAL and I/O pressure; watch replication lag, lock waits, vacuum, and rows per pass.
- With multiple backfill workers, design sharding/assignment, progress tracking, and rerunnability; never assume `SKIP LOCKED` cannot miss rows.
- While V1 still writes, an already-backfilled row **can diverge again** afterward. Backfilling in this phase reduces backlog rather than confirming completion.
- On real datasets with type conversions or irreversible normalization, define mappings, invalid-value handling, and recovery rather than blindly copying columns.

## 11. Reconcile After Old Writers Stop

The prerequisite for switching the read source to **public_name** is **zero V1 writers** or jobs/consumers updating only `display_name`.

Once that condition is verified:

~~~sql
-- Check how many mismatched rows remain:
SELECT count(*) AS mismatched_rows
FROM customer_profiles
WHERE public_name IS DISTINCT FROM display_name;
~~~

Rerun batched backfill for mismatched rows, then check:

~~~sql
SELECT count(*) AS mismatched_rows
FROM customer_profiles
WHERE public_name IS DISTINCT FROM display_name;
-- Target: 0, at an appropriate observation point.
~~~

**A count of 0 at one instant is insufficient** if old write paths remain. To close the phase, combine operational evidence: zero V1 instances, upgraded workers, drained in-flight V1 transactions, and audited write paths capable of touching the old schema.

While V2 keeps writing both columns with the same value, subsequent updates stay consistent. If bulk SQL or dedicated triggers exist, verify they follow the same write contract.

## 12. V3: Switch Read Source After Data Syncs

Once **V1 stops writing completely** and backfill/reconciliation meet criteria, deploy V3:

~~~sql
-- V3 reads new column:
SELECT public_name, version
FROM customer_profiles
WHERE tenant_id = ? AND customer_id = ?;

-- V3 still writes both to coexist with V2:
UPDATE customer_profiles
SET display_name = ?,
    public_name = ?,
    version = version + 1
WHERE tenant_id = ? AND customer_id = ?
  AND version = ?;
~~~

While V2 and V3 coexist:

- **V2 reads `display_name`; V3 reads `public_name`.**
- **Both V2 and V3 write the same value to both columns in one statement/transaction.**
- No V1 instances write only `display_name`, so the two read sources cannot diverge from legacy writes.
- Versioning/locking is still required for concurrent transactions editing the same profile.

A **feature flag** can enable the new read path per instance group, yet distinguish behavioral flags from schema state. Toggling a flag back to old reads is safe only while **the old column stays accurately updated and data has not diverged**. A flag cannot reconstruct data deleted from the database.

Do not switch to V3 while V1 scheduled jobs sleep until midnight before running: **the least-frequent write path is usually where compatibility assumptions break**.

## 13. V4 and Contract: Remove Dependencies Step by Step

To move exclusively to **public_name**, first ensure running code no longer requires the old column to be **`NOT NULL` on `INSERT`**. The initial schema had **`display_name TEXT NOT NULL`**, so V4 `INSERT`s supplying only `public_name` will fail while the old constraint stays.

A safer order:

1. Confirm **zero V1/V2** instances remain and all active readers have switched to `public_name`.
2. While V3 still writes both, **relax the old column constraint** so V4 can omit `display_name` on `INSERT`:

~~~sql
ALTER TABLE customer_profiles
ALTER COLUMN display_name DROP NOT NULL;
~~~

3. Deploy V4 **reading/writing `public_name`**. During V3 + V4 overlap, V3 writes both while V4 writes only the new column; **both read the new column**, so `display_name` falling out of sync does not affect migrated readers.
4. Confirm **all V3 instances and old-column consumers have stopped**, accounting for policy rollback windows.
5. Only then **contract** by dropping `display_name`:

~~~sql
ALTER TABLE customer_profiles
DROP COLUMN display_name;
~~~

Before all V3 instances exit, `DROP COLUMN` breaks V3's dual-write `UPDATE` even though all V3 reads use the new column. Checking read paths alone is **insufficient** to contract.

### 13.1. When Should `public_name` Become `NOT NULL`?

Initially **public_name** is nullable so V1 can `INSERT`. Once legacy writers are gone and data is backfilled, transition constraints via a dedicated sequence.

PostgreSQL example:

~~~sql
ALTER TABLE customer_profiles
ADD CONSTRAINT customer_profiles_public_name_present
CHECK (public_name IS NOT NULL) NOT VALID;

-- Inspect existing data, which may take time:
ALTER TABLE customer_profiles
VALIDATE CONSTRAINT customer_profiles_public_name_present;

-- After compatibility and lock assessment:
ALTER TABLE customer_profiles
ALTER COLUMN public_name SET NOT NULL;
~~~

**`NOT VALID`** on a `CHECK` adds the constraint and validates old data separately, yet **new/updated** records are checked immediately. Add it only once all active writers reliably supply `public_name`. On PostgreSQL versions supporting the optimization, a validated `CHECK` can help `SET NOT NULL` skip rescanning the table; **that does not mean `SET NOT NULL` needs no lock**. Keeping or dropping the extra `CHECK` constraint afterward is an operational choice once `NOT NULL` is active.

The **`ADD CHECK`, `VALIDATE`, `SET NOT NULL`, and `DROP COLUMN`** steps carry distinct lock modes and costs; avoid lumping them into one long migration transaction if doing so creates downtime risk.

## 14. Backward-Compatible Schema, Forward-Incompatible Data

A migration **adding a new column** may not break old binaries, yet **new data values** can break old logic.

Java example:

~~~java
enum OrderStatus {
    NEW, PAID, CANCELED
}

OrderStatus status = OrderStatus.valueOf(statusFromDatabase);
~~~

V2 wants to add **`PARTIALLY_REFUNDED`**. If V2 starts writing that value while V1 still reads and calls **`valueOf`**, V1 throws **`IllegalArgumentException`**, even though the `status TEXT` schema did not change.

Compatible rollout:

1. Deploy reader versions that **can read new values** or handle unknown values under clear policy, while **not yet producing new values**.
2. Wait until all critical readers and consumers reach versions that tolerate the value.
3. Enable writers generating **`PARTIALLY_REFUNDED`**.
4. Test rollback: if reverting to V1 unaware of this status, already-written data can still break V1. Restrict rollback or provide safe data-conversion paths.

**Unknown values must not blindly default to valid states.** For payments, authorization, or orders, treating an unfamiliar value as `PAID`/`ALLOWED`/`DONE` is dangerous. Define fail-safe handling.

## 15. Common Schema Changes and Risk Levels

| Change | Why Be Careful? | Approach |
| --- | --- | --- |
| **Add nullable column** | Usually compatible, yet takes schema lock and affects query mappings | Expand first, test V1 on expanded schema |
| **Add `NOT NULL` column** | Old `INSERT`s omitting values fail | Nullable/appropriate default first, backfill, enforce constraint later |
| **Rename column** | Old binaries reference old name | Add new column, multi-phase read/write switch, drop later |
| **Drop column or table** | Old readers/writers break immediately | Audit all consumers and rollback window before contract |
| **Narrow column type/length** | Existing data may exceed limits | Measure and clean data, use phased conversion |
| **Change data type** | Casts, precision, ORM converters, and indexes may differ | New column, migrate data, verify, and switch code first |
| **Add `UNIQUE`/FK/CHECK** | Old rows may violate; old writers may insert invalid data | Measure violations, clean data, deploy compatible writers, then enforce |
| **Change default** | Old `INSERT`s relying on defaults may produce unexpected values | Audit all clients and generated data |
| **Add enum value** | Old code may fail to parse or misinterpret | Upgrade readers first, enable writers later |
| **Change primary or foreign key** | Joins, idempotency, cache keys, and relations affected | Use mappings/aliases and multi-release roadmap |
| **Build new index** | Consumes I/O/locks; query plans change | Create via write-friendly online mechanism, measure performance |

"Adding" carries less contract risk than "deleting", yet never implies running unchecked SQL directly on multi-billion-row tables.

## 16. PostgreSQL: Indexes and Migrations on Large Tables

Suppose V2 looks up profiles by tenant and `public_name`. You want an index without holding long write locks:

~~~sql
CREATE INDEX CONCURRENTLY idx_profiles_tenant_public_name
ON customer_profiles(tenant_id, public_name);
~~~

In PostgreSQL, **`CREATE INDEX CONCURRENTLY`** aims to reduce write blocking compared to regular index creation, yet:

- **Cannot run inside a transaction block**. Migration tools may wrap scripts in transactions by default, so configure explicitly per tool.
- Can take considerable time and CPU/I/O; it is not "free".
- If the build fails, an **invalid index** may remain; inspect and resolve via supported procedures.
- Indexes may take time before becoming planner-ready; do not ship features assuming unverified performance.

Example checking index validity:

~~~sql
SELECT indexrelid::regclass AS index_name,
       indisvalid,
       indisready
FROM pg_index
WHERE indexrelid = 'idx_profiles_tenant_public_name'::regclass;
~~~

The SQL illustrates PostgreSQL and assumes the index exists. Never make index creation a mandatory step inside a transaction containing business data mutations.

On large tables, set short **`lock_timeout`** for DDL risking long lock waits, monitor blocking transactions, and verify safe migration retries. Never auto-retry ambiguous DDL without inspecting current schema state.

## 17. Flyway/Liquibase and Deployment Ordering

Migration tools like **Flyway** or **Liquibase** manage order, versions, and schema change history. However, tools only execute migrations: **they do not automatically guarantee compatibility contracts across multiple app versions**.

A conceptual pipeline:

~~~text
Migrate schema (EXPAND)
       |
       v
Test V1 on expanded schema
       |
       v
Deploy transitional V2 (canary -> rolling)
       |
       v
Backfill + metrics + reconciliation
       |
       v
Confirm zero V1 writers remain
       |
       v
Deploy V3 switching read path
       |
       v
Deploy V4 and remove legacy dependencies
       |
       v
Migrate schema (CONTRACT) after rollback window expires
~~~

Practices should separate:

- **Schema migrations:** structural DB changes, managed versions.
- **Data migrations/backfills:** separate pausable, rerunnable jobs with progress metrics and invalid-data handling.
- **Feature flags:** control when new values start being read/written.
- **Compatibility gates:** tests and operational checks confirming a phase is safe.

Never assume every migration can roll back via inverse SQL. For instance, **`DROP COLUMN`** destroys data; reversing with `ADD COLUMN` creates an empty column without restoring old values.

## 18. Application Rollback Is Not Data Rollback

Suppose V3 has started reading **`public_name`** while V2 still writes both columns. While all writers maintain `display_name` accurately, V3 can roll back to V2 within the allowed window.

Once V4 writes only `public_name`, **`display_name` falls behind**. Rolling V4 back to V2 (which reads `display_name`) then serves stale data. After **`DROP COLUMN display_name`**, V2/V3 binaries referencing the old column fail immediately.

Plans should explicitly state:

| Phase | Binary Rollback Possible? | Conditions |
| --- | --- | --- |
| After nullable `ADD COLUMN` | Usually yes | V1 still understands schema; no semantically breaking new data |
| V1 + V2 | Can revert to V1 | V2 has not written data unreadable by V1; old column remains complete |
| V2 + V3 | Can revert to V2 within defined window | Both still write old and new columns per contract |
| V3 + V4 | **Not safely** back to V2 | V4 may have stopped updating the old column |
| After old `DROP COLUMN` | Binaries referencing old column cannot run safely | Needs roll-forward or prepared data recovery procedure |

**Roll-forward** is usually lower risk after information-destroying migrations: fix via a new release compatible with current schema. If restoring from backup/PITR, assess impact on valid data written after the backup timestamp; never restore production solely to recover one column without a reconciliation plan.

## 19. Data Changes in Distributed Systems and Slow Consumers

An application may write to the DB and emit **`ProfileUpdated`** events to a message broker. Old consumers may process events hours later:

~~~text
Producer V2 --> outbox --> broker --> Consumer V1
                              |
                              +------> Consumer V2
~~~

If producers drop old fields right upon deploying new code, Consumer V1 fails deserialization. Build compatibility matrices for **event schemas** just like database schemas.

Helpful guidelines:

1. **Add optional fields** and retain old fields during transition; specify defaults and semantics clearly.
2. Upgrade **consumers/readers before producers/writers** when introducing new values or fields.
3. Drop old fields only once all consumers, replay jobs, and historical data sources are compatible.
4. Use schemas/versioning for JSON, Avro, Protobuf, or equivalent formats, yet remember **a schema registry does not solve all semantic changes**.
5. If events can replay from history, keep consumers able to read **old formats longer than ordinary deploy windows**.
6. Attach stable **`event_id`** and consumer idempotency to avoid duplicate side effects during migrations/replays.

Never call a change backward-compatible merely because parsers ignore unknown fields: if the new field alters pricing rules, order status, or authorization, old consumers can still make wrong decisions.

## 20. ORMs and App Versions: Easily Overlooked Traps

With JPA/Hibernate, compatibility also depends on mappings and SQL generation strategies:

- **Entity mappings:** `@Column(name = "display_name")` remains in old binaries, so `DROP COLUMN` breaks their `SELECT`/`INSERT`/`UPDATE`.
- **`@Enumerated(EnumType.STRING)`:** new enum values can break old binaries loading entities.
- **`ddl-auto=create/update`:** never let instances auto-alter schemas uncontrolled in multi-instance production; this races with migration tools and leaves unpredictable intermediate states.
- **Schema validation:** new apps may fail startup if schemas are not yet expanded. Check pipelines and startup order.
- **Dirty checking:** V1 binaries manage one field while V2 manages both; never assume V1 syncs the new field.
- **Bulk JPQL/native SQL:** may bypass lifecycle hooks, optimistic version increments, or entity/service dual-write logic.
- **Caching:** second-level caches, query caches, or Redis may hold records with old schemas. Use versioned cache keys, invalidation, or tolerant deserializers.
- **Serialization:** long-lived JSON objects or cached items may hold fields/enums unreadable by new parsers.

### 20.1. Annotation and Transaction Control Tips

In V2, if using JPA instead of JDBC, update both fields consistently inside the same transaction:

~~~java
@Transactional
public void rename(long tenantId, long customerId, String name) {
    CustomerProfile profile =
        repository.findByTenantIdAndCustomerId(tenantId, customerId)
            .orElseThrow();
    profile.setDisplayName(name);
    profile.setPublicName(name);
}
~~~

This snippet is **Spring Data JPA pseudocode**: assuming entity, repository, and setters exist; add tenant authorization checks, version control, and rollback rules. When an entity is managed, dirty checking generates appropriate SQL on flush, yet **correctness holds only if every V2 write path updates both fields**. Batch jobs or native `UPDATE`s taking another path can still introduce drift.

## 21. Compatibility Testing Beats Single-Version Testing

Test plans should cover at least:

### 21.1. Old/New Schema Tests

- V1 **`SELECT`/`INSERT`/`UPDATE`/`DELETE`** work normally after expand.
- V2 does not touch the new column before migration completes.
- New `NOT NULL`, `CHECK`, `FK`, `UNIQUE` constraints do not break valid V1 write paths.
- After contract, only binaries with zero dependencies on the old column can start.

### 21.2. Concurrency Tests

- V1 and V2 update the same row concurrently; V2 still reads canonical values from `display_name`.
- V2/V3 write concurrently after switch; both columns stay equal.
- V3/V4 write concurrently; all readers use `public_name` without needing current old-column values.
- Backfill runs alongside live requests without losing updates or holding long locks.
- Serialization/deadlock failures retry entire transactions appropriately without duplicating business side effects.

### 21.3. Rollback/Failure Tests

- Partial V2 deploy then pause: V1 still runs.
- Migration timeout: what schema state remains? Can it safely rerun?
- Backfill interrupted mid-way: can it resume without corrupting data?
- V3 rolled back to V2: is old column data still complete?
- After V4 begins writing only the new column: does the system reject unsafe rollback to V2?
- Long-lived caches/consumers handle messages from transition periods.

Run tests **against real supported database engines and versions** to measure actual locks, isolation, and behavior. Mock repositories confirm method calls, not SQL or DDL compatibility.

## 22. Observability and Stage Gates

Multi-version rollouts require explicit metrics and **gates**:

| Gate | Observed Data | Suggested Criterion |
| --- | --- | --- |
| Expand complete | Migration history, schema metadata, errors | New column exists, V1 still runs cleanly |
| Full V2 coverage | Deployment inventory, logs, request metrics | All new writers support dual-write, no uncontrolled paths |
| V1 stopped | Instance counts, jobs, DB sessions, event consumers | Zero legacy requests/transactions/jobs can write old-only |
| Reconciled | Mismatch/`NULL` counts, backlog, processing rate | Zero mismatches at verification point, active writers enforce rule |
| Read switched | Error rate, returned payloads, version/freshness | V2/V3 coexist cleanly, no unexpected divergence |
| V4 active | DDL/constraints and `INSERT` monitoring | New writers omit `display_name`, all readers use `public_name` |
| Contract | SQL queries, ORM mappings, reports, rollback plan | Zero binaries or consumers reference old column |

Metrics to instrument:

- **`schema_compatibility_errors_total`:** missing-column, missing-table, unexpected-type errors.
- **`legacy_field_write_total`:** remaining writes through old code.
- **`backfill_rows_remaining` / `backfill_rows_per_second`:** progress, not just completed batch counts.
- **`dual_column_mismatch_total`:** rows where both columns differ or are missing.
- **`migration_lock_wait` / `migration_duration`:** DDL and job impact on normal transactions.
- **`replica_lag` / `WAL generation` / `pool wait`:** data migration impact on the system.
- **`unknown_enum_values` / `event_decode_errors`:** consumers failing on new data/formats.
- **`rollback_compatibility_gate`:** whether specific binaries remain safe rollback targets.

Never log raw personal data for reconciliation; use counts, access-restricted IDs, hashing/tokenization per security policies, and audited log access.

## 23. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `RENAME COLUMN` right before rolling deploy | Running V1 throws `column does not exist` | Expand with new column, transition in phases |
| Adding `NOT NULL` before old writers supply column | V1 `INSERT`s fail | Safe nullable/default, backfill, then validate constraints |
| V2 reads new column while V1 writes old-only | Returns stale/`NULL` after V1 writes | V2 reads canonical old until V1 stops and reconciles |
| Dual-writing two SQL statements across two transactions | One commits, the other fails | Write both in same statement/transaction |
| Running backfill once and declaring done while V1 writes | Columns diverge again | Final reconcile after legacy writers stop |
| Dropping old column while V3 dual-writes | V3 `UPDATE`/`INSERT` fails | Contract only once all writers drop old column |
| Checking only readers, ignoring `INSERT` constraints | V4 omitting `display_name` rejected by `NOT NULL` | Relax legacy constraints before new-only writers |
| Enabling new enum values before upgrading readers | Old code fails parsing or misinterprets status | Compatible readers first, new writer values later |
| Letting ORM auto-update schema across instances | DDL races, unpredictable intermediate states | Managed, coordinated migrations |
| Running `CREATE INDEX CONCURRENTLY` inside default transaction | Migration fails on PostgreSQL | Configure non-transactional migration for that step |
| Believing binary rollback equals data rollback | Old code fails on new data or dropped columns | Define rollback windows and prefer roll-forward |
| Upgrading API only, forgetting workers/consumers/BI | Late jobs corrupt data or fail reads | Inventory every reader/writer touching schema |
| Skipping concurrent writer tests | Lost updates or dual-column drift | Versioning, locks/constraints, concurrent version tests |
| Assuming DB schema changes cover event schemas | Old consumers fail on replay | Separate compatibility plan for event schemas |

## 24. Practice Exercises

### Exercise 1. Can We `RENAME` Immediately?

V1 runs on two instances selecting **`display_name`**. The team wants to deploy V2 renaming the column to **`public_name`** in one migration. What can happen?

**Hint:** V1's `SELECT`/`UPDATE` referencing the old name will fail. Use `ADD COLUMN`, V2 dual-write, backfill, stop V1, switch reads, then contract.

### Exercise 2. Why Is `COALESCE` Wrong?

V2 wrote **`display_name='Binh', public_name='Binh'`**. Afterward, V1 updated **`display_name='Minh'`**. If V2 reads **`COALESCE(public_name, display_name)`**, what does it return? Does it match the latest write?

**Hint:** It returns `"Binh"` because `public_name` is non-NULL, yet the new canonical value from V1 is `"Minh"`. While V1 still writes, V2 must read `display_name` or use stronger synchronization.

### Exercise 3. Is Backfill Done?

Backfill updated all existing rows and mismatch count hit 0 at 10:00. A V1 scheduled job starting at 23:00 still updates `display_name`. Can all readers switch to `public_name` at 10:01?

**Hint:** Not safe yet. The legacy job can cause divergence after the check. Disable/upgrade all legacy write paths, let them drain, re-reconcile, then switch reads.

### Exercise 4. `NOT NULL` and `INSERT`

V4 inserts only `public_name`, yet the table still declares **`display_name TEXT NOT NULL`** with no default. Can V4 insert successfully?

**Hint:** Not normally; omitting the old column violates `NOT NULL`. Relax the old constraint once no V1/V2 instances remain, before deploying new-only writers.

### Exercise 5. Rollback After V4

V4 wrote new names to `public_name` without updating `display_name`. The team wants to roll back V4 to V2 due to a UI bug. Why is this dangerous?

**Hint:** V2 reads `display_name` and may see stale names. Evaluate rollback windows and consistency; once past the switch point, prefer roll-forward or prepared recovery/reconciliation.

### Exercise 6. New Enum Value

V1 uses **`OrderStatus.valueOf()`** knowing only `NEW`, `PAID`, `CANCELED`. V2 starts writing `PARTIALLY_REFUNDED`. The column stays `TEXT`; is there still a problem?

**Hint:** Yes. V1 throws an exception or mishandles it. Upgrade all readers before writers emit new values; written data also restricts rollback.

### Exercise 7. Index Migration

A migration script runs in the default transaction and uses **`CREATE INDEX CONCURRENTLY`** on PostgreSQL. Why must tool configuration be adjusted?

**Hint:** PostgreSQL forbids `CREATE INDEX CONCURRENTLY` inside a transaction block. Split and configure the migration appropriately, watching for invalid indexes if the build fails.

### Exercise 8. Slow Consumer

Producer V2 drops **`customerName`** from events, yet a daily V1 consumer still reads it. How should rollout order change?

**Hint:** Keep the old field during transition, upgrade consumers to understand new events first, verify replay/history, and drop the field only when zero dependent consumers remain.

### Exercise 9. Backfill Crashes

A job updated 2 million rows and crashed unexpectedly with 300,000 remaining. What design lets it resume without corrupting data?

**Hint:** Short per-batch transactions, idempotent updates against current state, remaining-mismatch metrics, reconciliation, and controlled retries. Never run one massive transaction or rely solely on batch counters.

### Exercise 10. Building a Compatibility Matrix

Given V1/V2/V3/V4 as in the lesson, state which coexisting pairs are safe as planned and when `display_name` cannot be dropped.

**Hint:** V1+V2 are safe while both read old and V2 dual-writes; V2+V3 are safe after V1 stops and reconciles; V3+V4 are safe once both read new and old constraints are relaxed. Never `DROP display_name` while V1/V2/V3 or any consumer references it.

## 25. Checklist Before Deploying a Schema Change

1. **Inventory:** which APIs, workers, scheduled jobs, reporting jobs, consumers, and clients read/write the changing data?
2. **Matrix:** are all pairs of coexisting app versions compatible with intermediate schemas and data?
3. **Expand first:** do additive columns/tables/defaults avoid breaking old `INSERT`/`SELECT`s; do migrations risk lock waits?
4. **Authoritative source:** while both fields coexist, which field is the canonical read source?
5. **Old writers:** is there verification confirming all legacy writers stopped before switching read sources?
6. **Dual-write:** is it in one transaction with optimistic conflict protection? Do all write paths, including batches and native SQL, comply?
7. **Backfill:** is it batched, safely rerunnable, bounded for WAL/locks/replica lag, and reconciled for mismatches?
8. **Constraints:** when adding `NOT NULL`/`UNIQUE`/`FK`/`CHECK`, do old rows violate them and could any writer be rejected?
9. **Switch:** when enabling new columns/values, is the rollback window clear and does legacy data remain handled?
10. **Contract:** is there proof zero code or consumers read/write the old column, including under rollback?
11. **Events/caches:** are event formats, schema registries, cache keys, serializers, and historical replays compatible?
12. **Security:** are tenant boundaries, sensitive data, and migration privileges preserved across new tables/columns?
13. **Monitoring:** are metrics active for compatibility errors, mismatches, backfill backlog, lock waits, and latency shifts?
14. **Recovery:** do you know when to roll forward, when reconciliation is needed, and when restoring from backup/PITR is required?
15. **Testing:** have you run at least V1+V2, V2+V3, and V3+V4 under concurrent load against a real database of the corresponding type?

## 26. Summary

**Compatibility while multiple application versions run concurrently** is not merely keeping SQL queries running. It means ensuring old and new binaries can **coexist in reading, writing, interpreting data correctly, and protecting business invariants** across every allowed intermediate state. Rolling deployments are safe only when the database schema, applications, consumers, caches, and historical data share a clear transition contract.

The pragmatic technique is **expand first, preserve old read paths while legacy writers remain active, controlled dual-write, backfill/reconcile after legacy writers stop, switch reads, and only then contract**. The final step may remove old structures only when no access path or rollback plan needs them anymore. In Java, combine that workflow with **transactions, optimistic locking, conditional SQL, migration versioning, feature flags, metrics, and multi-version testing** to evolve data systems without turning every release into a service outage risk.
