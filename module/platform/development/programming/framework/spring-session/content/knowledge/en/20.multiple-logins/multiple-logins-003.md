# SpringSessionBackedSessionRegistry and Cluster Session Control

When an account logs in across multiple devices or browsers, the application may need to limit the number of active sessions, reject new logins, or terminate older sessions. Spring Security provides concurrent session control via `SessionRegistry` and the `maximumSessions` configuration. When the application uses Spring Session with Redis or JDBC, the registry must be able to read sessions from the shared store so that every instance makes decisions based on the same data.

`SpringSessionBackedSessionRegistry` is the `SessionRegistry` implementation that connects Spring Security with Spring Session's `FindByIndexNameSessionRepository`. It looks up sessions by principal from the repository, making it suitable for multi-instance environments. The critical requirement is that the repository must support principal indexing and the principal data in the session must be identified consistently.

## 1. The multiple login sessions problem

A user can log in on a laptop, phone, and different browsers. Each login typically creates a separate HTTP session with its own session ID. Without a limiting policy, the same account can maintain multiple sessions simultaneously.

Common requirements:

- Allow logging in across multiple devices without limits.
- Allow only a single active session per account.
- Limit to a maximum of two or three sessions.
- When the limit is reached, reject new logins.
- Or allow the new login and terminate the oldest session.
- Allow administrators to revoke sessions by account.
- Ensure the policy remains accurate when requests are routed across multiple instances.

A session limit is a policy tied to an authenticated principal, not a limit on the number of cookies in a single browser. One user can have multiple session IDs, and those sessions can reside on different nodes.

## 2. Spring Security's SessionRegistry

`SessionRegistry` is the abstraction used by Spring Security to track authenticated sessions. Some key operations:

| Method | Purpose |
|---|---|
| `getAllSessions(principal, includeExpiredSessions)` | Retrieve registered sessions for a principal |
| `getSessionInformation(sessionId)` | Look up information for a single session |
| `registerNewSession(sessionId, principal)` | Register a new session after authentication |
| `removeSessionInformation(sessionId)` | Remove session information from the registry |
| `getAllPrincipals()` | List principals currently tracked by the registry |

In the default configuration without Spring Session, Spring Security typically uses `SessionRegistryImpl`. This implementation keeps data in a single JVM's memory. It needs to receive session destruction events to purge stale entries; Servlet applications typically register `HttpSessionEventPublisher` to forward Servlet lifecycle events to the Spring ApplicationContext.

In a multi-instance environment, each node's in-memory registry does not share data. Node A might know a user is logged in, while node B does not. Consequently, two nodes may both allow logins exceeding the limit.

## 3. What does SpringSessionBackedSessionRegistry solve?

`SpringSessionBackedSessionRegistry` implements `SessionRegistry` by querying `FindByIndexNameSessionRepository`. Session data and the principal index are stored in the shared Spring Session store rather than existing only in a single instance's memory.

High-level workflow:

```mermaid
sequenceDiagram
    participant A as App instance A
    participant B as App instance B
    participant S as Spring Security
    participant R as SpringSessionBackedSessionRegistry
    participant P as Shared SessionRepository
    A->>S: User logs in
    S->>R: Look up sessions by principal
    R->>P: findByPrincipalName(name)
    P-->>R: Existing sessions
    R-->>S: Session list
    S->>S: Apply maximumSessions
    S->>P: Save new session / mark old session expired
    B->>P: Request carrying old session ID
    P-->>B: Session has expired state
    B->>S: ConcurrentSessionFilter checks
    S-->>B: Terminate old session
```

Because instances access the same repository, the node handling a login can see sessions created on other nodes. This is the core difference compared to a registry that only holds local data.

This registry does not create a new session store. It uses the exact repository that Spring Session is using, so the Redis namespace, JDBC database/schema, and principal index configuration must be consistent across instances.

## 4. Requirement: the repository must support principal indexing

`SpringSessionBackedSessionRegistry` requires a `FindByIndexNameSessionRepository`. This interface extends session storage capabilities by allowing sessions to be found by index name and index value.

The key method is:

```java
Map<String, ? extends Session> sessions =
        sessionRepository.findByPrincipalName("user-42");
```

The standard principal index name is provided by:

```java
FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME
```

Common indexed repositories include:

| Repository | Principal index |
|---|---|
| `RedisIndexedSessionRepository` | Yes |
| `JdbcIndexedSessionRepository` | Yes |
| `MongoIndexedSessionRepository` | Yes, depending on module and version |
| `MapSessionRepository` | Does not provide a principal index by itself |
| Non-indexed `RedisSessionRepository` | No |

Not every repository satisfies the required contract. An application can still save and read sessions by ID with a basic repository, but it cannot use it directly for `SpringSessionBackedSessionRegistry` if it does not implement `FindByIndexNameSessionRepository`.

With Redis, an indexed repository must be selected. Starting from Spring Session 3.5, explicit configuration uses `@EnableRedisIndexedHttpSession` to select the indexed implementation; `@EnableRedisHttpSession` selects the basic Redis repository. In older versions, annotation semantics may differ, so check dependency versions before upgrading. With JDBC, use `JdbcIndexedSessionRepository` configured via Spring Session JDBC.

## 5. Configuring SpringSessionBackedSessionRegistry

In Java configuration, create the registry bean from the indexed repository:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.core.session.SessionRegistry;
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.Session;
import org.springframework.session.security.SpringSessionBackedSessionRegistry;

@Configuration(proxyBeanMethods = false)
public class SessionRegistryConfiguration {

    @Bean
    SessionRegistry sessionRegistry(
            FindByIndexNameSessionRepository<? extends Session> sessionRepository) {
        return new SpringSessionBackedSessionRegistry<>(sessionRepository);
    }
}
```

This bean does not enable session storage or create the principal index by itself. The application must configure a Spring Session indexed repository beforehand. If the context only has a non-indexed repository, injection will fail or no matching bean will be found.

You can declare a more specific return type if the application needs to access implementation-specific APIs. In most Spring Security configurations, the `SessionRegistry` type is sufficient since `SessionManagementConfigurer` only requires the abstraction.

Do not create an additional `SessionRegistryImpl` alongside it and pass that implementation to `maximumSessions`. If Spring Security uses a local registry while sessions reside in Redis/JDBC, session control remains isolated per JVM.

## 6. Combining with maximumSessions in SecurityFilterChain

Once the registry bean is available, pass it into the session management configuration:

```java
@Bean
SecurityFilterChain securityFilterChain(
        HttpSecurity http,
        SessionRegistry sessionRegistry) throws Exception {

    http
        .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/login").permitAll()
                .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults())
        .sessionManagement(session -> session
                .maximumSessions(1)
                .maxSessionsPreventsLogin(false)
                .sessionRegistry(sessionRegistry));

    return http.build();
}
```

`maximumSessions(1)` limits each principal to at most one active session according to the registry. You can change this to `maximumSessions(2)` or a value matching your product policy.

This configuration applies to authentication flows managed by Spring Security within that `SecurityFilterChain`. If the application has multiple chains or multiple login mechanisms, ensure all relevant chains use the intended registry and policy.

Do not just configure `maximumSessions` while neglecting the repository. If the registry cannot find the principal's sessions, Spring Security may conclude the user has not reached the limit even while other sessions remain active on other nodes.

## 7. Two policies when the limit is reached

`maxSessionsPreventsLogin` determines the behavior when the user has reached the maximum number of sessions:

| Configuration | Behavior | Experience |
|---|---|---|
| `maxSessionsPreventsLogin(true)` | Rejects the new login | Current session continues working |
| `maxSessionsPreventsLogin(false)` | Allows the new login and marks the old session for termination | Old session is terminated when its next request is checked |

Example rejecting a new login:

```java
.sessionManagement(session -> session
        .maximumSessions(1)
        .maxSessionsPreventsLogin(true)
        .sessionRegistry(sessionRegistry))
```

Example allowing a new session to replace an old session:

```java
.sessionManagement(session -> session
        .maximumSessions(1)
        .maxSessionsPreventsLogin(false)
        .sessionRegistry(sessionRegistry))
```

When allowing a new login, Spring Security typically picks older sessions by last request timestamp to mark as expired until within the limit. `ConcurrentSessionFilter` checks session information on subsequent requests; when it sees the session has expired, the filter invokes logout handlers to terminate the session.

Because terminating the old session typically happens when the next request passes through the filter, this behavior should not be interpreted as the server immediately closing all connections or wiping all data on the old device at the exact moment of the new login.

## 8. How the principal is indexed

The registry looks up sessions by principal name. When Spring Security stores `SecurityContext` in `HttpSession`, Spring Session needs to determine the principal name to write into the index.

Spring Session provides `PrincipalNameIndexResolver` to inspect the session and extract the username from the security context. In standard configurations, the resolver can recognize the `Authentication` stored in the `SPRING_SECURITY_CONTEXT` attribute.

For lookup to work accurately:
- The user must log in via an authentication mechanism that persists the context into the session.
- The principal must have a stable name across requests.
- The session repository must index the principal.
- All instances must use the same principal name mapping.
- Custom principals or custom authentication must be tested with the active resolver.

If the application stores the principal using a custom mechanism or does not save `SecurityContext` into the session, the index may not be created. The registry then fails to find sessions even though the session ID still exists in Redis or JDBC.

Do not use an email in lowercase in one place and mixed case in another as the principal key if the resolver and application do not normalize identically. Choose a stable, unique identifier—such as an internal username or string user ID—and use it consistently.

## 9. Custom principals and index resolvers

An application may use a custom principal instead of `UserDetails`. In that case, verify that Spring Session can extract the right principal name from `Authentication` or configure an appropriate resolver.

Principal example:

```java
public record ApplicationPrincipal(
        String userId,
        String username
) implements UserDetails {
    // UserDetails methods implemented according to the application.
}
```

`Authentication.getName()` should return the identifier the application wants to use as the principal index. If `getName()` returns a different value than the value passed to `SessionRegistry.getAllSessions(principal, ...)`, lookups may fail to match.

With custom models, inspect index data via repository APIs or integration tests. If a custom `IndexResolver` is needed, configure the resolver via the repository's extension point and ensure every instance uses the same implementation. Do not edit internal Redis/JDBC keys directly to force index matches; the storage layout is an implementation detail.

## 10. How SpringSessionBackedSessionRegistry works with SessionInformation

`SessionRegistry` returns `SessionInformation` so Spring Security knows the session ID, principal, last access time, and expiration status.

With the Spring Session-backed registry:
- Session details are retrieved from the shared repository.
- The session's expired status can be persisted as a session attribute so other instances can see it.
- When `expireNow()` is called, the registry-backed session information writes the expired status into the session repository.
- `ConcurrentSessionFilter` reads the status when a request carrying that session is processed.

The key point is that expiration status must be shared through the repository, not merely flagged in node A's memory. If an old session is marked expired on node A, node B must also see that status when the next request arrives at B.

The session repository still applies its own timeout and expiration. The status flagged by concurrency control does not replace the session's TTL; it is a signal to end the session early per the session count policy.

## 11. Limitations of a repository-backed SessionRegistry

`SpringSessionBackedSessionRegistry` is optimized for looking up sessions by principal, not as a global directory of every account.

Several limitations to be aware of:

- `getAllPrincipals()` cannot provide a list of all principals if the repository lacks an API to list every principal. Do not use this registry as the data source for reporting all currently logged-in users.
- `registerNewSession` and `removeSessionInformation` do not have the same local-map management role as `SessionRegistryImpl`; the repository is the primary session data source.
- Principal-based lookups depend on properly written indexes.
- Expired or deleted sessions may no longer appear in queries.
- Physical cleanup lag does not mean an expired session remains valid.
- Do not use `SessionRegistry` as a long-term login history auditing system.

If an admin screen listing all logged-in accounts is needed, build separate reporting or audit data with an appropriate query model. Do not attempt to scan the entire session store via internal key structures as a substitute for the principal index API.

## 12. Is HttpSessionEventPublisher still needed?

With local `SessionRegistryImpl`, `HttpSessionEventPublisher` is commonly used to notify about destroyed sessions so entries can be removed from the in-memory registry.

With `SpringSessionBackedSessionRegistry`, the Spring Session repository is the session data source and the registry queries it directly. It does not need to rely on `SessionRegistryImpl` and a publisher mechanism to synchronize a local map.

This does not mean the application no longer needs session events. Other listeners may still need `SessionDestroyedEvent` or corresponding events to close WebSockets, write audit logs, or release resources. Distinguish the application's lifecycle event needs from `SessionRegistry` state synchronization needs.

Do not register multiple management mechanisms for the same session simply because an old example used `HttpSessionEventPublisher`. Choose the registry that matches your repository and running Spring Security/Spring Session versions.

## 13. Cluster-wide session control across multiple instances

For cluster-wide session control, all nodes must share the same session data and the same policy:

```mermaid
flowchart TB
    LB["Load balancer"] --> A["App A<br/>SecurityFilterChain"]
    LB --> B["App B<br/>SecurityFilterChain"]
    A --> RA["SpringSessionBackedSessionRegistry"]
    B --> RB["SpringSessionBackedSessionRegistry"]
    RA --> R[("Redis Indexed / JDBC Indexed<br/>shared repository")]
    RB --> R
    R --> IDX["Principal index"]
    R --> SES["Session data + expired state"]
```

Operational requirements:

1. Every instance uses the same Redis namespace or JDBC schema/table.
2. Every instance uses the same repository type with principal indexing.
3. Same cookie name, path, domain, and session ID resolution strategy.
4. Same `maximumSessions` and `maxSessionsPreventsLogin` configuration.
5. Same method for determining the principal name.
6. Same compatible versions of Spring Session and Spring Security.
7. Same serializer or conversion configuration to read sessions.
8. Do not let one node use local `SessionRegistryImpl` while another uses the repository-backed registry.

If nodes A and B share a session store, yet one node uses an indexed repository while the other uses a basic repository or a different namespace, concurrency decisions can become inconsistent.

## 14. Limitations when multiple logins occur concurrently

`SpringSessionBackedSessionRegistry` lets nodes view shared sessions, but checking the limit and creating a session is not inherently a cluster-wide atomic admission-control transaction.

For example, with a limit of one session:
1. Login request A on node A queries and sees no existing session.
2. Simultaneously, login request B on node B also queries and sees no existing session.
3. Both requests may pass the check before the other session is written and its index updated.
4. Two sessions may coexist temporarily or exceed the limit under contention.

This is a race condition between reading the session count and creating/marking the session. Do not treat `maximumSessions(1)` as a distributed lock or an absolute linearizability guarantee under all concurrent loads.

If the business requirement demands a strict limit, add per-principal synchronization mechanisms, such as:
- A distributed lock with TTL and safe release handling.
- An admission-control table with a unique constraint or appropriate transaction.
- A centralized login service that serializes decisions per principal.
- An atomic update mechanism suited to the datastore.

Additional mechanisms must handle crashes, lock expiry, retries, and duplicate login requests. Do not hold a distributed lock for the entire duration of a request if only the session-creation decision needs protection.

## 15. Combining with session limits and device logout

Some applications need to provide a "log out of other devices" feature. With a principal index, the application can retrieve the user's sessions and invalidate those other than the current session.

High-level example:

```java
Map<String, ? extends Session> sessions =
        sessionRepository.findByPrincipalName(principalName);

sessions.values().stream()
        .filter(session -> !session.getId().equals(currentSessionId))
        .forEach(session -> sessionRepository.deleteById(session.getId()));
```

This snippet only illustrates the idea and needs generic types adjusted for the concrete repository. In a real application, check caller permissions, avoid accidentally deleting the current session, and handle sessions changing concurrently during the query.

If you want to use Spring Security's policy of marking old sessions expired, let the concurrency strategy and registry handle it rather than manually deleting internal keys. For "log out all devices", delete the sessions found via the principal index; clients on those devices will no longer be able to restore the session on subsequent requests.

Do not return the full session ID to the admin UI unless necessary. You can display device labels, access timestamps, and other safe metadata, while masking or keeping IDs internal.

## 16. Configuration by Redis or JDBC repository

### Indexed Redis

Redis must use `RedisIndexedSessionRepository` and enable principal index structures. With Spring Session 3.5 and later, explicit configuration typically uses:

```java
@EnableRedisIndexedHttpSession
```

Older lines may use a different annotation with indexed semantics; verify the version. If using Boot auto-configuration, select the indexed repository type via the property supported by your Boot version.

Redis keyspace notifications must be configured if the application also relies on expiration/deletion events. The principal index and session data must share the same namespace across instances.

### Indexed JDBC

`JdbcIndexedSessionRepository` supports principal lookups and stores sessions in Spring Session JDBC tables. Deploy the version-matched schema, appropriate indexes, and cleanup task. All instances must use the same database/schema/table names.

### Unsuitable options

Repositories that only look up sessions by ID, such as non-indexed Redis repositories or basic Map repositories, do not directly meet the principal lookup requirement. This cannot be fixed merely by creating a `SpringSessionBackedSessionRegistry` bean if the repository does not implement the required interface.

## 17. Testing session limits in a single instance

A test suite should verify both policies.

**Rejecting new login case:**
1. Log in as user A the first time.
2. Keep the first cookie/session.
3. Log in as the same user from a second client.
4. Verify the new login is rejected per `maxSessionsPreventsLogin(true)`.
5. Send a request using the first session and verify it remains authenticated.

**New session replacing old session case:**
1. Log in as user A the first time.
2. Log in as user A from a second client.
3. Verify the second login succeeds.
4. Send a subsequent request using the old session's cookie.
5. Verify `ConcurrentSessionFilter` detects the session has expired and performs logout.
6. Verify the new session continues working.

Do not only check the HTTP status at the login endpoint. Verify the old session's state on the subsequent request and inspect the repository to confirm the session was marked or deleted per the policy.

## 18. Testing multiple instances and the principal index

To prove the registry works in a cluster:
- Start two independent application contexts or two instances.
- Configure the same Redis indexed repository or JDBC database.
- Log in as user A via instance A.
- Log in as user A via instance B.
- Verify instance B sees the session created by A through the principal index.
- Apply `maximumSessions` and check the outcome according to policy.
- Send requests with the old session to both A and B to verify the expired state is shared.
- Verify user B's sessions are unaffected.
- Test with a custom principal and verify the indexed name matches the principal name queried by the registry.

Testcontainers for Redis or a database can be used for integration tests. Mocking `SessionRegistry` does not prove that the principal index or session data is actually shared.

Add concurrency tests with two nearly simultaneous logins if the product requires a strict limit. If tests reveal a race condition can exceed the limit, add synchronized admission control per principal.

## 19. Common errors

| Symptom | Possible cause | How to check |
|---|---|---|
| Each node allows its own separate session | Using local `SessionRegistryImpl` | Confirm the registry bean is `SpringSessionBackedSessionRegistry` |
| Registry does not find old sessions | Non-indexed repository or principal index not written | Check interface and `findByPrincipalName` |
| Login is always rejected | Principal key mismatch or old sessions not cleaned up per policy | Check principal name, session state, and maxSessions |
| Old session still grants access | Concurrency filter missing from chain or request bypasses filter | Check session management config and request chain |
| Only some nodes recognize expired session | Mismatched namespace/repository/version | Compare cluster configurations |
| Cannot list all principals | Expecting `getAllPrincipals` to return a global list | Use a dedicated audit/reporting source |
| Limit exceeded during concurrent logins | Non-atomic check and session creation | Test races and add admission control if needed |

When diagnosing, do not log raw session IDs or cookies. Logging a controlled principal identifier, instance ID, repository type, number of sessions found, and concurrency decision is sufficient for most cases.

## 20. Safe rollout checklist

Before putting multiple-session control into production:

1. Define the product policy: how many sessions are allowed and which session is terminated.
2. Use a repository implementing `FindByIndexNameSessionRepository`.
3. Confirm the principal index is generated from the security context and uses a stable principal name.
4. Create `SpringSessionBackedSessionRegistry` from that repository.
5. Configure `maximumSessions` alongside `maxSessionsPreventsLogin` in the right `SecurityFilterChain`.
6. Ensure every instance shares the same repository, namespace/schema, cookies, and policy.
7. Test new logins, old sessions, logout, timeouts, and cross-node requests.
8. Test concurrent logins if a strict limit is required.
9. Monitor session count per principal, login rejections, sessions marked expired, and index errors.
10. Have a plan for session revocation and handling temporary repository unavailability.

`SpringSessionBackedSessionRegistry` enables Spring Security to control login session counts based on a shared session repository. The core conditions are that the repository must support principal indexing, all instances must use the same data, and `ConcurrentSessionFilter` must inspect session state on requests. This mechanism overcomes the limits of per-JVM in-memory registries, though it does not automatically make the check-then-create sequence atomic. For strict limits under concurrent logins, supplement it with an admission-control mechanism synchronized per principal.
