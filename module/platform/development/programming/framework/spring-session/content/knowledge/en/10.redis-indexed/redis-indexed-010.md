# Difference Between Querying Sessions and Listing All Users

Spring Session can index sessions by principal name so an application can locate sessions associated with a known user. This capability is useful when you need to see which devices a user is signed in on, enforce concurrent session limits, or revoke an account's sessions.

However, querying sessions by principal and listing all users are two different problems. The session index answers "which stored sessions belong to user X?". It is not an account directory, does not include users who have never created a session, and does not provide a complete list of users in the system.

## Objectives

After this lesson, you will be able to:

- Distinguish user records from user sessions.
- Explain the principal index in Spring Session Redis.
- Use `FindByIndexNameSessionRepository` to find sessions for a known principal.
- Ensure sessions are associated with the right principal so they can be queried.
- Design admin views for session lists and user lists using the proper data sources.
- Avoid using internal Redis keys as an account listing API.

## 1. Users and Sessions Are Two Different Entities

A user is an account in the system. An account typically has a durable record in a user database, identity provider, or identity management service. A session is temporary access state created when a user or client begins interacting with the application.

The relationship between them is typically one-to-many—one user can have multiple sessions:

~~~text
User account
  userId = 42
  username = linh@example.test
       |
       +---- Session A (laptop, browser)
       |
       +---- Session B (phone)
       |
       +---- Session C (tablet)
~~~

An account can exist without ever having signed in, or without any currently valid session. Conversely, a session can belong to an unauthenticated guest—for example, an anonymous session holding a shopping cart or navigation state.

| Entity | Question It Answers | Appropriate Data Source |
|---|---|---|
| User | Which accounts exist, are active, are locked, or hold which roles? | User database or identity provider |
| Session | Which sessions are active, which principal owns them, and when were they created and accessed? | Spring Session repository |
| User–session relationship | Which sessions does an authenticated user currently have? | Session repository principal index |

Therefore, "a list of all users" must come from the account management source. "A user's list of sessions" can come from Spring Session if the repository supports the principal index and the session is associated with a principal.

## 2. The Principal Index in Spring Session Redis

`FindByIndexNameSessionRepository` is Spring Session's abstraction for finding sessions by an index. The commonly used standard index is:

~~~java
FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME
~~~

The index value is the principal name, usually a username or stable identifier chosen by the application. With an indexed Redis repository, Spring Session maintains auxiliary structures mapping each principal to its associated session IDs.

When the application queries by principal, the repository uses the index to locate matching sessions instead of forcing the application to scan every session key in Redis.

You can visualize the index like this:

~~~text
Principal index
  "linh@example.test"
       |
       +---- session-id-A
       +---- session-id-B

  "minh@example.test"
       |
       +---- session-id-C
~~~

This is a conceptual model. How Redis stores the index, exact key names, and auxiliary data structures are internal implementation details that depend on version and configuration. Applications should use the `FindByIndexNameSessionRepository` API rather than operating directly on index keys.

The principal index is not an index of your user table. It only tracks principals associated with sessions managed and indexable by the repository.

## 3. Choosing an Index-Capable Repository

Not every session repository supports principal-based queries. With Redis, choose a Spring Session configuration that uses an indexed repository, typically `RedisIndexedSessionRepository`.

When using Spring Boot, configure the repository type according to your Boot version:

~~~yaml
spring:
  session:
    store-type: redis
    redis:
      repository-type: indexed
~~~

Property names and configuration options can vary across Spring Boot releases. Verify them against your exact version's configuration metadata. In pure Java configuration, use the Redis indexed session annotation—such as `@EnableRedisIndexedHttpSession`—rather than configuring a non-indexed Redis repository.

After configuring, inspect the actual bean created and ensure it implements `FindByIndexNameSessionRepository`. If the application only has a non-indexed repository, calls to look up sessions by principal will have no supporting implementation.

## 4. Querying Sessions for a Known Principal

The most convenient API method is `findByPrincipalName`. It accepts a principal name and returns a map keyed by session ID with the corresponding session as value.

Service example:

~~~java
import java.util.Map;

import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;
import org.springframework.stereotype.Service;

@Service
public class UserSessionQueryService {

    private final FindByIndexNameSessionRepository<? extends Session>
            sessionRepository;

    public UserSessionQueryService(
            FindByIndexNameSessionRepository<? extends Session>
                    sessionRepository) {
        this.sessionRepository = sessionRepository;
    }

    public Map<String, ? extends Session> findSessions(String principalName) {
        return sessionRepository.findByPrincipalName(principalName);
    }
}
~~~

An equivalent call passes the index name and index value explicitly:

~~~java
Map<String, ? extends Session> sessions =
        sessionRepository.findByIndexNameAndIndexValue(
                FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
                principalName);
~~~

The result contains sessions indexed under that principal. The map is neither a list of users nor a source of accounts without active sessions.

Result-processing example:

~~~java
Map<String, ? extends Session> sessions =
        userSessionQueryService.findSessions("linh@example.test");

for (Map.Entry<String, ? extends Session> entry : sessions.entrySet()) {
    String sessionId = entry.getKey();
    Session session = entry.getValue();

    Instant createdAt = Instant.ofEpochMilli(session.getCreationTime());
    Instant lastAccessedAt =
            Instant.ofEpochMilli(session.getLastAccessedTime());

    // Build only the metadata DTO needed for the admin UI.
}
~~~

To complete this snippet, add `import java.time.Instant`. In admin APIs, never return raw session IDs or full session attributes to the admin browser. A session ID is sensitive data that can allow resuming a session if leaked. Return only necessary metadata such as creation time, last accessed time, and status.

## 5. How Does a Session Get Associated with a Principal?

The repository can only find sessions by principal if principal information enters the index. How that information is provided depends on your authentication mechanism.

### 5.1. When Using Spring Security

In standard Spring Security integrations, the indexed repository can derive the principal from the `SecurityContext` stored in the session via the corresponding principal resolver. Ensure `SecurityContext` is actually persisted in the session and your integration is compatible with your Spring Session version's `PrincipalNameIndexResolver`.

If the application uses custom security configuration, stores `SecurityContext` differently, or does not save it into `HttpSession`, do not assume the index automatically receives the data. Verify configuration and lookup results in integration tests.

### 5.2. When Using a Custom Authentication Mechanism

The application can store the principal name in Spring Session's standard index attribute:

~~~java
import org.springframework.session.FindByIndexNameSessionRepository;

HttpSession session = request.getSession();
session.setAttribute(
        FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
        principalName);
~~~

Here `principalName` must be the stable identifier the application uses when querying. Avoid mutable display names or non-unique values. If usernames can change, establish a policy for updating or migrating indexes on existing sessions.

For Servlet apps using Spring Session Redis, the example above sets the attribute on `HttpSession`. The indexed repository can use that attribute to populate the principal index. If using a different API or a custom index resolver, follow that implementation's contract.

### 5.3. Anonymous Sessions

Unauthenticated sessions usually have no user principal. These sessions may still exist in the repository to hold a shopping cart, CSRF state, or temporary data, but they will not appear in principal queries for a known account unless the application explicitly attaches a principal.

Do not assign a shared dummy principal to all anonymous sessions just to make them appear in the index. Doing so can cause queries to return huge groups of sessions and distort the meaning of the user index.

## 6. Session Query Results Are Not a User List

Suppose a database holds 5,000 accounts:

- 3,000 accounts have never signed in.
- 1,500 accounts have signed in previously but currently have no active sessions.
- 400 accounts have one session.
- 90 accounts have two or more sessions.
- 10 accounts have anonymous sessions or session data not yet linked to a principal.

The principal index reflects only sessions that have an indexed principal and remain managed by the repository. It can never return all 5,000 accounts. Even when an index query for a specific principal returns an empty map, that only indicates no sessions are currently found under that index; it does not prove the account does not exist.

| Requirement | How to Query |
|---|---|
| Find sessions for one user | `findByPrincipalName(principalName)` |
| Check whether an account record exists | Query the user database or identity provider |
| List all accounts | Paginated API on the user database or identity provider |
| List accounts with at least one active session | User source combined with principal index queries, or a separately maintained admin projection |
| List all sessions across the system | Dedicated admin/observability mechanism; do not treat the principal index as a user directory |

## 7. Designing an Admin Page of Signed-In Users

An admin console may need to show which users currently have active sessions. There are two common design patterns.

**Approach 1: Fetch a page of users from the user database, then query sessions per principal.**

Flow:

1. Query a paginated slice of accounts from the user database with filters.
2. For each account on the page, call `findByPrincipalName` with the stable principal name.
3. Attach session count or session metadata to the user DTO.
4. Return the result to the admin UI.

This keeps the user database as the authoritative account source. However, issuing one repository call per user on a large page generates many queries. Cap page sizes, measure latency, and consider batching or short-lived caching for display data.

**Approach 2: Maintain a separate admin projection.**

If you need a high-traffic dashboard at scale, maintain a table or read model holding summary data such as principal ID, active session count, and last activity timestamp. Update the projection from login, logout, expiration, and session event flows.

This projection is summary data for administration and does not replace the user database or session repository. Pair it with periodic reconciliation because events can lag, be missed, or behave differently across repositories. For security decisions like revoking sessions, always check the authoritative repository and account state.

## 8. Do Not Scan Redis to Build a User Directory

A tempting shortcut is running `KEYS` or `SCAN` to find every session key, reading the hashes, and deriving a list of users. This approach is unsuitable for building an account listing API:

- `KEYS` can block Redis while scanning a large keyspace.
- `SCAN` returns incremental batches and does not produce a consistent snapshot while data changes.
- Key and index layouts are implementation details that can change across versions.
- Expired sessions, auxiliary keys, or delayed index cleanup can cause results to misrepresent actual business state.
- Users who have never created a session will not appear.
- Anonymous sessions may have no principal to map back to an account.

`SCAN` can be useful for operations or scoped investigations in controlled environments, but do not turn internal key scanning into an application user-querying mechanism.

## 9. Revoking a User's Sessions

The principal index is especially helpful when signing out all devices for an account. After finding sessions by principal, the application can revoke each one using the appropriate repository API.

Conceptual example:

~~~java
Map<String, ? extends Session> sessions =
        sessionRepository.findByPrincipalName(principalName);

for (String sessionId : sessions.keySet()) {
    sessionRepository.deleteById(sessionId);
}
~~~

This example illustrates the concept; actual repository types and generics should match your implementation. `deleteById` is server-side session revocation. Each device's browser may still hold the old cookie, but that ID no longer maps to a valid session. The server cannot remotely delete cookies on every device; it can only invalidate the old session ID server-side.

Under concurrent requests, a new session could be created after the index query or while the delete loop is running. If full logout must cover concurrently created sessions as well, combine this with account state or a centralized revocation mechanism, such as incrementing an account `sessionVersion` and checking it on sensitive requests.

Never expose a session revocation endpoint that regular users can invoke for arbitrary principals. Only authorized administrators or the account owner per policy may perform the appropriate action. Record audit events with actor, target, timestamp, and outcome, without logging raw session IDs.

## 10. Performance and Query Limits

`findByPrincipalName` returns a map of sessions matching the principal. This API is not a paginated user directory API. If a single principal has a very large number of sessions, the result can become large and must be handled carefully.

Mitigations:

- Set concurrent session limits aligned with your security policy.
- Do not invoke index queries for thousands of principals within a single admin request.
- Paginate account lists before looking up sessions.
- Load only display metadata rather than returning full session attributes.
- Use a projection or short-lived cache for large-scale dashboards.
- Measure Redis latency, sessions per principal, and serialization cost.

The principal index does not replace concurrent session limits. If an account must be restricted to at most N sessions, use Spring Security's concurrent session management or synchronized business logic to handle concurrent login requests. Simply querying the count and then creating a session is vulnerable to race conditions when multiple logins arrive simultaneously.

## 11. Testing the Principal Index

Tests should prove that principal-to-session mappings are created, queried, and deleted properly.

Baseline cases:

| Scenario | Expected Result |
|---|---|
| Create two sessions with the same principal | Principal query returns both session IDs |
| Create a session for another principal | Does not appear in results for the first principal |
| Create an anonymous session without a principal | Does not appear in principal queries |
| Create a session and set the principal index attribute | Repository can find the session under that principal |
| Delete one session | That session no longer appears once the index updates |
| Session expiration | Session is no longer treated as active; verify cleanup/index per repository |
| Change a session's principal | Old and new indexes update according to configured repository behavior |
| Two instances sharing Redis | Session created on instance A can be queried on instance B |

An integration test can create sessions through the repository, set the principal attribute, and call `findByPrincipalName`. Use an appropriate Redis test instance to verify actual indexing; mocked repositories only prove code calls the API, not that Redis indexes are created.

Also test these edge cases:

- Whether principal names are case-sensitive according to application policy.
- Username changes while the underlying user ID stays stable.
- Multiple tenants sharing the same username; in that case, the principal index needs tenant-unique values, such as a normalized principal key.
- A session expiring while the admin page is reading results.
- A locked account whose old session still exists; access checks must validate account status rather than relying solely on the index.

## 12. Common Errors

| Symptom | Possible Cause | Remedy |
|---|---|---|
| `findByPrincipalName` returns an empty map for a signed-in user | Repository lacks index support or principal was not stored/resolved | Use an indexed repository and check `SecurityContext`/principal attribute |
| User has multiple devices but only one session appears | Sessions use different principal keys or inconsistent authentication paths | Normalize principal names and test multiple sessions |
| Principal index results omit accounts | Account has no session or session was not indexed | Fetch account lists from the user database |
| Anonymous sessions do not appear | No principal attached to those sessions | Expected behavior; manage anonymous sessions per their own use case |
| Slow dashboard queries | Looping principal queries over too many users | Paginate, batch, or maintain an admin projection |
| New session remains after revocation | Concurrent login created a session after the index query | Use a session version or centralized revocation policy |
| Index references sessions that no longer exist | Expiration events or cleanup are lagging | Check repository and index cleanup; never edit internal keys arbitrarily |

## 13. Checklist for Choosing the Right API

- [ ] Need to know which accounts exist: query the user database or identity provider.
- [ ] Already know the principal and need their sessions: use `findByPrincipalName`.
- [ ] Repository is configured to support the principal index.
- [ ] Login sessions have a stable principal stored or resolved accurately.
- [ ] Anonymous sessions are understood as sessions without a principal.
- [ ] Never use Redis `KEYS`/`SCAN` to implement an all-users listing API.
- [ ] Large dashboards use pagination or a dedicated projection.
- [ ] Session revocation is protected by authorization and audited.
- [ ] Never return session IDs or sensitive attributes to the admin UI.
- [ ] Integration tests cover Redis and multiple instances.

Spring Session Redis's principal index helps locate sessions bound to a known principal. It answers questions about sessions, not about every account in the system. Let the user database manage the user directory and use `FindByIndexNameSessionRepository` for finding, counting, or revoking sessions by principal. Keeping these two data sources separate makes dashboards more accurate, avoids Redis scans, and preserves security boundaries across multi-instance deployments.
