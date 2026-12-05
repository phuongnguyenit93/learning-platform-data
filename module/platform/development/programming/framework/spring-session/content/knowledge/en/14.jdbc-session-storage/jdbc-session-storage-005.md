# The Two Tables SPRING_SESSION and SPRING_SESSION_ATTRIBUTES and Their Relationship

When a Spring application runs across multiple instances, storing `HttpSession` in each Servlet container's memory ties sessions to the instance receiving the request. Spring Session solves this by replacing the session storage mechanism with a shared `SessionRepository`. With a JDBC store, data is typically placed in two tables: `SPRING_SESSION` stores lifecycle and identity information for each session; `SPRING_SESSION_ATTRIBUTES` stores the application attributes attached to that session.

The two tables form a **one-to-many (1:N)** relationship: one session can have zero, one, or many attributes, while each attribute record belongs to only one session. Understanding this relationship helps you configure schemas, debug session-loss issues, design logout flows, handle TTLs, and monitor database load when multiple instances share Spring Session.

## 1. Why Does Spring Session JDBC Need Two Tables?

An `HttpSession` consists of two groups of data with distinct purposes:

- **Session metadata:** identifier, creation time, last access time, maximum inactivity interval, and expiration time. These fields serve session lookup by ID and determine whether the session is still valid.
- **Session attributes:** name/value pairs set by the application using `setAttribute`, such as `locale`, `cartId`, `userContext`, or security details managed by the framework.

If all attributes were packed into a single column in the metadata table, updating and storing at the individual attribute level would be difficult to manage. Spring Session JDBC uses a separate child table to store each attribute as one row. This design allows a session to have a dynamic number of attributes without adding columns for each business attribute.

| Table | One row represents | Primary responsibility |
|---|---|---|
| `SPRING_SESSION` | One session | Identifier, timestamps, expiration, principal |
| `SPRING_SESSION_ATTRIBUTES` | One attribute of a session | Attribute name and serialized value |

A newly created session with no business attributes yet can still have a row in `SPRING_SESSION` without a corresponding row in `SPRING_SESSION_ATTRIBUTES`. Conversely, an attribute row must not reference a nonexistent session if the foreign key constraint is properly created.

## 2. Entity Relationship Diagram of the Two Tables

```mermaid
erDiagram
    SPRING_SESSION ||--o{ SPRING_SESSION_ATTRIBUTES : "PRIMARY_ID = SESSION_PRIMARY_ID"
    SPRING_SESSION {
        char_36 PRIMARY_ID PK
        char_36 SESSION_ID UK
        bigint CREATION_TIME
        bigint LAST_ACCESS_TIME
        int MAX_INACTIVE_INTERVAL
        bigint EXPIRY_TIME
        varchar_100 PRINCIPAL_NAME
    }
    SPRING_SESSION_ATTRIBUTES {
        char_36 SESSION_PRIMARY_ID PK,FK
        varchar_200 ATTRIBUTE_NAME PK
        bytea ATTRIBUTE_BYTES
    }
```

Pay attention to two easily confused keys:

- `SPRING_SESSION.PRIMARY_ID` is the internal primary key for attribute records to link to the session.
- `SPRING_SESSION.SESSION_ID` is the session identifier Spring Session uses to look up the session; this ID is normally passed to the client via a cookie or header according to the `HttpSessionIdResolver` configuration.

In the child table, `SESSION_PRIMARY_ID` references **`PRIMARY_ID`**, not `SESSION_ID`. This allows the implementation to preserve the internal relationship when the client-facing session ID changes, such as under session fixation protection. Do not write custom JOIN queries based on `SESSION_ID = SESSION_PRIMARY_ID`.

## 3. Illustrative JDBC Schema with PostgreSQL

Below is a typical Spring Session JDBC structure on PostgreSQL. This is an example explaining fields and constraints; in a real project, you must use the schema script bundled with **the exact Spring Session version and database management system being deployed**, and manage it with migrations.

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

The `BYTEA` type here is PostgreSQL-specific; other databases may use `BLOB`, `VARBINARY`, or an equivalent binary type. Index syntax, foreign keys, character types, and initialization scripts can also differ. This example does not imply that applications should modify Spring Session's internal DDL on their own.

### 3.1. Columns of SPRING_SESSION

| Column | Role | Notes |
|---|---|---|
| `PRIMARY_ID` | Primary key of the session row | Internal key referenced by the attributes table |
| `SESSION_ID` | Session identifier used during lookup | Has a unique index to prevent duplicates and speed up queries |
| `CREATION_TIME` | Timestamp when the session was created | Usually stored as epoch milliseconds |
| `LAST_ACCESS_TIME` | Most recent time the session was accessed | Usually stored as epoch milliseconds |
| `MAX_INACTIVE_INTERVAL` | Inactivity limit | Measured in seconds |
| `EXPIRY_TIME` | Computed expiration timestamp | Usually stored as epoch milliseconds |
| `PRINCIPAL_NAME` | Principal name when resolved by the repository | Nullable; supports looking up sessions by user |

Normally, for a session with a positive idle timeout, the expiration timestamp roughly corresponds to:

```text
EXPIRY_TIME =
    LAST_ACCESS_TIME + MAX_INACTIVE_INTERVAL * 1000
```

Because timestamp fields usually use milliseconds while the timeout uses seconds, you multiply by 1,000 when calculating. This relationship illustrates the typical logic; the repository remains the component deciding session validity per its implementation and configured timeout policy.

### 3.2. Columns of SPRING_SESSION_ATTRIBUTES

| Column | Role | Notes |
|---|---|---|
| `SESSION_PRIMARY_ID` | Foreign key to the parent session | References `SPRING_SESSION.PRIMARY_ID` |
| `ATTRIBUTE_NAME` | Attribute name | E.g., `cartId`, `locale`, `SPRING_SECURITY_CONTEXT` |
| `ATTRIBUTE_BYTES` | Binary representation of the attribute value | Written and read by the serializer/converter |

The composite primary key `(SESSION_PRIMARY_ID, ATTRIBUTE_NAME)` ensures a session has at most one row per attribute name. If the application updates `cartId`, the repository updates the corresponding value instead of creating a second `cartId` row for the same session.

## 4. Example of a Session with Multiple Attributes

Suppose a user has session ID `s-abc`, principal `linh`, and the application has saved two attributes:

```java
HttpSession session = request.getSession();
session.setAttribute("locale", "vi-VN");
session.setAttribute("cartId", "CART-908");
```

Conceptually, the database contains:

**SPRING_SESSION**

| PRIMARY_ID | SESSION_ID | PRINCIPAL_NAME | MAX_INACTIVE_INTERVAL |
|---|---|---|---:|
| `p-001` | `s-abc` | `linh` | 1800 |

**SPRING_SESSION_ATTRIBUTES**

| SESSION_PRIMARY_ID | ATTRIBUTE_NAME | ATTRIBUTE_BYTES |
|---|---|---|
| `p-001` | `locale` | Serialized binary data from `vi-VN` |
| `p-001` | `cartId` | Serialized binary data from `CART-908` |

The short IDs in these tables are only for illustrating the relationship; the actual schema above uses 36-character columns for identifiers. `ATTRIBUTE_BYTES` does not necessarily contain the literal UTF-8 text `vi-VN`. The actual contents depend on the serializer; with Java serialization, they are bytes in Java's object serialization format.

When the next request carrying `SESSION_ID = s-abc` arrives at instance B, Spring Session JDBC finds the session row, uses `PRIMARY_ID` to read the attribute rows, deserializes them, and returns the values through `HttpSession.getAttribute(...)`.

## 5. Session Read and Write Sequence via JDBC

```mermaid
sequenceDiagram
    participant C as Client
    participant F as SessionRepositoryFilter
    participant J as JDBC SessionRepository
    participant DB as Database
    C->>F: Request + session ID
    F->>J: findById(sessionId)
    J->>DB: Query SPRING_SESSION by SESSION_ID
    DB-->>J: PRIMARY_ID + metadata
    J->>DB: Read ATTRIBUTES by SESSION_PRIMARY_ID
    DB-->>J: Attribute names + bytes
    J-->>F: Session with restored attributes
    F->>F: Application reads / modifies HttpSession
    F->>J: Save session when needed
    J->>DB: Update metadata and changed attributes
    F-->>C: HTTP response
```

This is a conceptual flow. When SQL writes occur, the number of statements, and update optimizations depend on `SaveMode`, the repository, the Spring Session version, and transaction boundaries. Do not infer that every `getAttribute` immediately runs a new `SELECT` query, or that every `setAttribute` immediately writes to the database.

### 5.1. Initializing a Session

When `getSession()` creates a new session and the session is saved successfully, the repository must have a metadata row in `SPRING_SESSION`. If the application sets attributes, the corresponding values are written in `SPRING_SESSION_ATTRIBUTES`.

### 5.2. Reading a Session

The repository looks up by `SESSION_ID`, checks expiration, and restores attributes. The application continues using the standard Servlet API; controllers do not need to write custom SQL to read the two tables.

### 5.3. Updating Attributes

When calling `setAttribute("cartId", "CART-909")`, the repository can overwrite `ATTRIBUTE_BYTES` for the row with the same `SESSION_PRIMARY_ID` and `ATTRIBUTE_NAME`. When calling `removeAttribute("cartId")`, the repository removes the corresponding attribute according to its storage mechanism.

### 5.4. Deleting a Session

When `invalidate()` is called or the repository deletes a session, the parent row is removed from `SPRING_SESSION`. Under the `ON DELETE CASCADE` constraint in the example schema, the database automatically deletes that session's child rows. Other sessions are unaffected.

## 6. Observing Both Tables with SQL Queries

Normally, business logic should use `HttpSession` or the `SessionRepository` API. The following SQL queries are suitable for operational checks and debugging in controlled environments. Use query parameters rather than concatenating session IDs or usernames into SQL strings.

### 6.1. Looking Up Metadata by Session ID

```sql
SELECT PRIMARY_ID,
       SESSION_ID,
       CREATION_TIME,
       LAST_ACCESS_TIME,
       MAX_INACTIVE_INTERVAL,
       EXPIRY_TIME,
       PRINCIPAL_NAME
FROM SPRING_SESSION
WHERE SESSION_ID = :sessionId;
```

If no row is returned, the session ID does not exist in the current table. If a row exists but `EXPIRY_TIME` has passed, the session may be logically expired even though the cleanup task has not yet deleted the row. Distinguish this from a database connection error, because inability to query the table does not mean the session has expired.

### 6.2. JOIN to Inspect Attribute Names

```sql
SELECT s.SESSION_ID,
       a.ATTRIBUTE_NAME
FROM SPRING_SESSION s
LEFT JOIN SPRING_SESSION_ATTRIBUTES a
    ON a.SESSION_PRIMARY_ID = s.PRIMARY_ID
WHERE s.SESSION_ID = :sessionId
ORDER BY a.ATTRIBUTE_NAME;
```

`LEFT JOIN` lets you see the session row even when the session has no attributes yet. With `INNER JOIN`, a session with no attributes will not appear in the results. Observing only attribute names is sufficient for routine investigation; there is no need to retrieve full `ATTRIBUTE_BYTES` payloads that contain sensitive data.

### 6.3. Counting Attributes per Session

```sql
SELECT s.SESSION_ID,
       COUNT(a.ATTRIBUTE_NAME) AS ATTRIBUTE_COUNT
FROM SPRING_SESSION s
LEFT JOIN SPRING_SESSION_ATTRIBUTES a
    ON a.SESSION_PRIMARY_ID = s.PRIMARY_ID
GROUP BY s.SESSION_ID
ORDER BY ATTRIBUTE_COUNT DESC;
```

This query can be resource-intensive on large tables. In real operations, limit the scope, use repository metrics, or run it off-peak; never put a full-table aggregation query on the request processing path.

### 6.4. Viewing Expired Sessions

```sql
SELECT SESSION_ID, EXPIRY_TIME
FROM SPRING_SESSION
WHERE EXPIRY_TIME < :nowEpochMillis
ORDER BY EXPIRY_TIME;
```

`:nowEpochMillis` must be the current time in epoch milliseconds, matching the unit of `EXPIRY_TIME`. The result shows rows whose expiration timestamp is in the past and not yet cleaned up by the database, not evidence that Spring Session still allows using them.

## 7. Keys, Indexes, and Integrity Constraints

Indexes in the JDBC schema serve more than speed; they reflect common access patterns:

| Constraint/index | Column(s) | Purpose |
|---|---|---|
| Primary key `SPRING_SESSION_PK` | `PRIMARY_ID` | Uniquely identifies the parent session row |
| Unique index `SPRING_SESSION_IX1` | `SESSION_ID` | Fast lookup by session ID and prevents duplicate identifiers |
| Index `SPRING_SESSION_IX2` | `EXPIRY_TIME` | Supports finding/cleaning up expired sessions |
| Index `SPRING_SESSION_IX3` | `PRINCIPAL_NAME` | Supports finding sessions by principal |
| Composite primary key on attributes table | `SESSION_PRIMARY_ID, ATTRIBUTE_NAME` | An attribute name appears at most once per session |
| Foreign key `SPRING_SESSION_ATTRIBUTES_FK` | `SESSION_PRIMARY_ID → PRIMARY_ID` | Prevents attributes from referencing a nonexistent parent session; supports cascade delete |

With a composite key starting with `SESSION_PRIMARY_ID`, the database can usually locate a session's attributes efficiently without needing a redundant index on that exact column pair. If altering or adding indexes, measure with execution plans and realistic load.

Do not arbitrarily drop foreign keys or unique indexes to speed up writes. Dropping constraints can create orphaned attributes, duplicate `SESSION_ID` values, or break cleanup correctness. Any schema change must be validated against the SQL statements and Spring Session version in use.

## 8. Expiration Is Logical State; Cleanup Is Physical Deletion

JDBC has no automatic TTL mechanism like Redis key expiration. Spring Session JDBC stores the expiration timestamp in `EXPIRY_TIME` and uses repository logic to refuse restoring expired sessions. A periodically running cleanup job deletes expired session rows.

For example, suppose a session has:

- `LAST_ACCESS_TIME`: 10:00:00.
- `MAX_INACTIVE_INTERVAL`: 1800 seconds, i.e., 30 minutes.
- `EXPIRY_TIME`: approximately 10:30:00.

If the user remains inactive, after 10:30 the session is no longer considered valid. However, until cleanup executes, the row in `SPRING_SESSION` may still remain; attribute rows in the child table have not been deleted yet either.

When cleanup deletes the parent row, `ON DELETE CASCADE` removes the child rows. Therefore, do not try to infer active session count merely via `SELECT COUNT(*) FROM SPRING_SESSION`: the result may include expired sessions not yet cleaned up.

When evaluating cleanup effectiveness, monitor both expired row count, total size of both tables, job runtime, query latency, and lock contention counts. Avoid running additional manual delete tasks in parallel with standard cleanup without understanding the transactions and locks involved.

## 9. PRINCIPAL_NAME and Per-User Session Lookup

`PRINCIPAL_NAME` is information supporting session lookup by principal; it is not a foreign key to the application's users table. Spring Session can resolve the principal from session information using the indexing mechanism supported by the repository version.

Cases where `PRINCIPAL_NAME` may be `NULL`:

- An anonymous session just created without authentication state attached.
- The application does not place the principal into the session according to the repository's rules.
- A session holds temporary data but does not represent an authenticated user.

A user can have multiple `SPRING_SESSION` rows when logged in across multiple devices. Therefore, the index on `PRINCIPAL_NAME` is **not unique**.

```sql
SELECT SESSION_ID, LAST_ACCESS_TIME, EXPIRY_TIME
FROM SPRING_SESSION
WHERE PRINCIPAL_NAME = :principalName
  AND EXPIRY_TIME > :nowEpochMillis
ORDER BY LAST_ACCESS_TIME DESC;
```

This is an observational SQL query. To manage and revoke sessions per user from the application, prefer the `FindByIndexNameSessionRepository` API or appropriate Spring Security features. Principal lookup results alone do not indicate current permissions: the application must still enforce security policies when handling requests.

## 10. Session Identifiers, ID Rotation, and Logout

### 10.1. SESSION_ID Differs from PRIMARY_ID

`SESSION_ID` is the lookup key that the client may carry via cookie or header. `PRIMARY_ID` is the record's internal identifier for storing attributes. When Spring Security rotates the session ID to prevent session fixation, the session ID sent to the client may change; the repository handles updating and preserving the relationship with attributes.

Do not manually edit `SESSION_ID` with an `UPDATE` statement to simulate rotation. Use Servlet/Spring Security APIs and let Spring Session handle the related updates.

### 10.2. Logout and Cascading

In Servlets, the application can terminate a session via:

```java
HttpSession existing = request.getSession(false);
if (existing != null) {
    existing.invalidate();
}
```

If Spring Security manages logout, use Security's logout mechanism and verify invalidation hits the intended repository. When a session is deleted, the database handles the parent-child relationship via the foreign key. The client must also receive instructions to clear the corresponding cookie or session ID header.

Deleting only the browser cookie without invalidating the server-side session leaves the session valid until it expires or is revoked. This is why cookie deletion must never be used as the sole means of session revocation.

## 11. Serializing ATTRIBUTE_BYTES

Values passed to `HttpSession.setAttribute` are Java objects, while `ATTRIBUTE_BYTES` stores bytes. Spring Session JDBC uses a mechanism to convert objects to byte arrays and deserialize them on read. The default configuration usually relies on Java serialization through Spring converters; it can be customized if your library version supports it.

Example:

```java
session.setAttribute("userId", 42L);
session.setAttribute("cartId", "CART-908");
```

The database will contain attribute rows named `userId` and `cartId`, each storing serialized data. Do not interpret `ATTRIBUTE_BYTES` as JSON or UTF-8 unless the application has actually configured a corresponding serializer.

Important rules:

- Classes stored in the session must be compatible with the serializer and the running code version.
- With Java serialization, objects must implement `Serializable` and their internal object graphs must also be serializable.
- Do not store open resources, complex ORM proxies, application beans, or excessively large object graphs.
- When changing classes/packages, serializers, or DTO fields, plan for compatibility with existing sessions in the database.
- Do not treat serialization as encryption: attribute data still requires database access controls and transport/storage protection.

If instance A writes an attribute using a serializer that instance B does not understand, B may locate the `SPRING_SESSION` row yet fail when restoring `ATTRIBUTE_BYTES`. This error easily surfaces during rolling deployments when two versions have different configurations.

## 12. Integrating Spring Session JDBC in an Application

A Spring Boot application using Gradle Kotlin DSL can declare:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    implementation("org.springframework.session:spring-session-jdbc")
    runtimeOnly("org.postgresql:postgresql")
}
```

Declare connection settings in application configuration, for example:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://db.internal:5432/appdb
    username: app_user
```

The password must be supplied from the environment or a secret manager. If choosing explicit Servlet configuration, for example:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.jdbc.config.annotation.web.http.EnableJdbcHttpSession;

@Configuration
@EnableJdbcHttpSession(maxInactiveIntervalInSeconds = 1800)
public class JdbcSessionConfiguration {
}
```

If Spring Boot already auto-configures Spring Session, verify which mechanism is used to avoid creating duplicate repositories/filters. The schema must be created before the repository performs operations. In production, manage tables/indexes with migrations using Spring Session's official scripts rather than assuming the application will always create tables on startup.

All instances must use the same database, schema/table prefix, serializer, and compatible session policies. If instance A reads tables in schema `app_a` while B reads tables in schema `app_b`, they do not share sessions even if the cookie carries the same ID.

## 13. Concurrency, Transactions, and Database Pressure

Spring Session JDBC centralizes session state in a shared store, yet two concurrent requests can still modify the same session:

1. Request A reads `cartId` or another attribute.
2. Request B reads the same session and modifies the attribute.
3. Both execute saves at their own times.
4. The final outcome depends on save policy, update ordering, and transaction isolation level.

Do not treat the entire `HttpSession` lifecycle as an atomic business transaction. For data where lost updates must be avoided, use the business database with appropriate versioning/locking mechanisms; sessions should keep small references like `cartId`.

Persisting sessions via JDBC generates additional read/write traffic on each relevant request. Areas to monitor include `SESSION_ID` lookup query latency, attribute write time, active session counts, attribute table size, connection pools, lock contention, and cleanup duration.

Do not add many large attributes just because JDBC supports storing bytes. Large sessions increase I/O, serialization overhead, and restoration latency across instances.

## 14. Common Schema and Data Errors

| Symptom | Possible cause | How to check |
|---|---|---|
| `relation/table does not exist` error | Schema migration not run or application connected to wrong schema | Check connection string, search path, and migrations |
| Foreign key error when writing attributes | Parent row does not exist yet or write/transaction ordering is wrong | Check `PRIMARY_ID` and `SESSION_PRIMARY_ID` |
| Session exists but attributes cannot be read | Different serializers or bytes no longer compatible | Check deserialization logs and DTO versions |
| Session lookup by cookie finds nothing | `SESSION_ID` missing, expired, or instance points to wrong DB | Query by `SESSION_ID` and verify `EXPIRY_TIME` |
| Session row remains after logout | Logout did not invalidate, cleanup has not run, or querying wrong environment | Check logout flow and data deletion timing |
| Table holds many expired sessions | Cleanup not running or load/contention slowing job | Count expired `EXPIRY_TIME` rows, inspect schedule and cleanup logs |
| User lookup misses sessions | `PRINCIPAL_NAME` is `NULL` or index/principal not configured | Check principal resolution rules |
| Slow queries | Missing standard indexes, large tables, heavy attributes, or small pool | Inspect execution plans, indexes, DB stats, and metrics |
| Orphaned attributes | FK constraint missing/dropped or direct data edits | Check DDL and `SESSION_PRIMARY_ID` relationships |

Never fix issues by wiping both tables or running `TRUNCATE ... CASCADE` in production: that operation can log out all users. Only perform migrations or data maintenance within verified scopes.

## 15. Testing the Parent–Child Relationship Against a Real Repository

To prove the two tables work properly, run integration tests against an actual matching database rather than mocking `HttpSession` alone:

1. Start the application with `spring-session-jdbc` and the version-matched schema.
2. Send a request that creates a session; store two simple attributes.
3. Verify one row exists in `SPRING_SESSION` by `SESSION_ID`.
4. Use `PRIMARY_ID` to locate exactly two rows in `SPRING_SESSION_ATTRIBUTES`.
5. Send a new request with the same cookie through a second instance and confirm both attributes are restored.
6. Update one attribute and confirm the new value is saved without creating two rows with the same name.
7. Remove one attribute and confirm the remaining attribute still exists.
8. Invalidate the session and verify both the parent row and child rows are deleted.
9. Create a short-timeout session; verify the session is rejected after expiration and cleanup subsequently removes physical data.
10. Test a rolling deployment with two DTO/serializer versions to confirm both can read existing data.

Application-level tests can use `MockMvc` or a real HTTP client. Table assertions should use `JdbcTemplate` with bound parameters; avoid embedding session IDs directly into SQL strings. With PostgreSQL, Testcontainers can spin up a test database with the exact same DDL as production.

### 15.1. Key Assertions

| Step | Verification condition |
|---|---|
| Create session | `SPRING_SESSION.SESSION_ID` appears exactly once |
| Write two attributes | Two child rows point to `PRIMARY_ID` |
| Update attribute | Composite key `(SESSION_PRIMARY_ID, ATTRIBUTE_NAME)` remains unique |
| Read via instance B | Deserialized value equals written value |
| Logout/invalidate | Parent row is gone; child rows are cascade deleted |
| Expired before cleanup | Repository rejects session even if SQL row may not be cleaned yet |
| Cleanup | Expired row count decreases without deleting valid sessions |

## 16. Principles to Remember

- `SPRING_SESSION` stores **one row per session**, containing identifiers and lifecycle metadata.
- `SPRING_SESSION_ATTRIBUTES` stores **one row per attribute**, containing the name and serialized data.
- The child table uses `SESSION_PRIMARY_ID` referencing `SPRING_SESSION.PRIMARY_ID`, not `SESSION_ID`.
- The composite primary key prevents two attributes with the same name in one session; the foreign key with `ON DELETE CASCADE` supports cleaning up child data when a session is deleted.
- `EXPIRY_TIME` determines expiration logically in data; physical cleanup may run later.
- `PRINCIPAL_NAME` is lookup metadata, not standalone proof that a user still holds access rights.
- Changes to serializers, schemas, or datasource configuration must remain compatible across instances.
- Prefer managing sessions through the Spring Session API; use SQL primarily for controlled observation and investigation.

The two JDBC tables split session state into metadata and binary attributes, allowing multiple Spring instances to read and write the same session from a shared database. By understanding the `PRIMARY_ID`, `SESSION_ID`, and `SESSION_PRIMARY_ID` keys, along with serialization, expiration, and cascade delete mechanics, developers can accurately trace the session lifecycle and avoid common pitfalls in multi-instance deployments.
