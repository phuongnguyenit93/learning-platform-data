# Inactive interval, session renewal, and absolute login lifetime

Spring Session manages session expiration based on an inactive interval: as the user continues sending requests that use the session, the last accessed time is updated and the expiration window can slide forward. This is convenient for user experience, but a continuously active session can remain alive for a very long time. For sensitive applications, you must distinguish **idle timeout** (expiration due to inactivity) from **absolute login lifetime** (capping the total time since the last authentication).

Three clocks are commonly confused: server-side session timeout, browser cookie lifetime, and Remember-Me credential validity. They can be configured independently. An expired session does not mean the Remember-Me cookie has expired; a cookie still existing does not mean the session in Redis/JDBC still exists. A secure design must explicitly define the policy for each lifetime and how they interact when the user is active, logs out, or re-authenticates.

## 1. Three lifetime concepts

| Concept | Measured from | Renewed when? | Where controlled |
|---|---|---|---|
| Idle timeout | Most recent session access | When a subsequent request uses the session | Spring Session repository / session configuration |
| Absolute login lifetime | Most recent successful authentication time | Not renewed by regular activity; only reset after re-authentication per policy | Application security logic or time-bounded tokens |
| Cookie/Remember-Me lifetime | When the cookie is issued or updated | Depends on cookie issuance and Remember-Me type | Cookie resolver and Spring Security Remember-Me |

Idle timeout answers: "How long has the user been inactive on this session?" Absolute lifetime answers: "How long has it been since identity was last authenticated?" Cookie lifetime answers: "How long does the browser continue storing and sending this credential?" Because these are three different questions, a single timeout property cannot solve all three.

## 2. Idle timeout in Spring Session

Idle timeout is the maximum duration a session is allowed to remain inactive. In the Servlet API, `HttpSession.setMaxInactiveInterval(int seconds)` sets this duration in seconds. With Spring Session, the session abstraction stores the inactive interval and the repository uses access metadata to determine when the session expires.

Example setting a 30-minute timeout for the current session:

```java
import jakarta.servlet.http.HttpSession;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class SessionPreferenceController {

    @PostMapping("/session/timeout")
    String configureTimeout(HttpSession session) {
        session.setMaxInactiveInterval(30 * 60);
        return "Idle timeout has been set to 30 minutes";
    }
}
```

With the Spring Session API, you can also work via `Session` and `Duration` depending on implementation/version. If you only need a global timeout for the application, configure it at the application level instead of resetting it in individual controllers.

### Global timeout configuration

With Spring Boot and Spring Session, you can configure session lifetime using the `spring.session.timeout` property:

```yaml
spring:
  session:
    timeout: 30m
```

In traditional Servlet Java configuration, Redis or JDBC annotations also provide a timeout attribute, for example:

```java
@Configuration
@EnableRedisHttpSession(maxInactiveIntervalInSeconds = 1800)
class RedisSessionConfiguration {
}
```

Or:

```java
@Configuration
@EnableJdbcHttpSession(maxInactiveIntervalInSeconds = 1800)
class JdbcSessionConfiguration {
}
```

Property names and how auto-configuration applies timeouts depend on the Spring Boot/Spring Session version. Check the configuration metadata for your exact project version before deploying.

## 3. Sliding idle window with activity

Suppose the idle timeout is 30 minutes. If a user accesses the session at 09:00, the session can expire if no eligible access occurs within 30 minutes. If the user sends another request using the session at 09:20, the last accessed time is updated and a new idle window begins from that access.

```mermaid
flowchart LR
    A[09:00: request uses session] --> B[30-minute idle window]
    B --> C[09:20: subsequent request]
    C --> D[Last access updated]
    D --> E[New idle window until ~09:50]
```

This is **sliding expiration**. Users who remain steadily active can keep a session alive much longer than the initial timeout. That suits shopping carts or long forms, but is insufficient to enforce a maximum login cap in a financial or administrative system.

Whether last access is updated depends on whether the request uses the session and how the repository integrates with the request lifecycle. A static request that never touches the session does not necessarily have the same effect as a request using `HttpSession`. When measuring timeouts, test through your application's actual filters and repository.

## 4. How Redis and JDBC enforce idle expiration

Spring Session exposes the same timeout semantics at the API level, but data stores enforce and clean up data differently.

| Data store | How timeout is represented | How data is cleaned up |
|---|---|---|
| Redis | Repository updates expiration/TTL for session data and related structures | Redis expiration combined with Spring Session cleanup/index mechanisms |
| JDBC | Stores `LAST_ACCESS_TIME`, `MAX_INACTIVE_INTERVAL`, `EXPIRY_TIME` in session tables | Repository and cleanup job delete expired rows per configured schedule |

Redis TTL can evict keys upon expiration; actual deletion timing and notifications may lag behind the moment TTL hits 0. With JDBC, expired rows may remain in the table until the cleanup job runs, though the repository must still treat expired sessions as invalid when looked up by ID.

Do not treat the physical presence of a row in the database as proof that a session is still permitted for use. Validity decisions must rely on timeout and repository logic, not merely seeing a key or row in an admin tool.

## 5. Why idle timeout alone is not enough

A user can leave a tab open and send periodic requests. If every request refreshes last access, the idle timeout is continuously extended. For example, a 30-minute timeout does not guarantee the user must re-authenticate after 30 minutes; it only expires when the session goes unused for 30 minutes.

For sensitive capabilities, an absolute limit is usually also required:

- Force re-authentication after a fixed duration from login, even if the user remains active.
- Cap how long an administrative session can exist.
- Require strong re-authentication before money transfers, password changes, or security setting updates.
- Bound the validity period of a Remember-Me credential.

Idle timeout and absolute lifetime should be enforced together. The effective expiration time can be modeled as:

\[
T_{expire} = \min(T_{lastAccess} + T_{idle},\ T_{authenticatedAt} + T_{absolute})
\]

Where `T_idle` is the maximum inactive interval and `T_absolute` is the maximum login lifetime. Active requests may update `T_lastAccess`, but must not automatically update `T_authenticatedAt`.

## 6. Absolute login lifetime does not come automatically from idle timeout

Spring Session provides inactivity timeout via `maxInactiveInterval`. This property is not an absolute lifetime counter for authentication. To limit total login duration, the application must store the initial authentication timestamp and check it on protected requests, or use credentials with an absolute lifetime managed by the authentication system.

An illustrative session attribute commonly used is `AUTHENTICATED_AT`:

```java
private static final String AUTHENTICATED_AT = "security.authenticatedAt";
```

This value must be set after successful authentication and remain unchanged throughout the session. Do not update it on every request, as that would turn absolute lifetime into a second idle timeout.

### Recording the authentication timestamp at login

Example helper called from an authentication success handler after Spring Security completes its session authentication strategy:

```java
import java.time.Clock;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;

class AuthenticationTimeRecorder {
    static final String AUTHENTICATED_AT = "security.authenticatedAt";

    private final Clock clock;

    AuthenticationTimeRecorder(Clock clock) {
        this.clock = clock;
    }

    void recordSuccessfulAuthentication(HttpServletRequest request) {
        HttpSession session = request.getSession(true);
        session.setAttribute(AUTHENTICATED_AT, clock.instant());
    }
}
```

In a real application, call this helper from a success handler or equivalent component after authentication succeeds. If the application supports multiple login mechanisms, all of them must record the timestamp under the same policy. For pre-login sessions, ensure the timestamp is recorded after session fixation protection runs so it is bound to the authenticated session.

## 7. Checking absolute lifetime on every request

A filter can check the timestamp before Spring Security loads `SecurityContext` from the session. The filter must run after `springSessionRepositoryFilter` so the request is already wrapped by Spring Session, yet before the component that loads `SecurityContext`. In `SecurityFilterChain`, you can place a custom filter before `SecurityContextHolderFilter`.

Abbreviated example:

```java
import java.io.IOException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import org.springframework.web.filter.OncePerRequestFilter;

class AbsoluteLoginLifetimeFilter extends OncePerRequestFilter {
    private static final String AUTHENTICATED_AT =
            AuthenticationTimeRecorder.AUTHENTICATED_AT;

    private final Clock clock;
    private final Duration maximumLifetime;

    AbsoluteLoginLifetimeFilter(Clock clock, Duration maximumLifetime) {
        this.clock = clock;
        this.maximumLifetime = maximumLifetime;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        HttpSession session = request.getSession(false);
        if (session != null) {
            Object value = session.getAttribute(AUTHENTICATED_AT);
            if (value instanceof Instant authenticatedAt
                    && !clock.instant().isBefore(
                            authenticatedAt.plus(maximumLifetime))) {
                session.invalidate();
            }
        }

        chain.doFilter(request, response);
    }
}
```

This is an illustrative skeleton and must be completed according to your application's policy. For instance, it only invalidates when finding a timestamp of type `Instant`; a production system must explicitly decide how to handle an authenticated session missing the timestamp. Under a strict policy, reject sessions missing the timestamp or force re-authentication rather than treating them as unbounded. Never auto-assign `authenticatedAt = now` on every request.

When a session is invalidated before `SecurityContextHolderFilter` runs, `SecurityContext` is not restored from the old session. The application must also ensure the response expires the cookie per the active resolver and the next request requires re-authentication. With multiple filter chains, verify the filter applies to all relevant stateful chains.

## 8. Re-authentication and absolute renewal

Absolute lifetime is typically reset when the user performs full re-authentication per policy, not on ordinary requests. Examples:

- Logging in again with password and MFA.
- Completing step-up authentication for high-risk actions.
- Being re-authenticated by an identity provider with appropriate freshness requirements.

Not every successful authentication should reset the same clock. An application may maintain two timestamps: session login time and most recent strong authentication time. Sensitive operations may require `recentAuthenticationAt` within 5 minutes, while absolute login lifetime may be 8 hours.

If the application supports impersonation or role switching, determine whether that counts as a new authentication or merely a context switch. Do not reset absolute lifetime simply because the user navigates screens or switches tenants.

## 9. Remember-Me cookies have their own expiration

Spring Security Remember-Me allows users to be re-authenticated from a cookie after the current session is lost or expired. Therefore, a 30-minute session timeout does not guarantee the user must re-enter their password after 30 minutes: if the Remember-Me cookie is still valid, Spring Security can authenticate the user and create a new session.

Remember-Me has its own expiration, typically configured via `tokenValiditySeconds` in `rememberMe(...)`. Example:

```java
http.rememberMe(remember -> remember
        .key(rememberMeKey)
        .tokenValiditySeconds(14 * 24 * 60 * 60));
```

This example configures a 14-day lifetime; the key must be managed as a secret and never hard-coded in source code. Token-based and persistent-token mechanisms differ in details, but the Remember-Me cookie is not the session cookie and its lifetime does not automatically synchronize with `maxInactiveInterval`.

If the requirement is "the user must re-enter credentials after at most 8 hours," setting a 30-minute idle timeout and 14-day Remember-Me is insufficient. Remember-Me can re-authenticate and create a new session. You must cap the lifetime of the Remember-Me credential or retain the original authentication timestamp checked across session restorations.

## 10. Preventing Remember-Me from extending login lifetime indefinitely

If every automatic re-authentication via the Remember-Me cookie creates a new session and the application sets `authenticatedAt = now`, users could extend their logged-in state indefinitely by returning before the cookie expires. To bound total lifetime, choose one of these policies:

- Set the Remember-Me cookie's absolute expiration shorter than or equal to the desired login limit.
- Preserve the original authentication timestamp in the persistent token or server-side store and do not reset it on auto-login.
- Require password/MFA again after an absolute duration.
- Disable Remember-Me for areas requiring frequent fresh authentication.

With persistent remember-me tokens, token rotation and reuse detection help reduce token theft risk, but total lifetime must still be bounded. Consider policy when tokens rotate: absolute expiration can remain anchored to initial issuance, while token idle time can update with activity.

## 11. Session cookies and server-side expiration

The session cookie usually carries the session ID. It can be a browser-session cookie or a cookie with `Max-Age`/`Expires`. That is a client-side storage lifetime; it does not determine whether the session remains valid in the repository.

| Scenario | Outcome |
|---|---|
| Cookie still valid while Redis session TTL expired | Client sends old ID; repository finds no valid session |
| Session still in Redis while cookie was deleted | Browser does not send ID; session may go unaccessed until cleanup |
| Session cookie cleared on browser close | Does not guarantee the server session is deleted immediately |
| Remember-Me cookie still valid after session expires | Spring Security can auto-reauthenticate and create a new session |
| Absolute lifetime expired while cookie remains valid | Server filter/policy must reject the old session or credential |

With Spring Session, cookies are issued by `HttpSessionIdResolver` or the corresponding WebFlux resolver. Cookies need appropriate `Secure`, `HttpOnly`, `SameSite`, `Path`, and `Domain`. Do not set cookie `Max-Age` longer than policy without understanding that the server may still reject the session before the cookie expires.

## 12. Logout must terminate both the session and Remember-Me credentials

Logout in a stateful Spring Security application typically needs to:

1. Invalidate `HttpSession`/Spring Session repository entry.
2. Clear `SecurityContext` from the current request.
3. Expire the session cookie on the client.
4. Delete the Remember-Me cookie and, for persistent-token services, invalidate the server-side token per supported mechanism.
5. Handle the CSRF token and redirect/response according to application policy.

When using Spring Security's logout DSL with Remember-Me configured, the logout infrastructure can register handlers to clear Remember-Me tokens. You can specify additional cookies to delete:

```java
http.logout(logout -> logout
        .logoutUrl("/logout")
        .invalidateHttpSession(true)
        .clearAuthentication(true)
        .deleteCookies("APPSESSION", "remember-me"));
```

The session cookie name must match the actual resolver. With Spring Session, the session cookie may not carry the container's default name. If building a custom logout endpoint, invoke `WebSession.invalidate()` in WebFlux or invalidate the Servlet session, and clear Remember-Me credentials via the appropriate service.

Do not delete only the browser cookie while leaving the server-side token intact when using persistent remember-me tokens. Conversely, deleting the server-side token while leaving the old cookie around can trigger repeated failed requests until the cookie is cleared; handle both sides.

## 13. Choosing timeouts based on sensitivity

No single timeout number fits every system. Balance user experience, unattended device risk, data sensitivity, and re-authentication feasibility.

| Area | Reference idle timeout | Reference absolute lifetime | Notes |
|---|---:|---:|---|
| Low-sensitivity content portal | 30–60 minutes | Per product policy | Can prioritize convenience |
| Internal business application | 15–30 minutes | One shift or org limit | Requires logout when stepping away |
| Admin console | 5–15 minutes | 1–4 hours | Should require MFA/re-auth for sensitive actions |
| Critical financial operations | Short per flow | Re-auth freshness of a few minutes | Re-authenticate immediately before transaction |

These numbers are starting examples for analysis, not mandatory standards. Final policies should be based on data classification, regulatory requirements, threat models, and organizational security guidelines.

## 14. Testing idle timeout and absolute lifetime

Tests must prove that the two clocks operate independently:

1. Create a session with a short idle timeout in the test environment.
2. Send a request using the session before the idle timeout elapses and verify the session remains valid.
3. Send no requests for longer than the idle timeout; verify the repository no longer accepts the session.
4. Create a new session, record `authenticatedAt`, and send periodic requests to refresh the idle timeout.
5. Continue activity past the absolute lifetime; verify the filter still invalidates or forces re-authentication.
6. Verify a request after absolute lifetime expires cannot restore `SecurityContext` from the old session.
7. Test whether a still-valid Remember-Me cookie creates a new session and whether the absolute policy prevents infinite extension.
8. Log out and verify the session is deleted, both session and Remember-Me cookies are expired, and persistent tokens are revoked if used.
9. Verify multiple instances sharing the repository make identical timeout decisions.
10. Test legacy sessions missing `authenticatedAt` when deploying a version enforcing absolute lifetime.

Use an injectable `Clock` in tests to control time rather than waiting many real minutes. For repository integration, use dedicated Redis/JDBC tests. Verify both response cookies and repository state; checking only one misses client/server discrepancies.

## 15. Common issues

| Symptom | Possible cause | Resolution |
|---|---|---|
| User stays active all day without being logged out | Only sliding idle timeout is configured | Add absolute login lifetime |
| Session expires but user still auto-logs back in | Remember-Me cookie remains valid | Cap Remember-Me lifetime and original authentication limit |
| Cookie remains but session does not exist | Server TTL is shorter than cookie lifetime | Treat old ID as expired session; align experience |
| Session row remains in JDBC after timeout | Cleanup runs periodically, not physically deleted yet | Verify repository rejects expired sessions; monitor cleanup |
| Some sessions bypass absolute timeout | Missing timestamp or filter not active on all chains | Define handling for missing timestamps and verify filter chains |
| Absolute lifetime resets on every request | Timestamp is written in a filter or interceptor | Write only upon fresh successful authentication |
| Logout still allows auto-login | Remember-Me cookie/token not deleted or revoked | Combine logout handlers for session and Remember-Me |
| One instance logs out while another still accepts the session | Repository not shared or data cached locally | Use a shared store and test multiple instances |

## 16. Design principles

- Use idle timeout to bound inactivity, not as the maximum login lifetime.
- Set `maxInactiveInterval` according to application sensitivity and user experience.
- Use an immutable `authenticatedAt` per login to enforce absolute lifetime.
- Reset absolute lifetime only after policy-compliant re-authentication; never reset on ordinary requests.
- Distinguish server session lifetime, session cookie lifetime, and Remember-Me credential lifetime.
- If Remember-Me can create new sessions, prevent it from bypassing the absolute login lifetime cap.
- Place the absolute lifetime check filter after the Spring Session filter and before `SecurityContext` is loaded.
- Explicitly specify how to handle older sessions missing timestamps when rolling out the new policy.
- Logout must invalidate the session, delete cookies, and revoke any Remember-Me tokens.
- Test with a controllable `Clock`, real repositories in integration tests, and multiple instances.

Spring Session provides idle expiration, typically renewed by session activity. This limit does not automatically cap total login duration. Applications need to add an absolute login lifetime based on a non-sliding authentication timestamp while managing session cookies and Remember-Me credentials separately. When these lifetimes are designed together, users get a smooth experience while login sessions still terminate within security boundaries.
