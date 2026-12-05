# JdbcIndexedSessionRepository and Session Management Operations

Spring Session JDBC stores session state in a relational database and allows multiple Spring instances to restore sessions from a shared `DataSource`. The primary repository for this use case is `JdbcIndexedSessionRepository`. Beyond basic operations by session ID, the repository also supports finding sessions by principal name, enabling the application to manage a user's login sessions across multiple devices.

To use the repository properly, you must understand the table structure, the create–read–save–delete lifecycle, how the principal index works, expired session cleanup, and the limits around transactions and concurrent updates. These operations help implement logout, device management, and consistent multi-instance execution.

## 1. Role of JdbcIndexedSessionRepository

`JdbcIndexedSessionRepository` is the JDBC implementation of the `FindByIndexNameSessionRepository` contract. It provides standard `SessionRepository` operations along with the ability to look up sessions by an index, most commonly the principal name.

In a Servlet application, Spring Session connects the repository to the `HttpSession` API through `SessionRepositoryFilter`. Controllers continue using `request.getSession()`, `getAttribute`, `setAttribute`, and `invalidate`; the repository handles persisting data to the session tables.

```mermaid
flowchart LR
    C[Browser] --> F[SessionRepositoryFilter]
    F --> H[HttpSession API]
    H --> A[Spring MVC Application]
    F <--> R[JdbcIndexedSessionRepository]
    R <--> D[(Relational Database)]
```

Instances of the same application can share sessions when they access the same database, same schema/tables, same serialization approach, and same session ID/cookie configuration. Sharing a database is a necessary condition; instances must also have compatible configuration to read data written by other instances.

## 2. Session Table Structure

Spring Session JDBC typically uses two main tables:

- `SPRING_SESSION`: stores session metadata.
- `SPRING_SESSION_ATTRIBUTES`: stores each serialized attribute.

The standard session table contains these important columns:

| Column | Meaning |
|---|---|
| `PRIMARY_ID` | Internal primary key of the session row |
| `SESSION_ID` | Session ID used to identify the session across requests |
| `CREATION_TIME` | Session creation timestamp |
| `LAST_ACCESS_TIME` | Most recent access timestamp |
| `MAX_INACTIVE_INTERVAL` | Maximum inactivity time, in seconds |
| `EXPIRY_TIME` | Session expiration timestamp, typically stored as epoch milliseconds |
| `PRINCIPAL_NAME` | Principal name used for per-user session queries |

The attributes table typically has these columns:

| Column | Meaning |
|---|---|
| `SESSION_PRIMARY_ID` | Reference to the `PRIMARY_ID` of the session row |
| `ATTRIBUTE_NAME` | Attribute name in the session |
| `ATTRIBUTE_BYTES` | Serialized attribute data |

`PRIMARY_ID` and `SESSION_ID` serve two different purposes. `PRIMARY_ID` is the internal key linking metadata with attribute rows; `SESSION_ID` is the ID Spring Session uses to locate the session from a cookie or header. The standard schema typically has a unique index on `SESSION_ID`, an index on `EXPIRY_TIME` to support cleaning up expired sessions, and an index on `PRINCIPAL_NAME` to find a user's sessions.

Physical data types differ across database management systems. For example, the byte column may use `BLOB`, `BYTEA`, or a corresponding type; key types and index syntax may also vary. Use the schema script bundled with the exact Spring Session version and target database platform, or convert the schema into a migration managed by Flyway/Liquibase.

## 3. Configuring Spring Session JDBC

In Spring Boot, add the Spring Session JDBC module matching the Boot line in use and configure the `DataSource`. For example, with Boot generations using the `spring-session-jdbc` module:

```xml
<dependency>
    <groupId>org.springframework.session</groupId>
    <artifactId>spring-session-jdbc</artifactId>
</dependency>
```

Boot 4.x uses Boot's JDBC starter; use the artifacts and dependency management appropriate for your project version. Avoid pinning a Spring Session version manually that is incompatible with Spring Boot.

Example YAML configuration:

```yaml
spring:
  session:
    timeout: 30m
    jdbc:
      initialize-schema: never
      table-name: SPRING_SESSION
      cleanup-cron: "0 * * * * *"

  datasource:
    url: ${SESSION_DB_URL:jdbc:postgresql://localhost:5432/app}
    username: ${SESSION_DB_USERNAME:app}
    password: ${SESSION_DB_PASSWORD:}
```

In this example:

- `spring.session.timeout` sets the default session inactivity timeout.
- `initialize-schema: never` indicates the schema is already created and managed outside the application.
- `table-name` specifies the session table name per repository configuration; the attributes table name is derived by the implementation's naming convention.
- `cleanup-cron` controls the schedule for cleaning up expired session rows.
- `spring.datasource.*` configures the database connection used by the repository.

Properties and default values may change across Spring Boot/Spring Session versions. Check the configuration metadata and documentation for the version you are using. In production, the schema should generally be created by controlled migrations rather than having every instance execute DDL on startup.

Boot can auto-configure `JdbcIndexedSessionRepository` when the appropriate dependencies and `DataSource` are on the classpath. If you use `@EnableJdbcHttpSession` for manual configuration, Spring Session's auto-configuration backs off. Avoid enabling both approaches simultaneously without controlling which beans are registered.

## 4. Creating a Session with createSession()

The repository contract provides `createSession()` to create a new session. After creating it, the application can set attributes and metadata, then call `save()` to persist the session.

```java
static <S extends Session> String createSession(
        SessionRepository<S> repository, String cartId) {

    S session = repository.createSession();
    session.setAttribute("cartId", cartId);
    session.setMaxInactiveInterval(Duration.ofMinutes(30));

    repository.save(session);
    return session.getId();
}
```

This example uses the repository directly to illustrate the contract. In a typical Servlet application, controllers do not need to call `createSession()` and `save()` manually; the filter manages the session when the application uses `HttpSession`.

When a first request calls `request.getSession()`, Spring Session can create a new session if no valid session exists and the request asks to create one. The session ID is returned to the client via the configured resolver, typically a cookie. Metadata and attribute data are persisted through the JDBC repository.

Do not unconditionally create a session for every request. Endpoints that only read public resources may not need a session; creating unnecessary sessions increases row counts in the database and the amount of data requiring cleanup.

## 5. Reading a Session with findById()

When a session ID is present, the repository uses `findById(id)` to restore the session:

```java
static <S extends Session> S loadSession(
        SessionRepository<S> repository, String sessionId) {

    return repository.findById(sessionId);
}
```

If no valid session exists for that ID, the method returns `null`. The cause could be that the ID does not exist, the session was deleted, or it has expired. Callers must handle this case before reading attributes.

In Spring Session Servlet, `SessionRepositoryFilter` normally performs the lookup using the session ID read from a cookie or header. If the repository cannot restore a session, the request is handled as having no current session. When a controller calls `getSession()`, a new session may be created depending on request logic.

A session ID is untrusted input from the client. Having an ID does not mean the user is authenticated; the application must check `SecurityContext` or its own authentication mechanism and enforce authorization on resources.

## 6. Updating and Saving with save()

`save(session)` writes the session state to the database. Metadata such as last access time, timeout, and expiration timestamp are updated; attributes are serialized and stored in the attributes table according to the save mode policy.

Example of updating an attribute:

```java
static <S extends Session> void updateCart(
        SessionRepository<S> repository,
        String sessionId,
        String cartId) {

    S session = repository.findById(sessionId);
    if (session == null) {
        throw new IllegalStateException("Session is no longer valid");
    }

    session.setAttribute("cartId", cartId);
    repository.save(session);
}
```

With `HttpSession`, the application uses `setAttribute`, `removeAttribute`, and corresponding API methods. Spring Session tracks changes and the filter coordinates saving the session according to the flush mode. For mutable objects like `List` or `Map`, if the save mode only saves attributes that were explicitly set, call `setAttribute` again after modifying the object so the change is recorded.

Note that serialization can fail if an attribute is incompatible with the serializer, and database operations can fail due to constraints, timeouts, or connection errors. Observe errors from the repository rather than assuming `setAttribute` means data has already been committed to the database at the time of the call.

## 7. Deleting a Session with deleteById() and invalidate()

`deleteById(id)` instructs the repository to delete a session by ID. For Servlet applications, the usual approach is calling `HttpSession.invalidate()`:

```java
@PostMapping("/logout")
public String logout(HttpServletRequest request) {
    HttpSession session = request.getSession(false);
    if (session != null) {
        session.invalidate();
    }
    return "redirect:/login";
}
```

When a request is managed by Spring Session, invalidation translates into a delete operation through the repository. The standard JDBC schema has a foreign key from the attributes table to the session table with cascade delete behavior, ensuring related attribute rows are deleted alongside the session row. If a custom schema lacks cascade delete, ensure attribute and session row deletion logic stays consistent.

Do not only delete the cookie on the client. If session data remains in the database, a leaked ID can still be used. Conversely, once the repository has deleted the session, the old cookie can no longer restore that session. The resolver should clear the cookie in the response using the exact name, domain, and path used when the cookie was created.

## 8. Finding Sessions by Principal Name

A key distinction of `JdbcIndexedSessionRepository` compared to a non-indexed JDBC repository is the ability to find sessions by principal. The repository implements `FindByIndexNameSessionRepository` and uses the `PRINCIPAL_NAME` column in the `SPRING_SESSION` table as the index for the principal name.

Example of finding sessions for user `alice`:

```java
Map<String, ? extends Session> sessions =
    indexedRepository.findByIndexNameAndIndexValue(
        FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
        "alice");
```

`indexedRepository` must be a bean implementing `FindByIndexNameSessionRepository`. The result is a map with session IDs as keys and sessions as values. The principal index enables the application to display active sessions or revoke other sessions belonging to the same user.

In Spring Security integration, Spring Session can extract the principal name from the `SecurityContext` stored in the session. With a custom authentication mechanism, the application must provide the principal name in a way the repository can index, typically via the attribute named `PRINCIPAL_NAME_INDEX_NAME`:

```java
session.setAttribute(
    FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
    principalName);
```

Do not take a client-supplied username as the authenticated principal. Session lookup APIs must use a principal obtained from a verified context and must check permissions before displaying or deleting sessions. The index supports lookup; it does not perform authorization itself.

## 9. Managing Sessions Across Multiple Devices

A user may log in from a browser, phone, and tablet, with each device having its own session ID. When managing sessions, the application can query by the principal index and display needed metadata such as creation time, last access time, and device information if the application stores that data itself.

Example of logging out of all sessions for a principal:

```java
Map<String, ? extends Session> sessions =
    indexedRepository.findByIndexNameAndIndexValue(
        FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
        principalName);

for (String sessionId : sessions.keySet()) {
    indexedRepository.deleteById(sessionId);
}
```

This snippet illustrates index-based revocation; in a real system, `principalName` must come from the authenticated identity or an authorized administrative action. Decide whether to revoke the current session as well or only other sessions. When deleting multiple sessions, operations may execute individually; design behavior for partial deletion failures and provide safe retry capability.

`JdbcIndexedSessionRepository` indexes by principal name, not as an arbitrary search engine over all session attributes. If you need to search by tenant, device type, or other criteria, design a dedicated business index or store metadata in an appropriate device management table. Avoid querying attribute blobs directly as a general search mechanism.

## 10. Expiration and Cleaning Up Old Sessions

A session expires logically when inactivity exceeds `MAX_INACTIVE_INTERVAL`. The repository uses `LAST_ACCESS_TIME` and `EXPIRY_TIME` to determine whether a session is still valid. A lookup by session ID must not restore an expired session just because the physical row is still in the database.

The database does not automatically delete rows just because the `EXPIRY_TIME` column has passed the current time. Spring Session JDBC uses a periodic cleanup mechanism to delete expired session rows; the schedule can be configured with `spring.session.jdbc.cleanup-cron` in Boot versions that support this property.

```yaml
spring:
  session:
    jdbc:
      cleanup-cron: "0 * * * * *"
```

The value above illustrates a schedule running every minute using Spring's cron expression. Actual cleanup timing depends on the schedule, database load, and query duration. Therefore, a session can expire logically before its row is physically deleted.

Do not use row absence in the table as the sole condition for access control decisions. Also avoid running ad-hoc delete statements in production without evaluating indexes, transactions, locks, and the impact on active sessions being updated.

## 11. Transactions and Consistency

The JDBC repository executes save and delete operations through the `DataSource`. Statements related to session metadata and attributes must execute consistently to avoid session rows missing attributes or orphaned attributes. The standard schema uses foreign keys and cascading to support referential integrity.

However, do not assume that all business logic in a request and saving the session always occur in the same transaction. Saving the session via the filter may happen during request completion; the controller/service business transaction may already have committed or rolled back according to its own configuration. If a business operation requires order updates and session updates to be atomic together, design explicit transaction managers and boundaries, or store the business state in the appropriate shared data model.

When an application has multiple `DataSource` beans, specify which `DataSource` Spring Session uses. You can mark the appropriate bean with `@SpringSessionDataSource` as supported by your Spring Session version. If the session repository uses a different database than the business transaction manager, do not assume a single `@Transactional` covers both data sources.

## 12. Concurrent Updates and Lost Updates

Two requests may load the same session simultaneously, modify an attribute, and then save. For example, both requests read `itemCount = 2`, both increment it to `3`, and write it back. The final result can be `3` instead of `4`. JDBC transactions guarantee statement consistency within a transaction, but do not automatically turn a read–modify–write sequence across two requests into an atomic operation.

```mermaid
sequenceDiagram
    participant A as Request A
    participant DB as JDBC repository
    participant B as Request B
    A->>DB: findById (itemCount = 2)
    B->>DB: findById (itemCount = 2)
    A->>A: Increment to 3
    B->>B: Increment to 3
    A->>DB: save (itemCount = 3)
    B->>DB: save (itemCount = 3)
    Note over DB: One increment may be overwritten
```

If concurrent updates to data are critical, consider optimistic locking/version columns in the business model, pessimistic locking, appropriate transaction isolation, or moving that data to business tables with atomic update mechanisms. Do not use session attributes as a transactional store for balances, inventory, or data requiring strict accuracy.

## 13. SaveMode, FlushMode, and Serialization

The JDBC repository is also governed by attribute-saving policies. `SaveMode` determines which attributes are written; `FlushMode` determines when changes are pushed to the repository.

- `ON_SET_ATTRIBUTE`: writes attributes set via `setAttribute`; when mutating an object retrieved from the session, re-set the attribute.
- `ON_GET_ATTRIBUTE`: marks read attributes to be saved; can increase writes if requests only read many attributes.
- `ALWAYS`: writes all attributes when the session is saved; simpler for dirty tracking but increases serialization and database I/O.
- `FlushMode.ON_SAVE`: batches changes until the session save point.
- `FlushMode.IMMEDIATE`: pushes changes earlier, which can increase write frequency.

Exact values and configuration methods depend on the version. Whether using JDBC or Redis, the serializer must be compatible across instances and all attribute types must be serializable/deserializable. Avoid storing large ORM entities, lazy proxies, servlet objects, or objects tied to a single request's lifecycle.

## 14. Customizing Table Names and Multiple Data Sources

An application may need custom table names to avoid conflicts with existing schemas. Spring Session JDBC supports configuring the table name on the repository/annotation or via Boot properties depending on version. When renaming, ensure both the session table and the attributes table are created according to the naming rules expected by the implementation; indexes and foreign keys must also reference the right tables.

If using manual annotation configuration, you can configure the default timeout:

```java
@Configuration
@EnableJdbcHttpSession(maxInactiveIntervalInSeconds = 1800)
class JdbcSessionConfiguration {
}
```

With multiple `DataSource` beans, configure `@SpringSessionDataSource` on the bean dedicated to sessions and verify the repository actually uses that source. Do not let the session repository accidentally connect to a different business database simply because that bean is marked `@Primary`.

Changing table names or schemas requires ordered migrations. During rolling deployments, all instances must read/write the same compatible schema. If a new version requires a new column or index, the migration must complete before new instances use that structure; also assess whether old instances can continue operating.

## 15. Testing Session Management Operations

An integration test suite should verify the full lifecycle and indexed capabilities:

1. Create a session, set an attribute, and save; verify a session ID is generated.
2. Load the session with `findById()` and check attributes.
3. Update an attribute, save again, and read from a new request or instance.
4. Delete with `deleteById()` or `HttpSession.invalidate()`; confirm the old ID can no longer restore the session.
5. Create multiple sessions with the same principal and confirm `findByIndexNameAndIndexValue` returns the exact set of IDs.
6. Revoke the principal's sessions and confirm those IDs are no longer valid.
7. Set a short timeout, wait for logical expiration, and verify cleanup removes old rows on schedule.
8. Verify attribute rows are deleted alongside the session according to the actual schema and foreign keys.
9. Run two concurrent requests updating the same attribute to observe behavior and verify safeguards if needed.
10. Send requests across two different instances to confirm both use compatible repositories and serializers.

Test against the exact production database engine (or a compatible database container), rather than relying solely on H2 if production uses PostgreSQL, MySQL, or SQL Server. BLOB types, locking, indexes, transaction isolation, and schema syntax can differ.

## 16. Troubleshooting Common Errors

| Symptom | Possible cause | How to check |
|---|---|---|
| Cannot create repository | Missing `spring-session-jdbc`, missing `DataSource`, or auto-configuration conditions not met | Check dependencies, `DataSource` bean, and auto-configuration logs |
| Missing table/column errors | Schema not created or wrong version | Check migrations and corresponding schema scripts |
| Session ID exists but cannot be restored | Session expired, deleted, or instances use different schemas/tables | Check `SESSION_ID`, `EXPIRY_TIME`, table name, and DataSource |
| Cannot find sessions by user | `PRINCIPAL_NAME` not populated or principal index mismatch | Check `SecurityContext` and index resolver |
| Session deleted but attributes remain | Custom schema missing cascade or delete incomplete | Check foreign keys and transactions |
| Session expired but rows still exist | Cleanup job has not run or is awaiting schedule | Check `EXPIRY_TIME`, cron, and cleanup logs |
| Lost updates under concurrent requests | Lost update from read–modify–write | Review locking, versioning, or business transactions |
| Another instance cannot read attributes | Incompatible serializer or classes | Check data types, versions, and serialization config |

When observing production databases, prefer conditional queries on `SESSION_ID`, `PRINCIPAL_NAME`, or `EXPIRY_TIME` and leverage indexes. Avoid frequent full-table scans on the session table when it is large. Monitor session row counts, attribute row counts, query latency, connection pools, deadlocks, serialization errors, and cleanup duration.

## 17. Choosing the Right Operation for Each Need

| Need | API or mechanism |
|---|---|
| Create a new session | `createSession()` then `save()`; in Servlets, typically via `request.getSession()` |
| Restore by session ID | `findById(id)`; typically performed automatically by the filter |
| Update attributes/metadata | `setAttribute`, `removeAttribute`, update timeout, then save per flush policy |
| Log out current session | `HttpSession.invalidate()` or `deleteById(id)` at the repository layer |
| Find a user's sessions | `findByIndexNameAndIndexValue` with the principal index |
| Log out multiple devices | Look up by principal, verify authorization, and revoke each session |
| Clean up expired data | Periodic cleanup mechanism of the JDBC repository |

`JdbcIndexedSessionRepository` fits well when an application wants to use a relational database as its session store and needs to query sessions by principal. For stable operations, manage schemas and indexes via migrations, ensure all instances use the same `DataSource` and compatible serializers, monitor cleanup, and clearly design session management permissions. Repository operations provide the foundation for the session lifecycle; business transactions, security, and concurrency consistency still need to be designed at the application layer.
