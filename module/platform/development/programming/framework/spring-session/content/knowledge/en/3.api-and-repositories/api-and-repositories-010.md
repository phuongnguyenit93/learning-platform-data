# Capability Matrix: Expiration, Events, Indexes, and Save Policies by Repository

Spring Session provides a common API for Servlet applications to work with sessions, while the repository determines where sessions are stored and which operational capabilities accompany them. Two applications both using `HttpSession` can exhibit different behaviors regarding expired-session cleanup, user-based session lookups, event publishing, and flushing changes to the data store depending on the configured repository.

This lesson compares common repositories when deploying Spring Session with Redis, JDBC, or Map. It focuses on four questions: how expired sessions are handled, whether the repository emits lifecycle events, which indexes can be queried, and under what policy data is written to the store.

## 1. Shared API and Repository-Specific Capabilities

The foundational API is `SessionRepository<S extends Session>`. It provides operations to create, save, find, and delete sessions:

~~~java
S createSession();
void save(S session);
S findById(String id);
void deleteById(String id);
~~~

A `Session` object holds the ID, creation time, last accessed time, maximum inactive interval, and key-value attributes. When `findById` cannot find a session or the session has expired, the repository returns `null`.

Some repositories also implement `FindByIndexNameSessionRepository`. This interface adds the ability to find sessions by index name and index value; the most common case is finding sessions belonging to a principal via `findByPrincipalName`. Not every `SessionRepository` supports this lookup capability.

In a Servlet application, `SessionRepositoryFilter` connects the repository with the `HttpSession` API. Most controllers and services should continue using `HttpSession`; injecting the repository directly is better suited for session administration features, such as viewing active sessions or signing out a specific session.

Keep in mind that the shared API does not automatically supply TTLs, indexes, or events. Those capabilities depend on the implementation and configuration of the data store.

## 2. Repository Capability Matrix

| Repository | Expiration and Cleanup | Lifecycle Events | Indexes and Lookups | Save Policy |
|---|---|---|---|---|
| `MapSessionRepository` | Sessions have `maxInactiveInterval`; the supplied Map must take responsibility for purging expired sessions. No cleanup infrastructure is auto-configured. | Does not support `SessionDeletedEvent` or `SessionExpiredEvent`. | Lookup by session ID; this implementation only implements `SessionRepository`. | Saves to the Map when `save` is called. No separate `FlushMode` or `SaveMode` configuration. |
| `RedisSessionRepository` | Redis sets a TTL on the session key based on the maximum inactive interval. Expired sessions are not returned on lookup. | Does not support publishing session events. | Creates no secondary indexes; primary lookup is by session ID. | Supports `FlushMode` and `SaveMode`; defaults are typically `ON_SAVE` and `ON_SET_ATTRIBUTE`. |
| `RedisIndexedSessionRepository` | Uses TTL together with expiration marker keys and an expiration check schedule. The session hash is retained for roughly 5 minutes past logical expiration to handle events and resource cleanup. | Supports session created, deleted, and expired events via Redis message/keyspace notifications. | Indexes principal name by default; an `IndexResolver` can be configured to build additional indexes. | Supports `FlushMode` and `SaveMode`; defaults are typically `ON_SAVE` and `ON_SET_ATTRIBUTE`. |
| `JdbcIndexedSessionRepository` | Stores `MAX_INACTIVE_INTERVAL` and `EXPIRY_TIME` in the session table. Expired-session cleanup job runs every minute by default. | Does not support publishing session events. | Indexed on `SESSION_ID`, `EXPIRY_TIME`, and `PRINCIPAL_NAME`; supports lookup by principal name. | Supports `FlushMode` and `SaveMode`. JDBC operations run inside transactions; default propagation is `REQUIRES_NEW`. |

The matrix highlights three main choices with distinct characteristics:

- Choose `RedisSessionRepository` when the application only needs to save and fetch sessions by ID and wants to leverage Redis TTLs.
- Choose `RedisIndexedSessionRepository` when you need to look up sessions by principal or receive lifecycle events to manage session-bound resources.
- Choose `JdbcIndexedSessionRepository` when you want to store sessions in a relational database, use the built-in principal index, and leverage database transactions and operational tooling. Design a separate solution if business requirements demand lifecycle events.

`MapSessionRepository` is useful for testing or simple applications. You can pass in a distributed Map, though sharing, expiration eviction, and event publishing then depend on that Map and external integration; the repository itself does not add those capabilities.

## 3. Session Expiration and Cleanup Timing

### Inactivity Timeout

`maxInactiveInterval` is how long a session can remain unaccessed before expiring. The default value is typically 30 minutes. This is an inactivity timeout, not an absolute lifetime since login. Requests that continue using the session update the last accessed timestamp and extend the expiration time according to repository policy.

You can set the default timeout in Spring Session configuration or the corresponding Spring Boot properties. With annotation-based Servlet configuration, for example:

~~~java
@Configuration
@EnableJdbcHttpSession(maxInactiveIntervalInSeconds = 1800)
class SessionConfiguration {
}
~~~

If you need to adjust the timeout for a specific session, the `Session` API provides an operation to set `maxInactiveInterval`. Choose timeouts according to risk and user experience; administrative login sessions usually require a different policy from sessions storing UI preferences.

### Logical Expiration vs. Physical Data Cleanup

These two moments do not necessarily coincide. Upon logical expiration, the repository must consider the session invalid and refuse to return it. Deleting the record or key from the data store may happen later according to the cleanup mechanism.

**RedisSessionRepository** relies on the session key's TTL. When the TTL expires, Redis removes the key. The repository does not emit lifecycle events to the application.

**RedisIndexedSessionRepository** must retain session data long enough to clean up indexes and publish events. The repository creates separate expiration keys with the logical expiration time; the session hash may be kept for roughly 5 additional minutes. `findById` still does not return a logically expired session, even though the hash may temporarily remain for cleanup. The repository also tracks expiration times by minute buckets and runs a background task touching expiration keys so Redis emits notifications when keys have expired without Redis actively scanning them yet.

**JdbcIndexedSessionRepository** records the expiration timestamp in the `EXPIRY_TIME` column. A cleanup task runs every minute by default to delete expired sessions along with their associated attributes. You can change the schedule via the `cleanupCron` attribute on `@EnableJdbcHttpSession` or the corresponding Spring Boot property. For example, the expression below runs at the top of every minute:

~~~java
@Configuration
@EnableJdbcHttpSession(
    maxInactiveIntervalInSeconds = 1800,
    cleanupCron = "0 * * * * *"
)
class SessionConfiguration {
}
~~~

The cleanup task primarily manages leftover rows in the table. Do not use the job's execution time to make access control decisions: the application must treat expired sessions as invalid even before the row is physically removed.

**MapSessionRepository** provides no cleanup job. Its API documentation specifies that the passed-in Map is responsible for purging expired sessions. If using a standard `ConcurrentHashMap`, build your own cleanup mechanism or limit its use to short-lived tests.

### Cookies Are Not Repository TTLs

The session cookie determines how long the browser retains and sends the session ID. The repository TTL determines whether the server still accepts that session. The two settings are related yet independent:

- Cookie still valid while the session in Redis/JDBC has expired: the server finds no valid session and the authentication flow must handle re-authentication.
- Browser deletes the cookie before the session expires: server-side session data may remain until TTL or cleanup removes it.
- Giving the cookie a longer lifetime does not keep the server-side session alive longer.

When designing authentication, align cookie lifetime, Servlet/Spring Session timeout, and re-authentication policies.

## 4. Lifecycle Events: Which Repositories Can Publish Them?

Events commonly of interest include:

- `SessionCreatedEvent`: a session was created.
- `SessionDeletedEvent`: a session was explicitly deleted.
- `SessionExpiredEvent`: a session expired.
- `SessionDestroyedEvent`: general parent event for scenarios where a session is destroyed; the deleted and expired events are concrete subtypes.

Among the repositories in this lesson, `RedisIndexedSessionRepository` is the option supporting lifecycle events. `RedisSessionRepository` and `JdbcIndexedSessionRepository` do not support publishing session events in their current implementations. `MapSessionRepository` also does not publish `SessionDeletedEvent` or `SessionExpiredEvent`.

You can listen for events in Spring using `@EventListener`:

~~~java
@Component
public class SessionLifecycleListener {

    @EventListener
    public void onCreated(SessionCreatedEvent event) {
        // Record new session or update operational metrics.
    }

    @EventListener
    public void onDeleted(SessionDeletedEvent event) {
        // Clean up auxiliary resources attached to the deleted session.
    }

    @EventListener
    public void onExpired(SessionExpiredEvent event) {
        // Clean up auxiliary resources attached to the expired session.
    }
}
~~~

### Prerequisites for Receiving Events from Redis

With the indexed repository, Spring Session registers a listener to receive messages from Redis. To receive deletion and expiration events, Redis must enable keyspace notifications for generic commands and expired events. A common configuration is:

~~~text
CONFIG SET notify-keyspace-events Egx
~~~

When using the indexed configuration annotation, Spring Session can configure the required keyspace notifications automatically if Redis permits the configuration command. On managed Redis or hardened environments where the `CONFIG` command is disallowed, the application can provide `ConfigureRedisAction.NO_OP` and ask administrators to configure notifications on Redis directly.

Do not treat Redis expiration events as a second-accurate clock. Redis does not guarantee emitting an event at the exact moment a TTL ends if the key has not been accessed; Spring Session's expiration store and background task help make event timing more predictable. In Redis Cluster, verify node-level subscription limitations in your version, because events from other nodes may not reach the listener and related indexes might not be cleaned up.

Events delivered over Redis Pub/Sub serve lifecycle handling, not durable business queues. Listeners can miss messages if the application loses connectivity. Therefore:

- Keep listeners idempotent: receiving the same event multiple times must not corrupt state.
- Keep listeners short and avoid running long work directly on the message-receiving thread.
- Never rely on session events as the sole proof for transactions, auditing, or business obligations.
- When guaranteed processing is required, persist state in a database or emit business events via an outbox/durable queue.

## 5. Indexes and Session Lookups

### The Principal Name Index

A frequent administrative requirement is viewing how many browsers or devices a user is logged in on, then letting them sign out a specific session. This is why `FindByIndexNameSessionRepository` exists.

Example:

~~~java
@Service
public class SessionAdministration {

    private final FindByIndexNameSessionRepository<? extends Session> sessions;

    public SessionAdministration(
            FindByIndexNameSessionRepository<? extends Session> sessions) {
        this.sessions = sessions;
    }

    public void logoutSession(String principalName, String sessionId) {
        Map<String, ? extends Session> userSessions =
                sessions.findByPrincipalName(principalName);

        if (userSessions.containsKey(sessionId)) {
            sessions.deleteById(sessionId);
        }
    }
}
~~~

This example checks that the session ID belongs to the principal before deleting it. In real applications, permission to call administrative actions and how the principal is determined must be protected at the service/controller layer; never allow users to submit arbitrary session IDs to delete without authorization checks.

`RedisIndexedSessionRepository` and `JdbcIndexedSessionRepository` implement `FindByIndexNameSessionRepository`. `RedisSessionRepository` and `MapSessionRepository` do not provide principal lookups through this API.

### Redis: Customizable Indexes

`RedisIndexedSessionRepository` uses `PrincipalNameIndexResolver` by default to build the principal name index. The repository maintains sets of session IDs keyed by index value so lookups avoid scanning every session.

You can configure a custom `IndexResolver` when the application needs another index, such as a tenant ID or a normalized identifier attribute. Extra indexes increase the number of Redis structures that must be updated and cleaned up. Create indexes only for genuinely needed operational queries; do not turn every session attribute into an index.

### JDBC: Indexes from the Relational Schema

Spring Session JDBC's default schema splits session metadata and attributes across two tables:

- `SPRING_SESSION` stores the internal primary ID, session ID, creation time, last access time, max inactive interval, expiry time, and principal name.
- `SPRING_SESSION_ATTRIBUTES` stores each attribute per session, typically as a serialized byte array.

For PostgreSQL, the key default indexes look like:

~~~sql
CREATE UNIQUE INDEX SPRING_SESSION_IX1 ON SPRING_SESSION (SESSION_ID);
CREATE INDEX SPRING_SESSION_IX2 ON SPRING_SESSION (EXPIRY_TIME);
CREATE INDEX SPRING_SESSION_IX3 ON SPRING_SESSION (PRINCIPAL_NAME);
~~~

The `SESSION_ID` index speeds up finding a specific session; `EXPIRY_TIME` supports cleanup; `PRINCIPAL_NAME` supports querying a user's sessions. The attributes table has a composite primary key on the internal session ID and attribute name, allowing individual attributes to be saved/updated separately.

`JdbcIndexedSessionRepository` does not automatically index every attribute inside `SPRING_SESSION_ATTRIBUTES`. If you need queries by tenant or custom attributes, you must design an appropriate schema and SQL queries, or maintain a dedicated lookup table. Do not assume adding an attribute to `HttpSession` makes it efficiently queryable in SQL.

## 6. Save Policies: FlushMode and SaveMode

These two concepts address two distinct questions:

- `FlushMode` decides **when** changes are written to the store.
- `SaveMode` decides **which attributes** are considered in need of writing.

Both Redis and JDBC repositories support these two modes. Defaults are typically `FlushMode.ON_SAVE` and `SaveMode.ON_SET_ATTRIBUTE`.

### FlushMode

| Mode | Behavior | When to Consider |
|---|---|---|
| `ON_SAVE` | Writes when `SessionRepository.save(session)` is called; in a web request, typically close to when the response is committed. | Suitable default for most Servlet requests, minimizing write round-trips. |
| `IMMEDIATE` | Writes to the store as soon as possible after a session-mutating operation. | When changes must become visible sooner across requests, accepting extra I/O operations. |

`IMMEDIATE` does not create an atomic business transaction. It only changes when the session is written to the repository. If you must synchronize a session update with an order or payment change, design transactions and consistency at the business layer.

### SaveMode

| Mode | Attributes Written | Impact |
|---|---|---|
| `ON_SET_ATTRIBUTE` | Attributes explicitly set or changed via session operations. | Writes less data; reduces the risk of parallel requests overwriting unrelated attributes. |
| `ON_GET_ATTRIBUTE` | Like `ON_SET_ATTRIBUTE`, plus attributes that were read. | Helpful if code reads an object and mutates it in place without calling `setAttribute` again. |
| `ALWAYS` | Writes all attributes on every save. | Simple, but increases write volume and raises the risk of overwriting changes from parallel requests. |

Example: a controller retrieves a list from the session and appends an item to that same object. Under a policy tracking only set operations, the repository may not notice the attribute changed if code does not call `setAttribute` again. A clearer approach is to create a new value or re-set the attribute after modifying it:

~~~java
@SuppressWarnings("unchecked")
List<String> recentItems =
        (List<String>) session.getAttribute("app.recentItems");

List<String> updated = new ArrayList<>(
        recentItems == null ? List.of() : recentItems);
updated.add(itemId);

session.setAttribute("app.recentItems", updated);
~~~

In environments with concurrent requests, `ON_SET_ATTRIBUTE` is usually a good starting point. `ON_GET_ATTRIBUTE` and especially `ALWAYS` increase the chance that one request overwrites newer changes with an older snapshot. No save mode replaces locks, optimistic locking, or transactions for business data requiring atomicity.

### Illustrative Configuration

Redis indexed:

~~~java
@Configuration
@EnableRedisIndexedHttpSession(
    maxInactiveIntervalInSeconds = 1800,
    redisNamespace = "shop:session",
    flushMode = FlushMode.ON_SAVE,
    saveMode = SaveMode.ON_SET_ATTRIBUTE
)
class RedisSessionConfiguration {
}
~~~

JDBC:

~~~java
@Configuration
@EnableJdbcHttpSession(
    maxInactiveIntervalInSeconds = 1800,
    cleanupCron = "0 * * * * *",
    flushMode = FlushMode.ON_SAVE,
    saveMode = SaveMode.ON_SET_ATTRIBUTE
)
class JdbcSessionConfiguration {
}
~~~

In a Servlet application, choose one repository as the primary session source. Do not enable two configurations simultaneously to manage the same `HttpSession`. When using Spring Boot, property names and auto-configuration behavior can vary by version; verify against the Spring Boot/Spring Session versions managed in your project's dependency BOM.

## 7. Serialization Policies and Data Durability

Save policies are not the same as data format and crash durability.

### Redis

The Redis repository stores each session as a Redis structure, typically a hash. Java attributes must be serialized. Spring Session Redis's default configuration uses Java serialization; you can substitute a custom `RedisSerializer` via a bean named `springSessionDefaultRedisSerializer`.

If multiple instances or multiple applications read the same sessions, they must stay compatible on serializer, class names, and attribute structure. Changing a class or data type while older sessions remain in the store can cause deserialization failures. Dedicated namespaces isolate keys across applications sharing a Redis instance.

Whether Redis preserves data across restarts depends on Redis persistence, replication, and operational policies such as RDB/AOF. Spring Session does not determine these policies itself.

### JDBC

By default, the JDBC repository converts attributes into byte arrays, typically via Java serialization, and stores them in the attributes table. You can customize `ConversionService` to use another format such as JSON; if using a database-specific JSON column type, adjust column types and insert/update SQL statements accordingly.

Spring Session's JDBC operations execute inside transactions. Default transaction propagation is `REQUIRES_NEW` to avoid unintended interference from an active outer transaction, such as a read-only transaction. This also means session changes can commit independently of the business transaction surrounding the request. Never assume rolling back an order transaction automatically rolls back every session change.

Final durability depends on the database's transaction log, replication, backups, and recovery policies.

### Map

Map retains data only to the extent supported by the passed-in Map. With an in-memory `ConcurrentHashMap`, data is lost when the process stops. A distributed Map can add sharing and persistence, yet those properties belong to that Map's implementation, not to `MapSessionRepository` as a general guarantee.

## 8. Choosing a Repository by Operational Requirements

| Requirement | Suitable Option to Evaluate | Reason |
|---|---|---|
| Only need sessions shared across instances and looked up by session ID | `RedisSessionRepository` | Redis TTLs, simple structure, no secondary index overhead. |
| Need to view or delete all sessions by user | `RedisIndexedSessionRepository` or `JdbcIndexedSessionRepository` | Both support principal-name lookups; choose based on data store and operational needs. |
| Need to receive session created, deleted, or expired events | `RedisIndexedSessionRepository` | Has Redis event mechanism; requires configuring notifications and accepting Pub/Sub delivery characteristics. |
| Want sessions in a relational database with SQL principal queries and cleanup | `JdbcIndexedSessionRepository` | Provides schema, session/principal/expiry indexes, and JDBC transactions. |
| Need fast local tests or a simple single-process run | `MapSessionRepository` | Minimal infrastructure; must manage cleanup manually if needed and has no built-in session events. |
| Need reliable auditing or guaranteed business processing on session expiration | Design an additional durable event store | No repository in this matrix should be treated as a durable business event log. |

Do not pick a repository solely on read/write speed. Also weigh recovery capabilities, multi-device sign-out administration, cleanup costs, session lookup needs, and actions required when a session is destroyed.

## 9. Testing and Monitoring Each Capability

An integration test suite should verify real repository behavior rather than only testing controllers with `MockHttpSession`.

**Expiration checks**

- Create a session with a short timeout, wait past expiration, and confirm `findById` no longer returns a valid session.
- With JDBC, confirm cleanup deletes both the session row and its associated attribute rows after the job runs.
- With Redis indexed, distinguish logical expiration time from when the physical hash is cleaned up.
- With Map, confirm the purge mechanism supplied by the application or Map actually works.

**Event checks**

- Expect built-in events only when using a repository that supports events.
- With Redis indexed, confirm keyspace notifications, listeners, and Redis permissions work in the target environment.
- Simulate listener disconnection; ensure business logic never depends solely on an event that could be missed.
- Verify listeners handle duplicate deliveries safely.

**Index checks**

- Sign in a single principal on multiple clients and confirm lookups return the right sessions.
- Delete one session and confirm principal queries no longer return that ID.
- Test a session without a principal name to verify appropriate behavior.
- With custom Redis indexes, test both index updates when attributes change and cleanup when sessions are deleted/expired.

**Save policy and concurrency checks**

- Verify attributes modified via `setAttribute` are saved according to the selected `SaveMode`.
- If code mutates objects in place, confirm an appropriate save policy or switch to re-setting the attribute.
- Send two concurrent requests modifying the same session to observe overwrite risk.
- With JDBC, verify transactions and `FlushMode` per configuration.
- With Redis, verify the serializer reads data written by another instance.

Monitor repository read/write latency, Redis/JDBC connection errors, serialization/deserialization failures, expired sessions pending cleanup, session counts per principal when indexed, Redis subscription errors, and session payload sizes. Never log raw cookies or full session IDs; use controlled correlation identifiers.

## 10. Checks Before Going to Production

Before deploying, answer these questions:

1. Which repository is actually running? Inspect the actual bean or auto-configuration rather than guessing from dependencies alone.
2. Which timeout is in effect? Check session config, per-session timeouts, and browser cookies.
3. Is expired data cleaned up by TTL, a scheduled job, or an external Map? Who gets alerted if the job stops running?
4. Do you need to look up sessions by principal or other criteria? Which indexes exist and how are they cleaned up?
5. Are lifecycle events required? Does the repository emit them, are Redis notifications enabled, and are listeners idempotent?
6. Do `FlushMode` and `SaveMode` match the application's attribute-mutation patterns and concurrency level?
7. Are serializers and schemas compatible across instances during rolling deployments?
8. Does Redis or the database have appropriate persistence, backup, replication, and recovery policies?

A principal-based session management flow can be pictured as follows:

~~~mermaid
flowchart TD
    A[Session management request] --> B[FindByIndexNameSessionRepository]
    B --> C[Look up by principal name]
    C --> D{Does repository support indexes?}
    D -->|No| E[Cannot use principal lookup API]
    D -->|Yes| F[Receive list of session IDs]
    F --> G[Check authorization and select session]
    G --> H[deleteById]
    H --> I{Does repository support events?}
    I -->|Yes: Redis indexed| J[Publish deletion event]
    I -->|No: JDBC indexed| K[Session deleted via repository]
~~~

The capability matrix helps choose the right repository and identify the operational pieces requiring extra configuration. In Spring Session, TTLs, events, indexes, and write policies are related yet independent properties; verify each one against the running implementation rather than inferring them from the shared API name.

## References

- [Spring Session API](https://docs.spring.io/spring-session/reference/api.html)
- [Spring Session Redis Configuration](https://docs.spring.io/spring-session/reference/configuration/redis.html)
- [Spring Session JDBC Configuration](https://docs.spring.io/spring-session/reference/configuration/jdbc.html)
- [RedisIndexedSessionRepository Javadoc](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/data/redis/RedisIndexedSessionRepository.html)
- [JdbcIndexedSessionRepository Javadoc](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/jdbc/JdbcIndexedSessionRepository.html)
- [FlushMode Javadoc](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/FlushMode.html)
- [SaveMode Javadoc](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/SaveMode.html)
