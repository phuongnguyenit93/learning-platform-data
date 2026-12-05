# Manually Deleted Keys, Evicted Keys, and Naturally Expired Sessions

When Spring Session stores sessions in Redis, session data can disappear for multiple reasons. An administrator might explicitly delete a key with `DEL`; Redis might evict a key under memory pressure according to its eviction policy; or a key might expire naturally when its TTL reaches the end. All three cases can prevent the next request from reading the session, yet their operational meanings and impacts on indexes, events, and recoverability are very different.

A Spring Session application uses Redis as a shared store so multiple instances can read the same `HttpSession` state. The repository manages session data, expirations, and auxiliary structures. Consequently, deleting a Redis key directly is not equivalent to ending a session through the Spring Session API. Similarly, eviction due to memory shortage is not a normal expiration under business policy.

This lesson distinguishes the three causes of missing keys, explains how to identify them, details their effects on sessions and principal indexes, covers how to configure Redis notifications, and outlines operational measures to reduce unexpected session loss.

## 1. Three Ways a Session Key Can Disappear

| Cause | Who or what initiates it? | Condition | Meaning |
|---|---|---|---|
| Manual deletion | Administrator, script, application, or Redis command | An operation such as `DEL`, `UNLINK`, `FLUSHDB`, or `FLUSHALL` occurs | An actor explicitly removes data |
| Eviction | Redis | Redis hits the `maxmemory` limit and the eviction policy selects the key | Redis sacrifices data to free memory |
| Natural expiration | Redis per repository-set TTL | The key's retention deadline has arrived | Data is cleaned up according to the configured lifetime |

```mermaid
flowchart TD
    A[Session data in Redis] --> B{Why did the key disappear?}
    B -->|DEL / UNLINK / FLUSH| C[Manual deletion]
    B -->|Hit maxmemory| D[Eviction policy]
    B -->|TTL reached 0| E[Natural expiration]
    C --> F[Session may no longer be readable]
    D --> F
    E --> F
    F --> G[Subsequent requests must treat session as nonexistent]
    C --> H[Check metadata and indexes]
    D --> H
    E --> I[Check TTL, events, and cleanup]
```

One critical point: Redis only knows about keys and storage policies; Redis does not know which user a session represents, when they logged in, or what transaction is underway. Session semantics are defined by Spring Session and the application. Therefore, merely seeing a key disappear does not let you conclude that the user logged out properly.

## 2. What Data Does Spring Session Store in Redis?

With Spring Session Redis, a session is typically stored as a hash alongside auxiliary keys or structures supporting expiration, lookups, and indexing. Default key names usually have a prefix related to `spring:session`, though the exact prefix and layout can vary by configuration and version.

Illustrative key groups:

| Data group | Role |
|---|---|
| Main session hash | Contains ID, access times, timeout, and session attributes |
| Expiration key or expiration-time structure | Supports detecting due sessions and handling lifecycle events |
| Principal index | Supports looking up sessions by principal name when using the indexed repository |
| Auxiliary sets/indexes | Supports listing or cleaning up data as managed by the implementation |

Do not rely on internal key names as a stable API. Before diagnosing, identify the exact Spring Session version, repository in use, and configured prefix. Do not build production scripts assuming all versions use the same number or names of keys.

One session can involve multiple keys. Deleting only the main session hash can prevent requests from reading attributes while leaving behind indexes or auxiliary metadata until cleanup runs. Accidentally deleting an index key can cause principal queries to miss the session even though the session hash still exists. Direct operations on Redis keys should therefore be restricted to controlled diagnostics; ending a session should go through `SessionRepository` or `HttpSession.invalidate()`.

## 3. Manual Deletion: DEL, UNLINK, and Database Flushing

Manual deletion occurs when an actor sends a delete command to Redis. Common commands include:

- `DEL key`: synchronously deletes one or more keys; processing cost depends on data size and structure type.
- `UNLINK key`: unlinks keys from the keyspace and reclaims memory asynchronously in the background, useful for large keys to reduce Redis blocking time.
- `FLUSHDB`: deletes all keys in the current Redis database.
- `FLUSHALL`: deletes all keys across every database in the Redis instance, depending on deployment mode.

`FLUSHDB` and `FLUSHALL` have a massive blast radius. Never use them to "clean up old sessions" in a Redis instance shared with caches or business data. If you need to remove a user's sessions, query by principal via the indexed repository and delete each session with the appropriate API.

### 3.1. Ending a Session Through Application APIs

If handling the current request, you can invalidate the session through the Servlet API:

```java
HttpSession session = request.getSession(false);
if (session != null) {
    session.invalidate();
}
```

Or in a session management service, use the injected `SessionRepository`:

```java
sessionRepository.deleteById(sessionId);
```

These APIs inform the repository which session should end so the implementation can remove data and related metadata. In applications with Spring Security, use the configured logout flow to clear the `SecurityContext`, invalidate the session, and clear the cookie via the resolver.

Do not assemble key names yourself and call `DEL` in a controller. Doing so bypasses Spring Session's abstraction, can leave behind principal indexes or expiration metadata, and prevents lifecycle events from firing as the application expects.

### 3.2. When an Administrator Must Delete Directly

Occasionally manual deletion is needed to clear a corrupted session or test data. A safe procedure should include:

1. Identify the exact Redis deployment, database, prefix, and session ID; avoid using `KEYS *` on production Redis.
2. Verify the session belongs to the target environment and account; never put session IDs into tickets or public logs.
3. Prefer calling an authorized internal admin endpoint or a tool backed by `SessionRepository`.
4. If you must run Redis commands, document the scope and impact on related keys and execute within a controlled window.
5. Afterward, verify the session is no longer readable, principal indexes return no stale results, and auxiliary data does not accumulate abnormally.
6. Record an audit log of the operator, reason, timestamp, and scope; do not expose session IDs or authentication cookies.

Redis can emit keyspace notifications for delete commands if the corresponding event flags are enabled. However, a `del` event in Redis does not automatically guarantee Spring Session completed full session lifecycle handling. Do not rely on having a notification as a substitute for the session deletion API.

## 4. Eviction: Redis Removes Keys Due to Memory Exhaustion

Eviction happens when Redis is configured with a memory limit (`maxmemory`) and memory usage exceeds that limit. Redis selects keys according to `maxmemory-policy` to free memory. This is a resource management mechanism, not a session timeout.

Common policies:

| Policy | Behavior |
|---|---|
| `noeviction` | Does not evict keys automatically; write commands that increase memory may be rejected once the limit is reached |
| `allkeys-lru` | May evict any key by approximated least recently used |
| `allkeys-lfu` | May evict any key by approximated least frequently used |
| `allkeys-random` | Picks any key at random to evict |
| `volatile-lru` | Selects only among keys with a TTL, by LRU |
| `volatile-lfu` | Selects only among keys with a TTL, by LFU |
| `volatile-random` | Picks randomly among keys with a TTL |
| `volatile-ttl` | Prioritizes keys with the shortest remaining TTL |

Redis sessions normally have an expiration, so session keys are eligible for eviction under `volatile-*` policies. Under `allkeys-*`, both session keys and keys without TTLs can be chosen. Thus, setting a TTL does not guarantee Redis will keep a session until its logical deadline if the eviction policy permits removing keys early.

### 4.1. Why Is Eviction Dangerous for a Session Store?

If the main session hash is evicted, the next request cannot read the session even though the user was just active. They may be forced to log in again or the application may create a new session. If an auxiliary key or index is evicted separately, the state gets even messier: the main session remains while principal queries are incomplete; or the index remains while the session is gone, leaving stale results to be cleaned up.

Eviction also impacts sessions shared across multiple instances. One instance cannot reconstruct data from the cookie alone because the cookie usually carries only the session ID. If the repository no longer holds the data, the session state is lost.

### 4.2. `noeviction` Also Carries Risks

`noeviction` prevents Redis from silently selecting session keys to drop, but once `maxmemory` is reached, write commands can fail with OOM errors. Spring Session may fail to save session updates or create new sessions. Requests can then fail and the application must handle datastore errors.

Therefore, `noeviction` does not mean the system is immune to failures. Plan capacity, monitor memory utilization, configure alerts ahead of the limit, and define clearly how the application behaves when Redis rejects writes.

## 5. Natural Expiration: TTL Reaches Its Deadline

Expiration is Redis's mechanism for removing a key automatically when its TTL runs out. Spring Session sets storage lifetimes based on session timeout, and the repository updates lifetimes when sessions are renewed according to its policy.

Redis uses both active and passive expiration checks:

- **Passive:** when a client accesses a key, Redis checks whether it has expired; if expired, the key is not returned as live data.
- **Active:** Redis periodically samples a set of keys with expirations to clean up overdue keys without requiring client access.

Consequently, when TTL hits 0 and when physical memory is freed may not align exactly. Redis ensures expired keys are never served as valid keys, though physical cleanup and expiration notification emission can lag slightly behind the exact timestamp.

### 5.1. TTL and PTTL in Diagnostics

Redis provides `TTL key` for remaining time in seconds and `PTTL key` for milliseconds. Results should generally be interpreted as:

| Result | Meaning |
|---|---|
| Positive number | Seconds or milliseconds remaining before expiration |
| `-1` | The key exists with no expiration attached |
| `-2` | The key does not exist (deleted, expired, or never existed) |

Do not conclude a session lacks a TTL simply because you checked the wrong kind of auxiliary key. Spring Session may use multiple keys per session; TTLs and cleanup timing for the main key, expiration key, and indexes can differ by implementation. Inspect the right keys and cross-check repository configuration.

### 5.2. Logical Expiration vs. Physical Deletion

A session's logical lifetime is determined by `maxInactiveInterval` and last accessed time. The repository must reject a logically expired session even if some auxiliary data still exists in Redis.

Some Spring Session Redis versions/implementations use an auxiliary expiration key and may keep main session data for an extra window to support expiration event processing. Therefore, never assume the main hash key must vanish the exact second `maxInactiveInterval` reaches 0. Rely on repository semantics, not a single isolated key, to determine whether a session is valid.

If a request carries an expired session ID, the application should treat it as a nonexistent session: require re-authentication or create a new session per endpoint flow. Never restore an expired session just because a leftover hash was found.

## 6. Redis Keyspace Notifications and Spring Session Events

Redis can emit keyspace notifications when keys expire, are evicted, or are deleted. These are Pub/Sub notifications, not a durable queue. A subscriber that is down can miss notifications emitted during that downtime.

Common `notify-keyspace-events` flag groups:

| Flag | Meaning |
|---|---|
| `K` | Emit notifications on keyspace channels `__keyspace@...__` |
| `E` | Emit notifications on keyevent channels `__keyevent@...__` |
| `g` | Generic commands, including operations such as `DEL` |
| `x` | Expiration events |
| `e` | Eviction events |

For example, `Ex` enables keyevent notifications for expired keys; `Egx` enables keyevent for generic commands and expiration. Exact configuration should match your Spring Session version, repository type, and the events your application needs to observe. If you also want eviction events, consider the `e` flag; do not assume an expiration-only configuration includes eviction.

Spring Session Redis can use a Redis message listener to receive expiration notifications and publish corresponding session events, such as `SessionExpiredEvent`. When a session is deleted via the repository, the implementation may publish a corresponding deletion event such as `SessionDeletedEvent`. Exact behavior depends on repository and version.

Do not assume a manual `DEL` operation produces the exact same event chain as `SessionRepository.deleteById`. Similarly, a Redis eviction notification does not automatically mean Spring Session will publish `SessionExpiredEvent`. Eviction is out-of-policy data loss; applications must monitor it separately.

### 6.1. Configuring Notifications in Redis

Some Spring Session configurations may require Redis to allow `CONFIG SET` to configure keyspace notifications. In self-managed Redis environments, the configuring account needs appropriate permissions. With managed Redis services that block `CONFIG`, the application may need `ConfigureRedisAction.NO_OP` and require an administrator to configure notifications on the service side.

Example no-op configuration when the provider manages notifications externally:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.ConfigureRedisAction;

@Configuration
public class RedisNotificationConfiguration {

    @Bean
    public ConfigureRedisAction configureRedisAction() {
        return ConfigureRedisAction.NO_OP;
    }
}
```

This configuration does not enable notifications by itself. It only prevents Spring Session from attempting to alter Redis configuration; an administrator must ensure `notify-keyspace-events` is set properly on the Redis service. If notifications are disabled, sessions still expire by TTL and become inaccessible, but listeners/event-driven cleanup may not receive the required notifications.

### 6.2. Event Listeners Should Perform Auxiliary Work Only

Applications can listen to session events to record metrics, audit trails, clean up auxiliary data, or update display state. Never use expiration listeners as the sole point for revoking critical permissions or finalizing business transactions. Pub/Sub is not a durable delivery mechanism; events can arrive late, be dropped when subscribers are down, or fail to emit if notifications are misconfigured.

If business logic requires guaranteed exactly-once or at-least-once execution, persist business events in a durable outbox/queue or use appropriate transactions and retries. Session expiration is solely a technical lifecycle signal.

## 7. Comparing Impacts on the Principal Index

With `@EnableRedisIndexedHttpSession`, the repository maintains an index to find sessions by principal. When a session is lost, the index must be updated or cleaned up to avoid returning invalid results.

| Cause | Session hash | Principal index / metadata | Events |
|---|---|---|---|
| Deleted via repository | Repository deletes per its mechanism | May be updated in the same deletion flow | May publish deletion event per implementation |
| Manual hash deletion | Hash may vanish immediately | Index or auxiliary keys may remain | `del` notification is not guaranteed to become an equivalent Spring Session event |
| Hash eviction | Hash is removed by Redis | Index may persist until cleanup or next check | May produce Redis eviction notification if enabled, not equivalent to session expiration event |
| Natural expiration | TTL-bound key removed over time | Repository processes index/metadata via expiration flow and notifications | May publish `SessionExpiredEvent` if listener and Redis notifications work properly |

If a principal query returns a session ID yet reading the session by ID yields nothing, there may be stale index data or transitional state. Never display a session as active based solely on the index. When listing sessions for a user, re-read the session and handle missing sessions; track the rate of dangling index entries to detect abnormal cleanup.

## 8. Identifying the Cause of a Missing Key

No single check always identifies the cause. When Redis returns `nil` or `TTL` returns `-2`, the key no longer exists, yet current state alone cannot tell whether it was manually deleted, evicted, or naturally expired.

Combine multiple data sources:

| Inspection source | Useful signal | Limitation |
|---|---|---|
| `TTL` / `PTTL` | Tells whether the key exists and how much time remains | Does not explain why a missing key disappeared |
| `INFO stats` | Counters such as `expired_keys`, `evicted_keys` | Aggregate metrics, do not map definitively to a specific session ID |
| `INFO memory` | `used_memory`, `maxmemory`, and memory status | Helps spot memory pressure, does not prove a specific key was evicted |
| Keyspace notifications | Can observe `expired`, `evicted`, `del` if appropriate flags are enabled | Pub/Sub can drop events; requires an active subscriber |
| Infrastructure Redis audit/command logs | Can locate `DEL`, `UNLINK`, flush operations, and actor | Depends on whether the service logs commands; not all Redis deployments offer full audits |
| Spring Session events and application logs | Shows whether the repository processed deletion/expiration | Reflects only what listeners received and the application logged |

The `expired_keys` and `evicted_keys` counters are cumulative Redis metrics that reset on server restart or vary by environment. Track deltas over time rather than reading absolute values alone. If `evicted_keys` increases while sessions vanish early, that signals a need to investigate memory pressure and policy.

To list keys during diagnostics, prefer `SCAN` over a known prefix with rate limiting. Avoid `KEYS` on large databases because it can block Redis while scanning the entire keyspace. Do not run bulk delete commands during diagnostics.

## 9. Configuring maxmemory and Choosing an Eviction Policy

Choose a policy based on Redis's role. If Redis only holds rebuildable cache data, eviction may be part of the design. If Redis is an authentication session store, losing sessions before timeout is an experience and security incident that must be taken seriously.

Common operational approaches:

- Dedicate a separate Redis deployment for sessions or clearly separate session resources/keyspace from cache workloads prone to eviction.
- Estimate concurrent sessions, average attribute size, hash/index overhead, and lifetimes to plan memory capacity.
- Set `maxmemory` with headroom for replication, persistence, fragmentation, and traffic spikes per deployment architecture.
- Choose `noeviction` if avoiding silent session drops is paramount, while pairing it with early alerting and OOM write-failure handling.
- If using `volatile-*` or `allkeys-*`, accept that sessions can be evicted before timeout and design a smooth re-authentication experience.
- Never use `volatile-ttl` assuming it only evicts expired sessions; the policy can pick the key with the shortest remaining TTL even while that key is still valid.

No policy replaces capacity sizing and monitoring. Redis uses additional memory beyond key payloads for allocator fragmentation, replication buffers, client buffers, and persistence. Monitor service-level operational metrics, not just total session payload size.

## 10. Handling Application Errors When Sessions Are Gone

When the repository does not find a session, Spring Session normally treats it as nonexistent. Applications should not fabricate a fake authenticated state to mask session loss.

Appropriate behavior depends on the endpoint:

- Endpoints requiring login: return `401` or redirect to login via Spring Security.
- Endpoints allowing guests: create a new session if needed and continue in anonymous state.
- Multi-step workflows: notify the user that the session expired and allow recovering drafts from business storage if available.
- Payment/order operations: verify transaction status in the primary data source; do not rely on lost session data.
- Critical APIs: distinguish a nonexistent session from an unreachable Redis instance. Do not turn every repository error into `401` if the true cause is infrastructure unavailability.

If Redis loses connectivity, the repository may throw an exception instead of returning an empty session. The application must classify the error, emit metrics, and return an appropriate temporary service error response. Do not retry indefinitely or silently create a new session without knowing whether the previous write succeeded.

## 11. Testing the Three Key-Loss Scenarios

Tests should reproduce each cause separately to confirm the application and repository respond properly:

| Case | How to simulate in test environment | What to verify |
|---|---|---|
| Deletion via repository API | Create a session then call `deleteById` or `invalidate()` | Session is no longer readable; index and events are handled per repository |
| Manual deletion | Create a session, locate the right test key, then run `DEL`/`UNLINK` | Subsequent request cannot read session; check leftover metadata/index and do not assume standard events |
| Natural expiration | Create a session with a short timeout, wait or control test time | Session expires logically; TTL and notifications behave per configuration |
| Eviction | Dedicated test Redis with low `maxmemory` and chosen policy | `evicted_keys` can be observed, sessions disappear early, and the application handles it safely |
| `noeviction` OOM | Use memory-capped test Redis and generate write load | Session write failure is detected rather than treated as normal logout |
| Missing keyspace notifications | Disable notifications in test | Session still becomes invalid after TTL, though listeners must not be assumed to receive notices |
| Stopped subscriber | Stop the listener while keys expire | Application does not rely on Pub/Sub as a durable queue |
| Stale index | Create an indexed session then manually delete the hash in test Redis | Query flows do not display the session as active and cleanup detection exists |
| Multiple instances | Create session on A, read on B, then test expiration/eviction | Both instances react consistently with the shared repository |

Never run eviction or flush experiments on production Redis. Use containers or dedicated test Redis with synthetic data and explicit resource limits. Check logs, metrics, HTTP responses, and repository state; verifying only that a key vanished is insufficient.

## 12. Common Issues and Fixes

| Symptom | Possible cause | What to do |
|---|---|---|
| Users logged out before idle timeout | Session keys were evicted or manually deleted | Check `evicted_keys`, audit logs, and admin actions; review policy and Redis isolation |
| Session hash gone but principal index remains | Deletion/eviction bypassed repository cleanup flow | Check stale indexes, expiration notifications, and use repository APIs to delete sessions |
| Session expired but listener did not run | `notify-keyspace-events` missing flags or subscriber down | Check `Ex`, listener container, CONFIG permissions, and managed Redis settings |
| Redis still holds keys after logical timeout | Auxiliary keys/grace period or delayed physical cleanup | Check repository semantics; verify the session is not returned as valid |
| `evicted_keys` rising rapidly | `maxmemory` too low or Redis shared with heavy workloads | Increase capacity, separate workloads, review policy and session size |
| Session writes failing with OOM | `noeviction` and Redis hit memory limit | Free/add memory, alert early, and handle repository errors |
| `FLUSHDB` logged out all users | Flushed the entire database holding sessions | Isolate databases/deployments, recover per runbook, and avoid broad flushes |
| `expired` event did not arrive at exact TTL | Redis expiration is asynchronous; notifications are not precision timers | Do not use events as deadlines; check logical timeout on read |
| Cannot determine why keys disappeared | Only inspecting key state after disappearance | Combine metrics, notifications, audit logs, and application logs from before the incident |

## 13. Diagnostic Workflow When Sessions Disappear

When users report unexpected logouts, investigate in this order:

1. Confirm which cookie/session ID the request sent and which Redis deployment it reached.
2. Check the repository, prefix, database index, and Spring Session version of the instance handling the request.
3. Determine whether the session still exists; if so, check the TTL of the right key and auxiliary keys per implementation.
4. Check logical timeout, last-accessed time, and `maxInactiveInterval` to see if the session validly expired.
5. Compare deltas of `expired_keys` and `evicted_keys`; inspect `maxmemory`, `maxmemory-policy`, and memory pressure.
6. Check audit/command logs or keyspace notifications for `del`, `expired`, or `evicted` if infrastructure records them.
7. Check Spring Session events, listener health, Redis connectivity, and OOM/ACL/TLS errors.
8. For indexed repositories, verify whether principal indexes still reference nonexistent sessions.
9. Handle requests according to actual authentication state; never restore access merely because an old cookie remains in the browser.
10. Document root cause and adjust sizing, policy, operational permissions, or monitoring to prevent recurrence.

## 14. Safe Operations Principles

- Treat a Redis session store as critical authentication data, not an expendable cache.
- Never run `FLUSHDB`/`FLUSHALL` on Redis holding production sessions without an approved impact plan.
- Use `SessionRepository` or `HttpSession.invalidate()` to end sessions cleanly within their lifecycle.
- Monitor `expired_keys`, `evicted_keys`, `used_memory`, `maxmemory`, OOM errors, and repository latency.
- Ensure keyspace notifications are properly configured if the application relies on expiration events; remember Pub/Sub is not durable.
- Choose an eviction policy suited to Redis's role and understand that `volatile-*` can still evict valid sessions.
- Never use expiration events as the sole mechanism for critical business logic.
- Test eviction, manual deletion, expiration, and OOM on dedicated Redis before deployment.

Manual deletion, eviction, and natural expiration can all make a session unreadable, yet only expiration reflects the TTL set by the repository. Manual deletion is an external action outside the session lifecycle; eviction is a consequence of memory pressure and policy; expiration is Redis's normal timeout mechanism. When applications use the proper repository APIs, monitor keyspace events and metrics, and size Redis appropriately, managing sessions across multiple instances becomes easier to diagnose and far less prone to unexpected session loss.
