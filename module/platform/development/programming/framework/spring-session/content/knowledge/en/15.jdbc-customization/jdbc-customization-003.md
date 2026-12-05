# Custom SQL and Syntax Differences Across Database Systems

Spring Session JDBC uses SQL to create, read, update, and delete sessions along with session attributes. The general data model consists of a metadata table and an attributes table, but each database management system can differ in binary data types, schema specification, row-limit syntax, upserts, locking, and initialization scripts. When deploying on PostgreSQL, MySQL, SQL Server, Oracle, or another JDBC-compatible database, you need to choose the right schema and understand the SQL used by the repository.

Custom SQL may be necessary when an organization uses custom table names, dedicated schemas, naming conventions, query optimization requirements, or a database not directly supported by Spring Session. However, modifying SQL must preserve the data contract and operation ordering expected by the repository. Changing a single statement without considering related reads, writes, cleanup, and transactions can result in sessions being created but unreadable, attributes being missed, or logout failing to clear all data.

## 1. SQL in Spring Session JDBC

Spring Session JDBC uses the repository to map Servlet session APIs to JDBC operations. Conceptually, the core operations include:

| Operation | Related Data | Purpose |
|---|---|---|
| Create session | Session table | Store ID, creation time, access time, and expiration duration |
| Read session | Session table and attributes table | Look up by session ID, then restore attributes |
| Update session | Session table | Update metadata and last access timestamp |
| Add/update attribute | Attributes table | Store bytes keyed by session and attribute name |
| Remove attribute | Attributes table | Remove an attribute from the session |
| Delete session | Both tables | Revoke the session and related attributes |
| Cleanup | Session table and cascade relation | Delete expired data on schedule |

The default table names are typically **SPRING_SESSION** and **SPRING_SESSION_ATTRIBUTES**. In the standard schema, the attributes table references the internal primary key of the session table. When customizing SQL or the schema, you must preserve this relationship and all constraints required by the repository.

Conceptual query example for reading a session:

~~~sql
SELECT PRIMARY_ID,
       SESSION_ID,
       CREATION_TIME,
       LAST_ACCESS_TIME,
       MAX_INACTIVE_INTERVAL,
       EXPIRY_TIME,
       PRINCIPAL_NAME
FROM SPRING_SESSION
WHERE SESSION_ID = ?;
~~~

The `?` character is a positional JDBC placeholder. The session ID value must be bound via `PreparedStatement` or the Spring JDBC API, not concatenated directly into the SQL string.

After obtaining `PRIMARY_ID`, the repository reads the attributes:

~~~sql
SELECT ATTRIBUTE_NAME, ATTRIBUTE_BYTES
FROM SPRING_SESSION_ATTRIBUTES
WHERE SESSION_PRIMARY_ID = ?;
~~~

This is a logical query description. The actual statements, number of reads, and batching behavior depend on the Spring Session version, repository, and database.

## 2. Distinguishing Schema, Table Name, and SQL Statement Configuration

Three types of customization are frequently confused:

| Customization Type | Example | Impact |
|---|---|---|
| Schema/DDL | Choosing PostgreSQL or SQL Server script, adjusting binary type per database | Defines structure of tables, columns, indexes, and foreign keys |
| Table name | Changing prefix or using tables in a dedicated schema | Changes the database objects accessed by the repository |
| SQL statement content | Changing query, cleanup, or write syntax | Changes how the repository executes JDBC operations |

Changing the schema script does not automatically mean runtime SQL statements are changed. Likewise, renaming a table does not automatically create the new table. DDL, table names, and repository configuration must be kept in sync.

Spring Boot has commonly used JDBC session properties:

~~~yaml
spring:
  session:
    jdbc:
      initialize-schema: never
      schema: classpath:db/session-schema.sql
      table-name: SPRING_SESSION
      cleanup-cron: "0 * * * * *"
~~~

- **initialize-schema** controls schema initialization according to the application's policy; the exact supported values depend on the Spring Boot version.
- **schema** points to the schema script to use if the application performs script-based initialization.
- **table-name** configures the session table name via the mechanism supported by Spring Session JDBC; the repository uses this name to construct related table names according to the version's convention.
- **cleanup-cron** controls the cleanup schedule using Spring cron syntax.

In production, DDL is usually managed using Flyway, Liquibase, or an organizational migration process, with an appropriate schema initialization policy set—typically disabling automatic initialization when the application runs. Do not let multiple instances simultaneously attempt to create or alter the schema at startup without a safe migration process.

Configuration property names and customization capabilities must be checked against your project's Spring Boot/Spring Session versions. Do not assume a configuration property exists identically in every version.

## 3. Using the Right Schema Script for Your Database System

Spring Session JDBC ships schema scripts tailored to supported database platforms. These scripts already account for data type and DDL syntax differences. You should start from the script for the exact database and library version, then place needed changes into managed migrations.

Parts that must remain compatible:

- Primary key of the session table.
- Unique constraint or unique index on the session ID.
- Indexes supporting expired session lookup and principal lookup if required by the repository.
- Composite primary key of the attributes table.
- Foreign key from the attributes table to the internal primary key of the session table.
- Data type large enough to store serialized attribute bytes.
- Column lengths sufficient for identifiers, attribute names, and principals required by the application.

You should not rewrite the entire schema from an online example and use it directly in production. The schema can vary across Spring Session versions and database systems. Compare the script bundled with your project's dependency artifact, verify the migration, and run integration tests against a real database.

## 4. Data Type Differences Across Database Systems

A major difference lies in the column storing serialized attribute data. This column must hold raw bytes, not a text string subject to arbitrary character encoding conversion.

| Database System | Common Binary Type | Notes |
|---|---|---|
| PostgreSQL | **BYTEA** | Suitable for storing binary data; use the corresponding PostgreSQL script |
| MySQL/MariaDB | **BLOB** or large-capacity variants | Pay attention to size limits, charset, and packet configuration |
| SQL Server | **VARBINARY(MAX)** | Can use large binary types; check row limits and driver behavior |
| Oracle | **BLOB** | LOBs may require binding/reading approaches appropriate for the driver and Spring JDBC |
| H2 | Binary large object or equivalent binary type | Typically used for testing; does not prove production SQL compatibility |

Session metadata typically stores timestamps as large integers (epoch milliseconds) and timeouts as seconds. This avoids differences across timestamp types, timezones, and date/time functions across databases. Do not change time columns to `TIMESTAMP` without also adjusting the repository's SQL and mappings.

Besides binary types, pay attention to:

- `CHAR`/`VARCHAR` lengths for session ID, principal, and attribute name.
- Case-comparison rules and collation.
- Integer types and how the JDBC driver maps them to Java.
- How the database stores Unicode strings.
- LOB types and how the driver transfers large data.

## 5. Schema Name Differences and Identifier Quoting

Schema names and identifier quoting rules are not uniform across database systems:

| Database System | Common Schema Qualification | Common Identifier Quoting |
|---|---|---|
| PostgreSQL | app.SPRING_SESSION | "SPRING_SESSION" |
| MySQL | app.SPRING_SESSION (database typically acts as schema) | **SPRING_SESSION** |
| SQL Server | dbo.SPRING_SESSION | [SPRING_SESSION] or double quotes when the corresponding setting is enabled |
| Oracle | APP.SPRING_SESSION | "SPRING_SESSION" |

Prefer simple table/column names without SQL keywords or spaces, and avoid relying on quoting. PostgreSQL folds unquoted identifiers to lowercase; quoted identifiers can be case-sensitive. A table created with a quoted uppercase name may not be found if runtime SQL references it differently.

If using a dedicated schema, ensure the database user has permissions on the schema and tables. With a connection pool, every connection must have a consistent search path or default schema. Do not test connectivity solely with an admin account, as the application may run under a user with narrower permissions.

## 6. Row-Limiting and Pagination Syntax Differences

Cleanup queries or maintenance tasks may need to process in batches to avoid deleting too much data in a single transaction. Row-limiting syntax varies:

| Database System | Result-Limiting Example |
|---|---|
| PostgreSQL | LIMIT 100 |
| MySQL | LIMIT 100 |
| SQL Server | TOP (100) or OFFSET ... FETCH NEXT ... |
| Oracle 12c+ | FETCH FIRST 100 ROWS ONLY |

PostgreSQL/MySQL query example:

~~~sql
SELECT SESSION_ID, EXPIRY_TIME
FROM SPRING_SESSION
WHERE EXPIRY_TIME < ?
ORDER BY EXPIRY_TIME
LIMIT 100;
~~~

SQL Server example:

~~~sql
SELECT TOP (100) SESSION_ID, EXPIRY_TIME
FROM SPRING_SESSION
WHERE EXPIRY_TIME < ?
ORDER BY EXPIRY_TIME;
~~~

Oracle 12c and later example:

~~~sql
SELECT SESSION_ID, EXPIRY_TIME
FROM SPRING_SESSION
WHERE EXPIRY_TIME < ?
ORDER BY EXPIRY_TIME
FETCH FIRST 100 ROWS ONLY;
~~~

These are illustrative SQL variants for batch read queries. Do not replace the standard cleanup query with a row-limited query arbitrarily. If batched cleanup is needed, ensure every batch makes progress, does not miss data, handles lock contention, and matches the repository's transaction semantics.

## 7. Upsert and Attribute Update Differences

When adding or updating an attribute, the repository needs to maintain a unique row per `SESSION_PRIMARY_ID` and `ATTRIBUTE_NAME` pair. Some databases support dedicated upsert syntax:

| Database System | Common Syntax |
|---|---|
| PostgreSQL | INSERT ... ON CONFLICT (...) DO UPDATE |
| MySQL/MariaDB | INSERT ... ON DUPLICATE KEY UPDATE |
| SQL Server | Can use controlled UPDATE followed by INSERT; MERGE requires careful evaluation |
| Oracle | Can use MERGE INTO or update/insert operations within a transaction |

PostgreSQL example:

~~~sql
INSERT INTO SPRING_SESSION_ATTRIBUTES
    (SESSION_PRIMARY_ID, ATTRIBUTE_NAME, ATTRIBUTE_BYTES)
VALUES (?, ?, ?)
ON CONFLICT (SESSION_PRIMARY_ID, ATTRIBUTE_NAME)
DO UPDATE SET ATTRIBUTE_BYTES = EXCLUDED.ATTRIBUTE_BYTES;
~~~

MySQL example:

~~~sql
INSERT INTO SPRING_SESSION_ATTRIBUTES
    (SESSION_PRIMARY_ID, ATTRIBUTE_NAME, ATTRIBUTE_BYTES)
VALUES (?, ?, ?)
ON DUPLICATE KEY UPDATE ATTRIBUTE_BYTES = VALUES(ATTRIBUTE_BYTES);
~~~

The examples above illustrate dialect differences. MySQL syntax may produce warnings or deprecations in newer versions for certain value-referencing forms; use syntax supported by your server version. With SQL Server, do not default to `MERGE` without reviewing concurrency issues and version bug history. Actual SQL statements must be tested against the target driver and database.

Not every Spring Session version allows replacing individual upsert statements via a configuration property. If the repository provides an SQL extension point in the version you are using, use that exact API. Otherwise, you need a custom repository or tested adapter instead of assuming a generic property like `spring.session.jdbc.sql.*` exists.

## 8. Cleanup SQL and the Difference Between Expiration and Physical Deletion

Spring Session JDBC stores the expiration timestamp in `EXPIRY_TIME`. An expired session must be treated as invalid when the repository looks it up, even if the row still exists before the next cleanup run.

Conceptual SQL to find expired sessions:

~~~sql
SELECT PRIMARY_ID, SESSION_ID
FROM SPRING_SESSION
WHERE EXPIRY_TIME < ?;
~~~

Conceptual SQL to delete:

~~~sql
DELETE FROM SPRING_SESSION
WHERE EXPIRY_TIME < ?;
~~~

If the attributes table foreign key is defined with `ON DELETE CASCADE`, the database automatically deletes attribute rows when the parent session row is deleted. If the schema lacks cascade, the repository or cleanup implementation must delete child records in the right order. Do not add or remove cascade without checking how the repository performs deletion.

Differences to consider:

- How the database locks rows when cleanup contends with requests updating sessions.
- Whether cleanup should be split into batches to avoid long transactions.
- Whether the index on `EXPIRY_TIME` is actually used in the execution plan.
- Whether the passed timestamp parameter uses the same epoch milliseconds unit.
- Whether the cleanup job runs concurrently across multiple instances and causes contention.

Do not replace the timestamp with a database function such as `NOW()` or `GETDATE()` if the repository logic currently passes epoch milliseconds from the application. Mixing timezones, timestamp types, and seconds/milliseconds units can delete sessions prematurely or keep them around too long.

## 9. Placeholders, Parameters, and JDBC Drivers

Spring JDBC typically uses positional `?` placeholders for parameters in SQL statements. Each question mark is bound in order. Do not concatenate input data such as session ID, principal name, or attribute name into the SQL string.

Example:

~~~java
String sql = """
    SELECT PRIMARY_ID, SESSION_ID, EXPIRY_TIME
    FROM SPRING_SESSION
    WHERE SESSION_ID = ?
    """;

SessionRow row = jdbcTemplate.queryForObject(
    sql,
    rowMapper,
    sessionId
);
~~~

Table and column names cannot be bound like regular values with placeholders. If a table name is configured dynamically, ensure it comes from trusted configuration, validate it against identifier rules, and quote it according to the dialect. Do not read table names from requests.

For LOB/BLOB values, how large data is bound can differ by driver. Check:

- Maximum session attribute size and packet/request limits.
- Streaming behavior versus buffering all bytes in the heap.
- How the driver handles `byte[]`, `Blob`, or `InputStream`.
- Transactions and stream/connection lifetimes.
- Handling of `NULL`, empty bytes, and large payloads.

Do not replace a binary column with text just to inspect data more easily. Converting raw bytes into strings can corrupt the serialization format.

## 10. When Should Runtime SQL Statements Be Replaced?

Before writing custom SQL, identify the exact problem:

| Need | Preferred Approach |
|---|---|
| Only renaming tables | Use the `table-name`/`tableName` configuration supported by the version |
| Changing schema or column types per database | Use a custom schema script and migrations |
| Selecting a supported dialect | Use the corresponding default schema and repository |
| Optimizing indexes | Measure execution plans; preserve constraints required by the repository |
| Changing the cleanup schedule | Configure cleanup cron if supported by the API/Boot version |
| Changing queries because the database is not yet supported | Check repository extension points; if insufficient, implement a custom repository |
| Adding hints/locking or specialized queries | Evaluate transactions and concurrency; use a tested custom repository |

Spring Session JDBC is not an ORM that generates SQL dynamically from a generic JPA dialect. The repository uses SQL statements designed for the databases/platforms supported by that version. Therefore, changing a Hibernate `Dialect` bean or JPA configuration does not change Spring Session's SQL.

If runtime SQL must be customized, inspect the source/API of the exact library version to see which statements can be replaced. Do not rely on internal method names or constants from an older version, as the API may have changed. When writing a custom repository, preserve all behaviors: create, find, update, delete, attribute persistence, principal lookup, expiration, and transactions.

## 11. Example Configuring a Custom Table Name and Schema Script

A Spring Boot configuration can point to a project-managed schema script:

~~~yaml
spring:
  session:
    jdbc:
      initialize-schema: never
      schema: classpath:db/spring-session-postgresql.sql
      table-name: APP_SESSION
      cleanup-cron: "0 */5 * * * *"
~~~

In production, if a migration tool already creates the schema, `initialize-schema: never` prevents the application from running the initialization script outside the process. The schema path must follow how Boot initializes schemas in the current version; if auto-initialization is disabled, the migration tool must reference the controlled script.

The actual table name and attributes table name are derived by the repository according to the version's supported convention. Before setting a custom prefix or name, verify the exact table names the repository queries. If tables are placed in a dedicated schema, verify schema qualification, search path, and database user permissions.

## 12. Migrating Databases or Changing Dialects

Moving from one database system to another is not merely changing the JDBC URL. Inventory:

1. Current Spring Session version and schema script.
2. Schema, table, index, constraint, and collation names.
3. Binary data types, column lengths, and how timestamps are stored.
4. Any customized runtime SQL and extension points in use.
5. Transaction isolation, lock timeout, connection pool, and driver version.
6. Active session data and the serializer in use.

Sessions typically have a relatively short TTL; during some migrations, an organization may choose to expire all old sessions and require users to log in again. If sessions must be preserved, establish a data migration plan and verify attribute byte compatibility. Do not simply copy the two tables with a migration tool and assume the new repository can read every row.

A controlled migration strategy:

- Build the new schema using the official script for the target database.
- Run integration tests for creating/reading/updating/deleting sessions on the new database.
- If sessions must be retained, migrate metadata and attribute bytes in the proper format and verify primary/foreign keys.
- Verify the count of active sessions and attribute rows after migration.
- Shift traffic in phases, avoiding having two systems write the same session ID to two unsynchronized stores.
- Have a rollback plan or proactively force re-login if data is incompatible.

## 13. Testing Custom SQL

Custom SQL must be tested against a real database or an accurately compatible environment. H2 can be useful for quick tests but does not fully represent the syntax, locking, LOB handling, collation, and transactions of PostgreSQL, MySQL, SQL Server, or Oracle.

A test matrix should include:

| Scenario | What to Verify |
|---|---|
| Schema initialization | Script runs on the target database and creates all constraints/indexes |
| Create session | Metadata row is written and ID is unique |
| Write multiple attributes | Child table stores all names and bytes |
| Read session | Attributes are deserialized properly |
| Update attribute | No duplicates created for the composite key |
| Remove attribute | Only the requested attribute is deleted |
| Logout/invalidate | Parent row and child data are deleted properly |
| Expiration cleanup | Expired sessions are cleaned up on schedule without deleting active sessions |
| Principal lookup | Query by principal returns multiple sessions accurately if present |
| Concurrent update | No data loss from faulty upsert/locking |
| Large LOB | Driver writes/reads bytes within expected limits |
| Multi-instance | Two instances read/write the same session via the same database |
| Migration | New SQL and schema can read previously written data |

Inspect execution plans for queries looking up by session ID, finding sessions by principal, and cleaning up by expiration. Ensure indexes support actual `WHERE` conditions. Do not add arbitrary indexes on LOB columns or unqueried combinations; every extra index increases write overhead.

## 14. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Syntax error near LIMIT or TOP | Using SQL from a different database | Use the script/query matching the dialect |
| Table not found | Wrong schema, search path, or mismatched table name | Check repository configuration and migrations |
| Binary type error when saving attributes | DDL uses a type incompatible with the driver | Use the LOB/binary type from the database's standard schema |
| Duplicate session ID | Missing unique constraint/index | Restore the constraint and check for duplicate data |
| Orphaned attributes | Missing FK/cascade or custom delete fails to clear child table | Align parent-child relationship and transactions |
| Cleanup deletes active sessions prematurely | Wrong time unit or timezone | Keep epoch milliseconds and check bound parameters |
| Upsert fails under concurrent requests | Upsert/locking syntax unsuitable for the database | Use compatible SQL and test concurrency |
| Custom SQL works in dev but fails in production | Dev uses H2, production uses another database | Test with the same engine and driver as production |
| Repository does not use expected SQL | Configuration only changed schema/table, not runtime queries | Verify repository API and extension points per version |
| Slowdown after adding an index | Index does not match queries or increases write cost | Use execution plans and measured workloads |

## 15. Implementation Principles

- Start from the official schema script for the database and Spring Session version in use.
- Clearly distinguish DDL customization, table name customization, and runtime SQL statements.
- Use a migration tool to manage the production schema; do not let multiple instances race to initialize the schema.
- Choose the right binary/LOB type and keep the time unit expected by the repository.
- Keep required primary keys, unique indexes, composite keys, and foreign keys.
- Do not assume JPA `Dialect` controls Spring Session JDBC SQL.
- Only replace SQL through extension points supported by the version or a tested custom repository; do not invent generic configuration properties.
- Bind values with placeholders; only allow table/schema identifiers from trusted configuration.
- Test upsert, cleanup, locking, and LOB handling on the target database.
- When changing dialects or serializers, have a migration and active-session compatibility plan.

Spring Session JDBC provides a unified session model, yet SQL and schemas must still match the specific database management system. By preserving the contract across metadata, attributes, keys, and transactions, and customizing only through supported extension points, applications can operate sessions reliably across diverse databases without distorting the session lifecycle.
