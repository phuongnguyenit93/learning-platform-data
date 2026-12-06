# Managing Schema Versions Alongside Backup Data

A database backup was created on Monday when the Java application used schema v12. By Wednesday, the system deployed schema v15: changing how prices are stored, adding constraints, and moving historical data to a new table. On Thursday, a mistaken operation forces the system to restore from Monday's backup. If you merely restore v12 data and start the v15 application directly, will the system run properly? If you rerun migrations v13–v15, are those scripts still safe against the restored data and environment? Would rolling the application back to the old version understand transactions created under the new schema?

**Managing schema versions alongside backup data** means binding a captured data state to its **schema definition**, **migration history**, **application/driver version**, **DBMS capabilities**, and **recovery scenario**. The goal is not merely keeping a file that can be extracted or loaded into a database. The goal is rebuilding a system that **interprets data meaning accurately**, preserves constraints, and restores business behaviors within the chosen RPO/RTO.

This lesson belongs to the **Backup and Recovery** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Its scope ties directly to persistence design for Java: choosing schemas and models, queries and indexes, transactions and isolation, handling connection errors, schema evolution, backup security, and verifying performance upon restore. This lesson covers **version contracts and recoverability**, not simply how to run a `pg_dump` command.

## 1. Learning objectives

After this lesson, you can:

1. Explain why a backup set must be tied to **schema version, migration history, database engine version, and application compatibility**.
2. Distinguish **schema version**, **data/format version**, **code version**, **DBMS version**, and **recovery point**.
3. Understand the limits of logical dumps, physical backups, snapshots, and WAL/PITR when reconstructing a schema at a point in time.
4. Design verifiable manifests/metadata to identify exact backups, checksums, schema state, and recovery dependencies.
5. Order restore, verification, migration, application startup, and traffic reopening correctly.
6. Recognize cases where a migration version was recorded as applied while data backfill remains incomplete.
7. Control risks of schema drift, migration checksum mismatches, and old/new application incompatibility.
8. Design forward migrations that bound risk when restoring from older backups.
9. Perform real restore tests covering schema, data, access permissions, Java connectivity, outbox, and projections.
10. Author a recovery runbook with scenarios, roles, stop criteria, and completion evidence.

## 2. A "database version" actually has multiple layers

In daily discussions, engineering teams often say "the database is at version 15." That sentence is only meaningful if you know **version 15 of what**.

| Version axis | Example | Question to answer upon restore |
|---|---|---|
| **Schema/migration version** | Flyway `V15` or latest Liquibase changeset | Which tables/columns/constraints currently exist? |
| **Data format/semantic version** | Previously `amount` meant VND; later stored with `currency` | How should historical values be interpreted? |
| **Backfill state** | 83% of rows converted; some rows still `NULL` | Have all records been transformed yet? |
| **Application release** | Backend `orders-service 2.4.0` | Which code version reads/writes this schema and data properly? |
| **DBMS version** | PostgreSQL major/minor version | Which engine/tool versions can restore this backup? |
| **Extension/collation** | Extension versions, collation/locale | Are types, functions, indexes, and comparisons still valid? |
| **Recovery point** | Captured timestamp/LSN/timeline | Which transactions are considered committed? |
| **External dependency version** | Event schemas, search mappings, object-store state | Do external copies align with the DB? |

A good backup set must carry enough information to reconstruct or verify every **business-relevant** axis. You do not need to cram everything into filenames, yet you must maintain a **consistent catalog and manifest**, secured and checked regularly.

### 2.1. Data usually outlives code

~~~text
Time ----------------------------------------------------------------->

App release:        A1 -------- A2 ---------- A3 ---------- A4
Schema:             V10 ------- V11 -- V12 ---- V13 -------- V14
Backfill:                         [started ------ completed]
Backup:             B1            B2               B3
Data rows:          rows written by A1, A2, A3 coexist
~~~

In practice, a backup taken at B2 may have schema V12 while data is only partially backfilled. Release A3 can handle that intermediate state via backward-compatible reads, whereas A1 cannot. Thus, a single schema version number in metadata does not replace a **historical data contract**.

### 2.2. "Application version" alone does not determine schema either

A service release may:

- Roll out across instances via a rolling update.
- Have feature flags toggling new-format write paths.
- Share a DB structure with other services.
- Have batch workers, data pipelines, admin tools, and reports on different versions.
- Run migrations separately from application startup.

A release name does not prove the schema has reached that version or that all writers are ready for the new format. You need **explicit compatibility contracts** across versions and rollout stages.

### 2.3. Recovery point does not automatically equal file creation time

With logical dumps, data typically comes from a database transactional snapshot; when the file finishes writing is not necessarily when the snapshot was taken. With PITR, base backup + WAL can be replayed up to a **chosen recovery point**. With storage-layer snapshots, you must know when application-consistent state occurred and whether volumes were snapshotted atomically.

In runbooks, separate:

- When the backup job started.
- The point/snapshot/LSN representing the backed-up data.
- When the backup file/set finished and was verified.
- The actual recovery point chosen during restore.

Naming files solely by upload completion time can misrepresent which schema or transaction state the copy reflects.

## 3. What happens when backup data and schema mismatch?

Suppose an order-management service goes through four phases:

~~~text
V1: orders(id, amount)
    amount is interpreted as VND.

V2: add orders.currency (nullable),
    readers treat NULL as VND, new writers write currency.

V3: backfill complete and tighten NOT NULL,
    allow orders in USD.

V4: move amount/currency to order_totals table,
    new code no longer uses the amount column.
~~~

With backups at V1, V2, or V3, different restore approaches carry distinct risks.

| Backup | Startup code | Potential outcome |
|---|---|---|
| V1 | Immediately run V4 code | Missing tables/columns cause SQL/JPA mapping failures |
| V1 | Run migrations V2–V4 then V4 code | May succeed **if** migrations/backfills match real data and code |
| V2, partial backfill | Run V3 code expecting non-null currency | Subset of rows fails or is misinterpreted |
| V3, USD already written | Run V1 code treating all amounts as VND | SQL may succeed, yet currency semantics are silently wrong |
| V4 | Run V2 code | Old code queries dropped columns |
| V3 | Restore backup and replay WAL past V4 | Must evaluate schema/migrations replayed by WAL up to target |

These represent three distinct failure classes:

1. **Structural incompatibility:** missing table/column/type/constraint or function.
2. **Semantic incompatibility:** data parses without error yet carries a different meaning—dangerous because exceptions may not fire.
3. **Transitional-state incompatibility:** schema permits both old and new, yet backfill and writers have not satisfied prerequisites to drop fallbacks.

Checking `SELECT version FROM schema_history` alone fails to catch all three.

## 4. What version information should accompany a backup set?

### 4.1. A manifest is descriptive evidence, not an infallible source of truth

A backup manifest can be JSON or YAML generated by the backup pipeline and stored in a protected location. **Illustrative** example, not a mandatory Flyway/PostgreSQL format:

~~~yaml
backupId: orders-db-2026-11-22-sample
backupKind: logical-pg-dump-custom
database:
  engine: postgresql
  engineVersion: "16.x-example"
  databaseName: orders_db
  schemaVersion: "V15"
  migrationTool: flyway
  migrationHistoryDigest: "sha256:illustrative-not-a-real-hash"
  backfillState:
    currencyBackfill: complete
    previousFieldDualWrite: disabled
application:
  minimumCompatibleRelease: "orders-service-2.4.0"
  testedRestoreRelease: "orders-service-2.4.2"
recovery:
  logicalSnapshotRecordedAt: "2026-11-22T01:00:00Z"
  restorePoint: "logical-snapshot"
artifacts:
  dumpFile: "orders-db.dump"
  sha256: "illustrative-real-manifest-needs-hash"
security:
  classification: confidential
  encryptionKeyReference: "kms-key-version-reference"
  retentionClass: "daily"
restoreValidation:
  status: "not-yet-tested"
~~~

The `example`/`illustrative` strings above are **demonstration values**, not for production automation. Real manifests must be produced by verification systems, never manually typed as "complete" without recorded checks.

Separate two categories of information:

- **Measured facts:** engine version, capture timestamp, file hashes, schema history read from the DB, validation status.
- **Operational contracts:** permitted app releases, migration order, retention policy, required approvers.

A field like `minimumCompatibleRelease` cannot be reliably deduced from a Flyway version number alone; it must be established by testing or release documentation.

### 4.2. What a manifest should link together

- **Backup set ID** and inventory of files/components actually present.
- **Digests/checksums** of files/sets, sizes, and creation timestamps.
- **Snapshot/recovery point** per the backup mechanism used.
- **Engine and tool versions** such as PostgreSQL, `pg_dump`, `pg_restore`, backup agent, key extensions.
- **Schema migration state**: version, checksum/history, failed/pending records, and history table location if applicable.
- **Transitional data state** if separate backfill jobs exist.
- **App compatibility matrix** or reference to a verified release manifest.
- **Dependencies**: roles/global objects, sequences, object store, broker, encryption keys, WAL segments, collations.
- **Encryption/key references**, access policy, and retention, **without storing plaintext secrets**.
- **Restore drill results**: date, environment, test evidence, and trust expiration.

Do not expose manifests publicly if they reveal sensitive internal details such as source names, topologies, or backup identifiers; never record passwords or plaintext data keys.

### 4.3. File checksums and migration checksums serve different roles

A **backup file checksum** detects unintended byte alterations after creation, partially protecting copy integrity. If an attacker can modify both the file and its adjacent checksum metadata, you still need manifest protection, digital signatures, or immutable storage.

A **migration checksum** managed by Flyway/Liquibase detects when an already-applied migration script changed content per tool rules. It **does not prove backup data is intact**, nor does it replace dump/WAL checksums.

Store both forms of evidence separately rather than using one generic "checksum" label for every check.

## 5. Where does schema history live, and is it backed up?

### 5.1. Flyway: migration history resides in the configured database

In standard Flyway usage, a history table such as `flyway_schema_history` records applied migrations, versions, and checksums in the configured schema. If `pg_dump` backs up the full database containing this table, **the table contents at snapshot time are included in the dump**, unless the pipeline intentionally excludes that schema/table.

However, several exceptions must be checked:

- Dumping only selected tables while omitting the schema holding history.
- Migration tools using a separate administrative database or schema.
- History modified via `repair` or manual admin operations; history rows may not reflect changes made outside the tool.
- DDL executed manually outside Flyway.
- Backfills or index builds run via separate pipelines not recorded in the history table.

**The history table is an important clue, not absolute proof** that schema/data match current code.

### 5.2. Liquibase: changesets, checksums, and locks

Liquibase typically tracks changesets in administrative tables such as `DATABASECHANGELOG`, coordinating execution with lock tables. Checks are analogous: which history table is backed up, which changelog source applies, and whether changesets are compatible with the restore environment.

Do not treat an "executed" row in the history table as proof that all data a change intended to transform **has finished backfilling**, if the backfill job itself runs outside the migration tool.

### 5.3. Detecting schema drift

**Schema drift** occurs when the running database structure diverges from the state expected by versioned migrations. Common causes:

- A DBA edits a constraint directly.
- One environment runs manual DDL not committed to the repository.
- A migration partially fails on a DBMS/DDL statement lacking transactional DDL guarantees.
- ORM auto-DDL adds columns at startup.
- A partial restore loads only a few tables into a database with a different structure.

Verification should compare **actual schema**, **history**, **versioned DDL sources**, and **application mappings**. For instance, JPA schema validation catches some column/type mismatches, yet does not verify every trigger, index, privilege, and business invariant.

## 6. Logical backup: at what level are schema and data consistent?

### 6.1. PostgreSQL `pg_dump`

Example logical backup of **one database** in an authorized environment:

~~~bash
pg_dump \
  --dbname="orders_db" \
  --format=custom \
  --file="/secure-backups/orders-db.dump"
~~~

This is an illustrative command, not a complete production runbook: hosts, authentication, encryption, directory permissions, and consistency with external systems must be configured through approved channels.

Key points:

1. `pg_dump` can produce a transactionally consistent logical snapshot of one database, including schema definitions and data of selected objects.
2. When dumping the full database, application tables and migration history tables fall within the dump scope given appropriate mechanisms and privileges.
3. Custom dumps require a compatible restore tool, typically `pg_restore`.
4. `pg_dump` does not include all PostgreSQL cluster-wide global objects, such as cluster-level role/tablespace definitions; these need a separate strategy.
5. Dumps do not back up object storage, event brokers, caches, or search indexes.
6. Dumps are not equivalent to base backup + WAL for **PITR**, nor can post-snapshot transactions be assumed present.

Across multiple schemas or databases, verify consistency boundaries. Dumping each database independently does not automatically create a simultaneous global snapshot of the entire system.

### 6.2. What if DDL occurs concurrently with a backup?

While `pg_dump` runs, a migration might try to alter a table being dumped. PostgreSQL uses snapshots and locks appropriately for `pg_dump`; DDL may block or the tool may hit conflicts depending on operations and flags. **Never** design under the assumption that arbitrary DDL during dumps is harmless.

Production workflows typically:

- Schedule backups and avoid destructive DDL during sensitive windows.
- Use orchestration to detect active migrations.
- Record snapshot point, schema version, and dump result.
- Test restoring rather than assuming dump completion equals success.
- Set sensible lock timeouts/monitoring so backups and migrations do not deadlock operations.

If a pipeline tags `schemaVersion=V15` **after** a dump finishes while migration V15 ran mid-backup, metadata may mislabel the snapshot. Capture schema history and data **within the same snapshot context** or record correlatable points, then verify from the restored DB.

### 6.3. Never mix schema dumps and data dumps from arbitrary times

An error-prone design:

~~~text
01:00: pg_dump --schema-only -> schema V10
01:05: migration V11 adds column and writers begin writing new data
01:10: pg_dump --data-only   -> data already follows V11
Restore: schema V10 + data V11 -> errors or broken mapping
~~~

With full dumps, the tool coordinates the logical snapshot within supported bounds. If separating schema and data is unavoidable, use proper **snapshot coordination** and verification rather than pairing two files from the same day as one backup set.

PostgreSQL offers exported/synchronized snapshots for certain parallel dump workflows under specific conditions; follow exact tool/version documentation. When unsure, prefer backup sets created via a single end-to-end restore-tested procedure.

## 7. Physical backups, engine versions, and PITR

### 7.1. Physical backups capture physical storage and catalog state

A PostgreSQL physical/base backup created via supported mechanisms preserves the data file/catalog layout needed for cluster recovery. It is not an engine-independent list of `CREATE TABLE` and `INSERT` statements.

When restoring:

- Require a **DBMS version compatible with the physical data-file format**; never treat copying the data directory to a different major version as an upgrade method.
- Match required configuration and extension binaries.
- When recovering with WAL, supply the exact WAL chain, timeline, and recovery target.
- Account for file permissions, tablespaces, encryption keys, collation/locale, and configuration.
- When changing engine major versions, use vendor-supported upgrade or logical export/import procedures rather than guessing binary compatibility.

### 7.2. PITR also replays DDL present in the replayed WAL

Suppose:

~~~text
10:00: base backup (schema V20)
10:10: migration V21 COMMITs
10:25: business UPDATEs under V21
10:40: migration V22 COMMITs
11:00: bad update detected

Recovery target A = 10:05 -> schema V20
Recovery target B = 10:30 -> schema V21 + committed changes
Recovery target C = 10:50 -> schema V22
~~~

In PostgreSQL PITR, the system replays WAL up to the chosen target. Committed DDL and data changes present in that WAL span are recovered by engine recovery—you do not re-run Flyway to "reach V21" if the migration was already in the WAL replayed up to B.

**Critical point:** restoring to B and then *rerunning migration V21* without inspecting history and schema can trigger duplicate-column errors, corrupt data, or apply wrong changes. **Inspect the recovered state first** before deciding where migrations must resume.

### 7.3. Timelines and ordering of changes

Systems that undergo repeated failovers or PITR can have multiple WAL timelines. Never splice WAL segments from an unrelated history branch onto a base backup/recovery target arbitrarily.

Manifests and runbooks for physical/PITR backups must explicitly record which base backup, which WAL archive, which timeline/restore target, and recovery conditions apply. Recovery parameter syntax varies by PostgreSQL version; follow exact version documentation rather than simplistic data-copy recipes.

### 7.4. Replication does not replace migration history and backups

Read replicas normally receive DDL and writes from the primary via replication. If an operator accidentally drops a column or runs a broken migration, replicas will likely mirror that mistake. Taking backups from a replica can reduce primary load depending on platform rules, yet still requires consistent snapshots, WAL, and full dependencies.

**Having replicas** does not mean **having the ability to revert schema/data to before a mistake**.

## 8. Restore must choose a compatibility path before running application code

Before restoring old data, make two separate decisions:

1. **What is the recovery goal?** Restore the system exactly as of the past point, or restore old data onto the current release?
2. **What is the evolution path?** Start an application version compatible with the backup first, or apply migrations onto the restored copy to bring data up to the new schema?

Never let the latest application binary automatically run migrations against an **unverified** restored database simply because it worked on a fresh database.

### 8.1. Common recovery strategies

| Strategy | Use when | What to verify |
|---|---|---|
| **Same-generation restore** | Reconstructing state as of the backup/PITR point | App release, engine, schema, and dependencies match that era |
| **Restore then roll-forward** | Bringing older data up to the current release | Migration chain available, backfill accurate, semantics preserved, tested on backup data |
| **PITR then inspect replayed migrations** | Excluding a bad transaction while keeping prior commits | Schema history and DDL at target; never rerun already-replayed migrations |
| **Selective recovery** | Rescuing specific mistakenly deleted tables/rows | Schema and FK differences between backup source and live DB; conflict reconciliation |
| **Blue/green restore** | Verifying the new environment before shifting traffic | Change forwarding, cutover, rollback, external system sync |

Decisions must weigh business correctness, RPO/RTO, permissions, and risk of losing newer valid data during restore. An approach that restores fast is still wrong if it discards valid orders after the backup point.

### 8.2. Minimum compatibility matrix to test

| Backup | Schema at backup | Target app to run | Required action |
|---|---|---|---|
| B10 | V10 | App A10 | Verify as-is restore, data, and permissions |
| B10 | V10 | App A13 | Run verified migrations V11–V13, test legacy data |
| B12 | V12 + partial backfill | App A13 | Resume/complete backfill, keep fallbacks while old rows exist |
| B13 | V13 with new format written | App A10 | May be **semantically incompatible**; do not blindly roll back |
| PITR-12 | V12 via WAL | App A12 | Verify replayed migration history; do not rerun V12 |
| B13 | V13 | App A14 | Deploy only if V13 is within the set A14 can read/migrate |

This matrix cannot be deduced reliably from deploy dates alone. Derive it from **release compatibility contracts**, data states, and rehearsal results.

## 9. Safe restore workflow in an isolated environment

A logical framework:

~~~mermaid
flowchart TD
    A["Incident / recovery request"] --> B["Select recovery point and backup set"]
    B --> C["Verify manifest, checksum, keys, tools"]
    C --> D["Restore into isolated environment"]
    D --> E["Inspect engine, actual schema, migration history"]
    E --> F{"Schema/data compatible with target app?"}
    F -->|"Yes"| G["Data validation + Java testing"]
    F -->|"No"| H["Plan verified migration and backfill"]
    H --> I["Run migration on clone and re-verify"]
    I --> G
    G --> J{"Meets RPO/RTO, invariants, security?"}
    J -->|"No"| K["Halt, revise plan, or choose another recovery point"]
    J -->|"Yes"| L["Controlled cutover and monitoring"]
~~~

Concrete steps:

1. **Freeze breaking changes:** halt migration deployments, writers, feature flags, and other DDL operations while handling the incident.
2. **Record incident state:** timeline, root cause, transactions to preserve/exclude, and affected external systems.
3. **Select backup set/recovery target** based on RPO, integrity, and potential data loss.
4. **Restore in an isolated zone** with restricted network egress, disabled schedulers/outbox relays, and no careless reuse of production secrets.
5. **Read actual schema and history** from the restored DB; compare with the manifest and target release.
6. **Classify deltas**: which migrations exist, which are missing, which backfills are unfinished, which constraints need validation.
7. **Dry-run migrations on a clone** before deciding on production cutover; record modified row counts, timings, and results.
8. **Test the Java application**, SQL/JPA repository mappings, transactions, permissions, and cross-system data.
9. **Shift traffic under control** once correctness, security, and RPO/RTO gates pass; prepare how to handle writes arriving during cutover.
10. **Monitor post-recovery** and preserve evidence, new version state, and resolved incident records.

Never use the restore environment to emit live events, emails, or payments to external systems without an approved reconciliation plan and authorization. Whenever spinning up a service with real production data, protect that environment at production-equivalent security and restrict outbound connections.

## 10. Example schema version checks after restoring PostgreSQL

Commands in this section **illustrate checks on an isolated restored database**. Never run a restore procedure against a live production database without verifying exact targets, permissions, and recovery plans.

### 10.1. Inspecting a backup archive before restore

For a custom-format dump produced by `pg_dump -Fc`:

~~~bash
pg_restore --list "/secure-backups/orders-db.dump"
~~~

The table of contents shows objects recorded in the archive and helps assess restorability. However, `--list` **does not verify every data block**, prove app-schema compatibility, or substitute for a real restore.

For other backup formats, use the platform's verification tools. If a manifest carries a SHA-256 checksum, compare the actual digest of **the exact bytes in the backup repository** against the stored digest and verify the manifest's trusted provenance. Never treat an unprotected checksum as a security signature.

### 10.2. Restoring into a verified target database

Example:

~~~bash
pg_restore \
  --dbname="isolated_orders_restore" \
  --no-owner \
  --no-acl \
  "/secure-backups/orders-db.dump"
~~~

This command assumes a separate target database exists with appropriate roles/extensions and secured connectivity. `--no-owner` and `--no-acl` skip part of ownership/privilege metadata during restore—useful in a lab, yet **not an arbitrary shortcut for production recovery** if permissions are part of the recovery contract.

Do not pass `--clean` or `--create` merely to make a command "work" without understanding their drop/create effects and verifying the target server/database. Only restore dumps from trusted sources in least-privilege environments, as backups can contain object definitions, extensions/functions, or sensitive data.

### 10.3. Verifying engine version and actual structure

In `psql` on the restored database:

~~~sql
SELECT current_database(), current_setting('server_version');

SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_schema NOT IN (
    'pg_catalog', 'information_schema'
)
ORDER BY table_schema, table_name;
~~~

These are two high-level checks. Real systems also require verifying:

- Installed extensions and versions.
- Sequences, triggers, functions, views, materialized views, indexes.
- Roles/privileges, row-level security policies, default privileges.
- Collations and locale differences if text indexes or locale-sensitive unique constraints exist.
- Relevant tablespaces or physical settings.
- Objects used by apps/ETL living outside default schemas.

A table's existence does not prove its full structure. Verification must match actual module queries and invariants.

### 10.4. Reading Flyway state in the restored DB

If the project uses the default `flyway_schema_history` table in the corresponding schema:

~~~sql
SELECT
    installed_rank,
    version,
    description,
    type,
    checksum,
    success
FROM flyway_schema_history
ORDER BY installed_rank;
~~~

Ordering by `installed_rank` reveals the recorded execution sequence. Some migrations can be **repeatable** without a versioned `version`; thus string `MAX(version)` is not a universal indicator of true state.

Check:

1. Are any migrations marked failed or abnormal?
2. Does the history table belong to the same restored schema/data snapshot?
3. Do the migration files the app plans to run match historical checksums/descriptions?
4. Were schema edits applied outside the migration tool?
5. Is the restored copy in an **expand**, **partial backfill**, or **contract** phase?
6. Are there repeatable migrations that will rerun, and what side effects do they carry?
7. Is there a clean execution path for missing versions on this DBMS version?

If the history table lives in another schema or uses a custom name, adjust queries **to match actual config**. Never fabricate an empty history table to force Flyway to "start over" on an already-populated database.

### 10.5. Liquibase status

For Liquibase, read the configured changeset and lock tables—commonly `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`. Tie those records back to versioned changelog sources and the application's migration strategy.

Never assume you can switch to Flyway simply by copying version numbers. The two tools differ in identification, checksums, and locking; switching tools requires an explicit baseline/mapping plan.

### 10.6. Verifying that both schema and data are ready

Suppose a migration added `orders.currency`, while backfill may still be running. Check before enabling code that requires non-null values:

~~~sql
SELECT COUNT(*) AS missing_currency
FROM orders
WHERE currency IS NULL;

SELECT currency, COUNT(*) AS row_count
FROM orders
GROUP BY currency
ORDER BY row_count DESC;
~~~

The first SQL statement will fail if the `currency` column does not exist yet. That signals you must pick the matching read/migration path—**not** ad-hoc DDL to patch in the column.

If null rows remain, running new code that assumes non-null currency can be unsafe; use a compatible reader or resume the pre-designed backfill. Even when null count is 0, inspect currency codes and monetary semantics—filling wrong defaults can make numbers look valid while being inaccurate.

## 11. Java: blocking startup when the database is incompatible

In Java apps, a common failure is starting new code against a freshly restored older schema, only discovering the mismatch on the first live request hitting missing SQL columns. A **compatibility check** at deployment or startup provides an early signal.

### 11.1. Define an explicit compatibility contract

Illustrative requirements for an application release:

~~~text
orders-service release R24:
  - orders table must have currency and total_amount columns
  - orders.currency must be data-complete NOT NULL
  - minimum set of schema migrations completed
  - producers/consumers must not default amount to VND
  - engine/driver versions and extensions within tested matrix
~~~

**Startup conditions** must be verified rather than guessed from a bare version number. Some checks can run via metadata and SQL; semantic guarantees like "no consumer still treats USD as VND" require deploy/integration tests and operational evidence.

### 11.2. JDBC example checking minimum schema requirements

The following example only checks **read readiness for release R24**. It runs no migrations and modifies no data:

~~~java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import javax.sql.DataSource;

public final class RestoredDatabaseGuard {
    private final DataSource dataSource;

    public RestoredDatabaseGuard(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void verifyForR24() throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            connection.setReadOnly(true);

            DatabaseMetaData meta = connection.getMetaData();

            if (!hasColumn(meta, "public", "orders", "currency")) {
                throw new IllegalStateException(
                    "Incompatible schema: orders.currency missing");
            }
            if (!hasColumn(meta, "public", "orders", "total_amount")) {
                throw new IllegalStateException(
                    "Incompatible schema: orders.total_amount missing");
            }

            try (Statement query = connection.createStatement();
                 ResultSet rows = query.executeQuery(
                    """
                    SELECT COUNT(*)
                    FROM public.orders
                    WHERE currency IS NULL
                    """)) {
                if (!rows.next()) {
                    throw new IllegalStateException(
                        "Cannot verify currency backfill");
                }
                if (rows.getLong(1) != 0) {
                    throw new IllegalStateException(
                        "Database contains orders without currency");
                }
            }
        }
    }

    private static boolean hasColumn(
            DatabaseMetaData meta,
            String schema,
            String table,
            String column) throws SQLException {
        try (ResultSet columns =
                 meta.getColumns(null, schema, table, column)) {
            return columns.next();
        }
    }
}
~~~

Notes:

- This is an **illustrative guard**, not full database verification: metadata omits many constraints, indexes, functions, permissions, and data semantics.
- `Connection.setReadOnly(true)` is a driver/transaction-manager hint; the database account must genuinely be **read-only** when enforcing immutability at the DB.
- `SELECT COUNT(*)` on huge tables can be expensive. In production, inspect a reliably maintained backfill-status table alongside offline validation rather than turning startup into a full table scan.
- `DatabaseMetaData` can be affected by schema naming, case sensitivity, and catalog visibility privileges.
- In Spring, prevent custom guards from accidentally opening writable transactions or triggering auto-migration against an unapproved restored database.
- Validate release–schema pairs against a **tested compatibility matrix**, not merely whether a version number is "greater."

In practice, run this verification in an independent **deployment gate** rather than on every instance startup, avoiding repeated scans and reducing DB load. If the app lacks privilege to inspect migration tables, use a separate least-privilege verification identity.

### 11.3. Never silently run migrations on a newly restored database

An ORM auto-DDL setting or an app auto-migrating on first connection can cause the system to:

- Execute DDL before confirming the exact recovery point.
- Overwrite intermediate state still needed for investigation.
- Rerun backfills on mismatched data.
- Race across multiple booting instances.
- Alter forensic evidence before completing root-cause or RPO analysis.

Post-restore, enforce a **quarantine/read-only validation** phase before authorizing migrations/replays per runbook and operational approval. Do not think every app must disable Flyway/Liquibase startup permanently; the key is **explicitly controlling when and with what privileges migrations run during recovery**.

## 12. Managing backfills alongside schema versions

A migration often spans multiple steps:

~~~text
V30: ADD COLUMN currency VARCHAR(3) NULL     -> expand schema
Deploy R30: readers tolerate NULL column
Job F30: batch backfill currency             -> may run for hours
Deploy R31: all writers populate currency
V31: VALIDATE + SET NOT NULL                 -> contract schema
Deploy R32: enable foreign currencies once consumers are ready
~~~

A backup captured when job F30 was 40% complete must be restored as a **valid transitional state**, never forced straight through V31 before data and writers satisfy constraints.

### 12.1. Separate schema version from data transformation state

An application control table can track progress metadata:

~~~sql
CREATE TABLE data_migration_progress (
    migration_key    TEXT PRIMARY KEY,
    phase            TEXT NOT NULL,
    last_committed_id BIGINT,
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at     TIMESTAMPTZ
);
~~~

Example state:

~~~text
migration_key = "orders-currency-backfill"
phase = "RUNNING"
last_committed_id = 450000
completed_at = NULL
~~~

However, `last_committed_id` is trustworthy only if scan order and commit boundaries are designed cleanly. If the application inserts rows with lower IDs or updates old rows mid-backfill, a linear cursor checkpoint does not prove no gaps remain.

**Rule:** `COMPLETED` status must pair with row-count reconciliation and confirmation that writers stopped producing legacy-format rows. Never mark completion merely because a job scanned to the end of the table once.

### 12.2. Checkpoints must commit alongside the work they track

A failure mode:

~~~text
Transaction A: update 1000 orders -> COMMIT
Process crashes before updating external checkpoint.
Process restarts: reprocesses the same 1000 orders.
~~~

If the backfill operation is `SET currency='VND' WHERE currency IS NULL`, retrying may be harmless. If the transform is `balance = balance * factor`, rerunning can **apply the scaling twice**.

Appropriate safeguards:

- Conditional idempotent updates.
- Per-record data format/version tags.
- Operation IDs with unique constraints.
- Committing data and checkpoint in the same transaction where possible.
- End-to-end reconciliation if checkpoints live in another system.

Never treat `phase='DONE'` in a control table as complete without reconciling the target data.

### 12.3. Snapshots of progress tables vs. out-of-DB logs

If progress lives in the same database, backup/PITR captures it synchronously with committed data changes. If progress lives in an external file, queue, or monitoring service, post-restore states can diverge.

For example, the DB backup holds orders up to ID 500000, while the external checkpoint reads 900000. Restarting the job from 900000 would **skip 400000 rows**. Therefore, critical control-plane metadata should either live inside a consistently backed-up boundary or have a post-recovery **re-derive/reconcile** mechanism.

### 12.4. Semantically irreversible changes

Once an application writes USD orders, running older code that interprets every amount as VND is unsafe. Having an old VND-only backup does not permit freely booting old binaries against the **live database** holding new-format data.

Code rollback, data restore, and schema migration are three distinct actions:

- **Code rollback:** changing the binary/runtime.
- **Data restore:** reverting data to a recovery point.
- **Schema migration:** transforming structure and potentially data semantics.

Runbooks must specify which combinations are permitted, forbidden, or allowed only after verified transformations.

## 13. Migration files and reproducibility of recovery paths

### 13.1. Never casually edit applied migration files

A `V11__add_currency.sql` script already executed in production may still be needed to rebuild a V10 restore. If a developer edits V11 in place instead of creating a new version, the restore pipeline can:

- Hit checksum mismatches.
- Execute different V11 logic than what ran in production.
- Interpret historical data under wrong assumptions.
- Lose alignment between backups and source code.

Treat applied versioned migrations as **immutable artifacts**; express further changes in a new migration. Where repair is unavoidable per tool policy, require explicit engineering sign-off, review, and an audit trail.

### 13.2. Retain all artifacts needed for historical restores

Restoring from V10 up to V15 can require:

- Versioned DDL and data migrations V11–V15.
- Out-of-Flyway backfill code at exact tagged versions/commits.
- Feature-flag configurations from the transition period.
- Compatible libraries/drivers.
- Exception-handling and anomaly-cleanup scripts.
- Event schema mappings and adapters for legacy consumers.
- Documentation of prerequisites and execution order.

If the current repository deleted v11 backfill code because it was "no longer needed," you may hold a V10 backup yet **lose any verified path to bring it up to the current release**.

Store migrations and artifacts with version control, integrity checks, tight permissions, and retention matching the **period during which backups must remain restorable**. Never bundle secrets or credentials directly inside artifacts.

### 13.3. Repeatable migrations and changes over time

Some tools allow repeatable migrations to rerun whenever their content changes. This is convenient for views/functions, yet in recovery scenarios you must check:

- Does it touch real data or live tables?
- Did it rerun after the snapshot timestamp?
- Is the latest version compatible with the freshly restored schema?
- When re-executed, what is its impact on indexes, performance, permissions, and transactions?

Never use repeatable migrations to sneak in non-idempotent data mutations without preconditions and rollback/roll-forward plans.

## 14. Backups, schemas, and dependencies outside the database

A PostgreSQL backup can rebuild `orders` and outbox tables, yet the business system may also hold:

- Invoice PDFs and images in object storage.
- Events already published to a message broker.
- Payment statuses at external providers.
- Copies in a search index.
- Caches and session state.
- Feature flags/configs active when data was written.
- Encryption keys and key versions.

### 14.1. Scenario where DB restores backward while the broker does not

Suppose at 12:00, `OrderCreated(id=42, version=3)` was published. Due to a data error, the DB undergoes PITR back to 11:55, before that order existed. The broker still holds the event and consumers already processed it.

If the restored Java app starts and re-emits old outbox events, you risk:

- **Duplicate** events or duplicate side effects.
- Consumers retaining order 42 in search even though the source DB rolled back prior to creation.
- External payments already settled with no matching DB record.
- Colliding/reused command keys or IDs if sequence/operation ID design is unsafe.

Restoring a database **does not roll back distributed systems**. You need reconciliation strategies across brokers, search, object storage, payments, and authoritative ledgers. For payments, never simply "replay all events" or "re-send capture requests" without checking idempotency and provider state.

### 14.2. Outbox/inbox require version reconciliation

A transactional outbox is written alongside business rows in the DB and therefore restores with DB snapshots/PITR. However, a "sent" flag in the outbox only reflects snapshot-time state, not everything brokers and consumers received up to the incident.

Post-restore:

1. Identify outbox events that could be re-emitted.
2. Enforce **event ID/idempotency** at consumers.
3. Distinguish stale or out-of-order events using aggregate versions where applicable.
4. Reconcile source-of-truth with search/projections.
5. Never re-trigger external side effects without verifying prior outcomes.
6. Record the cutover boundary to aid investigation.

### 14.3. Search indexes and caches may require rebuilding

After DB data or schema rollback, search indexes may contain newer documents, fields absent in the restored schema, or records rolled back on the DB. Caches can likewise hold pre-PITR future versions.

Standard strategy:

- Invalidate or namespace-version caches at cutover.
- Build a fresh search index from the restored source of truth.
- Catch up new post-cutover changes via versioned outbox/CDC.
- Verify counts, checksums/projected fields, and stale/missing/extra documents.
- Switch aliases/read paths only once the new index passes contract checks.

Never equate "DB restore succeeded" with whole-application consistency.

### 14.4. Files/object storage may need matching recovery points

If `attachments` rows hold keys pointing to an object store, restoring the DB backward can create:

- Rows pointing to objects deleted afterward.
- Objects lacking referencing rows (orphans).
- Overwritten object bytes paired with older DB metadata versions.

Maintain object versioning/retention, metadata checks, and business reconciliation rules. A DB backup does not capture bytes stored in object storage.

## 15. Data security during restore and migration testing

Backups typically contain broader sensitive data than any API exposes—full customer lists, expired tokens, audit logs, and historical records. Restore drills and migration tests must be structured so **backups do not become a leak vector**.

### 15.1. Raw restore zones must restrict access

A sound workflow:

~~~text
Encrypted backup
    -> isolated restore environment
    -> verify engine/schema/history
    -> run migration/rehearsal under approved identity
    -> sanitize/minimize data for broader QA access
    -> export only approved test dataset
    -> expire and delete all raw temporary copies
~~~

Before data is sanitized:

- Do not grant open developer/CI access.
- Do not expose public endpoints or outbound connections to real email/payment/webhook providers.
- Supply credentials and encryption keys through approved mechanisms.
- Do not dump sensitive rows into logs when migrations fail.
- Enforce least privilege, auditing, and retention limits.
- Never relax access controls just because an environment is named `staging`.

### 15.2. Masking can invalidate migration test conditions

A subtle trap: if a migration transforms legacy email/address formats or attributes with skewed distributions, **masking beforehand** can erase real failure edge cases. Conversely, exposing raw data to QA is unsafe.

Solution:

1. Run **rehearsals needing original data** inside a restricted enclave with production-equivalent controls.
2. Record outcomes via aggregate metrics/checks without exposing PII.
3. Build synthetic/sanitized fixtures covering edge cases for broader QA/dev testing.
4. When reproducing a data-specific bug, share only the **technical pattern of the defect**, never real identities.

A masked dataset does not accurately represent production performance characteristics, as selectivity, skew, string lengths, and NULL ratios change; build synthetic datasets with realistic distributions.

### 15.3. Manifests and logs must also be protected

Even if a manifest only lists database names, schemas, and bucket paths, it helps attackers map infrastructure. Restrict access to recovery audit metadata and omit passwords, keys, or secret-bearing connection strings.

SQL debugging should never print full failing PII rows to centralized log systems with broader test-team access. Log error classes, constraints, migration IDs, and row counts without exposing personal data.

## 16. Metrics and evidence confirming version–backup compatibility

A recovery dashboard should show more than "backup job green." It should answer **whether the service can actually be rebuilt from that backup**.

| Signal | Purpose |
|---|---|
| Last successful backup age | Is the backup on schedule and fresh enough for RPO? |
| Backup set integrity | Do files/manifests pass checksums; are decryption keys intact? |
| Recovery point/LSN coverage | Does base backup + WAL reach needed recovery points? |
| Engine version compatibility | Are compatible DB images/binaries available for the backup? |
| Schema history snapshot match | Does restored history match manifest and source artifacts? |
| Missing/failed migrations | Are any steps pending or failed? |
| Backfill completion | Does data satisfy new schema invariants? |
| App compatibility test | Does the target release read/write restored data properly? |
| Restore drill duration | What RTO is actually achieved? |
| Measured recovery point loss | Actual RPO vs. target? |
| Constraint/data invariant checks | Are FKs, unique keys, balances, totals, and states valid? |
| External consistency state | Do broker, search, object store, and payments need reconciliation? |
| Backup/restore access audit | Who downloaded, decrypted, restored, or altered permissions? |

### 16.1. Defining "verified" in tiers

| Tier | What was done? | What remains unproven? |
|---|---|---|
| 1. File exists | Backup set and metadata exist | File uncorrupted, right DB |
| 2. Integrity check | Bytes/manifest verified against trusted source | SQL/schema/application runnable |
| 3. Archive readable | Tool reads TOC or headers | All rows/constraints restorable |
| 4. Restore succeeded | New DB started cleanly | App, permissions, backfill, business state valid |
| 5. App integration validated | Java service passes core flows | External systems consistent, RTO/RPO met |
| 6. Full rehearsal | Measured restore + validation + cutover/reconciliation for scenario | Future incidents may still differ from test scenario |

Never slap a `RESTORABLE` label based solely on `pg_dump` exiting 0 or `pg_restore --list` reading the archive. Only a restore drill with business tests yields full evidence.

### 16.2. Automating version-drift checks

A deployment/recovery gate can execute:

1. Read schema version from the restored DB using the project's tool.
2. Compare against expected migration sets and signed/versioned checksums.
3. Check DBMS version and required extensions.
4. Confirm backfill/format migration states.
5. Run JPA schema validation and critical JDBC queries.
6. Test transaction rollbacks, unique/FK constraints, and sample read/write flows.
7. Verify outbox and external dependencies are safe for cutover.
8. Emit a report containing only metadata and metrics, omitting sensitive data.

If any mandatory condition fails, the system should **fail closed**: never open write traffic to an unverified restore.

## 17. Example runbooks for two scenarios

### 17.1. Scenario A: recovering after accidental deletion on the current schema

Suppose the system is on schema V18; at 10:30 an accidental `DELETE` runs, physical backups + WAL exist, and the goal is recovery to 10:29.

**Before restore:**

- Halt automated tasks that could write further bad data.
- Record incident time, affected objects, and usable logs/audits.
- Verify the backup set and WAL coverage span 10:29.
- Check whether valid post-10:29 transactions need separate recovery.

**In the isolated zone:**

1. Perform PITR to the chosen recovery target excluding the bad DELETE.
2. Read schema/migration history on the restored DB: V18 may already be replayed if V18 happened before 10:29.
3. Verify pre-/post-error data and related tables.
4. Do not rerun V18 if it was already replayed.
5. Test the matching release and constraints.
6. Choose selective data recovery or full-DB cutover based on RPO and newer transactions.

**Post-recovery:**

- Reconcile valid transactions excluded by rolling back time.
- Check broker/search/object store/outbox.
- Monitor schema errors, SQL errors, replication lag, and latency.
- Preserve evidence: recovery point, migration state, app release, items requiring reconciliation.

### 17.2. Scenario B: older V10 backup, service currently running V15

A three-month-old logical backup has schema V10; current V15 code requires the `order_totals` table and non-null currency.

**Do not:** restore V10 into the live DB and immediately start V15 with ORM auto-update enabled.

**Verifiable plan:**

1. Pick a compatible engine/tool to restore V10 in an isolated environment.
2. Restore V10's exact schema/history; verify checksums and data.
3. Fetch the **versioned migrations V11–V15** plus backfill artifacts/feature contracts.
4. Apply V11 expansion, running transitional readers/writers if migrations require them.
5. Execute conditional historical backfill, verifying results and exception rows.
6. Run constraint/index and contract migrations in the tested order.
7. Verify currency codes, totals, FKs, sequences, and permissions.
8. Boot release V15 in the isolated zone and test critical use cases.
9. Reconcile differences against external sources of truth if restoring the live service.
10. Cut over only after deciding how transactions from the intervening three months will be handled.

The last point is crucial: "upgrading V10 to schema V15" does not resurrect transactions **that occurred after the backup date**. Compatible schema versions are necessary, not sufficient to guarantee RPO.

## 18. Migration verification checklist during recovery

Before running migrations on a restored DB, teams can check:

- Verified backup set ID and recovery point?
- Data belongs to the right tenant/schema/source?
- DBMS major version and extensions match?
- Inspected actual schema and history table at the snapshot?
- Any migrations executing non-transactional or irreversible DDL?
- Any unfinished backfill jobs or jobs writing to external sources?
- Any scripts non-idempotent if rerun?
- Any generated IDs/sequences requiring verification after import?
- Any amount/currency/timezone/collation shifts altering data meaning?
- Any legacy services/consumers still accessing the transitioning schema?
- Assessed locks/table rewrites/replication lag and resource budgets?
- Tested JPA/JDBC reads/writes, rollbacks, constraints, and historical rows?
- Plan to reconcile broker, search, cache, and object store post-restore?
- Restricted access to production data inside the restore zone?
- Stop/go criteria approved by data owners and operations?

Not every scenario needs equal depth on every item, yet constraints affecting correctness must never be skipped merely because "the SQL file exists."

## 19. Common mistakes

| Mistake | Consequence | Right approach |
|---|---|---|
| Recording only backup filename and creation date | Unclear schema/app/engine compatibility | Manifest with recovery point, versions, dependencies |
| Tagging schema version by querying after dump without snapshot sync | Metadata misdescribes file contents | Capture/verify version inside the same snapshot or post-restore |
| Treating Flyway version as complete data state | Backfill may be only partially done | Track and validate data migrations separately |
| Booting latest app directly on an old backup | Missing-column SQL failures or data misinterpretation | Deployment gates and verified migrations |
| Letting ORM auto-alter schema during recovery | Destroys evidence / wrong timing | Quarantine, inspect, migrate per runbook |
| Rerunning migrations already present in PITR WAL | Duplicate DDL or corrupt data | Inspect schema/history after WAL replay |
| Editing old migration files instead of adding new ones | Checksum mismatches and lost reproducibility | Versioned immutable migrations + review |
| Dumping data only and applying onto current schema | Column/type mismatches | Synchronized schema+data backups or explicit mapping |
| Assuming physical backups work across DB major versions | Incompatible file formats/catalogs | Match engine version and follow vendor upgrade procedures |
| Omitting roles, extensions, or keys from backups | SQL restore misses permissions/functions | Dependency inventory and restore drills |
| Assuming DB restore rolls back brokers/payments | Side effects and projections diverge | Business reconciliation and idempotency |
| Counting backup files without test-restoring | Corrupt backups or missing WAL | Restore drills with the real application |
| Restoring raw production backups into CI tests | Leaks historical data/secrets | Isolated enclave, masking, gated access |
| Running `down migration` to undo semantic changes | Irreversible precision/data loss | Roll-forward or planned restore/reconcile |
| Deleting old backfill code | Cannot upgrade old backups to current release | Retain artifacts for the entire recovery window |
| Confusing migration checksums with backup checksums | Fails to catch altered/corrupt backup files | Two independent checks, protected manifests |
| Cutting over with unverified schema compatibility | App writes wrong or corrupt data | Stop/go gates based on invariants and compatibility tests |

## 20. Self-check exercises

### Exercise 1. Which schema is inside the backup?

`pg_dump` starts at 01:00 and finishes at 01:20. Migration V10 runs at 01:10. Can you tag the dump `schemaVersion=V10` based solely on completion time?

**Hint:** No. Evaluate snapshot timing and locks/DDL during the dump, then verify history/schema from a restore or snapshot-bound metadata.

### Exercise 2. Migration version updated, backfill incomplete

A backup has Flyway history through V13; 20% of `orders.currency` rows remain null. App V14 requires non-null currency. Can traffic open immediately?

**Hint:** No. Schema version does not guarantee data migration completion. Finish/validate backfill or deploy a compatible reader per contract before enabling V14.

### Exercise 3. PITR and DDL replay

Base backup is at V20; WAL replays past when migration V21 committed. Should V21 be rerun immediately?

**Hint:** Do not blindly rerun it. Inspect schema and history on the restored DB; if V21 DDL/migration already replayed, proceed from that state.

### Exercise 4. Restoring an old copy for new code

Backup V10 lacks the `order_totals` table. Code V15 requires it. What must be prepared?

**Hint:** Isolated restore, versioned migrations V11–V15 and backfill logic, legacy data checks, and schema/app compatibility tests before cutover.

### Exercise 5. File checksum vs. migration checksum

`orders-db.dump` passes its checksum, yet Flyway reports a checksum mismatch. What does this indicate?

**Hint:** Backup bytes are intact, while current migration scripts differ from history. Investigate edited/repaired files and schema drift rather than treating either checksum as replacing the other.

### Exercise 6. Legacy app and new currency

After migration V12, the new app writes USD orders; the old app treats every `amount` as VND. If SQL queries succeed without error, are they compatible?

**Hint:** No. Structure parses, yet monetary semantics are broken; run a currency-aware release or keep the feature gate off.

### Exercise 7. External checkpoint outside the database

Backfill checkpoint in object storage reads `lastId = 900000`; the DB backup only contains commits up to ID 500000. Can the job resume from 900000?

**Hint:** No. Reconcile the checkpoint against restored data state; an external progress pointer is not automatically consistent with the DB.

### Exercise 8. Physical backups and major versions

Can a physical data directory from an older PostgreSQL major version be copied straight into a newer major version's data directory and started?

**Hint:** Not by default. Physical format/version must match; use PostgreSQL-supported upgrade or logical restore methods.

### Exercise 9. Full database dump and roles

Does a full-database `pg_dump` automatically include all cluster-wide roles and global configuration?

**Hint:** No. Plan separately to preserve global objects needed for restore, privileges, and extensions/configuration.

### Exercise 10. Post-restore events

The DB restores to before order 42 was created, yet the broker already received `OrderCreated(42)` and search still holds that document. Is action needed?

**Hint:** Yes. DB restore does not roll back brokers or search; reconcile source-of-truth, outbox, idempotency, and projections.

### Exercise 11. Is an intact backup file enough?

`pg_restore --list` reads the archive and its checksum matches. Can production RTO/RPO be declared met?

**Hint:** Not yet. Complete a full restore, test the application, dependencies, data, and measure recovery point/duration in a concrete scenario.

### Exercise 12. Old migration file edited

A developer edits `V11__add_currency.sql` after it already ran in production. Why is restoring from V10 risky?

**Hint:** Restoring V10 requires running V11, whose modified script may behave differently from production history, breaking reproducibility and causing checksum mismatches. Keep applied versioned migrations immutable and add new migrations instead.

### Exercise 13. Restoring in test environments

A team wants to copy a raw production backup into CI to test migrations before masking data. Is this safe?

**Hint:** No unless CI has production-equivalent security. Restore raw copies in a controlled enclave, run sensitive tests there, and sanitize before widening access.

### Exercise 14. Changing data semantics

A migration converts `amount` from minor units to major units rounded to two decimals. Can a down migration always restore every exact original value?

**Hint:** No. The transform can lose precision/information. Identify irreversible steps, plan roll-forward, and retain backups for reference.

### Exercise 15. New schema, old data missing recent transactions

Upgrading a three-month-old V10 backup to schema V15 recover orders created during those three months?

**Hint:** No. Migrations solve schema compatibility, not missing transactions. Design separate RPO/backup/PITR and reconciliation mechanisms.

## 21. Summary

- **Backups must be treated as versioned state sets.** Bind them to schema history, data/semantic version, application releases, DBMS version, recovery point, and cross-system dependencies.
- **Schema version alone does not fully describe data.** Partial backfills, feature flags, and multi-version writers create transitional states only specific releases read accurately.
- **Logical dumps and physical/PITR carry different contracts.** Logical backups require consistent schema/data snapshots; PITR WAL replay may already have restored DDL, so never rerun migrations blindly.
- **Manifests and migration histories complement each other.** Backup digests protect bytes; migration checksums guard migration sources; inspecting real schema and data establishes compatibility.
- **Restores need isolation and verification.** Inspect schema/history, run verified migrations/backfills, test the Java app, and enforce stop/go gates before opening traffic.
- **Upgrade-path reproducibility matters.** Retain old migration artifacts, backfill code, release compatibility records, and runbooks for the full retention lifetime of backups.
- **Do not overlook external systems.** Brokers, outbox, search, caches, object stores, and payment providers may sit at different points than the restored DB and require reconciliation and idempotency.
- **Restorability must be measured.** An intact backup file proves neither RPO/RTO compliance nor business recovery; real restore drills and evidence are required.

Managing schema versions alongside backup data is part of **resilience engineering for Java systems**, not merely a file-naming convention. When every backup set can be linked to verified schemas, data formats, migration history, application releases, and recovery points, operations teams gain the foundation to return systems to a **business-accurate, explainable, and safely evolvable state**.
