# Expiration Index, Principal Index, and Session Lookup

Spring Session JDBC stores sessions in a relational database and uses indexes to find sessions by session ID, identify sessions due for cleanup, and look up a user's sessions. These three needs correspond to three key columns in the `SPRING_SESSION` table: `SESSION_ID`, `EXPIRY_TIME`, and `PRINCIPAL_NAME`.

`JdbcIndexedSessionRepository` implements both `SessionRepository` and `FindByIndexNameSessionRepository`. As a result, applications can continue using `HttpSession` through `SessionRepositoryFilter` while also looking up multiple sessions by principal when managing concurrent logins, forcing logout, or displaying an account's active session list. For these queries to work accurately and efficiently, the schema must have the proper indexes, principal data must be recorded in the session, and the expired session cleanup task must be operated appropriately.

## 1. Data Model and Default Indexes

### 1.1. The Two Session Storage Tables

Spring Session JDBC uses two tables by default:

- `SPRING_SESSION`: stores general information for each session, including IDs, timestamps, timeout, and principal.
- `SPRING_SESSION_ATTRIBUTES`: stores each session attribute as a separate row linked to the session's internal key.

Example PostgreSQL schema per Spring Session documentation:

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

CREATE UNIQUE INDEX SPRING_SESSION_IX1 ON SPRING_SESSION (SESSION_ID);
CREATE INDEX SPRING_SESSION_IX2 ON SPRING_SESSION (EXPIRY_TIME);
CREATE INDEX SPRING_SESSION_IX3 ON SPRING_SESSION (PRINCIPAL_NAME);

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

CREATE INDEX SPRING_SESSION_ATTRIBUTES_IX1
    ON SPRING_SESSION_ATTRIBUTES (SESSION_PRIMARY_ID);
```

The binary column data type and some DDL details vary across database management systems. Spring Session packages schema scripts for many vendors at `org/springframework/session/jdbc/schema-*.sql`; use the script matching your exact database and deployed library version. <Link url="https://docs.spring.io/spring-session/reference/configuration/jdbc.html" title="Spring Session JDBC Documentation" />

### 1.2. Meaning of Each Key

| Column or index | Role | Supported queries |
|---|---|---|
| `PRIMARY_ID` — primary key | Internal identifier of the session row in the database | Joins to the attributes table and internal operations |
| `SESSION_ID` — unique index | Session ID sent by the client via cookie or header | Look up a single session by ID |
| `EXPIRY_TIME` — index | Expiration timestamp calculated from last access and timeout | Find/delete expired sessions |
| `PRINCIPAL_NAME` — index | Principal name associated with the session | List sessions belonging to a user |
| `SESSION_PRIMARY_ID` in attributes table | Links attributes to the session row | Read/delete attributes by session |
| `(SESSION_PRIMARY_ID, ATTRIBUTE_NAME)` — attributes table PK | Each attribute name has at most one value per session | Find or update a single attribute |

`PRIMARY_ID` and `SESSION_ID` serve different purposes. `PRIMARY_ID` is a stable internal key linking the two tables. `SESSION_ID` is the session identifier exchanged between Spring Session and the client. Do not use `PRIMARY_ID` as the cookie session ID and do not modify `SESSION_ID` directly in the database.

`SPRING_SESSION_IX1` is a unique index because two rows must never share the same `SESSION_ID`. The `EXPIRY_TIME` and `PRINCIPAL_NAME` indexes are non-unique because many sessions may expire at the same timestamp or belong to the same user.

## 2. The EXPIRY_TIME Index and Session Lifecycle

### 2.1. Calculating the Expiration Timestamp

A session has two core values for determining its inactivity lifetime:

- `LAST_ACCESS_TIME`: most recently recorded access time, stored as epoch milliseconds.
- `MAX_INACTIVE_INTERVAL`: maximum inactivity duration, stored in seconds.

Spring Session calculates `EXPIRY_TIME` as the last access timestamp plus the maximum inactivity interval:

\[
T_{expiry}=T_{lastAccess}+I_{maxInactive}
\]

`EXPIRY_TIME` is stored as epoch milliseconds. Therefore, `MAX_INACTIVE_INTERVAL` and `EXPIRY_TIME` do not share the same unit. When writing SQL or diagnostic tools, do not add seconds directly to a millisecond timestamp.

For example, if the last access was at 10:00 and the timeout is 30 minutes, the logical session expiration is 10:30. A valid request continuing to use the session before expiration refreshes `LAST_ACCESS_TIME`, from which the repository recalculates `EXPIRY_TIME` when saving the session.

If `MAX_INACTIVE_INTERVAL` is negative, the session is configured not to expire via inactivity timeout. In the JDBC implementation, `EXPIRY_TIME` in this case is set far into the future so normal cleanup tasks do not delete it as an expired session.

### 2.2. Why Is an Index on EXPIRY_TIME Needed?

Spring Session JDBC executes an expired-session cleanup statement of the form:

```sql
DELETE FROM SPRING_SESSION
WHERE EXPIRY_TIME < ?;
```

The condition is a range comparison (`<`) on `EXPIRY_TIME`. The `SPRING_SESSION_IX2` index helps the database locate due rows without scanning the entire table in cases where the query planner can use the index. When deleting a parent row, the `ON DELETE CASCADE` foreign key removes matching attributes in `SPRING_SESSION_ATTRIBUTES`.

Without this index, the cleanup task may have to scan many rows once the session table grows large. The consequence is increased I/O, lock retention time, and database load, especially when multiple instances share the repository.

### 2.3. Logical Expiration and Physical Cleanup Are Two Separate Steps

Do not equate a session becoming invalid with its database row already being deleted:

1. Once `EXPIRY_TIME` has passed, the session is no longer valid under the inactivity timeout.
2. `JdbcIndexedSessionRepository.findById(sessionId)` reads the session and checks `isExpired()`. If expired, the repository deletes it and returns `null`.
3. The periodic cleanup task deletes rows whose `EXPIRY_TIME` is less than the current time, including sessions no longer accessed by requests.

Because cleanup runs on a schedule, an expired row can still exist in the database until the next cleanup run. That does not mean a request carrying an old session ID is allowed to use the session: `findById` still checks logical expiration.

### 2.4. Default Cleanup Schedule

`JdbcIndexedSessionRepository` runs cleanup every minute by default. You can change the schedule via the `cleanupCron` attribute of `@EnableJdbcHttpSession`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.jdbc.config.annotation.web.http.EnableJdbcHttpSession;

@Configuration
@EnableJdbcHttpSession(cleanupCron = "0 */5 * * * *")
public class JdbcSessionConfiguration {
}
```

This example runs cleanup every 5 minutes. With Spring Boot, you can configure:

```yaml
spring:
  session:
    jdbc:
      cleanup-cron: "0 */5 * * * *"
```

You can disable the default schedule using `Scheduled.CRON_DISABLED` if the system runs its own cleanup job:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.session.jdbc.config.annotation.web.http.EnableJdbcHttpSession;

@Configuration
@EnableJdbcHttpSession(cleanupCron = Scheduled.CRON_DISABLED)
public class JdbcSessionConfiguration {
}
```

Disable default cleanup only when a monitored replacement mechanism is in place. Without a replacement job, expired rows and related attributes will accumulate. Spring Session documentation also notes that the default job is intentionally simple; if complex batch processing is needed, a solution such as Spring Batch can be used. <Link url="https://docs.spring.io/spring-session/reference/configuration/jdbc.html" title="Customizing expired sessions cleanup" />

## 3. The PRINCIPAL_NAME Index

### 3.1. What Is a Principal in a Session?

A principal is the identity authenticated by the application, usually a username or a stable account identifier. One user may hold multiple concurrent sessions, such as logging in on a laptop, phone, and another browser.

Spring Session defines the `FindByIndexNameSessionRepository<S extends Session>` interface to look up sessions by index name and index value. A common use case is looking up all sessions for a principal using the constant:

```java
FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME
```

`JdbcIndexedSessionRepository` implements this interface and stores the principal value in the `PRINCIPAL_NAME` column. The `SPRING_SESSION_IX3` index makes queries by principal name more efficient when there are many sessions.

### 3.2. How Is the Principal Indexed?

Spring Session does not automatically understand every application authentication mechanism. The principal must be derived from data inside the session. The default `PrincipalNameIndexResolver` can extract the principal name from:

- A session attribute named `FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME`.
- Spring Security's `SecurityContext` stored in the session under the `SPRING_SECURITY_CONTEXT` attribute.

In a typical Spring Security application, the resolver can read the principal from the `SecurityContext` saved in the session. If using a custom authentication mechanism, or not storing `SecurityContext` in the session, the application must set the principal attribute itself.

Example in a Servlet controller after authentication:

```java
import org.springframework.security.core.Authentication;
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import jakarta.servlet.http.HttpSession;

@RestController
public class LoginSessionController {

    @PostMapping("/login/session-index")
    public void addPrincipalIndex(HttpSession session, Authentication authentication) {
        session.setAttribute(
            FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
            authentication.getName()
        );
    }
}
```

This example covers cases where the application must explicitly write the principal. If Spring Security already stores `SecurityContext` and the resolver extracts the principal from it, there is no need to set the same attribute redundantly just to populate the index.

When choosing a principal value, use a stable identifier that is consistent across instances. Avoid mutable display names. If usernames are case-insensitive at the business layer, normalize the value before storing and querying; comparison results are also affected by database collation.

### 3.3. Which Column Stores the Principal Data?

When the repository saves or updates a session, `IndexResolver` resolves the principal value. `JdbcIndexedSessionRepository` writes that value into the `PRINCIPAL_NAME` column of the session table. Thus, principal queries do not need to decode all binary attributes in the attributes table to find usernames.

If the principal cannot be resolved, the `PRINCIPAL_NAME` column may be `NULL`. In that case, `findByPrincipalName(username)` will not find that session, even though the session still exists and the client can still access it via the session ID. Therefore, "no results from principal lookup" does not mean "the user has no active sessions." Verify principal writing and resolver configuration.

## 4. Looking Up Sessions by Principal

### 4.1. The findByPrincipalName API

`FindByIndexNameSessionRepository` provides two methods:

```java
Map<String, S> findByIndexNameAndIndexValue(String indexName, String indexValue);

Map<String, S> findByPrincipalName(String principalName);
```

`findByPrincipalName` is a convenience method using the `PRINCIPAL_NAME_INDEX_NAME` index. The result is a `Map` where:

- The key is the session ID.
- The value is the corresponding `Session` object.

If no sessions are found, the API returns an empty map, not `null`.

Example using the repository:

```java
import java.util.Map;

import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;
import org.springframework.stereotype.Service;

@Service
public class UserSessionQueryService {

    private final FindByIndexNameSessionRepository<? extends Session> sessions;

    public UserSessionQueryService(
            FindByIndexNameSessionRepository<? extends Session> sessions) {
        this.sessions = sessions;
    }

    public Map<String, ? extends Session> findSessions(String username) {
        return this.sessions.findByPrincipalName(username);
    }
}
```

This example assumes the Spring context has only one repository implementing this interface for Servlet sessions. If the application has multiple repositories or session types, configure explicit injection using qualifiers.

### 4.2. Looking Up by Index Name and Value

You can call the general method directly:

```java
Map<String, ? extends Session> sessions = repository.findByIndexNameAndIndexValue(
    FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
    "alice"
);
```

With `JdbcIndexedSessionRepository`, the default implementation supports this principal index. If you pass a different `indexName`, the JDBC implementation returns an empty map. Do not assume the general interface means every repository supports arbitrary custom index types.

If you need to look up by tenant, device type, or another business attribute, design an extended schema and additional queries or build a dedicated repository/query. Simply setting another session attribute does not automatically create corresponding SQL columns and indexes.

### 4.3. Looking Up Multiple Sessions to Manage Concurrent Logins

A common use case is limiting the number of sessions per account or letting administrators view logged-in devices. Example:

```java
Map<String, ? extends Session> sessions = repository.findByPrincipalName("alice");

sessions.forEach((sessionId, session) -> {
    System.out.println("Session ID: " + sessionId);
    System.out.println("Created at: " + session.getCreationTime());
    System.out.println("Last accessed: " + session.getLastAccessedTime());
});
```

Do not send raw session IDs to an administrative UI or logs unnecessarily. Instead, generate a safe reference identifier and display only selected details, such as login time, last activity, or a device label stored separately by the application.

## 5. Handling Expired Sessions in Principal Lookup Results

### 5.1. Periodic Cleanup

The default cleanup job runs every minute, so expired rows can exist in the table between runs. The default query of `findByPrincipalName` filters by `PRINCIPAL_NAME`; it does not automatically add an `EXPIRY_TIME` filter to the list query. Therefore, during the window before cleanup runs, principal lookup results may include rows that are logically expired but not yet physically deleted.

For operations requiring an exact list of active sessions, do not rely solely on row presence in principal lookup results. Check `Session.isExpired()` or re-verify with `findById(sessionId)`. `findById` checks timeout and deletes the session if it detects expiration.

Example of filtering the results:

```java
Map<String, ? extends Session> candidates = repository.findByPrincipalName(username);

for (String sessionId : candidates.keySet()) {
    Session activeSession = repository.findById(sessionId);
    if (activeSession != null) {
        // Process only sessions that are still valid.
    }
}
```

Calling `findById` per ID generates additional database queries. If the list can be large, consider a specialized query with an expiry condition, an appropriately tuned cleanup frequency, or a session management service designed for that load. When customizing queries, preserve repository semantics and test against the actual database engine.

### 5.2. JDBC Does Not Publish Session Lifecycle Events

`JdbcIndexedSessionRepository` does not support publishing session events such as `SessionDeletedEvent` or `SessionExpiredEvent`. If the application needs auditing or resource synchronization when a session is destroyed, you cannot by default wait for a Spring Session event from the JDBC repository.

You can build a custom business mechanism when the application explicitly logs out or revokes a session, such as writing an audit record in the same workflow. For timeouts, the cleanup job can be extended or replaced with a dedicated job that records outcomes. Clearly distinguish direct invalidation, logical timeout, and physical cleanup.

## 6. Searching, Forced Logout, and Session Limits

### 6.1. Forcing Logout for a Principal's Sessions

An application can look up a user's sessions and delete each one by session ID:

```java
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;
import org.springframework.stereotype.Service;

@Service
public class RemoteSessionRevocationService {

    private final FindByIndexNameSessionRepository<? extends Session> repository;

    public RemoteSessionRevocationService(
            FindByIndexNameSessionRepository<? extends Session> repository) {
        this.repository = repository;
    }

    public void revokeAll(String principalName) {
        var sessions = this.repository.findByPrincipalName(principalName);
        for (String sessionId : sessions.keySet()) {
            this.repository.deleteById(sessionId);
        }
    }
}
```

When sessions are deleted in the shared repository, application instances can no longer reload the session using the old session ID. A cookie in a remote browser may remain until it expires or is cleared on the client, yet the old ID can no longer restore the deleted session.

This is a sensitive operation. Endpoints performing remote logout must require proper administrative privileges, verify the target principal, and write an audit log. Never allow users to pass an arbitrary username to delete another account's sessions.

### 6.2. Limiting Concurrent Sessions

The principal index can serve as input for a session-limiting policy:

1. User logs in successfully.
2. Application finds existing sessions by principal.
3. Compares the session count against the configured limit.
4. If the limit is exceeded, enforces a policy such as rejecting the new login or revoking old sessions.

If multiple login requests arrive concurrently, two requests may both read the same session count before the new session is saved. Calling `findByPrincipalName` and counting alone does not make the limit rule atomic. If the limit is a strict requirement, add database-level coordination such as transactions/locks or a login-tracking table locked by principal, and test concurrency across multiple instances.

### 6.3. Principal Data Must Be Consistent

All instances must use the same rule to determine the principal. If instance A stores `alice@example.com` while instance B queries `alice`, the two values will not match even for the same user. Standardize the canonical principal name, casing rules, and how username changes are handled.

If the principal changes inside a session, the repository must save the change to update the `PRINCIPAL_NAME` column. With `FlushMode.ON_SAVE`, changes are usually written when the session is saved at the end of the request. Do not query the principal index immediately in the same flow before changes are flushed and expect the database to reflect the new value.

## 7. Optimizing and Inspecting Query Plans

### 7.1. Three Main Queries and Matching Indexes

| Task | Core SQL condition | Required index |
|---|---|---|
| Load session by cookie/header ID | `SESSION_ID = ?` | Unique index `SPRING_SESSION_IX1` |
| Clean up expired sessions | `EXPIRY_TIME < ?` | `SPRING_SESSION_IX2` |
| List sessions by principal | `PRINCIPAL_NAME = ?` | `SPRING_SESSION_IX3` |
| Join session attributes | `PRIMARY_ID = SESSION_PRIMARY_ID` | Session table PK and index/PK on `SESSION_PRIMARY_ID` |

When the database holds substantial data, use `EXPLAIN` or an equivalent tool to verify the query planner uses the appropriate index. With PostgreSQL, you can use `EXPLAIN (ANALYZE, BUFFERS)` in a staging environment or a production-scale data copy. Do not run heavy analysis queries arbitrarily against a loaded production database.

### 7.2. Indexes Carry Write Costs

Each index speeds up a class of queries but adds overhead to inserts, updates, and deletes. Spring Session updates `EXPIRY_TIME` whenever a session is saved and updates `PRINCIPAL_NAME` when the principal value changes. The database must update the corresponding indexes.

Do not add extra indexes based on guesswork. Start with Spring Session's standard indexes, measure real queries, and only add indexes for specific workloads. Redundant indexes increase storage, write cost, and maintenance overhead.

### 7.3. Size and Collation of PRINCIPAL_NAME

The sample schema uses `VARCHAR(100)` for `PRINCIPAL_NAME`. If your application has longer principals, adjust the DDL and migrations accordingly before storing data. Also understand database collation: some configurations compare strings case-insensitively while others are case-sensitive. Principal query results must align with the system's identity rules.

Do not store unnecessary sensitive data in principal values. This column is stored as text and used in queries; database access permissions and query logs must be restricted accordingly.

## 8. Customizing Tables and Queries

### 8.1. Renaming Tables

If the application needs custom table names, configure `tableName`:

```java
@Configuration
@EnableJdbcHttpSession(tableName = "APP_SESSION")
public class JdbcSessionConfiguration {
}
```

In this case, the attributes table defaults to `APP_SESSION_ATTRIBUTES`. Schema migrations must create both tables, foreign keys, and required indexes accurately. Table names in SQL statements and index names in scripts must match the repository configuration.

### 8.2. Customizing Principal or Expiry Queries

`JdbcIndexedSessionRepository` provides setters to customize SQL statements such as `setListSessionsByPrincipalNameQuery` and `setDeleteSessionsByExpiryTimeQuery`. You can apply them via `SessionRepositoryCustomizer<JdbcIndexedSessionRepository>` when a database needs custom syntax or the application adds filtering criteria.

Illustrative example overriding the cleanup query to delete rows only for one tenant:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Bean;
import org.springframework.session.config.SessionRepositoryCustomizer;
import org.springframework.session.jdbc.JdbcIndexedSessionRepository;
import org.springframework.session.jdbc.config.annotation.web.http.EnableJdbcHttpSession;

@Configuration
@EnableJdbcHttpSession
public class JdbcSessionQueryConfiguration {

    @Bean
    SessionRepositoryCustomizer<JdbcIndexedSessionRepository> sessionQueryCustomizer() {
        return repository -> repository.setDeleteSessionsByExpiryTimeQuery("""
            DELETE FROM %TABLE_NAME%
            WHERE EXPIRY_TIME < ?
              AND TENANT_ID = 'portal'
            """);
    }
}
```

This is only an example if the actual schema includes a `TENANT_ID` column and session creation/update queries also write that column. Do not add conditions on a nonexistent column or alter only the cleanup query while neglecting consistency across the remaining operations. The `%TABLE_NAME%` placeholder is replaced by the repository with the configured table name.

When customizing principal queries, keep the exact parameter order, columns required to hydrate a session, and expiration filters if required by business logic. Test against the real database vendor, as syntax and index optimization differ across PostgreSQL, MySQL, SQL Server, Oracle, and other systems.

### 8.3. Custom Indexes Do Not Appear Automatically from IndexResolver

`IndexResolver` determines which index values the repository extracts from a session. However, the default JDBC schema only has the `PRINCIPAL_NAME` column, and built-in queries only support `PRINCIPAL_NAME_INDEX_NAME`. Swapping the resolver does not automatically add columns, indexes, or queries for tenant, device, or other attributes.

If additional indexes are required, design a dedicated index table or extend the schema and queries consistently. Define how indexes are inserted, updated, and deleted when a session changes principal, rotates ID, expires, or is invalidated. Otherwise, secondary indexes can end up pointing to sessions that no longer exist.

## 9. Testing Indexes and Session Lookup

### 9.1. Testing Principal Lookup

An integration test can verify a session is saved and retrieved by principal:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.jdbc.JdbcIndexedSessionRepository;

@SpringBootTest
class JdbcSessionPrincipalIndexTest {

    @Autowired
    JdbcIndexedSessionRepository repository;

    @Test
    void findsSessionByPrincipalName() {
        var session = this.repository.createSession();
        session.setAttribute(
            FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
            "alice"
        );
        this.repository.save(session);

        var sessions = this.repository.findByPrincipalName("alice");

        assertThat(sessions).containsKey(session.getId());
    }
}
```

This test requires a database initialized with the vendor-appropriate Spring Session schema. If the application uses Spring Security context instead of manually setting the principal attribute, include an additional test going through the login flow to verify `SecurityContext` is persisted and the resolver extracts the right principal.

### 9.2. Testing Session ID and Expiry

Tests should cover:

1. Create a session and verify `findById(sessionId)` returns the session.
2. Verify the corresponding row has a unique `SESSION_ID` and `EXPIRY_TIME` in millisecond units.
3. Set a short timeout, let the session expire, and verify `findById` returns `null`.
4. Run `cleanUpExpiredSessions()` or wait for the cleanup cron, then verify the session row and attributes are deleted.
5. Verify the `EXPIRY_TIME` index is used by the cleanup query on a test database with sufficient data.

Do not check only that the row was deleted. Verify that subsequent requests carrying the old session ID are no longer authenticated. Conversely, do not conclude cleanup is broken just because an expired row still exists in the window before the next scheduled cron run.

### 9.3. Testing Multiple Sessions and Multiple Instances

Create multiple sessions for the same principal from two application instances sharing the database. `findByPrincipalName` must return sessions saved by both instances. Also verify:

- Principal is stored consistently across all instances.
- A session deleted on instance A can no longer be found by `findById` on instance B.
- Timeout and cleanup use consistent timezones/clocks and the same schema.
- Instances do not use different table names or schema versions.
- The cleanup job does not cause excessive query load when multiple instances run concurrently.

## 10. Operations and Troubleshooting

| Symptom | Possible cause | How to check |
|---|---|---|
| Session lookup by ID is slow | Missing unique index on `SESSION_ID` or query plan ignores index | Check DDL and `EXPLAIN` the session ID query |
| Cleanup causes high database load | Missing `EXPIRY_TIME` index, table has many expired rows, or cron runs too frequently | Check query plan, cleanup duration, deleted row count, and cron |
| Expired rows remain | Cleanup has not run yet, is disabled, or DB permission/lock error | Check `cleanupCron`, logs, and invoke cleanup in a test environment |
| Principal lookup is always empty | `PRINCIPAL_NAME` not populated or query value mismatch | Check resolver, `SPRING_SECURITY_CONTEXT`, principal attribute, and collation |
| Principal lookup is slow | Missing `PRINCIPAL_NAME` index or expensive attributes join | Check DDL, `EXPLAIN`, and attributes per session |
| Principal lookup returns expired sessions | Row expired but cleanup has not deleted it yet; principal query does not filter expiry | Check `Session.isExpired()` or re-verify with `findById` |
| Orphaned session attributes | Missing `ON DELETE CASCADE` foreign key or custom schema did not follow script | Check FK and clean up leftover rows with controlled migration |
| Errors after renaming table | Table or indexes still carry old names | Cross-check `tableName`, attributes table name, FK, and all indexes |
| Multiple instances run cleanup simultaneously | Each repository instance schedules its own cleanup | Monitor duplicate queries; consider coordinating a centralized job if load is high |

With multiple instances, all nodes must use the same schema, table names, indexes, and principal normalization. `JdbcIndexedSessionRepository` runs JDBC operations inside transactions; by default it uses `REQUIRES_NEW` propagation to avoid being affected by an existing read-only transaction. If the application has multiple `DataSource` or `TransactionManager` beans, configure Spring Session JDBC to use the appropriate beans. <Link url="https://docs.spring.io/spring-session/reference/configuration/jdbc.html" title="Transactions and DataSource for Spring Session JDBC" />

## 11. Design and Verification Workflow

When implementing indexes and session lookup with JDBC, follow this sequence:

1. Use the vendor-appropriate SQL schema and verify default columns, foreign keys, and indexes.
2. Verify the unique index on `SESSION_ID`, and indexes on `EXPIRY_TIME` and `PRINCIPAL_NAME`.
3. Verify `EXPIRY_TIME` is computed from `LAST_ACCESS_TIME` and `MAX_INACTIVE_INTERVAL` in matching units.
4. Identify the active `IndexResolver` and ensure the principal is written into the session.
5. Use `findByPrincipalName` to look up sessions; understand that JDBC supports the built-in principal index by default.
6. Verify logical expiration with `findById` and physical deletion with the cleanup job.
7. Measure query plans with `EXPLAIN`, and monitor expired row counts and cleanup duration.
8. Test remote logout, concurrent session limits, and requests across multiple instances.
9. If customizing schemas or SQL, update all create, update, read, delete, and cleanup queries in sync.

The `SESSION_ID`, `EXPIRY_TIME`, and `PRINCIPAL_NAME` indexes serve three distinct operations: loading a session, cleaning up expired sessions, and listing sessions for a principal. `JdbcIndexedSessionRepository` combines these indexes with `FindByIndexNameSessionRepository` to support session management across multiple instances. When schemas, principal resolvers, and cleanup jobs are configured consistently, session lookup and revocation scale with your data; if indexes are omitted or principals are not recorded, lookup APIs may still run, but performance or results will fall short of expectations.

## References

- [Spring Session JDBC — schema, indexes, and cleanup](https://docs.spring.io/spring-session/reference/configuration/jdbc.html)
- [Spring Session API — FindByIndexNameSessionRepository](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/FindByIndexNameSessionRepository.html)
- [Spring Session API — PrincipalNameIndexResolver](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/PrincipalNameIndexResolver.html)
- [Spring Session API — JdbcIndexedSessionRepository](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/jdbc/JdbcIndexedSessionRepository.html)
- [JdbcIndexedSessionRepository source — default queries and index resolution](https://github.com/spring-projects/spring-session/blob/main/spring-session-jdbc/src/main/java/org/springframework/session/jdbc/JdbcIndexedSessionRepository.java)
