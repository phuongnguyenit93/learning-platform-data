# Concurrent Session Renewal and Expiration Checking

Spring Session uses Redis to store sessions and manage idle timeouts. When a request uses a valid session, the last accessed time is updated and the expiration deadline must be extended accordingly. At the same time, Redis and Spring Session may run tasks to check, detect, and clean up expired sessions. These two activities can happen almost simultaneously: a request is renewing a session while a background task processes an older expiration schedule.

If a cleanup task deletes a session merely because an expiration milestone was previously recorded, it can mistakenly delete a freshly renewed session. Conversely, if expired sessions are not handled, related data and resources can linger too long. This lesson explains how Spring Session Redis coordinates TTL, expiration keys, and the cleanup task; how to understand the race condition between renewal and expiration; and how to design listeners, custom jobs, and tests to avoid accidentally revoking active sessions.

## 1. Idle Timeout and Session Renewal

A session typically has two key timing attributes:

- `lastAccessedTime`: the most recent time the session was used.
- `maxInactiveInterval`: the duration the session is allowed to remain inactive.

The logical expiration time is calculated from these two values:

\[
T_{expiry} = T_{lastAccessed} + maxInactiveInterval
\]

For example, a session has a 30-minute idle timeout and is accessed at 09:00. If no request uses the session, the logical expiration time is around 09:30. If a valid request uses the session at 09:20, `lastAccessedTime` is updated and the new expiration time becomes around 09:50.

```mermaid
flowchart TD
    A[Request uses session] --> B[Read valid session]
    B --> C[Update lastAccessedTime]
    C --> D[Save changes and extend TTL]
    D --> E[Session gets new deadline]
    E --> F{Another request before deadline?}
    F -->|Yes| A
    F -->|No| G[Session expires]
```

The renewal is durably reflected in Redis only when session changes are saved. In a web application, `SessionRepositoryFilter` coordinates with the repository to save the session within the request lifecycle. Exact write timing depends on `FlushMode` and how the request completes; therefore, distinguish between a request that has just begun using a session and when the new TTL has actually been written to Redis.

## 2. Redis Does Not Delete Every Key at the Exact Instant TTL Hits 0

Redis supports TTLs on keys. When the TTL expires, the key is treated as expired and Redis removes it via its expiration mechanism. However, key deletion and expiration event emission can happen later than when TTL hits 0, especially when the key is not accessed. Redis combines expiration checks upon access with background scanning; do not assume every key is deleted at a fixed millisecond.

This matters to Spring Session because the application may need to publish `SessionExpiredEvent` or `SessionDestroyedEvent` to clean up session-bound resources, such as closing a WebSocket connection. Relying solely on Redis to emit expiration events organically can make cleanup timing uneven.

Spring Session Redis therefore structures expiration data separately. With `RedisIndexedSessionRepository`, exact key details depend on namespace and version, but the model typically includes:

| Component | Purpose |
| --- | --- |
| Session hash `...:sessions:<id>` | Stores `creationTime`, `lastAccessedTime`, `maxInactiveInterval`, and session attributes |
| Expiration key `...:sessions:expires:<id>` | Auxiliary key with a TTL set to when the session should expire; Redis expiration notifications on this key trigger lifecycle handling |
| Expiration mapping `...:expirations:<bucket>` or equivalent schedule structure | Tracks expiration keys expected to expire within a time window so the background task can touch them |

In the documented indexed repository model, the session hash may be given a TTL roughly 5 minutes longer than the idle timeout. This buffer retains session data long enough for the repository to read the session and publish events when the expiration key expires. It is the separate expiration key that carries the TTL matching the idle timeout. Do not infer session state solely from the session hash's TTL.

Illustrative example using the default namespace and a 1,800-second session timeout:

```text
HSET spring:session:sessions:<id> lastAccessedTime ... maxInactiveInterval 1800
EXPIRE spring:session:sessions:<id> 2100
SET spring:session:sessions:expires:<id> ""
EXPIRE spring:session:sessions:expires:<id> 1800
```

These commands illustrate the TTL relationship and are not a script to run manually against production data. Key names and internal command details can vary by version. Let the repository manage these keys.

## 3. Why Is a Background Task Needed to Check Expiration?

The expiration key has a TTL matching the session's expiration time, but Redis does not guarantee that an expiration event is always emitted immediately when TTL reaches 0 if the key is not accessed. Spring Session therefore tracks sessions by their nearest expiration milestone and runs a background task to touch expiration keys expected to be due.

The critical aspect of this mechanism is that the background task **touches the expiration key**, rather than deleting the session hash or expiration key solely based on an older schedule. When the task touches the key:

- If the actual TTL has elapsed, Redis removes the key and emits an expiration event according to configuration.
- If the session was renewed and the expiration key still has a positive TTL, the key remains; touching it does not invalidate the session.

In some repository versions, expiration mappings are grouped by minute using a Redis Set; other implementations or versions may use a different schedule structure. The goal remains finding keys that may be due and forcing Redis to evaluate their current TTL.

```mermaid
flowchart TD
    A[Expiration mapping reaches check window] --> B[Cleanup task retrieves expiration keys]
    B --> C[Touch expiration key in Redis]
    C --> D{Actual TTL still remaining?}
    D -->|TTL remains: session renewed| E[Key remains, keep session]
    D -->|TTL elapsed| F[Redis deletes expiration key]
    F --> G[Keyspace notification]
    G --> H[Spring Session processes expiration and publishes event]
```

Never delete a key directly just because a mapping says the session was supposed to expire. The mapping is an expected schedule and may be stale; only the current TTL on the expiration key reflects whether the session was renewed.

## 4. Race Condition Between Renewal and Cleanup

Suppose a session has a 30-minute idle timeout. At 10:00, the session is saved with an expiration time of 10:30 and an expiration key TTL of 30 minutes. The expiration mapping records the session in the 10:30 bucket.

Near 10:30, two activities happen concurrently:

- Request R1 arrives and uses the session, updating `lastAccessedTime` to extend it until 11:00.
- Cleanup task R2 is processing the old mapping for the 10:30 milestone.

An incorrect implementation would have R2 see the 10:30 mapping and directly run `DEL` on the expiration key or session hash. If R1 already extended the TTL yet R2 still deletes based on the old schedule, an active session can be wrongly revoked.

| Order of operations | Safe behavior |
| --- | --- |
| R1 saves the new TTL before R2 touches the expiration key | R2 reads a key that still has TTL; the key is not deleted and the session continues |
| R2 touches the expiration key after the old TTL elapsed but before R1 finishes saving changes | Redis may delete the expiration key and emit an event; the request had not completed renewal so the session may already have expired per saved state |
| R1 and R2 send commands nearly simultaneously | Redis executes commands in processing order on the node; the outcome depends on whether the renewal command was applied before or after the expired key was touched |
| Old mapping still exists after R1 renews | R2 only touches the key; because the new TTL is active, the old mapping alone cannot delete the session |

Spring Session chooses to let Redis evaluate the TTL itself when the expiration key is touched. Implementation documentation explains that keys are not eagerly deleted by the expiration mapping because the mapping can become inconsistent when a session is renewed concurrently. Distributed locks for every cleanup cycle would add overhead and reduce throughput; touching the key so Redis decides based on current TTL avoids one class of accidental deletion.

However, that does not turn every HTTP operation and custom job into a single atomic transaction. If a request has not saved the new TTL before the old expiration key is processed, the session can still expire. Understand save timing, flush configuration, and actual deadlines clearly.

## 5. Role of `FlushMode` While a Request Is Renewing a Session

Spring Session Redis supports multiple flush modes. In the default `ON_SAVE` mode, changes are written when the repository performs its save operation. `IMMEDIATE` attempts to write changes to Redis as soon as possible. Specific settings can be configured via the corresponding Spring Boot property or repository configuration.

Illustrative configuration example:

```yaml
spring:
  session:
    timeout: 30m
    redis:
      flush-mode: on-save
```

With `ON_SAVE`, the application typically batches changes and writes when the request finishes. This reduces Redis writes, but creates a window between when the request read and updated the session in memory and when the new TTL is persisted. If a request starts close to expiration and runs for a long time, the expiration task may process the old expiration key before save happens.

`IMMEDIATE` writes changes sooner, which can shrink the window between an update and Redis persistence. In exchange, write volume can increase and Redis load may rise. `IMMEDIATE` does not create a distributed transaction across request handling, expiration notifications, and listeners; do not treat it as a guarantee that a session can never expire under any race.

Choose a mode based on workload and application semantics:

| Criterion | `ON_SAVE` | `IMMEDIATE` |
| --- | --- | --- |
| Write timing | When the repository saves the session | Writes changes as early as possible |
| Write count | Typically fewer, can batch updates | Potentially higher |
| Delay before new TTL takes effect | Can last until the end of the request | Typically shorter |
| What to test | Long requests, near-expiry requests, end-of-request save | Redis load, write ordering, and concurrent requests |

Do not choose `IMMEDIATE` merely to mask a broken cleanup design. Custom cleanup tasks must still check current expiration state and never delete based on an old deadline.

## 6. `findById` and Checking Expired Sessions

In `RedisIndexedSessionRepository`, `findById(sessionId)` ensures it does not return a session that is expired according to session metadata. Therefore, applications should not infer a session is valid simply because the session hash still exists in Redis. The hash may remain during the buffer period after the idle timeout to support event processing and cleanup.

The read flow should go through the Spring Session repository/filter:

1. The request sends the session ID via a cookie or configured resolver.
2. `SessionRepositoryFilter` asks the repository to find the session.
3. The repository reads the data and checks expiration state.
4. If the session is still valid, the application proceeds and updates the access time.
5. When the request saves the session, the repository updates data and the expiration schedule.

Do not use `HGETALL` or hash existence as a check for session validity. Nor should you read the session hash TTL to decide on your own whether a login is still active. Use the Spring Session API to preserve correct semantics.

## 7. Handling `SessionExpiredEvent` and `SessionDeletedEvent`

Spring Session Redis relies on keyspace notifications to detect expiration or deletion and publish lifecycle events such as `SessionExpiredEvent` and `SessionDeletedEvent` (both subclasses of `SessionDestroyedEvent`). Events help the application clean up resources tied to the session, such as WebSocket state or auxiliary data.

Example listener:

```java
import org.springframework.context.event.EventListener;
import org.springframework.session.events.SessionDeletedEvent;
import org.springframework.session.events.SessionExpiredEvent;
import org.springframework.stereotype.Component;

@Component
public class SessionLifecycleListener {

    @EventListener
    public void onExpired(SessionExpiredEvent event) {
        // Clean up auxiliary resources of the expired session.
        // Do not log the session ID or full session attributes.
    }

    @EventListener
    public void onDeleted(SessionDeletedEvent event) {
        // Handle an explicitly deleted session, such as logout.
    }
}
```

Listeners should be idempotent: re-running the same event must not corrupt state or perform duplicate business side effects. Redis keyspace notifications are a notification mechanism, not a durable queue with exactly-once guarantees. If the application requires a critical business action to execute reliably, use a separate durable work store and reconciliation process; do not rely solely on expiration events.

Ensure Redis permits the keyspace notifications Spring Session needs. Redis configuration typically requires expiration and deletion event groups, such as `notify-keyspace-events Egx`; the ability to alter configuration depends on the managed Redis service and deployment version. If notifications are disabled or subscriptions are interrupted, cleanup events and auxiliary resources may not be handled on time.

## 8. Do Not Write Custom Session Deletion Jobs Based on Old Schedules

A common mistake is building a custom scheduler that reads a list of sessions with `expiresAt <= now` and directly deletes Redis keys:

```java
// Dangerous pseudocode: do not implement this way.
if (scheduledExpiry <= now) {
    redisTemplate.delete(sessionHashKey);
    redisTemplate.delete(expirationKey);
}
```

The schedule may have been built from stale state. While the scheduler waited to run, a request may have renewed the session and updated its TTL. Deleting based on the old milestone will wrongly revoke an active session.

If you truly need a custom business task, follow these principles:

1. Do not delete internal Spring Session keys by inferring key names yourself.
2. Do not treat an old expiration mapping as proof that a session has expired.
3. Read current state through the repository or a supported API.
4. Let Redis evaluate the actual TTL of the expiration key; avoid direct `DEL` merely because a schedule came due.
5. If managing your own expiration data type, store the current deadline/version and use an atomic compare-and-delete operation so deletion occurs only if the deadline version has not changed.
6. Keep listeners and auxiliary cleanup jobs idempotent, instrumented with metrics, and reconcilable.

For example, for application-owned expiration data (not internal Spring Session keys), you can use a Lua script to compare the scheduled version/deadline with the stored version before deleting. If the version changed due to renewal, the script skips deletion. Such a mechanism must be designed specifically, tested against real Redis, and never applied directly to Spring Session's internal structures.

## 9. Testing Concurrent Renewal and Cleanup

Testing `findById` or `PTTL` in isolation is not enough to catch race conditions. You must run requests and cleanup close together against real Redis or Testcontainers.

### 9.1. Scenario: Session Renewed Before Cleanup

1. Configure a short idle timeout, such as 30 seconds in a test environment.
2. Create a session and save the cookie.
3. Wait about 20 seconds.
4. Send a request with the cookie to use the session, refreshing `lastAccessedTime`.
5. Wait for the cleanup task to process the old bucket/mapping corresponding to the original deadline.
6. Verify the session is still found through the repository and subsequent requests with the old cookie still use the same session.
7. Check that the expiration key has the new TTL reflecting the renewal time.

This scenario proves the old mapping is not treated as an unconditional delete command.

### 9.2. Scenario: No Renewing Request

1. Create a session with a short idle timeout.
2. Send no further requests.
3. Wait until the expiration key expires and the cleanup task touches the key.
4. Verify `findById` no longer returns the expired session.
5. Verify the expiration event is published per keyspace notification configuration.
6. Verify auxiliary resources are cleaned up and the listener can re-run without error.

### 9.3. Scenario: Contention at the Timeout Boundary

Run multiple iterations in which a renewal request and the cleanup task trigger close to the same time. Record Redis command order or diagnostic timestamps without logging session IDs. Outcomes should match actual execution order:

- If the new TTL is written before cleanup touches the key, the session remains valid.
- If the old expiration key already expired and Redis processes expiration before the new TTL is written, the session may expire; a request should not be assumed to have renewed successfully merely because it started before the deadline.
- In no case does cleanup delete an active session hash solely based on a stale expiration mapping.

Allow tolerance windows in tests because schedulers, Redis, and CI do not guarantee millisecond-exact timing. Use bounded polling instead of fixed waits right against the deadline.

### 9.4. Scenario: Long-Running Request

Create a test endpoint that holds a request for a duration close to the timeout. Send the request before the deadline and let it finish after the deadline. Compare `ON_SAVE` and `IMMEDIATE` if the application is considering changing flush mode. Verify whether the session is saved according to semantics or has already expired before save. Never assume a request starting before the deadline guarantees the session will be renewed.

## 10. Production Observability and Diagnostics

Tracking these metrics helps distinguish normal session expiration from accidental revocation:

- Counts of sessions created, updated, deleted, and expired over time.
- Counts of `SessionExpiredEvent` and `SessionDeletedEvent`.
- Latency between logical expiration time and when listeners receive events.
- Redis connection errors, subscription/keyspace notification errors, and cleanup task execution duration.
- Unusual spikes in requests receiving new sessions or users being prompted to log in repeatedly.
- Number of sessions still found by the repository after an older expiration mapping is processed.

Do not log session IDs, cookies, or full session attributes. If you need to correlate events across components, use an independent correlation ID. To check TTL, run `PTTL` on a test key or a carefully chosen target key; never run `KEYS *` in production and never edit or delete internal keys by hand.

When using Redis Cluster or managed Redis, check the provider's limits on subscriptions and keyspace notifications. Some configurations deliver events to a subscriber only from one node or a subset of the keyspace; this can affect cleanup/indexes on other nodes. Test on your actual topology rather than relying solely on a single-node local Redis.

## 11. Common Mistakes

- **Deleting sessions based on stale expiration mappings:** the mapping may no longer be accurate after a renewal request; let Redis evaluate the current TTL.
- **Confusing hash TTL with idle timeout:** the session hash may remain for a buffer window to support expiration event processing.
- **Assuming Redis emits expired events at the exact deadline:** events can arrive late if the key has not been touched.
- **Assuming a request started before the deadline always renews successfully:** the new TTL must be persisted before the old expiration key is processed.
- **Using `IMMEDIATE` as a synchronization lock:** early flushing does not turn request handling and cleanup into an atomic transaction.
- **Manually deleting internal Spring Session keys:** this can drop sessions, corrupt indexes, or break cleanup events.
- **Listeners performing non-idempotent side effects:** notifications can be delayed, lost during subscription drops, or reprocessed at the application layer.
- **Testing only with a Map repository:** this does not simulate Redis TTLs, keyspace notifications, or expiration mappings.
- **Failing to check production Redis topology:** keyspace notifications or subscriptions can behave differently from local Redis.

## 12. Deployment Checklist

Before releasing, verify:

- [ ] You understand how `lastAccessedTime` and `maxInactiveInterval` determine the idle timeout.
- [ ] The repository is the sole manager of internal session and expiration keys.
- [ ] No custom scheduler deletes sessions based on stale expiration mappings.
- [ ] `FlushMode` is chosen appropriately for write latency, Redis load, and request duration.
- [ ] Required Redis keyspace notifications are enabled and subscriptions work on the actual topology.
- [ ] `SessionExpiredEvent`/`SessionDeletedEvent` listeners can safely execute repeatedly.
- [ ] The cleanup task touches expiration keys so Redis evaluates TTL instead of deleting by schedule.
- [ ] Integration tests cover renewal before cleanup, expiration without renewal, long-running requests, and timeout-boundary contention.
- [ ] Event latency, subscription errors, cleanup tasks, and abnormal re-login rates are monitored.
- [ ] No session IDs are logged and no manual edits are made to internal keys during diagnostics.

## 13. Self-Check Questions

You have mastered this material if you can explain:

- Why must a request using a session update `lastAccessedTime` and TTL?
- Why does Spring Session Redis keep a separate expiration key and potentially retain the session hash for a buffer period?
- How does a background task touching expiration keys solve the issue of delayed Redis expiration events?
- What race condition occurs if cleanup deletes sessions based on an old deadline?
- How do `ON_SAVE` and `IMMEDIATE` affect when TTL renewal takes effect?
- Why is `findById` a better check for session validity than inspecting only the hash or TTL?
- Why must expiration listeners be idempotent and never serve as the sole place executing critical business logic?
- Which scenarios should be tested to verify renewal requests are not wrongly revoked by cleanup?

Session renewal and expiration cleanup operate concurrently on the same data lifecycle. The expiration schedule is only a hint of what to check; the expiration key's current TTL decides whether Redis actually removes the key. When using Spring Session Redis, let the repository manage internal keys, understand request flush timing, keep listeners idempotent, and test concurrency against real Redis to avoid wrongly deleting active sessions.
