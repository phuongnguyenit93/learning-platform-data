# Spring Session JDBC and the Need for a Relational Database

Spring Session allows Servlet applications to continue using the familiar `HttpSession`, while session data is stored in a shared repository. When choosing JDBC, sessions are stored in relational database tables through `JdbcIndexedSessionRepository`. Multiple application instances can read and update sessions together if they connect to the same database and use the same schema, configuration, and compatible data format.

JDBC is a suitable choice when an organization already has a well-operated relational database platform, wants to reduce the number of systems to manage, or needs to place session data within existing database infrastructure. However, sessions have frequent-access and short-lived characteristics; putting them into the business database can increase write load, transactions, indexes, and cleanup work. Therefore, the decision to use JDBC should be based on operational requirements and actual load.

This guide explains how Spring Session JDBC works, when to choose a relational database, how to configure the repository and schema, how session data is stored, expiration handling, transactions, security, testing, and multi-instance operations.

## 1. What Problem Does Spring Session JDBC Solve?

In a default Servlet application, `HttpSession` is typically managed by the Servlet container. When deploying multiple instances, sessions in one node's memory are not automatically available on other nodes. Sticky sessions at the load balancer can keep a user's requests on the same node, but do not completely solve node restarts, scaling, or failover.

Spring Session replaces the default session storage with a repository. With JDBC, the repository stores data in a relational database:

~~~text
Browser
   |
   | Cookie containing session ID
   v
Load balancer
   |
   +------------------+
   |                  |
   v                  v
App instance A     App instance B
   |                  |
   +--------+---------+
            |
            v
      JdbcIndexedSessionRepository
            |
            v
     Shared relational database
       SPRING_SESSION
       SPRING_SESSION_ATTRIBUTES
~~~

When a request arrives at instance A, Spring Session uses the session ID in the cookie to look up the session in the database. The next request may arrive at instance B; node B looks up the same session ID in the same repository and continues processing.

Spring Session JDBC helps:

- Share sessions across multiple instances without relying on each node's local memory.
- Preserve sessions across instance restarts or replacements, as long as the database and session data remain valid.
- Leverage existing database backup, replication, monitoring, access control, and recovery procedures.
- Look up sessions by session ID and by principal name through the indexed repository.
- Manage inactivity timeouts and clean up expired session rows with a cleanup task.

Spring Session does not turn the database into a place to store all business state. Sessions should still hold small data tied to the current interaction, such as locale, certain UI choices, a cart reference ID, or `SecurityContext`. Orders, inventory, payments, and data requiring business consistency still belong in business tables and services.

## 2. When Should You Choose JDBC?

A relational database is often suitable if an organization already has stable SQL infrastructure, an operations team familiar with the database, and session load that can be served by existing capacity or a dedicated database.

| Need or condition | JDBC may be suitable when |
|---|---|
| Existing infrastructure | The organization already operates PostgreSQL, MySQL, SQL Server, Oracle, or a relational database supported by Spring Session |
| Data governance | You need to leverage database backup, replication, monitoring, authorization, and recovery workflows |
| Multiple instances | Nodes can connect to the same database with suitable latency and availability |
| Administrative queries | You need to look up sessions by principal name or expiration time using existing indexes |
| Load level | The number of sessions and update frequency do not overload the database |
| Deployment architecture | You can separate the session pool or database from business query load when needed |

JDBC may be less suitable if the application has very high request volume, sessions are updated continuously, or the relational database is already a bottleneck for business transactions. Every session access can update metadata and expiration time, so an endpoint that only reads business data may still trigger a session write if it accesses `HttpSession`.

### Comparing JDBC with Redis

| Criterion | Spring Session JDBC | Spring Session Redis |
|---|---|---|
| Data store | Tables in a relational database | Redis keys and data structures |
| Expiration | Expiration timestamp column and cleanup job | Key TTL and expiration mechanism |
| Cross-instance sharing | Through the same database | Through the same Redis deployment |
| Principal lookup | `JdbcIndexedSessionRepository` supports principal indexing | `RedisIndexedSessionRepository` supports principal indexing |
| Lifecycle events | `JdbcIndexedSessionRepository` does not publish built-in session events like Redis indexed | Redis indexed has an event mechanism based on notifications/Pub/Sub |
| Operations | Uses SQL tools, transactions, backups, and database monitoring | Requires operating Redis, memory, persistence, replication, and notifications |
| Write load | Can generate UPDATE/INSERT operations and database transactions | Can generate Redis commands and replication traffic |
| Best fit | Organizations wanting to use SQL infrastructure with appropriate load | Organizations needing a dedicated session store with Redis characteristics |

There is no single best option for every system. Compare latency, throughput, availability, resilience, operational cost, and lookup requirements. Do not choose JDBC simply because a database is already available if session traffic can compete directly with critical transactions.

## 3. JdbcIndexedSessionRepository and the Common Session API

Spring Session JDBC uses `JdbcIndexedSessionRepository`. This repository implements `SessionRepository` and `FindByIndexNameSessionRepository`, so the application can:

- Create sessions.
- Find sessions by session ID.
- Save session changes.
- Delete sessions.
- Find sessions by principal name.

In a Servlet application, `SessionRepositoryFilter` bridges the repository with `HttpSession`. Controllers and services can continue using `HttpSession` as before:

~~~java
@GetMapping("/preferences")
public PreferencesView preferences(HttpSession session) {
    String locale = (String) session.getAttribute("app.locale");
    return preferencesService.load(locale);
}
~~~

Controllers do not need to write SQL themselves to find a session. The Spring Session filter loads the session via the repository and saves changes according to the configured `FlushMode`/`SaveMode`.

One benefit of the indexed repository is looking up sessions by principal:

~~~java
Map<String, ? extends Session> userSessions =
        sessionRepository.findByPrincipalName(principalName);
~~~

The result is a map from session ID to `Session` object. Do not return `Session` objects directly from an API; create a DTO containing only safe data. A `Session` may contain `SecurityContext` and internal attributes.

## 4. Configuring Spring Session JDBC

### Dependencies

The application requires Spring Session JDBC and the JDBC support of Spring Boot or Spring Framework. With Spring Boot, you typically use the JDBC starter to provide `DataSource` and the Spring Session JDBC starter to provide the repository:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-jdbc</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.session</groupId>
        <artifactId>spring-session-jdbc</artifactId>
    </dependency>
</dependencies>
~~~

Dependency versions should be managed by Spring Boot dependency management or a compatible BOM. Do not manually choose a Spring Session version that is incompatible with the application's Spring Framework/Spring Boot version.

### Java Configuration

For a Servlet application using Java configuration, enable JDBC sessions:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.jdbc.config.annotation.web.http.EnableJdbcHttpSession;

@Configuration
@EnableJdbcHttpSession(
    maxInactiveIntervalInSeconds = 1800,
    tableName = "SPRING_SESSION"
)
public class SessionConfiguration {
}
~~~

This configuration requires a `DataSource` that can be injected into Spring Session. In a Spring Boot application, the `DataSource` is usually created from the existing datasource configuration. In a standalone Spring Framework application, you must declare an appropriate `DataSource` and transaction infrastructure.

`@EnableJdbcHttpSession` activates JDBC configuration and creates the Spring Session filter bean named `springSessionRepositoryFilter`. The filter wraps requests so `HttpSession` calls go through `JdbcIndexedSessionRepository`.

Do not enable `@EnableJdbcHttpSession` simultaneously with another session repository configuration for the same Servlet application. If the application uses Spring Boot auto-configuration, check the active auto-configuration mechanism before declaring the annotation manually to avoid creating duplicate configurations or filters.

### Spring Boot Configuration

With Spring Boot, you can use the starter and configure the `DataSource` in `application.yml`. Illustrative example:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://db.internal:5432/appdb
    username: app_session_user
    password: ${SESSION_DB_PASSWORD}
    hikari:
      maximum-pool-size: 20

  session:
    jdbc:
      initialize-schema: never
      table-name: SPRING_SESSION
    timeout: 30m
~~~

Property names and configuration capabilities may vary by Spring Boot version. Check the configuration metadata for the version you are using. Do not store passwords directly in committed configuration files; use a secret manager or protected environment variables.

In production, it is generally best to manage the schema with a migration tool such as Flyway or Liquibase and set `initialize-schema` to `never`. Automatic schema initialization can be useful in development or test environments, but table-creation privileges should not be granted arbitrarily to the production runtime account.

## 5. Which Tables Are in the JDBC Schema?

The default Spring Session JDBC schema typically consists of two tables:

- `SPRING_SESSION` stores session metadata.
- `SPRING_SESSION_ATTRIBUTES` stores individual session attributes.

Conceptual structure:

~~~text
SPRING_SESSION
  PRIMARY_ID
  SESSION_ID
  CREATION_TIME
  LAST_ACCESS_TIME
  MAX_INACTIVE_INTERVAL
  EXPIRY_TIME
  PRINCIPAL_NAME

SPRING_SESSION_ATTRIBUTES
  SESSION_PRIMARY_ID
  ATTRIBUTE_NAME
  ATTRIBUTE_BYTES
~~~

Main columns:

| Column | Role |
|---|---|
| PRIMARY_ID | Internal key of the session row |
| SESSION_ID | Session ID sent by the client via cookie |
| CREATION_TIME | Session creation timestamp |
| LAST_ACCESS_TIME | Most recent access timestamp |
| MAX_INACTIVE_INTERVAL | Maximum inactivity duration, in seconds |
| EXPIRY_TIME | Session expiration timestamp, used for lookup and cleanup |
| PRINCIPAL_NAME | Principal name, if determined by the repository |
| SESSION_PRIMARY_ID | Foreign key from the attributes table to the session row |
| ATTRIBUTE_NAME | Attribute name in `HttpSession` |
| ATTRIBUTE_BYTES | Serialized attribute payload |

`SPRING_SESSION` has the internal primary key `PRIMARY_ID` and a unique index on `SESSION_ID`. Indexes usually also include `EXPIRY_TIME` to support cleanup and `PRINCIPAL_NAME` to look up sessions by user. The attributes table uses a composite primary key of `SESSION_PRIMARY_ID` and `ATTRIBUTE_NAME`; a foreign key links to the session table and typically cascades deletes when the session is deleted.

### Illustrative PostgreSQL Schema Example

~~~sql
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
        REFERENCES SPRING_SESSION(PRIMARY_ID)
        ON DELETE CASCADE
);
~~~

This is an example for PostgreSQL to explain the structure. Do not use it verbatim for every database: the binary data type may be `BLOB`, `BYTEA`, or a corresponding type; index syntax, foreign keys, and identifier limits also differ. Spring Session provides schema scripts for each supported database. Use the exact script for your actual dialect or port its contents into your project's migrations.

Do not modify column names or data types without checking the SQL statements used by the repository. If you change the table name, configure `tableName` accordingly and ensure the migration creates both the session table and the attributes table along with their indexes.

## 6. Why Are Attributes Stored in a Separate Table?

Session metadata has a relatively fixed structure, while attributes added by the application vary in count and data type. Separating attributes into a separate table allows the repository to add, update, or delete an attribute by name without creating a SQL column for each application attribute.

For example, a session might look like:

~~~text
SPRING_SESSION
  PRIMARY_ID = p-100
  SESSION_ID = s-abc
  LAST_ACCESS_TIME = ...
  EXPIRY_TIME = ...
  PRINCIPAL_NAME = linh.nguyen

SPRING_SESSION_ATTRIBUTES
  p-100 | SPRING_SECURITY_CONTEXT | <serialized bytes>
  p-100 | app.locale             | <serialized bytes>
  p-100 | app.activeCartId       | <serialized bytes>
~~~

`ATTRIBUTE_BYTES` holds converted/serialized data. Do not assume that values can be read directly as SQL text. Depending on the serializer, the data may be a byte array that is not human-readable.

Do not store JPA entities, Hibernate proxies, connections, streams, or request-scoped objects in the session. Prefer reference IDs and small DTOs. This reduces data size, serialization time, and incompatibility risks during application upgrades.

## 7. Serialization and Version Compatibility

The JDBC repository must convert Java attributes into binary data to store in `ATTRIBUTE_BYTES`, and convert them back into objects when reading. The conversion mechanism depends on `ConversionService` and the application's serializer configuration. The default configuration usually relies on Java serialization for `Serializable` attributes.

If sessions survive across deployments, the serializer and attribute classes must remain compatible. Changes that can render old sessions unreadable include:

- Changing a package or class name.
- Changing field types or class hierarchy.
- Changing `serialVersionUID` incompatibly.
- Removing or renaming an enum value.
- Switching the serializer from Java serialization to JSON without a migration/conversion step.
- Upgrading Spring Security such that the principal or `Authentication` class changes.

For data that must persist across deployments, test with fixtures generated by the old artifact. Do not merely create objects with the new classes and serialize them in the same test, because that does not verify backward compatibility.

Practical guidelines:

- Store reference IDs instead of entire entities.
- Use small, stable data types.
- Do not use enum ordinals as long-lived stored data.
- If a payload has a long lifecycle, add a schema version and conversion mapper.
- Test `SecurityContext`, principal, and authorities across upgrades.
- If an old session cannot be read safely, require re-authentication according to policy; do not ignore deserialization errors and continue granting access.

Changing the SQL schema and changing the attribute format are two distinct changes. Table migrations may succeed while old bytes still fail to deserialize. Both the database schema and session payloads must be tested.

## 8. Session Expiration and Cleanup in JDBC

JDBC does not have automatic per-row TTL like Redis. Spring Session stores the expiration timestamp in the `EXPIRY_TIME` column and uses `MAX_INACTIVE_INTERVAL` along with `LAST_ACCESS_TIME` to manage inactivity periods.

Conceptually:

~~~text
EXPIRY_TIME = LAST_ACCESS_TIME + MAX_INACTIVE_INTERVAL
~~~

When a session is accessed and saved, the repository updates the access timestamp and expiration timestamp. If the user is inactive beyond the configured duration, the session is no longer valid even though the row may not have been physically deleted yet.

`JdbcIndexedSessionRepository` has a cleanup task to delete expired sessions along with their related attributes. The default cleanup schedule usually runs every minute and can be configured via `cleanupCron` on `@EnableJdbcHttpSession` or the corresponding Spring Boot property.

Example:

~~~java
@Configuration
@EnableJdbcHttpSession(
    maxInactiveIntervalInSeconds = 1800,
    cleanupCron = "0 * * * * *"
)
public class SessionConfiguration {
}
~~~

The cleanup job helps bound stale data accumulation. It is not the sole mechanism that determines whether a session is still valid. The repository must reject expired sessions upon lookup, even if cleanup has not yet processed that row.

### Cookies and Server-Side Timeouts

Browser cookies and database sessions have separate lifecycles. A non-expired cookie does not prove the session in the database is still valid. A cookie may be deleted while the session row remains until timeout or cleanup handles it.

You need to coordinate:

- Server-side inactivity timeout.
- Browser cookie lifetime.
- Absolute timeout policy if required by business rules.
- Logout and session invalidation flows.
- Cleanup job and retention of residual data.

Do not rely on closing a browser tab as a guarantee that the session has been deleted from the database.

## 9. Principal Index and Per-User Session Management

`JdbcIndexedSessionRepository` supports `FindByIndexNameSessionRepository`. The repository stores the principal name in the `PRINCIPAL_NAME` column and has an index to look up a user's sessions.

In a Spring Security application, Spring Session can determine the principal from the `SecurityContext` stored in the session. With a custom authentication mechanism, the application can set the principal index attribute using the Spring Session API:

~~~java
session.setAttribute(
    FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
    principalName
);
~~~

The principal value must come from a trusted authentication result, not directly from the client request. The principal name must be stable and consistent between writes and queries.

Example of finding sessions:

~~~java
Map<String, ? extends Session> sessions =
        repository.findByPrincipalName(authentication.getName());
~~~

You can use this capability to list active login sessions or revoke specific sessions. Before deleting, verify that the session ID belongs to the current principal or a principal the caller has administrative permission to manage. Do not return `Session` objects directly from an API and do not log session IDs.

The JDBC repository has a principal index, but it does not publish built-in session lifecycle events like `RedisIndexedSessionRepository`. If business logic requires reliable notification when a session is deleted or expires, design an audit/outbox or separate event mechanism. Do not assume the JDBC cleanup job will emit `SessionExpiredEvent` to listeners.

## 10. Transactions and Session Save Boundaries

`JdbcIndexedSessionRepository` uses transactions to execute session and attribute save operations. The repository's default configuration uses transaction operations with `REQUIRES_NEW` propagation so that session operations have their own transaction when appropriate.

This has an important consequence: do not assume session changes and business changes within the same request always commit or roll back together.

Example:

~~~java
@Transactional
public void submitOrder(HttpSession session, OrderCommand command) {
    orderService.createOrder(command);
    session.setAttribute("app.lastOrderId", command.orderId());
}
~~~

If the session repository uses a separate transaction, saving the session may commit independently of the order creation transaction. Therefore, do not use the session to record transaction state that requires atomicity with the business database.

For orders, payments, inventory, or money transfers, store data inside business transactions and use appropriate locking or optimistic locking. Sessions should only hold references or UI state.

### FlushMode and SaveMode

The two policies serve distinct purposes:

- `FlushMode` determines when session changes are written to the repository.
- `SaveMode` determines which attributes are included in the save operation.

Common options include `FlushMode.ON_SAVE` or `IMMEDIATE`, and `SaveMode.ON_SET_ATTRIBUTE`, `ON_GET_ATTRIBUTE`, or `ALWAYS`. For typical web applications, `ON_SAVE` with `ON_SET_ATTRIBUTE` is usually a reasonable starting point. If code mutates an object in place without calling `setAttribute` again, fix the update pattern or consider `ON_GET_ATTRIBUTE` after measuring its impact.

Do not treat `SaveMode` as a way to disable metadata writes. Requests that access the session can still update `lastAccessedTime` and the session expiration. Even an endpoint that only reads business data may still trigger writes to the session table.

## 11. Database Load and Operational Strategies

JDBC sessions place load on the database based on session count and access frequency. Operations may include:

- `SELECT` session by `SESSION_ID`.
- `SELECT`/read attributes in `SPRING_SESSION_ATTRIBUTES`.
- `INSERT` new session.
- `UPDATE` last access and expiration timestamps.
- `INSERT`, `UPDATE`, or `DELETE` attributes.
- `DELETE` expired sessions and related attributes.

Load depends on `FlushMode`, `SaveMode`, session size, the number of requests accessing the session, and the number of attributes read/written.

### Separating the Session Pool or Database

If session traffic competes with business transactions, consider:

- Using a dedicated database for sessions.
- Using a separate schema or separate table prefix.
- Using a separate `DataSource`/pool to bound session connections.
- Setting size limits on session attributes.
- Reducing unnecessary `HttpSession` accesses.
- Measuring and optimizing queries/indexes before increasing pool size.

Separating pools isolates connection counts, but does not add CPU/I/O capacity if the same database server is still used. A separate database or separate instance provides a clearer resource boundary.

### Connection Pools

Each application instance may have its own connection pool. When scaling the number of instances, the total potential connections is the sum of pools across all nodes. For example, 10 instances with `maximum-pool-size` 20 can open up to 200 connections if every pool is fully utilized.

Size total pools according to load and database limits. Do not increase pool size merely to mask slow queries; that can overload the database further.

## 12. Schema Migrations and Multiple Instances

The session schema is part of the contract between application versions. All instances must use the same table names, columns, indexes, and compatible data types.

In production:

- Use schema scripts matching the database vendor.
- Manage schema changes with Flyway/Liquibase or a controlled migration process.
- Do not let every instance run DDL automatically on startup.
- Use a separate migration account with DDL privileges.
- The runtime account should only have the necessary `SELECT`/`INSERT`/`UPDATE`/`DELETE` permissions on session tables.
- Test migrations on a schema copy with representative data before deployment.
- When changing `tableName`, update migrations and configuration consistently across all nodes.

Rolling deployments require schema compatibility. If a new version requires a new column that old nodes do not yet know about, use an expand-contract strategy: add the schema in a backward-compatible way first, deploy code that reads/writes compatibly, and only remove the old structure in a later release.

Along with the schema, serializers and session attribute classes must also remain compatible. A compatible SQL schema does not guarantee that bytes in `ATTRIBUTE_BYTES` can be deserialized by older or newer versions.

## 13. Securing Session Data in the Database

Sessions often contain authentication data and user context. When storing via JDBC, protect the connection, database permissions, and stored data.

- Use TLS when connecting to the database over the network.
- Restrict runtime account permissions to the exact session schema and tables.
- Separate the migration account with DDL privileges from the runtime account.
- Encrypt data at rest according to database/storage policy.
- Protect database backups and replicas because they may contain `SecurityContext` and user data.
- Do not log session IDs, cookies, tokens, or session attribute contents.
- Do not place session IDs in URLs or metric labels.
- Limit data retention and verify that cleanup is functioning.
- Use a secret manager for database passwords.

Java serialization is not encryption. Byte data in `ATTRIBUTE_BYTES` must not be treated as secret just because it cannot be read as SQL text. Anyone with database access and the corresponding classes can decode the contents. If payload-level protection is required, design encryption and key management separately, and test key rotation and reading older data.

## 14. Testing Spring Session JDBC

Testing with `MockHttpSession` can verify controllers, but it does not prove that the JDBC repository, schema, transactions, or cleanup work. Integration tests against a production-compatible database are needed, potentially using Testcontainers.

Cases to verify:

| Test case | Expected result to confirm |
|---|---|
| Create session | Row exists in `SPRING_SESSION` along with corresponding attributes |
| Subsequent request | Same cookie reloads the right session |
| Update attribute | Data in `SPRING_SESSION_ATTRIBUTES` is updated |
| Remove attribute | Attribute row is removed |
| Invalidate session | Session is deleted and related attributes are cascaded/deleted |
| Expiration | `findById` does not return a valid session after timeout |
| Cleanup | Job deletes expired rows and attribute data |
| Principal lookup | `findByPrincipalName` returns the user's sessions |
| Multiple instances | Node A creates, node B can read the same session |
| Transactions | Confirm commit/rollback boundaries per repository configuration |
| Legacy deserialization | Sessions written by a previous artifact can be read or are cleanly rejected |
| Database outage | Connection errors are distinguished from a non-existent session |

Conceptual repository test example:

~~~java
@Test
void sessionCanBeReadByAnotherRequest() {
    Session session = repository.createSession();
    session.setAttribute("app.locale", "vi-VN");
    repository.save(session);

    Session loaded = repository.findById(session.getId());

    assertThat(loaded).isNotNull();
    assertThat(loaded.getAttribute("app.locale")).isEqualTo("vi-VN");
}
~~~

For expiration tests, configure a short `maxInactiveInterval` and use bounded polling to verify the repository no longer returns a valid session. Do not check only whether the physical row has been deleted; the cleanup job may run after logical expiration.

For multi-instance tests, two application contexts or two test applications must share the same database, schema, `tableName`, and serializer. Testing a single repository object does not prove configuration consistency across nodes.

## 15. Troubleshooting Common Issues

| Symptom | Possible cause | How to check |
|---|---|---|
| Application fails to start repository | Missing `DataSource` or transaction infrastructure | Check beans, URL, credentials, and driver |
| Missing table or column errors | Schema not installed or wrong vendor migration | Check script/schema version and runtime permissions |
| Request creates session but next request cannot find it | Mismatched cookie, `tableName`, database, or node configuration | Compare response cookies and configuration across all instances |
| Users logged out after deployment | Incompatible serializer/class or changed schema/namespace | Test legacy session fixtures and migrations |
| Increased database write load | Many requests accessing sessions, `SaveMode`/`FlushMode`, or large sessions | Measure queries, connection pool, and attribute sizes |
| Session expired but rows remain | Cleanup has not run or the job failed | Check `EXPIRY_TIME` and cleanup schedule |
| Principal lookup returns empty | `PRINCIPAL_NAME` not resolved or inconsistent principal name | Check `SecurityContext` and index |
| Database deadlock or lock contention | Concurrent requests updating the session or cleanup contention | Inspect execution plans, transactions, and lock waits |
| Deserialization exception | Legacy payload or incompatible serializer | Check classpath, conversion, and fixtures |
| Only some nodes fail | Different `DataSource`, `tableName`, serializer, or dependency config | Compare runtime configuration and versions |

When a session is not found, the repository can return `null`. When the database is unreachable, that is an infrastructure error. Do not convert database errors into an anonymous state because that hides outages and can lead to incorrect authentication decisions. Similarly, a deserialization error does not mean the session has expired.

## 16. Workflow for Taking JDBC Sessions to Production

A practical rollout sequence:

1. Estimate expected session load: concurrent sessions, requests/second, attribute count, and average size.
2. Select the database and verify latency, availability, backups, replication, and connection limits.
3. Add the Spring Session JDBC dependency compatible with your Spring Boot/Framework version.
4. Configure `DataSource`, credentials, TLS, and pool settings.
5. Install the vendor-specific schema via controlled migrations.
6. Enable `@EnableJdbcHttpSession` or configure Spring Boot auto-configuration, using only one mechanism.
7. Choose timeout, `tableName`, `FlushMode`, and `SaveMode`.
8. Test cookies, login, logout, principal lookup, and multiple instances.
9. Test logical expiration, cleanup, and concurrent load.
10. Verify the serializer can read sessions persisting from the previous version.
11. Set up metrics for query latency, pool saturation, SQL errors, session lookup misses, and cleanup.
12. Prepare backup/restore and database outage procedures.

Load test with realistic request distributions. A read-only endpoint may still update `lastAccessTime`, so JDBC session load can approach the number of requests accessing the session rather than just requests modifying attributes.

## 17. When Should You Use a Dedicated Session Database?

Sharing the business database reduces infrastructure, but also makes session traffic and business transactions share resources. If sessions are updated very frequently, they can impact order, payment, or other critical transaction queries.

Consider a separate database/schema when:

- Session traffic grows rapidly and may compete for connections.
- Backup/retention requirements differ from business data.
- You want to restrict session access permissions to a separate account.
- You need to scale the session database independently.
- Session incidents must not exhaust connections for the business database.
- You want to purge or delete sessions without affecting business tables.

If using a separate schema on the same server, remember that CPU, I/O, WAL/transaction logs, and connections may still be shared. The required level of isolation determines whether separating schemas, separating databases, or separating database instances is needed.

## 18. Selection and Operations Checklist

Before choosing Spring Session JDBC, confirm:

- The relational database has sufficient throughput and availability for the session workload.
- All instances use the same database, schema, `tableName`, and serializer.
- The schema is created using vendor-appropriate scripts and managed via migrations.
- The runtime account has least-privilege permissions; the migration account is separate.
- Sessions store only small, necessary, serializable data.
- Timeouts and cleanup are configured and monitored.
- It is understood that the JDBC repository does not provide built-in session lifecycle events like Redis indexed.
- It is understood that session transactions may be independent of business transactions.
- Principal lookup, logout, expiration, concurrency, and database outages have been tested.
- Rolling deployments and reading legacy sessions have been verified.
- Backups, logs, cookies, and session IDs are protected.
- Impact on connection pools and business queries has been measured.

Spring Session JDBC fits well when a relational database can handle the session load and the organization wants to leverage existing SQL infrastructure. `JdbcIndexedSessionRepository` provides shared session storage, principal-based lookup, and expiration-based cleanup. In return, the application must proactively manage schema, transactions, serialization, write load, and cleanup. Keep sessions small, use controlled migrations, and test multiple instances so JDBC session storage operates reliably across deployments.

## References

- [Spring Session — JDBC Configuration](https://docs.spring.io/spring-session/reference/configuration/jdbc.html)
- [JdbcIndexedSessionRepository Javadoc](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/jdbc/JdbcIndexedSessionRepository.html)
- [EnableJdbcHttpSession Javadoc](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/jdbc/config/annotation/web/http/EnableJdbcHttpSession.html)
- [Spring Boot — Spring Session properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html)
- [Spring Framework — JDBC](https://docs.spring.io/spring-framework/reference/data-access/jdbc.html)
