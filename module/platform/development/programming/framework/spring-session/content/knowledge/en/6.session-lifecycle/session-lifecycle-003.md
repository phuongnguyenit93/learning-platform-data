# `maxInactiveInterval`, Default Expiration, and Per-Session Customization

Spring Session manages sessions based on the lifecycle of each working session. An important property is `maxInactiveInterval`: the maximum duration a session is allowed to remain inactive before being considered expired. This value determines the session's idle timeout, directly affecting how long a user can continue using their login state or workflow.

A Spring application can set a default timeout for new sessions and then customize individual sessions according to business needs. For example, a regular login session may allow 30 minutes of inactivity, while a sensitive action confirmation flow may last only 5 minutes. This lesson explains the meaning of `maxInactiveInterval`, how to configure global and per-session timeouts, the difference between idle timeout, cookie max-age, and absolute lifetime, as well as how to verify TTL in Redis/JDBC and test expiration.

## 1. What Does `maxInactiveInterval` Represent?

HTTP is a stateless protocol between requests. Sessions help the server recognize requests belonging to the same session via a session ID, usually sent in a cookie. Each session has a creation time, a last accessed time, and a maximum inactive interval.

`maxInactiveInterval` is the duration measured from the last accessed time. If the session goes unused beyond that duration, the session is considered expired. You can visualize the expected expiration time as follows:

\[
T_{expiry} = T_{lastAccessed} + maxInactiveInterval
\]

For example, if a session has a `lastAccessedTime` at 10:00 and a `maxInactiveInterval` of 30 minutes, the session expires after around 10:30 if no request continues using the session. When a valid request continues using the session, the last accessed time is updated and the expiration time is recalculated.

```mermaid
flowchart LR
    A[Request uses session] --> B[Update lastAccessedTime]
    B --> C[Calculate new expiration time]
    C --> D{Activity before expiration?}
    D -->|Yes| A
    D -->|No| E[Session expired]
```

This means `maxInactiveInterval` is an idle timeout, not an absolute lifetime since login. Regularly active users can keep a session alive much longer than the timeout value, unless the application imposes an additional absolute limit.

## 2. Default Session Value

Spring Session stores the inactive interval on each session. The repository also has a default value applied when creating new sessions. With `MapSessionRepository`, you can configure the default value using `setDefaultMaxInactiveInterval`. Other repositories have corresponding configuration mechanisms or receive the value from Spring Boot.

In a Spring Boot application, the property commonly used to configure session timeout is `spring.session.timeout`:

```yaml
spring:
  session:
    timeout: 30m
```

The value `30m` means 30 minutes. Spring Boot supports expressing durations with suffixes such as `s`, `m`, `h`, or `d`; explicitly specify the unit to avoid confusion. If omitted, the timeout may fall back to the repository's or servlet container's default depending on how the application is configured and the Spring Boot/Spring Session version in use. In production applications, explicitly set the desired timeout and verify the actual value on the session rather than relying on assumptions about defaults.

Example with Redis:

```yaml
spring:
  data:
    redis:
      host: localhost
      port: 6379
  session:
    timeout: 30m
    redis:
      namespace: shop:session
```

With JDBC, timeout configuration can use the same session property:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/shop
    username: shop_app
    password: ${DB_PASSWORD}
  session:
    timeout: 30m
```

`spring.session.timeout` is an application-level configuration property. `server.servlet.session.timeout` is a servlet container property and may act as a fallback value in some Spring Boot configurations when the dedicated session property is not set. When using Spring Session, prefer explicitly configuring `spring.session.timeout`, verify how your project's Boot version binds that value to the repository, and avoid setting two conflicting values.

### 2.1. Setting the Default Directly on the Repository

When configuring `MapSessionRepository` manually, you can set the default timeout for sessions created by the repository:

```java
import java.time.Duration;
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.MapSessionRepository;
import org.springframework.session.config.annotation.web.http.EnableSpringHttpSession;

@Configuration
@EnableSpringHttpSession
public class SessionConfiguration {

    @Bean
    MapSessionRepository sessionRepository() {
        MapSessionRepository repository =
                new MapSessionRepository(new ConcurrentHashMap<>());
        repository.setDefaultMaxInactiveInterval(Duration.ofMinutes(30));
        return repository;
    }
}
```

This example uses the Spring Session 3.x API, where durations are represented using `java.time.Duration`. In older versions, the API signature may use seconds; verify against the exact library version managed by your project. If using Spring Boot auto-configuration with Redis or JDBC, you normally only need to configure the corresponding property and avoid declaring an extra repository bean without a specific reason.

The repository's default value is used when creating a new session. It should not be assumed to automatically rewrite the timeout of all already-existing sessions. Older sessions may retain the previously stored interval until they expire or are updated by the application. When changing the system-wide timeout policy, decide clearly how to handle active sessions.

## 3. Customizing Timeout per Session via the Servlet API

In a controller or service working with the Servlet API, the application can customize the idle timeout of an individual session using `HttpSession.setMaxInactiveInterval(int seconds)`. The passed value is in seconds.

Example setting a 5-minute timeout for an action confirmation flow:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ConfirmationController {

    @PostMapping("/confirmation/start")
    public String startConfirmation(HttpServletRequest request) {
        HttpSession session = request.getSession();
        session.setAttribute("confirmationPending", true);
        session.setMaxInactiveInterval(5 * 60); // 5 minutes, in seconds
        return "Confirmation started";
    }
}
```

Once the Spring Session filter has wrapped the request, operations on `HttpSession` are delegated to the session managed by Spring Session. The custom timeout is saved with the session state and takes effect for that session. Other sessions continue using the default timeout or their own custom timeout.

You can read back the current value using `getMaxInactiveInterval()`:

```java
HttpSession session = request.getSession(false);
if (session != null) {
    int timeoutSeconds = session.getMaxInactiveInterval();
    log.debug("Session idle timeout is {} seconds", timeoutSeconds);
}
```

Do not log session IDs or cookies for diagnostics. The timeout is not secret data, but you should still avoid logging excessive information about user sessions in production.

### 3.1. Customizing by User Type or Business Flow

An application may apply different timeouts depending on the session type:

| Session Type | Example Idle Timeout | Reason |
| --- | ---: | --- |
| Regular login session | 30 minutes | Balance user experience and risk of abandoned sessions |
| Sensitive action confirmation flow | 5 minutes | Reduce the window during which pending confirmation state remains valid |
| Multi-step data entry workflow | 20 minutes | Allow users to pause for a reasonable period |
| Kiosk or shared device session | 2–5 minutes | Limit the next user from continuing an abandoned session |

These numbers are only examples to illustrate categorization. Real policies must be based on action sensitivity, re-authentication methods, task completion time, and product security requirements.

Avoid setting a very long timeout for the entire session just because a few flows need extra time. Instead, keep an appropriate default and adjust only the necessary session or sub-state. If only a single confirmation step needs to live for 5 minutes, you can store a separate expiration timestamp for that confirmation step inside the session and check it when handling requests; this enforces a clear business limit even while the login session remains active.

## 4. Customizing Timeout via the Spring Session `Session` API

Spring Session defines the `Session` abstraction with methods taking `Duration`. This approach is useful when writing adapters, services, or tests that interact directly with `SessionRepository` instead of going through `HttpSession`.

```java
import java.time.Duration;
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.session.MapSession;
import org.springframework.session.MapSessionRepository;

public class SessionTimeoutExample {

    public void createShortSession() {
        MapSessionRepository repository =
                new MapSessionRepository(new ConcurrentHashMap<>());

        MapSession session = repository.createSession();
        session.setMaxInactiveInterval(Duration.ofMinutes(5));
        session.setAttribute("purpose", "confirm-payment");

        repository.save(session);
    }
}
```

In this example, `createSession()` creates a session object with the repository's default value. `setMaxInactiveInterval(Duration)` overrides the timeout for that specific object. `save(session)` persists the change to the repository. In web applications, controllers usually continue using `HttpSession`; there is no need to access the repository directly just to set the current request's timeout.

When using `HttpSession`, the Servlet API takes seconds; when using Spring Session `Session`, the API takes `Duration`. Do not confuse the two parameter types. You can convert explicitly:

```java
Duration idleTimeout = Duration.ofMinutes(5);
session.setMaxInactiveInterval(Math.toIntExact(idleTimeout.toSeconds()));
```

`Math.toIntExact` helps catch cases where the number of seconds exceeds the Servlet API's `int` range, instead of silently overflowing.

## 5. Meaning of Negative, Zero, and Very Long Timeouts

With the Servlet API, `HttpSession.setMaxInactiveInterval` takes seconds. A negative value indicates the session does not automatically expire due to inactivity. Do not use `0` to mean "infinite": zero handling can differ between Servlet containers and repositories, and in some Spring Session implementations it causes the session to be considered expired almost immediately. With Spring Session `Duration`, a negative value is typically used to indicate no idle-timeout expiration; the exact behavior should be verified against the repository implementation and version.

Do not use non-expiring sessions for normal user accounts. An indefinitely valid session increases impact if a cookie is leaked or a device is left unattended. If the product requires "remember me" functionality, design a dedicated persistent login mechanism with managed, revocable, and rotatable tokens; do not simply set the idle timeout to infinite.

Very long timeouts also increase the number of concurrent live sessions and data store footprint. With Redis, this impacts memory and eviction policies. With JDBC, it increases record counts and cleanup costs. With a Map repository, it keeps objects in the heap longer and can increase garbage collection pressure.

## 6. Distinguishing Idle Timeout, Cookie Max-Age, and Absolute Lifetime

These three concepts are often confused, yet they control different parts:

| Concept | Where It Applies | Meaning |
| --- | --- | --- |
| Idle timeout (`maxInactiveInterval`) | Server-side session/repository | Maximum inactivity period before the session expires |
| Cookie `Max-Age` or `Expires` | Browser | How long the browser retains the cookie containing the session ID |
| Absolute lifetime | Application/authentication policy | Maximum total duration since authentication or session creation, even if the user remains active |

For example, a cookie may be kept in the browser for 7 days, while the server-side session has a 30-minute idle timeout. After 30 minutes of inactivity, the cookie might still be sent, but the repository rejects the expired session and the application requires re-authentication. Conversely, the browser may delete the cookie upon closing the window even though server-side session data remains until its TTL expires.

Absolute lifetime must be checked separately. Upon successful authentication, the application can store the authentication timestamp in the session:

```java
session.setAttribute("authenticatedAt", Instant.now());
```

On each protected request, check this timestamp against the absolute limit, such as 8 hours. If the limit is exceeded, perform logout/invalidation and require re-authentication. Do not rely solely on `maxInactiveInterval`, because continuous activity can keep extending the idle timeout.

A common policy combines a 30-minute idle timeout with an 8-hour absolute lifetime. When a user is inactive, the session expires early after 30 minutes. If the user remains continuously active, the session is still forced to re-authenticate at 8 hours. Exact numbers depend on risk level and product requirements.

## 7. How Is Timeout Applied in Redis and JDBC?

Spring Session maintains idle timeout semantics at the `Session` layer, while the repository translates that state into an appropriate storage mechanism.

### 7.1. Redis

With Redis, sessions are stored as keys with TTLs managed by the repository. When a session is accessed and saved, the expiration can be refreshed based on `maxInactiveInterval`. TTL allows Redis to automatically remove data after expiration, though expiration detection and event emission may not happen at the exact second the TTL hits 0.

Example:

```yaml
spring:
  session:
    timeout: 30m
    redis:
      namespace: app:session
```

To inspect TTL, find a session key in the namespace and use `PTTL` on a specific key. Do not run `KEYS *` in production. Internal key structure may change across versions; rely on the namespace and documentation for your exact version. Also distinguish session data keys from auxiliary keys for expiration/indexing if used by the repository.

### 7.2. JDBC

With JDBC, the repository stores the expiration timestamp or timeout metadata in the session table. When a session is accessed, the last accessed time and expiration timestamp are updated according to repository policy. Expired records may be cleaned up by a cleanup job; do not assume a row disappears the exact first second after expiration.

Configuration example:

```yaml
spring:
  session:
    timeout: 30m
    jdbc:
      cleanup-cron: "0 * * * * *"
```

The cron expression above is just an example running every minute; the property and cleanup configurability must be verified against the Spring Boot/Spring Session version in use. If the project manages cleanup using its own scheduler or migration/job, ensure multiple mechanisms do not conflict when deleting sessions.

### 7.3. In-Memory Map

`MapSessionRepository` checks expiration during session lookup and keeps data in the JVM heap. It does not provide the distributed TTL of a dedicated data store. Logically expired sessions may no longer be returned as valid, but removing stale entries from the map and freeing heap space depends on the implementation. Monitor memory usage and session counts in long-running environments.

## 8. What Happens When Changing the Global Timeout?

Changing `spring.session.timeout` and restarting the application affects the default value configured for new sessions according to the auto-configuration of the version in use. Do not assume every session already stored in Redis or JDBC is immediately updated.

For example, today the application creates sessions with a 60-minute timeout. Tomorrow the configuration is reduced to 20 minutes. Older sessions may still retain the 60-minute timeout if the repository stored that value per session. New sessions created after the new configuration takes effect will use 20 minutes. Exact behavior also depends on the repository and how sessions are updated on incoming requests.

If a security policy requires shortening the lifetime for active sessions as well, a clear transition plan is needed:

1. Decide whether forcing all users to log out is acceptable.
2. If sessions must be preserved, build a task to update the timeout for existing sessions using an API or administrative tool appropriate for the repository.
3. Test with realistic session data and verify all instances apply the same policy.
4. Monitor the number of expired sessions and re-authentication frequency after the change.

Do not directly modify Redis keys or JDBC rows in a way that depends on internal structure without a compatibility plan and testing. Use repository APIs or tools supported by Spring Session to avoid corrupting the storage format.

## 9. Testing Default and Per-Session Timeouts

Tests should verify both configured values and expiration behavior. A unit test can check that a session is created with the default timeout and then overridden with a custom timeout:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.concurrent.ConcurrentHashMap;

import org.junit.jupiter.api.Test;
import org.springframework.session.MapSession;
import org.springframework.session.MapSessionRepository;

class SessionTimeoutTest {

    @Test
    void usesDefaultAndAllowsPerSessionOverride() {
        MapSessionRepository repository =
                new MapSessionRepository(new ConcurrentHashMap<>());
        repository.setDefaultMaxInactiveInterval(Duration.ofMinutes(30));

        MapSession standard = repository.createSession();
        assertThat(standard.getMaxInactiveInterval())
                .isEqualTo(Duration.ofMinutes(30));

        MapSession shortLived = repository.createSession();
        shortLived.setMaxInactiveInterval(Duration.ofMinutes(5));
        repository.save(shortLived);

        MapSession loaded = repository.findById(shortLived.getId());
        assertThat(loaded).isNotNull();
        assertThat(loaded.getMaxInactiveInterval())
                .isEqualTo(Duration.ofMinutes(5));
    }
}
```

The test above verifies the default value and override, not physical TTL in Redis/JDBC. For integration tests, use a real repository in Testcontainers or a dedicated test environment:

1. Create a session with a short timeout, such as 3–5 seconds.
2. Send a request creating the session and keep the cookie.
3. Send a follow-up request before expiration to confirm activity refreshes the idle timeout as designed.
4. Stop sending requests for longer than the timeout, then resend the cookie; the application must treat the session as expired.
5. Create another session with a custom timeout, verifying it expires on its own schedule without affecting other sessions.
6. Inspect Redis key TTL or JDBC expiry metadata/cleanup.

Avoid relying on long `Thread.sleep` calls and exact wall-clock timing in unit tests because schedulers, clocks, and infrastructure latency can make tests flaky. Use short timeouts in integration tests, bounded polling, and reasonable tolerance windows. For exact time testing, design a clock abstraction if application logic manages absolute lifetime itself.

## 10. Common Pitfalls When Configuring Timeouts

- **Confusing units:** `HttpSession.setMaxInactiveInterval` takes seconds, whereas Spring Session `Session#setMaxInactiveInterval` takes `Duration` in modern APIs. Passing `30` intending 30 minutes becomes 30 seconds in the Servlet API.
- **Changing only the default timeout and forgetting existing sessions:** previously stored sessions may keep the old value. A plan to update or revoke them is needed.
- **Using idle timeout in place of absolute lifetime:** continuous requests can extend a session indefinitely without an absolute cap.
- **Confusing a valid cookie with a valid session:** the cookie only carries the ID; the repository can still reject an expired session.
- **Setting a negative timeout to avoid re-login:** non-expiring sessions increase risk if a device is unattended or a cookie is exposed.
- **Assuming TTL means events fire at the exact expiration second:** Redis expiration and JDBC cleanup can be asynchronous or delayed.
- **Not checking per-session overrides:** a business flow setting a long timeout can accidentally extend the entire login session if they share a session.
- **Not verifying runtime values:** property configuration can be overridden by another profile or manually declared beans.

## 11. Expiration Policy Design Checklist

Before releasing, confirm:

- [ ] Default idle timeout is defined to match the application type and sensitivity level.
- [ ] `spring.session.timeout` is explicitly set or the active fallback is verified.
- [ ] Repository default timeout is distinguished from per-session custom timeouts.
- [ ] Timeout-setting APIs use the right units: seconds for `HttpSession`, `Duration` for Spring Session `Session`.
- [ ] Existing sessions are handled when the timeout policy changes.
- [ ] Cookie `Max-Age`/`Expires` is not confused with server-side expiration.
- [ ] Absolute lifetime is implemented if security requirements cap total login duration.
- [ ] Timeouts are tested against a real repository and multiple instances if deployed distributedly.
- [ ] Monitoring is in place for expired sessions, Redis/JDBC capacity, and impact on login experience.

## 12. Self-Check

You have mastered this topic if you can explain:

- From what timestamp is `maxInactiveInterval` measured, and why can it be refreshed?
- How does `spring.session.timeout` differ from `MapSessionRepository#setDefaultMaxInactiveInterval`?
- How do you set a 5-minute timeout for a single session via `HttpSession` and via the Spring Session `Session` API?
- Why does changing the default timeout not necessarily update already-existing sessions immediately?
- How does idle timeout differ from cookie max-age and absolute lifetime?
- How do Redis, JDBC, and Map repositories represent expiration and handle cleanup differently?
- Which scenarios should be tested to verify default and per-session timeouts?

`maxInactiveInterval` controls how long a session is allowed to remain inactive. Default configuration establishes a global policy, while per-session overrides allow tuning for specific business needs. For the policy to take effect accurately, distinguish idle timeout from cookies and absolute lifetime, understand how the repository implements TTL, and verify with real requests and data in your target store.
