# Schema Initialization for Learning Environments and Management with Migration Tools

Spring Session JDBC stores sessions in relational tables. Before an application can read or write `HttpSession`, the database must have a schema compatible with the Spring Session version in use. In learning environments, you can let Spring Boot run the schema initialization script or execute the script bundled with Spring Session manually. When moving an application into shared and production environments, manage schema changes with a migration tool such as Flyway or Liquibase so change history is controlled, reviewable, and repeatable.

Spring Session JDBC's standard schema typically consists of the `SPRING_SESSION` table for session metadata and the `SPRING_SESSION_ATTRIBUTES` table for individual attributes. The two tables link via `PRIMARY_ID`. Indexes on `SESSION_ID`, `EXPIRY_TIME`, and `PRINCIPAL_NAME` serve session lookup, expired session cleanup, and per-user session queries. You must create the right keys, data types, indexes, and foreign key relationships; simply creating two tables with the right names is not enough.

## 1. When Does the Schema Need to Be Initialized?

`JdbcIndexedSessionRepository` reads and writes data according to the table structure expected by Spring Session JDBC. If the schema does not exist yet, the first request needing to create or load a session can fail with a SQL error such as table not found. If tables exist but lack required columns, data types, keys, or indexes, the application may start successfully yet fail during session operations or perform poorly.

The schema must be created before enabling JDBC session storage in the application. Schema creation is a database deployment step, separate from creating the `DataSource` bean and configuring `@EnableJdbcHttpSession`.

During development, automatic scripts can save manual work. In environments holding important data, creating or altering tables requires migration history and an explicit deployment workflow. Do not let multiple application instances run a table-creation script simultaneously on startup.

## 2. Spring Session JDBC Schema Structure

The standard schema typically has two main tables:

```mermaid
erDiagram
    SPRING_SESSION ||--o{ SPRING_SESSION_ATTRIBUTES : contains
    SPRING_SESSION {
        CHAR PRIMARY_ID PK
        CHAR SESSION_ID UK
        BIGINT CREATION_TIME
        BIGINT LAST_ACCESS_TIME
        INT MAX_INACTIVE_INTERVAL
        BIGINT EXPIRY_TIME
        VARCHAR PRINCIPAL_NAME
    }
    SPRING_SESSION_ATTRIBUTES {
        CHAR SESSION_PRIMARY_ID FK
        VARCHAR ATTRIBUTE_NAME
        BLOB ATTRIBUTE_BYTES
    }
```

### The `SPRING_SESSION` Table

This table stores one row per session. Common columns:

| Column | Role |
|---|---|
| `PRIMARY_ID` | Internal primary key of the session row; used to link with the attributes table |
| `SESSION_ID` | Session identifier Spring Session uses to locate the session from requests/cookies |
| `CREATION_TIME` | Session creation timestamp, usually stored as epoch milliseconds |
| `LAST_ACCESS_TIME` | Most recent access timestamp, usually stored as epoch milliseconds |
| `MAX_INACTIVE_INTERVAL` | Maximum inactivity period, in seconds |
| `EXPIRY_TIME` | Expiration timestamp computed from access timing and timeout, usually epoch milliseconds |
| `PRINCIPAL_NAME` | Principal name if the session is associated with an authenticated user |

`PRIMARY_ID` is the primary key of the database row. `SESSION_ID` has a unique index so no two existing sessions share an ID and so the repository can look up sessions quickly by client-supplied ID. These two columns have distinct meanings; never merge them or substitute one for the other when creating schemas manually.

### The `SPRING_SESSION_ATTRIBUTES` Table

This table stores session attributes. Each row corresponds to one attribute:

| Column | Role |
|---|---|
| `SESSION_PRIMARY_ID` | Foreign key pointing to `SPRING_SESSION.PRIMARY_ID` |
| `ATTRIBUTE_NAME` | Attribute name in `HttpSession` |
| `ATTRIBUTE_BYTES` | Attribute data serialized into bytes |

The composite primary key typically consists of `SESSION_PRIMARY_ID` and `ATTRIBUTE_NAME`, because attribute names only need to be unique within a single session. The foreign key usually defines `ON DELETE CASCADE`, so when a session row is deleted, related attributes are deleted as well.

## 3. PRIMARY_ID and SESSION_ID Are Not the Same Identifier

The two identifiers have separate roles:

- `PRIMARY_ID` is the internal identifier of the session row in the database. It serves as the primary key and the link target from the attributes table to the session row.
- `SESSION_ID` is the session identifier used by Spring Session when handling requests. The resolver typically exchanges this value with the client via a cookie or header.

The repository can receive `SESSION_ID` from a cookie, locate the matching row, and then use `PRIMARY_ID` to read attributes. The attributes table does not need to store `SESSION_ID` on each row; it only needs `SESSION_PRIMARY_ID` referencing the parent row.

Relationship example:

```text
SPRING_SESSION
+--------------------------------------+--------------------------------------+
| PRIMARY_ID                           | SESSION_ID                           |
+--------------------------------------+--------------------------------------+
| 9f6d... (internal row key)           | 7a21... (session ID in cookie)       |
+--------------------------------------+--------------------------------------+

SPRING_SESSION_ATTRIBUTES
+--------------------------------------+------------------+
| SESSION_PRIMARY_ID                   | ATTRIBUTE_NAME   |
+--------------------------------------+------------------+
| 9f6d...                              | cartId           |
| 9f6d...                              | checkout.step    |
+--------------------------------------+------------------+
```

When the session ID is rotated in a flow such as session fixation protection, `SESSION_ID` can be updated while `PRIMARY_ID` continues serving as the internal row identifier. Thus, the attributes table remains linked to the same session row via `SESSION_PRIMARY_ID`. Never use `PRIMARY_ID` as a cookie, URL parameter, or user identifier.

## 4. Schema Scripts Bundled with Spring Session

Spring Session JDBC ships schema scripts per database management system. These scripts are a reliable starting point because they match the structure expected by the library version's repository.

Inside the `spring-session-jdbc` dependency, scripts typically reside on the classpath under the `org/springframework/session/jdbc/` package, named by platform such as `schema-@@platform@@.sql`. Exact filenames and supported platforms depend on the version. Use the script bundled with the exact Spring Session version your application runs, rather than copying a schema found from an old version or an unverified blog post.

You can inspect the dependency JAR or view classpath resources to locate the matching script. When customization is needed, diff changes against the original script and document the rationale for each difference. Modifications must preserve all columns and constraints required by the repository.

## 5. Automatic Initialization in Spring Boot for Learning Environments

Spring Boot can automatically execute Spring Session's JDBC schema initialization script. Example configuration for a learning environment using an embedded database:

```yaml
spring:
  session:
    jdbc:
      initialize-schema: always
      table-name: SPRING_SESSION
  datasource:
    url: jdbc:h2:mem:sessionlab;DB_CLOSE_DELAY=-1
    username: sa
    password:
```

`initialize-schema` controls when Boot executes the schema script. Common values:

| Value | Meaning |
|---|---|
| `embedded` | Runs the script when the datasource is detected as an embedded database |
| `always` | Always runs the configured initialization script |
| `never` | Does not automatically run schema scripts |

In some Spring Boot versions, the default only initializes schemas for embedded databases. Check the documentation and metadata of your exact Boot version rather than relying on defaults from another project.

`always` is convenient when spinning up a fresh learning environment or disposable test database. It does not mean every script is safe to run repeatedly against a schema that already has tables; table-creation scripts can fail if objects already exist. Do not enable `always` in production merely to avoid managing migrations.

### Specifying a Custom Schema Script

Spring Boot may allow specifying a script location via `spring.session.jdbc.schema`. Example:

```yaml
spring:
  session:
    jdbc:
      initialize-schema: always
      schema: classpath:db/session/schema.sql
```

A custom script must match the database management system and Spring Session version. Once a migration tool manages the schema, set `initialize-schema: never` so Boot does not run additional table-creation scripts outside migration history.

## 6. Manual Initialization in Non-Boot Spring

In a traditional Spring Servlet application, you can run the schema script with a database administration tool or a separate deployment step. Then configure the repository:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.jdbc.config.annotation.web.http.EnableJdbcHttpSession;

@Configuration
@EnableJdbcHttpSession(maxInactiveIntervalInSeconds = 1800)
public class JdbcSessionConfiguration {
    // DataSource is declared in the Spring configuration.
    // The SPRING_SESSION and SPRING_SESSION_ATTRIBUTES schemas must already exist.
}
```

`@EnableJdbcHttpSession` enables the repository and filter infrastructure, but must not be mistaken for a migration tool. In this model, the operations team or deployment step must ensure the schema exists before the application receives requests.

If the application uses `web.xml` or a Servlet initializer, `springSessionRepositoryFilter` still needs to be registered according to the application's Servlet setup. Having the schema ready does not register the filter automatically, and registering the filter does not create the schema automatically.

## 7. SQL Migration Example for PostgreSQL

Flyway typically manages migrations using versioned files such as `V1__create_spring_session_tables.sql`. The following example illustrates an equivalent structure on PostgreSQL. Other database systems require adjusting data types and syntax per Spring Session's official scripts.

```sql
CREATE TABLE SPRING_SESSION (
    PRIMARY_ID CHAR(36) NOT NULL,
    SESSION_ID CHAR(36) NOT NULL,
    CREATION_TIME BIGINT NOT NULL,
    LAST_ACCESS_TIME BIGINT NOT NULL,
    MAX_INACTIVE_INTERVAL INTEGER NOT NULL,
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

PostgreSQL uses `BYTEA` for binary data; other systems may use `BLOB` or an equivalent type. Do not use this SQL snippet verbatim for every database. Check the platform-specific script inside your Spring Session dependency and compare against the running PostgreSQL version.

The indexes serve specific purposes:

- The unique index on `SESSION_ID` supports looking up sessions by ID and prevents duplicate IDs.
- The index on `EXPIRY_TIME` supports querying/cleaning up expired sessions.
- The index on `PRINCIPAL_NAME` supports looking up sessions by user when the repository and application use that index feature.
- The composite primary key on the attributes table supports finding and updating attributes by session and attribute name.

## 8. Managing the Schema with Flyway

Flyway manages schema changes using versioned migrations. Each migration is recorded in the `flyway_schema_history` history table; Flyway uses that history to track which migrations have run and verify checksums.

Common directory structure:

```text
src/main/resources/
  db/
    migration/
      V1__create_spring_session_tables.sql
      V2__add_session_metadata_index.sql
```

The initial migration contains the standard session schema. Subsequent migrations contain only new changes to deploy, never editing migration files already applied in shared environments.

Example Spring Boot configuration when Flyway owns the schema:

```yaml
spring:
  flyway:
    enabled: true
    locations: classpath:db/migration
  session:
    jdbc:
      initialize-schema: never
      table-name: SPRING_SESSION
```

In this configuration, Flyway runs migrations before the application uses the repository; Spring Boot does not execute standalone session scripts. Ensure migrations are applied before new application instances start receiving traffic.

### Rules When Writing Migrations

- Name migrations consistently and keep version ordering unique.
- Use scripts matching the exact DBMS and database version.
- Create all tables, keys, indexes, and foreign keys required by Spring Session.
- Never edit migrations already executed in shared environments; create a new migration to change the schema.
- Verify checksums and migration history before deployment.
- Test migrations against the same database engine as production.
- Never let all application instances race to execute DDL during rollout; run a migration step with clear permissions and ordering.

If adding indexes, identify actual queries first and inspect execution plans. Additional indexes add write overhead and storage usage; avoid duplicate or purposeless indexes.

## 9. Managing the Schema with Liquibase

Liquibase also manages schemas through changelogs. Tables, keys, and indexes can be described using XML, YAML, JSON, or SQL-formatted changelogs. Each changeSet has an identifier and is recorded in the `DATABASECHANGELOG` table to track application.

Example changelog structure:

```text
src/main/resources/
  db/
    changelog/
      db.changelog-master.yaml
      changes/
        001-create-spring-session.yaml
        002-add-session-index.yaml
```

The master changelog includes changeSets in order. A changeSet creates `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES`, including primary keys, unique index, expiration/principal indexes, and cascading foreign key. When supporting multiple databases, you can use Liquibase's abstract syntax or split changeSets by `dbms` to handle different binary types and syntax.

Do not let Flyway and Liquibase manage the same set of tables in the same environment without an explicit coordination design. Pick one tool as the primary migration history owner for the session schema to avoid two history tables reflecting diverging states.

## 10. Distinguishing the Session Schema from the JPA Schema

Spring Session JDBC uses dedicated tables to store sessions. These tables are not application JPA entities and must not be inferred or generated by Hibernate via `ddl-auto`.

For example, the following setting governs the JPA schema, not Spring Session migrations:

```yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
```

`ddl-auto: validate` instructs Hibernate to verify application entity mappings. It does not create `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES` on behalf of Spring Session. Use Flyway/Liquibase or Spring Session scripts for session tables, while business entity schemas can be managed by the same migration tool per project policy.

Do not map session tables into JPA entities purely for convenience. Spring Session's repository already manages lifecycle, serialization, and session queries; applications should use `HttpSession` or Spring Session APIs instead of editing tables directly in business logic.

## 11. Customizing Table and Schema Names

Spring Session JDBC typically uses default table names `SPRING_SESSION` and `SPRING_SESSION_ATTRIBUTES`. If an organization needs a custom prefix or schema, configure `tableName`/`spring.session.jdbc.table-name` per your version's API and create migrations matching that configuration.

Example Boot configuration:

```yaml
spring:
  session:
    jdbc:
      table-name: APP_SESSION
      initialize-schema: never
```

When using a custom table name, verify how the repository derives the attributes table name according to your library version's convention, then check the actual SQL. Do not rename only the parent table in the database while forgetting the attributes table, indexes, constraints, or repository configuration.

Database schema names must also be consistent between the migration account and the application account. If migrations create tables in the `app_data` schema while the application connection looks in another default schema, requests may report table not found even though the tables actually exist.

## 12. Safe Deployment Order

In environments with traffic, migrations should be rolled out in order:

1. Identify the database, schema, table names, and Spring Session version.
2. Prepare migrations and review SQL before applying.
3. Back up or confirm recovery plans per database policy.
4. Execute migrations using an account with DDL privileges before deploying the application that requires the new schema.
5. Verify tables, indexes, primary keys, and foreign keys exist.
6. Configure the application not to run table-creation scripts automatically if a migration tool manages them.
7. Deploy the application and verify session creation, reading, updating, expiration, and logout.
8. Monitor SQL errors, latency, and session cleanup queries after rollout.

If modifying an active schema holding data, prefer an expand/contract approach: add new structures while the old version still works, migrate the application, and only remove old structures once dependencies are gone. Never drop active session tables just to re-run an initialization script.

## 13. Verifying the Schema After Initialization

After running migrations, verify the actual structure using database tools. Check that:

- Both session and attributes tables exist in the right schema.
- `PRIMARY_ID` is the primary key of the session table.
- `SESSION_ID` has a unique constraint/index.
- `SESSION_PRIMARY_ID` references `SPRING_SESSION.PRIMARY_ID`.
- The foreign key cascades deletes when a session is deleted.
- `ATTRIBUTE_NAME` participates in the composite primary key alongside `SESSION_PRIMARY_ID`.
- Indexes on `EXPIRY_TIME` and `PRINCIPAL_NAME` exist per the standard schema.
- Binary and numeric types match the database.
- The application account has necessary `SELECT`/`INSERT`/`UPDATE`/`DELETE` privileges without necessarily holding DDL privileges.

A basic verification query:

```sql
SELECT PRIMARY_ID,
       SESSION_ID,
       CREATION_TIME,
       LAST_ACCESS_TIME,
       MAX_INACTIVE_INTERVAL,
       EXPIRY_TIME,
       PRINCIPAL_NAME
FROM SPRING_SESSION;
```

In production, query only necessary metadata and avoid exporting session IDs or sensitive principals to unprotected destinations. Never modify session data via manual SQL while the application is running.

## 14. Testing Schemas and Migrations

Test migrations against the exact database engine used by the application. H2 can be helpful for fast tests, yet does not guarantee identical syntax, data types, indexes, locking, and transactions as PostgreSQL, MySQL, Oracle, or SQL Server.

An integration test suite should:

1. Create an empty database for testing.
2. Run Flyway or Liquibase from an empty schema state.
3. Start the application with Spring Session JDBC.
4. Create a session and save a few attributes.
5. Reload the session using the cookie/session ID in a follow-up request.
6. Verify the session row and attribute rows are created with the right relationship.
7. Invalidate the session and confirm the parent row and related attributes are deleted per repository/schema behavior.
8. Run migrations against a database containing sample data to test upgrades.
9. Start the application with `initialize-schema: never` to confirm migrations supplied the full schema.

If using Testcontainers, pick a database image matching the deployment environment's major version or a supported version. Testing migrations on a real database catches errors such as wrong `BLOB`/`BYTEA` types, identifier casing differences, index syntax, or column length limits.

## 15. Common Errors and How to Handle Them

| Symptom | Possible cause | How to check |
|---|---|---|
| `table not found` when request creates session | Schema not run or wrong schema/database | Check datasource, active schema, and migration history |
| Missing column when saving session | Script version mismatch or custom migration omitted column | Compare schema against dependency's bundled script |
| Cannot store binary attribute | Wrong `BLOB`/`BYTEA` type or column limit | Check data types per DB vendor |
| Unique violation on `SESSION_ID` | Schema lacks unique index or duplicate data from manual edits | Check indexes and never generate session IDs manually |
| Session deleted but attributes remain | Missing foreign key cascade or deletion bypassed repository | Check FK and data deletion paths |
| Boot reports table already exists | `always` script ran on schema already created by migrations | Set `initialize-schema: never` when using Flyway/Liquibase |
| Flyway checksum mismatch | Applied migration file was edited | Restore old migration file and create a new migration |
| App cannot see created tables | Migration and app use different schemas/catalogs | Compare JDBC URL, default schema, and account permissions |
| Session cleanup query is slow | Missing `EXPIRY_TIME` index or index unused | Check indexes and execution plans |

## 16. Design Principles

- Use the schema script matching your Spring Session JDBC version.
- In learning environments, `initialize-schema: always` can be used with disposable databases.
- In shared/production environments, choose Flyway or Liquibase as the source of truth for schema management.
- When a migration tool manages session tables, set `spring.session.jdbc.initialize-schema: never`.
- Create complete `SPRING_SESSION`, `SPRING_SESSION_ATTRIBUTES`, keys, indexes, and foreign keys.
- Preserve the distinct roles of `PRIMARY_ID` and `SESSION_ID`; the attributes table references `PRIMARY_ID`.
- Do not use Hibernate `ddl-auto` in place of Spring Session migrations.
- Run migrations before deploying an application requiring a new schema and test against the target database vendor.
- Never edit executed migrations; create new migrations and follow expand/contract workflows when altering schemas with existing data.
- Separate migration DDL privileges from routine application DML privileges when operational architecture permits.

The JDBC schema is part of the contract between Spring Session and the database. Initializing tables, columns, keys, and indexes accurately enables the repository to locate sessions, store attributes, and clean up expired data properly. Automatic scripts are convenient for learning environments; using Flyway or Liquibase in environments holding real data keeps schemas versioned and consistently deployed across instances.
