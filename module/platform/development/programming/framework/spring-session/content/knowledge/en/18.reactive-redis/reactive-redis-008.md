# Expiration Notifications, Indexes, and Events in the Reactive Implementation

Spring Session can store a WebFlux application's `WebSession` in Redis using reactive APIs. When you only need to create, find, save, and delete sessions by session ID, the application can use `ReactiveRedisSessionRepository`. When you need to look up sessions by principal name, manage multiple login sessions for a user, or receive session creation, deletion, and expiration events, you need the indexed implementation for WebFlux: `ReactiveRedisIndexedSessionRepository`.

The indexed implementation combines three Redis mechanisms: a hash storing the session, auxiliary structures for indexing, and Redis notifications to detect session lifecycle changes. Because all operations are reactive, index queries return `Mono`, deleting multiple sessions must be composed with Reactor, and listeners can handle events with publishers. Understanding how these mechanisms coordinate helps applications manage multi-device sessions and clean up resources without blocking WebFlux processing threads.

## 1. Distinguishing the Basic Reactive Repository from the Indexed One

Spring Session provides two capability tiers for WebFlux Redis:

| Component | Primary Functionality | Principal Index | Lifecycle Events |
|---|---|---|---|
| `ReactiveRedisSessionRepository` | Create, read, save, and delete sessions by ID | No built-in index API | Does not provide the full session event support of the indexed repository |
| `ReactiveRedisIndexedSessionRepository` | CRUD by ID, index queries, and expiration/event integration | Yes | Yes, when Redis notifications are configured appropriately |

`ReactiveRedisIndexedSessionRepository` was introduced in Spring Session 3.3. On supported versions, it can be enabled via `@EnableRedisIndexedWebSession`. The standard `@EnableRedisWebSession` annotation creates the basic reactive repository. If an application needs indexes and events, using only the basic annotation will not add those capabilities automatically.

The Spring Session Redis dependency remains `spring-session-data-redis` across Spring Session lines using this module. Example indexed WebFlux configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.server.EnableRedisIndexedWebSession;

@Configuration
@EnableRedisIndexedWebSession(
        maxInactiveIntervalInSeconds = 1800,
        redisNamespace = "shop:session")
class ReactiveSessionConfiguration {
}
```

The application also needs a reactive Redis connection factory and appropriate Spring Data Redis beans. If using Spring Boot auto-configuration or a different Spring Session version, check the exact way to enable indexed `WebSession` and its configuration conditions for that version. Do not mix Servlet's `@EnableRedisIndexedHttpSession` configuration with WebFlux; the two annotations serve two different stacks.

## 2. Role of ReactiveRedisIndexedSessionRepository

`ReactiveRedisIndexedSessionRepository` implements `ReactiveSessionRepository` and `ReactiveFindByIndexNameSessionRepository`. Thus, it provides both core session operations and index queries as publishers:

```java
Mono<RedisSession> createSession();
Mono<Void> save(RedisSession session);
Mono<RedisSession> findById(String id);
Mono<Void> deleteById(String id);

Mono<Map<String, RedisSession>> findByIndexNameAndIndexValue(
        String indexName, String indexValue);
```

Concrete types and generic signatures may vary by API version, but the key characteristic is that read/query operations return `Mono` while write/delete operations return completion publishers. Never call `.block()` in a request handler to fetch synchronous results; compose publishers using `flatMap`, `map`, `then`, or `flatMapMany`.

In a typical WebFlux application, handlers interact with `WebSession`. `WebSessionManager` and `WebSessionStore` coordinate with the repository, so controllers do not need to call the repository manually for every attribute assignment. The indexed repository sits underneath that integration layer, adding principal lookup and event emission.

## 3. Redis Structures Used

The indexed repository stores sessions in a Redis hash and maintains additional keys for expiration, indexing, and events. With the default `spring:session` namespace, illustrative keys have the form:

| Key | Common Data Type | Purpose |
|---|---|---|
| `spring:session:sessions:<id>` | Hash | Session metadata and attributes |
| `spring:session:sessions:expires:<id>` | Key with TTL | Marks when the session expires so Redis emits an expiration event |
| `spring:session:sessions:expirations` | Sorted set | Tracks session IDs by expiration time so the cleanup task can touch keys on time |
| `spring:session:sessions:index:PRINCIPAL_NAME_INDEX_NAME:<principal>` | Set | List of session IDs belonging to the principal |
| `spring:session:sessions:<id>:idx` | Set | Index keys currently associated with a specific session |

Key names are implementation details and may change by namespace or version. Do not let business code depend directly on these internal structures unless strictly necessary. The repository API is the more stable abstraction layer.

For example, a session with ID `abc123` and principal `alice` might create index relationships such as:

```text
SADD spring:session:sessions:index:PRINCIPAL_NAME_INDEX_NAME:alice abc123
SADD spring:session:sessions:abc123:idx \
  spring:session:sessions:index:PRINCIPAL_NAME_INDEX_NAME:alice
```

The per-principal index set finds IDs belonging to a user. The per-session `:idx` set helps the repository know which indexes must be updated or removed when principals/attributes change or the session is deleted.

## 4. Principal Name Index

The most important built-in index is `PRINCIPAL_NAME_INDEX_NAME`. The repository uses `PrincipalNameIndexResolver` to determine the principal name from session data, typically through Spring Security's `SecurityContext`. If an application uses a custom authentication mechanism, ensure the principal name is placed in the session in a way the resolver can recognize.

When managing the principal attribute manually, you can set the index value using the constant from the reactive interface:

```java
session.getAttributes().put(
        ReactiveFindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
        principalName);
```

Use only principals authenticated on the server side. Never take an arbitrary username from a request and write it as the principal index, as that could attach a session to a client-asserted identity.

The principal index is not an authorization mechanism. It only finds sessions associated with a principal. Session listing or revocation APIs must still verify that the caller is authorized to act on that principal. For regular users, obtain the principal from `ReactiveSecurityContextHolder` or a Spring Security-verified authentication mechanism, rather than accepting a client-supplied username.

## 5. Querying a User's Sessions

`ReactiveFindByIndexNameSessionRepository` adds `findByIndexNameAndIndexValue` and the `findByPrincipalName` shortcut. The result is `Mono<Map<String, S>>`, where keys are session IDs and values are the corresponding sessions.

Example service querying a principal's sessions:

```java
@Service
class UserSessionService {

    private final ReactiveFindByIndexNameSessionRepository<? extends Session>
            sessions;

    UserSessionService(
            ReactiveFindByIndexNameSessionRepository<? extends Session> sessions) {
        this.sessions = sessions;
    }

    Mono<Map<String, ? extends Session>> findSessions(String principalName) {
        return this.sessions.findByPrincipalName(principalName);
    }
}
```

Verify API names and generic types against your exact Spring Session version. If you want to inject the implementation directly, you can use `ReactiveRedisIndexedSessionRepository`; when designing services, prefer the reactive interface to reduce implementation coupling.

A single user can have multiple sessions: a work browser, a phone, and a tablet. Index queries make it possible to display session lists or provide “log out of other devices” features without scanning the entire Redis keyspace.

## 6. Revoking Multiple Sessions by Principal

When a user chooses to “log out of all devices”, the application can look up sessions by principal and delete each ID via the reactive repository:

```java
Mono<Void> logoutAll(String principalName,
        ReactiveFindByIndexNameSessionRepository<? extends Session> sessions) {

    return sessions.findByPrincipalName(principalName)
            .flatMapMany(found -> Flux.fromIterable(found.keySet()))
            .flatMap(sessions::deleteById)
            .then();
}
```

This is asynchronous end-to-end. `flatMap` performs the deletions and `then()` turns the final result into `Mono<Void>`. If you need to bound concurrency, use `flatMap(delete, concurrency)` or process sequentially with `concatMap` depending on load and ordering needs.

In real applications:

- Derive the principal from the authenticated security context.
- Decide whether to revoke the current session too or only the other sessions.
- Bound the number of sessions returned and concurrent deletions if a user has very many sessions.
- Handle partial failures: some deletions may succeed before another fails.
- Design safe retries, since deleting an ID that no longer exists can generally be treated as having reached the desired state.

Never call `block()` to wait for all sessions to be deleted in WebFlux. Return `Mono<Void>` to the handler or service caller so it decides the response once the operation completes.

## 7. Session Expiration Mechanism in Indexed Reactive Redis

The indexed repository must retain session data long enough to process expiration events. Because Redis does not guarantee emitting an expiration notification at the exact moment a TTL hits 0, Spring Session decouples logical expiration time from when the session hash is deleted.

For a session with a 30-minute timeout, the repository may:

1. Save the session hash `spring:session:sessions:<id>`.
2. Set the session hash TTL roughly 5 minutes longer than the logical timeout so data remains readable while handling events.
3. Create `spring:session:sessions:expires:<id>` with a TTL equal to the actual inactivity interval.
4. Record the session ID in the `spring:session:sessions:expirations` sorted set, ordered by expiration timestamp.
5. When the expiration key expires, Redis emits a keyspace notification; the repository extracts the ID from the key name, cleans up related keys, and emits an event.
6. The session hash is purged after the grace period, once data is no longer needed for event handling.

```mermaid
flowchart TD
    A[Session saved] --> B[Session hash with longer TTL]
    A --> C[Expiration key with session TTL]
    A --> D[Sorted set by expiresAt]
    C --> E[Redis emits expired notification]
    E --> F[ReactiveRedisIndexedSessionRepository]
    F --> G[Read session and related indexes]
    G --> H[Emit SessionExpiredEvent]
    G --> I[Clean up related indexes/keys]
    B --> J[Hash passes grace period and is purged by Redis]
    D --> K[Cleanup task touches due keys]
    K --> E
```

The grace period duration is an implementation detail, not a universal property of every reactive repository. Do not treat a hash still present during that window as proof the session is still valid. `findById` must not return a logically expired session, even though the data key is temporarily kept for cleanup/event processing.

## 8. Why Are a Sorted Set and a Cleanup Task Needed?

Redis uses passive expiration when a key is accessed and active expiration to periodically sample expired keys. Redis does not promise that an unaccessed key will emit an expiration event immediately when its TTL expires. Waiting solely for events could delay index cleanup or event emission.

The reactive indexed repository tracks session IDs in a sorted set by expiration timestamp. A background cleanup task periodically grabs a batch of IDs that are likely expired and touches their corresponding expiration keys. If the TTL has elapsed, accessing the key triggers Redis to expire it and emit the notification. The repository does not blindly delete keys based solely on the sorted-set timestamp, because a concurrent request might have refreshed the session; touching the key so Redis checks the TTL itself reduces the risk of deleting a recently renewed session.

According to current documentation, default cleanup processes up to 100 sessions every 60 seconds. This value is an implementation default and may vary by version or configuration. If a system has high volumes of expiring sessions, monitor backlogs, cleanup duration, and Redis load.

## 9. Changing the Cleanup Frequency

You can customize the repository using `ReactiveSessionRepositoryCustomizer`:

```java
@Bean
ReactiveSessionRepositoryCustomizer<ReactiveRedisIndexedSessionRepository>
reactiveSessionRepositoryCustomizer() {
    return repository -> repository.setCleanupInterval(Duration.ofSeconds(30));
}
```

This example shortens the cleanup interval to 30 seconds. A shorter interval can detect expirations sooner, at the cost of more Redis touches and background work. Choose a value based on session count, acceptable delay, and Redis load.

You can disable the default cleanup task:

```java
@Bean
ReactiveSessionRepositoryCustomizer<ReactiveRedisIndexedSessionRepository>
reactiveSessionRepositoryCustomizer() {
    return ReactiveRedisIndexedSessionRepository::disableCleanupTask;
}
```

Disable it only when the application provides an alternative cleanup mechanism responsible for processing expiration mappings. Otherwise, the sorted set can accumulate stale IDs and expiration detection/index cleanup may fail to run as expected.

Do not declare two customizer beans of the same type with conflicting configurations. If you need to set both the interval and other options, do so within the same customizer or via the mechanism supported by your version.

## 10. Redis Keyspace Notifications

The reactive indexed repository listens to Redis keyspace events to detect expired or deleted keys. Relevant channels typically look like:

```text
__keyevent@0__:expired
__keyevent@0__:del
```

When a session's expiration marker expires, the message contains the expired key name. The repository parses the key name to extract the session ID, retrieves the retained session data, updates indexes, and publishes the corresponding event.

Redis uses the `notify-keyspace-events` setting to enable notification groups. The configuration commonly used by Spring Session is `Egx`:

| Flag | Meaning |
|---|---|
| `E` | Emit keyevent notifications on `__keyevent@<db>__:<event>` channels |
| `g` | Generic commands group, including `DEL` operations |
| `x` | Key expiration events (`expired`) |

You can check the setting via Redis CLI if administrative privileges permit:

```text
CONFIG GET notify-keyspace-events
```

Not every managed Redis service allows applications to run `CONFIG SET`. On locked-down Redis deployments, administrators must enable keyspace notifications in the control plane or service settings. When managed externally, you can prevent Spring Session from attempting to alter Redis configuration using this bean:

```java
@Bean
ConfigureReactiveRedisAction configureReactiveRedisAction() {
    return ConfigureReactiveRedisAction.NO_OP;
}
```

`NO_OP` only disables automatic configuration. It does not enable notifications by itself. If administrators have not configured `Egx`, listeners may miss required notifications and expiration/deletion events will not work properly.

## 11. Lifecycle Events Emitted

The reactive indexed repository can publish the following application events:

| Event | When It Occurs | Example Purpose |
|---|---|---|
| `SessionCreatedEvent` | A new session is created | Record new session, update metrics |
| `SessionDeletedEvent` | A session is actively deleted | Revoke auxiliary resources after logout |
| `SessionExpiredEvent` | A session expires | Clean up auxiliary state, close related connections |

`SessionDeletedEvent` and `SessionExpiredEvent` are subtypes of `SessionDestroyedEvent`. An important example is WebSocket integration: when a session is destroyed, WebSocket connections tied to that session can be closed so they do not persist after logout or expiration.

You can listen with `@EventListener` using reactive processing:

```java
@Component
class ReactiveSessionEventListener {

    private final SessionAuditService auditService;

    ReactiveSessionEventListener(SessionAuditService auditService) {
        this.auditService = auditService;
    }

    @EventListener
    Mono<Void> onCreated(SessionCreatedEvent event) {
        return this.auditService.recordCreated(event.getSessionId());
    }

    @EventListener
    Mono<Void> onDeleted(SessionDeletedEvent event) {
        return this.auditService.recordDeleted(event.getSessionId());
    }

    @EventListener
    Mono<Void> onExpired(SessionExpiredEvent event) {
        return this.auditService.recordExpired(event.getSessionId());
    }
}
```

This example assumes `SessionAuditService` provides reactive methods and that your version's event API exposes `getSessionId()`. Listeners should process asynchronously without calling `.block()`. For critical business actions, use durable recording and proper error handling rather than relying solely on in-memory callbacks.

## 12. Creation Events and Deletion/Expiration Events Use Different Channels

Session creation events are broadcast over Spring Session's Redis Pub/Sub channel. Deletion and expiration events are detected from Redis keyspace notifications. Therefore, distinguish between:

- **Spring Session Redis Pub/Sub:** delivers notifications about newly created sessions.
- **Keyspace notifications:** Redis notifies that a key has expired or been deleted.
- **Spring application events:** events translated by the repository into `SessionCreatedEvent`, `SessionDeletedEvent`, or `SessionExpiredEvent` inside the application.

Events are not a durable queue. Redis Pub/Sub and keyspace notifications do not buffer messages for offline subscribers to replay upon reconnecting. If an instance loses its connection at the moment an event is emitted, listeners on that instance may miss the event.

When running multiple instances, every instance may subscribe to the same channels and receive the same event. If every instance executes the same side effect, duplicate processing can occur. Design listeners to be idempotent—for instance, using an event ID or business key to avoid duplicate audit records—or route critical tasks to a queue/outbox with explicit delivery and acknowledgment.

Never rely on session events as the sole mechanism for business logic requiring exactly-once semantics, billing, or guaranteed delivery. Events suit best-effort cleanup, metrics, and lifecycle reactions; critical business data needs dedicated persistence.

## 13. Impact of Redis Cluster and Managed Redis

Keyspace notifications and Pub/Sub depend on how Redis is deployed and how clients subscribe. In Redis Cluster, notifications may be emitted on the node owning the key; a subscriber or configuration listening to only one node can miss events emitted from other nodes. Managed services may also restrict keyspace configuration, Pub/Sub, or administrative commands.

Before deploying the indexed repository on Redis Cluster or managed services:

- Verify the subscription mechanism receives events from all relevant nodes.
- Confirm `notify-keyspace-events` is enabled properly on nodes/primaries per the provider's guidance.
- Test failover, reconnect, and subscription recovery.
- Monitor counts of expired sessions whose indexes or auxiliary resources have not yet been cleaned up.
- Schedule periodic reconciliation tasks if operational requirements need detection of orphaned auxiliary data.

Do not assume a standalone Redis test fully proves cluster behavior. Test on a topology close to production.

## 14. Common Errors and Diagnostics

| Symptom | Possible Cause | Investigation Path |
|---|---|---|
| Cannot find sessions by principal | Using basic reactive repository or principal index not created | Verify `@EnableRedisIndexedWebSession`, Spring Session version, and principal resolver |
| `findByPrincipalName` returns empty map | `SecurityContext` missing from session or custom auth omits index attribute | Inspect session attributes and server-side principal name |
| Not receiving `SessionExpiredEvent` | Keyspace notifications disabled, listener not subscribed, or managed Redis blocks config | Check `notify-keyspace-events`, `ConfigureReactiveRedisAction`, and connection logs |
| Events arrive late | Redis active expiration and cleanup task run asynchronously | Check cleanup interval, expirations sorted set, and Redis load |
| Index still holds expired session IDs | Cleanup/event missed or subscriber disconnected | Check keyspace events, cleanup task, and reconcile indexes |
| Multi-device logout leaves some sessions | Some delete commands failed mid-way or concurrency too high | Log outcome per ID, retry safely, and cap concurrency |
| Listener processes same event multiple times | Multiple instances subscribed or application-level retries | Design for idempotency and track event correlation |
| App works, but zero events fire | Basic `@EnableRedisWebSession` enabled instead of indexed | Inspect the actual repository bean |

When debugging, use bounded `SCAN` to inspect keys rather than `KEYS *` on production Redis. Never log raw session IDs. Monitor connection/subscription state, received event counts, listener processing time, handler errors, index sizes, and ID counts in the expirations sorted set.

## 15. Testing Indexes, Expiration, and Events

Tests should run against real Redis or a compatible Redis environment, because mocked repositories do not verify keyspace notifications, TTLs, and Pub/Sub.

**Testing the principal index:**

1. Create two `WebSession` instances for the same authenticated principal.
2. Verify the repository writes the principal index.
3. Call `findByPrincipalName` and verify both session IDs appear.
4. Delete one session and verify it disappears from index results.
5. Change the principal or update `SecurityContext` per real flows and verify old indexes are updated.

**Testing expiration:**

1. Create a session with a short timeout.
2. Verify the session is still found before expiration.
3. Wait past the timeout and verify `findById` does not return the expired session.
4. Inspect the expiration marker, session hash, and sorted set if diagnosing.
5. Verify the cleanup task triggers expired key processing and indexes are cleaned up.

**Testing events:**

1. Create a session and verify `SessionCreatedEvent`.
2. Call invalidate/delete and verify `SessionDeletedEvent`.
3. Let a session expire naturally and verify `SessionExpiredEvent`.
4. Disable notifications in a test environment to observe how the system behaves when events do not arrive.
5. Disconnect the subscriber, restore the connection, and confirm business logic does not depend on replaying lost events.
6. Run multiple instances subscribing together and verify listeners are idempotent when receiving the same event.

In reactive tests, use `StepVerifier`, `WebTestClient`, and asynchronous assertions rather than arbitrary `.block()` calls in application code. Tests may use bounded timeouts and polling to await events/cleanup since Redis does not emit expiration notifications at the exact millisecond TTL reaches 0.

## 16. When Should You Use the Reactive Indexed Repository?

Choose `ReactiveRedisIndexedSessionRepository` when a WebFlux application needs one or more of the following:

- Looking up sessions by principal to manage multi-device logins.
- Revoking all sessions for a user or a group of sessions by a supported index.
- Receiving creation, deletion, and expiration events to clean up related resources.
- Integrating session lifecycles with WebSockets or other auxiliary resources.
- Using reactive APIs end-to-end without blocking threads.

If the application only needs lookups by session ID and does not use indexes or events, the basic reactive repository can be simpler. The indexed repository maintains additional Redis sets, sorted sets, Pub/Sub, and keyspace subscriptions; these capabilities come with memory, write, cleanup, and operational costs.

## 17. Official Documentation for Version Reference

Reactive indexed classes and configurations were added in specific Spring Session versions. When deploying or upgrading, check documentation for the exact release line in use:

- [Reactive Redis Indexed Configurations](https://docs.spring.io/spring-session/reference/configuration/reactive-redis-indexed.html)
- [ReactiveRedisIndexedSessionRepository API](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/data/redis/ReactiveRedisIndexedSessionRepository.html)
- [ReactiveFindByIndexNameSessionRepository API](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/ReactiveFindByIndexNameSessionRepository.html)

`ReactiveRedisIndexedSessionRepository` adds indexing and events to the reactive session store by maintaining auxiliary Redis structures, listening to keyspace notifications, and running a cleanup task. Using the right repository and Redis configuration enables WebFlux to look up sessions by principal, revoke multi-device sessions, and react to session lifecycles. Because events are not durable message logs, listeners should be reactive, idempotent, and backed by reconciliation mechanisms for critical business flows.
