# Redis Rejects Keyspace Configuration, Listener Stops Receiving, and Stale Indexes Remain

Spring Session using Redis to store sessions may need to know about events such as deleted or expired keys. For repositories supporting indexing and events, Redis keyspace notifications help Spring Session detect session lifecycle changes, publish events such as `SessionDeletedEvent` or `SessionExpiredEvent`, update related state, and clean up secondary indexes.

In production, Redis may reject the `notify-keyspace-events` configuration command because the application account lacks `CONFIG` privileges, a managed Redis service blocks administrative commands, or configuration is managed through a parameter group. The application can still read/write sessions, yet event listeners will not receive sufficient notifications. If the listener disconnects or misses Pub/Sub messages, secondary indexes may still reference sessions that have expired or been deleted.

Diagnosis must separate three layers: whether Redis emits events properly, whether the application subscribes and receives events, and whether the repository processes events to update indexes. Seeing that a session key has expired is not enough to conclude that the full event lifecycle and index cleanup have completed.

## 1. What Are Keyspace Notifications?

Redis keyspace notifications are a mechanism that publishes Pub/Sub notifications when certain operations or events happen on keys. There are two channel types:

- **Keyspace channel**: channel name contains the key name, formatted `__keyspace@<db>__:<key>`; the message describes the event.
- **Keyevent channel**: channel name contains the event type, formatted `__keyevent@<db>__:<event>`; the message contains the key name.

Spring Session Redis can use keyevent notifications to detect deletion and expiration operations. Relevant Redis event classes typically include:

| Redis event class | Config flag | Example |
|---|---|---|
| Generic commands | `g` | `DEL`, `EXPIRE`, `RENAME`, and related generic operations |
| Expired events | `x` | Key detected by Redis as past its TTL and expired |
| Evicted events | `e` | Key evicted due to `maxmemory-policy` |
| Keyevent channel | `E` | Publish notifications on `__keyevent@...__` channels |
| Keyspace channel | `K` | Publish notifications on `__keyspace@...__` channels |

With common Spring Session Redis configuration, the string `Egx` means enabling keyevent channels (`E`), generic events (`g`), and expired events (`x`). Verify the exact requirements of the Spring Session version and repository you use; do not enable all notification classes when only a small subset is needed.

Keyspace notifications are typically disabled by default because emitting events costs CPU and network bandwidth. This is a Redis server feature, not just a client option. Creating a `RedisMessageListenerContainer` in the application does not automatically enable notifications on Redis.

## 2. What Does Spring Session Use Events For?

In Redis repositories supporting indexing, event notifications allow Spring Session to react to deleted or expired sessions. Related capabilities can include:

- Publishing `SessionDeletedEvent` when a session is actively deleted and the repository receives the corresponding event.
- Publishing `SessionExpiredEvent` when the repository receives an expiration notification.
- Publishing the general `SessionDestroyedEvent` to application listeners per the Spring Session contract.
- Maintaining indexes used to look up sessions by principal name.
- Cleaning up auxiliary structures associated with session expiration and indexing.
- Supporting other components, such as a WebSocket registry closing connections tied to a destroyed session.

Exact event and index behavior depends on the repository implementation and version. `RedisIndexedSessionRepository` provides indexing/event capabilities that differ from a plain Redis repository that only stores and finds sessions by ID. If the application requires `findByIndexNameAndIndexValue`, session events, or index cleanup, verify you are using an implementation that supports them.

Keyspace notifications are not the session storage mechanism. Redis still stores session hashes/keys; notifications merely inform subscribers that a change occurred. If notifications are lost, session data and indexes can drift out of sync.

## 3. Why Does Redis Reject `notify-keyspace-events` Configuration?

Spring Session can use `ConfigureRedisAction` to ask Redis to enable keyspace notifications at startup. In some setups, the default action executes a Redis config command. That command can fail because:

1. **ACLs do not grant administrative privileges:** the application user can read/write keys but is denied `CONFIG SET`.
2. **Managed Redis blocks CONFIG commands:** the provider restricts parameter changes to the console, management API, or parameter group.
3. **Application account has Pub/Sub privileges but not CONFIG:** the listener can subscribe, yet the app cannot alter server notification settings.
4. **Wrong endpoint or DB index configured:** the app configures one Redis node/database while session keys actually live on another node or database.
5. **Configuration overwritten on restart:** `CONFIG SET` may only apply at runtime; persistent config or the parameter group was not updated.
6. **Cluster topology:** notifications may be emitted on the node owning the key; subscriptions and configuration must match cluster topology and client/repository capabilities.

Logs may show `NOPERM`, `ERR unknown command`, `CONFIG is disabled`, `Unsupported CONFIG`, or an equivalent administrative error. Do not interpret this error as "the Redis session repository does not work". Session reads/writes may still succeed while event-driven cleanup is missing.

## 4. Enabling Configuration via Admin Privileges or Service Config

If you self-manage Redis and hold administrative rights, inspect the current configuration:

```text
CONFIG GET notify-keyspace-events
```

To enable generic and expiration keyevent notifications commonly required by Spring Session:

```text
CONFIG SET notify-keyspace-events Egx
```

`Egx` is an illustrative minimal setting commonly used for `del` and `expired` keyevents. Before applying, check the docs for your Spring Session version and any other applications sharing Redis. If Redis already has notification flags for other features, merge the required flags rather than overwriting and accidentally disabling existing ones.

`CONFIG SET` may only modify runtime configuration and be lost after restart/failover. Update the corresponding persistent configuration, such as `redis.conf`, parameter group, or provider configuration. On managed services, changes may require applying a parameter group or waiting for a maintenance window; verify application status on the control plane.

Do not grant broad `CONFIG` privileges to the runtime account merely so Spring Session can self-configure Redis if operational policy mandates privilege separation. It is better for administrators to pre-configure the server while the application uses a least-privilege account to read/write keys and subscribe to required channels.

## 5. When the Application Is Not Allowed to Run CONFIG SET

Spring Session provides `ConfigureRedisAction.NO_OP` so the application skips attempting to configure Redis itself. With this setting, administrators are responsible for ensuring Redis already has the appropriate notification flags.

Servlet configuration example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.ConfigureRedisAction;

@Configuration
class RedisSessionOperationsConfiguration {

    @Bean
    static ConfigureRedisAction configureRedisAction() {
        return ConfigureRedisAction.NO_OP;
    }
}
```

Package names and configuration methods can vary by Spring Session version; use the API matching your running dependency. `NO_OP` means the application will not attempt to alter server configuration. It does **not** enable notifications, fix ACLs, or verify that Redis is properly configured.

If you use `NO_OP` while Redis still has notifications disabled, the application may start normally yet fail to receive expiration/delete events. This misconfiguration may only surface when sessions expire, listeners expect events, or indexes need cleanup. Therefore, post-deploy operational verification is required.

## 6. Redis Privileges to Distinguish

Do not conflate server configuration privileges with Pub/Sub usage privileges. An account may be allowed to subscribe yet still be forbidden from changing `notify-keyspace-events`.

| Operation | Privilege/capability to verify |
|---|---|
| Read/write session keys | Command permissions on the Spring Session key pattern/namespace |
| Subscribe to keyevent channels | `SUBSCRIBE` or `PSUBSCRIBE` permissions matching how the listener registers |
| Configure notification flags | Administrative `CONFIG SET` permission, if the app self-configures |
| Inspect notification config | `CONFIG GET` permission, if allowed in the environment |
| Clean up indexes/metadata | Read, write, and delete permissions on auxiliary keys used by the repository |

With Redis ACLs, channel permissions can also restrict subscriptions. Check both command permissions and the channel patterns the listener actually uses. Do not grant `+@all` or `allchannels` as a quick fix; grant the minimum necessary privileges based on repository docs and Redis logs.

## 7. Listener Stops Receiving Notifications

Even when Redis emits events properly, the application may still miss them if the listener stops functioning. With Spring Session Redis, `RedisMessageListenerContainer` typically manages subscriptions and dispatches messages to the repository's listener.

Common causes:

- Listener container failed to start or the bean was not created due to repository misconfiguration.
- Redis connection closed, timed out, or failed TLS/authentication.
- ACL denies subscribing to the channel or pattern.
- Subscriber failed to reconnect after failover.
- Application connected to the wrong Redis endpoint/database.
- Network policy blocks Pub/Sub traffic while regular commands still succeed.
- Redis Cluster or managed service has notification topology differing from how subscriptions are configured.
- Listener thread blocked or callback exceptions slowed processing.

Redis Pub/Sub is not a durable queue. If a subscriber is offline when an event is published, Redis does not buffer messages for replay after reconnect. A restarted listener receives only future events; it will not automatically learn which keys expired during the outage unless the repository has a separate reconciliation mechanism.

Consequently, listener health must be monitored independently from session GET/SET health. A health endpoint that only runs `PING` or reads a test session does not prove Pub/Sub subscriptions are receiving events.

## 8. Checking Notifications on Redis

On a Redis instance where operators hold admin rights, inspect the flags:

```text
CONFIG GET notify-keyspace-events
```

To verify channels in a test environment, subscribe via `redis-cli`:

```text
PSUBSCRIBE __keyevent@0__:expired __keyevent@0__:del
```

Then, in another test terminal, create a short-TTL key and wait for expiration or delete it:

```text
SET spring-session-notification-test value EX 5
DEL spring-session-notification-test
```

This example uses DB index `0`; adjust the index to match your actual configuration. The subscribe command illustrates observing keyevent channels; if your Spring Session listener uses another pattern or DB index, inspect the corresponding channels. Never use production session keys as test keys, and never publish/delete real sessions to test.

If `CONFIG GET` is denied, that alone does not prove notifications are off. Check the parameter group, provider console, or ask an administrator to confirm flags. If `PSUBSCRIBE` is denied, inspect ACL channel permissions and command permissions.

## 9. Checking the Listener in the Application

Spring-side diagnostic steps:

1. Confirm the exact Redis connection factory used by both the repository and the listener container.
2. Check startup logs for errors configuring notifications or registering the listener.
3. Confirm `RedisMessageListenerContainer` is initialized and holds active connections/subscriptions using mechanisms observable in your version.
4. Verify the ACL user can subscribe to required channels/patterns.
5. Verify Redis endpoint, DB index, TLS, password/ACL, and topology match the session repository.
6. In a test environment, create/delete/expire a synthetic session and observe events received by the listener.
7. Check listener callbacks for exceptions, queue lag, or thread starvation.

Do not rely on the application context starting successfully as proof that the listener receives messages. Some configurations allow the app to keep running even when notification features fail; test events end-to-end.

## 10. What Are Stale Indexes?

Repositories supporting indexing may maintain auxiliary structures alongside the primary session record. For example, a principal-name index finds sessions belonging to a user; expiration buckets or auxiliary metadata help handle expired sessions.

A stale index entry occurs when an index still references a session ID whose session is no longer valid. Causes include:

- Redis expired the session key, but the listener missed the event.
- Listener went offline or lost Pub/Sub messages while reconnecting.
- Redis lacked the required `expired`/`del` notifications.
- Application lacked channel subscription privileges.
- Session was deleted manually via Redis commands or an admin tool bypassing repository logic.
- An older repository version or cleanup bug left auxiliary structures behind.
- Backup restoration brought index and session data back from inconsistent points in time.
- Namespace or DB index changed between nodes, causing cleanup to target a different key region.

Consequences depend on the index type and API used:

- Principal queries may return IDs with no corresponding session, or must skip missing entries.
- Index entry counts may grow even when active session counts stay flat.
- Cleanup/reconciliation may consume extra Redis commands and increase latency.
- Session destroyed events may not fire to application listeners, leaving components like WebSocket managers failing to close connections promptly.

Do not conclude an index is corrupt merely because the index key count differs from the session key count. One session may appear in multiple index structures and expiration buckets by design. Confirm repository and version semantics before comparing counts.

## 11. Distinguishing Session Keys, Principal Indexes, and Expiration Metadata

In a Redis indexed repository, session data and lookup/expiration structures are stored across multiple keys or collections. Prefixes and internal layouts depend on `redisNamespace` and the Spring Session version.

Therefore:

- Do not hardcode internal key patterns in cleanup scripts without confirming the exact version/schema.
- Do not delete an index key simply because its name looks old; the key may reference multiple active sessions.
- Do not run `KEYS *` on production Redis to list sessions/indexes because it can block Redis on large keyspaces.
- Use `SCAN` scoped to the verified namespace with a bounded `COUNT`, during maintenance windows or through controlled monitoring tools.
- Inspect `TYPE`, `TTL`/`PTTL`, and structure contents using test data or read-only checks whenever possible.
- Never write session IDs, principal names, or sensitive attributes to shared terminals/logs.

Index keys may carry a TTL or be cleaned via events, depending on structure. Never apply an arbitrary TTL to all auxiliary keys: too short a TTL drops indexes for live sessions; no TTL leaves garbage behind if listeners fail to clean up.

## 12. Example Safe Inspection Workflow with redis-cli

First confirm the exact endpoint, database index, and namespace. Then use a synthetic session in a test environment. General observation commands:

```text
SCAN 0 MATCH spring:session:* COUNT 100
TYPE <test-key>
TTL <test-key>
PTTL <test-key>
```

The prefix `spring:session:*` is only an example; the application may configure a different namespace. `SCAN` returns a cursor, so continue until cursor `0` to traverse completely, bearing in mind results can shift while the keyspace changes.

To verify the principal index, create a test session with a dummy principal, query it via the supported repository API, and compare with the keys/indexes in Redis. Do not query real principals or dump entire indexes in production without sensitive-data controls.

Do not run `DEL`/`UNLINK` on production internal keys to experiment. Manual deletion can bypass event/cleanup logic, leave indexes further out of sync, or break active sessions.

## 13. Recovering Keyspace Notifications Configuration

A safe recovery procedure:

1. Identify the Redis endpoint, topology, DB index, and namespace actually used by the application.
2. Collect startup/runtime errors: rejected `CONFIG`, `NOPERM`, subscribe errors, reconnect loops, or listener exceptions.
3. Confirm the Spring Session version and repository implementation; determine required event classes.
4. Work with the Redis administrator/managed service operator to enable appropriate keyevent flags, typically `E`, `g`, and `x` for `del`/`expired`.
5. If the application is not permitted to configure the server, declare `ConfigureRedisAction.NO_OP` and manage flags externally.
6. Confirm configuration persists across restarts/failovers, not just in live runtime memory.
7. Verify ACLs allow the listener to subscribe to the right channels/patterns and access required keys.
8. Restart or force listener reconnection through a supported mechanism; confirm subscriptions are active.
9. Create a synthetic session, actively delete one, and let another hit TTL; confirm events reach the app.
10. Measure index entries before/after and confirm cleanup works on test data.

Do not enable `CONFIG SET` by escalating the application account to admin if unnecessary. Separating Redis admin privileges from application runtime privileges is easier to control and audit.

## 14. Listener Recovered, but Past Events Were Lost

Once the listener reconnects, it receives only new messages. Expiration/delete events emitted while the subscriber was offline will not be replayed. Therefore, distinguish:

- **Subscription recovery:** the listener has re-subscribed and receives new events.
- **Data recovery:** stale indexes/metadata left over from the disconnection window have been reconciled and cleaned.

These two are not equivalent. Restarting the application and seeing successful subscription logs can still leave legacy stale indexes intact.

Reconciliation can be performed via a bounded job:

1. Traverse index entries in small batches using supported APIs or schemas.
2. For each session ID, check whether the repository still holds a valid session.
3. Remove only confirmed stale entries following repository semantics; avoid direct key manipulation if the repository exposes a cleanup API.
4. Rate-limit and cap concurrency so Redis is not overloaded.
5. Emit metrics for entries checked, stale found, successfully cleaned, and errors.
6. Make runs safe to repeat; processing must be idempotent.

Do not run a job that continuously scans the entire keyspace. If the repository offers no safe API to repair indexes, follow documented procedures for your exact version or coordinate with the vendor/maintainers rather than guessing internal structures.

## 15. Why Not Delete Stale Indexes Manually?

Auxiliary keys may relate to multiple sessions, expiration buckets, principal indexes, or internal metadata. Deleting the wrong key can:

- Render live sessions unfindable via the principal index.
- Prevent subsequent session expiration events or cleanup from finding required metadata.
- Wipe another user's index if a key holds a shared set of session IDs.
- Create inconsistencies between nodes running two repository versions.
- Skew operational metrics, making dashboards report inaccurately high or low active session counts.

Prefer repository APIs and reconciliation jobs that verify session existence. If direct data repair is unavoidable, require backups, version-verified schema confirmation, a dry-run key list, batch limits, a rollback plan, and operational approval per organizational policy.

## 16. Testing Notifications and Listeners

An integration test should cover both Redis configuration and end-to-end events:

1. Start a test Redis instance with matching notification flags.
2. Start the application with the indexed repository and listener container.
3. Create a session with a dummy principal and confirm the principal index finds it.
4. Delete the session via the repository; confirm the listener receives the delete/destroy event per contract.
5. Create another session with a short idle timeout; wait for the Redis expiration event and confirm `SessionExpiredEvent` if supported by repository/version.
6. Stop or disconnect the subscriber while an event fires; verify Pub/Sub does not replay missed messages after reconnect.
7. Seed a controlled stale index in a test fixture or simulate a missed event; run reconciliation and verify cleanup.
8. Start Redis with ACLs forbidding `CONFIG SET`; confirm the app uses `ConfigureRedisAction.NO_OP` and flags are provisioned externally.
9. Test ACLs forbidding subscribe; confirm health checks/alerts detect the non-working listener.
10. Restart Redis or trigger failover; confirm the listener reconnects and continues receiving new events.

Do not use a fixed `Thread.sleep()` and assume events will always arrive in time. Use bounded polling and eventual assertions. Redis expiration can lag behind logical TTL due to lazy/active expiration mechanics.

## 17. Operational Monitoring

Monitor repository operations, listener health, and index health separately.

| Metric | Signals to watch |
|---|---|
| Redis notification flags/config drift | Flags no longer accurate after restart or failover |
| Listener connection/subscription state | Subscriber disconnected, reconnect loop, or failed subscribe |
| Events received by type | Abnormal drop in expired/delete events relative to session churn |
| Event processing latency | Growing gap between publish/receive and cleanup execution |
| Listener callback errors | Exceptions causing event handling to fail |
| Principal index lookup miss/stale count | Index referencing non-existent sessions or anomalous query results |
| Index size vs. active sessions | Sustained divergence requiring investigation per repository semantics |
| Redis memory/key count/TTL | Auxiliary keys growing abnormally or missing TTL |
| Reconciliation count | Stale entries detected and processed |

Never use session IDs, usernames, principal names, or cookies as metric labels. Use low-cardinality labels such as environment, instance, event type, and repository name. When correlation is needed, use short-lived internal tokens protected in restricted-access logs.

Health checks should distinguish:

- **Command health:** application can read/write Redis.
- **Pub/Sub health:** listener is subscribed and receives test events.
- **Index health:** principal lookups and cleanup work properly in synthetic or canary tests.

A successful `PING` only proves the command path is alive; it does not prove the listener is receiving events.

## 18. Scenario-Based Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Startup fails saying CONFIG is not allowed | ACL or managed Redis blocks CONFIG | Provision notification flags via admin/parameter group; use `NO_OP` if app does not configure server |
| Sessions read/write fine but no expiration events | Missing `E`/`x`, wrong DB index, or listener not subscribed | Check flags, channels, and run event test |
| Delete events arrive but expire events do not | Missing `x` or Redis has not physically expired the key yet | Check notification flags and TTL/expiration timing |
| Redis has flags but listener receives nothing | Channel ACL, network, broken container, or wrong topology | Check subscribe permissions, connection factory, and reconnect logs |
| Listener reconnects yet old stale indexes remain | Pub/Sub does not replay missed events | Run controlled reconciliation matching repository schema |
| Principal lookup returns ID with no session | Stale index entry or concurrent modification | Verify via repository lookup; clean stale entries via supported API |
| Index grows indefinitely | Listener missing events, failing cleanup, or wrong TTL/index policy | Compare churn, event counts, TTL, and cleanup metrics |
| Listener goes silent after Redis failover | Subscriber failed to reconnect to new topology | Check `RedisMessageListenerContainer`, ACLs, and topology-aware connections |
| Logged-out sessions reappear after restore | Backup restored older state | Evaluate invalidation epoch/reauthentication and do not trust legacy sessions by default |

## 19. Short Runbook Procedure

When discovering Redis rejects keyspace config or stale indexes remain:

1. Determine scope: single node, whole app, or only event/index features.
2. Check Redis command health, listener subscription health, and repository lookups separately.
3. Read `CONFIG`, ACL, subscribe, network, and reconnect errors from redacted logs.
4. Verify `notify-keyspace-events` via admin config; ensure required flags for repository events are set.
5. Check `ConfigureRedisAction`: if using `NO_OP`, confirm server flags are provisioned externally.
6. Test delete and expiration events using synthetic sessions/keys in an appropriate environment.
7. Restore listener subscriptions and confirm new events reach the app.
8. Assess stale indexes using repository APIs or read-only tools verified against the schema.
9. Run batched, idempotent, bounded reconciliation if required.
10. Monitor event rates, listener errors, index sizes, and session lookups after recovery.

Do not flush the namespace or entire Redis keyspace to "clean up" indexes. That logs out all users and destroys valid session state without fixing the listener root cause.

## 20. Key Principles to Remember

- Keyspace notifications are Pub/Sub events emitted by Redis; they are neither session storage nor a durable queue.
- `Egx` commonly enables the keyevent channel, generic delete events, and expired events needed by Spring Session Redis; verify for your exact repository/version.
- Redis may deny `CONFIG SET` due to ACLs or managed-service policies; provision flags administratively and use `ConfigureRedisAction.NO_OP` when appropriate.
- `NO_OP` does not enable notifications; it merely skips server self-configuration by the app.
- Distinguish `CONFIG` privileges, Pub/Sub subscribe privileges, and read/write privileges on session/index keys.
- Command health does not prove Pub/Sub listener health; test events end-to-end.
- Pub/Sub messages emitted while a listener is offline are lost and will not replay on reconnect.
- Stale indexes can remain after missed events; verify session state via the repository before declaring an entry stale.
- Never hardcode internal key layouts, never run `KEYS *`, and never manually delete production indexes.
- Reconciliation must be batched, idempotent, bounded, and based on version-accurate schemas/APIs.
- Monitor notification flags, listener subscriptions, event rates, callback errors, index sizes, and cleanup metrics.
- Test ACL restrictions, expiration/delete events, listener disconnects, failover, and stale-index recovery with synthetic data.
