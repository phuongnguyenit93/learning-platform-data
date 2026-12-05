# Choosing a Basic or Indexed Repository Based on Required Capabilities

Spring Session can store `HttpSession` in Redis using either a basic repository or an indexed repository. Both allow an application to create, read, update, and delete sessions through the Spring Session API; the key difference is that the indexed repository supports looking up sessions by principal—such as finding a user's active sessions for device management, limiting login counts, or revoking all sessions.

Choosing a repository should be driven by the business operations the system genuinely needs. If the application only needs to restore a session when a client sends a session ID, the basic repository is usually sufficient. If you need to locate sessions without knowing the session ID—especially by principal name—you need an index-capable implementation such as `RedisIndexedSessionRepository`. An indexed repository adds Redis data structures and operational overhead; do not select it merely because it exposes more APIs.

## 1. Two Repository Types and Their Shared Contract

`SessionRepository` is the session storage contract used by `SessionRepositoryFilter` to integrate with the Servlet API. Basic operations include creating sessions, saving sessions, finding by session ID, and deleting by session ID. Both the basic Redis repository (`RedisSessionRepository`) and the indexed Redis repository (`RedisIndexedSessionRepository`) satisfy this contract.

The basic repository focuses on direct lookup by session ID. The client sends a cookie or header carrying the ID; Spring Session uses that ID to load session data. The repository does not need to know which user owns the session to serve basic read flows.

The indexed repository adds the ability to look up sessions by attributes such as principal name. It implements `FindByIndexNameSessionRepository`, allowing the application to find sessions belonging to a principal without knowing each session ID in advance. This supports device management screens, signing out all devices, and concurrent session limit policies.

```mermaid
flowchart TD
    A[Request carrying session ID] --> B[SessionRepositoryFilter]
    B --> C[SessionRepository]
    C --> D[Direct lookup by ID]
    D --> E[(Redis session data)]
    C --> F{Need lookup by principal?}
    F -->|No| G[Basic repository]
    F -->|Yes| H[RedisIndexedSessionRepository]
    H --> I[(Redis principal index)]
    H --> E
```

This diagram illustrates the difference in lookup capabilities. Both still store session data in Redis and are accessed through the same Servlet integration layer; the index is additional data for finding sessions by attribute.

## 2. When Is the Basic Repository Enough?

Choose `RedisSessionRepository` when the application's core requirements are:

- Retrieving a session by the session ID sent by the client in a cookie or header.
- Reading and writing `HttpSession` attributes during requests.
- Deleting a session on logout or revoking a session when its session ID is already known.
- Using Redis as a shared session store across multiple instances.
- Having no requirement to query session lists by principal or another indexed attribute.

For example, an internal application allows one login session per client and only needs to validate each request by session ID. On logout, the request carries the cookie of the exact session to delete; the application can invalidate the current session without searching for other sessions of the same principal.

The basic repository reduces the number of index structures to maintain. That can simplify your data model and Redis operations, reduce extra writes, and avoid index overhead at high session counts. However, it does not eliminate the cost of storing sessions, TTLs, serialization, Redis connections, or protecting session data. The application still must monitor capacity, latency, and repository errors.

If a requirement later emerges to revoke all sessions for a user, re-evaluate your repository choice. Never assume you can list all sessions of a principal from a basic repository if the implementation does not store that index.

## 3. When Do You Need the Indexed Repository?

Choose `RedisIndexedSessionRepository` when you have one or more specific requirements:

- Finding all active sessions of a user by principal name.
- Displaying a list of signed-in devices or sessions on an account security page.
- Revoking all sessions when a user changes their password, an account is locked, or an incident is detected.
- Limiting concurrent login sessions per principal.
- Integrating Spring Security's `SpringSessionBackedSessionRegistry` to manage concurrent sessions.
- Handling session lifecycle events according to what the indexed repository supports.

For instance, a portal lets users view their active logins across desktop and mobile and sign out a lost device. The application must know which session IDs belong to that principal; the index locates the session set before calling delete on each one.

The indexed repository can also support session creation, deletion, and expiration events depending on Redis configuration and Spring Session version. If business logic relies on events, verify the exact implementation, enable required Redis keyspace notifications, and design listeners to tolerate delayed or missed events. Indexing does not turn events into an exactly-once audit system.

Do not choose the indexed repository just because the application has login. Almost every session-based application has principals, yet not every application needs to query sessions by principal. The deciding question is: does any business flow need to find sessions knowing only the user, rather than already having the current request's session ID?

## 4. Comparing Capabilities and Costs

| Criterion | `RedisSessionRepository` | `RedisIndexedSessionRepository` |
|---|---|---|
| Look up session by ID | Yes | Yes |
| Read/write `HttpSession` | Yes | Yes |
| Delete session by ID | Yes | Yes |
| Look up sessions by principal name | Does not provide this indexing capability | Yes, via `FindByIndexNameSessionRepository` |
| Managing a user's session list | Requires an external mechanism if needed | Queryable via principal index |
| Limiting concurrent sessions per principal | Lacks required index queries from the basic repository | Can integrate with Spring Security session registry |
| Redis layout | Session data and basic expiration handling | Session data plus auxiliary index structures |
| Write/update work | Focused on session data | Adds index updates when relevant principal info changes |
| Operations | Fewer index components | Must monitor indexes, keyspace notifications, and index consistency |
| Best fit | Request flows that only need session IDs | Principal-based session management or index features |

The indexed repository generally requires extra Redis operations to maintain indexes. When a session is created, its identifying attributes change, or it is deleted, corresponding indexes must be updated. That adds write work and more structures to monitor. Actual overhead depends on session volume, update frequency, Redis topology, serializers, and Spring Session version.

You cannot assume the indexed repository is always slower or uses more memory by a fixed ratio. Measure with a representative workload: concurrent session count, session update rate, principal lookup frequency, Redis latency, and index footprint.

## 5. Understanding How the Principal Index Works

`FindByIndexNameSessionRepository` defines the index attribute name for principals:

```java
FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME
```

The indexed repository uses the principal name to maintain the mapping between principals and session IDs. When the application calls `findByPrincipalName`, the repository returns a map of matching sessions for that principal.

With Spring Security, Spring Session can determine the principal from the security context stored in the session using the version's default index resolver mechanism. With custom authentication, the application must ensure the principal is recognized properly so the index is populated. One explicit way is storing the index attribute after authentication:

```java
session.setAttribute(
        FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
        authenticatedPrincipal.getName()
);
```

Take the name strictly from an authenticated principal. Never use a client-submitted username to attach a session to another account. When the principal changes or a session is reused in a special flow, update or remove the index appropriately. Check how your version's `IndexResolver` resolves principals before setting attributes manually so two indexing mechanisms do not conflict.

Lookup example:

```java
Map<String, ? extends Session> sessions =
        indexedRepository.findByPrincipalName(principalName);

sessions.forEach((sessionId, session) -> {
    log.info("Found active session record for principal");
});
```

In real logs, never print session IDs or sensitive session attributes. This snippet merely demonstrates the lookup API; `indexedRepository` must have type `FindByIndexNameSessionRepository` and be injected from an index-capable implementation.

The principal index is a lookup tool, not authorization proof. Before displaying or revoking sessions, the application must still verify the caller is authorized to manage that principal. An administrator may be authorized to view another user's sessions; regular users should only view or terminate sessions belonging to their own account.

## 6. Finding and Revoking a User's Sessions

With the indexed repository, you can find all sessions by principal name and delete the ones to revoke:

```java
@Service
public class UserSessionService {

    private final FindByIndexNameSessionRepository<? extends Session> sessions;

    public UserSessionService(
            FindByIndexNameSessionRepository<? extends Session> sessions) {
        this.sessions = sessions;
    }

    public void revokeAll(String principalName) {
        Map<String, ? extends Session> active =
                sessions.findByPrincipalName(principalName);

        active.values().forEach(session ->
                sessions.deleteById(session.getId()));
    }
}
```

This is a minimal example. In production, authorize the caller, record the revocation reason, and handle per-session errors per policy. The returned list is a snapshot at query time; a new login request could create a session after the query completes. If every old session must be rejected after a password change or account lock, combine revocation with a `sessionVersion`, account status check, or revocation marker verified on subsequent requests.

Deleting individual sessions is safely repeatable at the repository level if a session has already vanished, yet the overall business workflow still needs idempotency. For instance, sending logout notifications, writing audit logs, or revoking non-session tokens might execute twice if a worker retries. Use an event key, outbox, or job state tracking when side effects require deduplication.

## 7. Limiting Concurrent Login Sessions

A common requirement is restricting each account to at most one or a small number of devices. `SpringSessionBackedSessionRegistry` integrates with `FindByIndexNameSessionRepository` so Spring Security can query a principal's sessions.

Example registry declaration:

```java
@Bean
SpringSessionBackedSessionRegistry<? extends Session> sessionRegistry(
        FindByIndexNameSessionRepository<? extends Session> sessions) {
    return new SpringSessionBackedSessionRegistry<>(sessions);
}
```

You can then configure Spring Security's session management to use this registry for concurrent session control according to your Spring Security version. Exact DSL syntax varies across versions, so consult the API for your project.

The basic repository does not provide the principal-based index queries this registry needs. If concurrent session limits are mandatory, choose the indexed repository or an equivalent session management mechanism that can look up and coordinate by principal.

Note that concurrent session limits in a multi-instance environment can still face race conditions: two simultaneous logins may both observe the count below the threshold and both create sessions. If the limit is a strict security requirement, test concurrent logins and consider additional synchronization or atomic updates. Indexing locates sessions; it does not make business rules atomic on its own.

## 8. Lifecycle Events and Redis Dependencies

The indexed repository can publish Spring Session events such as `SessionCreatedEvent`, `SessionDeletedEvent`, and `SessionExpiredEvent` via Redis keyspace notifications. These events are helpful for updating metrics, cleaning up auxiliary metadata, or triggering follow-up work when session state changes.

To receive expiration events, Redis must be configured with keyspace notifications as required by your Spring Session version and environment. A shared Redis instance may serve multiple applications; changing `notify-keyspace-events` can affect other listeners. Never alter production Redis settings without evaluating existing consumers.

Events do not replace repository validation. Expired sessions must be rejected on `findById`, even if listeners have not received an event yet. Events can lag, listeners can temporarily disconnect, and event pipelines should not be treated as guaranteed exactly-once message delivery.

If the application neither uses the principal index nor depends on events provided by the indexed repository, evaluate whether the basic repository suffices. If events are needed, verify the actual event capabilities of the chosen implementation rather than inferring them from interface names alone.

## 9. Choosing the Implementation in Spring Boot Applications

How Spring Boot selects a Redis repository can depend on Boot version, Spring Session version, classpath dependencies, and configuration properties. Do not assume every version chooses the same default or infer which repository is running solely from seeing a Redis dependency.

Safe configuration workflow:

1. Check the Spring Boot and Spring Session versions managed by dependency management.
2. Consult the Redis session configuration for that exact version to see how basic versus indexed repositories are selected.
3. Verify the actual `SessionRepository` bean in the application context.
4. If principal lookups are needed, verify the bean also implements `FindByIndexNameSessionRepository`.
5. Never enable multiple competing repository configurations or declare two implementations competing for one `SessionRepositoryFilter`.

In explicit Java configuration, the basic repository can be instantiated from configured Redis operations:

```java
@Bean
RedisSessionRepository sessionRepository(
        RedisOperations<String, Object> sessionRedisOperations) {
    return new RedisSessionRepository(sessionRedisOperations);
}
```

This configuration illustrates a Spring Boot setup where auto-configuration accepts an application-provided repository bean. Verify the exact constructor and serializer types for your Spring Session version. Do not combine this bean with another `@EnableRedisHttpSession` creating an indexed repository; only one repository should back Servlet sessions in this setup.

When you want the indexed repository, use the Spring Session Redis configuration supported by your project's version and confirm the resulting bean is `RedisIndexedSessionRepository`. Some Spring Boot versions expose a repository-type selection property; check valid names and values against your exact version's configuration metadata. Do not copy properties from another version without verifying binding.

## 10. What to Inspect in Redis

The indexed repository maintains additional data structures for lookups. During investigations, distinguish session data keys from index keys, expiration keys, and auxiliary event keys. Exact key names and formats depend on namespace, implementation, and version.

Never run `KEYS *` on production Redis to list all keys. When inspection is required, use `SCAN` with a narrow pattern and cursor while throttling rate and scope. Never manually delete index or session keys, as doing so can desynchronize sessions from their indexes.

Monitoring points to include:

- Session counts and index counts per principal.
- Redis memory usage, memory pressure, and evictions.
- Read/write command latency and connection errors.
- Principal lookup rate and result sizes per lookup.
- Failed session updates or deletions.
- Redis keyspace notification status if the application depends on events.
- Count of index entries lacking a backing session record, if a safe reconciliation tool exists.

Indexes may require reconciliation after outages, restoring Redis from backups, or version upgrades. Reconciliation must rely on appropriate APIs and tools; never hand-edit internal keys without understanding the repository's data schema.

## 11. Common Mistakes

| Symptom | Possible Cause | Remedy |
|---|---|---|
| Cannot find sessions by principal | Basic repository is active or principal is not indexed | Check bean type and `IndexResolver`/principal attribute |
| `findByPrincipalName` missing on bean | Bean is typed only as `SessionRepository` or uses a non-indexed implementation | Select the indexed repository and inject the proper interface |
| Device management page misses sessions | Index not updated, inconsistent principal names, or concurrent session creation | Check resolver, login flow, and reconciliation |
| Revoked all sessions yet a new session remains | Session created after the index query or during an in-flight request | Use session version/revocation markers and test races |
| Concurrent session control fails to trigger | Not using `SpringSessionBackedSessionRegistry` or principal index missing | Check Spring Security and repository configuration |
| Expiration events never arrive | Keyspace notifications or listener misconfigured | Check Redis and version-specific configuration |
| Redis memory grows after switching to indexed | Additional indexes, high session counts, or broken cleanup | Monitor keyspace, TTLs, indexes, and cleanup |
| One instance finds sessions while another does not | Nodes use different namespaces, Redis endpoints, or repository configs | Standardize configuration across the entire cluster |

When troubleshooting, record repository type, library version, namespace, principal index resolver, instance ID, and correlation ID. Never write session IDs or sensitive attributes to logs.

## 12. Testing Repository Selection and Indexing

Test both configuration and runtime behavior:

| Test | How to Execute | What to Confirm |
|---|---|---|
| Basic repository | Boot profile using basic implementation | Bean implements `SessionRepository`; no principal lookup expected |
| Indexed repository | Boot profile using indexed implementation | Bean implements `FindByIndexNameSessionRepository` |
| Save and read session | Create session then load by ID | Both implementations restore attributes |
| Principal index | Create principal-bound session then call `findByPrincipalName` | Returns sessions belonging to that principal |
| Principal revocation | Create multiple sessions for a principal and delete via lookup | Selected sessions can no longer be restored |
| Custom principal | Use a custom authentication principal | Index resolver extracts the expected principal name |
| Concurrent login | Send multiple login requests for the same principal | Session limit policy executes as designed |
| Session expiration | Let session TTL expire then query | Expired session is not returned as active |
| Session events | Enable required Redis config and observe events | Listener receives events per implementation; handles duplicates safely |
| Multiple instances | Create session on A and query by principal on B | Shared index is observed consistently per configuration |

Example index test calling the repository API:

```java
Map<String, ? extends Session> found =
        indexedRepository.findByPrincipalName("alice");

assertThat(found).hasSize(2);
```

The test must create two actually indexed sessions for principal `alice`, run against a test Redis instance, and clean up afterward. Do not only mock `FindByIndexNameSessionRepository`, because mocks do not prove Redis indexes are written and read properly.

## 13. Decision Tree for Choosing a Repository

```mermaid
flowchart TD
    A[Application stores HttpSession in Redis] --> B{Need to find sessions knowing only principal?}
    B -->|No| C[Basic RedisSessionRepository]
    B -->|Yes| D{Need multi-session management, concurrent login, or per-user revocation?}
    D -->|Yes| E[RedisIndexedSessionRepository]
    D -->|No, but need specific index/events| F[Check implementation capabilities and events]
    F --> E
    C --> G[Test save, read, delete by ID]
    E --> H[Test principal index, events, and Redis cost]
```

If the answer to needing principal-based lookup is no, start with the basic repository. If yes, select the indexed repository and verify indexes are actually created for principals. If the requirement is events alone, verify which implementation supports the specific event type and Redis configuration; never assume all repositories share identical behavior.

## 14. Deployment Principles

- Choose the repository based on the business operations you must support, not "more features".
- Use the basic repository when you only need to save, restore, and delete sessions by ID.
- Use the indexed repository when you need principal-based lookup, device management, bulk revocation, or concurrent session control.
- Ensure principals are indexed from verified identities using an appropriate resolver.
- Never treat an index as an authorization mechanism; always check permissions before viewing or revoking sessions.
- Evaluate index write, memory, keyspace, and cleanup costs under realistic load.
- Verify the actual implementation Spring Boot instantiates for your version.
- Test indexing, session expiration, events, and multi-instance behavior against test Redis.
- Never edit internal keys manually or log session IDs for diagnostics.

Both Spring Session Redis repositories serve to store and restore `HttpSession`. The basic repository handles direct lookup by session ID; the indexed repository adds principal-based lookups and supports broader session management workflows. Choosing well depends on whether the application truly needs to search sessions by user, followed by verifying the runtime bean, indexing, Redis cost, and multi-instance behavior.
