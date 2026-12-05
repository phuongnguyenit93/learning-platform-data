# HttpSessionListener, Spring Session Events, and Differences Across Repositories

Servlet provides `HttpSessionListener` so applications know when a session is created or destroyed. Spring Session changes where sessions are stored and how their lifecycle is managed, so lifecycle notifications are no longer emitted solely by an in-process Servlet container. Spring Session publishes application events such as `SessionCreatedEvent`, `SessionDeletedEvent`, and `SessionExpiredEvent`; an adapter can translate the corresponding events into Servlet callbacks so legacy code can continue using listeners.

How events are published and forwarded depends on the repository in use. Redis, JDBC, and in-memory repositories differ in how they detect session expiration, their indexing capabilities, and their event distribution scope. Therefore, when writing listeners for multi-instance applications, you need to understand the event source and test against the actual repository and configuration.

## 1. HttpSession Lifecycle in Servlet

`HttpSession` is the Servlet API for storing state associated with a user across multiple requests. A session has an identifier, access timestamps, an inactivity timeout, and a set of attributes stored by the application.

`HttpSessionListener` is an interface listening to two lifecycle milestones:

- `sessionCreated(HttpSessionEvent event)` is called when a session is created.
- `sessionDestroyed(HttpSessionEvent event)` is called when a session is destroyed, for example via `invalidate()` or inactivity expiration.

Example of a simple listener:

```java
public class AccessSessionListener implements HttpSessionListener {

    @Override
    public void sessionCreated(HttpSessionEvent event) {
        HttpSession session = event.getSession();
        // Record session creation or initialize lightweight data.
    }

    @Override
    public void sessionDestroyed(HttpSessionEvent event) {
        HttpSession session = event.getSession();
        // Record session termination or release resources.
    }
}
```

The listener is not called every time a session attribute changes. `HttpSessionAttributeListener` callbacks serve specifically for adding, removing, or replacing attributes in a Servlet environment. `HttpSessionBindingListener` notifies the bound object itself when it is bound to or unbound from a session. Do not use `HttpSessionListener` to track every data operation within a session.

In a Spring Boot Servlet application, listeners can be declared as beans so the Servlet initializer registers them, or registered explicitly via `ServletListenerRegistrationBean`. For applications deployed directly on a container, you can use `@WebListener` if container annotation scanning is enabled, or declare the listener in the appropriate deployment descriptor.

## 2. Why Does Spring Session Need an Event Bridge?

Without Spring Session, the Servlet container owns the session and manages its lifecycle in the instance's memory. Thus, the container can directly invoke `HttpSessionListener`.

With Spring Session, `SessionRepositoryFilter` wraps the request and supplies an `HttpSession` managed by the repository. Data may be stored in Redis or JDBC. The session lifecycle is now tied to the repository and shared data store, not just the memory of the container handling the request.

Spring Session publishes events at the Spring `ApplicationContext` layer. To keep existing Servlet listeners working, Spring Session provides `SessionEventHttpSessionListenerAdapter`. This adapter receives Spring Session lifecycle events and converts them into `HttpSessionEvent` notifications for registered `HttpSessionListener` beans.

In a Spring Boot application configured with Spring Session in the standard way, the adapter integration is typically auto-configured when suitable listeners are present. If configuring Servlet manually or manually registering filters and listeners, verify that the adapter is actually present and wired to the required listeners. Merely creating a listener bean does not by itself prove that all events emitted by the repository are forwarded properly.

High-level flow:

```mermaid
flowchart TD
    A["Servlet Request"] --> B["SessionRepositoryFilter"]
    B --> C["SessionRepository"]
    C --> D[("Redis / JDBC")]
    D --> E["Spring Session Events"]
    E --> F["ApplicationContext"]
    F --> G["SessionEventHttpSessionListenerAdapter"]
    G --> H["HttpSessionListener"]
    F --> I["@EventListener"]
```

The adapter is a compatibility layer between Spring Session's event model and the Servlet listener API. It does not make every attribute-event type or container-specific behavior fully emulated. Use Spring Session events when you need to distinguish why a session ended or integrate cleanly with Spring's application event model.

## 3. Spring Session Lifecycle Events

Common events include:

| Event | Meaning |
|---|---|
| `SessionCreatedEvent` | The repository records a new session |
| `SessionDeletedEvent` | The session was explicitly deleted or invalidated |
| `SessionExpiredEvent` | The session expired due to inactivity timeout or store expiration policy |

`SessionDeletedEvent` and `SessionExpiredEvent` belong to the session-ending events group. When using only `HttpSessionListener`, the `sessionDestroyed` callback normally does not indicate whether the session ended due to logout or timeout. Specific Spring Session events allow distinguishing those two cases.

You can listen for these events with `@EventListener`:

```java
@Component
public class SessionLifecycleEvents {

    @EventListener
    public void onCreated(SessionCreatedEvent event) {
        String sessionId = event.getSession().getId();
        // Record new session.
    }

    @EventListener
    public void onDeleted(SessionDeletedEvent event) {
        String sessionId = event.getSession().getId();
        // Record deleted or invalidated session.
    }

    @EventListener
    public void onExpired(SessionExpiredEvent event) {
        String sessionId = event.getSession().getId();
        // Record expired session.
    }
}
```

These examples assume your Spring Session version exposes the `getSession()` API on the corresponding events. When upgrading versions, check the actual API signatures. Do not log all session attributes or write them to audit logs; attributes may contain personal information, tokens, or sensitive data. The Session ID is also a bearer credential, so avoid logging raw IDs.

A session object can be created in memory before being saved to the repository. Therefore, do not interpret `SessionCreatedEvent` as a notification for every call to `request.getSession()` at any arbitrary point; the event is tied to the repository creating/saving the session according to the specific implementation.

## 4. Using HttpSessionListener When Servlet Code Compatibility Is Needed

An existing listener can be retained when migrating an application to Spring Session:

```java
@Component
public class LegacySessionListener implements HttpSessionListener {

    @Override
    public void sessionCreated(HttpSessionEvent event) {
        // Servlet-compatible logic when session is created.
    }

    @Override
    public void sessionDestroyed(HttpSessionEvent event) {
        // Servlet-compatible logic when session ends.
    }
}
```

In an application using Spring Session, `SessionEventHttpSessionListenerAdapter` translates `SessionCreatedEvent` and session-ending events into the corresponding callbacks. Exact integration configuration can depend on Spring Boot, Spring Session, and how listeners are registered.

If a listener is not invoked, check sequentially:

1. Whether the listener is registered with the Servlet container or the Spring Session adapter.
2. Whether the adapter was created and properly received the listeners.
3. Whether the repository in use publishes the required lifecycle events.
4. Whether the store is configured to emit expiration events.
5. Whether the application is running with the expected profile, dependencies, and repository configuration.

Do not simultaneously register multiple adapters or multiple listeners with the same side effects unintentionally. When migrating from local sessions to shared sessions, verify actual callback behavior to avoid executing a business action twice.

## 5. Differences Among Repository Types

Spring Session separates the session access API from the storage mechanism. `SessionRepository` provides basic operations such as creating, saving, finding, and deleting sessions. Some implementations add index-based lookup capabilities, typically by the user's principal name.

`FindByIndexNameSessionRepository` extends query capabilities to find sessions by index name and value. This feature is essential if the application needs to locate a user's active sessions, for example to implement logging out from all devices. Not every repository supports the same feature set.

| Repository | Storage location and scope | Indexing / querying | Events and notes |
|---|---|---|---|
| `MapSessionRepository` | In-process memory; suitable for testing or simple development | Basic feature set; do not assume principal indexing like indexed repositories | No distributed notifications across instances; data lost when process stops |
| `RedisIndexedSessionRepository` | Shared Redis; suitable for multiple instances | Supports indexing to find sessions by principal | Can emit events via Redis keyspace notifications; requires configuring and testing expiration notifications |
| `RedisSessionRepository` | Shared Redis, depending on implementation and version support | Focused on basic session operations; indexing capabilities differ from the indexed implementation | Do not assume identical indexing and event capabilities as `RedisIndexedSessionRepository` |
| `JdbcIndexedSessionRepository` | Shared relational tables; suitable when choosing JDBC | Supports lookup by principal index | Relies on database operations and expired-session cleanup; event timing and scope differ from Redis |

Class names and capabilities can vary across Spring Session versions. Before choosing an implementation, verify the actual dependency version and the contracts your application requires. Crucially, do not assume every `SessionRepository` implementation publishes all three event types or supports principal-based queries.

### 5.1. In-Memory Repository

`MapSessionRepository` stores sessions in an in-process data structure. It is convenient for unit tests, illustrative examples, and simple applications. However, two application instances have two separate memory spaces; a session created on instance A will not automatically appear on instance B.

When the process restarts, in-memory session data is lost. Consequently, this repository is unsuitable as a shared session store for a production cluster. Nor does it provide a distributed event channel for other instances to learn that a session was deleted or expired.

### 5.2. Indexed Redis Repository

`RedisIndexedSessionRepository` stores session data in Redis and maintains index structures to support lookups. For example, the application can find sessions by principal to display logged-in devices or revoke an account's sessions.

This repository can receive creation, deletion, and expiration notifications via Redis keyspace notifications. To receive expiration notifications, Redis must have the appropriate notification flags enabled. In many setups, Spring Session may attempt to configure `notify-keyspace-events`, but managed Redis services often block the `CONFIG SET` command. In that case, an administrator must configure notifications at the service level following the provider's instructions. If you explicitly disable auto-configuration behavior, ensure Redis is already pre-configured.

Expiration notifications from Redis are asynchronous. A session's TTL may expire at one moment while the listener receives the notification later. Redis keyspace notifications are also not durable queues: a disconnected subscriber can miss notifications during downtime. Therefore, do not rely solely on notifications to guarantee a critical business operation executes exactly once.

### 5.3. Non-Indexed Redis Repository

A non-indexed Redis implementation can reduce the overhead of maintaining index structures if the application only needs to look up sessions by ID. In exchange, the application does not get the same principal-based session query capabilities as the indexed repository.

Event publishing and forwarding behavior should also not be assumed identical to the indexed implementation. If your application depends on `SessionExpiredEvent` or `SessionDeletedEvent`, verify that the implementation in your version actually publishes those events and run integration tests against real Redis.

### 5.4. Indexed JDBC Repository

`JdbcIndexedSessionRepository` stores sessions and attributes in relational tables while supporting principal indexing. This is a suitable choice when the system already operates a stable relational database or prefers managing sessions within the same storage platform.

Unlike Redis, relational databases typically do not emit key-expiration notifications comparable to Redis. The JDBC repository uses queries and an expired-record cleanup mechanism depending on the implementation. Thus, when a session expiration is detected may depend on an access attempt or a cleanup schedule. Events published by one `ApplicationContext` also do not automatically broadcast to every other instance connected to the same database.

When listeners need to run across multiple instances, clearly determine which events are published on which instances. Do not rely on a local JDBC event to assume every node in the cluster has received the notification.

## 6. Redis Keyspace Notifications and Expiration Events

Redis supports keyspace notifications to emit alerts when a key is created, deleted, or expired. Spring Session can use these notifications to publish lifecycle events.

The Redis configuration property commonly referenced is `notify-keyspace-events`. A configuration needs expiration event groups and appropriate key-operation events; for instance, `Egx` is commonly used in Spring Session Redis configurations. Check the requirements of your running Spring Session and Redis versions before altering existing values, because this setting may be shared with other applications.

When using a managed Redis service:

- Verify whether the provider supports keyspace notifications.
- If the `CONFIG` command is restricted, configure via the service console or provider parameters.
- If the application is not permitted to modify Redis config at startup, configure `ConfigureRedisAction` behavior per your version's docs and ensure notifications are enabled beforehand.
- Monitor the message listener container's connection and subscription errors.
- Test actual expiration using a short TTL in an integration environment.

`SessionExpiredEvent` should not be treated as a millisecond-accurate timer. TTL determines when a key becomes eligible to expire; when Redis emits the notification and when the application receives it depend on Redis activity and subscriber connectivity.

## 7. JDBC Cleanup and Event Latency

With JDBC, expired session data is determined based on expiration timestamps stored in the database. Implementations may use check queries or periodic cleanup tasks to find and delete expired records.

This creates an operational difference compared to Redis:

- Redis has key-level TTL and keyspace notifications to signal expiration.
- JDBC uses timestamps and database queries; cleanup may run on a schedule or per repository mechanism.
- A logically expired session does not mean its physical row is deleted instantaneously.
- An event published in the `ApplicationContext` of the instance running cleanup is not automatically propagated to the `ApplicationContext` on another instance.

If the application needs post-expiration processing, identify the cleanup interval, how events are emitted, and where listeners execute. If you need guaranteed auditing or cluster-wide business state synchronization, use a dedicated durable event mechanism, such as an outbox combined with a message broker, rather than relying solely on session callbacks.

## 8. Event Distribution Scope in Multi-Instance Clusters

Spring `ApplicationContext` events are in-context events by default. Having multiple instances share Redis or a database does not automatically turn every event into a cluster broadcast.

With Redis keyspace notifications, every instance with an active matching subscription can receive the same notification from Redis. If every instance runs a listener performing the same side effect, that action can execute multiple times. This must be accounted for when listeners send notifications, release shared resources, or write audit records.

With JDBC, an event published by a repository on one instance is typically received only by listeners in that `ApplicationContext`, unless the application adds cross-node event propagation.

```mermaid
flowchart LR
    R[("Redis keyspace notification")] --> A["App A subscriber"]
    R --> B["App B subscriber"]
    A --> LA["Listener A"]
    B --> LB["Listener B"]
    DB[("JDBC database")] --> JA["Cleanup / repository on App A"]
    JA --> EA["Event in context A"]
```

Design listeners following these principles:

- Listeners should be idempotent: processing the same notification multiple times must not produce incorrect results.
- Never assume events are delivered strictly once or guaranteed never to be lost.
- Critical side effects should be protected with business locks, unique constraints, idempotency keys, or durable queues.
- If only metrics or diagnostic logs are needed, delayed or occasionally missed events during outages are acceptable provided observability has complementary data sources.
- Do not manage critical resources solely inside listeners; session events may arrive late or fail to deliver if the application shuts down.

## 9. Distinguishing Logout, Session Deletion, and Session Expiration

These three concepts are related but not synonymous:

| Scenario | Meaning | Event typically observed |
|---|---|---|
| User logs out | The application actively terminates the current session | `SessionDeletedEvent` |
| Administrator revokes session | An application or admin task deletes the session | `SessionDeletedEvent` |
| Session inactive past timeout | The session expires per storage policy | `SessionExpiredEvent` |
| Cookie deleted in browser | Browser no longer sends the ID on the next request | Does not guarantee the repository deleted the session |
| Application instance stops | A process shuts down | Does not mean the session in the shared store was deleted |

To log out properly, the application must invalidate the session server-side and delete the cookie on the response. Deleting only the cookie does not remove the session record in the repository. Conversely, deleting the session in the repository makes the old ID fail lookups even if the cookie remains in the browser.

If you need to revoke all sessions for a user, the repository must support principal-based lookups or the application must maintain a dedicated index. When using `FindByIndexNameSessionRepository`, verify that the principal index is recorded properly and multi-session deletion handles concurrent requests safely.

## 10. Designing Safe and Operable Listeners

Listeners should perform lightweight, short-running work—for example, recording a metric, updating an audit timestamp, or publishing a message to a queue. If a listener makes slow network calls synchronously inside the event-handling flow, creating or destroying sessions can stall accordingly.

Do not use session listeners to store complete user profiles or act as the primary source of business truth. Sessions are temporary state supporting request navigation; durable business data belongs in dedicated domain repositories.

Recommended practices:

1. Record only hashed IDs or non-sensitive correlation references.
2. Design idempotent handlers to withstand duplicate events.
3. Enforce retries and timeouts on external side effects.
4. Offload long tasks to a monitored executor or message broker.
5. Track counts of created, deleted, expired events, listener errors, and processing latency.
6. Run periodic reconciliation jobs if business logic needs to catch missed sessions or leaked resources.
7. Do not rely on expiration events as the sole mechanism to revoke sensitive access; requests must still validate sessions and permissions at access time.

## 11. Testing Listeners and Repository Differences

Unit testing listeners with mock events verifies handler logic, but does not prove the real repository emits events properly. Dedicated integration tests are needed for each store the application deploys.

### Testing HttpSessionListener

- Create a session via a request and verify `sessionCreated` is invoked.
- Invoke logout or `invalidate()` and verify the session-termination callback.
- Let a session expire in a short-timeout environment and check the callback after the repository detects expiration.
- Verify the adapter does not invoke the listener twice when registered through multiple mechanisms.

### Testing Redis

- Run against real Redis or a production-equivalent environment.
- Verify `notify-keyspace-events` and subscriber connectivity.
- Create, delete, and expire sessions, then observe the corresponding events.
- Temporarily disconnect the subscriber and reconnect to understand missed-notification behavior.
- Run two instances sharing Redis to determine which nodes receive events and whether listeners execute repeatedly.
- Test the principal index if the application needs to query sessions by user.

### Testing JDBC

- Create the schema using migrations matching your Spring Session version.
- Create and delete sessions via the repository, verifying changes in database records.
- Use a short timeout and trigger or wait for cleanup to verify expiration behavior.
- Run two application contexts sharing the database and determine which context receives events.
- Test principal-based queries if using `JdbcIndexedSessionRepository`.

A good test verifies business outcomes, not just whether a callback fired. For example, upon receiving a logout event, the old session must genuinely no longer be accepted on another instance.

## 12. Choosing Listeners and Repositories by Need

Use `HttpSessionListener` when compatibility with existing Servlet code is required and you only need high-level session creation/termination notifications. Use Spring Session events when you need to distinguish creation, deletion, and expiration, or integrate with the repository and `ApplicationContext`.

Choose a repository based on data and operational needs:

- Choose an in-memory repository for tests or simple single-process applications.
- Choose indexed Redis when you need a high-speed shared store, principal-based session queries, and can configure keyspace notifications.
- Choose a non-indexed Redis repository when you only need operations by session ID and your version supports it; explicitly verify event-emission capabilities.
- Choose indexed JDBC when you want relational database storage and principal-based session lookups; test the cleanup schedule alongside event scope.

Before deployment, confirm that listeners are registered properly, the Servlet adapter is present where needed, which event types the repository emits, and whether side effects can be invoked multiple times. In multi-instance systems, session lifecycle events are valuable signals for observability and coordination, while critical business workflows still require storage and messaging mechanisms with appropriate durability guarantees.
