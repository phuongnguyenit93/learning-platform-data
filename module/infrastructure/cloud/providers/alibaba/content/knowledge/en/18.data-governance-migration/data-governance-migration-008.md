# Reviewing SQL Changes and Executing Controlled Schema Migrations on Alibaba Cloud

> **Chapter:** Data Governance and Migration  
> **Module:** `CLOUD_PROVIDERS_ALIBABA`  
> **Scope:** Governing relational database schema changes serving Java/Spring Boot applications on Alibaba Cloud. This lesson covers **Alibaba Cloud Data Management (DMS)**, **ApsaraDB RDS for MySQL/PostgreSQL**, Git/CI/CD workflows, **Flyway/Liquibase**, and risk-reducing migration techniques. RDS, OSS, ECS/ACK/SAE, and observability systems are framed around secure, scalable, and cost-controlled application operations.

## 1. Problem Statement: One SQL Statement Can Impact the Entire System

A development team needs to rename column `customer_name` to `buyer_name` in the orders table. A developer writes:

```sql
-- RISK ILLUSTRATION; DO NOT RUN IN PRODUCTION.
ALTER TABLE orders
  CHANGE COLUMN customer_name buyer_name VARCHAR(200) NOT NULL;
```

In dev with a few hundred rows, it finishes instantly. Yet production holds tens of millions of orders, older Spring Boot replicas still query `customer_name`, reports hit the table directly, and traffic runs 24/7. Consequences can include:

- Older API builds fail with unknown-column errors.
- DDL waits on a **metadata lock**, queuing subsequent reads and writes behind it.
- Table/index rebuilds spike CPU, I/O, temp storage, and replication lag.
- App rollbacks fail because the schema already changed and cannot auto-revert.
- DataWorks/BI jobs or CDC/Data Transmission Service (DTS) pipelines relying on the old schema break.
- The operator lacks a change ticket, backup/restore plan, or approval audit.

A syntactically valid SQL statement **does not mean** it is safe to execute in production.

**Learning objectives:**

1. Distinguish SQL review, change approval, SQL execution, migration versioning, and recovery.
2. Understand **Alibaba Cloud DMS**’s role versus responsibilities remaining with RDS, CI/CD, Flyway/Liquibase, and applications.
3. Design an end-to-end flow: proposal → review → testing → approval → execution → verification → audit.
4. Assess DDL risks on MySQL/PostgreSQL: locks, implicit commits, online DDL, table rewrites, indexes, and replication.
5. Apply **expand–backfill–contract** to evolve schemas without breaking live application versions.
6. Author ordered, reproducible migrations free of secrets and untracked manual SQL edits.
7. Design preflight checks, backup/PITR, rollback, operational kill-switches, and incident runbooks.
8. Monitor SLOs, performance, backups, security, permissions, and costs across the change window.
9. Practice with synthetic data before applying proper workflows to live environments.

**Version limitations:** DMS features covering instance/DB management, SQL checks, change workflows, and auditing vary by **edition, Region, engine, service version, permissions, and organizational settings**. Exact menu names, SQL control levels, and DDL behavior may differ. Examples here are **reference technical workflows**, never guaranteeing a specific Console button or OpenAPI exists in every DMS account.

## 2. Four Concepts to Distinguish

| Concept | Core Question | Example |
| --- | --- | --- |
| **SQL review** | Is the statement valid, safe, and compliant with rules? | Catching `DROP TABLE` or `UPDATE` missing `WHERE` |
| **Change approval** | Who authorizes the change, when, and in which environment? | DBA, Data Owner, SRE approving the ticket |
| **Schema migration** | How do we transition schema versions cleanly? | `V3__add_buyer_name.sql` |
| **Execution and verification** | Did it run cleanly, and do data and apps still work? | DDL status, locks, API 5xx, schema checks |

**SQL review** does not replace **approval**, approval does not make unsafe DDL safe, and Flyway logging a successful migration does not prove business requests succeed.

### 2.1. Which Kind of SQL Is It?

- **DDL:** `CREATE`, `ALTER`, `DROP`, `TRUNCATE`; mutates structure, risking locks/rewrites.
- **DML:** `INSERT`, `UPDATE`, `DELETE`; mutates rows, generating transaction/replication load.
- **DCL:** `GRANT`, `REVOKE`; modifies permissions.
- **TCL:** `COMMIT`, `ROLLBACK`, `SAVEPOINT`; controls transactions per engine.
- **Session/parameter:** `SET`, altering timeouts/timezones/`sql_mode`; impacts runtime and consistency.

This lesson focuses on **DDL/schema migration**, yet review processes must also catch data SQL and grant edits since migrations often bundle backfill DML or permission changes.

### 2.2. Database Schemas Differ from Application Binaries

Spring Boot on SAE/ACK/ECS runs multiple replicas rolling out concurrently, while RDS schemas are shared state. Stopping everything to flip binary and schema together rarely meets SLOs. Design a **compatibility window** letting old and new code coexist across releases.

## 3. Where DMS Fits in the Alibaba Cloud Ecosystem

```mermaid
flowchart TD
    Dev["Developer / Git PR"] --> CI["CI validation\nSQL lint/tests"]
    CI --> Ticket["Change request / DMS workflow\nwhere supported"]
    Owner["Data owner / DBA / Security"] --> Ticket
    Ticket --> Gate{"Reviewed + approved?"}
    Gate -->|No| Revise["Reject / revise"]
    Gate -->|Yes| Exec["Controlled execution\nDMS or approved deploy path"]
    Exec --> RDS[("Alibaba Cloud RDS\nMySQL / PostgreSQL")]
    RDS --> App["Spring Boot apps\nECS / SAE / ACK"]
    RDS --> CDC["DTS / ETL / BI consumers"]
    Exec -. "Audit / run IDs" .-> Logs["Audit / monitoring\nDMS / SLS / CloudMonitor"]
    RDS -. "Backups / restore" .-> Recovery["RDS backups / PITR\nif configured"]
```

**DMS** provides managed SQL/data change orchestration and governance. **RDS** executes SQL against the database engine; **Flyway/Liquibase** version and apply migrations in releases; **DTS** transfers/synchronizes data and is neither DMS nor a substitute for SQL review.

### 3.1. DMS Does Not Eliminate All Risk

A statement marked valid by DMS can still break legacy app builds. Static reviews cannot fully predict:

- Live traffic and data skew.
- Metadata locks held by long transactions.
- Index counts and DDL lag on read replicas.
- Hidden schema dependencies in apps or BI.
- CDC latency and RDS HA/failovers.
- App rollbacks colliding with new schemas.

Pair rule-based reviews with production-like staging tests, monitored execution, and domain-aware approvers.

### 3.2. Never Assume DMS Automation Is Identical Across Editions

Capabilities may appear under SQL Review/SQL Audit, Database DevOps, Data Change, Schema Design, or Change Ticket depending on product docs. Describe features **only after confirming support on your exact DMS instance/engine**. Never invent OpenAPI payloads from UI labels or assume DMS offers automatic canary DDL or automatic DDL rollback.

## 4. Change Control Principles

Every trustworthy production change must answer:

1. **Why:** business purpose and desired outcome?
2. **What:** exact SQL, schema diff, or data backfill?
3. **Where:** account, Region, VPC/RDS instance, DB/schema, environment?
4. **When:** maintenance/change window, dependencies, peak traffic?
5. **Who:** author, reviewer, approver, executor, on-call, owner?
6. **How:** execution plan, metrics, stop conditions, rollback?
7. **Evidence:** tests, backups, query plans, row estimates, approvals?
8. **After:** consistency checks and downstream notifications?

At minimum, every change ticket must trace to the **exact approved SQL checksum**. Never approve one snippet and execute a different unreviewed file.

### 4.1. Non-Negotiable Principles

- **Never modify production from memory:** SQL needs versioned artifacts, checksums, and audits.
- **Never run risky commands under root** when scoped identities work.
- **Never treat migration history as an eraser:** applied migrations stay immutable.
- **Never widen permissions to fix broken pipelines:** preserve least privilege.
- **Avoid coupling DB engine upgrades, schema changes, and app runtime changes together** when separable.
- **Never promise transactional rollback on DDL** where engines disallow it.
- **Never ignore downstream consumers:** DTS, ETL, reporting, search, and APIs.
- **Never treat exit-code zero as total success:** verify data, SLOs, and permissions.

## 5. RACI Design and Separation of Duties

| Role | Responsibility | Should Not Hold by Default |
| --- | --- | --- |
| Developer | Propose migrations, write tests and schema contracts | Direct production DDL execution |
| Code reviewer | Review logic, compatibility, migration history | Sole authority to approve business impact |
| DBA / platform DB | Assess locks, indexes, RDS capacity, backups | Unilateral authority over business decisions |
| Data owner | Validate data impact and business risk | Ability to create superusers |
| SRE / on-call | Gate change window, guardrails, recovery | Ad-hoc schema edits outside tickets |
| Security / IAM | Audit roles, PII, policies | Blanket access to read all cleartext PII |
| CI/CD executor | Apply approved artifacts via permitted paths | Root credentials or account-wide DDL |
| Auditor | Verify who did what and when | Ability to alter/delete audit logs |

**Separation of duties:** for high-risk changes, the SQL author must not be the sole approver and executor. Align DMS workflows or enterprise ticketing accordingly; if an edition lacks an approval tier, add an audited external sign-off step.

### 5.1. Emergency Does Not Mean Zero Controls

Emergency changes can use expedited paths yet still require:

- An Incident ID and accountable owner.
- A checksummed SQL artifact.
- Emergency approval through an official channel.
- Proportionate backup and abort plans.
- Post-incident audit and retrospective.

Never give developers permanent admin rights merely because incidents happen occasionally.

## 6. Change Request Template for DMS/Git

```yaml
# INTERNAL TEMPLATE; NOT A DMS API PAYLOAD.
change_id: CHG-2026-1129-008
title: "Add nullable buyer_name to commerce.orders"
service: order-service
owner: commerce-platform
environment: production
account: "<approved-account-alias>"
region: "<actual-region>"
database_engine: "RDS MySQL"
instance: "<approved-rds-instance-id>"
database: commerce
artifact:
  git_commit: "<commit-sha>"
  sql_file: "V042__add_buyer_name.sql"
  sha256: "<approved-sql-sha256>"
classification: medium
expected_impact:
  table: orders
  estimated_rows: "<measured>"
  compatibility: expand-only, old app remains valid
  lock_risk: reviewed-for-engine-version
preflight:
  tests: passed-in-staging
  backup: validated
  dependency_inventory: completed
execution:
  window_utc: "<approved-start-and-end>"
  operator: "<service-or-human-identity>"
  timeout: "<approved-bound>"
  rollback_reference: "<runbook-link>"
approval:
  code_review: approved
  data_owner: approved
  dba: approved
  sre: approved
observability:
  api_5xx_threshold: "<agreed>"
  rds_lock_wait_threshold: "<agreed>"
  replication_lag_threshold: "<agreed>"
```

Record the **ID and checksum of the executed SQL**, not just the filename. Filenames and versions alone do not prove executed bytes match reviewed bytes.

### 6.1. When Does a Change Require Its Own Ticket?

Classify by **blast radius and irreversibility**:

- Adding a nullable column without complex defaults on a small table: low/medium once engine-verified.
- Creating indexes on large tables: potentially high due to locks/IO and replica impact.
- Changing column types, collations, or dropping columns: high due to rewrites/data loss.
- Altering production privileges: security-high regardless of fast execution.
- Backfilling tens of millions of rows: high load/consistency risk.
- Cross-service schema migrations: require coordinated releases and change windows.

Never classify risk by SQL line count: a single `DROP COLUMN` carries far more danger than a hundred `CREATE TABLE` lines in a test schema.

## 7. SQL Classification and Automated Review Rules

An automated SQL review policy commonly covers:

| Category | Examples | Control |
| --- | --- | --- |
| Destructive DDL | `DROP TABLE`, `TRUNCATE` | Forbidden by default / special approval |
| Destructive DML | `DELETE`, `UPDATE` without `WHERE` | Block or mandate caps and plan review |
| Table rewrite | `ALTER COLUMN`/type/collation | Estimate duration/IO/locks/replication |
| Index operations | Create/drop unique/non-unique indexes | Query plans, duplicates, online support |
| Privileges | `GRANT`/`REVOKE` | IAM/DB security review |
| Schema compatibility | Rename/drop/type narrowing | Consumer inventory, expand-contract |
| Full scans | Large-table DML backfill | Batching, indexes, throttling |
| Transaction scope | Mixing DDL and DML in migrations | Engine-specific commit/rollback semantics |
| Nondeterministic data | `NOW()`, timezones, implicit casts | Explicit business semantics |
| Sensitive content | Secrets/PII in SQL/logs/comments | Redaction and secret management |

This is a **policy framework**; check exact rule names, engine parsers, deny/warn actions, and SQL review capabilities against your live DMS edition.

### 7.1. Static vs. Dynamic Review

**Static review:** parses SQL text, DDL structure, schema names, allowlists, naming conventions, and dangerous keywords—useful yet blind to runtime state.

**Dynamic review/preflight:** inspects DB version, `SHOW CREATE TABLE`, table statistics, locks, row counts, indexes, query plans, live workload, and replicas—revealing true execution impact.

**Testing:** executes migrations on staging matching production scale and schema to measure duration, locks, and latency. Never treat staging passes as absolute production guarantees due to workload and hardware differences.

## 8. Pre-Approval Review Checklist

Reviewers should verify:

- Does SQL target the **exact engine/version**?
- Do schemas/DBs/tables exist matching code assumptions?
- Is a new column nullable or `NOT NULL`? Does the default trigger a table rewrite?
- Will new `UNIQUE` constraints hit duplicates under target collation?
- Do dependent foreign keys, triggers, views, or stored procedures exist?
- Are **long-running transactions/metadata locks** active during the window?
- Which DDL `ALGORITHM`/`LOCK` options does the engine support?
- Is storage headroom sufficient for table/index rebuilds?
- Can read replicas and CDC/binlog/WAL handle the load?
- Do both old and new app builds work against the updated schema?
- Is rollback genuinely reversible, and **what data would be lost**?
- Do backup/PITR and restore tests meet RPO/RTO?
- Are monitoring, abort criteria, and on-call owners confirmed?
- Does SQL review output match the exact checksum of the deployment artifact?

### 8.1. Approved Does Not Mean “100% Zero Downtime”

Even DDL labeled `online` can acquire brief metadata locks or execute internal rebuilds. If the engine rejects an online operation, never simply delete `LOCK=NONE` and push to live traffic without re-evaluating risk.

## 9. Managing Schemas Under Version Control

A Spring Boot project can store migrations alongside source code:

```text
order-service/
  src/main/java/...
  src/main/resources/
    db/migration/
      V001__create_orders.sql
      V002__add_order_status_index.sql
      V003__add_buyer_name_nullable.sql
      V004__create_buyer_name_index.sql
  docs/
    database-change-plan.md
    schema-contract.md
```

In Flyway, `V<version>__<description>.sql` follows strict naming/versioning rules. In Liquibase, changelogs use `changeSet` IDs. **Never run both tools independently on the same schema without strict ownership separation.**

### 9.1. Immutable Migrations

Once `V003` runs in any shared environment, never edit `V003` hoping checksum updates help. Instead:

1. Create a new migration `V005` for follow-up adjustments.
2. Preserve an auditable history.
3. Require code review and CI tests.
4. When checksum/history repair is genuinely unavoidable, follow an approved maintenance procedure understanding full impact—never run `repair` blindly to mask failures.

### 9.2. One Clear Intent per Migration

A focused `add_buyer_name_nullable` script is far easier to review than one file renaming columns, shifting collations, deleting rows, and adding 10 indexes. Group statements requiring atomicity where supported, yet never mix unrelated risk profiles that complicate rollback.

## 10. Flyway Example with Spring Boot

Spring Boot integrates Flyway via dependencies and properties. Example configuration for a **lab/staging** app on compatible MySQL:

```properties
spring.datasource.url=${DB_JDBC_URL}
spring.datasource.username=${DB_USER}
spring.datasource.password=${DB_PASSWORD}

spring.flyway.enabled=true
spring.flyway.locations=classpath:db/migration

# Production requires a single authoritative execution owner/policy.
spring.jpa.hibernate.ddl-auto=validate
```

**Important:**

- Running Flyway automatically on every application replica startup is often risky in production: concurrent rollouts clash, runtime apps shouldn't hold DDL credentials, and startup slows down. Prefer a **dedicated migration job/pipeline**, restricting app runtime to DML only.
- Flyway manages locking via its history table, yet cannot replace control-plane review or RDS lock analysis.
- MySQL, MariaDB, PostgreSQL dialects and Flyway versions vary—pin tool versions.
- `ddl-auto=validate` checks JPA entity mappings only; it does not apply DDL or verify business data.

### 10.1. Example Migration Adding a Nullable Column

`V003__add_buyer_name_nullable.sql`:

```sql
-- MySQL lab: minimal illustrative syntax.
-- Production requires preflight lock/algorithm checks for exact engine version.
ALTER TABLE orders
  ADD COLUMN buyer_name VARCHAR(200) NULL;
```

Benefit: `customer_name` stays intact so legacy app builds continue working (**expand**). Compatible code rollout, backfill, and verification follow before eventually dropping the old column.

### 10.2. History Tables Are Only One Piece of Evidence

Also log in your change ticketing system:

- Reviewed SQL SHA-256.
- Git SHA / artifact version.
- DB engine/version/instance.
- Execution timestamp and operator.
- Preflight and postflight results.
- Before/after metrics and backup references.
- Incident ID if applicable.

A `success` row in Flyway history does not prove query planners use new indexes properly or downstream BI pipelines remain healthy.

## 11. Liquibase: Changelogs and ChangeSets

Liquibase likewise versions migrations. Illustrative **XML** example:

```xml
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="http://www.liquibase.org/xml/ns/dbchangelog
        http://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-latest.xsd">

    <changeSet id="add-buyer-name" author="commerce-platform">
        <addColumn tableName="orders">
            <column name="buyer_name" type="varchar(200)"/>
        </addColumn>
    </changeSet>
</databaseChangeLog>
```

Changelog schemas and DDL behavior depend on Liquibase version, JDBC driver, and DB engine; test thoroughly in project setups before running. **Never assume Liquibase auto-generates safe rollbacks for every change**, especially dropping columns or mutating live data.

### 11.1. Flyway or Liquibase?

| Criterion | Flyway | Liquibase |
| --- | --- | --- |
| Core model | Versioned SQL/script migrations | Changelogs/changesets and DB abstractions |
| Handwritten SQL | Native fit | Supports SQL/raw changesets too |
| Change tracking | History/checksums | Changelog/checksums |
| Rollback | Edition/strategy-dependent, custom-designed | Built-in rollback for some changes; still requires testing |
| DB-specific DDL | Direct engine-native SQL | Abstract tags may generate unexpected SQL |
| Production approval | Still required | Still required |

Standardize on one framework aligned with your organization and DMS/change workflow—never choose purely for a “rollback button.”

## 12. Migration Execution Paths: Pick One Single Owner

At least three execution patterns exist:

1. DMS approves and executes SQL via supported workflows.
2. Approved CI/CD runs Flyway/Liquibase through a scoped migration runner.
3. DBAs run reviewed statements through official ticket-backed tooling.

**Never let two systems independently apply migrations to the same database.** If DMS approves tickets while CI/CD executes, link DMS approvals strictly to **exact CI artifacts and outcomes**. If DMS executes SQL directly, sync Flyway/Liquibase history via standardized procedures rather than hand-editing history tables.

### 12.1. Approval Gate Flow

```mermaid
flowchart TD
    PR["Git PR: SQL + code"] --> Static["SQL lint/static review"]
    Static --> Test["Staging migration + integration tests"]
    Test --> Ticket["DMS/change request"]
    Ticket --> Approve{"DBA + owner + on-call approval"}
    Approve -->|Reject| Revise["Revise PR/ticket"]
    Approve -->|Approve| Hash["Verify artifact checksum\nand target DB"]
    Hash --> Preflight["Backup/lock/replica preflight"]
    Preflight --> Window{"Window + guardrails OK?"}
    Window -->|No| Hold["Hold / reschedule"]
    Window -->|Yes| Run["Single migration executor"]
    Run --> Verify["Schema + app + CDC/BI verification"]
    Verify --> Close["Close ticket and archive evidence"]
```

### 12.2. Preventing “TOCTOU” in Reviews

Time-of-check-to-time-of-use happens when SQL is reviewed against one schema state, yet production mutates before execution.

Re-run preflight right before execution:

- Exact target instance/DB confirmed.
- Live schema signature/indexes match expected version.
- No unexpected migration ran in the interim.
- SQL checksum matches approved artifact.
- Lock/replica/capacity state remains within bounds.
- Zero open incidents conflict with the change.

If live state drifted, **halt** and request re-review rather than forcing execution just because last week’s ticket was approved.

## 13. Alibaba Cloud RDS: Preflight Engine and Topology

Before altering schemas, record exact:

- RDS product, engine, version, edition, instance spec, and Region.
- Primary/standby topology, read-only instances, or Database Proxy.
- VPC, endpoint, and application source identity.
- Table sizes, estimated row counts, index sizes, and hot query patterns.
- Max connections, CPU, IOPS, and disk/storage headroom.
- Supported/configured backups, PITR, and retention.
- Engine-specific online DDL capabilities and lock algorithms.
- Read replicas, CDC/DTS tasks, BI views, and schema-dependent jobs.
- Live Spring Boot rollout state: are old and new replicas running simultaneously?

### 13.1. Read-Only MySQL Metadata Checks

```sql
-- MySQL/RDS: run using an account authorized to read metadata.
SELECT VERSION() AS version;

SELECT
  TABLE_SCHEMA,
  TABLE_NAME,
  ENGINE,
  TABLE_ROWS,
  DATA_LENGTH,
  INDEX_LENGTH
FROM information_schema.TABLES
WHERE TABLE_SCHEMA = 'commerce'
  AND TABLE_NAME = 'orders';

SHOW CREATE TABLE commerce.orders;

SHOW INDEX FROM commerce.orders;
```

InnoDB `TABLE_ROWS` is an **estimate**, not an exact `COUNT`. Never scan a hot 100-million-row table with `SELECT COUNT(*)` just for an estimate without assessing load.

### 13.2. MySQL Session/Transaction Diagnostics

```sql
-- Views may require privileges and vary by RDS edition.
SELECT
  trx_id,
  trx_started,
  trx_state,
  trx_mysql_thread_id
FROM information_schema.innodb_trx
ORDER BY trx_started;
```

Where `performance_schema.metadata_locks` or equivalent views are exposed, DBAs can inspect metadata lock contention. Never run `KILL CONNECTION` in production blindly without understanding the active transaction; follow incident/approval procedures.

## 14. MySQL DDL: Implicit Commits and Rollback Limits

Most MySQL DDL statements trigger an **implicit commit**; thus:

```sql
-- This DOES NOT guarantee ALTER TABLE rolls back in MySQL:
START TRANSACTION;
ALTER TABLE orders ADD COLUMN sample_flag TINYINT;
ROLLBACK;
```

Never assume `ROLLBACK` reverts `ALTER TABLE` simply because you wrapped it in `START TRANSACTION`. Newer engines/versions support **atomic DDL** for crash-recovery atomicity of individual DDL statements, which **does not mean user transactions can roll back schema changes**.

### 14.1. When Does DDL Acquire Locks?

- Initial/final phases often require metadata locks.
- DDL waits behind active transactions holding metadata locks.
- Subsequent queries queue behind pending DDL lock requests.
- Operations may rebuild data/indexes, consuming heavy I/O for long durations.
- Failovers/replication lag can impact apps despite valid SQL syntax.

Never equate `ONLINE` or `LOCK=NONE` with a zero-downtime SLA. Verify exact behavior against engine version and concurrent workload.

### 14.2. Risk of “One DDL Blocking the Whole System”

```mermaid
sequenceDiagram
    participant OldTx as Long transaction
    participant DB as MySQL RDS
    participant DDL as Schema migration
    participant API as New API requests
    OldTx->>DB: SELECT/UPDATE holds metadata context
    DDL->>DB: ALTER TABLE orders
    Note over DB: DDL waits metadata lock
    API->>DB: INSERT/SELECT orders
    Note over DB: Some requests may queue behind DDL
    DB-->>API: Timeout / high latency
```

This illustrates a **plausible lock-queue scenario**, not the locking internals of every MySQL version. Measure transaction ages, pending metadata locks, and API latency before executing.

## 15. MySQL Online DDL: `INSTANT`, `INPLACE`, and `COPY`

InnoDB supports DDL algorithms including **`INSTANT`**, **`INPLACE`**, and **`COPY`** depending on version and operation.

| Mechanism | Concept | What to Verify |
| --- | --- | --- |
| `INSTANT` | Metadata-only update for qualifying operations | Version, column/row format, supported limits |
| `INPLACE` | Engine-optimized path, some requiring rebuilds | Concurrent DML support, lock level, I/O |
| `COPY` | Builds a full table copy and swaps | Free storage and extended lock risk |
| External online schema change | Shadow table + copy/sync + cutover | Triggers/binlogs/FKs/replicas and cutover metadata lock |

Example **only on supporting MySQL versions**:

```sql
-- DO NOT run without confirming ALGORITHM=INSTANT support.
ALTER TABLE commerce.orders
  ADD COLUMN buyer_name VARCHAR(200) NULL,
  ALGORITHM=INSTANT;
```

If the engine rejects `ALGORITHM=INSTANT`, never delete the clause and silently fall back to an expensive table-copy algorithm in production. Return to preflight, re-assess risk, and obtain new approvals.

### 15.1. Being Online Does Not Solve Backward Compatibility

Even an instantaneous `ADD COLUMN`, or fast `RENAME`/`DROP`, still breaks older app builds querying removed columns. You still need expand–backfill–contract—a **code-schema contract problem**, not purely a DDL performance issue.

## 16. External Online Schema Change Tools

In the MySQL ecosystem, tools like `pt-online-schema-change` or `gh-ost` copy data to shadow tables and swap atomically under specific prerequisites. However:

- Managed Alibaba Cloud RDS editions may not grant every required privilege/operation.
- Foreign keys, triggers, binary logging, GTID, replication topology, and binlog retention can constrain execution.
- Verify permissions, networking, disk headroom, and version compatibility.
- Final table swap still acquires a brief metadata lock that can stall traffic if blocked.
- Monitor write amplification, replica lag, CPU/IO, and app errors.
- If using DMS’s built-in **online change** feature, verify platform mechanics and support before introducing external tools.

**Never turn this exercise into running external OSC tools against production.** Follow DBA-approved runbooks tested on production-like clones.

### 16.1. When to Consider Alternatives?

For small tables in clear maintenance windows, native DDL is simpler. For huge tables whose locks/rewrites breach SLOs, evaluate online changes, table partitioning/splitting, shadow apps, or scheduled maintenance windows. **External OSC is not universally superior**: operational overhead and swap risk can be substantial.

## 17. PostgreSQL DDL and Transactional Semantics

RDS for PostgreSQL differs importantly from MySQL:

- Many DDL statements run inside transactions and can roll back **when supported by PostgreSQL**.
- Operations such as `CREATE INDEX CONCURRENTLY` **cannot run inside a transaction block**.
- `ALTER TABLE` can acquire strict locks held for the entire enclosing transaction.
- Column type changes can rewrite tables, spiking WAL and replication lag.
- DDL optimizations vary by PostgreSQL version; never assume all `ADD COLUMN DEFAULT` variants are instant.
- Migration runners wrap scripts in transactions by default, failing non-transactional commands.
- Extension, partition, view, and function dependencies require explicit review.

### 17.1. Concurrent Index Creation (PostgreSQL)

```sql
-- PostgreSQL lab; execute outside any transaction block.
CREATE INDEX CONCURRENTLY idx_orders_paid_at
ON commerce.orders (paid_at);
```

**Caveat:** concurrent index builds consume more time and I/O than blocking builds across multiple scan phases and depend on concurrent transactions. Failures can leave an **invalid index** requiring inspection and cleanup per PostgreSQL docs. Never treat `CONCURRENTLY` as zero-lock or unconditionally safe.

### 17.2. Migration Tools and Non-Transactional Statements

Flyway and Liquibase configure non-transactional execution per version. For PostgreSQL `CREATE INDEX CONCURRENTLY`, configure the migration to run outside transactions and isolate it in its own file. Never copy random config snippets online without verifying your exact Flyway version and edition.

### 17.3. PostgreSQL Lock Diagnostics

```sql
-- Read-only PostgreSQL diagnostic; visibility depends on role.
SELECT
    pid,
    usename,
    state,
    wait_event_type,
    wait_event,
    now() - xact_start AS transaction_age,
    left(query, 120) AS query_excerpt
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start;
```

Never expose SQL containing sensitive data/PII onto shared dashboards. When queries wait on locks, DBAs inspect `pg_locks`, `pg_stat_activity`, and approved engine tools. Never invoke `pg_terminate_backend` in production without evaluating impact.

## 18. Expand–Backfill–Contract: The Core Strategy

To rename `orders.customer_name` to `orders.buyer_name` without breaking live app builds:

```mermaid
flowchart LR
    Old["Old app + old schema"] --> Expand["EXPAND\nADD buyer_name nullable"]
    Expand --> Compat["Compatible app\nread old/new + write both"]
    Compat --> Backfill["BACKFILL\nthrottle + checkpoint"]
    Backfill --> Verify["VERIFY\nconsistency + readers"]
    Verify --> Cut["CUTOVER\nread new field"]
    Cut --> Drain["Retire old app versions"]
    Drain --> Contract["CONTRACT\nDROP old column after window"]
```

**Phase breakdown:**

- **Expand:** apply backward-compatible schema additions.
- **Compatibility:** app reads/writes both old and new columns with clear source-of-truth rules.
- **Backfill:** migrate historical rows with verification.
- **Verify:** check data, permissions, query plans, and CDC/BI compatibility.
- **Cutover:** switch primary reads to the new column.
- **Contract:** drop the old column **only after every consumer stops using it**.

### 18.1. Why Not Rename Immediately?

During rolling deployments, Spring Boot replicas on version N and N+1 serve live traffic together. Dropping the old column early breaks version N; writing only the new column breaks version N reads. Build compatibility on **both read and write paths**.

### 18.2. Compatibility Matrix Across Versions

| Schema / App | App N (old-only) | App N+1 (dual-compatible) | App N+2 (new-only) |
| --- | --- | --- | --- |
| Old-only column | PASS | PASS only if fallback exists and skips new column writes | FAIL |
| Old + new nullable | PASS | PASS if dual-write/fallback implemented properly | Can PASS post-backfill |
| New-only column | FAIL | May FAIL if still touching old column | PASS |

PASS requires **contract compliance and live integration testing**, not just “queries compile.”

## 19. Expand Phase: Adding Columns Without Breaking Old Code

MySQL lab example:

```sql
ALTER TABLE commerce.orders
  ADD COLUMN buyer_name VARCHAR(200) NULL;
```

Preflight table size, row format, constraints, and DDL algorithm. Never attach `NOT NULL` or `UNIQUE` before populating existing rows if doing so locks/rewrites or fails validation.

### 19.1. App N+1: Read Fallback

Java pseudocode:

```java
// Pseudocode: OrderRecord/OrderDto and repository defined by project.
String effectiveBuyerName(OrderRecord row) {
    if (row.buyerName() != null) {
        return row.buyerName();
    }
    return row.customerName();
}
```

Fallback displays un-backfilled historical rows cleanly. Beware stale divergence under concurrent writes; never let fallback mask ongoing sync conflicts indefinitely.

### 19.2. App N+1: Dual-Write Inside One RDS Transaction

```java
// Pseudocode: domain transaction/repository abstractions.
@Transactional
public void updateBuyerName(long orderId, String newName) {
    orderRepository.updateBothNames(orderId, newName, newName);
}
```

Two columns inside **one RDS row/transaction** commit atomically when SQL semantics match. If changes also sync to OSS/Redis/queues, cross-system atomicity does not exist—use outbox/retry/idempotency.

### 19.3. Pitfall While Old Apps Still Write

App N updates only `customer_name`; App N+1 updates both. While both run concurrently, `buyer_name` can go stale whenever App N edits a row. Never backfill once and blindly cut over:

- Wait for App N to drain/retire, or
- Design reviewed, tested DB triggers/CDC/dual-write sync, or
- Reconcile using version/`updated_at` tracking.

Triggers add load and replication risk; use them only with DBA approval and testing.

## 20. Controlled Backfill: Small Batches, Checkpoints, and Throttling

A deceptively simple statement:

```sql
-- NEVER run monolithically on a large hot table.
UPDATE commerce.orders
SET buyer_name = customer_name
WHERE buyer_name IS NULL;
```

Locks massive row ranges, floods transaction/binlog streams, spikes replica lag, and degrades APIs.

### 20.1. Primary-Key Batching Strategy

For ascending primary key `id`, process via checkpoints:

```sql
-- Illustrative MySQL. Compute ID bounds from job checkpoint.
UPDATE commerce.orders
SET buyer_name = customer_name
WHERE id > :last_id
  AND id <= :upper_id
  AND buyer_name IS NULL;
```

`:last_id` and `:upper_id` are application bind placeholders, **not native MySQL CLI variable syntax**.

### 20.2. Executing a Single Batch

1. Read durable checkpoint storing `last_processed_id`, `run_id`, and version.
2. Select a bounded ID slice (e.g., at most a few thousand rows per benchmark).
3. Execute an **idempotent** `UPDATE` inside a bounded-timeout transaction.
4. Measure affected rows, lock waits, CPU, binlog/replica lag, and app p95.
5. Persist the checkpoint only after commit; retry the same slice on failure.
6. Throttle or pause if guardrails trip.
7. Do not skip newly inserted IDs if backfill semantics cover recent rows.
8. Once the table scan completes, run reconciliation while dual-writes remain active.

`WHERE buyer_name IS NULL` makes retries idempotent, yet **misses rows already populated that went stale under an old-only writer**. Resolve old-only writers before cutover.

### 20.3. Equal Non-Null Counts Do Not Equal Accuracy

`COUNT(buyer_name) = COUNT(customer_name)` does not prove values match. Compare rows under proper collation/NULL semantics using samples and checksums without overloading hot tables.

```sql
-- MySQL lab; null-safe comparison detects mismatches.
SELECT COUNT(*) AS mismatched_rows
FROM commerce.orders
WHERE NOT (buyer_name <=> customer_name);
```

`<=>` is MySQL’s null-safe equality operator. String comparison still depends on collation; if byte-exact equality is required, compare binaries rather than assuming accent-insensitive equality suffices. On massive tables, check in throttled batches/samples off-peak.

## 21. Cutover Phase: Switching Reads After Data Converges

Cut over reads only when:

- All active app versions can read the new column.
- Old-only writers are retired or reconciled reliably.
- Backfill and mismatch checks pass contract thresholds.
- Metrics stay healthy: DB latency, locks, API 5xx, CDC lag, reports.
- Feature flags/read paths allow rapid rollback if needed.
- Downstream DTS/ETL/BI adapted to the new schema or compatibility views.

### 21.1. Feature Flag Rollout

Instead of switching all production reads to `buyer_name` at once:

1. Enable for 1% of traffic or a test tenant if routing permits.
2. Compare against the old column via non-PII-leaking sampling.
3. Ramp gradually while consistency and latency hold.
4. Make the new column the default read path.
5. Keep dual-writes active through an observation window.
6. Stop writing the old column only once zero old consumers remain.

**Never mandate a fixed canary percentage** if your app lacks tenant/traffic routing flags; design rollouts around actual capabilities.

## 22. Contract Phase: Dropping the Old Column Post-Deprecation

Destructive DDL:

```sql
-- ONLY in lab or production after all prerequisites pass.
ALTER TABLE commerce.orders
  DROP COLUMN customer_name;
```

Before running:

- Code searches and live query logs prove zero apps/crons/BI read the old column.
- CDC/DTS mappings have zero dependencies on the old column.
- Views, triggers, stored procedures, indexes, and foreign keys reviewed.
- Data contracts, owners, and deprecation notices fulfilled.
- Backups/PITR and column recovery plans documented.
- Engine DDL algorithm/lock risk and table size assessed.
- Monitoring and on-call coverage confirmed.

**Rolling back App N to old-only post-Contract is no longer feasible.** Maintain the compatibility window until you deliberately retire backward rollback.

## 23. Adding `NOT NULL` Safely

New requirement: `orders.currency` must become `NOT NULL`. Never apply the constraint immediately while historical rows hold `NULL`.

### 23.1. Workflow

1. Add the column nullable if new, keeping old apps working.
2. Deploy code writing non-null values for all new rows.
3. Backfill legacy `NULL`s **per business rules**—never guess arbitrary defaults.
4. Check `COUNT(*) WHERE currency IS NULL` and concurrent writer behavior.
5. Ensure legacy writers can no longer insert `NULL`.
6. Apply the constraint using engine-appropriate locking/algorithms.
7. Verify query plans, app mappings, and ETL schemas.
8. Keep rollback references.

MySQL lab check:

```sql
-- Read-only validation before enforcing constraint:
SELECT COUNT(*) AS missing_currency
FROM commerce.orders
WHERE currency IS NULL;
```

Never blindly run `UPDATE currency='VND'` across a multi-currency table; data owners must approve backfill rules.

## 24. Adding `UNIQUE` and Handling Duplicate Data

Suppose `customers.username` must become unique. Under case/accent-insensitive collations, `Minh` and `minh`—or `Hoa` and `Hòa`—may compare equal depending on collation.

### 24.1. Checking Duplicates Under Target Semantics

```sql
-- MySQL lab; specify collation only where supported by engine.
SELECT
  username COLLATE utf8mb4_0900_ai_ci AS normalized_username,
  COUNT(*) AS occurrences
FROM commerce.customers
GROUP BY username COLLATE utf8mb4_0900_ai_ci
HAVING COUNT(*) > 1;
```

`utf8mb4_0900_ai_ci` requires compatible MySQL versions (absent in MySQL 5.7). Match the exact target collation and test with representative synthetic strings.

### 24.2. Never Create Unique Indexes Before Resolving Duplicates

1. Business owners decide which records to keep, merge, or reject.
2. Write idempotent, audited data-cleanup migrations.
3. Scan for duplicates on full-scale staging/replicas.
4. Watch concurrent writers so no new duplicates enter.
5. Once clean, build the index using supported online DDL.
6. Inspect locks, replicas, CDC, and apps.
7. Post-creation, test inserting a duplicate to confirm constraint enforcement.

Never let automated SQL pick arbitrary rows to delete in production without business rules.

## 25. Changing Column Types, Charsets, and Collations

Common changes:

- `INT` → `BIGINT`.
- `VARCHAR(100)` → `VARCHAR(500)`.
- `latin1`/`utf8mb3` → `utf8mb4`.
- Accent/case-insensitive → sensitive collation.
- `DATETIME` → `TIMESTAMP`.
- `DECIMAL(10,2)` → `DECIMAL(20,4)`.

All require checking:

1. Compatibility with existing byte lengths/values.
2. Java/JDBC/Hibernate serialization shapes.
3. Engine/version behavior (table rebuilds, locks, defaults).
4. Unique collisions and index key byte limits.
5. Precision/range/timezone semantics.
6. Query plans, `ORDER BY`, `GROUP BY`, and downstream consumers.
7. Rollback feasibility if new values exceed old type bounds.

### 25.1. MySQL `DATETIME` Lacks Implicit UTC Semantics

`DATETIME` stores calendar/clock parts without an IANA zone; `TIMESTAMP` converts by session timezone. Never convert column types wholesale to “fix a 7-hour offset” without knowing whether legacy values stored UTC or local time—you risk double-converting data. Define explicit data interpretation rules first.

### 25.2. Why Changing Collation Alters Business Behavior

A `UNIQUE` column previously treating uppercase/lowercase as distinct may suddenly treat **two existing accounts as duplicates** after a collation change, beyond just rebuilding indexes. SQL reviews must inspect actual data, not syntax alone.

## 26. Index Migrations: Never Add Indexes Indiscriminately

Indexes speed queries, yet also:

- Consume storage and backup capacity.
- Slow down `INSERT`/`UPDATE`/`DELETE` operations.
- Trigger locks or I/O spikes during builds.
- Increase CDC/replication overhead.
- Go unused by optimizers if filter/column ordering mismatches.
- Amplify write overhead during backfills.

### 26.1. Query Plan Preflight

```sql
-- MySQL lab, query example:
EXPLAIN
SELECT id, paid_at
FROM commerce.orders
WHERE tenant_id = 'tenant-demo'
  AND status = 'PAID'
ORDER BY paid_at DESC
LIMIT 50;
```

`tenant-demo` is synthetic. After building an index, re-run `EXPLAIN` and compare p95 latency and examined rows rather than benchmarking one cold-cache query.

### 26.2. Illustrative MySQL Online Index

```sql
-- Apply ONLY if supported by engine version and DDL operation.
ALTER TABLE commerce.orders
  ADD INDEX idx_orders_tenant_status_paid
  (tenant_id, status, paid_at),
  ALGORITHM=INPLACE,
  LOCK=NONE;
```

If RDS/engine rejects this combination, **stop and re-review**—never delete those options and force a blocking rebuild on production. Even with `LOCK=NONE`, metadata locks and heavy I/O still occur.

### 26.3. Dropping Indexes Also Requires Measurement

Dropping an index looks instant yet can flip critical queries to full table scans, spiking CPU and cost. Measure index usage and query plans, prepare a rebuild rollback path, and coordinate with app teams before `DROP INDEX`.

## 27. Multi-Service Schema Ownership and Shared Data

One database shared across microservices creates “shared schema ownership”:

```text
order-service (Spring Boot)
  reads/writes orders
payment-service
  reads order status for settlement
reporting-service
  SELECT orders.*
DTS/CDC
  extracts orders columns
DataWorks/BI
  maps paid_at and total_amount
```

If `order-service` renames a column unilaterally, all four downstream consumers break.

### 27.1. Data Contracts and Consumer Inventory

- Assign one primary schema owner.
- Discover consumers via query logs, repo searches, and lineage tools.
- Publish explicit data contracts for CDC, views, and BI.
- Announce deprecations and deadlines upfront.
- Provide compatibility views/APIs or versioned event schemas.
- Test contracts in staging against real consumer code.

Never assume DMS SQL Review automatically finds **every consumer** across other repositories; inventory proactively.

### 27.2. Never Bundle Multiple Releases into One Giant Migration

Split changes into independently monitorable releases:

```text
Release A: ADD nullable field
Release B: Dual-compatible code
Release C: Backfill + verify
Release D: Read new field / deprecate old
Release E: Drop old field
```

Each release carries clear abort/rollback rules. If Release C breaks, keep the expanded schema, revert app feature flags, and fix the backfill rather than dropping columns mid-incident.

## 28. DMS Approvals vs. Data Rollback

DMS supports change requests, review rules, execution, and audits per edition. Yet DMS approval never turns destructive SQL into a harmless action.

### 28.1. Approvals Must Reference Evidence

Approved tickets should link to:

- PR, SQL diff, and commit SHA.
- Static review and engine compatibility checks.
- Staging tests (schema/data/integration).
- Data owner sign-off.
- DBA lock/replication/capacity assessment.
- Backup restore points and drill outcomes.
- Change window, executor, and stop conditions.
- Expected postflight SQL and API SLOs.
- Downstream notifications and audit archive paths.

### 28.2. Keep Execution Paths Transparent

- If DMS executes SQL: log ticket execution ID, SQL hash, output/logs, and error status.
- If CI runs Flyway/Liquibase: log pipeline ID, migration version, SQL hash, and target DB.
- If DBAs execute manually per ticket: archive secret-scrubbed transcripts matching the exact SQL.
- Prevent conflicting “dual histories” by defining one **execution system of record** and one approval system.

## 29. Backups, PITR, and Recoverability

**Having backups** does not mean **recovering within RTO**. Before high-risk changes:

1. Verify RDS backup/PITR features per engine/edition/retention.
2. Confirm latest restore point and potential data-loss window.
3. Test restoring into an isolated/lab instance with matching schemas/data.
4. Time the restore and verify size, KMS decryption, and app privileges.
5. Plan how to replay valid transactions committed after the backup.
6. Plan app endpoint/VPC/DNS switching if promoting a restored instance.
7. Account for CDC/DTS offsets and downstream pipelines.
8. Never restore live production backward merely to “undo a schema change” if valid new orders would disappear.

### 29.1. Business-Driven RPO and RTO

- **RPO:** maximum tolerable data loss measured in time/records.
- **RTO:** maximum tolerable time until service recovers to SLO.
- RDS backup/PITR capabilities vary by product; never assume RPO=0.
- Payment data may require PSP/ledger reconciliation beyond simple DB restores.

### 29.2. Plan Rollback vs. Statement Rollback

| Change | Practical Recoverability |
| --- | --- |
| `ADD` nullable column | Leave column unused; revert app feature path |
| Create index | `DROP INDEX` once unused (still assess locks) |
| Backfill new column from old | Re-run idempotent/corrective update while old column remains |
| `DROP` old column | Requires backups and compatible code; risks data loss |
| Type narrowing | Out-of-range values may truncate/lose precision; hard to revert |
| Live schema rename | Reintroduce compatibility or restore; plan explicitly |
| DDL stuck on long lock | Engine cancel/kill still needs internal cleanup time |

**Prefer designs needing no immediate DDL rollback:** under expand-only, toggling off a feature flag or reverting an app build while leaving the new column benign is far safer than dropping columns mid-outage.

## 30. Final Preflight Before Execution

Right before executing, on-call/DBA confirms:

- Change window is active and on-call coverage is online.
- DMS approval, ticket, and SQL artifact checksums still match.
- Exact Git SHA passed staging build/tests.
- Production RDS target/account/Region double-checked.
- Current live schema and migration version match expectations.
- No active major incident or competing DB maintenance exists.
- Backups/PITR and restore plans verified.
- Sufficient resource headroom (CPU/IO/storage).
- Replication/CDC lag is healthy.
- Long transactions and metadata locks checked.
- Baseline API p95/5xx/errors recorded.
- No competing backfills target the same table.
- Alerts and dashboards accessible to operators.
- Stop conditions observable and escalation owners online.

If any critical item fails, **postpone** rather than rushing just because “the ticket was already approved.”

## 31. Guardrails and Stop Conditions

Define quantitative **abort thresholds** matching product/workload beforehand:

| Signal | Warning | Stop / Rollback Consideration |
| --- | --- | --- |
| API 5xx rate | Climbs above baseline | Breaches approved SLO threshold |
| DB p95 latency | Climbs steadily | Severe customer-facing degradation |
| Metadata lock waits | Queries queuing | Prolonged lock waits and growing backlog |
| CPU/IOPS | Nearing quota | Threatens OLTP stability |
| RDS free storage | Dropping rapidly | Risks disk full / failed rebuild |
| Replica lag | Exceeds budget | Stale reads / DR risk |
| DTS/CDC lag | Spikes abnormally | Downstream delays / inconsistency |
| Backfill errors | Repeated retries / constraint errors | Halt to avoid corrupting more rows |
| App compatibility | Unknown column errors | Halt cutover, roll back code path |
| Audit drift | SQL hash mismatches approved | Halt immediately, investigate integrity |

Size thresholds around real RDS specs, SLOs, and load tests—never apply “CPU > 80%” as a universal rule.

### 31.1. Cancellation Is Not an Instant “Undo” Button

Killing an in-progress online DDL or index build triggers engine-level rollback/cleanup that continues holding resources temporarily. Never promise that cancelling SQL restores prior state instantaneously; document engine-specific cancel semantics and authorized operators in the runbook.

## 32. Observability for Schema Migrations

```mermaid
flowchart LR
    Ticket["DMS / Change ticket"] --> Run["Migration execution"]
    Run --> RDS["RDS engine\nlocks/IO/replica"]
    RDS --> App["Spring Boot APIs\np95/5xx"]
    RDS --> ETL["DTS/CDC/ETL"]
    Run --> Log["Audit: SQL hash/run ID"]
    RDS -. "Metrics" .-> Monitor["CloudMonitor / SLS / ARMS"]
    App -. "Metrics" .-> Monitor
    ETL -. "Lag/error" .-> Monitor
    Monitor --> OnCall["On-call / incident response"]
```

Monitor three layers:

**Database:** DDL progress, metadata locks, active transactions, CPU, memory, IO, disk, connections, slow queries, replica lag, failovers.

**Application:** Spring Boot health, readiness, 4xx/5xx, p95/p99 latency, connection pool pending counts, transaction timeouts, business errors.

**Downstream:** DTS CDC/schema mappings, ETL jobs, DLF metadata/schemas, BI/report availability and freshness.

### 32.1. Sample Audit Record

```json
{
  "changeId": "CHG-2026-1129-008",
  "runId": "migration-prod-042",
  "environment": "production",
  "databaseEngine": "RDS MySQL",
  "migrationFile": "V042__add_buyer_name.sql",
  "sqlSha256": "<approved-hash>",
  "appRelease": "<approved-git-sha>",
  "requestedAtUtc": "2026-11-29T01:00:00Z",
  "startedAtUtc": "2026-11-29T01:30:00Z",
  "finishedAtUtc": "2026-11-29T01:30:10Z",
  "status": "SUCCESS",
  "postflight": "PASS"
}
```

This is a **custom audit schema**, not default DMS output. Never log full SQL containing PII or secrets; redact logs, store original artifacts in access-controlled storage, and retain integrity digests.

## 33. Runbook When a Migration Hangs on Locks

### 33.1. Diagnosis

1. Identify change ticket, target DB, migration version, and SQL ID.
2. Inspect MySQL metadata locks or PostgreSQL lock waits via read-only tools.
3. Check long transactions, app p95/5xx, and connection pool queues.
4. Distinguish IO-heavy DDL execution from **DDL waiting on a lock**.
5. Check read replicas and CDC lag.
6. Capture timelines and metric snapshots before intervening.

### 33.2. Intervention Decision

- Allow completion if inside time/latency guardrails.
- If thresholds breach: use engine/product-approved cancel/abort mechanics.
- Never kill critical business transactions without evaluating commit/side-effect impact.
- If failover/restore is needed, engage DBA/SRE and verify RPO/RTO.
- Never launch a second DDL trying to “fix” a stalled first one whose state is unclear.

### 33.3. Post-Abort Recovery

1. Inspect live engine metadata to see if DDL partially completed or committed.
2. Reconcile migration history/ticket status against live schema state.
3. Verify application health, error rates, and reads/writes.
4. Assess impacts on replicas and DTS/ETL.
5. If schema drifted from expectations, draft and review a **corrective migration**—never fudge history tables manually.
6. Document root cause and refine change windows, tools, backfills, or queries.

## 34. Runbook When a New Schema Breaks the Application

A release throws `Unknown column 'customer_name'` or its PostgreSQL equivalent.

### 34.1. Isolation

- Are older app replicas still receiving traffic?
- Was the old column dropped/renamed prematurely?
- Which steps did Flyway/Liquibase history record?
- Are ORM/JPA mappings, native SQL queries, or ETL/CDC still referencing the old schema?
- Are read replicas lagging behind the schema change?
- Do errors originate from APIs, BI, or migration jobs?

### 34.2. Priority Recovery

If still inside the expand/compatibility phase, **roll back feature flags/app release** to use the old schema and pause contraction. If the old column was already dropped, evaluate restoring a compatibility layer or controlled recovery—never add an empty dummy column assuming old data magically reappears.

### 34.3. Reviewing Release Ordering

Runbooks should list supported app versions per schema state. Never roll apps back to a pre-compatibility build that queries already-dropped columns.

## 35. Recovering from Failed Migrations and History Mismatches

Scenario:

- DDL already committed on MySQL.
- The migration runner timed out or lost connectivity before recording success.
- Re-running fails with “table/column already exists” or checksum mismatch.

This is an **ambiguous outcome**. Never retry blindly and never wipe Flyway history.

### 35.1. Resolution

1. Disable automatic retries for ambiguous migrations.
2. Inspect live runtime schema from the DB engine.
3. Examine DMS/pipeline logs, start/end times, and DB events.
4. Verify which data/backfill steps actually committed.
5. Compare against the approved SQL digest and target schema.
6. Have DBA/platform owner formally repair history per official procedure or issue a corrective migration.
7. Re-test applications and CDC.
8. Archive incident/ticket evidence and rationale.

**Schema migration idempotency** means more than adding `IF NOT EXISTS` everywhere: an existing column might have the wrong type, default, collation, or constraints, causing silent drift if skipped.

## 36. Schema Drift Across Dev, Staging, and Production

Drift occurs when:

- Developers hotfix production via Console without committing migrations.
- Staging receives extra manual migrations.
- Failed rollouts leave schemas out of sync with history.
- Flyway/Liquibase run differing versions/flags across environments.
- RDS engines differ in default collations/behaviors.
- Multi-tenant DBs miss a rollout on one shard/schema.

### 36.1. Drift Detection

- Compare schema metadata: columns, types, nullability, indexes, constraints, charsets/collations.
- Compare migration history versions and checksums.
- Compare DB engine/versions and approved server configs.
- Inspect views, functions, triggers, and roles.
- Flag changes lacking tickets or audit trails.
- Diff live schemas against the repo’s expected schema contract.

Never “sync” drift by dropping/recreating live tables; inventory existing data and dependencies first.

## 37. Migration Security and Least Privilege

Principles:

1. Spring Boot **runtime identity** holds minimal DML only—zero DDL/admin.
2. **Migration identity** holds scoped DDL only on the target DB/schema, ideally short-lived where supported.
3. **Approvers** differ from **executors**.
4. Scope DMS/RDS/RAM permissions by environment and owner.
5. Never embed DB passwords or AccessKeys in SQL migrations, Docker images, Git, or logs.
6. Treat `GRANT`/`REVOKE` edits as a distinct security-reviewed risk tier.
7. Align DMS audits, RDS logs, and ActionTrail with real feature retention and access controls.
8. Encrypt backups/PITR and restrict restore to authorized identities.
9. Mask staging clones; never copy raw production PII to labs without approval.
10. Route SQL execution over private VPC paths, TLS, and controlled network policies.
11. Never let migration jobs fetch and execute arbitrary SQL/scripts from untrusted URLs.
12. SQL review never replaces prepared statements—prevent SQL injection at the API layer.

### 37.1. Never Abuse SQL Comments for Sensitive Data

SQL artifacts travel across CI logs, DMS reviews, audits, and Git. Never write customer accounts, access tokens, DB credentials, passworded connection strings, or PII inside SQL comments “as examples.”

## 38. Migrating Data Between RDS Instances vs. Schema Migration

**Schema migration** evolves structures inside an existing system. **Database/data migration** relocates data from on-premises/ECS/old RDS to a new RDS via DTS, dump/restore, dual-write, or CDC.

In data migration:

- You manage source/target endpoints and replication tasks.
- Source and target schemas require compatibility checks and versioning.
- Cutover involves write freezes, catch-up lag, consistency verification, and endpoint switches.
- DTS supports different tasks and DDL propagation across engines/versions/topologies.
- Altering schemas while DTS replicates risks drift or task crashes.
- Cutover rollback grows harder once the target accepts live writes.

**Never confuse DMS (Data Management) with DTS (Data Transmission Service).** A system may use both, yet each has distinct roles and limits to verify.

### 38.1. Database Cutover Illustration

```text
Source RDS → DTS/CDC → Target RDS
    |                    |
 old app traffic      data catch-up / validation
    ↓                    ↓
 stop old writers → verify lag → switch app endpoint → observe
    ↓
rollback decision depends on where new writes occurred
```

Never promise easy reverse cutover after target writes occurred unless reverse replication or reconciliation was engineered beforehand.

## 39. Performance, Replicas, and Cost Impact

Schema migrations are never “free SQL”:

| Item | Why Load / Cost Occurs |
| --- | --- |
| RDS CPU/IOPS | Table/index scans, rebuilds, and backfills |
| Disk headroom | Shadow tables, temp files, indexes |
| Binlog/WAL | DDL/data mutations and replication logs |
| Read replicas | Replay load, replica lag, read latency |
| DTS/CDC | Capturing/syncing rows and DDL events |
| Application | Connection retries/timeouts and lost throughput |
| ETL/BI | Pipeline failures/reruns from schema mismatch |
| Clones/staging | Production-scale rehearsal instances |
| Backup/restore | Snapshots, retention, restore drills |
| CloudMonitor/SLS/ARMS | Log/metric/trace retention |
| Human incident cost | On-call time, downtime, business loss |

Unit prices depend on RDS/edition/Region, tools, volume, and billing models—never assume unverified flat costs.

### 39.1. Backfill Resource Estimate Example

Suppose a table holds **20 million rows**, max batch size is **5,000 rows**, and measured sustainable speed is **4 batches/minute**:

```text
Number of batches = 20,000,000 / 5,000 = 4,000
Baseline elapsed  = 4,000 / 4 = 1,000 minutes
                  ≈ 16 hours 40 minutes
```

This assumes uniform throughput; real execution faces OLTP contention, retries, I/O skew, index updates, replica lag, maintenance windows, and verification time. Claiming 20 million rows “finishes in minutes” without measuring is dangerous.

### 39.2. Is Temporary Scaling Worth It?

Temporarily scaling RDS storage/compute/IOPS can help if service rules, budgets, and windows allow. However, scaling can trigger restarts/failovers and cannot cure metadata locks held by long transactions. Diagnose the actual bottleneck before spending.

## 40. Lab 1 — Reviewing SQL Changes via Checklist/Ticket

**Environment:** authorized staging/lab account, never production or customer data. If your DMS edition lacks full ticket workflows, simulate tickets/approvals via review docs while **never claiming live DMS verification**.

### 40.1. Prompt

Three proposals:

```sql
-- Change A: expand
ALTER TABLE lab_orders
ADD COLUMN buyer_name VARCHAR(200) NULL;

-- Change B: risky
ALTER TABLE lab_orders
DROP COLUMN customer_name;

-- Change C: bad DML, dangerous without constraint
DELETE FROM lab_orders;
```

### 40.2. Requirements

1. Classify DDL/DML and risk levels.
2. For Change A, check DB engine, size, online DDL support, and old-app compatibility.
3. For Change B, verify consumer inventory, backfill, verification, and cutover completion.
4. For Change C, **do not execute**; explain the missing scope and how real archival/deletion should be designed if business-justified.
5. Draft a change request with SQL hash, rollback plan, and DBA/Data Owner approvals.
6. If authorized on live DMS SQL Review, submit via supported flows and record exact rules/responses without fabricating output.
7. Distinguish static review results from staging runtime testing.

### 40.3. Pass Criteria

Learners reject syntactically valid SQL that violates stop/rollback/scope policies.

## 41. Lab 2 — Flyway or Liquibase on a Lab Database

**Objective:** establish reproducible migration history free of ad-hoc manual commands.

### 41.1. Setup

Create a fresh test MySQL database containing zero real data, scoped strictly to lab privileges. Use **one** framework (Flyway or Liquibase) per project choice.

First migration creates the table:

```sql
-- V001__create_lab_orders.sql (MySQL lab)
CREATE TABLE lab_orders (
    id BIGINT PRIMARY KEY,
    customer_name VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at_utc DATETIME(6) NOT NULL
) CHARACTER SET utf8mb4;
```

Seed synthetic rows and add a second migration:

```sql
-- V002__add_buyer_name_nullable.sql
ALTER TABLE lab_orders
ADD COLUMN buyer_name VARCHAR(200) NULL;
```

### 41.2. Verification

- First run creates the table and history table.
- Second run skips already-applied migrations cleanly.
- Verify column metadata and JPA `validate`.
- Edit `V001` post-execution → observe version checksum mismatch failure.
- Never run `repair` lazily to “fix the lab”; revert `V001` to remain immutable and create a new version.
- Log artifact checksums in the DMS/change ticket if integrated.
- Clean up lab schemas/resources post-test.

## 42. Lab 3 — Zero-Disruption Expand–Backfill–Contract

Build two mock app versions:

- App N: reads/writes `customer_name` only.
- App N+1: reads with fallback, dual-writes `customer_name` and `buyer_name`.

### 42.1. Scenario

1. Seed a lab table with 10,000 synthetic rows.
2. Apply `ADD buyer_name NULL`.
3. Run App N and N+1 simultaneously; confirm both succeed.
4. Backfill via batches and checkpoints (no unbatched hot full-table `UPDATE`).
5. Simulate App N updating a row after its batch ran; detect the mismatch.
6. Design old-only writer retirement or valid reconciliation.
7. Once data converges, flip the read-new feature flag.
8. Test rolling back the app to dual-compatible mode without dropping the new column.
9. Simulate Contract **in the lab only** after retiring old apps.
10. Document when rolling back to old-only App N becomes unsupported.

### 42.2. Evidence

| Phase | Verification |
| --- | --- |
| Expand | App N sees zero column errors |
| Dual mode | App N+1 writes both columns cleanly |
| Backfill | Zero lost updates; checkpoint retries valid |
| Cutover | Reading new column returns accurate results |
| Contract | Zero old consumers remain |
| Rollback | Code rolls back inside compatibility window |
| Observability | No abnormal 5xx, p95, or lock-wait spikes |

## 43. Lab 4 — Lock Detection and Online DDL Evaluation

**Never test lock contention on production RDS.** Use a MySQL/PostgreSQL sandbox or authorized test RDS with synthetic transactions/data.

### 43.1. MySQL

1. Create `lab_orders` large enough to measure timing on your instance.
2. Open one transaction holding a relevant lock under an approved test script.
3. Run DDL from a second connection and observe `metadata lock wait` if triggered.
4. Inspect causes via authorized read-only queries/metrics.
5. Abort test and clean up transactions per lab procedure.
6. Check actual `INSTANT`/`INPLACE` support on your exact engine version; record Unsupported if unavailable.
7. Assess SQL timeout, API latency, and replication impact.

### 43.2. PostgreSQL

1. Create a lab table with synthetic data.
2. Compare `CREATE INDEX` vs. `CREATE INDEX CONCURRENTLY` in the lab and measure load.
3. Verify the non-transactional block requirement.
4. Inspect `pg_stat_activity`/locks with authorized read-only access.
5. On forced failure, inspect invalid indexes and clean up per PostgreSQL docs.
6. Never extrapolate lab timings into zero-downtime production promises.

## 44. Lab 5 — Incident Drill and Safe Recovery

Hypothetical scenario: an approved migration hits prolonged metadata locks, p95 climbs, and Spring Boot requests time out.

**Steps:**

1. Log change ticket/run ID, engine, and approved SQL hash.
2. Determine whether SQL is waiting on locks or executing heavy I/O rebuilds.
3. Inspect 5xx rates, connection pools, replica lag, and on-call ownership.
4. Track pre-defined abort thresholds.
5. Walk through proceed/abort/escalate calls on paper or in lab.
6. Post-stop, read live schema metadata and compare against migration history.
7. If the new column exists yet the tool reported failure, describe handling the ambiguous outcome.
8. Choose app feature-flag rollback vs. corrective migration, explaining why blind DB restores are unsafe.
9. Draft a postmortem, action items, and SQL review/checklist updates.
10. Record full cost impact (RDS load, retries, operator hours), not just DDL duration.

## 45. Acceptance Matrix

| Item | Success Criterion |
| --- | --- |
| Proposal | Clear business intent, owner, target DB |
| SQL review | Rules/results match real engine and edition |
| Approval | Reviewer/DBA/Data Owner sign-offs and ticket complete |
| Artifact integrity | SQL checksum matches approved artifact |
| Preflight | Backups, schema, engine, locks, load, replicas verified |
| Compatibility | Old/new apps tested on expanded schema |
| Execution ownership | Single designated runner, zero duplicate execution |
| Migration history | Reproducible status and checksums |
| Backfill | Checkpointed, batched, idempotent, zero lost updates |
| Data correctness | Counts, consistency, and business reconciliation pass |
| Index/DDL | Locks/time/IO within guardrails |
| Observability | 5xx, p95, DB locks, CDC/replica lag monitored |
| Rollback | Actionable plan for each phase |
| Security | Least-privilege RAM/DB migration roles |
| Cost | Compute/IO/storage/backup/ops impacts estimated |
| Audit | Before/after schemas, approvals, execution logs archived |
| Cleanup | Zero leftover test resources or credentials |

## 46. Production Checklist

- [ ] Schema owner and change ticket exist for every production DDL.
- [ ] SQL artifact has Git commit and checksum matching reviewer approval.
- [ ] DMS edition/Region/engine workflow verified—never guessed APIs/menus.
- [ ] Change classified low/medium/high by data-loss/lock/consumer impact.
- [ ] Code review, static SQL review, and staging tests PASSED.
- [ ] Developer, DBA, Data Owner, executor, and auditor roles separated.
- [ ] App runtime accounts hold zero unneeded DDL privileges.
- [ ] Target account/Region/RDS instance/database verified.
- [ ] Engine/version/DDL algorithms checked for exact operations.
- [ ] RDS backups/PITR/restore drills evidenced.
- [ ] Schemas, indexes, constraints, views, and triggers inventoried.
- [ ] Code consumers, CDC/DTS, and ETL/BI dependencies inventoried.
- [ ] Compatibility matrix covers App N/N+1/N+2 across schema states.
- [ ] Rename/drop/type changes follow expand–backfill–contract.
- [ ] Backfills use checkpoints, idempotency, rate limits, and monitoring.
- [ ] Duplicates/NULLs/collation collisions scanned before adding constraints.
- [ ] Metadata locks and long transactions checked pre-window.
- [ ] RDS CPU/IOPS/free storage/connection budgets have headroom.
- [ ] Clear abort thresholds defined for p95/5xx/locks/replica lag/disk.
- [ ] Never run two migration executors concurrently on the same schema.
- [ ] CI/Flyway/Liquibase and DMS execution ownership never conflict.
- [ ] Application, RDS, and DTS/ETL/downstream monitoring active.
- [ ] UTC timestamps, ticket IDs, SQL hashes, and execution results audited.
- [ ] Zero ad-hoc destructive SQL lacking approvals and bounds.
- [ ] Rollback plans never rely on `ROLLBACK` for MySQL DDL.
- [ ] PostgreSQL concurrent indexes use proper non-transactional config.
- [ ] App rollback compatibility tested before Contract phase.
- [ ] Costs budgeted for clones, index rebuilds, backfills, replication, and logs.
- [ ] Recovery plan ready for migration history drift / ambiguous outcomes.
- [ ] Schema drift across dev/staging/prod audited periodically.
- [ ] Owners/consumers notified prior to cutover and deprecation.
- [ ] Postflight checks cover schema + data + API + CDC/BI.
- [ ] Incident runbooks, on-call, and rollback/corrective plans ready.
- [ ] Lab resources cleaned up without touching unrelated files/states.

## 47. Review Questions

1. How do SQL review, approval, and migration execution differ?
2. How does DMS differ from RDS and DTS?
3. Why can syntactically valid SQL still be unsafe on a hundred-million-row table?
4. What does separation of duties mean in database changes?
5. What fields must a change ticket attach to verify artifact provenance?
6. Why must the SQL checksum match across PR, ticket, and executor?
7. How does static SQL review differ from runtime preflight?
8. Name impacts DDL can inflict on RDS read replicas and CDC.
9. What rollback risk does MySQL DDL implicit commit create?
10. Does atomic DDL mean you can `ROLLBACK` an `ALTER TABLE`?
11. How can metadata locks stall API traffic even while DDL is merely waiting?
12. How do `ALGORITHM=INSTANT`, `INPLACE`, and `COPY` differ conceptually?
13. Why does `LOCK=NONE` not equal a zero-downtime SLA?
14. When should external online schema change tools be considered, and what are their risks?
15. Can PostgreSQL `CREATE INDEX CONCURRENTLY` run inside a transaction block?
16. What state can a failed concurrent index migration leave behind?
17. Which problem does expand–backfill–contract solve?
18. Why can old-only app writes make the new column stale after backfill?
19. What benefits does primary-key batching give, and what edge condition remains?
20. When should you roll back a feature flag instead of rolling back DDL?
21. Why can enforcing `NOT NULL` before backfill fail?
22. How do collations affect `UNIQUE` constraints and data migrations?
23. Why can converting `DATETIME` to `TIMESTAMP` shift timestamps erroneously?
24. Why does migration history success not prove the app is healthy?
25. How do you detect drift between live schemas and migration history?
26. What is an ambiguous outcome after a network timeout on `ALTER TABLE`?
27. Why should you never manually edit Flyway’s history table to “fix” schema drift?
28. Why does having backups not automatically guarantee meeting RTO?
29. When can PITR lose legitimate recent transactions?
30. Should live runtime application accounts hold production DDL rights?
31. Which costs do DDL/index migrations incur beyond execution time?
32. When must a 20-million-row backfill be throttled?
33. Why is DTS data migration/cutover not the same as schema migration?
34. What defines migration stop conditions, and who owns them?
35. Why inspect ETL/BI pipelines post-schema change even when APIs look healthy?
36. When is it genuinely safe to drop an old column?
37. Which emergency change rules must never be skipped?
38. Why isn’t rolling back to App N always feasible after Contract?
39. What evidence proves a schema change is fully complete?
40. How do you coordinate DMS tickets and CI Flyway without double-running SQL?

## 48. Capstone Design Project

**Context:** a Spring Boot `order-service` on Alibaba Cloud SAE/ACK/ECS uses RDS MySQL with 20 million orders, read replicas, and DTS/ETL feeding BI. The team wants to rename `customer_name` → `buyer_name` and add a new query index without disrupting transactional APIs.

**Requirements:**

1. Define the data contract/schema ownership and dependency map (API, RDS, DTS, DataWorks/BI).
2. Draft the DMS/change ticket: SQL hash, business owner, DBA, risk tier, window, stop conditions.
3. Write the Expand-phase Flyway or Liquibase migration with tests.
4. Draw the App N/N+1/N+2 compatibility matrix.
5. Design dual-write, read-fallback, and feature-flag toggles.
6. Write the batched backfill plan with checkpoints, retries, and reconciliation.
7. Demonstrate handling old-only writers without lost updates.
8. Evaluate locks, IO, storage, replica lag, and online DDL support for your engine version.
9. Detail safe cutover and old-column deprecation steps.
10. Write queries verifying data consistency and uniqueness/collations.
11. Model DMS approval vs. CI execution without double-execution.
12. Design abort/rollback prioritizing app rollback over destructive DDL.
13. Design backup/PITR restore drills with RPO/RTO analysis.
14. Specify metrics, alert routing, auditing, and incident runbooks.
15. Estimate resource-time, write amplification, backup/clone overhead, and DB cost.
16. State exact final gates required before executing `DROP COLUMN customer_name`.

**Pass criteria:** every change carries approval and reproducible SQL artifacts; old and new apps run cleanly on the expanded schema; backfill is bounded and verified; execution privileges stay minimal; cutover has a recovery path; and data integrity, latency, and downstream systems are all protected.

## 49. Official Reference Documentation

Before applying practices in Alibaba Cloud production, verify current documentation for your exact **service, engine/version, edition, Region, and date**:

- **Alibaba Cloud Data Management (DMS):** DB instance management, SQL review/SQL audit, schema design/data change approvals, execution workflows, security rules, and auditing by edition.
- **Alibaba Cloud ApsaraDB RDS for MySQL:** supported engine versions, online DDL, backup/PITR, HA/failover, read replicas, performance/lock monitoring.
- **Alibaba Cloud RDS for PostgreSQL:** DDL/locks, concurrent indexes, backups, replicas, configs, and auditing.
- **Alibaba Cloud Data Transmission Service (DTS):** CDC/DDL propagation support, schema evolution, and cutover data migrations.
- **Alibaba Cloud CloudMonitor / Simple Log Service / ARMS / ActionTrail:** metrics, application traces, auditing, and alerting.
- **Alibaba Cloud RAM/VPC/KMS:** least privilege, private connectivity, secrets, and encryption.
- **MySQL Reference Manual:** implicit commit, InnoDB online DDL, metadata locking, index and constraint handling.
- **PostgreSQL Documentation:** explicit locking, `ALTER TABLE`, `CREATE INDEX CONCURRENTLY`, `pg_stat_activity`, and `pg_locks`.
- **Flyway Documentation:** migrations, schema history, checksums, transactions, and version-specific repair/validate semantics.
- **Liquibase Documentation:** changelogs, changesets, preconditions, rollbacks, and lock mechanisms.
- **Spring Boot / Spring Data JPA / Hibernate:** deployment compatibility, migration integration, entity mappings, and transaction boundaries.
- **Operational SRE practices:** change management, error budgets, incident response, backup/restore drills, and monitoring.

**Final principle:** **Runnable SQL is not proof of a safe change.** A production schema migration is complete only when reviewed/approved SQL executes from the exact artifact; data, apps, and downstream consumers stay accurate; and locks, performance, backups, and recovery paths are verified. On Alibaba Cloud, DMS governs changes per edition, RDS executes DDL, and engineering teams own compatibility, business correctness, and controlled operations.
