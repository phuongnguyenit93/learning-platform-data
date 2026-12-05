# Index and Event Limitations of the Basic Repository

Redis can store session data very quickly and supports many data structures, yet the capabilities of a Spring Session repository depend on which implementation the application uses. The basic Redis repository focuses on operations by session ID: create, read, save, and delete a session. It does not inherently provide all query features or lifecycle events that a session management system might need.

When you need to find all sessions belonging to a user, implement log-out-from-all-devices, or react when a session expires, you must distinguish the basic `SessionRepository` contract from a repository that supports indexes and events. This lesson explains those limitations, how to identify the active implementation, and the options when an application needs broader capabilities.

## 1. What Can the Basic Repository Do?

The `SessionRepository<S extends Session>` contract centers on four operations:

```java
public interface SessionRepository<S extends Session> {
    S createSession();
    void save(S session);
    S findById(String id);
    void deleteById(String id);
}
```

These are operations on a known ID. The application can create a session, store attributes, restore the session when given an ID, and delete the session upon logout. With Redis, the implementation maps sessions into Redis data structures and manages expiration according to configuration.

This contract does not define a general API to:

- Find every session belonging to a user or principal.
- List all currently active sessions.
- Search sessions by an arbitrary attribute.
- Receive lifecycle notifications through a unified event mechanism.
- Execute analytical queries or filter sessions by multiple criteria.

That does not mean Redis cannot store indexes or publish notifications. Redis has sets, sorted sets, hashes, Pub/Sub, and keyspace notifications. The limitation lies in the features provided by the repository implementation and how it uses those primitives.

## 2. RedisSessionRepository and RedisIndexedSessionRepository

Spring Session offers Redis implementations with different feature scopes. The key distinction is between the simple `RedisSessionRepository` and the index-capable `RedisIndexedSessionRepository`.

| Capability | `RedisSessionRepository` | `RedisIndexedSessionRepository` |
|---|---|---|
| Create, read, save, delete by ID | Yes | Yes |
| Look up sessions by principal name | Does not provide this index feature | Yes, via the index lookup API |
| Supports `FindByIndexNameSessionRepository` | No | Yes |
| Publishes Spring Session lifecycle events | Does not support session events like the indexed repository | Supports events per configuration and Redis mechanisms |
| Requires Redis keyspace notifications for expiration events | Not required for basic repository functionality | Requires appropriate configuration to receive expiration events |

`RedisSessionRepository` is the leaner choice when the application only needs to retrieve sessions by ID and does not need principal queries or session event listeners. `RedisIndexedSessionRepository` maintains additional index data and supports those extended capabilities. Consequently, it incurs extra write overhead, memory usage, configuration, and operational effort.

Do not infer the implementation merely from the fact that the application connects to Redis. Inspect your Spring Session configuration, dependencies, the created repository bean, and the documentation matching your Spring Session/Spring Boot versions. Auto-configuration may select different implementations depending on version and classpath dependencies.

## 3. What Problem Does Session Indexing Solve?

A session ID is normally randomly generated and does not contain a username or principal name. If an application only has `findById(id)`, it can load a session when it already knows the ID, but it cannot ask the repository: "Find all sessions for user `alice`."

An index creates a secondary mapping from a meaningful value, such as a principal name, to one or more session IDs. With an indexed repository, the application can query sessions by index name and index value.

For example, a user logs in on a desktop browser, a phone, and a tablet. The system may hold three distinct session IDs. If you need to display a list of active sessions or log the user out of all devices, knowing only the current session ID is not enough. An index by principal name locates the matching set of sessions.

```mermaid
flowchart TD
    U[Principal: alice] --> I[Principal name index]
    I --> S1[Session ID A]
    I --> S2[Session ID B]
    I --> S3[Session ID C]
    S1 --> R[(Session records in Redis)]
    S2 --> R
    S3 --> R
```

An index does not replace session records. It is an auxiliary structure used to find IDs. Once IDs are obtained, the application still works with the corresponding sessions, and the repository remains responsible for primary storage.

## 4. The Index Lookup API

Spring Session defines `FindByIndexNameSessionRepository<S extends Session>` to add lookup by index:

```java
public interface FindByIndexNameSessionRepository<S extends Session>
        extends SessionRepository<S> {

    String PRINCIPAL_NAME_INDEX_NAME =
            FindByIndexNameSessionRepository.class.getName() + ".PRINCIPAL_NAME_INDEX_NAME";

    Map<String, S> findByIndexNameAndIndexValue(
            String indexName, String indexValue);
}
```

This snippet illustrates the idea behind the contract: beyond basic operations, the repository exposes an API returning a map from session ID to session for a given index name/value. In applications, use the framework constant `PRINCIPAL_NAME_INDEX_NAME` rather than hardcoding the index string.

Example using an indexed repository:

```java
Map<String, ? extends Session> sessions =
    indexedRepository.findByIndexNameAndIndexValue(
        FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
        "alice");

for (Map.Entry<String, ? extends Session> entry : sessions.entrySet()) {
    String sessionId = entry.getKey();
    Session session = entry.getValue();
    // Display necessary metadata or revoke the session per policy.
}
```

Here `indexedRepository` must be a bean whose type supports `FindByIndexNameSessionRepository`; the basic `RedisSessionRepository` does not satisfy this lookup contract. Do not cast the basic repository to the indexed interface to work around the limitation, because that will not materialize missing indexes or features.

## 5. How Is the Principal Name Index Populated?

To look up sessions by principal, the repository must know which principal name is associated with a session. With Spring Security integration, Spring Session can extract the principal name from the `SecurityContext` stored in the session using an appropriate resolver.

With custom authentication mechanisms, the application must ensure the principal name is placed in the session in a way the index resolver understands. A common way is to set the principal index attribute defined by Spring Session:

```java
session.setAttribute(
    FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
    principalName);
```

This illustrates supplying the index value when the application manages principal details itself. With Spring Security, prefer the built-in integration and verify the principal is actually recognized correctly. Never treat a client-submitted username as an authenticated principal.

The principal index enables querying sessions, but does not by itself prove a user is authorized to manage those sessions. Any API that lists or revokes a user's sessions must verify the current principal and their permissions on the server side. In particular, never allow a client to pass an arbitrary username to list or delete someone else's sessions.

## 6. Why Can't the Basic Repository Log Out All Devices?

Logging out of the current device usually only requires knowing the current request's session ID and calling `HttpSession.invalidate()`. When you need to log out all devices, the application must find every session ID tied to that principal and revoke each one.

The basic repository only offers `findById(id)` and has no principal index. Unless the application maintains another mapping source, it cannot directly execute the query "all sessions for alice." This is a lookup capability limitation, not a bug in session deletion.

With an indexed repository, the flow can be:

1. Identify the authenticated principal from `SecurityContext`.
2. Call `findByIndexNameAndIndexValue` with the principal index.
3. Receive the map of session IDs belonging to that principal.
4. Revoke each session via the repository API or appropriate security API.
5. Verify subsequent requests with old IDs can no longer restore sessions.

Illustrative example:

```java
Map<String, ? extends Session> sessions =
    indexedRepository.findByIndexNameAndIndexValue(
        FindByIndexNameSessionRepository.PRINCIPAL_NAME_INDEX_NAME,
        principalName);

for (String sessionId : sessions.keySet()) {
    indexedRepository.deleteById(sessionId);
}
```

In Spring Security applications, session management must also coordinate with authentication policies, events, and context invalidation. Do not use this example as a substitute for authorization checks, and decide whether the current session should be retained or also revoked.

## 7. What Are Session Lifecycle Events?

Lifecycle events allow the application to react when sessions are created, deleted, or expired. Spring Session defines application events such as:

- `SessionCreatedEvent`: a session was created.
- `SessionDeletedEvent`: a session was deleted or invalidated.
- `SessionExpiredEvent`: a session expired.

An application can register listeners:

```java
@Component
class SessionEventsListener {

    @EventListener
    public void onCreated(SessionCreatedEvent event) {
        // Record metrics for the new session.
    }

    @EventListener
    public void onDeleted(SessionDeletedEvent event) {
        // Clean up auxiliary data when the session is revoked.
    }

    @EventListener
    public void onExpired(SessionExpiredEvent event) {
        // Handle expired session state.
    }
}
```

These are in-process Spring application events. They are not a durable event log stored in Redis that can be replayed indefinitely. Receiving events depends on the repository, how it emits events, and Redis configuration. If no listener is active when an event fires, do not assume the application will receive missed events after restarting.

## 8. Event Limitations of the Basic Repository

The basic `RedisSessionRepository` does not provide session event support like `RedisIndexedSessionRepository`. Therefore, if your application relies on `SessionCreatedEvent`, `SessionDeletedEvent`, or `SessionExpiredEvent` to drive business updates, choosing the basic repository can leave listeners without expected events.

In particular, expiration events operate differently from explicit deletion events. When a session expires in Redis, Redis can emit a keyspace notification. The indexed repository subscribes to the required notifications and translates them into Spring Session events. The basic repository does not implement this full event pipeline.

Do not confuse these three concepts:

1. **TTL:** The lifetime of a key or session data in Redis.
2. **Keyspace notification:** A Redis notification emitted when certain key events occur, such as key expiration.
3. **Spring Session event:** An application event published by the repository to the application.

TTL can expire even when no business listener receives an event. A Redis keyspace notification is a Redis-level notice; only when the repository integrates with it and is configured properly does the application receive the corresponding Spring Session event.

## 9. Redis Keyspace Notifications and Configuration

`RedisIndexedSessionRepository` needs expiration notifications from Redis to detect expired sessions via the keyspace notification mechanism. Redis provides the `notify-keyspace-events` setting to enable the needed event classes. The setting commonly cited in Spring Session documentation for this flow is `Egx`:

- `E`: enable keyevent notifications.
- `g`: generic commands, including operations such as key deletion.
- `x`: key expiration events.

You can check the Redis setting using the appropriate admin command:

```text
CONFIG GET notify-keyspace-events
```

If the environment permits configuration management, the required value can be set on the Redis side according to operational policy. However, many managed Redis services restrict the `CONFIG` command. In that case, an administrator must enable keyspace notifications through the service's configuration; the Spring Session application can be configured not to attempt altering Redis settings on startup using `ConfigureRedisAction.NO_OP`.

```java
@Bean
ConfigureRedisAction configureRedisAction() {
    return ConfigureRedisAction.NO_OP;
}
```

Only use `NO_OP` when keyspace notifications are already enabled on Redis through external administration. If you disable automatic configuration while forgetting to enable notifications on Redis, sessions will still expire by TTL, yet the application will not receive expected expiration events.

Keyspace notifications carry processing overhead and can affect a shared Redis instance. Enable only the required event classes, confirm your managed service's policies, and never alter production Redis settings outside your system's operational change process.

## 10. Expiration Events Are Not a Durable Business Queue

Keyspace notifications are a notification mechanism, not a durable message queue. If a subscriber disconnects while Redis emits notifications, the application can miss events. Redis does not buffer expiration notifications for subscribers to replay after reconnecting.

Consequently, do not place critical, sole-source business logic inside a `SessionExpiredEvent` listener. For example, if session expiration must revoke permissions in another system, send an invoice, or guarantee an action runs exactly once, you need a business mechanism with appropriate durability.

Options include:

- Running a periodic reconciliation job to find overdue business records.
- Writing events to a durable message broker or transactional outbox.
- Designing listeners to be idempotent with retry/error-observability mechanisms.
- Separating critical business state from short-lived sessions.

Session events fit auditing, metric updates, auxiliary data cleanup, or best-effort reactions. Never treat them as a transaction log or an exactly-once guarantee.

## 11. When to Choose the Indexed Repository?

Choose the simple repository if the application only needs to fetch sessions by ID, wants to minimize index data, and does not need session events. Choose the indexed repository when business requirements include:

- Listing or revoking sessions by principal.
- Managing login sessions across multiple devices.
- Reacting to session creation, deletion, or expiration events.
- Integrating listeners or monitoring features built around session lifecycles.

In return, the indexed repository requires maintaining extra indexes, configuring notifications, and monitoring index consistency. Session writes can issue additional Redis commands and consume more memory. Measure actual load and pick features based on requirements, rather than enabling indexing when the application does not use it.

## 12. If You Still Need Indexes or Events While Using the Basic Repository

You can build auxiliary structures in Redis yourself, but the application becomes responsible for maintaining consistency. For example, a set can store session IDs by principal:

```text
app:session-index:principal:alice -> {session-id-1, session-id-2}
```

Whenever a session is created, its principal changes, or it is deleted or expires, the application must update both the session record and the index. If writing the session succeeds while updating the index fails—or vice versa—auxiliary data drifts out of sync. You will need atomic operations via appropriate transactions/scripts, TTL policies, stale-ID pruning, and handling for concurrent requests.

Publishing events yourself via Redis Pub/Sub also does not inherently provide durability guarantees. Pub/Sub suits immediate notifications, yet subscribers can miss messages when disconnected. If you need persisted events for later processing, choose Redis Streams, a message broker, or an outbox aligned with your durability and operational requirements.

Before building a custom index or event pipeline, weigh maintenance cost against simply using `RedisIndexedSessionRepository`. A custom structure may fit specialized query rules, but requires thorough testing for race conditions, TTLs, session deletion, and failure recovery.

## 13. Testing Indexes and Events

Tests should verify functionality against a real repository, not merely check that a listener is invoked in a unit test.

**For indexes:**

1. Create two or more sessions for the same principal.
2. Confirm `findByIndexNameAndIndexValue` returns the expected IDs.
3. Delete one session and confirm its ID no longer appears in index results.
4. Let a session expire and check that the index no longer returns an expired session as valid.
5. Verify the principal name is extracted accurately from your real authentication mechanism.

**For events:**

1. Create a session and confirm the created event is published when using a supporting repository.
2. Call invalidate/delete and check the deleted event.
3. Set a short TTL, enable keyspace notifications, and check the expired event.
4. Restart or disconnect a subscriber in a test environment to understand which events can be missed.
5. Confirm listeners are safe to run repeatedly and do not log session IDs in plaintext.

If using the basic `RedisSessionRepository`, write tests reflecting its exact scope: CRUD by ID. Do not write tests expecting it to provide principal indexes or event support that the implementation does not promise.

## 14. Decision Matrix

| Requirement | Basic Repository | Indexed Repository |
|---|---|---|
| Save and load sessions by ID | Suitable | Suitable |
| Log out the current session when ID is known | Suitable | Suitable |
| Find all sessions for a principal | No built-in index API | Has index lookup API |
| Manage sessions across multiple devices | Must build custom mapping source | Supports principal index |
| Receive session lifecycle events | Not fully supported | Supported per config and Redis notifications |
| Minimize auxiliary data and event config | Suitable | Adds index/notification overhead |

## 15. Technical Summary

The basic Redis repository focuses on storing and retrieving individual sessions by ID. The `SessionRepository` contract does not cover principal queries, session listing, or lifecycle events. `RedisIndexedSessionRepository` extends these capabilities with indexes and event integration, at the cost of extra memory, Redis operations, and keyspace notification configuration.

Before selecting a repository, determine whether the application needs per-user session management, multi-device logout, or reactions to session expiration. If so, use an implementation supporting indexes/events and test the Redis configuration. If you only need CRUD by ID, the simple repository may suffice. For workflows requiring durable event processing, use a dedicated messaging/outbox mechanism instead of relying entirely on keyspace notifications.
