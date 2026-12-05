# Updating Last Accessed Time and Inactivity Timeout

In Spring Session, a session can expire after a period in which the user does not send requests associated with that session. This mechanism relies on two values: **last accessed time** (`lastAccessedTime`) and **maximum inactive interval** (`maxInactiveInterval`). When a valid request continues using the session, the last accessed timestamp is updated and the expiration time is pushed forward. When there is no activity for long enough, the repository considers the session expired and stops returning it to the application.

This is a sliding inactivity timeout mechanism. It fits web logins, shopping carts, and short-lived workflow state. To operate properly across multiple instances, you need to understand how Spring Session updates the timestamp, how the repository enforces TTL, the difference between logical expiration and physical cleanup, as well as how to test concurrent requests.

## 1. Two Timestamps That Determine Session Lifetime

### 1.1. `lastAccessedTime`

`lastAccessedTime` is the most recent time a client sent a request associated with the session. It indicates how recently the session was used. In the Spring Session API, this value is represented as `java.time.Instant`:

```java
Instant lastAccessed = session.getLastAccessedTime();
session.setLastAccessedTime(Instant.now());
```

In a Servlet application, `HttpSession.getLastAccessedTime()` returns milliseconds since the epoch; `HttpSession.getMaxInactiveInterval()` returns seconds. Spring Session maps this concept to the `Session` API using `Instant` and `Duration`.

Do not confuse `lastAccessedTime` with session creation time (`creationTime`), login time, last attribute update time, or HTTP response completion time. It is the timestamp tracking when a request associated with the session was used.

### 1.2. `maxInactiveInterval`

`maxInactiveInterval` is the maximum duration a session is allowed to remain inactive before being invalidated. In Spring Session, the data type is `Duration`:

```java
session.setMaxInactiveInterval(Duration.ofMinutes(30));
Duration allowedIdleTime = session.getMaxInactiveInterval();
```

If the inactive interval is 30 minutes, the session can continue to be used when a valid request arrives before the deadline. A new interval is then calculated from that access. Without new activity, the session expires once the limit passes.

The `Session` API specifies that a negative duration means the session never expires due to inactivity timeout. This choice requires careful consideration in authenticated applications because the session can persist longer than expected. With `HttpSession`, `setMaxInactiveInterval(int)` takes seconds; a negative value likewise indicates no timeout. Some JDBC repository configuration annotations require non-negative seconds, so use the right API and check the constraints of the version in use.

### 1.3. Expiration Time Formula

The logical expiration time can be calculated as follows:

\[
T_{expire} = T_{lastAccess} + I_{maxInactive}
\]

Where:

- `T_lastAccess` is `lastAccessedTime`.
- `I_maxInactive` is `maxInactiveInterval`.
- `T_expire` is the time when the session is no longer valid due to inactivity.

For example, if a session has a last accessed time of 10:00 and a maximum inactive interval of 30 minutes, the logical deadline is 10:30. If the user sends a valid request at 10:20, the last accessed time is updated to 10:20 and the new deadline becomes 10:50. If there is no new request before 10:50, the session expires.

```mermaid
timeline
    title 30-minute sliding timeout
    10:00 : Request associated with session
          : lastAccessedTime = 10:00
          : Expected deadline = 10:30
    10:20 : Next request
          : lastAccessedTime = 10:20
          : New deadline = 10:50
    10:50 : No new activity
          : Session logically expired
```

This differs from an absolute lifetime. If a security requirement states "require re-login after 8 hours from login even if the user remains active", setting `maxInactiveInterval` alone is not enough. You must add a maximum age limit based on `creationTime`, the latest authentication timestamp, or the identity system's policy.

## 2. How Does Spring Session Update Last Accessed Time?

### 2.1. When Using `HttpSession` in Servlet

In a Servlet application, Spring Session replaces the `HttpSession` implementation with a repository-backed implementation via `SessionRepositoryFilter`. This filter must run before other components that access `HttpSession`, so that controllers and Spring Security see the same session managed by Spring Session.

General flow:

1. The browser sends a cookie containing the session ID (or a configured resolver provides the ID via a header).
2. `SessionRepositoryFilter` uses the ID to look up the session in the repository.
3. If the session exists and has not expired, the request can use the session via the `HttpSession` API.
4. During processing and saving the session, Spring Session updates the last accessed time.
5. The repository saves the session state and updates the corresponding expiration time.

Most applications do not need to call `setLastAccessedTime()` manually in controllers. Lifecycle management is handled by the filter and repository. Use `HttpSession` through the standard Servlet API, set an appropriate timeout, and let Spring Session manage the access timestamp.

### 2.2. When Working Directly with `SessionRepository`

In code that uses the repository directly, Spring Session automatically updates `lastAccessedTime` when calling `SessionRepository.save(session)`. The API documentation also states that `findById` returns `null` if the session has expired. Therefore, you should not manually set the access time with `Instant.now()` in every service before saving, unless you are building a custom repository or specialized workflow with its own rules.

Example:

```java
import java.time.Duration;
import java.time.Instant;
import org.springframework.session.Session;
import org.springframework.session.SessionRepository;
import org.springframework.stereotype.Service;

@Service
public class SessionActivityService<S extends Session> {

    private final SessionRepository<S> repository;

    public SessionActivityService(SessionRepository<S> repository) {
        this.repository = repository;
    }

    public String createSession() {
        S session = this.repository.createSession();
        session.setMaxInactiveInterval(Duration.ofMinutes(30));
        session.setAttribute("purpose", "checkout");
        this.repository.save(session);
        return session.getId();
    }

    public Instant lastActivity(String sessionId) {
        S session = this.repository.findById(sessionId);
        return session == null ? null : session.getLastAccessedTime();
    }
}
```

In this example, the repository manages the access timestamp on save. The `lastActivity` method returns `null` if the ID is not found or the session has expired according to the repository. In web applications, prefer interacting indirectly through `HttpSession` rather than having business services manage the repository directly.

### 2.3. A Request with a Cookie Is Not Always Business Activity

A request may carry a session ID cookie without performing a meaningful business action. For example, a heartbeat endpoint might be called periodically just to extend the login duration. If the application treats every heartbeat as user activity, an abandoned browser tab could keep the session alive for a very long time.

Clearly decide which types of activity are allowed to refresh the inactivity timeout. In applications using standard HTTP sessions, the access timestamp is managed per session-associated request by the Servlet integration. If business requirements need to distinguish "genuine user activity" from background requests, store a separate business activity timestamp and enforce that policy at the application layer.

WebSockets also require separate consideration: after the handshake, data can continue flowing over the WebSocket connection without creating additional standard HTTP requests. Do not assume that every WebSocket frame refreshes the HTTP session timeout. If long-lived connections need an expiration or re-authentication, design heartbeats, connection lifetimes, and permission checks specifically for WebSockets.

## 3. Configuring Inactivity Timeout

### 3.1. Spring Boot

For Servlet applications using Spring Boot and Spring Session, you can configure the inactivity timeout with `spring.session.timeout`:

```yaml
spring:
  session:
    timeout: 30m
```

If `spring.session.timeout` is not set in a Servlet application, Spring Boot auto-configuration uses `server.servlet.session.timeout` as a fallback. Check the effective configuration to avoid setting two different values and making the actual timeout hard to determine.

Example using Servlet container configuration:

```yaml
server:
  servlet:
    session:
      timeout: 20m
```

When Spring Session is auto-configured, prefer `spring.session.timeout` to explicitly express the Spring Session timeout. For applications without Spring Session, `server.servlet.session.timeout` configures the Servlet container session.

### 3.2. Spring Session Configuration Annotations

If configuring Spring Session JDBC manually, you can set the timeout via `maxInactiveIntervalInSeconds`:

```java
@Configuration
@EnableJdbcHttpSession(maxInactiveIntervalInSeconds = 1800)
public class JdbcSessionConfiguration {
}
```

With Redis:

```java
@Configuration
@EnableRedisHttpSession(maxInactiveIntervalInSeconds = 1800)
public class RedisSessionConfiguration {
}
```

Both examples use 1,800 seconds, equivalent to 30 minutes. When using a Spring Boot starter, you can let auto-configuration create the repository and use properties instead of declaring annotations manually. If switching to manual configuration, verify auto-configuration back-off and ensure only one repository/filter is active.

### 3.3. Per-Session Timeout

Some flows may require different timeouts. For example, a session for a checkout flow may be shorter than a catalog browsing session. With `HttpSession`, you can set the timeout for the current session in seconds:

```java
@PostMapping("/checkout/start")
public String startCheckout(HttpSession session) {
    session.setMaxInactiveInterval(10 * 60); // 10 minutes
    session.setAttribute("checkoutStarted", true);
    return "checkout-started";
}
```

This value applies only to that specific session. Do not confuse it with the default timeout used when creating new sessions. If a session has a custom timeout, check the repository and update behavior to make sure that value is saved with the session.

## 4. Session Lifetime and Data Store TTL

### 4.1. Logical Expiration vs. Physical Deletion Time

Logical expiration means the repository no longer accepts the session. Physical data may still exist for a period of time before being cleaned up. This is especially important when investigating Redis or JDBC: seeing a key or a row does not necessarily mean the session is still valid.

The repository must check `lastAccessedTime` and `maxInactiveInterval` when looking up a session. The `SessionRepository.findById` API is designed not to return expired sessions. Therefore, the application layer should rely on the repository result rather than merely seeing data remaining in the store.

### 4.2. Redis

Spring Session Redis stores metadata such as `creationTime`, `lastAccessedTime`, `maxInactiveInterval`, and session attributes. Key TTLs are set based on `maxInactiveInterval`.

With `RedisIndexedSessionRepository`, the key containing session data can be given a TTL about five minutes longer than the logical deadline. This buffer gives Spring Session a chance to read the session data when handling expiration events and cleaning up related resources. A separate key tracking the expiration time has a TTL equal to the inactivity interval. Therefore, when using `redis-cli TTL`, you should not infer the exact login deadline solely from the TTL of the hash containing the session.

Spring Session uses Redis keyspace notifications and expiration tracking mechanisms to detect expired sessions, supporting events like `SessionExpiredEvent` and related resource cleanup. The exact timing of Redis event emission may not be accurate to the second; the repository must still reject expired sessions on read. Events are a notification and cleanup mechanism, not the sole condition determining whether a session is valid.

The basic `RedisSessionRepository` and `RedisIndexedSessionRepository` differ in event-publishing capabilities. If the application relies on session destroyed/expired events, choose a repository that supports them and configure Redis keyspace notifications according to environment requirements. In tightly managed Redis environments, the application might not be permitted to change `notify-keyspace-events` itself; in that case, coordinate with infrastructure administrators.

### 4.3. JDBC

Spring Session JDBC stores expiration-related information in the session table, including:

- `LAST_ACCESS_TIME`: last accessed timestamp.
- `MAX_INACTIVE_INTERVAL`: maximum inactive interval.
- `EXPIRY_TIME`: expiration timestamp calculated from the two values above.

The repository uses `EXPIRY_TIME` to filter or clean up expired sessions. Spring Session JDBC runs a scheduled task to clean up expired sessions, by default every minute. As a result, a row for an expired session may remain in the table until the next cleanup run. The existence of the row does not mean the next request is allowed to use that session.

You can change the cleanup schedule via `cleanupCron` on `@EnableJdbcHttpSession` or the `spring.session.jdbc.cleanup-cron` property in Spring Boot. Do not shorten the interval excessively if the table is large or the database is under load; monitor query times, the `EXPIRY_TIME` index, and the number of leftover rows.

### 4.4. Map or Custom Repositories

When using an in-memory repository like `MapSessionRepository`, the `isExpired()` check may occur during session lookup, but cleaning data out of the map is the responsibility of the implementation. With `@EnableSpringHttpSession` and a custom-provided repository, Spring Session does not automatically configure a generic expiration cleanup mechanism for every store type. If the map holds expired sessions indefinitely, memory usage will grow over time even though those sessions are no longer returned to the application.

A custom repository implementation needs to clearly define:

1. When to check `isExpired()`.
2. Whether to delete expired sessions immediately on read or use a background task.
3. How to prevent the cleanup task from accidentally deleting a session that was just extended.
4. How to keep behavior consistent when multiple instances access the store concurrently.

## 5. Cookies, Timeouts, and Absolute Lifetime

Cookies typically hold the session ID. The cookie lifetime controls how long the browser keeps and sends the ID; `maxInactiveInterval` controls how long the server accepts the session when inactive. The two values are related but do not replace each other.

| Component | What Does It Control? | Example |
|---|---|---|
| `maxInactiveInterval` | Maximum server-side session inactivity time | 30 minutes from last access |
| Cookie `Max-Age`/`Expires` | Duration the browser stores the session ID cookie | Cookie deleted after 8 hours |
| Absolute lifetime | Maximum age of the session from creation or authentication time | Force re-login after 8 hours |
| Data store TTL | Physical key/row lifetime according to repository mechanism | Redis key or JDBC cleanup |

If the cookie expires before the session, the browser can lose the ID while session data still exists in the store. If the cookie lasts longer than the session, the browser keeps sending the ID, but the repository rejects it because the session has expired. If an absolute lifetime is needed, store `creationTime` or the authentication timestamp and check it separately; requests continuing to update `lastAccessedTime` must not be allowed to extend that maximum age.

## 6. Multiple Instances and System Clocks

With shared Redis or JDBC, all instances can read the same `lastAccessedTime` and `maxInactiveInterval`. This allows sessions to keep working when a load balancer routes requests from instance A to instance B.

Instances need synchronized system clocks. If one server is significantly ahead or behind, computing `Instant.now()` and comparing it against the last accessed time can cause sessions to expire too early or too late. Synchronize time via NTP, use UTC/`Instant` for timestamps, and monitor clock drift.

Concurrent requests can produce near-simultaneous updates to the same session. For example, two requests read the session at nearly the same time, one updates the shopping cart and the other updates the locale. If the repository writes the entire old state, the request that finishes later may overwrite the earlier request's data. Some repositories optimize by writing only changed attributes, but this should not be treated as a transactional guarantee for all business updates.

To reduce risk:

- Keep session data small and separate attributes by responsibility.
- Avoid using the session to store business state requiring high consistency.
- Test parallel requests sharing the same session, including attribute updates and timeout refreshes.
- For critical data, use transactions, optimistic locking, or appropriate synchronization mechanisms in the business data layer.
- Ensure all instances use the same default timeout, compatible versions, and repository configuration.

## 7. Testing Last Accessed Time and Inactivity Timeout

### 7.1. Testing `Session` Directly

You can test `MapSession` independently by setting an old access time and a short timeout:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;
import org.springframework.session.MapSession;

class SessionExpirationTest {

    @Test
    void expiresAfterMaximumInactiveInterval() {
        MapSession session = new MapSession();
        session.setMaxInactiveInterval(Duration.ofMinutes(10));
        session.setLastAccessedTime(Instant.now().minus(Duration.ofMinutes(11)));

        assertTrue(session.isExpired());
    }

    @Test
    void remainsValidWhenLastAccessWasRecent() {
        MapSession session = new MapSession();
        session.setMaxInactiveInterval(Duration.ofMinutes(10));
        session.setLastAccessedTime(Instant.now().minus(Duration.ofMinutes(2)));

        assertFalse(session.isExpired());
    }
}
```

This test verifies the expiration calculation rule of the session object. It does not prove that the repository is storing TTL correctly or that the Servlet filter updates `lastAccessedTime` properly during an HTTP request.

### 7.2. Testing the Repository

When using `SessionRepository`, test:

1. Creating a session and setting `maxInactiveInterval`.
2. Saving the session and reading it back by ID.
3. Verifying `lastAccessedTime` is updated on `save`.
4. Setting or simulating an old access time beyond the timeout.
5. Verifying `findById` does not return the expired session.
6. Testing deletion and physical data cleanup according to the implementation.

Do not use long `Thread.sleep` calls in every unit test if you can directly verify `Instant` or `isExpired()`. For HTTP integration tests, short timeouts of a few seconds can be useful, but clearly separate wait times from browser, network, and cleanup scheduler delays.

### 7.3. HTTP Testing Across Multiple Instances

A useful integration scenario:

| Step | Action | What to Verify |
|---|---|---|
| 1 | Log in via instance A and receive cookie | Session is created, timeout is correct |
| 2 | Send a valid request via instance B with that cookie | B reads the same session from the shared store |
| 3 | Read the last access time after the request | `lastAccessedTime` has moved forward |
| 4 | Wait nearly until timeout, then send a new request via A | Session is extended according to policy |
| 5 | Send no requests past the timeout | Next request is treated as unauthenticated or requires re-login |
| 6 | Inspect Redis/JDBC afterward | Physical data is cleaned up according to the repository's mechanism |

Add scenarios for two concurrent requests sharing a cookie, one read-only and one updating attributes; requests to endpoints that do not require a session; heartbeat requests; long-lived WebSockets; and temporary data store disconnections.

## 8. Monitoring and Troubleshooting in Production

Monitor active session count, expired sessions, deleted sessions, frequency of forced re-logins, repository read/write latency, and data store connection errors. With Redis, monitor TTL, memory, keyspace notifications, replication, and latency. With JDBC, monitor leftover expired rows, cleanup schedule, query duration, connection pool, and the `EXPIRY_TIME` index.

Common symptoms and causes:

| Symptom | Possible Cause | Troubleshooting Direction |
|---|---|---|
| Users are logged out early | Effective timeout is lower than expected, requests are not associated with the session, cookie is not sent, or instance clocks are skewed | Check `spring.session.timeout`, `server.servlet.session.timeout`, cookies, filters, and clock drift |
| Session exists in Redis/JDBC but cannot be used | Physical data has not been cleaned up after logical expiration | Check `lastAccessedTime`, `maxInactiveInterval`, `EXPIRY_TIME`, and `findById` result |
| Session never expires | Negative timeout, heartbeat endpoint continuously refreshes session, or repository fails to check expiration | Check timeout, background request flows, and repository logic |
| JDBC accumulates many expired rows | Cleanup job is not running, missing delete permissions, slow query, or unsuitable index | Check scheduler, logs, `cleanupCron`, SQL, and indexes |
| Redis emits expiration events slowly | Redis keyspace notifications or expiration scanning is not operating as expected | Check `notify-keyspace-events`, listeners, and tasks accessing expired keys |
| Two requests overwrite session data | Concurrent updates and repository save semantics | Check SaveMode, attribute changes, and business data that should move out of session |
| Instances produce different results | Inconsistent timeout configuration, versions, serializers, or clocks | Compare configuration and logs across instances |

Do not rely on deleting the browser cookie as the sole handling for a compromised session or remote logout. To invalidate a session, delete or invalidate the session in the shared repository so all instances reject the old ID.

## 9. Timeout Design Process

When designing an inactivity timeout for Spring Session, follow these steps:

1. Determine the maximum inactive interval based on the sensitivity of the feature.
2. Distinguish inactivity timeout from maximum session age and cookie lifetime.
3. Configure one explicit value via the appropriate Spring Boot property or annotation.
4. Let Spring Session/Servlet integration manage `lastAccessedTime`; avoid updating it manually across multiple layers.
5. Verify the repository enforces logical expiration and has an appropriate physical cleanup mechanism.
6. Synchronize clocks across instances and test requests moving between servers.
7. Test concurrent requests, heartbeats, WebSockets, and data store failures.
8. Monitor expired sessions, leftover rows/keys, and re-login rates in production.

`lastAccessedTime` indicates the most recent request associated with a session; `maxInactiveInterval` defines how long inactivity is allowed. When both values are updated and checked consistently, Spring Session can maintain a sliding timeout across multiple instances. A sound design must also account for cookie lifetime, absolute age, Redis/JDBC cleanup mechanisms, and behavior when multiple requests update the same session concurrently.

## References

- [Spring Session API — Session and Inactivity Timeout](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/Session.html)
- [Spring Session API — Updating Last Accessed Time on Save](https://docs.spring.io/spring-session/reference/api.html)
- [Spring Session Redis — Session Storage and Expiration TTL](https://docs.spring.io/spring-session/reference/api.html#_using_redisindexedsessionrepository)
- [Spring Session JDBC — Schema, Expiry Time, and Cleanup Job](https://docs.spring.io/spring-session/reference/configuration/jdbc.html)
- [Spring Boot — Spring Session and Session Timeout](https://docs.spring.io/spring-boot/reference/web/spring-session.html)
