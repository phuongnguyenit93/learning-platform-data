# Inactivity Interval, TTL, and Reading Expired Sessions

Spring Session can store `HttpSession` in Redis so multiple instances of an application can restore user state together. Each session has a last accessed timestamp and a maximum inactivity interval. Redis uses key time-to-live (TTL) to support expiring session data. Once a session has expired, the application must treat it as nonexistent, even if physical cleanup or expiration event publishing has not finished yet.

Understanding the relationship between inactivity time, `maxInactiveInterval`, Redis TTL, and how the repository reads sessions prevents abnormal login errors, avoids creating unintended new sessions, and helps design proper monitoring and cleanup procedures.

## 1. What Is Inactivity Time?

Inactivity time (inactivity timeout) is the maximum duration a session is permitted to go without application-recorded activity. If the session is unused for that duration, Spring Session considers it expired. This differs from the absolute age of a session measured from login time.

For example, if `maxInactiveInterval` is 30 minutes:

- The user creates a session at 09:00.
- A valid request uses the session at 09:12 and the access update is saved.
- The inactivity expiration timestamp is recalculated from the most recent recorded access, so the session can remain valid until around 09:42.
- If there is no further activity, a request arriving after that deadline will not restore the old session.

This is commonly called **sliding expiration**: each valid activity can push the expiration timestamp forward. A user interacting continuously with the application can keep a session alive longer than 30 minutes from initial login.

Inactivity time is typically represented by `Session.getMaxInactiveInterval()` or the corresponding property on `HttpSession`. In Spring Session, this value is stored alongside session details and used by the repository when determining whether a session is still valid.

## 2. Configuring the Inactivity Interval

With Spring Session Redis, you can configure the default inactivity interval using an annotation:

```java
@Configuration
@EnableRedisHttpSession(maxInactiveIntervalInSeconds = 1800)
public class RedisSessionConfiguration {
}
```

The value `1800` is 1,800 seconds, or 30 minutes. When using Spring Boot, you can configure the global session timeout in application configuration if your Boot version supports the property:

```yaml
spring:
  session:
    timeout: 30m
```

Check property names and scopes against your project's Spring Boot and Spring Session versions. If using explicit Java configuration, avoid simultaneously setting a conflicting configuration without making clear which source takes precedence.

An application can also override the timeout for a specific session via the Servlet API:

```java
HttpSession session = request.getSession(true);
session.setMaxInactiveInterval(900); // 15 minutes
```

This value applies to that specific session. Be careful when modifying timeouts per request or per user: a request should not inadvertently extend a privileged session or override security policies set at the configuration layer.

## 3. How Redis TTL Relates to Session Timeout

Redis attaches a TTL to a key. When TTL reaches 0, the key is considered expired and Redis removes it via its expiration mechanism. Spring Session uses the session's timeout information to manage retention lifetimes in Redis.

Do not conflate these three concepts:

| Concept | Meaning |
|---|---|
| `maxInactiveInterval` | Maximum inactivity period of the session in the Spring Session model |
| Last accessed time | Timestamp recorded by the repository when the session was used |
| Redis TTL | Remaining time before a Redis key expires |

Conceptually, the expiration time is calculated from the last accessed time plus the maximum inactivity interval. Redis TTL is the mechanism that helps the repository enforce or support that expiration deadline. When a request that used a session is saved, Spring Session updates the access timestamp and the repository adjusts the related expiration in Redis.

Not every Redis read refreshes TTL. A manual `GET` or `HGETALL` from an admin tool is not equivalent to an HTTP request using `HttpSession` through Spring Session. Refreshing the expiration is tied to the session lifecycle and repository save operations, not arbitrary key reads.

## 4. Timeout Lifecycle Across a Request

Simplified flow when a request uses an existing session:

```mermaid
sequenceDiagram
    participant C as Client
    participant F as SessionRepositoryFilter
    participant R as Redis SessionRepository
    participant D as Redis
    participant A as Application
    C->>F: Request carrying session ID
    F->>R: findById(session ID)
    R->>D: Read session data and check expiration
    D-->>R: Valid session data
    R-->>F: Restored session
    F->>A: Provide HttpSession
    A->>A: Read or update attributes
    A-->>F: Complete request
    F->>R: Save changes and access time
    R->>D: Update data and related expiration
    D-->>R: Save succeeded
    F-->>C: Response
```

The filter bridges the Servlet API and the repository. When the application reads the session via `HttpSession`, business code does not need to update `lastAccessedTime` or TTL manually. Spring Session tracks the request lifecycle and persists state according to the repository's flush/save mode.

If a request fails before session changes are saved, the expiration extension might not happen as the developer expects. Consider flush timing, exceptions during save, and whether the response completed normally. Do not assume that merely reaching the server guarantees TTL was refreshed.

## 5. Reading an Expired Session

Per the `SessionRepository` contract, when `findById(id)` is called and the session does not exist or has expired, the repository returns `null`. In Servlet applications, if the session cannot be restored, `request.getSession(false)` returns `null`.

Example endpoint that only reads the current session:

```java
@GetMapping("/account/session")
public Map<String, Object> sessionInfo(HttpServletRequest request) {
    HttpSession session = request.getSession(false);
    if (session == null) {
        throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
    }

    return Map.of(
            "lastActivity", session.getLastAccessedTime(),
            "timeoutSeconds", session.getMaxInactiveInterval()
    );
}
```

`getSession(false)` does not create a new session when the old one has expired or does not exist. This is usually the right choice for endpoints requiring a logged-in user. The application can return `401 Unauthorized`, redirect to a login page, or return an expired-session response per the API contract.

Do not call `getSession(true)` at the beginning of every protected request. When the old ID has expired, that call creates a brand-new session lacking the previous authentication state. If the controller proceeds as if the user were logged in, the application risks mistaking an empty session for an authenticated one.

## 6. Distinguishing an Expired Session from a Missing Identifier

At the application layer, multiple situations can cause `getSession(false)` to return `null`, but their causes differ:

| Situation | Possible Cause | How to Handle |
|---|---|---|
| Client did not send a session ID | Cookie/header was cleared, blocked by domain/path/SameSite, or client never had a session | Treat as having no session |
| Client sent a nonexistent ID | Wrong ID, session deleted, or repository/namespace mismatch | Do not restore; require re-authentication if the endpoint requires login |
| Client sent an expired ID | Inactivity timeout elapsed or session was revoked | Reject the old session and clear the client identifier per protocol |
| Repository unreachable | Redis connection error, timeout, or authentication error | This is an infrastructure failure; do not assume the user logged out |
| Session deserialization failed | Stored data incompatible with current classes/serializer | Log the error and handle per deployment policy |

In particular, a Redis connection error is not equivalent to an expired session. If the repository cannot be read, the application does not know whether the session exists. Do not catch a connection error, create a new session, and continue as an unauthenticated user; doing so can mask an infrastructure outage or lose security context.

## 7. Redis Expiration May Not Align Simultaneously with Physical Cleanup

Redis can perform expiration both lazily on access and via active background cycles. As a result, the exact moment a key is physically deleted may not coincide with the instant its TTL hits 0. However, an expired key is treated by Redis as nonexistent when accessed under Redis expiration rules.

Spring Session must also ensure an expired session is never restored simply because an auxiliary record or event copy still exists. Specific keys, extra TTLs, event copies, and cleanup mechanisms depend on the implementation (`RedisSessionRepository` or `RedisIndexedSessionRepository`) and version. Never infer session validity merely from seeing a key still appear in `SCAN`.

Some Spring Session Redis implementations retain auxiliary data briefly after a session expires to support publishing `SessionExpiredEvent` with session details. That does not mean the session is still valid for authentication. Reading through the repository and checking timeouts is what governs whether the application may use a session.

Therefore, distinguish:

- **Invalidation/expiration:** The repository no longer returns the session as an active session.
- **Redis expiration:** Redis treats a key whose TTL expired as nonexistent.
- **Physical/auxiliary cleanup:** Related keys or event records are cleaned up by the implementation's mechanism.
- **Expiration event:** The application receives a notification if configuration and the repository support publishing it.

Never use the arrival of `SessionExpiredEvent` as the sole condition for rejecting requests. A session must be treated as expired by the repository even if the event arrives late or is never delivered to a listener.

## 8. Checking TTL with `redis-cli`

When investigating, Redis provides `TTL` and `PTTL`:

```bash
TTL some-session-key
PTTL some-session-key
```

Typical output meanings:

| Output | Meaning |
|---|---|
| Positive integer from `TTL` | Remaining seconds before the key expires |
| Positive integer from `PTTL` | Remaining milliseconds before the key expires |
| `-2` | Key does not exist or has expired |
| `-1` | Key exists with no expiration attached |

Actual key names depend on namespace and repository. The default namespace may start with `spring:session`, though applications may configure another namespace. For repositories using multiple keys per session, inspect the exact session/expiration keys per your version's documentation instead of assuming all keys share the same TTL.

To locate keys while inspecting a development environment, use `SCAN` with a narrow pattern scoped to the namespace:

```bash
SCAN 0 MATCH 'spring:session:*' COUNT 100
```

`SCAN` returns a cursor to continue iterating; a single call is not guaranteed to return every key. Never use `KEYS *` on production Redis with large datasets because it can block the server while scanning the entire keyspace. Never manually run `DEL` or `EXPIRE` on production session keys to patch an undiagnosed symptom.

A TTL observed via `redis-cli` is a point-in-time diagnostic reading. A concurrent request can refresh the TTL immediately afterward; auxiliary keys may have different lifetimes; latency and cleanup cycles can shift the numbers. Cross-reference with session timeout configuration, request timestamps, and repository logs.

## 9. Inactivity Timeout vs. Absolute Lifetime

Inactivity timeout allows a session to stay alive while active. For sensitive applications, relying solely on inactivity timeout may be insufficient: a user or script can continuously send requests to keep a session open indefinitely.

Absolute session lifetime caps the total duration since successful authentication, regardless of new requests. For example:

- Inactivity timeout: 20 minutes.
- Absolute lifetime: 8 hours from login.
- After 8 hours, the user must re-authenticate even if the most recent request occurred one minute ago.

Spring Session provides inactivity timeouts; absolute lifetime typically needs to be implemented by the application or Spring Security. You can store the authentication timestamp in `SecurityContext`/session or manage a `sessionVersion`/login timestamp in a trusted data store.

Illustrative example:

```java
private static final String AUTHENTICATED_AT = "authenticatedAt";
private static final Duration MAX_AUTH_AGE = Duration.ofHours(8);

boolean requiresReauthentication(HttpSession session, Instant now) {
    Object value = session.getAttribute(AUTHENTICATED_AT);
    if (!(value instanceof Instant authenticatedAt)) {
        return true;
    }

    return !now.isBefore(authenticatedAt.plus(MAX_AUTH_AGE));
}
```

The application must record `authenticatedAt` when authentication actually succeeds, and never refresh it on subsequent requests. Once exceeded, require re-authentication and terminate or renew the security state through an explicit flow. Do not merely delete one attribute and keep using the old `SecurityContext`.

## 10. Relationship to Session ID Cookies or Headers

The client retains an identifier to send back on requests. Cookie lifetime or client-side token storage is a separate policy from server-side timeout:

- Session cookies may omit `Max-Age` and persist until the browser closes its session.
- Persistent cookies carry `Max-Age` or `Expires` and may remain in the browser after Redis has already expired the session.
- Header resolvers require clients to manage session IDs themselves; clients may keep sending an old ID if they do not receive or handle expiration signals.

If a cookie/header still carries an ID while the repository no longer has the session, requests cannot restore the prior state. The application should handle this as an expired session, require re-login, and emit a signal to clear the identifier according to the active resolver. Deleting a cookie or token on the client does not replace server-side session invalidation.

Do not set a cookie TTL dramatically longer than the server session policy just to avoid asking users to log in again. A surviving cookie does not keep the server-side session alive longer; instead, a long-lived cookie leaves an old session ID on the device after the server has already expired the session.

## 11. Configuring Expiration Events in Redis

Some Spring Session Redis event features rely on Redis keyspace notifications to detect expired keys. Redis has a `notify-keyspace-events` setting; exact flag characters and requirements depend on the Redis version, deployment environment, and how Spring Session registers listeners.

Do not copy a configuration value from an online example without understanding your current configuration. Redis may be shared across multiple applications; changing notification flags can affect other listeners. Check the Spring Session Redis documentation for your exact version and your running Redis configuration.

Even when expiration events are enabled, events are not a precision clock for access-control decisions. Keyspace notifications may not fire if misconfigured, if a listener temporarily disconnects, or if Redis infrastructure does not propagate events as expected. Applications must rely on the repository to reject expired sessions; events primarily support auxiliary cleanup, metrics, and lifecycle notifications.

## 12. TTL Testing Practices

Testing should span multiple layers:

| Test Case | How to Execute | Expected Result |
|---|---|---|
| New session | Create session and verify the repository saves it | Can be restored by session ID |
| Inactivity timeout | Configure a short timeout and send no requests beyond the deadline | `findById` returns nothing; `getSession(false)` is `null` |
| Sliding expiration | Send a valid request before timeout and recheck expiration | Session lifetime is extended per repository behavior |
| Read-only Redis access does not refresh | Use a Redis tool to read keys and inspect TTL | Diagnostic reads do not count as HTTP activity refreshing the session |
| Cookie survives after session expires | Resend old cookie after timeout | Application requires re-authentication; does not restore old state |
| Repository interruption | Disconnect Redis during test | Application distinguishes infrastructure error from nonexistent session |
| Expiration events | Enable notifications in test config and wait for key expiration | Event fires per implementation capability; handler tolerates delayed events |
| Multiple instances | Create session on A, use on B, let expire, then read on B | Nodes consistently reject the expired session |
| Absolute lifetime | Send continuous requests past maximum authentication age | User must re-authenticate even though inactivity timeout has not elapsed |

Do not write tests relying on long `Thread.sleep` calls or assuming Redis deletes keys on an exact millisecond. Use short timeouts in a test profile, poll with a bounded timeout, and verify via `SessionRepository.findById`. When testing physical cleanup or events, keep those assertions separate from session validity checks.

## 13. Troubleshooting Common Issues

| Symptom | Possible Cause | How to Investigate |
|---|---|---|
| Users logged out early | Low timeout, request missing ID, request failing to save changes, or Redis TTL not updating as expected | Compare `maxInactiveInterval`, last access, request cookies/headers, and key TTL |
| Users remain logged in for a very long time | Continuous requests refreshing inactivity timeout; missing absolute lifetime | Check background polling requests and absolute authentication age policy |
| Key exists in Redis but `findById` returns `null` | Key may be an auxiliary/phantom key or session has logically expired | Identify the exact key per repository and check status via Spring Session API |
| Key gone from Redis but client still sends ID | Client has not cleared the old cookie/header | Inspect expiration responses and client logic |
| `SessionExpiredEvent` not received | Keyspace notifications or listener not configured, or repository does not support events as expected | Check Redis configuration and version documentation |
| Instances show different TTLs | Inconsistent timeout config or pointing to different stores/namespaces | Compare profiles, effective config, and repositories on each instance |
| Redis returns `-1` for a key | Key has no TTL or wrong key type is being checked | Identify session/expiration keys and implementation behavior; never set TTL manually |
| Application treats Redis error as expired session | Exception caught too broadly and converted to `null` | Separate repository errors from session-not-found results |

When investigating, record the configured session timeout, repository type, namespace, request timestamps, presence/absence of cookie/header, correlation IDs, and connection errors. Never log raw session IDs or full session attributes.

## 14. Operational Principles

- Choose inactivity timeouts based on risk and user behavior; do not apply one arbitrary number to every application type.
- Understand `maxInactiveInterval` as the session expiration policy and Redis TTL as the data-store expiration mechanism.
- Treat only activity recorded by Spring Session as renewing lifetime; manual Redis reads do not refresh HTTP session lifecycles.
- Use `getSession(false)` on endpoints requiring an existing session to avoid creating empty sessions when old IDs expire.
- Distinguish missing sessions, expired sessions, and Redis connection errors.
- Do not rely on physical cleanup or `SessionExpiredEvent` as the sole guard for access control.
- Add an absolute lifetime when sensitive workflows require capping total authentication age.
- Inspect TTLs with `TTL`/`PTTL` and bounded `SCAN`; avoid `KEYS *` or manually modifying production keys.
- Test timeouts, sliding expiration, repository reads, logout, and consistent behavior across multiple instances.

Spring Session and Redis work together to retain sessions across the configured inactivity interval. Once a session expires, the repository must refuse to restore it; Redis key cleanup and event publishing may proceed on their own schedule. Applications should read state via Spring Session, treat `null` as an invalid session, and clearly separate infrastructure failures to protect the user authentication lifecycle properly.
