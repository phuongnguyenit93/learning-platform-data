# Configuring Session Cleanup and the Scope of Schedule Impact

Spring Session Redis can set TTLs on session data, yet the moment Redis actually emits an expiration notification does not always coincide exactly with when the TTL reaches 0. With `RedisIndexedSessionRepository`, Spring Session adds a periodic background task to access scheduled expiration keys, helping Redis emit expiration events and allowing the repository to handle the session lifecycle.

This schedule is configured via `cleanupCron` on `@EnableRedisIndexedHttpSession` or the Spring Boot property `spring.session.data.redis.cleanup-cron`. By default, the task runs every minute. Understanding the exact scope of this schedule helps balance event-processing latency against Redis load, especially when an application has multiple instances sharing a session store.

## 1. Distinguishing Session TTL from the Cleanup Schedule

Two configurations are commonly confused:

- **Session timeout / TTL:** determines when a session is no longer valid due to inactivity. The repository writes this expiration to Redis.
- **Cleanup cron:** determines how often the repository's background task checks tracked expiration milestones and touches the relevant keys so Redis performs expiration if the TTL has elapsed.

For example, a session has an inactivity timeout of 30 minutes. Once 30 minutes elapse, the session must be treated as expired by application logic. However, Redis may emit the expired notification later because Redis's expired-key cleanup mechanism does not guarantee emitting an event at the exact instant TTL hits 0. The cleanup task proactively touches keys at scheduled milestones to make expiration detection more predictable.

`cleanupCron` neither extends nor shortens `maxInactiveInterval`. Changing the cron from every minute to every five minutes does not allow a session to stay valid five minutes longer; it only changes the cadence of the background task assisting expiration handling.

## 2. Why Does RedisIndexedSessionRepository Have a Cleanup Task?

`RedisIndexedSessionRepository` stores sessions and auxiliary indexes in Redis. The repository also needs to detect when sessions are deleted or expire so it can publish events such as `SessionDeletedEvent` and `SessionExpiredEvent`. Applications can use these events to close WebSockets tied to a session, release resources, or update observability state.

Redis provides keyspace notifications. When a key expires or is deleted, Redis can emit notifications to subscribers. Spring Session uses these notifications to identify the corresponding session and perform lifecycle processing.

However, Redis may emit expired notifications only when a key is accessed or when Redis's active expiration mechanism happens to clean up that key. An unaccessed key can remain in memory after its TTL reaches 0. Relying solely on passive/organic Redis notifications can therefore delay `SessionExpiredEvent`.

The cleanup task bridges this delay by reading scheduled expiration mappings and touching the corresponding expiration keys. Accessing the key prompts Redis to check its TTL; if the TTL has elapsed, Redis deletes the key and emits a keyspace notification. The repository then processes the notification and publishes the corresponding Spring event.

## 3. Expiration Key Structure in Redis

To retain session data long enough for event processing, the indexed repository does not set the expiration TTL directly on the session hash to the exact moment the session expires. Instead, the repository uses a separate expiration key and time-bucketed sets.

With the default `spring:session` namespace, illustrative keys look like:

| Key type | Example | Purpose |
|---|---|---|
| Session hash | `spring:session:sessions:<id>` | Stores session attributes and metadata |
| Session expiration key | `spring:session:sessions:expires:<id>` | Has a TTL at the time the session should expire and emit a notification |
| Expiration bucket | `spring:session:expirations:<minute>` | Tracks expiration keys expected to expire around a given minute |

A session save flow can produce equivalent Redis operations such as:

```redis
HSET spring:session:sessions:<id> creationTime <timestamp>
HSET spring:session:sessions:<id> maxInactiveInterval 1800
EXPIRE spring:session:sessions:<id> 2100

SET spring:session:sessions:expires:<id> ""
EXPIRE spring:session:sessions:expires:<id> 1800

SADD spring:session:expirations:<minute> expires:<id>
EXPIRE spring:session:expirations:<minute> 2100
```

These numbers illustrate a 30-minute session timeout. In the indexed repository storage layout, the session hash may be kept for roughly five extra minutes after the actual expiration time so Spring Session can still read necessary data while handling events. The `expires:<id>` key expires at the time the session should end. Expiration buckets group keys by minute so the background task can find keys that are due or overdue.

Key names, internal structures, and extra retention windows are implementation details; applications should not depend directly on them as a stable API. Rely on the repository API and documentation for your exact Spring Session version.

## 4. The Cleanup Task Touches Keys Instead of Directly Deleting Sessions

When it runs, the cleanup task retrieves expiration buckets that have reached their check time and touches the expiration keys listed in them. It does not simply delete every session present in the bucket.

The reason is that expiration mappings may not be completely synchronized with session updates. For example, a new request might renew a session right around the time the cleanup task processes an older bucket. If the task sent `DEL` on the session key based on a stale mapping, it could accidentally delete a freshly renewed session.

By only touching the expiration key, Redis itself enforces the key's current TTL. If the TTL has not elapsed, the key remains and the session is not deleted just because the cleanup task ran. If the TTL has elapsed, Redis performs expiration and emits a notification as configured. This approach reduces the risk of race conditions between session-renewing requests and the cleanup task.

The cleanup task is thus a mechanism supporting expiration notifications and expiration mapping processing. It is not a business batch job that decides on its own which users to log out.

## 5. Default Schedule and Cron Syntax

`RedisIndexedSessionRepository` runs the cleanup task every minute by default. Spring cron expressions use six fields, starting with seconds:

```text
second minute hour day-of-month month day-of-week
```

Some examples:

| Expression | Schedule |
|---|---|
| `0 * * * * *` | Top of every minute |
| `0 */2 * * * *` | Every two minutes |
| `0 */5 * * * *` | Every five minutes |
| `0 0 * * * *` | Top of every hour |

For example, `0 */5 * * * *` runs at second 0 of minutes divisible by 5. This is Spring cron syntax; do not copy a five-field Unix cron daemon expression verbatim.

The one-minute default is usually a reasonable starting point. Only change it when operational data shows the current frequency creates unnecessary load or expiration processing latency fails to meet requirements.

## 6. Configuring via @EnableRedisIndexedHttpSession

When a Servlet application uses explicit Spring Session configuration, you can set `cleanupCron` directly on the annotation:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisIndexedHttpSession;

@Configuration(proxyBeanMethods = false)
@EnableRedisIndexedHttpSession(
        maxInactiveIntervalInSeconds = 1800,
        redisNamespace = "orders:session",
        cleanupCron = "0 */2 * * * *"
)
public class RedisSessionConfiguration {
}
```

This example sets a 30-minute default timeout and instructs the cleanup task to run every two minutes. `redisNamespace` isolates this application's session data from other applications sharing Redis.

To keep the default schedule, omit the `cleanupCron` attribute. To disable the periodic task, Spring supports `Scheduled.CRON_DISABLED`:

```java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisIndexedHttpSession;

@Configuration(proxyBeanMethods = false)
@EnableRedisIndexedHttpSession(
        cleanupCron = Scheduled.CRON_DISABLED
)
public class RedisSessionConfiguration {
}
```

This value disables the repository's cleanup schedule. Redis TTLs are still set on the keys and Redis can still emit notifications when it removes expired keys on its own. However, there is no longer a periodic task proactively touching expiration keys, so events may arrive later if Redis has not yet selected those keys for active expiration.

Do not disable cleanup merely to save a few Redis commands if your application depends on expiration events to clean up WebSockets or other resources. Measure latency and test the impact before changing it.

## 7. Configuring via Spring Boot Properties

If you use Spring Boot auto-configuration with the indexed repository, you can set the cron in `application.yml`:

```yaml
spring:
  data:
    redis:
      host: ${REDIS_HOST:localhost}
      port: ${REDIS_PORT:6379}
  session:
    data:
      redis:
        repository-type: indexed
        namespace: orders:session
        cleanup-cron: "0 */2 * * * *"
    timeout: 30m
```

The `spring.session.data.redis.cleanup-cron` property only applies when the repository type is `indexed`. The basic Redis repository does not share this cleanup task and does not use this property. Older Spring Boot versions may not support the exact same property or prefix; check the configuration metadata of your project's running version.

If you need to disable the schedule in Boot configuration, you can use the Spring-supported disabled cron value:

```yaml
spring:
  session:
    data:
      redis:
        repository-type: indexed
        cleanup-cron: "-"
```

When using auto-configuration, do not also add `@EnableRedisIndexedHttpSession` just to set the cron. Choose one configuration path to avoid both mechanisms creating repositories or filters simultaneously.

## 8. Scope of Impact of Cleanup Cron

The cleanup schedule has a narrower scope than session timeout. Distinguish the following components:

| Component | Controlled by cleanup cron? | Meaning |
|---|---|---|
| `maxInactiveInterval` | No | Determines the inactivity timeout of the session |
| TTL on Redis keys | Not directly | Redis enforces the expiration written by the repository |
| Indexed repository cleanup task | Yes | Determines how often expiration mappings/keys are touched |
| Keyspace notifications | Not directly | Determines whether Redis emits expiration/deletion notifications |
| `SessionExpiredEvent` | Indirectly affected | Event depends on notifications and when the task/Redis detects expiration |
| Browser cookie | No | Cookies are handled by the resolver and cookie attributes |
| JDBC repository | No | JDBC has its own cleanup schedule |

Therefore, slowing down the cron is not a way to extend sessions; speeding up the cron is not a way to expire sessions earlier either. A cookie surviving after the session expires does not revive the session. `SessionRepository` must still reject expired sessions based on their timestamps.

The cleanup cron in this guide applies to `RedisIndexedSessionRepository` for Spring Session Servlet. `RedisSessionRepository` does not have the same indexed expiration cleanup mechanism. Reactive repositories have their own cleanup customization APIs; do not mechanically apply this Servlet property to WebFlux. JDBC also has an independent cleanup cron property and does not use `spring.session.data.redis.cleanup-cron`.

## 9. Schedule Scope in Multi-Instance Systems

A cron expression is configured within the application's ApplicationContext. When an application deploys multiple replicas and each replica creates a `RedisIndexedSessionRepository`, assume each context can register its own local cleanup schedule.

For example, three instances sharing the `orders:session` namespace:

```mermaid
flowchart TB
    A["App instance A<br/>cleanup cron"] --> R[("Shared Redis")]
    B["App instance B<br/>cleanup cron"] --> R
    C["App instance C<br/>cleanup cron"] --> R
    R --> E["Expiration keys / buckets"]
```

Instances access the same set of expiration mappings. That can produce overlapping checks and increase Redis command counts. Cron itself provides no leader election or distributed lock to ensure only one instance runs.

The repository is designed to touch expiration keys and let Redis enforce TTL, rather than deleting session keys from a potentially stale list. Even so, do not increase replica count or set an overly aggressive cron without measuring load. As you scale out, the number of local schedules can grow with the number of ApplicationContexts.

Operational principles:

- Keep the cron configuration consistent across instances of the same application.
- Use the same namespace, timeout, and repository configuration across the cluster.
- Monitor Redis command rate and latency as replica counts grow.
- Do not rely on the cleanup cron as a mechanism guaranteeing that a side effect runs only once.
- If business logic requires exactly-once processing or durable auditing, use a message broker/outbox and idempotency instead of session cleanup events.
- Avoid sharing a namespace across multiple independent applications if they do not share the same session lifecycle.

## 10. Keyspace Notifications Must Be Configured Properly

The cleanup task touches expiration keys so Redis emits an event when TTL has elapsed. Still, the application requires Redis keyspace notifications to be enabled for the event groups used by Spring Session.

A common configuration is:

```text
notify-keyspace-events Egx
```

These flags enable keyevent notifications along with the required generic and expired event groups. You can inspect Redis configuration in permitted environments:

```redis
CONFIG GET notify-keyspace-events
```

Spring Session can attempt to configure notifications itself during initialization. In secured Redis environments, the provider may block `CONFIG SET` or withhold configuration permissions. In that case, an administrator must enable notifications in the managed Redis service configuration first, and the application can disable automatic configuration using a bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.ConfigureRedisAction;

@Configuration(proxyBeanMethods = false)
public class RedisNotificationConfiguration {

    @Bean
    ConfigureRedisAction configureRedisAction() {
        return ConfigureRedisAction.NO_OP;
    }
}
```

`ConfigureRedisAction.NO_OP` means the application does not modify `notify-keyspace-events` itself. It does not enable notifications on Redis's behalf. If you use `NO_OP` without an administrator having already enabled the proper configuration, expiration/deletion events may not be delivered to Spring Session listeners.

Do not run `CONFIG SET` arbitrarily in production if Redis configuration is managed centrally. Changing notifications can affect other applications sharing the same Redis instance.

## 11. Choosing Frequency Based on Latency and Load

Cleanup frequency is an operational trade-off. Running more frequently can trigger expiration events closer to the expected time, but also increases reads against expiration buckets. Running less frequently reduces background activity, though events may be processed later if Redis has not yet removed keys on its own.

| Goal | Configuration direction | What to observe |
|---|---|---|
| Start with default behavior | Keep `0 * * * * *` | Redis command rate and event latency |
| Reduce scans when background load is significant | Consider a multi-minute interval | `SessionExpiredEvent` latency and remaining expired keys |
| Need events detected sooner | Keep or increase frequency vs. default if appropriate | Redis CPU/network and per-instance load |
| Do not need cleanup events | Consider disabling only after evaluating dependencies | Impact on listeners, WebSockets, and related resources |

There is no single optimal cron expression for every system. Use data on session counts, expiration distribution over time, replica count, and Redis cost to decide. If events are only used for telemetry, a few minutes of delay may be acceptable. If events close connections or release critical resources, test thoroughly before reducing frequency.

## 12. Diagnosing When Sessions Expire Yet Cleanup or Events Are Slow

When a user's session has expired yet related data or resources remain, separate session validation from key cleanup and event handling.

Proceed in order:

1. Check the session's `maxInactiveInterval` and last accessed time.
2. Confirm the actual repository is `RedisIndexedSessionRepository` if the application depends on cleanup cron and indexed events.
3. Check whether `cleanupCron` or `spring.session.data.redis.cleanup-cron` is bound as expected.
4. Confirm the application's scheduler is running and no errors occur when the task accesses Redis.
5. Check that `notify-keyspace-events` includes the required flags.
6. Check that the Redis message listener container remains connected and receives notifications.
7. Confirm the namespace used by the repository matches the namespace observed in Redis.
8. Check that all instances share the same version and configuration, avoiding one node using indexed while another uses the basic repository.
9. Inspect logs and metrics to distinguish Redis errors, subscriber errors, scheduled task failures, and application listener errors.

A logically expired session should not be accepted merely because the hash key temporarily remains. The repository's `findById` checks expiration state and does not return expired sessions. The cleanup task and events primarily support physical data cleanup and dependent resources.

If Redis notifications are not working, do not blindly increase cron frequency. The task touches keys to help Redis emit events when TTL has elapsed, but it does not replace keyspace notification configuration or subscriber connectivity.

## 13. Testing Cleanup Cron

Test against real Redis or a production-equivalent environment because mock repositories do not fully simulate TTL and keyspace notifications.

A test scenario:

1. Configure the indexed repository with a short timeout in a test profile.
2. Set the cleanup cron to a short interval suited to test runtime.
3. Create a session and confirm the session/expiration keys are created in the expected namespace.
4. Send no further requests to keep the session alive until timeout.
5. Wait for Redis expiration and the cleanup task to process the corresponding bucket.
6. Confirm the repository no longer returns the expired session.
7. Listen for `SessionExpiredEvent` and verify the event is published when keyspace notifications are working.
8. Disable notifications in a separate test environment to observe the difference between a session becoming invalid and an event not being received.
9. Run two instances sharing a namespace to observe the effect of duplicate cleanup schedules and verify no business side effects are duplicated.
10. Disable the cleanup task and verify TTL is still enforced, while noting events may arrive later.

Tests should use short enough timeouts and crons to keep runtime low, while avoiding fixed sleeps right on timing boundaries. Use Awaitility or bounded polling to wait for repository/event conditions to appear. When testing events, set an overall timeout and diagnostic logging if notifications do not arrive.

## 14. Common Misconceptions

**Increasing cleanup cron frequency to extend sessions.** Cron does not adjust timeout. Configure `maxInactiveInterval` if session lifetime requirements change.

**Increasing cleanup cron frequency to delete sessions earlier.** Session timeout and Redis TTL determine when a session expires. Cron only assists in triggering expiration detection.

**Assuming the cleanup task runs once across the entire cluster.** Every ApplicationContext with a repository can register its own schedule. There is no leader election guarantee from a cron expression alone.

**Assuming cron replaces keyspace notifications.** The cleanup task touches keys; Redis must still emit notifications and Spring Session still needs a subscriber to deliver events.

**Assuming an expired Redis key means all session data disappears immediately.** The indexed repository keeps session data for an additional window to support event handling. A session becoming invalid does not mean every physical key vanished instantly.

**Using Redis properties for JDBC or WebFlux.** JDBC has its own cleanup configuration; reactive indexed Redis has a different cleanup customization mechanism. Use the right repository and version-appropriate properties.

**Disabling cron without checking listeners.** Features such as WebSocket cleanup may depend on session destruction events. Audit all consumers before disabling.

## 15. Safe Deployment Process

Before changing the cleanup schedule in production:

1. Confirm the running repository is indexed and the Spring Session/Boot version supports the property you intend to use.
2. Measure baselines for Redis command rate, session count, expiration event latency, and listener failure count.
3. Pick a cron expression with a clear objective, starting from the default if you lack data.
4. Test in staging with a replica count close to production and representative session volume.
5. Confirm keyspace notifications and Redis listeners are working.
6. Test session expiration, logout, WebSocket cleanup, and routing requests across instances.
7. Deploy uniform cron, namespace, and repository type across all instances.
8. Monitor Redis load, scheduler errors, event latency, and physical sessions remaining after expiration.
9. If results degrade, revert to the default cron and investigate notifications or listeners before increasing frequency further.

`cleanupCron` is one piece of `RedisIndexedSessionRepository`'s expiration mechanism. It lets a background task touch expiration keys so Redis detects elapsed TTLs and sends notifications to Spring Session. The schedule affects expiration event processing latency and Redis load, while valid session lifetime remains governed by timeout and TTL. In multi-instance clusters, account for local schedules per node, notification configuration, and listener idempotency under duplicate delivery.
