# Looking Up All Sessions for a User

A single user can sign in across multiple browsers, computers, or mobile devices, so one account often has multiple active sessions at the same time. With Spring Session storing sessions in Redis, you can look up sessions by principal name using `FindByIndexNameSessionRepository`. An indexed repository locates sessions associated with a user without scanning the entire session dataset.

This capability is useful for device management pages, controlling concurrent login counts, letting users sign out other devices, and security administration tools. For accurate results, the application must use a repository that supports the principal name index, ensure the principal name is recorded in the index, and enforce access control on queries. Query results represent a snapshot at read time; a session may still expire or be revoked immediately afterward.

## 1. Why Use a Principal Index?

With `SessionRepository` alone, the application can look up a session when the session ID is already known via `findById(id)`. However, an account may have many different IDs, and the application has no efficient way to discover all of them without an index.

An unsuitable approach is iterating over every session key in Redis and reading each session to compare usernames. That causes heavy network traffic, scales poorly as sessions grow, and couples the application to Spring Session's internal key layout.

An index-capable repository solves this by maintaining a mapping between the principal name and session IDs. When the application needs to list an account's sessions, it queries the index and receives the corresponding sessions.

```mermaid
flowchart TD
    A[Login succeeds] --> B[Session contains principal name]
    B --> C[RedisIndexedSessionRepository]
    C --> D[(Redis: session data)]
    C --> E[(Redis: principal index)]
    Q[Application needs to list user sessions] --> F[findByPrincipalName(username)]
    F --> E
    E --> G[List of session IDs]
    G --> C
    C --> H[Map session ID -> Session]
```

The index does not replace the session repository. It is a secondary structure that helps locate sessions by an indexed attribute. Browser cookies still carry only the session ID; the principal index lives server-side in Redis.

## 2. `FindByIndexNameSessionRepository`

`FindByIndexNameSessionRepository<S extends Session>` extends `SessionRepository` with the ability to find sessions by index name and index value. Commonly used API members include:

| API | Meaning |
|---|---|
| `findByIndexNameAndIndexValue(indexName, indexValue)` | Finds sessions matching the specified index name and value |
| `findByPrincipalName(principalName)` | Convenience method to find sessions by principal name |
| `PRINCIPAL_NAME_INDEX_NAME` | Standard index name constant for the principal name |

The result is a `Map` whose keys are session IDs and whose values are `Session` objects. Thus, a single query can return multiple sessions belonging to the same user.

Basic example:

```java
import java.util.Map;

import org.springframework.session.Session;
import org.springframework.session.FindByIndexNameSessionRepository;

class UserSessionLookup {
    private final FindByIndexNameSessionRepository<? extends Session> repository;

    UserSessionLookup(
            FindByIndexNameSessionRepository<? extends Session> repository) {
        this.repository = repository;
    }

    Map<String, ? extends Session> findSessions(String principalName) {
        return repository.findByPrincipalName(principalName);
    }
}
```

`findByPrincipalName` spares application code from passing the index name explicitly. If another index is needed, you can call `findByIndexNameAndIndexValue` with the appropriate index name and value, provided the repository actually supports that index.

## 3. Using an Index-Capable Redis Repository

In Spring Session Redis, the implementation that supports queries by principal name is `RedisIndexedSessionRepository`. A simple Redis repository without index support cannot satisfy this query merely by calling the same API.

In traditional Servlet configuration, Spring Session Redis can be enabled as follows:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession(maxInactiveIntervalInSeconds = 1800)
class RedisSessionConfiguration {
    // RedisConnectionFactory is configured separately.
}
```

After configuration, verify that the repository actually created by Spring is an index-capable implementation, typically `RedisIndexedSessionRepository` in the corresponding Spring Session Redis setup. Repository selection details can vary across Spring Session and Spring Boot versions. If the application explicitly configures a basic repository or replaces the default bean, verify `FindByIndexNameSessionRepository` support before building session listing features.

With Spring Boot, add the `spring-session-data-redis` module, configure the Redis connection, and use the auto-configuration for your Boot version. When principal queries are required, verify the repository bean created by auto-configuration; do not assume every Redis implementation provides indexing. Instances of the same application must share the same Redis, namespace, and data configuration so they observe the same set of sessions.

## 4. How Is the Principal Name Indexed?

To find sessions by principal, the repository must know which user owns each session. Spring Session uses an index resolver mechanism to extract the principal name from a session. In standard Spring Security integrations, Spring Session can read the principal from the `SecurityContext` stored in the session and index it by principal name.

The constant `FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME` represents the standard attribute name used for the principal index. For custom authentication mechanisms that do not store `SecurityContext` in a way Spring Session recognizes, the application can set this attribute explicitly:

```java
import jakarta.servlet.http.HttpSession;
import org.springframework.session.FindByIndexNameSessionRepository;

void associateSessionWithUser(HttpSession session, String principalName) {
    session.setAttribute(
        FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
        principalName
    );
}
```

This code must be invoked after the application authenticates the user and knows a trusted principal name. Never take the index value directly from an arbitrary request parameter; if clients can supply their own principal name, they could bind their session to another user's account.

### The Principal Name Must Be Stable

The principal name value must remain consistent between index creation/updates and lookups. For example, if sign-in records `alice@example.com` while a lookup endpoint queries `Alice@example.com`, results may differ depending on string matching and application normalization.

Use a stable identifier that is unique within the application scope, such as a user ID or normalized username. If multiple tenants can share the same username, construct a clearly tenant-scoped principal name, such as `tenant-42:user-1007`, to avoid merging sessions from two distinct accounts.

If users can change their username or email, consider how the index will be maintained. Old principal names may stay attached to active sessions unless those sessions are updated. For applications with mutable identifiers, an immutable user ID is usually a better index key than an email address.

## 5. Looking Up Sessions from a Service

Typically, a service receives `FindByIndexNameSessionRepository` via constructor injection. The service can map the results into a DTO containing only safe metadata for the device management UI to display:

```java
import java.util.List;
import java.util.Map;

import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;
import org.springframework.stereotype.Service;

record UserSessionSummary(java.time.Instant createdAt,
                          java.time.Instant lastAccessedAt) {}

@Service
class UserSessionService {
    private final FindByIndexNameSessionRepository<? extends Session> repository;

    UserSessionService(
            FindByIndexNameSessionRepository<? extends Session> repository) {
        this.repository = repository;
    }

    List<UserSessionSummary> findAllSessions(String principalName) {
        Map<String, ? extends Session> sessions =
                repository.findByPrincipalName(principalName);

        return sessions.values().stream()
                .map(session -> new UserSessionSummary(
                        session.getCreationTime(),
                        session.getLastAccessedTime()))
                .toList();
    }
}
```

This example targets Spring Session versions whose time API returns `Instant`. If your project uses an older version, the time types on `Session` may differ; adjust the DTO to match your version's API. The DTO must not expose raw session IDs to the browser, because a session ID is a credential granting access to that session. If the UI needs to let users revoke a specific device, issue an application-generated random reference token, map that reference back to the session ID on the server, and verify ownership before deleting.

If you only need a session count, use `sessions.size()` without constructing DTOs. If you need to display device names, the application must store validated device metadata in the session or a separate datastore; you cannot reliably infer a device name from a session ID alone.

## 6. Looking Up Sessions from a Secured Endpoint

Regular users should only view sessions belonging to their own account. The endpoint should obtain the principal from a Spring Security-verified `Authentication`, rather than accepting an arbitrary username from a query parameter and querying directly.

```java
import java.util.List;

import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

record SessionListResponse(int activeSessionCount,
                           List<UserSessionSummary> sessions) {}

@RestController
class MySessionsController {
    private final UserSessionService userSessionService;

    MySessionsController(UserSessionService userSessionService) {
        this.userSessionService = userSessionService;
    }

    @GetMapping("/api/me/sessions")
    SessionListResponse listMySessions(Authentication authentication) {
        String principalName = authentication.getName();
        List<UserSessionSummary> sessions =
                userSessionService.findAllSessions(principalName);
        return new SessionListResponse(sessions.size(), sessions);
    }
}
```

This example demonstrates obtaining the authenticated principal name. The returned DTO contains only display metadata without real session IDs. If an administrative feature allows looking up another user's sessions, that endpoint needs explicit admin authorization, audit logging, and tenant scope enforcement. Never let users guess someone else's username and use this API to enumerate their sessions.

Never return full session attributes to the client. Attributes can contain `SecurityContext`, identity details, workflow state, or sensitive data. Return only approved display metadata, such as login time, last access time, and an application-stored device label.

## 7. Spring Security Integration and Concurrent Session Management

Spring Security can use `SpringSessionBackedSessionRegistry` to manage concurrent sessions on top of `FindByIndexNameSessionRepository`. This enables policies such as limiting an account's login count and querying session details through the registry.

Example registry configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;
import org.springframework.session.security.SpringSessionBackedSessionRegistry;
import org.springframework.security.core.session.SessionRegistry;

@Configuration
class SessionRegistryConfiguration {
    @Bean
    SessionRegistry sessionRegistry(
            FindByIndexNameSessionRepository<? extends Session> repository) {
        return new SpringSessionBackedSessionRegistry<>(repository);
    }
}
```

This registry relies on an indexed repository. When combining it with Spring Security's concurrent session limit configuration, ensure principals are indexed properly and the `SessionRegistry` is wired into session management. DSL syntax can differ across Spring Security versions, so use the API matching your project's version.

Listing sessions and limiting sessions are distinct responsibilities. The lookup API reports sessions currently indexed; the `maximumSessions` policy determines how the application reacts when an account exceeds its limit. Clearly define the overflow policy: reject the new sign-in or expire the oldest session.

## 8. Distinguishing Indexed Sessions from Non-Indexed Sessions

Not every session in Redis necessarily appears in principal-based lookup results:

- Sessions for unauthenticated users may have no principal name.
- Custom authentication code may have omitted setting the index attribute.
- Legacy sessions created before indexing was enabled may lack index entries.
- Sessions created by a repository without principal index support cannot be found via this API.
- Inconsistent resolver or principal name configuration can index a session under a different value than the one queried.

Therefore, `findByPrincipalName(name)` returns the sessions currently recognized by the repository under that index value—not an absolute guarantee that every device of the user is listed. When rolling out the feature initially, test both newly created sessions and pre-existing sessions during the transition period.

## 9. Redis Indexes, Expiration, and Stale Data

The indexed Redis repository maintains secondary structures mapping principal names to session IDs. When a session is created, its principal is updated, or it is deleted, the index must be updated accordingly. When a session's TTL expires, session data and index entries are cleaned up through the implementation's expiration event and cleanup mechanisms.

With `RedisIndexedSessionRepository`, expiration handling may depend on Redis keyspace notifications. If Redis is managed externally and the application is not allowed to alter Redis configuration, coordinate notification settings at the infrastructure level and use the appropriate Spring Session configuration option. If notifications or cleanup are misconfigured, indexes may take time to drop stale entries; verify behavior for your specific repository version and setup.

Do not modify internal index keys via Redis CLI in application logic. Key layouts are an implementation detail and may change across versions. Use the Spring Session API to query, delete sessions, and observe events. For operational inspection, use Redis CLI only in a safe environment, read only needed metadata, and never print full session IDs to logs.

## 10. Multiple Instances and Index Consistency

When an application runs across multiple instances, all instances must connect to the same Redis and share the same namespace, repository implementation, serialization format, and principal name resolution rules. That way, requests hitting instance A can create sessions and update the index while lookup requests on instance B still see those sessions.

```mermaid
flowchart LR
    U[User] --> LB[Load balancer]
    LB --> A[Instance A]
    LB --> B[Instance B]
    A --> R[(RedisIndexedSessionRepository)]
    B --> R
    R --> S[(Session data)]
    R --> I[(Principal index)]
```

If instances use different namespaces, the same username can return different lists. If a newer application version changes how principal names are normalized, some sessions may be indexed under the old format and others under the new format. Roll out identifier changes deliberately—you may need to force re-login or maintain compatibility logic during the transition window.

## 11. Performance and Query Limitations

`findByPrincipalName` returns a map of all matching sessions; this API is not a general-purpose paginated query. For accounts with very large numbers of sessions, loading the entire map and converting it to DTOs can consume significant memory and time. Enforce per-account session limits, clean up expired sessions properly, and consider a dedicated data model if you need large-scale paginated admin views.

Do not invoke this query on every normal request unnecessarily. A device management endpoint can query when the user opens the page or after login, with short-lived caching if appropriate. If you cache the list, accept staleness when sessions are newly created, expired, or revoked; never rely on a stale cache as the sole basis for security decisions.

Indexing avoids scanning every session, yet it still incurs the cost of reading the index and loading each matched session. Limit unnecessary sessions and monitor sessions per principal, query latency, and Redis data size.

## 12. Concurrency and the Nature of Query Results

Query results reflect state at the moment the repository reads the index and loads the sessions. Immediately after returning:

- A session may reach its TTL and expire.
- The user may sign out from another tab.
- An administrator may revoke a session.
- Another request may update last-accessed time or attributes.
- A new session may be created after the query finishes.

Consequently, do not treat the retrieved list as an immutable transactional snapshot. When a user selects a session to revoke, the backend must verify authorization, confirm the session still exists, and delete by ID at execution time. For sensitive security actions, you may also need to check authentication state or revocation version when executing.

## 13. Testing Looking Up All Sessions for a User

An integration test should prove that the index is created and queried correctly:

1. Start a dedicated Redis instance for testing and configure an index-capable repository.
2. Create two sessions with the same principal name, simulating two browsers or devices.
3. Save both sessions in the repository.
4. Call `findByPrincipalName(principalName)` and verify the result contains both session IDs.
5. Create a session for a different principal and verify it does not appear in the result.
6. Delete or expire one session, then verify results match the repository's cleanup behavior.
7. Run queries from two application instances sharing a namespace to confirm a shared index.
8. Verify the user endpoint returns only sessions for the authenticated principal and does not leak session IDs or sensitive attributes.

Conceptual repository test example:

```java
String alice = "user-1007";

Session first = repository.createSession();
first.setAttribute(
    FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME, alice);
repository.save(first);

Session second = repository.createSession();
second.setAttribute(
    FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME, alice);
repository.save(second);

Map<String, ? extends Session> sessions =
    repository.findByPrincipalName(alice);

assertThat(sessions).hasSize(2);
```

This snippet assumes the repository implements `FindByIndexNameSessionRepository` and the index resolver reads the standard principal attribute. When using Spring Security, also test the real login path to verify the principal is extracted automatically from `SecurityContext`—do not test only manual attribute assignment.

## 14. Common Errors

| Symptom | Possible Cause | Remedy |
|---|---|---|
| Unable to inject `FindByIndexNameSessionRepository` | Current repository does not support indexing or Redis configuration differs from expected implementation | Check repository type and Spring Session configuration |
| Empty result even though user is signed in | Principal not indexed, legacy session, or query name mismatch | Check index resolver, `SecurityContext`, and principal normalization |
| Sessions visible on only one instance | Instances use different Redis instances or namespaces | Synchronize connection, namespace, and repository configuration |
| Expired/old sessions remain in results | Expiration events or index cleanup not complete | Check keyspace notifications and version-specific cleanup |
| User can view another account's sessions | Endpoint accepts arbitrary principal from request and lacks authorization check | Obtain principal from `Authentication`; enforce admin/tenant authorization |
| List contains a session but revocation fails | Session expired or was deleted after the query | Re-check state during operation and handle idempotently |
| Slow queries for accounts with many sessions | Large result map, many sessions to load, or slow cleanup | Limit session count, optimize lifecycle, and monitor Redis |

## 15. Design Principles

- Use `FindByIndexNameSessionRepository` when you need to look up multiple sessions by principal name.
- Ensure the Redis repository supports indexing, typically `RedisIndexedSessionRepository`.
- Use `findByPrincipalName(name)` for principal lookups; use `PRINCIPAL_NAME_INDEX_NAME` when setting the principal in custom authentication.
- Keep the principal name stable, unique, and consistent between indexing and querying.
- Obtain the current user's principal from `Authentication`; never trust an arbitrary client-supplied username.
- Return only necessary metadata, never exposing session IDs or full session attributes.
- Treat results as a snapshot at read time; re-verify before revoking or taking sensitive actions.
- Synchronize Redis, namespace, serialization, and index resolvers across all instances.
- Test login, multiple sessions, expiration, logout, revocation, and cross-instance lookups.

With Spring Session Redis, the principal index lets applications look up all sessions currently associated with a user by the repository. `FindByIndexNameSessionRepository.findByPrincipalName` is the primary API for this; accuracy depends on using an index-capable repository and recording principal names consistently. Combined with authorization checks, session limits, and multi-instance testing, device management features can list sessions safely without scanning all Redis data.
