# FindByIndexNameSessionRepository and Requirements for Principal Indexing

Spring Session stores sessions by session ID, yet many login management features require looking up sessions by user. For example, a system may want to list logged-in devices, limit an account to a single session, or log out other sessions when a user changes their password. To do this, the repository must support lookup by an index such as principal name.

`FindByIndexNameSessionRepository` is a contract extending `SessionRepository`, providing an API to find sessions by index name and index value. With a principal index, an application can find sessions associated with a principal name without knowing the session IDs in advance. However, not every `SessionRepository` supports this capability. Merely adding a Redis/JDBC dependency or storing a username in an arbitrary attribute does not guarantee that principal queries will work; an indexed implementation is required, and principal data must be recognized, saved, and maintained by the repository throughout the session lifecycle.

## 1. From session ID to principal index

A session ID is the identifier of a specific session, typically sent in a cookie. A principal name is the identifier of an authenticated user, such as a username or a stable user code. A single user can have multiple session IDs by logging in across multiple browsers or devices.

The relationship can be visualized as follows:

```mermaid
flowchart TD
    A[Principal: user-42] --> B[Principal index]
    B --> C[Session ID A: laptop]
    B --> D[Session ID B: phone]
    B --> E[Session ID C: tablet]
    C --> F[Session data in Redis/JDBC]
    D --> G[Session data in Redis/JDBC]
    E --> H[Session data in Redis/JDBC]
```

When only the session ID is known, the repository can load a session using `findById(id)`. When only the principal name is known, the application needs an index mapping the principal to the corresponding set of session IDs. `FindByIndexNameSessionRepository` provides the abstraction to query this index.

For example, `user-42` logs in on a laptop and a phone. The repository stores two separate sessions, yet both are associated with the same principal. A "log out other devices" operation can query `user-42`'s sessions, keep the current session's ID, and delete the rest.

The principal index does not turn a session into a user record. It is a secondary index for looking up sessions. The source of truth for accounts, lock status, permissions, and identity still belongs to the user management system or authentication provider.

## 2. The FindByIndexNameSessionRepository contract

`FindByIndexNameSessionRepository<S extends Session>` extends `SessionRepository<S>`. In addition to creating, saving, finding by ID, and deleting sessions, this contract provides the method:

```java
Map<String, S> findByIndexNameAndIndexValue(
        String indexName,
        String indexValue);
```

The method takes an index name and a search value, then returns a map of matching sessions. The map key is the session ID; the value is the session object. For the principal index, Spring Session provides the constant `FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME` and the convenience method `findByPrincipalName(principalName)` in versions that include this API.

Query example:

```java
Map<String, Session> sessions =
        sessionRepository.findByPrincipalName(principalName);

for (Map.Entry<String, Session> entry : sessions.entrySet()) {
    String sessionId = entry.getKey();
    Session session = entry.getValue();
    // Only extract metadata needed for administrative features.
}
```

The exact generic type depends on the injected implementation. The example above illustrates usage with a repository having a compatible session type. In a real service, depend on the indexed interface rather than casting to `RedisIndexedSessionRepository` or `JdbcIndexedSessionRepository`, so that the backend can be swapped without changing business logic.

Example service using the abstraction:

```java
@Service
class AccountSessionQueryService {

    private final FindByIndexNameSessionRepository<? extends Session> repository;

    AccountSessionQueryService(
            FindByIndexNameSessionRepository<? extends Session> repository) {
        this.repository = repository;
    }

    Map<String, ? extends Session> findSessions(String principalName) {
        return repository.findByPrincipalName(principalName);
    }
}
```

`findByIndexNameAndIndexValue` is an API for looking up by a specific index. Do not guess internal index names or Redis keys. For principals, use the API constant to avoid hardcoded string dependencies. If a custom index is needed, verify that the implementation and resolver support that index.

## 3. Not every SessionRepository has a principal index

`SessionRepository` only guarantees basic session lifecycle operations. It does not guarantee the ability to find sessions by principal. To call the index API, the actual repository bean must implement `FindByIndexNameSessionRepository`.

Some common Spring Session implementations:

| Repository | Principal lookup capability |
| --- | --- |
| `RedisIndexedSessionRepository` | Has principal index and `FindByIndexNameSessionRepository` API |
| `JdbcIndexedSessionRepository` | Supports indexing, typically storing principal name in the `PRINCIPAL_NAME` column |
| Basic `RedisSessionRepository` | Does not provide a principal index like the indexed implementation |
| Basic `MapSessionRepository` | Serves only ID-based session storage; does not provide a principal index by default |

Implementation names and how Spring Boot auto-configures them may vary by version. Do not conclude the repository type solely from build file dependencies. Inspect the `SessionRepository` bean being created and verify whether it implements `FindByIndexNameSessionRepository`.

If a service injects `FindByIndexNameSessionRepository` while the context only has a non-indexed repository, the application may fail to start due to a missing matching bean. If it injects `SessionRepository` and casts at runtime, errors may surface late during execution. Use the right interface in the constructor to explicitly declare the required capability.

With Spring Boot, check auto-configuration settings and the annotation enabling Spring Session. If declaring repositories or `@Enable...` manually, avoid creating multiple repositories managing the same session type. An indexed repository and a non-indexed repository coexisting do not automatically share data or indexes.

## 4. Requirements for the repository to recognize the principal

Having an indexed repository is not enough. The repository must also know the principal name of each session to record it in the index. Spring Session uses the `IndexResolver` mechanism to determine index values from a session.

With session-based Spring Security integration, the principal can typically be resolved from the `SecurityContext` stored in the session. `PrincipalNameIndexResolver` is the default resolver used in common indexed configurations; it can locate the principal from the security context and session attributes according to Spring Session conventions.

A standard flow:

1. The user submits credentials.
2. Spring Security authenticates and creates an `Authentication`.
3. `SecurityContext` is saved into `HttpSession` via `SecurityContextRepository`.
4. Spring Session saves the session and the resolver determines the principal name.
5. The repository updates the principal index to map the principal to the session ID.
6. Subsequent management requests call `findByPrincipalName(...)` to find the user's sessions.

If `SecurityContext` is not saved into the session, the resolver has no data to determine the principal via the default mechanism. This can happen in stateless applications, custom authentication flows that do not persist context, or security repository configurations that do not use sessions.

It is not sufficient merely for `SecurityContextHolder` to hold authentication in the current thread. In modern Spring Security, setting the context in `SecurityContextHolder` during a request does not necessarily automatically save it into the session for subsequent requests. A custom authentication filter or login flow must save the context via `SecurityContextRepository` in a manner appropriate for the version in use.

## 5. Explicitly setting the principal name for custom authentication

If the application does not use a standard `SecurityContext` or the default resolver cannot infer the principal, the principal index value can be stored per the Spring Session contract. The constant `PRINCIPAL_NAME_INDEX_NAME` is used as the attribute name reserved for the principal index.

Example:

```java
import org.springframework.session.FindByIndexNameSessionRepository;

void associatePrincipal(HttpSession session, String principalName) {
    session.setAttribute(
            FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
            principalName);
}
```

This snippet illustrates Servlet `HttpSession`. Use it only when the application has custom authentication and needs to supply the principal name to the resolver. With standard Spring Security integration, prefer letting the resolver read a properly saved `SecurityContext`, avoiding maintaining two principal sources that could drift out of sync.

The value must be a stable identifier, not a freely changeable display name. If a user changes their username, changes normalization rules, or switches tenants, the index may retain stale values if the application does not update existing sessions. Clearly define the principal name normalization rule and apply it consistently across login, index writing, and querying.

Do not arbitrarily store an `Authentication` object under the index key; the index value must be the principal name expected by the resolver/repository. If a custom index is required, implement an appropriate `IndexResolver` and check the implementation's API instead of reusing the principal index for other data.

## 6. Principal names must be consistent and unambiguous

The principal name is a query key, so it needs a stable rule across requests and instances. Values such as display names, mutable emails, or usernames that are not unique across tenants can cause lookup failures if used without normalization.

Principles to apply:

- Use the exact same principal format when writing the index and when querying.
- Prefer an identifier that is unique and stable across the system, such as an immutable user ID or normalized username.
- If multiple tenants can share the same username, include the tenant in the identifier or use a unique principal name per the identity provider design.
- Do not change letter casing on one side while keeping it unchanged on the other.
- Do not use display names or freely editable user data as an index key.
- Avoid putting sensitive information into logs or API responses merely because it is the principal name.

For example, if `Authentication.getName()` returns `mai.tran`, every instance must use exact `mai.tran` to look up the principal index. If a custom resolver stores `tenant-7:user-42`, the querying service must also use that exact value. Avoid one place querying by email, another storing username, and a third storing user ID.

In systems with multiple identity providers, determine whether two identically named accounts from two different issuers should be considered the same principal. If not, the principal key must include a namespace/issuer or a unique internal identifier. This directly affects concurrent session control: two different users must never be grouped into the same index due to a name collision.

## 7. Cases where the principal index is not created or updated

Several situations cause principal queries to return an empty map even though the session ID still exists:

**Non-indexed repository.** The actual bean only implements `SessionRepository`; there is no index API. Choose a suitable indexed implementation or revise the business requirement.

**SecurityContext is not saved to the session.** The application uses stateless security or a custom login flow that only sets authentication in the current context. Configure `SecurityContextRepository` and save the context properly if you want to use a security-context-based principal index.

**Custom principal is not understood by the resolver.** The principal object has a custom type or naming scheme different from the default resolver. Configure an `IndexResolver` or explicitly store the principal index attribute.

**Session has not been saved.** The request was authenticated, but the session was not committed/saved or the response failed before completion. Check lifecycle, repository exceptions, and filter order.

**Session was created before the principal was present.** An anonymous session does not yet have a principal index. After login, ensure the SecurityContext or principal attribute is written and the repository updates the index per its lifecycle.

**Inconsistent principal names.** The written value differs from the queried value due to casing, tenant, prefix, or normalization differences.

**Stale index or non-working cleanup events.** The session was deleted/expired, yet the index still holds old references; conversely, an index update failure can cause missing sessions. Check events/listeners, the repository, and data state per the supported mechanism.

**Wrong key or index name.** Do not use an arbitrary attribute name instead of `PRINCIPAL_NAME_INDEX_NAME` if the resolver is not configured to read it.

## 8. RedisIndexedSessionRepository and the principal index

`RedisIndexedSessionRepository` stores sessions in Redis and maintains index structures to find sessions by principal. The repository needs an `IndexResolver` to extract the principal value from the session. Common configurations use `PrincipalNameIndexResolver` to retrieve information from `SecurityContext` or the principal index attribute.

When a principal is recognized, the repository updates the corresponding index upon saving the session. When the session ID changes or the session is deleted/expired, the repository must adjust the index so no invalid references remain. Some cleanup steps depend on Redis keyspace notifications; if notifications are not enabled or listeners do not receive events on the relevant node, stale indexes may persist.

With Redis Cluster, verify that listeners receive events from all primaries according to the topology and Spring Session/Redis client version. Do not assume a subscription to one node receives all keyspace notifications for the cluster. If index cleanup is missed, query results may contain stale IDs or index counts may grow over time.

Do not read/write internal index key structures directly using Redis commands in business code. Use `findByPrincipalName`, repository APIs, and supported cleanup mechanisms. Key names, serialization, and index structures may change across versions.

## 9. JdbcIndexedSessionRepository and the principal index

`JdbcIndexedSessionRepository` stores session metadata and attributes in JDBC tables. The standard schema includes a `PRINCIPAL_NAME` column in the session table to serve principal-based queries. The repository can use a database index on this column to locate related sessions.

The logical condition remains the same: the repository must receive the principal name when saving the session. If `SecurityContext` is not saved or the resolver cannot determine the principal, the `PRINCIPAL_NAME` column may be empty and principal queries will not find the session.

When customizing JDBC tables or schemas, preserve the principal column and required indexes per the schema script for your exact version. Do not drop the `PRINCIPAL_NAME` column just because the application currently does not read it in controllers; it is data the repository uses for indexed lookups. If renaming tables, ensure both migrations and the repository point to the renamed structure.

## 10. Integrating Spring Security to manage multiple sessions

Spring Security can use `SessionRegistry` to manage login sessions. For single-instance applications, an in-memory registry may suffice in some cases. In multi-instance systems using Spring Session, the registry must rely on a shared repository so every node sees the same sessions.

`SpringSessionBackedSessionRegistry` is an adapter connecting Spring Security's `SessionRegistry` to `FindByIndexNameSessionRepository`. Configuration example:

```java
@Bean
SpringSessionBackedSessionRegistry<? extends Session> sessionRegistry(
        FindByIndexNameSessionRepository<? extends Session> repository) {
    return new SpringSessionBackedSessionRegistry<>(repository);
}
```

Then configure concurrent session control in Servlet Spring Security:

```java
@Bean
SecurityFilterChain securityFilterChain(
        HttpSecurity http,
        SpringSessionBackedSessionRegistry<? extends Session> sessionRegistry)
        throws Exception {

    http
        .authorizeHttpRequests(authorize -> authorize
            .anyRequest().authenticated()
        )
        .formLogin(Customizer.withDefaults())
        .sessionManagement(session -> session
            .maximumSessions(2)
            .sessionRegistry(sessionRegistry)
        );

    return http.build();
}
```

The example limits each principal to a maximum of two sessions. Specific configuration APIs may vary by Spring Security version. Ensure the actual repository bean implements `FindByIndexNameSessionRepository`, the principal index is created, and `SessionRepositoryFilter` runs before the security filter chain.

`SpringSessionBackedSessionRegistry` enables instances to query sessions through a shared repository, rather than each JVM knowing only the sessions it created. However, do not assume every registry operation can list all principals in the system; the index contract primarily looks up by a known index value. Check the methods supported by your version of Spring Security/Spring Session.

## 11. Limits and consistency of concurrent login control

The principal index is the foundation for finding existing sessions, yet checking session count and creating a new session may involve multiple steps. Two concurrent login requests on two instances may both read a session count below the limit and both create a session. If the repository or concurrency control mechanism does not have an atomic operation spanning the entire workflow, the limit can be exceeded during a race condition.

Therefore:

- Test two concurrent logins for the same principal across two instances.
- Define the behavior when reaching the limit: reject the new login or allow the new login and expire the old session.
- Check session fixation and the exact point at which the session ID is registered in the principal index.
- Do not use the principal index as a distributed lock or transaction manager.
- If a strict limit is required under contention, add appropriate coordination/atomic control at the business or datastore layer.

`maximumSessions(2)` describes the Spring Security policy, while actual semantics also depend on version, strategy, event lifecycle, and repository. Do not substitute a sequential login test for concurrency race testing.

## 12. Stateless authentication does not automatically have a principal session index

Applications using JWT or bearer tokens under a stateless policy may not create an `HttpSession` and do not store `SecurityContext` in a session. In that case, `FindByIndexNameSessionRepository` has no sessions to find by principal. A token containing a username or subject does not automatically create a principal index in Spring Session.

If business logic needs to list and revoke token-based sessions/devices, a dedicated token/session store or active use of session-based authentication is required. Token identifiers or device session records can be stored in a dedicated repository, but they should not be confused with Spring Session's principal index.

A hybrid system may use sessions for the web UI and JWT for APIs. In that case, clearly define which authentication type the multiple-login management feature applies to. Do not assume logging out an `HttpSession` will automatically revoke all independent access tokens.

## 13. Security when querying sessions by principal

A principal's session list is sensitive security data. A "view logged-in devices" endpoint should only let users view sessions belonging to themselves. A "log out other session" endpoint must verify ownership rather than accepting an arbitrary principal name from the request and returning corresponding session data.

Principles:

- Obtain the current principal from `SecurityContext`; do not trust client-supplied usernames.
- Verify administrative permissions before querying another user's sessions.
- Return only necessary metadata such as creation time, last access time, and application-managed device labels.
- Do not return full session IDs, cookies, `SecurityContext`, or internal attributes to the client.
- When revoking a session, use the repository API or appropriate logout mechanism; do not modify Redis index keys directly.
- Audit who revoked which session using safe correlation/records, avoiding logging bearer session IDs.

A session ID is a bearer credential. If an endpoint returns the ID to the user, anyone obtaining that ID may be able to hijack the session. For displaying device lists, generate a separate display identifier that cannot be used in place of the session ID.

## 14. Testing requirements for principal indexing

Tests must verify both index writing and querying. A session can be saved successfully yet lack a principal index; testing only `findById` will not catch this bug.

| Scenario | What to verify |
| --- | --- |
| Login with session-based Spring Security | SecurityContext is saved and principal index appears |
| Custom authentication | Principal index attribute or custom resolver supplies the right principal name |
| Query with `findByPrincipalName` | Returns the session IDs of the logged-in principal |
| Query wrong principal | Does not return sessions of another user |
| Session ID changes after login | Index points to the current ID per repository lifecycle |
| Log out one session | Session is deleted and index is updated |
| Session expires | Index does not retain stale references indefinitely |
| Two instances sharing repository | Both nodes see the same sessions for the principal |
| Two concurrent logins | Session limit policy exhibits defined behavior |
| Stateless JWT request | No session index expected if no session is created/saved |

Sequential integration test example:

1. Send a login request through the application and obtain the session cookie.
2. Determine the principal name from the authenticated authentication.
3. Call `findByPrincipalName(principalName)` from the repository.
4. Verify the newly created session ID appears in the result.
5. Send a request to another instance with the same cookie and verify the session is restored.
6. Log out or invalidate the session, then verify the index query no longer returns a valid session.

Use real Redis/JDBC or Testcontainers to test indexing. A mocked repository only proves the service calls the right method; it does not prove that the resolver, schema, Redis notifications, or index implementation are working.

## 15. Common errors and diagnosis

**Cannot inject `FindByIndexNameSessionRepository`.** The current repository bean may not support indexing, or the Spring Session configuration did not create an indexed implementation. Check the actual bean type and select the repository matching your backend.

**Session exists by ID but cannot be found by principal.** Check whether `SecurityContext` is saved in the session, whether the resolver extracts the principal, whether custom login flows save the context, and whether the session was saved.

**Principal index contains a value different from the logged-in username.** Compare `Authentication.getName()`, custom resolvers, and normalization logic. Check tenant/issuer, casing, and prefixes.

**Concurrent session control only works on one node.** You may be using an in-memory `SessionRegistry` instead of `SpringSessionBackedSessionRegistry`, or the repository/index is not shared. Check registry and repository configuration.

**Session is deleted but index still holds the ID.** For Redis, check keyspace notifications and listeners on the actual topology; for JDBC, check repository cleanup, schema, and transactions. Verify `findById` before concluding the index is stale.

**Custom authentication only stores context in the thread.** Check `SecurityContextRepository.saveContext(...)` or the corresponding persistence mechanism. Having context present during the request does not automatically guarantee persistence across subsequent requests.

**JWT login has an empty principal index.** This is expected if stateless authentication does not create a Web/HttpSession. A dedicated token/device management store is needed if querying token sessions is required.

## 16. Implementation workflow

1. Determine whether the business logic truly needs to find sessions by principal or only needs lookup by ID.
2. Choose a repository implementing `FindByIndexNameSessionRepository`, such as the indexed implementation of Redis or JDBC.
3. Verify the actual repository bean and configured principal resolver.
4. For session-based Spring Security, ensure `SecurityContext` is saved in the session; for custom auth, store the principal index attribute or configure an appropriate resolver.
5. Normalize principal names and ensure uniqueness within tenant/issuer scope.
6. If managing concurrent logins, use `SpringSessionBackedSessionRegistry` and configure an appropriate session policy.
7. Test login, ID rotation, logout, timeout, multiple instances, and two concurrent logins.
8. Monitor index lifecycle and event cleanup; do not mutate internal index structures from business code.
9. Protect session management endpoints and avoid exposing session IDs.

`FindByIndexNameSessionRepository` only provides principal lookups when the repository genuinely supports indexing and can determine the principal name from the session. With Spring Security, this typically requires `SecurityContext` to be saved properly; with custom authentication, an explicit resolver or principal index attribute is required. When the repository, principal identity, and index lifecycle are configured consistently, applications can manage multiple login sessions across multiple instances without scanning the entire session store or relying on a single node's local memory.
