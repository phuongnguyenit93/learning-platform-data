# Session ID, Creation Time, Last Accessed Time, and Max Inactive Interval

In a web application, an HTTP request is typically independent of the next. Spring Session maintains state across requests using a session stored in a shared data store, such as Redis or JDBC. The browser sends a session identifier via a cookie; Spring Session uses that identifier to look up the session data and exposes it back through the familiar Servlet `HttpSession` API.

When operating multiple application instances, it is important to clearly understand the four pieces of information commonly used to track the session lifecycle: **session ID**, **creation time**, **last accessed time**, and **max inactive interval**. They answer different questions: which session is being referenced, when the session was created, when the most recent request associated with the session was recorded, and how long the session can remain inactive before expiring.

## 1. The four attributes describing the session lifecycle

| Attribute | Meaning | How it is used |
|---|---|---|
| `id` | System-generated session identifier string | Looks up the session in the repository and links the cookie to session data |
| `creationTime` | Timestamp when the session was created | Calculates session age and enforces absolute age limits |
| `lastAccessedTime` | Timestamp when the most recent request associated with the session was recorded | Estimates session idle time |
| `maxInactiveInterval` | Maximum allowed period of inactivity | Determines the expiration threshold due to inactivity |

### 1.1. Session ID

A session ID is a hard-to-guess, typically randomly generated identifier. It serves as the key for Spring Session to locate the corresponding session record in Redis, JDBC, or another repository. The cookie sent by the browser usually carries only this identifier; session attributes and data reside on the server side.

Spring Session commonly uses a cookie named `SESSION` with the default cookie serializer configuration. The cookie name, domain, path, and security attributes can be customized. If an application still uses the Servlet container's native session directly without Spring Session, the common cookie name is `JSESSIONID`.

Do not use the session ID as a user ID, order ID, or business identifier. A single user can have multiple sessions across different browsers or devices. The ID can also change during authentication to prevent session fixation, for example when the application calls `HttpServletRequest.changeSessionId()` or Spring Security enforces session protection policies. Therefore, do not store the ID as a long-term identifier.

A session ID is equivalent to a bearer credential: anyone holding a valid ID may be recognized by the server as the owner of that session. Do not log raw IDs in logs, URLs, analytics systems, or error messages. If log correlation is needed, use a hashed value or a separate correlation ID. Session cookies should be configured appropriately with HTTPS, `HttpOnly`, `Secure`, and `SameSite` according to the deployment model.

### 1.2. Creation time

`creationTime` is the timestamp when the session was first created. Reading or updating attributes in the session does not alter this timestamp. When a session is invalidated and a new session is created, the new session gets a new ID and a new creation time.

The creation time is useful for:

- Calculating session age: `sessionAge = now - creationTime`.
- Enforcing an absolute age limit, such as requiring the user to re-authenticate eight hours after logging in.
- Investigating when an anomalous session was created.

Creation time cannot replace last accessed time. A session created in the morning that continues to receive regular requests may have existed for many hours without exceeding the idle timeout.

### 1.3. Last accessed time

`lastAccessedTime` is the timestamp of the most recent request recorded by the system as associated with the session. It is used to calculate inactivity duration. This is neither the last time the user interacted with the UI nor necessarily the last time a session attribute was read or written.

For example, a page might send periodic AJAX requests carrying the session cookie. Those requests can keep the session considered active even without direct user interaction. Conversely, a background job running on the server without an `HttpSession` context will not automatically update the last accessed time of a user's session.

The exact timestamp observed by the application depends on the request lifecycle and when Spring Session persists the session. Once a request is associated with a session, the very request being used to inspect metadata may itself be counted as an access. Consequently, a diagnostic endpoint reading `lastAccessedTime` might see a value very close to the current time. If you need to measure the idle duration prior to the current request, capture that timestamp before the session is refreshed in the request lifecycle or read a previously saved snapshot.

### 1.4. Max inactive interval

`maxInactiveInterval` is the duration a session is allowed to have no requests associated with it before it is considered expired. This is an idle timeout, not a maximum lifetime measured from creation.

Given:

- `lastAccessedTime`: the last recorded access timestamp;
- `maxInactiveInterval`: the maximum inactive interval;
- `now`: the current timestamp;

we can estimate:

```text
idleDuration = now - lastAccessedTime
expiresAt    = lastAccessedTime + maxInactiveInterval
expired      = idleDuration >= maxInactiveInterval
```

Suppose the idle timeout is 30 minutes. If the next request associated with the session arrives after 20 minutes, the last accessed time is updated and the inactivity clock restarts. A user can maintain the same session for much longer than 30 minutes as long as an eligible request arrives before the session expires. To also limit the total lifetime of a session, the application must add an absolute timeout policy based on `creationTime`.

In the Servlet API, `HttpSession.getMaxInactiveInterval()` returns the number of seconds. A non-positive value indicates that no inactivity timeout is applied according to the Servlet contract. Spring Session's `Session` API represents this interval using `java.time.Duration`. Check units carefully when converting between the two APIs to avoid multiplying or dividing by 1,000 by mistake.

## 2. Reading metadata through the Spring Session and Servlet APIs

Spring Session wraps the `HttpSession` API, so most application code can continue using `HttpServletRequest` and `HttpSession` without depending directly on Redis or JDBC.

| Information | `HttpSession` | `org.springframework.session.Session` |
|---|---|---|
| Identifier | `getId()` | `getId()` |
| Creation time | `getCreationTime()` — epoch milliseconds | `getCreationTime()` — `Instant` |
| Last access | `getLastAccessedTime()` — epoch milliseconds | `getLastAccessedTime()` — `Instant` |
| Idle timeout | `getMaxInactiveInterval()` — seconds | `getMaxInactiveInterval()` — `Duration` |
| Update idle timeout | `setMaxInactiveInterval(int)` — seconds | `setMaxInactiveInterval(Duration)` |
| Expiration check | Managed by the Servlet container/Spring Session | `isExpired()` |

The example below returns basic metadata for a request. `getSession(false)` retrieves the existing session if the request carries a valid one; it does not create a new session when none is found. This fits a diagnostic endpoint because a status-checking request should not create empty sessions on its own.

```java
import java.time.Instant;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class SessionMetadataController {

    record SessionMetadata(
            Instant createdAt,
            Instant lastAccessedAt,
            int maxInactiveIntervalSeconds) {
    }

    @GetMapping("/internal/session/metadata")
    ResponseEntity<SessionMetadata> metadata(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session == null) {
            return ResponseEntity.noContent().build();
        }

        SessionMetadata metadata = new SessionMetadata(
                Instant.ofEpochMilli(session.getCreationTime()),
                Instant.ofEpochMilli(session.getLastAccessedTime()),
                session.getMaxInactiveInterval());

        return ResponseEntity.ok(metadata);
    }
}
```

This endpoint is only an example for internal tooling. Do not include session IDs, authentication attributes, or personal data in diagnostic responses. Restrict access to the endpoint and avoid exposing it publicly in production unless there is a clear operational need.

If you need to compute idle duration from a saved snapshot, you can use `Duration`:

```java
Instant now = Instant.now();
Instant lastAccessedAt = Instant.ofEpochMilli(session.getLastAccessedTime());
Duration idleDuration = Duration.between(lastAccessedAt, now);

int timeoutSeconds = session.getMaxInactiveInterval();
boolean idleTimeoutDisabled = timeoutSeconds <= 0;
boolean idleTimeoutReached = !idleTimeoutDisabled
        && idleDuration.compareTo(Duration.ofSeconds(timeoutSeconds)) >= 0;
```

The calculation above illustrates the rule. If executed inside a request that has already refreshed `lastAccessedTime`, `idleDuration` may be very small. For a pre-request measurement, capture the timestamp before the session update step or read from a previously saved snapshot. Clocks across instances must also be synchronized; if there is clock skew, calculations based on timestamps from another instance may be inaccurate.

## 3. Configuring the idle timeout

In a Spring Boot application using Spring Session, you can configure the default timeout in configuration. For example, with Redis:

```yaml
spring:
  session:
    timeout: 30m
    redis:
      namespace: storefront:sessions
  data:
    redis:
      host: localhost
      port: 6379
```

`spring.session.timeout` sets the default idle timeout for sessions. The namespace helps applications or environments sharing Redis avoid colliding on session data names. The Redis connection configuration must point to the same data store that all application instances need to share.

You can set a custom timeout for an individual session via the Servlet API:

```java
HttpSession session = request.getSession();
session.setMaxInactiveInterval(15 * 60); // 15 minutes, in seconds
```

Or when working directly with the Spring Session API:

```java
session.setMaxInactiveInterval(Duration.ofMinutes(15));
```

A value set on a session can override the application's default timeout for that session. Only change the timeout when there is a specific business policy; if every request resets a different value, expiration behavior becomes unpredictable and hard to investigate.

For JDBC, Spring Session stores session metadata in the `SPRING_SESSION` table and attributes in the related `SPRING_SESSION_ATTRIBUTES` table. Columns commonly used to inspect the lifecycle include `SESSION_ID`, `CREATION_TIME`, `LAST_ACCESS_TIME`, `MAX_INACTIVE_INTERVAL`, and `EXPIRY_TIME`. The schema must be created for the version of Spring Session in use; in production, schema management should be handled through the application's migration process.

Do not directly update metadata columns or Redis keys to extend or invalidate a session. Use `HttpSession.invalidate()`, `SessionRepository`, or the corresponding session management API so that Spring Session performs the proper save, delete, and event-publishing lifecycle.

## 4. Idle timeout and absolute timeout are two distinct policies

Idle timeout only limits periods without requests. It does not limit the total lifetime of a session. If a user continuously sends requests, the session can remain alive for a very long time.

Absolute timeout limits the duration since `creationTime`, regardless of whether the session is active. For example, a system might configure a 30-minute idle timeout and an eight-hour absolute timeout. When a request arrives, the application checks both conditions:

```text
idleDuration = now - lastAccessedTime
sessionAge   = now - creationTime

expired if:
    idleDuration >= idleTimeout
    or sessionAge >= absoluteTimeout
```

With an absolute timeout policy, the application must implement the check at a common request entry point, such as a security filter or authentication management component. When the threshold is exceeded, invalidate the session with `invalidate()` and require re-authentication. Do not modify `creationTime` to refresh session age; if the user re-authenticates and policy requires a new session, create a new session as part of the authentication flow.

## 5. What happens when the application runs multiple instances?

With Spring Session, `SessionRepositoryFilter` wraps the request/response and connects the `HttpSession` API to `SessionRepository`. When a request carrying a session cookie arrives at an instance, the filter looks up the session in the shared repository. Changes made during the request are persisted according to the repository mechanism and the configured flush/save mode. Subsequent instances can read the same session because the data does not live solely in the memory of the first instance.

For consistent behavior, instances must share the same repository configuration, Redis namespace or JDBC schema, serialization strategy, and cookie configuration. If two instances point to different Redis databases or namespaces, the same cookie may be interpreted as a non-existent session on one of the instances. In that case, the application may create a new session and users get randomly logged out after the load balancer routes requests.

Several operational points to keep in mind:

- **TTL and expiration time:** the repository may use TTL or a cleanup mechanism to remove expired data. A record or key still visible in the data store is not proof that the session is still valid; let Spring Session evaluate expiration status.
- **Cleanup delay:** physical data removal may happen after the time the session is considered expired. Do not rely on when a key disappears as the sole basis for authentication logic.
- **Concurrent requests:** two requests sharing the same session ID may read and write the session nearly simultaneously. The `lastAccessedTime` metadata is operational information, not a strict ordering audit log. Concurrent attribute updates must also be designed to avoid overwriting business data.
- **System clocks:** instances should synchronize their clocks. Clock skew can cause creation/access timestamps and idle duration calculations to diverge.
- **Session events:** Spring Session provides events such as `SessionDeletedEvent` and `SessionExpiredEvent` so applications can react when a session is deleted or expires. With Redis, receiving expiration events depends on keyspace notification configuration and backend mechanics. Design listeners to be idempotent and do not treat events as a guaranteed exactly-once transaction log.

Example listener that can be used to collect metrics or clean up auxiliary resources:

```java
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.session.events.SessionDeletedEvent;
import org.springframework.session.events.SessionExpiredEvent;

@Component
class SessionLifecycleListener {

    @EventListener
    void onExpired(SessionExpiredEvent event) {
        // Record metrics or perform idempotent cleanup work.
    }

    @EventListener
    void onDeleted(SessionDeletedEvent event) {
        // Handle when a session is explicitly deleted by the application.
    }
}
```

Do not use expiration listeners as the sole mechanism for revoking access. Every request must still pass server-side session validity and authorization checks.

## 6. Testing session metadata and expiration

Tests should verify both metadata values and behavior when an idle timeout occurs.

1. **New session:** create a session and verify that an ID exists, creation time is set, last accessed time has a value, and the timeout matches the default configuration.
2. **Existing session:** send a follow-up request with the same cookie and verify the application continues reading the same session from the repository.
3. **Timeout update:** set a custom timeout for a session, save the session, and verify the read-back value is in the expected unit.
4. **Inactivity expiration:** create a session with a short timeout, shift `lastAccessedTime` past the threshold in a repository test, and verify the session is no longer considered valid.
5. **Absolute timeout:** keep a session receiving regular requests past its maximum age; verify the application policy still requires re-authentication.
6. **Multiple instances:** alternate requests across at least two instances using the same Redis or JDBC repository; verify that the session and attributes are shared.

You can use `MockHttpSession` in unit/controller tests to verify how a controller reads metadata. However, mocks do not verify TTL, serialization, or Redis/JDBC persistence mechanics. For those behaviors, integration tests against a real repository are required, such as Redis in Testcontainers or a test database with the Spring Session schema. Avoid relying on long `Thread.sleep()` calls in tests; you can manipulate timestamps on the session object or use a short timeout configuration combined with integration tests that have explicit time bounds.

## 7. Common issues and how to investigate

| Symptom | Possible cause | Investigation approach |
|---|---|---|
| User is logged out even while active | Background requests do not send cookies, timeout is too short, or instances use different repositories | Check cookies on requests, effective timeout, namespace, and data store connection |
| Session lives longer than expected | Polling/AJAX requests keep refreshing last access, or no absolute timeout is configured | Check the frequency of requests carrying the cookie and the maximum age policy |
| Idle duration is always near 0 | The measuring endpoint accessed the session and updated last access during the current request | Measure a snapshot before updating or separate business activity timestamps from session metadata |
| Creation/access timestamps differ across instances | Server clocks are out of sync or timestamps were converted with the wrong unit | Synchronize clocks and check epoch milliseconds, seconds, and `Instant` conversions |
| Same cookie intermittently loses the session | Instances do not share the same repository, namespace, schema, or serializer | Compare configuration across instances and inspect repository logs |
| Redis/JDBC still holds data past expiration time | Physical cleanup mechanism has latency | Check expiration status through Spring Session instead of relying solely on key/row existence |

When logging for investigation, prefer non-sensitive fields such as creation time, last access time, timeout, instance name, and request correlation ID. If you need to correlate multiple log entries by session, use a hashed fingerprint of the session ID and restrict log access.

## 8. Key principles to remember

- `id` identifies the session record; it is not a user identifier and must be protected like a credential.
- `creationTime` is used to calculate session age; `lastAccessedTime` is used to calculate inactivity duration.
- `maxInactiveInterval` defines the idle timeout. Expiration is calculated from the last access time, not from session creation.
- Idle timeout does not replace absolute timeout. If you need to cap total session age, enforce a separate policy based on creation time.
- `getSession(false)` lets you inspect a session without creating a new one, though the current request may still be counted as an access.
- In a multi-instance environment, all instances must share the same session repository and related configuration; test against a real data store.
- Session metadata serves operational and security purposes. Do not use `lastAccessedTime` as an exact audit log for business actions.
