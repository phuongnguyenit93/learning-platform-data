# When a Session Becomes Invalid vs. When Redis Keys Are Deleted

When using Spring Session with Redis, a session can already be expired according to application policy while its corresponding data still physically exists in Redis for an additional period. These two moments are related, but they do not necessarily coincide:

- **Logical expiration:** the application no longer accepts the session because its maximum inactive interval has elapsed.
- **Physical deletion in Redis:** Redis actually frees the key from memory and no longer returns data for that key.

Distinguishing these two moments helps explain why an old session ID can no longer be used even though the key is still observable in Redis, why expiration events can arrive late, and why tests should not require the key to disappear at the exact second of timeout.

## 1. Sessions Expire Based on Inactivity Time

A session has a last accessed time (`lastAccessedTime`) and a maximum inactive interval (`maxInactiveInterval`). For a session with a finite timeout, the logical expiration time is determined from those two values:

\[
\text{expiresAt} = \text{lastAccessedTime} + \text{maxInactiveInterval}
\]

When the current time reaches or exceeds `expiresAt`, the session is considered expired. This is based on inactivity time, not simply the time elapsed since session creation.

For example:

- The session is created at 09:00.
- The user accesses the application at 09:10; `lastAccessedTime` is updated for the request.
- The timeout is 30 minutes.
- If no subsequent request refreshes the access time, the session logically expires around 09:40.

If the user sends another valid request at 09:35, the access time is updated and the new expiration time will be around 10:05. A session can live longer than the timeout duration measured from creation time because the timeout measures inactivity.

In a Servlet application, the default timeout can be configured via Spring Boot or set on `HttpSession`:

```java
@PostMapping("/cart/item")
public String addItem(HttpServletRequest request) {
    HttpSession session = request.getSession();
    session.setMaxInactiveInterval(30 * 60); // 30 minutes, in seconds
    // Update cart state...
    return "ok";
}
```

This example illustrates the session timeout; it does not directly set a TTL on a specific Redis key. Spring Session and the repository translate session metadata into a storage layout suited to the implementation.

## 2. Redis TTL Controls Key Lifecycle

Redis supports a time to live (TTL) per key. When the TTL expires, the key is considered expired and is no longer returned as a valid key. Redis uses two mechanisms to clean up expired keys:

1. **Passive expiration:** when a command accesses a key, Redis checks whether the key has expired; if it has, Redis removes the key and returns the result as if the key does not exist.
2. **Active expiration:** Redis periodically samples a set of keys that have an expiration set and proactively removes those that have expired, even if no client accesses them.

Because active expiration runs periodically and by sampling, Redis does not guarantee freeing memory at the exact millisecond TTL reaches 0. A key may remain in internal data structures briefly until it is accessed or detected by the cleanup process. However, a normal read command after the expiration time will not return the key's content as valid data.

You can check the TTL using the Redis CLI:

```text
TTL app:session:example
PTTL app:session:example
```

`TTL` returns the remaining time in seconds; `PTTL` returns it in milliseconds. Two common special return values are:

| Result | Meaning |
|---|---|
| Positive number | The key exists and has remaining time to live |
| `-1` | The key exists but has no expiration set |
| `-2` | The key does not exist or has already been treated as expired when Redis checked it |

Do not treat a TTL of 0 as proof that the key has already been freed from memory at that exact instant. Distinguish between reaching the expiration deadline and Redis's physical cleanup process.

## 3. Why Do Sessions Expire Before Redis Keys Are Deleted?

The session and the Redis key serve two different purposes. Spring Session must ensure the application does not use a session that has passed its deadline. Redis TTL helps clean up stale data and control memory. In some implementations, the repository also needs to retain session data for an extra period after logical expiration to handle lifecycle notifications.

Therefore, a repository may implement one of the following approaches depending on the implementation and version:

- Set the expiration directly on the session key according to the session timeout.
- Use a separate key to mark the expiration time, while keeping the key containing session data for an additional grace period.

The second approach is especially important for Redis repositories that support indexes and events. Redis does not guarantee that an expired key is physically deleted and emits a notification at the exact timeout moment. If the key containing session data disappeared immediately, the repository might no longer be able to read attributes when handling `SessionExpiredEvent`. Thus, the indexed implementation maintains a separate expiration key and retains the session hash for an extra period.

## 4. How RedisIndexedSessionRepository Separates Expiration Keys and Session Records

With `RedisIndexedSessionRepository`, the session is typically stored in a Redis hash, while a separate expiration key is used to track when the session expires and trigger event handling. Exact key names depend on the namespace and version, but usually take the form:

```text
spring:session:sessions:<session-id>
spring:session:sessions:expires:<session-id>
```

The first key holds the session data; the second key is the expiration marker. The repository sets the marker's TTL to the inactive interval. When the marker expires and Redis emits the corresponding keyspace notification, Spring Session's listener can process the expiration and publish an application event.

In the standard indexed Redis design, the main session hash is retained for an additional grace period (5 minutes by default in this implementation) after the logical expiration time. Retaining it allows the repository to load session data when handling the expiration notification, for example to publish `SessionExpiredEvent` with the session details. After the grace period, the key containing session data is also cleaned up by Redis according to its own TTL.

```mermaid
flowchart TD
    A[Session is saved] --> B[Session hash in Redis]
    A --> C[Separate expiration marker]
    C --> D[Marker TTL = inactive interval]
    D --> E[Marker expires]
    E --> F[Redis keyspace notification]
    F --> G[Spring Session handles expiration]
    G --> H[SessionExpiredEvent]
    B --> I[Hash remains during grace period]
    I --> J[Redis deletes hash after grace period]
```

The grace period is an implementation detail of the repository, not a universal property of every `SessionRepository`. Do not hard-code key names or assume 5 minutes is an immutable value across all versions. When operating or troubleshooting, refer to the documentation and source code of the exact Spring Session version in use.

## 5. Timeline: Session Becomes Invalid First, Key Is Cleaned Up Later

Suppose a session has `lastAccessedTime` at 10:00 and a 30-minute timeout. With an indexed repository using an expiration marker and a grace period, the general timeline is as follows:

| Time | Logical session state | Redis state |
|---|---|---|
| 10:00 | Valid | Session hash and expiration marker exist |
| 10:20 | Valid; request refreshes last accessed time if handled and saved | Repository updates data and corresponding expirations |
| 10:50 | Expired if no refreshing request occurred after 10:20 | Expiration marker reaches TTL; session hash may still exist |
| After 10:50 | Not restored as a valid session | Redis detects the expired marker and may emit a notification; timing may be delayed |
| During grace period | Still logically expired | Session hash remains so the repository can read data when handling the event |
| After grace period | Still logically expired | Session hash is also physically cleaned up by Redis |

The times in the table are illustrative only. Notifications can arrive after the logical deadline because of Redis's expiration mechanism; actual latency depends on load, configuration, and when Redis checks the key. What matters is that the application must treat the session as expired based on the timeout, without waiting for the hash key to be completely deleted.

## 6. What Happens When a Request Sends an Old Session ID?

Suppose the browser still holds a cookie containing the ID after the session has logically expired. When the next request reaches Spring Session:

1. `HttpSessionIdResolver` reads the ID from the cookie or header.
2. `SessionRepository` looks up the session by ID.
3. The repository checks the state and expiration according to its implementation.
4. If the session has expired, it is not provided to the application as a valid session; the application handles the request as having no current session or creates a new session if the code requests one.

With an indexed repository, the fact that the session hash still exists during the grace period does not mean normal requests are allowed to use an expired session. The grace period serves expiration event processing and cleanup. It is not an extension for the user.

Do not read the hash directly in Redis and conclude the user is still logged in just because the key exists. The proper check goes through Spring Session and the application's authentication mechanism. Data kept around for event handling is not equivalent to a valid session.

## 7. TTL, Cookie Max-Age, and Session Expiration Are Not the Same

Three kinds of durations are commonly confused:

| Concept | Where is it enforced? | Meaning |
|---|---|---|
| Session timeout / max inactive interval | Spring Session | Maximum inactivity duration before the session becomes invalid |
| Redis key TTL | Redis | Duration Redis keeps a key before it is considered expired and cleaned up |
| Cookie `Max-Age` or `Expires` | Browser | Duration the client retains and sends the cookie containing the session ID |

A cookie can still be valid after the session has logically expired. In that case, the browser still sends the old ID, but the repository does not restore a valid session. Conversely, the cookie can expire before the server-side session; the browser stops sending the ID even though the session data is still in Redis.

With Spring Session, the cookie is typically a session cookie unless max-age is explicitly configured. To change the cookie lifetime, configure `CookieSerializer`; to change the inactivity timeout, configure the session timeout or `maxInactiveInterval`. Setting both values to the same number does not turn them into the same mechanism.

## 8. Why Can Keyspace Notifications Arrive Late?

Redis keyspace notifications are notifications about events on keys. For expiration events, Redis emits a notification when it detects and processes the expired key; it is not a precision timer firing at the exact millisecond TTL reaches 0.

Factors that can affect when a notification is received include:

- Redis active expiration runs periodically and samples keys with a TTL.
- A key may be detected via passive expiration when a client accesses it.
- Redis is under heavy load or the subscriber processes messages slowly.
- The application disconnects from the Pub/Sub channel and misses notifications.
- Keyspace notifications are not enabled or a managed Redis service does not allow configuring them as the application expects.

Therefore, expiration events should not be the sole source of truth for access control. Session validity should rely on timeout checks and repository state; notifications serve lifecycle reactions and cleanup.

## 9. Configuring Keyspace Notifications for Events

`RedisIndexedSessionRepository` uses keyspace notifications to detect when an expiration marker expires. Redis has the `notify-keyspace-events` property to control which event groups are emitted. Spring Session documentation describes the common configuration for the session expiration flow as `Egx`:

- `E`: emit keyevent notifications.
- `g`: generic commands, including key deletion events.
- `x`: expired key events.

You can inspect the configuration using a Redis administrative command:

```text
CONFIG GET notify-keyspace-events
```

In managed Redis environments, the `CONFIG` command may be restricted. In that case, enable keyspace notifications through the service's control plane or configuration settings. If the application is not permitted to modify Redis configuration at startup, Spring Session can be configured to use `ConfigureRedisAction.NO_OP`:

```java
@Bean
ConfigureRedisAction configureRedisAction() {
    return ConfigureRedisAction.NO_OP;
}
```

Only use `NO_OP` when an administrator has already configured Redis with the required notification flags. If automatic configuration is disabled while Redis does not have notifications enabled, sessions can still expire by TTL, but listeners may not receive `SessionExpiredEvent` as expected.

## 10. Expiration Events and Key Deletion Are Two Different Things

With an event-capable repository, the expiration marker can trigger `SessionExpiredEvent`. This event is published in the application process that receives the notification. Publishing the event does not mean Redis deleted the session hash at that exact same moment.

Conversely, Redis may delete a key due to TTL or eviction without the application receiving a corresponding business event. For example, eviction caused by a memory policy does not mean the session expired according to `maxInactiveInterval`. If Redis evicts a session key early due to memory pressure, the session can be lost before its logical timeout.

Distinguish between:

- **Timeout:** the session becomes invalid according to the inactivity policy.
- **Expiration:** Redis recognizes that a key has reached its TTL deadline.
- **Deletion:** a key is removed from Redis due to expiration, a delete command, or another mechanism.
- **Eviction:** Redis removes a key to free memory under an eviction policy; this can happen before the TTL expires.
- **Application event:** Spring Session notifies listeners about a lifecycle event detected by the repository.

Do not use `SessionExpiredEvent` as an exactly-once guaranteed transaction log. Keyspace notifications can be delayed or lost if a subscriber is inactive. If critical business logic requires durable processing, use an outbox, a message broker, or an independent reconciliation process.

## 11. Operational Factors That Change Observed Behavior

### Clocks Across Instances

Access timestamps and timeouts are recorded by the application. If instances have significant clock skew, one instance may calculate a session as expired earlier or later than another instance. Synchronize time across application hosts and Redis infrastructure using a standard time synchronization mechanism.

### Saving Changes and Refreshing TTL

A request may update `lastAccessedTime`, but the repository must persist changes according to the configured flush/save policy. If saving fails, the expiration in Redis may not be refreshed as expected. Check repository write errors, connection timeouts, and flush mode configuration when sessions appear to expire prematurely.

### Redis Eviction and Persistence

TTL does not guarantee data will remain until expiration if Redis uses an eviction policy that can remove keys early. Choose memory limits, eviction policies, persistence, and failover settings appropriate for Redis's role as a session store. If a session is removed early, the repository cannot restore attributes merely because the logical deadline has not yet arrived.

### Namespaces and Multiple Applications

Instances of the same application must agree on a consistent namespace. If two instances write sessions into different namespaces, key TTLs may be completely normal while requests routed to the other instance fail to find the session. Check the namespace before concluding there is an expiration bug.

## 12. Inspecting TTL Without Confusing Key Existence with Session Validity

When investigating, identify the repository's exact keys and inspect both the session record and the expiration marker if the implementation uses two keys. Example Redis CLI commands:

```text
EXISTS spring:session:sessions:<session-id>
TTL spring:session:sessions:<session-id>

EXISTS spring:session:sessions:expires:<session-id>
TTL spring:session:sessions:expires:<session-id>
```

These key names only illustrate the common default namespace of the indexed repository; an application may configure a different namespace. Avoid running `KEYS *` on production Redis because this command can block the server when the keyspace is large. Use bounded `SCAN` or appropriate observability tools if you need to locate keys.

Interpret results carefully:

- Session hash exists, expiration marker has expired or is gone: it may be in the grace period/cleanup phase; do not conclude the session is still valid.
- Session hash does not exist: the repository cannot restore session data from that key.
- TTL is `-1`: the key has no expiration; check the TTL persistence logic and key type, because session records without expiration can cause memory leaks.
- TTL is `-2`: the key did not exist at the time Redis processed the command.

Do not rely on reading keys directly to grant access. Verify through the Spring Session API and application endpoints to observe actual behavior.

## 13. Testing the Difference Between Logical Expiration and Physical Deletion

A useful integration test should demonstrate the two timelines independently:

1. Create a session in the repository with a short timeout, such as 5 seconds.
2. Store an identifiable attribute in the session.
3. Verify the session can be found before the timeout.
4. Wait past the inactivity period and call again through the repository or a real request; verify the session can no longer be used as a valid session.
5. If using `RedisIndexedSessionRepository`, inspect the expiration marker and session hash separately; the hash may still remain during the grace period after the session logically expires.
6. Verify the expiration event is published when keyspace notifications and listeners are configured properly.
7. Wait for cleanup to complete according to the implementation and verify the session hash is gone.
8. Resend the cookie or header containing the old ID; the application must not restore the expired session.

Do not use a short fixed `sleep` and assert that the event must arrive immediately. Redis expiration and listeners operate asynchronously. Use polling with a timeout in tests to wait for eventual conditions, and distinguish "session is no longer valid" from "key has been physically deleted."

Additional scenarios worth testing:

- Continuous requests refreshing `lastAccessedTime` and TTL as configured.
- Redis errors when saving changes preventing TTL renewal.
- Two instances reading the same session right around the timeout boundary.
- Redis restart/failover and its impact on TTL, persistence, and notification subscriptions.
- Early session eviction due to memory policy.

## 14. Common Misconceptions

| Misconception | Reality |
|---|---|
| TTL reaching 0 means Redis definitely freed the memory immediately | Redis has passive and active expiration; physical cleanup can occur after TTL expires |
| Session key still existing means the user is still logged in | The repository may retain the key during a grace period; logically expired sessions cannot be used as valid sessions |
| Cookie still valid means the session is still valid | The cookie only controls client retention/sending of the ID; server-side session timeout is independent |
| `SessionExpiredEvent` is published at the exact second of timeout | Events depend on Redis notifications and listeners and can arrive late or be missed |
| Redis deleting a key is always caused by session timeout | Keys can also be deleted explicitly or evicted due to memory pressure |
| Every Redis Session repository uses the same key structure | Key structure and expiration strategy vary by implementation and version |

## 15. Diagnostic Workflow for Early Expiration or Long-Lived Keys

When users report being logged out early, or operations notices session keys lingering long after timeout, check in this order:

1. Confirm the session's actual `maxInactiveInterval` and last `lastAccessedTime`.
2. Check `spring.session.timeout` or the corresponding configuration, and determine whether any manual annotation configuration overrides it.
3. Identify which Redis implementation is in use: basic or indexed repository.
4. Inspect the session key and expiration marker, and the TTL/PTTL of each key if applicable.
5. Check `notify-keyspace-events`, subscription status, and listeners if expiration events are needed.
6. Check Redis memory, eviction policy, failover, and connection errors.
7. Compare namespace, serializer, and clock configuration across instances.
8. Send a test request with the old session ID to confirm repository behavior, rather than looking only at raw keys.

If the session expires logically on time while the key remains during the grace period, that may be expected behavior of the indexed repository. If the session is lost before timeout, investigate eviction, incorrect TTL writes, update failures, or namespaces. If the session becomes invalid on time but events arrive late, investigate keyspace notifications and listeners; do not extend access merely to wait for an event.

What must remain consistent in the design is that session validity policy belongs to Spring Session and the repository, while Redis TTL and its expiration mechanism are responsible for key cleanup. A key remaining for event processing does not revive a session; and a logically expired session does not need to wait for Redis to free memory before being rejected.
