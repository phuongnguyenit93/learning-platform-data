# Cookie Lifetime, Logical Session Expiration, and Store TTL

A Spring Session session has several distinct lifetimes. How long the browser keeps the cookie containing the session identifier, how long the application treats the session as valid, and how long the Redis/JDBC store retains physical data are three related but non-synonymous questions.

When operating multiple instances, all three layers must be configured and tested. Cookie expiration does not automatically delete data in Redis/JDBC; data remaining in the store does not mean the session is still valid; logical timeout may occur before the store cleans up the physical record. Understanding these differences helps avoid unexpected logouts, sessions surviving too long, and stale session data accumulation.

In `SPRING_SESSION`, Spring Session manages Servlet sessions via the `HttpSession` API and a shared repository such as Redis or JDBC. The cookie typically carries only the session ID; user state is stored server-side. This lesson focuses on cookie lifetime, logical timeout, and storage TTL, and how to coordinate them in a Spring system.

## 1. Three Lifetimes to Distinguish

| Layer | Determined By | Meaning | What Happens on Expiration |
|---|---|---|---|
| Cookie lifetime | `Max-Age` or `Expires` attribute, or a session cookie with no fixed expiry | Whether the browser keeps and sends the session ID | Browser stops sending the cookie according to its rules; server-side data is not automatically deleted |
| Logical session lifetime | `maxInactiveInterval`, last accessed timestamp, and Spring Session validation rules | Whether the application accepts the session as valid | Session is considered expired; request must re-authenticate or create a new session per application flow |
| Store TTL | Repository and expiration/cleanup mechanism of Redis, JDBC, or other store | How long physical session data remains in the store | Redis keys may be deleted by TTL; JDBC records may be cleaned up by the cleanup mechanism |

These three layers can be illustrated as follows:

```mermaid
flowchart TD
    A[Browser] -->|Cookie: session ID| B[Spring Session]
    B --> C{Session still valid by logical timeout?}
    C -->|Yes| D[Allow request flow to continue]
    C -->|No| E[Require re-authentication or create new session]
    B <--> F[(Redis or JDBC)]
    F --> G[TTL or physical cleanup]
    A --> H[Cookie expires by Max-Age / Expires]
    H --> I[Browser stops sending session ID]
```

For example: a cookie may still exist in the browser while the session has expired due to inactivity. When the next request sends the old session ID, the repository no longer returns a valid session. Conversely, a user can close the browser so the session cookie is no longer sent, while server-side session data remains until the logical timeout and storage mechanism handle it.

## 2. Browser-Side Cookie Lifetime

A session cookie typically carries an identifier, such as a cookie named `SESSION` or a name configured by the application. The browser sends that cookie on requests matching the declared domain, path, `Secure`, and `SameSite` attributes.

Cookies have two common lifetime configurations:

- **Session cookie:** has no `Max-Age` or `Expires`. The browser generally keeps the cookie for the scope of the browser session. Browser session-restore features can cause the cookie to be restored after a restart; closing the browser should not be relied upon as a guaranteed logout mechanism.
- **Persistent cookie:** has `Max-Age` in seconds or `Expires` as an expiration timestamp. The browser can retain the cookie across browser restarts until the cookie expires or is deleted.

When both `Max-Age` and `Expires` are sent, modern browsers generally prioritize `Max-Age`. `Max-Age` is a duration from when the cookie is set; `Expires` is an absolute timestamp. Both control browser cookie storage, not the session timeout inside the repository directly.

### 2.1. Configuring Cookies with Spring Session

With a cookie resolver, Spring Session uses `CookieHttpSessionIdResolver` and `DefaultCookieSerializer`. You can configure cookie name, path, lifetime, and security flags:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieHttpSessionIdResolver;
import org.springframework.session.web.http.DefaultCookieSerializer;
import org.springframework.session.web.http.HttpSessionIdResolver;

@Configuration
public class SessionCookieConfiguration {

    @Bean
    public HttpSessionIdResolver httpSessionIdResolver() {
        CookieHttpSessionIdResolver resolver =
                new CookieHttpSessionIdResolver();

        DefaultCookieSerializer serializer = new DefaultCookieSerializer();
        serializer.setCookieName("APPSESSION");
        serializer.setCookiePath("/");
        serializer.setCookieMaxAge(1800);
        serializer.setUseHttpOnlyCookie(true);
        serializer.setUseSecureCookie(true);
        serializer.setSameSite("Lax");

        resolver.setCookieSerializer(serializer);
        return resolver;
    }
}
```

The example above sets a persistent cookie with `Max-Age` of 1,800 seconds, enabling `HttpOnly`, `Secure`, and `SameSite=Lax`. `Secure=true` fits HTTPS environments; HTTP development environments need separate configuration. Check the API of your Spring Session version because some serializer options can differ across versions.

If you want a session cookie, do not set `cookieMaxAge` or leave the version's API default. If you want the browser to keep the cookie for a specific duration, set `cookieMaxAge` explicitly. Do not make a cookie last for days just to keep users logged in longer: logical timeout and authentication policy must still be enforced on the server.

### 2.2. Cookie Expiration Does Not Delete the Server Session

Suppose a cookie has `Max-Age=1800`. After 30 minutes, the browser stops sending that cookie. Redis/JDBC receives no guaranteed notification that the user closed the browser or that the cookie expired. The server-side session continues to exist until the timeout logic and storage mechanism clean it up.

Therefore:

- Do not use cookie expiration as a security session-revocation mechanism.
- On logout, the application must terminate the session on the server and delete the client-side cookie via the resolver.
- If the user deletes the cookie manually, the server-side session can still exist until it expires.
- If the cookie was copied to another client before expiring, that client can use the session ID as long as the server-side session remains valid.

## 3. Logical Session Lifetime

Logical lifetime is usually expressed via `maxInactiveInterval`: the maximum duration a session goes unaccessed before being considered expired. This is the idle timeout, or inactivity timeout.

For example, if `maxInactiveInterval` is 30 minutes and the session is validly accessed at 10:00, the session can expire after 10:30 if there is no further activity. If the user sends another request at 10:20 and the repository records the new access, the expiration deadline can be pushed to 10:50. This is a sliding timeout model.

`HttpSession` provides `getMaxInactiveInterval()` and `setMaxInactiveInterval(int seconds)`. Spring Session stores the timeout metadata in the session, and the repository uses it to determine the expiration time. The last accessed time is also updated according to the request lifecycle and how the implementation manages saving sessions.

### 3.1. Configuring Timeout for Spring Session

With Spring Session Redis, you can set the inactivity timeout via annotation:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession(maxInactiveIntervalInSeconds = 1800)
public class RedisSessionConfiguration {
}
```

With Spring Boot applications, you can also configure session duration via the Servlet configuration property appropriate for your Boot version and Spring Session integration, for example:

```properties
server.servlet.session.timeout=30m
```

There should be only one clear source of truth for the effective timeout. If using annotations, Boot properties, and custom logic simultaneously, determine which value is actually applied by checking `getMaxInactiveInterval()` in an integration test. Property names and precedence can differ across Spring Boot/Spring Session versions.

If you need a custom timeout for a single session, you can change `maxInactiveInterval` on `HttpSession`:

```java
@PostMapping("/session/short-lived")
public void createShortLivedSession(HttpServletRequest request) {
    HttpSession session = request.getSession(true);
    session.setMaxInactiveInterval(5 * 60);
    session.setAttribute("app.workflow", "temporary");
}
```

The value in the example is 5 minutes, in seconds. Only use custom timeouts when there is a specific business requirement; setting too short a timeout can cause users to lose work in progress, while too long a timeout widens the window during which a stolen session can be abused.

### 3.2. Idle Timeout Differs from Absolute Timeout

Idle timeout is extended upon valid activity. It does not cap the total existence duration of a session if the user continually sends requests.

If a security requirement dictates that a session must end after a maximum of 8 hours from login, even if the user remains active, a separate **absolute timeout** is needed. You can store the creation time or authentication time in the session, then check it on every sensitive request:

```java
public boolean isAbsoluteTimeoutReached(
        Instant authenticatedAt,
        Instant now) {
    Duration maximumLifetime = Duration.ofHours(8);
    return !now.isBefore(authenticatedAt.plus(maximumLifetime));
}
```

When absolute timeout is reached, the application must end the session or require re-authentication. Do not rely solely on `maxInactiveInterval` to enforce a total duration limit. With multiple instances, use synchronized system clocks and store the timestamp server-side; do not trust client-supplied timestamps for security decisions.

## 4. Store TTL

TTL (time to live) is how long a key or record is kept in the data store before expiring or becoming eligible for cleanup. TTL helps reclaim unneeded session data and limits accumulation of stale records.

The repository is responsible for translating the logical expiration policy into appropriate datastore operations:

- With Redis, the repository may set expiration/TTL on the session key and use auxiliary keys or expiration structures to support expiration events. Exact storage layout depends on the implementation and Spring Session version.
- With JDBC, the repository may store the expiration timestamp in a session table column. A session lookup query must filter out or reject expired records; physical deletion of old rows may be performed by a cleanup task.
- With a custom store, the implementation must ensure expired sessions are never returned as valid, even if physical data has not yet been cleaned up.

Do not infer logical expiration solely from the TTL visible on a single Redis key. Some implementations create auxiliary keys for expiration or retain secondary data during a grace period for event handling; therefore TTLs of individual keys can differ. Rely on the repository contract and documentation for the implementation in use.

### 4.1. TTL Must Track Logical Expiration Closely

If the logical session timeout is 30 minutes, the storage TTL must be sufficient for the repository to find and validate the session while it remains valid. The repository must also update the storage expiration when the session is extended. If the physical TTL is shorter than the logical timeout, data can vanish while the application still considers the session valid. If TTL is longer, expired data may still physically exist after the application has rejected the session.

A TTL longer than the logical timeout is sometimes an intentional choice to support expiration events, delayed cleanup, or operational tasks. The mandatory condition is that the repository must check logical expiration and refuse reuse of expired sessions. Physically present data must not be treated as valid access permission.

With Redis, examine how the repository refreshes TTL on each save and updates last-accessed time. With JDBC, inspect how the expiration timestamp is recorded and how the cleanup task runs. In both cases, testing behavior at the repository level matters more than checking a single config number.

## 5. Cookie Max-Age and Sliding Timeout Do Not Sync Automatically

A common design mistake is setting cookie `Max-Age=1800` and session idle timeout to 30 minutes and assuming both always slide together. The two mechanisms have different owners:

- The repository can extend the logical expiration when the session is accessed.
- The cookie is only extended if the response sends `Set-Cookie` again with a new expiration. Do not assume Spring Session re-issues the cookie on every normal request.

For example, a cookie is issued at 09:00 with `Max-Age=1800`, so the browser expects the cookie to expire at 09:30. The user continues working at 09:25; the repository may extend the logical session to 09:55. If the 09:25 response does not refresh the cookie, the browser can still stop sending the cookie at 09:30. The server-side session remains valid, but the user loses their reference to it from that browser.

There are three common design choices:

1. **Use a session cookie:** the browser keeps the cookie for the browser session; the server enforces idle timeout and absolute timeout. This is a simple choice when persistent login across browser restarts is not needed.
2. **Use a persistent cookie with a lifetime longer than the idle timeout:** the server still governs the session via logical timeout; the cookie persists long enough for the user to resume activity, without implying the session stays valid until cookie expiry.
3. **Actively refresh the cookie:** if the cookie itself must also have a sliding lifetime, the application needs a mechanism to re-send `Set-Cookie` and update Max-Age on activity, while checking impacts on caching, response commits, and Spring Session versions.

Do not use a long cookie Max-Age as a substitute for a secure "remember me" mechanism. For persistent login, design a dedicated token that can be revoked, time-bounded, and bound to a device or account according to security policy.

## 6. What Happens When the Three Lifetimes Mismatch?

| Scenario | Observable Behavior | Consequence |
|---|---|---|
| Cookie shorter than logical timeout | Browser stops sending ID while server session is still valid | Orphaned session lingers until timeout/cleanup; user may have to start a new session |
| Cookie longer than logical timeout | Browser sends old ID after session has expired | Repository rejects or fails to find session; user must re-authenticate |
| TTL shorter than logical timeout | Store deletes data while session is still within logical deadline | Session is lost prematurely; subsequent requests may be treated as a new session |
| TTL longer than logical timeout | Old data remains in store after logical expiration | Increases storage footprint; dangerous if repository fails to check expiration |
| Both cookie and timeout are long | Session ID can be sent and accepted for a long time without absolute timeout | Widens exposure window if a session ID is leaked |
| Session cookie deleted without server invalidation | Browser no longer has ID, store retains session | Unreferenced data persists until expiration |

The design goal is for logical sessions to expire per security policy, cookies to remain capable of carrying the ID during expected usage, and TTL to help the repository reclaim data without prematurely deleting a still-valid session.

## 7. Logout, Invalidation, and Cookie Deletion

Logout is both a server and client operation. When a user logs out, the application must end the session in the repository and delete the cookie carrying the session ID. Deleting the cookie in the browser without invalidating the session on the server does not revoke a copy of the cookie that someone else might have obtained earlier.

With the Servlet API, you can call `invalidate()` on the current session:

```java
@PostMapping("/logout")
public void logout(HttpServletRequest request) {
    HttpSession session = request.getSession(false);
    if (session != null) {
        session.invalidate();
    }
}
```

In applications using Spring Security, use Spring Security's logout flow to clear `SecurityContext`, invalidate the session, and run configured logout handlers. Spring Session integrates with the Servlet response so the resolver deletes the corresponding session cookie. Verify cookie name, path, and domain so the deletion cookie matches the scope of the created cookie.

Do not merely send `Max-Age=0` to the client and assume the session is revoked. Also avoid directly deleting a Redis key by guessed name inside a controller; use the session/repository API so the implementation cleans up auxiliary data and emits related events.

## 8. Expiration Events and Physical Cleanup

Spring Session can publish lifecycle events such as session creation, deletion, or expiration depending on the repository and configuration. These events are useful for logging, metrics, auxiliary data cleanup, and time-insensitive state updates.

However, expiration events are not a precision clock guaranteeing a callback runs at the exact instant of logical timeout. Redis keyspace notifications must be enabled and configured properly if the implementation relies on them; notifications can arrive late or be dropped under certain operational conditions. With JDBC, the cleanup job runs periodically, so physical records do not disappear immediately upon expiration.

Therefore:

- Check expiration when reading a session, rather than relying solely on listeners.
- Use listeners for secondary tasks that can be retried or re-executed.
- Do not finalize payments, revoke critical permissions, or execute irreversible transactions solely upon receiving a session expiration event.
- Monitor expired session counts, cleaned-up record counts, cleanup latency, and datastore connection errors.
- Ensure access to Redis/JDBC is restricted; TTL does not replace data store security.

## 9. How to Choose Lifetime Values

Exact values should be based on application sensitivity, user experience, and compliance requirements. Practical guidelines:

- Administrative or sensitive-data applications usually need a short idle timeout and a clear absolute timeout.
- Long form workflows may need enough timeout for users to finish, while important drafts should be saved separately to avoid data loss when the session expires.
- Shopping applications can keep `cartId` in the session while storing the shopping cart in a business store with its own lifecycle.
- Persistent cookies need a lifetime aligned with the "remember me" experience; do not extend server-side lifetime just to spare users from logging in again.
- Store TTL must match repository semantics; do not set independent TTLs at the Redis/JDBC layer without understanding how Spring Session updates them.

For example, a target configuration might be a 30-minute idle timeout, a session cookie (no Max-Age), and an 8-hour absolute timeout checked at the authentication layer. The Redis store is configured via Spring Session so TTL tracks the session timeout; the implementation may retain auxiliary data during a grace period by design. This is an example policy, not a mandatory default for every application.

## 10. Testing Cookie, Session, and TTL Lifetimes

Testing must verify behavior from browser/HTTP down to the repository. Important scenarios include:

| Case | How to Test | Expected Result |
|---|---|---|
| Session cookie | Create session and inspect `Set-Cookie` | No `Max-Age`/`Expires` when intentionally using a session cookie |
| Persistent cookie | Create session and inspect `Set-Cookie` | `Max-Age` or `Expires` matches configuration |
| Expired cookie | Send request without cookie | Request does not keep using old session solely because server data still exists |
| Idle timeout | Create session, wait past timeout, then resend cookie | Session is treated as expired |
| Sliding timeout | Access session before timeout, then keep checking | Logical expiration deadline is extended per repository policy |
| Absolute timeout | Send continuous requests past the absolute limit | Application still ends session or requires re-authentication |
| Redis TTL | Inspect TTL of session data and auxiliary keys per implementation | Data does not vanish while session is valid; cleanup matches policy |
| JDBC expiration | Inspect expiration timestamp and cleanup task | Expired sessions are not returned; old rows are cleaned on schedule |
| Logout | Call logout then resend old cookie | Session is rejected and cookie is deleted per resolver |
| Multiple instances | Create session on instance A, read on B, and test extension | Both use the same timeout policy and repository |

For timeout tests, use an injectable `Clock` or time-control mechanism in the business layer to avoid waiting too long in real time. However, Redis/JDBC integration tests must still verify actual TTL and cleanup because a mock clock does not control the datastore's clock.

Do not verify cookies solely by inspecting the first response. Send follow-up requests with the cookie, simulate an expired or deleted cookie, and verify repository state. When testing multiple instances, ensure both instances share the same serializer and repository configuration so results are meaningful.

## 11. Common Operational Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Users get logged out despite remaining active | Persistent cookie expired at a fixed time while idle timeout was extended | Use a session cookie, a longer-lived cookie, or controlled cookie refresh |
| Cookie is still sent but application creates a new session | Session logically expired or TTL already removed data | Check `maxInactiveInterval`, last-accessed time, and repository TTL |
| Key still exists in Redis but request is rejected | Logical timeout expired; key remains due to grace period or delayed cleanup | Check repository semantics; do not infer validity from key TTL |
| Session disappears earlier than expected | TTL configured shorter than logical timeout or not refreshed | Check how repository writes TTL on each save/access |
| Redis/JDBC accumulates stale session data | Cleanup is not running, notifications disabled, or TTL exceeds policy | Check cleanup job, keyspace notifications if needed, metrics, and datastore permissions |
| Cookie still appears after logout | Cookie path/domain mismatch or response fails to write delete header | Check `Set-Cookie` on logout and resolver configuration |
| Session lives longer than policy | Only cookie expiration configured, missing logical or absolute timeout | Configure server-side timeout and enforce on every required request |

## 12. Three-Lifetime Design Process

When deploying Spring Session, you can follow this sequence:

1. Determine the maximum inactivity duration a user is permitted to keep a session.
2. Decide whether an absolute timeout independent of idle timeout is needed.
3. Choose a session cookie or persistent cookie based on user experience and security policy.
4. If using a persistent cookie, check whether Max-Age needs refreshing on activity; do not assume the cookie slides automatically with the session.
5. Configure `maxInactiveInterval` in Spring Session and verify the effective value on an actual session.
6. Let the repository manage TTL or expiration timestamps in the datastore; do not set conflicting TTLs manually.
7. Design logout to invalidate server-side and delete the cookie with matching scope.
8. Test expiration, extension, cleanup, logout, and multi-instance access.

The cookie determines whether the browser sends the session ID; the logical timeout determines whether the server accepts the session; TTL determines how long physical data stays in the store. When all three layers are configured under one coherent policy, Spring Session can maintain stable sessions across multiple instances while capping session usage duration and reclaiming old data properly.
