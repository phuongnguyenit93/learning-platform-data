# ReactiveFindByIndexNameSessionRepository and Principal-Based Lookup

In a Spring WebFlux application using Spring Session Redis, sessions are stored in Redis and accessed through a reactive API. Beyond looking up a session by session ID, some business requirements need to find all sessions belonging to a user: displaying active login sessions, limiting concurrent sessions, or revoking sessions when a user logs out remotely. ReactiveFindByIndexNameSessionRepository provides the reactive contract to look up sessions by an index, most commonly the principal name.

The repository returns results as Mono<Map<String, S>>, where the map key is the session ID and the value is the corresponding session. Because the operation is reactive, application code must compose the publisher using map, flatMap, flatMapMany, or other Reactor operators rather than calling block() inside the request pipeline.

## 1. Lookup by Session ID vs. Lookup by Principal

Lookup by session ID fits when a request already carries a cookie and the application needs to load a single specific session:

- The browser sends a cookie containing the session ID.
- WebSessionIdResolver extracts the ID from the request.
- The repository looks up the session by ID.
- WebFlux uses WebSession to read or update attributes.

Lookup by principal answers a different question: which sessions does this user currently have? The principal is usually a stable identifier for the authenticated user, such as a username or subject provided by the authentication system.

For example, a user logs in on a laptop, a phone, and another browser. Each device may hold its own session ID. Lookup by principal lets the backend find all those sessions without knowing each device's cookie.

| Lookup Type | Input | Typical Result |
| --- | --- | --- |
| By session ID | A session ID from a request or admin flow | One session or not found |
| By principal | Authenticated principal name | Set of sessions currently indexed for that principal |

Do not confuse a principal with a session ID. The principal identifies the authenticated user or identity; the session ID identifies one specific session of that user. A single principal can have multiple active session IDs simultaneously.

## 2. What is ReactiveFindByIndexNameSessionRepository?

ReactiveFindByIndexNameSessionRepository<S> is a Spring Session interface that extends the capabilities of ReactiveSessionRepository. In addition to basic reactive operations like creating, finding, saving, and deleting sessions, this interface provides lookup methods by index name and index value.

Core APIs:

- findByIndexNameAndIndexValue(indexName, indexValue): finds sessions matching the specified index value.
- findByPrincipalName(principalName): convenience method to look up by the principal name index.

The return type is Mono<Map<String, S>>. The map keys are session IDs; values are session objects. When no matching sessions exist, the repository emits an empty map according to the implementation's contract, rather than requiring the application to block a thread waiting for results.

The principal name index has a standard constant name:

~~~java
FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME
~~~

This constant prevents typing arbitrary index strings. When looking up by principal, prefer findByPrincipalName() because it states intent clearly and reduces coupling to the index name.

## 3. Reactive Redis Repository and the Principal Index

Spring Session Data Redis provides a reactive repository designed to store sessions in Redis. In versions that support an indexed reactive repository, the implementation is typically provided as ReactiveRedisIndexedSessionRepository and implements ReactiveFindByIndexNameSessionRepository.

The repository stores sessions and maintains index data so sessions can be looked up by principal. When a session is created, updated, or deleted, the repository updates the corresponding index state. Redis key structures and internal storage details are implementation details that can change across Spring Session versions.

Therefore:

- Use repository APIs for lookups; do not manually construct internal Redis key names.
- Do not use KEYS commands or manually scan Redis to find a user's sessions.
- Ensure every instance uses the same Redis deployment, namespace, and serializer configuration.
- Confirm the actual repository supports reactive index lookup in your running dependency version.
- Do not assume every ReactiveSessionRepository supports principal lookup; you need the proper indexed interface.

Class names, packages, Spring Boot auto-configuration behavior, and reactive indexed repository capabilities depend on the Spring Session version. Check the dependencies and APIs of your project's version rather than copying configuration from a different release.

## 4. How Is the Principal Name Indexed?

To look up by principal, the repository must know which principal belongs to a session. In Spring Security applications, authentication details are typically stored in SecurityContext, and the security context can be stored in WebSession via Spring Security WebFlux's context repository mechanism.

Spring Session can use PrincipalNameIndexResolver to read the principal name from the security context attribute stored in the session. Once the resolver determines the principal name, the repository updates the index to map that principal to the session ID.

High-level flow:

~~~mermaid
flowchart TD
    A["User authenticates successfully"] --> B["Spring Security creates Authentication"]
    B --> C["SecurityContext is saved in WebSession"]
    C --> D["PrincipalNameIndexResolver reads principal"]
    D --> E["Reactive Redis indexed repository"]
    E --> F[("Redis: session and principal index")]
    G["findByPrincipalName(name)"] --> E
    E --> H["Mono<Map<sessionId, session>>"]
~~~

If the application does not use Spring Security or stores identity in another structure, the repository may not infer the principal automatically. In that case, configure an appropriate index resolver or store the principal attribute under a contract the resolver recognizes.

Do not assume simply having an arbitrary userId attribute in the session is enough for automatic indexing. The resolver must know exactly which attribute holds the principal and how to convert that value into an index string.

## 5. Looking Up a Principal's Sessions

Example service using the reactive interface to obtain session IDs for a principal:

~~~java
import java.util.Set;
import org.springframework.session.ReactiveFindByIndexNameSessionRepository;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
class PrincipalSessionLookupService {

    private final ReactiveFindByIndexNameSessionRepository<?> sessions;

    PrincipalSessionLookupService(
            ReactiveFindByIndexNameSessionRepository<?> sessions) {
        this.sessions = sessions;
    }

    Mono<Set<String>> findSessionIds(String principalName) {
        return sessions.findByPrincipalName(principalName)
            .map(indexedSessions -> Set.copyOf(indexedSessions.keySet()));
    }
}
~~~

findByPrincipalName() returns a Mono containing a map. The example above extracts the map keys to get the set of internal session IDs. In administrative APIs, do not return raw session IDs to the frontend or write them to logs. Use internal IDs to perform backend operations and return safe metadata such as device info, login time, or session status if your application stores those details.

If you need to read session attributes, you can process the values in the map:

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.List;

Mono<List<SessionSummary>> findSessions(String principalName) {
    return sessions.findByPrincipalName(principalName)
        .map(indexedSessions -> indexedSessions.values().stream()
            .map(session -> new SessionSummary(
                session.getCreationTime(),
                session.getLastAccessedTime(),
                session.getMaxInactiveInterval()
            ))
            .toList()
        );
}
~~~

This example illustrates mapping metadata. The concrete session type and timestamp methods should be verified against the repository's generic type and your Spring Session version. Do not return all session attributes in the response; return only the fields needed by the session management UI.

## 6. Looking Up by Index Name and Index Value

findByIndexNameAndIndexValue() allows querying by other indexes if the repository supports them. Principal name is the common case, but a system might have custom indexes such as tenant or identity type.

Example:

~~~java
import java.util.Map;
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.ReactiveFindByIndexNameSessionRepository;
import org.springframework.session.Session;
import reactor.core.publisher.Mono;

class GenericIndexedSessionLookup<S extends Session> {

    private final ReactiveFindByIndexNameSessionRepository<S> sessions;

    GenericIndexedSessionLookup(
            ReactiveFindByIndexNameSessionRepository<S> sessions) {
        this.sessions = sessions;
    }

    Mono<Map<String, S>> findByPrincipal(String principalName) {
        return sessions.findByIndexNameAndIndexValue(
            FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
            principalName
        );
    }
}
~~~

The example uses generic S to preserve the exact session type of the injected repository. When findByPrincipalName() is available, using it expresses intent more clearly.

Do not invent an arbitrary index string and assume the Redis repository automatically maintains it. An index can be queried reliably only when a resolver produces the index value and the repository maintains that mapping throughout the session lifecycle.

## 7. Customizing the Principal Index Resolver

In applications that store the principal in a custom way, a custom IndexResolver may be needed. The resolver receives a session and returns a map of index names to index values. Illustrative example:

~~~java
import java.util.Collections;
import java.util.Map;
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.IndexResolver;
import org.springframework.session.Session;

class ApplicationPrincipalIndexResolver implements IndexResolver<Session> {

    @Override
    public Map<String, String> resolveIndexesFor(Session session) {
        String principalName =
            session.getAttribute("APP_PRINCIPAL_NAME");
        if (principalName == null || principalName.isBlank()) {
            return Collections.emptyMap();
        }

        return Map.of(
            FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
            principalName
        );
    }
}
~~~

The resolver above assumes the application wrote APP_PRINCIPAL_NAME into the session. If Spring Security already relies on the default resolver to extract the principal from SecurityContext, replacing that resolver with one that only reads a custom attribute can break default indexing. When customizing, preserve or combine all the resolution logic the application requires.

Index values should:

- Remain stable throughout the session lifecycle.
- Be normalized consistently across all instances.
- Contain no passwords, access tokens, or secrets.
- Not vary by letter casing if business rules treat those values as the same principal.
- Have a clear policy for when a user changes their username or linked identity.

If the principal changes, the repository must update the old and new indexes via supported APIs. Do not merely edit session attributes while bypassing the index update mechanism.

## 8. Combining with Spring Security WebFlux

In a Spring Security WebFlux application, Authentication represents the authenticated identity. The security context is typically saved into WebSession via WebSessionServerSecurityContextRepository or a configured security context repository.

For findByPrincipalName() to work:

1. The login request must complete authentication successfully.
2. SecurityContext must be saved into WebSession.
3. The index resolver must be able to read the principal name from the session.
4. The reactive Redis repository must maintain the index for that session.
5. Lookups must use the exact principal name written by the resolver.

If the application uses a custom ServerSecurityContextRepository, confirm whether the security context is stored in WebSession and readable by the resolver. If the security context lives only in another store or only in the current request's Reactor Context without being persisted in the session, the principal index may never be created.

Never take a principal from query parameters or request bodies to look up another user's sessions. The principal used in management features must come from the caller's Authentication and pass authorization checks. Regular users may only view or revoke their own sessions; administrative operations on other principals require dedicated permissions.

## 9. Displaying a List of Active Login Sessions

A device management feature can use principal lookup to fetch sessions and display non-sensitive information:

- Session creation time.
- Last accessed time.
- Device info or browser name if the application recorded it with validated input.
- Current session status.
- An application-assigned label, such as “Personal computer”.

Not every repository automatically stores device metadata. If display metadata is needed, the application can record a small DTO in the session at login or store session metadata in a dedicated business table. Avoid storing full raw user-agent strings unless required and governed by an appropriate retention policy.

Example service returning a summary:

~~~java
import java.time.Duration;
import java.time.Instant;

record SessionSummary(
    Instant createdAt,
    Instant lastAccessedAt,
    Duration maxInactiveInterval
) {}
~~~

Build the summary from session values and return the publisher. Never return all session attributes, as they may include SecurityContext, internal details, or sensitive data.

## 10. Revoking One Session or All Sessions for a Principal

After finding sessions by principal, the application can revoke a specific session by session ID or delete all sessions belonging to the principal. The reactive repository provides deletion by ID via ReactiveSessionRepository.

Example revoking all found sessions:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Mono<Void> revokeAllSessions(String principalName) {
    return sessions.findByPrincipalName(principalName)
        .flatMapMany(indexedSessions ->
            Flux.fromIterable(indexedSessions.keySet())
        )
        .flatMap(sessions::deleteById)
        .then();
}
~~~

This is an illustrative flow. In real code, the repository type must provide deleteById() and deletions must follow the reactive API of the version in use. flatMap may execute multiple deletions concurrently; to bound Redis load, use flatMap with an appropriate concurrency limit or process sequentially with concatMap.

Session revocation requires authorization checks:

- Users may revoke only sessions belonging to their own principal, unless they hold administrative privileges.
- When revoking a specific session, confirm that the session ID belongs to the result set of an authorized principal.
- Never accept an arbitrary principal from the client and delete sessions without verifying authorization.
- Never return raw session IDs in API responses or logs.

Lookup results are a snapshot at read time. A new session could be created right after the query finishes; thus revokeAllSessions() above does not provide an atomic guarantee that all current and future sessions are revoked. If business rules require invalidating every session including concurrent logins, add mechanisms such as rotating the user's authentication version, revoking token/session generations, or locking login operations during revocation.

## 11. Index Consistency and Session Lifecycle

Indexes must be updated when a session is created, changes principal, or is deleted. In distributed systems, reads and updates can be affected by network latency, Redis failover, serializer configuration, and application versions.

Situations to verify:

- A session has no principal index yet because it was created before the user authenticated.
- SecurityContext is saved after the session was already created, so the index appears only after the subsequent save operation.
- A session was deleted or expired, yet its index was not cleaned up promptly due to errors or delay.
- Principal names are normalized differently across instances.
- A new application version changes how the resolver extracts the principal while older instances are still running.

Do not manually delete Redis index keys by internal pattern to fix data. Use the repository API and controlled reconciliation procedures. When an index looks wrong, verify the underlying session and resolver first, then check the Spring Session version and Redis configuration.

## 12. Query Performance and Limits

Lookup by principal can return many sessions if users log in on multiple devices or the system does not cap session counts. The resulting map grows with the number of sessions indexed for that principal.

To avoid unnecessary load:

- Limit active sessions per principal according to business requirements.
- Do not call principal lookup on every request when you only need to inspect the current session.
- Query only when needed for device management, session revocation, or session-count policy checks.
- Return minimal metadata instead of serializing entire sessions.
- Bound concurrency when deleting multiple sessions.
- Configure appropriate timeouts and Redis error handling.
- Monitor returned session counts, lookup latency, and delete operation volume.

If a principal accumulates an abnormally high number of sessions, investigate causes of repeated session creation, cookies not being sent back, overly long timeouts, or clients continuously creating new sessions. Do not solve the symptom solely by scaling up Redis without finding the root cause.

## 13. Testing Reactive Principal Lookup

Test against a real reactive repository, not just a mocked interface. Key scenarios:

| Scenario | Action | Expected Verification |
| --- | --- | --- |
| No sessions | Look up a principal that has never logged in | Empty map |
| Single session | Authenticate once and save session | Map contains that session ID |
| Multiple sessions | Log in with the same principal from multiple clients | Map contains the corresponding sessions |
| No principal index | Create an unauthenticated session | Do not assume the session appears in principal lookup |
| Single session logout | Delete one session ID | That session disappears from results after index update |
| Logout all | Look up and delete all returned sessions | All discovered sessions are revoked |
| Principal changed | Update identity/index per workflow | Old and new lookups reflect the chosen policy |
| Redis error or timeout | Disconnect Redis in test | Publisher signals error; app handles error cleanly |

In WebFlux, you can use StepVerifier to test publishers:

~~~java
StepVerifier.create(repository.findByPrincipalName("user-42"))
    .assertNext(sessions -> {
        assertThat(sessions).hasSize(1);
    })
    .verifyComplete();
~~~

The example requires an initialized test repository and a saved session fixture before running assertions. If principal lookup finds no sessions, verify both that SecurityContext was saved and that the index resolver extracted the expected principal.

HTTP tests using WebTestClient should also confirm that the login flow issues a cookie, the next request sends that cookie back, and the repository finds the session by principal. Mocking WebSession can test controller logic, but does not verify that Redis indexes are written properly.

## 14. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| findByPrincipalName() returns an empty map | Session lacks a principal index or principal name mismatch | Check SecurityContext, resolver, and name normalization |
| Lookup by ID works, but lookup by principal yields nothing | Repository does not support indexing or index was never created | Use an indexed reactive repository and check configuration |
| Only one of several sessions is found | Sessions created through different auth flows or inconsistent indexing | Inspect individual sessions and resolver handling |
| Session still appears in list after logout | Deletion incomplete, delayed event/index update, or delete error | Trace publishers, repository, and Redis state |
| Lookup blocks the event loop | Calling block() or using synchronous access | Compose Mono/Flux and use reactive Redis driver |
| Wrong user's session revoked | Trusted client-supplied principal without checking authorization | Derive principal from Authentication and check authorization |
| Slow lookup when a principal has many sessions | Large result map or Redis under heavy load | Cap sessions, paginate at the business layer if appropriate, and measure load |

When diagnosing, check in order: whether the injected repository implements the reactive indexed interface, whether the session was saved, whether the principal is recorded in SecurityContext/WebSession, whether the resolver extracts the exact name, and whether the index is maintained in Redis.

## 15. Usage Principles

- Use ReactiveFindByIndexNameSessionRepository when you need to look up sessions by principal or index.
- Use findByPrincipalName() for the common case; use findByIndexNameAndIndexValue() when other supported indexes exist.
- Treat the Mono<Map<String, S>> result as a map keyed by session ID.
- Ensure the principal is stored in the session and recognized by the index resolver.
- With Spring Security WebFlux, verify SecurityContext is saved into WebSession in a way compatible with the resolver.
- Compose reactive publishers; never call block() inside the request pipeline.
- Protect session viewing and revocation features with backend authorization.
- Never return or log raw session IDs or full session attributes.
- Test multiple sessions, logout, index updates, and Redis errors against a real repository.

ReactiveFindByIndexNameSessionRepository adds index-based session lookup to the reactive model. For principal lookups, the repository returns matching session IDs and sessions so applications can manage devices, enforce session limits, or revoke sessions remotely. Results are accurate only when principals are extracted and indexes are maintained consistently; therefore, coordinate Spring Security WebFlux, resolvers, the Redis repository, and business authorization properly while keeping the entire processing flow reactive.
