# Renaming Tables, Schemas, and Related Attribute Tables

Spring Session JDBC stores a session in relational tables. With `JdbcIndexedSessionRepository`, the default structure typically consists of the `SPRING_SESSION` table containing session metadata and the `SPRING_SESSION_ATTRIBUTES` table containing serialized attributes. When an application needs to follow internal naming conventions, use a separate schema, or share a database across multiple applications, you must customize the table names and DDL in sync with the repository configuration.

A key distinction is between the base table name, the accompanying attributes table name, and the database schema/namespace. The property `spring.session.jdbc.table-name` controls the session table name used by the repository; the attributes table is typically derived by appending the `_ATTRIBUTES` suffix. The property `spring.session.jdbc.schema`, on the other hand, points to the location of the DDL script used to initialize the Spring Session schema, not the schema namespace name in the database. Confusing these two meanings can allow the application to start but query the wrong table or fail with a table-not-found error.

## 1. The Two Default Tables and Their Relationship

`JdbcIndexedSessionRepository` stores metadata and attributes separately:

| Default Table | Role | Typical Data |
| --- | --- | --- |
| `SPRING_SESSION` | One row per session | `PRIMARY_ID`, `SESSION_ID`, creation/access timestamps, timeout, expiry time, and principal name |
| `SPRING_SESSION_ATTRIBUTES` | One row per session attribute | `SESSION_PRIMARY_ID`, `ATTRIBUTE_NAME`, serialized data in `ATTRIBUTE_BYTES` |

`PRIMARY_ID` is the internal key of the session record. `SESSION_ID` is the session identifier exchanged with the client. The attributes table references the session record via `SESSION_PRIMARY_ID`, typically through a foreign key to `SPRING_SESSION.PRIMARY_ID`. Because one session can have multiple attributes, the relationship between the two tables is one-to-many.

Exact columns and data types depend on the database schema script and Spring Session version. For example, PostgreSQL typically uses `BYTEA` for attribute data; another database engine may use `BLOB` or an equivalent binary type. Do not copy PostgreSQL data types verbatim to Oracle, SQL Server, or MySQL without checking the schema script for that platform.

When renaming the session table, the related attributes table must also be renamed according to the convention used by the repository. For example, if the base table name is `APP_SESSION`, the repository typically accesses the `APP_SESSION_ATTRIBUTES` attributes table. Renaming only the metadata table in the database without creating the corresponding attributes table will cause saving or reading session attributes to fail.

## 2. Renaming the Table with Spring Boot

With Spring Boot, the table name configuration typically resides at `spring.session.jdbc.table-name`. Example:

```yaml
spring:
  session:
    jdbc:
      table-name: APP_SESSION
      initialize-schema: never
```

In this example, the repository uses `APP_SESSION` as the metadata table and the related attributes table following the `APP_SESSION_ATTRIBUTES` convention. `initialize-schema: never` is appropriate when the schema is already created and managed by project migrations. When experimenting locally or with an embedded database, you can use an appropriate schema initialization option, but production applications should not modify DDL on their own outside the database management process.

If using Java configuration instead of auto-configuration, `@EnableJdbcHttpSession` has a `tableName` attribute in supported versions:

```java
@Configuration
@EnableJdbcHttpSession(tableName = "APP_SESSION")
class JdbcSessionConfiguration {
}
```

Choose only one consistent way to configure the repository. If Spring Boot already auto-configures JDBC Session, do not declare an additional `@EnableJdbcHttpSession` configuration just to rename the table without checking its impact on auto-configuration. Two configurations creating a repository/filter can cause bean conflicts or cause the application to use a different repository than intended.

The table name is static configuration controlled by the application. Do not take the table name directly from a request, header, or user parameter. The repository inserts this name into SQL statements; only use an identifier defined in configuration that complies with database naming rules.

## 3. Renaming the Related Attributes Table

In the standard configuration of `JdbcIndexedSessionRepository`, the attributes table name is constructed from the session table name with the `_ATTRIBUTES` suffix. Therefore, when changing:

```yaml
spring:
  session:
    jdbc:
      table-name: PORTAL_SESSION
```

the schema must contain both:

- `PORTAL_SESSION`
- `PORTAL_SESSION_ATTRIBUTES`

There is no independent standard property in regular Boot configuration to arbitrarily set the attributes table name to an unrelated name, such as `PORTAL_SESSION_DATA`, while the metadata table is `PORTAL_SESSION`. If an independent naming convention is required, check the API of the version in use. A custom repository or extended implementation may be needed, and SQL statements, mappings, and DDL must be adjusted consistently. Do not manually rename the attributes table and expect the repository to auto-detect it.

The `_ATTRIBUTES` suffix is part of the implementation convention. Choose a base table name so that the combined name does not exceed the database's identifier length limit and does not collide with an existing table. For example, `APP_SESSION` produces `APP_SESSION_ATTRIBUTES`, which is usually easier to manage than overly long names or names containing spaces.

## 4. Schema Namespace vs. Schema Initialization Script

The word "schema" has two common meanings in JDBC configuration:

1. **Database schema/namespace:** the container holding tables in the database, such as `portal_data.APP_SESSION` in PostgreSQL or `APPDATA.APP_SESSION` in Oracle.
2. **Schema SQL script:** the DDL file that creates tables and indexes, such as `schema-postgresql.sql` executed by Spring Session on initialization.

The property `spring.session.jdbc.schema` specifies the resource containing the DDL script for Spring Session. It does not automatically move tables into the `portal_data` namespace and does not set PostgreSQL's `search_path`. Example:

```yaml
spring:
  session:
    jdbc:
      schema: classpath:db/session-schema.sql
      initialize-schema: always
```

Here `classpath:db/session-schema.sql` is the location of the SQL file in the application. That script must contain statements creating the exact tables and indexes in the desired namespace. `initialize-schema: always` instructs the initialization mechanism to run the configured script; this option is mainly useful in test or controlled environments. In production, use a migration tool and prevent Spring Session from executing DDL itself.

## 5. Placing Tables in a Separate Database Schema

How you set the schema namespace depends on the database system and `DataSource` configuration. An approach that is often easy to operate is configuring the default schema for the database user/connection, then using `table-name` as an unqualified table name.

For example, suppose PostgreSQL has a `portal_data` schema. You can configure the database user or JDBC connection to use that default schema, then create `APP_SESSION` and `APP_SESSION_ATTRIBUTES` in `portal_data`. With the PostgreSQL JDBC driver, the `currentSchema` parameter in the JDBC URL can be used to set the schema search path for the connection:

```properties
spring.datasource.url=jdbc:postgresql://db.internal:5432/portal?currentSchema=portal_data
spring.datasource.username=portal_app
spring.datasource.password=${DB_PASSWORD}

spring.session.jdbc.table-name=APP_SESSION
spring.session.jdbc.initialize-schema=never
```

This is a PostgreSQL-specific example. For SQL Server, Oracle, MySQL, or other databases, how the default schema is selected and how tables are qualified may differ. Some database systems treat a schema similarly to a user namespace; others distinguish between database, catalog, and schema. Use the mechanism supported by your JDBC driver/database.

If the Spring Session version and database allow schema-qualified table names, you can configure a qualified name such as `portal_data.APP_SESSION`; the repository typically derives the attributes table name from the same base name. However, verify how the implementation appends the suffix and how the database handles identifiers. In particular, quoted names or case-sensitive identifiers can produce invalid generated SQL if the repository concatenates the table name string. Configuring the connection's default schema is usually less risky than complex quoted identifiers.

Do not confuse database/catalog with schema namespace. If the database has multiple identifier layers, verify precisely where the final SQL points and what permissions the user has on both tables.

## 6. Custom DDL Must Match the Repository Name

When using a custom table name, the DDL script must create the metadata table, attributes table, primary keys, foreign keys, and indexes required by the repository. The example below illustrates a condensed PostgreSQL structure for the name `APP_SESSION`; compare against the official script of your exact Spring Session version and adjust data types for the actual database:

```sql
CREATE TABLE portal_data.APP_SESSION (
    PRIMARY_ID CHAR(36) NOT NULL,
    SESSION_ID CHAR(36) NOT NULL,
    CREATION_TIME BIGINT NOT NULL,
    LAST_ACCESS_TIME BIGINT NOT NULL,
    MAX_INACTIVE_INTERVAL INT NOT NULL,
    EXPIRY_TIME BIGINT NOT NULL,
    PRINCIPAL_NAME VARCHAR(100),
    CONSTRAINT APP_SESSION_PK PRIMARY KEY (PRIMARY_ID)
);

CREATE UNIQUE INDEX APP_SESSION_IX1
    ON portal_data.APP_SESSION (SESSION_ID);

CREATE INDEX APP_SESSION_IX2
    ON portal_data.APP_SESSION (EXPIRY_TIME);

CREATE INDEX APP_SESSION_IX3
    ON portal_data.APP_SESSION (PRINCIPAL_NAME);

CREATE TABLE portal_data.APP_SESSION_ATTRIBUTES (
    SESSION_PRIMARY_ID CHAR(36) NOT NULL,
    ATTRIBUTE_NAME VARCHAR(200) NOT NULL,
    ATTRIBUTE_BYTES BYTEA NOT NULL,
    CONSTRAINT APP_SESSION_ATTRIBUTES_PK
        PRIMARY KEY (SESSION_PRIMARY_ID, ATTRIBUTE_NAME),
    CONSTRAINT APP_SESSION_ATTRIBUTES_FK
        FOREIGN KEY (SESSION_PRIMARY_ID)
        REFERENCES portal_data.APP_SESSION (PRIMARY_ID)
        ON DELETE CASCADE
);
```

This is an illustrative sample, not a universal script for all databases. The official schema can vary by version, platform, column lengths, and index creation syntax. Obtain the schema script matching your Spring Session version and dialect, then adjust table/schema names carefully. Do not omit columns or indexes simply because the application does not currently use a feature; the repository may need them for session lookup queries, expired session cleanup, or principal lookup.

Components that must stay synchronized:

- The metadata table name must match `table-name`.
- The attributes table name must match the suffix convention or custom repository.
- The foreign key must reference the correct metadata table and `PRIMARY_ID` column.
- The index on session ID must ensure accurate and efficient ID lookup.
- The index on expiry time supports the expired session cleanup task.
- The index on principal name supports principal-based queries if used by the repository.
- The binary type of `ATTRIBUTE_BYTES` must be compatible with the database and serializer.

## 7. Database Permissions and Dedicated Schemas

When placing tables in a dedicated schema, the application account needs permissions on both tables. Depending on the database, permissions may include `SELECT`, `INSERT`, `UPDATE`, `DELETE` on the session and attributes tables; sequence privileges if the schema uses sequences; schema usage privileges; or table creation privileges if the application is allowed to self-initialize.

In production, it is usually best to separate migration permissions from runtime permissions:

- The migration account is granted permissions to create/alter tables, indexes, and constraints in the session schema.
- The application account only has the data manipulation permissions needed on the already created tables.
- The runtime account does not need `CREATE TABLE` permission if DDL is managed via Flyway/Liquibase or a DBA process.

If the application connects successfully but receives a `permission denied` error, check permissions on the schema and the attributes table, not just on the main session table. If receiving `relation does not exist` or `table not found`, check the default schema, table name, letter casing, and the connection's search path.

Do not grant broad database-wide permissions just to fix a missing-permission error on the session schema. Grant least-privilege permissions on the required namespace and tables.

## 8. Managing DDL with Flyway or Liquibase

In production, table name changes should be managed with versioned migrations. A common workflow:

1. Create the schema namespace if it does not already exist.
2. Create the metadata table and attributes table with the new names.
3. Create all primary keys, foreign keys, and indexes.
4. Grant runtime permissions to the application user.
5. Configure `spring.session.jdbc.table-name` and the corresponding default schema/qualified name.
6. Deploy the application and verify session CRUD operations.
7. Drop the old tables only after no instances are accessing them and any needed data has been handled.

Production configuration example:

```yaml
spring:
  session:
    jdbc:
      table-name: APP_SESSION
      initialize-schema: never
```

Flyway or Liquibase is responsible for creating the schema. Do not enable `initialize-schema: always` alongside migrations without a clear reason; both mechanisms may attempt to create or modify structures, causing startup failures or schema drift.

Renaming tables does not automatically migrate data. If the old tables still hold active sessions, creating empty new tables and switching configuration can log out all users because the repository cannot find existing sessions. If sessions must be preserved, the migration must copy metadata and attribute data while preserving relationships, serialization format, and schema structure. Also evaluate whether older instances running concurrently during a rolling deployment still access the old tables.

## 9. Table Renaming Strategies While the Application Is Running

Renaming tables directly in production can affect every request using sessions. You should not simply run `ALTER TABLE ... RENAME` and deploy a new application version if older instances are still running with the old name.

Common options:

| Approach | When Suitable | Risks to Control |
| --- | --- | --- |
| Keep table names, change schema only in the new environment | Isolating namespaces for a new deployment | Requires proper datasource and permission configuration |
| Create new tables and copy data | Active sessions must be preserved | Must migrate metadata, attributes, indexes, and serialized data |
| Rename tables in place during a maintenance window | Brief outage and user logouts are acceptable | Old/new instances may be incompatible during transition |
| Use a multi-phase migration | Rolling deployment needs minimal downtime | Must clearly define read/write phases and when old tables are removed |

If preserving old sessions is not required, you can proactively invalidate sessions on schedule, prompt users to log in again, and create the new tables. If preserving sessions is required, test the schema migration against a copy of production data, including serialized attribute data. Do not use a naive copy operation if the schema, primary keys, or serializer have changed.

## 10. Identifiers, Case Sensitivity, and SQL Keywords

Table and schema names are SQL identifiers, not data values. Database rules vary:

- PostgreSQL folds unquoted identifiers to lowercase; quoted identifiers can be case-sensitive.
- Oracle typically stores unquoted identifiers in uppercase.
- SQL Server can depend on database collation and identifier rules.
- MySQL can have case-sensitivity differences depending on the operating system and configuration.

To minimize differences, prefer simple names such as `APP_SESSION` and `APP_SESSION_ATTRIBUTES`, without spaces, hyphens, or SQL keywords. Avoid names requiring complex quoting. If using a schema-qualified identifier, verify how the repository generates SQL with that name and test against the actual production database engine.

Do not construct schema/table names from user data. Table name configuration should be fixed at startup and changed only through controlled releases/migrations. If the database requires quoted identifiers, verify that the repository supports the exact syntax; do not add quotes speculatively because the `_ATTRIBUTES` suffix could be appended in the wrong position.

## 11. Testing Table and Schema Configuration

Testing must prove that the repository actually uses the customized tables, not merely that the DDL exists. A useful test checklist:

| Scenario | What to Verify |
| --- | --- |
| Application starts with new `table-name` | Repository creates and queries the right metadata table |
| Create session | Record appears in the new metadata table |
| Save session attribute | Record appears in the corresponding attributes table |
| Read session back | Metadata and attributes are fully restored |
| Update attribute | Data is written to the correct table and schema |
| Delete/invalidate session | Attributes table is cleaned up via FK or repository logic |
| Expired session | Cleanup task uses the right table and expiry index |
| Multiple instances | All instances use the same table name and schema namespace |
| User lacks permissions | Permission errors are detected and distinguished from table-not-found errors |
| Legacy data migration | Valid sessions are read properly or invalidated according to plan |

Run integration tests against the same database type and dialect as production, such as Testcontainers for PostgreSQL or the corresponding database. H2 can be helpful for fast checks, but it does not prove DDL syntax, schema qualification, BLOB/BYTEA types, identifier quoting, or index behavior on the production database.

After deployment, inspect database metadata to confirm tables are in the right schema, indexes/foreign keys exist, and the runtime user has required permissions. You can enable SQL logging in test environments to verify table names used by the repository; avoid enabling logs containing sensitive session data in production.

## 12. Common Errors and Diagnostics

**Metadata table is found, but saving attributes fails.** Check whether the `<table-name>_ATTRIBUTES` table was created in the same schema, whether its name follows the convention, whether the `ATTRIBUTE_BYTES` type is appropriate, and whether the runtime user has write permissions.

**Application still queries `SPRING_SESSION` after renaming.** Check the `spring.session.jdbc.table-name` property, active profiles, and the actual repository bean. If using `@EnableJdbcHttpSession`, check the annotation's `tableName`. Confirm there are no overlapping auto/manual configurations.

**Set `spring.session.jdbc.schema=portal_data`, yet tables are not in that schema.** This property specifies a DDL script, not a database namespace. Configure the default schema/qualified table name via the datasource or corresponding database mechanism, and update the DDL to create tables in the right namespace.

**Relation/table not found error.** Check the database user, default schema/search path, schema-qualified identifier, letter casing, and attributes table name. Verify the DDL ran against the exact database the application connects to.

**Permission denied error.** Check permissions on the schema and both tables, plus sequence permissions if the database requires them. Separate migration permissions from runtime permissions rather than granting database-wide admin privileges.

**Logins are lost after renaming tables.** The new repository may be reading empty tables while old data remains in the previous tables. If sessions must be kept, migrate both session and attributes tables; otherwise, proactively invalidate old sessions and prompt users to sign in again.

**Migration succeeds, but Spring Session fails to save.** Check whether the DDL matches the Spring Session version, especially columns, binary data types, primary keys, foreign keys, and indexes. Do not drop columns or indexes based solely on a single simple test query.

## 13. Recommended Deployment Workflow

1. Identify the database/dialect, Spring Session version, and actual JDBC repository.
2. Choose a short, stable base table name; determine the attributes table name using the suffix the repository uses.
3. Choose the schema namespace via the datasource default schema or a tested qualified identifier.
4. Generate DDL from the official schema script of the exact version/dialect, then adjust table/schema names.
5. Manage DDL with Flyway/Liquibase; set `initialize-schema: never` in production.
6. Configure `spring.session.jdbc.table-name` or `@EnableJdbcHttpSession(tableName = ...)` using a single mechanism.
7. Grant least-privilege permissions to the runtime user on both tables and related database objects.
8. Test creation, reading, updating, deletion, timeout, attributes, and multiple instances on the target database type.
9. If renaming on a system with existing data, plan migration/downtime and verify old sessions before removing the old tables.

Renaming tables and schemas in Spring Session JDBC requires synchronized changes across repository configuration, DDL, database namespace, and access permissions. Both the metadata table and attributes table must follow the convention used by the repository; `spring.session.jdbc.schema` only supplies initialization DDL. When changes are managed with migrations and tested against the target database, applications can place session tables in a dedicated namespace while maintaining consistent saving, restoration, and cleanup across multiple instances.
