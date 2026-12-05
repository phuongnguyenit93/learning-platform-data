# RedisMessageListenerContainer and Receiving Session Notifications

When an application uses Spring Session with Redis, storing sessions and receiving session lifecycle notifications are two distinct responsibilities. The repository writes session data to Redis; Redis emits notifications for certain events; `RedisMessageListenerContainer` receives those notifications and routes them to Spring Session's listener. The listener translates Redis messages into Spring application events—such as `SessionCreatedEvent`, `SessionDeletedEvent`, and `SessionExpiredEvent`—so application code can react.

To receive full session lifecycle events from Redis, a Servlet application needs `RedisIndexedSessionRepository`. The basic Redis repository (`RedisSessionRepository`) stores sessions by ID but does not support publishing session events. Common configuration uses `@EnableRedisHttpSession(enableIndexingAndEvents = true)` or the equivalent Spring Boot configuration for your deployed version.

`RedisMessageListenerContainer` is a Spring Data Redis component that manages subscription registration and message dispatch. It is not a session store, does not authenticate users on its own, and does not decide whether a request may use a session. Understanding the container's role, Redis keyspace notifications, and Spring events helps an application handle logout, timeouts, WebSockets, and resource cleanup reliably across multiple instances.

## 1. Components in the Notification Flow

### 1.1. `RedisIndexedSessionRepository`

`RedisIndexedSessionRepository` is a Redis-backed `SessionRepository` implementation that adds index structures for sessions. Beyond storing data by session ID, it can index sessions to look them up by principal or other supported attributes. It is also the Spring Session Redis implementation that supports major lifecycle events.

In a Servlet application, the repository is typically paired with `SessionRepositoryFilter`. The filter exposes the `HttpSession` API to controllers and Spring Security, while the repository persists session data in Redis. When session events are needed, the repository works alongside `SessionMessageListener` and `RedisMessageListenerContainer`.

### 1.2. `RedisMessageListenerContainer`

`org.springframework.data.redis.listener.RedisMessageListenerContainer` belongs to Spring Data Redis. It manages subscriptions to Redis Pub/Sub channels or pattern channels, uses `RedisConnectionFactory` to open connections, and delivers received messages to one or more `MessageListener` instances.

The container spares the application from writing raw Redis socket loops. It manages subscription lifecycles, reconnection via Spring Data Redis, and message dispatch using a configured executor. In Spring Session, the container forwards session-related notifications to listeners registered by the framework.

Responsibilities to keep distinct:

| Component | Responsibility |
|---|---|
| Redis | Stores session keys/hashes and emits Pub/Sub or keyspace notifications |
| `RedisMessageListenerContainer` | Subscribes to messages, manages subscriptions, and dispatches messages |
| `SessionMessageListener` | Interprets Redis notifications related to the session lifecycle |
| `RedisIndexedSessionRepository` | Looks up/deletes session data and publishes appropriate Spring application events |
| `ApplicationEventPublisher` | Publishes events within the instance's Spring `ApplicationContext` |
| `@EventListener` | Executes application logic when a Spring event is received |

### 1.3. High-Level Flow

```mermaid
flowchart TD
    A[RedisIndexedSessionRepository] --> B[(Redis)]
    B --> C[Pub/Sub: session created channel]
    B --> D[Keyspace notification: del/expired]
    C --> E[RedisMessageListenerContainer]
    D --> E
    E --> F[SessionMessageListener]
    F --> G[RedisIndexedSessionRepository]
    G --> H[Spring ApplicationEventPublisher]
    H --> I[@EventListener in application]
```

Session creation and session deletion/expiration rely on different kinds of Redis notifications. When a session is created, Spring Session publishes a message to a dedicated channel. When a session is deleted or expires, Redis keyspace notifications report the `DEL` operation or expiration. The container receives both through its configured subscriptions.

## 2. Choosing a Repository That Supports Events

### 2.1. Basic vs. Indexed Redis Repository

Spring Session provides two common Redis implementations:

| Repository | Session Storage | Index for Principal Lookup | Session Lifecycle Events |
|---|---|---|---|
| `RedisSessionRepository` | Yes | Lacks full indexing capabilities of the indexed implementation | Does not support publishing session events |
| `RedisIndexedSessionRepository` | Yes | Yes | Supports `SessionCreatedEvent`, `SessionDeletedEvent`, `SessionExpiredEvent` |

If the application needs to react when a session is deleted or expires, configuring the basic Redis repository alone is not enough. You must enable indexing and events to use `RedisIndexedSessionRepository`.

### 2.2. Annotation Configuration

Servlet application configuration example:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession(
    enableIndexingAndEvents = true,
    maxInactiveIntervalInSeconds = 1800,
    redisNamespace = "portal:session"
)
public class RedisSessionConfiguration {
}
```

In this example:

- `enableIndexingAndEvents = true` selects `RedisIndexedSessionRepository` and enables session event reception.
- `maxInactiveIntervalInSeconds = 1800` sets the default inactivity timeout to 30 minutes.
- `redisNamespace` creates a dedicated keyspace for the application; Redis keys and related channels start with this namespace.

With Spring Boot, you can let auto-configuration create the repository and choose the indexed repository via the property supported by your Boot version. Verify the exact configuration for your project's Spring Boot and Spring Session versions. Do not declare a second `RedisMessageListenerContainer` or duplicate listener if Spring Session's configuration already registers them; two containers subscribing to the same channels can cause duplicate event handling.

## 3. Types of Redis Notifications for Sessions

### 3.1. Session Created: Redis Pub/Sub Channel

When a session is created, Spring Session publishes a message to a channel whose name includes the session ID. With the default namespace, the channel looks like:

```text
spring:session:channel:created:<session-id>
```

`<session-id>` is the ID of the new session, and the message payload contains the created session data. When registered as a `MessageListener`, `RedisIndexedSessionRepository` receives the message and translates it into a `SessionCreatedEvent` inside the Spring application context.

This is a Pub/Sub message published by Spring Session itself, not a keyspace notification emitted automatically by Redis on key expiration. Therefore, to receive session creation notifications, the application must use the indexed/events configuration and Spring Session's subscriptions.

### 3.2. Session Deleted: `del` Keyspace Notification

When a session is explicitly deleted—such as when a user logs out and the repository deletes the session—Redis emits a keyspace notification corresponding to the delete command. Spring Session listens for the generic `del` command event and translates it into `SessionDeletedEvent`.

`SessionDeletedEvent` is a subtype of `SessionDestroyedEvent`. It represents a session destroyed by explicit deletion, as opposed to expiration due to inactivity.

### 3.3. Session Expired: `expired` Keyspace Notification

When the TTL of the expiration tracking key elapses, Redis can emit an `expired` keyspace notification. Spring Session uses this notification to identify the session ID, look up the still-retained session data, and publish `SessionExpiredEvent`.

`SessionExpiredEvent` is also a subtype of `SessionDestroyedEvent`. It indicates that the session was destroyed because its timeout elapsed. Applications can use it to close WebSockets, release session-bound resources, or update metrics.

### 3.4. Comparison Table

| Situation | Notification Source | Spring Event |
|---|---|---|
| Session created | Redis Pub/Sub channel published by Spring Session | `SessionCreatedEvent` |
| Logout/invalidate and session deletion | Redis keyspace notification for `del` | `SessionDeletedEvent` |
| Session expiration | Redis keyspace notification for `expired` | `SessionExpiredEvent` |

Not every session attribute update emits a lifecycle event. These events focus on creation, deletion, and expiration. If you need to track every attribute mutation, build a separate business-layer audit mechanism.

## 4. Redis Keyspace Notifications

### 4.1. Why Must They Be Enabled?

Redis does not emit all keyspace notifications by default. Spring Session needs notifications for key deletions and key expirations to clean up session-bound resources. In typical Redis configurations, the required notification flags are:

- `E`: emit notifications as keyevent channels.
- `g`: generic commands such as `DEL`.
- `x`: key expiration (`expired`) events.

An example combination is:

```text
notify-keyspace-events Egx
```

`E` selects keyevent notifications, `g` enables generic commands, and `x` enables expired events. Keyevent channel names look like `__keyevent@<db>__:del` or `__keyevent@<db>__:expired`; the container can subscribe via patterns to receive events for the appropriate database index.

### 4.2. Configuring Redis

In environments allowing runtime configuration changes, an administrator can enable the option with a Redis command:

```bash
redis-cli CONFIG SET notify-keyspace-events Egx
```

Or configure it in `redis.conf`:

```text
notify-keyspace-events Egx
```

This is a Redis server-side setting. If other notification flags are already set, merge the required flags rather than overwriting existing configuration accidentally. `CONFIG SET` may be disabled in hardened production environments; do not grant broad Redis admin privileges to the application just to set notifications.

### 4.3. Managed Redis or Restricted `CONFIG` Permissions

In cloud-managed Redis or strictly locked-down environments, the application may not be allowed to run `CONFIG SET`. By default, Spring Session may attempt to configure keyspace notifications at startup. When Redis forbids configuration commands, enable notifications at the managed service level and declare `ConfigureRedisAction.NO_OP` so Spring Session does not try to alter Redis settings.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.ConfigureRedisAction;

@Configuration
public class RedisNotificationConfiguration {

    @Bean
    ConfigureRedisAction configureRedisAction() {
        return ConfigureRedisAction.NO_OP;
    }
}
```

`NO_OP` only disables Spring Session's automatic Redis configuration attempt. It does not enable notifications on its own. If you use `NO_OP` without an administrator enabling `notify-keyspace-events` on Redis, `del`/`expired`-based events will never reach the application.

### 4.4. Verifying Notification Configuration

You can inspect the current setting with:

```bash
redis-cli CONFIG GET notify-keyspace-events
```

In environments where `CONFIG GET` is blocked, verify via your Redis provider's console or admin tooling. After configuring, test end-to-end by creating a session, deleting a session, and letting a test session expire, confirming the application's event listener receives each expected event. Seeing a setting in a config file alone does not prove every Redis node is running with that active value.

## 5. RedisMessageListenerContainer Manages Subscriptions

### 5.1. Container Lifecycle

`RedisMessageListenerContainer` uses `RedisConnectionFactory` to establish subscriptions to Redis. It accepts listener registrations paired with topics or patterns, then dispatches incoming messages to those listeners when Redis emits notifications.

In standard indexed Spring Session setups, the framework creates and configures both the container and `SessionMessageListener`. Thus, applications typically only need to enable the indexed/events repository and supply custom executor beans if needed. Avoid creating an extra manual container to listen on the exact same channels Spring Session already subscribes to.

### 5.2. Subscription and Dispatch Are Separate Tasks

The container performs two kinds of work:

- **Subscription:** maintaining the message subscription connection with Redis. This can use a subscription executor.
- **Dispatch:** delivering received messages to a `MessageListener` for processing. This can use a task executor.

Spring Session allows customizing these two executors via beans named `springSessionRedisTaskExecutor` and `springSessionRedisSubscriptionExecutor`. Unless you have specific performance requirements, keep Spring Session's defaults.

### 5.3. Customizing Executors When Needed

Example task executor configuration for message dispatch:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class RedisListenerExecutorConfiguration {

    @Bean(name = "springSessionRedisTaskExecutor")
    ThreadPoolTaskExecutor springSessionRedisTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("spring-session-redis-");
        return executor;
    }
}
```

These numbers are examples only. Choose pool sizes and queue capacity based on message volume, listener execution time, and instance resources. Too small a queue can cause rejections or bottlenecks during event spikes; too large a queue increases memory usage and processing latency. If listeners run slow work, offload heavy business work to a separate executor or queue.

If subscription management needs tuning, provide a bean named `springSessionRedisSubscriptionExecutor` following the same principles. Never share an under-provisioned executor between subscription maintenance and heavy processing if doing so can delay incoming notifications.

### 5.4. Do Not Run Heavy Business Logic Directly Inside Listeners

By default, Spring application event listeners can run synchronously on the thread publishing the event. If a listener performs slow API calls, long database queries, or email sending, it can stall the message processing pipeline. Keep listeners short, capture the ID/event type, and hand off heavy work to an appropriate worker or queue.

If you use `@Async`, configure an executor explicitly and define behavior when the queue fills, the application shuts down, or execution fails. `@Async` does not turn Redis Pub/Sub into a durable queue; it only changes how the application executes the listener.

## 6. Receiving Spring Session Events in the Application

### 6.1. Using `@EventListener`

Once Redis messages are translated into Spring events, the application can handle them with `@EventListener`. Example:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.session.events.SessionCreatedEvent;
import org.springframework.session.events.SessionDeletedEvent;
import org.springframework.session.events.SessionExpiredEvent;

@Component
public class SessionLifecycleListener {

    private static final Logger log = LoggerFactory.getLogger(SessionLifecycleListener.class);

    @EventListener
    public void onCreated(SessionCreatedEvent event) {
        log.info("Session created: {}", event.getSessionId());
    }

    @EventListener
    public void onDeleted(SessionDeletedEvent event) {
        log.info("Session deleted: {}", event.getSessionId());
    }

    @EventListener
    public void onExpired(SessionExpiredEvent event) {
        log.info("Session expired: {}", event.getSessionId());
    }
}
```

`getSessionId()` provides an identifier suitable for controlled logging or correlation with metrics. Do not log full session attributes or credential-bearing session IDs to public logs. `getSession()` can provide the session object on the event; with some repositories, the underlying session data may no longer be retrievable and `getSession()` may return `null`. Listeners should handle that case.

### 6.2. Using the Parent Event `SessionDestroyedEvent`

Both `SessionDeletedEvent` and `SessionExpiredEvent` extend `SessionDestroyedEvent`. If identical logic applies to every session termination case, you can listen to the parent event:

```java
@EventListener
public void onDestroyed(SessionDestroyedEvent event) {
    String sessionId = event.getSessionId();
    // Clean up shared resources for any destroyed session.
}
```

If you need to clearly distinguish explicit logout from timeout, listen to the two child events separately. Avoid registering handlers for both the parent and child events simultaneously and unintentionally executing the same side effect twice.

### 6.3. WebSocket Integration

An important use case for `SessionDestroyedEvent` is closing WebSocket connections tied to an HTTP session that was deleted or expired. When a user signs out on one instance, Redis notifications let instances with listeners know the session was destroyed so they can tear down corresponding connections.

This provides lifecycle coordination between HTTP sessions and WebSocket resources. It does not replace per-operation authorization on WebSocket messages and does not guarantee instant delivery in every failure scenario. Applications should still enforce connection lifetimes, re-authentication, and handling for temporary listener disconnects.

## 7. How Redis Stores Expiration and Emits Events

### 7.1. Why the Session Hash Is Not Deleted Immediately at Timeout

`RedisIndexedSessionRepository` needs session data to remain briefly after logical expiration so it can build the event and clean up related indexes and resources. For that reason, the session hash's TTL may exceed the actual inactivity timeout by roughly five minutes.

The repository creates a separate expiration tracking key shaped like:

```text
spring:session:sessions:expires:<session-id>
```

This dedicated key carries a TTL equal to `maxInactiveInterval`. When it expires, Redis emits an `expired` keyspace notification. The listener extracts the session ID from the key name, looks up the retained session hash, and publishes `SessionExpiredEvent`.

This ensures session data is still available for event processing right when inactivity expires. Meanwhile, the repository's `findById` API still ensures expired sessions are never returned, even while the physical hash remains during the buffer window.

### 7.2. Redis Can Emit Expired Events Late

Redis does not guarantee emitting an `expired` notification at the exact instant TTL hits zero. Expired key removal occurs either when a key is accessed or during Redis's background expiration sweep. If a key is never touched, the event can arrive late.

Spring Session tracks upcoming expirations by timestamp bucket and runs a background task that touches expiration keys likely past their TTL. Accessing the key triggers Redis to delete it if its TTL has truly elapsed and emit the corresponding event. This makes event emission much more deterministic than relying purely on Redis background sweeps.

Even so, the instant a listener receives `SessionExpiredEvent` should still not be treated as a strict business clock. When validating an incoming request, the repository remains the authority on whether a session is valid. Events are for notification and related resource cleanup.

### 7.3. Distinguishing Logical Expiration from Physical Deletion

| Milestone | Meaning |
|---|---|
| Inactivity timeout reached | Session is no longer valid for serving requests |
| Expiration key TTL elapses | Redis can emit a notification for Spring Session to process |
| Session hash cleaned up | Session data is deleted after required processing completes |
| Spring event published | Application listeners receive the lifecycle notification |

Because these steps do not necessarily occur in the same millisecond, never treat seeing a hash in Redis as proof that a session is still valid, and never rely on event listeners as the sole mechanism to reject unauthorized requests.

## 8. Multi-Instance Operations

### 8.1. Every Instance Runs Its Own Listener

In a multi-instance deployment, each application instance typically runs a `RedisMessageListenerContainer` connected to Redis with its own subscriptions. Redis Pub/Sub broadcasts messages to every subscriber listening on that channel or pattern. Consequently, an event can be delivered to the application context of multiple instances.

This is helpful when each instance must clean up local resources, such as closing WebSocket connections held in that instance's memory. However, if every instance runs the same business listener to send emails, write audit records, or call external services, a single Redis event can trigger side effects multiple times.

Distinguish clearly:

- Per-instance local work: every instance may need to receive the event.
- System-wide work that must execute once: requires coordination such as an idempotency key, distributed lock, durable consumer group/queue, or elected worker.

Redis Pub/Sub is not a consumer group and does not load-balance messages to one worker per message. All matching subscribers can receive the same message.

### 8.2. Redis Cluster

When using `RedisIndexedSessionRepository` with Redis Cluster, note the per-node keyspace event subscription limitations of Redis Cluster. Spring Session documentation notes that the repository may subscribe only to a single chosen node while events originate on other nodes, which can prevent some session indexes from being cleaned up as expected.

Before deploying with Redis Cluster, verify behavior for your exact Spring Session and Spring Data Redis versions, inspect topology and key distribution, and test session creation, deletion, and expiration across shards. Do not assume subscribing to one node automatically observes every keyspace event across the entire cluster.

### 8.3. Disconnections and Missed Messages

Redis Pub/Sub is a fire-and-forget transient messaging mechanism. If the container has not subscribed yet, the application loses connection, or an instance restarts at the exact moment a message is emitted, the message can be lost; Redis does not buffer messages for replay after reconnection.

Therefore:

- Event listeners must tolerate missing notifications.
- Resource cleanup needs reconciliation or fallback timeouts if leaked resources cannot be tolerated long-term.
- Never use session events as the sole source for legal auditing, billing, or zero-loss workflows.
- For critical tasks, record durable state in a database/outbox or a queue with retries and acknowledgments.

### 8.4. Idempotency

A listener can receive the same notification more than once due to application retries, multi-instance broadcasts, or repeated cleanup runs. Design handlers to be idempotent: processing the same `sessionId` and event type repeatedly must not corrupt state.

For example, closing an already-closed WebSocket session should be safe if invoked a second time. Audit updates should use a unique key or event ID to prevent duplicate records. Never assume Redis Pub/Sub provides exactly-once delivery.

## 9. Testing Listeners and Session Events

### 9.1. Configuration Verification

Confirm the application actually uses `RedisIndexedSessionRepository` and has an active `RedisMessageListenerContainer`. If using annotations, verify `enableIndexingAndEvents = true`; if using Spring Boot, verify the effective repository type. Also confirm Redis has `notify-keyspace-events` configured properly.

### 9.2. Testing Session Creation

Create a session through `HttpSession` or `SessionRepository`, then verify the listener receives `SessionCreatedEvent` with the expected session ID. Check subscriptions on the `created` channel using the matching namespace.

### 9.3. Testing Session Deletion

Create a session, capture its ID, call logout/invalidate, and verify `SessionDeletedEvent` is published. Confirm `findById` no longer returns the session and session-bound resources are cleaned up per policy.

### 9.4. Testing Expiration

In the test environment, configure a very short timeout. Do not merely sleep for a fixed period and assume the event has fired; await the event with a reasonable test timeout and inspect repository state as well. Verify `SessionExpiredEvent` arrives, and also verify subsequent requests cannot use the session as soon as it expires logically.

### 9.5. Testing Multiple Instances and Failures

Run two instances sharing one Redis. Create a session on A and observe events on A and B; log out on A and verify B's listener receives the event; let a session expire and verify local WebSocket resources on each instance are cleaned up. Temporarily disconnect a listener and reconnect to confirm messages emitted during downtime are not replayed.

## 10. Common Troubleshooting

| Symptom | Possible Cause | Checks and Remedies |
|---|---|---|
| Not receiving `SessionCreatedEvent` | Using basic `RedisSessionRepository` or indexing/events not enabled | Check repository type and `enableIndexingAndEvents` |
| Not receiving `SessionDeletedEvent` | Redis lacks generic command keyspace notifications or listener container inactive | Check `notify-keyspace-events` includes `E` and `g`, subscriptions, and container logs |
| Not receiving `SessionExpiredEvent` | Missing `x` flag, expiration key not firing, or keyspace subscription error | Check `Egx`, expiration key TTL, listener, and Redis logs |
| Startup failure on `CONFIG SET` | Redis restricts the `CONFIG` command | Have an admin configure keyspace notifications and declare `ConfigureRedisAction.NO_OP` |
| Events arrive late | Redis emits expired notifications lazily or background cleanup has not touched keys yet | Inspect expiration mapping, cleanup task, and repository state |
| Side effects execute multiple times | Multiple instances subscribe to the same Pub/Sub | Make handlers idempotent or coordinate global work externally |
| Indexes not fully cleaned up on Redis Cluster | Keyspace event subscription does not observe all nodes | Test across shards and check limitations of your version |
| Listener slows message dispatch | Synchronous handler performs heavy work | Keep handlers short, tune executors, or offload work to a queue |
| Session key remains after timeout | Hash is retained for a short buffer to support event processing | Check expiration key and `findById` results rather than the raw hash alone |

During troubleshooting, never write session IDs or sensitive session attributes to logs. Log event type, namespace, instance ID, receipt timestamp, and a suitably masked or hashed identifier to correlate across nodes.

## 11. Deployment Workflow

When you need session lifecycle notifications from Redis, follow this sequence:

1. Determine whether the application needs indexing and which events are required: creation, deletion, or expiration.
2. Select `RedisIndexedSessionRepository` via the appropriate configuration, such as `enableIndexingAndEvents = true`.
3. Ensure `RedisMessageListenerContainer` and `SessionMessageListener` are configured by Spring Session; avoid duplicate subscriptions.
4. Enable Redis keyspace notifications for generic commands and expired events; on managed Redis, configure at the service level and use `ConfigureRedisAction.NO_OP` when needed.
5. Write concise, idempotent `@EventListener` handlers suited to Pub/Sub reliability guarantees.
6. If dispatch tuning is needed, configure the proper executor bean names and monitor queue depth, threads, and latency.
7. Test creation/deletion/expiration, logout, timeout, WebSockets, and listener disconnections.
8. For multi-instance or Redis Cluster deployments, verify event fan-out, duplicate side effects, and keyspace event visibility across all nodes.
9. Use the repository as the source of truth for session validity; use events for notifications and auxiliary cleanup.

`RedisMessageListenerContainer` bridges Redis subscriptions and message dispatch into Spring Session's listeners. With `RedisIndexedSessionRepository`, session creation messages and deletion/expiration keyspace notifications become Spring application events. Properly configuring the repository, keyspace notifications, and listeners enables instances to coordinate resource cleanup across the session lifecycle while staying resilient to delayed events, missed messages, and multi-subscriber delivery.

## References

- [Spring Session — Redis Configurations and Listening to Session Events](https://docs.spring.io/spring-session/reference/configuration/redis.html)
- [Spring Session API — RedisIndexedSessionRepository](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/data/redis/RedisIndexedSessionRepository.html)
- [Spring Session API — SessionCreatedEvent](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/events/SessionCreatedEvent.html)
- [Spring Session API — SessionDeletedEvent](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/events/SessionDeletedEvent.html)
- [Spring Session API — SessionExpiredEvent](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/events/SessionExpiredEvent.html)
- [Spring Data Redis — RedisMessageListenerContainer](https://docs.spring.io/spring-data/redis/reference/redis/pubsub.html)
