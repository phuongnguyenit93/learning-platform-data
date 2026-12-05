# Distinguishing Idle Timeout from Absolute Lifetime Limits

In Spring Session, a session can be stored in Redis or JDBC so multiple instances of an application can share it. Storing sessions in a shared data store solves state sharing, but the application still must decide how long a session is allowed to exist. Two common time policies are **idle timeout** and **absolute timeout**.

Idle timeout limits the duration a session has no recorded requests. Absolute timeout limits the total age of the session or the time since the user authenticated, even if the user remains continuously active. These two policies address different risks and are often applied together.

## 1. What Is Idle Timeout?

Idle timeout, also called inactivity timeout, is the maximum duration a session is allowed to remain inactive. When a valid request associated with the session arrives, the last accessed timestamp is updated and the waiting interval is reset.

Suppose an application sets an idle timeout of 30 minutes:

- A user sends a request at 09:00. The session can expire if no follow-up request arrives before 09:30.
- The user sends the next request at 09:20. The last accessed timestamp is refreshed; the next inactivity deadline is calculated from this access.
- If the next request arrives at 09:55, the session has exceeded the 30-minute inactivity period and is no longer valid.

Conceptually:

```text
idleDuration = now - lastAccessedTime
idleExpired  = idleDuration >= idleTimeout
```

`lastAccessedTime` is the most recent time the system recorded a request associated with the session. It is not necessarily the time the user clicked a mouse or pressed a key. An AJAX request, polling call, or heartbeat carrying the session cookie can keep the session active even when the user is not interacting directly.

In the Servlet API, `HttpSession.getMaxInactiveInterval()` returns the maximum inactivity seconds; `setMaxInactiveInterval(int)` changes this value for the session. Spring Session provides a corresponding API on `Session` using `Duration`. A non-positive value in the Servlet API indicates no inactivity timeout is applied; avoid accidentally configuring `0` when intending a session to expire quickly.

## 2. What Is Absolute Timeout?

Absolute timeout is the maximum lifetime limit of a session. Once this limit is reached, the session must expire even if the user sent a request just a few seconds ago.

For example, an application sets an absolute timeout of eight hours from login. A user may send requests regularly and never hit the 30-minute idle timeout, yet after eight hours they must still re-authenticate.

If using the successful authentication time as the baseline, it can be expressed as:

```text
sessionAge       = now - authenticatedAt
absoluteExpired  = sessionAge >= absoluteTimeout
```

In some policies, absolute timeout is measured from the session's `creationTime`. In others, it is measured from when the user successfully authenticated. These two timestamps are not necessarily the same: an application might create an anonymous session before login, or change the session ID as part of session fixation protection. If the requirement is "eight hours from login", store a separate authentication timestamp such as `authenticatedAt`, rather than assuming `creationTime` is always the login time.

Absolute timeout prevents extending a session indefinitely merely by sending periodic requests. It is especially useful for high-privilege accounts, financial systems, admin consoles, and environments with periodic re-authentication requirements.

## 3. Comparing the Two Policies

| Criterion | Idle Timeout | Absolute Timeout |
|---|---|---|
| Starting baseline | Last recorded access | Session creation time or successful authentication time per policy |
| Expiration condition | No requests within an interval | Total session age reaches the limit |
| Does a new request refresh the deadline? | Yes, if the request is associated with the session | No |
| Purpose | Reclaim abandoned or unused sessions | Limit how long a session can be continuously used |
| Example | 30 minutes of inactivity | Maximum 8 hours after login |

The two policies complement each other. Idle timeout reduces the window during which an abandoned session can be hijacked; absolute timeout limits the lifetime of a session credential even while it remains active.

## 4. Combining Idle Timeout and Absolute Timeout

When both policies are enabled, the session must become invalid as soon as either limit is exceeded:

```text
expired = idleExpired OR absoluteExpired
```

Configuration example:

- Idle timeout: 30 minutes.
- Absolute timeout: 8 hours from authentication.
- User authenticates at 08:00.
- If no request is sent after 08:10, the session expires due to inactivity around 08:40.
- If the user remains continuously active, the session must still expire due to absolute timeout at 16:00.

The effective expiration time can be described as the earlier of the two deadlines:

```text
idleDeadline      = lastAccessedTime + idleTimeout
absoluteDeadline  = authenticatedAt + absoluteTimeout
effectiveDeadline = min(idleDeadline, absoluteDeadline)
```

This is the policy model. The time physical data is removed from Redis or JDBC may differ from the time the application rejects the session. What matters is that every protected request checks the active policy before allowing processing to continue.

## 5. Configuring Idle Timeout in Spring Session

With Spring Boot and Spring Session, you can set the default timeout in application configuration. Example with Redis:

```yaml
spring:
  session:
    timeout: 30m
    redis:
      namespace: storefront:sessions
```

The default timeout applies to sessions managed by the corresponding Spring Session configuration. The namespace separates data between applications or environments sharing Redis. Check your application's actual configuration and Spring Boot/Spring Session version, as auto-configuration mechanisms and supported properties can vary across versions.

You can set an idle timeout for a specific session using the Servlet API:

```java
import jakarta.servlet.http.HttpSession;

void configureIdleTimeout(HttpSession session) {
    session.setMaxInactiveInterval(30 * 60); // 30 minutes, in seconds
}
```

Or using the Spring Session API directly:

```java
import java.time.Duration;
import org.springframework.session.Session;

void configureIdleTimeout(Session session) {
    session.setMaxInactiveInterval(Duration.ofMinutes(30));
}
```

When a subsequent request uses the session, `lastAccessedTime` is updated as part of the request lifecycle and the repository saves/adjusts expiration according to the backend. With Redis, TTL helps automatically evict expired data; with JDBC, Spring Session manages the expiry timestamp and repository cleanup mechanism. Do not manually edit Redis keys or SQL expiry columns to change timeouts, as doing so can desynchronize metadata and session management flows.

## 6. Designing Absolute Timeout

`maxInactiveInterval` only represents idle timeout. It does not automatically cap the absolute lifetime of a session with continuous requests. Therefore, the application needs to store an absolute baseline and check it during protected request flows.

### 6.1. Storing the Successful Authentication Timestamp

After successful authentication, store a timestamp in the session. The example below shows an operation that can be called from your application's authentication success handler:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import java.time.Instant;

final class AuthenticationSessionMetadata {

    static final String AUTHENTICATED_AT = "security.authenticatedAt";

    void markAuthenticated(HttpServletRequest request) {
        HttpSession session = request.getSession(true);
        session.setAttribute(AUTHENTICATED_AT, Instant.now().toEpochMilli());
        session.setMaxInactiveInterval(30 * 60);
    }
}
```

Call this operation after successful login and after Spring Security applies its session fixation protection strategy. This ensures the authentication timestamp is attached to the session that continues to be used. When an application uses a stateless authentication mechanism, do not create a session just to store this timestamp.

If the policy is measured from when the session was created, you can use `HttpSession.getCreationTime()` instead of a separate attribute. However, define clear behavior for when an anonymous session is created before login, when the session ID changes, or when a session is migrated. A dedicated authentication timestamp usually expresses "maximum N hours after login" more accurately.

### 6.2. Checking Absolute Timeout on Requests

A filter can check the authentication timestamp before the request reaches protected resources. The example below assumes the filter runs after `SessionRepositoryFilter` and after loading `SecurityContext`, but before request authorization:

```java
import java.io.IOException;
import java.time.Duration;
import java.time.Instant;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.filter.OncePerRequestFilter;

public class AbsoluteSessionTimeoutFilter extends OncePerRequestFilter {

    private static final String AUTHENTICATED_AT =
            "security.authenticatedAt";

    private final Duration absoluteTimeout = Duration.ofHours(8);

    @Override
    protected void doFilterInternal(HttpServletRequest request,
            HttpServletResponse response, FilterChain filterChain)
            throws ServletException, IOException {

        HttpSession session = request.getSession(false);
        Authentication authentication =
                SecurityContextHolder.getContext().getAuthentication();

        boolean authenticated = authentication != null
                && authentication.isAuthenticated()
                && !(authentication instanceof AnonymousAuthenticationToken);

        if (authenticated && session != null) {
            Object value = session.getAttribute(AUTHENTICATED_AT);

            // Authenticated session missing timestamp: require re-login.
            if (!(value instanceof Long)) {
                expireSession(session, response);
                return;
            }

            Instant authenticatedAt = Instant.ofEpochMilli((Long) value);
            Instant absoluteDeadline = authenticatedAt.plus(absoluteTimeout);

            if (!Instant.now().isBefore(absoluteDeadline)) {
                expireSession(session, response);
                return;
            }
        }

        filterChain.doFilter(request, response);
    }

    private void expireSession(HttpSession session,
            HttpServletResponse response) throws IOException {
        SecurityContextHolder.clearContext();
        session.invalidate();
        response.sendError(HttpServletResponse.SC_UNAUTHORIZED,
                "Session expired; authenticate again");
    }
}
```

This is an illustrative example for Servlet and Spring Security; in a real application, move the timeout into environment-configurable settings, handle redirects or JSON responses depending on the client type, and register the filter at the proper position in the security filter chain. With modern Spring Security, you can add the filter before `AuthorizationFilter` to ensure `SecurityContext` is loaded and checked before making authorization decisions. The filter must run after `SessionRepositoryFilter` so `getSession(false)` reads the shared session properly.

The policy for missing timestamps must be clearly defined. The example above rejects authenticated sessions lacking an `authenticatedAt` timestamp to prevent older sessions from bypassing the absolute timeout. When deploying this for the first time on a system with active sessions, have a transition plan: either require users to log in again or assign a timestamp using an approved migration rule. Do not automatically treat every session missing the timestamp as brand new if that defeats the absolute lifetime policy.

When absolute timeout triggers, `invalidate()` makes the session invalid and Spring Session deletes the session via the repository as part of the filter lifecycle. The session cookie should also be expired so the browser stops sending the old ID. For APIs, return `401 Unauthorized`; for web applications, redirect to the login page according to your security design.

## 7. Choosing the Right Baseline Timestamp for the Policy

Not every application defines session age from the same starting point. Document the policy clearly before implementing:

| Baseline Timestamp | How to Obtain | Best Fit When |
|---|---|---|
| Session creation | `HttpSession.getCreationTime()` or `Session.getCreationTime()` | Limiting total age of the session since the repository created it |
| Successful authentication | Session attribute `authenticatedAt` written in the authentication success flow | Limiting a user's login duration |
| Start of a sensitive operation | Dedicated business-flow timestamp | Limiting the duration of a specific approval step or transaction |

For example, a user opens the home page at 08:00 and receives an anonymous session. They log in at 08:15. If the absolute timeout is eight hours after login, the deadline must be 16:15, not 16:00. Storing `authenticatedAt` expresses that requirement accurately.

If a user logs in again or performs step-up authentication, whether to reset the absolute deadline must follow security policy. A token refresh, an AJAX request, or a session read operation should not automatically extend the absolute timeout. If re-authentication is meant to create a fresh session, run it through the authentication flow and intentionally record a new baseline.

## 8. Session ID Rotation and Re-Authentication

Spring Security can change the session ID after login to reduce session fixation risk. Changing the ID must not be treated as the user having re-authenticated and receiving a whole new absolute lifetime. If the policy is measured from the initial authentication time, preserve `authenticatedAt` across ID rotation.

When a user completes a full re-authentication, the application may reset `authenticatedAt` if policy allows. When merely refreshing cookies, extending idle timeout, or sending heartbeats, do not reset this timestamp. This keeps the two timers distinct in meaning.

For "remember me" or auto-login mechanisms, decide whether the new session counts as a fresh authentication or merely a session restored from a long-lived credential. Session absolute timeout does not automatically cap the lifetime of a remember-me token or refresh token; those credentials require their own expiration and revocation policies.

## 9. Impact of Redis, JDBC, and Multiple Instances

With Spring Session, `lastAccessedTime`, `maxInactiveInterval`, and session attributes are stored through the shared repository. Redis can use TTL to automatically clean up expired data; JDBC stores metadata and expiration timestamps so the repository can identify invalid sessions and clean up records via its corresponding mechanism.

Absolute timeout is usually checked at the application layer based on the timestamp stored in the session. Therefore:

- All instances must use the same repository, Redis namespace or JDBC schema, and identical attribute serialization.
- All instances must enforce the same absolute timeout policy; do not let nodes have differing values.
- System clocks must be synchronized. If instances A and B have clock skew, a request might be accepted on one node and rejected on another.
- Rejecting a session at the absolute deadline does not mean the Redis key or JDBC row necessarily disappears at that exact instant. Data may be cleaned up when the inactivity TTL expires or when the cleanup mechanism runs.
- Every request must validate the session on the server side. Do not rely on a cookie still existing in the browser to conclude the session is still permitted.

If operational requirements demand physical deletion immediately at the absolute deadline even without new requests, add a controlled cleanup mechanism or design an appropriate backend TTL. Do not directly alter Spring Session's internal keys or rows to simulate that policy; use repository APIs or a supported storage mechanism.

## 10. Situations That Easily Cause Confusion

### Background Requests Keep the Session Alive

An application might send a heartbeat every five minutes to maintain a connection or refresh data. If the heartbeat carries the session cookie, it can refresh the idle timeout. Operators see a user who is "idle" yet the session remains valid. Evaluate whether the heartbeat genuinely needs to extend the login session or should use an endpoint that neither creates nor refreshes the session.

### Idle Timeout Longer Than Absolute Timeout

If idle timeout is 12 hours while absolute timeout is 8 hours, absolute timeout must win. If only `maxInactiveInterval` is configured, the session can keep living past the absolute cap as long as requests continue arriving. Enforce the absolute deadline at the application layer.

### Absolute Timeout Gets Reset on Every Request

If code updates `authenticatedAt = now` on every request, the absolute timeout policy turns into a second idle timeout. Only set this timestamp on successful authentication or an explicitly permitted re-authentication event.

### Session Is Deleted While Tokens Still Work

Deleting `HttpSession` does not automatically revoke issued JWTs or stateless access tokens. If the system uses multiple credential types, enforce appropriate expiration, revocation, or token introspection for each type.

### Physical Expiration Differs from Logical Expiration

A repository may retain expired data briefly before cleanup. That does not mean the application may accept the session. Access decisions must rely on expiration state and policy, not on whether a key/row is still visible in the data store.

## 11. Testing Both Timeouts

Tests must verify both timers independently. Key scenarios include:

1. **Idle timeout:** create a session with a short timeout, send no requests for longer than the threshold, then verify the session is no longer accepted.
2. **Idle refresh:** send a request before the idle timeout threshold is reached, verify the session remains valid and the last access timestamp updates.
3. **Absolute timeout:** set `authenticatedAt` further back than the absolute timeout while sending a recent request; verify the filter still rejects the session.
4. **Steady requests:** send frequent requests to prevent idle timeout from expiring, then verify absolute timeout still terminates the session.
5. **Session missing authentication timestamp:** verify the migration or rejection policy is applied consistently.
6. **Session ID rotation:** log in through Spring Security, verify the session ID can change while `authenticatedAt` is preserved.
7. **Re-authentication:** verify the timestamp is reset only when the re-authentication flow is permitted by policy.
8. **Multiple instances:** create a session on instance A, send requests via instance B, and verify both idle and absolute timeouts are enforced identically.
9. **Other credentials:** if JWTs or remember-me tokens exist, test their expiration separately rather than assuming session timeout revokes them.

For reliable time-based tests, inject a `Clock` into the absolute timeout checker instead of calling `Instant.now()` directly everywhere. Tests can use a fixed or controllable clock to advance time without waiting via `Thread.sleep()`. With Redis/JDBC, write integration tests to verify TTL, attribute persistence, and actual repository behavior.

Example using `Clock`:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

final class AbsoluteDeadlinePolicy {
    private final Clock clock;
    private final Duration maximumAge;

    AbsoluteDeadlinePolicy(Clock clock, Duration maximumAge) {
        this.clock = clock;
        this.maximumAge = maximumAge;
    }

    boolean isExpired(Instant authenticatedAt) {
        Instant deadline = authenticatedAt.plus(maximumAge);
        return !clock.instant().isBefore(deadline);
    }
}
```

In production, inject `Clock.systemUTC()`. In tests, use a fixed clock or a controllable fake clock to test exact moments before, at, and after the deadline.

## 12. Implementation Principles

- Use idle timeout to end abandoned sessions; configure it via `maxInactiveInterval` or the Spring Session default timeout.
- Use absolute timeout to cap total session age, even when requests continually refresh last access.
- Combine both policies by expiring the session when either deadline is exceeded.
- If the limit is measured from login, store `authenticatedAt` after successful authentication; do not assume `creationTime` is always login time.
- Do not reset `authenticatedAt` during regular requests, polling, or heartbeats.
- Enforce absolute timeout in a filter or security component that runs on every protected request, after the session and security context are loaded.
- Use `invalidate()` to terminate a session through Spring Session; let the repository manage deletion and the cookie resolver handle the session ID.
- Synchronize configuration and clocks across instances; test with real Redis/JDBC.
- Manage expiration and revocation of JWTs, remember-me tokens, or stateless credentials with separate policies.
