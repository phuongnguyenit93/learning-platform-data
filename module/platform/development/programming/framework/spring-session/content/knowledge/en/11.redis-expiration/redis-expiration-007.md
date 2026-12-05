# Delivery Limits of Redis Pub/Sub and Keyspace Notifications

Spring Session Redis can use Redis keyspace notifications to detect when session keys expire or are deleted, and thereby publish lifecycle events such as `SessionExpiredEvent` and `SessionDeletedEvent`. This mechanism relies on Redis Pub/Sub: Redis publishes notifications to channels, and the application subscribes to receive them. This is a useful signal for cleanup, index updates, and auxiliary tasks, yet it carries important delivery limits.

Redis Pub/Sub has **at-most-once** semantics: a message is sent to subscribers actively listening at publish time, but Redis does not store messages for replay when a subscriber disconnects. Keyspace notifications are not a durable event log either, and the time an expiration notification is emitted does not necessarily match the exact instant TTL hits 0. Applications must therefore understand what notifications guarantee, what can be missed, and how to design compensating handling.

## 1. How Does Redis Pub/Sub Work?

Pub/Sub is a publish-and-subscribe messaging model. A publisher sends a message to a channel; subscribers currently subscribed to that channel receive the message. The publisher does not need to know each subscriber's identity, and Redis does not require subscribers to acknowledge message processing.

```mermaid
flowchart LR
    P[Publisher] -->|PUBLISH channel message| R[(Redis Pub/Sub)]
    R --> S1[Subscriber A]
    R --> S2[Subscriber B]
    R --> S3[Subscriber C]
```

For example, a publisher sends a notification:

```text
PUBLISH orders:changed order-1042
```

Clients currently subscribed to `orders:changed` receive the message `order-1042`. Clients not subscribed at that moment have no queued message waiting to be read later.

Pub/Sub suits fast signals, cache invalidation, ephemeral sync hints, or information reconstructible from an authoritative data source. It is unsuitable as a work queue requiring guaranteed execution, an audit log, or an event stream requiring replay.

## 2. At-Most-Once: Notifications Can Be Lost

Redis Pub/Sub provides at-most-once delivery. This means a message is delivered at most once to a subscriber; Redis does not guarantee the message will be received or processed successfully.

Situations that can cause an application to miss a message:

- The subscriber has not connected or subscribed yet when the publisher emits the message.
- The network connection drops at the moment the message is emitted.
- The subscriber is restarting, deploying a new version, or crashing.
- The subscriber receives the message, but the process terminates before finishing processing.
- A consumer blocks or fails inside its callback; Redis does not redeliver the message to that callback.

Pub/Sub has no acknowledgements, consumer offsets, message persistence, or built-in retries. If a subscriber receives a message and fails to process it, Redis has no awareness to resend it. If retries are needed, the application must build its own data source and retry mechanism.

| Characteristic | Redis Pub/Sub |
|---|---|
| Stores messages for later reading | No |
| Replays when subscriber reconnects | No |
| Consumer acknowledgements | No |
| Delivery guarantee | At-most-once |
| Consumer groups and offsets | Not present in basic Pub/Sub |
| Suitable for | Instant signals, reconstructible state, or tolerable misses |
| Unsuitable for | Critical work requiring durable storage and at-least-once processing |

If business logic cannot afford to lose events, use a mechanism with persistence and acknowledgements such as Redis Streams with consumer groups, an appropriate message broker, or a transactional outbox paired with a queue. Simply adding retries inside the subscriber cannot recover a message that was never received.

## 3. Keyspace Notifications Are Pub/Sub

Keyspace notifications are Redis's mechanism for emitting notifications when a key changes according to enabled event types. Events can relate to `DEL`, `EXPIRE`, TTL expiration, eviction, or data structure mutations.

Notifications are published over special Pub/Sub channels. There are two channel naming formats:

| Channel type | Pattern | Message payload |
|---|---|---|
| Keyspace | `__keyspace@<db>__:<key>` | Event name, e.g., `expired` |
| Keyevent | `__keyevent@<db>__:<event>` | Name of the key that triggered the event |

For example, when key `spring:session:sessions:abc` expires in database 0:

```text
Channel: __keyspace@0__:spring:session:sessions:abc
Message: expired

Channel: __keyevent@0__:expired
Message: spring:session:sessions:abc
```

Applications can subscribe to a specific channel or a pattern channel. Spring Session Redis uses keyspace notifications to detect lifecycle changes the repository needs to handle. Because notifications travel over Pub/Sub, Pub/Sub's at-most-once limitation applies equally to keyspace events.

## 4. Keyspace Notifications Are Usually Disabled by Default

Redis does not emit keyspace notifications unless `notify-keyspace-events` enables the required event types. This setting is a flag string combining channel classes and event types.

Important flags:

| Flag | Meaning |
|---|---|
| `K` | Emit on keyspace channels `__keyspace@...__` |
| `E` | Emit on keyevent channels `__keyevent@...__` |
| `x` | Key expiration events (`expired`) |
| `e` | Key eviction events |
| `g` | Generic event group, including operations such as `DEL` |
| `A` | Alias for common event groups, excluding some newer or rare event types |

If only keyevents for expiration are needed, Redis configuration can use `Ex`. If generic events such as `del` are also needed, `g` may be required, such as `Egx`. Spring Session's exact requirements depend on version and repository type; check the corresponding configuration/documentation to enable just the needed flags, avoiding enabling all events on high-load Redis without reason.

You can check the current configuration with the Redis CLI:

```text
127.0.0.1:6379> CONFIG GET notify-keyspace-events
1) "notify-keyspace-events"
2) ""
```

An empty string indicates notifications are disabled. In a development environment, you can try enabling keyevent expirations:

```text
127.0.0.1:6379> CONFIG SET notify-keyspace-events Ex
OK
```

Or set it in the Redis configuration file:

```text
notify-keyspace-events Ex
```

If Spring Session also needs generic events, the setting may be `Egx`. Determine the required flags based on your library version rather than copying an overly broad configuration into every environment.

## 5. Why Does the `expired` Event Not Fire at the Exact Moment TTL Hits 0?

A common misconception is that TTL hitting 0 means Redis immediately emits the `expired` event at that exact instant. Redis uses a combined expiration mechanism:

- **Lazy expiration:** Redis checks and removes an expired key when an operation accesses that key.
- **Active expiration:** Redis periodically samples keys with TTLs to find and remove expired keys in the background.

Therefore, the `expired` event is emitted when Redis actually removes the key, not necessarily at the exact wall-clock instant TTL reached 0. If the key has not been accessed and active expiration has not processed it yet, the event can appear late.

`TTL`/`PTTL` commands help inspect remaining lifetime:

```text
127.0.0.1:6379> SET demo:session value EX 5
OK
127.0.0.1:6379> TTL demo:session
(integer) 5
```

Return values mean:

- Non-negative number: seconds remaining.
- `-1`: the key exists without an expiration.
- `-2`: the key does not exist, usually because it expired or was deleted.

Do not use event receipt time as an exact timestamp to conclude the user's session just ended. If business logic needs exact expiration timestamps, store the expected timestamp/TTL separately and still verify current state at an authoritative source.

## 6. Expired Differs from Evicted and Deleted

Redis can remove keys for multiple reasons. These events are not synonymous:

| Scenario | Meaning | Notification class |
|---|---|---|
| `expired` | Key removed because TTL expired | `x` |
| `evicted` | Key removed by maxmemory/eviction policy | `e` |
| `del` | Key deleted by a delete operation such as `DEL` | Generic group `g` |

If an application only subscribes to `expired`, it will not automatically detect keys that were evicted or manually deleted. For sessions, eviction can make data vanish before the expected timeout. This is why Redis instances used for sessions need carefully designed memory policies and capacity; do not rely on expiration notifications to detect every cause of session loss.

In operations, monitor expired and evicted key counts separately. An unusual eviction rate can indicate Redis is running out of memory or `maxmemory-policy` is inappropriate for session data.

## 7. How Does Spring Session Redis Use Notifications?

Spring Session Redis can listen to Redis keyspace notifications to handle session lifecycles. When the repository receives a matching notification, it can identify the associated session and publish Spring events such as:

- `SessionExpiredEvent`: session expired.
- `SessionDeletedEvent`: session deleted.
- `SessionCreatedEvent`: new session created; this event does not necessarily originate from a keyspace expiration notification.

Applications can register Spring listeners to perform auxiliary tasks:

```java
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.session.events.SessionExpiredEvent;
import org.springframework.session.events.SessionDeletedEvent;

@Component
class SessionLifecycleListener {

    @EventListener
    void onExpired(SessionExpiredEvent event) {
        // Record metrics or update reconstructible auxiliary state.
        // Do not log session IDs or sensitive attributes to public logs.
    }

    @EventListener
    void onDeleted(SessionDeletedEvent event) {
        // Clean up auxiliary data in an idempotent manner.
    }
}
```

Listeners should do brief, idempotent, recoverable work. If calling external systems is necessary, consider enqueuing work into a durable queue instead of executing a long operation directly inside the Pub/Sub callback.

Spring Session events are application-layer lifecycle signals, not proof that every subscriber received the event or that all post-processing finished. If the application missed notifications while offline, the listener cannot process an event it never received.

## 8. Configuring Notifications in a Spring Session Environment

Spring Session has a mechanism for configuring Redis notifications via `ConfigureRedisAction`. In Redis environments that permit the application to run configuration commands, the default mechanism can adjust `notify-keyspace-events` to enable required events.

Some managed Redis services restrict or reject `CONFIG SET`. In that case, the application can be configured not to alter Redis itself via `ConfigureRedisAction.NO_OP`; a Redis administrator must enable the required notification flags on the service side:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.ConfigureRedisAction;

@Configuration
class RedisNotificationConfiguration {

    @Bean
    ConfigureRedisAction configureRedisAction() {
        return ConfigureRedisAction.NO_OP;
    }
}
```

`NO_OP` means Spring Session will not send notification configuration commands to Redis itself. It does not enable notifications on the administrator's behalf. If Redis still has an empty `notify-keyspace-events` or lacks required flags, the application may fail to receive expected expiration/deletion events.

Before using `NO_OP`, confirm the Redis provider has enabled appropriate notifications and the application has permission to subscribe to channels. Never use `NO_OP` to hide a configuration error. When changing Spring Session versions, re-check required event types since requirements can differ.

## 9. Subscriber Disconnections and Restarts

Suppose application A is listening on `__keyevent@0__:expired`. Redis emits an event while application A is restarting. When A reconnects, Redis does not re-send events emitted during the outage.

```mermaid
sequenceDiagram
    participant R as Redis
    participant A as Spring instance A
    participant B as Spring instance B
    A->>R: SUBSCRIBE keyevent expired
    Note over A: A restarts / loses connection
    R-->>B: Expired event emitted
    Note over A: A is not subscribed at emission time
    A->>R: Reconnects and SUBSCRIBES
    Note over A: No old events replayed
```

In a multi-instance deployment, each instance or a group of listeners may receive the same event if subscribed. There is no built-in consumer group automatically sharding messages to a single worker as in Redis Streams. If all instances receive an event simultaneously, avoid executing non-idempotent side effects multiple times.

Conversely, if only a single instance is responsible for receiving events and that instance stops, events during downtime can be missed. Decide whether the work can tolerate misses or requires a catch-up reconciliation mechanism after restart.

## 10. Redis Cluster and Managed Redis

In Redis Cluster, keys are distributed across multiple nodes. Keyspace notifications originate at the node owning the key; do not assume a Pub/Sub connection to any arbitrary node observes all keyspace events across the entire cluster. Verify how your Spring Data Redis and Spring Session versions register listeners in a Cluster topology, as well as the ability to subscribe across nodes holding keys.

Standard Redis Pub/Sub in a cluster has different channel distribution behavior than node-local keyspace notifications. Therefore, do not infer that cluster-wide publish/subscribe means all keyspace events are automatically forwarded to every listener. Test on the exact Redis Cluster/managed service topology you will deploy.

With managed Redis services:

- Providers may restrict `CONFIG GET` or `CONFIG SET`.
- Notification settings may be configured through parameter groups or a management console.
- Some services have multiple shards/primaries, each with its own notification settings.
- Pub/Sub permissions, pattern subscriptions, and connection limits may differ from self-managed Redis.
- Failovers can force subscribers to reconnect, potentially losing events during the interruption.

Coordinate with service operators to enable notifications on the right nodes/shards, verify behavior after failovers, and monitor subscriber connections. Do not put Redis passwords or connection secrets into diagnostic logs.

## 11. Why Not Use Keyspace Notifications as a Business Source of Truth?

Keyspace notifications only report that a key operation/lifecycle event happened. They do not carry a complete transaction log, do not guarantee every subscriber received them, and are not stored for later inspection. For example, if an application uses an `expired` event to send an email confirming a contract ended, a single disconnect can prevent the email from ever being sent.

For critical business logic:

- Persist business state and expiration timestamps in an authoritative database.
- Use a scheduler or periodic worker to find due records for reconciliation.
- Use a transactional outbox or durable message broker for events requiring guaranteed delivery.
- Design idempotent handlers to safely process retries or duplicate deliveries from other sources.
- Verify current state before acting; never trust an event payload blindly.

Keyspace notifications remain useful for cache cleanup, auxiliary index updates, or quick signals. However, business data that must persist and events that must be processed require their own durable mechanisms.

## 12. Reconciliation Strategies When Events May Be Lost

If an application relies on expiration events to maintain auxiliary structures, it should have a repair path. For example, when a listener handles expiration events to clean up device metadata, a periodic job can locate metadata referencing sessions that no longer exist and prune stale entries.

A reconciliation strategy can include:

1. Identify the authoritative source for sessions and auxiliary metadata.
2. When receiving events, handle them quickly and idempotently; record success/failure metrics.
3. When a listener reconnects, do not assume all events during offline periods were received.
4. Run a periodic job to detect and repair orphaned or stale auxiliary entries.
5. Bound the number of records processed per batch and track completion duration.
6. If data requires auditing, write business events to a durable store before emitting Pub/Sub.

Reconciliation does not turn Pub/Sub into a reliable queue; it is a compensating mechanism grounded in an authoritative data source. For large datasets, paginate or scan by time window to avoid traffic spikes.

## 13. Testing Keyspace Notifications

You can test Redis independently using two terminal windows. In the first window, subscribe to expiration keyevents:

```text
127.0.0.1:6379> SUBSCRIBE __keyevent@0__:expired
Reading messages... (press Ctrl-C to quit)
```

In the second window, create a key with a short TTL:

```text
127.0.0.1:6379> SET demo:expire value EX 2
OK
```

When Redis actually removes the key, the subscriber can receive a message containing `demo:expire`. Test expectations must account for the event possibly firing later than when TTL hits 0. If nothing is received, check `notify-keyspace-events`, the database index in the channel, subscriber connectivity, and Pub/Sub permissions.

For Spring Session, integration tests should cover:

1. Enable required notifications in test Redis.
2. Create a session via `HttpSession` and confirm it is stored in Redis.
3. Configure a short timeout in test settings.
4. Wait for the session to expire or use an appropriate test mechanism, then confirm the repository no longer treats the session as valid.
5. Verify the Spring listener receives `SessionExpiredEvent` if the application relies on that event.
6. Disconnect the subscriber or restart the application during event emission to confirm no automatic replay occurs.
7. Test `del` and `evicted` events separately if application logic distinguishes those cases.
8. Run on staging Redis Cluster/managed service if production uses that topology.

Do not use a very short `sleep` and assert that the event must appear at an exact millisecond. Expiration tests should use reasonable wait timeouts, synchronize on conditions, and separate TTL expiration from when Redis emits the notification.

## 14. Monitoring and Troubleshooting

Recommended metrics to monitor include:

- Connection status and number of active subscribers.
- Counts of expired, deleted, and evicted events received by listeners.
- Callback errors, processing latency, and failed auxiliary tasks.
- Count of auxiliary sessions/indexes still present past expected cleanup time.
- Redis memory, eviction count, keyspace hits/misses, and latency.
- Reconnect/failover counts and duration listeners spent disconnected.

| Symptom | Possible cause | How to check |
|---|---|---|
| No `expired` events received | Notifications disabled or missing `x`/`E` flags | Check `notify-keyspace-events` and channel subscriptions |
| Events received late | Redis had not physically deleted the key when TTL reached 0 | Distinguish TTL from actual expiration time |
| Events missed during deployment | Subscriber offline; Pub/Sub does not replay | Reconcile from authoritative data source |
| Events received on one node but missing on another | Redis Cluster emits keyspace events per node | Check listeners per node/shard and library support |
| Session disappears with no expired event | Key was evicted or directly deleted | Enable/check `e` or `g` if differentiation is needed |
| Duplicate listener processing | Multiple instances subscribed and all executed side effects | Design for idempotency or distribute work via a durable queue |
| Managed Redis disallows `CONFIG SET` | Provider restricts configuration commands | Use `ConfigureRedisAction.NO_OP` and configure notifications on the service |

Do not log raw session IDs, cookies, or sensitive attributes. Use correlation IDs, event types, masked key types, and processing durations for diagnostics.

## 15. Design Principles

- Treat Redis Pub/Sub as an instant signaling channel with at-most-once delivery.
- Enable the exact keyspace notification flags required; Redis usually does not emit these events by default.
- Understand that expiration events are emitted when keys are actually removed, which may lag behind TTL hitting 0.
- Distinguish `expired`, `evicted`, and `del`; enable the exact event types your logic needs.
- With Spring Session, verify notification settings against your library version and Redis configuration permissions; `ConfigureRedisAction.NO_OP` requires infrastructure to enable notifications itself.
- Never assume subscribers receive events while offline or receive missed events after reconnecting.
- On Redis Cluster, verify listeners receive notifications from every node managing keys.
- Use listeners for reconstructible cleanup/auxiliary work; use Streams, an outbox, or a durable broker for work that cannot be lost.
- Maintain reconciliation jobs, metrics, and idempotent handling to repair state when events are missed or processed more than once.

In Spring Session Redis, keyspace notifications help the repository react promptly to session key lifecycles and publish application events. Because they run over Redis Pub/Sub, notifications lack persistence, acknowledgements, or replay, and expiration events can arrive late. A safe design uses notifications as supporting signals while anchoring long-term correctness in the repository, authoritative data sources, and proper reconciliation mechanisms.
