# ReactiveFindByIndexNameSessionRepository and Reactive Lookup Capabilities

In a Spring WebFlux application, a user may be logged in across multiple browsers or devices, so the system sometimes needs to find all sessions belonging to a principal to display active sessions, limit concurrent sessions, or revoke old ones. `ReactiveFindByIndexNameSessionRepository` provides a contract for looking up sessions by an index and returning results as a `Flux`, fitting reactive processing flows.

Spring Session can store sessions in a shared store accessed by multiple application instances. At the WebFlux layer, sessions are represented via `WebSession`; the reactive repository is the underlying storage layer. The index-based lookup API enables finding sessions by a value such as principal name without forcing application code to scan the entire data store. Actual lookup capability depends on the repository implementation and the indexes it supports.

## 1. Role of ReactiveFindByIndexNameSessionRepository

`ReactiveFindByIndexNameSessionRepository<S extends Session>` is a repository contract in Spring Session. It extends `ReactiveSessionRepository<S>` and adds a method to find sessions by index name and index value:

```java
Flux<S> findByIndexNameAndIndexValue(String indexName, String indexValue);
```

The two parameters mean:

- `indexName` identifies the kind of data used as the lookup key, such as the principal name index.
- `indexValue` is the value to look up in the index, such as the user's normalized username.

The result is `Flux<S>` because one principal can be associated with multiple sessions. If no sessions match, the publisher completes without emitting any items. It is a stream that may emit zero, one, or many items—not a `Mono` holding a single session.

The base reactive repository also provides session lifecycle operations via `ReactiveSessionRepository`, typically creating sessions, finding by ID, saving, and deleting by ID. Responsibilities can be summarized as follows:

| API | Purpose | Reactive Return Type |
| --- | --- | --- |
| `createSession()` | Creates a new session object | `Mono<S>` |
| `findById(id)` | Finds a session by session ID | `Mono<S>` |
| `save(session)` | Saves a session or updates session state | `Mono<Void>` |
| `deleteById(id)` | Deletes a session by session ID | `Mono<Void>` |
| `findByIndexNameAndIndexValue(name, value)` | Finds sessions by an index | `Flux<S>` |

Exact method names and return types should be checked against the Spring Session version your project uses, but the core idea remains constant: the index API returns a multi-item session stream and repository operations are expressed as Reactor publishers.

Do not confuse `ReactiveFindByIndexNameSessionRepository` with `FindByIndexNameSessionRepository`. Both interfaces serve a similar purpose, but the blocking version returns synchronous results (typically `Map<String, S>`), whereas the reactive version returns `Flux<S>`. Traditional Servlet applications typically use the blocking API; WebFlux applications need a compatible reactive repository. A blocking JDBC repository does not automatically become reactive merely by being called from a WebFlux controller. Choose an implementation that genuinely supports reactive sessions.

## 2. The Principal Index and Standard Index Name

The most common use case is finding all sessions belonging to a user. Spring Session defines the `PRINCIPAL_NAME_INDEX_NAME` constant on `FindByIndexNameSessionRepository` so components share one standard index name:

```java
import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.ReactiveFindByIndexNameSessionRepository;

repository.findByIndexNameAndIndexValue(
    FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
    principalName
);
```

For example, if `principalName` is `linh.nguyen`, the repository returns sessions whose principal index matches that value. The principal name must be consistent between saving and looking up. If the system normalizes usernames to lowercase during authentication, lookups must apply the same rule; differences in casing or whitespace can lead to empty results.

An index is useful only when the repository knows how to build and maintain it. With Spring Security, when `SecurityContext` is stored in the session and the implementation has a corresponding principal resolver, the repository can derive the principal name from the security context. This depends on configuration and the specific implementation. With custom authentication mechanisms, verify that the principal actually gets indexed. A common approach is to store the value under the standard key before saving the session:

```java
session.setAttribute(
    FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
    principalName
);
```

The snippet above only illustrates attaching the principal value to the session. The application must still save the session through the reactive repository and follow the implementation's indexing mechanism. Never store passwords, access tokens, or authentication secrets as index values.

The interface accepts a generic `indexName`, which does not mean every session attribute automatically becomes indexed. For example, adding a `department` attribute to the session does not guarantee you can call `findByIndexNameAndIndexValue("department", "sales")`. The implementation must support that index and be configured to create, update, and delete it accordingly. If you need a custom index, check your repository's documentation and verify how resolvers/indexes are declared before building features on top of it.

## 3. Reactive Repositories and WebFlux

In Spring WebFlux, `WebSession` provides the request-bound session. Spring Session integrates a reactive repository to persist this session's state in a shared data store. With Redis, reactive setups commonly use an index-supporting implementation such as `ReactiveRedisIndexedSessionRepository` and the corresponding WebFlux configuration, such as `@EnableRedisWebSession` when manually configuring Spring Session. Spring Boot can supply auto-configuration depending on dependencies and version; avoid declaring an extra manual repository if the application already has an appropriate bean.

Points to verify during configuration:

1. The application runs on WebFlux and uses reactive sessions (`WebSession`), not solely Servlet `HttpSession`.
2. Dependencies and the repository implementation actually implement `ReactiveFindByIndexNameSessionRepository`.
3. All instances use the same session store, namespace, and compatible serializer configuration.
4. The principal index is generated by a resolver or written to the session per the repository's convention.
5. The security context is saved in `WebSession` if lookup relies on the authenticated principal.

The example below illustrates a service depending on the reactive interface rather than directly on a concrete Redis class. The `Session` type supplies the metadata needed to construct a safe API response:

```java
import java.time.Duration;
import java.time.Instant;
import java.util.List;

import org.springframework.session.FindByIndexNameSessionRepository;
import org.springframework.session.ReactiveFindByIndexNameSessionRepository;
import org.springframework.session.Session;
import org.springframework.stereotype.Service;

import reactor.core.publisher.Mono;

@Service
public class UserSessionQueryService {

    private final ReactiveFindByIndexNameSessionRepository<? extends Session>
            sessionRepository;

    public UserSessionQueryService(
            ReactiveFindByIndexNameSessionRepository<? extends Session> sessionRepository) {
        this.sessionRepository = sessionRepository;
    }

    public Mono<List<SessionSummary>> findSessions(String principalName) {
        return sessionRepository.findByIndexNameAndIndexValue(
                    FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
                    principalName)
                .map(session -> new SessionSummary(
                        session.getId(),
                        session.getCreationTime(),
                        session.getLastAccessedTime(),
                        session.getMaxInactiveInterval()))
                .collectList();
    }

    public record SessionSummary(
            String id,
            Instant createdAt,
            Instant lastAccessedAt,
            Duration maxInactiveInterval) {
    }
}
```

The service maps only the required metadata fields into `SessionSummary`. Never return the entire session object or all session attributes from an API because they may contain `SecurityContext`, internal data, or sensitive information. In real systems, consider omitting the raw session ID from public responses or providing only a controlled identifier if the UI needs to select a session to revoke.

A WebFlux controller can obtain the current principal from the request and call the service:

```java
@RestController
@RequestMapping("/api/me/sessions")
class MySessionsController {

    private final UserSessionQueryService sessionQueryService;

    MySessionsController(UserSessionQueryService sessionQueryService) {
        this.sessionQueryService = sessionQueryService;
    }

    @GetMapping
    Mono<List<UserSessionQueryService.SessionSummary>> list(Mono<Principal> principal) {
        return principal.flatMap(current ->
                sessionQueryService.findSessions(current.getName()));
    }
}
```

This endpoint must be protected by Spring Security so only authenticated users can query it. More importantly, the service obtains the principal from the request's security context. If an endpoint lets callers pass an arbitrary username via a query parameter without authorization checks, a caller could enumerate or read another account's session information.

## 4. Flux Characteristics and Handling Results

`Flux<S>` is a multi-element publisher. It describes a reactive computation; the query typically executes only when a subscriber subscribes. Therefore, calling a repository method and discarding the publisher produces no useful result. Return the publisher to WebFlux or compose it into another reactive pipeline.

Common Reactor operators when working with lookup results:

| Operator | Meaning | When to Use |
| --- | --- | --- |
| `map` | Transforms each session into a DTO or another value | Hide repository details from the API |
| `filter` | Keeps elements matching a predicate | Additional filtering when no index supports the condition |
| `take(n)` | Takes at most the first `n` elements | Bound results or processing load |
| `collectList()` | Collects all elements into `Mono<List<T>>` | List is expected to be small and an array response is needed |
| `next()` | Takes the first element and completes | Only when business logic genuinely needs one result |
| `flatMap` | Maps each element to another publisher | Call the repository to process each session |
| `then()` | Ignores emitted values and waits for completion | Finish an operation chain without returning data |

Do not default to `collectList()` for accounts that could have a very large number of sessions. That operator buffers every element in memory until the stream completes. If business logic needs only a bounded count, use `take(n)` or design a paginated API based on the repository's capabilities. `ReactiveFindByIndexNameSessionRepository` does not automatically guarantee cursors or page-based pagination; do not invent pagination by assuming `Flux` has a stable ordering.

Do not assume results are sorted by login time or access time. If the UI needs ordering, define the sort field explicitly and sort using a mechanism supported by the implementation; for small result sets, you can collect and sort in the application layer. If sorting and pagination are required for large datasets, choose a store or index model that directly supports that requirement.

Avoid calling `.block()` in controllers or services running on the WebFlux event loop. `block()` turns the reactive call into a synchronous wait, risking stalling processing threads and negating non-blocking benefits. Return `Mono`/`Flux` from the service layer to WebFlux or compose with Reactor operators. If integrating a blocking library is unavoidable, isolate it on an appropriate scheduler and bound concurrency; do not pretend a blocking repository is reactive simply by wrapping the call in `Mono.just`.

## 5. Revoking Multiple Sessions by Principal

Principal-based lookups are often used to sign out other sessions when a user changes their password, requests signing out of all devices, or an administrator revokes suspicious sessions. You can combine the lookup stream with deletion by session ID:

```java
public Mono<Void> revokeAllSessions(String principalName) {
    return sessionRepository.findByIndexNameAndIndexValue(
                FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
                principalName)
            .concatMap(session -> sessionRepository.deleteById(session.getId()))
            .then();
}
```

This example uses `concatMap` to execute deletions sequentially and complete only after all delete publishers complete. If session counts are large and the repository tolerates parallel processing, you can use `flatMap` with an explicit concurrency limit. Do not open unbounded concurrency merely because the API returns a `Flux`.

When implementing this feature, keep these points in mind:

- Determine the principal from the authenticated identity or from explicitly verified administrative privileges. Never let regular users choose arbitrary other principals.
- If signing out only other devices, identify the current session and exclude it from the list before deleting.
- Delete sessions in the shared store so all instances observe the revocation on the next request.
- Handle sessions expiring or being deleted between lookup and deletion. Query results are only a snapshot at read time.
- Record revocation actions in audit logs per policy, without logging raw session IDs or sensitive contents of session attributes.

Deleting a session via the repository is a storage-layer operation. For the current session of a WebFlux request, `WebSession.invalidate()` expresses the intent to invalidate the session in the WebFlux context. Coordinate with Spring Security configuration and cookie handling so the logout response is complete. Deleting the record in the data store without handling the response cookie may cause the browser to keep sending an old ID; the server must still reject that ID.

## 6. How Are Indexes Maintained?

An index is an auxiliary structure mapping a value such as principal name to one or more session IDs. When a session is created, its principal attribute is updated, or it is deleted/expired, the implementation must maintain this structure. With a Redis indexed repository, session data and index structures are managed in Redis under the repository's namespace. Key layouts, TTLs, and index cleanup are implementation details; applications should use repository APIs instead of editing internal Redis keys directly.

Key principles:

1. **Indexes do not replace session IDs.** Use `findById` when you already have an ID; use index lookups when you only know the principal or a supported indexed attribute.
2. **Indexes are not arbitrary queries across every attribute.** Only indexes supported and configured in the implementation can be queried efficiently.
3. **Index values must be consistent.** Changing how principal names are normalized or mapped between instances can cause lookups to miss matches.
4. **Index lifecycle is tied to session lifecycle.** Delete sessions through the repository so the implementation updates index data; avoid deleting session keys directly in Redis.
5. **Results can go stale immediately after reading.** A session may expire, be revoked, or be updated by a concurrent request before the service finishes processing the list.

If multiple applications share one Redis instance, set distinct namespaces per application or environment to avoid key and index collisions. Every instance of the same application must agree on namespace, data structure, and compatible versions during rolling deployments. When upgrading Spring Session or changing how sessions are serialized, evaluate readability of existing data and impact on indexes before running mixed versions concurrently.

## 7. Error Handling and Observability

In a reactive pipeline, repository errors propagate as `onError` signals. Handle errors at the appropriate layer using `onErrorMap`, `onErrorResume`, or WebFlux's centralized error handling. Do not turn every Redis connection error into an empty list: doing so makes the system mistake a data-store outage for a user having no sessions.

Distinguish these scenarios:

| Scenario | Interpretation and Handling |
| --- | --- |
| `Flux` completes with no elements | No sessions match the index at lookup time; return an empty list if that is the desired business behavior |
| Data-store connection error or timeout | Infrastructure error; record/log, return an appropriate error, and apply bounded retries if the operation is safe |
| Session expires mid-processing | Skip or handle per business rules; do not treat a stale snapshot as current state |
| Principal index not found | Check principal value, `SecurityContext` persistence, index resolver, and repository indexing support |
| Only one instance fails to look up | Compare namespace, repository config, serializer, and application version across instances |

Retries must be deliberate. Read lookups can usually be retried with bounded backoff on transient failures. For chains revoking multiple sessions, determine whether deletion is idempotent in your implementation and handle partial deletions if a failure occurs partway through. Never retry indefinitely or swallow errors so an API reports success without knowing actual state.

Useful metrics include index lookup duration, returned session count, empty-lookup rate, repository errors/timeouts, revoked session count, and delete latency. Logs should record index type, correlation ID, and general outcome; avoid logging sensitive principals or full session IDs if security policy forbids it. When investigating a specific account, use access-controlled auditing rather than logging all session attributes.

## 8. Testing the Reactive Repository

Tests should cover both the reactive contract and the index behavior of the real implementation. Baseline scenarios:

| Scenario | Expected Verification |
| --- | --- |
| Principal has one session | `Flux` emits that exact session |
| Principal has multiple sessions | Returns all sessions belonging to the principal |
| Principal has no sessions | `Flux` completes empty, without emitting `null` |
| Two different principals | Does not return sessions belonging to the other account |
| Deleted session | Session no longer appears in subsequent index queries |
| Expired session | Repository does not return expired sessions per implementation policy |
| Changed principal or custom index | Old index entry is updated and lookup by new value follows conventions |
| Data-store error | Error propagates or is translated properly, never masked as empty results |

With Reactor Test, `StepVerifier` verifies publishers without calling `block()`:

```java
StepVerifier.create(
        repository.findByIndexNameAndIndexValue(
                FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
                "linh.nguyen"))
    .expectNextMatches(session -> session.getId() != null)
    .verifyComplete();
```

The test snippet above illustrates a single session. If expecting multiple sessions, verify item count and identifiers; if expecting none, use `verifyComplete()` without `expectNext`. Use a real repository in integration tests (for example, Redis running via Testcontainers) to verify indexing, TTLs, and session deletion. Mocking the interface is helpful for service unit tests, but does not prove the implementation creates and cleans up indexes correctly.

For multi-instance applications, create a session or log in through instance A, then query the index through instance B. Next, delete the session on one instance and verify the other instance no longer finds that session on the next query. This test confirms index and session data are genuinely shared rather than confined to one process's memory.

## 9. Common Mistakes and Diagnostics

**Principal lookup always returns empty.** Verify the application uses an index-supporting implementation, stores `SecurityContext` or the principal index, and passes `PRINCIPAL_NAME_INDEX_NAME` correctly. Compare the exact stored principal value against the queried value. If using custom authentication, check the resolver instead of assuming the repository automatically knows the username.

**Session exists, but custom index lookup finds nothing.** Putting an arbitrary attribute into the session does not automatically create an index. Check whether the implementation supports that index and whether a resolver is configured to extract the value. If not, use built-in standard indexes or design a dedicated repository/index tailored to the requirement.

**WebFlux controller hangs or latency spikes.** Look for `.block()` calls, blocking JDBC/JPA operations, or synchronous I/O on the event loop. Return publishers from services and use genuinely reactive clients/repositories. Wrapping a blocking operation in `Mono.just` does not make it non-blocking.

**Lookups succeed intermittently across instances.** Compare namespaces, Redis connections, serializers, index configurations, and Spring Session versions. Confirm requests hit instances sharing the same session store. Never rely on sticky sessions to mask inconsistent repository configurations.

**Session revocation only works on one node.** Verify deletion goes through the shared repository and that the old session ID is no longer accepted on other nodes. If you only clear the cookie in one browser, other copies of the cookie can still send the old ID; server-side revocation is required.

**Load spikes when a principal has too many sessions.** Do not collect all sessions into memory if only a subset is needed. Bound element counts, limit concurrency during revocation, monitor index sizes, and enforce appropriate session limits. For pagination or complex queries, evaluate the data store's capabilities and design dedicated indexes.

## 10. Design Checklist

- Choose the reactive API for WebFlux and the blocking API for the Servlet stack accordingly.
- Use `ReactiveFindByIndexNameSessionRepository` when looking up multiple sessions by index; use `findById` when you already have the session ID.
- Use `FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME` for the principal index and ensure principal values are stored consistently.
- Verify the repository implementation supports the queried index; do not assume every session attribute is searchable.
- Process `Flux` reactively, limit collecting all results in memory, and avoid `.block()` on the event loop.
- Allow users to view or revoke sessions only for principals they are authorized to manage.
- Use the repository to delete sessions so indexes stay updated, and verify revocation across multiple instances.
- Test multiple sessions, empty index results, expiration, deletion, data-store errors, and cross-instance lookups.

When configured properly, `ReactiveFindByIndexNameSessionRepository` lets WebFlux applications find and manage a principal's sessions inside a non-blocking pipeline. Solution quality depends on the repository maintaining indexes properly, consistent principal recording, and disciplined handling of reactive results and data-store errors.
