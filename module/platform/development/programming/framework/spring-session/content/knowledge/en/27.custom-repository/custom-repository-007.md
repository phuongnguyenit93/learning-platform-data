# Optionally Supporting FindByIndexNameSessionRepository

`SessionRepository` provides basic operations to create, find, save, and delete sessions by ID. Some business features need to look up sessions by another attribute—most commonly the principal name to display logged-in devices or revoke all sessions for a user. Spring Session defines the `FindByIndexNameSessionRepository` contract for this capability.

When building a custom repository, supporting this interface means the repository must maintain one or more lookup indexes alongside session data. Adding a query method without updating the index on every write, delete, principal change, and expiration path will produce incorrect results or leak index data. Indexes must be treated as part of session state and kept consistent with the primary record.

## 1. Why Look Up Sessions by Index?

Lookup by ID works when the client sends a session ID. However, some administrative features need to find all sessions belonging to a principal:

- Displaying a user's active login sessions.
- Limiting concurrent sessions.
- Logging out of other devices.
- Revoking sessions when an account is locked or a password changes.
- Investigating anomalous sessions by principal.

If the repository only has `findById`, the naive approach is scanning all sessions, loading every record, deserializing, and comparing principals. That cost scales with total sessions, puts heavy load on Redis/JDBC, and increases latency as user counts grow.

An index maps a value such as a principal name to a set of session IDs. Queries only read matching IDs and then load those corresponding sessions. With a relational database, the index can be an auxiliary table; with Redis, it can be a Set or another suitable structure.

## 2. The FindByIndexNameSessionRepository Contract

The synchronous interface `org.springframework.session.FindByIndexNameSessionRepository` extends `SessionRepository` and adds lookup by index name and value:

```java
public interface FindByIndexNameSessionRepository<S extends Session>
        extends SessionRepository<S> {

    String PRINCIPAL_NAME_INDEX_NAME = "...";

    Map<String, S> findByIndexNameAndIndexValue(
            String indexName, String indexValue);

    default Map<String, S> findByPrincipalName(String principalName) {
        return findByIndexNameAndIndexValue(
                PRINCIPAL_NAME_INDEX_NAME, principalName);
    }
}
```

This snippet shows the contract structure; use the constant provided by the library rather than copying a string literal. `findByPrincipalName` is a convenience method for the principal name index. The generic method lets the repository support additional indexes if the implementation and its `IndexResolver` are designed for it.

The return value is `Map<String, S>`:

- Keys are session IDs.
- Values are the session objects returned by the repository.
- Return an empty map if no matching sessions are found.
- Never return `null`.

The contract does not mandate an auxiliary table, Redis Set, or any specific structure. It defines the query behavior the implementation must provide.

## 3. Distinguishing Synchronous and Reactive APIs

For Servlet applications and synchronous repositories, use `FindByIndexNameSessionRepository`. For WebFlux, there is a separate interface `ReactiveFindByIndexNameSessionRepository`, where lookups return a reactive publisher, typically `Mono<Map<String, S>>`.

| Stack | Interface | Query Return Type |
|---|---|---|
| Servlet/synchronous | `FindByIndexNameSessionRepository<S>` | `Map<String, S>` |
| WebFlux/reactive | `ReactiveFindByIndexNameSessionRepository<S>` | `Mono<Map<String, S>>` |

Do not implement the synchronous interface and call it via `.block()` inside WebFlux to fake a reactive repository. Doing so can block the event loop and hurt scalability. If you need a custom repository for WebFlux, implement the reactive contract and compose asynchronous Redis/database operations.

## 4. Principal Name Index Is the Standard Index

The most important built-in index is `PRINCIPAL_NAME_INDEX_NAME`. It maps an authenticated principal name to sessions containing that principal. Spring Session's indexed implementations can use `PrincipalNameIndexResolver` to derive the index from the session, typically via `SecurityContext` and `Authentication`.

Example using the standard constant:

```java
Map<String, Session> sessions = repository.findByIndexNameAndIndexValue(
        FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
        principalName);
```

Or using the convenience method:

```java
Map<String, Session> sessions = repository.findByPrincipalName(principalName);
```

The principal name must come from a server-side authenticated identity. Never take a client-supplied username and use it as a principal index to grant permissions or revoke another user's sessions.

If the application uses Spring Security, the principal name is normally obtained from `Authentication.getName()`. A custom repository must know how to extract the principal according to the authentication model in use; do not assume every application stores the same `UserDetails` class or the exact same `SecurityContext` structure.

## 5. IndexResolver and Resolving Indexes from a Session

Spring Session provides the `IndexResolver<S extends Session>` abstraction to determine a session's indexes. `PrincipalNameIndexResolver` is the implementation for the principal name. A repository can use this resolver or a custom resolver to determine which indexes to maintain.

Conceptually, a resolver returns a map from index name to index value:

```java
Map<String, String> indexes = indexResolver.resolveIndexesFor(session);
```

Example:

```text
PRINCIPAL_NAME_INDEX_NAME -> alice@example.com
tenantId                  -> tenant-42
deviceType                -> mobile
```

The principal name index is a key convention for integrating with Spring Security and `SpringSessionBackedSessionRegistry`. Other indexes are application choices; align on naming, value normalization, and update rules.

If the principal is stored in `SecurityContext`, the resolver must be able to read that context. If the application uses custom authentication or does not store `SecurityContext` in the default layout, a tailored resolver may be needed. Test with real sessions after the authentication filter has saved the context, rather than only creating fake sessions with a username string.

## 6. Designing the Index Data Structure

An index is typically a many-to-many relationship:

- One principal can have multiple sessions.
- One session can have one principal and may also have additional secondary indexes.
- One index value can point to multiple session IDs.

With JDBC, a generic auxiliary table can be used:

```sql
CREATE TABLE APP_SESSION_INDEX (
    INDEX_NAME  VARCHAR(100) NOT NULL,
    INDEX_VALUE VARCHAR(255) NOT NULL,
    SESSION_ID VARCHAR(36) NOT NULL,
    PRIMARY KEY (INDEX_NAME, INDEX_VALUE, SESSION_ID),
    FOREIGN KEY (SESSION_ID)
        REFERENCES APP_SESSION (SESSION_ID)
        ON DELETE CASCADE
);

CREATE INDEX APP_SESSION_INDEX_BY_SESSION
    ON APP_SESSION_INDEX (SESSION_ID);
```

Table/column names and ID types must match the actual session schema. The composite primary key prevents a session from being added twice to the same index. A secondary index on `SESSION_ID` enables fast deletion of all relationships when a session is deleted or its indexes change.

Index queries can use a join:

```sql
SELECT s.*
FROM APP_SESSION s
JOIN APP_SESSION_INDEX i ON i.SESSION_ID = s.SESSION_ID
WHERE i.INDEX_NAME = ?
  AND i.INDEX_VALUE = ?
  AND s.EXPIRY_TIME > ?;
```

Parameters must be bound via `PreparedStatement`; never concatenate principal or index values into SQL strings. The expiry condition avoids returning logically expired sessions even if physical cleanup has not run yet.

With Redis, Sets can hold session IDs per index:

```text
SADD app:sessions:index:<index-name>:<index-value> <session-id>
SREM app:sessions:index:<index-name>:<index-value> <session-id>
SMEMBERS app:sessions:index:<index-name>:<index-value>
```

This is an illustrative key layout, not Spring Session's fixed internal key naming. Index values must be safely encoded when building keys; never allow arbitrary input to create key patterns outside the intended namespace.

## 7. Maintaining Indexes When Creating and Saving Sessions

A custom repository must update the session record and its indexes as one logical unit. On each `save(session)`, determine:

1. Did the session exist previously?
2. What were the session's previous indexes?
3. What are the new indexes computed by the resolver?
4. Which indexes stay unchanged?
5. Which indexes must be removed?
6. Which indexes must be added?

Example when a principal changes from `alice` to `bob`:

```text
Before save:
  principal=alice -> [session-1, session-2]
  session-2       -> principal=alice

After saving session-2:
  principal=alice -> [session-1]
  principal=bob   -> [session-2]
  session-2       -> principal=bob
```

If you only add the session to the new index without removing it from the old index, querying `alice` can still return a session now belonging to `bob`. If you only remove the old index before saving the new session/index, lookup visibility can be lost. Both directions must be handled.

With JDBC, updating the session row and the index table should happen in the same transaction. With Redis, use an atomic operation or an explicit recovery strategy so the session hash and index Sets do not drift apart if an intermediate command fails.

## 8. Removing Indexes When Deleting a Session

When `deleteById(sessionId)` is called, the repository must remove:

- The primary session record.
- Related attributes.
- All memberships of the session across all indexes.
- Auxiliary metadata created by the implementation.

With JDBC, a foreign key with `ON DELETE CASCADE` can clean up the index table when the session row is deleted, if relationships and schema are designed for it. Without cascade, the repository must delete from the index table inside the same transaction.

With Redis, the repository needs to know which indexes a session participates in so it can run `SREM` for each index. A reverse index keyed by session ID can be stored to avoid scanning the entire index keyspace. Never use `KEYS *` to discover all indexes on production Redis.

Deletion should be idempotent: calling delete twice must not produce an error state. This matters when cleanup, logout, and retries act on the same session concurrently.

## 9. Expiration and Orphaned Indexes

A session can logically expire before physical data is cleaned up. During that gap, indexes may still contain expired session IDs. `findByIndexNameAndIndexValue` must not return expired sessions simply because their membership remains in an index.

A safe strategy includes:

1. Retrieve session IDs from the index.
2. Load each corresponding session and check `isExpired()` or repository expiry timestamps.
3. Include only still-valid sessions in the returned result.
4. Remove stale memberships safely.
5. Run periodic cleanup to purge orphaned indexes even when no principal queries occur.

With JDBC, an `EXPIRY_TIME` filter in the query filters out logically expired sessions. Cleanup tasks delete session and index rows in a transaction. With Redis indexed repositories, expiration markers, keyspace notifications, and cleanup tasks can cooperate to maintain indexes; custom repositories need an equivalent mechanism if they maintain their own indexes.

Do not rely exclusively on Redis keyspace notifications because subscribers can disconnect or notifications can arrive late. Do not rely exclusively on a periodic cleanup job because stale indexes can appear between runs. Combining read-time validation with background cleanup is much more resilient.

## 10. Querying by Principal and Managing Multiple Sessions

A service can use the interface to look up sessions:

```java
@Service
class UserSessionService {

    private final FindByIndexNameSessionRepository<? extends Session> repository;

    UserSessionService(
            FindByIndexNameSessionRepository<? extends Session> repository) {
        this.repository = repository;
    }

    Map<String, ? extends Session> findSessions(String principalName) {
        return this.repository.findByPrincipalName(principalName);
    }
}
```

The returned map can be used to display creation time, last accessed time, timeout, and other safe metadata. Do not expose raw session attributes to end users; some attributes may contain `SecurityContext` or internal data.

Logging out of other sessions can be done by fetching the map and deleting each session ID:

```java
repository.findByPrincipalName(principalName)
        .keySet()
        .stream()
        .filter(id -> !id.equals(currentSessionId))
        .forEach(repository::deleteById);
```

This is a simple synchronous example. In production, verify the principal from `SecurityContext`, distinguish keeping the current session vs. deleting all, bound the number of sessions processed, and log errors per operation. With a reactive repository, use `flatMap`/`concatMap` and return a publisher; never block the event loop.

## 11. Integrating Spring Security SessionRegistry

Spring Security offers concurrent session management features. `SpringSessionBackedSessionRegistry` bridges Spring Security's `SessionRegistry` and Spring Session's `FindByIndexNameSessionRepository`.

Thanks to the principal index, Spring Security can discover a user's active sessions across the store rather than only knowing sessions held in a single JVM's local memory. This is essential when an application runs multiple instances and needs to limit concurrent logins.

Example registry declaration:

```java
@Bean
SpringSessionBackedSessionRegistry<? extends Session> sessionRegistry(
        FindByIndexNameSessionRepository<? extends Session> repository) {
    return new SpringSessionBackedSessionRegistry<>(repository);
}
```

Generic signatures and integration with concurrent session control configuration depend on the Spring Security/Spring Session version. The core requirement is that the repository must support principal lookup and keep the index accurate. If a custom repository only implements `SessionRepository`, it does not satisfy the contract required by this registry.

## 12. Custom Indexes Beyond Principal

The generic interface allows querying by `indexName` and `indexValue`, but supporting extra indexes requires clear conventions. For instance, an application might want to find sessions by tenant or device type.

An internal contract might define:

```text
tenantId -> tenant-42
deviceType -> mobile
applicationId -> customer-portal
```

Not every field belongs as an index in the session repository. Create indexes only when an actual query and authorization policy require them. Indexing by email, phone number, or personal data increases identity correlation exposure and must be protected as personal data.

Index values should be normalized consistently. For example, if principal names are case-insensitive, writing `Alice` while querying `alice` requires an explicit normalization rule. Do not blindly lowercase principals if the identity system is case-sensitive or if normalization alters identity semantics.

## 13. Protecting Indexes from Untrusted Queries and Writes

An index is not an authorization mechanism. Callers of `findByIndexNameAndIndexValue` must be authorized to query that value. If an endpoint accepts a principal name from the client without authorization checks, users could enumerate other people's sessions.

Principles:

- Obtain the current principal from the authenticated `SecurityContext`.
- For administrative operations, verify authorities and tenant scope.
- Never return sensitive session attributes; return only curated DTOs.
- Use parameterized queries for JDBC.
- Encode index values when building Redis keys.
- Limit index value size and result counts.
- Avoid logging full principals or session IDs unnecessarily.
- Never allow clients to pass arbitrary `indexName` values to query internal structures.

If a repository supports multiple indexes, the service layer should expose explicit allowed queries rather than forwarding the generic API directly to clients.

## 14. Handling Concurrent Updates on Indexes

Two requests may save the same session, change the principal, or delete the session simultaneously. A classic failure timeline:

1. A reads the session with principal `alice`.
2. B reads the same session.
3. A changes the principal to `bob` and updates indexes.
4. B saves its stale snapshot still holding principal `alice`.
5. Indexes and session record diverge, or final state depends on write order.

The repository must update the session and indexes under the same consistency rule. Options include JDBC transactions, optimistic locking/versioning, appropriate locks, or atomic Redis operations. Without versioning, clearly define last-write-wins and ensure indexes are resynchronized from the final state.

Cases to test:

- Principal changes from A to B while another request saves the old session.
- Two requests concurrently add a session to a principal index.
- One request deletes a session while another saves.
- Cleanup deletes a session right as an index query runs.
- Two requests log out the same session concurrently.
- Retries after a partial failure between writing the session and writing the index.

Do not inspect results only immediately after `save()`. Re-read the session and index via a fresh query, ideally from another instance in distributed setups.

## 15. Recovering When Sessions and Indexes Drift Out of Sync

Indexes are secondary data reconstructible from session records if those records contain enough information for the resolver to compute indexes. However, rebuilding can be expensive and requires load control.

Recovery strategies:

- **Lazy repair:** when a query finds an ID whose session does not exist or no longer matches the index value, remove the stale membership.
- **Periodic reconciliation:** scan session records in batches and rebuild indexes during off-peak hours.
- **Transactional write:** keep session and index updates in the same transaction when sharing one database.
- **Atomic Redis update:** use scripts or appropriate transactions to update the session key and index keys together.
- **Version marker:** store an index/schema version to detect legacy entries during rolling migrations.

Never run a synchronous full scan inside a user request. Index rebuilds should run in rate-limited, checkpointed batches with progress metrics. If an index is missing entries, session listing endpoints can return incomplete results; configure alerts and repair procedures.

## 16. Pagination and Result Limits

`FindByIndexNameSessionRepository` returns a map for an index value; it defines no standard pagination parameters in its base contract. If a principal holds thousands of sessions, loading the entire map can consume excessive memory and generate heavy queries.

For a custom repository, you can provide an extended API for internal services:

```java
Page<SessionSummary> findSessionSummaries(
        String principalName, Pageable pageable);
```

This API is an application-defined extension, not a method on `FindByIndexNameSessionRepository`. Use projections/summaries to load only necessary metadata, paginate by a stable key, and avoid deserializing full attributes unnecessarily.

If preserving the Spring Session contract for framework integrations, implement the map method by running the index query and enforcing repository bounds if needed. However, never silently truncate results when callers expect the complete list; expose a separate paginated API and document semantics clearly.

## 17. Testing the FindByIndexNameSessionRepository Contract

A test suite for a custom repository should cover:

1. Create and save a session with an authenticated principal; `findByPrincipalName` must return that session ID.
2. Create multiple sessions for the same principal; the map must include all valid sessions.
3. Create a session for a different principal; results must not leak across principals.
4. Change the principal; the old index must drop the ID and the new index must add it.
5. Delete the session; all index memberships must be removed.
6. Expire the session; queries must not return expired sessions even if physical cleanup has not run.
7. Pass an unsupported index name; return an empty map or defined error per contract without scanning all data arbitrarily.
8. Pass empty, oversized, or special-character index values; the repository must handle them safely.
9. Force two concurrent saves and verify session record and indexes stay consistent.
10. Simulate a failure after writing the session but before updating the index; confirm transactions/repair handle it properly.
11. Test restarts/reconnects and stale index cleanup.
12. Run tests across two instances sharing the repository to confirm shared index visibility.

If the repository supports both principal and custom indexes, write dedicated tests for each index and verify normalization rules. Tests should read back from the repository after each operation rather than only inspecting an internal in-memory map.

## 18. Troubleshooting Common Issues

| Symptom | Possible Cause | What to Check |
|---|---|---|
| `findByPrincipalName` always empty | Repository does not maintain principal index or `SecurityContext` is unread by resolver | Check interface, resolver, and attributes after login |
| Results include logged-out sessions | Delete fails to clear index or query does not verify session existence | Check reverse index, delete transaction, and lazy cleanup |
| A principal only sees one of many sessions | Index uses an overwriting single-value map instead of a session ID set | Check cardinality and index data keys |
| Session appears under old principal | Saving new principal did not remove old membership | Compare indexes before and after save |
| Principal query scans all sessions | Missing physical index or query ignores index | Inspect SQL execution plans / Redis commands |
| Fails only after restart | Index is non-persistent or not restored alongside session data | Check persistence and reconciliation |
| Results differ across instances | Different namespaces, resolvers, or serializers | Compare configurations and versions |
| Logout all devices misses some sessions | Race between index query and delete, or stale index | Check per-delete outcomes and retry mechanisms |
| Slow queries when a principal has many sessions | Unpaginated, deserializing full attributes, or missing DB index | Use projections, result bounds, and optimize indexes |

Do not log entire session objects for diagnostics. Log index type, query duration, result counts, stale membership counts, and cleanup status; redact principals/session IDs if metrics or logs are broadly accessible.

## 19. When Should a Custom Repository Support This Interface?

Implement `FindByIndexNameSessionRepository` when the application needs integrations or features relying on principal-based lookups, such as user session management, concurrent session control, or multi-device logout. If the repository serves a smaller application without indexed queries, keep the basic `SessionRepository` and avoid the overhead of maintaining indexes.

Before adding the interface, determine:

- Which indexes genuinely need support?
- Who produces and validates index values?
- Where is index data stored and how is it updated atomically?
- How are principal changes, session deletes, and expirations handled?
- Are pagination or result limits supported?
- How are stale or missing indexes repaired?
- Is compatibility with `SpringSessionBackedSessionRegistry` required?
- If using WebFlux, which reactive interface must be implemented?

## 20. Implementation Workflow

1. Identify use cases requiring lookup by principal or other indexes.
2. Choose the synchronous or reactive interface matching your stack.
3. Use `PRINCIPAL_NAME_INDEX_NAME` and an appropriate resolver for principals.
4. Design an auxiliary table or Redis Set/structure with a reverse index by session ID.
5. Update the session record and indexes in the same transaction/atomic operation whenever possible.
6. Remove indexes when a session is deleted, expires, or changes principal.
7. Filter out expired sessions at query time and batch-clean stale memberships.
8. Protect lookup endpoints, bound results, and avoid returning sensitive attributes.
9. Test multiple sessions per principal, principal changes, deletes, expiry, concurrency, and multi-instance behavior.
10. Monitor query latency, index cardinality, stale entries, and repair errors.

## 21. Official Documentation for Reference

APIs and implementations can change across Spring Session versions. When writing a custom repository, check the Javadoc and documentation for your exact version:

- [FindByIndexNameSessionRepository API](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/FindByIndexNameSessionRepository.html)
- [IndexResolver API](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/IndexResolver.html)
- [SpringSessionBackedSessionRegistry API](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/security/SpringSessionBackedSessionRegistry.html)
- [Spring Session — Redis indexed repository](https://docs.spring.io/spring-session/reference/configuration/redis.html)

`FindByIndexNameSessionRepository` extends `SessionRepository` with index-based lookups, especially by principal name. A custom repository must maintain indexes across create, save, principal changes, deletes, and expiration; otherwise, session lists and revocation features will be inaccurate. Design indexes as data that must stay consistent with the primary session, protect principal queries with authorization, and test concurrent timelines and partial failures before relying on it for session management or concurrent session control.
