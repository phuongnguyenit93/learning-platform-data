# TTL, Cleanup Tasks, and Expiration Events Do Not Arrive at One Fixed Point in Time

Spring Session Data Redis stores sessions in Redis and uses expiration limits to determine when a session is no longer valid. When the idle timeout reaches its threshold, the application must stop accepting that session. However, when a session expires logically, when Redis deletes the physical key, and when the application receives an expiration event can all happen at different times.

This distinction is critical in operations. A key still visible in Redis does not necessarily mean the session is still valid; a listener that has not received an event does not mean the session has not expired either. Understand the three mechanisms separately: **Redis TTL**, **cleanup of expired data**, and **keyspace notifications/Spring Session events**.

## 1. What Does TTL Represent?

TTL (time to live) is the remaining time before Redis considers a key due to expire. Redis supports setting expiration in seconds or milliseconds, and returns remaining time via `TTL` or `PTTL`.

```text
EXPIRE session-key 1800
TTL session-key
PTTL session-key
```

The commands above only illustrate Redis expiration at the key level. In a Spring Session application, the repository manages session keys and metadata itself; do not run `EXPIRE` directly to modify internal Spring Session keys.

TTL results typically have the following meanings:

| Result | Meaning |
|---|---|
| Positive number | Seconds remaining before the key expires |
| `-1` | The key exists but has no expiration attached |
| `-2` | The key does not exist at the time of inspection |

`TTL` only describes a single specific key. A Spring Session session may involve multiple keys or supporting structures such as an expiration key, indexes, or auxiliary data. Therefore, the TTL of one key does not always reflect the full state of the entire session.

## 2. Logical Expiration and Physical Deletion Are Two Different Moments

When the idle timeout reaches its threshold, the session is no longer permitted for use by policy. Redis might not delete the key at that exact instant. Redis manages expiration through a combination of two approaches:

- **Lazy expiration:** when a key is accessed, Redis checks whether the key has expired; if it has expired, the key is not returned as valid data and may be deleted immediately during the access.
- **Active expiration:** Redis actively checks keys with expirations on a periodic cycle and deletes those that have reached their deadline without waiting for a client access.

Active expiration helps clean up expired keys even if no request reads the key again. However, it is not a schedule that guarantees every key is deleted at the exact millisecond TTL reaches 0. Redis must balance expiration cleanup work with serving other commands, so physical deletion timing can lag behind the deadline.

This leads to two conclusions:

1. **Do not use the physical existence of a key as the basis for granting access.** The repository and Spring Session must decide whether a session is still valid.
2. **Do not use the moment a key disappears as a precise business clock.** If you need a security deadline, check the deadline in the request flow; if you need a business processing schedule, use an appropriate scheduler or queue.

For example, a session has a 30-minute idle timeout and its last access was recorded at 10:00. From 10:30 onward, the session has exceeded its inactivity threshold. A supporting key for the session may still appear in Redis briefly due to active expiration or auxiliary repository structures. Requests using that session must still be rejected according to expiration logic.

## 3. How Does Spring Session Update Expiration?

When a request passes through `SessionRepositoryFilter`, Spring Session looks up the session from the repository. If the request is associated with a valid session, the last access metadata is updated according to the request lifecycle. `maxInactiveInterval` specifies the maximum inactivity duration; the repository uses this information to calculate expiration and update Redis when saving the session.

Conceptual flow:

```mermaid
sequenceDiagram
    participant Client as Browser
    participant Filter as SessionRepositoryFilter
    participant Repo as Redis Session Repository
    participant Redis as Redis
    participant Listener as Spring Session Listener

    Client->>Filter: Request with session cookie
    Filter->>Repo: Find session by ID
    Repo->>Redis: Read session/metadata
    Redis-->>Repo: Data if still valid
    Repo-->>Filter: Session or not found
    Filter->>Filter: Update lastAccessedTime when request uses session
    Filter->>Repo: Save session at end of request
    Repo->>Redis: Write metadata and update expiration
    Redis-->>Listener: Keyevent expired when key physically expires
    Listener->>Listener: Publish Spring Session event if supported by repository
```

This is a conceptual diagram. Exact saving, flushing, and key layout depend on the Redis repository type, configuration, and Spring Session version. Do not rely on internal key names to write business logic.

The idle timeout can be set as a default via Spring Boot configuration:

```yaml
spring:
  session:
    timeout: 30m
    redis:
      namespace: storefront:sessions
```

Or set individually on `HttpSession`:

```java
HttpSession session = request.getSession();
session.setMaxInactiveInterval(30 * 60); // seconds
```

The `maxInactiveInterval` value is an idle timeout. If the user keeps sending requests tied to the session, the inactivity deadline is refreshed. It is not an absolute timeout; to limit total login age, the application needs a separate policy.

## 4. What Are Redis Keyspace Notifications?

Redis keyspace notifications are a mechanism for publishing Pub/Sub messages when certain events occur on keys, such as a key being deleted, expired, or modified. For expiration events, Redis can emit notifications on keyevent or keyspace channels depending on configuration.

Spring Session Data Redis can use expired key notifications to publish lifecycle events such as `SessionExpiredEvent`. Whether and how events are published depends on the repository implementation. With an indexed Redis repository, Spring Session can register a listener for expiration events to translate expired keys into corresponding session events.

Redis typically does not enable all keyspace notification types by default because emitting events has CPU and network overhead. To receive expiration events, Redis must be configured with the appropriate notification flags. A common configuration shown in Spring Session documentation is:

```text
CONFIG SET notify-keyspace-events Egx
```

In this string, `E` enables keyevent notifications, `g` includes generic events, and `x` includes expired events. Configuration must be verified for your Redis version and how the Spring Session repository listens. With managed Redis services, `CONFIG SET` may be blocked; in that case, configure parameter groups or equivalent settings supported by the provider.

Do not automatically run configuration commands on every application startup in production if the application account lacks `CONFIG` privileges. Manage Redis configuration at the infrastructure layer and verify notification status after deployment.

## 5. Why Do Expiration Events Not Arrive at the Exact TTL Time?

Expiration events are typically emitted when Redis actually removes the expired key, not as a precision timer triggered at the exact instant TTL hits 0. Several reasons cause event receipt time to drift from the logical deadline:

- **Active expiration runs periodically:** Redis checks and cleans up expired keys via an internal mechanism, without guaranteeing an individual callback for each key at its exact deadline.
- **The key has not been accessed:** lazy expiration only happens when a key is accessed; if active expiration has not selected that key yet, the key may still physically exist.
- **High Redis load:** a large key count or high command load can delay physical cleanup and notification emission.
- **Auxiliary repository structures:** Spring Session may use separate expiration keys and auxiliary data to ensure listeners still have enough information to process events. Those keys have different lifecycles.
- **Disconnected subscriber:** keyspace notifications use Redis Pub/Sub; messages emitted while a subscriber is disconnected are not buffered for replay after the subscriber reconnects.
- **Incorrect notification configuration:** if Redis is not emitting the required expired events, the listener will not receive messages even though the key expired.
- **Failover or restart:** the listener connection can be interrupted during a Redis role switch or restart; messages emitted during the interruption can be lost.

Therefore, `SessionExpiredEvent` is useful for operational reactions or auxiliary cleanup, but it is not a real-time timer and not a guaranteed complete audit source for every expiration.

## 6. Spring Session Events and How to Use Them

Spring Session provides lifecycle event types, among which the most common are:

| Event | Meaning |
|---|---|
| `SessionCreatedEvent` | A new session is created |
| `SessionDeletedEvent` | The session is explicitly deleted or removed through the repository |
| `SessionExpiredEvent` | The repository detects the session has expired and publishes the corresponding event |

You can use `@EventListener` to update metrics, write filtered logs, or clean up auxiliary data:

```java
import org.springframework.context.event.EventListener;
import org.springframework.session.events.SessionCreatedEvent;
import org.springframework.session.events.SessionDeletedEvent;
import org.springframework.session.events.SessionExpiredEvent;
import org.springframework.stereotype.Component;

@Component
class SessionLifecycleEvents {

    @EventListener
    void onCreated(SessionCreatedEvent event) {
        // Increment session_created metric.
    }

    @EventListener
    void onDeleted(SessionDeletedEvent event) {
        // Increment session_deleted metric or clean up auxiliary resources.
    }

    @EventListener
    void onExpired(SessionExpiredEvent event) {
        // Increment session_expired metric or emit an idempotent business signal.
    }
}
```

Listeners should never log raw session IDs or dump session attributes. If log correlation is needed, use a protected HMAC fingerprint and store it only in an access-restricted logging system.

Not every repository has the same capability to publish all events. Verify the repository type in use, keyspace notification configuration, and behavior in your project's Spring Session version. Run integration tests against real Redis to confirm listeners receive events properly under normal conditions.

## 7. Listeners Must Be Idempotent and Tolerate Delayed Events

An expiration event may arrive after the deadline, may arrive after auxiliary data has already been cleaned up, or may never arrive due to subscriber interruption. Listeners should be designed to be:

- **Idempotent:** processing the same notification multiple times causes no incorrect side effects. For example, deleting an auxiliary mapping if it still exists; if already deleted, the operation still completes normally.
- **Not dependent on intact session data:** do not assume all attributes are readable by the time the event arrives.
- **Bounded by timeouts:** calls to external services must not block the listener thread indefinitely.
- **Observable on errors:** record metrics/logs by error type and filtered correlation ID; do not log raw IDs or attributes.
- **Free of authorization logic:** the listener is not the place that decides whether a request is allowed to continue.
- **Retryable:** if business cleanup must be guaranteed to complete, persist the work to an appropriate durable queue or outbox instead of relying solely on Pub/Sub notifications.

For example, when a session expires, an application wants to clean up an auxiliary mapping `user-to-live-connection`. The listener can ask a service to delete the mapping if it exists. If the message is duplicated, deletion must remain safe. If cleaning up the mapping must be strictly guaranteed, a periodic reconciliation job is needed to find orphaned mappings.

## 8. Do Not Use Expiration Events as the Sole Security Mechanism

Suppose an application uses `SessionExpiredEvent` to revoke access. If the listener disconnects and misses the event, a system relying solely on events can leave stale state behind. The right approach is to verify session validity directly on the request through Spring Session and the security policy.

Points to keep clear:

1. The repository must reject an expired session when a request attempts to use it.
2. Absolute timeout, if required, must be checked on the request using its own timestamp and policy.
3. Expiration events are for metrics, cleanup, or auxiliary notifications.
4. Access to business resources must be verified at the security layer on every request.
5. JWTs, refresh tokens, or remember-me credentials have their own lifecycles; deleting a session does not automatically revoke them.

Expiration events should also not be used as the sole audit proof that a session was revoked. If complete auditing is needed, record logouts, explicit revocations, and authentication outcomes in an appropriate logging/audit system. For natural expiration, reconcile from metadata and metrics rather than expecting Pub/Sub to produce a lossless log.

## 9. Cleanup Tasks in Spring Session and Redis

Redis manages key expiration itself. Spring Session and the repository may maintain auxiliary structures to support expiration, indexes, and event publishing. In addition, JDBC repositories typically have a dedicated cleanup task to delete expired records; Redis repositories primarily coordinate with TTL and keyspace notifications depending on the implementation.

Do not write a scheduler that scans all Redis keys to delete expired sessions. That both wastes resources and risks deleting auxiliary keys by mistake or corrupting index state. If you need to clean up application-created auxiliary data, use a dedicated namespace and that component's own API.

For session-dependent business data, you can choose one of these strategies:

- Register a listener for fast cleanup when events arrive, while accepting the possibility of delayed or dropped messages.
- Run a periodic reconciliation job to find orphaned mappings based on safely queryable business data.
- Give auxiliary data its own TTL if semantics allow it to expire independently.
- Write guaranteed work to a durable queue or outbox when the business action occurs, instead of relying on Pub/Sub expiration events.

Do not set auxiliary data TTL shorter than the business duration required if losing that data causes inconsistencies. Nor should you retain auxiliary data indefinitely out of fear of lost events; define retention and cleanup policies explicitly.

## 10. Checking Expiration and Notification Configuration

You can use the following summary commands to inspect Redis:

```text
INFO stats
INFO keyspace
CONFIG GET notify-keyspace-events
```

`INFO stats` contains counters such as expired keys and evicted keys. `INFO keyspace` reports key counts and keys with expiration per database. `CONFIG GET notify-keyspace-events` shows which notification flags are enabled if the account and Redis service allow querying configuration.

When checking:

- Compare `expired_keys` over a time window, not just a cumulative total since Redis started.
- Distinguish natural expiration from eviction caused by memory pressure; eviction is not equivalent to Spring Session's idle timeout.
- Confirm notifications include the required flags for the repository in use.
- Check Redis listener container status, reconnects, and subscription errors in filtered logs.
- For managed Redis services, inspect parameter group configuration or provider documentation if `CONFIG GET/SET` is unsupported.
- Do not use `MONITOR`, `KEYS *`, or commands that dump raw session values to inspect expiration.

Note: `expired_keys` is a Redis server-level counter and may include keys from multiple applications and workloads. Do not treat it as Spring Session's exclusive expired session count if the database/instance is shared.

## 11. Testing Expiration Events

Unit tests for a listener only verify event-handling code. To test the full Redis expiration path, integration tests against real Redis or an equivalent environment are needed.

Recommended test scenarios:

1. Create a session via the Spring Session repository with a short idle timeout.
2. Verify the session is saved and a follow-up request can read the session while valid.
3. Send no new requests; wait or control time in the test environment so the session crosses the threshold.
4. Verify the repository no longer returns a valid session when queried or requested with the old ID.
5. For repositories supporting expiration events, verify `SessionExpiredEvent` is published when Redis notifications are configured.
6. Disable or disrupt the listener in a separate test and verify the session is still rejected even when the event is not received.
7. Restart the listener and verify the system does not assume Redis Pub/Sub replays missed messages.
8. Send the same simulated event multiple times to confirm listener idempotency.
9. Verify auxiliary mapping cleanup and reconciliation jobs can rerun safely.

Do not use long `Thread.sleep()` calls in unit tests. For Redis expiration integration tests, you can use short timeouts, bounded wait deadlines, and repository state polling until the condition is met or the test times out. Because events are not guaranteed to arrive at the exact TTL instant, do not write assertions requiring the listener to be invoked at a specific millisecond.

## 12. Common Issues and How to Handle Them

| Symptom | Possible cause | What to check |
|---|---|---|
| Session is past idle timeout but key is still visible in Redis | Active expiration has not physically deleted the key or you are looking at an auxiliary key | Check via the repository/Spring Session API, do not rely on key existence |
| `SessionExpiredEvent` not received | Keyspace notifications not enabled, wrong flags, repository unsupported, or listener disconnected | Check repository type, `notify-keyspace-events`, and listener subscription |
| Event arrives late | Redis only emits when physically deleting keys; active expiration runs on internal cycles | Design listeners to tolerate latency, do not use as a precision timer |
| Events lost on application restart | Redis Pub/Sub does not retain messages for replay to absent subscribers | Use reconciliation or a durable queue for guaranteed work |
| `SessionExpiredEvent` received but attributes incomplete | Auxiliary data/shadow copy expired or cleanup already ran | Do not depend on all attributes in the listener; use only minimal data |
| Spike in expired keys | Idle timeout changed, traffic dropped, cleanup backlog, or other workload expired | Compare metrics by namespace/application and check configuration changes |
| Evicted keys increasing | Redis hit memory limit and eviction policy removed keys | Check `maxmemory`, memory headroom, and workload; this is not normal expiration |
| Managed Redis rejects CONFIG | Provider blocks configuration commands | Configure notifications via parameter group or supported settings |

## 13. Operational Principles

- TTL defines key lifetime; logical session expiration and physical key deletion can happen at two different times.
- Redis combines lazy and active expiration; never assume a key is deleted at the exact moment TTL reaches 0.
- Spring Session updates expiration based on `lastAccessedTime` and `maxInactiveInterval` according to the repository implementation.
- Keyspace notifications must be configured and subscribers must be active; Pub/Sub does not replay missed messages.
- `SessionExpiredEvent` can arrive late or not at all; listeners must be idempotent and never serve as the sole layer of protection.
- Use the Spring Session API to determine valid sessions; do not rely on key existence or on-time event delivery.
- Use `expired_keys`, `evicted_keys`, keyspace, and listener health metrics for observability; distinguish expiration from eviction.
- Use a durable queue or reconciliation for business cleanup that must be guaranteed to complete.
- Do not modify internal keys or scan/delete the entire Redis keyspace to handle expiration manually.
