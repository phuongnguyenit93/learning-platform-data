# @EnableJdbcHttpSession and Spring Boot Auto-Configuration

Spring Session JDBC stores session state in a relational database so multiple application instances can share sessions. In a Servlet application, Spring Session replaces the container's local session storage with a JDBC repository. The application still works with `HttpSession`, while Spring Session handles loading, saving, expiring, and deleting session data.

There are two common ways to configure it: enabling Spring Session with the `@EnableJdbcHttpSession` annotation or letting Spring Boot auto-configure it based on dependencies, a `DataSource`, and `spring.session` properties. Both approaches aim to create the JDBC repository and register the session management filter, though the level of explicit configuration and initialization responsibility differs.

## Objectives

After this lesson, you will be able to:

- Explain the role of `@EnableJdbcHttpSession` in a Servlet application.
- Configure Spring Session JDBC using Spring Boot auto-configuration.
- Prepare dependencies, `DataSource`, transaction manager, and schema.
- Distinguish repository configuration from database table initialization.
- Choose a single consistent configuration mechanism and avoid duplicate repositories or filters.
- Test saving, reading, expiring, and sharing sessions across multiple instances.

## 1. Where Does Spring Session JDBC Operate?

In a Servlet application, `SessionRepositoryFilter` wraps the request and response. When a controller or filter calls `request.getSession()`, the Servlet API is mapped to Spring Session's repository. With JDBC, the repository is typically `JdbcIndexedSessionRepository`, which stores sessions and attributes in relational tables.

High-level processing flow:

~~~mermaid
sequenceDiagram
    participant C as Browser
    participant F as SessionRepositoryFilter
    participant R as JdbcIndexedSessionRepository
    participant D as Database
    C->>F: Request with session cookie
    F->>R: Look up session by ID
    R->>D: SELECT session and attributes
    D-->>R: Session data
    R-->>F: HttpSession managed by Spring Session
    F->>F: Controllers and filters process request
    F->>R: Save changes before response completes
    R->>D: INSERT/UPDATE/DELETE
    D-->>R: Transaction result
    R-->>F: Session save complete
    F-->>C: Response and session cookie if needed
~~~

The repository uses a shared database, so instance A can create a session and instance B can read it back. This is useful when running behind a load balancer without relying on sticky sessions. All instances must use the same database, schema, table names, attribute serialization approach, and timeout policy.

Spring Session JDBC is a synchronous Servlet integration. Do not apply `@EnableJdbcHttpSession` to a WebFlux application. Reactive applications require an appropriate reactive session repository; blocking JDBC does not become reactive simply by being called from a WebFlux handler.

## 2. Required Dependencies

A Spring Boot Servlet application using JDBC typically needs:

| Dependency | Role |
|---|---|
| `spring-boot-starter-web` | Spring MVC and Servlet runtime |
| `spring-boot-starter-jdbc` | `DataSource`, JDBC, and transaction infrastructure |
| `spring-session-jdbc` | JDBC session storage repository |
| JDBC driver | Connects to the actual database, e.g., PostgreSQL or MySQL |

Maven example:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-jdbc</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.session</groupId>
        <artifactId>spring-session-jdbc</artifactId>
    </dependency>

    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

This example uses PostgreSQL; swap the driver for your project's database engine. When a project uses the Spring Boot parent or BOM, do not manually specify versions for Spring Session, Spring JDBC, and the driver if the BOM already manages them. Choose a Spring Boot release line compatible with your JDK and use the library versions provided by its dependency management.

If the application does not use Spring Boot, the development team must manually manage versions for Spring Framework, Spring Session, the JDBC driver, and related libraries. Check the compatibility matrix before combining versions.

## 3. Configuring via Spring Boot Auto-Configuration

With Spring Boot, the simplest approach is usually adding `spring-session-jdbc`, providing a `DataSource`, and setting `spring.session` properties. Boot detects these components and configures the JDBC repository and corresponding Servlet filter.

Example `application.yml` for PostgreSQL:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/appdb
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
    driver-class-name: org.postgresql.Driver

  session:
    store-type: jdbc
    timeout: 30m
    jdbc:
      initialize-schema: always
      table-name: SPRING_SESSION
      cleanup-cron: "0 * * * * *"
~~~

Values in this example:

- `spring.datasource.*` configures the database connection. In production, retrieve credentials from a secret manager or environment variables; do not commit real passwords to source control.
- `spring.session.store-type: jdbc` requests JDBC when the Boot line supports this store-selection property. If only one session repository type is on the classpath, some versions can infer it automatically; when multiple stores are present, configure it explicitly per your version's documentation.
- `spring.session.timeout` sets the maximum session inactivity period. Choose a value matching security policy and user experience.
- `spring.session.jdbc.initialize-schema` controls schema initialization. `always` is useful in development or test environments; production should manage the schema with migrations.
- `table-name` specifies the table name used by the repository. If you change the table name, the database schema must also be created with the matching name and structure.
- `cleanup-cron` configures the schedule for cleaning up expired sessions if this property is supported in your Boot line. Verify the syntax and default value for your version.

Do not copy configuration verbatim across all Spring Boot versions without checking configuration metadata. Properties can change across release lines. Use configuration verified by IDE metadata or the official documentation for your exact version.

### 3.1. When Do You Need to Specify store-type?

If the application has only one available session repository, Boot can select it automatically based on present dependencies and beans. When the classpath contains multiple store types, such as Redis and JDBC, explicitly specify which store is used to avoid depending on auto-configuration order or runtime conditions:

~~~yaml
spring:
  session:
    store-type: jdbc
~~~

If your project's Boot version no longer provides this property or uses a different store-selection mechanism, use the configuration supported by that version. After startup, inspect auto-configuration logs and the actual repository bean to confirm the application is using JDBC.

## 4. Initializing the Schema for Spring Session

Spring Session JDBC requires tables to store session metadata and attributes. The standard schema typically consists of:

| Table | Role |
|---|---|
| `SPRING_SESSION` | Session metadata such as primary ID, session ID, creation time, last access time, inactivity interval, expiration time, and principal name |
| `SPRING_SESSION_ATTRIBUTES` | Serialized session attributes, linked to the session via the primary key |

Column names, data types, indexes, and key types can vary by database vendor. Spring Session provides corresponding schema scripts for supported database systems. Use the exact script for your actual database rather than taking a PostgreSQL schema and applying it unmodified to SQL Server or Oracle.

In development, you can let Spring Boot initialize the schema:

~~~yaml
spring:
  session:
    jdbc:
      initialize-schema: always
~~~

For production, let a migration tool such as Flyway or Liquibase create and upgrade the tables:

~~~yaml
spring:
  session:
    jdbc:
      initialize-schema: never
~~~

Then include the database-appropriate Spring Session schema in your project's migration scripts. Migrations must run before application instances begin receiving traffic. Do not let multiple instances start up and run DDL concurrently against a production schema unless your deployment process controls that.

### 4.1. Renaming Tables

If using custom table names, such as `APP_SESSION` and `APP_SESSION_ATTRIBUTES`, ensure the repository and schema migrations agree. The repository's `table-name` property typically controls the main table name and attributes table name according to the implementation's convention; verify the table-naming convention in your version.

Do not change only the property and forget to update the schema. When the repository accesses a nonexistent table or one missing required columns/indexes, the application may fail to start or hit SQL errors on the first request that accesses a session.

## 5. Explicit Configuration with @EnableJdbcHttpSession

When not using Spring Boot auto-configuration for sessions or when explicit Java configuration is needed, you can enable Spring Session JDBC with `@EnableJdbcHttpSession`.

Example:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.FlushMode;
import org.springframework.session.SaveMode;
import org.springframework.session.jdbc.config.annotation.web.http.EnableJdbcHttpSession;

@Configuration
@EnableJdbcHttpSession(
        maxInactiveIntervalInSeconds = 1800,
        tableName = "SPRING_SESSION",
        flushMode = FlushMode.ON_SAVE,
        saveMode = SaveMode.ON_SET_ATTRIBUTE
)
public class JdbcSessionConfiguration {
}
~~~

This annotation activates Spring Session JDBC configuration for Servlet applications. It registers the repository component and `SessionRepositoryFilter` to map `HttpSession` to JDBC storage.

Illustrated parameters:

- `maxInactiveIntervalInSeconds` sets the inactivity timeout in seconds.
- `tableName` selects the session table name according to the version's capabilities.
- `flushMode` determines when changes are pushed to the repository.
- `saveMode` determines which attributes are saved.

Verify annotation attributes in the exact Spring Session version in use. If an attribute does not exist in an older version, use the configuration supported by that version.

The application needs a suitable `DataSource`. In plain Spring configuration, a transaction manager is typically also provided:

~~~java
import javax.sql.DataSource;

import org.springframework.context.annotation.Bean;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
PlatformTransactionManager transactionManager(DataSource dataSource) {
    return new DataSourceTransactionManager(dataSource);
}
~~~

This transaction manager snippet works for the corresponding Spring JDBC configuration; for Jakarta Servlet applications, the Servlet namespace changes, while `javax.sql.DataSource` remains a Java SE API. If using Spring Boot, the JDBC starter usually auto-configures `DataSource` and a transaction manager when connection details are available, so redeclaring it manually is unnecessary unless you have special requirements.

`@EnableJdbcHttpSession` does not replace creating the database or tables. The schema must exist before the repository accesses it. The annotation also does not configure reactive `WebSession`.

## 6. Comparing the Two Configuration Approaches

| Criterion | Spring Boot auto-configuration | `@EnableJdbcHttpSession` |
|---|---|---|
| Activation | Dependencies, `DataSource`, and matching properties | Annotation on a `@Configuration` class |
| Repository | Boot creates the repository based on conditions and selected store | Spring Session JDBC configuration imported by the annotation |
| Filter | Boot registers the filter via auto-configuration | Annotation configuration registers `SessionRepositoryFilter` |
| Timeout | Usually configured via `spring.session.timeout` | Can be set via `maxInactiveIntervalInSeconds` |
| Schema | Boot can initialize schema based on properties | You must ensure schema is created via migrations or scripts |
| Best fit | Boot applications using standard configuration | Manually configured Spring applications or those needing explicit Java configuration |

For typical Spring Boot applications, prefer auto-configuration to reduce boilerplate. Use the annotation when the project actively manages Spring Session configuration in Java or does not rely on Boot's auto-configuration mechanism.

Avoid enabling both mechanisms arbitrarily. Combining the annotation with Boot auto-configuration can create competing configurations, duplicate beans, or make it unclear which repository/filter is active. If there is a reason to combine them, verify auto-configuration conditions, actual beans, and filter order in your project's version.

## 7. Filter Order and Servlet Integration

`SessionRepositoryFilter` must run before other filters that use `HttpSession`, including security filters. Once this filter wraps the request/response, `getSession()` calls from downstream components are routed to the Spring Session repository.

In Spring Boot, filter registration order is usually configured automatically. If the application registers filters manually or uses an external container, check the actual order. A filter running before `SessionRepositoryFilter` may access the container's local session instead of the JDBC session, causing two separate session states.

If using Spring Security, test login, `SecurityContext` persistence, session fixation protection, and logout. Spring Security must work with the Spring Session-managed session; do not let a custom filter accidentally create a local session before Spring Session's filter.

## 8. Transactions and Database Permissions

Spring Session JDBC performs read/write operations on the database. The database must allow the application to:

- Read session metadata and attributes.
- Create new sessions.
- Update access timestamps and attributes.
- Delete expired or logged-out sessions.
- Clean up auxiliary data according to the schema and repository.

In production, use a database account with the least required privileges. The migration account may hold DDL privileges to create tables and indexes; the runtime account typically only needs DML privileges on the Spring Session tables.

The transaction manager must point to the same `DataSource` used by the repository. If the application has multiple databases, do not let the session repository accidentally use the wrong transaction manager or business datasource. Misconfiguration can cause session operations to run outside the intended transaction or connect to a database without the schema.

Size the connection pool sufficiently for both session load and business load. If every request needs to read and write the session, an undersized connection pool can increase wait times and cause timeouts. Monitor active connections, connection acquisition time, SQL latency, and database error counts.

## 9. Timeout, Cleanup, and Indexes

Session timeout is the maximum inactivity period, not an absolute account lifetime. Once a session expires, the repository must treat it as no longer valid, and the cleanup mechanism can delete the corresponding record.

Spring Session JDBC typically stores the expiration timestamp in the session table and has a scheduled task to clean up expired data. The cleanup cron schedule can be set via annotation or Boot property depending on version. Periodic cleanup means an expired record may remain in the database for some time after it is no longer considered a valid session.

Do not use "the record still exists in the table" as proof that a session is still valid. Requests loading a session must be checked by the repository against expiration time and current policy.

The standard schema includes indexes for querying by session ID, expiration time, and principal. If you alter the schema, retain indexes matching the repository queries. Missing indexes can make lookups and cleanup slow as the table grows.

## 10. Multi-Instance Deployment

When multiple instances share Spring Session JDBC:

- All nodes point to the same database or a database cluster with appropriate consistency semantics.
- Schema, table names, data types, and indexes must match.
- Timeouts, cookie resolvers, and session configurations must be uniform.
- All instances must use compatible attribute serialization.
- Nodes must run compatible Spring Session versions during rolling deployments.

Do not rely on sticky sessions as a prerequisite for session data availability. Clients may be routed to any instance; the shared repository is where state lives. Sticky sessions can be used as a routing optimization, but do not replace shared data requirements.

When upgrading application versions or schemas, roll out migrations in order: prepare a compatible schema, deploy nodes capable of reading existing data, shift traffic, monitor errors, and only then remove old structures. If changing the serializer or classes stored in sessions, account for sessions created by older nodes.

## 11. Testing JDBC Configuration

A minimal test suite should cover:

1. Application starts up and connects to the database.
2. Schema has all tables, columns, and indexes required by the repository.
3. A request creates a session and writes an attribute.
4. A subsequent request sends the session ID cookie and reads back the exact attribute.
5. A request updates or removes an attribute; changes are persisted after the response completes.
6. The session expires after timeout and is no longer accepted.
7. Logout deletes the session in the repository and the response handles the cookie appropriately.
8. Two instances sharing the same database can read the same session.
9. Database temporarily unavailable; the application handles errors per the designed policy.

In tests, you can use a database container or a suitable embedded database. H2 is useful for some fast tests, but does not fully replace testing against the same database engine used in production because column types, SQL dialects, transactions, and indexes may differ.

Inspect data directly with SQL in a test environment:

~~~sql
SELECT PRIMARY_ID, SESSION_ID, CREATION_TIME,
       LAST_ACCESS_TIME, EXPIRY_TIME, PRINCIPAL_NAME
FROM SPRING_SESSION;
~~~

And attributes:

~~~sql
SELECT SESSION_PRIMARY_ID, ATTRIBUTE_NAME
FROM SPRING_SESSION_ATTRIBUTES;
~~~

Table/column names in these examples reflect the common schema. Verify against the schema script for your exact database and Spring Session version. Do not query or export `ATTRIBUTE_BYTES` in production without an approved operational reason; this field may contain sensitive serialized data.

## 12. Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Application fails to create JDBC repository | Missing `spring-session-jdbc`, `DataSource`, or store config | Check dependencies, datasource, and auto-configuration conditions |
| Missing table error when request creates session | Schema not initialized or migration not run | Create the database-appropriate schema before receiving traffic |
| Boot chooses Redis instead of JDBC | Multiple stores present and repository not explicitly chosen | Set store type if supported by version; inspect actual repository bean |
| Controller sees session but another filter does not | Filter runs before `SessionRepositoryFilter` | Fix filter order and run integration tests |
| Instance A can read it but Instance B cannot | Nodes use different datasources, schemas, serializers, or cookies | Synchronize configuration across instances |
| Session table grows continuously | Cleanup not running, timeout too long, or cleanup SQL/index error | Check cleanup schedule, SQL logs, indexes, and timeout |
| Production startup fails on DDL | Runtime account lacks table-creation permissions or schema not migrated | Use separate migrations and set `initialize-schema` appropriately |
| Slow requests under high load | Small connection pool or session queries missing indexes | Measure pool usage, SQL latency, and check schema/indexes |

## 13. Pre-Production Checklist for JDBC Sessions

- [ ] Application is Servlet/MVC and uses `HttpSession`.
- [ ] `spring-session-jdbc`, JDBC starter, and appropriate driver are present.
- [ ] Either Boot auto-configuration or explicit annotation configuration is chosen.
- [ ] `DataSource` and transaction manager point to the right database.
- [ ] Vendor-specific schema, table names, and indexes are created before receiving traffic.
- [ ] Production uses Flyway/Liquibase or a controlled migration process.
- [ ] Timeout and cleanup schedule align with policy.
- [ ] All instances share the same schema, serializer, cookies, and timeout.
- [ ] Filter order is compatible with Spring Security and custom filters.
- [ ] Creating, reading, updating, deleting, and expiring sessions have been tested.
- [ ] Multiple instances and database connection errors have been tested.
- [ ] Database credentials and session attribute data are protected.

`@EnableJdbcHttpSession` provides an explicit way to configure Spring Session JDBC for Servlet applications; Spring Boot auto-configuration configures the repository from dependencies, a `DataSource`, and `spring.session` properties. Whichever approach you choose, the application still requires the database-appropriate schema, proper filter ordering, controlled timeouts and cleanup, and integration tests proving sessions are shared across instances. For standard Boot projects, auto-configuration usually reduces manual configuration; the annotation fits when the project actively manages Spring Session via Java configuration.
