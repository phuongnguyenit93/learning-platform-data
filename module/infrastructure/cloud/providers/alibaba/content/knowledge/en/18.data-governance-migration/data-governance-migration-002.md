# Assessing Schema Compatibility Before Data Migration on Alibaba Cloud

## 1. Context: Copying Data Does Not Guarantee the Application Will Run Correctly

A learning platform running on **self-managed MySQL in ECS/on-premises** wants to migrate to **ApsaraDB RDS for MySQL**, **PolarDB for MySQL**, or **RDS for PostgreSQL** to reduce operational overhead and improve reliability. The engineering team already has a table-copy tool, yet during an initial test migration they immediately discover:

- `DATETIME`, `TIMESTAMP`, or timezone columns return different results.
- `VARCHAR` and collation changes alter comparison rules, turning previously distinct pairs of values into duplicates.
- Indexes exceed the destination's length limit; tables or keys fail to create.
- Data contains `NULL`s, out-of-range numbers, or text incompatible with the target encoding.
- Foreign keys, triggers, views, stored procedures, scheduled events, and accounts/grants fail to create or execute as before.
- The Spring Boot API executes a SQL query using a function or data type specific to the old engine, causing errors even though the table schema created cleanly.
- Incremental binlog/CDC synchronization misses a key prerequisite, or a destination trigger writes duplicate data.

A migration tool reporting **100% precheck** does not prove that all **schema semantics, data, and applications** are compatible. To lower risk, you must perform a **schema compatibility assessment** before copying real data.

This lesson belongs to the **Data Governance and Migration** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. The overall module covers deploying Alibaba Cloud applications across ECS/ACK/SAE using RAM/VPC/OSS/RDS/NoSQL, event integration, security, scaling, monitoring, and cost. In this context, schema assessment serves as the quality gate before migration and cutover.

### 1.1. Learning Outcomes

After this lesson, learners can:

1. Distinguish **schema, metadata, SQL compatibility, data compatibility, and application compatibility**.
2. Build a source/target inventory, select Go/No-Go criteria, and define acceptance criteria.
3. Detect differences in **engine version, charset/collation, case sensitivity, data types, constraints, indexes, partitions, triggers, routines, views, grants, and DDL**.
4. Assess pre-migration data quality, especially duplicate keys, nullability, datetimes, decimals, and text conversion.
5. Properly apply **DTS Migration Assessment/Precheck**, **DMS Schema Synchronization/Versioning**, and **ADAM** within supported scenarios.
6. Understand the **schema → full data → incremental CDC → verification → cutover** model, including its limitations.
7. Produce an issue/risk/remediation register and an auditable schema version baseline.
8. Practice inspecting source MySQL via metadata-reading SQL, generate verification scripts, and test migrating a small schema to RDS.
9. Test **Spring Boot/JPA/Flyway/Liquibase** SQL and prepare a safe rollback.
10. Establish guardrails for RAM, database privileges, VPC/TLS, backup/PITR, downtime, and cost.

## 2. From “Compatible Schema” to “Business-Correct Migration”

### 2.1. Compatibility Layer Breakdown

| Layer | What to Assess | Example |
| --- | --- | --- |
| **Connectivity** | Network, DNS, TLS, database credentials | DTS connects to target RDS successfully |
| **Database engine** | MySQL 5.7/8.0, PostgreSQL, Oracle dialect, edition | `AUTO_INCREMENT` syntax does not mean the same thing across all engines |
| **Schema object** | Tables, columns, constraints, indexes, views, routines, triggers, sequences, events | `SHOW CREATE TABLE` does not execute verbatim on PostgreSQL |
| **Data semantics** | NULL, collation, timezone, precision, binary/string, generated values | Decimal values lose precision due to wrong mapping |
| **SQL/API** | Queries, stored functions, pagination, ORM SQL generation | Driver/JPA dialect alters SQL untested in production |
| **Consistency/CDC** | Source logs, PK/unique keys, DDL replication, ordering, conflicts | Table lacking a PK makes UPDATE sync unreliable |
| **Operational** | Backup, permissions, HA, monitoring, SLO, cost | Cutover succeeds yet app fails to reconnect to endpoint |
| **Governance** | Sensitive data, audit, schema ownership, approval | Source holds PII; assessment report leaks student names |

### 2.2. DTS, DMS, and ADAM Do Different Jobs

| Tool | Primary Role | What Not to Infer |
| --- | --- | --- |
| **Data Transmission Service (DTS)** | Schema migration, full data migration, incremental migration/CDC, and verification per scenario | DTS fixes all SQL/objects automatically and validates app logic |
| **DTS Migration Assessment** | Evaluates certain schema compatibility items such as index length, stored procedures, and dependent tables when Schema Migration is enabled | Assessment results automatically fail precheck, or cover every compatibility aspect |
| **DTS Precheck** | Checks prerequisites to start a DTS task, permissions/connectivity/selected objects per task | Precheck PASS = accurate data, working app, zero unsupported objects |
| **Data Management (DMS)** | Schema design, versioning, compare/synchronize/repair for supported database types | Schema synchronization also migrates row data |
| **Advanced Database & Application Migration (ADAM)** | Profiles and evaluates Oracle→target plus SQL/object transformation within supported scope | ADAM supports all sources/targets and automatically resolves all PL/SQL logic |
| **Application tests** | Behavioral parity, transactions, reporting, ORM dialect, timezone/collation | Passing unit tests = zero production migration risk |

Per the **Configure a data migration task by using the new DTS console** guide updated **2026-10-12**, the **Enable Migration Assessment** option appears only when **Schema Migration** is enabled, extends precheck duration, and produces an **Assessment Result**; assessment findings **do not affect precheck pass/fail**. Organizations must therefore turn assessment findings into an **internal Go/No-Go gate**.

### 2.3. Control Phases

~~~mermaid
flowchart TD
    REQ["Business RTO/RPO + target engine"] --> INV["Inventory source/target metadata and SQL"]
    INV --> ASSESS["Schema + SQL + data compatibility assessment"]
    ASSESS --> RISK{"Critical blockers?"}
    RISK -->|"Yes"| FIX["Remediate DDL/data/app; test again"]
    FIX --> ASSESS
    RISK -->|"No"| STAGE["Create target schema in isolated staging"]
    STAGE --> TEST["Dry run full data/CDC + verification"]
    TEST --> GO{"Acceptance criteria met?"}
    GO -->|"No"| FIX
    GO -->|"Yes"| CUT["Approved cutover window"]
    CUT --> MON["Post-cutover validation + monitoring"]
    MON --> RETIRE["Retire old path only after rollback window"]
~~~

### 2.4. Source of Truth Must Be Explicit

Before migrating, document:

- The **source-of-truth database** at each phase.
- Does the **destination** initially hold data? If so, why?
- The **single-writer** enforcement during cutover; whether dual-write exists or not.
- Whether **CDC** can keep up; how schema/DDL changes during sync are handled.
- Whether rollback requires reverse CDC or **new writes reconciliation**.
- Whether external systems (OSS objects, event bus, search indexes) depend on the DB schema.

While migration is running, **never write business data directly into the destination** unless explicitly designed and allowed by the DTS scenario: edits may be overwritten or cause conflicts.

## 3. Discovery and Scoping the Migration

### 3.1. Creating a Migration Manifest

Inventory at minimum:

| Field | Example | Purpose |
| --- | --- | --- |
| Source engine/version | Self-managed MySQL 5.7.x on ECS | Understand syntax, data types, DDL, binlog |
| Target engine/version | RDS MySQL 8.0 | Check upgrade compatibility |
| Source region/network | On-premises via VPN/CEN | Connectivity, RTT, bandwidth |
| Target region/VPC | Dedicated `learning-prod` VPC | Data residency/latency |
| Source schemas | `learning`, `reporting` | Object selection and scope |
| Objects | 120 tables, 12 views, 8 triggers | Estimate effort |
| Data size | 400 GiB + binlogs | Forecast migration runtime |
| Read/write rate | Peak QPS/TPS and binlog GB/h | DTS capacity/CDC lag |
| Largest tables | `submission`, `attendance`, `event_log` | Batching/verification |
| Database accounts | Source read/replication, target DDL/DML | Least privilege |
| Applications | Spring Boot, Java batch, BI dashboard | SQL compatibility and cutover |
| Data classification | PII, grades, payment references | Encryption, masking, retention |
| Constraints | RPO/RTO, max downtime, SLA | Choose full vs. incremental |
| Business owner | Product/DBA/SRE/Security | Decision authority |

**Do not record passwords or AccessKeys in the manifest**; reference secret names or an approved vault only.

### 3.2. Choosing the Migration Path Before Assessing

| Source → Target | Primary Compatibility Focus | Approach |
| --- | --- | --- |
| MySQL 5.7 → RDS MySQL 8.0 | MySQL version upgrade, collations, reserved words, SQL mode, indexes | DTS schema/data + application regression |
| MySQL → PolarDB for MySQL | Engine compatibility, edition/SQL semantics, proxy behavior | DTS + SQL/index/parameter checks |
| Self-managed PostgreSQL → RDS PostgreSQL | Extensions, roles, collations, sequences, functions | DTS per supported scenario + PG-native tests |
| Oracle → PolarDB for PostgreSQL (Oracle-compatible) | PL/SQL/packages, types, sequences, synonyms, procedural logic | ADAM assessment/transformation + DTS data transfer |
| MySQL → PostgreSQL | `AUTO_INCREMENT`, `TINYINT`, enum/JSON, quote style, functions | Heterogeneous conversion plan, SQL tests |
| MySQL → MongoDB/NoSQL | Document/partition model, denormalization, query semantics | Data modeling project, not mere DDL translation |

DTS support for source/destination, engine versions, and migration types must be checked in **Migration scenarios** at the current date. A pair supported for **full data** is not guaranteed to support **schema, incremental DDL, or verification** equally.

### 3.3. Inventory All Object Types, Not Just Tables

Frequently missed groups:

- Databases/schemas, tables, columns, primary/unique/check/foreign keys.
- Secondary/fulltext/spatial/functional indexes, partitions.
- Views, materialized views (engine-specific), triggers.
- Stored procedures, functions, packages, custom functions.
- Sequences, identity/auto-increment, event scheduler, scheduled jobs.
- Database roles/users/grants, DEFINER/security invoker.
- Character sets, collations, timezone, SQL modes, server parameters.
- Extensions/plugins, UDFs, custom data types, tablespaces.
- ORM-generated DDL, Flyway/Liquibase changelogs.
- Binlog/WAL/CDC settings, retention, replicas, backups.

**Selecting only tables/columns in DTS** can omit **views, triggers, and stored procedures** per documentation. Completeness must be verified against the **object inventory**, not merely table counts.

## 4. Standardizing Source and Target Metadata

### 4.1. Gathering MySQL Engine/Version and Settings

Run on a **test database or a source with read-only privileges**, never using the root account:

~~~sql
-- MySQL source/target inventory; modifies no data.
SELECT VERSION() AS mysql_version;

SHOW VARIABLES LIKE 'version_comment';
SHOW VARIABLES LIKE 'character_set_server';
SHOW VARIABLES LIKE 'collation_server';
SHOW VARIABLES LIKE 'lower_case_table_names';
SHOW VARIABLES LIKE 'sql_mode';
SHOW VARIABLES LIKE 'time_zone';
SHOW VARIABLES LIKE 'system_time_zone';
SHOW VARIABLES LIKE 'default_storage_engine';
SHOW VARIABLES LIKE 'binlog_format';
SHOW VARIABLES LIKE 'binlog_row_image';
~~~

When the source is self-managed MySQL and the target is managed RDS, certain server variables **cannot be modified**; the inventory surfaces gaps rather than suggesting you force restricted parameters.

### 4.2. Gathering Table Metadata

~~~sql
-- Replace schema name with the approved one.
SELECT TABLE_SCHEMA,
       TABLE_NAME,
       ENGINE,
       TABLE_COLLATION,
       TABLE_ROWS,
       DATA_LENGTH,
       INDEX_LENGTH
FROM information_schema.TABLES
WHERE TABLE_SCHEMA = 'learning_lab'
  AND TABLE_TYPE = 'BASE TABLE'
ORDER BY TABLE_NAME;

SELECT TABLE_NAME, COLUMN_NAME, ORDINAL_POSITION,
       DATA_TYPE, COLUMN_TYPE, IS_NULLABLE,
       COLUMN_DEFAULT, EXTRA, CHARACTER_SET_NAME,
       COLLATION_NAME, GENERATION_EXPRESSION
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = 'learning_lab'
ORDER BY TABLE_NAME, ORDINAL_POSITION;
~~~

InnoDB `TABLE_ROWS` is typically an **estimate**—do not treat it as an exact row count. Metadata sizes may also lag slightly; use them for rough sizing and selecting tables for deeper profiling.

### 4.3. Related Objects

~~~sql
-- Index composition and collation prefix lengths.
SELECT TABLE_NAME, INDEX_NAME, NON_UNIQUE,
       SEQ_IN_INDEX, COLUMN_NAME, SUB_PART, INDEX_TYPE
FROM information_schema.STATISTICS
WHERE TABLE_SCHEMA = 'learning_lab'
ORDER BY TABLE_NAME, INDEX_NAME, SEQ_IN_INDEX;

-- Constraints and reference keys.
SELECT CONSTRAINT_NAME, TABLE_NAME, CONSTRAINT_TYPE
FROM information_schema.TABLE_CONSTRAINTS
WHERE CONSTRAINT_SCHEMA = 'learning_lab';

SELECT TABLE_NAME, COLUMN_NAME, CONSTRAINT_NAME,
       REFERENCED_TABLE_NAME, REFERENCED_COLUMN_NAME,
       ORDINAL_POSITION
FROM information_schema.KEY_COLUMN_USAGE
WHERE TABLE_SCHEMA = 'learning_lab'
ORDER BY TABLE_NAME, CONSTRAINT_NAME, ORDINAL_POSITION;

-- Routines/triggers/events; metadata SELECT privilege depends on user.
SELECT ROUTINE_NAME, ROUTINE_TYPE
FROM information_schema.ROUTINES
WHERE ROUTINE_SCHEMA = 'learning_lab';

SELECT TRIGGER_NAME, EVENT_OBJECT_TABLE, ACTION_TIMING,
       EVENT_MANIPULATION, DEFINER
FROM information_schema.TRIGGERS
WHERE TRIGGER_SCHEMA = 'learning_lab';

SELECT EVENT_NAME, STATUS, TIME_ZONE
FROM information_schema.EVENTS
WHERE EVENT_SCHEMA = 'learning_lab';
~~~

An empty query result **does not prove an object does not exist** if the account lacks metadata read permissions. Cross-check user privileges, object counts, and DBA-authorized inventory results.

### 4.4. Capturing Canonical DDL

~~~sql
SHOW CREATE DATABASE learning_lab;
SHOW CREATE TABLE learning_lab.course;
SHOW CREATE TABLE learning_lab.submission;
SHOW CREATE VIEW learning_lab.v_recent_submission;
~~~

`SHOW CREATE VIEW` runs only if the view exists and the user holds privileges. Stored routines/triggers/events use `SHOW CREATE PROCEDURE/FUNCTION/TRIGGER/EVENT` in MySQL. Normalize auto-generated names, tablespaces/DEFINERs, and engine options before diffing; raw text diffs can produce false positives due to DDL ordering or formatting differences.

### 4.5. PostgreSQL Equivalents

~~~sql
-- Run via psql or an authorized PostgreSQL client.
SELECT current_setting('server_version') AS server_version;
SHOW server_encoding;
SHOW lc_collate;
SHOW TimeZone;
SHOW standard_conforming_strings;

SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_schema = 'public'
  AND table_type = 'BASE TABLE'
ORDER BY table_name;

SELECT table_name, column_name, ordinal_position,
       data_type, is_nullable, column_default
FROM information_schema.columns
WHERE table_schema = 'public'
ORDER BY table_name, ordinal_position;
~~~

PostgreSQL metadata and DDL conventions differ from MySQL; `SHOW CREATE TABLE` **is not a standard PostgreSQL command**. Use `pg_dump --schema-only` or system catalogs/`psql \d` with proper privileges and compare normalized output.

## 5. Data Types: “Same Name” Does Not Imply Same Semantics

### 5.1. Data Type Verification Matrix

| Source | Target or Risk | Required Test |
| --- | --- | --- |
| MySQL `TINYINT(1)` | Often used as boolean; JDBC/JPA may map differently | true/false/NULL, schema constraints |
| MySQL `UNSIGNED BIGINT` | Signed PostgreSQL `BIGINT` cannot fit full range | Max unsigned value and overflow |
| `DECIMAL(p,s)` | Precision/scale may shift during mapping | Large amounts, fractional rounding |
| `FLOAT/DOUBLE` | Binary rounding error, different ordering/aggregation | Tolerance, NaN/Infinity if engine permits |
| `DATETIME` | Carries no timezone; driver parses by convention | DST, local time, historical values |
| `TIMESTAMP` | Engine/session timezone conversion | UTC round trip, boundary dates |
| `DATE` | Legacy MySQL zero dates may be invalid at target | `0000-00-00`, date range |
| `VARCHAR/TEXT` | Encoding/collation changes affect byte length/uniqueness | Vietnamese Unicode, emoji, accents |
| `BINARY/VARBINARY/BLOB` | Cannot convert to text without altering bytes | Before/after hex/hash digest |
| `JSON` | MySQL JSON vs. PostgreSQL json/jsonb vs. text | Duplicate keys, null, numbers, index/path ops |
| `ENUM/SET` | No 1-to-1 mapping in every engine | Allowed values, sorting, invalid values |
| Geometry/spatial | SRID/index/function support varies | Sample geometry + spatial queries |
| `AUTO_INCREMENT` / identity | Target sequence/identity & next value | Post-cutover inserts, concurrent generation |
| Generated columns | SQL expressions/determinism constraints differ | Values, DDL syntax, indexing |
| Default expressions | `CURRENT_TIMESTAMP`, functions, implicit defaults | Insert omitting column |
| Nullability | Engines/drivers treat NULL & empty strings differently | Null/empty/whitespace and uniqueness |

### 5.2. DECIMAL and Overflow Example

If the MySQL source defines:

~~~sql
CREATE TABLE invoice_demo (
  id BIGINT UNSIGNED NOT NULL PRIMARY KEY,
  total_amount DECIMAL(20,4) NOT NULL
);
~~~

When migrating to PostgreSQL, choose the target type after range analysis: signed `BIGINT` cannot hold values up to MySQL unsigned BIGINT’s **18,446,744,073,709,551,615**; PostgreSQL `BIGINT` maxes out at **9,223,372,036,854,775,807**. You may need `NUMERIC(20,0)` or a redesigned key, plus corresponding Java mapping/API updates.

Likewise, monetary fields must use `DECIMAL/NUMERIC` and `BigDecimal`; never convert them to `DOUBLE` for migration convenience.

### 5.3. CHAR/VARCHAR and Encoding

Moving from `latin1` or `utf8mb3` to `utf8mb4` can **increase byte/index lengths** and surface undecodable characters. Switching from a case-sensitive to a case-insensitive collation can cause `CourseA` and `coursea` to collide under a unique index. Changing accent sensitivity can similarly cause accented and unaccented strings to collide.

**Never run `ALTER ... CONVERT TO CHARACTER SET` on production as an experiment**: it can rebuild tables, acquire locks, alter bytes/comparison semantics, and is hard to roll back.

### 5.4. Cross-Engine JSON

MySQL `JSON_EXTRACT(...)` and PostgreSQL `jsonb_extract_path(...)` or `->` / `->>` operators do not share identical APIs. Differences also include:

- Duplicate JSON key handling and key ordering.
- SQL NULL vs. JSON `null`.
- Number precision/serialization.
- Generated/path indexes and query optimizers.
- JDBC JSON binding behavior.

Evaluate JSON across **schema + queries + application behavior**, not just table DDL.

## 6. Charset, Collation, Timezone, and Identifier Case

### 6.1. Collations Cause Subtle Failures

Two values considered distinct in the source can collide at the destination:

~~~text
Source (case-sensitive): user_code = 'ABC' and 'abc' are distinct.
Destination (case-insensitive): both values may compare equal.
Consequence: UNIQUE(user_code) may fail to build or fail on insert.
~~~

Inspect **actual column and target collations**—do not assume every MySQL 8.0 instance uses the same default collation.

For MySQL 5.7 → 8.0, `utf8mb4_0900_ai_ci` is a MySQL 8.0 collation; downgrading 8.0 → 5.7 cannot retain that collation directly. Vietnamese text, emojis, and combining Unicode characters require explicit regression tests.

### 6.2. Timezone and Boundary Values

Recording only the server timezone is insufficient. Compare:

- OS/system timezone and database session timezone.
- MySQL `TIMESTAMP` conversion vs. timezone-naive `DATETIME`.
- Java `Instant`, `OffsetDateTime`, `LocalDateTime`, and JDBC timezone settings.
- DST transitions if the business serves global users.
- Event scheduler/cron timezones and reporting query windows.

For instance, a submission at **2026-11-29 00:05 Vietnam time** equals **2026-11-28 17:05 UTC**. Treating `DATETIME` as UTC when the source stored local time shifts submission dates to the wrong day.

**Design recommendation:** store instants with explicit UTC semantics; store display timezones separately when needed. Migration must preserve historical meaning rather than forcing uncontrolled timezone shifts.

### 6.3. Object Names and Case Sensitivity

MySQL `lower_case_table_names` combined with filesystem/platform settings can cause:

~~~text
Source has tables: Course / course
Case-insensitive destination: names collide
~~~

Additionally, a Java SQL mapper might send `SELECT * FROM Course` while target DDL created `course`. **Do not arbitrarily alter `lower_case_table_names` on an already-initialized MySQL 8.0 instance**; choose the strategy when provisioning the target and test on the target engine.

DTS provides **Capitalization of Object Names in Destination Instance** and **Object Name Mapping** on supported scenarios. Record mappings in the manifest and test ORM naming strategies and JDBC metadata lookups post-migration.

### 6.4. Reserved Words, Identifier Quoting, and SQL Mode

For example, legacy MySQL might have unquoted columns named `rank`, `groups`, or `order`; an upgrade or another engine may treat those as keywords.

- List all identifiers and compare against source/target version reserved word lists.
- Test SQL with backticks for MySQL and double quotes for PostgreSQL; do not treat the two quoting styles as interchangeable.
- Compare `sql_mode` settings such as strict mode, `ONLY_FULL_GROUP_BY`, and zero-date handling.
- Check application queries: `GROUP BY`, implicit casts, string/number comparisons, and pagination semantics.

Do not set `SET sql_mode=''` in production to mask query errors without analyzing correctness consequences.

## 7. Keys, Constraints, and Indexes: Prerequisites for Both Migration and CDC

### 7.1. Primary Keys and Unique Keys

A table without a primary key (PK) may still receive a full copy, yet incremental UPDATE/DELETE, conflict detection, and row-level verification can be unreliable or slow depending on the DTS scenario.

Per **DTS Migration scenarios** updated **2026-09-22**, frequent UPDATE/DELETE operations on tables lacking PKs should be avoided. **Configure data verification** updated **2026-10-12** states DTS does not verify tables with **more than 10,000 rows lacking a PK/unique index**; incremental verification does not support tables missing both PK and unique constraints.

**Inventory PK-less tables** in MySQL:

~~~sql
SELECT t.TABLE_SCHEMA, t.TABLE_NAME
FROM information_schema.TABLES AS t
WHERE t.TABLE_SCHEMA = 'learning_lab'
  AND t.TABLE_TYPE = 'BASE TABLE'
  AND NOT EXISTS (
    SELECT 1
    FROM information_schema.TABLE_CONSTRAINTS AS c
    WHERE c.CONSTRAINT_SCHEMA = t.TABLE_SCHEMA
      AND c.TABLE_NAME = t.TABLE_NAME
      AND c.CONSTRAINT_TYPE = 'PRIMARY KEY'
  )
ORDER BY t.TABLE_NAME;
~~~

**Do not automatically add a PK solely to pass DTS**: the key must be unique across existing data while remaining compatible with Java logic and child foreign keys.

### 7.2. Checking for Duplicates Before Adding Unique Constraints

Suppose the source `student_account` table allows emails differing only by letter case:

~~~sql
-- Check on a lab copy; do not create indexes on production.
SELECT LOWER(TRIM(email)) AS normalized_email,
       COUNT(*) AS occurrence_count
FROM learning_lab.student_account
WHERE email IS NOT NULL
GROUP BY LOWER(TRIM(email))
HAVING COUNT(*) > 1
ORDER BY occurrence_count DESC;
~~~

The goal is finding values **at risk of colliding under a specific normalization rule**. This does not simulate every target Unicode collation exactly; verify using the **actual target engine/collation** and representative sample data.

Never “fix” by deleting duplicate rows yourself; the business owner must determine the valid row, reference repairs, and audit trail.

### 7.3. Index Length and Byte Limits

An index on `VARCHAR(255) utf8mb4` can consume up to 4 bytes per character, compounded in multi-column keys. Index size limits depend on **InnoDB row format, page size, engine version, and target configuration**; 3072 bytes is common in modern setups but **not universal across all versions**.

Example:

~~~sql
-- Structural concept; must be created on target lab to confirm actual limit.
CREATE TABLE example_index (
  id BIGINT PRIMARY KEY,
  external_ref VARCHAR(1000) CHARACTER SET utf8mb4 NOT NULL,
  INDEX idx_external_ref (external_ref(191))
) ENGINE=InnoDB;
~~~

A prefix index `external_ref(191)` shrinks index length, but **does not enforce full-column uniqueness** because it compares only the prefix. Do not replace a full-column UNIQUE constraint with a prefix UNIQUE without analyzing collisions and query patterns.

When hitting target index length limits, options include:

- Adjusting key length after measuring actual max lengths.
- Using a generated hash column for lookups while preserving full-value collision checks.
- Adopting a shorter/opaque ID representation.
- Adjusting encoding or index design if business rules permit.
- Building the table/index on a target test instance and comparing query plans.

### 7.4. Foreign Keys and Dependency Ordering

A migration can fail if a child table is created or loaded before its parent. Creating an FK validates existing rows and acquires DDL locks. Build a **dependency graph**:

~~~mermaid
flowchart LR
    COURSE["course"] --> ASSIGN["assignment"]
    STUDENT["student"] --> SUBMIT["submission"]
    ASSIGN --> SUBMIT
    SUBMIT --> GRADE["grade_audit"]
    STUDENT --> GRADE
~~~

Evaluate:

- Whether referenced FK tables/columns exist at the target.
- Compatibility of data types, signedness, charset/collation, and lengths.
- Whether `ON DELETE CASCADE`, `RESTRICT`, and update behaviors match.
- Whether orphan rows exist on the source even when DDL omits FKs.
- Whether FK cycles/self-references, application transaction ordering, or bulk load impacts exist.

Check for orphan sample data:

~~~sql
-- Lab only; on large tables inspect indexes and EXPLAIN first.
SELECT s.student_id, COUNT(*) AS missing_parent_refs
FROM learning_lab.submission AS s
LEFT JOIN learning_lab.student AS st
  ON st.id = s.student_id
WHERE st.id IS NULL
GROUP BY s.student_id
ORDER BY missing_parent_refs DESC
LIMIT 50;
~~~

Do not arbitrarily toggle `foreign_key_checks` to bypass errors and declare success: you could migrate orphaned records and break app logic. If bulk loading defers FK creation, include a quantified **validate/recreate constraints** step.

### 7.5. CHECK, DEFAULT, and Generated Columns

MySQL 5.7 and MySQL 8.0 differ in `CHECK` constraint enforcement; PostgreSQL has its own semantics. If the target begins enforcing a `CHECK` previously ignored by the source, INSERTs/UPDATEs may fail.

- Test `CHECK(score BETWEEN 0 AND 100)` against the target and historical data.
- Test default values when INSERTs omit columns.
- Generated columns: SQL expressions, deterministic functions, stored vs. virtual behavior.
- Nullable unique keys: NULL handling can differ across engines/verification tools.
- Foreign keys/constraints can trigger DDL failures after automated schema conversion.

**Successful DDL creation does not guarantee historical data satisfies constraints**; profile data first.

### 7.6. Partitioned Tables and Query Compatibility

A monthly partitioned table may:

- Use different partitioning syntax/engines.
- Impose restrictions requiring unique indexes to include the partition key.
- Shift rows across partitions under date/timezone changes.
- Cause query-plan regressions if the target fails to prune partitions identically.
- Require updated retention jobs/partition maintenance.

Inspect partition metadata:

~~~sql
SELECT TABLE_NAME, PARTITION_NAME,
       PARTITION_METHOD, PARTITION_EXPRESSION,
       PARTITION_DESCRIPTION
FROM information_schema.PARTITIONS
WHERE TABLE_SCHEMA = 'learning_lab'
  AND PARTITION_NAME IS NOT NULL
ORDER BY TABLE_NAME, PARTITION_ORDINAL_POSITION;
~~~

Do not assume DTS creates all partitions in the target dialect or replicates every `ALTER TABLE PARTITION` in CDC; check supported DDL per **migration scenario**.

## 8. Non-Table Objects: Views, Triggers, Routines, Events, and Privileges

### 8.1. Why Are These Objects Easily Overlooked?

DTS supports schema migration for **a scenario-dependent set of objects**; selecting only tables/columns can omit views/triggers/routines from Selected Objects. Checking only that tables appeared could leave you missing grading checks, auditing, or email triggers implemented inside triggers or event schedulers.

| Object | Source Check | Destination Risk |
| --- | --- | --- |
| View | View DDL, dependencies, DEFINER | Missing table, dialect functions, privileges |
| Trigger | Timing/event, source grants, side effects | Duplicate writes during incremental replay |
| Procedure/function | SQL/PL dialect, cursors, exception handlers | Unsupported syntax/runtime behavior |
| Event scheduler | Frequency, timezone, enabled flag | Job runs twice or fails to run |
| Account/grant | Roles, DEFINER, access scopes | Migration account lacks privileges; security drift |
| Sequence/identity | Current value, next ID | Duplicate IDs post-cutover |
| Extension/UDF | Binary/runtime, superuser requirements | Managed RDS restricts arbitrary extensions |
| Materialized view | Refresh jobs/indexing | Missing or engine-specific differences |

### 8.2. Triggers Are a Data Risk, Not Just DDL

The **Configure trigger synchronization or migration** guide updated **2026-08-21** warns that if a trigger fires at the destination during DTS full/incremental replication, **a single source change can produce side effects twice**.

~~~mermaid
sequenceDiagram
    participant APP as Source App
    participant SRC as Source MySQL
    participant DTS as Alibaba Cloud DTS
    participant DST as Target RDS
    APP->>SRC: INSERT submission
    SRC->>SRC: Trigger writes grade_audit
    SRC-->>DTS: Replicated row events
    DTS->>DST: Apply submission row
    Note over DST: Target trigger may fire here
    DST->>DST: Trigger writes duplicate audit row
    DTS->>DST: Apply source grade_audit row
    Note over DST: Conflict / duplicate / data divergence
~~~

**Handling depends on target engine and DTS scenario**:

- Inventory source triggers, dependencies, and side effects.
- Check `Method to Migrate Triggers in Source Database`.
- Some MySQL/MariaDB scenarios offer **Automatically Migrate**, where DTS adds conditions so target triggers **do not fire by default** during replication.
- Other engines call for **Manual Migration**, enabling triggers after cutover once data apply stops and testing finishes.
- Do not create triggers early on the destination merely for “schema completeness” if double execution is possible.

Per the DTS FAQ, lacking metadata read privileges such as `EVENT` or `SELECT` on `information_schema.TRIGGERS` can prevent triggers from migrating. Verify account privileges within approved scope and verify the trigger list on the target.

### 8.3. DEFINER/SECURITY INVOKER

A MySQL view/procedure/trigger may specify `DEFINER='root'@'%'`. That account may not exist on RDS, or equivalent high privileges may be disallowed.

Remediation:

1. Inventory DEFINERs and required permissions.
2. Map to a least-privilege target service account.
3. Update definitions/security mode where valid and test.
4. Never create a target root/superuser just to make schema DDL run.
5. Test caller permissions for Spring Boot and batch jobs.

### 8.4. Stored Routines / Oracle PL/SQL

In heterogeneous migrations from Oracle, renaming `NUMBER` to `DECIMAL` is nowhere near enough. Evaluate:

- Packages, exception handling, cursor semantics.
- Functions/procedures invoked by applications.
- Sequences and `NEXTVAL`/`CURRVAL`.
- Synonyms, cross-schema references, DB links.
- Transaction isolation and autonomous transactions.
- Scheduler jobs and notification logic.
- SQL dialects/optimizer hints, pagination/merges.

**ADAM** can assess object/SQL compatibility and convert part of the supported scope; incompatible elements still require manual modification and testing by DBAs and app teams. Do not expect ADAM to replace entire Oracle business workflows automatically.

### 8.5. Schedulers Running in Two Places

If the source uses MySQL Event Scheduler or Oracle `DBMS_SCHEDULER` jobs and the target enables them before cutover, daily jobs can run on **both source and target**, generating duplicate data or calling external APIs twice.

Establish a **scheduler ownership plan**:

~~~text
Before cutover: Source scheduler enabled, target scheduler disabled.
During CDC:     Target triggers/events reviewed; no duplicate side effects.
At cutover:     Freeze source writer and scheduler as approved.
After cutover:  Validate target, then enable target scheduler once.
Rollback:       Disable target scheduler before re-enabling source.
~~~

Do not inspect only SQL tables; audit external schedulers like Airflow, Spring `@Scheduled`, EventBridge, SAE Jobs, and cron on ECS.

## 9. DDL Portability, Dialects, and Administrative Privileges

### 9.1. MySQL 5.7 → 8.0: Frequent Breaking Changes

- Reserved words, removed/changed syntax, and `sql_mode`.
- Default charset/collation and case sensitivity.
- Removed/deprecated data types or functions.
- Authentication plugins/JDBC driver compatibility.
- Index/partition behavior and generated columns.
- View/routine DEFINER permissions.
- Trigger/event privileges.
- Zero-date, implicit conversion, and default value enforcement.
- MySQL JDBC Connector/J version, TLS, and server timezone.
- Query execution plan/optimizer changes.

Avoid rewriting all DDL before confirming the exact target minor version and scope. Even a **same-engine** migration requires application regression testing.

### 9.2. Auto-Converted DDL Needs Review

A tool might translate:

~~~text
Oracle NUMBER(19,0)  →  Target NUMERIC(19,0) / BIGINT after range analysis
Oracle VARCHAR2(200) →  Target VARCHAR(...) with encoding/length analysis
Oracle DATE          →  Target DATE/TIMESTAMP (not 1:1 semantics by default)
MySQL AUTO_INCREMENT →  PostgreSQL identity/sequence strategy
~~~

These are **mappings to evaluate**, not universal rules. For instance, Oracle `DATE` stores both date and time, whereas PostgreSQL `DATE` stores only the calendar date; mapping Oracle `DATE` to PostgreSQL `DATE` truncates time components. Understand semantics from application code and real data.

### 9.3. Where Should Changes Be Applied?

| Option | Best When | Trade-Off |
| --- | --- | --- |
| Modify source DDL pre-migration | Backward-compatible changes reducing target conversions | Risk to legacy production |
| Transform schema on staging target | Heterogeneous migrations needing separate testing | Requires mapping/CDC support |
| Transform via DTS/ADAM | Scenario and object type supported | Does not cover all SQL/business behavior |
| Use DMS Schema Synchronization | Need to align target schema per engine/scope | DDL can drop column data; does not move rows |
| Adjust app via expand/contract | Old and new versions must coexist | Takes longer to roll out, easy rollback |

Prefer **reversible, testable, reviewed** paths; never alter production source schemas in ways that break live clients just to satisfy target preferences.

### 9.4. DDL Drift During Migration

If the source schema changes after assessment:

- Compatibility reports become **stale**.
- DTS incremental DDL support **depends on scenario/operation**.
- An `ALTER COLUMN` or rename can cause CDC failures or divergence.
- DMS Schema Version can detect drift and support comparisons.
- ADAM supports re-comparing source schema/metadata to identify changes within supported workflows.

**Enforce a schema freeze or change control** from baseline sign-off until cutover, or define a mandatory re-assessment process whenever new DDL ships.

## 10. Data Profiling Before Attempting Data Load

### 10.1. Why Does Schema Assessment Need to Inspect Real Data?

Source DDL `email VARCHAR(255) NOT NULL` does not prove all emails are valid, remain unique under a new collation, or are UTF-8 clean. A schema with an unenforced CHECK on the source may contain rows that fail when the target enforces it.

Perform data profiling **on controlled samples or test snapshots** with proper authorization, avoiding source slowdowns.

### 10.2. Representative Data Checks

| Category | Question | Technique |
| --- | --- | --- |
| Cardinality | Any duplicate business keys? | GROUP BY / unique probe |
| Nullability | Any NULLs violating target constraints? | COUNT NULL |
| Range | Do MAX/MIN exceed target types? | MIN/MAX, percentiles |
| Length | Do strings exceed VARCHAR/index limits? | CHAR_LENGTH/OCTET_LENGTH |
| Charset | Any invalid bytes or mojibake? | Round-trip samples, conversion |
| Time | Any zero dates, DST ambiguity, mixed timezones? | Range/date samples |
| Referential integrity | Any child rows missing parents? | LEFT JOIN orphan check |
| JSON | Malformed JSON, null/missing/different keys? | JSON validation, path tests |
| Enumeration | Any obsolete enum values? | DISTINCT, frequency |
| Precision | Do amounts require greater target scale? | Decimal boundary tests |
| Sensitive | Is PII/regulated data present? | Discovery/classification/masking |
| Volume | Largest tables and change rates? | Metadata + sampled counts/log metrics |

### 10.3. MySQL Profiling SQL on Lab Tables

~~~sql
-- Assumes tables contain id, email, score, created_at.
-- Read on test DB; production needs limits/indexes/EXPLAIN.

SELECT COUNT(*) AS total,
       SUM(email IS NULL) AS null_emails,
       MAX(CHAR_LENGTH(email)) AS max_chars,
       MAX(OCTET_LENGTH(email)) AS max_bytes
FROM learning_lab.student_account;

SELECT LOWER(TRIM(email)) AS candidate_key,
       COUNT(*) AS cnt
FROM learning_lab.student_account
WHERE email IS NOT NULL
GROUP BY LOWER(TRIM(email))
HAVING COUNT(*) > 1
ORDER BY cnt DESC
LIMIT 100;

SELECT MIN(score) AS min_score,
       MAX(score) AS max_score,
       SUM(score < 0 OR score > 100) AS out_of_range
FROM learning_lab.submission;
~~~

Across hundreds of millions of rows, `COUNT(*)`/aggregations trigger full scans; run on a **replica/snapshot**, use approved sampling/online profiling, or enforce throttling budgets.

### 10.4. Measuring Bytes and Unicode

In MySQL, `CHAR_LENGTH(text)` counts characters while `OCTET_LENGTH(text)` counts bytes. A `utf8mb4` `VARCHAR(255)` holds 255 characters yet uses well over 255 bytes.

Index limits depend on **bytes** and may depend on collation/row format. When converting from `latin1` to `utf8mb4`, building indexes on the actual target is a mandatory test.

### 10.5. Data Profiling Does Not Replace Data Verification

Profiling answers “what risks exist in the source.” Post-migration, **data verification** compares source/destination and flags discrepancies in migrated data. The two checks differ:

~~~text
Before migration: "Can this data fit target constraints and semantics?"
After migration:  "Did this data arrive correctly and remain consistent?"
~~~

A cleanly created schema does not guarantee all data will load; a completed full-data copy does not guarantee the application behaves correctly.

## 11. DTS: How Migration Assessment Differs from Precheck

### 11.1. Options in the 2026 DTS Console

The **Configure a data migration task by using the new DTS console** guide updated **2026-10-12** walks through:

1. Open **DTS Console → Data Migration** and select region.
2. Click **Create Task**, using the New Configuration Page if shown.
3. Choose source/target database types, access method, endpoints, and credentials.
4. Click **Test Connectivity and Proceed**.
5. Under **Migration Types**, enable **Schema Migration**, plus Full/Incremental as needed.
6. Select objects (database/schema/table/column) and object name mappings.
7. Enable **Enable Migration Assessment = Yes** when supported.
8. Review target table name conflict mode and capitalization.
9. Configure Advanced Settings, throttling, monitoring, and data verification.
10. Click **Save Task Settings and Precheck**, then inspect **Assessment Result** and failures.
11. Purchase/start the DTS instance only after precheck and **internal acceptance gates** pass.

The **Enable Migration Assessment** field may not appear unless Schema Migration is selected; it is not a global setting across all scenarios.

### 11.2. Specific Assessment Items

According to DTS, Migration Assessment evaluates items such as:

- Whether **index length** is compatible with the destination.
- **Stored procedures** and object creation feasibility.
- **Dependent tables/objects**.
- Other schema objects per source/target scenario.

**Do not assume assessment deeply analyzes business SQL, JPA, PII, performance, or data quality.** Those belong to inventory/profiling, ADAM application assessment (where applicable), and testing.

### 11.3. Three Distinct Evaluation States

| Result | Meaning | Action |
| --- | --- | --- |
| DTS **Precheck Failed** | Task is blocked from starting | Fix failed check item, rerun |
| DTS **Precheck Passed but Assessment flags risks** | Tool permits starting, yet schema issues exist | **Internal No-Go** until critical risks are resolved |
| **Precheck Passed + Assessment clean** | Tool checks are clean | Still run migration rehearsal and application tests |

Do not ignore warnings merely to push precheck to 100%. DTS documentation warns that clicking **Ignore** can cause inconsistent data. Every exception must be approved with an assigned owner and verification measure.

### 11.4. Table Conflict Modes Are Especially Dangerous

DTS offers:

- **Precheck and Report Errors**: if the destination already has a table of the same name, the task reports a conflict.
- **Ignore Errors and Proceed**: bypasses the conflict check.

Per DTS documentation, if source/destination have colliding PK/unique keys:

- During **full migration**, existing target records may be **retained** while source records are skipped.
- During **incremental migration**, target records may be **overwritten** by source changes.
- Differing schemas can cause partial sync or failures.

Therefore **never use Ignore Errors and Proceed as a “quick fix.”** Use an approved clean target database or object-name mapping, and avoid DROP/TRUNCATE without backups and approval.

### 11.5. Source/Destination Permissions

For example, **RDS MySQL → RDS MySQL** in the new DTS console requires the source account to have **SELECT, REPLICATION CLIENT, REPLICATION SLAVE** on the needed scope; the destination account needs read/write permissions. Schema objects/trigger migration may need additional metadata rights.

Exact privileges depend on engine/scenario; **do not grant SUPER/AdministratorAccess indiscriminately**. Check exact privileges in the guide for your source/destination pair.

### 11.6. Network and Firewall Changes

During DTS Test Connectivity, the tool may **add DTS server CIDRs to RDS whitelists or ECS Security Groups** depending on the access method. This changes security posture and must be reviewed:

- Source/destination VPC/region and VPN/CEN routing.
- Scoped DB accounts, TLS, secret rotation.
- Logged whitelist rules and post-migration cleanup.
- Never open databases to the entire Internet.
- Security review before using external/on-prem endpoints.

### 11.7. DTS Migration Order

~~~mermaid
flowchart LR
    A["Schema Migration"] --> B["Full Data Migration"]
    B --> C["Incremental Data Migration / CDC"]
    C --> D["Data Verification"]
    D --> E["Lag near zero + approved cutover"]
~~~

DTS documentation defines **Schema Migration**, **Full Data Migration**, and **Incremental Data Migration** as three stages. With full-only, avoid source writes during copying to prevent missing data. For near-zero downtime, select all three in supported scenarios, yet **never promise zero downtime unconditionally**: cutover still requires write freeze, lag catch-up, client reconnect, and business validation.

Incremental migration **runs continuously** until stopped/released; do not expect the task to stop automatically.

## 12. DMS and ADAM: Governance and Heterogeneous Conversion

### 12.1. DMS Schema Versioning

**Data Management (DMS)** stores **schema versions** after DDL changes executed through DMS; versions can be downloaded/compared/restored within the workflow. The **Manage schema versions** guide updated **2026-06-20** notes that if DDL is executed **outside DMS**, you must **synchronize metadata** so DMS captures the new baseline.

Before migration:

1. Capture the source schema version.
2. Inspect objects via DMS data dictionary/metadata.
3. Record DDL hashes/diffs/commit versions in the migration ticket.
4. Prevent unapproved schema drift.
5. Once the target schema is built, capture the target version and compare.

### 12.2. DMS Schema Synchronization Does Not Migrate Row Data

DMS **Synchronize schemas** updated **2026-03-28** states:

- Compares schemas of two databases and **generates DDL** to align them.
- **Does not transfer row data**.
- Table on source, missing on target → can create table.
- Table on both → can add/drop fields based on differences.
- Table on target missing from source → DMS **does not drop the target table**.
- **Dropping a column can permanently delete data in that column** when applied.

Workflow: **configure ticket → analyze schemas → approval → review SQL → execute**. Without destination execution capability enabled, DMS can compare but not execute.

**Implication:** DMS Schema Synchronization manages **DDL drift**; it does not replace DTS Full/Incremental Migration. Never run synchronize on a destination holding important data without reading the generated SQL first.

### 12.3. DMS Schema Design and Repair

- **Schema Design**: review DDL against R&D standards and promote dev/test → production with approval.
- **Repair table inconsistency**: compare table schemas and propose DDL to close gaps.
- **Schema Versioning**: maintain revision history and audit trails.
- **Schema Synchronization**: apply DDL within scope.
- DMS supports MySQL, PostgreSQL, SQL Server, and others per feature pages; each workflow has specific supported types/permissions.

None of these tools automatically rewrite Spring Boot SQL queries that become invalid on the target engine.

### 12.4. ADAM: Oracle Assessment and SQL Compatibility

Per the **ADAM Overview** updated **2026-03-28**, ADAM targets **Oracle database → cloud** migrations and provides:

- Source database profiling/collection.
- Destination database recommendations.
- Target **object compatibility** and **SQL compatibility**.
- Degree of **automatic conversion** vs. points needing manual transformation.
- Risk estimates and migration workload/cost estimates.
- Cloud migration plans and schema transformation/correction.

Individual workflows may list different source versions; always consult **the latest scope for the specific ADAM feature** rather than assuming universal engine support. For instance, Oracle 11g → PolarDB Oracle-compatible has an assessment workflow far richer than running DTS precheck alone.

### 12.5. Interpreting Compatibility Scores Properly

Suppose ADAM reports:

~~~text
Schema objects scanned:       800
Compatible/direct+auto:       720
Manual/incompatible:           80
Object compatibility:          90%

SQL statements sampled:     2,000
Direct/convertible:         1,700
Incompatible:                300
SQL compatibility:            85%
~~~

**All figures are illustrative.** 90% compatibility does not mean 90% of production requests succeed: a single incompatible procedure could be the critical payment or grading path.

Assign risk severity based on **business criticality, call frequency, transformation effort, and data impact**, never raw object counts alone.

### 12.6. ADAM Assessment Data Has Coverage Limits

ADAM analyzes SQL statements collected from database logs or application assessments per workflow. A stored procedure executed once per quarter or SQL triggered only during incidents may not appear in the sample.

Combine:

- Static analysis of repositories/JPA native queries.
- Approved/anonymized production query logs.
- Scheduled jobs/reporting queries.
- Regression/contract tests.
- Manual review of high-risk paths.

### 12.7. Distinguishing Tool Outputs

~~~text
DTS Migration Assessment:
  "Schema elements supported for this DTS task?"

DTS Precheck:
  "Can the DTS task start under these technical conditions?"

DMS Compare:
  "What structural differences exist between two schema baselines?"

ADAM Assessment:
  "What object/SQL transformations may be needed for supported source/target?"

Application & data validation:
  "Will users and business operations behave correctly after migration?"
~~~

**No single tool answers all five questions.**

## 13. Compatibility Matrix and Handling High-Risk Discrepancies

### 13.1. Every Finding Needs an Owner, Severity, and Evidence

| ID | Object | Discrepancy | Severity | Remediation | Acceptance Evidence |
| --- | --- | --- | --- | --- | --- |
| SC-01 | `student_account.email` | Target collation causes unique email collision | P0 | Business owner selects canonical key | Target unique test, reconciliation |
| SC-02 | `submission.id` | Unsigned BIGINT exceeds target signed range | P0 | Select valid NUMERIC/ID mapping | Boundary insert/select |
| SC-03 | `grade_audit_trigger` | Target trigger could duplicate rows during CDC | P0 | Defer activation, test replay | Duplicate count = 0 |
| SC-04 | `v_student_summary` | DEFINER does not exist | P1 | Map least-privilege target service account | View executes under app role |
| SC-05 | `idx_course_code` | Prefix/index length fails creation | P1 | Redesign index/length + query plan | CREATE INDEX + EXPLAIN |
| SC-06 | Report SQL | MySQL function missing on PostgreSQL | P1 | Rewrite native SQL/JPA mapping | Integration test parity |
| SC-07 | `event_log` | Lacks PK for incremental verification | P1 | Add stable key or manual validation | DTS/validation coverage |
| SC-08 | Event scheduler | Active on both source and target | P0 | Single owner/cutover sequencing | One execution per logical run |

**These are hypothetical findings**, not results from a real audited environment.

### 13.2. Risk Severity Does Not Depend on Object Counts

- **P0 / No-Go:** risk of data loss/corruption, identity confusion, wrong grades/tuition, unreliable CDC/constraints.
- **P1 / No-Go unless mitigated with approved plan:** core API failure or infeasible rollback.
- **P2 / Conditionally acceptable:** non-critical batch/report with workaround, owner, and deadline.
- **P3 / Monitor:** metadata/formatting difference with verified identical business semantics.
- **Unknown:** untested; never count as compatible.

ADAM might report 97% objects compatible while the remaining 3% includes the final-grade calculation procedure; that remains **No-Go**.

### 13.3. Definition of “Resolved”

An issue moves to Resolved only when all of these exist:

1. Source DDL and target DDL/transform version.
2. Commit/ticket, reviewer, and business owner sign-off.
3. Proof that target DDL builds cleanly.
4. Target data tests covering edge values.
5. Application SQL/integration tests and business behavior validation.
6. Rollback plan and change execution permissions.
7. Updated DTS assessment/precheck or ADAM/DMS results if relevant.

Never use “DTS precheck PASSED” to mark all P0 findings resolved.

## 14. Migration Rehearsal: Dry Runs in an Isolated Environment

### 14.1. An End-to-End Rehearsal

~~~mermaid
flowchart TD
    SRC["Source metadata + anonymized snapshot"] --> INVENTORY["Inventory, schema baseline"]
    INVENTORY --> ASSESS["DTS / DMS / ADAM assessment"]
    ASSESS --> REM{"Blockers?"}
    REM -->|"Yes"| FIX["Correct DDL, data, app code"]
    FIX --> ASSESS
    REM -->|"No"| DDL["Create target schema staging"]
    DDL --> FULL["Full migration rehearsal"]
    FULL --> CDC["Incremental CDC if supported"]
    CDC --> VERIFY["Schema + data verification"]
    VERIFY --> APP["Spring Boot regression/performance"]
    APP --> GATE{"Go/No-Go review"}
    GATE -->|"No-Go"| FIX
    GATE -->|"Go"| RUNBOOK["Cutover + rollback runbook"]
~~~

You must test **objects, data semantics, connectivity, and the application**—not just confirm tables appear on the target.

### 14.2. Representative Data and Workload

Ensure samples include:

- Largest tables and primary key ranges.
- Vietnamese Unicode, emojis, combining characters, long indexed strings.
- Empty strings, SQL NULL, and JSON `null`.
- Max/min integers, decimal scales, unsigned limits.
- Timezone boundaries, zero/legacy dates (if present in source), DST history.
- FK chains, orphan references, partial unique duplicates under normalization.
- Critical stored objects and batch jobs.
- Realistic DML rates, DDL freezes, binlog/CDC lag.

For sensitive data, use a **masked/synthetic dataset** preserving distribution and edge cases. Never copy real student PII into under-authorized staging accounts.

### 14.3. Controlling Schema Drift During Rehearsal

~~~text
T0: Source schema v17 assessed.
T1: Target schema built from v17 + approved transforms.
T2: Full copy starts, schema freeze maintained.
T3: CDC catches up if selected.
T4: Target data and app tests run against frozen baseline.
Any source DDL after T0 -> re-assess affected objects and rerun tests.
~~~

If source DDL cannot be frozen, implement change control, metadata comparison, and a migration-plan update workflow. Never use last week’s report to certify today’s cutover.

### 14.4. Timing Estimates

Full migration speed depends on DTS instance class, bandwidth, IOPS, row size, indexes, source load, and target specs.

**Hypothetical** example:

~~~text
Source data            = 400 GiB
Estimated effective transfer = 40 MiB/s
Estimated theoretical time   = 400 × 1024 / 40 = 10,240 seconds
                             ≈ 2.84 hours
~~~

This is a **lower bound for byte transfer**, excluding schema creation, row transformations, network protocol overhead, transaction overhead, throttling, CDC catch-up, checksums, and application testing. Never promise a 2.84-hour downtime window from this division.

## 15. Distinguishing Schema Compare from Data Verification

### 15.1. Semantic Schema Diff

Check:

- Table/column names and identifier capitalization.
- Types, precision, scale, nullability, defaults.
- Charset/collation/engine/partitions.
- PK, unique, FK, CHECK, index column order/length.
- Views, routines, triggers, events, sequences, DEFINER/INVOKER.
- Grants, extensions, server/session settings affecting semantics.
- Schema version in Flyway/Liquibase/DMS.

Text DDL can differ in formatting or auto-generated constraint names while remaining semantically identical; conversely, identical column type text does not guarantee matching target charsets or timezones. Combine **DMS compare** with metadata queries and target behavioral tests.

### 15.2. Data Verification After Full Copy

| Check | Why | Risk |
| --- | --- | --- |
| Row counts by table/PK ranges | Find missing/extra rows | Equal counts are insufficient |
| PK sets / unique coverage | Find missing IDs | Needs indexed sampling |
| Canonical hashes/checksums | Detect value drift | Raw JSON/time representations differ |
| MIN/MAX/SUM aggregates | Catch numeric/time drift | Float rounding |
| FK/orphan/nullable constraints | Preserve relationships | Disabling FKs masks errors |
| Trigger/procedure outputs | Business side effects | Replay creates duplicates |
| CDC offset + lag | Incremental convergence | Ongoing source writes skew results |
| Application regression | Query/transaction behavior | Passing compilation is insufficient |
| Identity next values | Avoid post-cutover key collisions | Sequence lower than `MAX(id)` |

### 15.3. Reconciliation SQL Using the Same Boundary

~~~sql
-- Run separately on source and destination, strictly on authorized lab/snapshot.
SELECT COUNT(*) AS rows_total,
       MIN(id) AS min_id,
       MAX(id) AS max_id
FROM learning_lab.course;

SELECT student_id,
       COUNT(*) AS submissions
FROM learning_lab.submission
WHERE created_at >= '2026-11-01 00:00:00'
  AND created_at <  '2026-12-01 00:00:00'
GROUP BY student_id
ORDER BY student_id;
~~~

Agree on timezone interpretation, isolation/snapshot boundaries, and filters. A `COUNT` on a very large InnoDB table can scan significant data; run on test/replica within budget.

### 15.4. Why Counting Rows Is Not Enough

~~~text
Source PKs      = [1, 2, 3, 4], COUNT=4
Destination PKs = [1, 2, 3, 5], COUNT=4

Counts equal, but one row missing and one extra.
~~~

Supplement with canonical checksums/hashes, PK anti-joins on exported snapshots, or **DTS Data Verification** where supported by the scenario.

### 15.5. DTS Data Verification Conditions

Per **Configure data verification** updated 2026-10-12:

- Supports **full** and **incremental data verification** depending on settings.
- Tables >10,000 rows without a PK/unique index may be skipped.
- Incremental verification does not work on tables lacking both PK and unique constraints.
- Multi-table merging and classic networks carry specific limitations.
- Full verification adds load by scanning large tables; monitor slow queries.
- Schema verification/row differences require reading reports, not just the success status.
- During CDC lag, source/destination comparisons can show transient discrepancies.

### 15.6. Canonicalization Before Hashing

Define rules for:

1. Decimals preserving logical precision/scale, avoiding floats.
2. Instants converted to UTC per confirmed **source time semantics**.
3. `NULL` distinct from empty string and JSON `null`.
4. Binary BLOBs compared as bytes, never text display.
5. Stable column ordering and primary-key ordering.
6. Unicode normalization only when required by business rules, never altering values silently.
7. Normalized JSON key order and number representation.
8. Generated columns/identity verified per target engine behavior.

String hashes of `2026-11-29 00:00:00` and `2026-11-28T17:00:00Z` differ even though they represent the same instant. Yet if source `DATETIME` is local time without explicit timezone semantics, **never blindly assume two timestamps are equivalent**.

## 16. Spring Boot, JDBC, and Migration Versioning

### 16.1. Avoid Auto-Modifying Schemas via Hibernate While DTS Runs

The following setting is **dangerous** in production:

~~~yaml
spring:
  jpa:
    hibernate:
      ddl-auto: update
~~~

It can alter the target schema automatically, diverging from the DTS snapshot. Instead, use Flyway/Liquibase or DMS-reviewed DDL; configure application validation:

~~~yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
~~~

`validate` checks only part of the entity-to-schema mapping and does not replace constraint, trigger, collation, or native SQL testing.

### 16.2. Define a Single DDL Owner

Before migration, explicitly decide:

- Is DMS Schema Design/ticket or a Flyway/Liquibase changelog authoritative?
- Which commit corresponds to the source schema version?
- Does the target include transformations differing from the source?
- Should DTS create tables, or will the target pre-create DDL?
- Who is authorized to `ALTER` source/target while CDC is active?
- When do DDL changes reopen post-cutover?

**Never let the app run migration scripts on both source and target** while a DTS task relies on the old schema snapshot.

### 16.3. Application Paths to Test

| API/Batch Path | Compatibility Risk |
| --- | --- |
| User registration/login | Unique email, collations, case sensitivity |
| Course listing | Sort order, pagination, indexes |
| Assignment submission | PK/FK, generated IDs, transactions |
| Grade calculation | DECIMAL rounding, stored routines |
| Reporting | GROUP BY, dates, timezone, functions |
| File/OSS metadata | Binary/object key encoding, referential links |
| Event consumer | Idempotency, CDC/event ordering |
| Scheduled Java jobs | Single scheduler owner, timezone |
| Migration runner | DDL drift, schema version locks |
| Java native queries | Engine-specific JSON/functions/hints |

### 16.4. Java Data Models

~~~java
package com.example.learning.migration;

import java.math.BigDecimal;
import java.time.Instant;

public record SubmissionProjection(
    long submissionId,
    BigDecimal weightedScore,
    Instant submittedAt
) {}
~~~

This is an illustrative Java 17+ record. If the source stores local MySQL `DATETIME` without clear timezone semantics, do not map straight to `Instant` assuming equivalence; define the transformation first.

Other crucial differences: MySQL unsigned numbers, JDBC `TINYINT(1)` mapping, JSON/byte arrays, isolation levels, and auto-generated keys.

### 16.5. Expand/Contract for Live Applications

When renaming `student_name` to `display_name`:

1. **Expand:** add the new column and update code to temporarily understand both columns.
2. Backfill via an idempotent batch and compare data.
3. Update code and DTS mappings within supported scenarios.
4. Stop writing to the old column once all writers migrate.
5. **Contract:** drop the old column after the rollback window closes.

Never drop a production column still referenced by old app versions or an active DTS incremental task. Keep DDL drift and schema versions aligned across layers.

## 17. Cutover and Rollback: Using Assessment as a Decision Gate

### 17.1. Go/No-Go Criteria

~~~yaml
# Example approval form; NOT a DTS API schema.
goNoGo:
  sourceEngine: "MySQL 5.7"
  targetEngine: "RDS MySQL 8.0"
  sourceSchemaVersion: "learning-v17"
  assessment:
    criticalOpenFindings: 0
    majorUnmitigatedFindings: 0
    requiredObjectsVerified: true
    requiredSqlPathsTested: true
  data:
    keySetAndRowChecksPassed: true
    unexplainedDifferences: 0
    targetConstraintTestsPassed: true
  cdc:
    incrementalEnabled: true
    sourceDdlFreezeActive: true
    latencyWithinSlo: true
  application:
    coreFlowsPassed: true
    databaseTlsConfigured: true
    jdbcReconnectVerified: true
  operations:
    sourceBackupVerified: true
    targetBackupVerified: true
    cutoverRunbookApproved: true
    rollbackPlanApproved: true
    budgetApproved: true
~~~

The `true` values are **expected conditions**, not proof the system passed. Update them only when backed by reports, timestamps, logs, and named approvers.

### 17.2. Reference Near-Zero-Downtime Runbook

1. Record source/destination instance IDs, regions, VPCs, schema versions, and owners.
2. Confirm DTS Schema/Full/Incremental migration is supported for the exact scenario.
3. Verify latest successful source backup, log retention/PITR, and restore drill.
4. Confirm target schema passed assessment with zero open P0/P1 findings.
5. Wait for full data migration and target verification to pass.
6. Monitor CDC replication lag, binlog retention, error reports, and DDL drift.
7. Place the application in a write fence/maintenance mode during the approved cutover window.
8. Pause non-API batch/event writers still writing to the source.
9. Wait for incremental replay to catch up to the final source position.
10. Run final key-set/checksum/business validation on a consistent snapshot boundary.
11. Ensure target triggers/events will not create duplicate side effects alongside DTS.
12. Switch target JDBC endpoint and secrets/config; verify TLS and Hikari connections.
13. Run canary reads/writes and critical queries; open the target writer only when zero source writers remain.
14. Open traffic per plan; monitor errors/latency and consistency.
15. Record final cutover timestamp, DTS task state, schema version, and rollback deadline.
16. Retire source/replication/temporary access only after the rollback window closes with full evidence.

The exact ordering of trigger handling, stopping CDC, and opening the writer **depends on the DTS scenario**. Rehearse the runbook in staging; never copy steps blindly and enable target triggers while incremental replay can still produce duplicate side effects.

### 17.3. When Is Rollback Still Simple?

**Before the target receives business writes:** you can route the app back to the source if the source remains intact as the source of truth; verify any side effects generated on the target.

**After the target receives writes:** the source is stale. Failback requires reverse replication, exporting/reconciling target-only writes, or business sign-off on an approved data-loss window. **Do not immediately repoint the app to the old source**, which risks split-brain.

### 17.4. Distinguishing Three Types of Rollback

| Rollback | Mechanism | Risk |
| --- | --- | --- |
| DDL plan | Create new version or safely revert ALTER | `DROP` column/index causes data loss |
| App binary/config | Deploy prior build, switch JDBC endpoint | Target DB schema may be incompatible with older code |
| Business data | Restore/PITR/reverse CDC/reconciliation | RPO, recovery time, external side effects |

An actionable rollback plan must specify **who acts, where, when, using what evidence, and within what acceptable RPO/RTO**.

## 18. Lab A: Detecting MySQL Collation Collisions Before Migration

### 18.1. Objective

Reproduce a scenario where two emails are distinct under the source collation yet collide under the target collation. This lab uses a **test MySQL source** and an authorized **test RDS MySQL 8.0 target**; do not run in production.

The objective is not forcing two values to collide, but **proving an accurate data copy can still fail target `UNIQUE` creation when schema semantics shift**.

### 18.2. Preparation

| Component | Assumption |
| --- | --- |
| Source | Test MySQL 5.7 or compatible test MySQL |
| Target | Test RDS MySQL 8.0 |
| Database | `migration_lab` |
| Charset | `utf8mb4` |
| Source collation | `utf8mb4_bin` |
| Candidate target collation | `utf8mb4_0900_ai_ci` |
| Data | Synthetic emails, no real users |
| Privileges | Read metadata and DDL/DML within lab schema |
| Safety | Test backup, rate limit, explicit cleanup |

### 18.3. Step A1 — Create Source Schema

~~~sql
-- Run ONLY on the LAB source MySQL.
CREATE DATABASE migration_lab
  CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;

CREATE TABLE migration_lab.student_account (
  id BIGINT NOT NULL PRIMARY KEY,
  email VARCHAR(128)
    CHARACTER SET utf8mb4 COLLATE utf8mb4_bin
    NOT NULL,
  display_name VARCHAR(100),
  UNIQUE KEY uk_student_email (email)
) ENGINE=InnoDB;

INSERT INTO migration_lab.student_account (id,email,display_name)
VALUES (1,'StudentA@example.com','Student A'),
       (2,'studenta@example.com','Student B');

SHOW CREATE TABLE migration_lab.student_account;

SELECT id,email FROM migration_lab.student_account ORDER BY id;
~~~

Two emails differing only in case are permitted under a binary collation here. Do not treat that automatically as a good account identifier policy; the goal is catching **semantic drift**.

### 18.4. Step A2 — Probe Target Collation in a Staging Table

~~~sql
-- Run ONLY on TARGET LAB RDS MySQL 8.0; never in production.
CREATE DATABASE IF NOT EXISTS migration_lab
  CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE TABLE migration_lab.email_probe (
  id BIGINT NOT NULL PRIMARY KEY,
  email VARCHAR(128)
    CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci
    NOT NULL
) ENGINE=InnoDB;

INSERT INTO migration_lab.email_probe (id,email)
VALUES (1,'StudentA@example.com'),
       (2,'studenta@example.com');

SELECT email, COUNT(*) AS n
FROM migration_lab.email_probe
GROUP BY email
HAVING COUNT(*) > 1;

-- Expected to fail because both values match under target collation.
ALTER TABLE migration_lab.email_probe
ADD UNIQUE INDEX uk_email (email);
~~~

The final `ALTER` **is expected to throw a duplicate-key error in the lab**. That provides the evidence for issue SC-01—not an excuse to let DTS ignore conflicts. Do not delete either record yourself; the business owner decides the canonical identifier or keeps a compatible target collation.

### 18.5. Step A3 — Safe Remediation

Options for review:

- **Keep a case-sensitive collation** at the target if business rules require distinguishing the two emails.
- **Normalize and merge** per business policy with backfill, ownership, and an audit trail.
- **Decouple an immutable account ID** from email and adjust uniqueness rules if approved.
- Update login APIs to normalize consistently and run security/non-regression tests.

Compare `SELECT`, `ORDER BY`, unique indexes, login APIs, exports/imports, and data verification before Go.

### 18.6. Step A4 — Record the Report

~~~yaml
# Lab report; NOT an SQL/DTS API payload.
labA:
  findingId: SC-01
  sourceCollation: "utf8mb4_bin"
  targetCandidateCollation: "utf8mb4_0900_ai_ci"
  sourceDistinct: true
  targetUniqueIndexConflict: true
  remediation: "<document business-approved decision>"
  postFixRegressionPassed: "<measured result>"
  evidence: "<DDL + query output + error code>"
~~~

Do not mark remediation done until SQL and business tests confirm it.

## 19. Lab B: Inventory, Schema Diff, and DTS Migration Assessment

### 19.1. Objective

Compare source and target schemas before loading rows. Practice combining **metadata SQL**, **DMS Schema Comparison**, and **DTS assessment** per supported scenario.

### 19.2. Step B1 — Inventory Objects

On the test MySQL source, run the SQL from Section 4 and record:

- Engine/version, `sql_mode`, and `lower_case_table_names`.
- Database/table/column charsets and collations.
- Tables missing PKs, indexes, and FK chains.
- Views, triggers, procedures, functions, scheduled events.
- Table count and metadata size.
- Snapshot/baseline timestamp.

Example source summary:

~~~text
migration_lab
  course                PK(id), UNIQUE(course_code)
  student_account       PK(id), UNIQUE(email)
  assignment            PK(id), FK(course_id)
  submission            PK(id), FK(assignment_id, student_id)
  v_recent_submission   VIEW
  tr_submission_audit   TRIGGER
~~~

This is an illustrative inventory; mark an object as existing only when actual queries return it.

### 19.3. Step B2 — Dump Structure for Diffing (Environment-Dependent)

~~~bash
# Only on a LAB host with authorized mysql-client; avoid inline credentials.
# -p prompts interactively so passwords do not appear in command history.
mysqldump -h "<source-lab-host>" -u "<readonly-metadata-user>" -p \
  --no-data --routines --triggers --events \
  migration_lab > migration_lab_schema_source.sql
~~~

This command is **reference lab material**, not a claim of execution. `mysqldump` may need extra privileges and still requires guarding sensitive metadata, DEFINERs, routine definitions, GTID settings, and client version compatibility. In large production systems, use approved snapshots/backups/metadata exports to avoid placing unnecessary load on the source.

### 19.4. Step B3 — DMS Compare/Synchronization

1. Log in to DMS V5.0 with an authorized account.
2. Navigate to **Database Development → Schema Change → Schema Synchronization**, if the source/target types are supported.
3. Choose the source baseline and target database.
4. Run **Analyze Schemas/Preview DDL** only in the lab.
5. Export/record differences, separating critical issues from formatting noise.
6. Review generated SQL carefully, especially any **DROP COLUMN** that deletes data.
7. Approve/execute on a test target only with backups and authorization.
8. Capture a new DMS Schema Version after edits and re-compare.

**Schema Synchronization does not transfer row data.** Never equate “schema synchronized” with a completed data migration.

### 19.5. Step B4 — DTS Assessment/Precheck

1. Open DTS → Data Migration → Create Task in the new console.
2. Select test MySQL source, test RDS MySQL target, and proper scopes/credentials.
3. Run Test Connectivity and review whitelist updates.
4. Select **Schema Migration** alongside required migration types.
5. Select objects at the database level if views/triggers/routines are needed per scenario—not just tables.
6. Set **Enable Migration Assessment = Yes**.
7. Choose **Precheck and Report Errors** when target conflicts are possible.
8. Run precheck, open **Assessment Result**, and list incompatibilities.
9. Do not purchase/start production migration merely because precheck passes.
10. Log findings in the Compatibility Matrix and fix/test in staging.

### 19.6. Step B5 — Collect Evidence

| Artifact | Must Contain |
| --- | --- |
| Source/target DDL | Version, normalized object list, creation order |
| Metadata diff | Data types, collations, indexes, FKs, routines, permissions |
| DTS Assessment Result | Index length/dependency/routine findings per scenario |
| DTS Precheck | Errors/warnings and remediation log |
| DMS preview SQL | Planned DDL to execute, reviewer approval |
| Risk register | Owner, severity, resolution, evidence |
| SQL test evidence | Target DDL/test queries and outputs |
| Decision | Go/No-Go, date/time, approver |

### 19.7. Lab Completion Criteria

The lab passes only when:

- Critical table DDL builds on the test target.
- Zero unresolved P0/P1 items remain under acceptance criteria.
- No key objects are dropped due to scope selection.
- Target table collisions are never ignored arbitrarily.
- Precheck and assessment results are **reviewed separately**.
- App JDBC/ORM tests are scheduled in the next rehearsal.

## 20. Lab C: SQL/Application Compatibility and Data Rehearsal

### 20.1. Create Demo Schema and Data

~~~sql
-- Only on MySQL LAB, after receiving CREATE privileges.
CREATE TABLE migration_lab.course (
  id BIGINT NOT NULL PRIMARY KEY,
  course_code VARCHAR(50) NOT NULL,
  title VARCHAR(255) NOT NULL,
  created_at DATETIME NOT NULL,
  UNIQUE KEY uk_course_code (course_code)
) ENGINE=InnoDB;

CREATE TABLE migration_lab.assignment (
  id BIGINT NOT NULL PRIMARY KEY,
  course_id BIGINT NOT NULL,
  deadline_at DATETIME NOT NULL,
  CONSTRAINT fk_assignment_course FOREIGN KEY (course_id)
    REFERENCES migration_lab.course(id)
) ENGINE=InnoDB;

INSERT INTO migration_lab.course
VALUES (101,'CLOUD101','Alibaba Cloud Basics','2026-11-29 09:00:00');

INSERT INTO migration_lab.assignment
VALUES (201,101,'2026-12-01 18:00:00');
~~~

These dates are demo fixtures; clarify whether they represent **UTC or local time** before migrating to another engine. Never assume `DATETIME` defaults to UTC.

### 20.2. Schema-Only Dry Run

1. Use the approved DDL plan to create the test target schema.
2. Compare PKs/FKs/indexes and column metadata.
3. Verify unique codes, nullability, defaults, and timezones.
4. When testing a heterogeneous target, rewrite DDL to the target dialect first.
5. Log objects that cannot auto-convert into the risk register.

### 20.3. Full Data + Incremental Rehearsal per Scenario

- Enable DTS tasks only on **synthetic data and test instances**.
- If the source keeps receiving writes during full copy, enable supported incremental migration.
- Record sync lag, source/target CPU, network, and task errors.
- Do not let the app write directly to the destination while DTS is the writer.
- If source DDL changes, check whether DTS incremental DDL supports that operation.
- If a table lacks a PK, account for verification limitations and add manual data checks.

### 20.4. Post-Copy Verification

~~~sql
-- Run separately on test source and target.
SELECT COUNT(*) AS count_course,
       MIN(id) AS min_id,
       MAX(id) AS max_id
FROM migration_lab.course;

SELECT a.id, a.course_id, c.course_code, a.deadline_at
FROM migration_lab.assignment AS a
JOIN migration_lab.course AS c ON c.id = a.course_id
ORDER BY a.id;
~~~

Also verify:

- Primary/foreign key semantics.
- Index usage on representative queries.
- New inserts do not collide with identity/sequences.
- Connection pool/driver behavior on the target.
- SQL query plans and p95/p99 under test load.
- Edge values for JSON, DECIMAL, timezone, and collations.

### 20.5. Spring Boot Integration

Example test configuration:

~~~yaml
spring:
  datasource:
    url: "jdbc:mysql://db-target-lab.internal:3306/migration_lab"
    username: "migration_validation_user"
    # Password injected from secret store/environment, never committed.
  jpa:
    hibernate:
      ddl-auto: validate
~~~

`db-target-lab.internal` is a placeholder, not a real RDS hostname. Keep passwords out of example YAML to prevent pasting production credentials. Running a real app requires the actual target endpoint, TLS, credentials, and dependencies.

Tests:

1. Spring context boots and validates entity mappings.
2. `GET /courses/101` returns accurate data.
3. Transaction creating an assignment enforces FK and generates valid IDs.
4. Catalog queries maintain sort order, pagination, and Unicode accuracy.
5. Reporting queries evaluate date windows and decimals accurately.
6. App restarts/reconnects cleanly against the target endpoint.
7. App 4xx/5xx rates, latency, and slow SQL stay within budget.

### 20.6. Negative Testing

| Scenario | Expected Outcome |
| --- | --- |
| Target collation blocks `UNIQUE` creation | P0/P1 issue raised, not ignored |
| Target missing a view | API/report test fails, DDL fixed |
| Target trigger fires during CDC causing duplicates | Stop/fix trigger strategy, reconcile |
| New source DDL after baseline | Mandatory re-assessment |
| DTS precheck PASS with Assessment risks | Internal Go/No-Go still yields NO-GO |
| Incremental lag above threshold | Cutover blocked |
| Source/target COUNT matches, PKs diverge | Data validation fails |
| DB credentials lack metadata rights | Adjust least privilege, rerun |
| App JPA `update` alters schema | Disable auto-update, restore baseline |
| Failback after target accepted writes | Requires reverse/reconcile, no split-brain |

**These exercises never require breaking data or altering production automatically.** Execute in authorized environments with backups, quotas, rollback plans, and clear ownership.

## 21. Troubleshooting Schema Migration and DTS Assessment

### 21.1. Cause and Investigation Table

| Symptom | Likely Cause | Check / Remediation |
| --- | --- | --- |
| DTS Test Connectivity failed | VPC, RDS whitelist, TLS, DNS, or account | Check DTS network path, SG/CIDRs, exact endpoint |
| DDL `CREATE TABLE` fails | Unsupported charset/collation/index length/reserved name | Check target version, exact SQL error, transform DDL |
| Unique constraint fails on load | Collation/normalization or duplicate data | Check target collation, profile duplicate keys |
| Table exists; DTS precheck conflict | Destination already has table name | Object mapping, approved clean target; do not ignore lightly |
| Precheck PASS yet schemas differ | Assessment differs from precheck; wrong object scope | Enable Migration Assessment and inventory diff |
| Views/triggers/procedures missing | Selected Objects included only tables/columns | Review scope and source metadata privileges |
| Trigger definitions missing | Source account lacks metadata read privileges | `EVENT`/`information_schema.TRIGGERS` per DTS guidance |
| Triggers create duplicate rows | Target trigger fires during CDC replay | Apply scenario-appropriate disable/auto migration strategy |
| `DEFINER` user missing | Managed RDS lacks source superuser | Remap roles/DEFINER and test permissions |
| Missing primary key | DTS UPDATE/DELETE/verification limits hit | Add stable PK if valid; manual validation |
| Source/target counts match yet API fails | Collation/timezone/decimal/index/JSON drift | Business regression + canonical value comparison |
| Data Verification skips large table | >10,000 rows lacking PK/unique index | Inspect verification coverage; add manual validation |
| DDL changed while CDC ran | Unsupported incremental DDL/metadata drift | Schema freeze, DTS supported ops, reassess |
| DTS incremental lag grows | High binlog write rate, DDL, resource/network bottleneck | Log volume, DTS task class, throttling, source load |
| Destination rows change unexpectedly | Another app writes to target mid-migration | Single-writer fencing, audit target writers |
| Transient verification discrepancy | Source still writing, CDC catching up | Compare at identical snapshot/offset |
| MySQL → PostgreSQL SQL errors | Dialect, casting, identity/JSON function differences | ADAM/SQL rewrite, integration tests |
| Spring Boot JPA auto-ALTERs target | `ddl-auto=update` or uncoordinated Flyway | Disable auto-DDL, enforce schema owner |
| API connection error post-switch | Driver, DNS, stale pool, TLS mismatch | JDBC URL/SSL, pool metrics, target endpoint |
| Reports execute twice | Both source/target schedulers enabled | Single scheduler ownership, idempotency |
| Storage/fees jump unexpectedly | DTS runtime, verification, dual environments, backups | Billing review; terminate/release unused tasks |
| Schema comparison misses edits | DMS metadata unsynced after outside-DDL | Synchronize DMS dictionary, capture new version |

### 21.2. Specific Risks from Online DDL Tools

The October 12, 2026 DTS new console guide mentions options for handling **temporary tables** when the source uses **DMS Online DDL or gh-ost**. That same guide warns that **pt-online-schema-change** is unsupported in the corresponding workflow and can fail the DTS task.

Never assume every online DDL tool is transparent to CDC:

1. Inventory tools that create shadow tables/triggers on the source.
2. Read **DTS Advanced Settings** specifically for online DDL methods.
3. Freeze or coordinate migration scripts around the CDC window.
4. Run a schema diff after each permitted `ALTER`.
5. Avoid enabling “Copy temporary table” without understanding write volume, latency, and duplicate side effects.

### 21.3. Layered Error Triage

~~~mermaid
flowchart TD
    START["Schema migration issue"] --> CONNECT{"DTS connects both ends?"}
    CONNECT -->|"No"| NET["VPC, whitelist, TLS, permissions"]
    CONNECT -->|"Yes"| DDL{"Target DDL creates?"}
    DDL -->|"No"| SCHEMA["Type/index/collation/definer/dependency"]
    DDL -->|"Yes"| FULL{"Full rows copied and verified?"}
    FULL -->|"No"| DATA["PK collision, conversion, NULL/FK, capacity"]
    FULL -->|"Yes"| CDC{"Incremental lag near zero and complete?"}
    CDC -->|"No"| LOGS["Binlog/WAL, source load, unsupported DDL"]
    CDC -->|"Yes"| APP["Application SQL and business parity"]
    NET --> RETEST["Fix, rerun assessment/precheck"]
    SCHEMA --> RETEST
    DATA --> RETEST
    LOGS --> RETEST
    APP --> GO{"Go/No-Go"}
~~~

An `Access denied` error cannot be solved by scaling up RDS CPU. An `index too long` error cannot be fixed by altering a network whitelist. Classify failures from **evidence**.

### 21.4. DTS Precheck Warnings Are Not Meant to Be Blindly Ignored

DTS allows skipping **certain ignorable alerts** after checking details, yet warns that doing so can cause data inconsistency. Operational workflow:

- Open **View Details** on every failed/warning item.
- Link to an issue ID, owner, and risk category.
- Prefer fixing; if accepting an exception, record conditions, extra tests, and deadlines.
- Re-run precheck and assessment after config edits.
- Log exact task ID, source/target engines, timestamp, and affected objects.
- Never adopt a policy of auto-ignoring all warnings.

### 21.5. Engaging Alibaba Cloud Support

Prepare:

~~~yaml
# Support case metadata example; redact sensitive content.
issue:
  service: "DTS / DMS / ADAM"
  taskId: "<redacted-task-id>"
  region: "<region>"
  source: "MySQL version and source type"
  target: "RDS MySQL version and edition"
  selectedMigrationTypes:
    - "Schema Migration"
    - "Full Data Migration"
    - "Incremental Data Migration"
  object: "<schema.table or routine>"
  problem:
    exactErrorCode: "<code>"
    sanitizedDdl: "<approved extract>"
    precheckItem: "<item>"
    assessmentItem: "<item>"
  timestamps:
    firstFailureUtc: "<observed>"
  validation:
    sourceObjectPresent: true
    targetObjectPresent: false
  businessImpact: "<summary>"
~~~

Never attach database passwords, RAM AccessKeys, raw PII, production rows, or full private connection strings to uncontrolled support tickets.

## 22. Estimating Cost and Time for Compatibility Assessment

### 22.1. Cost Components

| Item | Why It Occurs |
| --- | --- |
| Source assessment | SQL metadata scans, DBA hours, profiling on replica/snapshot |
| DTS migration instance | Full/Incremental task runtime and instance class |
| DMS/ADAM workflow | Tool availability/feature pricing per account and date |
| Target RDS/PolarDB | Instance compute/storage even before production traffic arrives |
| Network | DTS transfer bandwidth, VPN/CEN/cross-region egress |
| Backup/PITR | Data/log backups and restore drills |
| Staging | Test instances, sample data, extra app environments |
| Rehearsal | Repeated copies, checksums, load tests |
| Application changes | Java dialect/DAO/ORM testing, deploy/rollback |
| Observability | SLS/CloudMonitor/ARMS logs/traces and retention |
| Rollback window | Running source and target concurrently |
| Security/compliance | Sanitization, audits, access reviews |

**Do not budget solely for DTS transfer fees.** In heterogeneous migrations, rewriting SQL/procedures and verifying business behavior often dominates total effort.

### 22.2. Theoretical Duration Calculation

Assume the following **non-SLA illustrative values**:

~~~text
Data to migrate             = 600 GiB
Measured transfer throughput = 30 MiB/s

Baseline bytes-only time     = 600 × 1024 / 30
                             = 20,480 seconds
                             ≈ 5.69 hours

Practical total also includes:
  - metadata collection and schema creation,
  - indexes and constraints,
  - transformations and full data application,
  - source/target disk IOPS and CPU limits,
  - CDC catch-up,
  - verification and user acceptance tests.
~~~

If binlogs mutate faster than DTS can apply, lag climbs even as full copy nears completion. Measure **steady-state incremental apply throughput** and peak business write rates, not just total GiB.

### 22.3. Bandwidth, Log Churn, and Batch DML

Per DTS Migration scenarios dated 2026-09-22, supported workflows carry recommendations/limits covering source bandwidth, RTT, log volume, large transactions, and high-frequency DDL. Documented numbers apply only when **the scenario/version matches**; check the dedicated source/target guide.

Assess:

- **Database-wide** log generation rates can far exceed logs from selected tables alone.
- Selecting only a few tables in migration does not mean DTS reads binlogs exclusively for those tables.
- Batch `UPDATE`s on large BLOB/TEXT columns can trigger log backlogs.
- Continuous DDL causes latency or task failures.
- Huge transactions are difficult to replay and verify.
- Throttle full-data QPS/RPS/MBps when the source lacks margin.

Never commit RTO/RPO or downtime windows from theoretical transfer hours alone.

### 22.4. Optimizing Effort

- Inventory and profile early to catch P0 blockers before launching billed tasks.
- Group objects by dependency and business criticality.
- Reuse **transformation rules** once reviewed and regression-tested.
- Separate **schema-only rehearsals** from full-data rehearsals for fast iteration.
- Use anonymized representative samples for early tests.
- Run full 600 GiB rehearsals only once schema/app fixes stabilize.
- Monitor task class and stop/release unused resources per DTS workflows.
- Avoid prematurely deleting the source/backups for short-term savings at the expense of rollback safety.

## 23. Common Misconceptions

**“Both are MySQL, so schemas are guaranteed compatible.”** False. Engine versions, collations, SQL modes, index limits, and JDBC drivers still introduce differences.

**“100% DTS Precheck means the app and data are right.”** False. Precheck is a technical start gate; app/business SQL needs independent testing.

**“If Migration Assessment finds risks, precheck automatically fails.”** Under DTS 2026, assessment results **do not affect** precheck pass/fail. Organizations must enforce their own Go/No-Go gate.

**“DMS Schema Synchronization also transfers rows.”** False. It handles DDL only, not row data.

**“DMS schema compare never deletes data.”** Generated DDL can include `DROP COLUMN`, deleting column data. Read SQL before executing.

**“ADAM supports every database and every SQL query.”** False. Source/target scope and features vary by workflow; manual transformation points remain.

**“If a table’s DDL succeeds, all rows will load.”** False if data violates unique/FK/CHECK/charset/range rules.

**“Source COUNT equals target COUNT means the migration is accurate.”** False. Missing and extra rows can offset; PK/key verification is required.

**“NULL, empty string, and JSON null are identical.”** False. Semantics vary across engines and drivers.

**“MySQL VARCHAR(255) always uses at most 255 bytes.”** False under `utf8mb4`; index byte length must be calculated separately.

**“Converting Oracle DATE to PostgreSQL DATE always keeps the time.”** False. Oracle `DATE` includes time; PostgreSQL `DATE` stores dates only.

**“MySQL unsigned BIGINT always fits into PostgreSQL BIGINT.”** False. Unsigned 64-bit values exceed signed 64-bit max.

**“Every DATETIME is always UTC.”** False. Confirm source timezone conventions.

**“Keeping mixed-case table names causes no errors.”** It can collide on systems/targets with different case sensitivity.

**“Selecting tables in DTS automatically covers all views/triggers/procedures.”** Not guaranteed. Object selection scope matters.

**“Migrating triggers early ensures all auditing works accurately.”** False. Target triggers can double side effects during CDC.

**“A read-only replica serves as a data rollback backup.”** False. Bad edits/deletes replicate; you need backups/PITR.

**“Tables without PKs can always be fully verified.”** DTS imposes limitations on large tables and incremental verification without PKs.

**“Enabling Ignore Errors and Proceed has no data impact.”** It can cause conflicts, skipped rows, or overwrites depending on the phase.

**“One-time full migration is zero-downtime on a live write workload.”** False. You need incremental CDC and proper snapshot boundaries.

**“DTS incremental migration auto-terminates as soon as lag = 0.”** Per docs, the task runs continuously until stopped/released per workflow.

**“Changing the source schema while DTS runs needs no notice.”** False. DDL support depends on the scenario and baselines can become stale.

**“Hibernate ddl-auto=update keeps the target compatible.”** False. It risks uncontrolled schema drift that breaks migration.

**“Post-cutover, pointing back to the source is a simple rollback.”** False once the target accepts new writes; reconciliation/reverse sync is required.

**“Once migration finishes, you can immediately delete the source and backups.”** False; wait through the rollback window, retention period, and formal approval.

## 24. Production Checklist, Review Exercises, and Evaluation Criteria

### 24.1. Pre-Migration Assessment Checklist

- [ ] Identify source/target engines, exact versions, editions, regions, and supported DTS scenario.
- [ ] Business-approved RPO/RTO targets and downtime budget established.
- [ ] Source/destination schema inventory, object counts, and data classification documented.
- [ ] Captured `SHOW CREATE`/equivalent metadata, versions/hashes, and timestamps.
- [ ] Charsets/collations, case sensitivity, and SQL modes compared.
- [ ] Data types/precision/unsigned/JSON/temporal edge values tested.
- [ ] PKs/unique keys/FKs/CHECKs/generated columns and index byte lengths verified.
- [ ] Partitioning/storage engine options and dependency order planned.
- [ ] Views/triggers/routines/events/DEFINERs/roles included in scope or manual plan.
- [ ] Source/target metadata privileges do not hide objects.
- [ ] Orphan rows, duplicates, NULLs, out-of-range values, and invalid charsets profiled.
- [ ] Single authoritative DDL owner agreed across Flyway/Liquibase/DMS.
- [ ] DTS Migration Assessment enabled where supported and findings reviewed.
- [ ] DTS Precheck warnings/failures handled individually, never bulk-ignored.
- [ ] If using DMS Schema Synchronization, generated `DROP`/`ALTER` statements approved.
- [ ] If using ADAM, source/target match supported scope and SQL coverage evaluated.
- [ ] Compatibility matrix maintained with severity, owner, remediation, and evidence.
- [ ] Java Spring Boot/JPA/JDBC dialect tested on target staging.
- [ ] Backup/PITR/restore drill completed and rollback window approved.
- [ ] VPC/whitelist/TLS, least-privilege RAM/DB accounts, secrets, and auditing in place.
- [ ] Source/target single-writer/fencing plan and scheduler/trigger coordination ready.
- [ ] Full/CDC rehearsal, PK-range data verification, and business consistency checks completed.
- [ ] Capacity/billing estimated across DTS, RDS, backups, target app, network, and observability.
- [ ] Cutover/rollback runbook includes owner, SLA, Go/No-Go gate, and monitoring.

### 24.2. Self-Assessment Questions

1. How does schema compatibility differ from data compatibility and application SQL compatibility?
2. Do DTS Migration Assessment and Precheck share the same criteria and outputs?
3. Why can Assessment report risks while Precheck still passes?
4. Does DMS Schema Synchronization migrate row data? What data loss can it cause?
5. When is ADAM needed instead of running DTS alone?
6. Why must source object assessment include triggers, views, routines, and events?
7. What risk arises when migrating `UNSIGNED BIGINT` to PostgreSQL?
8. Why can a pair of distinct emails at the source collide at the target?
9. Are `VARCHAR(255)` and 255 bytes the same?
10. What risks do zero dates and `DATETIME` timezones introduce?
11. Why does object name casing affect migration?
12. What trade-off comes with prefix indexes used to shrink byte length?
13. When do FKs break migration even after table DDL builds cleanly?
14. How can target triggers corrupt CDC?
15. If a migration account cannot see triggers, what are the likely causes?
16. Why should `ddl-auto=update` not be enabled in production?
17. How do DTS Full Data Migration and Incremental Data Migration differ?
18. Why does CDC lag = 0 not mean the app can cut over without further checks?
19. What verification limitations affect tables without a PK?
20. Why can equal `COUNT`s still hide wrong data?
21. What must be watched when hashing source/target timestamps?
22. When can rollback be done simply by switching the JDBC URL?
23. Why does failback after new target writes require reconciliation?
24. When can an issue with high “Compatible” percentage still be P0?
25. What evidence is required before signing Go on the approval form?

**Answer hints:** (1) Structure/semantics, data contents, app SQL behavior. (2) No; assessment checks risks/compatibility, precheck checks task prerequisites. (3) Findings do not block precheck in DTS 2026. (4) No rows moved; `DROP COLUMN` deletes data. (5) Heterogeneous Oracle object/SQL transformations within scope. (6) Schema-dependent logic and security. (7) Signed 64-bit cannot hold full unsigned range. (8) Different collation/normalization rules. (9) No, with multibyte charsets. (10) Altered date/time meaning or invalid ranges. (11) Target case sensitivity may differ. (12) Prefix collisions/loss of full-column uniqueness. (13) Orphans or type/index mismatches. (14) Duplicate side effects. (15) Missing metadata privileges or narrow object selection. (16) Uncontrolled schema drift. (17) Existing snapshot vs. continuous changes. (18) Still need verification, write fencing, app tests. (19) Tables >10k without PK/unique may be skipped; incremental needs keys. (20) Offsetting missing/extra rows. (21) Canonical timezone/serialization. (22) Before target-only writes, under a safe runbook. (23) Stale source / split-brain. (24) A business-critical procedure sits inside the small incompatible slice. (25) Signed findings, data verification, app tests, backups/rollback, approvals.

## 25. Official Alibaba Cloud Reference Documentation

The pages below reflect **2026** documentation. Before real execution, verify exact versions/editions/regions and limitation pages for your specific **source → destination** link.

### 25.1. Data Transmission Service (DTS)

- [DTS: Migration scenarios](https://www.alibabacloud.com/help/en/dts/user-guide/overview-of-data-migration-scenarios) — migration types, schema/full/incremental, supported scenarios; updated 2026-09-22.
- [DTS: Configure a data migration task by using the new DTS console](https://www.alibabacloud.com/help/en/dts/getting-started/configure-a-data-migration-task-using-the-new-dts-console) — Enable Migration Assessment, object scopes, name conflicts, precheck, advanced settings; updated 2026-10-12.
- [DTS: Configure data verification](https://www.alibabacloud.com/help/en/dts/user-guide/enable-data-verification) — full/incremental/schema verification, limitations, and coverage; updated 2026-10-12.
- [DTS: View data verification details](https://www.alibabacloud.com/help/en/dts/user-guide/view-data-verification-details) — result/check details, mismatches, and checks.
- [DTS: Configure trigger synchronization or migration](https://www.alibabacloud.com/help/en/dts/user-guide/synchronize-or-migrate-triggers-from-the-source-database) — trigger side effects, auto/manual approaches; updated 2026-08-21.
- [DTS: Data migration issues](https://www.alibabacloud.com/help/en/dts/support/data-migration-issues) — trigger metadata privileges, DDL, and conflicting tables.
- [DTS: Data synchronization and migration share the same source](https://www.alibabacloud.com/help/en/dts/support/data-synchronization-and-migration-share-the-same-source) — destination writers, source impact, and risks.
- [DTS: FAQ](https://www.alibabacloud.com/help/en/dts/faq) — precheck, copy, verification, and consistency.

### 25.2. Data Management (DMS)

- [DMS: Overview](https://www.alibabacloud.com/help/en/dms/overview-13) — schema management, sync, and lifecycle.
- [DMS: Synchronize schemas](https://www.alibabacloud.com/help/en/dms/synchronize-schemas) — DDL compare/sync, no row data transfer, generated SQL risks; updated 2026-03-28.
- [DMS: Manage schema versions](https://www.alibabacloud.com/help/en/dms/manage-schema-versions) — schema history, outside-DDL metadata sync; updated 2026-06-20.
- [DMS: Design schemas](https://www.alibabacloud.com/help/en/dms/design-schemas) — R&D standards, review, approval, and promotion; updated 2026-02-28.
- [DMS: Repair table schema inconsistency](https://www.alibabacloud.com/help/en/dms/repair-table-inconsistency) — compare table gaps and review remediation DDL; updated 2026-03-30.

### 25.3. Advanced Database & Application Migration (ADAM)

- [ADAM overview](https://www.alibabacloud.com/help/en/dts/user-guide/adam-overview) — Oracle-focused assessment, target recommendation, schema transformation; updated 2026-03-28.
- [ADAM: Destination database recommendations](https://www.alibabacloud.com/help/en/dts/user-guide/select-a-destination-database) — object/SQL compatibility score and recommended targets; updated 2026-03-30.
- [ADAM: Database assessment and analysis](https://www.alibabacloud.com/help/en/dts/user-guide/evaluate-a-database) — object & SQL compatibility, risks, workload; updated 2026-05-07.
- [ADAM: Online transformation and migration](https://www.alibabacloud.com/help/en/dts/user-guide/database-transformation-and-migration) — migration plans, precheck, schema transformation, source drift, and DTS data phase; updated 2026-08-24.

### 25.4. Application Migration

- [Spring Boot SQL databases](https://docs.spring.io/spring-boot/reference/data/sql.html) — DataSource/JDBC/JPA.
- [Hibernate ORM schema tooling](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html) — schema validation and ORM mapping.
- [Flyway documentation](https://documentation.red-gate.com/fd) — versioned SQL migrations.

**Conclusion:** **Pre-migration schema compatibility assessment** is a quality-gating discipline, not just clicking DTS precheck. A sound plan must prove **valid metadata/DDL, semantically accurate data types and collations, preserved keys/constraints and stored logic, compatible Spring Boot SQL, working CDC/verification, and clear cutover/rollback procedures**. Combining DTS Migration Assessment, DMS Schema Versioning/Synchronization, ADAM (when applicable), data profiling, and rehearsals alongside security/FinOps guardrails moves the learning platform to Alibaba Cloud safely, auditably, and reliably.
