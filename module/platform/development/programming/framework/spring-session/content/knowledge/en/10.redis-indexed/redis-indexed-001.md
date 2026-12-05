# RedisIndexedSessionRepository and Principal-Based Session Lookup

In a Spring Session application, a single user can sign in from multiple browsers or devices. Each sign-in typically creates a separate session, yet an administrative or account management feature may need to find all of a user's sessions to display active devices, enforce session limits, or revoke a specific session when the user reports a lost device.

The basic Redis repository primarily looks up sessions by session ID. When you need to look up sessions by user identity, Spring Session provides `RedisIndexedSessionRepository` and the `FindByIndexNameSessionRepository` API. The indexed repository maintains a principal name index in Redis so the application can query sessions belonging to a principal without scanning all session keys manually.

This lesson explains how the principal index works, how to configure and call the API, how it integrates with Spring Security, how to revoke sessions safely, and what limitations to account for when running multiple instances.

## 1. Why Look Up Sessions by Principal?

A session ID identifies a specific session. A principal name identifies the authenticated identity, such as a username or an identifier provided by `Authentication`. One principal can own multiple sessions:

| Principal | Device | Session |
|---|---|---|
| linh.nguyen | Laptop | Session A |
| linh.nguyen | Phone | Session B |
| linh.nguyen | Tablet | Session C |
| minh.tran | Laptop | Session D |

If the application only knows a session ID, it can load a specific session, but it has no general way to ask "which sessions does user `linh.nguyen` currently have?". Scanning every key in Redis to inspect user attributes is both expensive and coupled to internal key structures.

Principal-based lookup is useful for features such as:

- Viewing active sign-in sessions for an account.
- Signing out a lost or untrusted device.
- Revoking all sessions when an account is locked or a password is changed.
- Enforcing concurrent session limit policies.
- Helping operations teams investigate sign-in incidents.
- Inspecting a user's sessions when handling security requests.

It is important to distinguish a principal from a session ID:

- **Session ID** is the identifier of a specific session, typically sent in a cookie.
- **Principal name** is the user's identifier after authentication, typically obtained from `Authentication.getName()`.
- **Index** is a secondary structure in the repository that maps a principal name to its corresponding session IDs.

The principal name does not have to be an email address. It should be a stable identifier used by the authentication system. If a username can change, you must decide how to handle the index and existing sessions upon renaming.

## 2. RedisSessionRepository and RedisIndexedSessionRepository

Spring Session provides two common Redis implementations:

| Repository | How Sessions Are Looked Up | Principal Lookup | Purpose |
|---|---|---|---|
| RedisSessionRepository | By session ID | Does not provide a principal-indexed API | Applications that only need to save and load sessions by ID |
| RedisIndexedSessionRepository | By session ID and indexes | Yes, via FindByIndexNameSessionRepository | Applications that need session administration or multi-session lookup by principal |

Both store sessions in Redis and can be used in multi-instance applications. The main difference of the indexed repository is that it maintains additional indexes, with the principal name index being the most important case.

Indexes enable fast lookups by identity, but they also add write and cleanup overhead. Whenever a session is created, its principal is updated, or the session is deleted or expires, the repository must update the corresponding index structures. Therefore, do not choose the indexed repository simply because its name sounds more complete; choose it when the application genuinely needs queries by principal or configured indexes.

### The FindByIndexNameSessionRepository API

The `FindByIndexNameSessionRepository` interface extends `SessionRepository` and adds operations to query by index name and index value. The most commonly used API methods are:

~~~java
Map<String, S> findByIndexNameAndIndexValue(
        String indexName,
        String indexValue
);

Map<String, S> findByPrincipalName(String principalName);
~~~

`findByPrincipalName` is a convenience method that uses the default principal name index. It returns a `Map` where the keys are session IDs and the values are the corresponding `Session` objects.

The default index name constant is provided by:

~~~java
FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME
~~~

Do not build custom Redis commands to read the index sets directly. Use the repository API so Spring Session remains responsible for the storage layout and index consistency.

## 3. Configuring RedisIndexedSessionRepository

With Java configuration, enable the indexed repository using `EnableRedisIndexedHttpSession`:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisIndexedHttpSession;

@Configuration
@EnableRedisIndexedHttpSession(
    maxInactiveIntervalInSeconds = 1800,
    redisNamespace = "acme:shop:prod:spring-session"
)
public class SessionConfiguration {
}
~~~

This configuration requires an appropriate `RedisConnectionFactory` in the application. In Spring Boot, the connection factory is typically auto-configured from Redis connection properties. In a standalone Spring Framework application, you must declare the connection factory and the corresponding Spring Data Redis dependencies.

Do not share the same namespace across independent applications that have separate sessions. All instances of the same application in the same environment must share the same namespace, repository type, and compatible serializers. If one node uses `RedisSessionRepository` while another uses `RedisIndexedSessionRepository` or a different namespace, read/write behavior and indexing can become inconsistent.

If the application already enables `EnableRedisHttpSession`, review the existing configuration before switching to `EnableRedisIndexedHttpSession`. There should only be one primary `HttpSession` management configuration for the same application. Avoid declaring two annotations that register two different repositories or filters for the same Servlet context.

## 4. How PrincipalNameIndexResolver Finds the Principal

`RedisIndexedSessionRepository` needs to know which principal a session belongs to in order to update the index. Spring Session uses `IndexResolver<Session>` to extract index values from a session. `PrincipalNameIndexResolver` is the default resolver for the principal name.

In an application integrated with Spring Security, the resolver can read the principal name from the `SecurityContext` stored in the session. When the user is authenticated and the `SecurityContext` contains an `Authentication`, Spring Session can use `Authentication.getName()` to determine the principal name.

This avoids having to manually put the username into the session in standard Spring Security login flows. However, an important requirement is that the `SecurityContext` is actually persisted in the session and readable by the resolver.

### Setting the Principal for Custom Authentication Mechanisms

If the application does not use Spring Security or does not store `SecurityContext` in a way recognized by the default resolver, the application can set the principal index name attribute directly on the session:

~~~java
import org.springframework.session.FindByIndexNameSessionRepository;

session.setAttribute(
    FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
    principalName
);
~~~

The `principalName` value must come from trusted server-side authentication. Never take a client-submitted username directly and set it as the principal index, as doing so could attach one user's session to another user's index.

If the application has a complex identity model—for example, usernames that may collide across tenants—choose a principal key that is stable and unique within the application scope. You can normalize it into a tenant-scoped identifier such as `tenantId:userId`, as long as the exact same rule is applied when storing and querying.

Avoid using a display email or mutable name as the index key if the system has a more stable internal identifier. Changing the principal name of an existing session must be handled as an index data update.

## 5. Looking Up All Sessions for a Principal

Once the indexed repository is configured and principals are recognized, the application can query a user's sessions:

~~~java
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;

import java.util.Map;

public class UserSessionLookup {

    private final FindByIndexNameSessionRepository<? extends Session> repository;

    public UserSessionLookup(
            FindByIndexNameSessionRepository<? extends Session> repository) {
        this.repository = repository;
    }

    public Map<String, ? extends Session> findSessions(String principalName) {
        return repository.findByPrincipalName(principalName);
    }
}
~~~

Conceptually, the returned `Map` looks like:

~~~text
{
  "session-id-A" -> Session A,
  "session-id-B" -> Session B,
  "session-id-C" -> Session C
}
~~~

Do not return full `Session` objects directly from a REST API. A session may contain authentication attributes, internal state, or data that should not be exposed. Map them into a safe DTO containing only what the UI needs, such as last accessed time, creation time, recorded device metadata, and a display label.

If you want to display device information, the application must store controlled device metadata itself, such as a summarized user agent, a user-assigned device name, or sign-in timestamp. Spring Session does not automatically know whether a session belongs to a laptop or a phone. `User-Agent` is client-supplied data and can be spoofed; use it only for display reference, never as an authentication factor.

### Looking Up by Index Name and Value

When you need to query a specific index, you can call the general-purpose API:

~~~java
Map<String, ? extends Session> sessions =
    repository.findByIndexNameAndIndexValue(
        FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
        principalName
    );
~~~

For the default principal index, `findByPrincipalName` is usually easier to read. The general API is useful when the application has configured additional indexes using an appropriate `IndexResolver`.

## 6. Revoking a Specific Session

Device management features often need to let users sign out a single device. The indexed repository helps locate the principal's sessions and then delete the selected session ID.

Service-layer example:

~~~java
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;
import org.springframework.stereotype.Service;

import java.util.Map;

@Service
public class SessionRevocationService {

    private final FindByIndexNameSessionRepository<? extends Session> sessions;

    public SessionRevocationService(
            FindByIndexNameSessionRepository<? extends Session> sessions) {
        this.sessions = sessions;
    }

    public boolean revoke(String principalName, String sessionId) {
        Map<String, ? extends Session> ownedSessions =
                sessions.findByPrincipalName(principalName);

        if (!ownedSessions.containsKey(sessionId)) {
            return false;
        }

        sessions.deleteById(sessionId);
        return true;
    }
}
~~~

Checking that the session ID appears in the principal's lookup results before deleting prevents one user from submitting a session ID belonging to another account. Still, permission to invoke the service must be enforced at the controller and security layers. For a "sign out another device" feature, `principalName` should come from the current `Authentication` rather than accepting an arbitrary value from the request.

A session ID is a bearer credential. Do not include raw session IDs in logs, metrics, URLs, or error messages. If the UI needs to let the user select a session, consider issuing a separate, time-limited management handle bound to the account instead of exposing the real session ID.

### Revoking All Sessions for a Principal

When an account is locked or the user requests signing out from all devices:

~~~java
public int revokeAll(String principalName) {
    Map<String, ? extends Session> ownedSessions =
            sessions.findByPrincipalName(principalName);

    int count = ownedSessions.size();

    ownedSessions.keySet().forEach(sessions::deleteById);

    return count;
}
~~~

This is a straightforward example. Under concurrent requests, a new session could be created after the lookup completes but before the loop finishes. If the business requirement is strict revocation of every session, combine this with account status checks, an authentication/session version, or security-layer revocation so new requests cannot continue using stale credentials.

A common strategy is to increment a security/session version on the account or flag the account as requiring re-authentication. When a request arrives, the application compares the current state against the state recorded in the session or principal. This covers sessions created concurrently with the revocation operation.

## 7. Limiting Concurrent Sessions

Some systems need to restrict each account to at most N active sign-in sessions. The principal index provides the list of sessions to check the current count:

~~~java
int activeCount = sessions.findByPrincipalName(principalName).size();

if (activeCount >= maxSessions) {
    // Apply policy: reject the new sign-in or revoke an older session.
}
~~~

Do not treat the check-then-create sequence as an atomic operation. Two concurrent login requests might both read `activeCount` as `N - 1` and both create a session, exceeding the limit. If the limit is a mandatory security requirement, use an appropriate synchronization, transaction, or locking mechanism matching your deployment architecture.

Spring Security provides concurrent session control through session management and `SessionRegistry`. When using Spring Session, you can integrate a Spring Session-backed `SessionRegistry` to look up and manage sessions by principal. Be sure to select the integration matching your Spring Security and Spring Session versions and test lifecycle behavior when sessions expire or are deleted.

Do not implement your own session counter stored inside a session to enforce limits; multiple requests and multiple instances can update counters concurrently. The principal index provides lookup data, while atomicity of the limit policy must be solved separately.

## 8. How Indexes Are Updated and Cleaned Up

The principal index is not a static table. It must evolve alongside the session lifecycle.

| Event | Expected Impact on Index |
|---|---|
| New session saved with a principal | Adds the session ID to the principal index |
| Session assigned a different principal | Updates the principal association based on session data |
| Session explicitly deleted | Removes the session ID from the index |
| Session expires | Cleans up the index association when the repository processes expiration lifecycle |
| Session no longer found | Query results may no longer include valid sessions |

`RedisIndexedSessionRepository` uses secondary keys to manage indexes. The application should not manually add or remove elements in those internal keys, because the repository also manages expiration, events, and related structures.

For session expiration, Redis keyspace notifications are an important part of event handling and index cleanup. The Redis environment must allow the required notifications. If managed Redis does not permit applications to run `CONFIG`, administrators must enable notifications according to Spring Session documentation and configure `ConfigureRedisAction` appropriately.

Do not rely on expiration events as a durable business queue. Redis keyspace notifications have Pub/Sub semantics and listeners can drop connections. Checking whether a session is still valid must always rely on the repository. For auditing or mandatory revocation tasks, persist business state using a separate durable mechanism.

## 9. Principal Index and Multiple Instances

In a multi-instance environment, all nodes must use the same Redis endpoint/cluster, namespace, serializer, and repository type. When one instance writes a session, other instances must be able to read both the session and its corresponding index.

Example:

~~~text
web-1 ─┐
web-2 ─┼── RedisIndexedSessionRepository
web-3 ─┘        │
                ├── session data
                └── principal index
~~~

If one node uses the indexed repository while another uses a non-indexed repository, the non-indexed node can still read sessions by ID but will not manage the principal index in the same way. This causes inconsistent lookup and cleanup behavior.

During rolling updates, keep namespace and serializer configurations compatible across versions. If you rename a principal attribute or change the `SecurityContext` structure, verify reading old sessions and updating indexes during the transition period.

If Redis Cluster is used, review the limitations and keyspace notification configuration for your Redis and Spring Session versions. Index and expiration operations can involve multiple keys; do not assume every subscription or event is distributed identically to standalone Redis. Testing against the exact production topology is essential.

## 10. Security When Exposing Session Management Features

Principal-based lookup is a sensitive capability because it can reveal an account's devices and login state. Any session management endpoint needs explicit access controls.

Key principles:

- Obtain the current principal from the authenticated `Authentication`.
- Only allow users to view their own sessions, except for separately authorized administrative endpoints.
- When deleting a session, verify that the session ID belongs to the target principal.
- Never accept an arbitrary `principalName` from the client unless the caller has administrative privileges.
- Never return raw session IDs or authentication attributes from the API.
- Never write cookies or session IDs to logs.
- Enforce tenant and organization boundaries in multi-tenant systems.
- Rate-limit session management endpoints to prevent abuse.

Example controller using only the current principal:

~~~java
@GetMapping("/me/sessions")
public List<SessionSummary> mySessions(Authentication authentication) {
    String principalName = authentication.getName();

    return sessionService.findSummaries(principalName);
}
~~~

`SessionSummary` is an application-defined DTO that should contain only safe fields such as device label, login timestamp, and last accessed time. Never serialize the `Session` object directly.

For administrative endpoints that can look up another user's sessions, require explicit roles or authorities, record audit events without raw session IDs, and verify tenant/ownership scope. An authorization flaw in such an endpoint could allow revoking another account's sessions.

## 11. Testing Principal-Based Lookup

Tests should verify that indexes are created, queried accurately, and updated when sessions are deleted or expire.

| Test Case | How to Execute | Expected Result |
|---|---|---|
| One principal, one session | Sign in and query the principal | Map contains one session |
| One principal, multiple devices | Create multiple sessions for the same principal | Map contains the corresponding sessions |
| Two different principals | Create sessions for two users | Does not return sessions of the other principal |
| Principal from Spring Security | Save `SecurityContext` into the session | `PrincipalNameIndexResolver` recognizes the name properly |
| Custom principal | Set `PRINCIPAL_NAME_INDEX_NAME` | Repository indexes under the provided value |
| Delete a session | Call `deleteById` | Session no longer appears in principal queries after cleanup completes |
| Session expiration | Let the session TTL expire | Session is no longer considered valid; index is cleaned up per repository mechanism |
| Multiple instances | Write on node A, query on node B | Node B sees the same session and index |
| Concurrent requests | Create and delete sessions in parallel | Do not assume query results are an atomic snapshot |
| Principal rename | Change the authentication identifier | Old/new indexes are handled according to migration policy |

You can write integration tests against a real Redis instance or Testcontainers to verify indexing. Unit tests using a mocked repository only verify that a service calls the expected API; they do not prove that Redis indexing, expiration events, or keyspace notifications work.

Example repository API assertion:

~~~java
Map<String, ? extends Session> found =
        repository.findByPrincipalName("linh.nguyen");

assertThat(found).hasSize(2);
~~~

Tests should create sessions through the repository or real login flow, configure the principal index properly, and allow the repository save to complete. For expiration tests, use a short TTL with bounded polling rather than a long fixed sleep. When testing events, configure the required Redis notifications in the test environment.

## 12. Troubleshooting When Principal Lookup Returns No Sessions

If `findByPrincipalName` returns an empty `Map` even though the user is signed in, check in order:

1. Is the application actually using `RedisIndexedSessionRepository`?
2. Do all instances share the same namespace and Redis endpoint?
3. Is `SecurityContext` being saved in `HttpSession`?
4. Can `PrincipalNameIndexResolver` read `Authentication.getName()`?
5. If using custom authentication, has the `PRINCIPAL_NAME_INDEX_NAME` attribute been set?
6. Do the principal name at write time and query time use the same format, casing, and normalization rules?
7. Are Redis keyspace notifications and cleanup configured as required?
8. Is any node using a different serializer, repository type, or namespace?
9. Does the session actually still exist and remain unexpired?
10. Did a logout flow or administrative operation just delete the session?

Do not start by running `KEYS *` or editing index keys directly in Redis. First inspect the repository configuration, error logs, and lookup API. If you need to inspect keys, use `SCAN` with a bounded pattern in an appropriate environment and never expose session IDs.

Metrics worth monitoring include principal lookup count, number of sessions returned, empty lookup count, Redis errors, serialization errors, deleted session count, and query latency. Avoid attaching principal names or session IDs as metric labels due to high cardinality and personally identifiable data concerns.

## 13. When Should You Use RedisIndexedSessionRepository?

| Requirement | Choice |
|---|---|
| Only need to load a session when the session ID is known | `RedisSessionRepository` may be sufficient |
| Need to list sessions by principal | `RedisIndexedSessionRepository` |
| Need to manage signing out one or all devices for a user | `RedisIndexedSessionRepository` with secure management APIs |
| Need concurrent session limits | Indexed repository supports lookup; requires additional synchronization for atomic enforcement |
| Only need simple session storage with no principal queries | Consider the non-indexed Redis repository to avoid index overhead |
| Need durable auditing for security events | Combine the repository with a separate audit/event store |

`RedisIndexedSessionRepository` is the right fit when looking up sessions by principal is a clear application requirement. It enables device management, session revocation, and login monitoring features without scanning Redis keys manually. In return, the application must operate secondary indexes, configure Redis notifications appropriately, and test consistency across multiple instances.

Use a stable principal name derived from a trusted authentication source, enforce authorization on every management operation, and never expose session IDs externally. The index is a lookup tool; it does not replace authentication, authorization, or synchronization mechanisms for policies requiring atomicity.

## References

- [Spring Session — Redis Configuration](https://docs.spring.io/spring-session/reference/configuration/redis.html)
- [RedisIndexedSessionRepository Javadoc](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/data/redis/RedisIndexedSessionRepository.html)
- [FindByIndexNameSessionRepository Javadoc](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/FindByIndexNameSessionRepository.html)
- [PrincipalNameIndexResolver Javadoc](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/PrincipalNameIndexResolver.html)
- [Spring Security — Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
