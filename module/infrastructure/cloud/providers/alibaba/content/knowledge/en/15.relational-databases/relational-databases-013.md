# Engine upgrades and application compatibility testing

An ordering system running **ApsaraDB RDS for MySQL 5.7** may operate reliably for years, yet eventually needs upgrading to **MySQL 8.0 or 8.4** for security patches, performance gains, and avoiding reliance on an end-of-life release. Operations teams often ask: “Will clicking **Upgrade** in the Console succeed?”. The more crucial question is **whether the application will continue reading, writing, committing transactions, authenticating, and meeting SLOs once the engine version changes?** Legacy SQL may hit a newly reserved keyword; default collations or `sql_mode` may shift; an older JDBC driver may fail authentication negotiation; a PostgreSQL extension may lack a target-version build; connection pools may fail to reconnect during primary/secondary switches.

**Database engine upgrades** replace the database management software version itself—distinct from scaling CPU/RAM or changing storage tiers. This change cuts across every layer: engine, parameter group, schema, SQL, drivers, ORM, replication, proxies, networking, backups, observability, and recovery planning. A safe upgrade does not end when RDS flips to “Running”; it finishes only when **data and application verification pass**, backed by cutover evidence, clear ownership, monitoring schedules, and incident response paths.

This lesson belongs to the **Relational Databases** chapter in **CLOUD_PROVIDERS_ALIBABA**. The module teaches building and operating applications on Alibaba Cloud—from accounts/RAM, VPC, ECS, and OSS to RDS/PolarDB, ACK containers, serverless, and event integration—requiring learners to design for security, scalability, monitoring, and cost control. The running example is a **Spring Boot ordering API** on ECS/ACK/SAE backed by **RDS MySQL 5.7**, upgrading to 8.0 along two routes: **direct upgrade when eligible**, or **provisioning a new RDS 8.0 target and migrating via Data Transmission Service (DTS)**.

> **Scope and disclaimer:** guidance references Alibaba Cloud documentation through **November 29, 2026**. Supported upgrade paths, editions, disks, regions, and releases evolve; **Console state, precheck reports, and exact version/instance documentation** govern actual execution. All database names, IDs, endpoints, accounts, metrics, and test outcomes are illustrative. **Never execute `ALTER`, upgrades, cutovers, DTS migrations, or restores in production** solely based on lesson examples; data-affecting changes require backups, owners, and formal change approval.

## 1. Learning objectives

After completing this lesson, learners can:

1. Distinguish **major/minor/revision engine versions**, instance specifications, storage migrations, and schema migrations.
2. Inventory dependencies across **engine → SQL/schema → JDBC/ORM → application → proxy/replicas/DTS**.
3. Compare **RDS MySQL direct vs DTS** upgrade paths, **RDS PostgreSQL in-place/blue-green/zero-downtime/DTS**, and **PolarDB**-specific constraints.
4. Perform **read-only** inventories and prechecks across versions, table engines, SQL modes, collations, PostgreSQL extensions, replication, backups, and privileges.
5. Test **authentication, JDBC connectivity, transaction isolation, SQL semantics, migration scripts, stored procedures, triggers, encoding, timezones, and performance**.
6. Build rehearsal environments via backup/restore or migration into an **isolated** instance; calculate **RPO/RTO** and write-freeze windows.
7. Execute canary/blue-green and cutover plans enforcing **single-writer** discipline without assuming one-click engine rollback.
8. Use DTS full load, incremental sync, and data verification within their limits, handling lag and discrepancies.
9. Configure observability across RDS/PolarDB, APIs, CloudMonitor, Database Autonomy Service (DAS), SLS, and cost alerts.
10. Complete a compatibility design lab and report **without creating or altering production data**.

## 2. Classifying changes before choosing an execution path

| Change | Examples | Typical impact |
| --- | --- | --- |
| **Minor/patch** | AliSQL build update within MySQL 8.0; AliPG same major | Bug/CVE fixes, parameters, failovers, brief connection drops |
| **Major version** | RDS MySQL 5.7 → 8.0; 8.0 → 8.4; PostgreSQL 14 → 16 | SQL/DDL/auth/plugin/driver changes; requires prechecks and full app testing |
| **Revision/kernel** | New PolarDB MySQL 8.0.1 kernel revision | Kernel patches, features/optimizer updates; potential restart/failover |
| **Instance spec** | 2 vCPU/8 GiB → 4 vCPU/16 GiB | Capacity changes; possible restart/switchover |
| **Storage type** | Local SSD → ESSD | Alters upgrade eligibility, throughput/latency/pricing |
| **Schema migration** | Adding `NOT NULL`, altering indexes, changing column types | Locking hazards and multi-version app compatibility risks |
| **Database platform migration** | RDS MySQL → PolarDB for MySQL | Requires reviewing compatibility, networking, replication, pricing, cutover |

**Minor does not imply harmless**; a patch can alter optimizer choices or query behavior. **Major is never just a bigger number**: protocols, SQL semantics, extensions, replication, and defaults can all change.

### 2.1. Engine version differs from client protocol version

A Spring Boot service typically bundles:

- JDBC / MySQL Connector/J or PostgreSQL JDBC driver inside the application image.
- Hibernate/JPA ORM and Spring Data.
- HikariCP connection pool plus Flyway/Liquibase libraries.
- Database proxies or read/write splitting layers.
- Application SQL statements, stored procedures, triggers, and scheduled jobs.

An RDS engine upgrade can succeed cleanly while **the application still fails** because an old driver rejects the auth plugin, Hibernate dialect mismatches, or default SQL rules changed. Test clients against the target engine **before** cutover day.

## 3. Placing the upgrade in Alibaba Cloud architecture

~~~mermaid
flowchart TB
  C["Web / Mobile client"] --> API["Spring Boot API on ECS / SAE / ACK"]
  API --> POOL["JDBC Driver + HikariCP + ORM"]
  POOL --> PROXY["RDS DB Proxy / Endpoint (if present)"]
  PROXY --> OLD["RDS MySQL 5.7: source"]
  OLD --> REPL["RDS secondary / read-only replicas"]
  OLD -. "DTS full + incremental sync" .-> NEW["RDS MySQL 8.0: target"]
  OLD -. "Backups / logs" .-> BACK["RDS Backup & PITR"]
  NEW -. "Metrics / slow query" .-> MON["CloudMonitor / DAS / SLS"]
  OLD -. "Metrics / slow query" .-> MON
  NEW --> VALID["Staging / canary & data verification"]
  VALID -. "Approved cutover" .-> POOL
~~~

In this architecture, **the source must remain the authoritative writer** until cutover. DTS streams changes to the target to minimize downtime; if a new app writes concurrently to the target while the source continues accepting writes, **split-brain** data divergence occurs. Never treat the diagram as literal commands—it is a **responsibility and data-flow model**.

### Scope to inventory

| Category | What must be recorded |
| --- | --- |
| Resources | Account/region, InstanceId, edition, disk type, primary/secondary, read replicas |
| Engine | Current major/minor/patch; target version; end-of-support dates |
| Network | VPC, vSwitch, security groups/whitelists, SSL/TLS, private endpoints |
| Users/auth | DB accounts/roles/grants, TLS CAs, RAM/DTS roles, auth plugins |
| Schema | Tables, indexes, triggers, views, functions, procedures, events, partitions |
| Runtime | Java/Spring/Hibernate, JDBC driver, connection pools and retry settings |
| Data | Total footprint, hot tables, large BLOBs, binlog/WAL volume, transaction sizes |
| Operations | RPO/RTO, maintenance windows, backup retention, cutover owner |
| Observability | QPS/TPS, p95, replication lag, deadlocks, slow SQL, resource consumption |
| Cost | Source + target overlap, DTS tasks, storage/backups, bandwidth, test loads |

## 4. Version lifecycle: why upgrade on time?

### 4.1. Security and support

Per **RDS MySQL Major engine version lifecycle** documentation updated October 2026, Alibaba Cloud may extend support for certain versions after upstream MySQL community EOL. However, extended support **does not guarantee every upstream security patch** and is not an excuse to defer indefinitely.

Record in your governance dossier:

1. **Community End-of-Life** date.
2. **Alibaba Cloud RDS support timeline** for the specific engine version.
3. Upgrade roadmap to RDS-supported targets, including intermediate hops.
4. Release notes covering mandatory minor patches prior to major hops.
5. Application owner responsibilities for testing and code changes.

MySQL 5.7 reached community EOL before 2026; per RDS tables updated October 2026, RDS extended-support dates for certain versions may extend further. **Dates marked “estimated” can change**, so check product announcements before locking roadmaps.

### 4.2. Minor versions and maintenance windows

Per the **RDS for MySQL minor version upgrade** guide updated August 2026:

- RDS MySQL defaults to **automatic minor engine upgrades** during maintenance windows, with Manual selection available conditionally.
- Even when set to Manual, versions carrying severe bugs or marked deprecated/offline may still be scheduled by the platform.
- Minor upgrades may trigger **primary/secondary switchovers** and brief connection drops.
- You **cannot downgrade** back to an older minor version afterward; in-flight upgrades cannot simply be canceled mid-run.
- Read-only replicas must be upgraded before the primary per product ordering rules when significantly outdated.

**Never confuse RDS maintenance windows with app release schedules.** Ensure Hikari pooling reconnects cleanly, clients retry safely, and ops notices prevent upgrades from looking like “random RDS failures”.

## 5. RDS for MySQL: choosing the major upgrade path

The RDS MySQL **Upgrade the database version** doc updated **November 2, 2026** outlines two paths:

1. **Direct upgrade in the Console** when edition, disk type, engine, proxy, and instance health qualify.
2. **New RDS instance + Data Transmission Service (DTS)** when direct upgrade is unsupported or an isolated target environment is needed.

### 5.1. Supported upgrade paths

| Source | Next supported target | Notes |
| --- | --- | --- |
| MySQL 5.5 | 5.6 | Legacy versions; check availability and product prerequisites |
| MySQL 5.6 | 5.7 | Sequential hop requiring dedicated prechecks |
| MySQL 5.7 | 8.0 | SQL, client, collation, and authentication changes |
| MySQL 8.0 | 8.4 | Supported path per 2026 RDS documentation |

**Never skip from 5.6 straight to 8.0 via direct upgrade.** Multi-hop paths require separate prechecks, backups, tests, and maintenance plans at each step—do not treat a multi-step sequence as an atomic rollbackable transaction.

### 5.2. Specific prerequisites for direct upgrades

Key conditions from the November 2, 2026 guide:

- **Serverless RDS MySQL does not support direct Console major upgrades**; you must use DTS migration.
- Cluster Edition using **MySQL Group Replication (MGR)** cannot perform direct upgrades per documentation.
- Tables must use **InnoDB**; certain editions/disks enforce table-count or encryption caps.
- The instance must be **Running**, primary/secondary healthy, with acceptable replication lag.
- **Database proxies**, if enabled, must meet **minimum minor versions** for the path: docs list **1.13.41+ for 5.7→8.0** and **2.25.11+ for 8.0→8.4**.
- Certain High-availability Editions with **premium performance local disks + TDE** must use **DTS** because direct upgrades do not support TDE and enabled TDE cannot be turned off.
- Deprecated legacy instance families may be ineligible; verify read-only instance specs and replica constraints.

**Never assume conditions apply uniformly across all versions and editions.** Generate the **Upgrade Check Report** on your actual instance to see exact blockers.

### 5.3. Comparing direct upgrade vs DTS migration

| Criterion | Direct Console upgrade | New target + DTS |
| --- | --- | --- |
| Keep instance ID / endpoint | Per RDS direct mode | Target gets a new instance/endpoint requiring switchover |
| Jump across multiple majors | No; step through supported hops | Depends on DTS source/target compatibility matrix |
| Parallel rehearsal | Harder; requires restoring clone from backup | Can test target directly prior to cutover |
| Downtime | Switchover/upgrade window, varying by edition/disk | Controlled by write freeze + sync lag + cutover |
| Engine rollback | **Cannot directly downgrade** | Source stays available for fallback if data reconciliation fits |
| Total cost | Mostly base RDS/backup/usage | Adds parallel target RDS + DTS + network/storage fees |
| Best suited for | Clean precheck PASS, maintenance window tolerated | Needs full rehearsal, direct blockers exist, or tight downtime |

**DTS is neither automatically risk-free nor “zero downtime”.** Incompatible schemas/SQL, failed DTS prechecks, missing target grants, large replication lag, mismatched sequences/auto-increment values, or missing single-writer fences at cutover still risk data loss.

### 5.4. MySQL upgrade precheck

Navigate to **RDS Console → Instance → Major Version Upgrade → Upgrade Check → Create upgrade check report** with valid permissions. Review blocking errors and warnings; remediate non-InnoDB tables, replica lag, outdated proxies, incompatible tables/parameters, legacy instance types, and low disk space.

Before a major upgrade, record **parameter templates and custom overrides**, because system templates may swap to target defaults and **custom templates may not carry over automatically**. Never rely on unverified settings post-upgrade.

## 6. RDS PostgreSQL: distinct from MySQL workflows

RDS PostgreSQL's **Major version upgrade** doc updated **July 30, 2026** describes four modes:

| Mode | Mechanism | Operational impact | What to understand |
| --- | --- | --- | --- |
| **In-place** | `pg_upgrade` on the existing instance | Includes a **read-only** window; service interruption | No one-click rollback to prior engine version |
| **Blue-green** | Provision new RDS from backup, `pg_upgrade`, switchover endpoint | Requires read-only phase; provides isolated test target | Conditionally retains original instance for fallback |
| **Zero-downtime** | Snapshot upgrade + **logical replication** catch-up | Writes continue mostly uninterrupted; final cutover pauses writes briefly | Not literally zero seconds impact; DDL forbidden |
| **DTS migration** | New RDS target, full/incremental migration | Manual endpoint switch and verification | Requires one task per database if multi-DB per guide |

### 6.1. Conditions for PostgreSQL zero-downtime upgrades

Per the August 20, 2026 guide:

- Applies to source PostgreSQL **16 or earlier** per product specs at that time; uses **cloud disks**—not all local disks, serverless, or dedicated clusters qualify.
- Requires `wal_level = logical` for logical replication; otherwise precheck blocks.
- **DDL is prohibited** from upgrade start until switchover completes.
- Replication slots/pubs/subs, WAL volume, long transactions, and sequence counts impact lag and cutover duration.
- Target is built from snapshot + `pg_upgrade`; source keeps taking updates until final catch-up.
- Final switchover turns source **read-only for several seconds** depending on sequence and transaction counts—“zero-downtime” is the feature name, not a guarantee of **0.0 s interruption**.
- Downstream DTS tasks or replication subscriptions may need **recreation or revalidation** afterward.

### 6.2. Extensions and roles

PostgreSQL relies heavily on extensions like `postgis`, `pg_stat_statements`, `pg_cron`, `pgvector`, or `pgaudit`. The **Supported Extensions List** updated September 2026 maintains a matrix across **major/minor versions and editions**; an extension may lack matching target versions or require `shared_preload_libraries`.

Check **installed vs available extension versions**, conversion functions, collations, and authentication rules; never blindly execute `ALTER EXTENSION UPDATE` in production just because the target engine is newer.

### 6.3. Do not assume easy downgrades

In-place `pg_upgrade` has no `git revert`. Blue-green retains the source for conditional traffic fallback, yet **once the target accepts writes, new data does not automatically replicate back to source**. Rollback decisions must weigh **RPO and reverse synchronization**—never swap DNS back and let two branches diverge.

## 7. PolarDB and RDS do not share all upgrade APIs

**PolarDB for MySQL** uses a distinct kernel, editions, database proxy, and decoupled compute/storage architecture; versions appear as **MySQL-compatible 5.7 or 8.0.1/8.0.2** with dedicated kernel revisions. Never apply RDS MySQL `UpgradeDBInstance...` commands or RDS disk/edition prerequisites verbatim to PolarDB.

- Check **kernel version** in the PolarDB Console or supported version variables.
- Verify **major/revision upgrades** strictly against PolarDB editions and release notes.
- For version/architecture migrations, docs specify **creating a target PolarDB cluster** and synchronizing data through supported methods.
- MySQL wire compatibility does not erase differences in **JDBC drivers, authentication, collations, SQL optimizers, proxy/session state, or transaction semantics**.
- For PolarDB for PostgreSQL or Oracle-compatible engines, consult **their specific product/dialect docs** instead of assuming RDS PostgreSQL in-place rules apply.

**Distinguish three operations:** RDS major upgrades, PolarDB kernel/revision upgrades, and migrating from RDS MySQL to PolarDB have entirely separate procedures, pricing, and HA semantics.

## 8. Read-only pre-change inventory: MySQL

The queries below are **read-only** for a user with scoped `SELECT` privileges. Although `information_schema` writes nothing, querying hundreds of thousands of tables still incurs metadata overhead; run investigations off-peak.

~~~sql
-- Version and compatibility environment: SELECT/SHOW only.
SELECT VERSION() AS engine_version;
SHOW VARIABLES WHERE Variable_name IN (
  'version_comment',
  'sql_mode',
  'time_zone',
  'character_set_server',
  'collation_server',
  'collation_connection',
  'lower_case_table_names',
  'transaction_isolation',
  'default_authentication_plugin'
);

-- Inspect table engines; direct RDS major upgrades require InnoDB
-- across documented editions/paths.
SELECT TABLE_SCHEMA, ENGINE, COUNT(*) AS table_count
FROM information_schema.TABLES
WHERE TABLE_SCHEMA NOT IN ('mysql','information_schema',
                           'performance_schema','sys')
  AND TABLE_TYPE = 'BASE TABLE'
GROUP BY TABLE_SCHEMA, ENGINE
ORDER BY TABLE_SCHEMA, ENGINE;

-- Count tables and estimated footprint per schema.
SELECT TABLE_SCHEMA,
       COUNT(*) AS tables,
       ROUND(SUM(DATA_LENGTH+INDEX_LENGTH)/1024/1024,1) AS estimated_mb
FROM information_schema.TABLES
WHERE TABLE_SCHEMA NOT IN ('mysql','information_schema',
                           'performance_schema','sys')
GROUP BY TABLE_SCHEMA
ORDER BY estimated_mb DESC;
~~~

**Note:** `SHOW VARIABLES WHERE Variable_name IN (...)` omits variables removed in a given engine; note the absence rather than treating it as a query bug. `information_schema.TABLES.DATA_LENGTH` is an estimate and does not replace RDS Console storage metrics.

### 8.1. MySQL 5.7 → 8.0/8.4 SQL and connection pitfalls

| Change area | Application symptom | How to inspect |
| --- | --- | --- |
| Reserved keywords | `SQLSyntaxErrorException` on columns/tables like `rank`, `window` | Scan SQL, quote or rename identifiers properly |
| `sql_mode`/strictness | `INSERT` fails where values used to coerce silently | Compare modes and test edge values |
| Collation | `Illegal mix of collations`; altered Vietnamese sort/filter | Audit column/database/connection collations |
| Auth plugin / TLS | JDBC auth handshake failures, SSL errors | Verify driver version, user auth plugin, CA/TrustStore |
| Charset | Corrupted Unicode/emoji | Test `utf8mb4` encoding end-to-end |
| Query optimizer | Changed query plans and latency | Check `EXPLAIN`, slow SQL, Performance Insights, DAS |
| Collation/unique | Unique constraint flags newly colliding duplicates | Scan production-like datasets for collisions |
| DDL/metadata | Deprecated functions/types or implicit conversions | Test migrations and stored routines |
| Timezone | Shifted timestamps | Check UTC boundaries, JVM timezone, DB server/session |
| Connector/ORM | `CommunicationsException`, dialect mismatches | Verify HikariCP/JDBC/Hibernate upgrade matrix |

**Never run bulk `ALTER TABLE CONVERT TO CHARACTER SET...` directly in production just to “fix collations”.** It can rebuild tables, hold locks, or alter uniqueness/sorting semantics. Analyze datasets, DDL footprints, and migration plans in staging under separate approval.

### 8.2. Collation and routine inventory

~~~sql
-- Read-only: inspect tables/columns with differing collations.
SELECT TABLE_SCHEMA, TABLE_NAME, TABLE_COLLATION
FROM information_schema.TABLES
WHERE TABLE_SCHEMA = 'orders'
  AND TABLE_TYPE = 'BASE TABLE';

SELECT TABLE_NAME, COLUMN_NAME, CHARACTER_SET_NAME, COLLATION_NAME
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = 'orders'
  AND CHARACTER_SET_NAME IS NOT NULL;

-- Inventory routines/triggers needing compatibility testing.
SELECT ROUTINE_SCHEMA, ROUTINE_TYPE, COUNT(*) AS total
FROM information_schema.ROUTINES
WHERE ROUTINE_SCHEMA = 'orders'
GROUP BY ROUTINE_SCHEMA, ROUTINE_TYPE;

SELECT TRIGGER_SCHEMA, COUNT(*) AS triggers
FROM information_schema.TRIGGERS
WHERE TRIGGER_SCHEMA = 'orders'
GROUP BY TRIGGER_SCHEMA;
~~~

An RDS MySQL 5.7 database might use `utf8mb4_general_ci` on existing columns, while MySQL 8.0 introduces `utf8mb4_0900_ai_ci` defaults in certain contexts. **Do not assume existing table collations flip automatically on upgrade.** Inspect `information_schema` on the target and specify explicit collations where comparison logic requires them.

## 9. Read-only pre-change inventory: PostgreSQL

~~~sql
-- PostgreSQL; run via psql or an authorized read client.
SELECT version();
SHOW server_version;
SHOW server_version_num;
SHOW client_encoding;
SHOW TimeZone;
SHOW default_transaction_isolation;
SHOW wal_level;
SHOW max_wal_senders;

-- Installed extensions: record version and schema.
SELECT e.extname,
       e.extversion,
       n.nspname AS schema
FROM pg_extension e
JOIN pg_namespace n ON n.oid = e.extnamespace
ORDER BY e.extname;

-- Extensions offered by the current engine.
SELECT name, default_version, installed_version
FROM pg_available_extensions
ORDER BY name;

-- Inspect replication slots / subscriptions.
SELECT slot_name, slot_type, active
FROM pg_replication_slots;
SELECT subname, subenabled FROM pg_subscription;
~~~

These queries modify no state. Querying `pg_subscription` may require elevated privileges; `permission denied` differs from having zero subscriptions. Request an appropriately scoped monitoring role beforehand.

### 9.1. PostgreSQL compatibility checklist

- **SQL dialect:** reserved words, function behavior, casts, grouping, JSON/JSONB semantics, query planner.
- **Collation/locale:** ICU/libc versions, text comparison, and index consistency.
- **Extensions:** compatibility of `postgis`, `pg_cron`, `pg_stat_statements`, `pgaudit`, etc., across major/edition matrices.
- **Driver:** PostgreSQL JDBC version, server-side prepared statements, SSL/TLS, SCRAM auth.
- **Auth:** roles/logins, grants/default privileges, managed `pg_hba.conf` rules.
- **Schema:** foreign keys, identity/sequences, materialized views, partitioning, triggers.
- **Replication:** logical slots/publications/subscriptions, DDL freezes, WAL growth, replication lag.
- **Queries:** `EXPLAIN` (without `ANALYZE` unless authorized), realistic benchmarking on cloned data.
- **Security:** RDS restricts certain privileged extensions even if self-managed PostgreSQL allows them.

**Seeing an extension in `pg_available_extensions` does not guarantee `CREATE EXTENSION` is permitted in your edition.** RDS locks down risky extensions and preloading via `shared_preload_libraries` may trigger restarts. Check the **target's** supported extensions list.

## 10. Application testing: going beyond “it connects”

### 10.1. Test pyramid for database upgrades

~~~mermaid
flowchart TD
  A["Static compatibility inventory"] --> B["Unit SQL / ORM migration tests"]
  B --> C["Integration tests against target RDS clone"]
  C --> D["Data reconciliation + property checks"]
  D --> E["Load / latency / failover tests"]
  E --> F["Canary/read-only verification"]
  F --> G["Approved production cutover"]
~~~

| Layer | Objective | Sample assertion |
| --- | --- | --- |
| **Static** | Scan SQL, configs, drivers, functions, reserved words | Zero unsupported API/SQL blockers |
| **Unit** | Repository/ORM SQL generation | Pagination, nulls, timestamps, JSON mapping |
| **Integration** | App talking to live target engine | JDBC auth/TLS, CRUD, transactions |
| **Data** | Complete rows and valid checksums/manifests | Counts + business totals + samples |
| **Performance** | Equivalent or better latency/throughput | Read/write p95, deadlocks, slow queries |
| **Failure** | Reconnects and retries across failover | Zero double charges, zero lost commits |
| **Security** | Least privilege/PII/secret isolation | Separated read/write roles, active audit |
| **Cutover rehearsal** | Measure downtime/lag/rollback choices | Meets RTO/RPO and health gates |

### 10.2. Spring Boot, JDBC, and connection pooling

A Java service may run smoothly on MySQL 5.7 with an older driver yet get rejected by MySQL 8.0 or 8.4. Upgrade **Connector/J** per the compatibility matrix, align **Hibernate dialects** and Spring Boot JDBC dependencies, and test TLS/auth handshakes.

~~~properties
# Application test environment only. Inject via secret manager/env.
# Never use real passwords or commit production credentials.
spring.datasource.url=jdbc:mysql://db-test.example.invalid:3306/orders?useUnicode=true&characterEncoding=utf8
spring.datasource.username=orders_read_test
spring.datasource.password=${DB_PASSWORD}

# Illustrative test settings, NOT default production tuning.
spring.datasource.hikari.maximum-pool-size=10
spring.datasource.hikari.minimum-idle=2
spring.datasource.hikari.connection-timeout=5000
spring.datasource.hikari.validation-timeout=3000
~~~

**TLS:** in production, configure `sslMode=VERIFY_IDENTITY` and trust stores per driver docs and RDS CA certificates when policy requires—never turn off `verifyServerCertificate` to “silence” TLS errors. `${DB_PASSWORD}` above is a placeholder; inject secrets securely at deployment time and never commit credentials.

### 10.3. Minimal integration test suite

1. **Pool startup:** initialize pool and execute `SELECT 1`/health probe.
2. **Transaction atomicity:** persist `order` + `order_items`, verify full rollback on failure.
3. **Isolation:** concurrent writes/unique constraints to prevent double payments.
4. **Unicode:** Vietnamese diacritics, emoji, case folding, trailing spaces.
5. **Time:** UTC/local timezones, DST transitions, fractional second precision.
6. **Pagination/sorting:** deterministic tie-broken `ORDER BY`, collations, `LIMIT/OFFSET`.
7. **Schema migrations:** run Flyway/Liquibase against target clone without accidental locking in prod.
8. **Long transactions/deadlocks:** verify concurrent jobs under realistic load.
9. **Prepared statements/JSON:** confirm ORM-generated SQL works cleanly under the target dialect.
10. **Failover:** test pool recycling and idempotent retries in staging.
11. **Read-only replicas:** validate consistency boundaries; never test fresh writes through lagging replicas unless staleness is accepted.
12. **Performance budget:** verify p95/p99, CPU, slow SQL, buffer hit rate, and connection counts stay within thresholds.

**An HTTP 200 health endpoint does not prove transactions and data remain accurate.** Run at least a **read + write + rollback** smoke suite on a **write-authorized test instance** before cutover, never production.

## 11. Backups, PITR, and recoverability

### 11.1. How RPO and RTO differ

- **RPO (Recovery Point Objective):** maximum tolerable data loss if an incident strikes.
- **RTO (Recovery Time Objective):** maximum time allowed to restore service availability.
- **Maintenance downtime:** planned API unavailability during switchover or write freezes, measured separately.

For instance, an order system may require RPO **under 1 minute** and RTO **under 10 minutes**. A 12-hour-old snapshot cannot satisfy that without intact incremental logs or replication.

### 11.2. Backups on RDS

Per 2026 RDS **Backup and restoration** documentation, restoring from a **backup set** or **PITR** generally launches a **new instance/clone** rather than overwriting source in place. PITR requires log backups/binlogs/WAL per engine and edition. Pre-upgrade backups must be **tested by restoring and querying data**, not merely checking a Backup Success badge.

Checklist:

- Is the backup policy active with sufficient full backup frequency and log retention?
- Latest successful backup timestamp, chain completeness, and absence of log gaps.
- Has a clone restore drill succeeded on the exact supported engine/version?
- Are tables, rows, constraints, grants, and key management intact?
- Is there enough time, storage headroom, and budget to launch a restore target?
- Are TDE/KMS keys intact with valid decrypt permissions?
- If rolling back post-cutover, will target writes be synced back or covered under RPO?

**Snapshots/backups are not an instant rollback button.** Once an engine upgrades in place and apps commit new data, returning to the old version requires **restoring a backup into another instance** and recovering/migrating—**potentially losing post-backup writes** unless reverse sync exists.

## 12. Selecting an upgrade path by downtime and rollback tolerance

~~~mermaid
flowchart TD
  S{"Major or minor upgrade?"}
  S -->|"Minor"| M["Review maintenance window + reconnects; test patches"]
  S -->|"Major"| E{"Does RDS engine/edition allow direct?"}
  E -->|"No"| DTS["New target + DTS/replication"]
  E -->|"Yes"| R{"Downtime & rollback tolerance?"}
  R -->|"Interruption okay; precheck PASS"| DIRECT["Direct/in-place upgrade"]
  R -->|"Want rehearsal / retain source"| BG["Blue-green or new target + DTS"]
  R -->|"Very low; eligible PostgreSQL"| ZERO["PG zero-downtime mode + brief read-only cutover"]
  DIRECT --> TEST["App tests + data verification"]
  BG --> TEST
  ZERO --> TEST
  DTS --> TEST
  TEST --> CUT["Change approval / cutover / monitoring"]
~~~

### 12.1. Decision matrix

| Criterion | Direct / in-place | Managed blue-green | New target + DTS |
| --- | --- | --- | --- |
| Source/target coexist for rehearsal | Not by default; must restore separate clone | Yes per workflow | Yes |
| Endpoint changes | Often no | PG mode can auto-swap original endpoint | Requires endpoint/routing switch |
| Read-only downtime | Minutes/brief switchover per mode | Short read-only cutover window | Controlled by write fence + lag |
| Source fallback | No direct downgrade | Conditional before/after cutover | Source retained, though divergence poses risk |
| Data validation | Handled externally | Staging tests/checks | Conditional DTS data verification |
| Overlap cost | Lower (backups still billed) | Parallel target RDS instance billed | Target RDS + DTS tasks/traffic billed |
| Engine support | Depends on engine/edition/disk | Engine/edition dependent | Depends on DTS source/target matrix |

Some **RDS PostgreSQL zero-downtime modes** advertise zero fee for the **upgrade action itself**, while **parallel instances, storage, and infrastructure still incur billing**. This matrix guides path selection—**never assume every PostgreSQL blue-green/zero-downtime mode exists for MySQL**.

## 13. Preparing DTS migration: full + incremental + verification

### 13.1. Stages

~~~mermaid
sequenceDiagram
    participant App as Application (source writer)
    participant S as RDS source 5.7
    participant DTS as DTS migration task
    participant T as RDS target 8.0
    App->>S: Normal reads / writes
    DTS->>S: Full schema/data load
    DTS->>T: Load baseline data
    loop Incremental replication
      S->>DTS: Binlog/CDC changes
      DTS->>T: Apply changes, monitor latency
    end
    Note over T: Validate target, drivers, schema, performance
    App->>S: Stop/fence writes at cutover
    S-->>DTS: Flush final changes
    DTS->>T: Catch up to checkpoint
    Note over DTS,T: Verify lag & consistency
    App->>T: Single-writer switch
    App->>T: Post-cutover monitoring
~~~

DTS requires **source/target privileges**, adequate log retention, network connectivity, and supported object types. Configure **Full Data Migration + Incremental Data Migration** to minimize cutover downtime; DTS migrates supported objects and data, not **RAM policies, network rules, parameter templates, SSL certs, or DB credential secrets** automatically.

### 13.2. Limitations of data verification

Per **DTS Configure data verification** updated **October 12, 2026**:

- Supports **full verification** and **incremental verification** depending on mode.
- Large tables **without a primary key or unique index** may be skipped; **incremental verification requires suitable keys**.
- Verification **reads data from both source and target**, raising CPU/I/O load. Budget capacity, run off-peak, or verify clones per procedure—never launch full-table comparisons during peak hours merely to fill a report.
- Certain topologies/modes lack verification support; a “success” status covers **only verified objects**.
- Full verification typically begins after full load completes and incremental latency meets thresholds.
- Uncontrolled concurrent writes outside migration scope skew comparisons.

**Never equate row counts alone with business data correctness.** Reconcile **checksums, financial totals, uniqueness, and foreign keys**, captured at consistent checkpoints or once replication catches up to avoid snapshot-skew false positives.

### 13.3. What must freeze during cutover?

- **Source writes** from apps, background jobs, webhooks, queues, and admin scripts.
- **DDL migrations** and schema changes on both sides.
- **Related DTS tasks** that might conflict or create unexpected replication slots.
- **Read-only replica traffic** and proxy routing so requests do not hit the wrong primary.
- Non-idempotent batch jobs or lingering long-running transactions.

After enforcing the write fence, wait until **replication lag reaches zero/near-zero**, confirm checkpoints/GTIDs/LSNs, switch endpoints/aliases, test target writes, and keep the source read-only per retention policy. **Never permit independent writes to both databases** without a true multi-writer conflict resolution architecture.

## 14. Rehearsal: validating compatibility before deployment day

**Rehearsal does not mean upgrading production and waiting for errors.** Build a **backup clone or migration target** running the new engine, settings, and **production-like data with proper access controls**. Prefer **masked/tokenized data**; if real production data is restored, enforce identical account, region, role, and log retention safeguards as production.

### 14.1. What must match production

| Element | Required equivalence |
| --- | --- |
| Engine | Exact target major/minor/patch |
| Edition/disk | Equivalent if tier impacts performance/features |
| Parameter group | `sql_mode`, timezone, collation, `max_connections`, SSL, WAL/binlog |
| Schema | All DDL, triggers, routines, extensions, indexes |
| Data | Production scale/skew and edge cases; properly masked |
| Client | Identical Docker image, JDBC/ORM, JDK, connection pool |
| Network | Comparable VPC/routing/TLS/whitelists/proxies |
| Traffic | Read/write mix, peak concurrency, long transactions |
| Observability | Slow query logs, CloudMonitor/DAS, app traces |
| Backups | Test restoring both data and permissions, not schema alone |

**A 100-row dummy clone** catches syntax errors yet **fails to reveal optimizer shifts, index cardinality regressions, or replication lag** at 100-million-row scale.

### 14.2. Four recommended rehearsal runs

1. **Functional rehearsal:** test CRUD, login, checkout, optimistic locking, isolation, jobs/triggers.
2. **Data rehearsal:** run restore or full+incremental sync to target, verifying counts, checksums, totals, views.
3. **Performance rehearsal:** replay bounded read/write loads; check p95/p99, buffer hits, deadlocks.
4. **Failure/cutover rehearsal:** practice write fencing, endpoint switching, forced reconnects, and pre-write fallback.

Log **duration, UTC timestamps, owners, engine builds, dataset fingerprints, failures, and fixes**. If JDBC dependencies or parameter templates change afterward, re-run affected tests.

## 15. Runbook A — Upgrading RDS MySQL directly in the Console

**Use only when the instance meets all direct-upgrade prerequisites**, downtime is approved, and operators hold authorized roles. This runbook outlines the sequence—**not an instruction to run unapproved changes**.

### A1. Before the change window

1. Confirm **account, region, `InstanceId`**, engine, source/target versions, HA edition, disk type, read replicas, proxy, and TDE.
2. Run the **Major Version Upgrade Check Report**, resolve every blocking item to PASS, and document approved warnings.
3. Verify app/runtime compatibility: SQL, collations, JDBC, Hibernate, stored procedures, data formats.
4. Export **parameter templates and custom settings**, as deprecated parameters may reset on the target.
5. Verify **RDS Backup & Restoration** has a recent backup, active PITR logs, and a **passing clone restore drill**.
6. Schedule the **maintenance window**, notify stakeholders, and confirm graceful app degradation/retry paths.
7. Verify **storage headroom** and log retention per instance guidance so disk never fills mid-upgrade.
8. Freeze unrelated schema migrations, bulk writers, and non-essential releases.

### A2. During the change window

- Pause incompatible batch/DDL jobs and confirm connection pool reconnection works.
- In **RDS Console → Major Version Upgrade**, select target and passing report; trigger only with **approved change ticket**.
- Monitor task progress, primary/secondary switchovers, read replicas, and connection errors.
- **Never initiate restarts, resizes, or migrations** while the instance status shows Upgrading.
- Inspect version and health once Completed. Some modes cause a **very brief disconnection**; never guarantee an exact fixed millisecond duration across workloads.

### A3. Post-upgrade

1. Verify engine version/patch, effective parameters, and instance endpoints.
2. Run read-only smoke checks first; then run **write smoke tests in authorized test contexts** and verify rollback behavior.
3. Check data correctness (counts, aggregates, invariants), replication lag, and read replicas.
4. Run regression tests, compare p95/p99 against baseline, and inspect slow SQL/query plans.
5. Watch app errors, JDBC timeouts, pool health, SLS/CloudMonitor, and DAS throughout the observation window.
6. Close the change ticket only after all gates PASS; update inventory, driver matrices, and runbooks.

**If failures arise after direct upgrade, do not look for a “downgrade MySQL engine” button in the Console**: RDS blocks direct major downgrades. Execute your recovery plan: restore compatible backups into a new instance per RPO, or roll the application forward if safer.

## 16. Runbook B — MySQL new target + DTS and app blue-green

Preferred when **serverless/TDE/instance restrictions forbid direct upgrades**, when deep target rehearsal is required, or to minimize write-freeze duration.

### B1. Prepare the target

1. Provision the **RDS MySQL 8.0 target instance** in the proper region/VPC/zone with DTS-supported specs and versions.
2. Configure IP whitelists/security groups, TLS CA, and least-privilege RAM/DB accounts.
3. Validate schema/DDL and parameter group compatibility prior to sync.
4. Confirm storage quotas and capacity cover full data + binlogs + growth.
5. Launch a DTS **full data + incremental migration** using an engine-supported method.
6. Run **DTS precheck**, fixing source permissions, binlog retention, missing primary keys, charsets, and incompatible objects.

### B2. Synchronize and verify

~~~mermaid
flowchart LR
  APP["Orders API"] -->|"writer"| SRC["Source MySQL 5.7"]
  SRC -->|"Full + incremental CDC"| DTS["DTS"]
  DTS --> TGT["Target MySQL 8.0"]
  TGT --> APPTEST["App vNext / compatibility tests"]
  SRC --> SNAP["Backup / PITR"]
  TGT -. "Data verification" .-> SRC
~~~

During migration, **production writes go exclusively to the source**. Test the target using **read-only accounts** or isolated fixtures so replication state stays clean. **Never write test rows into actively replicated tables**; clone the target or use separate test databases for write verification.

### B3. Supervised cutover checklist

| Milestone | Action | Health gate |
| --- | --- | --- |
| T-60 min | Notify teams, freeze schema edits, confirm target health | Change ticket + dashboards |
| T-15 min | Pause non-critical writers/batch jobs | Queues drained, batch jobs stopped |
| T0 | **Write fence** all production writers on source | Zero new source transactions except replication |
| T+ | Wait for DTS incremental catch-up and final verify | Lag at zero or approved threshold |
| T+ | Switch endpoint/secret config/connection routing | Target version, TLS, roles PASS |
| T+ | Recycle JDBC pools per runbook, enable target writer | Read/write/transaction smoke tests PASS |
| T+ | Monitor against SLOs and data invariants | Errors, p95, queries, totals PASS |
| T+ observe | Keep source read-only and backed up per retention | Zero dual writes, clear restore owner |

Never assume **`DNS TTL = 60s`** makes every client switch within 60 seconds; JVM DNS caching, connection pools, and proxies hold connections longer. Perform **planned connection draining/recycling**, check which actual IPs clients hit, and enforce single-writer discipline at every instant.

### B4. Handling post-cutover writes

Once the target accepts new orders, the old source **does not automatically have them**. Falling back to source requires:

- **Stopping writes** and choosing a recovery baseline.
- Checking whether reverse sync supports **target-to-source version and data-type differences**—DTS does not support every reverse direction.
- Without reliable reverse sync, either accept **RPO loss of post-cutover writes** or **roll forward** with an application patch.
- Keep the source intact through the retention window instead of deleting it prematurely to save costs.

Never perform a “rollback” by simply flipping URLs back to source after critical target writes without reconciling diverged data.

## 17. Runbook C — RDS PostgreSQL and logical replication specifics

### C1. Choosing the mode

- **In-place:** when prerequisites pass, read-only downtime is tolerable, and retaining the old primary for simple fallback isn't needed.
- **Blue-green:** when an **isolated target** for validation and endpoint switchover support are desired.
- **Zero-downtime:** when multi-minute read-only outages are unacceptable and `wal_level=logical`, storage/edition, and DDL-freeze requirements are met.
- **DTS:** when managed modes do not fit or per-database verification/cross-platform migration is needed.

Per PostgreSQL docs, **blue-green** provisions a target from backup/source (incurring parallel instance billing) and can swap the **original endpoint** at cutover. **Zero-downtime** leverages logical replication and blocks DDL during the upgrade. Do not assume both share identical fallback behavior.

### C2. Data-focused PostgreSQL prechecks

| Area | Why it matters | How to verify |
| --- | --- | --- |
| Extensions | Unsupported target version or missing preload config | `pg_extension`, supported extensions matrix |
| `wal_level` | Logical replication fails if misconfigured | `SHOW wal_level;` |
| Long transactions | Inflates WAL backlog and lag | `pg_stat_activity` (with proper permissions) |
| Sequences/identity | Sequence sync at cutover extends read-only pause | Inventory `pg_sequences` |
| Replication slots | Stale slots bloat WAL; upgrades can drop slots | `pg_replication_slots` |
| Subscriptions/publications | Not always preserved across upgrades | `pg_subscription`, `pg_publication` |
| DDL | Forbidden throughout zero-downtime window | Freeze Flyway/Liquibase and manual DDL |
| Parameters | Some parameters reset/drop across major hops | Export settings beforehand |
| Primary keys | Logical replication / DTS verification need keys | Inventory primary keys |
| Locale/collation | Text sorting and index validity can shift | Re-test text queries and index plans |

### C3. Safe PostgreSQL diagnostic SQL

~~~sql
-- Read-only inventory scoped to operator-authorized databases.
SELECT current_database(), current_user;
SELECT version();

-- Metadata counts only; avoids scanning table rows.
SELECT schemaname, COUNT(*) AS user_tables
FROM pg_tables
WHERE schemaname NOT IN ('pg_catalog','information_schema')
GROUP BY schemaname
ORDER BY schemaname;

-- Inventory objects prior to upgrade.
SELECT n.nspname AS schema_name,
       c.relkind,
       COUNT(*) AS objects
FROM pg_class c
JOIN pg_namespace n ON n.oid=c.relnamespace
WHERE n.nspname NOT IN ('pg_catalog','information_schema')
GROUP BY n.nspname,c.relkind
ORDER BY n.nspname,c.relkind;

-- Read extension status without modifying anything.
SELECT extname, extversion
FROM pg_extension
ORDER BY extname;

-- Count sequences safely without invoking nextval().
SELECT COUNT(*) AS sequence_count FROM pg_sequences;
~~~

Never call `nextval` solely to inspect sequence values, because it **mutates sequence state**. Inspecting `last_value` requires privileges and awareness of caching/transaction semantics. Run large metadata inventories off-peak.

### C4. Prohibited actions in zero-downtime mode

- Never run Flyway/Liquibase DDL against source once zero-downtime starts if disallowed by docs.
- Never ignore WAL disk growth or replication slot monitoring.
- Never treat “equal row counts” as complete if sequences, grants, or extensions differ.
- Never toggle `wal_level` without accounting for restarts and replication dependencies.
- Never allow dual writers against source and target.
- Never omit the brief cutover read-only pause when quoting RTO.

## 18. Rollback, roll-forward, and abort decision gates

### 18.1. Three incident response options

| Scenario | Approach |
| --- | --- |
| Driver/ORM bug while DB engine and data are intact | **Roll forward the app**: patch driver, SQL, or config, or revert app if backward-compatible |
| **In-place major** finished, data uncorrupted | Patch forward or **restore/migrate to another instance**; direct downgrade unavailable |
| Cut over to new target **before any writes occurred** | Traffic can revert to source after confirming source intact and stopping clients/queues |
| Target **already accepted writes** | Reconcile/reverse-sync transactions, or accept RPO loss per approval |
| True data corruption | Freeze writes, analyze backups/PITR, restore in isolation, verify before switching |

### 18.2. Decision tree

~~~mermaid
flowchart TD
  A["Post-upgrade alert"] --> B{"Data corrupted or lost?"}
  B -->|"Yes"| F["Freeze writes + forensics + restore validation"]
  B -->|"No"| C{"App/client incompatibility only?"}
  C -->|"Yes"| FIX["Fix driver/SQL/config or app rollback"]
  C -->|"No"| D{"Already cut over with target writes?"}
  D -->|"No"| REV["Verify source, revert traffic if eligible"]
  D -->|"Yes"| PLAN["RPO review, supported reverse sync, data reconciliation"]
  F --> OWNER["Incident commander + DBA decision"]
  FIX --> OWNER
  REV --> OWNER
  PLAN --> OWNER
~~~

**Only authorized incident leads decide traffic reverts or restores.** An engineer seeing HTTP 500s and impulsively pointing DNS back to source risks silently losing valid target orders.

### 18.3. Rollback window and business RPO

- **T0:** cutover begins; zero user writes on target yet.
- **T1:** target commits its first user write.
- **T2:** severe defect detected.

Reverting to source at T2 without transferring T1–T2 transactions **loses data**. Measure RPO in **order count and monetary value**, not solely minutes. Verify whether reverse replication genuinely supports target semantics, DDL, and collations—often **rolling forward with a hotfix** is the only lossless route.

## 19. Advanced application testing: drivers, SQL, and ORM

### 19.1. JDBC and Spring Boot

| Component | What to verify |
| --- | --- |
| MySQL Connector/J | Release compatible with MySQL 8.0/8.4, auth plugins, TLS |
| PostgreSQL JDBC | Target major version support, SCRAM/TLS, prepared statements |
| Spring Boot | Managed BOM versions and datasource auto-configuration |
| Hibernate/JPA | Generated SQL dialect, identity/sequences, pagination |
| HikariCP | `maximumPoolSize`, `maxLifetime`/`idleTimeout`, keepalive, validation |
| Flyway/Liquibase | Supported engine versions, checksum/schema history compatibility |
| JDBC timezone | UTC/storage mapping of `Timestamp`/`OffsetDateTime` |
| App retries | Transient vs permanent SQL errors, idempotency |
| Secrets/RAM | Auth does not rely on stale baked credentials |

**No single “minimum JDBC version” fits every RDS/PolarDB/Java stack.** Check the **driver compatibility matrix** for your exact target and Spring Boot version. For instance, a PolarDB MySQL 8.0 migration doc recommends Connector/J **8.0+** when coming from MySQL 5.7—treat that as product guidance while verifying your specific patch release.

### 19.2. Transaction and data correctness tests

Run against an isolated test database using synthetic data:

1. Persist `order` + `order_items` in **one transaction**, asserting clean rollback on step-2 failure.
2. Concurrent checkouts on last-item inventory: verify optimistic locking and unique constraints.
3. Verify decimal/money fields keep exact precision without floating-point rounding.
4. Confirm tenant-scoped JWT/session queries never leak cross-tenant rows.
5. Verify network-timeout retries never generate **duplicate invoices**.
6. Check whether engine `READ COMMITTED`/`REPEATABLE READ` differences cause anomalies.
7. Confirm indexes engage properly on Vietnamese text filter/sort queries.
8. Test boundary JSON payloads and timestamp comparisons inside `UPDATE` statements.
9. Confirm Hikari evicts broken sockets after failover/restart.
10. Verify expand/contract migrations remain backward-compatible during canary rollouts.

### 19.3. Backward-compatible schema migrations

When shipping updated apps prior to upgrading DB engines, follow **expand–migrate–contract**:

- **Expand:** add new columns/tables compatible with both old and new app builds.
- **Migrate:** run throttled backfills without heavy locks, keeping dual-reads if needed.
- **Switch:** read from the new schema once data validation passes.
- **Contract:** drop legacy columns/constraints only after the **rollback window** closes.

Never run destructive column drops immediately after the engine upgrades—doing so breaks app rollbacks even if the database engine runs fine.

## 20. Performance benchmarking and catching plan regressions

### 20.1. Selecting representative query samples

- Top SQL by total **latency**, QPS, and CPU seconds.
- Top SQL with high **rows examined / rows returned** ratios.
- Write-heavy, lock-prone, and deadlock-sensitive transactions.
- Batch reports, complex `GROUP BY`/`JOIN`, sorting, and collation-heavy queries.
- Long transactions, bulk inserts/upserts, and range scans.
- Skewed tenant or locale-specific queries.

**Never benchmark only `SELECT 1` or synthetic TPS alone.** A new optimizer can speed up nine queries while severely regressing the tenth critical one.

### 20.2. Before/after metrics

| Metric | Baseline | Target | Suggested gate |
| --- | --- | --- | --- |
| API p50/p95/p99 latency | Measured live | Measured on replay | Within approved SLO |
| DB CPU/Memory | CloudMonitor/DAS | Matching load level | No saturation |
| QPS/TPS | Peak hourly | Equivalent comparison | Meets throughput target |
| Slow SQL count | Same threshold | Target | No severe regressions |
| Lock waits/deadlocks | Baseline | Target | No abnormal rise |
| Storage IOPS/latency | Per disk tier | Target | Within disk/quota caps |
| Connections | Pool stats + RDS | Target | Safely below `max_connections` |
| Replica/DTS lag | Live baseline | During migration | Near zero before cutover |
| Error rates | API + DB codes | Post-upgrade | Within error budget |
| RPO/RTO | Rehearsal drill | Production plan | Meets business ceiling |

### 20.3. Interpreting `EXPLAIN`

~~~sql
-- MySQL example only; SELECT/EXPLAIN on authorized test table.
EXPLAIN SELECT id, status
FROM orders
WHERE customer_id = 101
ORDER BY created_at DESC
LIMIT 20;
~~~

~~~sql
-- PostgreSQL: EXPLAIN without ANALYZE does not execute the underlying query.
EXPLAIN
SELECT id, status
FROM orders
WHERE customer_id = 101
ORDER BY created_at DESC
LIMIT 20;
~~~

Never assume `EXPLAIN ANALYZE` is harmlessly read-only: it **executes the statement**, consumes heavy I/O, and **actually mutates rows on DML**. In production, run plain `EXPLAIN` or **replay against an approved clone**.

### 20.4. Optimizers and statistics

Upgrades update optimizers and statistics, occasionally demanding fresh indexes, query rewrites, or parameter tuning. **Never reflexively run `ANALYZE`/`OPTIMIZE`/`REINDEX` across production**: those tasks consume I/O and hold locks. Analyze slow SQL and plans on a clone first, then file a separate change plan.

## 21. Observability and alerting before, during, and after upgrades

### 21.1. Unified dashboard

~~~mermaid
flowchart LR
  APP["Spring Boot: requests/errors/p95"] --> OBS["Dashboards / SLO alerts"]
  DB["RDS/PolarDB: QPS/TPS/CPU/IOPS"] --> OBS
  DTS["DTS: latency/task status/checkpoints"] --> OBS
  LOG["DAS slow SQL / CloudMonitor / SLS"] --> OBS
  OBS --> GATE["Go/No-Go decision + incident ticket"]
~~~

For the first 24–72 hours post-cutover (or approved observation period), monitor:

- **Application 5xx**, connection resets, `SQLState` codes, auth failures, circuit breakers.
- **DB connections**, active sessions, lock waits, deadlocks, CPU/memory, I/O, free disk.
- **Read-only replicas**, replication lag, primary/secondary state, endpoint health.
- **Slow SQL fingerprints**, plan regressions, proxy/parameter drift.
- **Data integrity:** order totals, invoice counts, pending transaction invariants.
- **Backups & log backups:** resumed cleanly post-upgrade and satisfy retention policies.
- **Costs:** parallel target RDS, DTS, backups, SLS, and overlapping resources.

### 21.2. Alibaba Cloud telemetry sources

| Source | Best for monitoring |
| --- | --- |
| **RDS Console** | Instance status, version, tasks, backups, failovers |
| **CloudMonitor** | CPU, connections, disk/IOPS, alarms, notifications |
| **Database Autonomy Service (DAS)** | Slow queries, SQL diagnostics, performance tuning |
| **DTS Console** | Full/incremental task states, data verification, migration lag |
| **ActionTrail** | Supported RDS/DTS control-plane actions and actors |
| **SLS** | Application logs, query/metric logs per config |
| **ARMS** | Java distributed traces, endpoint p95, dependency errors if enabled |

**Never treat Console status = Running as victory.** A Running database can still return wrong business results from shifted collations or pool timeouts.

### 21.3. Alerts and exit gates

| Severity | Sample trigger | Action |
| --- | --- | --- |
| **P0** | Incorrect order records, data loss, unauthorized access | Freeze writes, page incident commander, assess recovery |
| **P1** | Surging HTTP 5xx, widespread deadlocks or connection drops | Halt traffic/canary, evaluate roll-forward vs rollback |
| **P2** | Elevated p95 or new slow SQL within error budget | Triage plans/parameters/indexes, monitor closely |
| **P3** | Delayed backups or higher-than-budgeted resource overlap | Assign remediation owner and timeline |
| **Info** | Upgrade task completed, version updated | Execute post-checks and archive evidence |

Derive thresholds from **SLOs/error budgets** and traffic baselines rather than an arbitrary CPU percentage.

## 22. Security and access control during upgrades

### 22.1. RAM, DB users, and networks are three separate layers

- **RAM** governs who can call Alibaba Cloud APIs to create/upgrade RDS, run DTS tasks, restore backups, or swap specs.
- **Database accounts/grants** govern which schemas a client can `SELECT`/`INSERT`/`UPDATE`.
- **VPC, vSwitch, RDS whitelists, security groups, TLS, and KMS** govern network paths and encryption.

An operator allowed to run `rds:ModifyDBInstanceSpec` or upgrade an engine does not automatically gain SQL read rights to customer tables. Conversely, an app user able to `DELETE` orders cannot alter RDS engine versions.

### 22.2. Data masking and secrets in rehearsals

- Isolate **test accounts**, VPCs, and DB credentials from production.
- Mask PII, tokenize account identifiers, and enforce export boundaries.
- Never log connection strings containing passwords into CloudMonitor, SLS, or tickets.
- Use Secrets Manager/KMS, STS RAM roles, and secret rotation.
- Grant DTS migration roles strictly required privileges and revoke them afterward.
- Verify **TDE/KMS keys** can decrypt restored targets and backups if storage encryption is enabled.
- Audit **CreateUpgradeCheck, UpgradeDBInstance, CreateMigrationTask, Cutover** events in ActionTrail where supported.

### 22.3. Do not delete the source immediately afterward

After migrating to a new target, keep the source **read-only** through the rollback window under an approved TTL, owner, and budget. Only file a release ticket for the source once the rollback window closes, verification passes, and target backups/restore tests succeed. **Releasing an RDS instance can cause irreversible data loss depending on backup retention policies.**

## 23. Costs of engine upgrades and parallel environments

### 23.1. TCO components during migration

| Item | When incurred | Governance required |
| --- | --- | --- |
| **RDS source** | Kept online for live traffic and rollback window | Retention, backups, target release date |
| **RDS target** | New instance provisioned prior to cutover | Compute + storage + backup by edition/region |
| **DTS migration/sync** | Full/incremental sync and verification SKUs | Task duration, bandwidth, specs, billing |
| **EBS/ESSD & backups** | Data/log storage, PITR/backup retention | Headroom, GB-month rates, restore drills |
| **Network** | Cross-region/VPC transfers, NAT/CEN if used | Routing, egress, latency, cost |
| **DAS/SLS/ARMS** | Logging, profiling, APM, test telemetry | Log volume, retention, indexing |
| **Test app environments** | Staging ECS/SAE/ACK clones, synthetic data | TTL and cleanup owner |
| **Engineering time** | DBA/SRE/app developers, security, QA | Change reviews, rehearsals, incident drills |
| **Business risk** | Downtime or corrupted records | RTO/RPO, write freezes, fallback plans |

### 23.2. Estimation formula

\[
C_{\mathrm{migration}}=
C_{\mathrm{source\ overlap}}
+C_{\mathrm{target\ overlap}}
+C_{\mathrm{DTS}}
+C_{\mathrm{backup\ and\ storage}}
+C_{\mathrm{network}}
+C_{\mathrm{observability}}
+C_{\mathrm{testing}}
\]

Parallel source/target overlap dominates costs when migrations span days. DTS billing depends on task/sync model, full vs incremental modes, and region—**never apply a single flat USD/hour rate to all DTS jobs**. Some PostgreSQL upgrade modes advertise **zero upgrade-operation fee**, yet **temporary instances or extra storage spawned during the process still incur charges**.

### 23.3. Day-based budget example (no fabricated unit prices)

Suppose:

- Source RDS MySQL 5.7 runs 14 days through testing and overlap.
- Target RDS 8.0 launches Day 1 and stays active at least until Day 21 for monitoring.
- DTS full + incremental sync runs 7 days.
- Extra SLS/ARMS dashboards run for 21 days.

Budget **21 days of target RDS**, **at least 14 days of source RDS**, **7 days of DTS**, plus fixed fees. If cutover slips by 7 days, **target + DTS + source overlap** all climb. Tag resources and set billing alerts so forgotten test targets do not linger.

## 24. Lab 1 — Non-destructive compatibility audit

**Hypothetical scenario:** a Spring Boot 3.x orders API uses **RDS MySQL 5.7 HA Edition**, InnoDB, 400 GiB of data, 120 tables, 2 read replicas, and a database proxy. The team plans an upgrade to **MySQL 8.0**.

**Goal:** produce a pre-upgrade audit report without calling any upgrade API.

### 24.1. Input assumptions

| Field | Assumed value |
| --- | --- |
| Region | China (Hong Kong) or Singapore per lab choice; **pick one and stay consistent** |
| Engine | RDS MySQL 5.7 → 8.0 |
| Edition | High-availability, ESSD |
| Data | 400 GiB, 120 tables, 2 read replicas |
| JDBC | Connector/J 5.x (needs verification/upgrade) |
| ORM | Hibernate (pinned by Spring Boot BOM) |
| SQL mode | Custom strict/`sql_mode` settings |
| Collation | Certain tables on `utf8mb4_general_ci` |
| Proxy | Needs checking against minimum minor 1.13.41 |
| RPO | ≤ 60 seconds (assumed) |
| RTO | ≤ 15 minutes (assumed) |
| Maintenance | Approved 30-minute window |
| Testing | Can clone staging from backup |

Do not automatically claim **JDBC 5.x always fails**: check exact builds, TLS/auth configurations, and the target's official support matrix.

### 24.2. Run read-only inventory

Use the `SELECT`/`SHOW` commands from Section 8 alongside authorized Console inspection. Never run DDL/DML in production or export sensitive records into study notes. Document:

~~~text
InstanceId / Region / Edition / Disk / DB Proxy:
Source version & minor build:
Target version:
RDS MySQL Major Version Upgrade Check Report:
Table engines:
Character sets / collations:
SQL modes:
Read-only replicas & replication lag:
JDBC/Hibernate/Spring Boot versions:
Backup set ID & PITR retention:
Latest successful restore drill:
Security/TDE/KMS status:
Proposed upgrade path: Direct or DTS
Test owner / Cutover owner:
Blocking errors:
Go/No-Go:
~~~

### 24.3. Evaluating simulated findings

~~~text
Precheck: 3 PASS, 2 WARN, 1 BLOCKER

PASS: Table engines all InnoDB
PASS: Instance Running; replicas healthy
PASS: Disk family supports selected path
WARN: Driver Connector/J older than target support matrix
WARN: utf8mb4_general_ci in selected tables
BLOCKER: DB proxy minor version lower than required threshold

Decision: NO-GO
Actions: upgrade/test proxy first; update driver; test collation;
         run full integration suite on RDS 8.0 clone; rerun precheck.
~~~

These statuses are **educational examples**, not real Console outputs. Never resolve a proxy blocker by blindly turning off the proxy in production without planning; follow supported upgrade procedures.

### 24.4. Completion evidence

1. Inventory covering 10+ system layers.
2. Version compatibility matrix across engine, proxy, JDBC, and ORM.
3. Backup and restore drill evidence.
4. Catalog of SQL/connection risks and test cases.
5. Justified selection between direct upgrade and DTS.
6. Explicit Go/No-Go gate with named owners—never a vague “looks ready to upgrade”.

## 25. Lab 2 — Tabletop blue-green, DTS, and rollback drill

**Context:** RDS MySQL source operates normally; target 8.0 is provisioned; DTS full migration finished with incremental lag around **6 seconds**, and zero applications have written to target yet.

### 25.1. Planning the final steps

Assuming a **15-minute maximum** downtime window, populate:

| Milestone | Action | Health gate | Owner |
| --- | --- | --- | --- |
| Before T0 | Pause cron/queue/source writers | Zero new transactions | App team |
| T0 | Set source read-only / write fence | Source write QPS ≈ 0 | DBA |
| T+ | DTS catch-up | Lag reaches zero | DBA |
| T+ | Data verification + business totals | Consistent | QA/DBA |
| T+ | Switch connection routing/secrets | New endpoint + TLS pass | SRE |
| T+ | Smoke test GET/POST/transactions | Zero duplicate charges | App team |
| T+ | Monitor errors, p95, slow SQL | Within baseline | SRE |
| Observe | Keep source read-only/backed up | Rollback policy valid | DBA |

### 25.2. Three hypothetical failure scenarios

**Scenario 1: target driver fails before write cutover.** Keep traffic on source, abort rollout, fix driver, and re-run rehearsal. No dual-writer cleanup required.

**Scenario 2: after cutover, target accepts 300 new orders, then the app hits a collation error.** Never immediately flip URLs back to source; identify **where those 300 orders were written**, assess reconciliation, and obtain RPO approval. Prefer rolling forward with an app/query patch if viable.

**Scenario 3: DTS reports verification PASS while the 200,000-row `audit_logs` table lacks a PK/unique index.** Verification likely **skipped that table**. Read the full task report and run independent checksum/manifest reconciliation—never declare “100% data matched” if tables were skipped.

### 25.3. Sample report template

~~~text
Module: CLOUD_PROVIDERS_ALIBABA
Lesson: Engine upgrades and application compatibility testing
Source RDS InstanceId / engine version:
Target RDS InstanceId / engine version:
Region / VPC / Edition / Disk / Proxy:
Upgrade mode: Direct / Blue-green / Zero-downtime / DTS
Prerequisites and upgrade check report:
JDBC/ORM/SQL compatibility test suite:
Extension/collation/sql_mode inventory:
Data volume / key tables / validation coverage:
DTS full and incremental status / lag:
Backup/PITR retention and restore drill:
RPO / RTO / maintenance window:
Write fence method and single-writer owner:
Connection routing/TTL/pool restart plan:
Post-cutover p95/error QPS/slow query:
Rollback decision point and data reconciliation:
Costs: Source + target overlap, DTS, backup, monitoring:
Security/RAM/DB grants/TLS audit:
Change ticket, reviewers and Go/No-Go:
~~~

**Passing criteria:** proper upgrade mode chosen, verified app/DB compatibility evidence, accounted downtime windows, understanding that **in-place downgrades do not exist**, clear post-cutover write recovery plan, and zero unapproved production edits.

## 26. Troubleshooting: common errors and isolation

| Symptom | Root cause category | What to inspect |
| --- | --- | --- |
| Direct upgrade option missing | Unsupported edition, disk, serverless, or path | RDS upgrade matrix, instance status |
| Precheck blocked | Proxy version, TDE, non-InnoDB, replica lag, unsupported tier | Detailed check report |
| JDBC auth failure | Outdated driver, auth plugin, SSL/TLS, credentials | Target driver matrix and CA cert |
| `CommunicationsException` right after failover | Stale pooled sockets, DNS/proxy caching | Recycle pool, connect/retry settings |
| SQL syntax errors post-major | New reserved keyword or removed function | Scan SQL/ORM, run integration suite |
| `Illegal mix of collations` | Server/table/connection collation mismatch | `information_schema` + collation vars |
| Shifted timestamps | Timezone or JVM session encoding drift | UTC alignment and session settings |
| Queries slow down post-upgrade | Optimizer, statistics, index, or parameter change | `EXPLAIN`, DAS, slow SQL |
| RDS Running yet API returns 5xx | App config, driver, RAM, TLS, or DB permissions | Request logs, `SQLState`, RDS metrics |
| DTS incremental lag grows | High source write rate, slow target I/O, network, long tx | DTS metrics, disk/CPU/slow logs |
| DTS verification skips tables | Missing PK/unique index or unsupported topology | Task coverage report, independent audit |
| PG zero-downtime precheck fails | Wrong `wal_level`, extensions, DDL, slots, tier limits | PG check report |
| PG cutover pauses long | High sequence count, WAL backlog, replica slots | Source activity, upgrade report |
| Read replica returns stale rows | Replication lag or queries misrouted to replica | Replica metrics, read/write endpoints |
| Target writes OK, source fallback loses rows | Post-cutover writes with no reverse sync | Incident data reconciliation, RPO |
| Backup restore fails | Broken log backup/retention or KMS permission error | Backup Console + restore rehearsal |
| Monthly bill spikes post-migration | Parallel source+target+DTS+test instances left running | Billing/FinOps tags and cleanup |
| RDS upgraded yet extension missing | Target edition lacks extension or requires preload | Extension matrix, preload parameters |
| 403 on OpenAPI | Missing RAM role permissions | ActionTrail / API request ID |
| SQL permission denied | Missing DB user grants (not RAM) | DB roles and `GRANT` permissions |

### Fast triage chain

1. **Can the app reach the new endpoint?** DNS / VPC / TLS / driver / authentication.
2. **Is the target engine healthy?** Instance status, primary, proxy, connection errors.
3. **Can a test transaction read/write cleanly?** Functional correctness.
4. **Is any data out of sync?** Replication lag, data verification, business totals.
5. **Did query performance regress?** Slow SQL, `EXPLAIN`, CPU/IOPS.
6. **Are backups running cleanly without rollback gaps?** PITR and restore drills.
7. **Are quotas or costs exceeding budgets?** RDS/DTS/observability spend.

Never default to “restart the database quickly” during cutovers or replication lag; restarts mid-cutover often compound outages.

## 27. Misconceptions to eliminate

| Misconception | Reality |
| --- | --- |
| “Console says Upgrade completed, so the app works.” | Must verify drivers, SQL, ORM, data, and business SLOs. |
| “Minor versions never affect connections.” | Can trigger switchovers, disconnects, and optimizer changes. |
| “MySQL 5.6 can jump straight to 8.0.” | Direct major upgrades must follow supported sequential paths. |
| “RDS MySQL serverless supports direct major upgrades.” | November 2026 docs mandate DTS migration. |
| “MySQL 8.0 to 8.4 is just a tiny patch.” | It is a major path requiring full compatibility testing. |
| “A downgrade button reverses direct upgrades.” | RDS does not support direct major or minor downgrades. |
| “Blue-green lets us flip back to source anytime.” | Post-cutover target writes require reconciliation; never dual-write. |
| “PostgreSQL zero-downtime has zero milliseconds interruption.” | Final switchover takes a brief read-only pause and bans DDL. |
| “Every self-managed PG extension works on RDS.” | Verify edition, target version, and managed service limits. |
| “DTS verification success guarantees 100% row parity.” | Coverage skips tables lacking PK/unique keys and restricted topologies. |
| “A green backup job proves restores work.” | Must verify actual restores, data, grants, and KMS keys. |
| “Passing JDBC `SELECT 1` is enough.” | Must validate transactions, Unicode, SQL semantics, and load latency. |
| “Low DNS TTL moves all JDBC clients immediately.” | Pool caches, JVM DNS caches, and proxies retain connections longer. |
| “RDS HA eliminates downtime prep.” | Failovers and upgrades still reset connections; apps must retry safely. |
| “Delete the source right after cutover to save money.” | Retain through rollback window, verification, backups, and approvals. |
| “TDE encryption only concerns DBAs.” | Keys, roles, and backup decryption govern RPO/RTO and upgrade paths. |
| “Engine upgrades rewrite schemas and SQL automatically.” | Schema and code compatibility remain the engineering team's job. |
| “Rolling back the app reverts database changes.” | App rollbacks never undo committed writes or DDL. |

## 28. Self-assessment questions

1. How do major, minor, and revision engine upgrades differ?
2. Why must a 5.7→8.0 upgrade test JDBC drivers and collations?
3. When should you choose RDS MySQL direct upgrade vs a new target + DTS?
4. Why can't MySQL 5.6 direct-upgrade straight to 8.0?
5. Can a MySQL serverless instance perform a direct Console major upgrade per November 2026 docs?
6. On RDS MySQL HA with local disks, how does TDE affect upgrade path selection?
7. What are the two documented minimum database proxy versions for 5.7→8.0 and 8.0→8.4?
8. Why doesn't a passing upgrade precheck prove checkout transactions work?
9. Why might an indexed query fast on 5.7 slow down on 8.0?
10. Which read-only SQL queries inspect engine versions, collations, and table engines without modifying data?
11. In PostgreSQL, when do you pick in-place, blue-green, zero-downtime, or DTS?
12. Why does PostgreSQL zero-downtime require `wal_level=logical` and a DDL freeze?
13. Why must PG sequences and replication slots be inventoried before cutover?
14. Why check PostgreSQL extensions against the supported matrix by major/minor/edition?
15. If a backup succeeds yet restore fails on KMS permissions, is RTO met?
16. Why must blue-green migrations enforce a **single writer**?
17. The target already accepted 500 new orders; can you immediately point traffic back to the old source?
18. DTS full load finished, but incremental lag is 20 minutes; should you cut over now?
19. DTS skipped a large table without a PK during verification; what does its PASS report mean?
20. Why do JDBC pools need clean reconnection handling during primary/secondary switchovers?
21. Why monitor API p95 and slow SQL instead of checking only RDS Running status?
22. Name five cost drivers that rise while source and target coexist.
23. Is rolling back to an older app build safe after a destructive schema migration?
24. Given data residency and least-privilege RAM rules, what controls must a staging clone enforce?
25. State concrete Go/No-Go criteria to approve a production upgrade.

## 29. Official Alibaba Cloud documentation and verification links

Sources below were checked in **2026**. Product details evolve; before upgrading live systems, verify exact **engine, major/minor version, edition, storage type, and region**, and rely on your **instance's own upgrade precheck**. These links serve as technical reference, **not change approval**.

1. [RDS MySQL — Major version upgrade](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/upgrade-the-major-engine-version-of-an-apsaradb-rds-for-mysql-instance): direct/DTS modes, 5.7→8.0→8.4 paths, TDE/edition/proxy rules, downtime; updated November 2, 2026.
2. [RDS MySQL — Major upgrade check report](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/interpretation-of-rds-mysql-major-version-upgrade-check-report): precheck blockers and remediation; July 2026.
3. [RDS MySQL — Minor engine version upgrade](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/update-the-minor-engine-version-of-an-apsaradb-rds-for-mysql-instance): auto/manual policies, maintenance, no minor downgrade; August 2026.
4. [RDS MySQL — Major version lifecycle](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/major-version-lifecycle-description): community EOL and RDS extended support; October 2026.
5. [RDS MySQL — Character sets and collations](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/description-of-rds-mysql-character-set): charset/collation behavior.
6. [RDS MySQL — Modify character set and collation parameters](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/modify-the-character-set-server-and-collation-server-parameters): versions, server settings, collation constraints.
7. [RDS MySQL — RDS-specific reserved words](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/reserved-keywords-of-an-apsaradb-rds-for-mysql-instance): identifiers and SQL compatibility.
8. [RDS PostgreSQL — Major version upgrade options](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/upgrade-the-major-engine-version-of-an-apsaradb-rds-for-postgresql-instance): in-place, blue-green, zero-downtime, DTS.
9. [RDS PostgreSQL — In-place upgrade](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/upgrade-major-engine-version-in-local-upgrade-mode): `pg_upgrade` prerequisites.
10. [RDS PostgreSQL — Blue-green deployment](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/upgrade-major-engine-version-in-blue-green-deployment-mode): source/target, switchover, billing.
11. [RDS PostgreSQL — Zero-downtime mode](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/upgrade-major-engine-version-in-zero-downtime-mode): logical replication, WAL, DDL freeze, brief cutover.
12. [RDS PostgreSQL — Major upgrade precheck report](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/introduction-to-the-check-report-of-a-major-engine-version-upgrade-for-an-apsaradb-rds-for-postgresql-instance): warnings, errors, and blockers.
13. [RDS PostgreSQL — Supported extensions](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/extensions-supported-by-apsaradb-rds-for-postgresql): extension matrix by major/minor/edition, September 2026.
14. [RDS PostgreSQL — Extension management](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/manage-plug-ins): preloading, Console extensions, restart risks.
15. [PolarDB for MySQL — Engine versions](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/engine-versions): versions/kernels, compatibility, release notes.
16. [PolarDB for MySQL — Cross-cluster version upgrade](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/procedure): migration to a new target cluster.
17. [PolarDB — Compatibility MySQL 5.7 to PolarDB 8.0](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/considerations-for-data-migration-from-mysql-5-7-databases-to-polardb-for-mysql-8-0-clusters): driver minimums and behavioral differences.
18. [DTS — Configure data verification](https://www.alibabacloud.com/help/en/dts/user-guide/enable-data-verification): full/incremental verification and PK/unique limits, October 2026.
19. [RDS — Backup and restoration](https://www.alibabacloud.com/help/en/rds/support/backup-and-restoration-4): full backups, log backups, PITR, clone restores.
20. [RDS MySQL — Backup and restore how-to](https://www.alibabacloud.com/help/en/rds/support/how-to-back-up-and-restore-the-database-of-an): restore target and verify data.
21. [RDS MySQL — Software upgrade and maintenance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/software-upgrade): soft restarts/maintenance and connection interruptions.
22. [RDS PostgreSQL — Terraform major upgrade](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/upgrade-the-database-version-of-an-apsaradb-rds-for-postgresql-instance): proper IaC resource usage to avoid drift.

**Conclusion:** a database engine upgrade does not succeed simply because the version number increments in the Console. A dependable plan demands **engine and client inventories**, **supported upgrade paths**, **prechecks**, **verified backups and restore tests**, **application/SQL/ORM compatibility testing**, **data verification**, **single-writer cutover**, **SLO telemetry**, and explicit **RPO/RTO and rollback strategies**. Across FC, SAE, ECS, and ACK workloads connecting to RDS or PolarDB, learners must validate **the entire end-to-end journey of a transaction** before routing production traffic onto a new database engine version.
