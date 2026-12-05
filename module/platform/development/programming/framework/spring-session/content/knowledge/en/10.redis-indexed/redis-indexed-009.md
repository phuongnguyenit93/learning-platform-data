# Keyspace Notifications and Permissions on Managed Redis

Spring Session can store sessions in Redis and maintain indexes to look up sessions by attributes such as principal name. With an indexed Redis repository, Redis keyspace notifications allow Spring Session to detect expired or deleted session keys so it can update auxiliary data and publish session lifecycle events. When Redis is provisioned as a managed service, applications typically lack permissions to change server-wide parameters or execute the `CONFIG` administrative command. Therefore, you must coordinate provider-side Redis settings with `ConfigureRedisAction` and ACL permissions for the application account.

This section focuses on two separate concerns: enabling the Redis event notifications Spring Session requires, and granting the right permissions for the application to read/write session data and subscribe to notifications. Session key TTLs are still enforced by Redis; keyspace notifications are an alerting mechanism for listeners, not the mechanism that decides whether a session remains valid.

## 1. What Are Keyspace Notifications?

Redis can emit Pub/Sub notifications when certain events occur on keys, such as key expiration, deletion, or modification. This mechanism is called *keyspace notifications*. A subscriber listening on the appropriate channel receives a message whenever Redis emits an event.

Redis offers two channel naming styles:

- **Keyspace channel** starts with `__keyspace@<db>__:` followed by the key name; the payload is the event type.
- **Keyevent channel** starts with `__keyevent@<db>__:` followed by the event type; the payload is the key name.

For example, when key `spring:session:sessions:abc` expires in database 0, a keyevent notification can be published to channel `__keyevent@0__:expired` with the key name as its payload. Spring Session Redis subscribes to the required notifications so it knows when a session key has expired and can process related data.

Keyspace notifications are controlled by the `notify-keyspace-events` parameter. Its value is a set of flags specifying which channel styles and event types are emitted. If the parameter is empty, Redis emits no keyspace notifications.

## 2. Why Does Spring Session Redis Need Expiration Notifications?

Redis stores session data together with an expiration time. When the TTL ends, Redis removes the key. However, removing a key from Redis and delivering a lifecycle event to the application are two distinct actions.

With an indexed repository such as `RedisIndexedSessionRepository`, a single session can involve multiple data structures: a hash storing session attributes, an expiration-tracking key, and indexes for looking up sessions by principal. When a session expires, Spring Session needs an opportunity to clean up auxiliary structures and notify the application.

Keyspace notifications help Spring Session:

- Detect expired keys to handle related auxiliary structures and indexes.
- Publish `SessionExpiredEvent` when the repository detects session expiration via its mechanism.
- Detect configured key changes, such as deletions, to support the session lifecycle.
- Enable application listeners to update metrics or perform auxiliary lifecycle cleanup.

This is especially useful when multiple application instances share Redis. One instance may create a session while another instance receives the notification when the key expires; instances do not rely on local memory to know session state.

**TTL and notifications are not the same thing.** Redis still enforces key TTLs even when notifications are disabled. If notifications are not emitted or a subscriber misses the event, expired session data still must not be accepted as a valid session. However, auxiliary index cleanup or application event emission may not occur as expected.

## 3. `notify-keyspace-events` Flags to Understand

The value typically required by Spring Session Redis in standard configurations is:

```text
notify-keyspace-events Egx
```

The flags mean:

| Flag | Meaning |
|---|---|
| `E` | Emit notifications in keyevent format on `__keyevent@<db>__:<event>` channels |
| `g` | Generic command events, such as `DEL`, `EXPIRE`, and general key operations |
| `x` | Key expiration (`expired`) events |
| `K` | Emit in keyspace format on `__keyspace@<db>__:<key>` channels |
| `$`, `l`, `s`, `h`, `z` | Event groups for string, list, set, hash, and sorted set operations |
| `e` | Key eviction events triggered by memory limit policies; distinct from TTL expiration |
| `A` | Alias for most common event groups, excluding certain administrative events |

`Egx` enables keyevent notifications for generic commands and expired keys. This is the configuration commonly recommended in Spring Session Redis documentation. There is no need to enable all of `A` just for expiration events unless the application has other requirements. Enabling too many notification types adds extra CPU overhead and Pub/Sub traffic.

Redis distinguishes `expired` events from `evicted` events:

- `expired` occurs when a key's TTL runs out.
- `evicted` occurs when Redis evicts a key to comply with `maxmemory` limits.

The moment a notification is emitted does not necessarily match the exact millisecond TTL hits zero. Redis emits the event when the expiration process actually removes the key; expiration checks keys periodically or upon access.

A session evicted before its TTL can disappear prematurely and sign users out. That is a capacity/eviction-policy issue rather than an intentional login timeout. If you need to monitor evictions, consider adding the `e` flag per operational policy and checking provider impact.

## 4. Configuring Self-Managed Redis

On Redis instances managed directly by operations, the parameter can be set in the Redis configuration file:

```text
notify-keyspace-events Egx
```

Or applied at runtime via an administrative command:

```text
CONFIG SET notify-keyspace-events Egx
```

`CONFIG SET` requires appropriate admin permissions, and runtime changes do not persist across Redis restarts unless the config file or deployment configuration is updated too. Before applying it, inspect the current value so you do not accidentally clear notification flags required by other applications. The value is a combined flag string; setting a new value replaces the existing one.

In production, configuration changes should go through infrastructure-as-code workflows, be tested in staging, and clearly document which applications depend on notifications.

## 5. When Redis Is Managed and `CONFIG` Is Restricted

Managed Redis services commonly restrict certain administrative commands. Providers may block `CONFIG GET` or `CONFIG SET`, even while applications retain normal read and write permissions. This is standard practice because the provider manages server parameters, availability, and upgrades.

If Spring Session tries to configure keyspace notifications automatically at startup, the admin command may be rejected. Depending on the version and configuration, the application may log errors or fail to initialize the configuration bean. Do not grant broad Redis administrative privileges just so the application can alter server parameters at boot.

Instead, configure the notification parameter in the provider's management layer:

1. Locate the parameter or parameter group supported by your Redis service.
2. Set `notify-keyspace-events` to what Spring Session requires, typically `Egx`, while preserving any other flags already needed by your system.
3. Apply the change per your provider's workflow. Some services apply immediately; others require switching parameter groups, restarting, or failing over.
4. Verify the effective value via the admin console, provider API, or `CONFIG GET` if permitted.
5. Verify in a test environment that your application subscriber receives expiration events.

Not all Redis-compatible services support full keyspace notifications or allow customizing this parameter. Check documentation for your exact service, engine version, and deployment mode (standalone, replication, or cluster). If the provider does not support required notifications, evaluate the repository/index limitations and choose a supported storage or cleanup strategy.

## 6. Using `ConfigureRedisAction.NO_OP`

Spring Session provides `ConfigureRedisAction` to control how Redis is configured. The default configuration may attempt to set up keyspace notifications. With managed Redis where the application lacks `CONFIG` privileges, supply `ConfigureRedisAction.NO_OP` so Spring Session skips altering server parameters.

Example Servlet configuration using the indexed Redis repository:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.ConfigureRedisAction;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisIndexedHttpSession;

@Configuration
@EnableRedisIndexedHttpSession
public class RedisSessionConfiguration {

    @Bean
    public static ConfigureRedisAction configureRedisAction() {
        return ConfigureRedisAction.NO_OP;
    }
}
```

`NO_OP` only disables Spring Session's automatic Redis configuration step. It does **not** enable keyspace notifications and does not alter ACLs. Operations must configure `notify-keyspace-events` on the provider side before or alongside deploying the application.

If the notification parameter remains empty, the application may boot and perform basic session reads/writes normally yet fail to receive expiration events needed for notification-dependent behavior. Therefore, never treat successful context startup after setting `NO_OP` as proof that Redis configuration is complete.

Annotation names and configuration APIs must match your project's Spring Session version. If your version uses a different Redis HTTP annotation to create the indexed repository, use the annotation supported by that version; the key points are that the active repository must be an indexed implementation and `ConfigureRedisAction.NO_OP` must be recognized by Spring.

## 7. Distinguishing `CONFIG` Permissions from Pub/Sub Permissions

These two permission groups serve different purposes:

| Permission | Purpose | When Missing |
|---|---|---|
| `CONFIG GET` / `CONFIG SET` | Read or modify server parameters, including `notify-keyspace-events` | Spring Session cannot auto-configure the parameter |
| `PSUBSCRIBE` or matching subscribe commands | Subscribe to notifications on Pub/Sub channels | Application receives no keyspace events |
| Key read/write permissions | Create, read, update, set TTL, and delete session data | Normal session operations fail |
| Key pattern permissions | Restrict which keys an ACL user can access | Commands on out-of-scope keys are rejected |
| Channel pattern permissions | Restrict which Pub/Sub channels a user can subscribe/publish to | Subscriber is denied access to expiration channels |

Setting `ConfigureRedisAction.NO_OP` handles missing `CONFIG` permissions; it does not grant subscribe permissions and does not bypass channel ACL checks. The application account still needs permissions to read/write session keys and subscribe to the notification channels used by the repository.

## 8. Granting Least-Privilege ACL Permissions

Redis ACLs can restrict:

- Which commands are allowed.
- Which key patterns a user can access.
- Which Pub/Sub channel patterns a user can subscribe or publish to.

For Spring Session, create a dedicated application account instead of using an administrative account. Scope key patterns to the application's actual namespace, such as `spring:session:*` if that is the real namespace. Scope channel patterns to the relevant database and events, such as the `expired` keyevent channel for that database.

The example below illustrates key and channel scoping in ACL syntax; it is **not** a complete command permission set for every Spring Session version:

```text
ACL SETUSER spring-session on >REPLACE_WITH_SECRET ~spring:session:* &__keyevent@*__:expired
```

This command illustrates the username, key pattern, and channel pattern. That single line alone does not grant all required commands to the new user. An administrator must add the necessary read/write, TTL, data-structure, and Pub/Sub commands matching the running Redis, Spring Data Redis, and Spring Session versions. Never copy a generic command list without verifying actual operations.

ACL guidelines:

- Do not grant `+@all`, `~*`, or `&*` to an application account without a compelling reason.
- Do not grant `+@admin` or `CONFIG` permissions just for keyspace notifications when `NO_OP` plus managed-service configuration solves it.
- Grant required subscribe permissions, typically including `PSUBSCRIBE` if the listener uses pattern subscriptions; verify by running the application and checking ACL errors.
- The channel pattern must permit the exact pattern the listener subscribes to. Spring Data Redis commonly uses `__keyevent@*__:expired`; the ACL must allow that pattern subscription. If the application is configured to subscribe to a specific channel, you can narrow the ACL to that database, such as `__keyevent@0__:expired` for database 0.
- With Redis Cluster or cluster-managed services, verify how the provider routes Pub/Sub and keyspace notifications across nodes/shards. Never assume single-node configuration covers all nodes.
- Use dedicated secrets, rotate passwords, and never put ACL passwords in source code or logs.

## 9. Identifying Actual Keys and Channels

Spring Session typically namespaces its Redis keys. Default namespaces and exact key layouts can change across configurations or versions. Before locking down ACLs, verify the namespace your application uses and the key structures the repository creates.

For example, if your namespace is `orders:session`, the key pattern to permit should start with `orders:session:*` rather than `spring:session:*`. A mismatched ACL pattern can let some session creation commands succeed while index writes or key deletions fail with `NOPERM`.

For notification channels, Spring Session Redis may subscribe to patterns for expiration events across one or more databases. Verify the exact pattern your library version subscribes to. An overly narrow channel pattern causes subscription rejections; an overly broad one lets the user listen to unrelated channels.

Do not turn on `MONITOR` in production just to discover application commands: `MONITOR` generates high volume, degrades performance, and exposes sensitive parameters. Prefer application logs, `ACL LOG`, provider metrics, and staging tests.

## 10. Impact When Notifications Do Not Work

If keyspace notifications are disabled, blocked by ACLs, or the subscriber disconnects, event-dependent behaviors can be affected:

- `SessionExpiredEvent` may not be published as expected.
- Principal indexes or auxiliary data linked to expired sessions may retain stale references longer than expected, depending on the repository and version's cleanup behavior.
- Application listeners miss expiration notifications for updating metrics or cleaning up auxiliary resources.
- Indexed lookup operations may encounter references that no longer point to valid sessions.

Even so, missing notifications do not stop Redis TTLs from working. Expired keys are still removed by Redis when their TTL runs out, and the repository must continue validating whether a session exists and is valid when handling requests. Never rely on expiration events as the sole mechanism to reject requests; authentication decisions must rely on valid sessions in the repository.

Redis Pub/Sub is a non-durable notification mechanism. If a subscriber is disconnected when an event fires, it has no historical backlog to replay missed events. Therefore, never use `SessionExpiredEvent` as the single source of truth for mandatory auditing or lossless business workflows. For those workflows, persist state in a durable datastore or use a dedicated event/outbox mechanism.

## 11. Verifying Configuration and Permissions in Managed Environments

Check layer by layer to isolate issues:

### 11.1. Verifying the Notification Parameter

- Check `notify-keyspace-events` in your provider's console or parameter group.
- Confirm the required flags—usually `Egx`—are active on the right cluster/nodes.
- If permitted, inspect with `CONFIG GET notify-keyspace-events`; if blocked, use the provider's admin UI or API.
- Do not check only desired configuration; confirm the setting applied after any restart or failover required by the provider.

### 11.2. Verifying the Subscriber

- Start the application with `ConfigureRedisAction.NO_OP` if `CONFIG` permission is unavailable.
- Check logs to confirm the Redis message listener container connected and subscribed.
- Create a test session with a short TTL in a test environment.
- Wait for the key to expire and confirm the listener receives the notification or the application emits the corresponding event.
- Repeat after a reconnect or failover to confirm the listener reconnects automatically and continues receiving events.

### 11.3. Verifying ACLs

- Use the application user to create, read, update, set timeouts on, and delete sessions.
- Confirm the user can subscribe to the required expiration channels.
- Inspect `NOPERM` logs and `ACL LOG` if permitted.
- Test a key outside the namespace to verify the ACL actually enforces isolation.
- Test principal-based index operations, not only basic session reads and writes.

## 12. Common Errors

| Symptom | Possible Cause | Remedy |
|---|---|---|
| Startup error on `CONFIG` | Spring Session tries to auto-configure parameters, but managed Redis blocks the command | Configure notifications through the provider and declare `ConfigureRedisAction.NO_OP` |
| Session reads/writes work, but no expiration events arrive | Notifications disabled or subscriber lacks channel permissions | Check `notify-keyspace-events`, `PSUBSCRIBE`, and channel ACLs |
| `NOPERM` on session keys | ACL key pattern misses namespace or lacks required commands | Verify namespace and add least-privilege permissions for actual commands |
| Listener connects but receives no expired events | Missing `E`/`x` flags, wrong database, or unconfigured node/shard | Check flags and provider deployment scope |
| Index retains stale session references | Missed expiration events or cleanup has not run | Check notifications, repository version, and cleanup mechanisms |
| Some instances receive events while others do not | Inconsistent subscriber connections or node/cluster configuration | Inspect each instance and Pub/Sub topology |
| Sessions expire unexpectedly early | Redis eviction due to memory pressure rather than expected TTL | Check `maxmemory`, eviction policy, and `evicted` events |
| Events stop after failover | Subscriber has not reconnected or service switched endpoints/nodes | Check listener container, DNS/endpoints, and failover behavior |

## 13. Deployment Checklist

- Confirm the active repository is indexed Redis and identify the key namespace in use.
- Enable `notify-keyspace-events` as required—typically `Egx`—in the managed Redis configuration layer.
- If the application lacks `CONFIG` permissions, declare `ConfigureRedisAction.NO_OP` to skip auto-configuration.
- Ensure `NO_OP` is never mistaken for having enabled notifications; verify the setting at Redis/provider level.
- Grant a dedicated ACL for the application: namespace-scoped key pattern, expiration channel pattern, and commands required by the repository.
- Avoid granting broad admin privileges, `+@all`, `~*`, or `&*` unnecessarily.
- Test creation, reading, updating, principal indexing, expiration, and deletion using the production-like ACL user.
- Test reconnect/failover and event delivery on the real deployment topology.
- Monitor `NOPERM`, Pub/Sub errors, Redis latency, memory pressure, and evictions.
- Never rely on Pub/Sub expiration events as the sole source for business logic or auditing that requires durability.

On managed Redis, Spring Session must be configured within the provider's permission boundaries: operations enable keyspace notifications, the application skips `CONFIG` commands with `ConfigureRedisAction.NO_OP` when needed, and ACLs restrict access strictly to the keys and channels the repository uses. By verifying TTLs, notifications, subscribers, and ACLs independently, systems can maintain session indexes and expiration events without granting Redis admin privileges to application processes.
