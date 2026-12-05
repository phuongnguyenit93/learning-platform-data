# SessionCreatedEvent, SessionDeletedEvent, and SessionExpiredEvent

Spring Session can publish lifecycle events when a session is created, deleted, or expired. With indexed Redis, these events let an application observe session changes even though data is stored outside the memory of any single Spring instance. They are useful for activity tracking, updating auxiliary state, and triggering post-session cleanup.

The three events to distinguish are `SessionCreatedEvent`, `SessionDeletedEvent`, and `SessionExpiredEvent`. They represent different moments in the session lifecycle. An event is a notification that a change has happened; it does not replace creating, deleting, or validating sessions. When operating multiple instances, you need to understand event emitters, Redis keyspace notification configuration, and delivery reliability limits.

## 1. The Role of Session Lifecycle Events

A session may be created by one request, used by many subsequent requests, and eventually end because the user logs out, an administrator revokes it, or its inactivity timeout elapses. With Spring Session Redis, session data lives in Redis and can be accessed from multiple application instances.

Observing only a single instance's memory would miss session changes happening across the shared repository. Spring Session publishes application events so business code can react to lifecycle transitions.

| Event | When It Fires | Meaning |
| --- | --- | --- |
| `SessionCreatedEvent` | A new session is created and saved | A new session has started |
| `SessionDeletedEvent` | A session is explicitly deleted or invalidated | The session ended via deletion |
| `SessionExpiredEvent` | A session expires according to its timeout policy | The session ended due to timeout |

Events can carry the `Session` object, allowing listeners to read its ID or needed attributes. Read only the data strictly required for the task. Never write session IDs, cookies, tokens, or full session attributes to logs, as those values could grant session access or expose user data.

## 2. SessionCreatedEvent

`SessionCreatedEvent` is published when the repository creates a new session. Common situations that trigger session creation include:

- A controller calls `request.getSession()` when the request has no valid session yet.
- A security component creates a session to store `SecurityContext` or authentication state.
- A multi-step stateful feature requests session storage.
- The application creates a session explicitly via `SessionRepository`.

Not every HTTP request creates a session. If a controller calls `request.getSession(false)` to check for an existing session, a request without a session will not automatically create one.

The application can listen for the event to count new sessions, initialize auxiliary data, or update metrics:

~~~java
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.session.Session;
import org.springframework.session.events.SessionCreatedEvent;

@Component
class SessionCreatedListener {

    @EventListener
    void onSessionCreated(SessionCreatedEvent event) {
        Session session = event.getSession();

        // Use only non-sensitive information needed for the task.
        String sessionId = session.getId();
        recordSessionCreationWithoutExposingId(sessionId);
    }

    private void recordSessionCreationWithoutExposingId(String sessionId) {
        // For example: increment a metric or emit a protected reference code.
    }
}
~~~

This example illustrates receiving the event. In a real application, never put raw session IDs in logs or metric labels. Metric labels that vary per session cause unbounded cardinality; use aggregate counters instead of attaching session IDs as metric tags.

`SessionCreatedEvent` does not mean a user has logged in successfully. A session can be created by an anonymous request, a public page, or an unauthenticated feature. If you need authentication status, inspect security state properly; never infer login from session creation events alone.

## 3. SessionDeletedEvent

`SessionDeletedEvent` indicates that a session was explicitly deleted. The most common causes are calling `HttpSession.invalidate()`, user logout, or an administrative flow actively revoking a session.

Example:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class LogoutController {

    @PostMapping("/logout")
    void logout(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session != null) {
            session.invalidate();
        }
    }
}
~~~

In applications using Spring Security, let the configured logout flow handle session invalidation and cookie removal. The snippet above only demonstrates basic Servlet invalidation; it does not replace Spring Security's logout, CSRF, and security handler configuration.

A listener can use `SessionDeletedEvent` to update auxiliary state:

~~~java
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.session.events.SessionDeletedEvent;

@Component
class SessionDeletedListener {

    @EventListener
    void onSessionDeleted(SessionDeletedEvent event) {
        // Clean up auxiliary data associated with the session if required by business logic.
        // Do not assume events are delivered exactly once across the cluster.
    }
}
~~~

Deleting the session in the repository and clearing the cookie in the browser are two separate steps. The repository must invalidate the session so the old ID can no longer access data. The logout response must clear the cookie using the exact name, `Path`, and `Domain` so the browser stops sending the old ID. Clearing only the client cookie without deleting the server session leaves a live session behind if the ID was leaked.

## 4. SessionExpiredEvent

`SessionExpiredEvent` indicates that a session expired under its time policy, typically its idle timeout. With Spring Session Redis, expiration is tracked in Redis; when the expiration key expires, Redis can emit a keyspace notification so Spring Session detects it and publishes the event.

Example listener:

~~~java
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.session.events.SessionExpiredEvent;

@Component
class SessionExpiredListener {

    @EventListener
    void onSessionExpired(SessionExpiredEvent event) {
        // Update aggregate metrics or auxiliary state.
        // Avoid treating event receipt time as the exact expiration instant.
    }
}
~~~

Expiration differs from explicit deletion. A user may perform no logout action at all; the session still ends once its configured inactivity period or TTL is exceeded. Upon receiving an expiration event, the application can record expired session metrics, clean up auxiliary state, or prompt re-authentication on the next request.

Redis does not guarantee that expiration notifications fire at the exact millisecond TTL reaches zero. Event delivery depends on Redis's expiration scanning and processing mechanisms; notifications can arrive late. Therefore, never use `SessionExpiredEvent` as a precision clock for business deadlines or time-critical transactions.

## 5. Handling Multiple Events in One Component

You can group listeners in a single component when the tasks share a common responsibility:

~~~java
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.session.events.SessionCreatedEvent;
import org.springframework.session.events.SessionDeletedEvent;
import org.springframework.session.events.SessionExpiredEvent;

@Component
class SessionLifecycleListener {

    @EventListener
    void created(SessionCreatedEvent event) {
        // Record the new session.
    }

    @EventListener
    void deleted(SessionDeletedEvent event) {
        // Handle explicitly deleted session.
    }

    @EventListener
    void expired(SessionExpiredEvent event) {
        // Handle expired session.
    }
}
~~~

Separating handlers by event type keeps code readable and avoids confusing logout with timeout. If both cases need auxiliary data cleanup, call a shared helper while preserving distinct cause metadata for auditing and metrics.

When you want to capture all session-ending events, you can listen for the corresponding parent event class in your Spring Session version. However, if business logic needs to distinguish logout from timeout, handle `SessionDeletedEvent` and `SessionExpiredEvent` separately. Check your dependency version's API before relying on specific class inheritance.

## 6. Enabling Redis Keyspace Notifications

Events related to Redis expiration and deletion depend on Redis keyspace notifications. Redis will not emit these notifications unless the required event flags are enabled in its configuration.

On Redis, you can configure the parameter:

~~~text
notify-keyspace-events Egx
~~~

The characters in this configuration mean:

- `E`: emit key-event notifications on channels shaped like `__keyevent@<db>__:<event>`.
- `g`: include generic commands such as `DEL`.
- `x`: include key expiration (`expired`) events.

You can inspect the current configuration with `redis-cli`:

~~~bash
redis-cli CONFIG GET notify-keyspace-events
~~~

In a test environment where configuration changes are permitted, you can enable it via:

~~~bash
redis-cli CONFIG SET notify-keyspace-events Egx
~~~

Not all production environments allow applications to execute `CONFIG SET`. Some managed Redis services block `CONFIG` or manage parameters through a console or parameter group. In those environments, an administrator must enable keyspace notifications through the provider's settings. Configuring the application alone to skip `CONFIG` does not enable notifications on Redis.

If your environment uses Redis Cluster or a managed Redis service, verify how the provider emits and routes keyspace notifications and whether the application has permission to subscribe. Test against a production-like topology because standalone Redis behavior does not prove events work in a clustered setup.

### When Spring Session Is Not Permitted to Configure Redis

If the application lacks permission to execute `CONFIG SET`, you can provide `ConfigureRedisAction.NO_OP` so Spring Session does not attempt to alter Redis configuration at startup:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.ConfigureRedisAction;

@Configuration
class RedisSessionConfiguration {

    @Bean
    ConfigureRedisAction configureRedisAction() {
        return ConfigureRedisAction.NO_OP;
    }
}
~~~

`NO_OP` only disables the automatic configuration attempt from the application. It does not replace configuring `notify-keyspace-events` on Redis itself. If keyspace notifications remain disabled on the server, events relying on Redis notifications will not fire as expected.

## 7. How RedisIndexedSessionRepository Supports Events

`RedisIndexedSessionRepository` stores sessions in Redis and maintains indexes to look up sessions by attributes such as principal name. These indexes are helpful when an application needs to query a user's sessions, such as for limiting concurrent logins or revoking related sessions.

To track the lifecycle, the repository combines session save/delete operations with notifications from Redis. When a new session is created, Spring Session can publish `SessionCreatedEvent` inside the application context handling that operation. When a session is deleted or expires, Redis keyspace notifications allow the repository to detect the change and publish the corresponding event.

High-level flow:

~~~mermaid
flowchart TD
    A["Application creates or modifies session"] --> B["RedisIndexedSessionRepository"]
    B --> C["Redis: session hash and indexes"]
    B --> D["SessionCreatedEvent"]
    C --> E["Redis keyspace notifications"]
    E --> F{"Change type"}
    F -->|DEL / deleted| G["SessionDeletedEvent"]
    F -->|expired| H["SessionExpiredEvent"]
    D --> I["ApplicationEvent listener"]
    G --> I
    H --> I
    I --> J["Metrics, auditing, or auxiliary cleanup"]
~~~

Key names, TTL mechanics, and event publishing details depend on the Spring Session version. Never write business logic against internal repository key names or delete Redis keys using guessed patterns. Use the `SessionRepository` API and supported configuration to avoid corrupting indexes or auxiliary data.

## 8. Events in Multi-Instance Environments

In a multi-instance system, distinguish application events within one Spring `ApplicationContext` from Redis Pub/Sub notifications. An event published in one `ApplicationContext` does not automatically become a cluster-wide event. Redis keyspace notifications can be delivered to subscribed instances, though how each instance processes them depends on topology and listener configuration.

Therefore:

- Do not assume every instance receives `SessionCreatedEvent` if it is published locally on the instance performing the creation.
- For events driven by Redis keyspace notifications, multiple subscribed instances may observe the same change. Do not design listeners assuming only one node handles it.
- Do not assume events are delivered exactly once, in strict order, or without loss during Redis, network, or application failures.
- Make listeners idempotent: receiving the same notification multiple times must not produce incorrect side effects.
- If a task requires cluster-wide exactly-once execution, use a durable queue, distributed lock, or dedicated coordination mechanism with retries and deduplication.

For instance, updating total session metrics can tolerate minor drift or periodic reconciliation. By contrast, granting financial permissions, issuing invoices, or sending critical notifications should never rely solely on an in-memory session event callback that may duplicate or lag.

## 9. Designing Safe and Reliable Listeners

Listeners should perform short, repeatable work without blocking the event dispatch thread. Key guidelines:

1. Read only the session attributes you need.
2. Never log session IDs, cookies, access tokens, or `SecurityContext`.
3. Never assume an event carries all attributes if the session already expired or data was cleaned up.
4. Check for nulls and cases where the session is no longer readable.
5. Use idempotent operations for auxiliary data cleanup.
6. Set timeouts and handle errors when listeners invoke external services.
7. Emit metrics for event counts by type, listener errors, and processing latency.
8. Never run long-running work directly on the Redis notification receiver thread.

If a listener must call external services or perform heavy processing, you can offload the work to an executor. Still, in-memory async execution does not provide durability guarantees: the process could stop before the work finishes. For critical workloads, forward events to a durable messaging system with retries, dead-letter handling, and deduplication.

Example using an executor for non-durable work:

~~~java
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;
import org.springframework.context.event.EventListener;
import org.springframework.session.events.SessionExpiredEvent;

@Component
class AsyncSessionExpiryListener {

    @Async
    @EventListener
    void onExpired(SessionExpiredEvent event) {
        // Run only auxiliary work that can be retried or reconciled.
        updateNonCriticalAggregate();
    }

    private void updateNonCriticalAggregate() {
        // Update aggregate statistics.
    }
}
~~~

For `@Async` to take effect, the application must enable async processing and configure an appropriate executor. Do not make every listener async by default: an unbounded executor can exhaust memory, while an undersized executor can build up a backlog. Monitor queue depth and execution time if async processing is enabled.

## 10. Bridging Events to HttpSessionListener

Some legacy applications already use Servlet `HttpSessionListener` to receive callbacks on session creation and destruction. Spring Session provides `SessionEventHttpSessionListenerAdapter` to translate compatible Spring Session events into `HttpSessionListener` invocations.

Illustrative example:

~~~java
import jakarta.servlet.http.HttpSessionEvent;
import jakarta.servlet.http.HttpSessionListener;
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.SessionEventHttpSessionListenerAdapter;

class ApplicationHttpSessionListener implements HttpSessionListener {

    @Override
    public void sessionCreated(HttpSessionEvent event) {
        // Handle session creation callback.
    }

    @Override
    public void sessionDestroyed(HttpSessionEvent event) {
        // Handle session destruction callback.
    }
}

@Configuration
class ServletSessionListenerConfiguration {

    @Bean
    SessionEventHttpSessionListenerAdapter sessionEventHttpSessionListenerAdapter() {
        return new SessionEventHttpSessionListenerAdapter(
            List.of(new ApplicationHttpSessionListener())
        );
    }
}
~~~

This adapter is helpful when preserving an existing Servlet listener contract in legacy codebases. For new code, listening directly to `SessionCreatedEvent`, `SessionDeletedEvent`, and `SessionExpiredEvent` makes the termination reason clearer. Check your Spring Session version and how the adapter registers in your actual Servlet environment before deploying.

## 11. Testing the Three Events

A test suite should verify both session operations and their corresponding events:

| Scenario | Operation | Expected Result |
| --- | --- | --- |
| Create new session | Create and save session for the first time | `SessionCreatedEvent` is received |
| Explicit deletion | Call `invalidate` or delete via repository | `SessionDeletedEvent` is received if notifications are configured properly |
| Expiration | Configure short timeout and wait for repository/Redis expiration | `SessionExpiredEvent` is received after Redis emits notification |
| Redis notifications disabled | Create/delete/expire in test environment | Confirms keyspace-notification-dependent events do not arrive |
| Multiple instances | Create or delete session via one instance, observe another subscriber | Clarifies which instances receive each event type |
| Duplicate event | Replay the same handler work in test | Listener causes no duplicate side effects |

For expiration tests, do not use a short sleep and assume the event must arrive on the dot. Redis expiration can lag; use a sufficient timeout, bounded conditional waiting, and inspect both repository state and events. In automated tests, record incoming events into a synchronized test structure and await until the condition holds or times out.

Include integration tests against a real Redis instance or compatible test container. Mocking `ApplicationEventPublisher` only proves a listener can be invoked; it does not verify keyspace notifications, TTLs, indexes, or the real event flow of `RedisIndexedSessionRepository`.

## 12. Monitoring and Troubleshooting

When events do not appear, check in order:

1. Is the application actually creating, deleting, or expiring sessions?
2. Is `RedisIndexedSessionRepository` actually active rather than a different repository?
3. Does Redis have `notify-keyspace-events` enabled with the required event flags?
4. Can the application subscribe to keyevent channels and receive messages from Redis?
5. Are connection errors, ACL permissions, database index settings, or Redis Cluster topology blocking listener notifications?
6. Is the listener throwing exceptions during execution or disabled by component/async configuration?

Monitor:

- Counts of `SessionCreatedEvent`, `SessionDeletedEvent`, and `SessionExpiredEvent` over time.
- Errors initializing the Redis message listener and reconnect failures.
- Delay from TTL expiration until listener receipt.
- Listener exceptions and retry counts.
- Discrepancies between repository session counts and event-derived statistics.

Do not use event counts as the single source of truth for exact active session counts. Events can lag, duplicate, or be missed during outages. For more accurate numbers, use appropriate repository/index queries and periodic reconciliation while accounting for Redis query cost.

## 13. Event Usage Principles

- Use `SessionCreatedEvent` to detect newly created sessions.
- Use `SessionDeletedEvent` for explicitly deleted or invalidated sessions.
- Use `SessionExpiredEvent` for sessions ending due to timeout.
- Enable Redis keyspace notifications when you need deletion or expiration events from Redis.
- On managed Redis services, configure notifications at the service level if the application cannot run `CONFIG SET`.
- Design listeners to be idempotent and never assume exactly-once delivery.
- Never execute critical transactions solely on in-memory application events.
- Never log session IDs or authentication data.
- Test against the exact repository type and Redis topology used in deployment.

Lifecycle events help Spring Session connect session state transitions to business logic and monitoring. `SessionCreatedEvent` signals new sessions; `SessionDeletedEvent` represents explicit deletion; `SessionExpiredEvent` represents timeout expiration. When using indexed Redis, configure and monitor keyspace notifications, and design listeners to tolerate latency, duplicates, and interruptions so multi-instance systems operate reliably.
