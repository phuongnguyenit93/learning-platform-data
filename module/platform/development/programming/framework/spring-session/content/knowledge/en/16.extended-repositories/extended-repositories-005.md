# Verifying Servlet, WebFlux, indexing, and event support per store

Spring Session provides multiple repositories to store session state in Redis, JDBC, or in-process memory. Repositories do not all share the same capabilities. One implementation may integrate with the Servlet API via `HttpSession`, while another provides a reactive API for WebFlux; one repository supports finding sessions by principal, while another only reads by session ID; lifecycle expiration event publishing also depends on how the data store notifies the repository and how the repository cleans up data.

When selecting a store for `SPRING_SESSION`, four distinct capabilities must be verified: **Servlet**, **WebFlux**, **index**, and **lifecycle events**. The fact that a repository can store sessions does not mean it automatically supports both web stacks, principal queries, or full event publishing. This lesson explains how to distinguish these contracts, how to inspect each repository's capabilities, and how to test them before operating across multiple instances.

## 1. Four capabilities to verify

| Capability | Question to answer | Related API or mechanism |
|---|---|---|
| Servlet | Can the application continue using `HttpSession` inside the Servlet filter chain? | `SessionRepository<S>`, `SessionRepositoryFilter` |
| WebFlux | Can the application use `WebSession` with asynchronous, non-blocking storage operations that do not block the event loop? | `ReactiveSessionRepository<S>`, `WebSessionManager` |
| Index | Can sessions be looked up by principal or indexed attributes rather than only by session ID? | `FindByIndexNameSessionRepository<S>`, `IndexResolver<S>` |
| Events | Does the repository publish created, deleted, and expired events; how are they triggered and delivered to the application? | `SessionCreatedEvent`, `SessionDeletedEvent`, `SessionExpiredEvent`, datastore notifications, or cleanup jobs |

These capabilities are independent. For example, a JDBC repository may fit Servlet applications and support principal indexing without offering a native reactive API. A reactive Redis repository may fit WebFlux without necessarily having the same principal index features as the synchronous Redis repository. A store with TTL does not necessarily publish expiration events to the application either.

## 2. Distinguishing Servlet and WebFlux at the contract level

### 2.1. Servlet: SessionRepository and HttpSession

In a Spring MVC application running on a Servlet container, Spring Session places `SessionRepositoryFilter` into the Servlet filter chain. The filter reads the session ID from a cookie/header resolver, looks up the session in the repository, wraps the request so application components continue using `HttpSession`, and saves changes according to the request lifecycle.

The core synchronous contract is:

```java
public interface SessionRepository<S extends Session> {
    S createSession();
    void save(S session);
    S findById(String id);
    void deleteById(String id);
}
```

These methods return results directly or `void`. A Servlet repository can invoke synchronous JDBC or Redis clients depending on the implementation. The Servlet application does not need to know which server stores the session; it continues calling `request.getSession()`.

Example enabling JDBC sessions in a Servlet application:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.jdbc.config.annotation.web.http.EnableJdbcHttpSession;

@Configuration
@EnableJdbcHttpSession
public class JdbcHttpSessionConfiguration {
}
```

The application needs a `DataSource`, the Spring Session JDBC schema matching its version, and the Servlet filter configuration registered by Spring Session/Spring Boot. This annotation does not create a reactive repository for WebFlux.

### 2.2. WebFlux: ReactiveSessionRepository and WebSession

WebFlux applications use `WebSession` and `WebSessionManager`. Reactive repositories represent operations using Reactor `Mono`, enabling the framework to coordinate asynchronous I/O without blocking the event loop while waiting on the data store.

General contract:

```java
public interface ReactiveSessionRepository<S extends Session> {
    Mono<S> createSession();
    Mono<Void> save(S session);
    Mono<S> findById(String id);
    Mono<Void> deleteById(String id);
}
```

Example enabling Redis WebSession in a WebFlux application:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.server.EnableRedisWebSession;

@Configuration
@EnableRedisWebSession
public class RedisWebSessionConfiguration {
}
```

The application needs a reactive Redis client and a compatible `ReactiveRedisConnectionFactory`. `@EnableRedisWebSession` integrates Redis with WebFlux; it does not register `SessionRepositoryFilter` for Servlet, and WebFlux controllers should interact via `WebSession`.

### 2.3. Wrapping blocking I/O in Mono does not make it reactive

JDBC is a blocking API. Wrapping a JDBC call in `Mono.fromCallable(...)` does not make the driver non-blocking. If the publisher executes on the event loop, the JDBC operation can still block threads serving multiple requests. Blocking calls can be isolated onto a scheduler dedicated to blocking tasks, but that remains a blocking boundary with finite resources requiring appropriate timeouts and pools.

If a WebFlux application needs an end-to-end reactive session repository, choose an implementation providing `ReactiveSessionRepository` and a matching reactive driver. Do not assume that because Redis has both synchronous and reactive clients, every Redis repository works for both Servlet and WebFlux; verify the exact repository class and the contracts it implements.

## 3. What is an index and when is it needed?

Basic repositories look up sessions by ID. When an application needs to find all sessions belonging to a user, a secondary index mapping the principal name to session IDs is required.

Spring Session defines `FindByIndexNameSessionRepository<S>` with the `findByPrincipalName(String)` operation. `PRINCIPAL_NAME_INDEX_NAME` is the standard index name for principals. `IndexResolver<S>` extracts index values from a session.

Example principal query:

```java
Map<String, ?> sessions =
        sessionRepository.findByPrincipalName(principalName);
```

The result is a map with session IDs as keys and sessions as values. A user can have multiple sessions across different browsers or devices. Applications can use the index to display active logins, enforce concurrent session limits, or log out other sessions.

An index is not an authentication or authorization mechanism. Query endpoints must obtain the caller's principal from a verified `Authentication` or enforce administrative permissions before looking up another user. Never accept an arbitrary principal from a request and return session lists.

### 3.1. Principal indexing requires a trustworthy data source

With Spring Security integration, `PrincipalNameIndexResolver` can extract the name from the `SecurityContext` stored in the session. If the application uses custom authentication or does not store `SecurityContext` in the session, explicitly set the principal index attribute or provide a custom `IndexResolver`.

Principal names must be consistent between writes and queries. If one instance writes by email while another queries by internal user ID, the index will not match even on the same Redis instance. When supporting multiple tenants or multiple OIDC issuers, use an identifier unique within the right scope, typically an immutable internal user ID or a tenant/issuer-namespaced value.

## 4. What do lifecycle events mean?

Spring Session has common lifecycle events:

- `SessionCreatedEvent`: a new session is created/saved per the repository mechanism.
- `SessionDeletedEvent`: a session is explicitly deleted.
- `SessionExpiredEvent`: a session expires according to storage/logical lifetime.

Applications can listen using `@EventListener`:

```java
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.session.events.SessionCreatedEvent;
import org.springframework.session.events.SessionDeletedEvent;
import org.springframework.session.events.SessionExpiredEvent;

@Component
public class SessionLifecycleListener {

    @EventListener
    public void onCreated(SessionCreatedEvent event) {
        // Record metrics or non-sensitive audit events.
    }

    @EventListener
    public void onDeleted(SessionDeletedEvent event) {
        // Post-process when the session is explicitly deleted.
    }

    @EventListener
    public void onExpired(SessionExpiredEvent event) {
        // Record session expiration or clean up auxiliary data with retry capability.
    }
}
```

These events are Spring application events. The existence of the event classes does not mean every repository publishes all three types in every situation. Check the implementation, version, triggering mechanism, and delivery behavior when applications restart or listeners pause.

Do not rely on expiration listeners as the sole mechanism to revoke permissions or complete critical business workflows. Events can arrive late, fail to publish due to missing configuration, or be missed if sourced from non-durable Pub/Sub. Authorization must be checked on every request against a valid session and primary data sources.

## 5. Capability matrix by repository

The table below provides guidance for common implementation types. Class names, annotations, and event details can change by Spring Session version; before configuring, verify your exact dependency and the actual repository class instantiated by Spring.

| Repository / datastore | Servlet | WebFlux | Principal index | Lifecycle events |
|---|---|---|---|---|
| Redis indexed repository for Servlet | Yes, via `SessionRepository` and `SessionRepositoryFilter` | Not used directly for `WebSession` | Yes, via `FindByIndexNameSessionRepository` and `IndexResolver` | Can support create/delete/expire; Redis expiration/deletion depends on keyspace notifications and listeners |
| Redis reactive repository | Not a Servlet `HttpSession` repository | Yes, via `ReactiveSessionRepository` and `WebSessionManager` | Do not assume the same principal index as the indexed Servlet repository; check version interface/API | Event capabilities and mechanisms depend on the reactive implementation; test separately rather than inferring from Servlet |
| JDBC indexed repository | Yes, via `SessionRepository` and Servlet filter | No native reactive JDBC in standard repositories | Yes, `JdbcIndexedSessionRepository` supports principal index queries | Create/delete and expiration cleanup have distinct behaviors; do not assume per-key notifications like Redis |
| Map/in-memory repository | Yes with corresponding synchronous repository | Only when choosing a dedicated reactive implementation if provided by the version | Depends on class; do not infer from using Map | Usually only process-local events if emitted by the implementation; no cross-instance distributed events |
| Custom repository | According to implemented interfaces | According to implemented interfaces | Only if implementing the index contract and maintaining the index | Only if publisher and lifecycle/cleanup are properly implemented |

The most important step is checking the **actual interfaces**:

- `SessionRepository` for synchronous Servlet flows.
- `ReactiveSessionRepository` for reactive WebFlux flows.
- `FindByIndexNameSessionRepository` for principal index queries.
- Event support must be verified separately through documentation, configuration, and integration tests.

A single class can implement multiple interfaces, but do not guess from the datastore name. Two repositories both backed by Redis can still have different APIs and features.

## 6. Redis for Servlet: indexed repository and notifications

For Servlet applications, Spring Session Redis provides synchronous repositories. When principal session queries are needed, select the indexed repository and configure it accordingly, typically via the annotation supporting indexed Redis HTTP sessions for your Spring Session version.

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisIndexedHttpSession;

@Configuration
@EnableRedisIndexedHttpSession
public class RedisIndexedHttpSessionConfiguration {
}
```

The application needs a `RedisConnectionFactory`, cookie/session filter configuration, and compatible serializers across instances. Principal indexes are maintained by the repository; the resolver must be able to extract the principal from the session or from attributes written by the application.

Redis uses TTL to expire keys. For Spring Session to receive expiration/deletion notifications from Redis, keyspace notifications must be configured properly. The `notify-keyspace-events` flag typically needs the expiration and keyevent groups used by the implementation; the Spring Session Redis documentation for your running version specifies the required value, commonly `Egx`.

Some managed Redis services forbid applications from running `CONFIG SET`. In that case, use `ConfigureRedisAction.NO_OP` so Spring Session does not attempt to modify configuration, while administrators enable keyspace notifications on the service side. `NO_OP` does not enable notifications on its own.

```java
@Bean
ConfigureRedisAction configureRedisAction() {
    return ConfigureRedisAction.NO_OP;
}
```

If notifications are inactive, sessions still expire by TTL and cease to be read as valid sessions, but listeners may not receive the expected expiration events. Test both that requests cannot use expired sessions and that application listeners receive the events.

## 7. Redis for WebFlux: reactive repository

For WebFlux, Spring Session Redis provides a reactive repository and `WebSession` integration configuration. The application needs a `ReactiveRedisConnectionFactory` and corresponding reactive client. Controllers work with `WebSession`, while the framework manages loading/saving via `WebSessionManager`.

```java
@RestController
public class WebFluxPreferenceController {

    @PostMapping("/preferences/language")
    public Mono<String> saveLanguage(
            @RequestParam String language,
            WebSession session) {
        session.getAttributes().put("app.language", language);
        return Mono.just("saved");
    }
}
```

Never call `block()` on the event loop and do not manually call `subscribe()` inside controllers/services for fire-and-forget session saves. Return the publisher to the framework so errors and completion are bound to the response lifecycle.

Do not assume every capability of the Redis Servlet repository exists in the reactive repository. Specifically, verify to what extent your reactive implementation supports principal indexing, event publication, and expiration notifications. If the application must query sessions by principal or audit every expiration, prove that capability via concrete APIs and integration tests; if missing, consider designing a custom index/event mechanism with appropriate durability.

## 8. JDBC: Servlet, principal index, and cleanup

Standard Spring Session JDBC provides `JdbcIndexedSessionRepository`, a synchronous repository for Servlet. It stores sessions and attributes in JDBC tables while supporting lookup by principal name.

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.jdbc.config.annotation.web.http.EnableJdbcHttpSession;

@Configuration
@EnableJdbcHttpSession
public class JdbcSessionConfiguration {
}
```

The application needs a `DataSource`, a schema matching the database dialect, and the registered `SessionRepositoryFilter`. The standard JDBC repository is not a `ReactiveSessionRepository`; wrapping JDBC calls in `Mono` does not make I/O non-blocking.

Principal indexes are stored in the JDBC structures managed by `JdbcIndexedSessionRepository`. Applications can use `FindByIndexNameSessionRepository` to find sessions by principal, provided the principal is correctly determined by the resolver and index data is persisted.

JDBC cleanup typically relies on periodic scheduled queries deleting expired sessions or the repository's cleanup task. This differs from Redis per-key keyspace notifications. Do not assume every cleaned-up row automatically triggers a `SessionExpiredEvent` without checking the repository version and implementation. If business logic requires per-session expiration events, verify the event contract or build an audit/outbox mechanism resilient to restarts.

## 9. In-memory repository: useful for tests, not shared across instances

In-memory repositories can be useful for demos or testing logic, but each instance has isolated memory. If the first request hits instance A and the next hits instance B, B cannot read sessions stored in A's memory.

Key characteristics to note:

- Data is lost when the process stops or restarts.
- Sessions are not shared across instances.
- No distributed TTL or cleanup unless a specific implementation provides it.
- Principal index and event support depend on the repository class; do not infer them from the map API.
- Never use an in-memory repository as the session solution for multi-instance production.

If using a map repository in tests, explicitly note that the test validates application logic rather than proving Redis/JDBC session sharing, TTL, or event behavior.

## 10. Verifying capabilities from actual classes and beans

Before choosing a repository, inspect the implementation injected by Spring. You can use an IDE, debugger, or configuration logs to identify the bean class. In a configuration test, you can assert its type:

```java
assertThat(sessionRepository)
        .isInstanceOf(FindByIndexNameSessionRepository.class);
```

For reactive apps, verify that the configured bean implements `ReactiveSessionRepository` and that WebFlux uses it through `WebSessionManager`. Do not merely check for a bean named `sessionRepository`; a bean with that name could be a different implementation or belong to another context.

Verification checklist:

1. Determine whether the application runs Servlet or WebFlux.
2. Identify the actual repository class and the interfaces it implements.
3. Verify the factory/driver: `RedisConnectionFactory`, `ReactiveRedisConnectionFactory`, or `DataSource`.
4. Verify annotations/configurations created the expected repository, filter, or WebSessionManager.
5. Verify index contracts and resolvers if principal lookup is needed.
6. Verify event publishers/listeners, Redis notifications, or JDBC cleanup.
7. Verify Spring Session, Spring Data, and datastore client versions to avoid using APIs absent from your dependencies.

## 11. Testing Servlet and WebFlux separately

Do not use a single shared test to conclude both Servlet and WebFlux are supported. The two stacks have different request lifecycles, session APIs, and I/O models.

| Test area | Servlet | WebFlux |
|---|---|---|
| Session API | `HttpSession` | `WebSession` |
| Integration point | `SessionRepositoryFilter` | `WebSessionManager` |
| Repository contract | `SessionRepository` | `ReactiveSessionRepository` |
| Controller testing | MockMvc or embedded Servlet container | WebTestClient |
| Async checks | Test Servlet async if used | Test publisher chain and ensure event loop is never blocked |
| Multi-instance sharing | Shared repository and cookie/session ID | Shared reactive repository and cookie/session ID |

With Redis, tests must verify the factory, serialization, TTL, and live connections. With JDBC, tests must run against the actual database engine/driver because schemas, SQL dialects, isolation levels, and cleanup behavior can differ.

## 12. Testing the principal index

If the application manages sessions per user, test the entire chain from authentication to indexing:

1. Create an authenticated request with a trusted principal.
2. Confirm `SecurityContext` or the principal index attribute is saved in the session.
3. Wait for the repository to commit the session.
4. Call `findByPrincipalName` with the exact canonical principal name.
5. Verify the session ID appears in the results.
6. Log out or delete the session via the repository.
7. Query again and verify the session is no longer returned as active.
8. Test multiple sessions for the same principal, multiple tenants, and multiple instances.

Also test missing principals, anonymous users, username changes, principal case mismatches, and cases where the resolver cannot read `SecurityContext`. Never use display names or self-reported request fields as the principal index.

## 13. Testing lifecycle events

An event test must distinguish between a session expiring in the repository and a listener receiving the notification. You can test:

| Event/scenario | How to simulate | What to verify |
|---|---|---|
| Session creation | Send a request creating a session and writing attributes | Creation event is published per implementation |
| Explicit deletion | Call `invalidate()` or `deleteById` | Deletion event is published if supported by the repository |
| Expiration | Create a short-timeout session and wait/advance time | Session is no longer valid; expiration event is published if supported |
| Redis notifications disabled | Disable keyspace notifications in Redis tests | Distinguish TTL expiration from listeners missing notifications |
| Redis listener restart | Stop subscriber during expiration | Do not assume Pub/Sub replays missed notifications |
| JDBC cleanup | Let sessions expire and run cleanup | Verify rows are removed and check exact-version event behavior |
| Listener exception | Throw an exception inside a test listener | Does not corrupt session state already saved/deleted by the repository |
| Multiple instances | Listeners running on one or multiple nodes | Determine which nodes receive events and whether duplicates or drops occur |

Never use listeners to perform non-idempotent side effects without deduplication. If an event arrives multiple times, sending emails or revoking resources must use an idempotency key. If missed events cannot be tolerated by business rules, use an outbox or durable queue instead of relying solely on datastore notifications.

## 14. Event differences between Redis and JDBC

Redis and JDBC detect expiration through different mechanisms:

**Redis:** keys have a TTL. Upon expiration, Redis emits a keyspace notification if configured properly. The Spring Session listener receives the notification and can publish `SessionExpiredEvent`. Pub/Sub notifications are not durable queues; an offline subscriber can miss events. Notification arrival is also not a millisecond-exact deadline.

**JDBC:** sessions store expiration timestamps in a table. The repository can run periodic cleanup queries to delete expired rows. This is a polling/scanning mechanism rather than a per-row push notification emitted by the datastore immediately upon expiration. Whether events are published for each cleaned-up session must be verified per repository version. If auditing is mandatory, do not depend on an assumption about event delivery.

**In-memory:** expiration is typically detected when the repository inspects sessions or cleans up in-process data. When the process stops, all state and listeners are lost. It does not provide a durable distributed mechanism.

In all cases, events are merely lifecycle signals. Requests must still verify whether a session is valid; the application must never grant access based on whether a listener has executed.

## 15. Choosing a repository based on application requirements

| Requirement | Option to consider | What must be verified |
|---|---|---|
| Spring MVC/Servlet with shared Redis | Redis Servlet repository | `SessionRepository`, filter, serializer, TTL, and notifications |
| Spring MVC/Servlet with relational database | JDBC indexed repository | `SessionRepository`, schema, principal index, cleanup job, and SQL dialect |
| WebFlux needing reactive I/O | Reactive Redis repository or another reactive repository | `ReactiveSessionRepository`, reactive connection factory, and WebSession integration |
| Find all sessions per user | Repository implementing `FindByIndexNameSessionRepository` | Principal resolver, index consistency, cleanup, and authorization |
| Audit expired sessions | Repository with proven event support or dedicated event pipeline | Durability, delivery, retries, duplicates, and restart recovery |
| Simple controller tests | Mock or in-memory repository | Do not extrapolate results to distributed production behavior |
| Multi-instance execution | Appropriate Redis/JDBC/shared store | Every instance uses the same datastore, serializer, schema, principal naming, and policies |

Do not pick Redis for WebFlux if the implementation in use is synchronous. Do not pick JDBC for WebFlux expecting blocking JDBC to become non-blocking on its own. Do not pick a non-indexed repository expecting principal session lookups. Do not rely on TTL expecting full lifecycle events automatically.

## 16. Common issues and troubleshooting

| Symptom | Possible cause | What to check |
|---|---|---|
| WebFlux blocks the event loop when accessing sessions | Using JDBC or synchronous Redis client inside reactive chains | Check `ReactiveSessionRepository`, drivers, and schedulers |
| `HttpSession` is not managed by Spring Session | Filter is unregistered or running WebFlux | Check Servlet stack and `SessionRepositoryFilter` |
| WebFlux cannot see created sessions | Using Servlet repository or `WebSessionManager` is misconfigured | Use reactive repository and proper WebFlux configuration |
| `findByPrincipalName` returns empty | Repository lacks index support or principal resolver yields no value | Check interfaces, resolver, and `SecurityContext` persistence |
| Redis expires keys without emitting events | Keyspace notifications disabled or listener not running | Check `notify-keyspace-events`, listener container, and permissions |
| JDBC cleans up sessions without expected events | Cleanup query does not emit per-session events or version lacks support | Check implementation; use audit/outbox if guarantees are needed |
| Events processed multiple times | Duplicate notifications or multiple listeners/instances receiving them | Design idempotent handlers and define listener scope |
| Session index retains stale IDs | Slow index cleanup or sessions deleted outside the repository | Re-read session, inspect cleanup, and avoid direct Redis manipulation |
| In-memory tests pass but production fails to share sessions | In-memory repository exists only inside one process | Run integration tests with a shared datastore and two instances |

## 17. Pre-production verification workflow

1. Identify whether the application is Servlet or WebFlux; never mix `HttpSession` and `WebSession` arbitrarily.
2. Identify the actual repository class and the interfaces it implements.
3. Check whether the driver/factory is synchronous or reactive, along with timeouts and connection pools.
4. If principal indexing is required, verify the repository implements `FindByIndexNameSessionRepository` and the resolver extracts the right identity.
5. If events are required, verify creation/deletion/expiration events separately and how the datastore triggers them.
6. With Redis, verify TTL, keyspace notifications, and listeners; with JDBC, verify cleanup schedules and event contracts.
7. Test session create/read/update/delete against a real datastore.
8. Test principal indexing with multiple sessions and multiple instances.
9. Test events across listener restarts, datastore failures, and cleanup runs.
10. Document implementation limitations so business components do not rely on unguaranteed capabilities.

A repository is only suitable when it implements the right contract for your web stack, provides indexing if use cases require principal lookup, and offers an event mechanism meeting business reliability guarantees. Checking actual interfaces and behavior for your exact Spring Session version prevents confusing session storage, session lookup, and lifecycle notification capabilities in multi-instance deployments.
