# Parameter group, charset, collation, and data time zone on Alibaba Cloud RDS

> **Chapter:** Relational Databases  
> **Module:** `CLOUD_PROVIDERS_ALIBABA`  
> **Scope:** Configuring and operating relational databases for Java/Spring Boot on Alibaba Cloud, primarily using **ApsaraDB RDS for MySQL** as an example; also distinguishing several specifics of **RDS for PostgreSQL**. Content is tied to ECS/ACK/SAE, VPC, RAM, backup/HA, monitoring, and cost control.

## 1. Opening scenario: the application runs, but the data is wrong

An `order-service` system using Spring Boot, RDS, and OSS is deployed in staging and production environments. After an upgrade:

- A user enters the name `Nguyễn Thị Hòa`, yet `?` characters or the string `Nguyá»…` appear in the database.
- Two accounts `Minh` and `minh` cannot coexist, even though both could be created in staging.
- An invoice with an issue timestamp of `2026-11-29 09:00` is displayed as `16:00` in the UI.
- The application can log in, but the connection pool frequently times out while database CPU is not yet high.
- An operator changes an RDS parameter via the Console; several already open connections still show the old value.
- After failover/restoration to another instance, string comparisons or date-time display are no longer the same as before.

These issues typically involve **multiple configuration layers**: engine parameters, charset, collation, time zone, driver sessions, application data formats, and change procedures.

**Learning objectives:**

1. Distinguish engine/instance configuration, parameter templates/groups, session variables, database/table/column defaults, and client configuration.
2. Read, evaluate, and modify RDS parameters in a controlled manner, understanding dynamic/static/restart/failover risks.
3. Design Unicode support for Vietnamese names, emoji, and multilingual data using `utf8mb4` when using MySQL-compatible engines.
4. Understand how collation affects **comparison, sorting, filtering, GROUP BY, DISTINCT, UNIQUE, and indexes**.
5. Distinguish **absolute points in time (instant)**, **local date-time**, and **time zone**; choose MySQL `TIMESTAMP`/`DATETIME` or PostgreSQL `timestamptz` appropriately.
6. Configure Spring Boot/JDBC/Hibernate to prevent time shifts and Unicode data loss.
7. Plan migrations, backups, preflight checks, canary deployments, rollbacks, and pre-/post-change testing.
8. Monitor impacts on query latency, locking, replication, capacity, cost, and data safety.

**Note:** Alibaba Cloud offers multiple engines, versions, editions, and Regions. UI feature names (for example **parameter settings**, **parameter templates**), modifiable parameters, application mechanisms, pending states, permissions, limits, and effective times may differ. SQL examples explicitly state the engine/version; do not blindly apply them to PostgreSQL or other MySQL versions without verification.

## 2. Four configuration layers to separate

You should not label every encoding/time zone issue as an “RDS parameter”. Layer them separately:

| Layer | Scope | Examples | Key point to remember |
| --- | --- | --- | --- |
| **RDS instance / database engine** | An instance or group of objects according to product features | `character_set_server`, `collation_server`, `max_connections`, `time_zone` | May have its own apply/restart mechanism |
| **Database, table, column** | Schema/defaults and specific columns | `CHARACTER SET utf8mb4`, `COLLATE utf8mb4_...` | New defaults do not automatically convert existing data |
| **Connection/session** | Individual JDBC connections | `@@session.time_zone`, `character_set_connection` | The connection pool may retain old state |
| **Application / API / UI** | Java types, serialization, validation, business rules | `Instant`, `LocalDateTime`, ISO 8601, user timezone | Can transform data incorrectly even when the DB is right |

```mermaid
flowchart TD
    RDS["RDS engine/instance parameters"] --> DB["Database/schema defaults"]
    DB --> TABLE["Table and column metadata"]
    APP["Spring Boot Java types"] --> JDBC["JDBC driver + HikariCP session"]
    JDBC --> DB
    TABLE --> QUERY["Query compare / order / time values"]
    QUERY --> API["JSON API"]
    API --> UI["User timezone / locale"]
```

For example, changing `collation_server` may only affect **the default when creating new objects** or part of engine behavior; it does not necessarily alter the existing collation of hundreds of columns. Changing `@@global.time_zone` also does not guarantee that all live sessions in a connection pool receive the new value.

**Operational rule:** always record *which parameter, which scope, which engine version, which effective time, and which verification method*.

## 3. Parameter groups in the context of Alibaba Cloud RDS

In some cloud ecosystems, a “parameter group” is a set of parameters attached to a DB instance. On Alibaba Cloud RDS, the documentation and Console may use the concepts **parameter configuration/settings** and **parameter template**; action names and template application capabilities vary by engine/version.

Do not assume Alibaba Cloud RDS provides an object with identical behavior to a “DB parameter group” from another cloud provider. Distinguish:

- **Default parameters:** default values determined by the engine version/edition.
- **Current/modified parameters:** values currently set for the instance.
- **Parameter template** when supported: a group of settings that can be used to standardize multiple instances in the manner allowed by the service.
- **Pending effective changes:** saved configuration that has not yet taken effect, potentially requiring a restart or maintenance event.
- **Runtime variables:** values returned by the engine via SQL, which may differ from expectations if overridden at the session level or not yet applied.

### 3.1. Example list of MySQL parameters

| Parameter/Group | Role | Risk when changed |
| --- | --- | --- |
| `character_set_server` | Default engine charset for new objects within the applicable scope | Does not automatically convert old data; can cause schema mismatch |
| `collation_server` | Server-level default collation | Comparisons/DDL may differ between objects and connections |
| `time_zone` | Server/session time zone per engine application rules | Display/writes of `TIMESTAMP` and date-time functions |
| `sql_mode` | Rules for SQL data acceptance and conversion | New insert errors or existing data no longer valid |
| `max_connections` | Maximum number of connections, subject to engine limits | Increasing connections does not guarantee higher throughput |
| `wait_timeout` | Idle session timeout | HikariCP connections get closed if not configured appropriately |
| `max_allowed_packet` | Supported packet size | Large BLOB/SQL uploads fail; setting too high affects memory |
| `innodb_*` | Buffer pools, flushing, logging, durability, etc. | Affects performance/durability; should not be modified without evidence |

This list is an **example of MySQL variables**, not a guarantee that every variable can be edited in Alibaba Cloud RDS or has the same effective mechanism. Some values are locked/restricted by engine version, instance specification, and the management platform.

### 3.2. Dynamic, static, and apply mechanisms

Operational concepts:

- **Dynamic:** a parameter that can be applied while the engine is running if permitted by the service and engine; it may only affect new sessions.
- **Static/restart-required:** requires an engine/instance restart or maintenance operation to take effect.
- **Read-only/managed:** users are not allowed to modify it on a managed instance.
- **Session-settable:** can be set with `SET SESSION` given sufficient privileges or by design, even if the global parameter cannot be changed.

**Do not infer the apply mechanism solely from the parameter name.** Check the Alibaba Cloud RDS Console/OpenAPI for *effective time*, *restart requirement*, *parameter range*, and *engine version*. Schedule a maintenance window if the change risks resetting connections or triggering failover.

### 3.3. Parameter templates and standard configuration

A governance design can maintain:

```text
rds-mysql-prod-baseline/
  engine: MySQL
  major_version: approved_version
  charset_server: utf8mb4
  collation_server: approved_collation
  time_zone_policy: UTC
  sql_mode: reviewed_strict_mode
  change_ticket: CHG-2026-001
  owner: database-platform
```

This is an **internal documentation template**, not parameter template API syntax. If the service supports creating/applying templates, transfer valid entries into the actual feature. Do not apply a single template across two major engine versions if any parameter or value is incompatible.

## 4. Precedence rules: server defaults, session, and schema

### 4.1. Charset/collation inheritance for MySQL objects

Common inheritance hierarchy:

```text
Server defaults
  └── CREATE DATABASE ... [CHARACTER SET ... COLLATE ...]
         └── CREATE TABLE ... [DEFAULT CHARSET ... COLLATE ...]
                └── column VARCHAR/TEXT ... [CHARACTER SET ... COLLATE ...]
```

A column with an explicit charset/collation declaration can differ from the table defaults. When creating a new database/table without an explicit declaration, the engine uses the appropriate default value. **Once an object exists, changing the parent level's default does not automatically convert old data/columns.**

In particular, MySQL has version-specific logic for choosing the default collation for a charset, so do not guess a table's collation solely from global settings.

### 4.2. Session variables in a connection pool

JDBC connection `A` may have been created before the operator changed the global time zone. Connection `B` is created after the change. Their `@@session.time_zone` values may differ. With a pool like HikariCP:

- Verify driver handshake and init SQL if used.
- Do not arbitrarily execute `SET time_zone` during a single request and return the connection to the pool without resetting it.
- Read runtime session state from the **actual connection in use**.
- When a uniform policy must be enforced, plan to recycle/recreate connections after compatible changes.
- Verify transaction boundaries, reconnect behavior, HA failover, and connection initialization.

### 4.3. Which parameters affect existing data?

| Change | Is old data converted automatically? | Work to review |
| --- | --- | --- |
| `character_set_server` | Usually no | Existing schemas/tables/columns, client encoding |
| `collation_server` | Usually no | Per-column collation, indexes/uniqueness |
| Database default | Does not automatically alter existing columns | DDL for tables/columns if standardization is desired |
| `@@session.time_zone` | Does not rewrite stored instants | Display and interpretation when inserting/reading timestamps |
| `sql_mode` | Does not modify old values | DML/DDL may start being rejected or converted differently |
| `wait_timeout` | Does not “fix” pool code | MaxLifetime, idle timeout, reconnect |
| Column collation via `ALTER` | May rebuild/change comparison/indexes | Duplicate keys, locks, cost, and rollback |

## 5. Safe parameter change workflow on RDS

Even a small change can affect an entire Spring Boot workload.

1. **Inventory:** record the engine, major/minor version, Region, HA topology, read replicas, and backup status.
2. **Baseline:** capture current parameter/template values, runtime `SHOW VARIABLES`, JDBC session state, and CPU/IOPS/latency/connections.
3. **Impact review:** identify whether parameters are dynamic/static, require a restart, which objects are affected, and valid value ranges.
4. **Risk assessment:** active connections, long-running transactions, background jobs, replication delay, and maintenance windows.
5. **Staging test:** equivalent clone/sandbox; ensure test data does not use real PII without authorization.
6. **Backup/restore:** verify backups and recovery procedures, not just seeing a snapshot marked “succeeded”.
7. **Approval:** data owner, DBA/SRE, and application teams confirm the change.
8. **Controlled apply:** via supported Console/API/IaC/parameter templates.
9. **Verify:** check both RDS status and runtime queries across new and existing sessions.
10. **Observe:** 5xx errors, pool timeouts, slow SQL, replication, lock waits, data correctness, and clock behavior.
11. **Rollback:** if the configuration is reversible, revert to the baseline and verify; if data-converting DDL was run, rollback may require a restore or designed reverse migration.
12. **Audit:** store the ticket, UTC timestamp, approver, before/after values, and test evidence.

Do not change engine version, instance type, charset, collation, timezone, and JDBC driver simultaneously in a single release if they can be separated; when an incident occurs, pinpointing the root cause becomes very difficult.

## 6. What is a charset, and how does it differ from a collation?

A **character set (charset)** determines the repertoire of characters and how they are represented as bytes. A **collation** specifies how the database system **compares and sorts** strings belonging to that charset.

For example:

- `utf8mb4` allows representing Unicode (including characters outside the BMP such as emoji) in MySQL.
- The `utf8mb4_0900_ai_ci` collation (supported in MySQL 8.0) uses accent-insensitive and case-insensitive comparison rules according to its semantics.
- A collation such as `utf8mb4_bin` compares according to the binary rules of that collation; if you need **strict byte-for-byte** comparison, evaluate `BINARY`/`VARBINARY` types or appropriate functions instead of equating every `_bin` collation with direct byte comparison.

| Component | Determines | Impact example |
| --- | --- | --- |
| Charset | Which characters can be stored / how they are encoded | `😊` cannot be stored in some legacy charsets |
| Collation | Whether two strings are considered equal and how they sort | `Hoa` and `Hòa` may be equal in an accent-insensitive collation |
| Normalization | Unicode code point form | Composed and decomposed `é` can have different bytes |
| Application validation | Username rules, locale, business identifiers | Email/username uniqueness, accent-insensitive search |
| Binary comparison | Whether byte strings match identically | Hashes/tokens/opaque identifiers |

**Do not confuse collation with full-text search.** Collation governs SQL comparisons/sorting in many expressions; it does not natively provide stemming, Vietnamese tokenization, or a full search engine.

## 7. Why does MySQL typically choose `utf8mb4`?

### 7.1. `utf8` in MySQL is not always full UTF-8

In relevant MySQL versions, the historical name `utf8` is often an alias for `utf8mb3` (representing at most 3 bytes per Unicode character), which cannot store 4-byte characters such as many emoji. To ensure full Unicode support, prefer explicitly declaring **`utf8mb4`** in MySQL when the version and workload are compatible.

```text
Data examples:
  Vietnamese: "Nguyễn Thị Hòa"
  Emoji:      "Đơn hàng đã giao ✅"
  Mixed:      "Sản phẩm số 2 — 新品"
```

**Note:** saying only the server charset is correct is not enough. You must inspect column, table, connection/session, and driver charsets, API input/output, logs, and downstream systems.

### 7.2. Character units and byte units

```sql
-- MySQL; run on an approved lab database
SELECT
  CHAR_LENGTH(_utf8mb4'Chào 😊') AS character_count,
  LENGTH(_utf8mb4'Chào 😊')      AS byte_count;
```

`CHAR_LENGTH` counts characters according to MySQL string semantics; `LENGTH` counts bytes. A single emoji can consist of multiple code points depending on sequences/combining marks; do not assume one visual grapheme always equals one SQL character or one Java character.

### 7.3. Notes on VARCHAR and indexes

`VARCHAR(255)` usually limits by character count, but memory/index limits may be governed by actual byte count. With `utf8mb4`, a character can occupy up to 4 bytes; index key limit rules depend on the InnoDB row format/engine version. When changing charsets:

- Check index key lengths and prefix index rules.
- Check total row size, varchar/text columns, and generated indexes.
- Do not blindly shorten usernames to 191 characters just because of outdated MySQL habits; evaluate the actual current engine/version and schema.
- For Vietnamese names, test diacritics, combining characters, emoji, and actual sorting.

## 8. Diagnostic command set for MySQL charset/collation

**Read metadata only**, without modifying global parameters:

```sql
SELECT VERSION() AS mysql_version;

SHOW VARIABLES LIKE 'character_set%';
SHOW VARIABLES LIKE 'collation%';

SELECT
  @@character_set_server AS server_charset,
  @@collation_server AS server_collation,
  @@character_set_client AS client_charset,
  @@character_set_connection AS connection_charset,
  @@character_set_results AS results_charset,
  @@collation_connection AS connection_collation;

SELECT
  SCHEMA_NAME,
  DEFAULT_CHARACTER_SET_NAME,
  DEFAULT_COLLATION_NAME
FROM information_schema.SCHEMATA
WHERE SCHEMA_NAME = DATABASE();

SHOW CREATE TABLE customers;
SHOW FULL COLUMNS FROM customers;
```

The `customers` table only exists if you created it in the lab or have permission to inspect that schema; substitute an actual authorized table name. Do not log into production as admin solely to run diagnostic queries.

### 8.1. Listing columns with collations

```sql
SELECT
  TABLE_SCHEMA,
  TABLE_NAME,
  COLUMN_NAME,
  DATA_TYPE,
  CHARACTER_SET_NAME,
  COLLATION_NAME
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = DATABASE()
  AND CHARACTER_SET_NAME IS NOT NULL
ORDER BY TABLE_NAME, ORDINAL_POSITION;
```

The result helps identify `latin1`, `utf8mb3`, or `utf8mb4` columns whose collation differs from the baseline. Numeric/datetime columns have no charset or collation and therefore will not be listed.

### 8.2. Checking the connection

```sql
SELECT
  @@global.time_zone AS global_timezone,
  @@session.time_zone AS session_timezone,
  @@system_time_zone AS system_timezone,
  NOW(6) AS now_session,
  UTC_TIMESTAMP(6) AS now_utc;
```

`@@global.time_zone` may return `SYSTEM` or a configured value; do not mistake it for the actual UTC instant. `NOW()` follows the session time zone, whereas `UTC_TIMESTAMP()` returns UTC time according to the engine. Record the query timestamp and connection identity during investigations.

## 9. Choosing a collation based on business rules

Common suffixes in MySQL:

- **`_ci`:** case-insensitive according to the collation rules.
- **`_cs`:** case-sensitive according to the collation rules.
- **`_ai`:** accent-insensitive.
- **`_as`:** accent-sensitive.
- **`_bin`:** binary-flavored collation according to engine-specific semantics.
- **`0900`:** a MySQL 8.0 collation family based on the corresponding Unicode Collation Algorithm version, **not available on MySQL 5.7**.

A MySQL 8.0 example:

```sql
SELECT
  _utf8mb4'Minh' COLLATE utf8mb4_0900_ai_ci
    = _utf8mb4'minh' COLLATE utf8mb4_0900_ai_ci
      AS equal_ignore_case,

  _utf8mb4'Hoa' COLLATE utf8mb4_0900_ai_ci
    = _utf8mb4'Hòa' COLLATE utf8mb4_0900_ai_ci
      AS equal_ignore_accent;
```

This tests semantics **only on versions that support the collation**. Do not copy `utf8mb4_0900_ai_ci` into MySQL 5.7 or another engine. If the business requires Vietnamese and multiple languages, choose a collation after testing enough words, uppercase letters, diacritics, combining characters, and the actual database version.

### 9.1. The “accent-insensitive” trap for proper names

A `display_name` column using an accent-insensitive collation can be convenient for fuzzy searches; however, a `username` column with a UNIQUE constraint using the same collation could treat `Hoa`, `hoa`, and `Hòa` as identical values.

This is not just about “nice sorting”. **Collation can affect uniqueness and business correctness.** Display names, identifiers, usernames, emails, SKUs, and tokens may require different comparison rules.

### 9.2. Do not rely on DB collation alone to define identity

Some identity rules are highly specific:

- Emails have a domain part typically normalized differently from the local-part; do not automatically lowercase every address and assume it is always valid.
- Usernames may require case-insensitive but accent-sensitive matching.
- SKUs or external transaction IDs may require exact matching.
- User display names may need to preserve original Unicode and sort according to UI locale.

**Good design:** separate the original `display_value` from an application-managed `normalized_key` governed by versioned rules when business identity requires explicit normalization. Database collation must still align with the chosen UNIQUE constraints/indexes.

## 10. Unique indexes and collision risk when changing collation

Suppose an old table allowed two values `Minh` and `minh` because of a case-sensitive collation. When switching to a case-insensitive collation, they can become a **duplicate key** if the column has a UNIQUE constraint.

### 10.1. Detecting collisions before migration

With MySQL 8.0, if the `username` column has a compatible charset and target collation `utf8mb4_0900_ai_ci`:

```sql
SELECT
  username COLLATE utf8mb4_0900_ai_ci AS normalized_cmp,
  COUNT(*) AS occurrences
FROM users
GROUP BY username COLLATE utf8mb4_0900_ai_ci
HAVING COUNT(*) > 1;
```

`users` is an illustrative table. The query should be run on a replica/lab or during an authorized window; on large tables it can consume CPU and trigger scans/sorts. You must also check trailing spaces, Unicode normalization, locale-specific characters, and NULL values per business rules.

### 10.2. The right order of changes

1. Finalize the target collation and verify engine support.
2. Check for duplicates under the target semantics.
3. Make business decisions for duplicate records.
4. Normalize data according to policy and record an audit ID mapping.
5. Back up and test DDL on a clone/sandbox with comparable data.
6. Assess impacts on indexes, query plans, and APIs.
7. Migrate only when no unresolved collisions remain.
8. Re-run uniqueness/ordering tests after the change.

Do not run `ALTER TABLE` in production just to “see if a duplicate error happens”; failing after hours of rebuilding can cause locking, latency, and wasted resources.

## 11. Charset and collation at database/table/column levels

The examples below are for a **MySQL 8.0 lab** and require appropriate DDL privileges.

### 11.1. Creating a new table with explicit collation

```sql
CREATE TABLE lab_customers (
  id BIGINT PRIMARY KEY,
  display_name VARCHAR(200) NOT NULL,
  username VARCHAR(100) NOT NULL,
  created_at_utc DATETIME(6) NOT NULL,
  UNIQUE KEY uk_lab_customers_username (username)
)
DEFAULT CHARACTER SET utf8mb4
COLLATE utf8mb4_0900_ai_ci;
```

The table will use the target collation for text columns that do not override it; this dictates UNIQUE behavior. If `username` requires exact comparison, define a separate collation for that column or design a separate key.

### 11.2. Changing the database default

```sql
-- Example; replace <lab_database> with an approved name.
ALTER DATABASE lab_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_0900_ai_ci;
```

**Attention:** changing the database default does not automatically convert all existing tables/columns. It affects defaults when creating new objects according to engine rules. Check `SHOW CREATE TABLE` and `information_schema` to inspect existing columns.

### 11.3. Converting an existing table

```sql
-- DDL illustration only. DO NOT run in production without
-- backup, collision scan, locking/online DDL testing, and rollback plan.
ALTER TABLE lab_customers
  CONVERT TO CHARACTER SET utf8mb4
  COLLATE utf8mb4_0900_ai_ci;
```

A `CONVERT TO CHARACTER SET` statement can rebuild tables/indexes, alter column types under certain conditions, and cause locks, I/O spikes, replication lag, or even unique collision errors. Whether DDL can run online/in-place/instant depends on the specific engine/version/operation; **do not promise zero downtime merely because you use managed RDS**.

### 11.4. Choosing collation on a specific column

```sql
-- Design example for a new table; does not enforce a single table-wide collation.
CREATE TABLE lab_identifiers (
  id BIGINT PRIMARY KEY,
  display_name VARCHAR(200)
    CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci,
  external_code VARCHAR(80)
    CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_as_cs,
  UNIQUE KEY uk_external_code (external_code)
);
```

`utf8mb4_0900_as_cs` is also a MySQL 8.0 collation; verify the supported list and actual semantics. If `external_code` is a token requiring **byte-exact** matching, use `VARBINARY` or an appropriate data convention rather than assuming accent/case sensitivity equals byte identity.

## 12. Diagnosing encoding errors and mojibake

If the UI displays `Nguyá»…`, UTF-8 data may have been misdecoded as another encoding **before writing** or **when reading**. Once bytes have been corrupted and written as a new string, changing `character_set_server=utf8mb4` will not automatically restore the original name.

### 12.1. Points where errors can occur

```mermaid
flowchart LR
    Browser["Browser UTF-8 input"] --> API["HTTP request/JSON"]
    API --> Java["Java Unicode String"]
    Java --> Driver["JDBC encoding"]
    Driver --> Session["MySQL session charset"]
    Session --> Column["Column charset/collation"]
    Column --> Read["Read through JDBC"]
    Read --> JSON["JSON response"]
    JSON --> UI["UI rendering"]
```

Any point can introduce corruption if decoding/encoding is mismatched, if middleware transcodes text, or if data was already corrupted previously.

### 12.2. Inspecting bytes without modifying data

```sql
SELECT
  id,
  display_name,
  HEX(display_name) AS stored_hex,
  LENGTH(display_name) AS stored_bytes,
  CHAR_LENGTH(display_name) AS sql_characters
FROM lab_customers
WHERE id = 1;
```

Compare against a known-good input string safely captured by Java/HTTP (without leaking PII into shared logs). `HEX` helps inspect the representation but does not pinpoint where corruption occurred; cross-check the ingestion pipeline and data versions.

### 12.3. Do not fix mojibake with an unconditional bulk CONVERT

Single-corrupted, double-corrupted, and valid data can coexist in the same table. Approach:

1. Classify the sources and time ranges of corruption.
2. Sample rows and verify byte origin or backup copies.
3. Build an idempotent migration tool targeting only eligible rows.
4. Verify before/after state, checksums, and rollback capability.
5. Fix the encoding bug at the source before running backfill.

Do not change column charset/collation merely to “fix display” when stored bytes are already wrong; doing so can easily corrupt currently valid data.

## 13. Session charset and JDBC driver

MySQL maintains variables such as:

- `character_set_client`: how the server interprets bytes sent by the client in text protocol contexts.
- `character_set_connection` and `collation_connection`: handling of certain expressions/string literals.
- `character_set_results`: how the server returns text results.
- Server/database/table/column charset: storage and schema rules.

Inspect them with:

```sql
SELECT
  @@character_set_client,
  @@character_set_connection,
  @@character_set_results,
  @@collation_connection;
```

For Java applications, use a **supported MySQL Connector/J version**, configure the datasource/connection properly, and let the driver negotiate Unicode correctly. Do not manually inject `SET NAMES latin1` or arbitrarily alter session encoding after the driver has connected.

### 13.1. Should `characterEncoding=UTF-8` be added to the JDBC URL?

Different Connector/J versions support different charset/connection handling parameters. Do not copy a URL from Java 8/MySQL 5.7 to Java 21/MySQL 8.0 without checking the Connector/J documentation. **Prioritize ensuring columns are `utf8mb4`, using a compatible modern driver, and running integration tests with 4-byte characters.**

### 13.2. SQL literals and prepared statements

Always use prepared statements/bind parameters via JDBC/JPA; this prevents SQL injection and avoids Unicode and timestamp escaping/quoting bugs. Avoid concatenating SQL strings with user data.

## 14. Time zones: three data concepts not to confuse

**Time zone** is not merely “add seven hours”. There are at least three distinct concepts:

1. **Instant:** an absolute point on the UTC timeline, e.g. `2026-11-29T02:00:00Z`.
2. **Local date-time:** calendar date and wall-clock time **without an attached zone/offset**, e.g. `2026-11-29 09:00`.
3. **Zoned date-time:** local date-time paired with an IANA zone, e.g. `2026-11-29 09:00 Asia/Ho_Chi_Minh`, from which an instant is determined when zone rules are unambiguous.

Additionally, **LocalDate** represents birth dates, holidays, or scheduled calendar delivery dates, which should not arbitrarily be turned into an instant at 00:00 UTC.

### 14.1. Example of 09:00 in Vietnam

```text
Local business wall time: 2026-11-29 09:00
Zone:                     Asia/Ho_Chi_Minh
Offset at that time:      +07:00

Instant UTC:              2026-11-29T02:00:00Z
```

In markets with daylight saving time (DST), offsets change across dates. Do not store `UTC+7` as a substitute for IANA zones globally. Also do not assume a local wall time always maps to exactly one instant; on DST transition days, a local time may not exist or may occur twice.

### 14.2. What should be stored by business use case?

| Use case | Data to retain | Example Java type |
| --- | --- | --- |
| Event “when was payment completed?” | UTC instant | `Instant` |
| Token expiration | UTC instant | `Instant` |
| Meeting scheduled at 09:00 Hanoi time | Local date-time + IANA zone | `LocalDateTime` + `ZoneId` |
| Daily recurrence at 09:00 local time | Local time + zone + recurrence rule | `LocalTime` + `ZoneId` |
| Date of birth | Local calendar date | `LocalDate` |
| End-of-month market report | Time range computed in market zone then converted to UTC | `ZonedDateTime` → `Instant` |

**Some invoices have an “issue date” defined as a local calendar date**, not merely a timestamp; document the business rule explicitly.

## 15. MySQL `TIMESTAMP` and `DATETIME`

Two easily confused types:

| Property | MySQL `TIMESTAMP` | MySQL `DATETIME` |
| --- | --- | --- |
| Time zone handling | MySQL converts according to session time zone on write/read | Stores date/time components without interpreting a zone |
| Stores IANA zone name? | No | No |
| Best suited for | Instants within supported range when mapped properly | Local date-time or UTC-by-convention |
| Range | Restricted by engine/version, traditionally around 1970–2038 | Wider calendar range in MySQL |
| Common mistake | Reading from a different session zone and seeing the hour “shift” | Assuming the column enforces UTC without a convention |

**Do not assume `DATETIME` automatically stores UTC.** It stores the supplied date-time components; if an app in `Asia/Ho_Chi_Minh` writes 09:00 and another system reads it as 09:00 UTC, the result is off by 7 hours. Conversely, `TIMESTAMP` converts based on the session time zone, though drivers/ORMs may apply their own rules when mapping Java types.

### 15.1. Testing with two session time zones

MySQL lab example (single connection, sequential steps):

```sql
CREATE TABLE lab_time (
  id INT PRIMARY KEY,
  ts_value TIMESTAMP(6) NOT NULL,
  dt_value DATETIME(6) NOT NULL
);

SET SESSION time_zone = '+00:00';

INSERT INTO lab_time(id, ts_value, dt_value)
VALUES (1, '2026-11-29 02:00:00', '2026-11-29 02:00:00');

SELECT id, ts_value, dt_value FROM lab_time;

SET SESSION time_zone = '+07:00';

SELECT id, ts_value, dt_value FROM lab_time;

-- At the end of the lab, restore the session to its initial state
-- or close the connection instead of returning a modified session to the pool.
```

Expected behavior: under the `+07:00` session, `ts_value` displays around `09:00`, while `dt_value` remains `02:00`. This demonstrates **MySQL session conversion**, not the full Spring/JDBC-to-JSON serialization behavior. Test further through the actual driver.

### 15.2. The year 2038 limit

For MySQL `TIMESTAMP`, the supported time range is narrower than `DATETIME` and traditionally unsuitable for far-future business dates (such as contract expiration in 2050) across many versions. Check the **exact range for your engine/version**, and choose `DATETIME(6)` or another suitable type with a UTC convention when storing instants beyond `TIMESTAMP` limits.

### 15.3. Fractional second precision

`TIMESTAMP(6)` and `DATETIME(6)` store microseconds in MySQL. Java `Instant` can represent nanoseconds; if stored in a column supporting only microseconds, the returned value may differ in nanoseconds. Test round-trip behavior and avoid exact nanosecond assertions if the database rounds/truncates per driver/engine behavior.

## 16. RDS MySQL time zone: server, global, session

Run:

```sql
SELECT
  @@global.time_zone AS global_tz,
  @@session.time_zone AS session_tz,
  @@system_time_zone AS system_tz,
  NOW(6) AS now_session,
  UTC_TIMESTAMP(6) AS now_utc;
```

- `@@global.time_zone` is the default value applied to new sessions depending on engine mechanics.
- `@@session.time_zone` is the value for the current connection.
- `@@system_time_zone` reflects the engine's system time zone, not necessarily the business time zone.
- `NOW()` reflects the session time zone.
- `UTC_TIMESTAMP()` uses UTC.

**Recommended policy for distributed systems:** standardize on **UTC for event instants** across apps, database connections, logs, and API payloads wherever feasible; convert to user zones only in the presentation/business layer. This is a design convention and does not mean every date-time field must be a UTC instant (for example birth dates or local recurring schedules).

### 16.1. Configuring session time zone for a pool

Session SQL example for MySQL:

```sql
SET SESSION time_zone = '+00:00';
```

This can be applied via HikariCP connection initialization when appropriate, provided you verify driver behavior, connection reuse/failover, and privileges. Using the `+00:00` offset avoids depending on named time zone tables for this command; when computing date-times in an IANA zone (with DST), perform calculations in Java using `ZoneId` and an up-to-date timezone database.

### 16.2. Do not arbitrarily change session time zone per request

Suppose request A sets `+07:00` to execute a query and returns the connection to the pool. Request B may borrow the same connection, assume it is UTC, and store an incorrect `TIMESTAMP`. If per-user timezone handling is required:

1. Keep JDBC sessions consistently in UTC.
2. Query using UTC instants.
3. Convert zones in Java when building responses/schedules.
4. If changing the session is unavoidable, guarantee a verified reset mechanism even on exceptions; this design is more complex.

## 17. Java time API: choosing types by meaning

### 17.1. Common types

| Java type | Meaning | Do not use instead of |
| --- | --- | --- |
| `Instant` | Absolute UTC point in time | Birth date / local schedule without zone |
| `OffsetDateTime` | Local date-time with offset | Full zone with future DST rules |
| `ZonedDateTime` | Local date-time with `ZoneId` | DB column expecting zone storage if DB drops metadata |
| `LocalDateTime` | Calendar date-time without zone | Instant without an explicit convention |
| `LocalDate` | Calendar date | Timestamp of an event |
| `LocalTime` | Time of day | Absolute point in time |

### 17.2. Converting in the presentation layer

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public final class TimePresentation {
    public static ZonedDateTime viewInVietnam(Instant eventTime) {
        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
        return eventTime.atZone(zone);
    }
}
```

If the client is in New York, use `ZoneId.of("America/New_York")` and DST rules for that specific instant. Do not hardcode `plusHours(7)` or `minusHours(5)` across markets.

### 17.3. JSON APIs

Prefer transmitting instants with explicit offset/zone via ISO 8601, for example:

```json
{
  "orderId": "o-001",
  "paidAt": "2026-11-29T02:00:00Z",
  "scheduledLocal": "2026-12-01T09:00:00",
  "scheduledZone": "Asia/Ho_Chi_Minh",
  "invoiceDate": "2026-11-29"
}
```

A string `2026-11-29T09:00:00` without an offset/zone suffix is a **LocalDateTime** and must not be assumed by clients to be UTC. For business schedules, store the zone ID alongside it; storing only `+07:00` loses DST rules for other dates.

## 18. Spring Boot, Hibernate/JPA, and Connector/J

### 18.1. Reference configuration

```properties
spring.datasource.url=¤{DB_JDBC_URL}
spring.datasource.username=¤{DB_USER}
spring.datasource.password=¤{DB_PASSWORD}

spring.datasource.hikari.maximum-pool-size=8
spring.datasource.hikari.connection-timeout=3000

# MySQL: set time_zone on each new connection if applicable over JDBC.
spring.datasource.hikari.connection-init-sql=SET time_zone = '+00:00'

# Use only when the running Hibernate version supports the intended semantics.
spring.jpa.properties.hibernate.jdbc.time_zone=UTC

# Let Flyway/Liquibase manage the schema instead of auto-changing in production runtime.
spring.jpa.hibernate.ddl-auto=validate
```

**Do not treat this as a copy-paste production configuration:** driver versions, Hibernate versions, database engines, and Java `Instant`/`OffsetDateTime` mapping behavior vary. `hibernate.jdbc.time_zone` is only part of JDBC temporal binding; it **does not replace** session time zone control, domain typing, and round-trip tests. When using PostgreSQL, do not use MySQL-specific init SQL without adjusting syntax/behavior.

### 18.2. JDBC driver time-zone settings

MySQL Connector/J offers time zone configuration options (such as `connectionTimeZone`, `forceConnectionTimeZoneToSession`, `preserveInstants` in corresponding versions). Exact names and semantics must be verified against the **Connector/J version in use**. Do not combine properties copied from disparate blog posts assuming all combinations are compatible.

Verification procedure:

1. Pin the exact Connector/J version.
2. Decide whether the DB column is `TIMESTAMP(6)` or `DATETIME(6)`.
3. Decide whether the Java type is `Instant` or `LocalDateTime`.
4. Inspect `@@session.time_zone` through the actual datasource/connection.
5. Write an instant with a known UTC value, then read it back on the same connection and a new connection.
6. Verify from another MySQL client with a `+07:00` session.
7. Re-run after failover/pool reconnect.

### 18.3. Example Entity for an event instant

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.Instant;

@Entity
@Table(name = "orders")
public class OrderEntity {

    @Id
    private Long id;

    @Column(name = "paid_at_utc")
    private Instant paidAtUtc;

    // Getters/setters/constructors omitted to focus on mapping.
}
```

This is a JPA illustration class, **not migration DDL or a guarantee that Hibernate maps to a single fixed SQL type**. Engine/dialect and Hibernate versions may choose different JDBC types. Production must use explicit schema migrations and round-trip tests before finalizing column types.

### 18.4. UTC is not the JVM default timezone

In Java:

```java
Instant now = Instant.now(); // instant, independent of display zone
```

However, `LocalDateTime.now()` relies on the JVM's system default zone. A container running in UTC and a laptop in `Asia/Ho_Chi_Minh` will generate different local values for the same instant. If a local schedule is needed, specify `Clock` and `ZoneId` explicitly.

## 19. Lessons from PostgreSQL: do not copy MySQL configuration

**RDS for PostgreSQL** works differently:

- PostgreSQL uses a **database encoding** (typically UTF8) and collations/locales at database/column/expression levels depending on supported capabilities.
- A database's encoding is set at creation time and cannot simply convert all data via MySQL-style `ALTER DATABASE CHARACTER SET`.
- Clients have `client_encoding`.
- `timestamp without time zone` stores local date-time without storing a zone.
- `timestamp with time zone` (abbreviated `timestamptz`) represents an instant displayed according to session `TimeZone`; it **does not preserve the input's original IANA zone name**.
- PostgreSQL uses locale providers/collations, which may involve ICU and versions. Changing collation versions may require evaluating index rebuilds per engine guidance.

### 19.1. PostgreSQL diagnostic SQL

```sql
-- PostgreSQL, not MySQL
SHOW server_encoding;
SHOW client_encoding;
SHOW TimeZone;

SELECT
  current_setting('TimeZone') AS session_tz,
  now() AS instant_in_session_zone,
  now() AT TIME ZONE 'UTC' AS utc_wall_clock;

SELECT datname, datcollate, datctype
FROM pg_database
WHERE datname = current_database();
```

Some metadata queries depend on the PostgreSQL version; run with appropriate read privileges.

### 19.2. Testing timestamps on PostgreSQL

```sql
-- PostgreSQL lab
CREATE TABLE lab_pg_time (
  id integer PRIMARY KEY,
  instant_at timestamptz NOT NULL,
  local_at timestamp without time zone NOT NULL
);

SET TIME ZONE 'UTC';
INSERT INTO lab_pg_time VALUES (
  1,
  '2026-11-29 02:00:00+00',
  '2026-11-29 02:00:00'
);

SET TIME ZONE 'Asia/Ho_Chi_Minh';
SELECT * FROM lab_pg_time;
```

Expect `instant_at` to display in the `Asia/Ho_Chi_Minh` zone while `local_at` remains `02:00`. Do not use `timestamptz` assuming it retains the timezone string entered by the user; if you need the IANA zone for business schedules, store an additional `zone_id` column.

### 19.3. Collation in PostgreSQL

Differences can exist between database default collation, column collation, ICU providers, and libc locales; there is no 1-to-1 mapping to `utf8mb4_0900_ai_ci`. Some collations support different features or nondeterministic comparisons depending on version. When migrating between MySQL and PostgreSQL, re-test **ORDER BY, LIKE/ILIKE, UNIQUE, case folding, accent handling, and index behavior** against the target DB engine.

## 20. Time zones in analytics, reporting, and daily queries

Suppose a user asks: “Orders on November 29 in Vietnam time”.

Common mistake:

```sql
-- NOT automatically accurate if created_at_utc is stored in UTC
WHERE DATE(created_at_utc) = '2026-11-29'
```

This filters by the date components of the timestamp in the DB/session rather than the `Asia/Ho_Chi_Minh` calendar without conversion. Wrapping the column in a function can also defeat index usage.

### 20.1. Computing the UTC range in Java and querying by range

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

LocalDate businessDate = LocalDate.of(2026, 11, 29);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant start = businessDate.atStartOfDay(zone).toInstant();
Instant end = businessDate.plusDays(1).atStartOfDay(zone).toInstant();
```

Then execute the query:

```sql
-- :startUtc and :endUtc are bound by Java using verified mapping.
SELECT id, created_at_utc
FROM orders
WHERE created_at_utc >= :startUtc
  AND created_at_utc <  :endUtc;
```

Using a **half-open interval** avoids millisecond/microsecond edge bugs and works well with indexes when the query planner can use them. A DST transition day can be 23 or 25 hours long; compute `start` and `end` via `ZoneId` rather than always adding 24 hours.

### 20.2. Choosing the reporting zone

You must define whose timezone “day” belongs to: the user, tenant, store, country, RDS server, or UTC. For instance, by law/contract an invoice date may be the merchant's local date. This rule is a business decision; do not arbitrarily rely on `@@system_time_zone`.

## 21. Migration plan on a live production system

Changing charset, collation, or temporal models may require updating **data and code together**. Clicking in the parameter UI alone is insufficient.

### 21.1. Phase 0 — Discovery

- Inventory engine versions, tables, collations, indexes, and unique constraints.
- Measure row counts/sizes and read/write throughput.
- Classify text/identity/search columns and temporal columns by semantic meaning.
- Sample Vietnamese Unicode, emoji, Unicode normalization, and potential duplicate collisions.
- Identify data sources containing mojibake or invalid dates.
- Verify configured backup/PITR and RPO/RTO targets rather than guessing.
- Check read replicas, downstream ETL/CDC/search pipelines, and stored procedures.
- Catalog SQL queries affected by collation or `DATE()`.

### 21.2. Phase 1 — Target specification

Example standard:

```text
Database engine: approved RDS MySQL version
New text columns: CHARACTER SET utf8mb4
New text collation: selected per business semantics
Event timestamps: UTC instants with explicit Java mapping
Business local schedule: LocalDateTime + IANA ZoneId
Connection session time_zone: +00:00
Change control: reviewed, tested, rollback plan
```

Do not pick a single collation for all columns without reviewing codes, tokens, usernames, and `display_name`. Document the exact semantics of each business-critical column.

### 21.3. Phase 2 — Preflight and backup

- Create a valid restore point/backup.
- Test restoring into an isolated environment; confirm data and queries work.
- Scan for collisions under the target collation and resolve them with approval.
- Dry-run DDL on a sufficiently large clone/instance to estimate lock time, duration, and I/O.
- Define a maintenance window if DDL cannot safely execute online.
- Review replica lag and binlog/CDC consumer compatibility.
- Define abort thresholds based on 5xx errors, p95 latency, lock waits, CPU/IOPS, and replication lag.

### 21.4. Phase 3 — Compatible app/schema rollout

- If changing temporal types, consider adding a new column instead of modifying in place.
- Perform controlled dual-writes to old/new columns or backfill via an idempotent job.
- Switch reads to the new column once data reconciliation is verified.
- Test with multiple code versions running concurrently during rolling/canary deployments.
- Do not change connection timezones simultaneously with a mass timestamp update before confirming how historical data was interpreted.
- After stabilization, drop the old column in a separate contract phase.

### 21.5. Phase 4 — Cutover, observation, rollback

- Record the UTC timestamp of the change and a parameter snapshot.
- Verify schema metadata and session variables from application instances.
- Compare data checksums/samples and uniqueness/ordering queries.
- Monitor errors, slow queries, connections, locking, and replica lag.
- Roll back code/config first if needed; DDL/data rollback must follow its own dedicated strategy.
- Do not unconditionally restore an old database backup if doing so would discard valid transactions committed after cutover.

## 22. Operational metrics after changing charset/collation

Impacts may not surface immediately as SQL exceptions. Monitor:

| Group | Signals | Why |
| --- | --- | --- |
| API | 4xx/5xx, validation errors, p95/p99 | Old and new data may be interpreted differently |
| SQL | Slow query count, latency, rows examined | Collation/index/query plan changes |
| Locks | Metadata locks, row lock waits/deadlocks | DDL/rebuilds and migrations |
| Compute | CPU, memory, buffer pool hit rate, I/O | Conversions/index rebuilds can be heavy |
| Connections | Active connections, pool timeouts | Parameter apply/restart may drop connections |
| Replication | Replica lag, binlog/CDC errors | DDL or data backfills generate load |
| Data | Unicode failures, duplicate keys, timestamp drift | Data correctness |
| HA | Failover/reconnect behavior | Session time zone and driver config after reconnect |
| Billing | IOPS/storage/backup/instance upsizing | Migrations may require temporary capacity |

### 22.1. Query plans after changing collation

If a `VARCHAR` column uses a different collation than a literal/parameter, or a query triggers implicit collation conversions/casts, the optimizer may select an inferior plan. Compare `EXPLAIN` before and after for critical business queries. Do not assume switching from accent-insensitive to case-sensitive always improves or degrades performance; measure against actual indexes and data distribution.

### 22.2. Impact on read replicas and failover

Each reader/replica must have parameter behavior compatible with the RDS-supported topology; check setting propagation policies, DDL replication, and separate session initialization. If the app uses read/write splitting, identical SQL sorting/filtering queries can yield different results across heterogeneous environments. Failover establishes new connections, so driver/session settings must be tested across primary switches.

## 23. Security, access control, and auditing

Although the focus is charset/timezone, parameter changes affect security:

- Permissions to modify RDS parameters, restart, or clone/backup must be role-restricted.
- Developers typically only need read-only diagnostic SQL access in staging, not production RDS admin privileges.
- Audit changes through appropriate Alibaba Cloud governance mechanisms, recording tickets and UTC timestamps.
- Never log full JDBC URLs containing passwords or DB credentials.
- Never include raw Unicode PII in bug reports or shared traces; use synthetic data.
- Access RDS via private VPC, TLS, and least-privilege SQL users.
- Separate the DDL/migration role from the runtime app user; the app does not need `ALTER` in production.
- Before exporting dumps/restores for collation testing, apply data masking and retention policies.
- For transaction records, wrong time zones and timestamps can create legal/compliance consequences; maintain traceable corrections rather than silent edits.

### 23.1. Costs go beyond “free” parameter edits

Changing a parameter in the Console may not create a direct fee line item, but migration and testing can consume:

- RDS compute/IOPS during index rebuilds.
- Storage for duplicated tables, temporary files, binlogs, and backups.
- Runtime costs for clone/staging instances.
- Replica lag mitigation and temporary spec upgrades.
- Network/egress if exporting/importing data or using external ETL.
- Monitoring/log storage.
- Business disruption from locking or incorrect results.

Estimate using current Region/instance type/edition pricing instead of assuming a flat fixed cost.

## 24. Lab 1 — Capturing parameter and schema baselines

**Prerequisites:** an authorized RDS MySQL lab, or an independent MySQL 8.0 sandbox with synthetic data. Do not perform global parameter changes or DDL in production. If you lack access to a real RDS instance, you may run read-only SQL on a compatible MySQL sandbox, noting differences from Alibaba Cloud managed behavior.

### 24.1. Recording environment metadata

```text
Environment: staging-lab
RDS engine/version: <actual observed>
Region: <actual observed>
DB name: <approved lab schema>
Application version: <Git SHA/build ID>
Driver version: <Connector/J version>
Timezone policy: UTC for instants
Collation policy: approved per business column
```

### 24.2. Running diagnostic read queries

```sql
SELECT VERSION();
SHOW VARIABLES LIKE 'character_set%';
SHOW VARIABLES LIKE 'collation%';

SELECT
  @@global.time_zone,
  @@session.time_zone,
  @@system_time_zone,
  NOW(6),
  UTC_TIMESTAMP(6);

SELECT
  SCHEMA_NAME,
  DEFAULT_CHARACTER_SET_NAME,
  DEFAULT_COLLATION_NAME
FROM information_schema.SCHEMATA
WHERE SCHEMA_NAME = DATABASE();
```

Expected outcome: learners identify where **server/database/session** differ, rather than copying `SYSTEM` and concluding all timestamps are stored “in the system time zone”.

### 24.3. Inspecting RDS configuration

In the Console/API under valid permissions:

1. Inspect the RDS instance's current parameter configuration/template.
2. Record viewable/editable parameters, effective values, defaults, and restart requirements when shown.
3. Cross-check with `SHOW VARIABLES` on an actual connection.
4. **Do not modify global parameters** in the lab without an approved scope and rollback plan.
5. Assess the risk if `character_set_server` changes while legacy schemas remain `latin1`.

## 25. Lab 2 — Unicode, collation, and UNIQUE

**Run only on a MySQL 8.0 lab database/table where DDL is allowed**; avoid real user data.

### 25.1. Creating a sample table

```sql
CREATE TABLE lab_people (
  id INT PRIMARY KEY,
  display_name VARCHAR(200) NOT NULL,
  username VARCHAR(100) NOT NULL,
  UNIQUE KEY uk_lab_username (username)
)
DEFAULT CHARACTER SET utf8mb4
COLLATE utf8mb4_0900_ai_ci;

INSERT INTO lab_people (id, display_name, username)
VALUES (1, 'Nguyễn Thị Hòa 😊', 'Minh');

SELECT
  id, display_name, username,
  CHAR_LENGTH(display_name) AS char_len,
  LENGTH(display_name) AS byte_len,
  HEX(display_name) AS bytes_hex
FROM lab_people;
```

### 25.2. Testing equality differences

```sql
SELECT
  _utf8mb4'Minh' COLLATE utf8mb4_0900_ai_ci
    = _utf8mb4'minh' COLLATE utf8mb4_0900_ai_ci AS eq_case,

  _utf8mb4'Hoa' COLLATE utf8mb4_0900_ai_ci
    = _utf8mb4'Hòa' COLLATE utf8mb4_0900_ai_ci AS eq_accent;
```

Next, attempt inserting `username='minh'`:

```sql
-- Expected to be rejected by UNIQUE under a case-insensitive collation.
INSERT INTO lab_people (id, display_name, username)
VALUES (2, 'Người thử 2', 'minh');
```

**Do not treat the unique error as a database bug.** It demonstrates the semantics of the chosen collation; business decisions must be intentional. If the lab engine does not support `0900`, do not substitute an arbitrary collation name; choose a compatible one, document the difference, and re-verify results.

### 25.3. Expected observations to record

| Test | Expected result |
| --- | --- |
| Vietnamese Unicode and emoji | No `?` or mojibake |
| `LENGTH` vs `CHAR_LENGTH` | Can differ due to multi-byte encoding |
| Case-insensitive comparison | `Minh` and `minh` compare equal under the example collation |
| Accent-insensitive comparison | `Hoa` and `Hòa` can compare equal under the example collation |
| UNIQUE username | Rejects values differing only by case under the collation |
| HEX | Enables inspection of stored bytes |
| Table/column metadata | Shows `utf8mb4` and the created collation |

## 26. Lab 3 — Session time zone and Spring Boot round-trip

### 26.1. MySQL lab

```sql
CREATE TABLE lab_events (
  id INT PRIMARY KEY,
  occurred_ts TIMESTAMP(6) NOT NULL,
  occurred_dt DATETIME(6) NOT NULL
);

SET SESSION time_zone = '+00:00';

INSERT INTO lab_events VALUES (
  1,
  '2026-11-29 02:00:00.000000',
  '2026-11-29 02:00:00.000000'
);

SELECT @@session.time_zone, occurred_ts, occurred_dt
FROM lab_events;

SET SESSION time_zone = '+07:00';

SELECT @@session.time_zone, occurred_ts, occurred_dt
FROM lab_events;
```

Expected: displayed `TIMESTAMP` shifts with the session offset, while `DATETIME` stays unchanged. This is an engine demo, **not the complete JDBC driver behavior**.

### 26.2. Spring Boot integration test

Create a test that persists `Instant.parse("2026-11-29T02:00:00Z")` and reads it back using a MySQL datasource configured for UTC. Verify:

1. Returned epoch or instant matches within supported precision.
2. Connection session time zone is correct, including after reconnect/pool replacement.
3. JSON API returns `Z` or an explicit offset.
4. UI displays `09:00` when `Asia/Ho_Chi_Minh` is selected.
5. Local-date report queries use UTC boundaries instead of arbitrarily wrapping `DATE(utc_col)`.
6. Change the JVM/container timezone in the lab and verify the app still preserves the instant.
7. Simulate a schedule in `America/New_York` across a DST transition day without using a fixed offset.
8. Test error paths, JDBC reconnects, and transaction retries.

### 26.3. Protecting the connection pool

After running `SET SESSION time_zone = '+07:00'` in a lab SQL client, close the client or restore the value before reusing it. **Never run this command on a connection borrowed from HikariCP and return it to the pool without resetting**, or subsequent tests/requests may receive a polluted session.

## 27. Lab 4 — Testing parameter changes and rollback scenarios

If the RDS lab permits changing a **non-destructive** parameter and operations approves:

1. Select a parameter from the lab allowlist with documented dynamic/static behavior.
2. Record the current value, RDS operation/event ID, and UTC timestamp.
3. Read runtime values from both existing and new sessions.
4. Apply the value via the official Console/API, rather than superuser SQL if disallowed by the managed service.
5. Inspect pending/effective parameter status and events.
6. If a restart is required, execute it within a maintenance window **in the lab only**, with a reconnect/recovery plan ready.
7. Measure application success rates, RDS connections, and query latency.
8. Roll back the value to baseline; re-verify server, session, and app behavior.
9. Document all discrepancies between expected and actual behavior.

Do not force a restart/failover in the lab if the environment does not permit it. The goal is understanding the change lifecycle and evidence gathering, not causing disruption.

## 28. Common incidents and troubleshooting guide

| Symptom | Likely cause | Check first |
| --- | --- | --- |
| Emoji turns into `?` | Column/connection uses unsupported charset or bad conversion | Schema, connection charset, input bytes |
| String shows `Nguyá»…` | Misdecoded UTF-8 or already corrupted data | `HEX`, ingest/export pipeline, backups |
| `Unknown collation: utf8mb4_0900_ai_ci` | MySQL engine version does not support that collation | `SELECT VERSION()`, supported collations list |
| UNIQUE errors after collation change | Previously distinct values now compare equal | Collision scan, business rules |
| `ORDER BY` differs from staging | Different collation/engine version/locale or data | Column metadata and query plan |
| Slow queries after conversion | Changed index/DDL plan/charset/collation | `EXPLAIN`, slow queries, CPU/IO |
| Java displays time shifted by 7 hours | Session timezone/driver/Java type conversion | `@@session.time_zone`, API payload, round-trip |
| `TIMESTAMP` hour shifts on `SET time_zone` | MySQL session-based conversion | Distinguish instant vs `DATETIME` |
| Cannot store 2050 invoice date | MySQL `TIMESTAMP` range limitation | Use an appropriate type for the engine/version |
| App restarts after parameter change | Parameter apply triggered restart/HA event | RDS operation events, JDBC reconnect |
| Old sessions differ from new sessions | Global vs session values, HikariCP pool reuse | Query per-connection session state |
| RDS connection errors after scaling | Too many connections or timeouts | `max_connections`, Hikari pool × replicas |
| Reports show wrong calendar day | Using UTC date instead of local business zone | Compute UTC start/end via `ZoneId` |
| Duplicate or missing hours during DST | `LocalDateTime` lacks zone/resolution policy | IANA zone, business disambiguation |
| Replica returns different results | Config/schema/version drift | Parameter snapshot, column metadata, replication state |
| DDL causes API timeouts | Metadata locks / index rebuilds | Lock waits, online DDL strategy, rollback |
| Unicode corrupted after restore to new DB | Different dump/import encoding or collation | Dump metadata, target version, parser flags |
| “Fixing” by changing server charset still fails | Existing data is already corrupted | Root cause + controlled backfill |

### 28.1. Fast triage workflow

1. Confirm **engine, version, Region, instance ID, and deployment version**.
2. Ask whether the issue involves **character storage**, **comparison/sorting**, **displayed time**, or **performance/connectivity**?
3. If characters: inspect input/API JSON, JDBC charset, column metadata, and `HEX` stored bytes.
4. If collation: check column and expression collations; scan for unique collisions.
5. If time: identify the Java domain type, session `time_zone`, JSON offset, and business zone.
6. If post-parameter change: check effective/restart status, session drift, and control plane events.
7. Compare production against staging using read-only queries that include version info.
8. Fix the minimal root cause, run round-trip tests, and avoid mass updates without backups.
9. Document decisions and outcomes so other services avoid repeating the issue.

## 29. Production checklist

- [ ] Accurately document Alibaba Cloud RDS engine/version/edition/Region and owner.
- [ ] Baseline parameter configuration/template and backup/restore plan exist.
- [ ] Dynamic/static/managed behavior of parameters is verified for the engine version.
- [ ] No charset/timezone/global variable changes occur without change approval.
- [ ] Appropriate UTF-8 strategy in place; use `utf8mb4` on MySQL when compatible.
- [ ] Database/table/column charsets and collations are inventoried, not just server defaults.
- [ ] Collations are chosen per semantics of display names, usernames, emails, SKUs, and identifiers.
- [ ] Unique collision scan completes before converting indexed columns.
- [ ] `ORDER BY`/`GROUP BY`/`DISTINCT`/`LIKE` queries and indexes are tested after collation changes.
- [ ] Vietnamese names, emoji, combining marks, and multilingual data are covered by tests.
- [ ] No new mojibake occurs; backfills for legacy data include auditing/rollback.
- [ ] JDBC driver and Hibernate versions/temporal mappings are pinned and verified.
- [ ] Connection pool session timezone is verified as UTC for event instants.
- [ ] `LocalDateTime` is not used for instants without an explicit convention.
- [ ] Business local schedules store a zone ID when DST/locale matters.
- [ ] JSON APIs send explicit offsets/zones; do not unintentionally rely on the JVM default timezone.
- [ ] Daily reports compute boundaries from the business zone using sargable range queries.
- [ ] `TIMESTAMP` columns match business range and precision requirements.
- [ ] Restart/reconnect/failover and existing vs new session behavior are tested.
- [ ] DDL migrations estimate locking, I/O, storage, replica lag, and rollback.
- [ ] RDS runtime app roles have no unnecessary DDL/admin privileges.
- [ ] Dashboards for slow SQL, connections, lock waits, replication, and data correctness are ready.
- [ ] No secrets or personal data appear in logs or lab copies.
- [ ] Runbooks exist for charset errors, collation conflicts, and time zone drift.
- [ ] Clone/testing/backup/index-rebuild costs are estimated per Region/plan.

## 30. Review questions and capstone project

1. How does a parameter group/template differ from runtime `SHOW VARIABLES`?
2. Why does changing `character_set_server` not automatically convert existing columns?
3. When does a parameter require a restart, and why can a connection pool hold old session state?
4. How does a charset differ from a collation?
5. Why might MySQL `utf8` fail to store certain emoji?
6. How do `LENGTH` and `CHAR_LENGTH` differ?
7. How can `_ai_ci` affect a UNIQUE constraint on `Hoa` vs `Hòa`?
8. When should different collations be used for `display_name` vs `external_code`?
9. Why should you not convert an entire table to another collation without scanning for collisions first?
10. Does `ALTER DATABASE ... COLLATE` convert all existing rows?
11. How do you distinguish mojibake corrupted on write from a display decoding error on read?
12. Why can a bulk `CONVERT` corrupt already valid data?
13. How does `Instant` differ from `LocalDateTime` and `ZonedDateTime`?
14. How do MySQL `TIMESTAMP` and `DATETIME` respond differently to `SET time_zone`?
15. Why must you consider MySQL `TIMESTAMP` range limits for a contract expiring in 2050?
16. How do `@@global.time_zone` and `@@session.time_zone` differ?
17. Why can changing session time zone during one request “pollute” a HikariCP pool?
18. Why is setting `hibernate.jdbc.time_zone=UTC` alone insufficient to guarantee correct mapping everywhere?
19. In PostgreSQL, does `timestamptz` store the input's IANA zone name?
20. Why should local-date reporting queries calculate a half-open UTC range instead of `DATE(utc_column)`?
21. Why can a DST transition day have a duration other than 24 hours?
22. How can collation/charset migrations impact performance, indexes, and replication?
23. When restoring RDS to another Region, what parameter/schema/session consistency checks are needed?
24. What costs arise when testing conversions on an RDS clone?
25. What conditions confirm that a parameter change succeeded in both the control plane and runtime?

**Capstone project:** A Java/Spring Boot ordering platform runs on ECS/ACK/SAE on Alibaba Cloud, with metadata in RDS MySQL and receipts in OSS. Customers enter Vietnamese names and emoji, register accounts via usernames, and trade across multiple markets. Production currently has a mix of `latin1`/`utf8mb3`/`utf8mb4` and inconsistent connection timezones. Design and deliver:

1. Diagnostic inventory SQL for engine/parameters/databases/tables/columns/sessions.
2. Specific charset/collation policies for `display_name`, `username`, SKU, and external ID.
3. Collision scan queries prior to rebuilding unique indexes.
4. A remediation plan for mojibake records that avoids corrupting valid data.
5. Storage strategies for event instants, business local schedules, and invoice dates.
6. Java time type mappings, JDBC/Hibernate configuration, and integration tests.
7. A phased migration roadmap covering backup/restore, canary rollout, and observability.
8. Impact assessment for RDS HA/replicas, API latency, lock waits, and costs.
9. Timezone reconciliation logic when displaying orders in Vietnam vs New York.
10. A rollback runbook if DDL or parameter changes trigger API errors.

**Passing criteria:** learners clearly distinguish **default vs effective configuration**, **encoding vs comparison**, and **instant vs local time**, prove behavior via SQL/JDBC tests, and establish a safe change process without data loss or excessive access privileges.

## 31. Official documentation to reference

Before touching production, prioritize documentation matching your exact **Alibaba Cloud RDS engine/version/edition/Region**:

- **Alibaba Cloud ApsaraDB RDS for MySQL — Parameters / Parameter Templates:** modifying parameters, apply semantics, restart requirements, defaults, limits, and auditing.
- **Alibaba Cloud RDS for PostgreSQL — Parameters / Configuration:** runtime parameters, restarts, and database encoding/locale.
- **Alibaba Cloud RDS Backup/Restore/High Availability:** backups, PITR, clones, read replicas, failover, and maintenance windows.
- **MySQL Reference Manual — Character Sets and Collations:** `utf8mb3`/`utf8mb4`, defaults, column/table/database metadata, Unicode collations.
- **MySQL Reference Manual — Date and Time Types / Time Zone Support:** `TIMESTAMP`, `DATETIME`, `time_zone` variables, `UTC_TIMESTAMP`, and ranges.
- **MySQL Connector/J Reference:** connection-time-zone properties, encoding, session initialization, Java time mappings.
- **PostgreSQL Documentation — Collation Support / Data Types / Date-Time Functions:** encoding, `timestamptz`, locales, ICU, timezone configuration.
- **Spring Boot / Hibernate / HikariCP Documentation:** datasource, connection initialization, JDBC time zone, schema migration, and validation.
- **Java SE java.time API:** `Instant`, `LocalDate`, `LocalDateTime`, `ZoneId`, `ZonedDateTime`, `Clock`.
- **Alibaba Cloud CloudMonitor / ActionTrail:** RDS resource monitoring, alarms, configuration changes, and auditing.

**Final principle:** RDS parameters govern part of **engine default behavior**, charset governs **character representation**, collation governs **comparison and uniqueness**, and timezone alongside Java types governs **how points in time are interpreted**. Every change must be verified end-to-end from the SQL engine through JDBC to the API and business layer; a “saved” setting in the Console is never proof by itself that data is accurate across every connection.
