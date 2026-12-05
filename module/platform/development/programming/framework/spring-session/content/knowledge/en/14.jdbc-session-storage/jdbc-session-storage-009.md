# Database-Specific Schema Scripts

Spring Session JDBC stores `HttpSession` in shared relational tables so multiple instances of a Spring application can read and update the same session. For the repository to work, the database must have a schema compatible with Spring Session. The schema includes a session metadata table, a session attributes table, primary keys, foreign keys, and indexes supporting session lookup, expired session cleanup, and principal-based lookup.

Spring Session provides schema scripts tailored to each database management system (DBMS). Differences between scripts lie primarily in binary data types, DDL syntax, storage engines, and naming rules of each database. Never take a PostgreSQL script verbatim and run it on MySQL or SQL Server; use the script matching your exact dialect and Spring Session version.

## 1. The Two Core Tables of Spring Session JDBC

The default schema typically contains two tables:

| Table | Role | Core data |
|---|---|---|
| `SPRING_SESSION` | Stores session metadata and identifiers | Internal ID, session ID, creation time, last access time, timeout, expiration time, principal name |
| `SPRING_SESSION_ATTRIBUTES` | Stores individual session attributes | Foreign key linking to session, attribute name, and serialized data |

Important columns in `SPRING_SESSION`:

| Column | Meaning |
|---|---|
| `PRIMARY_ID` | Internal primary key of the session record |
| `SESSION_ID` | Session identifier carried by the client in a cookie or header |
| `CREATION_TIME` | Session creation timestamp, usually stored as epoch milliseconds |
| `LAST_ACCESS_TIME` | Most recent access timestamp, usually stored as epoch milliseconds |
| `MAX_INACTIVE_INTERVAL` | Maximum inactivity interval, in seconds |
| `EXPIRY_TIME` | Expiration timestamp computed from timing metadata |
| `PRINCIPAL_NAME` | Principal name for looking up sessions by user when the repository supports indexing |

`PRIMARY_ID` and `SESSION_ID` serve different purposes. `PRIMARY_ID` links the metadata record with attributes in the child table. `SESSION_ID` is the session identifier value used to locate the session from requests. Typically `SESSION_ID` has a unique index, while `PRIMARY_ID` is the primary key.

In `SPRING_SESSION_ATTRIBUTES`, each attribute is stored as a row. The composite primary key typically comprises `SESSION_PRIMARY_ID` and `ATTRIBUTE_NAME`. The foreign key `SESSION_PRIMARY_ID` references `SPRING_SESSION.PRIMARY_ID`; `ON DELETE CASCADE` deletes attribute rows when the session record is deleted, if the active database and schema support that behavior.

## 2. Why Are Separate Scripts Needed per DBMS?

Database management systems differ in binary data types and DDL syntax. After serialization, session attributes are byte payloads, so the `ATTRIBUTE_BYTES` column must use a binary type suited to the database.

| DBMS | Binary data type commonly seen in Spring Session schemas |
|---|---|
| PostgreSQL | `BYTEA` |
| MySQL/MariaDB | `BLOB` in the matching script; some applications may need larger types depending on data policy |
| Oracle | `BLOB` |
| Microsoft SQL Server | `VARBINARY(MAX)` |
| H2 | `BINARY LARGE OBJECT` or the matching type in the version's script |
| DB2 | `BLOB` |

Scripts may also differ in string types, length limits, index syntax, storage engines, and constraint naming conventions. Therefore, using the script bundled with the exact library version is a safer starting point than writing one generic schema and hoping every DBMS accepts it.

## 3. Schema Scripts Bundled with Spring Session

The `spring-session-jdbc` module ships schema resources for supported databases. Scripts usually reside in the resource package:

```text
org/springframework/session/jdbc/
```

Filenames typically follow the `schema-<platform>.sql` pattern, for example:

```text
org/springframework/session/jdbc/schema-postgresql.sql
org/springframework/session/jdbc/schema-mysql.sql
org/springframework/session/jdbc/schema-oracle.sql
org/springframework/session/jdbc/schema-sqlserver.sql
```

The exact list depends on the Spring Session version in use. Inspect the contents of the `spring-session-jdbc` JAR in your project's dependency cache or packaged artifact. Do not guess filenames solely from the DBMS name; nor should you copy scripts from a different version without comparing them.

These scripts create the schema per Spring Session conventions, including the session table, attributes table, and required indexes. When upgrading Spring Session, compare the new version's schema script against your deployed schema to see whether migration changes are needed.

## 4. PostgreSQL Schema Example

The example below illustrates the core structure in PostgreSQL dialect. The official script bundled in your exact Spring Session version remains the authoritative reference:

```sql
CREATE TABLE SPRING_SESSION (
    PRIMARY_ID CHAR(36) NOT NULL,
    SESSION_ID CHAR(36) NOT NULL,
    CREATION_TIME BIGINT NOT NULL,
    LAST_ACCESS_TIME BIGINT NOT NULL,
    MAX_INACTIVE_INTERVAL INT NOT NULL,
    EXPIRY_TIME BIGINT NOT NULL,
    PRINCIPAL_NAME VARCHAR(100),
    CONSTRAINT SPRING_SESSION_PK PRIMARY KEY (PRIMARY_ID)
);

CREATE UNIQUE INDEX SPRING_SESSION_IX1
    ON SPRING_SESSION (SESSION_ID);
CREATE INDEX SPRING_SESSION_IX2
    ON SPRING_SESSION (EXPIRY_TIME);
CREATE INDEX SPRING_SESSION_IX3
    ON SPRING_SESSION (PRINCIPAL_NAME);

CREATE TABLE SPRING_SESSION_ATTRIBUTES (
    SESSION_PRIMARY_ID CHAR(36) NOT NULL,
    ATTRIBUTE_NAME VARCHAR(200) NOT NULL,
    ATTRIBUTE_BYTES BYTEA NOT NULL,
    CONSTRAINT SPRING_SESSION_ATTRIBUTES_PK
        PRIMARY KEY (SESSION_PRIMARY_ID, ATTRIBUTE_NAME),
    CONSTRAINT SPRING_SESSION_ATTRIBUTES_FK
        FOREIGN KEY (SESSION_PRIMARY_ID)
        REFERENCES SPRING_SESSION (PRIMARY_ID)
        ON DELETE CASCADE
);
```

`BYTEA` is PostgreSQL's binary data type. The index on `SESSION_ID` supports looking up sessions by ID; the `EXPIRY_TIME` index supports finding expired records for cleanup; the `PRINCIPAL_NAME` index supports querying sessions by principal when that feature is used.

Table and index names in this example are common defaults. If the application configures different table names or uses a custom database schema, ensure all repository statements, scripts, and migrations point to a consistent structure.

## 5. MySQL and MariaDB Schema Example

MySQL/MariaDB uses `BLOB` for the binary data column in its corresponding script. With foreign keys and `ON DELETE CASCADE`, tables generally require a storage engine supporting foreign keys such as InnoDB.

The attributes table portion may look like:

```sql
CREATE TABLE SPRING_SESSION_ATTRIBUTES (
    SESSION_PRIMARY_ID CHAR(36) NOT NULL,
    ATTRIBUTE_NAME VARCHAR(200) NOT NULL,
    ATTRIBUTE_BYTES BLOB NOT NULL,
    CONSTRAINT SPRING_SESSION_ATTRIBUTES_PK
        PRIMARY KEY (SESSION_PRIMARY_ID, ATTRIBUTE_NAME),
    CONSTRAINT SPRING_SESSION_ATTRIBUTES_FK
        FOREIGN KEY (SESSION_PRIMARY_ID)
        REFERENCES SPRING_SESSION (PRIMARY_ID)
        ON DELETE CASCADE
) ENGINE=InnoDB;
```

If session attributes can exceed the size limit of the `BLOB` type used by the script, evaluate actual sizes and consider a larger data type supported by the DBMS. Never switch to `LONGTEXT` or character types because stored data consists of serialized bytes, not arbitrary text strings. When altering column types, test serializers, migrations, and backup/restore.

With MySQL, also check collation and charset of string columns, comparison rules for `SESSION_ID` and `PRINCIPAL_NAME`, the engine of both tables, database version, and index limits. Use Spring Session's script for the exact DBMS/version as your starting point, then adjust through controlled migrations if needed.

## 6. Differences in Oracle and SQL Server

Oracle typically uses `BLOB` for `ATTRIBUTE_BYTES`; string types and object naming rules can differ from databases using `VARCHAR`. SQL Server uses `VARBINARY(MAX)` for large binary data and has its own DDL/index syntax. Illustrative column type examples:

```sql
-- Oracle
ATTRIBUTE_BYTES BLOB NOT NULL
```

```sql
-- Microsoft SQL Server
ATTRIBUTE_BYTES VARBINARY(MAX) NOT NULL
```

These are only column definitions, not complete schema creation scripts for those two systems. Use the `schema-oracle.sql` or `schema-sqlserver.sql` file bundled with your project's Spring Session version to get the exact primary key, index, constraint, and data type syntax.

With Oracle, pay attention to uppercase/lowercase rules and how the database handles unquoted identifiers. With SQL Server, verify schema owner, collation, object name limits, and permissions to create indexes/constraints. When deploying to a database with a dedicated schema such as `APP_SESSION`, migrations must create tables in the right schema and the runtime account needs matching permissions.

## 7. Understanding Indexes in the Schema

Standard indexes serve the repository's frequent queries:

| Index | Column | Purpose |
|---|---|---|
| Unique index on `SESSION_ID` | `SESSION_ID` | Look up one session by ID and prevent duplicate identifiers |
| Expiration index | `EXPIRY_TIME` | Find due sessions for cleanup |
| Principal index | `PRINCIPAL_NAME` | Find sessions belonging to a principal |

Do not drop an index just because the application currently has no session management screen. The repository or integrated features may need that index for cleanup or other queries. If considering dropping an index to lower write overhead, measure the workload, inspect SQL issued by the repository, and verify related features no longer depend on it.

The index on `PRINCIPAL_NAME` is especially helpful when using a JDBC repository capable of looking up sessions by principal or integrating concurrent session management. If the system only uses session ID lookups, the index may still exist in the default schema; keeping the standard schema avoids hard-to-maintain differences during upgrades.

## 8. Automatic Schema Creation with Spring Boot

Spring Boot can initialize the Spring Session JDBC schema from classpath scripts. Common configuration:

```yaml
spring:
  session:
    store-type: jdbc
    jdbc:
      initialize-schema: embedded
```

`initialize-schema` controls execution of the schema creation script. Common values include:

| Value | Behavior |
|---|---|
| `embedded` | Automatically initializes only for recognized embedded databases |
| `always` | Always executes the configured initialization script |
| `never` | Does not automatically run initialization scripts |

Property names, defaults, and platform detection depend on the Spring Boot version. Some configurations use a default resource containing a platform placeholder; you can specify a custom script via `spring.session.jdbc.schema` if supported by your version. Check configuration metadata for your exact Boot version before applying.

In local or test environments using H2, `embedded` can conveniently create tables automatically. For production, manage schemas with Flyway or Liquibase to control versioning, migration order, auditing, and rollbacks. When a migration tool manages tables, set `initialize-schema: never` so Boot does not re-run table creation scripts on startup.

Do not let multiple mechanisms create the same schema. If Flyway has already created `SPRING_SESSION`, Boot attempting to run `CREATE TABLE` again can cause startup failure because the table already exists.

## 9. Managing the Schema with Flyway or Liquibase

For production, place the schema script inside project migrations, for example:

```text
src/main/resources/db/migration/
  V001__create_spring_session_tables.sql
```

Migrations must use DDL matching the deployment environment's DBMS. If a project supports multiple databases, maintain vendor-specific migrations or use conditional placeholders/changelogs in your migration tool. Never share a single DDL file if binary types or index syntax are incompatible across database engines.

Example configuration:

```yaml
spring:
  session:
    store-type: jdbc
    jdbc:
      initialize-schema: never
```

Flyway/Liquibase runs before the application needs to access the repository. The migration account may require privileges to create tables, indexes, and constraints; the runtime account should only hold the read/write/delete privileges required. Separating the two accounts limits application privileges during routine operation.

When upgrading Spring Session, compare the new version's schema script with the active schema. If changes exist, create incremental migrations, test against a database copy, and verify active existing sessions. Never edit a migration that has already run in shared environments; create a new migration so schema history stays reproducible.

## 10. Configuring Custom Table or Schema Names

By default, Spring Session JDBC uses table names `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES`. If renaming is needed to avoid conflicts or place tables in a dedicated schema, configure the table name and ensure DDL creates matching names.

Example using annotation:

```java
@Configuration
@EnableJdbcHttpSession(tableName = "APP_SESSION")
public class JdbcSessionConfiguration {
}
```

The attributes table name is typically derived from the repository's convention and configured table name; verify the exact convention in your active version. Never rename only the metadata table while forgetting the attributes table, foreign keys, or indexes.

With a dedicated database schema, such as `APP_DATA`, you may need to qualify table names in DDL or configure the database account's search path/default schema. Check how the JDBC repository constructs SQL; some configurations use unqualified table names and depend on the connection's default schema. Table and schema names must match across migrations, runtime accounts, and the repository.

Avoid names colliding with SQL keywords or names requiring quoting. If identifiers must be quoted, verify DBMS quoting rules and how the repository generates dynamic SQL. Simple names made of letters and underscores are usually easier to operate.

## 11. Database Permissions and Initialization Order

The application runtime account needs required permissions on both tables: reading, inserting, updating, deleting, and accessing indexes as required by the DBMS. The migration account needs privileges to create tables, indexes, primary keys, foreign keys, and alter schemas. Never grant DBA or full database administrative privileges to the application merely so Spring Session can operate.

During deployment, ensure the proper sequence:

1. Database server is ready and target database/schema exists.
2. Migration creates tables, indexes, and constraints successfully.
3. Runtime account has permissions on the schema.
4. Application starts and initializes `DataSource`/`JdbcIndexedSessionRepository`.
5. Health check confirms connectivity and basic repository operations.

If the application starts before migrations run, the first request may fail with missing table or column errors. In a multi-instance cluster, migrations should run as a coordinated deployment step rather than having every node run DDL concurrently without coordination.

## 12. Verifying the Schema After Creation

After running scripts, perform at least these checks:

- Both `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES` tables exist.
- Column data types match the dialect and Spring Session version's script.
- `PRIMARY_ID` is the primary key; `SESSION_ID` has a unique index.
- Indexes exist on `EXPIRY_TIME` and `PRINCIPAL_NAME` per the chosen schema.
- The attributes foreign key accurately references `SPRING_SESSION.PRIMARY_ID`.
- `ON DELETE CASCADE` works properly if defined in the script.
- The runtime account has read/write/delete permissions.
- Timestamp and timeout columns have suitable width/types and were not converted to strings.

You can query database metadata (`information_schema`, Oracle catalog, or SQL Server catalog) to confirm tables and indexes. Metadata query syntax varies by DBMS; write vendor-specific verification scripts if your deployment pipeline supports multiple databases.

## 13. Testing the Repository Against a Real Database

A successfully created schema alone does not prove Spring Session can save and restore sessions. Run integration tests using a production-like DBMS or matching test container:

1. Start the application with `DataSource` and the migrated schema.
2. Send a request creating a session and setting an attribute.
3. Confirm the response issues a session ID per the cookie/header resolver.
4. Send a subsequent request with that identifier and read back the attribute.
5. Trigger logout and confirm the session can no longer be restored.
6. Inspect records in both tables and verify cascade deletion behavior.
7. Wait for expiration or use a short test timeout to verify cleanup.
8. With multiple instances, create a session via instance A and restore it via instance B.

H2 tests can catch basic bugs but do not replace tests on PostgreSQL, MySQL, Oracle, or SQL Server when production uses those engines. Differences in BLOBs, indexes, collation, transaction isolation, identifiers, and DDL may surface only on the target database.

Do not use `MockHttpSession` to validate the JDBC schema; mocks never touch tables. Integration tests must go through `SessionRepositoryFilter` or the real JDBC repository.

## 14. Common Errors When Applying Scripts

| Symptom | Possible cause | Verification and resolution |
|---|---|---|
| `Table SPRING_SESSION not found` | Script not executed, run in wrong schema, or app uses different datasource | Check migration history, default schema, and effective `DataSource` |
| `BLOB`/binary data type errors | Used script for another DBMS or incompatible driver | Use platform-appropriate schema script and matching driver |
| Syntax error creating indexes | Vendor-specific DDL differences or identifiers need quoting | Compare against script bundled with exact version and DBMS |
| Cannot delete session due to foreign key | Attributes table lacks cascade or constraint built wrongly | Verify FK references `PRIMARY_ID` and cascade behavior |
| Slow session lookup | Missing indexes on `SESSION_ID`, `EXPIRY_TIME`, or `PRINCIPAL_NAME` | Check execution plans and indexes against standard schema |
| App fails startup due to table already existing | Both Boot initialization and Flyway/Liquibase ran | Choose one schema owner; usually disable `initialize-schema` when using migrations |
| Tables exist but insert/update rejected | Runtime account lacks privileges or wrong schema owner | Grant least-privilege permissions on the exact schema |
| H2 tests pass but production fails | DDL/data type differences across DBMS | Run integration tests against the production database engine |
| Repository SQL errors after upgrading Spring Session | Current schema is incompatible or new version script changed | Compare schemas and create a controlled migration |

Never fix issues by manually adding columns or dropping indexes directly in production without understanding repository queries and library versions. Create a reviewed migration, test on a data copy, and verify rollback/backup before applying.

## 15. Deployment Checklist

- [ ] Identify the actual DBMS and database version.
- [ ] Use the schema script bundled with the exact `spring-session-jdbc` version.
- [ ] Verify the binary column type of `ATTRIBUTE_BYTES`.
- [ ] Ensure primary key, unique index, expiry/principal indexes, and foreign key are present.
- [ ] Use Flyway/Liquibase or a schema initialization mechanism with clear ownership.
- [ ] Do not let Boot and the migration tool create the schema simultaneously.
- [ ] Configure table/schema names properly if using custom naming conventions.
- [ ] Separate migration privileges and runtime privileges following least privilege.
- [ ] Test creating, reading, updating, expiring, and deleting sessions on the target DBMS.
- [ ] Test restoring sessions across instances sharing the database.
- [ ] Compare schemas when upgrading Spring Session and never edit already-executed migrations.

Database-specific schema scripts are the foundation for Spring Session JDBC to store session metadata and attributes accurately. Pick the script matching your database and library version, preserve required keys and indexes, manage changes via migrations, and test against the actual production DBMS. When the schema, repository, and `DataSource` configuration align, instances can share Servlet sessions over JDBC with predictable lifecycles and cleanup.
