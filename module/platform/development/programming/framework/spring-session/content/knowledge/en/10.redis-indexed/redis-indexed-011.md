# Redis Cluster, Event Scope, and the Risk of Uncleaned Indexes

`RedisIndexedSessionRepository` uses Redis to store sessions and maintain indexes, typically mapping principal names to session IDs. When a session is deleted or expires, the repository must observe lifecycle events to remove the session ID from the index and publish the corresponding Spring event. With standalone Redis, this mechanism usually relies on keyspace notifications. Moving to Redis Cluster makes notification emission and subscription scope a critical concern: events are emitted on the node owning a given key, while a subscriber may only be listening to part of the cluster.

If the application misses deletion or expiration events, the session data may vanish while its session ID lingers in the principal index. That creates a stale index: queries incur extra work, index membership grows over time, and session management features can report inaccurate results unless each session is re-verified. A healthy Redis connection does not prove events are being received across the whole cluster.

## 1. Why Does RedisIndexedSessionRepository Need Keyspace Notifications?

The indexed repository stores several interrelated datasets:

- Session data, including session ID, metadata, and session attributes.
- Principal indexes, typically sets of session IDs associated with a principal name.
- Data for tracking expiration and processing the session lifecycle.

When the application creates an authenticated session, the repository adds the session ID to the principal index. When a user signs out, the session is deleted; when a session exceeds its inactivity timeout, Redis expires the associated data. The repository must update the index to remove invalid session IDs.

`RedisIndexedSessionRepository` uses Redis keyspace notifications to learn when session keys are deleted or expire. Redis emits notifications as Pub/Sub messages. Spring Session listens on these channels, identifies the affected session, updates index structures, and publishes lifecycle events such as `SessionDeletedEvent` or `SessionExpiredEvent` as appropriate.

Unlike direct reads, notifications are asynchronous signals. The repository cannot rely on `findById` alone to know about every expired session at all times; the listener mechanism handles cleanup and event emission when Redis reports key events.

## 2. Keyspace Notifications and Redis Event Types

Redis can emit two styles of notification channels:

- **Keyspace channel:** channel name includes the key, such as `__keyspace@0__:some-key`; message payload describes the operation performed on that key.
- **Keyevent channel:** channel name describes the event type, such as `__keyevent@0__:expired`; message payload contains the key name that triggered the event.

Spring Session primarily cares about key deletion and expiration events. The Redis `notify-keyspace-events` setting controls which notifications are enabled. Common flags include:

| Flag | Meaning |
| --- | --- |
| `K` | Emit keyspace notifications |
| `E` | Emit keyevent notifications |
| `g` | Generic commands, including `DEL` |
| `x` | Key expiration (`expired`) events |
| `A` | Shorthand for most common event types, excluding certain special categories |

A common configuration to support deletion and expiration events is:

```text
notify-keyspace-events Egx
```

`E` enables keyevent channels, `g` includes generic deletion events, and `x` enables expiration events. The exact flag set should follow your Spring Session version's documentation and application requirements. Do not blindly enable all notifications, as doing so can generate heavy Pub/Sub traffic on Redis instances with many keys and unrelated workloads.

Redis does not enable all keyspace notifications by default. Spring Session may try to configure Redis at startup via `ConfigureRedisAction`. In managed Redis environments, `CONFIG SET` may be blocked; in that case, configure notifications via parameter groups or provider-supported administrative tooling.

For example, if infrastructure already configures `notify-keyspace-events` externally, disable Spring Session's automatic configuration step:

```java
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
```

`NO_OP` only tells Spring Session not to send notification configuration commands to Redis. It does not enable notifications on its own. Administrators must verify that Redis actually enables the required event types on all relevant nodes. If notifications remain off, the repository can still read and write sessions, but event-driven behaviors such as index cleanup and expiration events may not work fully.

## 3. Index Cleanup Flow on Session Deletion or Expiration

Suppose principal `mai.tran` has two session IDs: `id-A` and `id-B`. The principal index contains both IDs. When the user signs out on device A, the repository deletes session A and must remove `id-A` from the index. When session B exceeds its idle timeout, Redis emits an expiration event and the repository must clean up the reference to `id-B`.

High-level flow:

```mermaid
flowchart TD
    A[Session is saved] --> B[Principal index contains session ID]
    B --> C{Session lifecycle}
    C -->|Logout / delete| D[Redis emits keyevent del]
    C -->|Idle timeout| E[Redis emits keyevent expired]
    D --> F[Spring Session listener receives event]
    E --> F
    F --> G[Repository identifies related session]
    G --> H[Remove session ID from principal index]
    H --> I[Publish SessionDeletedEvent or SessionExpiredEvent]
```

Exact key layouts and internal processing steps can vary by version. Some implementations use auxiliary keys or markers to handle expiration and preserve information for event listeners before session data is physically purged. Do not rely on internal key names or delete those keys manually with Redis commands; follow the repository API and your running version's documentation.

The crucial point is that deleting session data and cleaning up every index structure are related steps, not strictly simultaneous ones. Notifications bridge these two steps. If a message is never emitted, never reaches the subscriber, or is lost while the application is not listening, the principal index can retain stale session IDs.

## 4. Event Scope in Redis Cluster

Redis Cluster distributes keys across hash slots on multiple primary nodes. A given key is managed solely by the node owning its slot at that moment. When a key expires or is deleted, the keyspace event is generated on the node handling that key.

Never assume a subscription to one Redis Cluster node automatically receives every keyspace notification across the entire cluster. Keyspace notifications are scoped to the node generating the event; subscribing to one primary may not observe events generated on another primary. Standard Pub/Sub, sharded Pub/Sub, and keyspace notifications also obey distinct rules; cluster support for one Pub/Sub mode does not prove subscribers receive all keyspace events across every shard.

Example of a three-primary cluster:

```mermaid
flowchart TD
    A[Spring Session application] --> L[Subscribed listener]
    L --> P1[Primary 1]
    P1 -->|Events for keys on node 1| L
    P2[Primary 2] -->|Key expired event| X[Does not reach listener if unsubscribed]
    P3[Primary 3] -->|Key deleted event| Y[Does not reach listener if unsubscribed]
    P1 --- P2
    P2 --- P3
```

This illustrates the risk when a listener only receives notifications from one node. Cluster-wide subscription support depends on the Redis client, how Spring Session wires the listener, and the version in use. Before deploying `RedisIndexedSessionRepository` on Redis Cluster, check the official support documentation for your exact Spring Session and Redis client versions, verify how listeners subscribe across all primaries, and test events originating from every shard. Do not infer full support merely because the connection factory can read and write keys on the cluster.

Some versions or configurations of the indexed repository may not fully support Redis Cluster due to keyspace notification dependencies and subscription management. If your deployed version cannot guarantee receiving events from every primary, choose a supported topology for the indexed repository or design a resilient alternative indexing mechanism. Non-indexed `RedisSessionRepository` may fit if you only need session lookup by ID and do not need a principal index; still verify that choice against the system's other Redis Cluster requirements.

## 5. Failover and Primary Changes

In Redis Cluster, slots can migrate between nodes and a replica can be promoted to primary after failover. Listeners must track the updated topology and maintain subscriptions to whichever nodes currently own keys. If a listener only subscribes at startup and fails to track topology changes, events from new primaries can be missed.

When testing failover, verify:

1. The client detects the new topology and session read/write connections remain healthy.
2. Listeners re-subscribe or update to receive events on new primaries.
3. Post-failover expiration and deletion events still reach the listener handling index cleanup.
4. Events lost during the failover window do not leave stale indexes behind indefinitely.
5. Application instances see consistent index state once the cluster stabilizes.

Do not treat a successful Redis connection factory reconnect as proof that listeners recovered. Command connections and Pub/Sub connections have different lifecycles; inspect subscription state and active listener metrics separately.

## 6. Risk of Stale Indexes When Events Are Lost

The principal index typically stores a set of session IDs per principal. When deletion or expiration events go unreceived, IDs can remain in the set even after session data no longer exists. Consequences include:

- Index sets grow over time and consume Redis memory.
- Principal session queries must inspect many obsolete IDs.
- Active session displays may take longer or report inaccurate counts unless each session is re-verified.
- "Sign out all devices" actions may attempt to delete IDs that no longer exist.
- Application events like `SessionExpiredEvent` may never fire, causing business listeners to miss auxiliary resource cleanup.

Depending on the version, principal index queries may skip missing sessions or perform some opportunistic cleanup. Do not rely on this behavior as a substitute for event listeners: reading an index does not guarantee scanning and repairing every stale entry, especially for accounts with many sessions or distributed index data.

In particular, keyspace notifications are Pub/Sub messages, not a durable queue. Redis retains no backlog for subscribers to replay missed events after an application restart. If all listeners are down when keys expire, those events are gone. When the application restarts, simply re-establishing subscriptions cannot recover older messages.

## 7. Distinguishing Session Data Expiration from Index Cleanup Events

A session can expire logically due to timeout before index cleanup or event emission completes. Nor does Redis expiration necessarily occur at the exact instant TTL hits zero; physical deletion may be triggered lazily on access or by Redis's active expiration cycle.

Therefore, distinguish clearly:

| State | Meaning |
| --- | --- |
| Session is valid | Repository can look up and restore the session by ID |
| Session expired by timeout | Session must not be accepted for new requests even if auxiliary data briefly remains |
| Session key deleted by Redis | Key data is gone; event may fire if matching notifications are enabled |
| Principal index still holds old session ID | Index has not been cleaned or reconciled yet; does not prove the session exists |
| Event listener processed | Repository can clean the index and emit application events per implementation |

Do not use the `TTL` of a single key as the sole source of truth for session status. Spring Session manages metadata and lifetimes according to its implementation; auxiliary keys may carry distinct TTLs to support the event lifecycle. Use the repository API to validate sessions, and monitor listener/notification health to verify index cleanup.

## 8. Verifying Notification Configuration

On Redis deployments where the application has administrative access, inspect configuration with:

```text
CONFIG GET notify-keyspace-events
```

The output should contain the flags matching events the repository needs—usually keyevents for `del` and `expired`. A common value is `Egx`, though you should verify against your Spring Session version's documentation and other components sharing Redis. If a managed Redis service denies `CONFIG GET/SET`, check your provider's parameter group or configuration console.

In Redis Cluster, inspect every primary, not just an arbitrary single node. Each node can carry its own notification configuration. After updating a parameter group or performing a rolling restart, confirm the setting remains active across all slot-owning primaries.

You can use `redis-cli` to observe events in a test environment:

```text
PSUBSCRIBE __keyevent@0__:expired
PSUBSCRIBE __keyevent@0__:del
```

The database channel and exact subscription syntax depend on your Redis setup; if Spring Session uses another logical database, adjust the pattern accordingly. In a cluster, open subscriptions to the relevant nodes and verify client behavior. Never leave debug subscription commands running indefinitely in production if they add load or expose key information.

## 9. Configuring Spring Session on Managed Redis Services

Some managed Redis services restrict `CONFIG` because configuration is governed through parameter groups. When Spring Session attempts to send `CONFIG SET notify-keyspace-events`, the application may receive a permission error or unsupported command failure. When the provider requires external configuration, use `ConfigureRedisAction.NO_OP` and enable notifications through the service's management controls.

Recommended steps:

1. Identify the exact repository type in use and which events it requires.
2. Check how your Redis provider supports keyspace notifications across standalone, Sentinel, and Cluster modes.
3. Configure the required events on every node capable of emitting key lifecycle events.
4. When using `NO_OP`, confirm the parameter group has been applied before deploying the application.
5. Start the application and verify listeners subscribe cleanly; confirm logs show no `CONFIG` or Pub/Sub errors.
6. Create, delete, and expire test sessions; verify principal indexes and Spring session events update properly.

Do not disable automatic configuration just to get the application past a `CONFIG` startup error and then assume indexed session behavior is ready. `NO_OP` shifts configuration responsibility to infrastructure; if infrastructure has not enabled the events, index cleanup will not function.

## 10. Reconciling and Recovering Stale Indexes

Because Pub/Sub is non-durable, critical systems need ways to detect and resolve stale indexes. You can use one or a combination of these measures:

- **Monitor notifications:** verify event configuration on every primary, subscription health, reconnects, and listener errors.
- **Periodic lifecycle tests:** create a test session with a principal, confirm the index entry appears, delete or let it expire, and confirm the index cleans up.
- **Bounded reconciliation:** use tooling or a maintenance job tailored to your repository version to compare index entries against real sessions and spot IDs that no longer exist.
- **Run cleanup via supported APIs:** if your version exposes an official API or cleanup mechanism, use it instead of editing internal keys directly.
- **Redesign if stronger guarantees are needed:** if business requirements demand durable events, use a separate outbox or durable event stream with persistence and retries rather than relying solely on Redis keyspace notifications.

Never use `KEYS *` to scan production Redis. If scanning is necessary, use bounded, paginated, rate-limited `SCAN` restricted to the application's namespace. Principal index and session key layouts are implementation details, so any manual repair tool must be tied to the exact version, tested on a data copy, and paired with a rollback plan. Never bulk-delete principal indexes just to reclaim memory, as that breaks management of active sessions.

If an old session ID remains in the index, verify via `findById(id)` that it genuinely no longer returns a valid session before removing it. For live sessions whose events were missed, blindly purging index entries would make an active session invisible to principal queries. Reconciliation must distinguish live sessions, expired sessions, and transient connection errors.

## 11. Testing Redis Cluster and Event Scope

Mocked repositories cannot verify that Redis Cluster delivers notifications as expected. Run integration tests against a real cluster or a multi-primary test environment. Your test suite should cover:

| Scenario | What to Verify |
| --- | --- |
| Create principal-bound session on primary 1 | Principal index is created and contains the session ID |
| Delete session residing on primary 1 | Listener receives the event and the index is cleaned up |
| Let session expire on primary 2 | Event from primary 2 is received and the index is cleaned up |
| Session residing on primary 3 | Principal lookup works and lifecycle events are received |
| Listener subscribed to only one node | Test reveals events from other nodes miss the listener without cluster-wide subscription |
| Redis failover | Listener follows the new primary and continues receiving events |
| Application restarts while sessions expire | Reveals un-replayed missed events and validates stale index reconciliation |
| Redis notifications disabled | Health checks/tests detect that index cleanup is inactive |
| Redis unavailable | Connection errors are not mistaken for nonexistent sessions |

Test both `SessionDeletedEvent` and `SessionExpiredEvent` if the application depends on them to release resources. Ensure business listeners are idempotent because cleanup actions may be retried or triggered redundantly by other components. Never assume events fire exactly once with durable transactional semantics.

## 12. Observability and Operational Alerts

Signals worth monitoring include:

- Status and count of Redis Pub/Sub subscriptions per application and per primary.
- Failures initializing `RedisMessageListenerContainer`, reconnect errors, or topology update errors.
- `notify-keyspace-events` settings across nodes.
- Active session count compared to principal index membership count.
- Rate at which principal index queries return IDs with no backing session.
- Latency from deletion/expiration until event processing completes.
- Redis command errors, timeouts, failovers, and memory pressure.

Never log full session IDs or sensitive session attributes. When correlation is needed, use a protected internal identifier or controlled hash; avoid putting sensitive principals into high-cardinality metric labels.

If index sizes grow steadily while active session counts remain flat, inspect notifications and listeners before increasing Redis memory. If cleanup events stop after a failover, verify listeners subscribed to the new primary. If session events vanish while CRUD keeps working, inspect keyspace notifications specifically rather than checking only `PING` or `GET`.

## 13. Architectural Choices

| Requirement | Approach to Consider |
| --- | --- |
| Only restore sessions by ID | A non-indexed repository may be simpler and avoid principal index dependencies |
| Need to look up sessions by principal | Use the indexed repository on a version-supported topology and ensure event coverage |
| Using Redis Cluster to shard keys | Explicitly verify `RedisIndexedSessionRepository` support, multi-primary subscriptions, and failover behavior before adopting |
| Events must be processed durably | Use a separate event store, queue, or outbox; keyspace notifications are only Pub/Sub signals |
| Periodic index reconciliation needed | Build bounded scans aligned with your version's API and schema, with monitoring and rollback |

If Redis Cluster is mandatory yet the indexed repository in your version cannot guarantee receiving keyspace events from every primary, do not deploy on the assumption that cluster Pub/Sub handles it automatically. Choose a Redis topology supported for the indexed repository, use the non-indexed repository if only session IDs are needed, or build a custom index backed by durable events and reconciliation. Base that decision on version documentation, provider constraints, and real cluster test results.

## 14. Pre-Production Checklist

- Confirm `RedisIndexedSessionRepository` is the active repository and principal indexing is genuinely required.
- Check the Spring Session and Redis client support matrix for Redis Cluster at your exact deployed version.
- Enable required keyspace notifications—typically `del` and `expired` keyevents—on every node that can emit events.
- Verify listeners receive events from every primary and follow failovers and topology changes.
- On managed Redis blocking `CONFIG`, use `ConfigureRedisAction.NO_OP` only after infrastructure has configured notifications.
- Test creation, deletion, expiration, listener restarts, and missed events; verify principal indexes are cleaned up.
- Provide detection and reconciliation for stale indexes; never run `KEYS *` or edit internal keys arbitrarily.
- Monitor subscriptions, event latency, index growth, and repository errors; never write raw session IDs to logs.

`RedisIndexedSessionRepository` requires coordination across session data, principal indexes, and keyspace event listeners. In Redis Cluster, each key resides on a single node and notification scope must be verified across every primary. When events are missed, session data may have expired while stale IDs linger in the index; therefore, indexed session deployments must ensure full event coverage, failover testing, and reconciliation to keep indexes consistent over time.
