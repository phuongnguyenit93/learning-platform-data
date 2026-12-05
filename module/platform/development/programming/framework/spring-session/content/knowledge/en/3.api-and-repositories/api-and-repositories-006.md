# FindByIndexNameSessionRepository and Indexed Session Lookup

In an application using Spring Session, session data is stored in a shared repository such as Redis or JDBC. When you need to list a user's sessions, the naive but inefficient approach is to fetch every session and inspect its attributes to compare usernames. `FindByIndexNameSessionRepository` provides an index-based lookup contract so the repository can directly find sessions sharing the same index value.

This capability is useful for session administration screens, sign-out-from-other-devices features, concurrent login limits, and investigating an account's active sessions. It also fits multi-instance architectures: the application queries the shared session data store rather than seeing only sessions held in a single server's memory.

## 1. Role of FindByIndexNameSessionRepository

`SessionRepository` defines basic operations such as creating, saving, finding by session ID, and deleting sessions. `FindByIndexNameSessionRepository<S extends Session>` extends that contract with the ability to find a group of sessions by index name and index value.

The interface's two key members are:

```java
public interface FindByIndexNameSessionRepository<S extends Session>
        extends SessionRepository<S> {

    String PRINCIPAL_NAME_INDEX_NAME =
            FindByIndexNameSessionRepository.class.getName() + ".PRINCIPAL_NAME";

    Map<String, S> findByIndexNameAndIndexValue(
            String indexName, String indexValue);

    default Map<String, S> findByPrincipalName(String principalName) {
        return findByIndexNameAndIndexValue(
                PRINCIPAL_NAME_INDEX_NAME, principalName);
    }
}
```

The snippet above illustrates the API contract. `findByPrincipalName` is a convenience method using the standard `PRINCIPAL_NAME_INDEX_NAME` index, whereas `findByIndexNameAndIndexValue` allows querying another index if the repository is configured to create and maintain that index.

The result is a `Map` in which:

- The key is the session ID.
- The value is the `Session` object containing the session's metadata and attributes.
- The map is empty if no sessions match; the API does not return `null`.

A user logged in on a desktop browser, a phone, and another browser can have multiple sessions with the same principal name. Therefore, the result is a collection of sessions rather than a single session. `FindByIndexNameSessionRepository` is available only on repositories that support indexed lookups; a bean implementing only the basic `SessionRepository` does not provide this contract.

## 2. The Principal Name Index

The most commonly used index is `FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME`. Its value is the principal name attached to the session, usually a username or a stable account identifier.

Spring Session does not automatically know every authentication mechanism an application might use. Therefore, the application must ensure the principal name is indexed. `PrincipalNameIndexResolver` is a built-in resolver: it reads the value from the session attribute named `PRINCIPAL_NAME_INDEX_NAME` or extracts the principal from the Spring Security context stored in the session under `SPRING_SECURITY_CONTEXT`.

In a standard Spring Security flow, `Authentication` is stored in `SecurityContext`, and the resolver can extract the principal name from that context. In a custom authentication mechanism, or when the application stores the principal differently, record the index explicitly after authentication succeeds:

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.session.FindByIndexNameSessionRepository;

void recordPrincipalIndex(
        HttpServletRequest request, String canonicalPrincipalName) {
    request.getSession().setAttribute(
            FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
            canonicalPrincipalName);
}
```

`canonicalPrincipalName` must be the exact same value the application will use when querying. For example, if usernames are case-insensitive, normalize them consistently both when writing and when searching. A stable internal account ID is often better than an email address if email addresses can change.

Do not record the principal index before authentication succeeds. Do not use a client-supplied value that the server has not verified. If the session ID is rotated during login to prevent session fixation, ensure the principal information remains stored on the authenticated session and is indexed by the repository when saving.

## 3. Looking Up Sessions by Principal Name

Applications usually inject the `FindByIndexNameSessionRepository` interface rather than depending directly on Redis or JDBC classes. This keeps business services decoupled from Redis key layouts or SQL statements in the repository.

The example below retrieves metadata for sessions belonging to a principal. The service returns only the fields needed for internal administration, avoiding returning all session attributes because they may contain authentication or private data.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;
import org.springframework.stereotype.Service;

@Service
public class PrincipalSessionService {

    private final FindByIndexNameSessionRepository<? extends Session> repository;

    public PrincipalSessionService(
            FindByIndexNameSessionRepository<? extends Session> repository) {
        this.repository = repository;
    }

    public List<SessionSummary> findSessions(String principalName) {
        if (principalName == null || principalName.isBlank()) {
            throw new IllegalArgumentException("principalName is required");
        }

        Map<String, ? extends Session> sessions =
                repository.findByPrincipalName(principalName);

        return sessions.entrySet().stream()
                .map(entry -> {
                    Session session = entry.getValue();
                    return new SessionSummary(
                            entry.getKey(),
                            session.getCreationTime(),
                            session.getLastAccessedTime(),
                            session.getMaxInactiveInterval());
                })
                .collect(Collectors.toList());
    }

    public static class SessionSummary {
        private final String sessionId;
        private final Instant createdAt;
        private final Instant lastAccessedAt;
        private final Duration maxInactiveInterval;

        public SessionSummary(String sessionId, Instant createdAt,
                Instant lastAccessedAt, Duration maxInactiveInterval) {
            this.sessionId = sessionId;
            this.createdAt = createdAt;
            this.lastAccessedAt = lastAccessedAt;
            this.maxInactiveInterval = maxInactiveInterval;
        }

        public String getSessionId() { return sessionId; }
        public Instant getCreatedAt() { return createdAt; }
        public Instant getLastAccessedAt() { return lastAccessedAt; }
        public Duration getMaxInactiveInterval() { return maxInactiveInterval; }
    }
}
```

In the example, `Session` provides `Instant` for creation and last accessed timestamps, along with `Duration` for the maximum inactive interval. The session ID is used as the map key in the result; consider displaying only a partial ID or a surrogate identifier in admin UIs. Never expose session IDs in URLs or public logs.

If you need to call the generic index API, you can write the equivalent:

```java
Map<String, ? extends Session> sessions =
        repository.findByIndexNameAndIndexValue(
                FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
                principalName);
```

`findByPrincipalName` is usually more readable when looking up accounts. The generic method is helpful when the application has additional business indexes configured in the repository.

## 4. Custom Indexes

`findByIndexNameAndIndexValue` does not automatically scan every session attribute. An index only works when the repository can derive and maintain that index value. For the standard principal index, Spring Session provides `PrincipalNameIndexResolver`. For another lookup dimension, the application must provide an appropriate `IndexResolver` or configure the repository according to the capabilities of the backend in use.

For example, a SaaS system might need to find sessions by tenant to support operations. You could define a logical index such as `tenantId` with the tenant ID as its value. The general workflow is:

1. Choose a stable index name, such as `tenantId`.
2. Determine how to extract the authenticated tenant from the session or security context.
3. Configure the resolver to return the corresponding index name and value pair when the repository saves a session.
4. Use `findByIndexNameAndIndexValue("tenantId", tenantId)` to query.
5. Test session updates, deletions, and expiration to verify the index stays synchronized.

Do not use custom indexes to store large values or rapidly changing data. Indexes should hold small, stable values serving a specific operational query. If you need queries across multiple complex attributes, multi-dimensional relationships, or large pagination, consider a dedicated business data store instead of turning the session repository into a general-purpose query database.

## 5. How Do Redis and JDBC Support Indexing?

Spring Session provides repository implementations designed for indexed lookups. For Servlets and imperative sessions, the common classes are `RedisIndexedSessionRepository` and `JdbcIndexedSessionRepository`.

| Backend | Indexed Repository | How Lookup Is Organized |
|---|---|---|
| Redis | `RedisIndexedSessionRepository` | Stores session data and dedicated index structures to look up session IDs by principal/index value |
| JDBC | `JdbcIndexedSessionRepository` | Stores session metadata in Spring Session tables and supports principal-name queries via the repository's schema/indexes |

With Redis, you must choose the indexed repository configuration. The basic `RedisSessionRepository` stores sessions but does not provide the same principal lookup capabilities as `RedisIndexedSessionRepository`. In explicit Java configuration, Spring Session provides `@EnableRedisIndexedHttpSession` for the indexed Redis repository. With JDBC, `JdbcIndexedSessionRepository` is the implementation that supports indexed lookups; the schema must match the Spring Session version in use.

In Spring Boot, verify the Spring Session dependencies, store configuration, and the actual repository bean created. Do not infer from Redis or JDBC simply saving sessions that indexed queries will work. You can inspect the injected bean type or write an integration test calling `findByPrincipalName` directly after creating and saving a session with a principal index.

All application instances must share the same repository, Redis namespace or JDBC schema, and principal resolution logic. If instance A writes indexes to one namespace while instance B reads from another, lookups may return an empty map even though the session cookie is present in the browser.

## 6. Managing Sessions and Signing Out Across Devices

A common use case is a user requesting to sign out of all devices. After retrieving sessions by principal name, the application can delete each session via `deleteById`, inherited from `SessionRepository`.

```java
public void revokeAllSessions(String principalName) {
    Map<String, ? extends Session> sessions =
            repository.findByPrincipalName(principalName);

    sessions.keySet().forEach(repository::deleteById);
}
```

If the requirement is to sign out only other devices, obtain the current session ID from the request and exclude that ID when deleting:

```java
public void revokeOtherSessions(String principalName, String currentSessionId) {
    Map<String, ? extends Session> sessions =
            repository.findByPrincipalName(principalName);

    sessions.keySet().stream()
            .filter(sessionId -> !sessionId.equals(currentSessionId))
            .forEach(repository::deleteById);
}
```

Both examples are service-layer logic. The endpoint invoking them must authenticate the user, verify the caller is authorized to manage that account, and never let clients pass arbitrary principal names to delete other users' sessions. If administrators are permitted to perform this action, enforce that permission server-side and record it in an appropriate audit log.

Lookup and deletion are two separate operations. Another request could create a new session or update a session while the list is being processed. Accept that an ID might already be deleted before `deleteById` runs; repositories are designed so deleting a non-existent ID does not fail solely because the session is gone. For stricter guarantees, coordinate operations with appropriate authentication policies, locks, or business mechanisms; do not assume the query result is a hard-locked snapshot.

Do not use session deletion as a substitute for revoking standalone access tokens. If the application issues stateless tokens, deleting a session does not automatically invalidate those tokens; design a separate token revocation mechanism.

## 7. Integrating with Spring Security

Spring Security can use `SpringSessionBackedSessionRegistry` to manage login sessions through `FindByIndexNameSessionRepository`. This is the right choice when implementing concurrent session limits, displaying active login sessions, or enforcing policies when an account signs in on a new device.

This registry relies on the principal name index to find a user's sessions. Therefore, the prerequisites remain a repository supporting indexes and proper principal recording by the resolver. When integrating, ensure the principal name used by Spring Security matches the indexed principal name consistently.

Do not write a custom `SessionRegistry` holding an in-memory list on each instance when running across multiple servers. Those lists will diverge across instances. A Spring Session-backed registry keeps lookups using the shared session store.

## 8. Index Lifecycle and Operational Scenarios

Indexes must reflect the session lifecycle. When a session is saved with a principal index, the repository updates its lookup structures; when the principal changes, the session is updated, or it is deleted/expired, the repository must adjust the index accordingly. Exact implementation details depend on the backend.

Key operational points to check:

- **Missing principal index:** `findByPrincipalName` returns an empty map even though the session exists. Check the `PRINCIPAL_NAME_INDEX_NAME` attribute, `SPRING_SECURITY_CONTEXT`, and the active resolver.
- **Mismatched principal names:** differences in casing, whitespace, domain prefixes, or normalization prevent queries from finding the session. Normalize consistently on both write and lookup.
- **Repository lacks index support:** the application is using a basic repository instead of an indexed implementation. Check dependencies, configuration, and the actual bean type.
- **Expired data:** timing of physical record deletion and index cleanup may depend on backend TTLs or cleanup jobs. Do not treat a lingering key or row as proof that a session is still valid.
- **Concurrent updates:** a session may be modified or deleted between lookup and processing the results. Design administrative actions to be idempotent and tolerate already-vanished IDs.
- **Multiple instances:** all instances must use the same repository, namespace, schema, and resolver configuration. Test through a load balancer or alternate requests across instances.
- **Sensitive data:** principal names may be email addresses or usernames. Restrict query permissions, avoid logging full session lists, and return only necessary metadata.

## 9. Testing Indexed Lookups

Unit tests can mock `FindByIndexNameSessionRepository` to verify that a service queries with the right principal name and processes the result map. However, mocks do not test how the backend creates, updates, and deletes indexes.

Integration tests should use Redis or a test database with the real indexed repository. A baseline scenario includes:

1. Create a session and set `PRINCIPAL_NAME_INDEX_NAME` to a chosen principal.
2. Save the session through the repository.
3. Call `findByPrincipalName` and confirm the map contains the newly created session ID.
4. Create a second session for the same principal and confirm the result contains both IDs.
5. Query another principal and confirm no unrelated sessions are returned.
6. Delete one session with `deleteById`, query again, and confirm the deleted session no longer appears.
7. Let a session expire per repository configuration, then verify lookup and cleanup behavior match the backend.
8. If running multiple instances, create a session via instance A and look it up via instance B to confirm the shared index works.

For Spring Security flows, include end-to-end login tests through the filter chain to confirm `SecurityContext` is saved in the session and the principal resolver extracts the right name. A test that manually sets the principal index attribute alone does not prove the full Spring Security integration works.

## 10. Servlets and WebFlux Use Different APIs

`FindByIndexNameSessionRepository` is an imperative API typically used with Servlet `HttpSession`. In WebFlux applications, Spring Session provides `ReactiveFindByIndexNameSessionRepository`, whose lookup methods return `Mono<Map<String, S>>` instead of `Map` directly.

Do not inject a reactive repository into a Servlet service and treat it like a synchronous API, or block reactive threads just to obtain a result. Choose the repository type matching your application's web model and keep processing styles consistent in the service layer.

## 11. Design Principles

- Use `FindByIndexNameSessionRepository` when you need to look up multiple sessions by an indexed value.
- Use `findByPrincipalName` for principal lookups; use `findByIndexNameAndIndexValue` for other configured indexes.
- Ensure the principal index is recorded. Spring Session cannot automatically infer the principal from every authentication mechanism.
- Choose the indexed repository matching your backend; basic session-storage repositories do not automatically support indexed queries.
- Use `deleteById` to delete sessions through Spring Session's abstraction rather than modifying Redis keys or SQL rows directly.
- Protect endpoints that list and revoke sessions; both session IDs and principal names must be handled carefully.
- Test against a real Redis/JDBC repository and across multiple instances to confirm indexes are maintained properly across the entire session lifecycle.
